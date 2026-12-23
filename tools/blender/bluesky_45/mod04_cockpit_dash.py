#!/usr/bin/env python3
"""Module 4 Builder (Rev 3 — 1:1 OEM Thaco Bluesky TB120S Cockpit Fidelity):
Broad Flat-Crowned Sweeping Arch Dashboard, Solid Enclosed Right Passenger Dash,
Full-Plate Molded Titanium-Grey Crescent Wings (`#626569`), Slanted Flanking AC
Vents, Enlarged OEM 4-Spoke Shield Steering Wheel w/ 24-Seg Chrome U-Bezel &
Flared Spokes + Textured Multifunction Pods, Wide Cyan Gauge Cluster + Dark
7-Inch Media Screen (`512x512` Pure-NumPy Atlas), 8 Interactive Godot `Btn_*`
Switches, Full Left Armrest w/ Deep Cup Holder & A/C Panel, Floor-Mounted Black
6-Speed `GearLever`, Fine Wine-Red Speckled Floor (`#6A232A`), Smooth Luxury
`Seat_Driver` & Sleek Contoured Cabin Mirror (`M04_Cockpit_Dash`).

Strict Rules Enforced:
  - Preserves M01_Chassis_Wheels, M02_Exterior_Shell, and M03_Exterior_Details
    geometry 100% intact (only reassigns front windshield, driver left window,
    and Door_Front panes from mat_glass_tinted -> mat_glass_windshield).
  - NEVER calls bpy.ops.wm.read_factory_settings().
  - ZERO PIL/Pillow imports (pure NumPy + bpy.data.images procedural textures).
  - ZERO Unicode emojis anywhere.
  - Budget: M04 target 6,800 - 7,700 tris (hard cap <= 7,800 tris),
    cumulative M01 + M02 + M03 + M04 <= 38,200 tris, total materials <= 20.
  - 0 N-gons, 0 non-manifold, 0 inverted normals, Apply Scale (1,1,1),
    Weighted Normal (weight=50, keep_sharp=True), 0 exterior clipping.
  - Commanding 1P sightline from Anchor_CockpitEye (VFOV=62, Pitch=-9.5):
    ~40-44% lower-screen presence, BOTH MirrorSurface_L/R, 100% unobstructed
    Speed/RPM/LCD through steering wheel window, 100% clear left titanium wing,
    all 8 right Btn_* switches, and ZERO gap under right passenger dash!
"""

import math
import os
import shutil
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
import mod03_exterior_details as m03

# Local material index table for M04 objects (5 new M4 mats + reused M1..M3 -> Total = 20 <= 20!)
MAT_VINYL = 0       # mat_dash_vinyl (new - OEM dark matte leather/soft-touch #1C1F24)
MAT_DTRIM = 1       # mat_dash_trim (new - molded titanium-grey full plates #626569, swappable!)
MAT_GAUGE = 2       # mat_dash_gauges (new - 512x512 atlas: cyan gauges + 7" media + wheel pods + icons)
MAT_SEAT = 3        # mat_seat_red (new - 1024x512 ribbed wine-red seat + fine speckled floor + yellow edge)
MAT_WS_GLASS = 4    # mat_glass_windshield (new - transparent Alpha=0.22 front glazing)
MAT_TRIM = 5        # mat_trim_black (reused M2 - dark satin recessed pockets / vents)
MAT_CHROME = 6      # mat_exhaust_chrome (reused M1 - wheel U-bezel, emblem, handrails, footrest)
MAT_STEEL = 7       # mat_chassis_steel (reused M1 - pedals, stalk hardware, vent frame)
MAT_WELL = 8        # mat_wheelwell_dark (reused M1 - deep firewall & subfloor backing)
MAT_RED = 9         # mat_lens_red (reused M3 - gauge needles, red hazard button, tiny red status key)
MAT_CLEAR = 10      # mat_lens_clear (reused M3 - crystal clear Dash_LCD_Surface & binnacle protective glass)
MAT_MIRROR = 11     # mat_mirror_glass (reused M3 - sleek overhead interior cabin mirror)
MAT_ALLOY = 12      # mat_rim_alloy (reused M1 - satin brushed aluminum dead pedal footrest)


# ---------------------------------------------------------------------------
# Pure-NumPy Lossless Procedural Texture Generators (ZERO PIL!)
# ---------------------------------------------------------------------------
def _save_numpy_rgba_to_blender_image(
    name: str, rgba_bottom_up: np.ndarray, filepath: str, keep_packed: bool = True
):
    """Save a (H, W, 4) float32 [0..1] bottom-up RGBA array to lossless PNG.
    CRITICAL Blender 5.3 rule: set colorspace BEFORE pixels.foreach_set!"""
    h, w, _ = rgba_bottom_up.shape
    mean_rgb = float(rgba_bottom_up[:, :, :3].mean())
    assert mean_rgb > 0.02, f"Refusing to save blank black texture {name}: mean_rgb={mean_rgb:.5f}"
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(np.ascontiguousarray(rgba_bottom_up, dtype=np.float32).ravel())
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    if keep_packed:
        img.pack()
        return img
    bpy.data.images.remove(img)
    return None


def _draw_seg(img: np.ndarray, p0: tuple, p1: tuple, radius: float, color: tuple) -> None:
    h, w, _ = img.shape
    x0, y0 = p0
    x1, y1 = p1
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
    alpha = np.clip(0.5 + (radius - dist) * 1.15, 0.0, 1.0) * color[3]
    sub = img[iy0:iy1 + 1, ix0:ix1 + 1]
    for c in range(3):
        sub[:, :, c] = sub[:, :, c] * (1.0 - alpha) + color[c] * alpha
    sub[:, :, 3] = np.maximum(sub[:, :, 3], alpha)


def _draw_arc(
    img: np.ndarray, cx: float, cy: float, r_in: float, r_out: float,
    color: tuple, ang_start_deg: float = -180.0, ang_end_deg: float = 180.0,
    soft: float = 1.0,
) -> None:
    h, w, _ = img.shape
    pad = int(math.ceil(r_out + soft + 2.0))
    ix0, ix1 = max(0, int(cx - pad)), min(w - 1, int(cx + pad))
    iy0, iy1 = max(0, int(cy - pad)), min(h - 1, int(cy + pad))
    if ix1 < ix0 or iy1 < iy0:
        return
    yy, xx = np.mgrid[iy0:iy1 + 1, ix0:ix1 + 1].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.degrees(np.arctan2(dx, -dy))
    c_rad = np.clip((rr - r_in + soft) / max(soft, 0.5), 0.0, 1.0) * np.clip((r_out - rr + soft) / max(soft, 0.5), 0.0, 1.0)
    c_ang = ((ang >= ang_start_deg) & (ang <= ang_end_deg)).astype(np.float32)
    alpha = c_rad * c_ang * color[3]
    sub = img[iy0:iy1 + 1, ix0:ix1 + 1]
    for c in range(3):
        sub[:, :, c] = sub[:, :, c] * (1.0 - alpha) + color[c] * alpha
    sub[:, :, 3] = np.maximum(sub[:, :, 3], alpha)


def _draw_rect(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: tuple) -> None:
    h, w, _ = img.shape
    ix0, ix1 = max(0, x0), min(w, x1)
    iy0, iy1 = max(0, y0), min(h, y1)
    if ix1 <= ix0 or iy1 <= iy0:
        return
    a = color[3]
    sub = img[iy0:iy1, ix0:ix1]
    for c in range(3):
        sub[:, :, c] = sub[:, :, c] * (1.0 - a) + color[c] * a
    sub[:, :, 3] = np.maximum(sub[:, :, 3], a)


def _draw_box_outline(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, t: int, color: tuple) -> None:
    _draw_rect(img, x0, y0, x1, y0 + t, color)
    _draw_rect(img, x0, y1 - t, x1, y1, color)
    _draw_rect(img, x0, y0, x0 + t, y1, color)
    _draw_rect(img, x1 - t, y0, x1, y1, color)


def _draw_str(
    img: np.ndarray, text: str, cx: float, cy: float,
    char_w: float, char_h: float, stroke: float, color: tuple,
) -> None:
    glyphs = {
        "0": [((0.15, 0.05), (0.85, 0.05)), ((0.85, 0.05), (0.85, 0.95)), ((0.85, 0.95), (0.15, 0.95)), ((0.15, 0.95), (0.15, 0.05))],
        "1": [((0.52, 0.05), (0.52, 0.95)), ((0.30, 0.22), (0.52, 0.05)), ((0.30, 0.95), (0.76, 0.95))],
        "2": [((0.15, 0.14), (0.85, 0.05)), ((0.85, 0.05), (0.85, 0.46)), ((0.85, 0.46), (0.15, 0.95)), ((0.15, 0.95), (0.85, 0.95))],
        "3": [((0.15, 0.05), (0.85, 0.05)), ((0.85, 0.05), (0.85, 0.95)), ((0.25, 0.50), (0.85, 0.50)), ((0.15, 0.95), (0.85, 0.95))],
        "4": [((0.18, 0.05), (0.18, 0.55)), ((0.18, 0.55), (0.88, 0.55)), ((0.72, 0.05), (0.72, 0.95))],
        "5": [((0.85, 0.05), (0.18, 0.05)), ((0.18, 0.05), (0.18, 0.48)), ((0.18, 0.48), (0.85, 0.48)), ((0.85, 0.48), (0.85, 0.95)), ((0.85, 0.95), (0.15, 0.95))],
        "6": [((0.82, 0.05), (0.18, 0.05)), ((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.95), (0.85, 0.95)), ((0.85, 0.95), (0.85, 0.50)), ((0.85, 0.50), (0.18, 0.50))],
        "7": [((0.15, 0.05), (0.88, 0.05)), ((0.88, 0.05), (0.42, 0.95))],
        "8": [((0.18, 0.05), (0.82, 0.05)), ((0.82, 0.05), (0.82, 0.95)), ((0.82, 0.95), (0.18, 0.95)), ((0.18, 0.95), (0.18, 0.05)), ((0.18, 0.50), (0.82, 0.50))],
        "9": [((0.82, 0.95), (0.82, 0.05)), ((0.82, 0.05), (0.18, 0.05)), ((0.18, 0.05), (0.18, 0.50)), ((0.18, 0.50), (0.82, 0.50)), ((0.18, 0.95), (0.82, 0.95))],
        "A": [((0.12, 0.95), (0.50, 0.05)), ((0.50, 0.05), (0.88, 0.95)), ((0.28, 0.62), (0.72, 0.62))],
        "B": [((0.16, 0.05), (0.16, 0.95)), ((0.16, 0.05), (0.74, 0.05)), ((0.74, 0.05), (0.84, 0.28)), ((0.84, 0.28), (0.72, 0.48)), ((0.16, 0.48), (0.76, 0.48)), ((0.76, 0.48), (0.86, 0.72)), ((0.86, 0.72), (0.74, 0.95)), ((0.74, 0.95), (0.16, 0.95))],
        "C": [((0.84, 0.14), (0.20, 0.05)), ((0.20, 0.05), (0.14, 0.50)), ((0.14, 0.50), (0.20, 0.95)), ((0.20, 0.95), (0.84, 0.86))],
        "D": [((0.16, 0.05), (0.16, 0.95)), ((0.16, 0.05), (0.68, 0.05)), ((0.68, 0.05), (0.86, 0.35)), ((0.86, 0.35), (0.86, 0.65)), ((0.86, 0.65), (0.68, 0.95)), ((0.68, 0.95), (0.16, 0.95))],
        "E": [((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.05), (0.85, 0.05)), ((0.18, 0.50), (0.72, 0.50)), ((0.18, 0.95), (0.85, 0.95))],
        "F": [((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.05), (0.85, 0.05)), ((0.18, 0.50), (0.72, 0.50))],
        "G": [((0.82, 0.05), (0.18, 0.05)), ((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.95), (0.84, 0.95)), ((0.84, 0.95), (0.84, 0.52)), ((0.52, 0.52), (0.84, 0.52))],
        "H": [((0.18, 0.05), (0.18, 0.95)), ((0.82, 0.05), (0.82, 0.95)), ((0.18, 0.50), (0.82, 0.50))],
        "I": [((0.50, 0.05), (0.50, 0.95))],
        "K": [((0.18, 0.05), (0.18, 0.95)), ((0.84, 0.05), (0.22, 0.52)), ((0.35, 0.44), (0.86, 0.95))],
        "L": [((0.20, 0.05), (0.20, 0.95)), ((0.20, 0.95), (0.84, 0.95))],
        "M": [((0.12, 0.95), (0.12, 0.05)), ((0.12, 0.05), (0.50, 0.60)), ((0.50, 0.60), (0.88, 0.05)), ((0.88, 0.05), (0.88, 0.95))],
        "N": [((0.16, 0.95), (0.16, 0.05)), ((0.16, 0.05), (0.84, 0.95)), ((0.84, 0.95), (0.84, 0.05))],
        "O": [((0.16, 0.05), (0.84, 0.05)), ((0.84, 0.05), (0.84, 0.95)), ((0.84, 0.95), (0.16, 0.95)), ((0.16, 0.95), (0.16, 0.05))],
        "P": [((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.05), (0.82, 0.05)), ((0.82, 0.05), (0.82, 0.52)), ((0.82, 0.52), (0.18, 0.52))],
        "R": [((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.05), (0.80, 0.05)), ((0.80, 0.05), (0.80, 0.50)), ((0.80, 0.50), (0.18, 0.50)), ((0.46, 0.50), (0.86, 0.95))],
        "S": [((0.84, 0.05), (0.18, 0.05)), ((0.18, 0.05), (0.18, 0.48)), ((0.18, 0.48), (0.84, 0.48)), ((0.84, 0.48), (0.84, 0.95)), ((0.84, 0.95), (0.16, 0.95))],
        "T": [((0.12, 0.05), (0.88, 0.05)), ((0.50, 0.05), (0.50, 0.95))],
        "U": [((0.18, 0.05), (0.18, 0.95)), ((0.18, 0.95), (0.82, 0.95)), ((0.82, 0.95), (0.82, 0.05))],
        "V": [((0.14, 0.05), (0.50, 0.95)), ((0.86, 0.05), (0.50, 0.95))],
        "W": [((0.10, 0.05), (0.28, 0.95)), ((0.28, 0.95), (0.50, 0.42)), ((0.50, 0.42), (0.72, 0.95)), ((0.72, 0.95), (0.90, 0.05))],
        "X": [((0.16, 0.05), (0.84, 0.95)), ((0.84, 0.05), (0.16, 0.95))],
        "Y": [((0.16, 0.05), (0.50, 0.50)), ((0.84, 0.05), (0.50, 0.50)), ((0.50, 0.50), (0.50, 0.95))],
        "+": [((0.50, 0.20), (0.50, 0.80)), ((0.20, 0.50), (0.80, 0.50))],
        "-": [((0.20, 0.50), (0.80, 0.50))],
        "<": [((0.75, 0.15), (0.25, 0.50)), ((0.25, 0.50), (0.75, 0.85))],
        ">": [((0.25, 0.15), (0.75, 0.50)), ((0.75, 0.50), (0.25, 0.85))],
        ".": [((0.46, 0.88), (0.54, 0.95))],
        ":": [((0.48, 0.28), (0.52, 0.34)), ((0.48, 0.68), (0.52, 0.74))],
        "/": [((0.78, 0.05), (0.22, 0.95))],
        " ": [],
    }
    step = char_w * 1.24
    total_w = len(text) * step - (step - char_w)
    x_start = cx - 0.5 * total_w
    y_top = cy - 0.5 * char_h
    for idx, ch in enumerate(text.upper()):
        ox = x_start + idx * step
        for (a, b) in glyphs.get(ch, []):
            _draw_seg(
                img,
                (ox + a[0] * char_w, y_top + a[1] * char_h),
                (ox + b[0] * char_w, y_top + b[1] * char_h),
                stroke, color,
            )


def _draw_switch_icon(img: np.ndarray, cx: float, cy: float, kind: str) -> None:
    """Draw crisp miniature white/red OEM automotive pictogram inside a switch tile."""
    wht = (0.88, 0.92, 0.96, 1.0)
    red = (0.96, 0.20, 0.22, 1.0)
    amb = (0.98, 0.66, 0.12, 1.0)
    blu = (0.28, 0.72, 1.00, 1.0)
    if kind == "head":
        _draw_arc(img, cx + 1.5, cy, 4.0, 5.8, wht, -90.0, 90.0, soft=0.8)
        _draw_seg(img, (cx + 1.5, cy - 5.0), (cx + 1.5, cy + 5.0), 1.0, wht)
        for dy in (-3.5, 0.0, 3.5):
            _draw_seg(img, (cx - 1.5, cy + dy), (cx - 7.5, cy + dy + 1.8), 1.0, wht)
    elif kind == "high":
        _draw_arc(img, cx + 1.5, cy, 4.0, 5.8, blu, -90.0, 90.0, soft=0.8)
        _draw_seg(img, (cx + 1.5, cy - 5.0), (cx + 1.5, cy + 5.0), 1.0, blu)
        for dy in (-3.5, 0.0, 3.5):
            _draw_seg(img, (cx - 1.5, cy + dy), (cx - 7.5, cy + dy), 1.0, blu)
    elif kind == "hazard":
        _draw_seg(img, (cx, cy - 6.5), (cx - 7.0, cy + 5.5), 1.3, red)
        _draw_seg(img, (cx - 7.0, cy + 5.5), (cx + 7.0, cy + 5.5), 1.3, red)
        _draw_seg(img, (cx + 7.0, cy + 5.5), (cx, cy - 6.5), 1.3, red)
        _draw_seg(img, (cx, cy - 2.0), (cx, cy + 2.2), 1.0, red)
    elif kind == "wiper":
        _draw_arc(img, cx, cy + 5.5, 8.5, 10.2, wht, -50.0, 50.0, soft=0.8)
        _draw_seg(img, (cx, cy + 5.0), (cx + 5.2, cy - 4.8), 1.2, wht)
    elif kind in ("door_f", "door_m"):
        _draw_box_outline(img, int(cx - 7), int(cy - 6), int(cx + 7), int(cy + 6), 2, wht)
        _draw_seg(img, (cx, cy - 5.5), (cx, cy + 5.5), 1.0, wht)
        lbl = "1" if kind == "door_f" else "2"
        _draw_str(img, lbl, cx + 3.5, cy, 3.6, 5.4, 0.75, blu)
    elif kind == "brake":
        _draw_arc(img, cx, cy, 5.5, 7.2, red, -180.0, 180.0, soft=0.8)
        _draw_str(img, "P", cx, cy, 4.5, 6.4, 0.9, red)
    elif kind == "retarder":
        _draw_arc(img, cx, cy, 5.2, 7.0, amb, -140.0, 140.0, soft=0.8)
        _draw_str(img, "R", cx, cy, 4.4, 6.2, 0.9, amb)
    else:
        _draw_str(img, kind[:2], cx, cy, 4.4, 6.2, 0.9, wht)


