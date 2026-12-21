#!/usr/bin/env python3
"""Reproducible Generator for v0.1.6 Mobihome 20-VIP Baked-AO Interior Dash Trim Textures.

Outputs into assets/textures/interior/ (strictly leaving assets/models/buses/staging/ untouched):
  - mobihome_dash_trim_wood.jpg   (1024x1024 ICC-free baseline JPEG copied directly from staging Round 4 walnut AO)
  - mobihome_dash_trim_carbon.jpg (1024x1024 ICC-free baseline JPEG, 2x2 twill carbon weave + real int_ab.dds AO,
                                   calibrated to mean_srgb in [0.34..0.41] per BUG-V015-001 readability gate)
"""

import io
import math
import os
import shutil
import zipfile
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCS_PATH = os.environ.get(
    "BSVN_SCS_PATH",
    r"c:\Users\Administrator\Downloads\ThacoMobihome2018_20_gi_____ng\ThacoMobihome2018 20 giường.scs",
)
STAGING_WALNUT = os.path.join(REPO_ROOT, "assets", "models", "buses", "staging", "mobihome_cockpit_walnut_ao.jpg")
INT_TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures", "interior")
OUT_WOOD = os.path.join(INT_TEX_DIR, "mobihome_dash_trim_wood.jpg")
OUT_CARBON = os.path.join(INT_TEX_DIR, "mobihome_dash_trim_carbon.jpg")


def save_clean_jpeg(img: Image.Image, path: str, quality: int = 88) -> None:
    rgb = img.convert("RGB")
    rgb.save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def load_scs_ao_map(suffix: str, target_size: int = 1024) -> np.ndarray:
    """Load real baked AO DDS map from the ETS2 SCS archive (fallback smooth neutral if unavailable)."""
    if not os.path.isfile(SCS_PATH):
        return np.full((target_size, target_size), 0.85, dtype=np.float32)
    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        matches = [n for n in zf.namelist() if n.lower().endswith(suffix.lower())]
        if not matches:
            return np.full((target_size, target_size), 0.85, dtype=np.float32)
        pick = sorted(matches, key=lambda s: ("interior" not in s.lower(), len(s)))[0]
        im = Image.open(io.BytesIO(zf.read(pick))).convert("L").resize(
            (target_size, target_size), Image.Resampling.LANCZOS
        )
        return np.asarray(im, dtype=np.float32) / 255.0


def make_twill_carbon_rgb(size: int = 1024, cell_px: int = 2) -> np.ndarray:
    """High-craft fine 2x2 diagonal twill automotive woven carbon fiber calibrated for Mobihome p#41 UV density."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    ix = np.floor(xx / cell_px).astype(np.int32)
    iy = np.floor(yy / cell_px).astype(np.int32)
    fx = (xx % cell_px) / float(cell_px)
    fy = (yy % cell_px) / float(cell_px)

    # Diagonal 2-over-2 twill phase in {0,1,2,3}
    phase = (ix + iy) % 4
    is_warp = (phase < 2)

    # Crisp fine-woven diagonal contrast between metallic graphite warp & deep slate weft
    warp_hl = 0.55 + 0.45 * np.sin((fx + 0.25) * math.pi)
    weft_hl = 0.55 + 0.45 * np.sin((fy + 0.25) * math.pi)
    lum = np.where(
        is_warp,
        88.0 + 46.0 * warp_hl,
        52.0 + 26.0 * weft_hl,
    )

    # Subtle diagonal specular clearcoat sheen variation across the dash atlas
    sheen = 1.0 + 0.05 * np.sin((xx + yy) / 140.0 * math.pi * 2.0)
    lum = lum * sheen

    # Cool automotive titanium-carbon clearcoat hue
    r = np.clip(lum * 0.95, 38, 176)
    g = np.clip(lum * 0.99, 40, 182)
    b = np.clip(lum * 1.06, 44, 194)
    return np.stack([r, g, b], axis=-1).astype(np.float32)


def main() -> int:
    os.makedirs(INT_TEX_DIR, exist_ok=True)
    if not os.path.isfile(STAGING_WALNUT):
        raise FileNotFoundError(f"Missing preserved staging walnut texture: {STAGING_WALNUT}")

    # 1. Copy exact approved Round 4 dark walnut baked-AO texture -> production interior trim slot
    shutil.copy2(STAGING_WALNUT, OUT_WOOD)
    im_w = Image.open(OUT_WOOD)
    mean_w = float(np.asarray(im_w.convert("RGB"), dtype=np.float32).mean() / 255.0)
    print(f"[TRIM] Copied {OUT_WOOD} ({im_w.size[0]}x{im_w.size[1]} {im_w.format}, {os.path.getsize(OUT_WOOD)/1024:.1f} KB, mean_srgb={mean_w:.3f})")

    # 2. Generate matching 1024x1024 fine 2x2 twill automotive Carbon Fiber + real int_ab.dds AO!
    ao_int = load_scs_ao_map("int_ab.dds", 1024)
    ao_soft = 0.60 + 0.40 * np.power(ao_int, 0.72)
    carbon_raw = make_twill_carbon_rgb(1024, cell_px=2)
    comp = carbon_raw * ao_soft[:, :, None]

    # Calibrate mean_srgb cleanly to ~0.382 (inside [0.32..0.44] BUG-V015-001/BUG-V016-003 readability band!)
    cur_mean = float(comp.mean() / 255.0)
    target_mean = 0.382
    comp = np.clip(comp * (target_mean / max(1e-4, cur_mean)), 54, 214).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(comp, "RGB"), OUT_CARBON, quality=88)

    im_c = Image.open(OUT_CARBON)
    mean_c = float(np.asarray(im_c.convert("RGB"), dtype=np.float32).mean() / 255.0)
    has_icc = "icc_profile" in im_c.info
    is_prog = bool(im_c.info.get("progressive", False))
    print(f"[TRIM] Saved  {OUT_CARBON} ({im_c.size[0]}x{im_c.size[1]} {im_c.format}, {os.path.getsize(OUT_CARBON)/1024:.1f} KB, mean_srgb={mean_c:.3f}, icc={has_icc}, prog={is_prog})")
    assert 0.32 <= mean_c <= 0.44, f"Carbon mean_srgb out of [0.32..0.44]: {mean_c:.3f}"
    assert not has_icc and not is_prog, "Carbon JPEG must be ICC-free baseline!"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
