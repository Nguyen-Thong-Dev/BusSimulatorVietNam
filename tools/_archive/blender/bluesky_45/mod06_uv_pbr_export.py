#!/usr/bin/env python3
"""Module 6 (Final Chapter) for Bluesky 45-Seat Coach (`bluesky_45`):
  - BUSSID 2048x2048 Isotropic (140 px/m) Non-Overlapping Orthographic Livery UV
    Unwrap (`livery_body`) across Body_Chassis, Door_Front, LuggageDoor_L1..R3,
    Roof_AC_Pod, Rear Engine Louvers & Side Grille Louvers (ZERO mirrored text!).
  - Pure-NumPy (ZERO PIL!) Lossless Square Power-of-Two Texture Suite:
      1. vn_bluesky_45_template.png    (2048x2048 sRGB BUSSID template w/ real UV wireframe)
      2. vn_bluesky_45_default.png     (2048x2048 sRGB original ADR-0006 VIETBUS SKY 45 livery)
      3. vn_bluesky_45_body_ao.png     (1024x1024 Non-Color livery-independent body AO)
      4. vn_bluesky_45_seams_normal.png(1024x1024 Non-Color panel shutlines & creases)
      5. bluesky_tire_albedo.png       (512x512 sRGB 4-groove radial tire + sidewall text)
      6. bluesky_tire_normal.png       (512x512 Non-Color radial tread & sidewall relief)
      7. bluesky_vinyl_normal.png      (512x512 Non-Color automotive micro-grain dash/wheel leather)
      8. bluesky_cabin_fabrics_1024.png(1024x1024 sRGB consolidated 4-quadrant interior atlas)
      9. bluesky_cockpit_ui_atlas_1024.png & bluesky_cockpit_ui_emissive_1024.png
         (1024x1024 sRGB consolidated gauges + 7" media + wheel pods + 8 switches +
          mini-AC + VN yellow plates 51B-450.26 [non-emissive!] + 24" TV + 3 cabin LEDs)
  - Mobile Material Consolidation: 24 -> 16 clean PBR materials (<= 16 hard cap),
    100% Square Power-of-Two textures (ETC2/ASTC VRAM safe per TECH_CONTRACTS §10).
  - Smart Static Mesh Merging: merges door-attached trims into Door_Front / LuggageDoor_*,
    merges static exterior trims/chassis/grilles/plates into Body_Chassis while strictly
    preserving Glass_Exterior, Emblems on Sockets, 40-seat + 14-curtain glTF instancing,
    and 100% of required Godot animated nodes & 11 Empty sockets.
  - Bakes WeightedNormal custom split normals directly onto each unique mesh data-block
    before export so glTF export preserves silky smooth shading AND true 40-seat instancing.
  - Saves pristine closed-doors `bluesky_45_final.blend`, exports Godot 4.7.2-ready
    `vn_bluesky_45.glb` (`export_yup=True`, `export_tangents=True`), runs full binary GLB
    JSON + real `import_scene.gltf` re-import verification, and renders 7 Cycles QA PNGs.

Strict Safety & QA Compliance:
  - NEVER calls bpy.ops.wm.read_factory_settings().
  - ZERO PIL/Pillow imports (pure NumPy + bpy.data.images).
  - ZERO Unicode emojis anywhere.
  - Budget: total rendered tris <= 49,800 (< 50,000), materials <= 16, GLB < 6.5 MB.
"""

import json
import math
import os
import shutil
import struct
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import blueprint as bp
import mod02_exterior_shell as m02
import mod04_cockpit_dash as m04

# ---------------------------------------------------------------------------
# Paths for Staging Export & Auxiliary PoT Textures
# ---------------------------------------------------------------------------
TIRE_ALBEDO_PNG = os.path.join(bp.TEXTURES_DIR, "bluesky_tire_albedo.png")
TIRE_NORMAL_PNG = os.path.join(bp.TEXTURES_DIR, "bluesky_tire_normal.png")
VINYL_NORMAL_PNG = os.path.join(bp.TEXTURES_DIR, "bluesky_vinyl_normal.png")
CABIN_FABRICS_PNG = os.path.join(bp.TEXTURES_DIR, "bluesky_cabin_fabrics_1024.png")
COCKPIT_UI_ALBEDO_PNG = os.path.join(bp.TEXTURES_DIR, "bluesky_cockpit_ui_atlas_1024.png")
COCKPIT_UI_EMISSIVE_PNG = os.path.join(bp.TEXTURES_DIR, "bluesky_cockpit_ui_emissive_1024.png")


# ---------------------------------------------------------------------------
# Pure-NumPy Lossless Image Save & Vector SDF Helpers (ZERO PIL!)
# ---------------------------------------------------------------------------
def _save_topdown_rgb_png(
    name: str,
    rgb_or_rgba_topdown: np.ndarray,
    filepath: str,
    colorspace: str = "sRGB",
    keep_packed: bool = True,
) -> bpy.types.Image:
    """Save a top-down (H, W, 3|4) float32 [0..1] array to lossless Square PoT RGB PNG.
    CRITICAL Blender 5.3 rule: set colorspace_settings.name BEFORE pixels.foreach_set!"""
    h, w, ch = rgb_or_rgba_topdown.shape
    assert h == w and (w & (w - 1)) == 0, f"Texture {name} must be Square PoT, got {w}x{h}"
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    if ch == 3:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(rgb_or_rgba_topdown, 0.0, 1.0)
    else:
        rgba = np.clip(rgb_or_rgba_topdown.astype(np.float32), 0.0, 1.0)
        rgba[:, :, 3] = 1.0
    bottom_up = np.ascontiguousarray(np.flipud(rgba), dtype=np.float32)

    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(bottom_up.ravel())
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    if keep_packed:
        img.pack()
        return img
    bpy.data.images.remove(img)
    return None


def _draw_sdf_line(img: np.ndarray, p0: tuple, p1: tuple, radius: float, color: tuple) -> None:
    """Fast anti-aliased line segment in top-down (H, W, 3) float32 image."""
    h, w, _ = img.shape
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    pad = int(math.ceil(radius + 2.0))
    ix0 = max(0, int(math.floor(min(x0, x1))) - pad)
    ix1 = min(w - 1, int(math.ceil(max(x0, x1))) + pad)
    iy0 = max(0, int(math.floor(min(y0, y1))) - pad)
    iy1 = min(h - 1, int(math.ceil(max(y0, y1))) + pad)
    if ix1 < ix0 or iy1 < iy0:
        return
    yy, xx = np.mgrid[iy0:iy1 + 1, ix0:ix1 + 1].astype(np.float32)
    vx, vy = x1 - x0, y1 - y0
    l2 = vx * vx + vy * vy
    if l2 < 1e-6:
        dist = np.sqrt((xx - x0) ** 2 + (yy - y0) ** 2)
    else:
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / l2, 0.0, 1.0)
        dist = np.sqrt((xx - (x0 + t * vx)) ** 2 + (yy - (y0 + t * vy)) ** 2)
    a_val = color[3] if len(color) > 3 else 1.0
    alpha = np.clip(0.55 + (radius - dist) * 1.15, 0.0, 1.0) * a_val
    sub = img[iy0:iy1 + 1, ix0:ix1 + 1]
    for c in range(3):
        sub[:, :, c] = sub[:, :, c] * (1.0 - alpha) + color[c] * alpha


def _draw_sdf_line_height(hmap: np.ndarray, p0: tuple, p1: tuple, radius: float, delta: float) -> None:
    """Carve or emboss a smooth anti-aliased stroke into a 2D float32 heightfield."""
    h, w = hmap.shape
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    pad = int(math.ceil(radius + 2.0))
    ix0 = max(0, int(math.floor(min(x0, x1))) - pad)
    ix1 = min(w - 1, int(math.ceil(max(x0, x1))) + pad)
    iy0 = max(0, int(math.floor(min(y0, y1))) - pad)
    iy1 = min(h - 1, int(math.ceil(max(y0, y1))) + pad)
    if ix1 < ix0 or iy1 < iy0:
        return
    yy, xx = np.mgrid[iy0:iy1 + 1, ix0:ix1 + 1].astype(np.float32)
    vx, vy = x1 - x0, y1 - y0
    l2 = vx * vx + vy * vy
    if l2 < 1e-6:
        dist = np.sqrt((xx - x0) ** 2 + (yy - y0) ** 2)
    else:
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / l2, 0.0, 1.0)
        dist = np.sqrt((xx - (x0 + t * vx)) ** 2 + (yy - (y0 + t * vy)) ** 2)
    profile = np.clip(1.0 - (dist / max(radius, 0.5)) ** 2, 0.0, 1.0)
    if delta < 0.0:
        hmap[iy0:iy1 + 1, ix0:ix1 + 1] = np.minimum(
            hmap[iy0:iy1 + 1, ix0:ix1 + 1], delta * profile
        )
    else:
        hmap[iy0:iy1 + 1, ix0:ix1 + 1] = np.maximum(
            hmap[iy0:iy1 + 1, ix0:ix1 + 1], delta * profile
        )


def _draw_rect3(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: tuple) -> None:
    h, w, _ = img.shape
    ix0, ix1 = max(0, int(x0)), min(w, int(x1))
    iy0, iy1 = max(0, int(y0)), min(h, int(y1))
    if ix1 <= ix0 or iy1 <= iy0:
        return
    a = color[3] if len(color) > 3 else 1.0
    sub = img[iy0:iy1, ix0:ix1]
    for c in range(3):
        sub[:, :, c] = sub[:, :, c] * (1.0 - a) + color[c] * a


def _draw_box_outline3(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, t: int, color: tuple) -> None:
    _draw_rect3(img, x0, y0, x1, y0 + t, color)
    _draw_rect3(img, x0, y1 - t, x1, y1, color)
    _draw_rect3(img, x0, y0, x0 + t, y1, color)
    _draw_rect3(img, x1 - t, y0, x1, y1, color)


# Complete crisp block-sans stroke dictionary (top-down [0..1] coords)
_FONT_GLYPHS = {
    "0": [((0.16, 0.06), (0.84, 0.06)), ((0.84, 0.06), (0.84, 0.94)), ((0.84, 0.94), (0.16, 0.94)), ((0.16, 0.94), (0.16, 0.06))],
    "1": [((0.54, 0.06), (0.54, 0.94)), ((0.28, 0.24), (0.54, 0.06)), ((0.26, 0.94), (0.82, 0.94))],
    "2": [((0.16, 0.16), (0.38, 0.06)), ((0.38, 0.06), (0.76, 0.06)), ((0.76, 0.06), (0.86, 0.26)), ((0.86, 0.26), (0.82, 0.44)), ((0.82, 0.44), (0.16, 0.94)), ((0.16, 0.94), (0.86, 0.94))],
    "3": [((0.16, 0.06), (0.84, 0.06)), ((0.84, 0.06), (0.84, 0.94)), ((0.28, 0.50), (0.84, 0.50)), ((0.16, 0.94), (0.84, 0.94))],
    "4": [((0.72, 0.94), (0.72, 0.06)), ((0.72, 0.06), (0.14, 0.62)), ((0.14, 0.62), (0.88, 0.62))],
    "5": [((0.84, 0.06), (0.18, 0.06)), ((0.18, 0.06), (0.18, 0.46)), ((0.18, 0.46), (0.76, 0.46)), ((0.76, 0.46), (0.86, 0.62)), ((0.86, 0.62), (0.86, 0.82)), ((0.86, 0.82), (0.72, 0.94)), ((0.72, 0.94), (0.16, 0.94))],
    "6": [((0.82, 0.06), (0.24, 0.06)), ((0.24, 0.06), (0.16, 0.30)), ((0.16, 0.30), (0.16, 0.94)), ((0.16, 0.94), (0.84, 0.94)), ((0.84, 0.94), (0.84, 0.50)), ((0.84, 0.50), (0.16, 0.50))],
    "7": [((0.14, 0.06), (0.88, 0.06)), ((0.88, 0.06), (0.42, 0.94))],
    "8": [((0.18, 0.06), (0.82, 0.06)), ((0.82, 0.06), (0.82, 0.94)), ((0.82, 0.94), (0.18, 0.94)), ((0.18, 0.94), (0.18, 0.06)), ((0.18, 0.50), (0.82, 0.50))],
    "9": [((0.84, 0.94), (0.84, 0.06)), ((0.84, 0.06), (0.16, 0.06)), ((0.16, 0.06), (0.16, 0.50)), ((0.16, 0.50), (0.84, 0.50)), ((0.18, 0.94), (0.84, 0.94))],
    "A": [((0.10, 0.94), (0.50, 0.06)), ((0.50, 0.06), (0.90, 0.94)), ((0.26, 0.64), (0.74, 0.64))],
    "B": [((0.16, 0.06), (0.16, 0.94)), ((0.16, 0.06), (0.72, 0.06)), ((0.72, 0.06), (0.84, 0.24)), ((0.84, 0.24), (0.72, 0.48)), ((0.16, 0.48), (0.76, 0.48)), ((0.76, 0.48), (0.86, 0.70)), ((0.86, 0.70), (0.74, 0.94)), ((0.74, 0.94), (0.16, 0.94))],
    "C": [((0.86, 0.16), (0.64, 0.06)), ((0.64, 0.06), (0.26, 0.06)), ((0.26, 0.06), (0.14, 0.30)), ((0.14, 0.30), (0.14, 0.70)), ((0.14, 0.70), (0.26, 0.94)), ((0.26, 0.94), (0.64, 0.94)), ((0.64, 0.94), (0.86, 0.84))],
    "D": [((0.16, 0.06), (0.16, 0.94)), ((0.16, 0.06), (0.66, 0.06)), ((0.66, 0.06), (0.86, 0.30)), ((0.86, 0.30), (0.86, 0.70)), ((0.86, 0.70), (0.66, 0.94)), ((0.66, 0.94), (0.16, 0.94))],
    "E": [((0.18, 0.06), (0.18, 0.94)), ((0.18, 0.06), (0.86, 0.06)), ((0.18, 0.50), (0.74, 0.50)), ((0.18, 0.94), (0.86, 0.94))],
    "F": [((0.18, 0.06), (0.18, 0.94)), ((0.18, 0.06), (0.86, 0.06)), ((0.18, 0.50), (0.74, 0.50))],
    "G": [((0.84, 0.14), (0.24, 0.06)), ((0.24, 0.06), (0.14, 0.30)), ((0.14, 0.30), (0.14, 0.70)), ((0.14, 0.70), (0.24, 0.94)), ((0.24, 0.94), (0.84, 0.94)), ((0.84, 0.94), (0.84, 0.52)), ((0.50, 0.52), (0.84, 0.52))],
    "H": [((0.16, 0.06), (0.16, 0.94)), ((0.84, 0.06), (0.84, 0.94)), ((0.16, 0.50), (0.84, 0.50))],
    "I": [((0.50, 0.06), (0.50, 0.94)), ((0.30, 0.06), (0.70, 0.06)), ((0.30, 0.94), (0.70, 0.94))],
    "K": [((0.18, 0.06), (0.18, 0.94)), ((0.84, 0.06), (0.22, 0.52)), ((0.36, 0.44), (0.86, 0.94))],
    "L": [((0.20, 0.06), (0.20, 0.94)), ((0.20, 0.94), (0.84, 0.94))],
    "M": [((0.12, 0.94), (0.12, 0.06)), ((0.12, 0.06), (0.50, 0.62)), ((0.50, 0.62), (0.88, 0.06)), ((0.88, 0.06), (0.88, 0.94))],
    "N": [((0.16, 0.94), (0.16, 0.06)), ((0.16, 0.06), (0.84, 0.94)), ((0.84, 0.94), (0.84, 0.06))],
    "O": [((0.26, 0.06), (0.74, 0.06)), ((0.74, 0.06), (0.86, 0.28)), ((0.86, 0.28), (0.86, 0.72)), ((0.86, 0.72), (0.74, 0.94)), ((0.74, 0.94), (0.26, 0.94)), ((0.26, 0.94), (0.14, 0.72)), ((0.14, 0.72), (0.14, 0.28)), ((0.14, 0.28), (0.26, 0.06))],
    "P": [((0.18, 0.06), (0.18, 0.94)), ((0.18, 0.06), (0.74, 0.06)), ((0.74, 0.06), (0.86, 0.24)), ((0.86, 0.24), (0.86, 0.40)), ((0.86, 0.40), (0.74, 0.54)), ((0.74, 0.54), (0.18, 0.54))],
    "R": [((0.18, 0.06), (0.18, 0.94)), ((0.18, 0.06), (0.74, 0.06)), ((0.74, 0.06), (0.84, 0.24)), ((0.84, 0.24), (0.74, 0.50)), ((0.74, 0.50), (0.18, 0.50)), ((0.48, 0.50), (0.86, 0.94))],
    "S": [((0.84, 0.14), (0.68, 0.06)), ((0.68, 0.06), (0.26, 0.06)), ((0.26, 0.06), (0.16, 0.24)), ((0.16, 0.24), (0.26, 0.46)), ((0.26, 0.46), (0.74, 0.54)), ((0.74, 0.54), (0.86, 0.74)), ((0.86, 0.74), (0.74, 0.94)), ((0.74, 0.94), (0.24, 0.94)), ((0.24, 0.94), (0.14, 0.84))],
    "T": [((0.12, 0.06), (0.88, 0.06)), ((0.50, 0.06), (0.50, 0.94))],
    "U": [((0.16, 0.06), (0.16, 0.74)), ((0.16, 0.74), (0.30, 0.94)), ((0.30, 0.94), (0.70, 0.94)), ((0.70, 0.94), (0.84, 0.74)), ((0.84, 0.74), (0.84, 0.06))],
    "V": [((0.12, 0.06), (0.50, 0.94)), ((0.88, 0.06), (0.50, 0.94))],
    "W": [((0.08, 0.06), (0.28, 0.94)), ((0.28, 0.94), (0.50, 0.40)), ((0.50, 0.40), (0.72, 0.94)), ((0.72, 0.94), (0.92, 0.06))],
    "X": [((0.14, 0.06), (0.86, 0.94)), ((0.86, 0.06), (0.14, 0.94))],
    "Y": [((0.14, 0.06), (0.50, 0.50)), ((0.86, 0.06), (0.50, 0.50)), ((0.50, 0.50), (0.50, 0.94))],
    "-": [((0.18, 0.50), (0.82, 0.50))],
    "+": [((0.50, 0.20), (0.50, 0.80)), ((0.18, 0.50), (0.82, 0.50))],
    ".": [((0.46, 0.88), (0.54, 0.94))],
    "/": [((0.82, 0.06), (0.18, 0.94))],
    "(": [((0.66, 0.06), (0.36, 0.36)), ((0.36, 0.36), (0.36, 0.64)), ((0.36, 0.64), (0.66, 0.94))],
    ")": [((0.34, 0.06), (0.64, 0.36)), ((0.64, 0.36), (0.64, 0.64)), ((0.64, 0.64), (0.34, 0.94))],
    "<": [((0.78, 0.16), (0.22, 0.50)), ((0.22, 0.50), (0.78, 0.84))],
    ">": [((0.22, 0.16), (0.78, 0.50)), ((0.78, 0.50), (0.22, 0.84))],
    " ": [],
}


def _draw_text_vec(
    img: np.ndarray,
    text: str,
    cx: float,
    cy: float,
    char_w: float,
    char_h: float,
    stroke: float,
    color: tuple,
    spacing: float = 1.26,
    italic_shear: float = 0.0,
) -> None:
    """Render bold crisp anti-aliased vector text centered at (cx, cy) in top-down RGB image."""
    step = char_w * spacing
    total_w = max(0.0, len(text) * step - (step - char_w))
    x_start = cx - 0.5 * total_w
    y_top = cy - 0.5 * char_h
    for idx, ch in enumerate(text.upper()):
        ox = x_start + idx * step
        for (a, b) in _FONT_GLYPHS.get(ch, []):
            ax = ox + a[0] * char_w + (0.5 - a[1]) * char_h * italic_shear
            ay = y_top + a[1] * char_h
            bx = ox + b[0] * char_w + (0.5 - b[1]) * char_h * italic_shear
            by = y_top + b[1] * char_h
            _draw_sdf_line(img, (ax, ay), (bx, by), stroke, color)


def _draw_text_height(
    hmap: np.ndarray,
    text: str,
    cx: float,
    cy: float,
    char_w: float,
    char_h: float,
    stroke: float,
    delta: float,
    spacing: float = 1.24,
) -> None:
    step = char_w * spacing
    total_w = max(0.0, len(text) * step - (step - char_w))
    x_start = cx - 0.5 * total_w
    y_top = cy - 0.5 * char_h
    for idx, ch in enumerate(text.upper()):
        ox = x_start + idx * step
        for (a, b) in _FONT_GLYPHS.get(ch, []):
            _draw_sdf_line_height(
                hmap,
                (ox + a[0] * char_w, y_top + a[1] * char_h),
                (ox + b[0] * char_w, y_top + b[1] * char_h),
                stroke,
                delta,
            )