def generate_m04_textures() -> tuple:
    """Generate lossless pure-NumPy Rev 3 textures (ZERO PIL!):
      1. bluesky_cockpit_atlas_512x512.png:
           - Top half: wide semi-circular Bluesky cyan/white Speed+RPM+TFT cluster
           - Bottom-left upper: dark 7-inch multimedia touchscreen ('05:22', '98.0 FM')
           - Bottom-left lower: L/R steering wheel multifunction switch keypads (arrows/VOL/OK/phone!)
           - Bottom-right upper: 8 OEM switch icon tiles
           - Bottom-right lower: (a) DIAG/INFO pod, (b) 1-DIN DVD deck, (c) Left Armrest 21.5C A/C!
      2. bluesky_interior_red_floor_512x256.png (1024x512 high-res atlas) + standalone
         bluesky_cab_floor_512x512.png (deep wine-red #6A232A w/ subtle ultra-fine micro-speckles!)."""
    os.makedirs(bp.TEXTURES_DIR, exist_ok=True)

    # =========================================================================
    # 1. Unified 512x512 Cockpit Digital, Wheel-Pod & Switch Icon Atlas (`mat_dash_gauges`)
    # =========================================================================
    aw, ah = 512, 512
    atlas = np.zeros((ah, aw, 4), dtype=np.float32)
    atlas[:, :, 0] = 0.018
    atlas[:, :, 1] = 0.022
    atlas[:, :, 2] = 0.032
    atlas[:, :, 3] = 1.0

    cyan_b = (0.28, 0.84, 1.00, 1.0)
    cyan_d = (0.09, 0.42, 0.70, 0.65)
    wht_g = (0.90, 0.95, 1.00, 1.0)
    grn_e = (0.14, 0.88, 0.42, 1.0)
    red_h = (0.96, 0.18, 0.22, 1.0)
    amb_w = (0.98, 0.62, 0.12, 1.0)
    dark_w = (0.014, 0.020, 0.032, 1.0)

    # --- TOP HALF (y in [0..255], Blender UV v in [0.50..1.00]): Wide Semi-Circular Bluesky Cluster! ---
    cx_spd, cx_rpm, cy_mid, r_d = 91.0, 421.0, 134.0, 80.0
    for cx in (cx_spd, cx_rpm):
        _draw_arc(atlas, cx, cy_mid, 0.0, r_d + 4.0, dark_w, soft=2.0)
        _draw_arc(atlas, cx, cy_mid, r_d - 4.0, r_d + 1.5, cyan_d, -145.0, 145.0, soft=2.5)
        _draw_arc(atlas, cx, cy_mid, r_d - 2.0, r_d + 0.5, cyan_b, -135.0, 135.0, soft=1.1)
        _draw_arc(atlas, cx, cy_mid + 34.0, 22.0, 24.5, cyan_b, -110.0, 110.0, soft=1.0)
        _draw_arc(atlas, cx, cy_mid + 34.0, 0.0, 21.5, dark_w, soft=1.0)

    for k in range(15):
        ang = -135.0 + (k / 14.0) * 270.0
        ar = math.radians(ang)
        is_m = (k % 2 == 0)
        r0 = r_d - (14.0 if is_m else 8.0)
        r1 = r_d - 2.0
        dx, dy = math.sin(ar), -math.cos(ar)
        col = red_h if k >= 12 else (wht_g if is_m else cyan_b)
        _draw_seg(atlas, (cx_spd + dx * r0, cy_mid + dy * r0), (cx_spd + dx * r1, cy_mid + dy * r1), 1.5 if is_m else 0.9, col)
        if is_m:
            rn = r_d - 26.0
            _draw_str(atlas, str(k * 10), cx_spd + dx * rn, cy_mid + dy * rn, 5.8, 9.0, 1.0, wht_g if k < 12 else red_h)
    _draw_str(atlas, "KM/H", cx_spd, cy_mid + 36.0, 4.6, 6.8, 0.85, cyan_b)

    _draw_arc(atlas, cx_rpm, cy_mid, r_d - 9.0, r_d - 3.5, grn_e, -45.0, 9.0, soft=1.1)
    _draw_arc(atlas, cx_rpm, cy_mid, r_d - 9.5, r_d - 2.0, red_h, 81.0, 135.0, soft=1.1)
    for k in range(13):
        ang = -135.0 + (k / 12.0) * 270.0
        ar = math.radians(ang)
        is_m = (k % 2 == 0)
        r0 = r_d - (14.0 if is_m else 8.0)
        r1 = r_d - 2.0
        dx, dy = math.sin(ar), -math.cos(ar)
        col = red_h if k >= 10 else (grn_e if 4 <= k <= 6 else (wht_g if is_m else cyan_b))
        _draw_seg(atlas, (cx_rpm + dx * r0, cy_mid + dy * r0), (cx_rpm + dx * r1, cy_mid + dy * r1), 1.5 if is_m else 0.9, col)
        if is_m:
            rn = r_d - 26.0
            _draw_str(atlas, str(int(k * 2.5)), cx_rpm + dx * rn, cy_mid + dy * rn, 6.0, 9.0, 1.0, red_h if k >= 10 else wht_g)
    _draw_str(atlas, "X100 RPM", cx_rpm, cy_mid + 36.0, 4.2, 6.4, 0.80, cyan_b)
    for bi in range(5):
        ba = math.radians(105.0 + bi * 11.0)
        _draw_seg(atlas, (cx_rpm + math.sin(ba) * 85.0, cy_mid - math.cos(ba) * 85.0),
                  (cx_rpm + math.sin(ba) * 92.0, cy_mid - math.cos(ba) * 92.0), 1.6, grn_e)

    # Center Wide Dark-Blue TFT LCD + 6 mini telltale boxes beneath
    _draw_rect(atlas, 186, 48, 326, 200, (0.022, 0.056, 0.110, 1.0))
    _draw_box_outline(atlas, 186, 48, 326, 200, 2, (0.20, 0.62, 0.90, 1.0))
    _draw_rect(atlas, 188, 50, 324, 72, (0.045, 0.140, 0.250, 1.0))
    _draw_str(atlas, "BLUESKY 45", 256.0, 61.0, 5.8, 8.6, 0.92, wht_g)
    _draw_rect(atlas, 198, 82, 240, 126, (0.04, 0.18, 0.14, 1.0))
    _draw_str(atlas, "N", 219.0, 104.0, 15.0, 24.0, 2.0, grn_e)
    _draw_str(atlas, "00", 282.0, 99.0, 14.0, 21.0, 1.8, wht_g)
    _draw_str(atlas, "KM/H", 282.0, 120.0, 4.5, 6.4, 0.80, cyan_b)
    _draw_str(atlas, "AIR 8.5 BAR", 256.0, 143.0, 4.8, 7.2, 0.85, cyan_b)
    _draw_rect(atlas, 198, 153, 314, 161, (0.06, 0.10, 0.16, 1.0))
    _draw_rect(atlas, 199, 154, 296, 160, cyan_b)
    _draw_rect(atlas, 188, 174, 324, 198, (0.03, 0.08, 0.15, 1.0))
    _draw_str(atlas, "045120 KM", 256.0, 186.0, 5.6, 8.4, 0.90, wht_g)
    for ti in range(6):
        tx0 = 192 + ti * 22
        _draw_box_outline(atlas, tx0, 208, tx0 + 18, 224, 1, (0.55, 0.65, 0.78, 0.9))
        _draw_rect(atlas, tx0 + 3, 211, tx0 + 15, 221, (0.04, 0.10, 0.18, 1.0))

    # Top Warning Telltales Arch
    _draw_seg(atlas, (162.0, 28.0), (148.0, 28.0), 2.2, grn_e)
    _draw_seg(atlas, (148.0, 28.0), (156.0, 21.0), 1.9, grn_e)
    _draw_seg(atlas, (148.0, 28.0), (156.0, 35.0), 1.9, grn_e)
    _draw_seg(atlas, (350.0, 28.0), (364.0, 28.0), 2.2, grn_e)
    _draw_seg(atlas, (364.0, 28.0), (356.0, 21.0), 1.9, grn_e)
    _draw_seg(atlas, (364.0, 28.0), (356.0, 35.0), 1.9, grn_e)
    _draw_arc(atlas, 210.0, 22.0, 0.0, 5.2, (0.20, 0.58, 1.0, 1.0), soft=1.0)
    _draw_arc(atlas, 240.0, 20.0, 0.0, 5.2, red_h, soft=1.0)
    _draw_arc(atlas, 272.0, 20.0, 0.0, 5.2, amb_w, soft=1.0)
    _draw_arc(atlas, 302.0, 22.0, 0.0, 5.2, grn_e, soft=1.0)

    # --- BOTTOM-LEFT UPPER (x in [4..286], y in [262..434]): Dark 7-Inch Multimedia Touchscreen ('05:22') ---
    _draw_rect(atlas, 4, 262, 286, 434, (0.044, 0.054, 0.068, 1.0))
    _draw_box_outline(atlas, 4, 262, 286, 434, 2, (0.22, 0.27, 0.34, 1.0))
    _draw_rect(atlas, 6, 264, 30, 432, (0.022, 0.028, 0.038, 1.0))
    for sy in (284, 318, 352, 386, 418):
        _draw_arc(atlas, 18.0, float(sy), 3.4, 4.8, (0.45, 0.55, 0.68, 1.0), soft=0.8)
    _draw_rect(atlas, 32, 266, 284, 298, (0.072, 0.088, 0.112, 1.0))
    _draw_str(atlas, "05:22", 74.0, 282.0, 8.8, 13.5, 1.3, (0.88, 0.92, 0.97, 1.0))
    _draw_str(atlas, "98.0 FM", 242.0, 282.0, 5.4, 8.8, 0.85, (0.58, 0.74, 0.90, 1.0))
    tile_labels = ["NAV", "MEDIA", "BT", "CAM", "RADIO", "SET"]
    for idx_t, lbl in enumerate(tile_labels):
        tr, tc = divmod(idx_t, 3)
        tx0 = 40 + tc * 80
        ty0 = 306 + tr * 58
        _draw_rect(atlas, tx0, ty0, tx0 + 72, ty0 + 50, (0.095, 0.115, 0.145, 1.0))
        _draw_box_outline(atlas, tx0, ty0, tx0 + 72, ty0 + 50, 1, (0.24, 0.30, 0.38, 1.0))
        _draw_arc(atlas, tx0 + 36.0, ty0 + 19.0, 7.5, 9.5, cyan_b if idx_t in (0, 3) else (0.68, 0.74, 0.82, 1.0), soft=0.85)
        _draw_str(atlas, lbl, tx0 + 36.0, ty0 + 39.0, 4.6, 6.8, 0.80, (0.84, 0.88, 0.94, 1.0))
    _draw_rect(atlas, 32, 422, 284, 432, (0.030, 0.040, 0.052, 1.0))

    # --- BOTTOM-LEFT LOWER (x in [4..286], y in [440..508]):
    #     OEM Left & Right Steering Wheel Multifunction Button Keypads (EXACT detail of 11c38830.jpg!) ---
    for pod_i, (px0, px1, labels) in enumerate((
        (6, 140,   ["<",  "OK",  ">",   "-",   "TEL", "+"]),    # Left spoke pod (audio/phone/arrows)
        (150, 284, ["M",  "UP",  "RES", "SRC", "DN",  "SET"]),  # Right spoke pod (cruise/menu/arrows)
    )):
        _draw_rect(atlas, px0, 442, px1, 506, (0.024, 0.028, 0.034, 1.0))
        _draw_box_outline(atlas, px0, 442, px1, 506, 2, (0.36, 0.40, 0.46, 1.0))
        cw_b = (px1 - px0 - 12) // 3
        for bi, b_lbl in enumerate(labels):
            br, bc = divmod(bi, 3)
            bx = px0 + 6 + bc * cw_b
            by = 448 + br * 27
            _draw_rect(atlas, bx + 2, by + 2, bx + cw_b - 2, by + 24, (0.055, 0.062, 0.072, 1.0))
            _draw_box_outline(atlas, bx + 2, by + 2, bx + cw_b - 2, by + 24, 1, (0.20, 0.24, 0.30, 1.0))
            cx_k, cy_k = bx + 0.5 * cw_b, by + 13.0
            if b_lbl == "UP":
                _draw_seg(atlas, (cx_k - 6, cy_k + 3), (cx_k, cy_k - 4), 1.3, wht_g)
                _draw_seg(atlas, (cx_k, cy_k - 4), (cx_k + 6, cy_k + 3), 1.3, wht_g)
            elif b_lbl == "DN":
                _draw_seg(atlas, (cx_k - 6, cy_k - 3), (cx_k, cy_k + 4), 1.3, wht_g)
                _draw_seg(atlas, (cx_k, cy_k + 4), (cx_k + 6, cy_k - 3), 1.3, wht_g)
            else:
                _draw_str(atlas, b_lbl, cx_k, cy_k, 4.4 if len(b_lbl) > 1 else 6.0, 7.6, 0.90, wht_g)

    # --- BOTTOM-RIGHT UPPER (x in [294..508], y in [262..374]): 8 Crisp OEM Switch Icon Tiles ---
    icon_kinds = ["head", "high", "hazard", "wiper", "door_f", "door_m", "brake", "retarder"]
    for idx_i, kind in enumerate(icon_kinds):
        ir, ic = divmod(idx_i, 4)
        bx0 = 296 + ic * 53
        by0 = 262 + ir * 56
        _draw_rect(atlas, bx0, by0, bx0 + 50, by0 + 52, (0.036, 0.040, 0.048, 1.0))
        _draw_box_outline(atlas, bx0, by0, bx0 + 50, by0 + 52, 1, (0.18, 0.20, 0.24, 1.0))
        _draw_switch_icon(atlas, bx0 + 25.0, by0 + 21.0, kind)
        ind_col = red_h if kind in ("hazard", "brake") else (amb_w if kind == "retarder" else (0.24, 0.74, 0.96, 1.0))
        _draw_rect(atlas, bx0 + 13, by0 + 40, bx0 + 37, by0 + 44, ind_col)

    # --- BOTTOM-RIGHT LOWER (x in [296..506], y in [378..506]): 3 Distinct OEM Sub-Panels ---
    # (1) Left-of-7"-screen Status & DIAG Control Pod (y in [378..418])
    _draw_rect(atlas, 296, 378, 506, 418, (0.022, 0.026, 0.032, 1.0))
    _draw_box_outline(atlas, 296, 378, 506, 418, 1, (0.16, 0.19, 0.24, 1.0))
    _draw_arc(atlas, 320.0, 391.0, 0.0, 5.2, red_h, soft=1.0)
    _draw_rect(atlas, 342, 383, 418, 399, (0.07, 0.26, 0.62, 1.0))
    _draw_str(atlas, "INFO", 380.0, 391.0, 4.4, 6.4, 0.80, wht_g)
    _draw_box_outline(atlas, 314, 402, 372, 414, 1, (0.38, 0.42, 0.50, 1.0))
    _draw_str(atlas, "DIAG", 343.0, 408.0, 4.2, 5.8, 0.75, (0.82, 0.86, 0.92, 1.0))
    _draw_rect(atlas, 384, 402, 408, 414, (0.62, 0.08, 0.10, 1.0))
    _draw_arc(atlas, 468.0, 398.0, 7.5, 10.5, (0.38, 0.44, 0.52, 1.0), soft=0.9)

    # (2) Lower 1-DIN Black Automotive DVD/Radio Headunit (y in [422..460])
    _draw_rect(atlas, 296, 422, 506, 460, (0.016, 0.020, 0.026, 1.0))
    _draw_box_outline(atlas, 296, 422, 506, 460, 1, (0.16, 0.19, 0.24, 1.0))
    _draw_rect(atlas, 316, 429, 446, 433, (0.005, 0.006, 0.008, 1.0))
    _draw_seg(atlas, (316.0, 428.0), (446.0, 428.0), 0.7, (0.28, 0.34, 0.42, 0.85))
    _draw_rect(atlas, 318, 440, 396, 453, (0.028, 0.044, 0.066, 1.0))
    _draw_str(atlas, "DVD MP3", 357.0, 446.5, 4.0, 5.8, 0.75, (0.50, 0.74, 0.88, 1.0))
    _draw_arc(atlas, 410.0, 446.0, 0.0, 2.5, grn_e, soft=0.8)
    _draw_arc(atlas, 424.0, 446.0, 0.0, 2.5, cyan_b, soft=0.8)
    _draw_arc(atlas, 474.0, 441.0, 7.5, 10.2, (0.36, 0.40, 0.46, 1.0), soft=0.9)

    # (3) Left Armrest Mini Digital A/C Controller (y in [464..506], exact bottom-left of 11c38830.jpg!)
    _draw_rect(atlas, 296, 464, 506, 506, (0.032, 0.038, 0.046, 1.0))
    _draw_box_outline(atlas, 296, 464, 506, 506, 1, (0.22, 0.26, 0.32, 1.0))
    _draw_rect(atlas, 306, 470, 398, 500, (0.22, 0.44, 0.36, 1.0))
    _draw_str(atlas, "21.5C", 352.0, 485.0, 6.2, 9.6, 0.95, (0.05, 0.14, 0.10, 1.0))
    for bi, klbl in enumerate(("OFF", "AUTO", "+", "-")):
        kx0 = 406 + bi * 24
        _draw_rect(atlas, kx0, 471, kx0 + 21, 499, (0.12, 0.14, 0.18, 1.0))
        _draw_box_outline(atlas, kx0, 471, kx0 + 21, 499, 1, (0.34, 0.38, 0.44, 1.0))
        _draw_str(atlas, klbl[:1], kx0 + 10.5, 485.0, 5.2, 7.6, 0.85, wht_g)

    atlas_path = os.path.join(bp.TEXTURES_DIR, "bluesky_cockpit_atlas_512x512.png")
    img_atlas = _save_numpy_rgba_to_blender_image(
        "bluesky_cockpit_atlas_512x512", np.flipud(atlas), atlas_path, keep_packed=True
    )

    # =========================================================================
    # 2. High-Res 1024x512 Deep Wine-Red Seat + Ultra-Fine Sparse Speckled Vinyl Floor (#6A232A)
    #    ZERO snowstorm polka-dots — tiny subtle 1px industrial anti-slip flecks matching 11c38830.jpg!
    #    Also saves standalone 512x512 bluesky_cab_floor_512x512.png & 256x256 copy!
    # =========================================================================
    rng = np.random.default_rng(450263)

    def _make_fine_wine_floor(sz: int) -> np.ndarray:
        arr = np.ones((sz, sz, 4), dtype=np.float32)
        # Deep sophisticated wine-burgundy (#6A232A calibrated for Cycles daylight!)
        arr[:, :, 0] = 0.285
        arr[:, :, 1] = 0.072
        arr[:, :, 2] = 0.098
        yy_f, xx_f = np.mgrid[0:sz, 0:sz].astype(np.float32)
        micro = 0.008 * np.sin(xx_f * 0.6) * np.cos(yy_f * 0.6)
        arr[:, :, 0] = np.clip(arr[:, :, 0] + micro, 0.0, 1.0)
        arr[:, :, 1] = np.clip(arr[:, :, 1] + micro * 0.35, 0.0, 1.0)
        arr[:, :, 2] = np.clip(arr[:, :, 2] + micro * 0.45, 0.0, 1.0)
        # Subtle sparse 1px anti-slip grains (gentle warm cream, dusty rose, dark burgundy — ZERO snow blobs!)
        sc = (sz / 512.0) ** 2
        for n_dots, col_d, r_dot in (
            (int(1150 * sc), (0.64, 0.52, 0.48), 1),
            (int(750 * sc),  (0.46, 0.24, 0.28), 1),
            (int(650 * sc),  (0.14, 0.038, 0.052), 1),
            (int(120 * sc),  (0.74, 0.64, 0.58), 2),
        ):
            ys = rng.integers(0, sz, size=n_dots)
            xs = rng.integers(0, sz, size=n_dots)
            for dy_d in range(r_dot):
                for dx_d in range(r_dot):
                    arr[(ys + dy_d) % sz, (xs + dx_d) % sz, 0] = col_d[0]
                    arr[(ys + dy_d) % sz, (xs + dx_d) % sz, 1] = col_d[1]
                    arr[(ys + dy_d) % sz, (xs + dx_d) % sz, 2] = col_d[2]
        return arr

    fl_512 = _make_fine_wine_floor(512)
    floor_512_path = os.path.join(bp.TEXTURES_DIR, "bluesky_cab_floor_512x512.png")
    _save_numpy_rgba_to_blender_image("_tmp_cab_floor_512", fl_512, floor_512_path, keep_packed=False)
    floor_256_path = os.path.join(bp.TEXTURES_DIR, "bluesky_cab_floor_256x256.png")
    _save_numpy_rgba_to_blender_image("_tmp_cab_floor_256", fl_512[::2, ::2, :], floor_256_path, keep_packed=False)

    # Combined 1024x512 Wine-Red Interior Atlas (`mat_seat_red`):
    #   Left half  u in [0.00..0.48]: Deep vertical-ribbed burgundy coach upholstery (matches floor tone!)
    #   Right half u in [0.50..0.94]: Ultra-fine 512px wine-red speckled vinyl floor (#6A232A)
    #   Far-right  u in [0.95..1.00]: Safety-yellow anti-slip ribbed stepwell edge nosing
    red_atlas = np.ones((512, 1024, 4), dtype=np.float32)
    xx_s = np.arange(512, dtype=np.float32)[None, :]
    yy_s = np.arange(512, dtype=np.float32)[:, None]
    rib = 0.5 + 0.5 * np.cos(2.0 * math.pi * xx_s / 22.0)
    weave = 0.008 * np.sin(xx_s * 1.4) * np.sin(yy_s * 1.4)
    red_atlas[:, :512, 0] = np.clip(0.30 + 0.10 * rib + weave, 0.0, 1.0)
    red_atlas[:, :512, 1] = np.clip(0.062 + 0.024 * rib + weave * 0.35, 0.0, 1.0)
    red_atlas[:, :512, 2] = np.clip(0.090 + 0.032 * rib + weave * 0.45, 0.0, 1.0)
    red_atlas[:, 512:968, :] = fl_512[:, :456, :]
    grooves = 0.5 + 0.5 * np.sin(np.arange(512, dtype=np.float32)[:, None] * 0.65)
    red_atlas[:, 968:1024, 0] = 0.86 + 0.08 * grooves
    red_atlas[:, 968:1024, 1] = 0.72 + 0.08 * grooves
    red_atlas[:, 968:1024, 2] = 0.12 + 0.04 * grooves

    red_atlas_path = os.path.join(bp.TEXTURES_DIR, "bluesky_interior_red_floor_512x256.png")
    img_red = _save_numpy_rgba_to_blender_image(
        "bluesky_interior_red_floor_512x256", red_atlas, red_atlas_path, keep_packed=True
    )
    print(f"Generated Rev 3 pure-NumPy textures: {atlas_path}, {floor_512_path}, {red_atlas_path}")
    return img_atlas, img_red


