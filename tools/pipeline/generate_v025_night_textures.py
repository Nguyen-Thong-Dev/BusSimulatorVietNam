#!/usr/bin/env python3
"""Generate square PoT Forward-Mobile-safe streetlamp road glow texture for v0.2.5:
  - assets/textures/world/lamp_road_glow.png (128x128 RGBA)
"""

import os
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def build_lamp_road_glow(size: int) -> Image.Image:
    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xs + 0.5) / size * 2.0 - 1.0
    v = (ys + 0.5) / size * 2.0 - 1.0
    r_core = np.sqrt((u * 1.05) ** 2 + (v * 0.92) ** 2)
    r_edge = np.sqrt(u * u + v * v)
    edge_fade = 1.0 - _smoothstep(0.62, 0.96, r_edge)
    core = np.exp(-(r_core * r_core) * 3.8)
    halo = np.exp(-(r_core * r_core) * 1.35) * 0.42
    lum = np.clip((core * 0.85 + halo) * edge_fade, 0.0, 1.0)

    r_ch = np.clip(lum * 1.00, 0.0, 1.0)
    g_ch = np.clip(lum * (0.72 + 0.16 * core), 0.0, 1.0)
    b_ch = np.clip(lum * (0.38 + 0.24 * core), 0.0, 1.0)
    a_ch = np.clip(lum, 0.0, 1.0)

    rgba = np.stack([r_ch, g_ch, b_ch, a_ch], axis=-1)
    img_u8 = np.clip(np.round(rgba * 255.0), 0, 255).astype(np.uint8)
    return Image.fromarray(img_u8, mode="RGBA")


def main() -> None:
    world_dir = os.path.join(REPO_ROOT, "assets", "textures", "world")
    os.makedirs(world_dir, exist_ok=True)
    p_glow = os.path.join(world_dir, "lamp_road_glow.png")
    build_lamp_road_glow(128).save(p_glow, optimize=True)
    im = Image.open(p_glow)
    print(f"[OK] {os.path.relpath(p_glow, REPO_ROOT)} | {im.size[0]}x{im.size[1]} {im.mode} | {os.path.getsize(p_glow):,} B")


if __name__ == "__main__":
    main()
