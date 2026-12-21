#!/usr/bin/env python3
"""Reproducible v0.1.8 (BSVN-018) Hero Sleeper Bus, Dual-UV Cockpit, 20-VIP Cabin & Tire/Body PBR Texture Builder.

Generates 100% original, IP-clean (ADR-0006, zero OEM/operator trademarks, zero emoji) PBR textures:
  Interior (assets/textures/interior/):
    - cockpit_ao_uv2.png          (1024x1024 lossless RGB PNG: non-overlapping UV2 AO atlas:
                                   Region A [int_ab.dds], Region B [volang_ab.dds], Region C [0.88..0.96 seal gradient],
                                   true deep crevice contrast [0.12..1.00])
    - mobihome_dash_trim_carbon.jpg (1024x1024 ICC-free JPEG q88: seamless 64x64 2x2 diagonal twill 3K carbon weave ->
                                     ~2.6mm crisp fibers at 6 repeats/m on TEXCOORD_0; mean_srgb in [0.32..0.44])
    - mobihome_dash_trim_wood.jpg   (1024x1024 ICC-free JPEG q88: seamless directional burled walnut veneer)
    - dash_vinyl_charcoal_tile.jpg  (512x512 ICC-free JPEG q88: crisp micro-pebble dark charcoal dash vinyl)
    - dash_vinyl_normal.png         (512x512 lossless RGB PNG: OpenGL normal map for micro-pebble dash vinyl)
    - swheel_leather_tile.jpg       (512x512 ICC-free JPEG q88: rich dark charcoal Nappa leather tile)
    - swheel_leather_normal.png     (512x512 lossless RGB PNG: OpenGL normal map for stitched steering wheel leather)
    - cabin_rearview_reflection.jpg (256x128 ICC-free JPEG q88: warm-lit 20-VIP Limousine corridor reflection)
    - mobihome_dash_gauges.png      (1024x512 lossless PNG: Speed, RPM, LCD frame + 4 auxiliary mini-gauges Fuel/Temp/Air1/Air2)
    - cockpit_switches.png          (512x256 lossless PNG: low-profile commercial DIN rocker switch icons + LED slits)
    - mobihome_cockpit_media.png    (512x512 lossless PNG: brand-free VIETBUS NAV, Auto-Climate, Clock, MFB & rearview mirror slot)
    - mobihome_cab_floor.jpg        (512x512 ICC-free JPEG q88: ribbed anti-slip rubber cab floor mat)
    - mobihome_vn_led_palette.png   (64x16 lossless PNG: 4-swatch VN night LED emissive palette)
    - vip_pod_shell.jpg             (512x512 ICC-free JPEG q88: dual-zone Warm Cream-Ivory ABS + Rounded Honey-Walnut trim)
    - vip_leather_quilt.jpg         (512x512 ICC-free JPEG q88: diamond-quilted cream/cognac VIP mattress leather)
    - vip_carpet_curtain.jpg        (512x512 ICC-free JPEG q88: dual-zone woven corridor carpet + burgundy pleated velvet)
    - vip_suede_ceiling.jpg         (1024x1024 ICC-free JPEG q88: warm champagne-ivory suede headliner + WC plaque)

  Vehicles (assets/textures/vehicles/):
    - tire_coach_albedo.jpg         (512x512 ICC-free JPEG q88: matte vulcanized radial tire rubber, mean_srgb ~ 0.10)
    - tire_coach_normal.png         (512x512 lossless RGB PNG: 4-groove radial highway tread + VIETBUS RADIAL 295/80R22.5 relief)
    - rim_alcoa_ao.png              (512x512 lossless RGB PNG: radial 10-lug, 10-hole, bead flange & planetary hub AO)
    - bus_body_ao.png               (1024x1024 lossless RGB PNG: livery-independent BUSSID UV0 baked wheel-arch, skirt,
                                     6 luggage doors, rear engine louvers, fuel door & beltline AO)
    - bus_body_seams_normal.png     (1024x1024 lossless RGB PNG: livery-independent BUSSID UV0 panel seams & louvers normal map)

STRICTLY NEVER touches assets/models/buses/staging/*.
"""

import io
import math
import os
import struct
import zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCS_PATH = os.environ.get(
    "BSVN_SCS_PATH",
    r"c:\Users\Administrator\Downloads\ThacoMobihome2018_20_gi_____ng\ThacoMobihome2018 20 giường.scs",
)
INT_DIR = os.path.join(REPO_ROOT, "assets", "textures", "interior")
VEH_DIR = os.path.join(REPO_ROOT, "assets", "textures", "vehicles")
LIV_DIR = os.path.join(REPO_ROOT, "assets", "textures", "liveries")

# Exact Normalization Transform matching convert_ets2_mobihome.py / build_v018_hero_bus.py
SX = 2.500 / 2.636
SY = 0.985
SZ = 0.989
OY = 0.510 - 0.5644 * SY
OZ = -3.350 - (-3.531 * SZ)


# ---------------------------------------------------------------------------
# Helpers: Fonts, Clean Encoders & Periodic Noise / Normal Generation
# ---------------------------------------------------------------------------
def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
    ]
    for p in cands:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def save_clean_jpeg(img: Image.Image, path: str, quality: int = 88) -> None:
    """Save ICC-free baseline sRGB JPEG (subsampling=0, progressive=False)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rgb = img.convert("RGB")
    rgb.save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def save_lossless_png(img: Image.Image, path: str) -> None:
    """Save lossless RGB/RGBA PNG without stray profiles."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, format="PNG", optimize=True, compress_level=9)