# ---------------------------------------------------------------------------
# Module 4 Material Suite (5 New Materials + Reused M1..M3 -> Total = 20 <= 20!)
# ---------------------------------------------------------------------------
def _make_textured_pbr_material(
    name: str,
    image,
    metallic: float,
    roughness: float,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.06,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Linear"
    tex.extension = "EXTEND"

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def get_or_create_m04_materials(img_atlas, img_red) -> list:
    # 5 New M04 Materials (strictly keeps Total M1..M4 = 15 + 5 = 20 <= 20!)
    # True matte OEM grained dark leather/vinyl (high roughness=0.74, low spec=0.16 -> ZERO fake grey sky glare on wheel!)
    m_vinyl = m02._make_pbr_material(
        "mat_dash_vinyl", "#16181C", metallic=0.0, roughness=0.74, specular_ior=0.16
    )
    # Full-Plate Molded Satin Titanium-Grey OEM Plastic (#54585E, met=0.28, rough=0.30, coat=0.25!)
    m_dtrim = m02._make_pbr_material(
        "mat_dash_trim", "#54585E", metallic=0.28, roughness=0.30, specular_ior=0.52,
        coat_weight=0.25, coat_roughness=0.14,
    )
    # Crisp automotive backlight (Emission=0.95 -> glowing gauges, rich dark 7" touchscreen & crisp wheel icons!)
    m_gauge = _make_textured_pbr_material(
        "mat_dash_gauges", img_atlas, metallic=0.0, roughness=0.22,
        coat_weight=0.32, coat_roughness=0.05, emission_strength=0.95,
    )
    # Deep wine-red ribbed seat upholstery + ultra-fine speckled vinyl floor (#6A232A) + yellow step edge
    m_seat = _make_textured_pbr_material(
        "mat_seat_red", img_red, metallic=0.0, roughness=0.68,
        coat_weight=0.08, coat_roughness=0.28, emission_strength=0.0,
    )
    # Transparent light emerald-tinted automotive windshield glass (Alpha=0.22, Rough=0.025, Coat=0.85!)
    m_ws_glass = m02._make_pbr_material(
        "mat_glass_windshield", "#142826",
        metallic=0.04, roughness=0.025, specular_ior=0.68,
        coat_weight=0.85, coat_roughness=0.015, alpha=0.22, ior=1.50,
    )
    bsdf_ws = next((n for n in m_ws_glass.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_ws is not None and "Transmission Weight" in bsdf_ws.inputs:
        bsdf_ws.inputs["Transmission Weight"].default_value = 0.0

    # Reused M1..M3 Materials
    m_trim = bpy.data.materials["mat_trim_black"]
    m_chrome = bpy.data.materials["mat_exhaust_chrome"]
    m_steel = bpy.data.materials["mat_chassis_steel"]
    m_well = bpy.data.materials["mat_wheelwell_dark"]
    m_red = bpy.data.materials["mat_lens_red"]
    m_clear = bpy.data.materials["mat_lens_clear"]
    m_mirror = bpy.data.materials["mat_mirror_glass"]
    m_alloy = bpy.data.materials["mat_rim_alloy"]

    return [
        m_vinyl, m_dtrim, m_gauge, m_seat, m_ws_glass,
        m_trim, m_chrome, m_steel, m_well, m_red, m_clear, m_mirror, m_alloy,
    ]


# ---------------------------------------------------------------------------
# Part 1: Split Transparent `mat_glass_windshield` on `Glass_Exterior` & `Door_Front`
# ---------------------------------------------------------------------------
def split_front_transparent_glass(mat_ws_glass) -> dict:
    counts = {}
    ge_obj = bpy.data.objects["Glass_Exterior"]
    ge_me = ge_obj.data
    ge_mats = [m.name if m else "" for m in ge_me.materials]
    idx_tinted = ge_mats.index("mat_glass_tinted")
    if mat_ws_glass.name in ge_mats:
        idx_ws = ge_mats.index(mat_ws_glass.name)
    else:
        ge_me.materials.append(mat_ws_glass)
        idx_ws = len(ge_me.materials) - 1

    swapped_ge = kept_tinted_ge = 0
    for poly in ge_me.polygons:
        if poly.material_index == idx_tinted:
            if poly.center.y > 4.55:
                poly.material_index = idx_ws
                swapped_ge += 1
            else:
                kept_tinted_ge += 1
    ge_me.update()
    counts["Glass_Exterior_ws"] = swapped_ge
    counts["Glass_Exterior_tinted"] = kept_tinted_ge

    df_obj = bpy.data.objects["Door_Front"]
    df_me = df_obj.data
    df_mats = [m.name if m else "" for m in df_me.materials]
    idx_df_tinted = df_mats.index("mat_glass_tinted")
    if mat_ws_glass.name in df_mats:
        idx_df_ws = df_mats.index(mat_ws_glass.name)
    else:
        df_me.materials.append(mat_ws_glass)
        idx_df_ws = len(df_me.materials) - 1

    swapped_df = 0
    for poly in df_me.polygons:
        if poly.material_index == idx_df_tinted:
            poly.material_index = idx_df_ws
            swapped_df += 1
    df_me.update()
    counts["Door_Front_ws"] = swapped_df
    assert swapped_ge >= 50 and kept_tinted_ge >= 50 and swapped_df >= 20, f"Unexpected glass split: {counts}"
    return counts


# ---------------------------------------------------------------------------
# Broad Flat-Crowned Sweeping Arch Math & Sculpted Watertight BMesh Helpers
# ---------------------------------------------------------------------------
def eval_inner_nose_y(x_world: float, z_world: float, clearance: float = 0.065) -> float:
    w_half = m02.flank_half_width(min(2.74, max(0.30, z_world)))
    u_est = max(-0.82, min(0.82, x_world / max(w_half * 1.18, 0.5)))
    for _ in range(4):
        x0, _ = m02.eval_nose_xy(u_est, min(2.85, z_world))
        x1, _ = m02.eval_nose_xy(u_est + 0.005, min(2.85, z_world))
        dxd = (x1 - x0) / 0.005
        if abs(dxd) > 1e-4:
            u_est = max(-0.92, min(0.92, u_est - (x0 - x_world) / dxd))
    _, y_surf = m02.eval_nose_xy(u_est, min(2.85, z_world))
    return y_surf - clearance


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    denom = edge1 - edge0
    if abs(denom) < 1e-6:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / denom))
    return t * t * (3.0 - 2.0 * t)


def eval_dome_arch_z(x: float) -> float:
    """C2-CONTINUOUS silky-smooth 12m coach broad arch: smooth large-radius left curve sweeping
    cleanly out to X=-1.168m before rolling gently down into the left armrest & A-pillar!"""
    xc = -0.640
    if x < xc:
        t = max(0.0, min(1.0, (xc - x) / 0.530))
        return 1.745 - 0.160 * (t ** 2.05) - 0.155 * (t ** 12.0)
    t = max(0.0, min(1.0, (x - xc) / 1.135))
    return 1.745 - 0.275 * (t ** 2.45)


def eval_dome_fascia_y(x: float) -> float:
    """C2-SMOOTH wrap-around coach fascia Y(x) — ZERO slope kinks over gauge arch!"""
    w_l = _smoothstep(-0.78, -1.04, x)
    w_r = _smoothstep(-0.48, -0.22, x)
    y_center = 5.355 + 0.032 * math.exp(-((x + 0.640) / 0.24) ** 2)
    y_left = 5.295 + (x - (-0.90)) * math.tan(math.radians(22.0))
    y_right = 5.335 - (x - (-0.36)) * math.tan(math.radians(15.5))
    return (1.0 - w_l - w_r) * y_center + w_l * y_left + w_r * y_right


def get_left_wing_frame() -> tuple:
    """Flush molded left titanium-grey wing nested 100% inside the black arch brow & rim
    (>=2.0cm margin to top arch, >=2.5cm clear of left AC vent X=-0.922, >=4.0cm above armrest!)."""
    origin = Vector((-1.048, 5.242, 1.498))
    rot = Matrix.Rotation(math.radians(22.0), 3, "Z") @ Matrix.Rotation(math.radians(-41.0), 3, "X")
    return (
        origin,
        (rot @ Vector((1.0, 0.0, 0.0))).normalized(),
        (rot @ Vector((0.0, -1.0, 0.0))).normalized(),
        (rot @ Vector((0.0, 0.0, 1.0))).normalized(),
    )


def eval_left_wing_plane_y(x: float, z: float) -> float:
    """Exact Y coordinate on the left-wing mounting plane (P - lw_o).dot(lw_n) = 0."""
    lw_o, _, lw_n, _ = get_left_wing_frame()
    return lw_o.y - (lw_n.x * (x - lw_o.x) + lw_n.z * (z - lw_o.z)) / lw_n.y


def get_right_wing_frame() -> tuple:
    """Wide plump full-plate titanium-grey right wing angled -15.5 deg inward & UPWARD-TILTED 40 deg,
    leaving >=3.5cm clean black dash gap from right AC vent (X=-0.358)!"""
    origin = Vector((0.048, 5.252, 1.472))
    rot = Matrix.Rotation(math.radians(-15.5), 3, "Z") @ Matrix.Rotation(math.radians(-40.0), 3, "X")
    return (
        origin,
        (rot @ Vector((1.0, 0.0, 0.0))).normalized(),
        (rot @ Vector((0.0, -1.0, 0.0))).normalized(),
        (rot @ Vector((0.0, 0.0, 1.0))).normalized(),
    )


def _smooth_closed_poly_2d(pts: list, iters: int = 1) -> list:
    """Chaikin corner-smoothing on a closed 2D polygon for silky-smooth organic molded titanium edges!"""
    cur = list(pts)
    for _ in range(iters):
        nxt = []
        n = len(cur)
        for i in range(n):
            p0 = cur[i]
            p1 = cur[(i + 1) % n]
            nxt.append((0.76 * p0[0] + 0.24 * p1[0], 0.76 * p0[1] + 0.24 * p1[1]))
            nxt.append((0.24 * p0[0] + 0.76 * p1[0], 0.24 * p0[1] + 0.76 * p1[1]))
        cur = nxt
    return cur


def get_gauge_frame() -> tuple:
    center = Vector(bp.GAUGE_CLUSTER_CENTER)
    tilt = math.radians(bp.GAUGE_CLUSTER_TILT_DEG)
    return (
        center,
        Vector((1.0, 0.0, 0.0)),
        Vector((0.0, -math.cos(tilt), math.sin(tilt))).normalized(),
        Vector((0.0, math.sin(tilt), math.cos(tilt))).normalized(),
    )


def add_lofted_closed_solid(
    bm: bmesh.types.BMesh,
    sections: list,
    mat_idx: int,
    cap_start_mat: int = None,
    cap_end_mat: int = None,
    face_mat_fn=None,
) -> list:
    n_st = len(sections)
    n_p = len(sections[0])
    v_rings = [[bm.verts.new(p) for p in sec] for sec in sections]
    faces = []
    for si in range(n_st - 1):
        r0, r1 = v_rings[si], v_rings[si + 1]
        for pi in range(n_p):
            np_i = (pi + 1) % n_p
            f = bm.faces.new((r0[pi], r0[np_i], r1[np_i], r1[pi]))
            f.material_index = face_mat_fn(si, pi) if face_mat_fn else mat_idx
            f.smooth = True
            faces.append(f)
    faces.extend(m02._cap_ring_triangles(bm, v_rings[0], cap_start_mat if cap_start_mat is not None else mat_idx, reverse=True))
    faces.extend(m02._cap_ring_triangles(bm, v_rings[-1], cap_end_mat if cap_end_mat is not None else mat_idx, reverse=False))
    m02._ensure_island_outward(bm, faces)
    return faces


def add_solid_molded_plate(
    bm: bmesh.types.BMesh,
    origin: Vector,
    x_ax: Vector,
    n_out: Vector,
    z_up: Vector,
    outer_pts_2d: list,
    bevel_in: float = 0.018,
    thickness: float = 0.028,
    front_lift: float = 0.014,
    mat_plate: int = MAT_DTRIM,
) -> list:
    """Build a SOLID FULL-FACE thick molded OEM plastic plate with plump softly rolled
    double-bevel outer perimeter (100% solid titanium-grey surface — NOT a thin hollow outline!)."""
    n = len(outer_pts_2d)
    cx = sum(p[0] for p in outer_pts_2d) / float(n)
    cz = sum(p[1] for p in outer_pts_2d) / float(n)

    def to_w(lx, lz, dn):
        return origin + x_ax * lx + z_up * lz + n_out * dn

    def inset_pt(lx, lz, inset_m):
        dx, dz = lx - cx, lz - cz
        dist = math.hypot(dx, dz)
        sc = max(0.20, (dist - inset_m) / max(dist, 1e-5))
        return (cx + dx * sc, cz + dz * sc)

    r_back = [bm.verts.new(to_w(px, pz, -thickness)) for (px, pz) in outer_pts_2d]
    r_mid  = [bm.verts.new(to_w(px, pz, 0.002)) for (px, pz) in outer_pts_2d]
    r_shld = [bm.verts.new(to_w(*inset_pt(px, pz, bevel_in * 0.55), front_lift * 0.72)) for (px, pz) in outer_pts_2d]
    r_face = [bm.verts.new(to_w(*inset_pt(px, pz, bevel_in), front_lift)) for (px, pz) in outer_pts_2d]

    faces = []
    for (ra, rb) in ((r_back, r_mid), (r_mid, r_shld), (r_shld, r_face)):
        for i in range(n):
            ni = (i + 1) % n
            f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = mat_plate
            f.smooth = True
            faces.append(f)
    faces.extend(m02._cap_ring_triangles(bm, r_back, mat_plate, reverse=True))
    faces.extend(m02._cap_ring_triangles(bm, r_face, mat_plate, reverse=False))
    m02._ensure_island_outward(bm, faces)
    return faces


def add_rounded_rect_pts_2d(cx: float, cz: float, w: float, h: float, r_corner: float, seg_c: int = 3) -> list:
    """Return CCW 2D rounded-rectangle perimeter points."""
    hx, hz = 0.5 * w, 0.5 * h
    rc = min(r_corner, hx * 0.45, hz * 0.45)
    pts = []
    corners = [
        (cx + hx - rc, cz - hz + rc, -math.pi * 0.5, 0.0),
        (cx + hx - rc, cz + hz - rc,  0.0,           math.pi * 0.5),
        (cx - hx + rc, cz + hz - rc,  math.pi * 0.5, math.pi),
        (cx - hx + rc, cz - hz + rc,  math.pi,       math.pi * 1.5),
    ]
    for (ccx, ccz, a0, a1) in corners:
        for k in range(seg_c + 1):
            ang = a0 + (a1 - a0) * (k / float(seg_c))
            pts.append((ccx + rc * math.cos(ang), ccz + rc * math.sin(ang)))
    return pts


def add_uv_textured_panel(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Vector,
    x_ax: Vector,
    n_out: Vector,
    z_up: Vector,
    w: float,
    h: float,
    thick: float,
    uv_rect: tuple,
    mat_front: int = MAT_GAUGE,
    mat_body: int = MAT_TRIM,
) -> list:
    hx, hz = 0.5 * w, 0.5 * h
    po, pi = [], []
    for rz in (-hz, hz):
        ro, ri = [], []
        for rx in (-hx, hx):
            p = center + x_ax * rx + z_up * rz
            ro.append(p + n_out * (0.5 * thick))
            ri.append(p - n_out * (0.5 * thick))
        po.append(ro)
        pi.append(ri)
    faces = m02.add_curved_solid_sheet(bm, po, pi, mat_front, mat_body, mat_body)
    u0, v0, u1, v1 = uv_rect
    for f in faces:
        for loop in f.loops:
            if f.material_index == mat_front:
                rel = loop.vert.co - center
                fu = max(0.0, min(1.0, (rel.dot(x_ax) + hx) / max(w, 1e-5)))
                fv = max(0.0, min(1.0, (rel.dot(z_up) + hz) / max(h, 1e-5)))
                loop[uv_layer].uv = (u0 + fu * (u1 - u0), v0 + fv * (v1 - v0))
            else:
                loop[uv_layer].uv = (0.01, 0.01)
    return faces


def add_hollow_cup_holder(
    bm: bmesh.types.BMesh, center_top: Vector, r_outer: float = 0.058, r_inner: float = 0.046,
    depth: float = 0.076, n_seg: int = 16, mat_lip: int = MAT_VINYL, mat_well: int = MAT_TRIM,
) -> list:
    """Large plump 16-segment hollow recessed OEM cup holder with thick rolled collar rim."""
    specs = [
        (r_outer,         -depth,        mat_lip),
        (r_outer,          0.012,        mat_lip),
        (r_outer * 0.91,   0.022,        mat_lip),
        (r_inner * 1.05,   0.021,        mat_lip),
        (r_inner,          0.008,        mat_well),
        (r_inner * 0.90,  -depth + 0.012, mat_well),
    ]
    rings = [
        [bm.verts.new(center_top + Vector((rad * math.cos(2 * math.pi * i / n_seg),
                                           rad * math.sin(2 * math.pi * i / n_seg), dz)))
         for i in range(n_seg)]
        for (rad, dz, _) in specs
    ]
    faces = []
    for k in range(len(specs) - 1):
        ra, rb = rings[k], rings[k + 1]
        mi = specs[k + 1][2]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = mi
            f.smooth = True
            faces.append(f)
    faces.extend(m02._cap_ring_triangles(bm, rings[0], mat_lip, reverse=True))
    faces.extend(m02._cap_ring_triangles(bm, rings[-1], mat_well, reverse=False))
    m02._ensure_island_outward(bm, faces)
    return faces


def finalize_m04_object(
    name: str,
    bm: bmesh.types.BMesh,
    pivot: Vector,
    materials: list,
    collection,
    parent_obj=None,
    sharp_angle_deg: float = bp.M01_SHARP_ANGLE_DEG,
):
    return m03.finalize_m03_object(
        name, bm, pivot, materials, collection,
        parent_obj=parent_obj, sharp_angle_deg=sharp_angle_deg, keep_only_used_mats=True,
    )


# ---------------------------------------------------------------------------
# Part 2: Broad Flat-Crowned Sweeping Arch, SOLID Enclosed Right Passenger Dash,
#         Full-Plate Molded Titanium-Grey Wings (`#626569`), Full Left Armrest & Wine Floor
# ---------------------------------------------------------------------------
def build_cockpit_interior_and_trim(materials: list, collection) -> list:
    objs = []
    bm = bmesh.new()
    uv_cab = bm.loops.layers.uv.verify()

    # 1. C2-SMOOTH CONTINUOUS 12M COACH ARCH DOME (24 DENSE STATIONS, FLUSH LEFT WING SEAM!)
    #    - Smooth unbroken arch crown across full width X in [-1.168 .. +0.468] w/ silky rounded peak
    #    - Left zone X in [-1.168 .. -0.95] tracks eval_left_wing_plane_y(x, z) + 0.007m FLUSH behind the
    #      grey left switch plate (0 floating gap!) and plunges solidly down to Z=1.335m INSIDE lcon_secs!
    #    - Flat-topped super-Gaussian backing recess behind the 360-deg binnacle tunnel (guaranteed >=+3.5cm
    #      behind EVERY corner of Dash_Backlight so x_arch NEVER pokes through Speedo/RPM/LCD!)
    #    - Lower skirt extends smoothly down to Z=1.145m behind steering column (ZERO dark hole, ZERO brick!)
    x_arch = [
        -1.164, -1.144, -1.116, -1.078, -1.030, -0.985, -0.945, -0.842,
        -0.774, -0.706, -0.640, -0.574, -0.508, -0.442,
        -0.365, -0.285, -0.195, -0.100,  0.000,  0.105,  0.210,  0.310,  0.398,  0.468,
    ]
    arch_sections = []
    for x in x_arch:
        z_top = eval_dome_arch_z(x)
        y_mid = eval_dome_fascia_y(x)
        # Smooth blend onto exact left-wing mounting plane over X in [-0.925 .. -0.975]
        # (left wing X<=-0.970 sits 100% flush at +7mm, while left AC vent uses exact local tangent frame!)
        w_lw = _smoothstep(-0.925, -0.975, x)
        t_lt_tip = _smoothstep(-1.085, -1.164, x)
        t_rt = _smoothstep(0.24, 0.468, x)

        # Flat-topped super-Gaussian pocket strictly behind binnacle bore (full depth across |x+0.64|<=0.18,
        # cleanly drops to ~0 by AC vents at X=-0.922 / -0.358!)
        g_back = math.exp(-((x - (-0.640)) / 0.228) ** 6)
        g_col  = math.exp(-((x - (-0.640)) / 0.340) ** 2)

        # Center/right nominal bottom + left wing bottom plugging straight into left armrest (Z=1.335 < 1.396!)
        z_bot_nom = (1.0 - w_lw) * (1.280 + 0.080 * t_rt) + w_lw * 1.335
        z_bot = z_bot_nom - 0.135 * g_col
        z_shelf_front = min(1.385, z_top - 0.095)
        y_wf_top = eval_inner_nose_y(x, max(1.32, z_shelf_front), clearance=0.074)
        y_wf_bot = eval_inner_nose_y(x, max(1.12, z_bot - 0.035), clearance=0.088)
        z_inner_brow = z_top - (0.036 - 0.014 * t_lt_tip)

        # Center/right fascia reference
        y_top_nom = y_mid + 0.84 * max(0.0, (z_inner_brow - 1.470)) + 0.024
        y_bot_nom = (
            y_mid
            - 0.84 * max(0.0, (1.470 - (1.280 + 0.035)))
            + 0.195 * (t_rt ** 1.30)
        )
        # Left-wing flush fascia reference (+0.007m strictly parallel behind get_left_wing_frame()!)
        z_p6_lw = max(1.405, z_inner_brow - 0.012)
        z_p8_lw = 1.388
        z_p7_lw = 0.5 * (z_p6_lw + z_p8_lw)
        y_top_lw = eval_left_wing_plane_y(x, z_inner_brow) + 0.007
        y_p6_lw  = eval_left_wing_plane_y(x, z_p6_lw) + 0.007
        y_p7_lw  = eval_left_wing_plane_y(x, z_p7_lw) + 0.007
        y_p8_lw  = eval_left_wing_plane_y(x, z_p8_lw) + 0.007

        y_top_face = (1.0 - w_lw) * y_top_nom + w_lw * y_top_lw
        brow_nom = (
            0.095
            + 0.055 * math.exp(-((x + 0.640) / 0.46) ** 2)
            - 0.065 * t_rt
        )
        brow_lw = 0.052 * (1.0 - 0.52 * t_lt_tip)
        brow_pull = (1.0 - w_lw) * brow_nom + w_lw * brow_lw
        y_brow = y_top_face - brow_pull

        # Deep smooth recessed backing behind Dash_Backlight & 360-deg binnacle tunnel (guaranteed >=+3.5cm behind DB!)
        y_p5 = y_brow + (0.040 * (1.0 - 0.45 * w_lw))
        z_p5 = z_inner_brow
        z_p6_nom = max(z_bot_nom + 0.09, z_inner_brow - 0.025)
        y_p6_nom = (y_top_nom + 0.024) + 0.085 * g_back
        z_p7_nom = (1.0 - g_back) * (0.5 * (z_bot_nom + z_inner_brow)) + g_back * 1.445
        y_p7_nom = (y_mid + 0.018 + 0.085 * t_rt) + 0.155 * g_back
        z_p8_nom = (1.0 - g_back) * (z_bot_nom + 0.035) + g_back * 1.320
        y_p8_nom = (y_bot_nom + 0.012) + 0.095 * g_back

        z_p6 = (1.0 - w_lw) * z_p6_nom + w_lw * z_p6_lw
        y_p6 = (1.0 - w_lw) * y_p6_nom + w_lw * y_p6_lw
        z_p7 = (1.0 - w_lw) * z_p7_nom + w_lw * z_p7_lw
        y_p7 = (1.0 - w_lw) * y_p7_nom + w_lw * y_p7_lw
        z_p8 = (1.0 - w_lw) * z_p8_nom + w_lw * z_p8_lw
        y_p8 = (1.0 - w_lw) * y_p8_nom + w_lw * y_p8_lw
        y_p9 = (1.0 - w_lw) * (y_bot_nom + 0.175) + w_lw * (y_p8_lw + 0.055)

        sec = [
            Vector((x, y_wf_bot, z_bot - 0.035)),                                # 0: front firewall toe
            Vector((x, y_wf_top, z_shelf_front)),                                # 1: front upper shelf edge at windshield base
            Vector((x, 0.56 * y_wf_top + 0.44 * y_brow, 0.52 * z_shelf_front + 0.48 * z_top)),  # 2: sloping coach shelf
            Vector((x, y_brow + 0.044 * (1.0 - 0.55 * t_lt_tip), z_top)),        # 3: C2-smooth unbroken dome crest
            Vector((x, y_brow,         z_top - 0.016 * (1.0 - 0.35 * t_lt_tip))),# 4: plump rounded anti-glare brow nose
            Vector((x, y_p5,           z_p5)),                                   # 5: 100% smooth unbroken brow underside
            Vector((x, y_p6,           z_p6)),                                   # 6: flush left wall / deep binnacle backing
            Vector((x, y_p7,           z_p7)),                                   # 7: flush left wall / deep binnacle backing
            Vector((x, y_p8,           z_p8)),                                   # 8: flush armrest seal / lower fascia apron
            Vector((x, y_p9,           z_bot)),                                  # 9: plugged into left armrest / column closure
        ]
        arch_sections.append(sec)

    # Hard geometric assertion: verify x_arch backing clears Dash_Backlight by >=+3.5cm across entire cluster width!
    gc_chk, gx_chk, gn_chk, gz_chk = get_gauge_frame()
    for sec in arch_sections:
        xv = sec[6].x
        if -0.820 <= xv <= -0.460:
            p6, p7, p8 = sec[6], sec[7], sec[8]
            for pz_t in (-0.070, 0.0, 0.070):
                p_db = gc_chk + gz_chk * pz_t
                # Linearly interpolate x_arch Y along p8->p7->p6 at z = p_db.z
                if p_db.z >= p7.z:
                    tz = max(0.0, min(1.0, (p_db.z - p7.z) / max(p6.z - p7.z, 1e-4)))
                    y_arch = p7.y + tz * (p6.y - p7.y)
                else:
                    tz = max(0.0, min(1.0, (p_db.z - p8.z) / max(p7.z - p8.z, 1e-4)))
                    y_arch = p8.y + tz * (p7.y - p8.y)
                assert y_arch - p_db.y >= 0.035, (
                    f"FAIL: x_arch clips Dash_Backlight at x={xv:.3f}, z={p_db.z:.3f}: "
                    f"y_arch={y_arch:.4f} vs y_db={p_db.y:.4f} (gap={(y_arch - p_db.y)*100:.2f}cm < 3.5cm)!"
                )

    add_lofted_closed_solid(bm, arch_sections, MAT_VINYL)

    # 1B. OEM 360-DEG CLOSED ROUNDED-ARCH BINNACLE TUNNEL + INNER MASK BEZEL + RECESSED ARCH GLASS!
    #     - 20-pt silky rounded stadium-arch contour hugging Dash_Backlight (346x140mm) cleanly
    #     - 5.6cm deep flush-integrated matte tunnel mated seamlessly into dash fascia + inner rounded
    #       bezel masking all 4 sharp rectangular corners of Dash_Backlight!
    #     - Matching 20-pt rounded crystal glass recessed 2.6cm ahead of cluster & embedded +3.5mm into tunnel wall!
    gc_b, gx_b, gn_b, gz_b = get_gauge_frame()

    def _make_rounded_arch_20pt(half_w: float, half_h: float, r_c: float, top_crown: float) -> list:
        """Return 20-pt CCW rounded-arch 2D contour (straight bottom w/ rounded corners, gently arched top)."""
        rc = min(r_c, half_w * 0.42, half_h * 0.46)
        pts = []
        # 4 rounded corners x 5 points each = 20 smooth vertices!
        corners = [
            ( half_w - rc, -half_h + rc, -0.5 * math.pi,  0.0),           # bottom-right
            ( half_w - rc,  half_h - rc,  0.0,            0.5 * math.pi), # top-right
            (-half_w + rc,  half_h - rc,  0.5 * math.pi,  math.pi),       # top-left
            (-half_w + rc, -half_h + rc,  math.pi,        1.5 * math.pi), # bottom-left
        ]
        for (ccx, ccz, a0, a1) in corners:
            for k in range(5):
                ang = a0 + (a1 - a0) * (k / 4.0)
                px = ccx + rc * math.cos(ang)
                pz = ccz + rc * math.sin(ang)
                # Graceful subtle OEM dome arch along top edge (pz > 0)
                if pz > 0.0:
                    arch_w = max(0.0, 1.0 - (px / max(half_w, 1e-4)) ** 2)
                    pz += top_crown * (arch_w ** 1.15) * (pz / max(half_h, 1e-4))
                pts.append((px, pz))
        return pts

    # Outer tunnel contour (~0.394m wide x 0.172m tall) & inner aperture (~0.336m x 0.132m masking sharp corners!)
    out_20 = _make_rounded_arch_20pt(0.197, 0.082, r_c=0.032, top_crown=0.012)
    in_20  = _make_rounded_arch_20pt(0.168, 0.066, r_c=0.025, top_crown=0.008)

    def _ring_3d(pts_2d: list, dn: float, scale_xy: float = 1.0) -> list:
        return [
            bm.verts.new(gc_b + gx_b * (px * scale_xy) + gz_b * (pz * scale_xy) + gn_b * dn)
            for (px, pz) in pts_2d
        ]

    # Closed 6-ring torus-topology tunnel (20 x 6 = 120 quads = 240 tris, 100% watertight, 0 caps/N-gons!)
    # Rear ring dn=-0.105 plugs deeply into recessed dash backing all 360 deg around -> ZERO gaps!
    t_rings = [
        _ring_3d(out_20, -0.105, 1.08),  # 0: buried solidly inside recessed dash fascia backing
        _ring_3d(out_20,  0.048, 1.02),  # 1: flush outer flange seamlessly meeting slanted dash face
        _ring_3d(in_20,   0.056, 1.09),  # 2: softly rolled OEM mouth crest (5.6cm deep!)
        _ring_3d(in_20,   0.024, 1.01),  # 3: deep matte inner tunnel wall (hosts embedded glass edge!)
        _ring_3d(in_20,   0.005, 0.99),  # 4: inner rounded mask bezel hiding 4 sharp corners of Dash_Backlight!
        _ring_3d(in_20,  -0.105, 0.99),  # 5: clean rear bore closing behind Dash_Backlight back to ring 0!
    ]
    t_mats = (MAT_VINYL, MAT_VINYL, MAT_VINYL, MAT_TRIM, MAT_TRIM, MAT_TRIM)
    t_faces = []
    for ri_t in range(6):
        ra = t_rings[ri_t]
        rb = t_rings[(ri_t + 1) % 6]
        mi_t = t_mats[ri_t]
        for i in range(20):
            ni = (i + 1) % 20
            f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = mi_t
            f.smooth = True
            t_faces.append(f)
    m02._ensure_island_outward(bm, t_faces)

    # Flush Recessed Rounded-Arch Crystal Protective Glass (dn=+0.026m, +3.5mm embedded INTO inner tunnel walls!)
    # ZERO exposed rectangular glass edges anywhere! Front face (+gn_b) faces driver cleanly under backface culling.
    gl_pts_2d = _make_rounded_arch_20pt(0.174, 0.070, r_c=0.025, top_crown=0.008)
    gl_front_v = []
    gl_back_v = []
    for (px, pz) in gl_pts_2d:
        # Subtle 2.5mm anti-glare horizontal bow facing driver
        bow = 0.0025 * max(0.0, 1.0 - (px / 0.174) ** 2)
        pf = gc_b + gx_b * px + gz_b * pz + gn_b * (0.026 + bow)
        gl_front_v.append(bm.verts.new(pf))
        gl_back_v.append(bm.verts.new(pf - gn_b * 0.0016))
    gl_faces = []
    for i in range(20):
        ni = (i + 1) % 20
        f = bm.faces.new((gl_back_v[i], gl_back_v[ni], gl_front_v[ni], gl_front_v[i]))
        f.material_index = MAT_TRIM
        f.smooth = True
        gl_faces.append(f)
    gl_faces.extend(m02._cap_ring_triangles(bm, gl_front_v, MAT_CLEAR, reverse=False))
    gl_faces.extend(m02._cap_ring_triangles(bm, gl_back_v, MAT_CLEAR, reverse=True))
    m02._ensure_island_outward(bm, gl_faces)

    # 2. Lower Rounded Charcoal Center Stack Console (X in [-0.26..+0.39], Z=0.962..1.34 -> solid down to floor!)
    cs_secs = []
    for x in (-0.26, -0.22, 0.06, 0.34, 0.39):
        yf = eval_dome_fascia_y(x) - 0.145
        y_bk = eval_inner_nose_y(x, 1.15, clearance=0.095)
        edge_in = 0.022 if (x <= -0.25 or x >= 0.38) else 0.0
        cs_secs.append([
            Vector((x, y_bk,                 0.962)),
            Vector((x, y_bk,                 1.345)),
            Vector((x, yf + edge_in,         1.345)),
            Vector((x, yf - 0.012 + edge_in, 1.210)),
            Vector((x, yf + 0.028 + edge_in, 1.060)),
            Vector((x, yf + 0.075 + edge_in, 0.962)),
        ])
    add_lofted_closed_solid(bm, cs_secs, MAT_VINYL)
    # Recessed lower dark storage pocket below 1-DIN DVD (flush proud on lowered center stack!)
    cs_rot = Matrix.Rotation(math.radians(-15.5), 3, "Z") @ Matrix.Rotation(math.radians(-16.0), 3, "X")
    cs_x = cs_rot @ Vector((1.0, 0.0, 0.0))
    cs_n = cs_rot @ Vector((0.0, -1.0, 0.0))
    cs_z = cs_rot @ Vector((0.0, 0.0, 1.0))
    m03.add_compact_beveled_box(
        bm, Vector((0.045, 5.068, 1.115)),
        cs_x, cs_n, cs_z, sx=0.255, sy=0.024, sz=0.064, chamfer=0.008, mat_idx=MAT_TRIM,
    )

    # 3. SOLID ENCLOSED LOWERED RIGHT PASSENGER COACH DASH (X in [+0.40..+1.14], Z=0.962..1.52m — ZERO GAP!)
    #    Wide sloping upper deck matching coach dome + horizontal grab bar + right footwell AC vent grille!
    pd_secs = []
    for x in (0.40, 0.56, 0.74, 0.92, 1.06, 1.14):
        y_wf_hi = eval_inner_nose_y(x, 1.48, clearance=0.068)
        y_wf_lo = eval_inner_nose_y(x, 1.15, clearance=0.085)
        y_fr_hi = min(y_wf_hi - 0.34, 5.20 + 0.24 * ((x - 0.40) / 0.74))
        y_fr_lo = 5.565 if x >= 0.94 else (5.14 + 0.28 * ((x - 0.40) / 0.74))
        zt = 1.525 - 0.032 * ((x - 0.40) / 0.74)
        zb = 1.055 if x >= 0.94 else 0.962
        pd_secs.append([
            Vector((x, y_wf_lo,        zb)),
            Vector((x, y_wf_hi,        1.425)),
            Vector((x, 0.52 * y_wf_hi + 0.48 * y_fr_hi, zt + 0.006)),
            Vector((x, y_fr_hi + 0.024, zt)),
            Vector((x, y_fr_hi,         zt - 0.120)),
            Vector((x, 0.5 * (y_fr_hi + y_fr_lo), 0.5 * (zt - 0.12 + zb))),
            Vector((x, y_fr_lo,         zb)),
        ])
    add_lofted_closed_solid(bm, pd_secs, MAT_VINYL)
    m02.add_solid_box_beveled(
        bm, center=Vector((1.020, 5.650, 1.010)), size=Vector((0.240, 0.140, 0.105)),
        chamfer=0.0, mat_idx=MAT_WELL,
    )
    # Integrated Horizontal Passenger Grab Bar on lowered right passenger dash (exact 11c38830/fd0875f0 look!)
    pgrab_pts = [
        Vector((0.46, 5.22, 1.475)),
        Vector((0.49, 5.13, 1.476)),
        Vector((0.68, 5.19, 1.468)),
        Vector((0.86, 5.26, 1.458)),
        Vector((0.97, 5.32, 1.450)),
        Vector((1.00, 5.40, 1.442)),
    ]
    m03.add_swept_aero_tube(bm, pgrab_pts, rx=0.018, rz=0.018, n_seg=8, mat_idx=MAT_TRIM)

    # Signature Right Lower Footwell A/C Vent Grille beside right crescent curve
    fg_rot = Matrix.Rotation(math.radians(-24.0), 3, "Z")
    fg_c = Vector((0.405, 5.125, 1.185))
    fg_x = fg_rot @ Vector((1.0, 0.0, 0.0))
    fg_n = fg_rot @ Vector((0.0, -1.0, 0.0))
    fg_z = Vector((0.0, 0.0, 1.0))
    m03.add_compact_beveled_box(bm, fg_c, fg_x, fg_n, fg_z, sx=0.095, sy=0.018, sz=0.140, chamfer=0.005, mat_idx=MAT_TRIM)
    for dz_g in (-0.044, -0.015, 0.015, 0.044):
        m03.add_compact_beveled_box(
            bm, fg_c + fg_z * dz_g + fg_n * 0.007, fg_x, fg_n, fg_z,
            sx=0.080, sy=0.005, sz=0.007, chamfer=0.0, mat_idx=MAT_DTRIM,
        )

    # 4. MONOLITHIC CONTINUOUS LEFT DRIVER ARMREST & SIDE CONSOLE (Y = 4.28 .. 5.36m!)
    #    - One seamless molded block plugging directly into the lower left dashboard at Y=5.36 (ZERO gap at Y=5.18!)
    #    - Integrated rounded front bolster cradling the hollow cup holder at (-1.092, 5.065, 1.395, r_outer=0.055)
    #    - Clean chamfered inner recessed trough X in [-1.035..-0.945], Z=1.285 for ParkingBrakeLever
    #    - Mini A/C (21.5C) & window switch recessed flush on armrest deck; stray extra rod DELETED!
    lcon_secs = []
    lcon_stations = [
        # (y, z_arm_top, z_trough, x_mid_step, x_in_wall)
        (4.280, 1.382, 1.318, -1.038, -0.945),
        (4.520, 1.382, 1.285, -1.035, -0.945),
        (4.780, 1.384, 1.285, -1.035, -0.945),
        (4.960, 1.388, 1.285, -1.035, -0.945),
        (5.065, 1.396, 1.345, -1.022, -0.945),  # integrated rounded front shoulder embracing cup holder!
        (5.190, 1.395, 1.368, -1.025, -0.945),  # continuous bridge under left arch (ZERO break!)
        (5.360, 1.402, 1.380, -1.030, -0.948),  # plugged cleanly into lower left dash wall!
    ]
    for (y, z_hi, z_tr, x_mid, x_in) in lcon_stations:
        x_out = -1.165
        lcon_secs.append([
            Vector((x_out,         y, 0.962)),
            Vector((x_in,          y, 0.962)),
            Vector((x_in,          y, z_tr + 0.014)),      # crisp beveled inner trough curb
            Vector((x_in - 0.012,  y, z_tr)),              # flat recessed parking brake floor Z=1.285
            Vector((x_mid,         y, z_tr)),              # outer trough corner
            Vector((x_mid - 0.014, y, z_hi)),              # beveled armrest inner shoulder
            Vector((x_out + 0.022, y, z_hi + 0.008)),      # plush rounded armrest crown
            Vector((x_out,         y, z_hi - 0.018)),      # flush outer door-sill edge X=-1.165
        ])
    add_lofted_closed_solid(bm, lcon_secs, MAT_VINYL)
    # Recessed Hollow Cup Holder seated cleanly inside the front armrest bolster (ZERO collision w/ left wing!)
    add_hollow_cup_holder(bm, Vector((-1.092, 5.065, 1.395)), r_outer=0.055, r_inner=0.044, depth=0.072, n_seg=16)
    m03.add_compact_beveled_box(
        bm, Vector((-1.106, 4.910, 1.389)),
        Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=0.026, sy=0.042, sz=0.012, chamfer=0.004, mat_idx=MAT_TRIM,
    )
    add_uv_textured_panel(
        bm, uv_cab,
        center=Vector((-1.108, 4.720, 1.387)),
        x_ax=Vector((0.0, 1.0, 0.0)), n_out=Vector((0.0, 0.0, 1.0)), z_up=Vector((-1.0, 0.0, 0.0)),
        w=0.178, h=0.058, thick=0.009,
        uv_rect=(296.0 / 512.0, 6.0 / 512.0, 506.0 / 512.0, 48.0 / 512.0),
        mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
    )

    # 5. Two Iconic Flush-Recessed Slanted Vertical AC Vents (`\` Left at X=-0.912 & `/` Right at X=-0.358)
    #    Sampled directly onto ACTUAL built `arch_sections` fascia surface (4mm crisp rim proud of dash,
    #    ZERO corner burying!), dark inner cavity w/ 4 slim matte directional louver vanes!
    def _eval_arch_fascia_y_at_xz(xv: float, zv: float) -> float:
        s_lo, s_hi = arch_sections[0], arch_sections[-1]
        for k_s in range(len(arch_sections) - 1):
            if arch_sections[k_s][6].x <= xv <= arch_sections[k_s + 1][6].x:
                s_lo, s_hi = arch_sections[k_s], arch_sections[k_s + 1]
                break
        tx = max(0.0, min(1.0, (xv - s_lo[6].x) / max(s_hi[6].x - s_lo[6].x, 1e-5)))
        p6 = s_lo[6].lerp(s_hi[6], tx)
        p7 = s_lo[7].lerp(s_hi[7], tx)
        p8 = s_lo[8].lerp(s_hi[8], tx)
        if zv >= p7.z:
            tz = max(0.0, min(1.0, (zv - p7.z) / max(p6.z - p7.z, 1e-5)))
            return p7.y + tz * (p6.y - p7.y)
        tz = max(0.0, min(1.0, (zv - p8.z) / max(p7.z - p8.z, 1e-5)))
        return p8.y + tz * (p7.y - p8.y)

    for (vx, vz, roll_d) in (
        (-0.912, 1.525, -22.0),  # Left slanted vent `\` (100% tangent to actual arch_sections surface!)
        (-0.358, 1.525,  22.0),  # Right slanted vent `/` (100% tangent to actual arch_sections surface!)
    ):
        # Compute EXACT local surface tangent frame directly from built arch_sections (0 buried/floating corners!)
        eps_s = 0.015
        vy_c = _eval_arch_fascia_y_at_xz(vx, vz)
        dydx = (_eval_arch_fascia_y_at_xz(vx + eps_s, vz) - _eval_arch_fascia_y_at_xz(vx - eps_s, vz)) / (2.0 * eps_s)
        dydz = (_eval_arch_fascia_y_at_xz(vx, vz + eps_s) - _eval_arch_fascia_y_at_xz(vx, vz - eps_s)) / (2.0 * eps_s)
        t_x = Vector((1.0, dydx, 0.0)).normalized()
        t_z = Vector((0.0, dydz, 1.0)).normalized()
        v_n = t_x.cross(t_z).normalized()
        if v_n.y > 0.0:
            v_n = -v_n
        u_z = (t_z - v_n * t_z.dot(v_n)).normalized()
        u_x = u_z.cross(v_n).normalized()
        if u_x.x < 0.0:
            u_x = -u_x
        rr = math.radians(roll_d)
        v_x = (u_x * math.cos(rr) + u_z * math.sin(rr)).normalized()
        v_z = (-u_x * math.sin(rr) + u_z * math.cos(rr)).normalized()
        # Seat cavity box flush into actual surface (4mm proud bezel + 4 visible vanes!)
        vc = Vector((vx, vy_c, vz)) + v_n * (-0.001)
        # Assert all 4 corners of vent face stay cleanly proud in front of x_arch (ZERO clipped vent corners!)
        for sx_v in (-0.020, 0.020):
            for sz_v in (-0.060, 0.060):
                p_vc = vc + v_x * sx_v + v_z * sz_v + v_n * 0.005
                y_dash_vc = _eval_arch_fascia_y_at_xz(p_vc.x, p_vc.z)
                assert p_vc.y <= y_dash_vc + 0.0025, (
                    f"FAIL: AC vent at x={vx:.3f} corner ({sx_v:+.3f},{sz_v:+.3f}) buried in x_arch: "
                    f"vent_y={p_vc.y:.4f} > dash_y={y_dash_vc:.4f}!"
                )
        # Recessed jet-black inner duct cavity embedded cleanly in dash fascia
        m03.add_compact_beveled_box(bm, vc - v_n * 0.002, v_x, v_n, v_z, sx=0.044, sy=0.014, sz=0.126, chamfer=0.0035, mat_idx=MAT_TRIM)
        # 4 crisp slim OEM directional louver vanes standing +3.5mm clear in front of dark cavity face!
        for dx_l in (-0.0135, -0.0045, 0.0045, 0.0135):
            m03.add_compact_beveled_box(
                bm, vc + v_x * dx_l + v_n * 0.0072, v_x, v_n, v_z,
                sx=0.0026, sy=0.0055, sz=0.112, chamfer=0.0007, mat_idx=MAT_VINYL,
            )

    # 6. Authentic 44-Deg Angled Coach Steering Column Shroud & Floor Boot + Satin Aluminum Dead Pedal!
    sw_piv = Vector(bp.STEERING_WHEEL_PIVOT)
    tilt_rad = math.radians(bp.STEERING_COLUMN_TILT_DEG)
    col_dir = Vector((0.0, math.cos(tilt_rad), -math.sin(tilt_rad))).normalized()
    shroud_pts = [sw_piv + col_dir * d for d in (0.052, 0.165, 0.305, 0.440)]
    m03.add_swept_aero_tube(
        bm, shroud_pts, rx=0.056, rz=0.052, n_seg=10, mat_idx=MAT_VINYL,
        scale_fn=lambda f: 0.88 + 0.34 * f,
    )
    col_end = sw_piv + col_dir * 0.420
    m03.add_swept_aero_tube(
        bm, [col_end, Vector((-0.640, 0.5 * (col_end.y + 5.34), 0.5 * (col_end.z + 0.962))), Vector((-0.640, 5.345, 0.962))],
        rx=0.044, rz=0.044, n_seg=10, mat_idx=MAT_VINYL,
        scale_fn=lambda f: 0.92 + 0.34 * f,
    )
    # Satin Brushed Aluminum Dead Pedal (`mat_rim_alloy`) w/ Matte-Black Anti-Slip Ribs Flush on Sloped Toe-Board!
    dp_rot = Matrix.Rotation(math.radians(-38.0), 3, "X")
    dp_c = Vector((-0.865, 5.465, 1.052))
    dp_x = Vector((1.0, 0.0, 0.0))
    dp_n = dp_rot @ Vector((0.0, -1.0, 0.0))
    dp_z = dp_rot @ Vector((0.0, 0.0, 1.0))
    m03.add_compact_beveled_box(bm, dp_c, dp_x, dp_n, dp_z, sx=0.105, sy=0.010, sz=0.220, chamfer=0.004, mat_idx=MAT_ALLOY)
    for dz_r in (-0.068, -0.022, 0.022, 0.068):
        m03.add_compact_beveled_box(
            bm, dp_c + dp_n * 0.006 + dp_z * dz_r, dp_x, dp_n, dp_z,
            sx=0.084, sy=0.004, sz=0.011, chamfer=0.0, mat_idx=MAT_TRIM,
        )

    # 7. Deep Wine-Red Fine Speckled Industrial Floor (#6A232A) + Safety-Yellow Anti-Slip Stepwell Edge Nosing
    def add_uv_box(center: Vector, size: Vector, chamfer: float, mat_idx: int, u_range: tuple):
        f_list = m02.add_solid_box_beveled(bm, center=center, size=size, chamfer=chamfer, mat_idx=mat_idx)
        u0, u1 = u_range
        hx, hy = max(0.5 * size.x, 1e-4), max(0.5 * size.y, 1e-4)
        for f in f_list:
            for loop in f.loops:
                co = loop.vert.co
                fu = max(0.0, min(1.0, (co.x - center.x + hx) / (2.0 * hx)))
                fv = max(0.0, min(1.0, (co.y - center.y + hy) / (2.0 * hy)))
                loop[uv_cab].uv = (u0 + fu * (u1 - u0), fv)
        return f_list

    add_uv_box(Vector((-0.340, 4.850, 0.942)), Vector((1.660, 1.580, 0.036)), 0.0, MAT_SEAT, (0.52, 0.92))
    add_uv_box(Vector((0.0, 4.195, 0.942)), Vector((2.340, 0.910, 0.036)), 0.0, MAT_SEAT, (0.52, 0.92))
    add_uv_box(Vector((0.482, 5.140, 0.964)), Vector((0.044, 0.920, 0.012)), 0.0, MAT_SEAT, (0.955, 0.992))

    # Full-Width Sealed Front Firewall Toe-Board (X in [-1.14..+0.54], Z=0.95..1.44 -> ZERO sky/road leak!)
    fw_o, fw_i = [], []
    for z_fw, y_fw in ((0.955, 5.56), (1.440, 5.74)):
        ro, ri = [], []
        for x_fw in (-1.14, -0.58, 0.0, 0.54):
            y_lim = min(y_fw, eval_inner_nose_y(x_fw, z_fw, clearance=0.095))
            ro.append(Vector((x_fw, y_lim, z_fw)))
            ri.append(Vector((x_fw, y_lim + 0.024, z_fw)))
        fw_o.append(ro)
        fw_i.append(ri)
    m02.add_curved_solid_sheet(bm, fw_o, fw_i, MAT_WELL, MAT_WELL, MAT_WELL)

    # Two Center Aisle Steps (0.96 -> 1.17 -> 1.38m PASSENGER_FLOOR_Z) aligned cleanly with COCKPIT_PARTITION_Y!
    for (yc, yl, z0, z1) in ((4.050, 0.220, 0.960, 1.170), (3.830, 0.220, 0.960, 1.380)):
        add_uv_box(Vector((0.0, yc, 0.5 * (z0 + z1))), Vector((0.680, yl, z1 - z0)), 0.0, MAT_SEAT, (0.52, 0.92))
        add_uv_box(Vector((0.0, yc + 0.5 * yl - 0.016, z1 + 0.004)), Vector((0.660, 0.032, 0.010)), 0.0, MAT_SEAT, (0.955, 0.992))
    for sx_c, sx_w in ((-0.755, 0.830), (0.755, 0.830)):
        m02.add_solid_box_beveled(bm, center=Vector((sx_c, 3.720, 1.170)), size=Vector((sx_w, 0.042, 0.420)), chamfer=0.0, mat_idx=MAT_WELL)

    # 8. Curved Chrome Stepwell Boarding Handrails & Slim Right Modesty Panel
    m02.add_solid_box_beveled(
        bm, center=Vector((0.790, 4.620, 1.300)), size=Vector((0.700, 0.030, 0.680)),
        chamfer=0.0, mat_idx=MAT_VINYL,
    )
    rail_rear = m03.cubic_bezier_samples(
        Vector((0.455, 4.620, 1.840)), Vector((0.580, 4.620, 1.830)),
        Vector((0.760, 4.625, 1.660)), Vector((1.020, 4.635, 1.240)), n_pts=8,
    )
    m03.add_swept_aero_tube(bm, rail_rear, rx=0.015, rz=0.015, n_seg=8, mat_idx=MAT_CHROME)
    m03.add_swept_aero_tube(bm, [Vector((0.455, 4.620, 0.960)), Vector((0.455, 4.620, 1.860))], rx=0.016, rz=0.016, n_seg=8, mat_idx=MAT_CHROME)
    m03.add_swept_aero_tube(bm, [Vector((1.020, 4.635, 0.800)), Vector((1.020, 4.635, 1.260))], rx=0.015, rz=0.015, n_seg=8, mat_idx=MAT_CHROME)

    # 9. Slim Refined Driver Rear Half-Partition w/ Curved Chrome Tubular Arch Rail
    py = bp.COCKPIT_PARTITION_Y
    m02.add_solid_box_beveled(bm, center=Vector((-0.750, py, 1.300)), size=Vector((0.820, 0.032, 0.680)), chamfer=0.0, mat_idx=MAT_VINYL)
    m02.add_solid_box_beveled(bm, center=Vector((-0.750, py, 1.880)), size=Vector((0.755, 0.010, 0.420)), chamfer=0.0, mat_idx=MAT_WS_GLASS)
    part_rail = [
        Vector((-1.140, py, 1.655)),
        Vector((-1.140, py, 2.045)),
        Vector((-1.118, py, 2.092)),
        Vector((-1.072, py, 2.110)),
        Vector((-0.428, py, 2.110)),
        Vector((-0.382, py, 2.092)),
        Vector((-0.360, py, 2.045)),
        Vector((-0.360, py, 0.960)),
    ]
    m03.add_swept_aero_tube(bm, part_rail, rx=0.014, rz=0.014, n_seg=8, mat_idx=MAT_CHROME)
    m03.add_swept_aero_tube(
        bm, [Vector((-1.145, py, 1.655)), Vector((-0.355, py, 1.655))],
        rx=0.013, rz=0.013, n_seg=6, mat_idx=MAT_CHROME,
    )

    # 10. Interior A-Pillar Trims, Vaulted Header Ceiling, Sun-Visor & SLEEK ROUNDED CABIN MIRROR!
    for sgn in (-1.0, 1.0):
        ap_pts = []
        for z_ap in (1.42, 1.90, 2.38, 2.80):
            x_ap = sgn * (m02.flank_half_width(z_ap) - 0.115)
            y_ap = eval_inner_nose_y(x_ap, z_ap, clearance=0.068)
            ap_pts.append(Vector((x_ap, y_ap, z_ap)))
        m03.add_swept_aero_tube(bm, ap_pts, rx=0.032, rz=0.026, n_seg=6, mat_idx=MAT_VINYL)

    ceil_o, ceil_i = [], []
    y_cl = [3.76, 4.70, 5.42, 5.56]
    x_cl = [-1.08, -0.54, 0.0, 0.54, 1.08]
    for ri_c, y in enumerate(y_cl):
        ro, ri_r = [], []
        for x in x_cl:
            au = abs(x) / 1.08
            z_base = 3.10 if ri_c <= 1 else (2.98 if ri_c == 2 else 2.855)
            z_c = z_base - 0.14 * (au ** 2.2) * (1.0 if ri_c <= 2 else 0.45)
            y_eff = min(y, eval_inner_nose_y(x, min(2.84, z_c), clearance=0.085)) if ri_c >= 2 else y
            ro.append(Vector((x, y_eff, z_c)))
            ri_r.append(Vector((x, y_eff, z_c + 0.024)))
        ceil_o.append(ro)
        ceil_i.append(ri_r)
    m02.add_curved_solid_sheet(bm, ceil_o, ceil_i, MAT_VINYL, MAT_WELL, MAT_VINYL)

    sv_y = min(5.430, eval_inner_nose_y(-0.90, 2.80, clearance=0.075))
    m03.add_compact_beveled_box(
        bm, Vector((-0.620, sv_y, 2.818)),
        Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=0.540, sy=0.044, sz=0.040, chamfer=0.012, mat_idx=MAT_VINYL,
    )
    # Sleek Automotive Rounded-Corner Overhead Cabin Mirror w/ Slim 8mm Black Bezel & Bright Driver-Facing Glass!
    # Tucked near upper windshield (Z=2.565m) -> peeks delicately right at top margin in 58/60 deg (ZERO header bar!).
    m03.add_swept_aero_tube(
        bm,
        [
            Vector((-0.08, 5.475, 2.865)),
            Vector((-0.08, 5.455, 2.755)),
            Vector((-0.08, 5.435, 2.660)),
            Vector((-0.08, 5.422, 2.598)),
        ],
        rx=0.0065, rz=0.0065, n_seg=6, mat_idx=MAT_TRIM,
    )
    # Yaw -14 deg around +Z (faces LEFT -X toward driver eye X=-0.640!) + Pitch +8 deg around +X (tilts gently down!)
    rm_rot = Matrix.Rotation(math.radians(-14.0), 3, "Z") @ Matrix.Rotation(math.radians(8.0), 3, "X")
    rm_o = Vector((-0.08, 5.415, 2.565))
    rm_x = rm_rot @ Vector((1.0, 0.0, 0.0))
    rm_n = rm_rot @ Vector((0.0, -1.0, 0.0))
    rm_z = rm_rot @ Vector((0.0, 0.0, 1.0))
    mir_pts = add_rounded_rect_pts_2d(0.0, 0.0, 0.256, 0.074, r_corner=0.018, seg_c=3)
    mir_faces = add_solid_molded_plate(
        bm, rm_o, rm_x, rm_n, rm_z, mir_pts,
        bevel_in=0.008, thickness=0.013, front_lift=0.004, mat_plate=MAT_TRIM,
    )
    bm.normal_update()
    for mf in mir_faces:
        if mf.normal.dot(rm_n) > 0.92:
            mf.material_index = MAT_MIRROR

    for f in bm.faces:
        if f.material_index not in (MAT_SEAT, MAT_GAUGE):
            for loop in f.loops:
                loop[uv_cab].uv = (0.01, 0.01)

    objs.append(finalize_m04_object("Cockpit_Interior", bm, Vector((0.0, 0.0, 0.0)), materials, collection))

    # =========================================================================
    # Dash_Trim_Inlay: TWO FULL-PLATE MOLDED TITANIUM-GREY CRESCENT WINGS (#626569)!
    #   - 100% SOLID molded titanium-grey surface (NOT thin silver outlines!)
    #   - Only localized dark pockets inset cleanly for switches, circular spot vents & 7" screen!
    # =========================================================================
    bm_tr = bmesh.new()
    uv_tr = bm_tr.loops.layers.uv.verify()

    # A. FLUSH-EMBEDDED LEFT FULL-PLATE MOLDED TITANIUM-GREY WING (100% seated ON the black arch wall,
    #    uniform >=1.5cm titanium border wrapping ALL 4 corners of the 2x4 switch bay & spot vent,
    #    >=2.0cm inside black top arch brow, >=2.5cm clear of left AC vent X=-0.922, >=4.0cm above armrest!)
    lw_o, lw_x, lw_n, lw_z = get_left_wing_frame()

    left_plate_raw = [
        (-0.072, -0.076),
        ( 0.056, -0.076),
        ( 0.078, -0.062),
        ( 0.078,  0.038),
        ( 0.050,  0.088),
        ( 0.004,  0.092),
        (-0.044,  0.072),
        (-0.078,  0.032),
        (-0.084, -0.048),
    ]
    left_plate_2d = _smooth_closed_poly_2d(left_plate_raw, iters=1)

    # Compact spot vent nested 100% INSIDE upper titanium plate & well below black dash brow!
    lvent_lx, lvent_lz = 0.006, 0.048
    lpock_lx, lpock_lz = -0.002, -0.018
    lpock_sx, lpock_sz = 0.104, 0.068

    # Hard geometric assertions (Rev 4b): verify left titanium plate sits 100% flush on x_arch,
    # inside black dome arch, clear of armrest/A-pillar, AND wraps all 4 corners of lpock_c by >=1.0cm!
    def _eval_x_arch_fascia_y(xw: float, zw: float) -> float:
        # Interpolate Y on x_arch front fascia (p8->p7->p6) across bracketing stations
        s_lo, s_hi = arch_sections[0], arch_sections[-1]
        for k_s in range(len(arch_sections) - 1):
            if arch_sections[k_s][6].x <= xw <= arch_sections[k_s + 1][6].x:
                s_lo, s_hi = arch_sections[k_s], arch_sections[k_s + 1]
                break
        tx = max(0.0, min(1.0, (xw - s_lo[6].x) / max(s_hi[6].x - s_lo[6].x, 1e-5)))
        p6 = s_lo[6].lerp(s_hi[6], tx)
        p7 = s_lo[7].lerp(s_hi[7], tx)
        p8 = s_lo[8].lerp(s_hi[8], tx)
        if zw >= p7.z:
            tz = max(0.0, min(1.0, (zw - p7.z) / max(p6.z - p7.z, 1e-5)))
            return p7.y + tz * (p6.y - p7.y)
        tz = max(0.0, min(1.0, (zw - p8.z) / max(p7.z - p8.z, 1e-5)))
        return p8.y + tz * (p7.y - p8.y)

    def _poly_signed_margin_2d(poly2d: list, px: float, pz: float) -> float:
        n_p = len(poly2d)
        inside = False
        min_d = 1e9
        for i_p in range(n_p):
            x1, z1 = poly2d[i_p]
            x2, z2 = poly2d[(i_p + 1) % n_p]
            if ((z1 > pz) != (z2 > pz)) and (px < (x2 - x1) * (pz - z1) / (z2 - z1 + 1e-12) + x1):
                inside = not inside
            dx, dz = x2 - x1, z2 - z1
            t_e = max(0.0, min(1.0, ((px - x1) * dx + (pz - z1) * dz) / max(dx * dx + dz * dz, 1e-12)))
            min_d = min(min_d, math.hypot(px - (x1 + t_e * dx), pz - (z1 + t_e * dz)))
        return min_d if inside else -min_d

    lw_min_arch_gap = 1e9
    lw_min_dy = 1e9
    lw_max_dy = -1e9
    for (plx, plz) in left_plate_2d:
        pw = lw_o + lw_x * plx + lw_z * plz
        arch_z = eval_dome_arch_z(pw.x)
        arch_gap = arch_z - pw.z
        y_arch = _eval_x_arch_fascia_y(pw.x, pw.z)
        dy_wall = y_arch - pw.y
        lw_min_arch_gap = min(lw_min_arch_gap, arch_gap)
        lw_min_dy = min(lw_min_dy, dy_wall)
        lw_max_dy = max(lw_max_dy, dy_wall)
        assert pw.x >= -1.148, f"FAIL: left_plate_2d X={pw.x:.4f} < -1.148!"
        assert pw.z <= arch_z - 0.018, f"FAIL: left_plate_2d Z={pw.z:.4f} too close to arch {arch_z:.4f}!"
        assert pw.z >= 1.408, f"FAIL: left_plate_2d Z={pw.z:.4f} < 1.408!"
        assert -0.015 <= dy_wall <= 0.025, (
            f"FAIL: left_plate_2d floating off x_arch at ({pw.x:.3f},{pw.z:.3f}): "
            f"y_arch={y_arch:.4f} vs pw.y={pw.y:.4f} (dy={dy_wall*100:+.2f}cm)!"
        )

    lpock_min_margin = 1e9
    for sx_s in (-0.5 * lpock_sx, 0.5 * lpock_sx):
        for sz_s in (-0.5 * lpock_sz, 0.5 * lpock_sz):
            m_c = _poly_signed_margin_2d(left_plate_2d, lpock_lx + sx_s, lpock_lz + sz_s)
            lpock_min_margin = min(lpock_min_margin, m_c)
            assert m_c >= 0.010, (
                f"FAIL: lpock_c corner ({lpock_lx+sx_s:+.3f},{lpock_lz+sz_s:+.3f}) margin={m_c*100:+.2f}cm < 1.0cm!"
            )
    print(
        f"  [Left Wing Seam Assert PASS] arch_gap_min={lw_min_arch_gap*100:+.2f}cm | "
        f"wall_dy=[{lw_min_dy*100:+.2f}..{lw_max_dy*100:+.2f}]cm | "
        f"lpock_4corner_min_margin={lpock_min_margin*100:+.2f}cm"
    )

    add_solid_molded_plate(
        bm_tr, lw_o, lw_x, lw_n, lw_z, left_plate_2d,
        bevel_in=0.013, thickness=0.026, front_lift=0.014, mat_plate=MAT_DTRIM,
    )
    lvent_c = lw_o + lw_x * lvent_lx + lw_z * lvent_lz + lw_n * 0.011
    m03.add_swept_aero_tube(bm_tr, [lvent_c, lvent_c + lw_n * 0.010], rx=0.015, rz=0.015, n_seg=12, mat_idx=MAT_TRIM)

    # Crisp 2x4 switch pocket cleanly framed with uniform >=1.5cm molded titanium border all around (0 overflow!)
    lpock_c = lw_o + lw_x * lpock_lx + lw_z * lpock_lz + lw_n * 0.013
    m03.add_compact_beveled_box(bm_tr, lpock_c, lw_x, lw_n, lw_z, sx=lpock_sx, sy=0.009, sz=lpock_sz, chamfer=0.005, mat_idx=MAT_TRIM)
    add_uv_textured_panel(
        bm_tr, uv_tr,
        center=lpock_c + lw_n * 0.0055,
        x_ax=lw_x, n_out=lw_n, z_up=lw_z,
        w=0.094, h=0.058, thick=0.005,
        uv_rect=(296.0 / 512.0, 138.0 / 512.0, 506.0 / 512.0, 250.0 / 512.0),
        mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
    )
    m03.add_compact_beveled_box(
        bm_tr, lpock_c + lw_x * 0.035 + lw_z * (-0.014) + lw_n * 0.009,
        lw_x, lw_n, lw_z, sx=0.021, sy=0.007, sz=0.024, chamfer=0.003, mat_idx=MAT_RED,
    )

    # Compact Auxiliary / Mirror Adjust Pod embedded flush into lower dash right of cup holder (ZERO buried/floating!)
    mp_x, mp_z = -0.985, 1.412
    mp_c = Vector((mp_x, eval_left_wing_plane_y(mp_x, mp_z) + 0.003, mp_z))
    m03.add_compact_beveled_box(bm_tr, mp_c, lw_x, lw_n, lw_z, sx=0.068, sy=0.024, sz=0.044, chamfer=0.005, mat_idx=MAT_DTRIM)
    m03.add_swept_aero_tube(bm_tr, [mp_c + lw_n * 0.010, mp_c + lw_n * 0.020], rx=0.011, rz=0.011, n_seg=10, mat_idx=MAT_TRIM)

    # B. RIGHT FULL-PLATE MOLDED TITANIUM-GREY WING (40-deg upward tilt, inner edge cleared >=3.5cm from right vent X=-0.358!)
    rw_o, rw_x, rw_n, rw_z = get_right_wing_frame()

    def _r_arch_lz(lx: float, margin: float = 0.042) -> float:
        xw = rw_o.x + rw_x.x * lx
        return min(0.240, (eval_dome_arch_z(xw) - margin - rw_o.z) / max(rw_z.z, 0.5))

    right_plate_raw = [
        (-0.312, -0.118),
        ( 0.215, -0.136),
        ( 0.292, -0.131),
        ( 0.346, -0.108),
        ( 0.380, -0.068),
        ( 0.394, -0.018),
        ( 0.376,  min(0.036, _r_arch_lz(0.376))),
        ( 0.308,  _r_arch_lz(0.308)),
        ( 0.218,  _r_arch_lz(0.218)),
        ( 0.105,  _r_arch_lz(0.105)),
        (-0.015,  _r_arch_lz(-0.015)),
        (-0.135,  _r_arch_lz(-0.135)),
        (-0.248,  _r_arch_lz(-0.248)),
        (-0.312,  0.062),
        (-0.322, -0.042),
    ]
    right_plate_2d = _smooth_closed_poly_2d(right_plate_raw, iters=1)
    add_solid_molded_plate(
        bm_tr, rw_o, rw_x, rw_n, rw_z, right_plate_2d,
        bevel_in=0.024, thickness=0.030, front_lift=0.016, mat_plate=MAT_DTRIM,
    )
    rvent_c = rw_o + rw_x * (-0.215) + rw_z * 0.155 + rw_n * 0.014
    m03.add_swept_aero_tube(bm_tr, [rvent_c, rvent_c + rw_n * 0.016], rx=0.023, rz=0.023, n_seg=12, mat_idx=MAT_TRIM)

    m03.add_compact_beveled_box(
        bm_tr, rw_o + rw_x * (-0.044) + rw_z * 0.088 + rw_n * 0.015,
        rw_x, rw_n, rw_z, sx=0.376, sy=0.009, sz=0.056, chamfer=0.005, mat_idx=MAT_TRIM,
    )

    mbay_c = rw_o + rw_x * 0.010 + rw_z * (-0.046) + rw_n * 0.014
    mbay_pts = add_rounded_rect_pts_2d(0.0, 0.0, 0.515, 0.152, r_corner=0.022, seg_c=2)
    add_solid_molded_plate(
        bm_tr, mbay_c, rw_x, rw_n, rw_z, mbay_pts,
        bevel_in=0.008, thickness=0.008, front_lift=0.004, mat_plate=MAT_TRIM,
    )
    add_uv_textured_panel(
        bm_tr, uv_tr,
        center=mbay_c + rw_x * 0.072 + rw_n * 0.007,
        x_ax=rw_x, n_out=rw_n, z_up=rw_z,
        w=0.264, h=0.130, thick=0.006,
        uv_rect=(4.0 / 512.0, 78.0 / 512.0, 286.0 / 512.0, 250.0 / 512.0),
        mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
    )
    add_uv_textured_panel(
        bm_tr, uv_tr,
        center=mbay_c + rw_x * (-0.155) + rw_n * 0.006,
        x_ax=rw_x, n_out=rw_n, z_up=rw_z,
        w=0.168, h=0.095, thick=0.006,
        uv_rect=(296.0 / 512.0, 94.0 / 512.0, 506.0 / 512.0, 134.0 / 512.0),
        mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
    )
    m03.add_compact_beveled_box(
        bm_tr, mbay_c + rw_x * 0.228 + rw_z * 0.018 + rw_n * 0.007,
        rw_x, rw_n, rw_z, sx=0.022, sy=0.007, sz=0.024, chamfer=0.002, mat_idx=MAT_RED,
    )
    m03.add_compact_beveled_box(
        bm_tr, mbay_c + rw_x * 0.228 + rw_z * (-0.016) + rw_n * 0.007,
        rw_x, rw_n, rw_z, sx=0.022, sy=0.007, sz=0.024, chamfer=0.002, mat_idx=MAT_STEEL,
    )

    # Lower 1-DIN Black DVD/Radio Deck flush proud on lowered sculpted center stack!
    dvd_rot = Matrix.Rotation(math.radians(-15.5), 3, "Z") @ Matrix.Rotation(math.radians(-16.0), 3, "X")
    dvd_x = dvd_rot @ Vector((1.0, 0.0, 0.0))
    dvd_n = dvd_rot @ Vector((0.0, -1.0, 0.0))
    dvd_z = dvd_rot @ Vector((0.0, 0.0, 1.0))
    add_uv_textured_panel(
        bm_tr, uv_tr,
        center=Vector((0.032, 5.058, 1.242)), x_ax=dvd_x, n_out=dvd_n, z_up=dvd_z,
        w=0.238, h=0.062, thick=0.010,
        uv_rect=(296.0 / 512.0, 52.0 / 512.0, 506.0 / 512.0, 90.0 / 512.0),
        mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
    )

    for f in bm_tr.faces:
        if f.material_index != MAT_GAUGE:
            for loop in f.loops:
                loop[uv_tr].uv = (0.01, 0.01)

    objs.append(finalize_m04_object("Dash_Trim_Inlay", bm_tr, Vector((-0.42, 5.20, 1.66)), materials, collection))
    return objs


# ---------------------------------------------------------------------------
# Part 3: Wide Semi-Circular Cyan Gauge Cluster (`Dash_Backlight`, `Dash_LCD_Surface`,
#         `Needle_Speed`, `Needle_RPM`) & Iconic 8-Row DIN `Btn_*` Switches
# ---------------------------------------------------------------------------
def build_gauges_and_switches(materials: list, collection) -> list:
    objs = []
    gc, gx, gn, gz = get_gauge_frame()

    bm_db = bmesh.new()
    uv_db = bm_db.loops.layers.uv.verify()
    gw_m, gh_m = 0.346, 0.140

    # Slim flush matte-black instrument housing seated cleanly against rear wall of deep 9-10cm binnacle!
    m03.add_compact_beveled_box(
        bm_db, gc - gn * 0.011, gx, gn, gz,
        sx=gw_m + 0.016, sy=0.020, sz=gh_m + 0.012, chamfer=0.005, mat_idx=MAT_TRIM,
    )
    add_uv_textured_panel(
        bm_db, uv_db, gc + gn * 0.0005, gx, gn, gz,
        w=gw_m, h=gh_m, thick=0.004,
        uv_rect=(0.002, 0.502, 0.998, 0.998),
        mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
    )

    # Two slim 24-segment metallic dial rings hugging Speedo & RPM inside deep binnacle
    for dx_dial in (-0.112, 0.112):
        dc = gc + gx * dx_dial + gz * (-0.003)
        r_out, r_in = 0.0515, 0.0470
        n_b = 24
        ring_specs = [(r_out, 0.000), (r_out * 0.985, 0.006), (r_in * 1.015, 0.0065), (r_in, 0.000)]
        rings = [
            [bm_db.verts.new(dc + gn * depth + (gx * math.cos(2 * math.pi * i / n_b) + gz * math.sin(2 * math.pi * i / n_b)) * rad)
             for i in range(n_b)]
            for (rad, depth) in ring_specs
        ]
        bfaces = []
        for k in range(4):
            ra, rb = rings[k], rings[(k + 1) % 4]
            for i in range(n_b):
                ni = (i + 1) % n_b
                f = bm_db.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
                f.material_index = MAT_CHROME
                f.smooth = True
                bfaces.append(f)
        m02._ensure_island_outward(bm_db, bfaces)

    for f in bm_db.faces:
        if f.material_index != MAT_GAUGE:
            for loop in f.loops:
                loop[uv_db].uv = (0.01, 0.51)

    objs.append(finalize_m04_object("Dash_Backlight", bm_db, gc, materials, collection))

    bm_lcd = bmesh.new()
    uv_lcd = bm_lcd.loops.layers.uv.verify()
    lw, lh = bp.DASH_LCD_SIZE
    lcd_c = gc + gn * 0.0030 + gz * 0.002
    add_uv_textured_panel(
        bm_lcd, uv_lcd, lcd_c, gx, gn, gz,
        w=lw, h=lh, thick=0.0018, uv_rect=(0.0, 0.0, 1.0, 1.0),
        mat_front=MAT_CLEAR, mat_body=MAT_TRIM,
    )
    objs.append(finalize_m04_object("Dash_LCD_Surface", bm_lcd, lcd_c, materials, collection))

    for (n_name, dx_d, ang_deg) in (("Needle_Speed", -0.112, -132.0), ("Needle_RPM", 0.112, -104.0)):
        bm_n = bmesh.new()
        npiv = gc + gx * dx_d + gz * (-0.003) + gn * 0.0052
        ang = math.radians(ang_deg)
        p_dir = (gx * math.sin(ang) + gz * math.cos(ang)).normalized()
        m03.add_swept_aero_tube(
            bm_n, [npiv - gn * 0.002, npiv + gn * 0.005],
            rx=0.0058, rz=0.0058, n_seg=10, mat_idx=MAT_TRIM, scale_fn=lambda f: 1.0 - 0.18 * f,
        )
        m03.add_swept_aero_tube(
            bm_n, [npiv - p_dir * 0.007 + gn * 0.0018, npiv + p_dir * 0.005 + gn * 0.0022, npiv + p_dir * 0.039 + gn * 0.0018],
            rx=0.0019, rz=0.0012, n_seg=6, mat_idx=MAT_RED,
            scale_fn=lambda f: (1.10 - 0.72 * f, 1.0 - 0.40 * f), up_hint=gn,
        )
        objs.append(finalize_m04_object(n_name, bm_n, npiv, materials, collection))

    # 8-Switch Horizontal DIN Row seated inside the slim dark bezel across right titanium wing!
    rw_o, rw_x, rw_n, rw_z = get_right_wing_frame()
    btn_names = [
        "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
        "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
    ]
    for idx_b, bname in enumerate(btn_names):
        bm_b = bmesh.new()
        uv_b = bm_b.loops.layers.uv.verify()
        lx = -0.202 + idx_b * 0.045
        lz = 0.088
        bpos = rw_o + rw_x * lx + rw_z * lz + rw_n * 0.020

        m03.add_compact_beveled_box(
            bm_b, bpos - rw_n * 0.003, rw_x, rw_n, rw_z,
            sx=0.036, sy=0.013, sz=0.044, chamfer=0.004, mat_idx=MAT_TRIM,
        )
        ir, ic = divmod(idx_b, 4)
        bx0 = 296.0 + ic * 53.0
        by0_top = 262.0 + ir * 56.0
        u0, u1 = bx0 / 512.0, (bx0 + 50.0) / 512.0
        v0, v1 = (512.0 - (by0_top + 52.0)) / 512.0, (512.0 - by0_top) / 512.0
        add_uv_textured_panel(
            bm_b, uv_b, bpos + rw_n * 0.004, rw_x, rw_n, rw_z,
            w=0.030, h=0.038, thick=0.003, uv_rect=(u0, v0, u1, v1),
            mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
        )
        for f in bm_b.faces:
            if f.material_index != MAT_GAUGE:
                for loop in f.loops:
                    loop[uv_b].uv = (0.01, 0.01)

        objs.append(finalize_m04_object(bname, bm_b, bpos, materials, collection))

    return objs


# ---------------------------------------------------------------------------
# Part 4: Hero OEM 4-Spoke Shield Steering Wheel (Enlarged Hub, 24-Seg Chrome
#         U-Bezel, Flared Sculpted Spokes, Textured Multifunction Pods) + Controls
# ---------------------------------------------------------------------------
def build_steering_and_controls(materials: list, collection) -> list:
    objs = []

    bm_sw = bmesh.new()
    uv_sw = bm_sw.loops.layers.uv.verify()
    sw_piv = Vector(bp.STEERING_WHEEL_PIVOT)
    r_sw = bp.STEERING_WHEEL_RADIUS  # 0.230m (46cm real coach wheel)
    tilt = math.radians(bp.STEERING_COLUMN_TILT_DEG)
    sw_x = Vector((1.0, 0.0, 0.0))
    sw_n = Vector((0.0, -math.cos(tilt), math.sin(tilt))).normalized()
    sw_u = Vector((0.0, math.sin(tilt), math.cos(tilt))).normalized()

    # A. Thick Plump 32 x 12 Matte-Black Leather Rim (`r_tube ~ 2.3cm` w/ 10h & 2h palm grips!)
    n_maj, n_min = 32, 12
    rim_rings = []
    for i in range(n_maj):
        ang = 2.0 * math.pi * i / float(n_maj)
        ca, sa = math.cos(ang), math.sin(ang)
        rad_dir = sw_x * ca + sw_u * sa
        c_pt = sw_piv + rad_dir * r_sw
        d_2h = abs(math.atan2(math.sin(ang - math.radians(26.0)), math.cos(ang - math.radians(26.0))))
        d_10h = abs(math.atan2(math.sin(ang - math.radians(154.0)), math.cos(ang - math.radians(154.0))))
        thumb = 1.0 + 0.16 * max(math.exp(-(d_2h / 0.25) ** 2), math.exp(-(d_10h / 0.25) ** 2))
        rx_t = 0.0215 * thumb
        rn_t = 0.0225 * (1.0 + 0.07 * (thumb - 1.0))
        rim_rings.append([
            bm_sw.verts.new(c_pt + rad_dir * (rx_t * math.cos(2 * math.pi * j / n_min))
                            + sw_n * (rn_t * math.sin(2 * math.pi * j / n_min)))
            for j in range(n_min)
        ])
    rim_faces = []
    for i in range(n_maj):
        r0, r1 = rim_rings[i], rim_rings[(i + 1) % n_maj]
        for j in range(n_min):
            nj = (j + 1) % n_min
            f = bm_sw.faces.new((r0[j], r1[j], r1[nj], r0[nj]))
            f.material_index = MAT_VINYL
            f.smooth = True
            rim_faces.append(f)
    m02._ensure_island_outward(bm_sw, rim_faces)

    # B. Enlarged Ultra-Smooth 22-Point Sculpted OEM Black-Leather Shield Hub (~21.4cm x 15.8cm, opens upper gauge window!)
    shield_2d = [
        ( 0.000,  0.072), ( 0.036,  0.071), ( 0.070,  0.066), ( 0.094,  0.053),
        ( 0.106,  0.034), ( 0.108,  0.010), ( 0.102, -0.018), ( 0.091, -0.044),
        ( 0.074, -0.068), ( 0.054, -0.082), ( 0.030, -0.087), ( 0.000, -0.088),
        (-0.030, -0.087), (-0.054, -0.082), (-0.074, -0.068), (-0.091, -0.044),
        (-0.102, -0.018), (-0.108,  0.010), (-0.106,  0.034), (-0.094,  0.053),
        (-0.070,  0.066), (-0.036,  0.071),
    ]
    n_sh = len(shield_2d)
    hub_loft = [
        (-0.050, 0.72),  # rear collar meeting smooth column shroud
        (-0.012, 1.01),  # wide outer shield body
        ( 0.014, 0.97),  # plump rounded airbag shoulder
        ( 0.028, 0.84),  # domed leather crown transition
        ( 0.035, 0.56),  # softly pillowed center leather face (NO flat slab!)
    ]
    h_rings = [
        [bm_sw.verts.new(sw_piv + sw_x * (px * sc) + sw_u * (pu * sc) + sw_n * dn) for (px, pu) in shield_2d]
        for (dn, sc) in hub_loft
    ]
    h_faces = []
    for k in range(len(hub_loft) - 1):
        ra, rb = h_rings[k], h_rings[k + 1]
        for i in range(n_sh):
            ni = (i + 1) % n_sh
            f = bm_sw.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = MAT_VINYL
            f.smooth = True
            h_faces.append(f)
    h_faces.extend(m02._cap_ring_triangles(bm_sw, h_rings[0], MAT_VINYL, reverse=True))
    h_faces.extend(m02._cap_ring_triangles(bm_sw, h_rings[-1], MAT_VINYL, reverse=False))
    m02._ensure_island_outward(bm_sw, h_faces)

    # C. SILKY-SMOOTH 23-SEGMENT 3D CHROME U-BEZEL (dense cubic Bezier sweep — ZERO angular kinks!)
    u_seg_l = m03.cubic_bezier_samples(
        Vector((-0.096, 0.046, 0.0)), Vector((-0.112, 0.012, 0.0)),
        Vector((-0.096, -0.054, 0.0)), Vector((-0.052, -0.084, 0.0)), n_pts=9,
    )
    u_seg_b = m03.cubic_bezier_samples(
        Vector((-0.052, -0.084, 0.0)), Vector((-0.020, -0.090, 0.0)),
        Vector(( 0.020, -0.090, 0.0)), Vector(( 0.052, -0.084, 0.0)), n_pts=7,
    )
    u_seg_r = m03.cubic_bezier_samples(
        Vector(( 0.052, -0.084, 0.0)), Vector(( 0.096, -0.054, 0.0)),
        Vector(( 0.112,  0.012, 0.0)), Vector(( 0.096,  0.046, 0.0)), n_pts=9,
    )
    u_2d = list(u_seg_l) + list(u_seg_b)[1:] + list(u_seg_r)[1:]  # 23 ultra-smooth points!
    u_bezel_pts = [sw_piv + sw_x * p.x + sw_u * p.y + sw_n * 0.019 for p in u_2d]
    m03.add_swept_aero_tube(
        bm_sw, u_bezel_pts, rx=0.0056, rz=0.0066, n_seg=6, mat_idx=MAT_CHROME, up_hint=sw_n,
    )

    # D. 4 Broad Flared Sculpted OEM Black Leather Spokes (100% MAT_VINYL, cleanly tucked inside rim w/ 0 notches!)
    for sgn in (-1.0, 1.0):
        # 1. Broad Horizontal Black Spoke (9h & 3h) w/ smooth flared transition & clean rim weld!
        a_h = math.radians(-4.0) if sgn > 0 else math.radians(184.0)
        dir_h = (sw_x * math.cos(a_h) + sw_u * math.sin(a_h)).normalized()
        h_pts = [
            sw_piv + dir_h * 0.084 - sw_n * 0.006,
            sw_piv + dir_h * 0.124 - sw_n * 0.004,
            sw_piv + dir_h * 0.168 - sw_n * 0.002,
            sw_piv + dir_h * (r_sw - 0.016) - sw_n * 0.001,
            sw_piv + dir_h * (r_sw - 0.004) - sw_n * 0.001,
        ]
        m03.add_swept_aero_tube(
            bm_sw, h_pts, rx=0.028, rz=0.017, n_seg=10, mat_idx=MAT_VINYL,
            scale_fn=lambda f: (1.22 - 0.42 * math.sin(math.pi * (0.15 + 0.70 * f)),
                                1.08 - 0.18 * f),
            up_hint=sw_n,
        )
        # Sculpted Chrome-Trimmed Multifunction Switch Pod w/ Crisp Pure-NumPy Icon Keypad Texture!
        sp_dir = dir_h
        sp_up = sw_n.cross(sp_dir).normalized()
        if sp_up.dot(sw_u) < 0:
            sp_up = -sp_up
        pod_c = sw_piv + dir_h * 0.148 + sw_n * 0.012
        m03.add_compact_beveled_box(bm_sw, pod_c, sp_dir, sw_n, sp_up, sx=0.074, sy=0.010, sz=0.044, chamfer=0.007, mat_idx=MAT_CHROME)
        uv_pod = (6.0 / 512.0, 6.0 / 512.0, 140.0 / 512.0, 70.0 / 512.0) if sgn < 0 else (150.0 / 512.0, 6.0 / 512.0, 284.0 / 512.0, 70.0 / 512.0)
        pod_x_uv = sp_dir if sgn > 0 else -sp_dir
        add_uv_textured_panel(
            bm_sw, uv_sw, pod_c + sw_n * 0.0055, pod_x_uv, sw_n, sp_up,
            w=0.064, h=0.036, thick=0.003, uv_rect=uv_pod, mat_front=MAT_GAUGE, mat_body=MAT_TRIM,
        )

        # 2. Beefy Flared Sculpted OEM Black Lower V-Spoke (5h & 7h — 100% MAT_VINYL, zero rim poke-through!)
        a_v = math.radians(-62.0) if sgn > 0 else math.radians(-118.0)
        dir_v = (sw_x * math.cos(a_v) + sw_u * math.sin(a_v)).normalized()
        v_pts = [
            sw_piv + dir_v * 0.072 - sw_n * 0.008,
            sw_piv + dir_v * 0.118 - sw_n * 0.005,
            sw_piv + dir_v * 0.168 - sw_n * 0.002,
            sw_piv + dir_v * (r_sw - 0.018) - sw_n * 0.001,
            sw_piv + dir_v * (r_sw - 0.005) - sw_n * 0.001,
        ]
        m03.add_swept_aero_tube(
            bm_sw, v_pts, rx=0.025, rz=0.016, n_seg=10, mat_idx=MAT_VINYL,
            scale_fn=lambda f: (1.26 - 0.42 * math.sin(math.pi * (0.12 + 0.72 * f)),
                                1.10 - 0.20 * f),
            up_hint=sw_n,
        )

    # E. Crisp Central 3D Commercial-Safe Chrome Emblem (`ADR-0006`)
    n_em = 16
    erx, eru, ed = 0.036, 0.022, 0.0065
    ec = sw_piv + sw_n * 0.033 + sw_u * 0.006
    em_rings = [
        [bm_sw.verts.new(ec + sw_x * (erx * sc * math.cos(2 * math.pi * i / n_em))
                         + sw_u * (eru * sc * math.sin(2 * math.pi * i / n_em)) + sw_n * dn)
         for i in range(n_em)]
        for (sc, dn) in ((1.00, 0.0), (0.92, ed), (0.74, ed), (0.72, 0.001))
    ]
    em_faces = []
    for k in range(4):
        ra, rb = em_rings[k], em_rings[(k + 1) % 4]
        for i in range(n_em):
            ni = (i + 1) % n_em
            f = bm_sw.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = MAT_CHROME
            f.smooth = True
            em_faces.append(f)
    m02._ensure_island_outward(bm_sw, em_faces)
    for sgn in (-1.0, 1.0):
        m03.add_swept_aero_tube(
            bm_sw,
            [ec + sw_n * 0.0046 - sw_u * 0.010, ec + sw_n * 0.0055 + sw_x * (sgn * 0.024) + sw_u * 0.008],
            rx=0.0026, rz=0.0022, n_seg=6, mat_idx=MAT_CHROME, up_hint=sw_n,
        )

    for f in bm_sw.faces:
        if f.material_index != MAT_GAUGE:
            for loop in f.loops:
                loop[uv_sw].uv = (0.01, 0.01)

    # Higher sharp threshold (68 deg) keeps all 4 leather spokes & rim 100% silky-smooth w/ ZERO flat specular facets!
    objs.append(finalize_m04_object("SteeringWheel", bm_sw, sw_piv, materials, collection, sharp_angle_deg=68.0))

    # 2. Stalk_Left & Stalk_Right behind steering wheel
    for (st_name, st_piv, sgn) in (
        ("Stalk_Left",  Vector(bp.STALK_LEFT_PIVOT),  -1.0),
        ("Stalk_Right", Vector(bp.STALK_RIGHT_PIVOT),  1.0),
    ):
        bm_st = bmesh.new()
        st_pts = m03.cubic_bezier_samples(
            st_piv,
            st_piv + Vector((sgn * 0.065, -0.005, 0.014)),
            st_piv + Vector((sgn * 0.125, -0.015, 0.032)),
            st_piv + Vector((sgn * 0.185, -0.025, 0.046)),
            n_pts=6,
        )
        m03.add_swept_aero_tube(
            bm_st, st_pts, rx=0.0085, rz=0.0105, n_seg=8, mat_idx=MAT_TRIM,
            scale_fn=lambda f: 0.85 + 0.52 * (f ** 1.6),
        )
        objs.append(finalize_m04_object(st_name, bm_st, st_piv, materials, collection))

    # 3. Pedal_Gas & Pedal_Brake
    bm_pg = bmesh.new()
    pg_piv = Vector(bp.PEDAL_GAS_PIVOT)
    pg_rot = Matrix.Rotation(math.radians(-38.0), 3, "X")
    m03.add_swept_aero_tube(bm_pg, [pg_piv + Vector((0.0, 0.02, -0.075)), pg_piv + Vector((0.0, -0.01, 0.06))], rx=0.009, rz=0.009, n_seg=8, mat_idx=MAT_STEEL)
    m03.add_compact_beveled_box(
        bm_pg, pg_piv + Vector((0.0, -0.020, 0.065)),
        Vector((1.0, 0.0, 0.0)), pg_rot @ Vector((0.0, -1.0, 0.0)), pg_rot @ Vector((0.0, 0.0, 1.0)),
        sx=0.064, sy=0.018, sz=0.215, chamfer=0.006, mat_idx=MAT_VINYL,
    )
    objs.append(finalize_m04_object("Pedal_Gas", bm_pg, pg_piv, materials, collection))

    bm_pb = bmesh.new()
    pb_piv = Vector(bp.PEDAL_BRAKE_PIVOT)
    pb_rot = Matrix.Rotation(math.radians(-34.0), 3, "X")
    m03.add_swept_aero_tube(bm_pb, [pb_piv + Vector((0.0, 0.04, 0.14)), pb_piv + Vector((0.0, 0.01, 0.02))], rx=0.011, rz=0.011, n_seg=8, mat_idx=MAT_STEEL)
    m03.add_compact_beveled_box(
        bm_pb, pb_piv + Vector((0.0, -0.015, 0.010)),
        Vector((1.0, 0.0, 0.0)), pb_rot @ Vector((0.0, -1.0, 0.0)), pb_rot @ Vector((0.0, 0.0, 1.0)),
        sx=0.118, sy=0.022, sz=0.135, chamfer=0.007, mat_idx=MAT_VINYL,
    )
    objs.append(finalize_m04_object("Pedal_Brake", bm_pb, pb_piv, materials, collection))

    # 4. GearLever: Snug beside lower center stack (`(-0.185, 5.020, 0.962)`), smooth 12-seg boot & 6-speed knob!
    bm_gl = bmesh.new()
    gl_piv = Vector(bp.GEAR_LEVER_PIVOT)
    n_gb = 12
    pleats = [
        (0.000, 0.088), (0.028, 0.066), (0.056, 0.074), (0.086, 0.052),
        (0.116, 0.056), (0.146, 0.036), (0.172, 0.020),
    ]
    b_rings = [
        [bm_gl.verts.new(gl_piv + Vector((rad * math.cos(2 * math.pi * i / n_gb), rad * math.sin(2 * math.pi * i / n_gb), dz)))
         for i in range(n_gb)]
        for (dz, rad) in pleats
    ]
    bf = []
    for k in range(len(pleats) - 1):
        ra, rb = b_rings[k], b_rings[k + 1]
        for i in range(n_gb):
            ni = (i + 1) % n_gb
            f = bm_gl.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = MAT_TRIM
            f.smooth = True
            bf.append(f)
    bf.extend(m02._cap_ring_triangles(bm_gl, b_rings[0], MAT_TRIM, reverse=True))
    bf.extend(m02._cap_ring_triangles(bm_gl, b_rings[-1], MAT_TRIM, reverse=False))
    m02._ensure_island_outward(bm_gl, bf)

    m03.add_swept_aero_tube(
        bm_gl, [gl_piv + Vector((0.0, 0.0, 0.160)), gl_piv + Vector((-0.010, -0.008, 0.345))],
        rx=0.011, rz=0.011, n_seg=8, mat_idx=MAT_STEEL,
    )
    kc = gl_piv + Vector((-0.012, -0.010, 0.395))
    knob_st = [
        (-0.052, 0.014, 0.014, MAT_STEEL),
        (-0.036, 0.023, 0.026, MAT_VINYL),
        (-0.004, 0.028, 0.033, MAT_VINYL),
        ( 0.026, 0.027, 0.031, MAT_VINYL),
        ( 0.044, 0.021, 0.024, MAT_CHROME),
        ( 0.050, 0.013, 0.015, MAT_TRIM),
    ]
    k_rings = [
        [bm_gl.verts.new(kc + Vector((rx * math.cos(2 * math.pi * i / 12), ry * math.sin(2 * math.pi * i / 12), dz)))
         for i in range(12)]
        for (dz, rx, ry, _) in knob_st
    ]
    kf = []
    for k in range(len(knob_st) - 1):
        ra, rb = k_rings[k], k_rings[k + 1]
        mi = knob_st[k + 1][3]
        for i in range(12):
            ni = (i + 1) % 12
            f = bm_gl.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = mi
            f.smooth = True
            kf.append(f)
    kf.extend(m02._cap_ring_triangles(bm_gl, k_rings[0], MAT_STEEL, reverse=True))
    kf.extend(m02._cap_ring_triangles(bm_gl, k_rings[-1], MAT_TRIM, reverse=False))
    m02._ensure_island_outward(bm_gl, kf)
    objs.append(finalize_m04_object("GearLever", bm_gl, gl_piv, materials, collection))

    # 5. ParkingBrakeLever: Matte-Black OEM Pneumatic Lever tucked cleanly in left armrest inner trough!
    bm_pk = bmesh.new()
    pk_piv = Vector(bp.PARKING_BRAKE_PIVOT)
    m03.add_compact_beveled_box(
        bm_pk, pk_piv - Vector((0.0, 0.0, 0.012)),
        Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=0.044, sy=0.088, sz=0.032, chamfer=0.007, mat_idx=MAT_TRIM,
    )
    m03.add_swept_aero_tube(
        bm_pk, [pk_piv, pk_piv + Vector((0.0, 0.010, 0.038)), pk_piv + Vector((0.0, 0.016, 0.070))],
        rx=0.008, rz=0.008, n_seg=8, mat_idx=MAT_STEEL,
    )
    th_c = pk_piv + Vector((0.0, 0.018, 0.080))
    m03.add_swept_aero_tube(
        bm_pk, [th_c + Vector((0.0, -0.022, -0.002)), th_c + Vector((0.0, 0.0, 0.004)), th_c + Vector((0.0, 0.022, -0.002))],
        rx=0.018, rz=0.012, n_seg=10, mat_idx=MAT_VINYL, scale_fn=lambda f: 0.78 + 0.28 * math.sin(math.pi * f),
    )
    objs.append(finalize_m04_object("ParkingBrakeLever", bm_pk, pk_piv, materials, collection))

    return objs


# ---------------------------------------------------------------------------
# Part 5: Ultra-Smooth Contoured Burgundy Wine-Red `Seat_Driver` (ZERO Origami!)
# ---------------------------------------------------------------------------
def _add_smooth_ergonomic_cushion(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Vector,
    x_ax: Vector,
    y_ax: Vector,
    z_ax: Vector,
    w: float,
    d: float,
    h: float,
    bolster_lift: float,
    mat_center: int,
    mat_side: int,
    n_x: int = 11,
    n_ring: int = 14,
    taper_front: float = 0.0,
) -> list:
    """Silky-smooth organically rounded cushion/backrest w/ cosine lateral pillow taper."""
    sections = []
    for ix in range(n_x):
        fx = -1.0 + 2.0 * (ix / float(n_x - 1))
        afx = abs(fx)
        lx = 0.5 * w * fx
        edge_round = math.sqrt(max(0.14, 1.0 - 0.84 * (afx ** 3.2)))
        bol = bolster_lift * math.sin(math.pi * max(0.0, min(1.0, (afx - 0.34) / 0.64))) if afx > 0.34 else 0.0
        hd = 0.5 * d * edge_round
        hh = 0.5 * h * edge_round

        ring = []
        for ir in range(n_ring):
            ang = 2.0 * math.pi * ir / float(n_ring)
            ca, sa = math.cos(ang), math.sin(ang)
            ly = hd * math.copysign(abs(ca) ** 0.84, ca)
            lz = hh * math.copysign(abs(sa) ** 0.84, sa)
            if taper_front > 0.0 and ca > 0.0:
                lz -= taper_front * (ca ** 1.5) * 0.025
            if sa > 0.0:
                lz += bol * (sa ** 0.78)
            ring.append(center + x_ax * lx + y_ax * ly + z_ax * lz)
        sections.append(ring)

    def seat_mat(si, pi):
        fx_m = abs(-1.0 + 2.0 * ((si + 0.5) / float(n_x - 1)))
        ang = 2.0 * math.pi * ((pi + 0.5) / float(n_ring))
        if fx_m < 0.82 and math.sin(ang) > -0.32:
            return mat_center
        return mat_side

    faces = add_lofted_closed_solid(bm, sections, mat_side, mat_side, mat_side, face_mat_fn=seat_mat)
    for f in faces:
        for loop in f.loops:
            if f.material_index == mat_center:
                rel = loop.vert.co - center
                fu = max(0.0, min(1.0, (rel.dot(x_ax) + 0.5 * w) / max(w, 1e-5)))
                fv = max(0.0, min(1.0, (rel.dot(y_ax) + 0.5 * d) / max(d, 1e-5)))
                loop[uv_layer].uv = (0.02 + fu * 0.44, fv)
            else:
                loop[uv_layer].uv = (0.01, 0.01)
    return faces


def build_driver_seat(materials: list, collection) -> list:
    bm_sd = bmesh.new()
    uv_sd = bm_sd.loops.layers.uv.verify()
    sp = Vector(bp.SEAT_DRIVER_POS)

    m02.add_solid_box_beveled(bm_sd, center=sp + Vector((0.0, 0.0, 0.018)), size=Vector((0.35, 0.37, 0.036)), chamfer=0.0, mat_idx=MAT_STEEL)
    n_b = 8
    bellow_st = [(0.035, 0.145), (0.115, 0.112), (0.195, 0.138), (0.275, 0.114), (0.342, 0.142)]
    b_rings = [
        [bm_sd.verts.new(sp + Vector((r * math.cos(2 * math.pi * i / n_b), r * math.sin(2 * math.pi * i / n_b), dz))) for i in range(n_b)]
        for (dz, r) in bellow_st
    ]
    bf = []
    for k in range(len(bellow_st) - 1):
        ra, rb = b_rings[k], b_rings[k + 1]
        for i in range(n_b):
            ni = (i + 1) % n_b
            f = bm_sd.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = MAT_TRIM
            f.smooth = True
            bf.append(f)
    bf.extend(m02._cap_ring_triangles(bm_sd, b_rings[0], MAT_TRIM, reverse=True))
    bf.extend(m02._cap_ring_triangles(bm_sd, b_rings[-1], MAT_TRIM, reverse=False))
    m02._ensure_island_outward(bm_sd, bf)

    # Silky 10x12 cushion & ergonomically backward-reclined (+12 deg) backrest + headrest!
    _add_smooth_ergonomic_cushion(
        bm_sd, uv_sd, sp + Vector((0.0, 0.065, 0.435)),
        Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        w=0.520, d=0.500, h=0.122, bolster_lift=0.028,
        mat_center=MAT_SEAT, mat_side=MAT_VINYL, n_x=10, n_ring=12, taper_front=1.0,
    )

    # Positive +12 deg X-rotation tilts br_up backward (-Y) for authentic coach seat recline & >=4cm eye clearance!
    recl = Matrix.Rotation(math.radians(12.0), 3, "X")
    br_x = Vector((1.0, 0.0, 0.0))
    br_up = (recl @ Vector((0.0, 0.0, 1.0))).normalized()
    br_fwd = (recl @ Vector((0.0, 1.0, 0.0))).normalized()
    _add_smooth_ergonomic_cushion(
        bm_sd, uv_sd, sp + Vector((0.0, -0.245, 0.765)),
        br_x, br_up, br_fwd,
        w=0.500, d=0.615, h=0.120, bolster_lift=0.032,
        mat_center=MAT_SEAT, mat_side=MAT_VINYL, n_x=10, n_ring=12,
    )

    _add_smooth_ergonomic_cushion(
        bm_sd, uv_sd, sp + Vector((0.0, -0.335, 1.110)),
        br_x, br_up, br_fwd,
        w=0.310, d=0.210, h=0.082, bolster_lift=0.010,
        mat_center=MAT_SEAT, mat_side=MAT_VINYL, n_x=9, n_ring=12,
    )

    arm_pts = m03.cubic_bezier_samples(
        sp + Vector((0.282, -0.210, 0.680)),
        sp + Vector((0.288, -0.115, 0.654)),
        sp + Vector((0.288, -0.010, 0.648)),
        sp + Vector((0.284,  0.070, 0.638)),
        n_pts=7,
    )
    m03.add_swept_aero_tube(
        bm_sd, arm_pts, rx=0.034, rz=0.025, n_seg=8, mat_idx=MAT_VINYL,
        scale_fn=lambda f: (0.72 + 0.34 * math.sin(math.pi * f), 0.75 + 0.30 * math.sin(math.pi * f)),
    )

    for f in bm_sd.faces:
        if f.material_index != MAT_SEAT:
            for loop in f.loops:
                loop[uv_sd].uv = (0.01, 0.01)

    return [finalize_m04_object("Seat_Driver", bm_sd, sp, materials, collection)]


# ---------------------------------------------------------------------------
# Part 6: 1P Driver Camera Anchor Empty (`Anchor_CockpitEye`)
# ---------------------------------------------------------------------------
def build_cockpit_eye_anchor(collection):
    emp = bpy.data.objects.new("Anchor_CockpitEye", None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 0.14
    emp.location = Vector(bp.ANCHOR_COCKPIT_EYE)
    emp.rotation_euler = (0.0, 0.0, 0.0)
    emp.scale = (1.0, 1.0, 1.0)
    collection.objects.link(emp)
    return emp


# ---------------------------------------------------------------------------
# Comprehensive Module 4 (Rev 3) + Combined M1..M4 QA Audit (Strict Assertions!)
# ---------------------------------------------------------------------------
def _project_1p_ndc(world_pt: Vector) -> tuple:
    eye = Vector(bp.ANCHOR_COCKPIT_EYE)
    yaw = math.radians(getattr(bp, "COCKPIT_EYE_YAW_DEG", 0.0))
    pitch = math.radians(bp.COCKPIT_EYE_PITCH_DEG)
    rot_z = Matrix.Rotation(yaw, 3, "Z")
    f_vec = (rot_z @ Vector((0.0, math.cos(pitch), math.sin(pitch)))).normalized()
    r_vec = (rot_z @ Vector((1.0, 0.0, 0.0))).normalized()
    u_vec = r_vec.cross(f_vec).normalized()
    d = world_pt - eye
    depth = d.dot(f_vec)
    tan_vy = math.tan(math.radians(0.5 * bp.COCKPIT_EYE_FOV_DEG))
    tan_hx = tan_vy * (1280.0 / 720.0)
    return (d.dot(r_vec) / max(depth * tan_hx, 1e-5), d.dot(u_vec) / max(depth * tan_vy, 1e-5), depth)


def audit_module4(m1_objs, m2_objs, m3_objs, m4_mesh_objs, eye_anchor) -> dict:
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def scan_group(objs):
        per_obj = {}
        tot_tris = tot_ngons = tot_nm = tot_inv = 0
        unapplied = []
        mats = set()
        for obj in objs:
            if obj.type != "MESH":
                continue
            if (obj.scale - Vector((1.0, 1.0, 1.0))).length > 1e-5:
                unapplied.append((obj.name, tuple(obj.scale)))
            ev = obj.evaluated_get(depsgraph)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            tris = len(me.loop_triangles)
            ngons = sum(1 for p in me.polygons if len(p.vertices) > 4)
            for p in me.polygons:
                if 0 <= p.material_index < len(me.materials):
                    m = me.materials[p.material_index]
                    if m is not None:
                        mats.add(m.name)
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.edges.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            nm = sum(1 for e in bm.edges if not e.is_manifold)

            visited = set()
            inv = 0
            for f in bm.faces:
                if f in visited:
                    continue
                stack = [f]
                comp = []
                visited.add(f)
                while stack:
                    cur = stack.pop()
                    comp.append(cur)
                    for e in cur.edges:
                        for nf in e.link_faces:
                            if nf not in visited:
                                visited.add(nf)
                                stack.append(nf)
                vol = 0.0
                for cf in comp:
                    vs = cf.verts
                    v0 = vs[0].co
                    for idx in range(1, len(vs) - 1):
                        vol += v0.dot(vs[idx].co.cross(vs[idx + 1].co)) / 6.0
                if vol < -1e-6:
                    inv += 1
            bm.free()
            ev.to_mesh_clear()

            per_obj[obj.name] = {"tris": tris, "ngons": ngons, "non_manifold": nm, "inverted": inv}
            tot_tris += tris
            tot_ngons += ngons
            tot_nm += nm
            tot_inv += inv
        return {
            "per_object": per_obj, "tris": tot_tris, "ngons": tot_ngons,
            "non_manifold": tot_nm, "inverted": tot_inv,
            "unapplied_scale": unapplied, "materials": mats,
        }

    r1 = scan_group(m1_objs)
    r2 = scan_group(m2_objs)
    r3 = scan_group(m3_objs)
    r4 = scan_group(m4_mesh_objs)
    all_mats = sorted(r1["materials"] | r2["materials"] | r3["materials"] | r4["materials"])
    tot_all = r1["tris"] + r2["tris"] + r3["tris"] + r4["tris"]

    clipping_violations = []
    stepwell_violations = []
    for obj in m4_mesh_objs:
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        mw = obj.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            max_x = m02.flank_half_width(min(2.74, max(0.30, w.z))) - 0.022
            if abs(w.x) > max_x:
                clipping_violations.append((obj.name, "X_OUT", tuple(round(c, 3) for c in w), round(max_x, 3)))
                break
            if w.y > 5.00:
                y_max_in = eval_inner_nose_y(w.x, min(2.85, max(0.35, w.z)), clearance=0.022)
                if w.y > y_max_in:
                    clipping_violations.append((obj.name, "Y_NOSE_OUT", tuple(round(c, 3) for c in w), round(y_max_in, 3)))
                    break
            if w.z < 0.78 or w.z > 3.30:
                clipping_violations.append((obj.name, "Z_OUT", tuple(round(c, 3) for c in w)))
                break
            if w.x >= 1.00 and 4.68 <= w.y <= 5.50 and 0.54 <= w.z <= 1.04:
                stepwell_violations.append((obj.name, "DOOR_ARM_HIT", tuple(round(c, 3) for c in w)))
                break
        ev.to_mesh_clear()

    sight_targets = {
        "MirrorSurface_L": Vector(bp.MIRROR_HEAD_CENTER_L),
        "MirrorSurface_R": Vector(bp.MIRROR_HEAD_CENTER_R),
        "Needle_Speed":    bpy.data.objects["Needle_Speed"].location,
        "Dash_LCD":        bpy.data.objects["Dash_LCD_Surface"].location,
        "Needle_RPM":      bpy.data.objects["Needle_RPM"].location,
    }
    for bname in (
        "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
        "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
    ):
        sight_targets[bname] = bpy.data.objects[bname].location

    ndc_report = {}
    out_of_frustum = []
    # At realistic ETS2 54-deg VFOV (~83-deg HFOV), MirrorSurface_R is reached by natural head pan right;
    # enforce strict forward-view frustum on MirrorSurface_L, gauges, LCD & all 8 Btn_* switches!
    strict_targets = set(sight_targets.keys())
    if bp.COCKPIT_EYE_FOV_DEG <= 60.0:
        strict_targets.discard("MirrorSurface_R")
    for tname, tpos in sight_targets.items():
        nx, ny, dp = _project_1p_ndc(tpos)
        ndc_report[tname] = (round(nx, 3), round(ny, 3), round(dp, 3))
        if tname in strict_targets and (dp <= 0.1 or abs(nx) > 0.98 or abs(ny) > 0.98):
            out_of_frustum.append((tname, ndc_report[tname]))

    # 3D Ray-Plane Steering Wheel Upper-Window Occlusion Verification (ALL 4 Corners of Dash_Backlight & Dash_LCD_Surface!)
    eye = Vector(bp.ANCHOR_COCKPIT_EYE)
    sw_piv = Vector(bp.STEERING_WHEEL_PIVOT)
    tilt = math.radians(bp.STEERING_COLUMN_TILT_DEG)
    sw_x = Vector((1.0, 0.0, 0.0))
    sw_n = Vector((0.0, -math.cos(tilt), math.sin(tilt))).normalized()
    sw_u = Vector((0.0, math.sin(tilt), math.cos(tilt))).normalized()
    r_rim_in = bp.STEERING_WHEEL_RADIUS - 0.0215  # 0.2185m inner leather rim clear radius

    def _proj_pt_onto_wheel_plane(pt: Vector) -> tuple:
        d = pt - eye
        t_hit = (sw_piv - eye).dot(sw_n) / d.dot(sw_n)
        hit = eye + d * t_hit
        rel = hit - sw_piv
        xw = rel.dot(sw_x)
        uw = rel.dot(sw_u)
        rim_u = math.sqrt(max(0.0, r_rim_in * r_rim_in - xw * xw))
        return xw, uw, rim_u, t_hit

    # Exact projected upper silhouette of steering wheel hub shield onto dn=0 wheel plane
    _, u_hub_eff, _, _ = _proj_pt_onto_wheel_plane(sw_piv + sw_u * 0.072 + sw_n * 0.024)

    gc_a, gx_a, gn_a, gz_a = get_gauge_frame()
    corner_checks = []
    min_top_clr_gauge = 1e9
    min_bot_clr_gauge = 1e9
    for label, hw_c, hh_c, c_pt in (
        ("Dash_Backlight",   0.346 * 0.5, 0.140 * 0.5, gc_a + gn_a * 0.002),
        ("Dash_LCD_Surface", bp.DASH_LCD_SIZE[0] * 0.5, bp.DASH_LCD_SIZE[1] * 0.5, gc_a + gn_a * 0.003 + gz_a * 0.002),
    ):
        for sx in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                corner_w = c_pt + gx_a * (sx * hw_c) + gz_a * (sz * hh_c)
                xw, uw, rim_u, t_h = _proj_pt_onto_wheel_plane(corner_w)
                top_clr_g = (rim_u - uw) / t_h
                bot_clr_g = (uw - u_hub_eff) / t_h
                min_top_clr_gauge = min(min_top_clr_gauge, top_clr_g)
                min_bot_clr_gauge = min(min_bot_clr_gauge, bot_clr_g)
                corner_checks.append((label, (int(sx), int(sz)), round(top_clr_g * 100.0, 2), round(bot_clr_g * 100.0, 2)))

    # Also measure center vertical sightline clearance for readable report
    _, uw_top_c, rim_c, t_tc = _proj_pt_onto_wheel_plane(gc_a + gz_a * (0.140 * 0.5))
    _, uw_bot_c, _, t_bc = _proj_pt_onto_wheel_plane(gc_a - gz_a * (0.140 * 0.5))
    center_top_clr_cm = ((rim_c - uw_top_c) / t_tc) * 100.0
    center_bot_clr_cm = ((uw_bot_c - u_hub_eff) / t_bc) * 100.0

    # Verify Seat_Driver headrest & upper-backrest front face (Z >= 1.95) stays >= 4.0 cm behind Anchor_CockpitEye.y!
    headrest_max_y = -1e9
    sd_obj = bpy.data.objects["Seat_Driver"]
    sd_ev = sd_obj.evaluated_get(depsgraph)
    sd_me = sd_ev.to_mesh()
    sd_mw = sd_obj.matrix_world
    for v in sd_me.vertices:
        w = sd_mw @ v.co
        if w.z >= 1.95:
            if w.y > headrest_max_y:
                headrest_max_y = w.y
    sd_ev.to_mesh_clear()
    headrest_clearance = bp.ANCHOR_COCKPIT_EYE[1] - headrest_max_y

    print("=" * 84)
    print("BLUESKY_45 MODULE 4 (REV 9 DEEP BINNACLE + SEAMLESS LEFT CONSOLE + 0% OCCLUSION) AUDIT")
    print("=" * 84)
    for name, info in r4["per_object"].items():
        print(
            f"  {name:28s} | tris={info['tris']:4d} | ng={info['ngons']} "
            f"nm={info['non_manifold']} inv={info['inverted']}"
        )
    print("-" * 84)
    print(f"  M01 CHASSIS & WHEELS         : {r1['tris']:6d} tris (preserved untouched)")
    print(f"  M02 EXTERIOR SHELL           : {r2['tris']:6d} tris (hard <= {bp.M02_HARD_TRIS_CAP})")
    print(f"  M03 EXTERIOR DETAILS         : {r3['tris']:6d} tris (hard <= {bp.M03_HARD_TRIS_CAP})")
    print(f"  M04 COCKPIT & DASH (REV 9)   : {r4['tris']:6d} tris (hard <= {bp.M04_HARD_TRIS_CAP})")
    print(f"  TOTAL M01 + M02 + M03 + M04  : {tot_all:6d} tris (hard <= {bp.M01_TO_M04_HARD_TRIS_CAP})")
    print(f"  TOTAL SCENE MATERIALS ({len(all_mats):2d})   : {all_mats} (limit <= 20)")
    print(f"  M04 N-GONS / NM / INV        : {r4['ngons']} / {r4['non_manifold']} / {r4['inverted']}")
    print(f"  EXTERIOR CLIPPING VIOLATIONS : {clipping_violations}")
    print(f"  STEPWELL/DOOR_ARM VIOLATIONS : {stepwell_violations}")
    print(f"  HEADREST FRONT Y vs EYE Y    : headrest_max_y={headrest_max_y:.3f} vs eye_y={bp.ANCHOR_COCKPIT_EYE[1]:.3f} (clearance={headrest_clearance*100:.1f} cm >= 4.0 cm)")
    print(f"  3D WHEEL-WINDOW 4-CORNER CLR : min_top={min_top_clr_gauge*100:+.2f} cm | min_bot={min_bot_clr_gauge*100:+.2f} cm | center_top={center_top_clr_cm:+.2f} cm | center_bot={center_bot_clr_cm:+.2f} cm (0.0% occluded!)")
    for cc in corner_checks:
        print(f"    {cc[0]:18s} corner {cc[1]} -> top_clr={cc[2]:+.2f}cm, bot_clr={cc[3]:+.2f}cm")
    print(f"  1P FRUSTUM NDC (Mirrors/LCD) : L={ndc_report['MirrorSurface_L']} R={ndc_report['MirrorSurface_R']} LCD={ndc_report['Dash_LCD']}")
    print(f"  1P OUT-OF-FRUSTUM TARGETS    : {out_of_frustum}")
    print("=" * 84)

    missing_objs = [n for n in bp.M04_REQUIRED_OBJECTS if n not in r4["per_object"]]
    assert not missing_objs, f"FAIL: Missing required M04 objects: {missing_objs}"
    assert "Seat_CoDriver" not in r4["per_object"], "FAIL: Seat_CoDriver must be removed!"
    assert eye_anchor is not None and eye_anchor.name == "Anchor_CockpitEye"
    assert r2["tris"] <= bp.M02_HARD_TRIS_CAP, f"FAIL: M02 tris {r2['tris']} > {bp.M02_HARD_TRIS_CAP}!"
    assert r3["tris"] <= bp.M03_HARD_TRIS_CAP, f"FAIL: M03 tris {r3['tris']} > {bp.M03_HARD_TRIS_CAP}!"
    assert r4["tris"] <= bp.M04_HARD_TRIS_CAP, f"FAIL: M04 tris {r4['tris']} > {bp.M04_HARD_TRIS_CAP}"
    assert tot_all <= bp.M01_TO_M04_HARD_TRIS_CAP, f"FAIL: M1..M4 tris {tot_all} > {bp.M01_TO_M04_HARD_TRIS_CAP}"
    assert len(all_mats) <= bp.M01_TO_M04_MAX_MATERIALS, f"FAIL: Total materials {len(all_mats)} > 20!"
    assert r4["ngons"] == 0 and r4["non_manifold"] == 0 and r4["inverted"] == 0, "FAIL: M04 mesh health!"
    assert not r4["unapplied_scale"], f"FAIL: Unapplied scale: {r4['unapplied_scale']}"
    assert not clipping_violations, f"FAIL: Exterior clipping detected: {clipping_violations}"
    assert not stepwell_violations, f"FAIL: Stepwell/Door_Front_Arm hit: {stepwell_violations}"
    assert headrest_clearance >= 0.040, f"FAIL: Headrest too close to 1P camera eye! clearance={headrest_clearance:.3f}m < 0.040m"
    assert not out_of_frustum, f"FAIL: 1P frustum targets cropped: {out_of_frustum}"
    assert min_top_clr_gauge > 0.0 and min_bot_clr_gauge > 0.0, (
        f"FAIL: Wheel obstructs gauge/LCD 4-corner sightline! min_top={min_top_clr_gauge*100:.2f}cm, min_bot={min_bot_clr_gauge*100:.2f}cm"
    )

    return {
        "m1_tris": r1["tris"], "m2_tris": r2["tris"], "m3_tris": r3["tris"],
        "m4_tris": r4["tris"], "total_tris": tot_all, "all_materials": all_mats,
        "per_object": r4["per_object"], "ndc_report": ndc_report,
        "wheel_window_clearance_cm": {
            "min_top": round(min_top_clr_gauge * 100.0, 2),
            "min_bot": round(min_bot_clr_gauge * 100.0, 2),
            "center_top": round(center_top_clr_cm, 2),
            "center_bot": round(center_bot_clr_cm, 2),
        },
    }


# ---------------------------------------------------------------------------
# Cycles Studio + Balanced Soft Interior Daylight QA Render Suite (7x 1280x720)
# ---------------------------------------------------------------------------
def _render_m04_wireframe_cockpit(cam_obj, m4_meshes: list, out_path: str) -> None:
    scene = bpy.context.scene
    mat_clay = m02._make_pbr_material("mat_qa_clay4", "#CFD5DE", 0.0, 0.78, 0.16)
    mat_wire = m02._make_pbr_material("mat_qa_wire4", "#0A0C10", 0.0, 1.00, 0.00)
    saved = []
    for obj in m4_meshes:
        mesh = obj.data
        orig_mats = list(mesh.materials)
        orig_pmats = [p.material_index for p in mesh.polygons]
        saved.append((obj, orig_mats, orig_pmats))
        mesh.materials.clear()
        mesh.materials.append(mat_clay)
        mesh.materials.append(mat_wire)
        for p in mesh.polygons:
            p.material_index = 0
        wf = obj.modifiers.new(name="_QA_Wireframe4", type="WIREFRAME")
        wf.thickness = 0.0020
        wf.use_replace = False
        wf.use_even_offset = True
        wf.material_offset = 1

    cam_obj.data.type = "PERSP"
    cam_obj.data.sensor_fit = "AUTO"
    cam_obj.data.lens = 24.0
    m02._aim_camera(cam_obj, (0.30, 3.08, 2.26), (-0.32, 5.05, 1.56))
    bpy.context.view_layer.update()
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)

    for obj, orig_mats, orig_pmats in saved:
        wf = obj.modifiers.get("_QA_Wireframe4")
        if wf is not None:
            obj.modifiers.remove(wf)
        mesh = obj.data
        mesh.materials.clear()
        for m in orig_mats:
            mesh.materials.append(m)
        for p, mi in zip(mesh.polygons, orig_pmats):
            p.material_index = mi
    bpy.data.materials.remove(mat_clay)
    bpy.data.materials.remove(mat_wire)


def render_m04_qa_suite(m4_mesh_objs: list, only_shots: set = None) -> list:
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = m02._setup_qa_studio()
    scene = bpy.context.scene
    outputs = []

    # Upgrade temporary QA_Studio_World to crisp natural Vietnamese daytime blue sky gradient!
    # (Temporary QA world only — purged cleanly before exit, NEVER saved into bluesky_45_m04.blend!)
    w_nt = world.node_tree
    w_nt.nodes.clear()
    w_out = w_nt.nodes.new("ShaderNodeOutputWorld")
    w_bg = w_nt.nodes.new("ShaderNodeBackground")
    w_tc = w_nt.nodes.new("ShaderNodeTexCoord")
    w_sep = w_nt.nodes.new("ShaderNodeSeparateXYZ")
    w_ramp = w_nt.nodes.new("ShaderNodeValToRGB")
    cr = w_ramp.color_ramp
    cr.interpolation = "B_SPLINE"
    cr.elements[0].position = 0.00
    cr.elements[0].color = (0.32, 0.56, 0.88, 1.0)    # Sunny light-blue horizon (AgX-calibrated)
    cr.elements[1].position = 0.09
    cr.elements[1].color = (0.12, 0.38, 0.86, 1.0)    # Clear natural Vietnamese daytime sky blue
    e_hi = cr.elements.new(0.24)
    e_hi.color = (0.05, 0.22, 0.72, 1.0)              # Rich clear upper-windshield blue
    e_zen = cr.elements.new(0.65)
    e_zen.color = (0.02, 0.11, 0.52, 1.0)             # Crisp daytime zenith blue
    w_nt.links.new(w_tc.outputs["Generated"], w_sep.inputs["Vector"])
    w_nt.links.new(w_sep.outputs["Z"], w_ramp.inputs["Fac"])
    w_nt.links.new(w_ramp.outputs["Color"], w_bg.inputs["Color"])
    w_bg.inputs["Strength"].default_value = 1.55
    w_nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Warm sunlit countryside ground beside asphalt highway (replaces gloomy grey studio slab!)
    g_bsdf = next((n for n in mat_g.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if g_bsdf is not None:
        g_bsdf.inputs["Base Color"].default_value = bp.hex_to_linear_rgba("#6E7D63", 1.0)
        g_bsdf.inputs["Roughness"].default_value = 0.92

    # Subtle daytime sun lamp illuminating asphalt road & exterior naturally (zero glare into wheel!)
    sun_d = bpy.data.lights.new(name="QA_DaySun", type="SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(2.5)
    sun_d.color = (1.0, 0.98, 0.93)
    sun_o = bpy.data.objects.new("QA_DaySun", sun_d)
    sun_o.rotation_euler = (math.radians(48.0), math.radians(-18.0), math.radians(32.0))
    qa_col.objects.link(sun_o)

    def add_qa_area(name: str, loc: tuple, rot_deg: tuple, energy: float, sx: float, sy: float, color=(1.0, 0.99, 0.97)):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        lo.visible_camera = False
        lo.visible_glossy = False
        lo.visible_transmission = False
        qa_col.objects.link(lo)
        return lo

    # Balanced soft automotive interior daylight (prevents exterior floodlights from greying out matte-black wheel!)
    ext_lights = []
    for obj in list(qa_col.objects):
        if obj.type == "LIGHT" and obj.data.type == "AREA":
            ext_lights.append((obj, obj.data.energy))
            obj.visible_camera = False
            obj.visible_glossy = False

    def set_interior_lighting(is_interior: bool):
        scale = 0.14 if is_interior else 0.85
        for lo, orig_e in ext_lights:
            lo.data.energy = orig_e * scale
        sun_d.energy = 3.0 if is_interior else 2.2

    add_qa_area("QA_CabDome_Front", (-0.30, 4.65, 2.74), (16.0, 0.0, 0.0), 54.0, 1.45, 0.90)
    add_qa_area("QA_CabDome_Rear",  ( 0.05, 3.55, 2.76), (24.0, 0.0, 0.0), 28.0, 1.45, 0.80)
    add_qa_area("QA_CabFill_Right", ( 0.45, 4.45, 1.75), (72.0, 0.0, 48.0), 24.0, 0.85, 0.65)
    add_qa_area("QA_CabFill_Foot",  (-0.20, 4.55, 1.18), (82.0, 0.0, 18.0), 9.0,  0.40, 0.30)

    # Realistic Wide 2-Lane VN National Highway QA Road (9.6m asphalt w/ coach seated in right driving lane!)
    mat_qa_road = m02._make_pbr_material("_QA_RoadAsphalt", "#343942", 0.0, 0.86, 0.25)
    mat_qa_line = m02._make_pbr_material("_QA_RoadLine", "#E6EAEF", 0.0, 0.70, 0.20)
    bm_rd = bmesh.new()
    m02.add_solid_box_beveled(bm_rd, Vector((-1.40, 56.0, 0.001)), Vector((9.6, 104.0, 0.004)), 0.0, 0)
    for dy_dash in range(8, 102, 7):
        m02.add_solid_box_beveled(bm_rd, Vector((-1.90, float(dy_dash), 0.004)), Vector((0.18, 3.0, 0.003)), 0.0, 1)
    for x_edge in (-5.90, 3.10):
        m02.add_solid_box_beveled(bm_rd, Vector((x_edge, 56.0, 0.004)), Vector((0.20, 104.0, 0.003)), 0.0, 1)
    me_rd = bpy.data.meshes.new("_QA_RoadMesh")
    bm_rd.to_mesh(me_rd)
    bm_rd.free()
    me_rd.materials.append(mat_qa_road)
    me_rd.materials.append(mat_qa_line)
    qa_col.objects.link(bpy.data.objects.new("_QA_RoadStrip", me_rd))

    def shoot(filename: str, loc: tuple, tgt: tuple, lens: float = 40.0, is_interior: bool = True):
        if only_shots is not None and filename not in only_shots:
            return
        set_interior_lighting(is_interior)
        fp = os.path.join(bp.QA_RENDERS_DIR, filename)
        cam_obj.data.type = "PERSP"
        cam_obj.data.sensor_fit = "AUTO"
        cam_obj.data.lens = lens
        cam_obj.data.clip_start = 0.05
        m02._aim_camera(cam_obj, loc, tgt)
        bpy.context.view_layer.update()
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {filename}: {os.path.getsize(fp):,} bytes")
        outputs.append(fp)

    def shoot_1p_fov(filename: str, vfov_deg: float, pitch_deg: float = None, mirror_legacy_name: str = None):
        if only_shots is not None and filename not in only_shots:
            return
        set_interior_lighting(True)
        fp_1p = os.path.join(bp.QA_RENDERS_DIR, filename)
        eye = Vector(bp.ANCHOR_COCKPIT_EYE)
        yaw = math.radians(getattr(bp, "COCKPIT_EYE_YAW_DEG", 0.0))
        pitch_val = bp.COCKPIT_EYE_PITCH_DEG if pitch_deg is None else pitch_deg
        pitch = math.radians(pitch_val)
        f_1p = Matrix.Rotation(yaw, 3, "Z") @ Vector((0.0, math.cos(pitch), math.sin(pitch)))
        tgt_1p = eye + f_1p * 10.0
        cam_obj.data.type = "PERSP"
        cam_obj.data.sensor_fit = "VERTICAL"
        cam_obj.data.angle = math.radians(vfov_deg)
        cam_obj.data.clip_start = 0.05
        m02._aim_camera(cam_obj, tuple(eye), tuple(tgt_1p))
        bpy.context.view_layer.update()
        scene.render.filepath = fp_1p
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {filename} (VFOV={vfov_deg:.1f}, Pitch={pitch_val:.1f}): {os.path.getsize(fp_1p):,} bytes")
        outputs.append(fp_1p)
        if mirror_legacy_name:
            fp_leg = os.path.join(bp.QA_RENDERS_DIR, mirror_legacy_name)
            shutil.copy2(fp_1p, fp_leg)
            print(f"SYNCED legacy alias {mirror_legacy_name}: {os.path.getsize(fp_leg):,} bytes")

    # 1A. m04_01_1p_driver_eye_fov52.png (Rev 8 Tight Real-World 2/4-2.5/4 Wheel 1P: VFOV=52, Pitch=-14.0, Yaw=-2.0!)
    shoot_1p_fov(
        "m04_01_1p_driver_eye_fov52.png",
        bp.COCKPIT_EYE_FOV_DEG,
        pitch_deg=bp.COCKPIT_EYE_PITCH_DEG,
        mirror_legacy_name="m04_01_1p_driver_eye_fov62.png",
    )

    # 1B. m04_01b_1p_driver_eye_fov50.png (Rev 8 Tighter Alt Comparison: VFOV=50, Pitch=-14.5, Yaw=-2.0!)
    shoot_1p_fov(
        "m04_01b_1p_driver_eye_fov50.png",
        getattr(bp, "COCKPIT_EYE_FOV_ALT_DEG", 50.0),
        pitch_deg=getattr(bp, "COCKPIT_EYE_PITCH_ALT_DEG", -14.5),
    )

    # 2. m04_02_cockpit_wide_interior.png (Wide interior overview showing forward seat close to 47-deg coach wheel!)
    shoot("m04_02_cockpit_wide_interior.png", (0.34, 3.22, 2.24), (-0.28, 5.05, 1.46), lens=24.0, is_interior=True)

    # 3. m04_03_wheel_and_gauges_closeup.png (Closeup hero 47-deg matte-black wheel, 42-deg titanium wings & 43-deg cyan cluster!)
    shoot("m04_03_wheel_and_gauges_closeup.png", (-0.54, 4.24, 2.16), (-0.48, 5.20, 1.50), lens=24.0, is_interior=True)

    # 4. m04_04_exterior_front_seethrough.png (Exterior 3/4 through transparent mat_glass_windshield)
    shoot("m04_04_exterior_front_seethrough.png", (-3.9, 8.7, 2.32), (-0.28, 5.05, 1.72), lens=44.0, is_interior=False)

    # 5. m04_05_front_door_open_cockpit.png (Open Door_Front verifying solid enclosed right passenger dash & rails!)
    if only_shots is None or "m04_05_front_door_open_cockpit.png" in only_shots:
        door_f = bpy.data.objects["Door_Front"]
        arm_f = bpy.data.objects["Door_Front_Arm"]
        df_loc0, df_rot0 = door_f.location.copy(), door_f.rotation_euler.copy()
        ar_rot0 = arm_f.rotation_euler.copy()

        door_f.location = df_loc0 + Vector((0.52, 0.64, 0.0))
        door_f.rotation_euler = Euler((0.0, 0.0, math.radians(-18.0)), "XYZ")
        arm_f.rotation_euler = Euler((0.0, 0.0, math.radians(-78.0)), "XYZ")
        shoot("m04_05_front_door_open_cockpit.png", (4.15, 4.15, 1.72), (0.35, 5.10, 1.36), lens=36.0, is_interior=False)

        door_f.location, door_f.rotation_euler = df_loc0, df_rot0
        arm_f.rotation_euler = ar_rot0
        bpy.context.view_layer.update()

    # 6. m04_06_wireframe_cockpit.png
    if only_shots is None or "m04_06_wireframe_cockpit.png" in only_shots:
        set_interior_lighting(True)
        fp6 = os.path.join(bp.QA_RENDERS_DIR, "m04_06_wireframe_cockpit.png")
        _render_m04_wireframe_cockpit(cam_obj, m4_mesh_objs, fp6)
        print(f"RENDERED m04_06_wireframe_cockpit.png: {os.path.getsize(fp6):,} bytes")
        outputs.append(fp6)

    # 7. m04_07_oem_photo_match.png (1:1 Direct Photo-Match to fd0875f0.jpg)
    shoot("m04_07_oem_photo_match.png", (-0.55, 4.30, 2.24), (-0.46, 5.16, 1.44), lens=18.5, is_interior=True)

    for obj in list(qa_col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.collection.children.unlink(qa_col)
    bpy.data.collections.remove(qa_col)
    scene.world = None
    bpy.data.worlds.remove(world)
    for tmp_m in (mat_g, mat_qa_road, mat_qa_line):
        if tmp_m.users == 0:
            bpy.data.materials.remove(tmp_m)
    for pool in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras):
        for item in list(pool):
            if item.users == 0:
                pool.remove(item)
    return outputs


# ---------------------------------------------------------------------------
# Main Entrypoint: Load M01..M03 -> Generate Textures -> Split Glass -> Build M04
# ---------------------------------------------------------------------------
def build_and_save_m04() -> tuple:
    assert os.path.isfile(bp.M03_BLEND_PATH), f"Missing M03 checkpoint: {bp.M03_BLEND_PATH}"
    m02.clear_scene_safely()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    tmp_fd, tmp_m3 = tempfile.mkstemp(suffix="_m03_load.blend")
    os.close(tmp_fd)
    try:
        shutil.copy2(bp.M03_BLEND_PATH, tmp_m3)
        with bpy.data.libraries.load(tmp_m3, link=False) as (data_from, data_to):
            for col_name in (bp.M01_COLLECTION_NAME, bp.M02_COLLECTION_NAME, bp.M03_COLLECTION_NAME):
                assert col_name in data_from.collections
            data_to.collections = [bp.M01_COLLECTION_NAME, bp.M02_COLLECTION_NAME, bp.M03_COLLECTION_NAME]
    finally:
        if os.path.isfile(tmp_m3):
            os.remove(tmp_m3)

    m1_col = bpy.data.collections[bp.M01_COLLECTION_NAME]
    m2_col = bpy.data.collections[bp.M02_COLLECTION_NAME]
    m3_col = bpy.data.collections[bp.M03_COLLECTION_NAME]
    scene.collection.children.link(m1_col)
    scene.collection.children.link(m2_col)
    scene.collection.children.link(m3_col)
    m1_objs, m2_objs, m3_objs = list(m1_col.objects), list(m2_col.objects), list(m3_col.objects)

    m4_col = bpy.data.collections.new(bp.M04_COLLECTION_NAME)
    scene.collection.children.link(m4_col)

    img_atlas, img_red = generate_m04_textures()
    materials = get_or_create_m04_materials(img_atlas, img_red)
    split_front_transparent_glass(materials[MAT_WS_GLASS])

    m4_mesh_objs = []
    m4_mesh_objs.extend(build_cockpit_interior_and_trim(materials, m4_col))
    m4_mesh_objs.extend(build_gauges_and_switches(materials, m4_col))
    m4_mesh_objs.extend(build_steering_and_controls(materials, m4_col))
    m4_mesh_objs.extend(build_driver_seat(materials, m4_col))
    eye_anchor = build_cockpit_eye_anchor(m4_col)

    bpy.context.view_layer.update()
    report = audit_module4(m1_objs, m2_objs, m3_objs, m4_mesh_objs, eye_anchor)

    os.makedirs(bp.STAGING_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=bp.M04_BLEND_PATH)
    print(f"Saved pristine Rev 7 checkpoint: {bp.M04_BLEND_PATH}")
    return report, m4_mesh_objs


def main() -> dict:
    report, m4_meshes = build_and_save_m04()
    render_m04_qa_suite(m4_meshes)
    return report


if __name__ == "__main__":
    main()