def _heightfield_to_normal_rgb(hmap: np.ndarray, strength: float = 1.0, wrap: bool = False) -> np.ndarray:
    """Convert top-down 2D heightfield H[row, col] to OpenGL/glTF tangent-space RGB Normal Map
    (+X right = R>0.5, +Y up = G>0.5, +Z out = B->1.0)."""
    if wrap:
        dx = 0.5 * (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1))
        dy_down = 0.5 * (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0))
    else:
        dx = np.zeros_like(hmap, dtype=np.float32)
        dy_down = np.zeros_like(hmap, dtype=np.float32)
        dx[:, 1:-1] = 0.5 * (hmap[:, 2:] - hmap[:, :-2])
        dy_down[1:-1, :] = 0.5 * (hmap[2:, :] - hmap[:-2, :])
    # Image rows increase downward, while OpenGL/glTF V increases upward -> dH/dV = -dy_down
    nx = -dx * strength
    ny = dy_down * strength
    nz = np.ones_like(hmap, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    out = np.empty((hmap.shape[0], hmap.shape[1], 3), dtype=np.float32)
    out[:, :, 0] = np.clip(0.5 + 0.5 * nx * inv_len, 0.0, 1.0)
    out[:, :, 1] = np.clip(0.5 + 0.5 * ny * inv_len, 0.0, 1.0)
    out[:, :, 2] = np.clip(0.5 + 0.5 * nz * inv_len, 0.0, 1.0)
    return out


# ---------------------------------------------------------------------------
# 1. BUSSID 2048x2048 Isotropic 140 px/m Orthographic Livery Projection
# ---------------------------------------------------------------------------
def _px_to_uv(px: float, py: float, tex_sz: float = float(bp.LIVERY_TEX_SIZE)) -> tuple:
    return (px / tex_sz, 1.0 - (py / tex_sz))


def _clamp_box(px: float, py: float, box: tuple, pad: float = 1.5) -> tuple:
    x0, y0, x1, y1 = box
    return (
        max(x0 + pad, min(x1 - pad, px)),
        max(y0 + pad, min(y1 - pad, py)),
    )


def _project_world_to_island_px(pt: Vector, island: str) -> tuple:
    """Isotropic 140 px/m projection matching ART_BIBLE §4 & Founder spec (ZERO mirrored text!)."""
    s = bp.LIVERY_PX_PER_METER
    if island == "LEFT":
        # Facing -X from outside: +Y front is LEFT (x=172), -Y rear is RIGHT (x=1877), +Z up
        px = bp.LIVERY_BOX_LEFT[0] + (bp.Y_FRONT - pt.y) * s
        py = bp.LIVERY_BOX_LEFT[3] - pt.z * s
        return _clamp_box(px, py, bp.LIVERY_BOX_LEFT)
    if island == "RIGHT":
        # Facing +X from outside: -Y rear is LEFT (x=172), +Y front is RIGHT (x=1877), +Z up
        px = bp.LIVERY_BOX_RIGHT[0] + (pt.y - bp.Y_REAR) * s
        py = bp.LIVERY_BOX_RIGHT[3] - pt.z * s
        return _clamp_box(px, py, bp.LIVERY_BOX_RIGHT)
    if island == "ROOF":
        # Looking down from +Z with +Y front at LEFT: +X right is TOP (y=1090), -X left is BOTTOM (y=1440)
        px = bp.LIVERY_BOX_ROOF[0] + (bp.Y_FRONT - pt.y) * s
        py = 0.5 * (bp.LIVERY_BOX_ROOF[1] + bp.LIVERY_BOX_ROOF[3]) - pt.x * s
        return _clamp_box(px, py, bp.LIVERY_BOX_ROOF)
    if island == "FRONT":
        # Standing in front facing -Y: +X bus-right is LEFT (x=220), -X bus-left is RIGHT (x=570), +Z up
        cx = 0.5 * (bp.LIVERY_BOX_FRONT[0] + bp.LIVERY_BOX_FRONT[2])
        px = cx - pt.x * s
        py = bp.LIVERY_BOX_FRONT[3] - pt.z * s
        return _clamp_box(px, py, bp.LIVERY_BOX_FRONT)
    if island == "REAR":
        # Standing behind facing +Y: -X bus-left is LEFT (x=680), +X bus-right is RIGHT (x=1030), +Z up
        cx = 0.5 * (bp.LIVERY_BOX_REAR[0] + bp.LIVERY_BOX_REAR[2])
        px = cx + pt.x * s
        py = bp.LIVERY_BOX_REAR[3] - pt.z * s
        return _clamp_box(px, py, bp.LIVERY_BOX_REAR)
    # DETAIL (Roof_AC_Pod: Y in [-0.45..3.25], X in [-0.78..0.78] -> exact match w/ AO in CHI TIET!)
    x0, y0, x1, y1 = bp.LIVERY_BOX_DETAIL
    fy = max(0.0, min(1.0, (bp.AC_Y_FRONT - pt.y) / max(bp.AC_Y_FRONT - bp.AC_Y_REAR, 1e-4)))
    fx = max(0.0, min(1.0, (0.78 - pt.x) / 1.56))
    px = (x0 + 16.0) + fy * (x1 - x0 - 32.0)
    py = (y0 + 18.0) + fx * (y1 - y0 - 36.0)
    return _clamp_box(px, py, bp.LIVERY_BOX_DETAIL, pad=4.0)


def _classify_livery_face(obj_name: str, center_w: Vector, normal_w: Vector) -> str:
    """Deterministically assign each livery_body polygon to its BUSSID island with clean seams."""
    if obj_name == "Roof_AC_Pod":
        return "ROOF" if center_w.y < -1.0 else "DETAIL"
    if obj_name == "Door_Front" or obj_name.startswith("LuggageDoor_R"):
        return "RIGHT"
    if obj_name.startswith("LuggageDoor_L"):
        return "LEFT"
    if obj_name == "Body_Side_Grilles_And_Seams":
        return "LEFT" if center_w.x < 0.0 else "RIGHT"
    if obj_name == "Rear_Lamp_Covers_And_Grille":
        return "REAR"

    # Body_Chassis continuous sculpted unibody classification:
    # 1. Forehead dome above windshield (Z in [2.85..3.42], Y > 4.95) belongs to FRONT banner
    #    whenever forward component ny >= 0.42 and ny >= |nx| * 0.85!
    nx, ny, nz = normal_w.x, normal_w.y, normal_w.z
    ax = abs(nx)
    if center_w.y > 4.95 and ny > 0.36 and ny >= ax * 0.90:
        if center_w.z < 3.40 or ny >= nz * 0.65:
            return "FRONT"
    if center_w.y < -5.48 and (-ny) > 0.36 and (-ny) >= ax * 0.90:
        if center_w.z < 3.24 or (-ny) >= nz * 0.65:
            return "REAR"
    # 2. Upper roof deck & upper cantrail crown
    if center_w.z > 2.86 and nz > ax and nz > abs(ny):
        return "ROOF"
    # 3. Flanks (Left -X, Right +X) including lower cantrail shoulders & wheel arch brows
    if center_w.x < 0.0:
        return "LEFT"
    return "RIGHT"


def ensure_single_uv_map_name(mesh: bpy.types.Mesh, target_name: str = "UVMap") -> bpy.types.MeshUVLoopLayer:
    """Guarantee every mesh has exactly 1 active UV layer named 'UVMap' and 0 color attributes."""
    # Remove any accidental color attributes (zero vertex colors in GLB!)
    while len(mesh.color_attributes) > 0:
        mesh.color_attributes.remove(mesh.color_attributes[0])
    if len(mesh.uv_layers) == 0:
        uv_layer = mesh.uv_layers.new(name=target_name)
    else:
        uv_layer = mesh.uv_layers.active or mesh.uv_layers[0]
        uv_layer.name = target_name
        # Drop any duplicate extra UV layers so TEXCOORD_0 is unambiguous
        for other in list(mesh.uv_layers):
            if other != uv_layer:
                mesh.uv_layers.remove(other)
    mesh.uv_layers.active = uv_layer
    return uv_layer


def assign_triplanar_box_uv(
    mesh: bpy.types.Mesh,
    poly_indices: list,
    uv_layer: bpy.types.MeshUVLoopLayer,
    scale: float = 1.0,
    u_bounds: tuple = None,
    v_bounds: tuple = None,
    world_mat: Matrix = None,
) -> None:
    """Assign clean non-degenerate box-projected UVs (guaranteed positive UV area for tangents!)."""
    uv_data = uv_layer.data
    verts = mesh.vertices
    for pi in poly_indices:
        p = mesh.polygons[pi]
        n = p.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        coords = []
        for li in p.loop_indices:
            co = verts[mesh.loops[li].vertex_index].co
            if world_mat is not None:
                co = world_mat @ co
            if ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            elif ay >= ax and ay >= az:
                u, v = co.x * scale, co.z * scale
            else:
                u, v = co.x * scale, co.y * scale
            coords.append((li, u, v))
        if u_bounds is not None and v_bounds is not None:
            us = [c[1] for c in coords]
            vs = [c[2] for c in coords]
            u_min, u_max = min(us), max(us)
            v_min, v_max = min(vs), max(vs)
            du = max(u_max - u_min, 1e-4)
            dv = max(v_max - v_min, 1e-4)
            ub0, ub1 = u_bounds
            vb0, vb1 = v_bounds
            for li, u, v in coords:
                fu = (u - u_min) / du
                fv = (v - v_min) / dv
                uv_data[li].uv = (ub0 + fu * (ub1 - ub0), vb0 + fv * (vb1 - vb0))
        else:
            for li, u, v in coords:
                uv_data[li].uv = (u, v)


def unwrap_livery_body_bussid() -> list:
    """Apply exact BUSSID 2048x2048 orthographic UV mapping to all livery_body & Roof_AC_Pod
    faces across the closed coach. Returns list of 2D pixel edge pairs ((x0,y0),(x1,y1)) for
    drawing the authentic real wireframe onto vn_bluesky_45_template.png!"""
    livery_objects = [
        "Body_Chassis",
        "Door_Front",
        "LuggageDoor_L1", "LuggageDoor_L2", "LuggageDoor_L3",
        "LuggageDoor_R1", "LuggageDoor_R2", "LuggageDoor_R3",
        "Roof_AC_Pod",
        "Body_Side_Grilles_And_Seams",
        "Rear_Lamp_Covers_And_Grille",
    ]
    wire_edges_px = []
    island_counts = {"LEFT": 0, "RIGHT": 0, "ROOF": 0, "FRONT": 0, "REAR": 0, "DETAIL": 0}

    for oname in livery_objects:
        obj = bpy.data.objects.get(oname)
        if obj is None or obj.type != "MESH":
            continue
        me = obj.data
        uv_layer = ensure_single_uv_map_name(me, "UVMap")
        uv_data = uv_layer.data
        mw = obj.matrix_world
        rot_mat = mw.to_3x3()
        mats = me.materials

        for poly in me.polygons:
            if poly.material_index >= len(mats) or mats[poly.material_index] is None:
                continue
            mname = mats[poly.material_index].name
            if mname not in ("livery_body", "mat_ac_white"):
                continue
            cw = mw @ poly.center
            nw = (rot_mat @ poly.normal).normalized()
            island = _classify_livery_face(oname, cw, nw)
            island_counts[island] += 1

            loop_pxs = []
            for li in poly.loop_indices:
                vw = mw @ me.vertices[me.loops[li].vertex_index].co
                px, py = _project_world_to_island_px(vw, island)
                uv_data[li].uv = _px_to_uv(px, py)
                loop_pxs.append((px, py))

            # Collect clean exterior wireframe edges (skip tiny interior sub-pixel edges)
            n_lp = len(loop_pxs)
            for k in range(n_lp):
                p0 = loop_pxs[k]
                p1 = loop_pxs[(k + 1) % n_lp]
                if (p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 >= 4.0:
                    wire_edges_px.append((p0, p1))

    print("  [UV Livery] Island face counts:", island_counts, "| wireframe edges:", len(wire_edges_px))
    return wire_edges_px


def unwrap_wheels_radial_tire_uv() -> None:
    """Assign high-resolution cylindrical tread (top half v=[0.54..0.98]) + clockwise polar
    sidewall (bottom half v=[0.04..0.46]) UV projection onto all mat_tire_rubber polygons
    of Wheel_FL, Wheel_FR, Wheel_RL, Wheel_RR (text upright clockwise on BOTH sides!)."""
    wheel_configs = {
        "Wheel_FL": (-1.0, False),
        "Wheel_FR": (1.0, False),
        "Wheel_RL": (-1.0, True),
        "Wheel_RR": (1.0, True),
    }
    for wname, (side_sign, is_dual) in wheel_configs.items():
        obj = bpy.data.objects.get(wname)
        if obj is None or obj.type != "MESH":
            continue
        me = obj.data
        uv_layer = ensure_single_uv_map_name(me, "UVMap")
        uv_data = uv_layer.data
        mats = me.materials

        for poly in me.polygons:
            if poly.material_index >= len(mats) or mats[poly.material_index] is None:
                continue
            if mats[poly.material_index].name != "mat_tire_rubber":
                continue

            # Identify individual tire center X in wheel-local space
            cx = poly.center.x
            if is_dual:
                if side_sign < 0:  # RL: outer at -0.07, inner at +0.25
                    x_c = -bp.REAR_DUAL_OUTER_OFFSET_X if cx < 0.09 else bp.REAR_DUAL_INNER_OFFSET_X
                else:              # RR: outer at +0.07, inner at -0.25
                    x_c = bp.REAR_DUAL_OUTER_OFFSET_X if cx > -0.09 else -bp.REAR_DUAL_INNER_OFFSET_X
                half_w = 0.5 * bp.REAR_TIRE_WIDTH
            else:
                x_c = 0.0
                half_w = 0.5 * bp.FRONT_TIRE_WIDTH

            rc = math.hypot(poly.center.y, poly.center.z)
            is_tread = (rc >= 0.468) or (abs(poly.normal.x) < 0.45 and rc >= 0.440)
            tile_u = 4.0 if is_tread else 2.0

            raw_uvs = []
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                # Clockwise left-to-right across the top of the wheel on BOTH left & right sides:
                #   Left  (side_sign=-1): top moves +Y -> -Y  => atan2(-y, z) increases!
                #   Right (side_sign=+1): top moves -Y -> +Y  => atan2(+y, z) increases!
                ang = math.atan2(side_sign * co.y, co.z)  # [-pi..+pi], 0 at 12 o'clock
                u = ((ang + math.pi) / (2.0 * math.pi)) * tile_u
                if is_tread:
                    dx_norm = max(-1.0, min(1.0, (co.x - x_c) / max(half_w, 1e-4)))
                    v = 0.54 + 0.44 * (0.5 + 0.5 * dx_norm)
                else:
                    r_v = math.hypot(co.y, co.z)
                    fr = max(0.0, min(1.0, (r_v - bp.RIM_BEAD_RADIUS) / (0.482 - bp.RIM_BEAD_RADIUS)))
                    # Bottom half v in [0.03..0.47]: rim bead at bottom (v=0.03), shoulder at top (v=0.47)
                    v = 0.03 + 0.44 * fr
                raw_uvs.append([li, u, v])

            # Unwrap periodic seam cleanly so zero polygons stretch backwards across u=0/tile_u!
            us = [item[1] for item in raw_uvs]
            if max(us) - min(us) > 0.5 * tile_u:
                for item in raw_uvs:
                    if item[1] < 0.5 * tile_u:
                        item[1] += tile_u

            for li, u, v in raw_uvs:
                uv_data[li].uv = (u, v)


# ---------------------------------------------------------------------------
# 2. Pure-NumPy Generators for All Square PoT Livery, AO, Normal & Atlas Maps
# ---------------------------------------------------------------------------
def _eval_livery_wave_z(y_world: np.ndarray) -> tuple:
    """Evaluate exact mirror-symmetric sweeping 3-tone Vietnamese luxury coach wave curves
    as smooth functions of longitudinal coordinate `y_world` in [-6.14 .. +6.04].
    Returns (z_red_top, z_navy_bot, z_navy_top, z_gold_hi)."""
    # t = 0.0 at nose (+6.04), t = 1.0 at tail (-6.14)
    t = np.clip((bp.Y_FRONT - y_world) / bp.BUS_LENGTH, 0.0, 1.0).astype(np.float32)

    # Dynamic S-wave sweeping low at nose (0.64m on Door_Front skirt!), arcing smoothly over
    # front arch (~1.06m), gliding low across the 3 luggage doors (~0.88..1.04m), then
    # surging athletically upward behind rear wheel arch to Z=1.58m at tail corner!
    s_front_arch = np.exp(-((t - 0.21) / 0.14) ** 2)
    s_tail_kick = np.clip((t - 0.62) / 0.38, 0.0, 1.0)
    s_tail_smooth = s_tail_kick * s_tail_kick * (3.0 - 2.0 * s_tail_kick)

    z_red_top = (
        0.64
        + 0.26 * np.sin(math.pi * np.clip(t * 1.15, 0.0, 1.0))
        + 0.17 * s_front_arch
        + 0.72 * s_tail_smooth
    )
    # Navy ribbon glides tightly above crimson separated by a crisp 3.5cm gold pinstripe,
    # narrowing cleanly at nose & surging into the upswept window #7 sill (Z=2.00m) at rear!
    ribbon_gap = 0.036 + 0.008 * s_tail_smooth
    ribbon_w = 0.145 + 0.105 * np.sin(math.pi * t) + 0.125 * s_tail_smooth
    z_navy_bot = z_red_top + ribbon_gap
    z_navy_top = z_navy_bot + ribbon_w
    z_gold_hi = z_navy_top + 0.024
    return z_red_top, z_navy_bot, z_navy_top, z_gold_hi


def _paint_livery_flank_region(
    img: np.ndarray,
    box: tuple,
    is_left: bool,
) -> None:
    """Vectorized high-craft Pearl White + Royal Crimson + Imperial Navy + Champagne Gold
    aerodynamic livery + readable left-to-right VIETBUS SKY 45 typography."""
    x0, y0, x1, y1 = box
    # Expand 8px bleed around island box so mipmaps never pull background color
    bx0, by0 = max(0, x0 - 8), max(0, y0 - 8)
    bx1, by1 = min(img.shape[1], x1 + 8), min(img.shape[0], y1 + 8)
    px = np.arange(bx0, bx1, dtype=np.float32)[None, :]
    py = np.arange(by0, by1, dtype=np.float32)[:, None]

    s = bp.LIVERY_PX_PER_METER
    if is_left:
        yw = bp.Y_FRONT - (px - x0) / s
    else:
        yw = bp.Y_REAR + (px - x0) / s
    zw = (y1 - py) / s

    # Pearl White luminous base (#F4F6F9) with subtle automotive height sheen
    sheen = 0.985 + 0.015 * np.clip((zw - 0.30) / 3.25, 0.0, 1.0)
    sub = np.empty((by1 - by0, bx1 - bx0, 3), dtype=np.float32)
    sub[:, :, 0] = 0.957 * sheen
    sub[:, :, 1] = 0.965 * sheen
    sub[:, :, 2] = 0.978 * sheen

    z_red_top, z_navy_bot, z_navy_top, z_gold_hi = _eval_livery_wave_z(yw)
    aa = 1.5 / s  # crisp 1.5px anti-aliasing in meters

    # 1. Royal Crimson lower sweeping body (#B01824 -> deeper #86101B near skirt)
    m_red = np.clip((z_red_top - zw) / aa + 0.5, 0.0, 1.0)
    red_grad = np.clip((zw - 0.30) / 0.85, 0.0, 1.0)
    c_red_r = 0.54 + 0.16 * red_grad
    c_red_g = 0.065 + 0.032 * red_grad
    c_red_b = 0.105 + 0.038 * red_grad
    sub[:, :, 0] = sub[:, :, 0] * (1.0 - m_red) + c_red_r * m_red
    sub[:, :, 1] = sub[:, :, 1] * (1.0 - m_red) + c_red_g * m_red
    sub[:, :, 2] = sub[:, :, 2] * (1.0 - m_red) + c_red_b * m_red

    # Subtle glossy crimson-rose highlight slash inside the red belly
    z_red_hl = z_red_top - 0.18
    m_rhl = np.exp(-((zw - z_red_hl) / 0.055) ** 2) * m_red * 0.22
    sub[:, :, 0] = np.clip(sub[:, :, 0] + 0.25 * m_rhl, 0.0, 1.0)
    sub[:, :, 1] = np.clip(sub[:, :, 1] + 0.06 * m_rhl, 0.0, 1.0)
    sub[:, :, 2] = np.clip(sub[:, :, 2] + 0.07 * m_rhl, 0.0, 1.0)

    # 2. Champagne Gold primary swoosh between Crimson & Navy (#D9A441 -> #F0CA70)
    m_gold1 = np.clip((z_navy_bot - zw) / aa + 0.5, 0.0, 1.0) * np.clip((zw - z_red_top) / aa + 0.5, 0.0, 1.0)
    g_shine = 0.90 + 0.12 * np.sin(yw * 0.65)
    sub[:, :, 0] = sub[:, :, 0] * (1.0 - m_gold1) + np.clip(0.86 * g_shine, 0.0, 1.0) * m_gold1
    sub[:, :, 1] = sub[:, :, 1] * (1.0 - m_gold1) + np.clip(0.65 * g_shine, 0.0, 1.0) * m_gold1
    sub[:, :, 2] = sub[:, :, 2] * (1.0 - m_gold1) + np.clip(0.26 * g_shine, 0.0, 1.0) * m_gold1

    # 3. Imperial Navy Blue dynamic upper ribbon (#153A75 -> #0D2652)
    m_navy = np.clip((z_navy_top - zw) / aa + 0.5, 0.0, 1.0) * np.clip((zw - z_navy_bot) / aa + 0.5, 0.0, 1.0)
    n_grad = np.clip((zw - z_navy_bot) / np.maximum(z_navy_top - z_navy_bot, 0.05), 0.0, 1.0)
    sub[:, :, 0] = sub[:, :, 0] * (1.0 - m_navy) + (0.060 + 0.032 * n_grad) * m_navy
    sub[:, :, 1] = sub[:, :, 1] * (1.0 - m_navy) + (0.165 + 0.085 * n_grad) * m_navy
    sub[:, :, 2] = sub[:, :, 2] * (1.0 - m_navy) + (0.345 + 0.135 * n_grad) * m_navy

    # 4. Fine upper Champagne Gold accent pinstripe above Navy ribbon
    m_gold2 = np.clip((z_gold_hi - zw) / aa + 0.5, 0.0, 1.0) * np.clip((zw - (z_navy_top + 0.008)) / aa + 0.5, 0.0, 1.0)
    sub[:, :, 0] = sub[:, :, 0] * (1.0 - m_gold2) + 0.85 * m_gold2
    sub[:, :, 1] = sub[:, :, 1] * (1.0 - m_gold2) + 0.64 * m_gold2
    sub[:, :, 2] = sub[:, :, 2] * (1.0 - m_gold2) + 0.25 * m_gold2

    # 5. Upper Cantrail Aerodynamic Spear Stripe (sleek Navy + Gold along roof shoulder Z ~ 2.86..2.97m)
    t_spear = np.clip((4.35 - yw) / 9.70, 0.0, 1.0)
    in_spear = (yw <= 4.35) & (yw >= -5.35)
    z_sp_c = 2.915 - 0.055 * (1.0 - np.exp(-((t_spear - 0.0) * 1.4) ** 2))
    sp_hw = (0.042 * np.sin(math.pi * np.clip(t_spear ** 0.72, 0.0, 1.0))) * in_spear.astype(np.float32)
    m_sp = np.clip((sp_hw - np.abs(zw - z_sp_c)) / aa + 0.5, 0.0, 1.0)
    sub[:, :, 0] = sub[:, :, 0] * (1.0 - m_sp) + 0.082 * m_sp
    sub[:, :, 1] = sub[:, :, 1] * (1.0 - m_sp) + 0.228 * m_sp
    sub[:, :, 2] = sub[:, :, 2] * (1.0 - m_sp) + 0.458 * m_sp

    # Thin gold spear underline right below roof navy spear
    z_sp_g = z_sp_c - sp_hw - 0.012
    m_spg = np.clip((0.009 * (sp_hw > 0.006).astype(np.float32) - np.abs(zw - z_sp_g)) / aa + 0.5, 0.0, 1.0)
    sub[:, :, 0] = sub[:, :, 0] * (1.0 - m_spg) + 0.85 * m_spg
    sub[:, :, 1] = sub[:, :, 1] * (1.0 - m_spg) + 0.64 * m_spg
    sub[:, :, 2] = sub[:, :, 2] * (1.0 - m_spg) + 0.25 * m_spg

    # 6. Keep front upper cantrail crisp Pearl White (zero fuzzy corner blur!) with a sharp
    #    slim dark-navy aerodynamic spear tip extending gracefully forward toward the brow corner!
    img[by0:by1, bx0:bx1] = sub

    # 8. Crisp Original Branding Typography (100% LEFT-TO-RIGHT READABLE ON BOTH SIDES!)
    #    Centered cleanly on the uninterrupted Pearl White beltline showcase band (Z = 1.56..1.77m)
    #    and crisp white 'EXPRESS 45 SEATS' cleanly centered inside LuggageDoor_2 Navy ribbon!
    y_txt_world = 0.55
    cx_main = (x0 + (bp.Y_FRONT - y_txt_world) * s) if is_left else (x0 + (y_txt_world - bp.Y_REAR) * s)
    cy_main = y1 - 1.635 * s  # Z = 1.635m (crystal clear white band below 1.86m window sill!)

    navy_ink = (0.075, 0.210, 0.440)
    red_ink = (0.690, 0.095, 0.140)
    gold_ink = (0.840, 0.630, 0.240)
    white_ink = (0.975, 0.985, 0.995)

    # "VIETBUS" (Imperial Navy) + "SKY 45" (Royal Crimson) side by side, italicized slightly forward!
    shear = 0.10 if is_left else -0.10
    _draw_text_vec(img, "VIETBUS", cx_main - 118.0, cy_main, 23.0, 32.0, 3.6, navy_ink, spacing=1.24, italic_shear=shear)
    _draw_text_vec(img, "SKY 45", cx_main + 116.0, cy_main, 23.0, 32.0, 3.6, red_ink, spacing=1.24, italic_shear=shear)
    # Sleek champagne-gold underline rule beneath main fleet title
    _draw_sdf_line(img, (cx_main - 216.0, cy_main + 24.0), (cx_main + 216.0, cy_main + 24.0), 1.8, gold_ink)

    # "EXPRESS 45 SEATS" in crisp pearl-white cleanly centered inside LuggageDoor_2 (Y=0.245m,
    # well clear of both vertical bay shutlines AND squarely inside the Navy ribbon!)
    y_sub_world = 0.245
    z_rt_s, z_nb_s, z_nt_s, _ = [float(v[0]) for v in _eval_livery_wave_z(np.array([y_sub_world]))]
    z_navy_mid = 0.5 * (z_nb_s + z_nt_s)
    cx_sub = (x0 + (bp.Y_FRONT - y_sub_world) * s) if is_left else (x0 + (y_sub_world - bp.Y_REAR) * s)
    cy_sub = y1 - z_navy_mid * s
    _draw_text_vec(img, "EXPRESS 45 SEATS", cx_sub, cy_sub, 8.8, 13.5, 1.75, white_ink, spacing=1.24, italic_shear=shear)

    # Sporty small "SKY 45" badge on rear upper flank behind wheel arch (Y = -4.25m, Z = 2.98m)
    cx_rear_b = (x0 + (bp.Y_FRONT - (-4.25)) * s) if is_left else (x0 + ((-4.25) - bp.Y_REAR) * s)
    cy_rear_b = y1 - 2.980 * s
    _draw_text_vec(img, "SKY 45", cx_rear_b, cy_rear_b, 10.0, 13.5, 1.75, navy_ink, spacing=1.22, italic_shear=shear)


def generate_default_livery_png() -> bpy.types.Image:
    """Generate 2048x2048 lossless sRGB default original commercial-safe VIETBUS SKY 45 skin."""
    sz = bp.LIVERY_TEX_SIZE
    s = bp.LIVERY_PX_PER_METER
    img = np.empty((sz, sz, 3), dtype=np.float32)
    # Clean pearl white base across entire canvas (so any UV edge bleed is clean pearl white!)
    img[:, :, 0] = 0.955
    img[:, :, 1] = 0.963
    img[:, :, 2] = 0.976

    # 1. Left & Right Flanks (exact mirror-symmetric waves, upright L-to-R text on both!)
    _paint_livery_flank_region(img, bp.LIVERY_BOX_LEFT, is_left=True)
    _paint_livery_flank_region(img, bp.LIVERY_BOX_RIGHT, is_left=False)

    # 2. ROOF (`NOC XE`): Pearl white w/ subtle twin navy + gold longitudinal aerodynamic center stripes
    rx0, ry0, rx1, ry1 = bp.LIVERY_BOX_ROOF
    rcy = 0.5 * (ry0 + ry1)
    navy_ink = (0.075, 0.210, 0.440)
    red_ink = (0.690, 0.095, 0.140)
    gold_ink = (0.840, 0.630, 0.240)
    _draw_rect3(img, rx0 + 180, int(rcy - 36), rx1 - 160, int(rcy - 24), navy_ink)
    _draw_rect3(img, rx0 + 180, int(rcy + 24), rx1 - 160, int(rcy + 36), navy_ink)
    _draw_rect3(img, rx0 + 180, int(rcy - 20), rx1 - 160, int(rcy - 16), gold_ink)
    _draw_rect3(img, rx0 + 180, int(rcy + 16), rx1 - 160, int(rcy + 20), gold_ink)
    _draw_text_vec(img, "VIETBUS SKY 45", 0.5 * (rx0 + rx1) - 180.0, rcy, 15.0, 20.0, 2.4, navy_ink, spacing=1.26)

    # 3. FRONT FASCIA (`MAT TRUOC`): Forehead banner + corner waves wrapping seamlessly from sides!
    fx0, fy0, fx1, fy1 = bp.LIVERY_BOX_FRONT
    fcx = 0.5 * (fx0 + fx1)
    # Match exact wave height at nose y_world = Y_FRONT (+6.04)
    z_rt_f, z_nb_f, z_nt_f, z_gh_f = [float(v[0]) for v in _eval_livery_wave_z(np.array([bp.Y_FRONT]))]
    px_f = np.arange(max(0, fx0 - 8), min(sz, fx1 + 8), dtype=np.float32)[None, :]
    py_f = np.arange(max(0, fy0 - 8), min(sz, fy1 + 8), dtype=np.float32)[:, None]
    xw_f = (fcx - px_f) / s
    zw_f = (fy1 - py_f) / s
    ax_f = np.abs(xw_f)
    aa = 1.5 / s
    # Corner red/gold/navy bumper wrap sweeps inward & tapers down toward center lower grille
    taper = np.clip((ax_f - 0.42) / 0.83, 0.0, 1.0)
    z_f_red = 0.40 + (z_rt_f - 0.40) * (taper ** 0.70)
    z_f_nb = z_f_red + 0.032 * taper + 0.008
    z_f_nt = z_f_nb + (z_nt_f - z_nb_f) * (0.35 + 0.65 * taper)
    sub_f = img[max(0, fy0 - 8):min(sz, fy1 + 8), max(0, fx0 - 8):min(sz, fx1 + 8)].copy()
    m_fr = np.clip((z_f_red - zw_f) / aa + 0.5, 0.0, 1.0)
    m_fg = np.clip((z_f_nb - zw_f) / aa + 0.5, 0.0, 1.0) * np.clip((zw_f - z_f_red) / aa + 0.5, 0.0, 1.0)
    m_fn = np.clip((z_f_nt - zw_f) / aa + 0.5, 0.0, 1.0) * np.clip((zw_f - z_f_nb) / aa + 0.5, 0.0, 1.0) * (ax_f > 0.56).astype(np.float32)
    for c, vc in enumerate((0.66, 0.09, 0.135)):
        sub_f[:, :, c] = sub_f[:, :, c] * (1.0 - m_fr) + vc * m_fr
    for c, vc in enumerate((0.85, 0.64, 0.25)):
        sub_f[:, :, c] = sub_f[:, :, c] * (1.0 - m_fg) + vc * m_fg
    for c, vc in enumerate((0.08, 0.22, 0.45)):
        sub_f[:, :, c] = sub_f[:, :, c] * (1.0 - m_fn) + vc * m_fn
    # Crisp sporty thin gloss-charcoal visor pinstripe hugging top windshield edge on skin (overridable!)
    m_fbrow = (
        np.clip((1.05 - ax_f) / 0.04, 0.0, 1.0)
        * np.clip((zw_f - 2.88) / aa + 0.5, 0.0, 1.0)
        * np.clip((2.93 - zw_f) / aa + 0.5, 0.0, 1.0)
    )
    for c, vc in enumerate((0.11, 0.13, 0.16)):
        sub_f[:, :, c] = sub_f[:, :, c] * (1.0 - m_fbrow) + vc * m_fbrow
    img[max(0, fy0 - 8):min(sz, fy1 + 8), max(0, fx0 - 8):min(sz, fx1 + 8)] = sub_f

    # Front forehead crisp branding "VIETBUS SKY 45" cleanly centered BETWEEN the 2 amber roof lamps!
    # Clean luxury pearl-white lower nose above headlights (ZERO floating horizontal accent dashes!)
    cy_fh = fy1 - 3.16 * s
    _draw_text_vec(img, "VIETBUS", fcx - 38.0, cy_fh, 9.2, 14.5, 1.85, navy_ink, spacing=1.18)
    _draw_text_vec(img, "SKY 45", fcx + 48.0, cy_fh, 9.2, 14.5, 1.85, red_ink, spacing=1.18)
    _draw_sdf_line(img, (fcx - 78.0, cy_fh + 12.0), (fcx + 78.0, cy_fh + 12.0), 1.4, gold_ink)

    # 4. REAR PANEL (`MAT SAU`): Matching tail-corner wave wrap + clean pearl white louvers + branding!
    tx0, ty0, tx1, ty1 = bp.LIVERY_BOX_REAR
    tcx = 0.5 * (tx0 + tx1)
    z_rt_r, z_nb_r, z_nt_r, _ = [float(v[0]) for v in _eval_livery_wave_z(np.array([bp.Y_REAR]))]
    px_r = np.arange(max(0, tx0 - 8), min(sz, tx1 + 8), dtype=np.float32)[None, :]
    py_r = np.arange(max(0, ty0 - 8), min(sz, ty1 + 8), dtype=np.float32)[:, None]
    xw_r = (px_r - tcx) / s
    zw_r = (ty1 - py_r) / s
    ax_r = np.abs(xw_r)
    sub_r = img[max(0, ty0 - 8):min(sz, ty1 + 8), max(0, tx0 - 8):min(sz, tx1 + 8)].copy()

    # Keep central 5 rear louvers (|X|<=0.74, Z in [0.95..1.72]) clean Pearl White; wrap lower
    # stepped bumper (Z<=0.50m) in Royal Crimson + Gold pinstripe, and sweep corner waves at |X|>0.82!
    taper_r = np.clip((ax_r - 0.76) / 0.49, 0.0, 1.0)
    z_r_red = 0.48 + (z_rt_r - 0.48) * (taper_r ** 1.15)
    z_r_nb = z_r_red + 0.036
    z_r_nt = z_r_nb + (z_nt_r - z_nb_r) * taper_r
    m_rr = np.clip((z_r_red - zw_r) / aa + 0.5, 0.0, 1.0)
    m_rg = np.clip((z_r_nb - zw_r) / aa + 0.5, 0.0, 1.0) * np.clip((zw_r - z_r_red) / aa + 0.5, 0.0, 1.0)
    m_rn = np.clip((z_r_nt - zw_r) / aa + 0.5, 0.0, 1.0) * np.clip((zw_r - z_r_nb) / aa + 0.5, 0.0, 1.0) * (ax_r > 0.78).astype(np.float32)
    for c, vc in enumerate((0.66, 0.09, 0.135)):
        sub_r[:, :, c] = sub_r[:, :, c] * (1.0 - m_rr) + vc * m_rr
    for c, vc in enumerate((0.85, 0.64, 0.25)):
        sub_r[:, :, c] = sub_r[:, :, c] * (1.0 - m_rg) + vc * m_rg
    for c, vc in enumerate((0.08, 0.22, 0.45)):
        sub_r[:, :, c] = sub_r[:, :, c] * (1.0 - m_rn) + vc * m_rn
    img[max(0, ty0 - 8):min(sz, ty1 + 8), max(0, tx0 - 8):min(sz, tx1 + 8)] = sub_r

    # Rear branding centered strictly INSIDE real 3D engine hatch U-seam (X in [-0.470..+0.470],
    # Z_top=1.882m) & cleanly above the 5 white louvers (Z in [1.174..1.406m]):
    # Z = 1.660m, horizontal span strictly inside X in [-0.38..+0.38m] (+-53 px)!
    cy_rt = ty1 - 1.660 * s
    _draw_text_vec(img, "VIETBUS", tcx - 26.5, cy_rt, 6.4, 10.8, 1.30, navy_ink, spacing=1.16)
    _draw_text_vec(img, "SKY 45", tcx + 30.5, cy_rt, 6.4, 10.8, 1.30, red_ink, spacing=1.16)
    _draw_sdf_line(img, (tcx - 53.0, cy_rt + 9.5), (tcx + 53.0, cy_rt + 9.5), 1.15, gold_ink)
    # Crisp white "EXPRESS 45 SEATS" along rear stepped bumper below plate (Z = 0.40m)
    _draw_text_vec(img, "EXPRESS 45 SEATS", tcx, ty1 - 0.39 * s, 7.2, 10.5, 1.35, (0.97, 0.98, 0.99), spacing=1.22)

    # 5. CHI TIET (Roof AC Pod): Clean OEM Satin Pearl White #EEF2F6 w/ subtle edge shade
    dx0, dy0, dx1, dy1 = bp.LIVERY_BOX_DETAIL
    _draw_rect3(img, dx0 - 8, dy0 - 8, dx1 + 8, dy1 + 8, (0.935, 0.948, 0.962))
    _draw_box_outline3(img, dx0 + 16, dy0 + 18, dx1 - 16, dy1 - 18, 3, (0.86, 0.88, 0.91))

    return _save_topdown_rgb_png(
        "vn_bluesky_45_default", img, bp.M06_DEFAULT_SKIN_PNG, colorspace="sRGB", keep_packed=True
    )


def generate_template_png(wire_edges_px: list) -> None:
    """Generate clean BUSSID 2048x2048 UV painting template with pastel zones, metric grid,
    real unwrapped UV wireframe, panel guide frames & upright readable Vietnamese labels."""
    sz = bp.LIVERY_TEX_SIZE
    s = bp.LIVERY_PX_PER_METER
    img = np.empty((sz, sz, 3), dtype=np.float32)
    img[:, :, 0] = 0.875
    img[:, :, 1] = 0.890
    img[:, :, 2] = 0.912

    # Soft 1.0m (140px) metric reference grid across background
    for g in range(0, sz, int(s)):
        _draw_rect3(img, g, 0, g + 1, sz, (0.82, 0.84, 0.87))
        _draw_rect3(img, 0, g, sz, g + 1, (0.82, 0.84, 0.87))

    zones = [
        (bp.LIVERY_BOX_LEFT,   (0.865, 0.915, 0.965), "HONG TRAI - DRIVER SIDE (MUI -> DUOI)"),
        (bp.LIVERY_BOX_RIGHT,  (0.865, 0.950, 0.912), "HONG PHAI - DOOR SIDE (DUOI -> MUI)"),
        (bp.LIVERY_BOX_ROOF,   (0.905, 0.892, 0.960), "NOC XE - ROOF (MUI -> DUOI)"),
        (bp.LIVERY_BOX_FRONT,  (0.965, 0.920, 0.850), "MAT TRUOC"),
        (bp.LIVERY_BOX_REAR,   (0.960, 0.882, 0.885), "MAT SAU"),
        (bp.LIVERY_BOX_DETAIL, (0.895, 0.912, 0.932), "CHI TIET / AC"),
    ]
    border_col = (0.18, 0.24, 0.34)
    bleed_col = (0.58, 0.64, 0.72)

    for box, col, _ in zones:
        x0, y0, x1, y1 = box
        _draw_rect3(img, x0 - 10, y0 - 10, x1 + 10, y1 + 10, bleed_col)
        _draw_rect3(img, x0, y0, x1, y1, col)
        _draw_box_outline3(img, x0, y0, x1, y1, 2, border_col)

    # Rasterize REAL unwrapped UV wireframe cleanly in thin crisp slate lines!
    wire_col = (0.26, 0.33, 0.44, 0.55)
    for (p0, p1) in wire_edges_px:
        _draw_sdf_line(img, p0, p1, 0.70, wire_col)

    # Highlight key functional coach panel outlines (Luggage Doors, Door_Front, Wheel Arches)
    guide_red = (0.78, 0.14, 0.18)
    guide_blue = (0.12, 0.32, 0.68)
    for is_left, box in ((True, bp.LIVERY_BOX_LEFT), (False, bp.LIVERY_BOX_RIGHT)):
        x0, y0, x1, y1 = box
        def yw_to_px(yv):
            return (x0 + (bp.Y_FRONT - yv) * s) if is_left else (x0 + (yv - bp.Y_REAR) * s)
        def zw_to_py(zv):
            return y1 - zv * s

        # 3 Luggage Doors
        for bi, (yb0, yb1) in enumerate(bp.LUGGAGE_BAY_SECTIONS_Y, 1):
            pxa, pxb = min(yw_to_px(yb0), yw_to_px(yb1)), max(yw_to_px(yb0), yw_to_px(yb1))
            pya, pyb = zw_to_py(bp.LUGGAGE_DOOR_Z_RANGE[1]), zw_to_py(bp.LUGGAGE_DOOR_Z_RANGE[0])
            _draw_box_outline3(img, int(pxa), int(pya), int(pxb), int(pyb), 2, guide_blue)
            _draw_text_vec(img, f"COP {bi}", 0.5 * (pxa + pxb), 0.5 * (pya + pyb), 9.0, 13.0, 1.4, guide_blue)
        # Front Door outline on Right Flank
        if not is_left:
            pxa, pxb = yw_to_px(4.62), yw_to_px(5.50)
            pya, pyb = zw_to_py(2.74), zw_to_py(0.30)
            _draw_box_outline3(img, int(pxa), int(pya), int(pxb), int(pyb), 2, guide_red)
            _draw_text_vec(img, "CUA", 0.5 * (pxa + pxb), zw_to_py(0.58), 9.0, 13.0, 1.5, guide_red)
        # Wheel Arch circles
        for wy in (bp.FRONT_AXLE_Y, bp.REAR_AXLE_Y):
            wcx, wcy = yw_to_px(wy), zw_to_py(bp.TIRE_RADIUS)
            r_px = bp.WHEEL_ARCH_RADIUS_F * s
            for k in range(24):
                a0 = math.pi * k / 24.0
                a1 = math.pi * (k + 1) / 24.0
                _draw_sdf_line(
                    img,
                    (wcx + r_px * math.cos(a0), wcy - r_px * math.sin(a0)),
                    (wcx + r_px * math.cos(a1), wcy - r_px * math.sin(a1)),
                    1.6, guide_red,
                )

    # Bold readable region labels placed directly on visible body zones so m06_05 proves upright UV!
    label_ink = (0.10, 0.16, 0.28)
    for box, _, lbl in zones:
        x0, y0, x1, y1 = box
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        if box in (bp.LIVERY_BOX_LEFT, bp.LIVERY_BOX_RIGHT):
            # Place main label cleanly on white beltline band Z=1.60m (visible right on side of bus!)
            _draw_text_vec(img, lbl, cx, y1 - 1.60 * s, 16.0, 24.0, 2.8, label_ink, spacing=1.22)
            # Direction tags at front/rear ends
            if box == bp.LIVERY_BOX_LEFT:
                _draw_text_vec(img, "MUI XE >>", x0 + 135.0, y1 - 1.60 * s, 11.0, 16.0, 2.0, guide_red)
                _draw_text_vec(img, "DUOI XE", x1 - 120.0, y1 - 1.60 * s, 11.0, 16.0, 2.0, guide_blue)
            else:
                _draw_text_vec(img, "DUOI XE", x0 + 120.0, y1 - 1.60 * s, 11.0, 16.0, 2.0, guide_blue)
                _draw_text_vec(img, "<< MUI XE", x1 - 135.0, y1 - 1.60 * s, 11.0, 16.0, 2.0, guide_red)
        elif box == bp.LIVERY_BOX_ROOF:
            _draw_text_vec(img, lbl, cx, cy, 18.0, 26.0, 3.0, label_ink, spacing=1.22)
        elif box == bp.LIVERY_BOX_FRONT:
            _draw_text_vec(img, "MAT TRUOC", cx, y1 - 3.16 * s, 12.0, 18.0, 2.2, label_ink, spacing=1.18)
            _draw_text_vec(img, "FRONT", cx, y1 - 1.05 * s, 13.0, 19.0, 2.2, guide_red, spacing=1.20)
        elif box == bp.LIVERY_BOX_REAR:
            _draw_text_vec(img, "MAT SAU", cx, y1 - 1.84 * s, 13.0, 19.0, 2.2, label_ink, spacing=1.18)
            _draw_text_vec(img, "REAR", cx, y1 - 0.42 * s, 12.0, 17.0, 2.0, guide_blue, spacing=1.20)
        else:
            _draw_text_vec(img, "CHI TIET", cx, cy - 18.0, 14.0, 20.0, 2.4, label_ink)
            _draw_text_vec(img, "AC POD", cx, cy + 20.0, 12.0, 17.0, 2.0, guide_blue)

    # Bottom footer title bar in empty margin below FRONT/REAR boxes
    _draw_text_vec(
        img,
        "VIETBUS SKY 45 - BUSSID UV TEMPLATE 2048X2048 (140 PX/M)",
        1024.0, 2018.0, 14.0, 20.0, 2.2, (0.14, 0.19, 0.28), spacing=1.22,
    )
    _save_topdown_rgb_png(
        "vn_bluesky_45_template", img, bp.M06_TEMPLATE_PNG, colorspace="sRGB", keep_packed=False
    )


def generate_body_ao_and_seams_normal() -> tuple:
    """Generate livery-independent 1024x1024 Non-Color Body AO & Seam Normal Map aligned 1:1
    (70 px/m = half of 2048x2048 BUSSID layout)."""
    sz = 1024
    s = bp.LIVERY_PX_PER_METER * 0.5  # 70.0 px/m
    ao = np.ones((sz, sz), dtype=np.float32)
    hmap = np.zeros((sz, sz), dtype=np.float32)

    # Helper to process Left & Right flanks at half scale
    for is_left, box2k in ((True, bp.LIVERY_BOX_LEFT), (False, bp.LIVERY_BOX_RIGHT)):
        x0, y0, x1, y1 = [int(v // 2) for v in box2k]
        px = np.arange(x0, x1, dtype=np.float32)[None, :]
        py = np.arange(y0, y1, dtype=np.float32)[:, None]
        yw = (bp.Y_FRONT - (px - x0) / s) if is_left else (bp.Y_REAR + (px - x0) / s)
        zw = (y1 - py) / s

        sub_ao = ao[y0:y1, x0:x1]
        # 1. Soft lower skirt grounding AO (Z in [0.30..0.46m])
        skirt_ao = 0.72 + 0.28 * np.clip((zw - 0.30) / 0.16, 0.0, 1.0)
        sub_ao[:] = np.minimum(sub_ao, skirt_ao)

        # 2. Wheel-arch cutout crevice AO + flared brow normal ridge
        for wy in (bp.FRONT_AXLE_Y, bp.REAR_AXLE_Y):
            dist = np.sqrt((yw - wy) ** 2 + (zw - bp.TIRE_RADIUS) ** 2)
            w_ao = 0.44 + 0.56 * np.clip((dist - 0.575) / 0.115, 0.0, 1.0)
            sub_ao[:] = np.minimum(sub_ao, w_ao)
            # Subtle raised wheel-arch flare crease at R=0.62m
            brow = 0.35 * np.exp(-((dist - 0.625) / 0.018) ** 2) * (zw >= 0.34).astype(np.float32)
            hmap[y0:y1, x0:x1] += brow

        # 3. Soft shadow right under window sill chrome trim (Z in [1.80..1.86m])
        sill_ao = np.broadcast_to(0.84 + 0.16 * np.clip((1.86 - zw) / 0.06, 0.0, 1.0), sub_ao.shape)
        sill_mask = (zw <= 1.86) & (yw >= -5.6) & (yw <= 4.35)
        sub_ao[sill_mask] = np.minimum(sub_ao[sill_mask], sill_ao[sill_mask])

        # 4. Crisp recessed panel shutlines on heightmap (luggage doors, horizontal waist seam, fuel door)
        def y_to_x(yv):
            return (x0 + (bp.Y_FRONT - yv) * s) if is_left else (x0 + (yv - bp.Y_REAR) * s)
        def z_to_y(zv):
            return y1 - zv * s

        # Horizontal waist parting seam along mid-flank (Z=1.355m)
        _draw_sdf_line_height(hmap, (y_to_x(2.70), z_to_y(1.355)), (y_to_x(-2.22), z_to_y(1.355)), 1.6, -0.75)
        _draw_sdf_line_height(hmap, (y_to_x(-3.55), z_to_y(1.355)), (y_to_x(-5.80), z_to_y(1.355)), 1.5, -0.65)

        # 6 Luggage doors shutline grooves + subtle inner crevice AO
        for (yb0, yb1) in bp.LUGGAGE_BAY_SECTIONS_Y:
            xa, xb = y_to_x(yb0), y_to_x(yb1)
            ya, yb = z_to_y(bp.LUGGAGE_DOOR_Z_RANGE[1]), z_to_y(bp.LUGGAGE_DOOR_Z_RANGE[0])
            _draw_sdf_line_height(hmap, (xa, ya), (xb, ya), 1.8, -1.0)
            _draw_sdf_line_height(hmap, (xa, yb), (xb, yb), 1.8, -0.85)
            _draw_sdf_line_height(hmap, (xa, ya), (xa, yb), 1.8, -1.0)
            _draw_sdf_line_height(hmap, (xb, ya), (xb, yb), 1.8, -1.0)
            # Soft AO around luggage door borders
            d_box = np.minimum(
                np.minimum(np.abs(yw - yb0), np.abs(yw - yb1)),
                np.minimum(np.abs(zw - bp.LUGGAGE_DOOR_Z_RANGE[0]), np.abs(zw - bp.LUGGAGE_DOOR_Z_RANGE[1])),
            )
            in_bay = (yw >= yb0 - 0.04) & (yw <= yb1 + 0.04) & (zw >= 0.29) & (zw <= 1.38)
            sub_ao[in_bay] = np.minimum(sub_ao[in_bay], 0.74 + 0.26 * np.clip(d_box[in_bay] / 0.035, 0.0, 1.0))

        # Front Door perimeter seam on Right Flank
        if not is_left:
            xa, xb = y_to_x(4.62), y_to_x(5.50)
            ya, yb = z_to_y(2.72), z_to_y(0.31)
            _draw_sdf_line_height(hmap, (xa, ya), (xa, yb), 1.8, -1.0)
            _draw_sdf_line_height(hmap, (xb, z_to_y(1.18)), (xb, yb), 1.8, -1.0)
        else:
            # Left rear fuel filler door seam
            fxa, fxb = y_to_x(-3.75), y_to_x(-4.18)
            fya, fyb = z_to_y(0.92), z_to_y(0.56)
            _draw_sdf_line_height(hmap, (fxa, fya), (fxb, fya), 1.5, -0.85)
            _draw_sdf_line_height(hmap, (fxa, fyb), (fxb, fyb), 1.5, -0.85)
            _draw_sdf_line_height(hmap, (fxa, fya), (fxa, fyb), 1.5, -0.85)
            _draw_sdf_line_height(hmap, (fxb, fya), (fxb, fyb), 1.5, -0.85)

    # Front Fascia AO & Bumper / Access Hood Seams
    fx0, fy0, fx1, fy1 = [int(v // 2) for v in bp.LIVERY_BOX_FRONT]
    fcx = 0.5 * (fx0 + fx1)
    px_f = np.arange(fx0, fx1, dtype=np.float32)[None, :]
    py_f = np.arange(fy0, fy1, dtype=np.float32)[:, None]
    xw_f = (fcx - px_f) / s
    zw_f = (fy1 - py_f) / s
    ao[fy0:fy1, fx0:fx1] = np.minimum(ao[fy0:fy1, fx0:fx1], 0.72 + 0.28 * np.clip((zw_f - 0.30) / 0.16, 0.0, 1.0))
    # Subtle recess AO around headlights & grille
    d_gr = np.sqrt((xw_f / 0.52) ** 2 + ((zw_f - 0.72) / 0.18) ** 2)
    ao[fy0:fy1, fx0:fx1] = np.minimum(ao[fy0:fy1, fx0:fx1], 0.62 + 0.38 * np.clip((d_gr - 0.85) / 0.35, 0.0, 1.0))
    _draw_sdf_line_height(hmap, (fx0 + 8, fy1 - 0.56 * s), (fx1 - 8, fy1 - 0.56 * s), 1.6, -0.85)
    _draw_sdf_line_height(hmap, (fcx - 0.62 * s, fy1 - 1.24 * s), (fcx + 0.62 * s, fy1 - 1.24 * s), 1.5, -0.75)

    # Rear Panel AO & Stepped Bumper Seam ONLY (zero oversized ghost U-seam — the real
    # 3D engine hatch U-seam already exists physically at X in [-0.470..+0.470], Z_top=1.882m!)
    tx0, ty0, tx1, ty1 = [int(v // 2) for v in bp.LIVERY_BOX_REAR]
    py_r = np.arange(ty0, ty1, dtype=np.float32)[:, None]
    zw_r = (ty1 - py_r) / s
    ao[ty0:ty1, tx0:tx1] = np.minimum(ao[ty0:ty1, tx0:tx1], 0.70 + 0.30 * np.clip((zw_r - 0.30) / 0.18, 0.0, 1.0))
    _draw_sdf_line_height(hmap, (tx0 + 8, ty1 - 0.50 * s), (tx1 - 8, ty1 - 0.50 * s), 1.6, -0.85)

    # ROOF (`LIVERY_BOX_ROOF`) soft AO outline around exterior rear roof hatch (Y=-2.70m, |X|<=0.32m)
    rx0, ry0, rx1, ry1 = [int(v // 2) for v in bp.LIVERY_BOX_ROOF]
    rcy = 0.5 * (ry0 + ry1)
    hx_c = rx0 + (bp.Y_FRONT - bp.ROOF_HATCH_REAR_EXT_Y) * s
    px_rf = np.arange(rx0, rx1, dtype=np.float32)[None, :]
    py_rf = np.arange(ry0, ry1, dtype=np.float32)[:, None]
    dh_x = np.abs(px_rf - hx_c) - 0.275 * s
    dh_y = np.abs(py_rf - rcy) - 0.315 * s
    d_hatch = np.maximum(dh_x, dh_y)
    hatch_ao = np.where((d_hatch > -2.0) & (d_hatch < 10.0), 0.78 + 0.22 * np.clip(np.abs(d_hatch) / 9.0, 0.0, 1.0), 1.0)
    ao[ry0:ry1, rx0:rx1] = np.minimum(ao[ry0:ry1, rx0:rx1], hatch_ao.astype(np.float32))

    # CHI TIET (`LIVERY_BOX_DETAIL`) — OEM 3D Roof AC Pod:
    # Soft radial AO rings around the 3 circular condenser fan wells (Y=+2.02, +1.32, +0.62, R=0.285m)
    # + subtle maintenance panel seam grooves & perimeter fairing AO!
    dx0, dy0, dx1, dy1 = [int(v // 2) for v in bp.LIVERY_BOX_DETAIL]
    px_d = np.arange(dx0, dx1, dtype=np.float32)[None, :]
    py_d = np.arange(dy0, dy1, dtype=np.float32)[:, None]
    inner_x0, inner_x1 = dx0 + 8.0, dx1 - 8.0
    inner_y0, inner_y1 = dy0 + 9.0, dy1 - 9.0
    fy_d = (px_d - inner_x0) / max(inner_x1 - inner_x0, 1.0)
    fx_d = (py_d - inner_y0) / max(inner_y1 - inner_y0, 1.0)
    yw_d = bp.AC_Y_FRONT - fy_d * (bp.AC_Y_FRONT - bp.AC_Y_REAR)
    xw_d = 0.78 - fx_d * 1.56
    sub_ac_ao = ao[dy0:dy1, dx0:dx1]

    # Soft radial ambient occlusion around all 3 circular fan well lips (R=0.285m)
    for y_fan in bp.AC_FAN_CENTERS_Y:
        dist_f = np.sqrt(xw_d ** 2 + (yw_d - y_fan) ** 2)
        fan_ao = 0.62 + 0.38 * np.clip((dist_f - (bp.AC_FAN_RADIUS - 0.015)) / 0.075, 0.0, 1.0)
        sub_ac_ao[:] = np.minimum(sub_ac_ao, fan_ao)

    # Soft AO along outer aerodynamic fairing perimeter & recessed louver shoulders (|X| in 0.42..0.68)
    edge_ao = 0.80 + 0.20 * np.clip((0.78 - np.abs(xw_d)) / 0.14, 0.0, 1.0)
    sub_ac_ao[:] = np.minimum(sub_ac_ao, edge_ao)

    # Crisp subtle service-hatch panel seams across AC shroud normal map!
    def ac_to_px(xw_v, yw_v):
        fy_v = (bp.AC_Y_FRONT - yw_v) / (bp.AC_Y_FRONT - bp.AC_Y_REAR)
        fx_v = (0.78 - xw_v) / 1.56
        return (inner_x0 + fy_v * (inner_x1 - inner_x0), inner_y0 + fx_v * (inner_y1 - inner_y0))

    for y_div in (2.37, 1.67, 0.97, 0.27):
        _draw_sdf_line_height(hmap, ac_to_px(-0.70, y_div), ac_to_px(0.70, y_div), 1.3, -0.55)
    for x_seam in (-0.35, 0.35):
        _draw_sdf_line_height(hmap, ac_to_px(x_seam, 2.37), ac_to_px(x_seam, 0.27), 1.3, -0.55)

    ao_rgb = np.repeat(np.clip(ao, 0.0, 1.0)[:, :, None], 3, axis=2)
    nrm_rgb = _heightfield_to_normal_rgb(hmap, strength=2.6, wrap=False)

    img_ao = _save_topdown_rgb_png(
        "vn_bluesky_45_body_ao", ao_rgb, bp.M06_BODY_AO_PNG, colorspace="Non-Color", keep_packed=True
    )
    img_nrm = _save_topdown_rgb_png(
        "vn_bluesky_45_seams_normal", nrm_rgb, bp.M06_SEAMS_NORMAL_PNG, colorspace="Non-Color", keep_packed=True
    )
    return img_ao, img_nrm


def generate_tire_albedo_and_normal() -> tuple:
    """Generate 512x512 Square PoT Commercial 295/80R22.5 Tire Albedo + Normal Map:
      - Top half    (y in [0..236],   v in [0.54..1.00]): 4 longitudinal circumferential grooves,
        zig-zag center sipes & heavy shoulder lug blocks (horizontally seamless!).
      - Bottom half (y in [256..512], v in [0.00..0.50]): polar-unwrapped sidewall w/ shoulder
        buttress blocks, concentric bead rings & embossed 'VIETBUS RADIAL 295/80R22.5' relief!"""
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    albedo = np.empty((sz, sz, 3), dtype=np.float32)
    # Vulcanized matte charcoal-rubber base (#1E2024)
    albedo[:, :, 0] = 0.118
    albedo[:, :, 1] = 0.124
    albedo[:, :, 2] = 0.140
    hmap = np.zeros((sz, sz), dtype=np.float32)

    # --- TOP HALF: TREAD (y in [0..244]) ---
    ty = yy[:248, :]
    tx = xx[:248, :]
    # 4 deep longitudinal rain grooves across tire width (centered at rows 60, 102, 146, 188)
    groove_centers = (58.0, 100.0, 148.0, 190.0)
    g_mask = np.zeros_like(ty)
    for gc in groove_centers:
        # Subtle zig-zag edge modulation (periodic in x with period 32px)
        zig = 2.2 * np.sin(2.0 * math.pi * tx / 32.0)
        d = np.abs(ty - (gc + zig))
        g_mask = np.maximum(g_mask, np.clip((6.2 - d) / 2.2, 0.0, 1.0))

    # Transverse heavy shoulder lug notches (y < 52 or y > 196)
    sh_mask = ((ty < 52.0) | (ty > 196.0)).astype(np.float32)
    lug_phase = (tx + 0.35 * np.abs(ty - 124.0)) % 32.0
    lug_groove = np.clip((5.5 - np.abs(lug_phase - 16.0)) / 1.8, 0.0, 1.0) * sh_mask

    # Fine angled rib sipes across center ribs (58 < y < 190)
    mid_mask = ((ty > 64.0) & (ty < 184.0)).astype(np.float32)
    sipe_phase = (tx - 0.55 * ty) % 32.0
    sipes = np.clip((2.0 - np.abs(sipe_phase - 16.0)) / 1.2, 0.0, 1.0) * mid_mask * 0.55

    tread_depth = np.clip(g_mask + lug_groove * 0.85 + sipes * 0.45, 0.0, 1.0)
    hmap[:248, :] = -1.0 * tread_depth
    # Slight dry-road dusting on raised tread crowns, deep dark rubber inside grooves
    wear = (1.0 - tread_depth) * (0.025 + 0.015 * np.exp(-((ty - 124.0) / 70.0) ** 2))
    albedo[:248, :, 0] = np.clip(0.112 - 0.055 * tread_depth + wear, 0.03, 0.30)
    albedo[:248, :, 1] = np.clip(0.118 - 0.058 * tread_depth + wear, 0.03, 0.30)
    albedo[:248, :, 2] = np.clip(0.132 - 0.062 * tread_depth + wear, 0.03, 0.32)

    # --- BOTTOM HALF: SIDEWALL (y in [256..512], v=0.47 top shoulder -> v=0.03 bottom bead) ---
    sy = yy[256:, :]
    sx = xx[256:, :]
    # Shoulder buttress blocks near top of sidewall (y in [264..312])
    but_v = np.clip((310.0 - sy) / 6.0, 0.0, 1.0) * np.clip((sy - 264.0) / 6.0, 0.0, 1.0)
    but_u = np.clip(0.5 + 0.5 * np.cos(2.0 * math.pi * sx / 16.0), 0.0, 1.0)
    hmap[256:, :] += 0.32 * but_v * but_u

    # Concentric sidewall molded scuff ribs & bead ring
    for ry, amp in ((324.0, 0.40), (336.0, -0.25), (434.0, 0.35), (476.0, 0.45)):
        hmap[256:, :] += amp * np.exp(-((sy - ry) / 2.6) ** 2)

    # Embossed sidewall commercial lettering: "VIETBUS RADIAL  295/80R22.5"
    _draw_text_height(hmap, "VIETBUS RADIAL", 140.0, 382.0, 12.0, 24.0, 2.2, +0.62, spacing=1.22)
    _draw_text_height(hmap, "295/80R22.5", 386.0, 382.0, 12.0, 24.0, 2.2, +0.62, spacing=1.22)

    # Subtle satin-charcoal highlight over embossed rubber relief (never garish white!)
    emboss_hi = np.clip(hmap[256:, :], 0.0, 1.0)
    albedo[256:, :, 0] = np.clip(0.115 + 0.055 * emboss_hi, 0.04, 0.28)
    albedo[256:, :, 1] = np.clip(0.120 + 0.058 * emboss_hi, 0.04, 0.28)
    albedo[256:, :, 2] = np.clip(0.135 + 0.062 * emboss_hi, 0.04, 0.30)

    nrm_rgb = _heightfield_to_normal_rgb(hmap, strength=3.4, wrap=True)
    img_alb = _save_topdown_rgb_png(
        "bluesky_tire_albedo", albedo, TIRE_ALBEDO_PNG, colorspace="sRGB", keep_packed=True
    )
    img_nrm = _save_topdown_rgb_png(
        "bluesky_tire_normal", nrm_rgb, TIRE_NORMAL_PNG, colorspace="Non-Color", keep_packed=True
    )
    return img_alb, img_nrm


def generate_vinyl_micrograin_normal() -> bpy.types.Image:
    """Generate seamless tileable 512x512 Non-Color automotive soft-touch vinyl & Nappa
    steering-wheel leather micro-grain normal map (pure NumPy, zero PIL!)."""
    sz = 512
    rng = np.random.default_rng(450601)
    # Periodic multi-octave value noise via FFT low/band-pass filtering (100% seamless tile!)
    white = rng.standard_normal((sz, sz)).astype(np.float32)
    fx = np.fft.fftfreq(sz)[None, :]
    fy = np.fft.fftfreq(sz)[:, None]
    fr = np.sqrt(fx * fx + fy * fy)

    # Cellular leather pebble band (spatial freq ~ 18..48 cycles per tile -> ~2.5mm grain at 8 rep/m)
    bp_pebble = np.exp(-((fr - 0.075) / 0.032) ** 2)
    # Ultra-fine leather pore texture (~ 60..130 cycles per tile)
    bp_pore = np.exp(-((fr - 0.19) / 0.060) ** 2) * 0.45

    spec = np.fft.fft2(white)
    pebble = np.real(np.fft.ifft2(spec * bp_pebble)).astype(np.float32)
    pores = np.real(np.fft.ifft2(spec * bp_pore)).astype(np.float32)
    pebble /= max(float(np.std(pebble)), 1e-6)
    pores /= max(float(np.std(pores)), 1e-6)

    # Soft rounded leather pebbles (concave crevices via soft abs)
    hmap = (1.0 - np.abs(np.tanh(pebble * 0.85))) * 0.72 + pores * 0.28
    nrm_rgb = _heightfield_to_normal_rgb(hmap, strength=1.45, wrap=True)
    return _save_topdown_rgb_png(
        "bluesky_vinyl_normal", nrm_rgb, VINYL_NORMAL_PNG, colorspace="Non-Color", keep_packed=True
    )


def _load_blender_image_topdown_rgb(img_name: str, fallback_path: str) -> np.ndarray:
    """Read an existing Blender image (or PNG from disk) as top-down (H, W, 3) float32 sRGB."""
    img = bpy.data.images.get(img_name)
    if img is None and os.path.exists(fallback_path):
        img = bpy.data.images.load(fallback_path)
    assert img is not None, f"Missing source image {img_name} ({fallback_path})"
    w, h = img.size[0], img.size[1]
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))[:, :, :3]
    return np.flipud(arr).copy()


def generate_consolidated_interior_atlases() -> tuple:
    """Pack existing crisp M03/M04/M05 textures into TWO 1024x1024 Square PoT atlases:
      1. bluesky_cabin_fabrics_1024.png (sRGB):
           - Top half (y=[0..512], v=[0.5..1.0]): exact M04/M05 softened burgundy velvet
             (left) + fine wine-red speckled vinyl floor & safety-yellow edge (right)
           - Bottom-Left  (x=[0..512], y=[512..1024]): royal-blue woven pleated curtain textile
           - Bottom-Right (x=[512..1024], y=[512..1024]): light architectural grey suede/ABS
      2. bluesky_cockpit_ui_atlas_1024.png + bluesky_cockpit_ui_emissive_1024.png (sRGB):
           - Top-Left     (x=[0..512], y=[0..512]): exact 512x512 cockpit gauges/7"/pods/icons/AC
           - Top-Right    (x=[512..1024], y=[0..512]): exact 512x512 VN plates 51B-450.26 (0 emissive!)
           - Bottom-Left  (x=[0..512], y=[512..768]): exact 512x256 VIETBUS EXPRESS 24" cabin TV
           - Bottom-Right (x=[512..1024], y=[512..1024]): 3 luminous cabin LED tiles (Blue/Warm/White)"""
    # --- 1. CABIN FABRICS 1024x1024 ---
    fab = np.empty((1024, 1024, 3), dtype=np.float32)
    red_src = _load_blender_image_topdown_rgb(
        "bluesky_interior_red_floor_512x256",
        os.path.join(bp.TEXTURES_DIR, "bluesky_interior_red_floor_512x256.png"),
    )
    assert red_src.shape == (512, 1024, 3), f"Unexpected red floor atlas shape: {red_src.shape}"
    fab[0:512, 0:1024, :] = red_src

    # Bottom-Left: Royal-Blue woven pleated curtain (#1B4CC4 in sRGB = 0.106, 0.298, 0.769)
    yy, xx = np.mgrid[0:512, 0:512].astype(np.float32)
    twill = 0.014 * np.sin(xx * 0.95) + 0.008 * np.sin((xx + yy) * 1.4)
    fab[512:1024, 0:512, 0] = np.clip(0.105 + twill * 0.45, 0.0, 1.0)
    fab[512:1024, 0:512, 1] = np.clip(0.298 + twill * 0.65, 0.0, 1.0)
    fab[512:1024, 0:512, 2] = np.clip(0.768 + twill, 0.0, 1.0)

    # Bottom-Right: Light architectural grey cabin suede/ABS (#A6ADB8 in sRGB = 0.651, 0.678, 0.722)
    rng = np.random.default_rng(450602)
    suede_noise = (rng.random((512, 512)).astype(np.float32) - 0.5) * 0.022
    fab[512:1024, 512:1024, 0] = np.clip(0.651 + suede_noise, 0.0, 1.0)
    fab[512:1024, 512:1024, 1] = np.clip(0.678 + suede_noise, 0.0, 1.0)
    fab[512:1024, 512:1024, 2] = np.clip(0.722 + suede_noise, 0.0, 1.0)

    img_fab = _save_topdown_rgb_png(
        "bluesky_cabin_fabrics_1024", fab, CABIN_FABRICS_PNG, colorspace="sRGB", keep_packed=True
    )

    # --- 2. COCKPIT UI + PLATES + TV + 3 CABIN LEDS 1024x1024 (ALBEDO + EMISSIVE) ---
    ui_alb = np.zeros((1024, 1024, 3), dtype=np.float32)
    ui_emi = np.zeros((1024, 1024, 3), dtype=np.float32)

    cockpit_src = _load_blender_image_topdown_rgb(
        "bluesky_cockpit_atlas_512x512",
        os.path.join(bp.TEXTURES_DIR, "bluesky_cockpit_atlas_512x512.png"),
    )
    plate_src = _load_blender_image_topdown_rgb(
        "vn_plate_atlas_51B45026",
        os.path.join(bp.TEXTURES_DIR, "vn_plate_atlas_51B45026.png"),
    )
    tv_src = _load_blender_image_topdown_rgb(
        "bluesky_cabin_tv_led_512x256",
        os.path.join(bp.TEXTURES_DIR, "bluesky_cabin_tv_led_512x256.png"),
    )
    assert cockpit_src.shape == (512, 512, 3), f"Unexpected cockpit atlas: {cockpit_src.shape}"
    assert plate_src.shape == (512, 512, 3), f"Unexpected plate atlas: {plate_src.shape}"
    assert tv_src.shape == (256, 512, 3), f"Unexpected TV atlas: {tv_src.shape}"

    # Top-Left: Cockpit Gauges / 7" Screen / Wheel Pods / 8 Switches / Mini AC
    ui_alb[0:512, 0:512, :] = cockpit_src
    # Preserve exact Rev 8 perceived brightness (Strength=2.0 * 0.48^2.2 linear? Remember sRGB 0.72 -> ~0.48 linear!)
    ui_emi[0:512, 0:512, :] = np.clip(cockpit_src * 0.72, 0.0, 1.0)

    # Top-Right: VN Yellow License Plates 51B-450.26 -> STRICTLY ZERO EMISSIVE!
    ui_alb[0:512, 512:1024, :] = plate_src
    ui_emi[0:512, 512:1024, :] = 0.0

    # Bottom-Left upper (y=[512..768], v=[0.25..0.50]): 24" VIETBUS EXPRESS Cabin TV
    ui_alb[512:768, 0:512, :] = tv_src
    ui_emi[512:768, 0:512, :] = np.clip(tv_src * 0.85, 0.0, 1.0)
    # Bottom-Left lower padding (y=[768..1024]): clean dark navy bezel fill
    ui_alb[768:1024, 0:512, :] = (0.025, 0.055, 0.115)
    ui_emi[768:1024, 0:512, :] = 0.0

    # Bottom-Right (x=[512..1024], y=[512..1024], v=[0.0..0.5]): 3 padded glowing Cabin LED tiles!
    #   Tile 1 (x=[512..682]): Cabin Blue LED  (#28A8FF -> sRGB 0.157, 0.659, 1.000)
    #   Tile 2 (x=[682..852]): Cabin Warm LED  (#FFB248 -> sRGB 1.000, 0.698, 0.282)
    #   Tile 3 (x=[852..1024]): Cabin White LED (#F4FAFF -> sRGB 0.957, 0.980, 1.000)
    for (tx0, tx1, col) in (
        (512, 682, (0.157, 0.659, 1.000)),
        (682, 852, (1.000, 0.698, 0.282)),
        (852, 1024, (0.957, 0.980, 1.000)),
    ):
        ui_alb[512:1024, tx0:tx1, :] = col
        ui_emi[512:1024, tx0:tx1, :] = col

    img_ui_alb = _save_topdown_rgb_png(
        "bluesky_cockpit_ui_atlas_1024", ui_alb, COCKPIT_UI_ALBEDO_PNG, colorspace="sRGB", keep_packed=True
    )
    img_ui_emi = _save_topdown_rgb_png(
        "bluesky_cockpit_ui_emissive_1024", ui_emi, COCKPIT_UI_EMISSIVE_PNG, colorspace="sRGB", keep_packed=True
    )
    return img_fab, img_ui_alb, img_ui_emi


# ---------------------------------------------------------------------------
# 3. Build / Upgrade Consolidated 16 Materials (glTF 2.0 + Godot 4.7.2 Clean!)
# ---------------------------------------------------------------------------
def _get_or_create_gltf_ao_node_group() -> bpy.types.NodeTree:
    """Create the official Blender 5.3 'glTF Material Output' node group with all standard
    glTF sockets ('Occlusion', 'Thickness', 'Iridescence Factor', 'Iridescence Thickness')
    so both glTF export AND glTF re-import work cleanly in Blender 5.3 & Godot 4.7.2."""
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new(name="glTF Material Output", type="ShaderNodeTree")
    existing = {
        getattr(item, "name", "")
        for item in ng.interface.items_tree
        if getattr(item, "in_out", "") == "INPUT"
    }
    for s_name in ("Occlusion", "Thickness", "Iridescence Factor", "Iridescence Thickness"):
        if s_name not in existing:
            ng.interface.new_socket(name=s_name, in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def _reset_principled_material(mat: bpy.types.Material):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (380, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (60, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf, out


def _add_tex_node(nt, img: bpy.types.Image, loc: tuple):
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    tn.location = loc
    return tn


def _add_normal_map_chain(nt, bsdf, img_nrm: bpy.types.Image, strength: float, loc_y: float = -280.0):
    tn = _add_tex_node(nt, img_nrm, (-560, loc_y))
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.location = (-220, loc_y)
    nrm.inputs["Strength"].default_value = strength
    nt.links.new(tn.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return tn, nrm


def build_consolidated_16_materials(textures: dict) -> dict:
    """Configure the exact 16 mobile-optimized PBR materials with 100% Square PoT maps."""
    mats = {}

    def get_mat(name: str) -> bpy.types.Material:
        m = bpy.data.materials.get(name)
        if m is None:
            m = bpy.data.materials.new(name=name)
        mats[name] = m
        return m

    # 1. livery_body: 2048x2048 default skin + 1024x1024 independent AO + 1024x1024 seam Normal
    m_body = get_mat("livery_body")
    nt, bsdf, _ = _reset_principled_material(m_body)
    tn_alb = _add_tex_node(nt, textures["livery_default"], (-320, 140))
    nt.links.new(tn_alb.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.20
    bsdf.inputs["Roughness"].default_value = 0.20
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    _add_normal_map_chain(nt, bsdf, textures["body_seams_normal"], strength=0.55, loc_y=-240.0)
    # Wire livery-independent AO strictly to glTF Material Output -> Occlusion (never baked into albedo!)
    gltf_ng = _get_or_create_gltf_ao_node_group()
    ao_out = nt.nodes.new("ShaderNodeGroup")
    ao_out.node_tree = gltf_ng
    ao_out.location = (380, -240)
    tn_ao = _add_tex_node(nt, textures["body_ao"], (-320, -520))
    nt.links.new(tn_ao.outputs["Color"], ao_out.inputs["Occlusion"])

    # 2. mat_glass_windshield (Alpha=0.22 light emerald clear front glazing)
    m_ws = get_mat("mat_glass_windshield")
    nt, bsdf, _ = _reset_principled_material(m_ws)
    c_ws = bp.hex_to_linear_rgba("#142826", 1.0)
    bsdf.inputs["Base Color"].default_value = c_ws
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.025
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Alpha"].default_value = 0.22
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
    m_ws.diffuse_color = (c_ws[0], c_ws[1], c_ws[2], 0.22)

    # 3. mat_glass_tinted (Alpha=0.46 emerald automotive side/rear glass)
    m_gt = get_mat("mat_glass_tinted")
    nt, bsdf, _ = _reset_principled_material(m_gt)
    c_gt = bp.hex_to_linear_rgba("#102422", 1.0)
    bsdf.inputs["Base Color"].default_value = c_gt
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.025
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Alpha"].default_value = 0.46
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.90
    m_gt.diffuse_color = (c_gt[0], c_gt[1], c_gt[2], 0.46)

    # 4. mat_lens_clear (Alpha=0.055 crystal-clear anti-haze polycarbonate: jet-black crisp gauges
    #    with subtle luxury glass highlight, sparkling Bi-LEDs & deep ruby-red taillights!)
    m_lc = get_mat("mat_lens_clear")
    nt, bsdf, _ = _reset_principled_material(m_lc)
    c_lc = bp.hex_to_linear_rgba("#04080C", 1.0)
    bsdf.inputs["Base Color"].default_value = c_lc
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.012
    bsdf.inputs["IOR"].default_value = 1.50
    bsdf.inputs["Alpha"].default_value = 0.055
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.65
    m_lc.diffuse_color = (c_lc[0], c_lc[1], c_lc[2], 0.055)

    # 5. mat_trim_black (A-pillars, mirror arms, wipers, gaskets, wheelwells, underbody chassis)
    m_tb = get_mat("mat_trim_black")
    nt, bsdf, _ = _reset_principled_material(m_tb)
    c_tb = bp.hex_to_linear_rgba("#14161A", 1.0)
    bsdf.inputs["Base Color"].default_value = c_tb
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.36
    m_tb.diffuse_color = c_tb

    # 6. mat_tire_rubber (512x512 tire albedo + radial tread & embossed sidewall normal!)
    m_tr = get_mat("mat_tire_rubber")
    nt, bsdf, _ = _reset_principled_material(m_tr)
    tn_ta = _add_tex_node(nt, textures["tire_albedo"], (-320, 120))
    nt.links.new(tn_ta.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.84
    _add_normal_map_chain(nt, bsdf, textures["tire_normal"], strength=0.88, loc_y=-240.0)

    # 7. mat_rim_alloy (Forged Alcoa alloy rims + satin metallic hardware / seat frames)
    m_ra = get_mat("mat_rim_alloy")
    nt, bsdf, _ = _reset_principled_material(m_ra)
    c_ra = bp.hex_to_linear_rgba("#B8C0CA", 1.0)
    bsdf.inputs["Base Color"].default_value = c_ra
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.24
    m_ra.diffuse_color = c_ra

    # 8. mat_exhaust_chrome (Mirror-polished chrome grille bar, emblems, tailpipe, wheel U-bezel, sill trim)
    m_ch = get_mat("mat_exhaust_chrome")
    nt, bsdf, _ = _reset_principled_material(m_ch)
    c_ch = bp.hex_to_linear_rgba("#DCE4EE", 1.0)
    bsdf.inputs["Base Color"].default_value = c_ch
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.13
    m_ch.diffuse_color = c_ch

    # 9. mat_led_white (Headlamp Bi-LED projectors, DRLs, reverse lights)
    m_lw = get_mat("mat_led_white")
    nt, bsdf, _ = _reset_principled_material(m_lw)
    c_lw = bp.hex_to_linear_rgba("#F4FAFF", 1.0)
    bsdf.inputs["Base Color"].default_value = c_lw
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.12
    bsdf.inputs["Emission Color"].default_value = bp.hex_to_linear_rgba("#EEF6FF", 1.0)
    bsdf.inputs["Emission Strength"].default_value = 2.5
    m_lw.diffuse_color = c_lw

    # 10. mat_lens_red (Deep ruby-red coach taillights, wing spoiler brake LEDs, reflectors, needles)
    m_lr = get_mat("mat_lens_red")
    nt, bsdf, _ = _reset_principled_material(m_lr)
    c_lr = bp.hex_to_linear_rgba("#9E0610", 1.0)
    bsdf.inputs["Base Color"].default_value = c_lr
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.06
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.80
    bsdf.inputs["Emission Color"].default_value = bp.hex_to_linear_rgba("#D80814", 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.35
    m_lr.diffuse_color = c_lr

    # 11. mat_lens_amber (Turn signals, 19cm roof amber markers, side markers, luggage reflectors)
    m_la = get_mat("mat_lens_amber")
    nt, bsdf, _ = _reset_principled_material(m_la)
    c_la = bp.hex_to_linear_rgba("#E87C08", 1.0)
    bsdf.inputs["Base Color"].default_value = c_la
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.10
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.60
    bsdf.inputs["Emission Color"].default_value = bp.hex_to_linear_rgba("#FF8E12", 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.9
    m_la.diffuse_color = c_la

    # 12. mat_mirror_glass (EXCLUSIVE to MirrorSurface_L/R w/ planar [0..1] UV for live Godot SubViewports!)
    m_mg = get_mat("mat_mirror_glass")
    nt, bsdf, _ = _reset_principled_material(m_mg)
    c_mg = bp.hex_to_linear_rgba("#DCE4EC", 1.0)
    bsdf.inputs["Base Color"].default_value = c_mg
    bsdf.inputs["Metallic"].default_value = 0.98
    bsdf.inputs["Roughness"].default_value = 0.02
    m_mg.diffuse_color = c_mg

    # 13. mat_dash_vinyl (OEM dark matte soft-touch dashboard + steering wheel w/ 512x512 micro-grain normal!)
    m_dv = get_mat("mat_dash_vinyl")
    nt, bsdf, _ = _reset_principled_material(m_dv)
    c_dv = bp.hex_to_linear_rgba("#1C1F24", 1.0)
    bsdf.inputs["Base Color"].default_value = c_dv
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.66
    _add_normal_map_chain(nt, bsdf, textures["vinyl_normal"], strength=0.32, loc_y=-240.0)
    m_dv.diffuse_color = c_dv

    # 14. mat_dash_trim (Molded titanium-grey crescent switch wings — swappable to Wood/Carbon in Godot!)
    m_dt = get_mat("mat_dash_trim")
    nt, bsdf, _ = _reset_principled_material(m_dt)
    c_dt = bp.hex_to_linear_rgba("#54585E", 1.0)
    bsdf.inputs["Base Color"].default_value = c_dt
    bsdf.inputs["Metallic"].default_value = 0.28
    bsdf.inputs["Roughness"].default_value = 0.30
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.25
    m_dt.diffuse_color = c_dt

    # 15. mat_cabin_fabrics (1024x1024 Square PoT atlas: red velvet seats + wine floor + blue curtains + grey suede)
    m_cf = get_mat("mat_cabin_fabrics")
    nt, bsdf, _ = _reset_principled_material(m_cf)
    tn_cf = _add_tex_node(nt, textures["cabin_fabrics"], (-320, 120))
    nt.links.new(tn_cf.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.78

    # 16. mat_cockpit_ui_atlas (1024x1024 Square PoT Albedo + Emissive: gauges, 7", pods, buttons,
    #     mini-AC, non-emissive VN yellow plates 51B-450.26, 24" cabin TV, 3 glowing cabin LEDs!)
    m_ui = get_mat("mat_cockpit_ui_atlas")
    nt, bsdf, _ = _reset_principled_material(m_ui)
    tn_ua = _add_tex_node(nt, textures["cockpit_ui_albedo"], (-340, 160))
    tn_ue = _add_tex_node(nt, textures["cockpit_ui_emissive"], (-340, -180))
    nt.links.new(tn_ua.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tn_ue.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Emission Strength"].default_value = 2.0

    assert len(mats) == 16 and set(mats.keys()) == set(bp.M06_FINAL_MATERIALS)
    # P1 Mobile GPU Culling Mandate: enforce use_backface_culling = True on 16/16 materials
    # so exported glTF 2.0 sets doubleSided = False across 100% of surfaces!
    for m in mats.values():
        m.use_backface_culling = True
    return mats


def remap_all_meshes_to_16_materials(mats16: dict) -> None:
    """Remap every unique mesh data-block cleanly from 24 materials -> 16 materials, remapping
    all atlas UVs with exact sub-pixel fidelity and ensuring non-degenerate UVs on every face!"""
    # Map each unique mesh data-block to one representative object (preserving instancing!)
    mesh_to_rep_obj = {}
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type == "MESH" and obj.data not in mesh_to_rep_obj:
            mesh_to_rep_obj[obj.data] = obj

    for me, rep_obj in mesh_to_rep_obj.items():
        oname = rep_obj.name
        uv_layer = ensure_single_uv_map_name(me, "UVMap")
        uv_data = uv_layer.data
        old_mats = [m.name if m else "" for m in me.materials]

        # Track new material name per polygon + UV processing category
        new_poly_mat = []
        triplanar_groups = {}  # key -> list of poly indices
        mw = rep_obj.matrix_world

        for pi, poly in enumerate(me.polygons):
            old_name = old_mats[poly.material_index] if poly.material_index < len(old_mats) else ""
            target = old_name

            if old_name in ("livery_body", "mat_ac_white"):
                target = "livery_body"
                # Already unwrapped in unwrap_livery_body_bussid()!
            elif old_name == "mat_wheelwell_dark":
                target = "mat_trim_black"
                triplanar_groups.setdefault(("box", 1.0, None, None), []).append(pi)
            elif old_name == "mat_tire_rubber":
                if oname in ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"):
                    target = "mat_tire_rubber"
                    # Already unwrapped in unwrap_wheels_radial_tire_uv()!
                else:
                    # Mudflaps & air bellows on Chassis_Underbody -> clean satin rubber trim
                    target = "mat_trim_black"
                    triplanar_groups.setdefault(("box", 1.0, None, None), []).append(pi)
            elif old_name == "mat_chassis_steel":
                if oname in ("Chassis_Underbody", "LuggageBay_Interior", "Body_Side_Grilles_And_Seams"):
                    target = "mat_trim_black"
                else:
                    target = "mat_rim_alloy"
                triplanar_groups.setdefault(("box", 1.0, None, None), []).append(pi)
            elif old_name == "mat_mirror_glass":
                if oname in ("MirrorSurface_L", "MirrorSurface_R"):
                    target = "mat_mirror_glass"
                    # Preserve exact [0..1] UV for live Godot mirror SubViewport!
                else:
                    # Interior cabin rearview mirror -> bright chrome (keeps mat_mirror_glass exclusive!)
                    target = "mat_exhaust_chrome"
                    triplanar_groups.setdefault(("box", 2.0, None, None), []).append(pi)
            elif old_name == "mat_dash_vinyl":
                target = "mat_dash_vinyl"
                # Metric 8.0 repeats/m box UV for crisp micro-grain automotive leather/vinyl normal!
                triplanar_groups.setdefault(("box", 8.0, None, None), []).append(pi)
            elif old_name == "mat_dash_trim":
                target = "mat_dash_trim"
                # Metric 6.0 repeats/m box UV ready for runtime Wood/Carbon swap in Godot!
                triplanar_groups.setdefault(("box", 6.0, None, None), []).append(pi)
            elif old_name == "mat_seat_red":
                target = "mat_cabin_fabrics"
                # Exact affine remap into top half v in [0.506..0.994] (zero mip bleed across midline!)
                for li in poly.loop_indices:
                    u, v = uv_data[li].uv
                    uv_data[li].uv = (max(0.004, min(0.996, u)), 0.506 + max(0.0, min(1.0, v)) * 0.488)
            elif old_name == "mat_curtain_blue":
                target = "mat_cabin_fabrics"
                # Bottom-left quadrant u=[0.04..0.46], v=[0.04..0.46]
                triplanar_groups.setdefault(("box_rect", 1.0, (0.04, 0.46), (0.04, 0.46)), []).append(pi)
            elif old_name == "mat_cabin_suede":
                target = "mat_cabin_fabrics"
                # Bottom-right quadrant u=[0.54..0.96], v=[0.04..0.46]
                triplanar_groups.setdefault(("box_rect", 1.0, (0.54, 0.96), (0.04, 0.46)), []).append(pi)
            elif old_name == "mat_dash_gauges":
                target = "mat_cockpit_ui_atlas"
                # Exact affine remap into Top-Left quadrant u=[0.0..0.5], v=[0.5..1.0]!
                for li in poly.loop_indices:
                    u, v = uv_data[li].uv
                    uv_data[li].uv = (u * 0.50, 0.50 + v * 0.50)
            elif old_name == "mat_plate_yellow":
                target = "mat_cockpit_ui_atlas"
                # Exact affine remap into Top-Right quadrant u=[0.5..1.0], v=[0.5..1.0] (0 emissive!)
                for li in poly.loop_indices:
                    u, v = uv_data[li].uv
                    uv_data[li].uv = (0.50 + u * 0.50, 0.50 + v * 0.50)
            elif old_name == "mat_led_cabin_blue":
                target = "mat_cockpit_ui_atlas"
                # Check if this polygon is the 24" TV screen (u_old > 0.10) vs solid Blue LED strip
                u_max = max(uv_data[li].uv.x for li in poly.loop_indices)
                if oname == "Cabin_Overhead_TV" and u_max > 0.10:
                    for li in poly.loop_indices:
                        u, v = uv_data[li].uv
                        uv_data[li].uv = (u * 0.50, 0.25 + v * 0.25)
                else:
                    # Bottom-Right Tile 1 (Blue LED: x=[512..682] -> u=[0.52..0.64], v=[0.06..0.44])
                    triplanar_groups.setdefault(("box_rect", 1.0, (0.52, 0.64), (0.06, 0.44)), []).append(pi)
            elif old_name == "mat_led_cabin_warm":
                target = "mat_cockpit_ui_atlas"
                # Bottom-Right Tile 2 (Warm LED: x=[682..852] -> u=[0.69..0.81], v=[0.06..0.44])
                triplanar_groups.setdefault(("box_rect", 1.0, (0.69, 0.81), (0.06, 0.44)), []).append(pi)
            elif old_name == "mat_led_white":
                if oname in ("Cabin_Ceiling_LED", "Cabin_Overhead_Racks", "Roof_Hatch_Front", "Roof_Hatch_Rear"):
                    target = "mat_cockpit_ui_atlas"
                    # Bottom-Right Tile 3 (Cabin White LED: x=[852..1024] -> u=[0.86..0.98], v=[0.06..0.44])
                    triplanar_groups.setdefault(("box_rect", 1.0, (0.86, 0.98), (0.06, 0.44)), []).append(pi)
                else:
                    target = "mat_led_white"
                    triplanar_groups.setdefault(("box", 2.0, None, None), []).append(pi)
            elif old_name == "mat_lens_clear" and oname == "Dash_LCD_Surface":
                target = "mat_lens_clear"
                # Keep exact [0..1] UV on Dash_LCD_Surface!
            else:
                # Remaining clean materials (glass, lenses, trim_black, rim_alloy, exhaust_chrome)
                assert target in mats16, f"Unmapped material '{old_name}' on {oname}"
                triplanar_groups.setdefault(("box", 1.5, None, None), []).append(pi)

            new_poly_mat.append(target)

        # Apply clean non-degenerate triplanar UVs to all queued groups
        for (kind, sc, ub, vb), p_list in triplanar_groups.items():
            assign_triplanar_box_uv(
                me, p_list, uv_layer, scale=sc, u_bounds=ub, v_bounds=vb,
                world_mat=None if oname.startswith("Seat_") or oname.startswith("Cabin_Curtain_") else mw,
            )

        # Compact mesh material slots to ONLY the final materials actually used by this mesh!
        used_names = []
        name_to_idx = {}
        for nm in new_poly_mat:
            if nm not in name_to_idx:
                name_to_idx[nm] = len(used_names)
                used_names.append(nm)

        me.materials.clear()
        for nm in used_names:
            me.materials.append(mats16[nm])
        for pi, nm in enumerate(new_poly_mat):
            me.polygons[pi].material_index = name_to_idx[nm]

    # Purge all legacy unused materials and non-square legacy images!
    keep_mat_set = set(bp.M06_FINAL_MATERIALS)
    for m in list(bpy.data.materials):
        if m.name not in keep_mat_set:
            bpy.data.materials.remove(m, do_unlink=True)
    for img in list(bpy.data.images):
        if img.users == 0 and img.name not in ("Render Result", "Viewer Node"):
            bpy.data.images.remove(img)


# ---------------------------------------------------------------------------
# 4. Smart Static Mesh Merging (Preserving 100% Godot Nodes, Pivots & Instancing)
# ---------------------------------------------------------------------------
def _join_sources_into_target(target_name: str, source_names: list) -> None:
    """Join static source mesh objects into `target_name` using pure BMesh (context-free,
    100% immune to UI poll errors!), preserving `target_name`'s exact origin/pivot, world
    transform, UVMap, sharp edges, smooth flags, material assignments, and WeightedNormal!"""
    target = bpy.data.objects.get(target_name)
    assert target is not None and target.type == "MESH", f"Missing merge target: {target_name}"
    sources = []
    for sn in source_names:
        o = bpy.data.objects.get(sn)
        if o is not None and o.type == "MESH" and o != target:
            sources.append(o)
    if not sources:
        return

    t_mesh = target.data
    inv_t = target.matrix_world.inverted()
    mat_to_idx = {m.name: idx for idx, m in enumerate(t_mesh.materials) if m is not None}

    bm_t = bmesh.new()
    bm_t.from_mesh(t_mesh)
    uv_t = bm_t.loops.layers.uv.get("UVMap") or bm_t.loops.layers.uv.verify()

    for s_obj in sources:
        s_mesh = s_obj.data
        rel_xform = inv_t @ s_obj.matrix_world
        # Map source material slot index -> target material slot index
        s_mat_map = {}
        for si, sm in enumerate(s_mesh.materials):
            if sm is None:
                s_mat_map[si] = 0
                continue
            if sm.name not in mat_to_idx:
                mat_to_idx[sm.name] = len(t_mesh.materials)
                t_mesh.materials.append(sm)
            s_mat_map[si] = mat_to_idx[sm.name]

        bm_s = bmesh.new()
        bm_s.from_mesh(s_mesh)
        bmesh.ops.transform(bm_s, matrix=rel_xform, verts=bm_s.verts)
        uv_s = bm_s.loops.layers.uv.get("UVMap") or bm_s.loops.layers.uv.active

        v_map = [bm_t.verts.new(v.co) for v in bm_s.verts]
        bm_s.verts.index_update()
        bm_t.verts.ensure_lookup_table()

        sharp_pairs = set()
        for e in bm_s.edges:
            if not e.smooth:
                i0, i1 = e.verts[0].index, e.verts[1].index
                sharp_pairs.add((min(i0, i1), max(i0, i1)))

        for f in bm_s.faces:
            new_verts = [v_map[v.index] for v in f.verts]
            try:
                nf = bm_t.faces.new(new_verts)
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = s_mat_map.get(f.material_index, 0)
            if uv_s is not None:
                for l_src, l_dst in zip(f.loops, nf.loops):
                    l_dst[uv_t].uv = l_src[uv_s].uv.copy()

        bm_t.edges.ensure_lookup_table()
        for i0, i1 in sharp_pairs:
            e_dst = bm_t.edges.get((v_map[i0], v_map[i1]))
            if e_dst is not None:
                e_dst.smooth = False

        bm_s.free()
        bpy.data.objects.remove(s_obj, do_unlink=True)

    bm_t.to_mesh(t_mesh)
    bm_t.free()
    t_mesh.update()


def merge_static_submeshes() -> None:
    """Reduce mobile Draw Calls cleanly while preserving 100% of required animated Godot nodes,
    Emblems on Sockets, Glass_Exterior alpha separation, and 40-seat + 14-curtain instancing."""
    # 1. Rigidly merge door-attached trims into their respective moving door meshes (-7 draw calls!)
    _join_sources_into_target("Door_Front", ["DoorFront_Window_Trim"])
    for side in ("L", "R"):
        for idx in (1, 2, 3):
            _join_sources_into_target(
                f"LuggageDoor_{side}{idx}",
                [f"LuggageTrim_{side}{idx}"],
            )

    # 2. Merge static non-animated exterior chassis, AC hatch, luggage bay, static grilles,
    #    lamp housings, static window trim, static marker lights & plates into Body_Chassis!
    #    (Keeps Glass_Exterior, Emblems on Sockets, Light_*, Wiper_*, Mirror_*, Doors, Wheels separate!)
    static_exterior_into_body = [
        "Chassis_Underbody",
        "Roof_AC_Pod",
        "LuggageBay_Interior",
        "Body_Side_Grilles_And_Seams",
        "Front_Grille_Assembly",
        "Front_Lamp_Housings",
        "Rear_Lamp_Covers_And_Grille",
        "Marker_Lights_Exterior",
        "Window_Glazing_Trim",
        "Plate_Front_VN",
        "Plate_Rear_VN",
    ]
    _join_sources_into_target("Body_Chassis", static_exterior_into_body)

    # Clean up orphan mesh data-blocks left by joined objects
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)


# ---------------------------------------------------------------------------
# 5. Bake WeightedNormal Split Normals Directly onto Each Unique Mesh Data-Block
#    (Guarantees 100% Silky Reflections AND 40-Seat + 14-Curtain glTF Instancing!)
# ---------------------------------------------------------------------------
def bake_weighted_normals_preserving_instancing() -> None:
    """Evaluate WeightedNormal on 1 representative object per unique Mesh data-block, write
    the exact weighted loop normals into the mesh's custom split normals, and remove modifiers
    so glTF export preserves 100% mesh instancing on all 40 seats and 14 curtains!"""
    deps = bpy.context.evaluated_depsgraph_get()
    mesh_to_objs = {}
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            mesh_to_objs.setdefault(obj.data, []).append(obj)

    baked_count = 0
    for me, objs in mesh_to_objs.items():
        rep = objs[0]
        if any(md.type == "WEIGHTED_NORMAL" for md in rep.modifiers):
            eo = rep.evaluated_get(deps)
            em = eo.to_mesh()
            if len(em.loops) == len(me.loops):
                loop_nrms = [tuple(cn.vector) for cn in em.corner_normals]
            else:
                loop_nrms = None
            eo.to_mesh_clear()

            # Remove WeightedNormal modifiers from ALL instances sharing this mesh data-block
            for o in objs:
                for md in list(o.modifiers):
                    if md.type == "WEIGHTED_NORMAL":
                        o.modifiers.remove(md)

            if loop_nrms is not None:
                me.normals_split_custom_set(loop_nrms)
                baked_count += 1

    print(f"  [Normals] Baked WeightedNormal custom split normals on {baked_count} unique meshes (instancing preserved!)")


def attach_godot_pivot_extras() -> None:
    """Attach standardized Godot 4.7.2 glTF `extras` metadata directly onto key pivot nodes
    (Anchor_CockpitEye, Door_Front, LuggageDoor_L1..L3, LuggageDoor_R1..R3) prior to export."""
    eye = bpy.data.objects["Anchor_CockpitEye"]
    eye["fov_deg"] = float(bp.COCKPIT_EYE_FOV_DEG)       # 52.0
    eye["pitch_deg"] = float(bp.COCKPIT_EYE_PITCH_DEG)   # -14.0
    eye["yaw_deg"] = float(bp.COCKPIT_EYE_YAW_DEG)       # -2.0

    df = bpy.data.objects["Door_Front"]
    df["open_angle_deg"] = float(bp.DOOR_FRONT_OPEN_ANGLE_DEG)  # -118.0
    df["door_type"] = "swing_plug_rearward"

    for side in ("L", "R"):
        for idx in (1, 2, 3):
            ld = bpy.data.objects[f"LuggageDoor_{side}{idx}"]
            ld["open_angle_deg"] = 62.0
            ld["door_type"] = "luggage_lift"

    print("  [Extras] Attached Godot 4.7.2 pivot metadata to Anchor_CockpitEye, Door_Front & LuggageDoor_L1..R3")


# ---------------------------------------------------------------------------
# 6. Full Pipeline Build, Save Final Blend, Export GLB & Strict Binary/Re-Import Audit
# ---------------------------------------------------------------------------
def _verify_clean_scene_before_export() -> dict:
    """Verify topology, zero N-gons/non-manifold, scale (1,1,1), material cap <= 16,
    square PoT images, triangle cap <= 49,800, and all required Godot nodes & pivots."""
    # Remove any temporary QA collection if present
    qa_col = bpy.data.collections.get("QA_Studio")
    if qa_col is not None:
        for o in list(qa_col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(qa_col)

    # Check required Godot nodes exist
    missing = [n for n in bp.M06_REQUIRED_GODOT_NODES if bpy.data.objects.get(n) is None]
    assert not missing, f"Missing required Godot nodes: {missing}"

    # Verify exact critical pivots (closed 0 deg state!)
    df = bpy.data.objects["Door_Front"]
    assert (df.location - Vector(bp.DOOR_FRONT_PIVOT)).length < 1e-4, f"Door_Front pivot drifted: {df.location}"
    assert max(abs(a) for a in df.rotation_euler) < 1e-4, f"Door_Front not closed: {df.rotation_euler}"
    eye = bpy.data.objects["Anchor_CockpitEye"]
    assert (eye.location - Vector(bp.ANCHOR_COCKPIT_EYE)).length < 1e-4, f"Anchor_CockpitEye drifted: {eye.location}"
    assert bpy.data.objects["Emblem_Default_Front"].parent == bpy.data.objects["Socket_Emblem_Front"]
    assert bpy.data.objects["Emblem_Default_Rear"].parent == bpy.data.objects["Socket_Emblem_Rear"]

    # Check material count & exclusive MirrorSurface_L/R binding
    used_mats = set()
    mirror_glass_users = []
    total_tris = 0
    ngons = 0
    non_manifold = 0
    unapplied_scale = []
    mesh_inst_counts = {}

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if any(abs(s - 1.0) > 1e-4 for s in obj.scale):
            unapplied_scale.append(obj.name)
        me = obj.data
        mesh_inst_counts[me.name] = mesh_inst_counts.get(me.name, 0) + 1
        me.calc_loop_triangles()
        total_tris += len(me.loop_triangles)
        for m in me.materials:
            if m is not None:
                used_mats.add(m.name)
                if m.name == "mat_mirror_glass":
                    mirror_glass_users.append(obj.name)
        # Check N-gons, non-manifold & positive signed volume (outward normals) on unique meshes once
        if mesh_inst_counts[me.name] == 1:
            for p in me.polygons:
                if len(p.vertices) > 4:
                    ngons += 1
            bm = bmesh.new()
            bm.from_mesh(me)
            for e in bm.edges:
                if not e.is_manifold:
                    non_manifold += 1
            vol = bm.calc_volume(signed=True)
            bm.free()
            assert vol > -1e-6, f"Inverted outward normals (signed volume={vol:.6f}) on mesh {me.name}!"

    assert not unapplied_scale, f"Unapplied scales: {unapplied_scale}"
    assert ngons == 0, f"Found {ngons} N-gons!"
    assert non_manifold == 0, f"Found {non_manifold} non-manifold edges!"
    assert total_tris <= bp.M06_MAX_TOTAL_TRIS, f"Tris {total_tris} exceeds {bp.M06_MAX_TOTAL_TRIS}!"
    assert len(used_mats) <= bp.M06_MAX_MATERIALS, f"Materials {len(used_mats)} exceeds {bp.M06_MAX_MATERIALS}!"
    assert sorted(mirror_glass_users) == ["MirrorSurface_L", "MirrorSurface_R"], (
        f"mat_mirror_glass must be exclusive to MirrorSurface_L/R, got {mirror_glass_users}"
    )

    # Verify outward-facing normal direction on key single-sided surfaces under backface culling!
    for ms_name in ("MirrorSurface_L", "MirrorSurface_R"):
        ms_obj = bpy.data.objects[ms_name]
        rot = ms_obj.matrix_world.to_3x3()
        max_rear_ny = min((rot @ p.normal).normalized().y for p in ms_obj.data.polygons)
        assert max_rear_ny < -0.5, f"{ms_name} has no driver-facing (-Y) front face! min_ny={max_rear_ny:.3f}"
    lcd_obj = bpy.data.objects["Dash_LCD_Surface"]
    lcd_rot = lcd_obj.matrix_world.to_3x3()
    lcd_min_ny = min((lcd_rot @ p.normal).normalized().y for p in lcd_obj.data.polygons)
    assert lcd_min_ny < -0.4, f"Dash_LCD_Surface has no driver-facing (-Y) front face! min_ny={lcd_min_ny:.3f}"
    for m_name in used_mats:
        assert bpy.data.materials[m_name].use_backface_culling is True, (
            f"Material {m_name} must have use_backface_culling=True!"
        )

    # Check every packed image is Square Power-of-Two
    pot_images = []
    for img in bpy.data.images:
        if img.users > 0 and img.name not in ("Render Result", "Viewer Node"):
            w, h = img.size[0], img.size[1]
            assert w == h and w > 0 and (w & (w - 1)) == 0, f"Non-square/non-PoT image: {img.name} {w}x{h}"
            pot_images.append((img.name, w, h, img.colorspace_settings.name))

    return {
        "total_tris": total_tris,
        "material_count": len(used_mats),
        "materials": sorted(used_mats),
        "mesh_objects": sum(1 for o in bpy.data.objects if o.type == "MESH"),
        "empty_objects": sum(1 for o in bpy.data.objects if o.type == "EMPTY"),
        "unique_meshes": len(mesh_inst_counts),
        "instanced_meshes": {k: v for k, v in mesh_inst_counts.items() if v > 1},
        "pot_images": pot_images,
        "ngons": ngons,
        "non_manifold": non_manifold,
    }


def _read_png_dimensions(png_bytes: bytes) -> tuple:
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n", "Embedded image is not valid PNG!"
    w, h = struct.unpack(">II", png_bytes[16:24])
    return (w, h)


def audit_exported_glb_binary(glb_path: str) -> dict:
    """Parse raw GLB binary chunks & glTF 2.0 JSON to mathematically verify EVERY Godot 4.7.2
    contract: size < 6.5 MB, rendered tris <= 49,800, materials <= 16, Square PoT images,
    independent AO+Normal+BaseColor on livery_body, TANGENT attribute present, zero COLOR_0,
    40-seat & 14-curtain mesh instancing, all 64 Godot nodes, Y-up -Z forward bounds & Y_min=0!"""
    assert os.path.exists(glb_path), f"GLB not found: {glb_path}"
    size_bytes = os.path.getsize(glb_path)
    size_mb = size_bytes / (1024.0 * 1024.0)
    assert size_mb < bp.M06_MAX_GLB_MB, f"GLB too large: {size_mb:.2f} MB >= {bp.M06_MAX_GLB_MB} MB"

    with open(glb_path, "rb") as f:
        magic, version, total_len = struct.unpack("<4sII", f.read(12))
        assert magic == b"glTF" and version == 2, f"Invalid GLB header: {magic} v{version}"
        json_len, json_type = struct.unpack("<I4s", f.read(8))
        assert json_type == b"JSON"
        gltf = json.loads(f.read(json_len).decode("utf-8"))
        bin_len, bin_type = struct.unpack("<I4s", f.read(8))
        assert bin_type == b"BIN\x00"
        bin_chunk = f.read(bin_len)

    # 1. Check materials (<= 16), 16/16 doubleSided == False & livery_body PBR channels
    materials = gltf.get("materials", [])
    assert len(materials) <= bp.M06_MAX_MATERIALS, f"GLB materials {len(materials)} > {bp.M06_MAX_MATERIALS}"
    double_sided_mats = [m["name"] for m in materials if m.get("doubleSided", False) is not False]
    assert not double_sided_mats, f"Materials with doubleSided=True found in GLB: {double_sided_mats}"
    mat_by_name = {m["name"]: m for m in materials}
    assert "livery_body" in mat_by_name, "Missing livery_body in GLB!"
    lb = mat_by_name["livery_body"]
    assert "baseColorTexture" in lb.get("pbrMetallicRoughness", {}), "livery_body missing baseColorTexture!"
    assert "normalTexture" in lb, "livery_body missing normalTexture!"
    assert "occlusionTexture" in lb, "livery_body missing occlusionTexture!"
    # Verify AO and BaseColor use distinct texture/source indices (strictly independent!)
    texs = gltf.get("textures", [])
    bc_src = texs[lb["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]
    ao_src = texs[lb["occlusionTexture"]["index"]]["source"]
    nm_src = texs[lb["normalTexture"]["index"]]["source"]
    assert len({bc_src, ao_src, nm_src}) == 3, "livery_body BaseColor/AO/Normal must be 3 separate images!"

    # 2. Check ALL embedded images are Square Power-of-Two
    images = gltf.get("images", [])
    bviews = gltf.get("bufferViews", [])
    img_report = []
    for idx, im in enumerate(images):
        bv = bviews[im["bufferView"]]
        off = bv.get("byteOffset", 0)
        raw = bin_chunk[off:off + bv["byteLength"]]
        w, h = _read_png_dimensions(raw)
        assert w == h and (w & (w - 1)) == 0, f"GLB image #{idx} ({im.get('name')}) not Square PoT: {w}x{h}"
        img_report.append((im.get("name", f"img_{idx}"), w, h, round(len(raw) / 1024.0, 1)))

    # 3. Check total rendered triangles, mesh instancing, TANGENT presence, zero COLOR_0
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    accessors = gltf.get("accessors", [])

    def mesh_tri_count(m_idx: int) -> int:
        tris = 0
        for prim in meshes[m_idx].get("primitives", []):
            if "indices" in prim:
                tris += accessors[prim["indices"]]["count"] // 3
            else:
                tris += accessors[prim["attributes"]["POSITION"]]["count"] // 3
        return tris

    # Verify tangents on every normal-mapped / clearcoat primitive and ZERO COLOR_0 anywhere
    normal_mat_indices = {
        i for i, m in enumerate(materials)
        if ("normalTexture" in m) or ("KHR_materials_clearcoat" in m.get("extensions", {}))
    }
    tangents_ok = 0
    for m_idx, m in enumerate(meshes):
        for prim in m.get("primitives", []):
            attrs = prim.get("attributes", {})
            assert "COLOR_0" not in attrs, f"Spurious vertex COLOR_0 on mesh {m.get('name')}"
            assert "NORMAL" in attrs and "TEXCOORD_0" in attrs, f"Missing NORMAL/UV on mesh {m.get('name')}"
            if prim.get("material") in normal_mat_indices:
                assert "TANGENT" in attrs, f"Missing TANGENT on normal/clearcoat mesh {m.get('name')}"
                tangents_ok += 1

    node_by_name = {n.get("name", ""): n for n in nodes}
    missing_nodes = [nm for nm in bp.M06_REQUIRED_GODOT_NODES if nm not in node_by_name]
    assert not missing_nodes, f"GLB missing required Godot nodes: {missing_nodes}"

    # Verify Godot 4.7.2 glTF extras metadata on Anchor_CockpitEye, Door_Front & LuggageDoor_*
    eye_extras = node_by_name["Anchor_CockpitEye"].get("extras", {})
    assert abs(float(eye_extras.get("fov_deg", -1.0)) - 52.0) < 1e-4, f"Bad Anchor_CockpitEye extras: {eye_extras}"
    assert abs(float(eye_extras.get("pitch_deg", 0.0)) - (-14.0)) < 1e-4, f"Bad Anchor_CockpitEye extras: {eye_extras}"
    assert abs(float(eye_extras.get("yaw_deg", 0.0)) - (-2.0)) < 1e-4, f"Bad Anchor_CockpitEye extras: {eye_extras}"

    df_extras = node_by_name["Door_Front"].get("extras", {})
    assert abs(float(df_extras.get("open_angle_deg", 0.0)) - (-118.0)) < 1e-4, f"Bad Door_Front extras: {df_extras}"
    assert df_extras.get("door_type") == "swing_plug_rearward", f"Bad Door_Front extras: {df_extras}"

    luggage_extras_ok = 0
    for side in ("L", "R"):
        for idx in (1, 2, 3):
            ld_ex = node_by_name[f"LuggageDoor_{side}{idx}"].get("extras", {})
            assert abs(float(ld_ex.get("open_angle_deg", 0.0)) - 62.0) < 1e-4, f"Bad LuggageDoor_{side}{idx} extras: {ld_ex}"
            assert ld_ex.get("door_type") == "luggage_lift", f"Bad LuggageDoor_{side}{idx} extras: {ld_ex}"
            luggage_extras_ok += 1

    # Verify true glTF mesh instancing on 40 seats and 14 curtains!
    seat_nodes = [n for n in nodes if (n.get("name", "").startswith("Seat_L") or n.get("name", "").startswith("Seat_R")) and n.get("name") != "Seat_RearBench_5"]
    seat_mesh_ids = {n["mesh"] for n in seat_nodes if "mesh" in n}
    assert len(seat_nodes) == 40 and len(seat_mesh_ids) == 1, (
        f"40 seats must share 1 glTF mesh index! got {len(seat_nodes)} nodes, {len(seat_mesh_ids)} meshes"
    )
    curtain_nodes = [n for n in nodes if n.get("name", "").startswith("Cabin_Curtain_")]
    curtain_mesh_ids = {n["mesh"] for n in curtain_nodes if "mesh" in n}
    assert len(curtain_nodes) == 14 and len(curtain_mesh_ids) <= 2, (
        f"14 curtains must share <=2 glTF mesh indices! got {len(curtain_nodes)} nodes, {len(curtain_mesh_ids)} meshes"
    )

    # Compute exact total rendered tris across all scene nodes & exact Godot Y-up world AABB!
    parent_map = {}
    for pi, n in enumerate(nodes):
        for ci in n.get("children", []):
            parent_map[ci] = pi

    def node_world_matrix(ni: int) -> Matrix:
        n = nodes[ni]
        if "matrix" in n:
            m_raw = n["matrix"]
            # glTF matrix is column-major
            loc_m = Matrix((
                (m_raw[0], m_raw[4], m_raw[8], m_raw[12]),
                (m_raw[1], m_raw[5], m_raw[9], m_raw[13]),
                (m_raw[2], m_raw[6], m_raw[10], m_raw[14]),
                (m_raw[3], m_raw[7], m_raw[11], m_raw[15]),
            ))
        else:
            t = Vector(n.get("translation", [0.0, 0.0, 0.0]))
            q = n.get("rotation", [0.0, 0.0, 0.0, 1.0])  # glTF [x, y, z, w]
            s = Vector(n.get("scale", [1.0, 1.0, 1.0]))
            from mathutils import Quaternion
            rot_m = Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
            loc_m = Matrix.Translation(t) @ rot_m @ Matrix.Diagonal((s.x, s.y, s.z, 1.0))
        if ni in parent_map:
            return node_world_matrix(parent_map[ni]) @ loc_m
        return loc_m

    total_rendered_tris = 0
    g_min = [1e9, 1e9, 1e9]
    g_max = [-1e9, -1e9, -1e9]
    wheel_y_min = 1e9

    for ni, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        mi = n["mesh"]
        total_rendered_tris += mesh_tri_count(mi)
        wm = node_world_matrix(ni)
        for prim in meshes[mi].get("primitives", []):
            acc = accessors[prim["attributes"]["POSITION"]]
            mn, mx = acc["min"], acc["max"]
            # Check all 8 AABB corners transformed to glTF world space (Godot Y-up, -Z forward!)
            for cx in (mn[0], mx[0]):
                for cy in (mn[1], mx[1]):
                    for cz in (mn[2], mx[2]):
                        pt = wm @ Vector((cx, cy, cz))
                        for k in range(3):
                            if pt[k] < g_min[k]: g_min[k] = pt[k]
                            if pt[k] > g_max[k]: g_max[k] = pt[k]
                        if n.get("name", "").startswith("Wheel_"):
                            if pt.y < wheel_y_min:
                                wheel_y_min = pt.y

    assert total_rendered_tris <= bp.M06_MAX_TOTAL_TRIS, (
        f"GLB rendered tris {total_rendered_tris} > {bp.M06_MAX_TOTAL_TRIS}!"
    )
    assert abs(wheel_y_min) < 0.002, f"Wheel bottom Y in Godot space not 0.0: {wheel_y_min:.5f}"

    # Verify Body_Chassis length/width/height (excluding mirrors) via Body_Chassis + Wheels bounds
    # Full envelope including bunny-ear mirrors slightly wider in X; check Body_Chassis nose=-Z, tail=+Z
    bc_idx = next(i for i, n in enumerate(nodes) if n.get("name") == "Body_Chassis")
    bc_acc = accessors[meshes[nodes[bc_idx]["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
    bc_min = [1e9, 1e9, 1e9]
    bc_max = [-1e9, -1e9, -1e9]
    bc_wm = node_world_matrix(bc_idx)
    for prim in meshes[nodes[bc_idx]["mesh"]]["primitives"]:
        acc = accessors[prim["attributes"]["POSITION"]]
        for cx in (acc["min"][0], acc["max"][0]):
            for cy in (acc["min"][1], acc["max"][1]):
                for cz in (acc["min"][2], acc["max"][2]):
                    pt = bc_wm @ Vector((cx, cy, cz))
                    for k in range(3):
                        if pt[k] < bc_min[k]: bc_min[k] = pt[k]
                        if pt[k] > bc_max[k]: bc_max[k] = pt[k]
    body_w = bc_max[0] - bc_min[0]
    body_h = bc_max[1] - wheel_y_min
    body_l = bc_max[2] - bc_min[2]
    # Forward nose must be at -Z (~ -6.04m) and Rear tail at +Z (~ +6.14m)!
    assert bc_min[2] < -5.95 and bc_max[2] > 6.05, f"Wrong Godot -Z forward axis: Z={bc_min[2]:.3f}..{bc_max[2]:.3f}"

    return {
        "glb_size_mb": round(size_mb, 3),
        "glb_size_bytes": size_bytes,
        "total_rendered_tris": total_rendered_tris,
        "unique_meshes_count": len(meshes),
        "node_count": len(nodes),
        "material_count": len(materials),
        "double_sided_false_count": f"{sum(1 for m in materials if not m.get('doubleSided', False))}/{len(materials)}",
        "material_names": [m["name"] for m in materials],
        "images": img_report,
        "tangents_primitives_verified": tangents_ok,
        "seat_instancing": f"{len(seat_nodes)} nodes -> {len(seat_mesh_ids)} shared mesh",
        "curtain_instancing": f"{len(curtain_nodes)} nodes -> {len(curtain_mesh_ids)} shared meshes",
        "godot_wheel_y_min": round(wheel_y_min, 5),
        "godot_body_dims_whl": (round(body_w, 3), round(body_h, 3), round(body_l, 3)),
        "godot_body_z_range": (round(bc_min[2], 3), round(bc_max[2], 3)),
        "required_nodes_ok": f"{len(bp.M06_REQUIRED_GODOT_NODES)}/{len(bp.M06_REQUIRED_GODOT_NODES)}",
        "extras_anchor_cockpit_eye": eye_extras,
        "extras_door_front": df_extras,
        "extras_luggage_doors_verified": f"{luggage_extras_ok}/6",
    }


def _get_view3d_override() -> dict:
    """Return a valid VIEW_3D context override dict for Blender 5.3 MCP timer callbacks
    so io_scene_gltf2 export/import can access bpy.context.active_object cleanly."""
    win = bpy.context.window
    if win is None and bpy.context.window_manager.windows:
        win = bpy.context.window_manager.windows[0]
    if win is None:
        return {}
    screen = win.screen
    area = next((a for a in screen.areas if a.type == "VIEW_3D"), None)
    if area is None and screen.areas:
        area = screen.areas[0]
    region = next((r for r in area.regions if r.type == "WINDOW"), None) if area else None
    ov = {"window": win, "screen": screen}
    if area is not None:
        ov["area"] = area
    if region is not None:
        ov["region"] = region
    return ov


def build_module6_and_export() -> dict:
    """Execute complete Module 6 pipeline cleanly from bluesky_45_m05.blend -> staging/export/."""
    print("=== MODULE 6: BUSSID LIVERY UV, SQUARE PoT PBR ATLASES, 16-MAT MERGE & GLB EXPORT ===")
    os.makedirs(bp.EXPORT_DIR, exist_ok=True)
    os.makedirs(bp.TEXTURES_DIR, exist_ok=True)
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)

    # 1. Open pristine Module 5 checkpoint (NEVER calls read_factory_settings!)
    bpy.ops.wm.open_mainfile(filepath=bp.M05_BLEND_PATH)
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Unwrap BUSSID 2048x2048 orthographic livery UVs & radial/sidewall tire UVs
    wire_edges = unwrap_livery_body_bussid()
    unwrap_wheels_radial_tire_uv()

    # 3. Generate ALL Square Power-of-Two Pure-NumPy Textures (ZERO PIL!)
    print("  [Textures] Generating 2048x2048 default skin, template, 1024x1024 AO/Normal, 512x512 Tire/Vinyl, 1024x1024 Interior Atlases...")
    img_default = generate_default_livery_png()
    generate_template_png(wire_edges)
    img_ao, img_seams = generate_body_ao_and_seams_normal()
    img_tire_alb, img_tire_nrm = generate_tire_albedo_and_normal()
    img_vinyl_nrm = generate_vinyl_micrograin_normal()
    img_fab, img_ui_alb, img_ui_emi = generate_consolidated_interior_atlases()

    textures = {
        "livery_default": img_default,
        "body_ao": img_ao,
        "body_seams_normal": img_seams,
        "tire_albedo": img_tire_alb,
        "tire_normal": img_tire_nrm,
        "vinyl_normal": img_vinyl_nrm,
        "cabin_fabrics": img_fab,
        "cockpit_ui_albedo": img_ui_alb,
        "cockpit_ui_emissive": img_ui_emi,
    }

    # 4. Build exact 16 mobile materials & remap all meshes + atlas UVs cleanly
    mats16 = build_consolidated_16_materials(textures)
    remap_all_meshes_to_16_materials(mats16)

    # 5. Merge static sub-meshes into Body_Chassis & door trims into Door_Front / LuggageDoor_*
    merge_static_submeshes()

    # 6. Bake WeightedNormal custom split normals directly onto each unique mesh data-block
    #    (preserves 100% smooth shading AND true 40-seat + 14-curtain glTF instancing!)
    bake_weighted_normals_preserving_instancing()

    # 6b. Attach Godot 4.7.2 glTF extras metadata on key interactive/camera pivots!
    attach_godot_pivot_extras()

    # 7. Audit clean scene pre-export & save bluesky_45_final.blend (0 QA_Studio, all doors closed 0 deg!)
    scene_report = _verify_clean_scene_before_export()
    bpy.ops.wm.save_as_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)
    print(f"  [Saved] {bp.M06_FINAL_BLEND_PATH}")

    # 8. Export Godot 4.7.2 Forward Mobile GLB (wrapped in VIEW_3D override for MCP timer safety!)
    with bpy.context.temp_override(**_get_view3d_override()):
        bpy.ops.export_scene.gltf(
            filepath=bp.M06_GLB_PATH,
            export_format="GLB",
            export_yup=True,
            export_apply=True,
            export_normals=True,
            export_tangents=True,
            export_texcoords=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
            export_vertex_color="NONE",
            export_lights=False,
            export_cameras=False,
            export_extras=True,
        )
    print(f"  [Exported] {bp.M06_GLB_PATH}")

    # 9. Strictly verify exported GLB binary JSON, Square PoT images, instancing & Godot axes!
    glb_report = audit_exported_glb_binary(bp.M06_GLB_PATH)
    print("\n=== MODULE 6 SCENE & GLB AUDIT SUMMARY ===")
    print("  Scene:", json.dumps(scene_report, indent=2))
    print("  GLB  :", json.dumps(glb_report, indent=2))
    return {"scene": scene_report, "glb": glb_report}


# ---------------------------------------------------------------------------
# 7. Cycles 1280x720 QA Studio Renderer (7 Final Showcase & Verification Shots)
# ---------------------------------------------------------------------------
def _setup_m06_qa_studio(daylight_outdoor: bool = True):
    """Build clean temporary QA_Studio collection with bright Vietnamese daylight sky,
    soft studio asphalt/apron ground, sun + gentle fill bounce lights, Cycles CPU + OIDN."""
    old = bpy.data.collections.get("QA_Studio")
    if old is not None:
        for o in list(old.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(old)

    col = bpy.data.collections.new("QA_Studio")
    bpy.context.scene.collection.children.link(col)

    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    scn.cycles.device = "CPU"
    scn.cycles.samples = 64
    scn.cycles.use_denoising = True
    scn.cycles.denoiser = "OPENIMAGEDENOISE"
    scn.cycles.max_bounces = 6
    scn.cycles.diffuse_bounces = 3
    scn.cycles.glossy_bounces = 3
    scn.cycles.transmission_bounces = 4
    scn.cycles.transparent_max_bounces = 6
    scn.render.resolution_x = 1280
    scn.render.resolution_y = 720
    scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = "PNG"
    scn.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scn.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scn.view_settings.exposure = 0.05

    # Crisp tropical daylight sky gradient world
    w = bpy.data.worlds.new("QA_World_M06")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.58, 0.66, 0.76, 1.0)
    ramp.color_ramp.elements[1].position = 0.42
    ramp.color_ramp.elements[1].color = (0.24, 0.46, 0.82, 1.0)
    nt.links.new(tex_co.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.15 if daylight_outdoor else 1.35
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scn.world = w

    # Clean matte light-concrete studio ground apron at Z = -0.001m
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=48.0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0.0, 0.0, -0.001)))
    g_mesh = bpy.data.meshes.new("QA_Ground_M06_Mesh")
    bm.to_mesh(g_mesh)
    bm.free()
    g_obj = bpy.data.objects.new("QA_Ground_M06", g_mesh)
    col.objects.link(g_obj)
    g_mat = bpy.data.materials.new("QA_Ground_Mat_M06")
    g_mat.use_nodes = True
    bsdf = next(n for n in g_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.34, 0.36, 0.39, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    g_obj.data.materials.append(g_mat)

    # Key Sun (warm afternoon sunlight highlighting curves, clearcoat & tire embossing)
    sun_d = bpy.data.lights.new("QA_Sun_Key", type="SUN")
    sun_d.energy = 3.2
    sun_d.color = (1.0, 0.96, 0.88)
    sun_d.angle = math.radians(2.2)
    sun_o = bpy.data.objects.new("QA_Sun_Key", sun_d)
    sun_o.rotation_euler = Euler((math.radians(48.0), math.radians(12.0), math.radians(-38.0)), "XYZ")
    col.objects.link(sun_o)

    # Soft opposite-side sky fill area light so shadowed flank stays crisp & readable
    fill_d = bpy.data.lights.new("QA_Area_Fill", type="AREA")
    fill_d.energy = 900.0
    fill_d.size = 14.0
    fill_d.color = (0.86, 0.93, 1.0)
    fill_o = bpy.data.objects.new("QA_Area_Fill", fill_d)
    fill_o.location = (-10.0, -4.0, 7.0)
    fill_o.rotation_euler = (Vector((0.0, 0.0, 1.5)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(fill_o)

    cam_d = bpy.data.cameras.new("QA_Cam_M06")
    cam_d.clip_start = 0.04
    cam_d.clip_end = 250.0
    cam_o = bpy.data.objects.new("QA_Cam_M06", cam_d)
    col.objects.link(cam_o)
    scn.camera = cam_o
    return col, cam_o


def _aim_cam(cam_o, loc: tuple, target: tuple, lens: float = 38.0):
    cam_o.location = Vector(loc)
    cam_o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_o.data.lens_unit = "MILLIMETERS"
    cam_o.data.lens = lens


def _pose_right_doors_open(open_state: bool) -> None:
    """Open or close Door_Front (rearward swing-plug -118 deg) + LuggageDoor_R1..R3 (+62 deg)."""
    df = bpy.data.objects["Door_Front"]
    arm = bpy.data.objects["Door_Front_Arm"]
    if open_state:
        ang = math.radians(bp.DOOR_FRONT_OPEN_ANGLE_DEG)
        p_arm = Vector(bp.DOOR_FRONT_ARM_PIVOT)
        p_att = Vector(bp.DOOR_FRONT_ARM_ATTACH)
        rel = p_att - p_arm
        rot_z = Matrix.Rotation(ang, 3, "Z")
        delta = (p_arm + rot_z @ rel) - p_att
        arm.rotation_euler = Euler((0.0, 0.0, ang), "XYZ")
        df.location = Vector(bp.DOOR_FRONT_PIVOT) + Vector((delta.x, delta.y, 0.0))
        df.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        for idx in (1, 2, 3):
            ld = bpy.data.objects[f"LuggageDoor_R{idx}"]
            ld.rotation_euler = Euler((0.0, math.radians(-62.0), 0.0), "XYZ")
    else:
        arm.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        df.location = Vector(bp.DOOR_FRONT_PIVOT)
        df.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        for idx in (1, 2, 3):
            ld = bpy.data.objects[f"LuggageDoor_R{idx}"]
            ld.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")


def _swap_livery_preview_image(png_path: str) -> None:
    mat = bpy.data.materials["livery_body"]
    img = bpy.data.images.load(png_path, check_existing=True)
    img.colorspace_settings.name = "sRGB"
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and any(lk.to_socket.name == "Base Color" for lk in n.outputs["Color"].links):
            n.image = img
            break


def render_m06_qa_batch(shot_ids: list) -> list:
    """Render selected shots from the 7-shot Module 6 QA suite cleanly into qa_renders/
    (always re-opening bluesky_45_final.blend or re-importing vn_bluesky_45.glb for shot 7!)."""
    rendered = []
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)

    # Non-reimport shots (1..6) load bluesky_45_final.blend
    blend_shots = [s for s in shot_ids if s != 7]
    if blend_shots:
        bpy.ops.wm.open_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)
        _, cam_o = _setup_m06_qa_studio(daylight_outdoor=True)

        for sid in blend_shots:
            _pose_right_doors_open(False)
            _swap_livery_preview_image(bp.M06_DEFAULT_SKIN_PNG)
            # Reset sun orientation for each side so hero flank is brightly sunlit!
            sun_o = bpy.data.objects["QA_Sun_Key"]
            fill_o = bpy.data.objects["QA_Area_Fill"]

            if sid == 1:
                # Hero 3/4 Front-Right (+X door side, closed, default VIETBUS SKY 45 livery)
                sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(32.0)), "XYZ")
                fill_o.location = (11.0, 6.0, 6.5)
                fill_o.rotation_euler = (Vector((0.0, 0.0, 1.5)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
                _aim_cam(cam_o, (7.4, 9.6, 2.35), (0.0, 0.65, 1.68), lens=36.0)
                out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_01_livery_front_right_hero.png")
            elif sid == 2:
                # Hero 3/4 Front-Left (-X driver side, FULL coach nose-to-tail + readable L-to-R text + radial tire!)
                sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(-10.0), math.radians(-35.0)), "XYZ")
                fill_o.location = (-10.5, 6.0, 5.5)
                fill_o.rotation_euler = (Vector((0.0, 0.5, 1.4)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
                _aim_cam(cam_o, (-7.8, 10.2, 2.05), (0.0, 0.35, 1.55), lens=35.0)
                out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_02_livery_front_left_hero.png")
            elif sid == 3:
                # Hero 3/4 Rear-Right (tail panel, spoiler, 5 white louvers, stepped bumper, rear wave!)
                sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(135.0)), "XYZ")
                fill_o.location = (9.5, -8.5, 6.0)
                fill_o.rotation_euler = (Vector((0.0, -1.5, 1.5)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
                _aim_cam(cam_o, (6.8, -10.4, 2.35), (0.0, -1.0, 1.68), lens=37.0)
                out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_03_livery_rear_right_hero.png")
            elif sid == 4:
                # Doors-Open Livery Continuity Proof (Door_Front swung rearward + 3 right luggage doors up!)
                _pose_right_doors_open(True)
                sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(38.0)), "XYZ")
                fill_o.location = (11.0, 4.0, 6.0)
                fill_o.rotation_euler = (Vector((0.0, 1.2, 1.3)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
                _aim_cam(cam_o, (8.2, 7.6, 2.15), (0.4, 1.4, 1.45), lens=36.0)
                out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_04_livery_doors_open_test.png")
            elif sid == 5:
                # BUSSID 2048x2048 UV Template Proof (FULL coach nose-to-tail, zero distortion, upright readable labels!)
                _swap_livery_preview_image(bp.M06_TEMPLATE_PNG)
                sun_o.rotation_euler = Euler((math.radians(48.0), math.radians(-8.0), math.radians(-30.0)), "XYZ")
                fill_o.location = (-10.5, 5.8, 6.0)
                fill_o.rotation_euler = (Vector((0.0, 0.4, 1.6)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
                _aim_cam(cam_o, (-8.0, 10.4, 2.45), (0.0, 0.35, 1.65), lens=34.0)
                out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_05_uv_template_proof.png")
            elif sid == 6:
                # 1P Final Cockpit Shot at exact Rev 8 Anchor_CockpitEye (VFOV=52 deg, Pitch=-14, Yaw=-2)
                eye = Vector(bp.ANCHOR_COCKPIT_EYE)
                cam_o.location = eye
                cam_o.rotation_euler = Euler((
                    math.radians(90.0 + bp.COCKPIT_EYE_PITCH_DEG),
                    0.0,
                    math.radians(bp.COCKPIT_EYE_YAW_DEG),
                ), "XYZ")
                cam_o.data.sensor_fit = "VERTICAL"
                cam_o.data.sensor_height = 24.0
                cam_o.data.lens_unit = "FOV"
                cam_o.data.angle_y = math.radians(bp.COCKPIT_EYE_FOV_DEG)
                # Natural bright daylight through windshield + gentle cabin interior bounce
                sun_o.rotation_euler = Euler((math.radians(52.0), math.radians(15.0), math.radians(25.0)), "XYZ")
                cab_d = bpy.data.lights.new("QA_Cab_Bounce", type="AREA")
                cab_d.energy = 16.0
                cab_d.size = 0.85
                cab_d.color = (0.95, 0.97, 1.0)
                cab_o = bpy.data.objects.new("QA_Cab_Bounce", cab_d)
                cab_o.location = (-0.55, 4.35, 2.45)
                cab_o.rotation_euler = Euler((math.radians(25.0), 0.0, 0.0), "XYZ")
                bpy.data.collections["QA_Studio"].objects.link(cab_o)
                out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_06_1p_cockpit_final_fov52.png")
            else:
                continue

            bpy.context.scene.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            rendered.append(out_path)
            # Clean up any temporary cabin bounce light
            cb = bpy.data.objects.get("QA_Cab_Bounce")
            if cb is not None:
                bpy.data.objects.remove(cb, do_unlink=True)
            # Restore camera sensor_fit to auto for subsequent exterior shots
            cam_o.data.sensor_fit = "AUTO"

    # Shot 7: Real GLB Re-Import Verification in a 100% clean scene (ZERO read_factory_settings!)
    if 7 in shot_ids:
        # Clear scene safely by deleting objects & orphan blocks
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for col in list(bpy.context.scene.collection.children):
            bpy.context.scene.collection.children.unlink(col)
        for col in list(bpy.data.collections):
            bpy.data.collections.remove(col)
        for pool in (
            bpy.data.meshes,
            bpy.data.materials,
            bpy.data.lights,
            bpy.data.cameras,
            bpy.data.images,
            bpy.data.worlds,
            bpy.data.node_groups,
        ):
            for item in list(pool):
                if item.users == 0:
                    pool.remove(item)

        # Re-import our exported vn_bluesky_45.glb!
        with bpy.context.temp_override(**_get_view3d_override()):
            bpy.ops.import_scene.gltf(filepath=bp.M06_GLB_PATH)

        # Verify re-imported Blender scene sanity (materials <= 16, tris <= 49,800, tire Z_min == 0.0)
        reimp_mats = [m for m in bpy.data.materials if m.users > 0]
        reimp_cull_ok = sum(1 for m in reimp_mats if m.use_backface_culling)
        reimp_tris = 0
        reimp_wheel_zmin = 1e9
        reimp_nodes = {o.name for o in bpy.data.objects}
        for o in bpy.data.objects:
            if o.type == "MESH":
                o.data.calc_loop_triangles()
                reimp_tris += len(o.data.loop_triangles)
                if o.name.startswith("Wheel_"):
                    for v in o.data.vertices:
                        wz = (o.matrix_world @ v.co).z
                        if wz < reimp_wheel_zmin:
                            reimp_wheel_zmin = wz
        missing_reimp = [n for n in bp.M06_REQUIRED_GODOT_NODES if n not in reimp_nodes]
        print(
            f"  [Re-Import Check] objs={len(bpy.data.objects)} tris={reimp_tris} "
            f"mats={len(reimp_mats)} backface_culling={reimp_cull_ok}/{len(reimp_mats)} "
            f"wheel_zmin={reimp_wheel_zmin:.5f} missing_nodes={missing_reimp}"
        )
        assert reimp_tris <= bp.M06_MAX_TOTAL_TRIS, f"Re-imported tris {reimp_tris} > {bp.M06_MAX_TOTAL_TRIS}"
        assert len(reimp_mats) <= bp.M06_MAX_MATERIALS, f"Re-imported mats {len(reimp_mats)} > {bp.M06_MAX_MATERIALS}"
        assert reimp_cull_ok == len(reimp_mats), f"Re-imported backface culling mismatch: {reimp_cull_ok}/{len(reimp_mats)}"
        assert abs(reimp_wheel_zmin) < 0.002, f"Re-imported wheel Z_min={reimp_wheel_zmin}"
        assert not missing_reimp, f"Re-imported missing Godot nodes: {missing_reimp}"

        _, cam_o = _setup_m06_qa_studio(daylight_outdoor=True)
        sun_o = bpy.data.objects["QA_Sun_Key"]
        fill_o = bpy.data.objects["QA_Area_Fill"]
        sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(32.0)), "XYZ")
        fill_o.location = (10.5, 6.0, 6.2)
        fill_o.rotation_euler = (Vector((0.0, 0.5, 1.5)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
        _aim_cam(cam_o, (7.3, 9.4, 2.25), (0.0, 0.60, 1.65), lens=36.0)

        out_path = os.path.join(bp.QA_RENDERS_DIR, "m06_07_glb_reimport_verify.png")
        bpy.context.scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        rendered.append(out_path)

        # Leave clean bluesky_45_final.blend loaded in Blender MCP!
        bpy.ops.wm.open_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)

    return rendered


def render_v2_polish_qa_suite() -> list:
    """Render the 6 targeted In-Game Polish (Rev 3) 1280x720 Cycles QA verification PNGs:
      1. v2_01_1p_cockpit_wipers_sweep.png        (1P eye w/ Wiper_L/R swept to 45 deg, 0% wheel occlusion)
      2. v2_02_1p_cockpit_left_console_closeup.png(Down-left view of seamless left dash, cup holder, console, AC, dead pedal)
      3. v2_03_binnacle_deep_recess_closeup.png   (Oblique 3/4 view into 9-10cm deep binnacle + glass + separated vents)
      4. v2_04_roof_ac_top_3q.png                 (High 3/4 roof view of OEM 3-fan white AC pod + rear roof hatch)
      5. v2_05_exterior_front_wipers_parked.png   (Exterior 3/4 nose showing staggered tandem wipers hugging windshield)
      6. v2_06_glb_reimport_verify.png            (Clean scene GLB re-import verification render)
    """
    rendered = []
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)

    # Shots 1..5 from pristine bluesky_45_final.blend
    bpy.ops.wm.open_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)
    _, cam_o = _setup_m06_qa_studio(daylight_outdoor=True)
    sun_o = bpy.data.objects["QA_Sun_Key"]
    fill_o = bpy.data.objects["QA_Area_Fill"]
    wiper_l = bpy.data.objects["Wiper_L"]
    wiper_r = bpy.data.objects["Wiper_R"]

    def _set_cab_bounce(enabled: bool, loc=(-0.55, 4.35, 2.45), energy=18.0):
        cb = bpy.data.objects.get("QA_Cab_Bounce")
        if cb is not None:
            bpy.data.objects.remove(cb, do_unlink=True)
        if enabled:
            cab_d = bpy.data.lights.new("QA_Cab_Bounce", type="AREA")
            cab_d.energy = energy
            cab_d.size = 0.85
            cab_d.color = (0.96, 0.98, 1.0)
            cab_o = bpy.data.objects.new("QA_Cab_Bounce", cab_d)
            cab_o.location = loc
            cab_o.rotation_euler = Euler((math.radians(28.0), 0.0, 0.0), "XYZ")
            bpy.data.collections["QA_Studio"].objects.link(cab_o)

    def _reset_wipers(sweep_deg: float = 0.0):
        r"""Rotate Wiper_L (+sweep_deg) & Wiper_R (-sweep_deg) around exact Godot CockpitAnimator
        axis (0,-0.20,0.98) == Blender (0,-0.98,-0.20) -> symmetric non-crossing \  / sweep!"""
        axis_b = Vector(bp.WIPER_ROT_AXIS_BLENDER).normalized()
        wiper_l.rotation_euler = Matrix.Rotation(math.radians( sweep_deg), 3, axis_b).to_euler("XYZ")
        wiper_r.rotation_euler = Matrix.Rotation(math.radians(-sweep_deg), 3, axis_b).to_euler("XYZ")
        bpy.context.view_layer.update()

    # 1. v2_01_1p_cockpit_wipers_sweep.png (1P Anchor_CockpitEye VFOV=52, Pitch=-14, Yaw=-2 + Wipers swept 60 deg!)
    _reset_wipers(60.0)
    eye = Vector(bp.ANCHOR_COCKPIT_EYE)
    cam_o.location = eye
    cam_o.rotation_euler = Euler((
        math.radians(90.0 + bp.COCKPIT_EYE_PITCH_DEG),
        0.0,
        math.radians(bp.COCKPIT_EYE_YAW_DEG),
    ), "XYZ")
    cam_o.data.sensor_fit = "VERTICAL"
    cam_o.data.sensor_height = 24.0
    cam_o.data.lens_unit = "FOV"
    cam_o.data.angle_y = math.radians(bp.COCKPIT_EYE_FOV_DEG)
    sun_o.rotation_euler = Euler((math.radians(50.0), math.radians(15.0), math.radians(22.0)), "XYZ")
    _set_cab_bounce(True, loc=(-0.55, 4.35, 2.45), energy=18.0)
    p1 = os.path.join(bp.QA_RENDERS_DIR, "v2_01_1p_cockpit_wipers_sweep.png")
    bpy.context.scene.render.filepath = p1
    bpy.ops.render.render(write_still=True)
    rendered.append(p1)
    print(f"RENDERED {os.path.basename(p1)}: {os.path.getsize(p1):,} bytes")

    # Reset wipers to parked 0 deg & auto sensor fit for Shots 2..5
    _reset_wipers(0.0)
    cam_o.data.sensor_fit = "AUTO"

    # 2. v2_02_1p_cockpit_left_console_closeup.png (Driver view angled down-left into left dash, cup holder, armrest, AC, brake & satin dead pedal!)
    _set_cab_bounce(True, loc=(-0.62, 4.55, 2.25), energy=26.0)
    _aim_cam(cam_o, (-0.54, 4.26, 1.98), (-1.00, 5.05, 1.32), lens=24.0)
    p2 = os.path.join(bp.QA_RENDERS_DIR, "v2_02_1p_cockpit_left_console_closeup.png")
    bpy.context.scene.render.filepath = p2
    bpy.ops.render.render(write_still=True)
    rendered.append(p2)
    print(f"RENDERED {os.path.basename(p2)}: {os.path.getsize(p2):,} bytes")

    # 3. v2_03_binnacle_deep_recess_closeup.png (Oblique 3/4 peering past wheel into 9-10cm deep binnacle + crystal glass + separated vents!)
    _set_cab_bounce(True, loc=(-0.45, 4.70, 2.15), energy=22.0)
    _aim_cam(cam_o, (-0.28, 4.62, 1.88), (-0.67, 5.40, 1.50), lens=32.0)
    p3 = os.path.join(bp.QA_RENDERS_DIR, "v2_03_binnacle_deep_recess_closeup.png")
    bpy.context.scene.render.filepath = p3
    bpy.ops.render.render(write_still=True)
    rendered.append(p3)
    print(f"RENDERED {os.path.basename(p3)}: {os.path.getsize(p3):,} bytes")

    # 4. v2_04_roof_ac_top_3q.png (High 3/4 rooftop shot proving OEM white 3-fan AC pod + louvers + rear roof hatch!)
    _set_cab_bounce(False)
    sun_o.rotation_euler = Euler((math.radians(42.0), math.radians(18.0), math.radians(-35.0)), "XYZ")
    fill_o.location = (9.5, 4.0, 9.5)
    fill_o.rotation_euler = (Vector((0.0, 0.5, 3.4)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
    _aim_cam(cam_o, (-5.6, 7.6, 7.6), (0.0, 0.25, 3.42), lens=36.0)
    p4 = os.path.join(bp.QA_RENDERS_DIR, "v2_04_roof_ac_top_3q.png")
    bpy.context.scene.render.filepath = p4
    bpy.ops.render.render(write_still=True)
    rendered.append(p4)
    print(f"RENDERED {os.path.basename(p4)}: {os.path.getsize(p4):,} bytes")

    # 5. v2_05_exterior_front_wipers_parked.png (Exterior 3/4 front nose w/ staggered full-length tandem wipers parked!)
    sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(28.0)), "XYZ")
    fill_o.location = (8.5, 9.5, 5.2)
    fill_o.rotation_euler = (Vector((0.0, 5.4, 1.7)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
    _aim_cam(cam_o, (3.4, 9.8, 2.05), (0.0, 5.78, 1.62), lens=42.0)
    p5 = os.path.join(bp.QA_RENDERS_DIR, "v2_05_exterior_front_wipers_parked.png")
    bpy.context.scene.render.filepath = p5
    bpy.ops.render.render(write_still=True)
    rendered.append(p5)
    print(f"RENDERED {os.path.basename(p5)}: {os.path.getsize(p5):,} bytes")

    # 6. v2_06_glb_reimport_verify.png (Clean scene wipe + live GLB re-import verification!)
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for col in list(bpy.context.scene.collection.children):
        bpy.context.scene.collection.children.unlink(col)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for pool in (
        bpy.data.meshes, bpy.data.materials, bpy.data.lights,
        bpy.data.cameras, bpy.data.images, bpy.data.worlds, bpy.data.node_groups,
    ):
        for item in list(pool):
            if item.users == 0:
                pool.remove(item)

    with bpy.context.temp_override(**_get_view3d_override()):
        bpy.ops.import_scene.gltf(filepath=bp.M06_GLB_PATH)

    reimp_mats = [m for m in bpy.data.materials if m.users > 0]
    reimp_cull_ok = sum(1 for m in reimp_mats if m.use_backface_culling)
    reimp_tris = 0
    reimp_wheel_zmin = 1e9
    reimp_nodes = {o.name for o in bpy.data.objects}
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            reimp_tris += len(o.data.loop_triangles)
            if o.name.startswith("Wheel_"):
                for v in o.data.vertices:
                    wz = (o.matrix_world @ v.co).z
                    if wz < reimp_wheel_zmin:
                        reimp_wheel_zmin = wz
    missing_reimp = [n for n in bp.M06_REQUIRED_GODOT_NODES if n not in reimp_nodes]
    print(
        f"  [GLB Re-Import Audit] objs={len(bpy.data.objects)} tris={reimp_tris} "
        f"mats={len(reimp_mats)} backface_culling={reimp_cull_ok}/{len(reimp_mats)} "
        f"wheel_zmin={reimp_wheel_zmin:.5f} missing_nodes={missing_reimp}"
    )
    assert reimp_tris <= bp.M06_MAX_TOTAL_TRIS, f"Re-imported tris {reimp_tris} > {bp.M06_MAX_TOTAL_TRIS}"
    assert len(reimp_mats) <= bp.M06_MAX_MATERIALS, f"Re-imported mats {len(reimp_mats)} > {bp.M06_MAX_MATERIALS}"
    assert reimp_cull_ok == len(reimp_mats), f"Re-imported backface culling mismatch: {reimp_cull_ok}/{len(reimp_mats)}"
    assert abs(reimp_wheel_zmin) < 0.002, f"Re-imported wheel Z_min={reimp_wheel_zmin}"
    assert not missing_reimp, f"Re-imported missing Godot nodes: {missing_reimp}"

    _, cam_o = _setup_m06_qa_studio(daylight_outdoor=True)
    sun_o = bpy.data.objects["QA_Sun_Key"]
    fill_o = bpy.data.objects["QA_Area_Fill"]
    sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(32.0)), "XYZ")
    fill_o.location = (10.5, 6.0, 6.2)
    fill_o.rotation_euler = (Vector((0.0, 0.5, 1.5)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()
    _aim_cam(cam_o, (7.3, 9.4, 2.25), (0.0, 0.60, 1.65), lens=36.0)
    p6 = os.path.join(bp.QA_RENDERS_DIR, "v2_06_glb_reimport_verify.png")
    bpy.context.scene.render.filepath = p6
    bpy.ops.render.render(write_still=True)
    rendered.append(p6)
    print(f"RENDERED {os.path.basename(p6)}: {os.path.getsize(p6):,} bytes")

    # Restore clean bluesky_45_final.blend at end
    bpy.ops.wm.open_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)
    return rendered


def render_rev4b_left_wing_qa_suite() -> list:
    """Render 3 targeted Cycles 1280x720 QA views verifying Rev 4b flush left dash & switch wing seam:
      1. v2_01_1p_cockpit_wipers_sweep.png (1P VFOV=52 w/ +-60 deg wipers + seamless left dash)
      2. v2_02_1p_cockpit_left_console_closeup.png (down-left armrest/cup-holder/dash junction)
      3. v2_07_left_wing_seam_closeup.png (tight macro closeup on left titanium wing + armrest + A-pillar!)
    """
    bpy.ops.wm.open_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    _, cam_o = _setup_m06_qa_studio(daylight_outdoor=True)
    sun_o = bpy.data.objects["QA_Sun_Key"]
    wiper_l = bpy.data.objects["Wiper_L"]
    wiper_r = bpy.data.objects["Wiper_R"]
    rendered = []

    def _set_cab_bounce(enabled: bool, loc=(-0.55, 4.35, 2.45), energy=20.0):
        old = bpy.data.objects.get("QA_Cab_Bounce")
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        if enabled:
            cab_d = bpy.data.lights.new("QA_Cab_Bounce", type="AREA")
            cab_d.energy = energy
            cab_d.size = 0.85
            cab_d.color = (0.96, 0.98, 1.0)
            cab_o = bpy.data.objects.new("QA_Cab_Bounce", cab_d)
            cab_o.location = loc
            cab_o.rotation_euler = Euler((math.radians(28.0), 0.0, 0.0), "XYZ")
            bpy.data.collections["QA_Studio"].objects.link(cab_o)

    def _reset_wipers(sweep_deg: float = 0.0):
        axis_b = Vector(bp.WIPER_ROT_AXIS_BLENDER).normalized()
        wiper_l.rotation_euler = Matrix.Rotation(math.radians( sweep_deg), 3, axis_b).to_euler("XYZ")
        wiper_r.rotation_euler = Matrix.Rotation(math.radians(-sweep_deg), 3, axis_b).to_euler("XYZ")
        bpy.context.view_layer.update()

    # 1. v2_01_1p_cockpit_wipers_sweep.png
    _reset_wipers(60.0)
    eye = Vector(bp.ANCHOR_COCKPIT_EYE)
    cam_o.location = eye
    cam_o.rotation_euler = Euler((
        math.radians(90.0 + bp.COCKPIT_EYE_PITCH_DEG),
        0.0,
        math.radians(bp.COCKPIT_EYE_YAW_DEG),
    ), "XYZ")
    cam_o.data.sensor_fit = "VERTICAL"
    cam_o.data.sensor_height = 24.0
    cam_o.data.lens_unit = "FOV"
    cam_o.data.angle_y = math.radians(bp.COCKPIT_EYE_FOV_DEG)
    sun_o.rotation_euler = Euler((math.radians(50.0), math.radians(15.0), math.radians(22.0)), "XYZ")
    _set_cab_bounce(True, loc=(-0.55, 4.35, 2.45), energy=18.0)
    p1 = os.path.join(bp.QA_RENDERS_DIR, "v2_01_1p_cockpit_wipers_sweep.png")
    bpy.context.scene.render.filepath = p1
    bpy.ops.render.render(write_still=True)
    rendered.append(p1)
    print(f"RENDERED {os.path.basename(p1)}: {os.path.getsize(p1):,} bytes")

    _reset_wipers(0.0)
    cam_o.data.sensor_fit = "AUTO"

    # 2. v2_02_1p_cockpit_left_console_closeup.png
    _set_cab_bounce(True, loc=(-0.62, 4.55, 2.25), energy=26.0)
    _aim_cam(cam_o, (-0.54, 4.26, 1.98), (-1.00, 5.05, 1.32), lens=24.0)
    p2 = os.path.join(bp.QA_RENDERS_DIR, "v2_02_1p_cockpit_left_console_closeup.png")
    bpy.context.scene.render.filepath = p2
    bpy.ops.render.render(write_still=True)
    rendered.append(p2)
    print(f"RENDERED {os.path.basename(p2)}: {os.path.getsize(p2):,} bytes")

    # 3. v2_07_left_wing_seam_closeup.png (unobstructed left-of-wheel millimeter closeup of left titanium wing, dash brow, armrest & A-pillar!)
    _set_cab_bounce(True, loc=(-0.78, 4.65, 2.05), energy=26.0)
    _aim_cam(cam_o, (-0.94, 4.60, 1.86), (-1.055, 5.20, 1.485), lens=32.0)
    p7 = os.path.join(bp.QA_RENDERS_DIR, "v2_07_left_wing_seam_closeup.png")
    bpy.context.scene.render.filepath = p7
    bpy.ops.render.render(write_still=True)
    rendered.append(p7)
    print(f"RENDERED {os.path.basename(p7)}: {os.path.getsize(p7):,} bytes")

    bpy.ops.wm.open_mainfile(filepath=bp.M06_FINAL_BLEND_PATH)
    return rendered


if __name__ == "__main__":
    build_module6_and_export()