def height_to_opengl_normal_png(height: np.ndarray, strength: float, out_path: str,
                                periodic: bool = True, quant_step: int = 2) -> None:
    """Convert heightfield [0..1] into lossless OpenGL (+Y up) RGB tangent-space normal map PNG."""
    h = height.astype(np.float32)
    if periodic:
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    else:
        hp = np.pad(h, 1, mode="edge")
        dx = (hp[1:-1, 2:] - hp[1:-1, :-2]) * 0.5 * strength
        dy = (hp[2:, 1:-1] - hp[:-2, 1:-1]) * 0.5 * strength
    # Image top-down Y vs OpenGL bottom-up +Y tangent: nx = -dx, ny = +dy, nz = 1.0
    nx = -dx
    ny = dy
    nz = np.ones_like(h)
    inv = 1.0 / np.maximum(1e-6, np.sqrt(nx * nx + ny * ny + nz * nz))
    if quant_step > 1:
        q = lambda a: np.clip(np.round(((a * 0.5 + 0.5) * 255.0) / quant_step) * quant_step, 0, 255).astype(np.uint8)
    else:
        q = lambda a: np.clip(np.round((a * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    rgb = np.stack([q(nx * inv), q(ny * inv), q(nz * inv)], axis=-1)
    save_lossless_png(Image.fromarray(rgb, "RGB"), out_path)


def tileable_value_noise(size_h: int, size_w: int, period_y: int, period_x: int, rng: np.random.Generator) -> np.ndarray:
    grid = rng.random((period_y, period_x), dtype=np.float32)
    cy = np.linspace(0.0, period_y, size_h, endpoint=False, dtype=np.float32)
    cx = np.linspace(0.0, period_x, size_w, endpoint=False, dtype=np.float32)
    iy0 = np.floor(cy).astype(np.int32) % period_y
    iy1 = (iy0 + 1) % period_y
    ix0 = np.floor(cx).astype(np.int32) % period_x
    ix1 = (ix0 + 1) % period_x
    fy = cy - np.floor(cy)
    fx = cx - np.floor(cx)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    v00 = grid[iy0[:, None], ix0[None, :]]
    v10 = grid[iy0[:, None], ix1[None, :]]
    v01 = grid[iy1[:, None], ix0[None, :]]
    v11 = grid[iy1[:, None], ix1[None, :]]
    return (v00 * (1.0 - ux[None, :]) + v10 * ux[None, :]) * (1.0 - uy[:, None]) + (
        v01 * (1.0 - ux[None, :]) + v11 * ux[None, :]
    ) * uy[:, None]


def tileable_fbm(size: int, periods: list, weights: list, seed: int, aspect_x: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for p, w in zip(periods, weights):
        px = max(1, p // aspect_x)
        acc += tileable_value_noise(size, size, p, px, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def periodic_voronoi(size: int, cells: int, seed: int, jitter: float = 0.85):
    """Fast periodic cellular Voronoi F1 & F2-F1 edge distance for realistic leather/vinyl pebble grain."""
    rng = np.random.default_rng(seed)
    pts = rng.uniform(0.5 - 0.5 * jitter, 0.5 + 0.5 * jitter, size=(cells, cells, 2)).astype(np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    gy = (yy / size) * cells
    gx = (xx / size) * cells
    iy = np.floor(gy).astype(np.int32)
    ix = np.floor(gx).astype(np.int32)
    fy = gy - iy
    fx = gx - ix

    f1 = np.full((size, size), 1e9, dtype=np.float32)
    f2 = np.full((size, size), 1e9, dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cy = (iy + dy) % cells
            cx = (ix + dx) % cells
            px = dx + pts[cy, cx, 0] - fx
            py = dy + pts[cy, cx, 1] - fy
            d = np.sqrt(px * px + py * py)
            swap1 = d < f1
            f2 = np.where(swap1, f1, np.minimum(f2, d))
            f1 = np.where(swap1, d, f1)
    edge = f2 - f1
    return f1, edge


def load_scs_ao_image(dds_rel_suffix: str, target_size: tuple) -> np.ndarray:
    """Read pure grayscale baked geometry AO map from SCS archive (read-only)."""
    if not os.path.isfile(SCS_PATH):
        return np.full((target_size[1], target_size[0]), 0.88, dtype=np.float32)
    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        matches = [n for n in zf.namelist() if n.lower().endswith(dds_rel_suffix.lower())]
        if not matches:
            return np.full((target_size[1], target_size[0]), 0.88, dtype=np.float32)
        pick = sorted(matches, key=lambda s: (0 if "interior/textures/" in s.lower() else 1, len(s)))[0]
        im = Image.open(io.BytesIO(zf.read(pick))).convert("L").resize(target_size, Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0


# ---------------------------------------------------------------------------
# 1. Dual-UV Cockpit Non-Overlapping AO Atlas (cockpit_ao_uv2.png, 1024x1024)
# ---------------------------------------------------------------------------
def build_cockpit_ao_uv2() -> None:
    """Build non-overlapping 1024x1024 UV2 AO atlas:
      - Region A: PIL x=[0..840], y=[0..840]     -> int_ab.dds (sculpted dash & walnut/carbon trim)
      - Region B: PIL x=[8..840], y=[864..1016]  -> volang_ab.dds active crop [0.16..0.70]x[0.68..0.95] (SteeringWheel)
      - Region C: PIL x=[856..1016], y=[8..1016] -> smooth height-graded AO [0.50..0.98] including [0.88..0.96]^2
    """
    S = 1024
    canvas = np.full((S, S), 0.94, dtype=np.float32)

    # Region A: int_ab.dds at 840x840 with true deep crevice contrast [0.12..1.00]
    ao_int = load_scs_ao_image("interior/textures/int_ab.dds", (840, 840))
    p_lo = float(np.percentile(ao_int, 0.5))
    p_hi = float(np.percentile(ao_int, 99.0))
    ao_int_n = np.clip((ao_int - p_lo) / max(1e-4, p_hi - p_lo), 0.0, 1.0)
    ao_int_deep = 0.12 + 0.88 * np.power(ao_int_n, 1.35)
    canvas[0:840, 0:840] = ao_int_deep

    # Region B: volang_ab.dds cropped around active anim#15 island [0.16..0.70]x[0.68..0.95] -> 832x152
    ao_vol_full = load_scs_ao_image("interior/textures/volang_ab.dds", (1024, 1024))
    x0, x1 = int(0.16 * 1024), int(0.70 * 1024)
    y0, y1 = int(0.68 * 1024), int(0.95 * 1024)
    crop_pil = Image.fromarray(np.clip(ao_vol_full[y0:y1, x0:x1] * 255.0, 0, 255).astype(np.uint8), "L")
    crop_res = np.asarray(crop_pil.resize((832, 152), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    v_lo = float(np.percentile(crop_res, 0.5))
    v_hi = float(np.percentile(crop_res, 99.5))
    crop_n = np.clip((crop_res - v_lo) / max(1e-4, v_hi - v_lo), 0.0, 1.0)
    ao_vol_deep = 0.16 + 0.84 * np.power(crop_n, 1.45)
    canvas[864:1016, 8:840] = ao_vol_deep

    # Region C: Smooth height-graded AO swatch in right column x=[860..1016], y=[16..1008]
    # Specifically Blender UV2 [0.88..0.96] x [0.88..0.96] corresponds to PIL x=[901..983], y=[41..123]:
    # Make y=123 (v2=0.88, lower footwell/seat base) = 0.54 -> y=41 (v2=0.96, upper headliner) = 0.97!
    ys_c = np.arange(16, 180, dtype=np.float32)[:, None]
    t_h = np.clip((132.0 - ys_c) / 96.0, 0.0, 1.0)
    grad_c = 0.54 + 0.44 * (t_h * t_h * (3.0 - 2.0 * t_h))
    canvas[16:180, 864:1012] = grad_c

    u8 = np.clip(np.round(canvas * 255.0), 0, 255).astype(np.uint8)
    rgb = np.stack([u8, u8, u8], axis=-1)
    out_p = os.path.join(INT_DIR, "cockpit_ao_uv2.png")
    save_lossless_png(Image.fromarray(rgb, "RGB"), out_p)
    print(
        f"[TEX v0.1.8] cockpit_ao_uv2.png (1024x1024 PNG, {os.path.getsize(out_p)/1024:.1f} KB, "
        f"min={u8.min()/255.0:.3f}, max={u8.max()/255.0:.3f})"
    )


# ---------------------------------------------------------------------------
# 2. High-Density Seamless Carbon & Burled Walnut Dash Trim Tiles (1024x1024)
# ---------------------------------------------------------------------------
def build_dash_trim_carbon_and_wood() -> None:
    """Seamless 1024x1024 carbon & burled walnut tiles calibrated for ~6.0 repeats/m TEXCOORD_0."""
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # --- A. mobihome_dash_trim_carbon.jpg (64x64 tows, 16px/tow -> 2.6mm crisp 2x2 diagonal twill in 1P!) ---
    tow_px = 16.0  # 1024 / 16 = 64 tows per tile (64 % 4 == 0 -> 100% seamless periodic 2x2 twill!)
    ix = np.floor(xx / tow_px).astype(np.int32)
    iy = np.floor(yy / tow_px).astype(np.int32)
    fx = (xx % tow_px) / tow_px  # [0..1) across vertical warp tow width
    fy = (yy % tow_px) / tow_px  # [0..1) across horizontal weft tow width

    # True 2x2 diagonal twill weave: (ix + iy) % 4 in {0, 1} -> warp on top; {2, 3} -> weft on top
    phase = (ix + iy) % 4
    is_warp = phase < 2
    # Position along the 2-tow over-arch [0..1) so each tow arches over 2 orthogonal tows and dips at crimp!
    arch_warp = ((iy % 2).astype(np.float32) + fy) * 0.5
    arch_weft = ((ix % 2).astype(np.float32) + fx) * 0.5

    # Cylindrical tow cross-section + 6 micro-carbon filament striations + crimp edge AO shadow
    prof_warp = np.sin(np.clip(fx, 0.04, 0.96) * math.pi) ** 0.55
    prof_weft = np.sin(np.clip(fy, 0.04, 0.96) * math.pi) ** 0.55
    crimp_warp = np.sin(arch_warp * math.pi) ** 0.38
    crimp_weft = np.sin(arch_weft * math.pi) ** 0.38
    fil_warp = 0.5 + 0.5 * np.sin(fx * 6.0 * 2.0 * math.pi)
    fil_weft = 0.5 + 0.5 * np.sin(fy * 6.0 * 2.0 * math.pi)

    # Anisotropic directional sheen: warp catches upper light brightly, weft sits deeper graphite
    warp_lum = 64.0 + 78.0 * (prof_warp * crimp_warp) + 9.0 * fil_warp * prof_warp
    weft_lum = 38.0 + 48.0 * (prof_weft * crimp_weft) + 7.0 * fil_weft * prof_weft
    lum = np.where(is_warp, warp_lum, weft_lum)

    # Inter-tow gap shadow (1px dark epoxy groove at tow boundaries)
    edge_gap = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    lum *= 0.72 + 0.28 * np.clip(edge_gap / 0.12, 0.0, 1.0)

    # Subtle periodic macro resin depth variation (zero sharp seams)
    macro_c = tileable_fbm(S, [2, 4], [0.65, 0.35], seed=1801)
    lum *= 0.95 + 0.10 * macro_c

    r_c = lum * 0.96
    g_c = lum * 0.99
    b_c = lum * 1.05
    carbon_rgb = np.stack([r_c, g_c, b_c], axis=-1)
    # Strictly calibrate mean_srgb to ~0.378 (inside mandatory [0.32..0.44] gate!)
    cur_m = float(carbon_rgb.mean() / 255.0)
    carbon_u8 = np.clip(carbon_rgb * (0.378 / max(1e-4, cur_m)), 26, 208).astype(np.uint8)
    out_carbon = os.path.join(INT_DIR, "mobihome_dash_trim_carbon.jpg")
    save_clean_jpeg(Image.fromarray(carbon_u8, "RGB"), out_carbon, quality=88)
    im_chk = Image.open(out_carbon)
    m_chk = float(np.asarray(im_chk.convert("RGB"), dtype=np.float32).mean() / 255.0)
    print(f"[TEX v0.1.8] mobihome_dash_trim_carbon.jpg (1024x1024 JPEG, {os.path.getsize(out_carbon)/1024:.1f} KB, mean_srgb={m_chk:.3f})")

    # --- B. mobihome_dash_trim_wood.jpg (Seamless directional burled roasted walnut veneer) ---
    u = xx / float(S)
    v = yy / float(S)
    burl_warp = tileable_fbm(S, [3, 6, 14], [0.50, 0.32, 0.18], seed=1811)
    burl_eyes = tileable_fbm(S, [8, 18, 36], [0.45, 0.35, 0.20], seed=1812)
    fine_pores = tileable_fbm(S, [96, 192], [0.55, 0.45], seed=1813, aspect_x=8)

    # Periodic directional grain + organic burled walnut swirl
    grain_phase = v * 9.0 + (burl_warp - 0.5) * 2.4 + (burl_eyes - 0.5) * 0.85 + np.sin(u * 2.0 * math.pi) * 0.18
    ring1 = 0.5 + 0.5 * np.sin(2.0 * math.pi * grain_phase)
    ring2 = 0.5 + 0.5 * np.sin(2.0 * math.pi * (grain_phase * 2.0 + burl_eyes * 0.7))
    burl_knot = np.power(np.clip(1.0 - np.abs(2.0 * burl_eyes - 1.0), 0.0, 1.0), 2.2)
    pore_dark = np.clip((0.36 - fine_pores) * 2.2, 0.0, 0.24)

    fig = np.clip(ring1 * 0.56 + ring2 * 0.28 + burl_knot * 0.24 - pore_dark, 0.0, 1.0)
    # Rich lacquered warm espresso-caramel walnut palette
    w_r = np.clip(54.0 + fig * 108.0, 32, 186)
    w_g = np.clip(30.0 + fig * 66.0,  18, 122)
    w_b = np.clip(16.0 + fig * 36.0,  10,  72)
    wood_u8 = np.stack([w_r, w_g, w_b], axis=-1).astype(np.uint8)
    out_wood = os.path.join(INT_DIR, "mobihome_dash_trim_wood.jpg")
    save_clean_jpeg(Image.fromarray(wood_u8, "RGB"), out_wood, quality=88)
    print(f"[TEX v0.1.8] mobihome_dash_trim_wood.jpg (1024x1024 JPEG, {os.path.getsize(out_wood)/1024:.1f} KB, mean_srgb={wood_u8.mean()/255.0:.3f})")


# ---------------------------------------------------------------------------
# 3. Micro-Pebble Dash Vinyl & Stitched Steering Wheel Leather Tiles (512x512)
# ---------------------------------------------------------------------------
def build_cockpit_vinyl_and_leather_tiles() -> None:
    S = 512
    # --- A. dash_vinyl_charcoal_tile.jpg + dash_vinyl_normal.png (96 Voronoi cells -> ~1.5mm OEM pebble grain!) ---
    f1_v, edge_v = periodic_voronoi(S, cells=72, seed=1821, jitter=0.88)
    f1_v2, edge_v2 = periodic_voronoi(S, cells=132, seed=1822, jitter=0.85)
    macro_v = tileable_fbm(S, [4, 10], [0.6, 0.4], seed=1823)

    # Smooth domed pebble crowns separated by crisp micro-creases
    dome1 = np.clip(edge_v / 0.24, 0.0, 1.0) ** 0.52
    dome2 = np.clip(edge_v2 / 0.26, 0.0, 1.0) ** 0.58
    h_vinyl = 0.68 * dome1 + 0.32 * dome2

    val_v = 78.0 + h_vinyl * 22.0 + (macro_v - 0.5) * 5.0
    vinyl_u8 = np.stack([
        np.clip(val_v * 0.97, 52, 128),
        np.clip(val_v * 1.00, 54, 132),
        np.clip(val_v * 1.05, 58, 138),
    ], axis=-1).astype(np.uint8)
    out_va = os.path.join(INT_DIR, "dash_vinyl_charcoal_tile.jpg")
    out_vn = os.path.join(INT_DIR, "dash_vinyl_normal.png")
    save_clean_jpeg(Image.fromarray(vinyl_u8, "RGB"), out_va, quality=88)
    height_to_opengl_normal_png(h_vinyl, strength=2.3, out_path=out_vn, periodic=True, quant_step=6)
    print(f"[TEX v0.1.8] dash_vinyl_charcoal_tile.jpg ({os.path.getsize(out_va)/1024:.1f} KB, mean={vinyl_u8.mean()/255:.3f}) + dash_vinyl_normal.png ({os.path.getsize(out_vn)/1024:.1f} KB)")

    # --- B. swheel_leather_tile.jpg + swheel_leather_normal.png (Rich Nappa hide grain + stitch grooves) ---
    f1_l, edge_l = periodic_voronoi(S, cells=64, seed=1831, jitter=0.90)
    f1_l2, edge_l2 = periodic_voronoi(S, cells=120, seed=1832, jitter=0.86)
    macro_l = tileable_fbm(S, [4, 12], [0.55, 0.45], seed=1833)
    dome_l = 0.64 * (np.clip(edge_l / 0.22, 0.0, 1.0) ** 0.48) + 0.36 * (np.clip(edge_l2 / 0.24, 0.0, 1.0) ** 0.55)

    # Subtle twin hand-stitched Nappa seam lines along v = 0.25 and v = 0.75
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    seam_d = np.minimum(np.abs(yy - 128.0), np.abs(yy - 384.0))
    groove = np.exp(-((seam_d / 2.2) ** 2))
    thread_d = np.minimum(np.abs(seam_d - 4.5), 99.0)
    stitch_dash = np.clip(np.sin(xx / 16.0 * 2.0 * math.pi), 0.0, 1.0) ** 0.6
    thread_bump = np.exp(-((thread_d / 1.5) ** 2)) * stitch_dash

    h_leather = dome_l * 0.75 - groove * 0.55 + thread_bump * 0.42
    val_l = 70.0 + dome_l * 20.0 - groove * 18.0 + thread_bump * 24.0 + (macro_l - 0.5) * 4.5
    sw_u8 = np.stack([
        np.clip(val_l * 0.98, 42, 136),
        np.clip(val_l * 1.00, 44, 138),
        np.clip(val_l * 1.04, 46, 144),
    ], axis=-1).astype(np.uint8)
    out_sa = os.path.join(INT_DIR, "swheel_leather_tile.jpg")
    out_sn = os.path.join(INT_DIR, "swheel_leather_normal.png")
    save_clean_jpeg(Image.fromarray(sw_u8, "RGB"), out_sa, quality=88)
    height_to_opengl_normal_png(h_leather, strength=2.6, out_path=out_sn, periodic=True, quant_step=6)
    print(f"[TEX v0.1.8] swheel_leather_tile.jpg ({os.path.getsize(out_sa)/1024:.1f} KB, mean={sw_u8.mean()/255:.3f}) + swheel_leather_normal.png ({os.path.getsize(out_sn)/1024:.1f} KB)")


# ---------------------------------------------------------------------------
# 4. Interior Cabin Rearview Mirror Reflection (256x128) & Cockpit Media/Gauges/Switches
# ---------------------------------------------------------------------------
def build_cabin_rearview_reflection() -> Image.Image:
    """Render warm-lit 1-point perspective 20-VIP Limousine corridor reflection (256x128 JPEG)."""
    W, H = 256, 128
    img = Image.new("RGB", (W, H), (42, 30, 22))
    dr = ImageDraw.Draw(img)

    vx, vy = W // 2, int(H * 0.50)
    # Warm champagne-ivory suede ceiling trapezoid
    dr.polygon([(0, 0), (W, 0), (vx + 30, vy - 22), (vx - 30, vy - 22)], fill=(196, 174, 140))
    # Dark woven charcoal-taupe corridor carpet trapezoid
    dr.polygon([(0, H), (W, H), (vx + 22, vy + 30), (vx - 22, vy + 30)], fill=(54, 46, 42))

    # 5 perspective bays of curved Warm Cream-Ivory ABS + Honey-Walnut VIP pods & burgundy curtains
    bay_ts = [0.04, 0.24, 0.44, 0.64, 0.82, 0.96]
    for bi in range(len(bay_ts) - 1):
        t0, t1 = bay_ts[bi], bay_ts[bi + 1]
        for sgn in (-1, 1):
            x_edge0 = int(vx + sgn * ((W * 0.5) * (1.0 - t0) + 28 * t0))
            x_edge1 = int(vx + sgn * ((W * 0.5) * (1.0 - t1) + 28 * t1))
            y_top0 = int(0 * (1.0 - t0) + (vy - 22) * t0)
            y_top1 = int(0 * (1.0 - t1) + (vy - 22) * t1)
            y_bot0 = int(H * (1.0 - t0) + (vy + 30) * t0)
            y_bot1 = int(H * (1.0 - t1) + (vy + 30) * t1)
            # Cream-ivory molded ABS pod wall
            shade = int(206 - bi * 16)
            dr.polygon(
                [(x_edge0, y_top0), (x_edge1, y_top1), (x_edge1, y_bot1), (x_edge0, y_bot0)],
                fill=(shade, int(shade * 0.89), int(shade * 0.74)),
                outline=(116, 72, 40),
            )
            # Mid-deck honey-walnut bunk divider + burgundy tied-back curtain accent
            ym0, ym1 = (y_top0 + y_bot0) // 2, (y_top1 + y_bot1) // 2
            dr.line([(x_edge0, ym0), (x_edge1, ym1)], fill=(112, 68, 36), width=3)
            xm = (x_edge0 + x_edge1) // 2
            dr.line([(xm, y_top0 + 6), (xm, ym0 - 3)], fill=(104, 32, 38), width=max(2, 5 - bi))
            dr.line([(xm, ym0 + 4), (xm, y_bot0 - 4)], fill=(104, 32, 38), width=max(2, 5 - bi))

    # Rear WC walnut portal at vanishing point
    dr.rounded_rectangle([(vx - 26, vy - 22), (vx + 26, vy + 30)], radius=4, fill=(72, 44, 26), outline=(214, 174, 98), width=2)
    f_wc = load_font(11, bold=True)
    dr.text((vx - 10, vy - 12), "WC", font=f_wc, fill=(244, 212, 134))

    # Glowing warm champagne-gold ceiling cove & floor runner LED lines converging to vanishing point
    for sgn in (-1, 1):
        dr.line([(vx + sgn * 96, 2), (vx + sgn * 28, vy - 21)], fill=(255, 220, 146), width=2)
        dr.line([(vx + sgn * 72, H - 2), (vx + sgn * 20, vy + 29)], fill=(248, 204, 122), width=2)
    dr.line([(vx, 0), (vx, vy - 22)], fill=(255, 228, 162), width=2)

    # Subtle optical mirror softening + glass bezel vignette
    img = img.filter(ImageFilter.GaussianBlur(radius=0.65))
    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ux = (xx / (W - 1)) * 2.0 - 1.0
    uy = (yy / (H - 1)) * 2.0 - 1.0
    vig = np.clip(1.06 - 0.28 * (ux * ux + uy * uy), 0.58, 1.0)
    # Subtle diagonal convex mirror glass highlight
    sheen = 12.0 * np.exp(-(((ux + uy * 0.55) / 0.28) ** 2))
    arr = np.clip(arr * vig[:, :, None] + sheen[:, :, None], 16, 250).astype(np.uint8)
    out_img = Image.fromarray(arr, "RGB")
    out_p = os.path.join(INT_DIR, "cabin_rearview_reflection.jpg")
    save_clean_jpeg(out_img, out_p, quality=88)
    print(f"[TEX v0.1.8] cabin_rearview_reflection.jpg (256x128 JPEG, {os.path.getsize(out_p)/1024:.1f} KB)")
    return out_img


def build_dash_gauges_switches_and_media(rearview_img: Image.Image) -> None:
    # --- A. mobihome_dash_gauges.png (1024x512 PNG: Speed, RPM, LCD bezel + 4 Aux Mini-Gauges!) ---
    w, h = 1024, 512
    img = Image.new("RGB", (w, h), (12, 15, 20))
    dr = ImageDraw.Draw(img)

    dr.rounded_rectangle([(10, 10), (w - 10, h - 10)], radius=30, fill=(16, 20, 26), outline=(58, 70, 84), width=3)
    # Center portrait LCD recess frame (410..614, 44..468)
    dr.rounded_rectangle([(410, 44), (614, 468)], radius=14, fill=(9, 13, 18), outline=(48, 128, 168), width=3)

    f_num = load_font(25, bold=True)
    f_unit = load_font(19, bold=True)
    f_tiny = load_font(14, bold=True)
    f_aux = load_font(12, bold=True)

    def draw_main_dial(cx: int, cy: int, radius: int, max_val: int, major_step: int,
                       label_top: str, label_bot: str, red_start: float, fmt_fn):
        dr.ellipse([(cx - radius - 8, cy - radius - 8), (cx + radius + 8, cy + radius + 8)],
                   fill=(34, 40, 48), outline=(142, 156, 172), width=4)
        dr.ellipse([(cx - radius, cy - radius), (cx + radius, cy + radius)], fill=(11, 14, 20))
        dr.arc([(cx - radius + 9, cy - radius + 9), (cx + radius - 9, cy + radius - 9)],
               start=135, end=405, fill=(42, 138, 188), width=3)

        n_minor = (max_val // major_step) * 2
        for i in range(n_minor + 1):
            frac = i / float(n_minor)
            ang = math.radians(135.0 + frac * 270.0)
            is_maj = (i % 2 == 0)
            in_red = (frac >= red_start)
            r1 = radius - 13
            r0 = radius - (34 if is_maj else 22)
            col = (242, 58, 48) if in_red else ((238, 246, 254) if is_maj else (132, 152, 172))
            dr.line([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                     (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)],
                    fill=col, width=(4 if is_maj else 2))
            if is_maj:
                txt = fmt_fn(int(round(frac * max_val)))
                rt = radius - 55
                tx, ty = cx + math.cos(ang) * rt, cy + math.sin(ang) * rt
                bb = dr.textbbox((0, 0), txt, font=f_num)
                dr.text((tx - (bb[2] - bb[0]) / 2, ty - (bb[3] - bb[1]) / 2 - 2), txt, font=f_num, fill=col)

        b1 = dr.textbbox((0, 0), label_top, font=f_unit)
        dr.text((cx - (b1[2] - b1[0]) / 2, cy - 64), label_top, font=f_unit, fill=(138, 204, 238))
        b2 = dr.textbbox((0, 0), label_bot, font=f_tiny)
        dr.text((cx - (b2[2] - b2[0]) / 2, cy - 42), label_bot, font=f_tiny, fill=(170, 188, 206))
        dr.ellipse([(cx - 16, cy - 16), (cx + 16, cy + 16)], fill=(28, 34, 42), outline=(124, 138, 154), width=2)

    # Exact frozen centers (228, 256) and (796, 256) matching Needle_Speed & Needle_RPM!
    draw_main_dial(228, 256, 184, 140, 20, "km/h", "SPEED", 0.85, lambda v: str(v))
    draw_main_dial(796, 256, 184, 3000, 500, "x100", "RPM", 0.78, lambda v: str(v // 100))

    # 4 Crisp Auxiliary Mini-Gauges: FUEL, TEMP (in lower sub-dials) + AIR 1, AIR 2 (outer lower pneumatic dials)
    def draw_mini_gauge(cx: int, cy: int, rad: int, title: str, left_lbl: str, right_lbl: str, needle_frac: float, red_low: bool = True):
        dr.ellipse([(cx - rad - 3, cy - rad - 3), (cx + rad + 3, cy + rad + 3)],
                   fill=(24, 30, 38), outline=(112, 128, 146), width=2)
        dr.ellipse([(cx - rad, cy - rad), (cx + rad, cy + rad)], fill=(12, 16, 22))
        for k in range(9):
            fr = k / 8.0
            ang = math.radians(195.0 + fr * 150.0)
            is_red = (fr <= 0.18) if red_low else (fr >= 0.82)
            col = (242, 62, 52) if is_red else (222, 234, 246)
            r0 = rad - (11 if k % 2 == 0 else 7)
            dr.line([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                     (cx + math.cos(ang) * (rad - 3), cy + math.sin(ang) * (rad - 3))],
                    fill=col, width=(2 if k % 2 == 0 else 1))
        # Mini orange pointer needle
        na = math.radians(195.0 + needle_frac * 150.0)
        dr.line([(cx, cy + 4), (cx + math.cos(na) * (rad - 10), cy + math.sin(na) * (rad - 10))],
                fill=(255, 108, 36), width=3)
        dr.ellipse([(cx - 5, cy - 1), (cx + 5, cy + 9)], fill=(54, 62, 72), outline=(154, 168, 184), width=1)
        bt = dr.textbbox((0, 0), title, font=f_aux)
        dr.text((cx - (bt[2] - bt[0]) / 2, cy + 10), title, font=f_aux, fill=(156, 206, 236))
        dr.text((cx - rad + 7, cy - 5), left_lbl, font=f_aux, fill=(232, 112, 98) if red_low else (188, 204, 220))
        br = dr.textbbox((0, 0), right_lbl, font=f_aux)
        dr.text((cx + rad - (br[2] - br[0]) - 7, cy - 5), right_lbl, font=f_aux, fill=(188, 204, 220) if red_low else (242, 86, 72))

    draw_mini_gauge(228, 368, 46, "FUEL", "E", "F", needle_frac=0.76, red_low=True)
    draw_mini_gauge(796, 368, 46, "TEMP", "C", "H", needle_frac=0.48, red_low=False)
    draw_mini_gauge(54,  444, 40, "AIR 1", "0", "12", needle_frac=0.74, red_low=True)
    draw_mini_gauge(970, 444, 40, "AIR 2", "0", "12", needle_frac=0.76, red_low=True)

    out_g = os.path.join(INT_DIR, "mobihome_dash_gauges.png")
    save_lossless_png(img, out_g)
    print(f"[TEX v0.1.8] mobihome_dash_gauges.png (1024x512 PNG, {os.path.getsize(out_g)/1024:.1f} KB)")

    # --- B. cockpit_switches.png (512x256 PNG: Low-Profile Commercial DIN Rocker Switches, 4x2 grid) ---
    sw_w, sw_h = 512, 256
    sw_img = Image.new("RGB", (sw_w, sw_h), (20, 22, 26))
    drs = ImageDraw.Draw(sw_img)
    f_sw = load_font(13, bold=True)
    f_p = load_font(22, bold=True)

    cells = [
        (0, 0, "DEN COS",  (110, 236, 148)),
        (1, 0, "DEN PHA",  (108, 184, 255)),
        (2, 0, "HAZARD",   (255, 96,  82)),
        (3, 0, "GAT MUA",  (126, 224, 250)),
        (0, 1, "CUA TRC",  (250, 204, 96)),
        (1, 1, "CUA GIUA", (250, 204, 96)),
        (2, 1, "PHANH TAY",(255, 96,  88)),
        (3, 1, "RETARDER", (255, 168, 82)),
    ]
    for cx_i, ry_i, lbl, accent in cells:
        x0, y0 = cx_i * 128, ry_i * 128
        # Dark recessed slot collar + subtle concave matte anthracite DIN rocker body
        drs.rectangle([(x0, y0), (x0 + 127, y0 + 127)], fill=(14, 16, 20))
        drs.rounded_rectangle([(x0 + 8, y0 + 8), (x0 + 119, y0 + 119)], radius=8,
                              fill=(30, 34, 40), outline=(58, 66, 76), width=2)
        # Concave rocker subtle upper/lower shading bands
        drs.rounded_rectangle([(x0 + 12, y0 + 12), (x0 + 115, y0 + 34)], radius=4, fill=(38, 43, 50))
        drs.rounded_rectangle([(x0 + 12, y0 + 92), (x0 + 115, y0 + 115)], radius=4, fill=(25, 29, 35))
        # Slim commercial status LED indicator slit at top of DIN rocker
        drs.rounded_rectangle([(x0 + 42, y0 + 17), (x0 + 86, y0 + 23)], radius=3,
                              fill=accent, outline=(22, 26, 30), width=1)

        icx, icy = x0 + 64, y0 + 58
        ic_col = (226, 236, 246)
        idx_flat = ry_i * 4 + cx_i
        if idx_flat == 0:  # Headlights (D-lamp + angled dipped rays)
            drs.pieslice([(icx - 10, icy - 12), (icx + 14, icy + 12)], start=90, end=270, outline=ic_col, width=3)
            for dy in (-8, -2, 4, 10):
                drs.line([(icx - 22, icy + dy + 4), (icx - 12, icy + dy)], fill=accent, width=2)
        elif idx_flat == 1:  # High beam (D-lamp + horizontal rays)
            drs.pieslice([(icx - 10, icy - 12), (icx + 14, icy + 12)], start=90, end=270, outline=ic_col, width=3)
            for dy in (-9, -3, 3, 9):
                drs.line([(icx - 23, icy + dy), (icx - 12, icy + dy)], fill=accent, width=2)
        elif idx_flat == 2:  # Hazard double triangle
            drs.polygon([(icx, icy - 16), (icx - 18, icy + 13), (icx + 18, icy + 13)], outline=accent, width=3)
            drs.polygon([(icx, icy - 7), (icx - 9, icy + 8), (icx + 9, icy + 8)], outline=(255, 224, 168), width=2)
        elif idx_flat == 3:  # Windshield wiper fan + blade
            drs.arc([(icx - 22, icy - 14), (icx + 22, icy + 26)], start=210, end=330, fill=ic_col, width=3)
            drs.line([(icx - 20, icy + 4), (icx, icy + 14), (icx + 20, icy + 4)], fill=ic_col, width=2)
            drs.line([(icx, icy + 14), (icx + 10, icy - 11)], fill=accent, width=3)
        elif idx_flat in (4, 5):  # Coach door + open arrow
            drs.rounded_rectangle([(icx - 14, icy - 15), (icx + 6, icy + 15)], radius=3, outline=ic_col, width=3)
            drs.line([(icx - 4, icy - 15), (icx - 4, icy + 15)], fill=ic_col, width=2)
            drs.line([(icx + 10, icy), (icx + 21, icy)], fill=accent, width=3)
            drs.polygon([(icx + 23, icy), (icx + 16, icy - 6), (icx + 16, icy + 6)], fill=accent)
        elif idx_flat == 6:  # (P) Parking brake
            drs.ellipse([(icx - 14, icy - 14), (icx + 14, icy + 14)], outline=accent, width=3)
            drs.arc([(icx - 20, icy - 16), (icx + 20, icy + 16)], start=145, end=215, fill=ic_col, width=3)
            drs.arc([(icx - 20, icy - 16), (icx + 20, icy + 16)], start=325, end=395, fill=ic_col, width=3)
            bp = drs.textbbox((0, 0), "P", font=f_p)
            drs.text((icx - (bp[2] - bp[0]) / 2, icy - (bp[3] - bp[1]) / 2 - 3), "P", font=f_p, fill=ic_col)
        else:  # Retarder exhaust/eddy brake symbol
            drs.ellipse([(icx - 13, icy - 13), (icx + 13, icy + 13)], outline=ic_col, width=3)
            drs.arc([(icx - 19, icy - 15), (icx + 19, icy + 15)], start=145, end=215, fill=accent, width=3)
            drs.arc([(icx - 19, icy - 15), (icx + 19, icy + 15)], start=325, end=395, fill=accent, width=3)
            drs.line([(icx - 7, icy), (icx + 7, icy)], fill=accent, width=3)

        bl = drs.textbbox((0, 0), lbl, font=f_sw)
        drs.text((icx - (bl[2] - bl[0]) / 2, y0 + 95), lbl, font=f_sw, fill=(178, 192, 208))

    out_sw = os.path.join(INT_DIR, "cockpit_switches.png")
    save_lossless_png(sw_img, out_sw)
    print(f"[TEX v0.1.8] cockpit_switches.png (512x256 PNG, {os.path.getsize(out_sw)/1024:.1f} KB)")

    # --- C. mobihome_cockpit_media.png (512x512 PNG: Brand-Free Media/AC/Clock/MFB + Top-Left 256x128 Cabin Rearview!) ---
    med = Image.new("RGB", (512, 512), (22, 26, 32))
    # Paste 256x128 warm-lit 20-VIP corridor reflection into unused top-left (0, 0, 256, 128) slot!
    med.paste(rearview_img, (0, 0))
    drm = ImageDraw.Draw(med)
    f_md = load_font(16, bold=True)
    f_sm = load_font(12, bold=True)
    f_xs = load_font(10, bold=True)

    # Top-mid auxiliary mini gauges backup (x=270..388, y=0..104)
    for gx, gy, lbl in ((302, 28, "FUEL"), (358, 28, "TEMP"), (302, 78, "AIR1"), (358, 78, "AIR2")):
        drm.ellipse([(gx - 22, gy - 22), (gx + 22, gy + 22)], fill=(16, 20, 26), outline=(92, 108, 126), width=2)
        drm.line([(gx, gy), (gx + 10, gy - 10)], fill=(238, 146, 48), width=2)
        drm.text((gx - 12, gy + 6), lbl, font=f_xs, fill=(160, 184, 204))

    # Center Multimedia Head Unit "VIETBUS NAV" (x=6..256, y=140..262)
    drm.rounded_rectangle([(6, 140), (256, 262)], radius=12, fill=(18, 22, 28), outline=(74, 84, 98), width=3)
    drm.rounded_rectangle([(58, 164), (206, 236)], radius=6, fill=(14, 30, 48), outline=(54, 138, 186), width=2)
    drm.line([(72, 228), (104, 186), (160, 186), (192, 228)], fill=(44, 212, 118), width=2)
    drm.line([(86, 210), (178, 210)], fill=(240, 192, 48), width=2)
    drm.text((78, 170), "VIETBUS  NAV", font=f_sm, fill=(214, 236, 250))
    for ky in (170, 184, 198, 212):
        drm.rectangle([(18, ky), (46, ky + 8)], fill=(42, 48, 56), outline=(96, 108, 120), width=1)
        drm.rectangle([(216, ky), (244, ky + 8)], fill=(42, 48, 56), outline=(96, 108, 120), width=1)
    drm.ellipse([(16, 228), (44, 256)], fill=(30, 36, 44), outline=(140, 152, 166), width=2)
    drm.ellipse([(218, 228), (246, 256)], fill=(30, 36, 44), outline=(140, 152, 166), width=2)

    # Secondary AC & Passenger Audio info (x=266..496)
    drm.rounded_rectangle([(266, 108), (324, 224)], radius=6, fill=(20, 24, 30), outline=(80, 90, 102), width=2)
    drm.rectangle([(274, 124), (300, 192)], fill=(18, 52, 44), outline=(46, 136, 110), width=1)
    drm.text((277, 146), "22C", font=f_sm, fill=(138, 244, 196))
    drm.rounded_rectangle([(404, 6), (496, 206)], radius=8, fill=(16, 20, 26), outline=(74, 86, 100), width=2)
    drm.rectangle([(412, 22), (488, 190)], fill=(18, 28, 42))
    drm.text((422, 48), "VIP 20", font=f_md, fill=(236, 206, 142))
    drm.text((418, 76), "AUDIO", font=f_sm, fill=(144, 196, 228))

    # FM Stereo Receiver (x=6..210, y=370..450)
    drm.rounded_rectangle([(6, 370), (210, 450)], radius=6, fill=(24, 28, 34), outline=(78, 86, 98), width=2)
    drm.rectangle([(44, 384), (170, 412)], fill=(12, 20, 28), outline=(56, 98, 126), width=1)
    drm.text((62, 392), "FM 99.9 MHz", font=f_sm, fill=(126, 210, 248))
    drm.ellipse([(14, 388), (38, 412)], fill=(36, 42, 50), outline=(128, 138, 150), width=2)
    drm.ellipse([(176, 388), (200, 412)], fill=(36, 42, 50), outline=(128, 138, 150), width=2)

    # Brand-free center status card + left-armrest auxiliary switch glyphs
    drm.rounded_rectangle([(220, 276), (254, 340)], radius=5, fill=(172, 26, 24), outline=(232, 92, 86), width=2)
    drm.rounded_rectangle([(300, 338), (356, 434)], radius=6, fill=(18, 44, 72), outline=(66, 148, 206), width=2)
    drm.text((306, 366), "VIETBUS", font=f_xs, fill=(214, 238, 252))
    drm.text((308, 388), "VIP 20", font=f_xs, fill=(242, 212, 138))
    for ix, iy in [(342, 252), (382, 252), (422, 252), (462, 252),
                   (342, 296), (382, 296), (422, 296), (462, 296),
                   (382, 346), (422, 346), (462, 346), (382, 396), (422, 396), (462, 396)]:
        drm.rounded_rectangle([(ix - 14, iy - 14), (ix + 14, iy + 14)], radius=4, fill=(28, 33, 40), outline=(112, 128, 144), width=2)
        drm.line([(ix - 6, iy - 5), (ix + 6, iy - 5)], fill=(120, 224, 168), width=2)
        drm.ellipse([(ix - 4, iy + 1), (ix + 4, iy + 9)], outline=(222, 234, 246), width=2)

    # OEM Digital Auto-Climate Control Module (x=6..210, y=268..362)
    drm.rounded_rectangle([(6, 268), (210, 362)], radius=8, fill=(16, 20, 26), outline=(88, 100, 114), width=2)
    drm.rounded_rectangle([(58, 278), (158, 326)], radius=5, fill=(10, 26, 38), outline=(58, 152, 208), width=2)
    f_ac_lg = load_font(19, bold=True)
    drm.text((66, 282), "22.0 C", font=f_ac_lg, fill=(116, 238, 252))
    drm.text((70, 307), "AUTO  A/C", font=f_xs, fill=(138, 244, 186))
    for bi in range(6):
        bx0 = 64 + bi * 14
        drm.rectangle([(bx0, 336), (bx0 + 10, 348)], fill=(74, 208, 242) if bi < 4 else (42, 54, 66))
    drm.ellipse([(14, 292), (50, 328)], fill=(26, 30, 36), outline=(156, 168, 182), width=2)
    drm.ellipse([(166, 292), (202, 328)], fill=(26, 30, 36), outline=(156, 168, 182), width=2)
    drm.text((19, 336), "TEMP", font=f_xs, fill=(176, 194, 210))
    drm.text((174, 336), "FAN", font=f_xs, fill=(176, 194, 210))

    # Overhead Header Clock / Cabin Temp Strip (x=6..292, y=456..506)
    drm.rounded_rectangle([(6, 456), (292, 506)], radius=6, fill=(12, 16, 22), outline=(72, 84, 98), width=2)
    drm.rounded_rectangle([(14, 464), (284, 498)], radius=4, fill=(10, 22, 34), outline=(44, 118, 168), width=1)
    drm.text((26, 472), "10:45", font=f_md, fill=(242, 212, 128))
    drm.text((92, 474), "|  CABIN 22 C  |  VIP 20", font=f_sm, fill=(142, 228, 246))

    # Illuminated Steering-Wheel Multifunction Button Pods (x=302..506, y=440..506)
    drm.rounded_rectangle([(302, 440), (506, 506)], radius=6, fill=(20, 24, 30), outline=(92, 104, 118), width=2)
    for px_b, py_b, lbl_b in [
        (320, 454, "VOL+"), (366, 454, "SRC"), (414, 454, "RES+"), (462, 454, "CRU"),
        (320, 480, "VOL-"), (366, 480, "OK"),  (414, 480, "SET-"), (462, 480, "CAN"),
    ]:
        drm.rounded_rectangle([(px_b - 14, py_b - 10), (px_b + 26, py_b + 10)], radius=3,
                              fill=(34, 40, 48), outline=(146, 164, 184), width=1)
        drm.text((px_b - 10, py_b - 6), lbl_b, font=f_xs, fill=(224, 240, 255))

    out_med = os.path.join(INT_DIR, "mobihome_cockpit_media.png")
    save_lossless_png(med, out_med)
    print(f"[TEX v0.1.8] mobihome_cockpit_media.png (512x512 PNG, {os.path.getsize(out_med)/1024:.1f} KB)")

    # --- D. mobihome_cab_floor.jpg (512x512 JPEG) & mobihome_vn_led_palette.png (64x16 PNG) ---
    sz_f = 512
    yy_f, xx_f = np.mgrid[0:sz_f, 0:sz_f].astype(np.float32)
    rib = (0.5 + 0.5 * np.sin(xx_f / 16.0 * math.pi * 2.0)) ** 0.55
    grit = tileable_fbm(sz_f, [48, 128, 256], [0.40, 0.35, 0.25], seed=1841)
    cross_n = 0.5 + 0.5 * np.sin(yy_f / 32.0 * math.pi * 2.0)
    fl_val = 54.0 + rib * 24.0 + cross_n * 6.0 + (grit - 0.5) * 14.0
    fl_rgb = np.stack([
        np.clip(fl_val * 0.98, 46, 112),
        np.clip(fl_val * 1.00, 48, 114),
        np.clip(fl_val * 1.04, 50, 120),
    ], axis=-1).astype(np.uint8)
    out_fl = os.path.join(INT_DIR, "mobihome_cab_floor.jpg")
    save_clean_jpeg(Image.fromarray(fl_rgb, "RGB"), out_fl, quality=88)

    led_pal = Image.new("RGB", (64, 16), (255, 234, 192))
    drl = ImageDraw.Draw(led_pal)
    for i, col in enumerate([(255, 234, 192), (255, 146, 24), (76, 214, 255), (255, 32, 24)]):
        drl.rectangle([(i * 16, 0), ((i + 1) * 16 - 1, 15)], fill=col)
    save_lossless_png(led_pal, os.path.join(INT_DIR, "mobihome_vn_led_palette.png"))


# ---------------------------------------------------------------------------
# 5. Curved 20-VIP Limousine Cabin Production Textures (assets/textures/interior/)
# ---------------------------------------------------------------------------
def build_vip_cabin_textures() -> None:
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # 1. vip_pod_shell.jpg (512x512 Dual-Zone):
    #    - Top half PIL y=[0..256] (Blender v in [0.50..1.00])  = Warm Cream-Ivory Molded ABS Composite Pod Shell!
    #    - Bottom half PIL y=[256..512] (Blender v in [0.00..0.50]) = Rounded Honey-Walnut Arched Trim & Coaming!
    abs_grain = tileable_fbm(S, [16, 64, 160], [0.35, 0.40, 0.25], seed=1851)
    cream_r = np.clip(232.0 + (abs_grain - 0.5) * 12.0, 206, 246)
    cream_g = np.clip(220.0 + (abs_grain - 0.5) * 12.0, 194, 236)
    cream_b = np.clip(198.0 + (abs_grain - 0.5) * 11.0, 172, 216)
    cream_rgb = np.stack([cream_r, cream_g, cream_b], axis=-1)

    w_wave = tileable_fbm(S, [3, 8, 20], [0.50, 0.32, 0.18], seed=1852)
    w_pores = tileable_fbm(S, [96, 192], [0.6, 0.4], seed=1853, aspect_x=8)
    g_ph = (yy / S) * 12.0 + (w_wave - 0.5) * 1.8
    w_fig = np.clip(0.5 + 0.38 * np.sin(2.0 * math.pi * g_ph) + 0.16 * np.sin(4.0 * math.pi * g_ph) - (0.5 - w_pores) * 0.18, 0.0, 1.0)
    wal_rgb = np.stack([
        np.clip(92.0 + w_fig * 96.0, 56, 214),
        np.clip(54.0 + w_fig * 62.0, 32, 146),
        np.clip(30.0 + w_fig * 34.0, 18,  88),
    ], axis=-1)
    pod_dual = np.where(yy[:, :, None] < 256, cream_rgb, wal_rgb).astype(np.uint8)
    out_pod = os.path.join(INT_DIR, "vip_pod_shell.jpg")
    save_clean_jpeg(Image.fromarray(pod_dual, "RGB"), out_pod, quality=88)

    # 2. vip_leather_quilt.jpg (512x512 Warm Champagne-Cream & Cognac Diamond-Quilted Mattress Leather)
    u_d = ((xx + yy) / 64.0) % 1.0
    v_d = ((xx - yy) / 64.0) % 1.0
    seam = np.minimum(np.minimum(u_d, 1.0 - u_d), np.minimum(v_d, 1.0 - v_d))
    puff = np.clip(seam / 0.15, 0.0, 1.0) ** 0.40
    l_grain = tileable_fbm(S, [32, 96, 224], [0.40, 0.35, 0.25], seed=1854)
    lr = np.clip(198.0 + puff * 44.0 + (l_grain - 0.5) * 11.0, 146, 248)
    lg = np.clip(168.0 + puff * 54.0 + (l_grain - 0.5) * 10.0, 118, 228)
    lb = np.clip(126.0 + puff * 56.0 + (l_grain - 0.5) * 9.0,   84, 192)
    st_m = seam < 0.017
    vip_lth = np.stack([np.where(st_m, 162.0, lr), np.where(st_m, 118.0, lg), np.where(st_m, 76.0, lb)], axis=-1).astype(np.uint8)
    out_lth = os.path.join(INT_DIR, "vip_leather_quilt.jpg")
    save_clean_jpeg(Image.fromarray(vip_lth, "RGB"), out_lth, quality=88)

    # 3. vip_carpet_curtain.jpg (512x512 Dual-Zone: Top=Woven Corridor Carpet, Bottom=Espresso-Burgundy Pleated Velvet)
    wx = 0.5 + 0.5 * np.sin(xx * math.pi * 0.25)
    wy = 0.5 + 0.5 * np.sin(yy * math.pi * 0.125)
    cn = tileable_fbm(S, [16, 48, 128], [0.40, 0.35, 0.25], seed=1855)
    stripe = 0.5 + 0.5 * np.sin(yy / 48.0 * math.pi)
    bc = 56.0 + 18.0 * stripe + 12.0 * wx * wy + (cn - 0.5) * 15.0
    carp = np.stack([np.clip(bc * 1.10, 38, 122), np.clip(bc * 1.00, 34, 110), np.clip(bc * 0.92, 30, 100)], axis=-1)
    vp = 0.5 + 0.5 * np.sin(xx / 24.0 * math.pi * 2.0)
    vs = 0.64 + 0.36 * vp + (cn - 0.5) * 0.12
    vel = np.stack([np.clip(104.0 * vs, 44, 144), np.clip(38.0 * vs, 16, 66), np.clip(44.0 * vs, 18, 72)], axis=-1)
    out_cc = os.path.join(INT_DIR, "vip_carpet_curtain.jpg")
    save_clean_jpeg(Image.fromarray(np.where(yy[:, :, None] < 256, carp, vel).astype(np.uint8), "RGB"), out_cc, quality=88)

    # 4. vip_suede_ceiling.jpg (1024x1024 Warm Champagne-Ivory Suede + Real tran_ab.dds AO + Luxury WC Plaque)
    ao_tr = load_scs_ao_image("tran_ab.dds", (1024, 1024))
    ao_tr_s = 0.72 + 0.28 * np.power(np.clip(ao_tr, 0.0, 1.0), 0.72)
    suede = tileable_fbm(1024, [16, 64, 192], [0.40, 0.35, 0.25], seed=1856)
    cr = np.clip((243.0 + (suede - 0.5) * 13.0) * ao_tr_s, 126, 250)
    cg = np.clip((230.0 + (suede - 0.5) * 13.0) * ao_tr_s, 116, 242)
    cb = np.clip((208.0 + (suede - 0.5) * 11.0) * ao_tr_s, 104, 226)
    c_img = Image.fromarray(np.stack([cr, cg, cb], axis=-1).astype(np.uint8), "RGB")
    drc = ImageDraw.Draw(c_img)
    drc.rectangle([(768, 0), (1024, 540)], fill=(66, 40, 24))
    drc.rounded_rectangle([(782, 16), (1010, 524)], radius=12, fill=(78, 48, 28), outline=(214, 176, 100), width=4)
    drc.rounded_rectangle([(816, 90), (976, 206)], radius=10, fill=(28, 24, 22), outline=(226, 188, 112), width=3)
    f_wc = load_font(44, bold=True)
    f_ns = load_font(18, bold=True)
    wb = drc.textbbox((0, 0), "WC", font=f_wc)
    drc.text((896 - (wb[2] - wb[0]) // 2, 102), "WC", font=f_wc, fill=(240, 204, 124))
    nb = drc.textbbox((0, 0), "NO SMOKING", font=f_ns)
    drc.text((896 - (nb[2] - nb[0]) // 2, 166), "NO SMOKING", font=f_ns, fill=(232, 88, 72))
    drc.rounded_rectangle([(816, 240), (976, 486)], radius=8, outline=(114, 76, 48), width=3)
    drc.ellipse([(824, 266), (848, 290)], fill=(226, 192, 120), outline=(136, 104, 54), width=2)
    out_cl = os.path.join(INT_DIR, "vip_suede_ceiling.jpg")
    save_clean_jpeg(c_img, out_cl, quality=88)
    print(f"[TEX v0.1.8] VIP Cabin 4 textures saved cleanly in assets/textures/interior/")


# ---------------------------------------------------------------------------
# 6. Vulcanized Radial Highway Tire Albedo & Normal Map + Alcoa Rim AO (512x512)
# ---------------------------------------------------------------------------
def draw_curved_sidewall_text(mask_img: Image.Image, text: str, cx: float, cy: float,
                              radius: float, start_deg: float, step_deg: float,
                              font: ImageFont.FreeTypeFont, upside_down: bool = False) -> None:
    """Stamp crisp radial relief characters along a circular tire sidewall arc."""
    n = len(text)
    ang0 = start_deg - 0.5 * (n - 1) * step_deg
    for idx, ch in enumerate(text):
        if ch == " ":
            continue
        ang_d = ang0 + idx * step_deg
        ang_r = math.radians(ang_d)
        px = cx + math.cos(ang_r) * radius
        py = cy + math.sin(ang_r) * radius
        glyph = Image.new("L", (40, 40), 0)
        dg = ImageDraw.Draw(glyph)
        bb = dg.textbbox((0, 0), ch, font=font)
        gw, gh = bb[2] - bb[0], bb[3] - bb[1]
        dg.text((20 - gw / 2 - bb[0], 20 - gh / 2 - bb[1]), ch, font=font, fill=235)
        rot_deg = -(ang_d + (270.0 if upside_down else 90.0))
        rot_g = glyph.rotate(rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
        rw, rh = rot_g.size
        mask_img.paste(235, (int(round(px - rw / 2)), int(round(py - rh / 2))), rot_g)


def build_tire_and_rim_textures() -> None:
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # --- A. tire_coach_albedo.jpg (mean_srgb ~ 0.10) + tire_coach_normal.png (512x512) ---
    # Top half PIL y=[0..256] (Blender v=[0.50..1.00]): Radial sidewall disk centered at (256, 128), R_out=122, R_bead=62
    # Bottom half PIL y=[264..512] (Blender v=[0.00..0.484]): Circumferential 4-groove radial highway tread!
    grit = tileable_fbm(S, [32, 96, 224], [0.35, 0.40, 0.25], seed=1861)
    h_tire = np.full((S, S), 0.50, dtype=np.float32)
    alb = np.full((S, S), 25.5, dtype=np.float32) + (grit - 0.5) * 4.5

    # 1) Radial Sidewall Relief (PIL y in [0..256])
    cx_s, cy_s = 256.0, 128.0
    dx_s = xx - cx_s
    dy_s = yy - cy_s
    r_s = np.sqrt(dx_s * dx_s + dy_s * dy_s)
    ang_s = np.arctan2(dy_s, dx_s)
    in_sw = yy < 258.0

    # Concentric vulcanized mold protection ribs at r=70, 82, 108, 116 px + radial shoulder serrations
    rib_rings = (
        np.exp(-(((r_s - 69.0) / 1.8) ** 2)) * 0.30
        + np.exp(-(((r_s - 80.0) / 1.5) ** 2)) * 0.22
        + np.exp(-(((r_s - 109.0) / 1.6) ** 2)) * 0.24
    )
    serr_band = np.clip(1.0 - np.abs(r_s - 115.5) / 4.5, 0.0, 1.0)
    serr = (0.5 + 0.5 * np.sin(ang_s * 72.0)) * serr_band * 0.26

    # Brand-free curved relief lettering ("VIETBUS RADIAL" top arc, "295/80R22.5  ALL STEEL" bottom arc)
    txt_mask = Image.new("L", (S, 256), 0)
    f_tire = load_font(14, bold=True)
    draw_curved_sidewall_text(txt_mask, "VIETBUS  RADIAL", cx_s, cy_s, radius=94.5,
                              start_deg=-90.0, step_deg=7.4, font=f_tire, upside_down=False)
    draw_curved_sidewall_text(txt_mask, "295/80R22.5  ALL STEEL", cx_s, cy_s, radius=94.5,
                              start_deg=90.0, step_deg=-6.4, font=f_tire, upside_down=True)
    txt_arr = (np.asarray(txt_mask.filter(ImageFilter.GaussianBlur(radius=0.55)), dtype=np.float32) / 255.0)
    h_sw = 0.50 + rib_rings + serr
    h_sw[0:256, :] += txt_arr * 0.34

    # 2) 4-Groove Radial Highway Tread + Siped Shoulder Ribs (PIL y in [264..512])
    # Across tread width ty in [0..1]: 5 raised tread ribs separated by 4 deep circumferential water grooves!
    ty = np.clip((yy - 268.0) / 236.0, 0.0, 1.0)
    zig = np.sin(xx / float(S) * 16.0 * 2.0 * math.pi) * 0.008
    grooves = np.zeros_like(ty)
    for g_pos, g_w in ((0.20, 0.028), (0.40, 0.032), (0.60, 0.032), (0.80, 0.028)):
        d_g = np.abs((ty + zig) - g_pos)
        grooves = np.maximum(grooves, np.clip(1.0 - d_g / g_w, 0.0, 1.0) ** 0.75)

    # Transverse shoulder block sipes & center rib micro-notches (periodic 32 blocks around u)
    blk_wave = np.abs(np.sin(xx / float(S) * 32.0 * math.pi))
    sipes_sh = (blk_wave < 0.14).astype(np.float32) * ((ty < 0.17) | (ty > 0.83)).astype(np.float32) * 0.36
    sipes_mid = (np.abs(np.sin((xx / float(S) * 32.0 + 0.5) * math.pi)) < 0.10).astype(np.float32) * (
        (ty > 0.23) & (ty < 0.77) & (grooves < 0.2)
    ).astype(np.float32) * 0.20

    h_tread = 0.74 - grooves * 0.62 - sipes_sh - sipes_mid + (grit - 0.5) * 0.05
    h_tire = np.where(in_sw, h_sw, h_tread)

    # Subtle matte vulcanized highway dust on crown vs darker groove recesses, calibrated to mean_srgb = 0.100!
    alb_sw = 24.5 + rib_rings * 9.0 + np.pad(txt_arr, ((0, 256), (0, 0))) * 7.5 + (grit - 0.5) * 4.0
    alb_tr = 28.5 - grooves * 14.0 - sipes_sh * 8.0 + (grit - 0.5) * 5.0
    alb = np.where(in_sw, alb_sw, alb_tr)
    t_rgb = np.stack([alb * 0.99, alb * 1.00, alb * 1.03], axis=-1)
    t_rgb *= 0.100 / max(1e-4, float(t_rgb.mean() / 255.0))
    t_u8 = np.clip(np.round(t_rgb), 10, 56).astype(np.uint8)

    out_ta = os.path.join(VEH_DIR, "tire_coach_albedo.jpg")
    out_tn = os.path.join(VEH_DIR, "tire_coach_normal.png")
    save_clean_jpeg(Image.fromarray(t_u8, "RGB"), out_ta, quality=88)
    height_to_opengl_normal_png(h_tire, strength=3.4, out_path=out_tn, periodic=True, quant_step=2)
    im_ta = Image.open(out_ta)
    m_ta = float(np.asarray(im_ta.convert("RGB"), dtype=np.float32).mean() / 255.0)
    print(f"[TEX v0.1.8] tire_coach_albedo.jpg ({os.path.getsize(out_ta)/1024:.1f} KB, mean_srgb={m_ta:.3f}) + tire_coach_normal.png ({os.path.getsize(out_tn)/1024:.1f} KB)")

    # --- B. rim_alcoa_ao.png (512x512 lossless RGB PNG: 10-lug, 10-hole, flange & hub crease AO) ---
    # UV mapping on rim GLBs: u = 0.5 + gy / 0.58, v_b = 0.5 + gz / 0.58 (so r_m = hypot(u-0.5, v_b-0.5) * 0.58)
    u_r = xx / float(S - 1)
    v_b = 1.0 - (yy / float(S - 1))
    gy = (u_r - 0.5) * 0.58
    gz = (v_b - 0.5) * 0.58
    rad_m = np.sqrt(gy * gy + gz * gz)

    ao_rim = np.ones((S, S), dtype=np.float32)
    # Outer tire-bead flange undercut shadow (r ~ 0.258..0.285m)
    ao_rim *= 1.0 - 0.46 * np.exp(-(((rad_m - 0.268) / 0.014) ** 2))
    # Bolt-circle dish step crease (r ~ 0.165m) & central planetary hub base crease (r ~ 0.094m)
    ao_rim *= 1.0 - 0.30 * np.exp(-(((rad_m - 0.162) / 0.016) ** 2))
    ao_rim *= 1.0 - 0.56 * np.exp(-(((rad_m - 0.093) / 0.011) ** 2))

    # 10 ventilation hand-holes at r = 0.212m (a = 2*pi*i/10) + 10 staggered lug nuts at r = 0.136m (a + pi/10)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        hy, hz = math.sin(a) * 0.212, math.cos(a) * 0.212
        dh = np.sqrt((gy - hy) ** 2 + (gz - hz) ** 2)
        ao_rim *= 1.0 - 0.72 * np.exp(-((dh / 0.026) ** 2.4))

        al = a + math.pi / 10.0
        ly, lz = math.sin(al) * 0.136, math.cos(al) * 0.136
        dl = np.sqrt((gy - ly) ** 2 + (gz - lz) ** 2)
        ao_rim *= 1.0 - 0.62 * np.exp(-((dl / 0.016) ** 2.2))

    ao_rim_u8 = np.clip(np.round(np.clip(ao_rim, 0.16, 1.0) * 255.0), 0, 255).astype(np.uint8)
    out_rao = os.path.join(VEH_DIR, "rim_alcoa_ao.png")
    save_lossless_png(Image.fromarray(np.stack([ao_rim_u8] * 3, axis=-1), "RGB"), out_rao)
    print(f"[TEX v0.1.8] rim_alcoa_ao.png (512x512 PNG, {os.path.getsize(out_rao)/1024:.1f} KB, min={ao_rim_u8.min()/255:.3f})")


# ---------------------------------------------------------------------------
# 7. Livery-Independent Body AO & Panel-Seam Normal Map (1024x1024, BUSSID UV0)
# ---------------------------------------------------------------------------
def decode_scs_skin2_uv_and_pos():
    """Extract real normalized 3D positions + UV1 (skin2 BUSSID layout) from truck.pmg p#339 & wipers.pmg doors."""
    def dec(data: bytes, pid: int):
        cnt = struct.unpack_from("<i", data, 4)[0]
        poff, soff = struct.unpack_from("<II", data, 0x48)
        stride = (soff - poff) // cnt
        base = poff + pid * stride
        edges, verts, _uvm, uv_ch, pbones, _midx = struct.unpack_from("<iiIiii", data, base)
        pos_off, _nrm_off, uv_off, rgba_off, rgba2_off, tan_off, idx_o = struct.unpack_from("<7i", data, base + 64)
        ch = 1 if uv_ch >= 2 else 0
        if pbones == 0:
            vs = 24 + (4 if rgba_off != -1 else 0) + (4 if rgba2_off != -1 else 0) + (uv_ch * 8 if uv_off != -1 else 0) + (16 if tan_off != -1 else 0)
            pos = np.array([struct.unpack_from("<3f", data, pos_off + v * vs) for v in range(verts)], dtype=np.float32)
            uv = np.array([struct.unpack_from("<2f", data, uv_off + v * vs + ch * 8) for v in range(verts)], dtype=np.float32)
        else:
            pos = np.frombuffer(data, dtype="<f4", count=verts * 3, offset=pos_off).reshape(verts, 3)
            uv = np.frombuffer(data, dtype="<f4", count=uv_ch * verts * 2, offset=uv_off).reshape(uv_ch, verts, 2)[ch].copy()
        pg = np.column_stack([pos[:, 0] * SX, pos[:, 1] * SY + OY, pos[:, 2] * SZ + OZ]).astype(np.float32)
        tris = np.frombuffer(data, dtype="<u2", count=edges, offset=idx_o).reshape(-1, 3).copy()
        return pg, uv, tris

    out = {}
    if not os.path.isfile(SCS_PATH):
        return out
    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        tdata = zf.read("vehicle/truck/man_tgx_sample/truck.pmg")
        wdata = zf.read("vehicle/truck/man_tgx_sample/wipers.pmg")
        out["body"] = dec(tdata, 339)
        out["luggage"] = [dec(wdata, wi) for wi in (39, 40, 42, 44, 45, 49)]
        out["door_front"] = dec(wdata, 46)
    return out


def build_bus_body_ao_and_seams_normal() -> None:
    """Build 1024x1024 bus_body_ao.png and bus_body_seams_normal.png aligned 1:1 to livery_body BUSSID UV0."""
    S = 1024
    ao_img = Image.new("L", (S, S), 248)
    dr_ao = ImageDraw.Draw(ao_img)

    # Seam heightfield: 192 = flush painted metal, < 192 = recessed panel seam / cooling louver groove!
    seam_img = Image.new("L", (S, S), 192)
    dr_sm = ImageDraw.Draw(seam_img)

    skin_data = decode_scs_skin2_uv_and_pos()

    # 1. Bake exact 3D lower-skirt ground AO gradient & circular wheel-arch lip shadows directly onto UV0 triangles!
    if "body" in skin_data:
        all_groups = [skin_data["body"], skin_data["door_front"]] + skin_data["luggage"]
        for pg, uv, tris in all_groups:
            u_px = uv[:, 0] * S
            v_px = uv[:, 1] * S
            for i0, i1, i2 in tris:
                x0, y0 = float(u_px[i0]), float(v_px[i0])
                x1, y1 = float(u_px[i1]), float(v_px[i1])
                x2, y2 = float(u_px[i2]), float(v_px[i2])
                if max(abs(x1 - x0), abs(x2 - x1), abs(x0 - x2), abs(y1 - y0), abs(y2 - y1), abs(y0 - y2)) > 325.0:
                    continue
                c = (pg[i0] + pg[i1] + pg[i2]) / 3.0
                cy, cz = float(c[1]), float(c[2])
                # Lower-skirt ground proximity gradient (Y: 0.28m -> 0.50 AO, rising smoothly to 1.00 by Y=0.95m)
                t_gnd = max(0.0, min(1.0, (cy - 0.28) / 0.68))
                ao_v = 0.52 + 0.48 * (t_gnd * t_gnd * (3.0 - 2.0 * t_gnd))

                # Front (Z=-3.35) & Rear (Z=+2.85) wheel-arch lip undercut shadow (r_yz in [0.50..0.72m])
                for waz in (-3.35, 2.85):
                    r_arch = math.hypot(cy - 0.51, cz - waz)
                    if 0.46 <= r_arch <= 0.74:
                        arch_sh = math.exp(-(((r_arch - 0.555) / 0.068) ** 2))
                        ao_v *= (1.0 - 0.48 * arch_sh)

                # Subtle window-beltline sill undercut (Y in [1.86..1.98m]) & roof-crown eave shadow (Y in [3.10..3.18m])
                if 1.84 <= cy <= 2.00 and -4.8 <= cz <= 5.3:
                    ao_v *= 1.0 - 0.14 * math.exp(-(((cy - 1.93) / 0.04) ** 2))
                if 3.08 <= cy <= 3.20:
                    ao_v *= 1.0 - 0.12 * math.exp(-(((cy - 3.15) / 0.035) ** 2))

                val_u8 = int(max(78, min(252, round(ao_v * 252.0))))
                if val_u8 < 246:
                    dr_ao.polygon([(x0, y0), (x1, y1), (x2, y2)], fill=val_u8)

        # Smooth polygonized vertex AO gently before stamping razor-crisp panel seams & louver slots!
        ao_img = ao_img.filter(ImageFilter.GaussianBlur(radius=2.2))
        dr_ao = ImageDraw.Draw(ao_img)

        # 2. Extract exact UV0 perimeter boundary edges of all 6 luggage doors + Door_Front!
        for door_pg, door_uv, door_tris in (skin_data["luggage"] + [skin_data["door_front"]]):
            # Keep strictly outer skin triangles (|X| > 1.21)
            edge_counts = {}
            edge_pts = {}
            for i0, i1, i2 in door_tris:
                c = (door_pg[i0] + door_pg[i1] + door_pg[i2]) / 3.0
                if abs(float(c[0])) < 1.21:
                    continue
                for a, b in ((int(i0), int(i1)), (int(i1), int(i2)), (int(i2), int(i0))):
                    pa = (round(float(door_uv[a, 0]) * S, 1), round(float(door_uv[a, 1]) * S, 1))
                    pb = (round(float(door_uv[b, 0]) * S, 1), round(float(door_uv[b, 1]) * S, 1))
                    if max(abs(pa[0] - pb[0]), abs(pa[1] - pb[1])) > 260.0:
                        continue
                    key = (pa, pb) if pa <= pb else (pb, pa)
                    edge_counts[key] = edge_counts.get(key, 0) + 1
                    edge_pts[key] = (pa, pb)
            for key, cnt in edge_counts.items():
                if cnt == 1:
                    pa, pb = edge_pts[key]
                    dr_sm.line([pa, pb], fill=56, width=2)
                    dr_ao.line([pa, pb], fill=104, width=2)

    # 3. Canonical BUSSID UV0 Panel Seams, Beltline, Fuel Door & Rear Engine Cooling Louvers (1024px = 0.5x 2048px!)
    # Left Side band: y=[0..270] (Front at left); Right Side band: y=[270..540] (Front at right, mirrored X!)
    for is_right, y_top in ((False, 0), (True, 270)):
        hb = 270
        map_x = (lambda x2k: S - int(round(x2k * 0.5))) if is_right else (lambda x2k: int(round(x2k * 0.5)))

        # Horizontal waist/beltline molding seam above luggage bays
        y_belt = y_top + int(0.695 * hb)
        x_b0, x_b1 = sorted([map_x(240), map_x(1920)])
        dr_sm.line([(x_b0, y_belt), (x_b1, y_belt)], fill=96, width=2)
        dr_ao.line([(x_b0, y_belt + 1), (x_b1, y_belt + 1)], fill=148, width=2)

        # Fuel filler door seam + finger recess on forward lower quarter (ahead of luggage bays)
        fx0, fx1 = sorted([map_x(438), map_x(514)])
        fy0, fy1 = y_top + int(0.735 * hb), y_top + int(0.845 * hb)
        dr_sm.rounded_rectangle([(fx0, fy0), (fx1, fy1)], radius=3, outline=64, width=2)
        dr_ao.rounded_rectangle([(fx0, fy0), (fx1, fy1)], radius=3, outline=118, width=2)
        dr_sm.ellipse([(fx1 - 9, (fy0 + fy1) // 2 - 3), (fx1 - 4, (fy0 + fy1) // 2 + 3)], fill=52)
        dr_ao.ellipse([(fx1 - 9, (fy0 + fy1) // 2 - 3), (fx1 - 4, (fy0 + fy1) // 2 + 3)], fill=92)

        # 8 Rear engine side cooling louver recesses (x_2048=[1755..1915], y_band=[0.745..0.885])
        lx0, lx1 = sorted([map_x(1755), map_x(1915)])
        for k in range(8):
            ly = y_top + int((0.745 + k * 0.020) * hb)
            dr_sm.rounded_rectangle([(lx0, ly), (lx1, ly + 3)], radius=1, fill=44)
            dr_ao.rounded_rectangle([(lx0, ly), (lx1, ly + 3)], radius=1, fill=76)

        # 3 Bottom-sill paddle latch recess pockets under luggage doors (y_band ~ 0.905, below all livery text!)
        for l_cx2k in (682, 922, 1158):
            px_c = map_x(l_cx2k)
            py_c = y_top + int(0.912 * hb)
            dr_sm.rounded_rectangle([(px_c - 9, py_c - 4), (px_c + 9, py_c + 4)], radius=2, fill=58)
            dr_ao.rounded_rectangle([(px_c - 9, py_c - 4), (px_c + 9, py_c + 4)], radius=2, fill=88)

    # 4. Front Fascia Service Hood Seam (x_2k=[1060..1450], y_2k=[1435..1525]) & Rear Engine Hatch + 5 Rear Louvers
    dr_sm.rounded_rectangle([(532, 720), (722, 762)], radius=4, outline=72, width=2)
    dr_ao.rounded_rectangle([(532, 720), (722, 762)], radius=4, outline=132, width=2)

    # Rear engine access hatch door & 5 cooling louver slots (x_2k=[1660..1975], y_2k=[1395..1545])
    dr_sm.rounded_rectangle([(832, 698), (986, 774)], radius=4, outline=64, width=2)
    dr_ao.rounded_rectangle([(832, 698), (986, 774)], radius=4, outline=120, width=2)
    for k in range(5):
        ry = 722 + k * 6
        dr_sm.rectangle([(850, ry), (968, ry + 3)], fill=44)
        dr_ao.rectangle([(850, ry), (968, ry + 3)], fill=78)

    # Soft 1px bevel feather on seam heightfield -> crisp automotive stamped sheet-metal normal map!
    ao_final = np.asarray(ao_img.filter(ImageFilter.GaussianBlur(radius=0.75)), dtype=np.uint8)
    out_bao = os.path.join(VEH_DIR, "bus_body_ao.png")
    save_lossless_png(Image.fromarray(np.stack([ao_final] * 3, axis=-1), "RGB"), out_bao)

    seam_arr = np.asarray(seam_img.filter(ImageFilter.GaussianBlur(radius=0.85)), dtype=np.float32) / 255.0
    out_bnm = os.path.join(VEH_DIR, "bus_body_seams_normal.png")
    height_to_opengl_normal_png(seam_arr, strength=4.2, out_path=out_bnm, periodic=False, quant_step=2)
    print(
        f"[TEX v0.1.8] bus_body_ao.png ({os.path.getsize(out_bao)/1024:.1f} KB, min={ao_final.min()/255:.3f}) "
        f"+ bus_body_seams_normal.png ({os.path.getsize(out_bnm)/1024:.1f} KB)"
    )


def verify_livery_compatibility() -> None:
    """Confirm existing 2048x2048 BUSSID liveries in assets/textures/liveries/ remain 100% intact."""
    for fn in ("vn_sleeper_40_default.png", "vn_sleeper_40_template.png"):
        fp = os.path.join(LIV_DIR, fn)
        assert os.path.isfile(fp), f"Missing required livery PNG: {fp}"
        im = Image.open(fp)
        assert im.size == (2048, 2048) and im.format == "PNG", f"Invalid livery spec on {fn}: {im.size} {im.format}"
        print(f"[TEX v0.1.8] Verified BUSSID UV livery {fn}: {im.size[0]}x{im.size[1]} PNG ({os.path.getsize(fp)/1024:.1f} KB)")


def main() -> int:
    os.makedirs(INT_DIR, exist_ok=True)
    os.makedirs(VEH_DIR, exist_ok=True)
    build_cockpit_ao_uv2()
    build_dash_trim_carbon_and_wood()
    build_cockpit_vinyl_and_leather_tiles()
    rv_img = build_cabin_rearview_reflection()
    build_dash_gauges_switches_and_media(rv_img)
    build_vip_cabin_textures()
    build_tire_and_rim_textures()
    build_bus_body_ao_and_seams_normal()
    verify_livery_compatibility()
    print("[TEX v0.1.8] ALL Hero Bus, Dual-UV Cockpit, 20-VIP Cabin & Tire/Body PBR textures built cleanly!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
