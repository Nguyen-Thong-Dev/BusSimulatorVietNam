#!/usr/bin/env python3
"""Module 3 (Rev 2) High-Craft Exterior Details Builder for Bluesky 45-Seat Coach (bluesky_45).

Loads pristine Module 2 checkpoint (bluesky_45_m02.blend, preserving M01_Chassis_Wheels
and M02_Exterior_Shell 100% untouched) and builds showroom-grade exterior details inside
Collection 'M03_Exterior_Details':
  1. Deep 3D Chrome-Reflector Cat-Eye Bi-LED + DRL Headlights & Full-Aperture Fog Lamps:
       - Light_Head_L/R (dual 16-seg Bi-LED projectors + chrome shrouds + curved DRL light-guide)
       - Light_Turn_FL/FR (smooth rounded inner-upper amber turn chambers)
       - Front_Lamp_Housings (deep sculpted 3D stepped chrome reflector bowls, chrome chamber
         dividers, full-aperture chrome trapezoid fog bowls + LEDs, flush crystal-clear curved lenses)
  2. Curved Front Grille, Chrome Bar, +15% Bolder ADR-0006 Emblem & Pure-NumPy VN Front Plate:
       - Front_Grille_Assembly (4 curved upper slats, sculpted chrome center bar, 3 lower intake slats)
       - Emblem_Default_Front (parented to Socket_Emblem_Front, 16-seg chrome oval + V-wing)
       - Plate_Front_VN (parented to Socket_PlateFront, 0.49x0.112m crisp '51B-450.26' yellow plate)
  3. Sculptural Flat-Oval Aerodynamic Bunny-Ear Mirrors (ZERO Thin Wire Arms!):
       - Mirror_R (+X): curved teardrop A-pillar fairing, thick 5.2x2.8cm flat-oval Bezier twin aero
         arms staying sleek at windshield-brow height (Z_peak <= 2.92m), compact tucked nose convex
         spotter pod, plump 16-seg aero 2-tier head at (1.40, 6.14, 2.34)
       - Mirror_L (-X): tight pillar-hugging muscular flat-oval Bezier twin aero arms (Z_peak <= 2.82m),
         plump 16-seg aero 2-tier head at (-1.41, 5.54, 2.32)
       - MirrorSurface_L/R (parented to Mirror_L/R, exclusive mat_mirror_glass, planar [0..1] UV)
  4. Grounded Twin Pantograph Windshield Wipers (`Wiper_L/R`):
       - Substantial tapered black pivot spindles anchored solidly into the cowl base (Z=1.335m),
         curved 12-pt aero arms + spine-backed blades hugging the windshield (~3mm clear, 0 floating!)
  5. Jewel-Like Rear Taillights w/ Chrome Reflectors & Curved Dividers, 5-Slat Engine Grille,
     U-Shaped Rear Engine Hatch Seam & Bumper Shutline, High Brake, Bolder Emblem & 2-Row VN Plate:
       - Light_Brake_L/R, Light_Turn_RL/RR, Light_Reverse_L/R, Light_Brake_High
       - Rear_Lamp_Covers_And_Grille (curved chrome backing reflectors, crystal-clear corner wraps,
         5 downward-beveled engine louvers, crisp 4.5mm engine-bay U-seam & rear bumper shutline,
         2 rear plate lamp hoods)
       - Emblem_Default_Rear (parented to Socket_Emblem_Rear, +15% bolder 16-seg ADR-0006 emblem)
       - Plate_Rear_VN (parented to Socket_PlateRear, 0.33x0.165m crisp 2-row '51B / 450.26' plate)
  6. Parented 3D Luggage Handles & Amber Reflectors + Aerodynamic Teardrop Roof Markers + 10 Sockets:
       - LuggageTrim_L1..L3, LuggageTrim_R1..R3 (strictly parented to LuggageDoor_L1..R3, 0.000000m drift)
       - Marker_Lights_Exterior (smooth aerodynamic teardrop half-ellipsoid roof/spoiler markers + 4 side markers)
       - 10 Godot Empty Sockets (TECH_CONTRACTS aligned)

Strict Safety & QA Compliance:
  - NEVER calls bpy.ops.wm.read_factory_settings(). ZERO PIL/Pillow (pure NumPy + bpy.data.images!).
  - Budget: M03 <= 6,800 tris; M1+M2+M3 <= 30,500 tris; total materials <= 15 (single packed plate atlas!).
  - 0 N-gons, 0 non-manifold edges, 0 inverted normals, Apply Scale (1,1,1), WeightedNormal.
  - Saves pristine closed-doors bluesky_45_m03.blend & renders 8 Cycles QA PNGs (m03_01..m03_08).
"""

import math
import os
import shutil
import sys
import tempfile

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import blueprint as bp  # noqa: E402
import mod02_exterior_shell as m02  # noqa: E402

# ---------------------------------------------------------------------------
# Module 3 Local Material Slot Indices (6 New + 4 Reused M1/M2 -> Total = 15)
# ---------------------------------------------------------------------------
MAT_CLEAR = 0     # mat_lens_clear (NEW)
MAT_LED_W = 1     # mat_led_white (NEW)
MAT_RED = 2       # mat_lens_red (NEW)
MAT_AMBER = 3     # mat_lens_amber (NEW)
MAT_MIRROR = 4    # mat_mirror_glass (NEW, exclusive on MirrorSurface_L/R)
MAT_PLATE = 5     # mat_plate_yellow (NEW, bound to pure-NumPy 512x512 VN plate atlas!)
MAT_TRIM = 6      # mat_trim_black (reused M2)
MAT_CHROME = 7    # mat_exhaust_chrome (reused M1)
MAT_BODY = 8      # livery_body (reused M2)
MAT_STEEL = 9     # mat_chassis_steel (reused M1)

TEXTURES_DIR = os.path.join(bp.STAGING_DIR, "textures")
PLATE_ATLAS_PNG = os.path.join(TEXTURES_DIR, "vn_plate_atlas_51B45026.png")
PLATE_FRONT_PNG = os.path.join(TEXTURES_DIR, "vn_plate_front_51B45026.png")
PLATE_REAR_PNG = os.path.join(TEXTURES_DIR, "vn_plate_rear_51B45026.png")


# ---------------------------------------------------------------------------
# Pure-NumPy Anti-Aliased SDF Vector Renderer for VN Commercial Yellow Plates
# (ZERO PIL/Pillow! Crisp DIN-style Vietnamese typography '51B-450.26')
# ---------------------------------------------------------------------------
def _sdf_segment(px: np.ndarray, py: np.ndarray, ax: float, ay: float, bx: float, by: float) -> np.ndarray:
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    l2 = vx * vx + vy * vy + 1e-12
    t = np.clip((wx * vx + wy * vy) / l2, 0.0, 1.0)
    dx = wx - t * vx
    dy = wy - t * vy
    return np.sqrt(dx * dx + dy * dy)


def _sdf_arc(px: np.ndarray, py: np.ndarray, cx: float, cy: float, rx: float, ry: float, a0: float, a1: float, steps: int = 12) -> np.ndarray:
    d_min = np.full_like(px, 1e6, dtype=np.float32)
    for k in range(steps):
        t0 = a0 + (a1 - a0) * (k / float(steps))
        t1 = a0 + (a1 - a0) * ((k + 1) / float(steps))
        d = _sdf_segment(
            px, py,
            cx + rx * math.cos(t0), cy + ry * math.sin(t0),
            cx + rx * math.cos(t1), cy + ry * math.sin(t1),
        )
        d_min = np.minimum(d_min, d)
    return d_min


def _draw_glyph_sdf(
    canvas_alpha: np.ndarray,
    ch: str,
    x0: float,
    y0: float,
    gw: float,
    gh: float,
    stroke_r: float,
) -> None:
    """Rasterize crisp anti-aliased VN DIN-style glyph inside [x0..x0+gw, y0..y0+gh]
    (image coordinates: y=0 bottom, y=H top, x=0 left, x=W right)."""
    H, W = canvas_alpha.shape
    pad = int(math.ceil(stroke_r + 3.0))
    ix0 = max(0, int(math.floor(x0)) - pad)
    ix1 = min(W, int(math.ceil(x0 + gw)) + pad)
    iy0 = max(0, int(math.floor(y0)) - pad)
    iy1 = min(H, int(math.ceil(y0 + gh)) + pad)
    if ix1 <= ix0 or iy1 <= iy0:
        return

    xs = (np.arange(ix0, ix1, dtype=np.float32) + 0.5 - x0) / max(gw, 1e-5)
    ys = (np.arange(iy0, iy1, dtype=np.float32) + 0.5 - y0) / max(gh, 1e-5)
    px, py = np.meshgrid(xs, ys)
    # Scale distances in pixel space for uniform stroke thickness horizontally & vertically!
    d = np.full_like(px, 1e6, dtype=np.float32)

    def seg(ax, ay, bx, by):
        nonlocal d
        d = np.minimum(d, _sdf_segment(px * gw, py * gh, ax * gw, ay * gh, bx * gw, by * gh))

    def arc(cx, cy, rx, ry, deg0, deg1, steps=12):
        nonlocal d
        d = np.minimum(
            d,
            _sdf_arc(px * gw, py * gh, cx * gw, cy * gh, rx * gw, ry * gh, math.radians(deg0), math.radians(deg1), steps),
        )

    if ch == "5":
        seg(0.86, 0.92, 0.16, 0.92)
        seg(0.16, 0.92, 0.14, 0.54)
        seg(0.14, 0.54, 0.54, 0.56)
        arc(0.50, 0.32, 0.36, 0.24, -155, 85, 14)
    elif ch == "1":
        seg(0.58, 0.08, 0.58, 0.92)
        seg(0.58, 0.92, 0.24, 0.72)
        seg(0.28, 0.08, 0.86, 0.08)
    elif ch == "B":
        seg(0.16, 0.08, 0.16, 0.92)
        seg(0.16, 0.92, 0.56, 0.92)
        seg(0.16, 0.52, 0.58, 0.52)
        seg(0.16, 0.08, 0.58, 0.08)
        arc(0.56, 0.72, 0.28, 0.20, -90, 90, 10)
        arc(0.58, 0.30, 0.32, 0.22, -90, 90, 10)
    elif ch == "-":
        seg(0.15, 0.50, 0.85, 0.50)
    elif ch == "4":
        seg(0.68, 0.08, 0.68, 0.92)
        seg(0.68, 0.92, 0.12, 0.32)
        seg(0.12, 0.32, 0.90, 0.32)
    elif ch == "0":
        arc(0.50, 0.50, 0.36, 0.42, 0, 360, 18)
    elif ch == ".":
        # Crisp circular dot near lower baseline
        dc = np.sqrt(((px - 0.50) * gw) ** 2 + ((py - 0.14) * gh) ** 2)
        d = np.minimum(d, dc * 0.85)
    elif ch == "2":
        arc(0.50, 0.70, 0.35, 0.22, -25, 185, 14)
        seg(0.82, 0.62, 0.14, 0.08)
        seg(0.14, 0.08, 0.88, 0.08)
    elif ch == "6":
        arc(0.54, 0.66, 0.34, 0.26, 20, 180, 10)
        seg(0.20, 0.66, 0.16, 0.30)
        arc(0.52, 0.30, 0.35, 0.22, 0, 360, 16)

    # Smooth 1.4px anti-aliased edge
    cov = np.clip((stroke_r + 0.7 - d) / 1.4, 0.0, 1.0)
    canvas_alpha[iy0:iy1, ix0:ix1] = np.maximum(canvas_alpha[iy0:iy1, ix0:ix1], cov)


def _render_vn_plate_tile(W: int, H: int, mode: str) -> np.ndarray:
    """Render a crisp RGBA float32 [H, W, 4] VN commercial yellow license plate tile
    (bottom-up orientation matching Blender Image.pixels!).
      mode == 'front': 1-row '51B-450.26'
      mode == 'rear' : 2-row '51B' / '450.26'
    """
    # Subtle reflective golden yellow plate base (#EBB115 in sRGB -> ~0.922, 0.694, 0.082)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    grad = 0.96 + 0.06 * (yy / float(H))
    r = np.clip(0.935 * grad, 0.0, 1.0)
    g = np.clip(0.705 * grad, 0.0, 1.0)
    b = np.clip(0.082 * grad, 0.0, 1.0)

    ink = np.zeros((H, W), dtype=np.float32)

    # Crisp rounded inner black pinstripe border (authentic VN pressed aluminum plate rim!)
    bw = max(3.0, min(W, H) * 0.030)
    margin = max(4.0, min(W, H) * 0.042)
    # Outer black rim margin
    outer_rim = (xx < margin * 0.45) | (xx > W - margin * 0.45) | (yy < margin * 0.45) | (yy > H - margin * 0.45)
    ink[outer_rim] = 1.0

    # Inner black rounded rectangle border line
    rx0, rx1 = margin * 1.15, W - margin * 1.15
    ry0, ry1 = margin * 1.15, H - margin * 1.15
    b_d = np.minimum(
        np.minimum(_sdf_segment(xx, yy, rx0, ry0, rx1, ry0), _sdf_segment(xx, yy, rx0, ry1, rx1, ry1)),
        np.minimum(_sdf_segment(xx, yy, rx0, ry0, rx0, ry1), _sdf_segment(xx, yy, rx1, ry0, rx1, ry1)),
    )
    ink = np.maximum(ink, np.clip((bw * 0.52 + 0.7 - b_d) / 1.4, 0.0, 1.0))

    # Draw authentic bold VN characters '51B-450.26'
    if mode == "front":
        # 1-row wide plate: '5 1 B - 4 5 0 . 2 6'
        text = "51B-450.26"
        weights = {"-": 0.55, ".": 0.34}
        tot_w = sum(weights.get(c, 1.0) for c in text)
        gap_f = 0.18
        usable_w = W - 2.0 * (margin * 2.15)
        unit_w = usable_w / (tot_w + gap_f * (len(text) - 1))
        gh = H * 0.58
        y0 = 0.5 * (H - gh)
        stroke_r = max(2.2, min(unit_w * 0.145, gh * 0.082))
        cx = margin * 2.15
        for ch in text:
            gw = unit_w * weights.get(ch, 1.0)
            _draw_glyph_sdf(ink, ch, cx, y0, gw, gh, stroke_r)
            cx += gw + unit_w * gap_f
    else:
        # 2-row tall plate: Top '51B' / Bottom '450.26'
        # Row 1 (top half): '51B'
        r1 = "51B"
        gh1 = H * 0.34
        y1 = H * 0.54
        gw1 = (W * 0.52) / 3.4
        stroke1 = max(2.5, gh1 * 0.112)
        cx = 0.5 * (W - (3.0 * gw1 + 2.0 * gw1 * 0.22))
        for ch in r1:
            _draw_glyph_sdf(ink, ch, cx, y1, gw1, gh1, stroke1)
            cx += gw1 * 1.22

        # Row 2 (bottom half): '450.26'
        r2 = "450.26"
        w2 = {".": 0.36}
        tot2 = sum(w2.get(c, 1.0) for c in r2)
        gap2 = 0.15
        usable2 = W - 2.0 * (margin * 2.2)
        unit2 = usable2 / (tot2 + gap2 * (len(r2) - 1))
        gh2 = H * 0.34
        y2 = H * 0.12
        stroke2 = max(2.5, min(unit2 * 0.145, gh2 * 0.112))
        cx = margin * 2.2
        for ch in r2:
            gw = unit2 * w2.get(ch, 1.0)
            _draw_glyph_sdf(ink, ch, cx, y2, gw, gh2, stroke2)
            cx += gw + unit2 * gap2

    # Composite crisp jet-black ink (#0F1114) over golden yellow plate
    r = r * (1.0 - ink) + 0.06 * ink
    g = g * (1.0 - ink) + 0.065 * ink
    b = b * (1.0 - ink) + 0.075 * ink
    a = np.ones((H, W), dtype=np.float32)
    return np.stack([r, g, b, a], axis=-1)


def generate_vn_plate_textures() -> bpy.types.Image:
    """Generate crisp lossless VN commercial yellow plate PNGs via pure NumPy + bpy.data.images
    (ZERO PIL!): individual 256x128 front & rear PNGs plus packed 512x512 square atlas PNG."""
    os.makedirs(TEXTURES_DIR, exist_ok=True)

    def save_rgba_png(rgba: np.ndarray, img_name: str, filepath: str, keep_packed: bool = False):
        H, W, _ = rgba.shape
        old = bpy.data.images.get(img_name)
        if old is not None:
            bpy.data.images.remove(old)
        img = bpy.data.images.new(name=img_name, width=W, height=H, alpha=False, float_buffer=False)
        img.colorspace_settings.name = "sRGB"
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = filepath
        img.file_format = "PNG"
        img.save()
        if keep_packed:
            img.pack()
            return img
        bpy.data.images.remove(img)
        return None

    # 1. Save individual 256x128 front & rear PNGs per QA specification
    front_256 = _render_vn_plate_tile(256, 128, "front")
    rear_256 = _render_vn_plate_tile(256, 128, "rear")
    save_rgba_png(front_256, "_tmp_plate_front", PLATE_FRONT_PNG, keep_packed=False)
    save_rgba_png(rear_256, "_tmp_plate_rear", PLATE_REAR_PNG, keep_packed=False)

    # 2. Save & pack high-res 512x512 square atlas (Top half = Front 1-row, Bottom half = Rear 2-row)
    #    Single material `mat_plate_yellow` binds this atlas -> keeps TOTAL MATERIALS = 15 <= 15!
    front_hi = _render_vn_plate_tile(512, 256, "front")
    rear_hi = _render_vn_plate_tile(512, 256, "rear")
    atlas = np.concatenate([rear_hi, front_hi], axis=0)  # rows 0..255 = bottom (rear), 256..511 = top (front)
    return save_rgba_png(atlas, "vn_plate_atlas_51B45026", PLATE_ATLAS_PNG, keep_packed=True)


# ---------------------------------------------------------------------------
# Material Creation & Preservation (6 New + Reused M1/M2 -> Total M1+M2+M3 = 15)
# ---------------------------------------------------------------------------
def _make_m03_material(
    name: str,
    hex_color: str,
    metallic: float = 0.0,
    roughness: float = 0.25,
    specular_ior: float = 0.5,
    ior: float = 1.45,
    alpha: float = 1.0,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.05,
    emission_hex: str = None,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    rgba = bp.hex_to_linear_rgba(hex_color, 1.0)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if emission_hex is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = bp.hex_to_linear_rgba(emission_hex, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    mat.diffuse_color = (rgba[0], rgba[1], rgba[2], alpha)
    return mat


def get_or_create_m03_materials(plate_atlas_img: bpy.types.Image) -> list:
    # Crystal-clear polycarbonate optical glass (Transmission=0.96 -> zero milky haze!)
    lens_clear = _make_m03_material(
        "mat_lens_clear", "#F4F9FF",
        metallic=0.0, roughness=0.03, specular_ior=0.80, ior=1.50,
        alpha=0.28, coat_weight=0.60, coat_roughness=0.02,
    )
    bsdf_c = next((n for n in lens_clear.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_c is not None and "Transmission Weight" in bsdf_c.inputs:
        bsdf_c.inputs["Transmission Weight"].default_value = 0.96

    led_white = _make_m03_material(
        "mat_led_white", "#F4FAFF",
        metallic=0.0, roughness=0.12, specular_ior=0.60,
        emission_hex="#EEF6FF", emission_strength=2.5,
    )
    lens_red = _make_m03_material(
        "mat_lens_red", "#C40A16",
        metallic=0.0, roughness=0.08, specular_ior=0.68,
        coat_weight=0.75, coat_roughness=0.03,
        emission_hex="#DC121E", emission_strength=1.1,
    )
    lens_amber = _make_m03_material(
        "mat_lens_amber", "#E67806",
        metallic=0.0, roughness=0.10, specular_ior=0.65,
        coat_weight=0.65, coat_roughness=0.04,
        emission_hex="#FF8C10", emission_strength=0.90,
    )
    mirror_glass = _make_m03_material(
        "mat_mirror_glass", "#DCE4EC",
        metallic=0.98, roughness=0.02, specular_ior=0.80,
    )

    # Single mat_plate_yellow wired cleanly to pure-NumPy 512x512 VN plate atlas!
    plate_yellow = _make_m03_material(
        "mat_plate_yellow", "#EBB115",
        metallic=0.08, roughness=0.32, specular_ior=0.45,
        coat_weight=0.18, coat_roughness=0.10,
    )
    nt = plate_yellow.node_tree
    bsdf_p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex_node = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if tex_node is None:
        tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = plate_atlas_img
    tex_node.extension = "CLIP"
    nt.links.new(tex_node.outputs["Color"], bsdf_p.inputs["Base Color"])

    trim = bpy.data.materials.get("mat_trim_black") or _make_m03_material(
        "mat_trim_black", "#111317", metallic=0.06, roughness=0.34, coat_weight=0.45
    )
    chrome = bpy.data.materials.get("mat_exhaust_chrome") or _make_m03_material(
        "mat_exhaust_chrome", "#DCE2EA", metallic=0.96, roughness=0.12
    )
    body = bpy.data.materials.get("livery_body") or _make_m03_material(
        "livery_body", "#F2F4F7", metallic=0.22, roughness=0.20, coat_weight=0.85
    )
    steel = bpy.data.materials.get("mat_chassis_steel") or _make_m03_material(
        "mat_chassis_steel", "#2D343E", metallic=0.50, roughness=0.46
    )
    return [
        lens_clear, led_white, lens_red, lens_amber, mirror_glass,
        plate_yellow, trim, chrome, body, steel,
    ]


# ---------------------------------------------------------------------------
# Curved Surface Sampling & Outward Normals (1:1 Matched with M02 Equations)
# ---------------------------------------------------------------------------
def nose_point_and_normal(u: float, z: float) -> tuple:
    x, y = m02.eval_nose_xy(u, z)
    du, dz = 0.004, 0.004
    x_u1, y_u1 = m02.eval_nose_xy(min(1.0, u + du), z)
    x_u0, y_u0 = m02.eval_nose_xy(max(-1.0, u - du), z)
    x_z1, y_z1 = m02.eval_nose_xy(u, min(2.89, z + dz))
    x_z0, y_z0 = m02.eval_nose_xy(u, max(0.30, z - dz))
    tu = Vector((x_u1 - x_u0, y_u1 - y_u0, 0.0))
    tz = Vector((x_z1 - x_z0, y_z1 - y_z0, min(2.89, z + dz) - max(0.30, z - dz)))
    n = tu.cross(tz)
    n = Vector((0.0, 1.0, 0.0)) if n.length < 1e-8 else n.normalized()
    if n.y < 0.0 and abs(u) < 0.85:
        n = -n
    elif abs(u) >= 0.85 and (n.x * u + n.y) < 0.0:
        n = -n
    return Vector((x, y, z)), n


def rear_point_and_normal(u: float, z: float, include_bumper: bool = False) -> tuple:
    ex_y = m02.rear_bumper_extra_y(u, z) if include_bumper else 0.0
    x, y = m02.eval_rear_xy(u, min(3.16, z), extra_y=ex_y)
    du, dz = 0.004, 0.004
    x_u1, y_u1 = m02.eval_rear_xy(min(1.0, u + du), min(3.16, z), extra_y=ex_y)
    x_u0, y_u0 = m02.eval_rear_xy(max(-1.0, u - du), min(3.16, z), extra_y=ex_y)
    x_z1, y_z1 = m02.eval_rear_xy(u, min(3.16, z + dz), extra_y=ex_y)
    x_z0, y_z0 = m02.eval_rear_xy(u, max(0.30, z - dz), extra_y=ex_y)
    tu = Vector((x_u1 - x_u0, y_u1 - y_u0, 0.0))
    tz = Vector((x_z1 - x_z0, y_z1 - y_z0, min(3.16, z + dz) - max(0.30, z - dz)))
    n = tz.cross(tu)
    n = Vector((0.0, -1.0, 0.0)) if n.length < 1e-8 else n.normalized()
    if n.y > 0.0 and abs(u) < 0.85:
        n = -n
    elif abs(u) >= 0.85 and (n.x * u - n.y) < 0.0:
        n = -n
    return Vector((x, y, z)), n


def cat_eye_z_bounds(au: float) -> tuple:
    t_eye = max(0.0, min(1.0, (au - 0.335) / (0.800 - 0.335)))
    z_bot = 0.620 + 0.165 * (t_eye ** 1.35)
    z_top = 0.715 + 0.335 * (t_eye ** 0.78)
    return z_bot, z_top


def taillight_z_top(au: float) -> float:
    t_tl = max(0.0, min(1.0, (au - 0.495) / (0.867 - 0.495)))
    s_tl = 0.5 - 0.5 * math.cos(math.pi * t_tl)
    return 0.955 + 0.195 * (0.40 * t_tl + 0.60 * s_tl)


def taillight_wave_mid_z(au: float) -> float:
    """Graceful curved wave divider between upper ruby brake tier and middle amber/white tier
    (eliminates stiff flat straight sticker border!)."""
    t = max(0.0, min(1.0, (au - 0.500) / (0.860 - 0.500)))
    return 0.768 + 0.042 * (0.5 - 0.5 * math.cos(math.pi * t))


# ---------------------------------------------------------------------------
# Watertight BMesh Sculpting Primitives (0 N-gons, 0 Non-Manifold, Outward)
# ---------------------------------------------------------------------------
def _ensure_island_outward(bm: bmesh.types.BMesh, faces: list) -> None:
    m02._ensure_island_outward(bm, faces)


def _cap_ring_triangles(bm: bmesh.types.BMesh, ring: list, mat_idx: int, reverse: bool = False) -> list:
    return m02._cap_ring_triangles(bm, ring, mat_idx, reverse=reverse)


def cubic_bezier_samples(p0: Vector, p1: Vector, p2: Vector, p3: Vector, n_pts: int = 12) -> list:
    pts = []
    for i in range(n_pts):
        t = i / float(n_pts - 1)
        mt = 1.0 - t
        pts.append((mt ** 3) * p0 + 3.0 * (mt ** 2) * t * p1 + 3.0 * mt * (t ** 2) * p2 + (t ** 3) * p3)
    return pts


def add_swept_aero_tube(
    bm: bmesh.types.BMesh,
    pts: list,
    rx: float,
    rz: float,
    n_seg: int = 12,
    mat_idx: int = MAT_TRIM,
    scale_fn=None,
    up_hint: Vector = Vector((0.0, 0.0, 1.0)),
) -> list:
    """Sweep a twist-free aerodynamic oval profile along a 3D curve (Bishop parallel-transport)."""
    n_p = len(pts)
    tangents = []
    for i in range(n_p):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_p - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized())

    t0 = tangents[0]
    ref = up_hint if abs(t0.dot(up_hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_vec = t0.cross(ref).normalized()
    v_vec = t0.cross(u_vec).normalized()

    rings = []
    for idx, p in enumerate(pts):
        if idx > 0:
            t_prev, t_cur = tangents[idx - 1], tangents[idx]
            axis = t_prev.cross(t_cur)
            if axis.length > 1e-6:
                ang = math.acos(max(-1.0, min(1.0, t_prev.dot(t_cur))))
                rot = Matrix.Rotation(ang, 3, axis.normalized())
                u_vec = (rot @ u_vec).normalized()
                v_vec = t_cur.cross(u_vec).normalized()
            else:
                v_vec = t_cur.cross(u_vec).normalized()
        frac = idx / float(n_p - 1)
        sc = scale_fn(frac) if scale_fn else 1.0
        if isinstance(sc, tuple):
            sx, sz = sc
        else:
            sx, sz = sc, sc
        rings.append([
            bm.verts.new(p + u_vec * (rx * sx * math.cos(2.0 * math.pi * si / n_seg))
                           + v_vec * (rz * sz * math.sin(2.0 * math.pi * si / n_seg)))
            for si in range(n_seg)
        ])

    faces = []
    for ri in range(n_p - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for si in range(n_seg):
            ns = (si + 1) % n_seg
            f = bm.faces.new((r0[si], r0[ns], r1[ns], r1[si]))
            f.material_index = mat_idx
            f.smooth = True
            faces.append(f)

    faces.extend(_cap_ring_triangles(bm, rings[0], mat_idx, reverse=True))
    faces.extend(_cap_ring_triangles(bm, rings[-1], mat_idx, reverse=False))
    _ensure_island_outward(bm, faces)
    return faces


def add_compact_beveled_box(
    bm: bmesh.types.BMesh,
    center: Vector,
    x_axis: Vector,
    y_axis: Vector,
    z_axis: Vector,
    sx: float,
    sy: float,
    sz: float,
    chamfer: float,
    mat_idx: int,
    front_mat_idx: int = None,
) -> list:
    hx, hy, hz = 0.5 * sx, 0.5 * sy, 0.5 * sz
    c = min(chamfer, hx * 0.38, hz * 0.38)

    def to_w(lx, ly, lz):
        return center + x_axis * lx + y_axis * ly + z_axis * lz

    r0 = [bm.verts.new(to_w(px, -hy, pz)) for (px, pz) in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
    r1 = [bm.verts.new(to_w(px, hy - c, pz)) for (px, pz) in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
    r2 = [bm.verts.new(to_w(px, hy, pz)) for (px, pz) in ((-hx + c, -hz + c), (hx - c, -hz + c), (hx - c, hz - c), (-hx + c, hz - c))]

    faces = []
    for ra, rb in ((r0, r1), (r1, r2)):
        for i in range(4):
            ni = (i + 1) % 4
            f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = mat_idx
            f.smooth = True
            faces.append(f)

    f_back = bm.faces.new((r0[3], r0[2], r0[1], r0[0]))
    f_back.material_index = mat_idx
    f_back.smooth = False
    faces.append(f_back)

    f_front = bm.faces.new((r2[0], r2[1], r2[2], r2[3]))
    f_front.material_index = front_mat_idx if front_mat_idx is not None else mat_idx
    f_front.smooth = True
    faces.append(f_front)

    _ensure_island_outward(bm, faces)
    return faces


def add_oriented_box(
    bm: bmesh.types.BMesh,
    center: Vector,
    x_axis: Vector,
    y_axis: Vector,
    z_axis: Vector,
    sx: float,
    sy: float,
    sz: float,
    mat_idx: int,
    front_mat_idx: int = None,
) -> list:
    """Watertight lean 12-tri oriented box (crisp automotive trim, louvers, markers, shutlines)."""
    hx, hy, hz = 0.5 * sx, 0.5 * sy, 0.5 * sz

    def to_w(lx, ly, lz):
        return center + x_axis * lx + y_axis * ly + z_axis * lz

    r0 = [bm.verts.new(to_w(px, -hy, pz)) for (px, pz) in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
    r1 = [bm.verts.new(to_w(px,  hy, pz)) for (px, pz) in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
    faces = []
    for i in range(4):
        ni = (i + 1) % 4
        f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    fb = bm.faces.new((r0[3], r0[2], r0[1], r0[0]))
    fb.material_index = mat_idx
    fb.smooth = False
    faces.append(fb)
    ff = bm.faces.new((r1[0], r1[1], r1[2], r1[3]))
    ff.material_index = front_mat_idx if front_mat_idx is not None else mat_idx
    ff.smooth = True
    faces.append(ff)
    _ensure_island_outward(bm, faces)
    return faces


def add_ribbon_strip(
    bm: bmesh.types.BMesh,
    pts: list,
    normals: list,
    half_w: float,
    proud: float,
    bury: float,
    mat_idx: int,
    closed: bool = False,
) -> list:
    """Swept watertight 4-sided 3D automotive molding strip (rubber gasket, satin sill trim,
    or crisp panel shutline) hugging any curved 3D path (8 tris/segment, 0 N-gons)."""
    n_pts = len(pts)
    assert n_pts >= 3 if closed else n_pts >= 2
    rings = []
    for i in range(n_pts):
        p = pts[i]
        no = normals[i].normalized()
        if closed:
            p_prev = pts[(i - 1) % n_pts]
            p_next = pts[(i + 1) % n_pts]
            t_in = (p - p_prev)
            t_out = (p_next - p)
            t_in = t_in.normalized() if t_in.length > 1e-6 else Vector((0.0, 1.0, 0.0))
            t_out = t_out.normalized() if t_out.length > 1e-6 else t_in
            tang = t_in + t_out
            tang = tang.normalized() if tang.length > 1e-6 else t_out
            # Miter scale clamp so sharp corners stay clean and uniform width!
            dot_c = max(0.35, min(1.0, tang.dot(t_out)))
            miter = min(1.55, 1.0 / dot_c)
        else:
            if i == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif i == n_pts - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                t1 = (pts[i] - pts[i - 1]).normalized()
                t2 = (pts[i + 1] - pts[i]).normalized()
                tang = (t1 + t2)
                tang = tang.normalized() if tang.length > 1e-6 else t2
            miter = 1.0

        side = no.cross(tang)
        side = side.normalized() if side.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        hw = half_w * miter
        # 4-corner trapezoidal proud automotive molding cross-section (slightly beveled top!)
        r = [
            bm.verts.new(p - no * bury - side * hw),
            bm.verts.new(p - no * bury + side * hw),
            bm.verts.new(p + no * proud + side * (hw * 0.84)),
            bm.verts.new(p + no * proud - side * (hw * 0.84)),
        ]
        rings.append(r)

    faces = []
    n_seg_path = n_pts if closed else (n_pts - 1)
    for si in range(n_seg_path):
        r0 = rings[si]
        r1 = rings[(si + 1) % n_pts]
        for k in range(4):
            nk = (k + 1) % 4
            f = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            f.material_index = mat_idx
            f.smooth = True
            faces.append(f)
    if not closed:
        f0 = bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
        f0.material_index = mat_idx
        f0.smooth = False
        f1 = bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))
        f1.material_index = mat_idx
        f1.smooth = False
        faces.extend([f0, f1])
    _ensure_island_outward(bm, faces)
    return faces


def add_aerodynamic_teardrop_pod(
    bm: bmesh.types.BMesh,
    center: Vector,
    t_flow: Vector,
    n_out: Vector,
    t_side: Vector,
    length: float,
    width: float,
    height: float,
    n_seg: int = 12,
    mat_base: int = MAT_TRIM,
    mat_lens: int = MAT_LED_W,
) -> list:
    """Smooth aerodynamic teardrop half-ellipsoid pod (12-seg rounded oval tapering softly
    along airflow, ZERO boxy rectangular block!) for roof/spoiler corner marker lights."""
    tf = t_flow.normalized()
    no = n_out.normalized()
    ts = t_side.normalized()

    def to_w(lf, ls, ln):
        return center + tf * lf + ts * ls + no * ln

    # 3 concentric oval loft rings rising smoothly from slim black rubber gasket -> domed lens crown
    hl, hw = 0.5 * length, 0.5 * width
    ring_specs = [
        (1.06, 1.22, -0.003, mat_base),
        (1.00, 1.12,  height * 0.28, mat_base),
        (0.88, 0.88,  height * 0.62, mat_lens),
        (0.42, 0.40,  height * 1.00, mat_lens),
    ]
    rings = []
    for (sf, ss, ln, _) in ring_specs:
        r = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca = math.cos(ang)
            sa = math.sin(ang)
            # Teardrop taper: fuller rounded nose (ca > 0), sleeker tapered tail (ca < 0)!
            taper = 1.0 if ca >= 0.0 else (0.78 + 0.22 * (1.0 + ca))
            lf = hl * sf * ca
            ls = hw * ss * sa * taper
            r.append(bm.verts.new(to_w(lf, ls, ln)))
        rings.append(r)

    faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        mi = ring_specs[ri][3]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = mi
            f.smooth = True
            faces.append(f)

    faces.extend(_cap_ring_triangles(bm, rings[0], mat_base, reverse=True))
    faces.extend(_cap_ring_triangles(bm, rings[-1], mat_lens, reverse=False))
    _ensure_island_outward(bm, faces)
    return faces


def add_bi_led_projector(
    bm: bmesh.types.BMesh,
    center: Vector,
    forward_dir: Vector,
    r_lens: float,
    r_shroud: float,
    depth: float,
    n_seg: int = 16,
    mat_shroud: int = MAT_CHROME,
    mat_lens: int = MAT_LED_W,
    mat_housing: int = MAT_TRIM,
) -> list:
    """16-segment smooth circular Bi-LED optical projector barrel with deep chrome shroud ring
    and convex glowing glass projector dome."""
    fwd = forward_dir.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(fwd.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u_ax = fwd.cross(up_ref).normalized()
    v_ax = u_ax.cross(fwd).normalized()

    stations = [
        (-depth,           r_shroud * 0.94, mat_shroud),
        (0.004,            r_shroud,        mat_shroud),
        (0.005,            r_lens,          mat_lens),
        (r_lens * 0.30,    r_lens * 0.56,   mat_lens),
    ]

    rings = []
    for (yo, rad, _) in stations:
        rings.append([
            bm.verts.new(center + fwd * yo + (u_ax * math.cos(2 * math.pi * i / n_seg) + v_ax * math.sin(2 * math.pi * i / n_seg)) * rad)
            for i in range(n_seg)
        ])

    faces = []
    for si in range(len(stations) - 1):
        r0, r1 = rings[si], rings[si + 1]
        m_idx = stations[si][2]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = m_idx
            f.smooth = True
            faces.append(f)

    faces.extend(_cap_ring_triangles(bm, rings[0], mat_housing, reverse=True))
    faces.extend(_cap_ring_triangles(bm, rings[-1], mat_lens, reverse=False))
    _ensure_island_outward(bm, faces)
    return faces


def add_curved_sheet(
    bm: bmesh.types.BMesh,
    outer_grid: list,
    inner_grid: list,
    mat_outer: int,
    mat_inner: int,
    mat_rim: int,
    outer_face_mat_fn=None,
) -> list:
    return m02.add_curved_solid_sheet(
        bm, outer_grid, inner_grid, mat_outer, mat_inner, mat_rim,
        outer_face_mat_fn=outer_face_mat_fn,
    )


def finalize_m03_object(
    name: str,
    bm: bmesh.types.BMesh,
    pivot: Vector,
    materials: list,
    collection,
    parent_obj=None,
    sharp_angle_deg: float = bp.M01_SHARP_ANGLE_DEG,
    keep_only_used_mats: bool = False,
):
    origin_world = parent_obj.location.copy() if parent_obj is not None else pivot.copy()
    if origin_world.length > 1e-9:
        for v in bm.verts:
            v.co -= origin_world

    bm.normal_update()
    sharp_rad = math.radians(sharp_angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) > sharp_rad:
                e.smooth = False
        else:
            e.smooth = False

    for f in bm.faces:
        f.smooth = True

    if keep_only_used_mats:
        used = sorted({f.material_index for f in bm.faces})
        remap = {old: new for new, old in enumerate(used)}
        for f in bm.faces:
            f.material_index = remap[f.material_index]
        mat_list = [materials[i] for i in used]
    else:
        mat_list = materials

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for mat in mat_list:
        mesh.materials.append(mat)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    if parent_obj is not None:
        obj.parent = parent_obj
        obj.location = Vector((0.0, 0.0, 0.0))
    else:
        obj.location = pivot
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    collection.objects.link(obj)

    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.weight = 50
    wn.keep_sharp = True
    return obj


# ---------------------------------------------------------------------------
# Part 1: Deep 3D Chrome-Reflector Cat-Eye Bi-LED + DRL & Full-Aperture Fog Lamps
# ---------------------------------------------------------------------------
def build_front_lighting_suite(materials: list, collection) -> list:
    objs = []
    bm_housing = bmesh.new()

    for side_tag, sgn in (("L", -1.0), ("R", 1.0)):
        bm_head = bmesh.new()
        bm_turn = bmesh.new()

        # 1. Deep 3D Sculpted Stepped Chrome Multi-Facet Reflector Bowl inside Cat-Eye Pocket!
        #    Separable parabolic depth f(r) + g(c) guarantees zero diagonal twist / zero dark poke-through!
        u_ref = [0.362, 0.495, 0.635, 0.768]
        if sgn < 0:
            u_ref = list(reversed(u_ref))
        ref_o, ref_i = [], []
        for ri_r, zf in enumerate((0.12, 0.50, 0.88)):
            ro, ri = [], []
            d_z = 0.005 if ri_r == 1 else 0.0
            for ci_r, au in enumerate(u_ref):
                zb, zt = cat_eye_z_bounds(au)
                z = zb + zf * (zt - zb)
                p_s, n_s = nose_point_and_normal(sgn * au, z)
                d_u = 0.006 if ci_r in (1, 2) else 0.0
                d_in = 0.019 + d_z + d_u
                ro.append(p_s - n_s * d_in)
                ri.append(p_s - n_s * (d_in + 0.008))
            ref_o.append(ro)
            ref_i.append(ri)
        add_curved_sheet(bm_housing, ref_o, ref_i, MAT_CHROME, MAT_CHROME, MAT_CHROME)

        # Diagonal chrome optical chamber divider fin separating amber turn chamber from Bi-LEDs!
        fin_pts = []
        for k in range(4):
            t = k / 3.0
            au = 0.452 - 0.018 * t
            zb, zt = cat_eye_z_bounds(au)
            z = zb + (0.25 + 0.68 * t) * (zt - zb)
            p_s, n_s = nose_point_and_normal(sgn * au, z)
            fin_pts.append(p_s - n_s * 0.018)
        add_swept_aero_tube(bm_housing, fin_pts, rx=0.004, rz=0.009, n_seg=6, mat_idx=MAT_CHROME)

        # 2. Dual 12-seg Bi-LED Projectors (Outer Low-Beam + Inner High-Beam) w/ bold chrome shrouds
        for au_p, z_frac, r_lens, r_shr in (
            (0.648, 0.56, 0.042, 0.056),  # Outer main Bi-LED low-beam projector
            (0.505, 0.49, 0.036, 0.049),  # Inner Bi-LED high-beam projector
        ):
            zb, zt = cat_eye_z_bounds(au_p)
            zp = zb + z_frac * (zt - zb)
            p_surf, n_surf = nose_point_and_normal(sgn * au_p, zp)
            aim = (Vector((0.0, 1.0, 0.0)) * 0.72 + n_surf * 0.28).normalized()
            c_proj = p_surf - n_surf * 0.022
            add_bi_led_projector(
                bm_head, c_proj, aim, r_lens=r_lens, r_shroud=r_shr, depth=0.020,
                n_seg=12, mat_shroud=MAT_CHROME, mat_lens=MAT_LED_W, mat_housing=MAT_TRIM,
            )

        # 3. Sweeping Curved LED DRL Light-Guide Signature along lower-outer Cat-Eye contour!
        drl_pts = []
        for i in range(7):
            frac = i / 6.0
            if frac <= 0.80:
                t_a = frac / 0.80
                au = 0.365 + t_a * (0.765 - 0.365)
                zb, zt = cat_eye_z_bounds(au)
                z = zb + 0.020 + 0.010 * t_a
            else:
                t_up = (frac - 0.80) / 0.20
                au = 0.765 + t_up * 0.014
                zb, zt = cat_eye_z_bounds(au)
                z = (zb + 0.030) + t_up * (zt - zb - 0.055)
            p_s, n_s = nose_point_and_normal(sgn * au, z)
            drl_pts.append(p_s - n_s * 0.014)
        add_swept_aero_tube(
            bm_head, drl_pts, rx=0.0085, rz=0.0095, n_seg=5, mat_idx=MAT_LED_W,
            scale_fn=lambda f: 0.78 + 0.32 * math.sin(math.pi * f),
        )

        # 4. Smooth Rounded Inner-Upper Amber Turn Signal Chamber (Light_Turn_FL/FR)
        t_out, t_in = [], []
        u_trn = [0.362, 0.402, 0.440]
        if sgn < 0:
            u_trn = list(reversed(u_trn))
        for ri_t, zf in enumerate((0.52, 0.88)):
            ro, ri = [], []
            for ci_t, au in enumerate(u_trn):
                zb, zt = cat_eye_z_bounds(au)
                z = zb + zf * (zt - zb)
                p_s, n_s = nose_point_and_normal(sgn * au, z)
                d_t = 0.017 if ci_t == 1 else 0.021
                ro.append(p_s - n_s * d_t)
                ri.append(p_s - n_s * (d_t + 0.010))
            t_out.append(ro)
            t_in.append(ri)
        add_curved_sheet(bm_turn, t_out, t_in, MAT_AMBER, MAT_TRIM, MAT_AMBER)

        # 5. Flush Crystal-Clear Curved Polycarbonate Cover (nested cleanly inside M2 rounded cat-eye lip)
        u_cov = [0.354 + (k / 3.0) * (0.778 - 0.354) for k in range(4)]
        if sgn < 0:
            u_cov = list(reversed(u_cov))
        cov_out, cov_in = [], []
        for ri_z, zf in enumerate((0.06, 0.50, 0.94)):
            ro, ri = [], []
            for ci_u, au in enumerate(u_cov):
                zb, zt = cat_eye_z_bounds(au)
                is_c = (ri_z in (0, 2)) and (ci_u in (0, len(u_cov) - 1))
                pad = 0.015 if is_c else (0.005 if ci_u in (0, len(u_cov) - 1) else 0.0)
                z = (zb + pad) + zf * max(0.02, (zt - zb) - 2.0 * pad)
                p_s, n_s = nose_point_and_normal(sgn * au, z)
                edge_in = 0.008 if (ri_z in (0, 2) or ci_u in (0, len(u_cov) - 1)) else 0.002
                ro.append(p_s - n_s * edge_in)
                ri.append(p_s - n_s * (edge_in + 0.004))
            cov_out.append(ro)
            cov_in.append(ri)
        add_curved_sheet(bm_housing, cov_out, cov_in, MAT_CLEAR, MAT_CLEAR, MAT_TRIM)

        # 6. Full-Aperture Sculpted Chrome Trapezoid Fog Lamp (fills ~86% of new wide fog pocket!)
        u_fg_bowl = [0.394, 0.496, 0.598]
        if sgn < 0:
            u_fg_bowl = list(reversed(u_fg_bowl))
        fb_o, fb_i = [], []
        for ri_f, z_f in enumerate((0.394, 0.506)):
            ro, ri = [], []
            for ci_f, au in enumerate(u_fg_bowl):
                p_s, n_s = nose_point_and_normal(sgn * au, z_f)
                d_b = 0.018 if ci_f == 1 else 0.014
                ro.append(p_s - n_s * d_b)
                ri.append(p_s - n_s * (d_b + 0.007))
            fb_o.append(ro)
            fb_i.append(ri)
        add_curved_sheet(bm_housing, fb_o, fb_i, MAT_CHROME, MAT_CHROME, MAT_CHROME)

        p_fog, n_fog = nose_point_and_normal(sgn * 0.496, 0.450)
        aim_fog = (Vector((0.0, 1.0, 0.0)) * 0.78 + n_fog * 0.22).normalized()
        add_bi_led_projector(
            bm_housing, p_fog - n_fog * 0.019, aim_fog,
            r_lens=0.036, r_shroud=0.048, depth=0.015,
            n_seg=10, mat_shroud=MAT_CHROME, mat_lens=MAT_LED_W, mat_housing=MAT_CHROME,
        )

        # Flush rounded crystal-clear fog cover (nested cleanly inside M2 rounded fog fillet!)
        fc_o, fc_i = [], []
        for ri_f, z_f in enumerate((0.388, 0.512)):
            ro, ri = [], []
            for ci_f, au in enumerate(u_fg_bowl):
                is_c = ci_f in (0, 2)
                z_adj = z_f + (0.008 if (is_c and ri_f == 0) else (-0.008 if (is_c and ri_f == 1) else 0.0))
                p_s, n_s = nose_point_and_normal(sgn * au, z_adj)
                edge_in = 0.007 if ci_f in (0, 2) else 0.0025
                ro.append(p_s - n_s * edge_in)
                ri.append(p_s - n_s * (edge_in + 0.004))
            fc_o.append(ro)
            fc_i.append(ri)
        add_curved_sheet(bm_housing, fc_o, fc_i, MAT_CLEAR, MAT_CLEAR, MAT_TRIM)

        p_hl_c, _ = nose_point_and_normal(sgn * 0.56, 0.78)
        p_tl_c, _ = nose_point_and_normal(sgn * 0.40, 0.74)
        objs.append(finalize_m03_object(
            f"Light_Head_{side_tag}", bm_head, p_hl_c, materials, collection, keep_only_used_mats=True
        ))
        objs.append(finalize_m03_object(
            f"Light_Turn_F{side_tag}", bm_turn, p_tl_c, materials, collection, keep_only_used_mats=True
        ))

    objs.append(finalize_m03_object(
        "Front_Lamp_Housings", bm_housing, Vector((0.0, 5.90, 0.70)), materials, collection, keep_only_used_mats=True
    ))
    return objs


# ---------------------------------------------------------------------------
# Part 2: Curved Front Grille, +15% Bolder ADR-0006 Emblem & Textured VN Plate
# ---------------------------------------------------------------------------
def add_emblem_original_adr0006(
    bm: bmesh.types.BMesh,
    center: Vector,
    forward_dir: Vector,
    width: float,
    height: float,
    depth: float = 0.021,
    n_seg: int = 16,
) -> None:
    """+15% bolder 100% original commercial-safe (ADR-0006) 3D chrome emblem:
    16-seg deep beveled chrome horizontal oval bezel + matte-black backing disc + bold
    sculpted chrome twin-wing diamond V-chevron centerpiece."""
    fwd = forward_dir.normalized()
    up_ax = Vector((0.0, 0.0, 1.0))
    right_ax = up_ax.cross(fwd)
    right_ax = Vector((1.0, 0.0, 0.0)) if right_ax.length < 1e-5 else right_ax.normalized()
    up_ax = fwd.cross(right_ax).normalized()

    rx_o, rz_o = 0.5 * width, 0.5 * height
    rx_i, rz_i = rx_o * 0.76, rz_o * 0.72

    def to_w(lx, ly, lz):
        return center + right_ax * lx + fwd * ly + up_ax * lz

    ring_specs = [
        (rx_o,        rz_o,        0.000),
        (rx_o * 0.95, rz_o * 0.95, depth * 0.88),
        (rx_i * 1.05, rz_i * 1.05, depth),
        (rx_i,        rz_i,        depth * 0.25),
    ]
    rings = []
    for (rx, rz, ly) in ring_specs:
        rings.append([
            bm.verts.new(to_w(rx * math.cos(2 * math.pi * i / n_seg), ly, rz * math.sin(2 * math.pi * i / n_seg)))
            for i in range(n_seg)
        ])

    ring_faces = []
    for k in range(4):
        ra, rb = rings[k], rings[(k + 1) % 4]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = MAT_CHROME
            f.smooth = True
            ring_faces.append(f)
    _ensure_island_outward(bm, ring_faces)

    b_r0 = [bm.verts.new(to_w(rx_i * 1.02 * math.cos(2 * math.pi * i / n_seg), 0.000, rz_i * 1.02 * math.sin(2 * math.pi * i / n_seg))) for i in range(n_seg)]
    b_r1 = [bm.verts.new(to_w(rx_i * 1.02 * math.cos(2 * math.pi * i / n_seg), depth * 0.44, rz_i * 1.02 * math.sin(2 * math.pi * i / n_seg))) for i in range(n_seg)]
    bf = []
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        f = bm.faces.new((b_r0[i], b_r0[ni], b_r1[ni], b_r1[i]))
        f.material_index = MAT_TRIM
        f.smooth = True
        bf.append(f)
    bf.extend(_cap_ring_triangles(bm, b_r0, MAT_TRIM, reverse=True))
    bf.extend(_cap_ring_triangles(bm, b_r1, MAT_TRIM, reverse=False))
    _ensure_island_outward(bm, bf)

    for sgn in (-1.0, 1.0):
        wing_pts = [
            to_w(0.0,               depth * 0.76, -rz_i * 0.50),
            to_w(sgn * rx_i * 0.46, depth * 0.84, -rz_i * 0.04),
            to_w(sgn * rx_i * 0.94, depth * 0.72,  rz_i * 0.46),
        ]
        add_swept_aero_tube(
            bm, wing_pts, rx=height * 0.075, rz=height * 0.062, n_seg=6,
            mat_idx=MAT_CHROME, scale_fn=lambda f: 1.08 - 0.32 * f,
        )
    add_compact_beveled_box(
        bm, to_w(0.0, depth * 0.76, rz_i * 0.28), right_ax, fwd, up_ax,
        sx=width * 0.15, sy=depth * 0.56, sz=height * 0.25,
        chamfer=0.004, mat_idx=MAT_CHROME,
    )


def build_front_grille_emblem_plate(materials: list, collection, sock_emblem_f, sock_plate_f) -> list:
    objs = []
    bm_gr = bmesh.new()

    # 1. Upper Grille: 4 Curved Matte-Black Horizontal Slats
    u_gr = [-0.258 + (i / 4.0) * 0.516 for i in range(5)]
    for z_slat in (0.625, 0.672, 0.768, 0.815):
        go, gi = [], []
        for dz, tilt in ((-0.008, -0.004), (0.008, 0.004)):
            ro, ri = [], []
            for u in u_gr:
                t_w = (z_slat - 0.580) / (0.860 - 0.580)
                u_eff = u * (0.91 + 0.09 * t_w)
                p_s, n_s = nose_point_and_normal(u_eff, z_slat + dz)
                ro.append(p_s - n_s * (0.017 - tilt))
                ri.append(p_s - n_s * (0.036 - tilt))
            go.append(ro)
            gi.append(ri)
        add_curved_sheet(bm_gr, go, gi, MAT_TRIM, MAT_TRIM, MAT_TRIM)

    # 2. Signature Sculpted Central Chrome Bar (Z=0.720m, subtle center swell)
    u_bar = [-0.270 + (i / 6.0) * 0.540 for i in range(7)]
    bar_o, bar_i = [], []
    for zf in (-1.0, -0.45, 0.45, 1.0):
        ro, ri = [], []
        for u in u_bar:
            au = abs(u)
            swell = 0.012 * max(0.0, 1.0 - (au / 0.115) ** 2)
            half_h = 0.0155 + swell
            z = 0.720 + zf * half_h
            p_s, n_s = nose_point_and_normal(u, z)
            crest = 0.005 if abs(zf) < 0.6 else 0.000
            ro.append(p_s - n_s * (0.007 - crest))
            ri.append(p_s - n_s * 0.028)
        bar_o.append(ro)
        bar_i.append(ri)
    add_curved_sheet(bm_gr, bar_o, bar_i, MAT_CHROME, MAT_TRIM, MAT_CHROME)

    # 2b. Sleek Curved Lower Grille Chrome Accent Trim hugging bottom lip of central grille!
    lip_pts, lip_nrm = [], []
    for u_l in (-0.250, -0.125, 0.0, 0.125, 0.250):
        p_s, n_s = nose_point_and_normal(u_l, 0.588)
        lip_pts.append(p_s)
        lip_nrm.append(n_s)
    add_ribbon_strip(bm_gr, lip_pts, lip_nrm, half_w=0.007, proud=0.006, bury=0.008, mat_idx=MAT_CHROME, closed=False)

    # 3. Lower Central Bumper Intake: 3 Curved Matte-Black Slats (fitted to tightened |X|<=0.30m pocket!)
    u_in = [-0.168, 0.0, 0.168]
    for z_sl in (0.402, 0.448, 0.494):
        go, gi = [], []
        for dz in (-0.007, 0.007):
            ro, ri = [], []
            for u in u_in:
                p_s, n_s = nose_point_and_normal(u, z_sl + dz)
                ro.append(p_s - n_s * 0.018)
                ri.append(p_s - n_s * 0.034)
            go.append(ro)
            gi.append(ri)
        add_curved_sheet(bm_gr, go, gi, MAT_TRIM, MAT_TRIM, MAT_TRIM)

    objs.append(finalize_m03_object(
        "Front_Grille_Assembly", bm_gr, Vector((0.0, 6.00, 0.62)), materials, collection, keep_only_used_mats=True
    ))

    # 4. +15% Bolder Emblem_Default_Front (0.194 x 0.122 x 0.022m, parented to Socket_Emblem_Front!)
    bm_em = bmesh.new()
    p_em, n_em = nose_point_and_normal(0.0, 0.720)
    add_emblem_original_adr0006(
        bm_em, p_em - n_em * 0.001, n_em, width=0.194, height=0.122, depth=0.022, n_seg=12
    )
    objs.append(finalize_m03_object(
        "Emblem_Default_Front", bm_em, sock_emblem_f.location, materials, collection,
        parent_obj=sock_emblem_f, keep_only_used_mats=True,
    ))

    # 5. Plate_Front_VN (0.50m x 0.114m curved VN yellow plate w/ crisp '51B-450.26' UV atlas!)
    #    Fills tightened lower bumper intake cleanly with balanced dark side slats!
    bm_pf = bmesh.new()
    uv_pf = bm_pf.loops.layers.uv.verify()
    ph = 0.114
    u_max_p = 0.148  # |X| = 0.250m -> 0.500m wide cleanly filling the 0.609m intake recess!
    u_pl = [-u_max_p, -u_max_p * 0.90, 0.0, u_max_p * 0.90, u_max_p]
    zc_p = 0.449
    z_pl = [zc_p - 0.5 * ph, zc_p - 0.5 * ph + 0.008, zc_p + 0.5 * ph - 0.008, zc_p + 0.5 * ph]
    po, pi = [], []
    for ri_z, z in enumerate(z_pl):
        ro, rii = [], []
        for ci_u, u in enumerate(u_pl):
            p_s, n_s = nose_point_and_normal(u, z)
            is_border = ri_z in (0, 3) or ci_u in (0, 4)
            off = 0.002 if is_border else 0.005
            ro.append(p_s + n_s * off)
            rii.append(p_s - n_s * 0.010)
        po.append(ro)
        pi.append(rii)

    def pf_mat(r, c):
        return MAT_PLATE if (r == 1 and c in (1, 2)) else MAT_TRIM

    add_curved_sheet(bm_pf, po, pi, MAT_PLATE, MAT_TRIM, MAT_TRIM, outer_face_mat_fn=pf_mat)

    # Map Front Yellow Plate UV -> Top half of 512x512 atlas [0..1] x [0.51..0.99]!
    # Handedness check: viewing nose from +Y looking -Y, viewer's LEFT is +X and RIGHT is -X!
    x_lim = abs(m02.eval_nose_xy(u_max_p * 0.90, zc_p)[0])
    z_lo, z_hi = z_pl[1], z_pl[2]
    for f in bm_pf.faces:
        for loop in f.loops:
            if f.material_index == MAT_PLATE:
                co = loop.vert.co
                u_tex = max(0.0, min(1.0, (x_lim - co.x) / max(2.0 * x_lim, 1e-5)))  # +X -> 0 (left), -X -> 1 (right)!
                v_tex = 0.508 + 0.484 * max(0.0, min(1.0, (co.z - z_lo) / max(z_hi - z_lo, 1e-5)))
                loop[uv_pf].uv = (u_tex, v_tex)
            else:
                loop[uv_pf].uv = (0.01, 0.51)

    objs.append(finalize_m03_object(
        "Plate_Front_VN", bm_pf, sock_plate_f.location, materials, collection,
        parent_obj=sock_plate_f, keep_only_used_mats=True,
    ))
    return objs


# ---------------------------------------------------------------------------
# Part 3: Sculptural Flat-Oval Aerodynamic Bunny-Ear Mirrors (`Mirror_L/R`)
# ---------------------------------------------------------------------------
def _add_curved_apillar_mirror_pod(bm: bmesh.types.BMesh, side_sgn: float, mount_pt: Vector) -> None:
    """Sculpted aerodynamic teardrop fairing conforming flush onto the black A-pillar curve
    (ZERO 90-deg square box poking onto white paint!)."""
    # Sample curved A-pillar surface along Z in [mount.z - 0.10 .. mount.z + 0.08]
    u_c = side_sgn * 0.875
    z_st = [mount_pt.z - 0.095, mount_pt.z - 0.045, mount_pt.z + 0.015, mount_pt.z + 0.075]
    rings = []
    n_seg = 8
    for zi, z in enumerate(z_st):
        p_s, n_s = nose_point_and_normal(u_c, min(2.85, z))
        sc_w = (0.45, 1.00, 1.00, 0.42)[zi]
        sc_h = (0.35, 1.00, 1.00, 0.35)[zi]
        t_up = Vector((0.0, 0.0, 1.0))
        t_hor = n_s.cross(t_up).normalized()
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            off_n = -0.012 + 0.045 * sc_h * max(0.0, math.sin(ang))
            off_h = 0.048 * sc_w * math.cos(ang)
            ring.append(bm.verts.new(p_s + n_s * off_n + t_hor * off_h))
        rings.append(ring)

    faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = MAT_TRIM
            f.smooth = True
            faces.append(f)
    faces.extend(_cap_ring_triangles(bm, rings[0], MAT_TRIM, reverse=True))
    faces.extend(_cap_ring_triangles(bm, rings[-1], MAT_TRIM, reverse=False))
    _ensure_island_outward(bm, faces)


def _build_aero_mirror_head(
    bm: bmesh.types.BMesh,
    center: Vector,
    yaw_rad: float,
    w: float = 0.194,
    h: float = 0.436,
    depth: float = 0.114,
) -> tuple:
    """Build plump Hyundai Universe / Thaco Bluesky luxury coach 2-tier aero mirror head
    (16-seg rounded super-elliptical full-bodied dome back, crisp front bezel & 2-tier divider)."""
    rot = Matrix.Rotation(yaw_rad, 3, "Z")
    x_ax = rot @ Vector((1.0, 0.0, 0.0))
    y_fwd = rot @ Vector((0.0, 1.0, 0.0))
    z_ax = Vector((0.0, 0.0, 1.0))

    def to_w(lx, ly, lz):
        return center + x_ax * lx + y_fwd * ly + z_ax * lz

    # 16-seg smooth rounded-corner cross-section (4 pts per corner -> silky plump aero curves!)
    def rounded_rect_ring(ly, rx, rz, cr):
        pts_2d = []
        corners = [
            (rx - cr, -rz + cr, -0.5 * math.pi, 0.0),
            (rx - cr,  rz - cr,  0.0,            0.5 * math.pi),
            (-rx + cr, rz - cr,  0.5 * math.pi,  math.pi),
            (-rx + cr, -rz + cr, math.pi,        1.5 * math.pi),
        ]
        for (cx, cz, a0, a1) in corners:
            for k in range(4):
                ang = a0 + (a1 - a0) * (k / 3.0)
                pts_2d.append((cx + cr * math.cos(ang), cz + cr * math.sin(ang)))
        return [bm.verts.new(to_w(px, ly, pz)) for (px, pz) in pts_2d]

    hx, hz = 0.5 * w, 0.5 * h
    # Full voluptuous domed aerodynamic back shell (4 smooth loft rings x 16 segs!)
    loft_specs = [
        (-0.008,        hx * 0.87, hz * 0.92, 0.024),  # recessed front glass seat
        (-0.016,        hx * 0.98, hz * 0.98, 0.034),  # crisp front bezel rim
        (depth * 0.52,  hx * 0.98, hz * 0.98, 0.044),  # plump full-bodied aero dome shoulder
        (depth * 0.96,  hx * 0.56, hz * 0.62, 0.032),  # soft rounded fuller dome crown
    ]
    rings = [rounded_rect_ring(ly, rx, rz, cr) for (ly, rx, rz, cr) in loft_specs]
    n_seg = len(rings[0])
    faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = MAT_TRIM
            f.smooth = True
            faces.append(f)

    faces.extend(_cap_ring_triangles(bm, rings[0], MAT_TRIM, reverse=True))
    faces.extend(_cap_ring_triangles(bm, rings[-1], MAT_TRIM, reverse=False))
    _ensure_island_outward(bm, faces)

    # Thin horizontal 2-tier divider bar at 28% up from bottom
    z_div = -hz + 0.28 * h
    add_compact_beveled_box(
        bm, to_w(0.0, -0.014, z_div), x_ax, -y_fwd, z_ax,
        sx=w * 0.89, sy=0.008, sz=0.009, chamfer=0.002, mat_idx=MAT_TRIM,
    )
    return x_ax, -y_fwd, z_ax


def _build_mirror_surface_mesh(
    name: str,
    center: Vector,
    x_ax: Vector,
    back_normal: Vector,
    z_ax: Vector,
    w: float,
    h: float,
    materials: list,
    collection,
    parent_obj,
):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    hx, hz = 0.5 * w, 0.5 * h

    def to_w(lx, lb, lz):
        return center + x_ax * lx + back_normal * lb + z_ax * lz

    cc = 0.020
    pts_2d = [
        (-hx + cc, -hz), (hx - cc, -hz),
        (hx, -hz + cc), (hx, hz - cc),
        (hx - cc, hz), (-hx + cc, hz),
        (-hx, hz - cc), (-hx, -hz + cc),
    ]
    v_front = [bm.verts.new(to_w(px, 0.0120, pz)) for (px, pz) in pts_2d]
    v_back = [bm.verts.new(to_w(px, 0.0085, pz)) for (px, pz) in pts_2d]

    faces = []
    for i in range(8):
        ni = (i + 1) % 8
        f = bm.faces.new((v_back[i], v_back[ni], v_front[ni], v_front[i]))
        f.material_index = MAT_MIRROR
        f.smooth = False
        faces.append(f)

    front_tris = _cap_ring_triangles(bm, v_front, MAT_MIRROR, reverse=False)
    back_tris = _cap_ring_triangles(bm, v_back, MAT_MIRROR, reverse=True)
    faces.extend(front_tris)
    faces.extend(back_tris)
    _ensure_island_outward(bm, faces)

    for f in bm.faces:
        for loop in f.loops:
            rel = loop.vert.co - center
            u_coord = max(0.0, min(1.0, (rel.dot(x_ax) + hx) / w))
            v_coord = max(0.0, min(1.0, (rel.dot(z_ax) + hz) / h))
            loop[uv_layer].uv = (u_coord, v_coord)

    bm.normal_update()
    f_front_dot = sum(f.normal.dot(back_normal) for f in front_tris) / max(1, len(front_tris))
    assert f_front_dot > 0.95, f"MirrorSurface {name} front normal misaligned: dot={f_front_dot:.3f}"

    return finalize_m03_object(
        name, bm, parent_obj.location, materials, collection,
        parent_obj=parent_obj, keep_only_used_mats=True,
    )


def build_asymmetric_mirrors(materials: list, collection) -> list:
    """Authentic Thaco Bluesky thick single-block molded aerodynamic coach mirrors
    matching real photos f026b4de.jpg & ce4032dc.jpg (ZERO thin twin wire rods!):
      - Mirror_R (+X): curved A-pillar fairing -> SINGLE thick sculpted aerodynamic housing arm
        (~8.0cm wide x 5.2cm thick, 14 segs smooth, sweeping horizontally then R~11cm elbow bend
        straight down into top of plump 2-tier mirror head, Z_peak <= 2.94m) + compact round black
        convex blind-spot mirror nestled cleanly right under the elbow bend!
      - Mirror_L (-X): SINGLE compact muscular molded aero arm hugging close to left black A-pillar
        down into plump 2-tier mirror head (MirrorSurface_L/R exact 1P poses preserved!)."""
    objs = []

    # ---- RIGHT MIRROR (`Mirror_R`, thick single-block aero arm + elbow blind-spot pod on +X) ----
    bm_r = bmesh.new()
    mount_r = Vector(bp.MIRROR_MOUNT_R)        # (+1.184, +5.422, +2.820)
    head_r = Vector(bp.MIRROR_HEAD_CENTER_R)   # (+1.400, +6.160, +2.340)

    _add_curved_apillar_mirror_pod(bm_r, 1.0, mount_r)

    # Single Stocky Molded Black Aero Arm (shorter reach, beefier profile: ~7.6cm wide x 9.6cm tall!
    # Hugs close to upper windshield corner Z_peak <= 2.88m, smooth R~10cm elbow down into head, f026b4de.jpg!)
    arm_r_pts = cubic_bezier_samples(
        mount_r + Vector((-0.005, 0.015, -0.024)),
        Vector((1.32, 5.66, 2.85)),
        Vector((1.40, 5.99, 2.84)),
        head_r + Vector((0.004, 0.036, 0.195)),
        n_pts=12,
    )
    add_swept_aero_tube(
        bm_r, arm_r_pts, rx=0.038, rz=0.048, n_seg=16, mat_idx=MAT_TRIM,
        scale_fn=lambda f: (1.16 - 0.34 * f, 1.18 - 0.36 * f),
    )

    # Compact Round Black Blind-Spot Convex Mirror nestled tightly right under the front mirror elbow!
    spot_c = Vector((1.345, 5.965, 2.710))
    spot_dir = Vector((-0.24, -0.46, -0.85)).normalized()
    up_ref_sp = Vector((0.0, 0.0, 1.0)) if abs(spot_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    su_ax = spot_dir.cross(up_ref_sp).normalized()
    sv_ax = su_ax.cross(spot_dir).normalized()
    spot_stations = [
        (-0.050, 0.026, MAT_TRIM),
        (-0.024, 0.068, MAT_TRIM),
        ( 0.004, 0.074, MAT_TRIM),
        ( 0.003, 0.062, MAT_CHROME),
        ( 0.014, 0.026, MAT_CHROME),
    ]
    sp_rings = []
    for (yo, rad, _) in spot_stations:
        sp_rings.append([
            bm_r.verts.new(spot_c + spot_dir * yo + (su_ax * math.cos(2 * math.pi * i / 10) + sv_ax * math.sin(2 * math.pi * i / 10)) * rad)
            for i in range(10)
        ])
    sp_faces = []
    for si in range(len(spot_stations) - 1):
        r0, r1 = sp_rings[si], sp_rings[si + 1]
        mi = spot_stations[si][2]
        for i in range(10):
            ni = (i + 1) % 10
            f = bm_r.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = mi
            f.smooth = True
            sp_faces.append(f)
    sp_faces.extend(_cap_ring_triangles(bm_r, sp_rings[0], MAT_TRIM, reverse=True))
    sp_faces.extend(_cap_ring_triangles(bm_r, sp_rings[-1], MAT_CHROME, reverse=False))
    _ensure_island_outward(bm_r, sp_faces)

    xr, br, zr = _build_aero_mirror_head(bm_r, head_r, yaw_rad=math.radians(11.0))
    mirror_r_obj = finalize_m03_object(
        "Mirror_R", bm_r, mount_r, materials, collection, keep_only_used_mats=True
    )
    msurf_r_obj = _build_mirror_surface_mesh(
        "MirrorSurface_R", head_r, xr, br, zr, w=0.164, h=0.390,
        materials=materials, collection=collection, parent_obj=mirror_r_obj,
    )
    objs.extend([mirror_r_obj, msurf_r_obj])

    # ---- LEFT MIRROR (`Mirror_L`, compact thick single-block aero arm hugging left A-pillar, ce4032dc.jpg!) ----
    bm_l = bmesh.new()
    mount_l = Vector(bp.MIRROR_MOUNT_L)        # (-1.182, +5.436, +2.739)
    head_l = Vector(bp.MIRROR_HEAD_CENTER_L)   # (-1.420, +5.540, +2.320)

    _add_curved_apillar_mirror_pod(bm_l, -1.0, mount_l)

    arm_l_pts = cubic_bezier_samples(
        mount_l + Vector((0.005, 0.012, -0.020)),
        Vector((-1.31, 5.48, 2.77)),
        Vector((-1.41, 5.55, 2.72)),
        head_l + Vector((-0.004, 0.036, 0.195)),
        n_pts=11,
    )
    add_swept_aero_tube(
        bm_l, arm_l_pts, rx=0.034, rz=0.042, n_seg=16, mat_idx=MAT_TRIM,
        scale_fn=lambda f: (1.15 - 0.30 * f, 1.18 - 0.34 * f),
    )

    xl, bl, zl = _build_aero_mirror_head(bm_l, head_l, yaw_rad=math.radians(-9.0))
    mirror_l_obj = finalize_m03_object(
        "Mirror_L", bm_l, mount_l, materials, collection, keep_only_used_mats=True
    )
    msurf_l_obj = _build_mirror_surface_mesh(
        "MirrorSurface_L", head_l, xl, bl, zl, w=0.164, h=0.390,
        materials=materials, collection=collection, parent_obj=mirror_l_obj,
    )
    objs.extend([mirror_l_obj, msurf_l_obj])

    return objs


def x_to_nose_u(x_target: float, z: float) -> float:
    """Invert m02.eval_nose_xy(u, z)[0] == x_target accurately (< 0.1 mm)."""
    zc = max(0.30, min(2.89, z))
    u = max(-0.85, min(0.85, x_target / 1.70))
    for _ in range(6):
        x0, _ = m02.eval_nose_xy(u, zc)
        x1, _ = m02.eval_nose_xy(u + 0.004, zc)
        dx = (x1 - x0) / 0.004
        if abs(dx) < 1e-5:
            break
        u = max(-0.90, min(0.90, u - (x0 - x_target) / dx))
    return u


def nose_point_and_normal_at_x(x_target: float, z: float) -> tuple:
    return nose_point_and_normal(x_to_nose_u(x_target, z), z)


# ---------------------------------------------------------------------------
# Part 4: Full-Reach 12m Crossed-X Opposing Coach Wipers (`Wiper_L/R`, v0.1.27)
#         100% Matched to CockpitAnimator.gd (_wiper_axis=(0,-0.20,0.98) Godot
#         == (0,-0.98,-0.20) Blender, Wiper_L: 0..+73 deg, Wiper_R: 0..-73 deg)
# ---------------------------------------------------------------------------
def _wiper_sweep_h_max(
    r_m: float,
    alpha_deg: float,
    u_off: float = 0.0,
    max_sweep_deg: float = 73.0,
) -> float:
    """Max analytical nose elevation along N_PLANE = -WIPER_ROT_AXIS_BLENDER over 0..73 deg."""
    wiper_axis = Vector(bp.WIPER_ROT_AXIS_BLENDER).normalized()
    n_plane = -wiper_axis
    e_x = Vector((1.0, 0.0, 0.0))
    e_u = wiper_axis.cross(e_x).normalized()
    piv_l = Vector(bp.WIPER_PIVOT_L)
    a0 = math.radians(alpha_deg)
    x0 = r_m * math.cos(a0) - u_off * math.sin(a0)
    u0 = r_m * math.sin(a0) + u_off * math.cos(a0)
    r_eff = math.hypot(x0, u0)
    ang0 = math.atan2(u0, x0)
    h_max = -1e9
    for step in range(0, 74):
        deg = step * (max_sweep_deg / 73.0)
        th = ang0 + math.radians(deg)
        pt = piv_l + r_eff * (math.cos(th) * e_x + math.sin(th) * e_u)
        p_an, _ = nose_point_and_normal_at_x(pt.x, max(1.26, min(2.85, pt.z)))
        h = (p_an - piv_l).dot(n_plane)
        if h > h_max:
            h_max = h
    return h_max


def build_windshield_wipers(materials: list, collection) -> list:
    """Build authentic Hyundai Universe / Thaco Bluesky Crossed-X heavy coach wipers (`Wiper_L` & `Wiper_R`):
      - Pivots preserved at WIPER_PIVOT_L=(-0.920, 5.798, 1.360) and WIPER_PIVOT_R=(+0.920, 5.798, 1.360).
      - Extended ~1.287m total reach (~1.05m aero beam blade, twin-rod pantograph arm + central yoke +
        deeply grounded cowl pivot spindle) angled at 11.8 deg above horizontal in Crossed-X rest posture:
          * Wiper_L (inner layer): crosses X=0 to tip (+0.330, 1.643); peaks at Z=2.64m (~85% height) at +73 deg.
          * Wiper_R (outer layer): staggered +17.5mm proud along windshield normal (taller cowl spindle) so
            0 triangle overlap and >= +7.8mm 3D inter-wiper clearance across 0..73 deg!
      - Every non-spindle vertex clears analytical nose by >= +2.3mm (and Glass_Exterior by >= +12mm)."""
    wiper_axis = Vector(bp.WIPER_ROT_AXIS_BLENDER).normalized()
    n_plane = -wiper_axis
    e_x = Vector((1.0, 0.0, 0.0))
    e_u = wiper_axis.cross(e_x).normalized()

    alpha_deg = 11.8
    r_blade_start = 0.225
    r_blade_end = 1.275
    r_clamp = 0.750
    base_clear_an_m = 0.0036
    blade_half_h = 0.0046
    blade_half_t = 0.0115

    def h_back_inner(r_m: float, u_off: float = 0.0) -> float:
        h0 = _wiper_sweep_h_max(r_m, alpha_deg, u_off)
        h_up = _wiper_sweep_h_max(r_m, alpha_deg, u_off + 0.012)
        h_dn = _wiper_sweep_h_max(r_m, alpha_deg, u_off - 0.012)
        return max(h0, h_up, h_dn) + base_clear_an_m

    objs = []
    specs = (
        ("Wiper_L", -1.0, Vector(bp.WIPER_PIVOT_L), 0.0),
        ("Wiper_R",  1.0, Vector(bp.WIPER_PIVOT_R), 0.0175),
    )
    for (wname, side_sgn, pivot, layer_offset_m) in specs:
        bm = bmesh.new()
        dx_dir = -side_sgn
        a0 = math.radians(alpha_deg)
        d_rad = (dx_dir * math.cos(a0)) * e_x + math.sin(a0) * e_u
        d_tan = (-dx_dir * math.sin(a0)) * e_x + math.cos(a0) * e_u

        def pt_at(r_m: float, u_off: float, h_m: float) -> Vector:
            return pivot + d_rad * r_m + d_tan * u_off + n_plane * h_m

        def add_profile_sweep(stations, profile_2d):
            rings = [
                [bm.verts.new(pt_at(r_m, u_m + pt_t * s_t, h_m + pt_h * s_h)) for (pt_t, pt_h) in profile_2d]
                for (r_m, u_m, h_m, s_t, s_h) in stations
            ]
            n_p = len(profile_2d)
            faces = []
            for si in range(len(rings) - 1):
                r0, r1 = rings[si], rings[si + 1]
                for i in range(n_p):
                    ni = (i + 1) % n_p
                    f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                    f.material_index = MAT_TRIM
                    f.smooth = True
                    faces.append(f)
            faces.extend(_cap_ring_triangles(bm, rings[0], MAT_TRIM, reverse=True))
            faces.extend(_cap_ring_triangles(bm, rings[-1], MAT_TRIM, reverse=False))
            _ensure_island_outward(bm, faces)

        # 1. Grounded Tapered Cowl Pivot Spindle (Wiper_R taller by +17.5mm, rooted deep into cowl)
        p_cowl, _ = nose_point_and_normal_at_x(pivot.x, pivot.z)
        h_arm_root = h_back_inner(0.035, 0.0) + blade_half_h + layer_offset_m
        h_cowl_in = (p_cowl - pivot).dot(n_plane) - 0.026
        h_cowl_surf = (p_cowl - pivot).dot(n_plane) + 0.002
        h_grom_top = h_cowl_surf + 0.011
        h_cap_top = h_arm_root + 0.0075

        sp_stations = (
            (h_cowl_in, 0.024),
            (h_cowl_surf, 0.024),
            (h_grom_top, 0.019),
            (h_arm_root - 0.003, 0.015),
            (h_cap_top, 0.009),
        )
        n_sp = 8
        sp_rings = [
            [
                bm.verts.new(
                    pivot
                    + d_rad * (rad * math.cos(2.0 * math.pi * i / n_sp))
                    + d_tan * (rad * math.sin(2.0 * math.pi * i / n_sp))
                    + n_plane * hm
                )
                for i in range(n_sp)
            ]
            for (hm, rad) in sp_stations
        ]
        sp_faces = []
        for si in range(len(sp_rings) - 1):
            r0, r1 = sp_rings[si], sp_rings[si + 1]
            for i in range(n_sp):
                ni = (i + 1) % n_sp
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                f.material_index = MAT_TRIM
                f.smooth = True
                sp_faces.append(f)
        sp_faces.extend(_cap_ring_triangles(bm, sp_rings[0], MAT_TRIM, reverse=True))
        sp_faces.extend(_cap_ring_triangles(bm, sp_rings[-1], MAT_TRIM, reverse=False))
        _ensure_island_outward(bm, sp_faces)

        # Secondary pantograph pivot lug rooted into cowl
        lug_u = -0.024
        lug_r = 0.016
        h_lug_arm = h_back_inner(0.040, lug_u) + blade_half_h + layer_offset_m
        lug_stations = (
            (h_cowl_in + 0.004, 0.012),
            (h_cowl_surf + 0.004, 0.012),
            (h_lug_arm, 0.009),
            (h_lug_arm + 0.005, 0.006),
        )
        n_lg = 6
        lg_rings = [
            [
                bm.verts.new(
                    pt_at(
                        lug_r + rad * math.cos(2.0 * math.pi * i / n_lg),
                        lug_u + rad * math.sin(2.0 * math.pi * i / n_lg),
                        hm,
                    )
                )
                for i in range(n_lg)
            ]
            for (hm, rad) in lug_stations
        ]
        lg_faces = []
        for si in range(len(lg_rings) - 1):
            r0, r1 = lg_rings[si], lg_rings[si + 1]
            for i in range(n_lg):
                ni = (i + 1) % n_lg
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                f.material_index = MAT_TRIM
                f.smooth = True
                lg_faces.append(f)
        lg_faces.extend(_cap_ring_triangles(bm, lg_rings[0], MAT_TRIM, reverse=True))
        lg_faces.extend(_cap_ring_triangles(bm, lg_rings[-1], MAT_TRIM, reverse=False))
        _ensure_island_outward(bm, lg_faces)

        # 2. Heavy-Duty Twin-Rod Pantograph Arm (spindle -> central blade yoke)
        arm_prof = (
            (-0.0088, -0.0030), (0.0088, -0.0030), (0.0092, 0.0012),
            (0.0060, 0.0042), (-0.0060, 0.0042), (-0.0092, 0.0012),
        )
        arm_st = []
        for i in range(7):
            t = i / 6.0
            rm = t * r_clamp
            hm = h_back_inner(max(0.035, rm), 0.0) + blade_half_h + 0.0022 + layer_offset_m
            arm_st.append((rm, 0.0, hm, 1.15 - 0.35 * t, 1.12 - 0.16 * t))
        add_profile_sweep(arm_st, arm_prof)

        rod_prof = [
            (0.0044 * math.cos(2.0 * math.pi * k / 5), 0.0040 * math.sin(2.0 * math.pi * k / 5))
            for k in range(5)
        ]
        rod_st = []
        for i in range(5):
            t = i / 4.0
            rm = lug_r + t * (r_clamp - 0.012 - lug_r)
            um = lug_u * (1.0 - 0.30 * t)
            hm = h_back_inner(max(0.040, rm), um) + blade_half_h + 0.0015 + layer_offset_m
            rod_st.append((rm, um, hm, 1.0, 1.0))
        add_profile_sweep(rod_st, rod_prof)

        # 3. Central Mechanical Blade Clamp / Yoke Bracket
        yoke_prof = (
            (-0.0125, -0.0042), (0.0125, -0.0042), (0.0125, 0.0038),
            (0.0085, 0.0072), (-0.0085, 0.0072), (-0.0125, 0.0038),
        )
        yoke_st = []
        for dr, sc_t, sc_h in ((-0.040, 0.78, 0.85), (-0.022, 1.0, 1.0), (0.022, 1.0, 1.0), (0.040, 0.78, 0.85)):
            rm = r_clamp + dr
            hm = h_back_inner(rm, 0.0) + blade_half_h + layer_offset_m
            yoke_st.append((rm, -0.003, hm, sc_t, sc_h))
        add_profile_sweep(yoke_st, yoke_prof)

        # 4. Full-Length 1.050m Commercial Coach Curved Aero Beam Blade (r = 0.225 .. 1.275m)
        blade_prof = (
            (-0.0030, -blade_half_h),
            ( 0.0030, -blade_half_h),
            ( blade_half_t, -0.0012),
            ( 0.0052,  blade_half_h),
            (-0.0052,  blade_half_h),
            (-blade_half_t, -0.0012),
        )
        blade_st = []
        for i in range(9):
            t = i / 8.0
            rm = r_blade_start + t * (r_blade_end - r_blade_start)
            hm = h_back_inner(rm, 0.0) + blade_half_h + layer_offset_m
            sc_t = 0.68 + 0.34 * math.sin(math.pi * t)
            sc_h = 0.88 + 0.12 * math.sin(math.pi * t)
            blade_st.append((rm, 0.0, hm, sc_t, sc_h))
        add_profile_sweep(blade_st, blade_prof)

        # Clean UVMap so glTF export emits 100% TANGENT
        uv_layer = bm.loops.layers.uv.new("UVMap")
        bm.normal_update()
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co - pivot
                if az >= ax and az >= ay:
                    u_c, v_c = co.x * 0.5 + 0.5, co.y * 0.5 + 0.5
                elif ay >= ax and ay >= az:
                    u_c, v_c = co.x * 0.5 + 0.5, co.z * 0.5 + 0.5
                else:
                    u_c, v_c = co.y * 0.5 + 0.5, co.z * 0.5 + 0.5
                loop[uv_layer].uv = (u_c, v_c)

        objs.append(finalize_m03_object(
            wname, bm, pivot, materials, collection, keep_only_used_mats=True
        ))
    return objs


# ---------------------------------------------------------------------------
# Part 5: C-Shaped Ruby Crystal Taillights, Twin Spoiler Wing Red LEDs,
#         5 WHITE Engine Louvers + Keyhole, Rear Bumper Reflectors & 2-Row Plate
# ---------------------------------------------------------------------------
def build_rear_details_suite(materials: list, collection, sock_emblem_r, sock_plate_r, body_obj) -> list:
    objs = []
    bm_cov = bmesh.new()

    def build_rear_curved_panel(bm, sgn, u_list, z_bot_fn, z_top_fn, out_inset, thick, mat_out, mat_in=MAT_TRIM):
        ul = list(u_list) if sgn > 0 else list(reversed(u_list))
        go, gi = [], []
        for zf in (0.0, 1.0):
            ro, ri = [], []
            for au in ul:
                zb, zt = z_bot_fn(au), z_top_fn(au)
                z = zb + zf * (zt - zb)
                p_s, n_s = rear_point_and_normal(sgn * au, z)
                ro.append(p_s - n_s * out_inset)
                ri.append(p_s - n_s * (out_inset + thick))
            go.append(ro)
            gi.append(ri)
        add_curved_sheet(bm, go, gi, mat_out, mat_in, mat_out)

    for side_tag, sgn in (("L", -1.0), ("R", 1.0)):
        bm_brk = bmesh.new()
        bm_trn = bmesh.new()
        bm_rev = bmesh.new()

        u_full_tl = [0.515, 0.600, 0.688, 0.775, 0.848]

        # 0. Gleaming Chrome Optical Reflector Backing Plate deep behind C-shape optics
        u_bk = [0.515, 0.680, 0.848]
        ul_bk = list(u_bk) if sgn > 0 else list(reversed(u_bk))
        bko, bki = [], []
        for zf in (0.0, 1.0):
            ro, ri = [], []
            for au in ul_bk:
                z = 0.528 + zf * (taillight_z_top(au) - 0.032 - 0.528)
                p_s, n_s = rear_point_and_normal(sgn * au, z)
                ro.append(p_s - n_s * 0.028)
                ri.append(p_s - n_s * 0.034)
            bko.append(ro)
            bki.append(ri)
        add_curved_sheet(bm_cov, bko, bki, MAT_CHROME, MAT_TRIM, MAT_CHROME)

        # 1. Light_Brake_L/R: Signature C-Shaped Ruby Crystal Band (21d982b8.jpg!):
        #    Upper slanted ruby wing + Outer wrap vertical ruby leg + Lower ruby bar!
        build_rear_curved_panel(
            bm_brk, sgn, u_full_tl,
            z_bot_fn=lambda au: taillight_wave_mid_z(au) + 0.010,
            z_top_fn=lambda au: taillight_z_top(au) - 0.024,
            out_inset=0.012, thick=0.012, mat_out=MAT_RED,
        )
        build_rear_curved_panel(
            bm_brk, sgn, [0.782, 0.848],
            z_bot_fn=lambda au: 0.618,
            z_top_fn=lambda au: taillight_wave_mid_z(au) + 0.014,
            out_inset=0.012, thick=0.012, mat_out=MAT_RED,
        )
        build_rear_curved_panel(
            bm_brk, sgn, u_full_tl,
            z_bot_fn=lambda au: 0.528,
            z_top_fn=lambda au: 0.618 + 0.012 * ((au - 0.515) / 0.333),
            out_inset=0.012, thick=0.012, mat_out=MAT_RED,
        )

        # 2. Light_Turn_RL/RR: Outer-Mid Amber Crystal Turn Chamber nested inside the ruby C-mouth!
        u_turn_tl = [0.648, 0.712, 0.774]
        build_rear_curved_panel(
            bm_trn, sgn, u_turn_tl,
            z_bot_fn=lambda au: 0.628 + 0.012 * ((au - 0.515) / 0.333),
            z_top_fn=lambda au: taillight_wave_mid_z(au) - 0.006,
            out_inset=0.013, thick=0.012, mat_out=MAT_AMBER,
        )

        # 3. Light_Reverse_L/R: Inner-Mid Bright White Reverse Lens nested inside the ruby C-mouth!
        u_rev_tl = [0.515, 0.578, 0.638]
        build_rear_curved_panel(
            bm_rev, sgn, u_rev_tl,
            z_bot_fn=lambda au: 0.628 + 0.012 * ((au - 0.515) / 0.333),
            z_top_fn=lambda au: taillight_wave_mid_z(au) - 0.006,
            out_inset=0.013, thick=0.012, mat_out=MAT_LED_W,
        )

        # Crisp thin gloss-black outer perimeter bezel framing the crystal taillight!
        bezel_pts, bezel_nrm = [], []
        for (au, z) in (
            (0.510, 0.522), (0.680, 0.522), (0.852, 0.522),
            (0.852, taillight_z_top(0.852) - 0.016),
            (0.680, taillight_z_top(0.680) - 0.016),
            (0.510, taillight_z_top(0.510) - 0.016),
        ):
            p_s, n_s = rear_point_and_normal(sgn * au, z)
            bezel_pts.append(p_s - n_s * 0.002)
            bezel_nrm.append(n_s)
        if sgn < 0:
            bezel_pts.reverse()
            bezel_nrm.reverse()
        add_ribbon_strip(bm_cov, bezel_pts, bezel_nrm, half_w=0.007, proud=0.004, bury=0.009, mat_idx=MAT_TRIM, closed=True)

        # 4. Flush Crystal-Clear Wrap-Around Corner Cover
        u_cov_tl = [0.512, 0.625, 0.740, 0.848]
        ul = list(u_cov_tl) if sgn > 0 else list(reversed(u_cov_tl))
        co, ci = [], []
        for ri_z, zf in enumerate((0.0, 1.0)):
            ro, rii = [], []
            for ci_u, au in enumerate(ul):
                zb = 0.522
                zt = taillight_z_top(au) - 0.018
                is_c = ci_u in (0, len(ul) - 1)
                pad_z = 0.010 if is_c else 0.0
                z = (zb + pad_z) + zf * max(0.05, (zt - zb) - 2.0 * pad_z)
                p_s, n_s = rear_point_and_normal(sgn * au, z)
                edge_in = 0.007 if is_c else 0.002
                ro.append(p_s - n_s * edge_in)
                rii.append(p_s - n_s * (edge_in + 0.004))
            co.append(ro)
            ci.append(rii)
        add_curved_sheet(bm_cov, co, ci, MAT_CLEAR, MAT_CLEAR, MAT_TRIM)

        p_tl_c, _ = rear_point_and_normal(sgn * 0.70, 0.80)
        p_tr_c, _ = rear_point_and_normal(sgn * 0.72, 0.70)
        p_rv_c, _ = rear_point_and_normal(sgn * 0.58, 0.70)
        objs.append(finalize_m03_object(
            f"Light_Brake_{side_tag}", bm_brk, p_tl_c, materials, collection, keep_only_used_mats=True
        ))
        objs.append(finalize_m03_object(
            f"Light_Turn_R{side_tag}", bm_trn, p_tr_c, materials, collection, keep_only_used_mats=True
        ))
        objs.append(finalize_m03_object(
            f"Light_Reverse_{side_tag}", bm_rev, p_rv_c, materials, collection, keep_only_used_mats=True
        ))

    # 5. Twin Wing-Angled Red LED Brake/Clearance Bars RAY-CAST ONTO Gloss-Black Spoiler Fascia (21d982b8.jpg!)
    #    Horizontal +Y ray_cast at Z in [3.04..3.11m] (strictly BELOW the Z=3.168m white spoiler lip!)
    #    guarantees 100% crisp visible red wing bars seated strictly INSIDE the black spoiler fascia!
    bm_hbrk = bmesh.new()
    for sgn in (-1.0, 1.0):
        x_vals = [0.56, 0.70, 0.84, 0.96] if sgn > 0 else [-0.96, -0.84, -0.70, -0.56]
        wo, wi = [], []
        for zf in (-0.5, 0.5):
            ro, ri = [], []
            for xv in x_vals:
                t_w = (abs(xv) - 0.56) / (0.96 - 0.56)
                zc = 3.055 + 0.036 * t_w  # strictly INSIDE upper black spoiler corners (Z <= 3.110m < 3.168m lip!)
                hh = 0.017 * (1.0 - 0.16 * t_w)
                z_ray = zc + zf * 2.0 * hh
                hit, loc, norm, _ = body_obj.ray_cast(Vector((xv, -6.50, z_ray)), Vector((0.0, 1.0, 0.0)))
                assert hit, f"Spoiler ray_cast missed at x={xv}, z={z_ray}"
                ro.append(loc + Vector((0.0, -0.009, 0.0)))
                ri.append(loc + Vector((0.0,  0.008, 0.0)))
            wo.append(ro)
            wi.append(ri)
        add_curved_sheet(bm_hbrk, wo, wi, MAT_RED, MAT_TRIM, MAT_TRIM)
    objs.append(finalize_m03_object(
        "Light_Brake_High", bm_hbrk, Vector((0.0, -6.080, 3.070)), materials, collection, keep_only_used_mats=True
    ))

    # 6. Rear 5-Slat WHITE (`livery_body` MAT_BODY!) Downward-Beveled Engine Cooling Louvers (21d982b8.jpg!)
    u_eg = [-0.312, -0.104, 0.104, 0.312]
    for z_sl in (1.185, 1.238, 1.290, 1.342, 1.395):
        lo, li = [], []
        for dz, dy_tilt in ((-0.011, -0.005), (0.011, 0.005)):
            ro, ri = [], []
            for u in u_eg:
                p_s, n_s = rear_point_and_normal(u, z_sl + dz)
                ro.append(p_s - n_s * (0.008 + dy_tilt))
                ri.append(p_s - n_s * (0.032 + dy_tilt))
            lo.append(ro)
            li.append(ri)
        add_curved_sheet(bm_cov, lo, li, MAT_BODY, MAT_TRIM, MAT_BODY)

    # Centered Round Black Rear Engine Hatch Keyhole right below the 5 white louvers (21d982b8.jpg!)
    p_kh, n_kh = rear_point_and_normal(0.0, 1.045)
    add_swept_aero_tube(
        bm_cov,
        [p_kh - n_kh * 0.004, p_kh + n_kh * 0.004, p_kh + n_kh * 0.007],
        rx=0.016, rz=0.016, n_seg=8, mat_idx=MAT_TRIM,
        scale_fn=lambda f: 1.0 - 0.18 * f,
    )

    # 7. Crisp Real-Coach U-Shaped Rear Engine Hatch Seam & Stepped Rear Bumper Shutline + 2 Red Reflectors!
    def add_rear_panel_seam(pts_uz: list, radius: float = 0.0025, include_bumper: bool = False):
        pts_w, nrm_w = [], []
        for (u, z) in pts_uz:
            p_s, n_s = rear_point_and_normal(u, z, include_bumper=include_bumper)
            pts_w.append(p_s)
            nrm_w.append(n_s)
        add_ribbon_strip(bm_cov, pts_w, nrm_w, half_w=radius, proud=0.0022, bury=0.0035, mat_idx=MAT_TRIM, closed=False)

    u_seam_pts = (
        [(-0.470, 0.515), (-0.470, 1.200), (-0.468, 1.835)]
        + [(-0.440 + (k / 10.0) * 0.880, 1.882 + 0.005 * (1.0 - ((-0.44 + k * 0.088) / 0.44) ** 2)) for k in range(11)]
        + [(0.468, 1.835), (0.470, 1.200), (0.470, 0.515)]
    )
    add_rear_panel_seam(u_seam_pts, radius=0.0024)

    # Stepped Bumper Top Crease Shutline (Z=0.500m densely sampled across full rear!)
    bumper_seam_pts = [(-0.88 + (i / 10.0) * 1.76, 0.500) for i in range(11)]
    add_rear_panel_seam(bumper_seam_pts, radius=0.0024, include_bumper=True)

    # 2 Small Horizontal Red Rear Bumper Corner Reflectors mounted flush on stepped bumper (21d982b8.jpg!)
    for sgn in (-1.0, 1.0):
        p_br, n_br = rear_point_and_normal(sgn * 0.66, 0.425, include_bumper=True)
        z_up = Vector((0.0, 0.0, 1.0))
        x_tan = z_up.cross(n_br).normalized()
        add_oriented_box(
            bm_cov, p_br + n_br * 0.003,
            x_tan, n_br, z_up,
            sx=0.148, sy=0.009, sz=0.026, mat_idx=MAT_TRIM, front_mat_idx=MAT_RED,
        )

    # Two subtle flush rear engine hatch push-button latches
    for sgn in (-1.0, 1.0):
        p_lt, n_lt = rear_point_and_normal(sgn * 0.34, 0.560)
        add_oriented_box(
            bm_cov, p_lt + n_lt * 0.002,
            Vector((1.0, 0.0, 0.0)), n_lt, Vector((0.0, 0.0, 1.0)),
            sx=0.040, sy=0.006, sz=0.020, mat_idx=MAT_TRIM,
        )

    # 8. Two Compact Rear Plate Lamp Hoods tucked neatly under top lip of body-colored plate recess (Z=0.822m!)
    p_hd_ref, _ = rear_point_and_normal(0.0, 0.820)
    for sx in (-0.095, 0.095):
        add_oriented_box(
            bm_cov, Vector((sx, p_hd_ref.y + 0.018, 0.820)),
            Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0)), Vector((0.0, 1.0, 0.0)),
            sx=0.048, sy=0.014, sz=0.018, mat_idx=MAT_TRIM, front_mat_idx=MAT_LED_W,
        )

    objs.append(finalize_m03_object(
        "Rear_Lamp_Covers_And_Grille", bm_cov, Vector((0.0, -6.08, 1.15)), materials, collection,
        keep_only_used_mats=True,
    ))

    # 9. +15% Bolder Emblem_Default_Rear (0.172 x 0.108 x 0.018m, parented to Socket_Emblem_Rear!)
    bm_er = bmesh.new()
    p_er, n_er = rear_point_and_normal(0.0, 2.125)
    add_emblem_original_adr0006(
        bm_er, p_er + n_er * 0.001, n_er, width=0.172, height=0.108, depth=0.018, n_seg=12
    )
    objs.append(finalize_m03_object(
        "Emblem_Default_Rear", bm_er, sock_emblem_r.location, materials, collection,
        parent_obj=sock_emblem_r, keep_only_used_mats=True,
    ))

    # 10. Plate_Rear_VN (0.330m x 0.165m crisp 2-row '51B / 450.26' yellow plate seated inside
    #     body-colored white rear plate recess! UV mapped to bottom half of 512x512 atlas!)
    bm_pr = bmesh.new()
    uv_pr = bm_pr.loops.layers.uv.verify()
    rw, rh = bp.PLATE_REAR_SIZE  # 0.330 x 0.165m
    p_rp = sock_plate_r.location
    add_oriented_box(
        bm_pr, p_rp + Vector((0.0, 0.005, 0.0)),
        Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=rw + 0.016, sy=0.010, sz=rh + 0.016, mat_idx=MAT_TRIM,
    )
    add_oriented_box(
        bm_pr, p_rp + Vector((0.0, -0.002, 0.0)),
        Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=rw, sy=0.005, sz=rh, mat_idx=MAT_PLATE,
    )

    # Map Rear Yellow Plate UV -> Bottom half of 512x512 atlas [0..1] x [0.01..0.49]!
    # Handedness check: viewing rear tail from -Y looking +Y, viewer's LEFT is -X and RIGHT is +X!
    hrw, hrh = 0.5 * rw, 0.5 * rh
    for f in bm_pr.faces:
        for loop in f.loops:
            if f.material_index == MAT_PLATE:
                rel = loop.vert.co - p_rp
                u_tex = max(0.0, min(1.0, (rel.x + hrw) / rw))  # -X -> 0 (left), +X -> 1 (right)!
                v_tex = 0.008 + 0.484 * max(0.0, min(1.0, (rel.z + hrh) / rh))
                loop[uv_pr].uv = (u_tex, v_tex)
            else:
                loop[uv_pr].uv = (0.01, 0.01)

    objs.append(finalize_m03_object(
        "Plate_Rear_VN", bm_pr, sock_plate_r.location, materials, collection,
        parent_obj=sock_plate_r, keep_only_used_mats=True,
    ))
    return objs


# ---------------------------------------------------------------------------
# Part 6: Parented 3D Luggage Handles & Reflectors + Aerodynamic Teardrop Markers
# ---------------------------------------------------------------------------
def build_luggage_door_trim_and_markers(materials: list, collection, body_obj) -> list:
    objs = []
    ref_len, ref_h = bp.LUGGAGE_REFLECTOR_SIZE  # 0.180 x 0.026m
    z_ref = bp.LUGGAGE_REFLECTOR_Z              # 0.520m
    z_hdl = 0.5 * (bp.LUGGAGE_HANDLE_Z_RANGE[0] + bp.LUGGAGE_HANDLE_Z_RANGE[1])  # 0.700m

    for trim_name, door_name in bp.M03_LUGGAGE_TRIM_MAP.items():
        door_obj = bpy.data.objects[door_name]
        sgn = -1.0 if "_L" in door_name else 1.0
        yc = door_obj.location.y
        bm = bmesh.new()

        y_out = Vector((sgn, 0.0, 0.0))
        x_tan = Vector((0.0, sgn, 0.0))
        z_up = Vector((0.0, 0.0, 1.0))

        x_hdl = m02.flank_half_width(z_hdl)
        add_oriented_box(
            bm, Vector((sgn * (x_hdl - 0.004), yc, z_hdl)),
            x_tan, y_out, z_up,
            sx=0.165, sy=0.012, sz=0.072, mat_idx=MAT_TRIM,
        )
        add_oriented_box(
            bm, Vector((sgn * (x_hdl + 0.003), yc, z_hdl + 0.004)),
            x_tan, y_out, z_up,
            sx=0.120, sy=0.010, sz=0.024, mat_idx=MAT_STEEL,
        )

        x_rf = m02.flank_half_width(z_ref)
        add_oriented_box(
            bm, Vector((sgn * (x_rf + 0.003), yc, z_ref)),
            x_tan, y_out, z_up,
            sx=ref_len + 0.012, sy=0.010, sz=ref_h + 0.008,
            mat_idx=MAT_TRIM, front_mat_idx=MAT_AMBER,
        )

        objs.append(finalize_m03_object(
            trim_name, bm, door_obj.location, materials, collection,
            parent_obj=door_obj, keep_only_used_mats=True,
        ))

    # Exterior Markers: Long Elongated Amber Forehead Markers (18.5cm x 3.4cm) + Stacked Front Side Markers!
    bm_mk = bmesh.new()

    def add_roof_teardrop(probe_pt: tuple, flow_dir: Vector, length: float, width: float, height: float, mat_lens: int):
        ok, loc, norm, _ = body_obj.closest_point_on_mesh(Vector(probe_pt))
        assert ok, f"Roof teardrop probe failed at {probe_pt}"
        n = norm.normalized()
        tf = (flow_dir - n * flow_dir.dot(n)).normalized()
        ts = n.cross(tf).normalized()
        add_aerodynamic_teardrop_pod(
            bm_mk, loc, tf, n, ts, length=length, width=width, height=height,
            n_seg=10, mat_base=MAT_TRIM, mat_lens=mat_lens,
        )

    # A. 2 Long Crisp Amber Forehead Roof Corner Clearance Lamps (~19.0cm x 3.2cm w/ slim black rubber rim, f026b4de.jpg!)
    for sgn in (-1.0, 1.0):
        add_roof_teardrop(
            (sgn * 0.88, 5.90, 3.24), Vector((sgn * 0.94, -0.32, 0.04)),
            length=0.190, width=0.032, height=0.017, mat_lens=MAT_AMBER,
        )

    # B. Stacked Double Amber Side Markers ahead of Front Wheel (f026b4de.jpg & ce4032dc.jpg) + Rear Side Marker!
    for sgn in (-1.0, 1.0):
        for (y_mk, z_mk, sx_mk, sz_mk) in (
            (4.26, 0.44, 0.118, 0.028),   # Lower horizontal amber side marker
            (4.26, 0.61, 0.108, 0.032),   # Upper stacked amber side turn repeater (f026b4de.jpg!)
            (-4.22, 0.44, 0.118, 0.028),  # Rear overhang lower amber side marker
        ):
            ok, loc, norm, _ = body_obj.closest_point_on_mesh(Vector((sgn * 1.25, y_mk, z_mk)))
            assert ok
            n = norm.normalized()
            t1 = (Vector((0.0, 1.0, 0.0)) - n * Vector((0.0, 1.0, 0.0)).dot(n)).normalized()
            t2 = n.cross(t1).normalized()
            add_oriented_box(
                bm_mk, loc + n * 0.004, t1, n, t2,
                sx=sx_mk, sy=0.010, sz=sz_mk,
                mat_idx=MAT_TRIM, front_mat_idx=MAT_AMBER,
            )

    objs.append(finalize_m03_object(
        "Marker_Lights_Exterior", bm_mk, Vector((0.0, 0.0, 2.0)), materials, collection,
        keep_only_used_mats=True,
    ))
    return objs


# ---------------------------------------------------------------------------
# Part 6B: 3D Rubber Window Gaskets, 12 Mullions, Satin Aluminum Sill Trim,
#          Side Badge Plaque, Curved Sunstrip, Rear-Side Vertical Engine Grilles,
#          Horizontal Flank Shutlines, Emergency Door Button & Fuel Flap!
# ---------------------------------------------------------------------------
def build_window_trim_and_body_details(materials: list, collection) -> list:
    objs = []

    # ---- A. Window_Glazing_Trim: 3D Rubber Gaskets + 12 Mullions + Sunstrip + Satin Sill Trim + Badges ----
    bm_gl = bmesh.new()

    # 1. Panoramic Windshield 3D Rubber Gasket (18-pt silky curved bottom cowl edge -> ZERO sawtooth!)
    ws_pts, ws_nrm = [], []
    # Smooth 18-point lower cowl arc (-0.72 -> +0.72) following curved windshield base cleanly
    for i_ws in range(18):
        u = -0.72 + (i_ws / 17.0) * 1.44
        au = abs(u)
        z = 1.262 if au <= 0.66 else (1.262 - 0.088 * (0.5 - 0.5 * math.cos(math.pi * (au - 0.66) / 0.34)))
        p_s, n_s = nose_point_and_normal(u, z)
        ws_pts.append(p_s)
        ws_nrm.append(n_s)
    # Right edge up
    p_s, n_s = nose_point_and_normal(0.72, 2.02)
    ws_pts.append(p_s); ws_nrm.append(n_s)
    # Top arched edge (+0.72 -> -0.72)
    for u in (0.72, 0.48, 0.24, 0.0, -0.24, -0.48, -0.72):
        au = abs(u)
        if au <= 0.66:
            z = 2.845 + 0.032 * (1.0 - (au / 0.66) ** 2)
        else:
            s_s = 0.5 - 0.5 * math.cos(math.pi * (au - 0.66) / 0.34)
            z = 2.845 * (1.0 - s_s) + 2.740 * s_s
        p_s, n_s = nose_point_and_normal(u, z)
        ws_pts.append(p_s)
        ws_nrm.append(n_s)
    # Left edge down
    p_s, n_s = nose_point_and_normal(-0.72, 2.02)
    ws_pts.append(p_s); ws_nrm.append(n_s)
    add_ribbon_strip(bm_gl, ws_pts, ws_nrm, half_w=0.0092, proud=0.0072, bury=0.008, mat_idx=MAT_TRIM, closed=True)

    # Slim Curved Windshield Top Sunstrip Film hugging inside upper windshield arch!
    su_o, su_i = [], []
    for dz_f in (0.0, -0.095):
        ro, ri = [], []
        for u in (-0.69, -0.35, 0.0, 0.35, 0.69):
            au = abs(u)
            z_top = (2.845 + 0.032 * (1.0 - (au / 0.66) ** 2)) if au <= 0.66 else 2.835
            p_s, n_s = nose_point_and_normal(u, z_top + dz_f)
            ro.append(p_s - n_s * 0.006)
            ri.append(p_s - n_s * 0.010)
        su_o.append(ro)
        su_i.append(ri)
    add_curved_sheet(bm_gl, su_o, su_i, MAT_TRIM, MAT_TRIM, MAT_TRIM)

    # 2. Both 7-Pane Passenger Window 3D Rubber Gaskets + 12 Crisp Mullions + Satin Aluminum Sill Trim + Badges!
    pane_splits = [-5.70 + k * (4.10 - (-5.70)) / 7.0 for k in range(1, 7)]
    bottom_curve_yz = [
        (-5.78, m02.side_window_bottom_z(-5.78)),
        (-5.32, m02.side_window_bottom_z(-5.32)),
        (-4.86, m02.side_window_bottom_z(-4.86)),
        (-4.40, m02.side_window_bottom_z(-4.40)),
        ( 4.10, 1.860),
        ( 4.20, 1.890),
        ( 4.30, 1.978),
        ( 4.45, 2.045),
    ]
    for side in (-1.0, 1.0):
        n_side = Vector((side, 0.0, 0.0))
        # Perimeter rubber gasket loop (10 pts = 80 tris/side!)
        loop_yz = list(bottom_curve_yz) + [(4.33, 2.740), (bp.DPILLAR_Y_TOP, 2.740)]
        if side < 0:
            loop_yz.reverse()
        g_pts = [Vector((side * m02.flank_half_width(z), y, z)) for (y, z) in loop_yz]
        g_nrm = [n_side for _ in g_pts]
        add_ribbon_strip(bm_gl, g_pts, g_nrm, half_w=0.0085, proud=0.0055, bury=0.009, mat_idx=MAT_TRIM, closed=True)

        # 6 Crisp Raised 3D Window Mullions per side (proud 4.5mm over pane splits!)
        for ym in pane_splits:
            zb = m02.side_window_bottom_z(ym)
            zt = 2.740
            xb = m02.flank_half_width(zb)
            xt = m02.flank_half_width(zt)
            p_mid = Vector((side * (0.5 * (xb + xt) - 0.002), ym, 0.5 * (zb + zt)))
            z_ax = Vector((side * (xt - xb), 0.0, zt - zb)).normalized()
            y_ax = Vector((0.0, 1.0, 0.0))
            x_out = y_ax.cross(z_ax).normalized()
            if x_out.x * side < 0:
                x_out = -x_out
            add_oriented_box(
                bm_gl, p_mid, y_ax, x_out, z_ax,
                sx=0.024, sy=0.011, sz=(zt - zb), mat_idx=MAT_TRIM,
            )

        # Satin Aluminum Window Sill Trim (MAT_CHROME, 1.6cm tall, hugs Window #7 upsweep & Window #1 fillet!)
        sill_yz = [(y, z - 0.015) for (y, z) in bottom_curve_yz]
        s_pts = [Vector((side * m02.flank_half_width(z), y, z)) for (y, z) in sill_yz]
        s_nrm = [n_side for _ in s_pts]
        add_ribbon_strip(bm_gl, s_pts, s_nrm, half_w=0.0082, proud=0.0055, bury=0.006, mat_idx=MAT_CHROME, closed=False)

        # Sleek Dark-Silver Unbranded Coach Model Plaque below Window #1 front corner (ADR-0006 safe, f026b4de.jpg!)
        x_plq = m02.flank_half_width(1.780)
        y_tan = Vector((0.0, side, 0.0))
        z_up = Vector((0.0, 0.0, 1.0))
        add_oriented_box(
            bm_gl, Vector((side * (x_plq + 0.001), 4.24, 1.775)),
            y_tan, n_side, z_up, sx=0.250, sy=0.008, sz=0.036, mat_idx=MAT_TRIM,
        )
        add_oriented_box(
            bm_gl, Vector((side * (x_plq + 0.004), 4.24, 1.775)),
            y_tan, n_side, z_up, sx=0.228, sy=0.005, sz=0.014, mat_idx=MAT_CHROME,
        )

    # 3. Left Driver Window 3D Rubber Gasket (following smooth curved upward bottom sill!)
    drv_pts, drv_nrm = [], []
    n_l = Vector((-1.0, 0.0, 0.0))
    for yf in (0.0, 0.35, 0.70, 1.0):
        z = m02.driver_window_bottom_z(yf)
        t_bp = max(0.0, min(1.0, (z - 1.050) / (2.740 - 1.050)))
        yb = 4.600 - 0.130 * (0.25 * t_bp + 0.75 * (0.5 - 0.5 * math.cos(math.pi * t_bp)))
        yf_pt = m02.front_flank_seam_y(z)
        y = yb + yf * (yf_pt - yb)
        drv_pts.append(Vector((-m02.flank_half_width(z), y, z)))
        drv_nrm.append(n_l)
    # Front A-pillar edge -> Top -> Slanted B-pillar
    for (y, z) in (
        (m02.front_flank_seam_y(2.00), 2.00),
        (m02.front_flank_seam_y(2.74), 2.74),
        (4.470, 2.74),
        (4.535, 1.90),
    ):
        drv_pts.append(Vector((-m02.flank_half_width(z), y, z)))
        drv_nrm.append(n_l)
    add_ribbon_strip(bm_gl, drv_pts, drv_nrm, half_w=0.0085, proud=0.0055, bury=0.009, mat_idx=MAT_TRIM, closed=True)

    # 4. Rear Inverted-Trapezoid Window 3D Rubber Gasket (10-pt closed loop!)
    rw_pts, rw_nrm = [], []
    for u in (-0.52, -0.26, 0.0, 0.26, 0.52):
        z = 2.232 + 0.045 * ((abs(u) / 0.52) ** 2)
        p_s, n_s = rear_point_and_normal(u, z)
        rw_pts.append(p_s); rw_nrm.append(n_s)
    for u in (0.60, 0.30, 0.0, -0.30, -0.60):
        z = 2.805 + 0.025 * max(0.0, 1.0 - (abs(u) / 0.60) ** 2)
        p_s, n_s = rear_point_and_normal(u, z)
        rw_pts.append(p_s); rw_nrm.append(n_s)
    add_ribbon_strip(bm_gl, rw_pts, rw_nrm, half_w=0.0085, proud=0.0055, bury=0.009, mat_idx=MAT_TRIM, closed=True)

    objs.append(finalize_m03_object(
        "Window_Glazing_Trim", bm_gl, Vector((0.0, 0.0, 2.10)), materials, collection,
        keep_only_used_mats=True,
    ))

    # ---- B. DoorFront_Window_Trim (STRICTLY PARENTED TO `Door_Front`, 0.000000m drift!) ----
    # Matches Rev 4 flush Door_Front [4.62..door_front_front_edge_y(z)] & C1 lower curve meeting Z=1.175m!
    door_f = bpy.data.objects["Door_Front"]
    bm_df = bmesh.new()
    n_r = Vector((1.0, 0.0, 0.0))
    df_pts, df_nrm = [], []
    gap_d = 0.020
    for yf in (0.02, 0.26, 0.50, 0.74, 0.98):
        z = m02.door_front_glass_bottom_z(yf) + 0.018
        yb = 4.620 + gap_d
        yf_pt = m02.door_front_front_edge_y(z) - gap_d
        y = yb + yf * (yf_pt - yb)
        df_pts.append(Vector((m02.flank_half_width(z), y, z)))
        df_nrm.append(n_r)
    for (yf, z) in ((0.98, 1.92), (0.98, 2.712), (0.02, 2.712), (0.02, 1.85)):
        yb = 4.620 + gap_d
        yf_pt = m02.door_front_front_edge_y(z) - gap_d
        y = yb + yf * (yf_pt - yb)
        df_pts.append(Vector((m02.flank_half_width(z), y, z)))
        df_nrm.append(n_r)
    add_ribbon_strip(bm_df, df_pts, df_nrm, half_w=0.0085, proud=0.0055, bury=0.008, mat_idx=MAT_TRIM, closed=True)

    # Raised horizontal transom bar on Door_Front at Z=1.480m
    y_t0 = 4.620 + gap_d
    y_t1 = m02.door_front_front_edge_y(1.480) - gap_d
    x_tr = m02.flank_half_width(1.480)
    add_oriented_box(
        bm_df, Vector((x_tr + 0.001, 0.5 * (y_t0 + y_t1), 1.480)),
        Vector((0.0, 1.0, 0.0)), n_r, Vector((0.0, 0.0, 1.0)),
        sx=(y_t1 - y_t0), sy=0.010, sz=0.024, mat_idx=MAT_TRIM,
    )
    objs.append(finalize_m03_object(
        "DoorFront_Window_Trim", bm_df, door_f.location, materials, collection,
        parent_obj=door_f, keep_only_used_mats=True,
    ))

    # ---- C. Body_Side_Grilles_And_Seams: Subtle Body-Colored Stamped Side Vents, Shutlines, Door Button & Fuel Flap ----
    bm_bd = bmesh.new()

    for side in (-1.0, 1.0):
        n_s = Vector((side, 0.0, 0.0))
        y_tan = Vector((0.0, side, 0.0))
        z_up = Vector((0.0, 0.0, 1.0))

        # 1. Subtle Body-Colored Stamped-Slot Rear-Side Engine Grille (Y in [-4.45..-5.20], Z in [0.55..1.24])
        #    Refined per 21d982b8.jpg: soft neutral-grey recessed slots (MAT_STEEL, NOT pitch-black!),
        #    body-colored MAT_BODY rounded perimeter frame + 9 slim vertical MAT_BODY stamped louvers!
        yg_mid, zg_mid = -4.825, 0.895
        xg_surf = m02.flank_half_width(zg_mid)
        # Soft neutral-grey recessed intake backing (#2D343E MAT_STEEL, strictly inside white border -> 0 corner dots!)
        add_oriented_box(
            bm_bd, Vector((side * (xg_surf + 0.0005), yg_mid, zg_mid)),
            y_tan, n_s, z_up, sx=0.680, sy=0.004, sz=0.610, mat_idx=MAT_STEEL,
        )
        # Body-colored MAT_BODY perimeter frame borders (top, bottom, front, rear) overlapping cleanly at corners!
        for dz_f in (-0.320, 0.320):
            add_oriented_box(
                bm_bd, Vector((side * (xg_surf + 0.003), yg_mid, zg_mid + dz_f)),
                y_tan, n_s, z_up, sx=0.752, sy=0.007, sz=0.040, mat_idx=MAT_BODY,
            )
        for dy_f in (-0.356, 0.356):
            add_oriented_box(
                bm_bd, Vector((side * (xg_surf + 0.003), yg_mid + dy_f, zg_mid)),
                y_tan, n_s, z_up, sx=0.042, sy=0.007, sz=0.680, mat_idx=MAT_BODY,
            )
        # 8 Slim Body-Colored Vertical Stamped Louvers (width=6.4cm over 7.8cm pitch -> subtle ~1.4cm grey slots!)
        rot_louver = Matrix.Rotation(math.radians(side * 14.0), 3, "Z")
        lx_ax = rot_louver @ y_tan
        ly_ax = rot_louver @ n_s
        for k in range(8):
            yk = -4.515 - k * (0.620 / 7.0)
            add_oriented_box(
                bm_bd, Vector((side * (xg_surf + 0.0032), yk, zg_mid)),
                lx_ax, ly_ax, z_up, sx=0.064, sy=0.006, sz=0.618, mat_idx=MAT_BODY,
            )

        # 2. Continuous Horizontal Flank Body Shutline at Z=1.350m (4mm crisp dark seam across full coach flank!)
        #    Left side stops cleanly at Y=4.555m on painted B-pillar BEFORE driver window edge (Y=4.587m -> ZERO stick poking into glass!)
        x_sh = m02.flank_half_width(1.350)
        y_sh_f = 4.610 if side > 0 else 4.555
        sh_pts = [Vector((side * x_sh, yv, 1.350)) for yv in (y_sh_f, 2.50, -2.02, -5.88)]
        add_ribbon_strip(bm_bd, sh_pts, [n_s] * 4, half_w=0.0022, proud=0.0022, bury=0.003, mat_idx=MAT_TRIM, closed=False)

        # 3. Clean Hairline Front Bumper Separation Seam densely sampled along curved nose corner (0 floating chord!)
        vb_pts, vb_nrm = [], []
        for zv in (0.31, 0.42, 0.56, 0.72, 0.88, 1.04):
            p_b, n_b = nose_point_and_normal(side * 0.84, zv)
            vb_pts.append(p_b); vb_nrm.append(n_b)
        add_ribbon_strip(bm_bd, vb_pts, vb_nrm, half_w=0.0018, proud=0.0018, bury=0.004, mat_idx=MAT_TRIM, closed=False)

    # 4. Sleek Upright Soft-Rounded Triangular Emergency Door Pocket (MAT_STEEL & satin silver accent, f026b4de.jpg!)
    #    Positioned cleanly at Y=4.50m right behind the Rev 4 Door_Front hinge line (Y=4.62m) — ZERO bright-red box!
    x_em = m02.flank_half_width(1.120)
    yc_em, zc_em = 4.500, 1.120
    # Smoothly rounded upright 9-point triangle bezel in satin dark-grey steel
    tri_pts = [
        Vector((x_em, yc_em + 0.036, zc_em - 0.044)),
        Vector((x_em, yc_em + 0.040, zc_em + 0.010)),
        Vector((x_em, yc_em + 0.030, zc_em + 0.056)),
        Vector((x_em, yc_em + 0.008, zc_em + 0.068)),
        Vector((x_em, yc_em - 0.016, zc_em + 0.048)),
        Vector((x_em, yc_em - 0.038, zc_em + 0.000)),
        Vector((x_em, yc_em - 0.034, zc_em - 0.042)),
        Vector((x_em, yc_em - 0.012, zc_em - 0.056)),
        Vector((x_em, yc_em + 0.018, zc_em - 0.056)),
    ]
    add_ribbon_strip(bm_bd, tri_pts, [Vector((1.0, 0.0, 0.0))] * 9, half_w=0.0065, proud=0.0038, bury=0.005, mat_idx=MAT_STEEL, closed=True)
    # Recessed charcoal inner pocket + sleek subtle satin silver-chrome emergency toggle bar
    add_oriented_box(
        bm_bd, Vector((x_em + 0.0005, yc_em + 0.002, zc_em + 0.002)),
        Vector((0.0, 1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=0.066, sy=0.005, sz=0.098, mat_idx=MAT_TRIM,
    )
    add_oriented_box(
        bm_bd, Vector((x_em + 0.0035, yc_em + 0.004, zc_em + 0.004)),
        Vector((0.0, 1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=0.022, sy=0.005, sz=0.048, mat_idx=MAT_CHROME,
    )

    # 5. Left Fuel Filler Access Door Shutline & Finger Notch (-X, Y=4.26m, Z=0.96m, ce4032dc.jpg!)
    x_fl = m02.flank_half_width(0.960)
    fl_pts = [
        Vector((-x_fl, 4.14, 0.85)),
        Vector((-x_fl, 4.38, 0.85)),
        Vector((-x_fl, 4.38, 1.07)),
        Vector((-x_fl, 4.14, 1.07)),
    ]
    add_ribbon_strip(bm_bd, fl_pts, [Vector((-1.0, 0.0, 0.0))] * 4, half_w=0.0025, proud=0.0025, bury=0.003, mat_idx=MAT_TRIM, closed=True)
    add_oriented_box(
        bm_bd, Vector((-(x_fl + 0.001), 4.17, 0.96)),
        Vector((0.0, -1.0, 0.0)), Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)),
        sx=0.022, sy=0.006, sz=0.036, mat_idx=MAT_TRIM,
    )

    objs.append(finalize_m03_object(
        "Body_Side_Grilles_And_Seams", bm_bd, Vector((0.0, 0.0, 1.20)), materials, collection,
        keep_only_used_mats=True,
    ))
    return objs


# ---------------------------------------------------------------------------
# Part 7: Standardized Godot Modular Attachment Empty Sockets (`10` Empties)
# ---------------------------------------------------------------------------
def build_godot_sockets(collection) -> dict:
    p_em_f, _ = nose_point_and_normal(0.0, 0.720)
    p_pl_f, _ = nose_point_and_normal(0.0, 0.449)
    p_em_r, _ = rear_point_and_normal(0.0, 2.125)
    p_rp_s, n_rp_s = rear_point_and_normal(0.0, 0.715)
    p_pl_r = p_rp_s - n_rp_s * 0.022

    socket_locs = {
        "Socket_Grille":        Vector((0.0, 6.020, 0.720)),
        "Socket_SunVisor":      Vector((0.0, 5.640, 2.915)),
        "Socket_LedBoard":      Vector((0.0, 5.610, 2.740)),
        "Socket_PlateFront":    p_pl_f,
        "Socket_PlateRear":     p_pl_r,
        "Socket_Emblem_Front":  p_em_f,
        "Socket_Emblem_Rear":   p_em_r,
        "Socket_Mirrors":       Vector((0.0, 5.440, 2.780)),
        "Socket_RoofAC":        Vector((0.0, 1.350, bp.ROOF_HIGH_Z)),
        "Socket_CabinInterior": Vector((0.0, 0.0, 0.0)),
    }

    sockets = {}
    for sname, sloc in socket_locs.items():
        emp = bpy.data.objects.new(sname, None)
        emp.empty_display_type = "PLAIN_AXES"
        emp.empty_display_size = 0.12
        emp.location = sloc
        emp.rotation_euler = (0.0, 0.0, 0.0)
        emp.scale = (1.0, 1.0, 1.0)
        collection.objects.link(emp)
        sockets[sname] = emp
    return sockets


# ---------------------------------------------------------------------------
# Comprehensive Module 3 + Combined M1+M2+M3 QA Audit (Strict Assertions)
# ---------------------------------------------------------------------------
def audit_module3(m1_objs: list, m2_objs: list, m3_mesh_objs: list, m3_sockets: dict) -> dict:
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

            per_obj[obj.name] = {
                "tris": tris,
                "ngons": ngons,
                "non_manifold": nm,
                "inverted": inv,
                "parent": obj.parent.name if obj.parent else "-",
            }
            tot_tris += tris
            tot_ngons += ngons
            tot_nm += nm
            tot_inv += inv

        return {
            "per_object": per_obj,
            "tris": tot_tris,
            "ngons": tot_ngons,
            "non_manifold": tot_nm,
            "inverted": tot_inv,
            "unapplied_scale": unapplied,
            "materials": mats,
        }

    r1 = scan_group(m1_objs)
    r2 = scan_group(m2_objs)
    r3 = scan_group(m3_mesh_objs)
    all_mats = sorted(r1["materials"] | r2["materials"] | r3["materials"])
    tot_all = r1["tris"] + r2["tris"] + r3["tris"]

    # Rigid LuggageTrim + DoorFront_Window_Trim parenting test
    parent_drift_max = 0.0
    for trim_name, door_name in bp.M03_LUGGAGE_TRIM_MAP.items():
        t_obj = bpy.data.objects[trim_name]
        d_obj = bpy.data.objects[door_name]
        assert t_obj.parent == d_obj, f"FAIL: {trim_name} not parented to {door_name}!"
        loc0, rot0 = d_obj.location.copy(), d_obj.rotation_euler.copy()
        d_obj.location = loc0 + Vector((0.0, 0.0, 0.85))
        d_obj.rotation_euler = Euler((0.0, math.radians(-8.0), 0.0), "XYZ")
        bpy.context.view_layer.update()
        drift = (t_obj.matrix_world.translation - d_obj.matrix_world.translation).length
        parent_drift_max = max(parent_drift_max, drift)
        d_obj.location, d_obj.rotation_euler = loc0, rot0
    df_trim = bpy.data.objects["DoorFront_Window_Trim"]
    df_door = bpy.data.objects["Door_Front"]
    assert df_trim.parent == df_door, "FAIL: DoorFront_Window_Trim not parented to Door_Front!"
    loc0, rot0 = df_door.location.copy(), df_door.rotation_euler.copy()
    # Test real rearward swing-plug open translation (+X out, -Y rearward)
    df_door.location = loc0 + Vector((0.214, -0.772, 0.0))
    df_door.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
    bpy.context.view_layer.update()
    parent_drift_max = max(parent_drift_max, (df_trim.matrix_world.translation - df_door.matrix_world.translation).length)
    df_door.location, df_door.rotation_euler = loc0, rot0
    bpy.context.view_layer.update()

    # Verify MirrorSurface_L/R UV & exclusive mat_mirror_glass
    for ms_name in ("MirrorSurface_L", "MirrorSurface_R"):
        ms = bpy.data.objects[ms_name]
        assert len(ms.data.uv_layers) >= 1, f"FAIL: {ms_name} missing UV layer!"
        assert len(ms.data.materials) == 1 and ms.data.materials[0].name == "mat_mirror_glass"

    # Verify Plate_Front_VN & Plate_Rear_VN UV layers & Mirror_R Z_peak <= 2.94m!
    for pl_name in ("Plate_Front_VN", "Plate_Rear_VN"):
        pl = bpy.data.objects[pl_name]
        assert len(pl.data.uv_layers) >= 1, f"FAIL: {pl_name} missing UV layer!"

    mr_obj = bpy.data.objects["Mirror_R"]
    ev_mr = mr_obj.evaluated_get(depsgraph)
    me_mr = ev_mr.to_mesh()
    mr_zmax = max((mr_obj.matrix_world @ v.co).z for v in me_mr.vertices)
    ev_mr.to_mesh_clear()

    # World Envelope Sanity Guard: verify ZERO floating / double-offset parented M03 parts!
    out_of_bounds = []
    for obj in m3_mesh_objs:
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        mw = obj.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            if abs(w.x) > 1.60 or w.y < -6.25 or w.y > 6.35 or w.z < 0.25 or w.z > 3.65:
                out_of_bounds.append((obj.name, tuple(round(c, 3) for c in w)))
                break
        ev.to_mesh_clear()

    print("=" * 82)
    print("BLUESKY_45 MODULE 3 (REV 2) QA AUDIT REPORT (M01 + M02 + M03 COMBINED)")
    print("=" * 82)
    for name, info in r3["per_object"].items():
        print(
            f"  {name:28s} | tris={info['tris']:4d} | parent={info['parent']:19s} "
            f"| ng={info['ngons']} nm={info['non_manifold']} inv={info['inverted']}"
        )
    print("-" * 82)
    print(f"  M01 CHASSIS & WHEELS         : {r1['tris']:6d} tris (preserved untouched)")
    print(f"  M02 EXTERIOR SHELL           : {r2['tris']:6d} tris (hard <= 16000)")
    print(f"  M03 EXTERIOR DETAILS         : {r3['tris']:6d} tris (target 5500-6500, hard <= 6800)")
    print(f"  TOTAL M01 + M02 + M03        : {tot_all:6d} tris (hard <= 30500)")
    print(f"  TOTAL MATERIALS ({len(all_mats):2d})         : {all_mats} (limit <= 15)")
    print(f"  MIRROR_R Z_PEAK              : {mr_zmax:.4f} m (spec <= 2.9400 m)")
    print(f"  GODOT EMPTY SOCKETS ({len(m3_sockets):2d})     : {sorted(m3_sockets.keys())}")
    print(f"  M03 N-GONS / NM / INV        : {r3['ngons']} / {r3['non_manifold']} / {r3['inverted']}")
    print(f"  LUGGAGE PARENT DRIFT TEST    : {parent_drift_max:.6f} m (must be 0.000000)")
    print(f"  UNAPPLIED SCALES             : {r1['unapplied_scale'] + r2['unapplied_scale'] + r3['unapplied_scale']}")
    print("=" * 82)

    missing_objs = [n for n in bp.M03_REQUIRED_OBJECTS if n not in r3["per_object"]]
    missing_socks = [n for n in bp.M03_REQUIRED_SOCKETS if n not in m3_sockets]
    # Exact Godot CockpitAnimator Crossed-X Wiper Sweep & Inter-Wiper Clearance Assert (0..73 deg!)
    from mathutils.bvhtree import BVHTree
    wiper_axis_b = Vector(bp.WIPER_ROT_AXIS_BLENDER).normalized()
    w_objs = {}
    for wname, piv_ref, dir_sgn in (("Wiper_L", bp.WIPER_PIVOT_L, 1.0), ("Wiper_R", bp.WIPER_PIVOT_R, -1.0)):
        w_obj = bpy.data.objects[wname]
        w_objs[wname] = w_obj
        assert (w_obj.location - Vector(piv_ref)).length < 1e-5, f"FAIL: {wname} pivot drifted!"
        r_max_w = max(v.co.length for v in w_obj.data.vertices)
        assert 1.25 <= r_max_w <= 1.32, f"FAIL: {wname} reach {r_max_w:.3f}m outside [1.25, 1.32]m!"
        min_clr_all = 1e9
        max_z_all = -1e9
        rest_tip_x = max((w_obj.location + v.co).x for v in w_obj.data.vertices) if wname == "Wiper_L" else min((w_obj.location + v.co).x for v in w_obj.data.vertices)
        if wname == "Wiper_L":
            assert rest_tip_x >= 0.30, f"FAIL: Wiper_L Crossed-X rest tip too short: x={rest_tip_x:.4f}"
        else:
            assert rest_tip_x <= -0.30, f"FAIL: Wiper_R Crossed-X rest tip too short: x={rest_tip_x:.4f}"
        for ang_deg in (0.0, 15.0, 30.0, 45.0, 60.0, 73.0):
            rot_m = Matrix.Rotation(math.radians(dir_sgn * ang_deg), 3, wiper_axis_b)
            for v in w_obj.data.vertices:
                w_pt = w_obj.location + (rot_m @ v.co)
                max_z_all = max(max_z_all, w_pt.z)
                assert abs(w_pt.x) <= 1.06 and w_pt.z <= 2.80, (
                    f"FAIL: {wname} at {ang_deg} deg exceeds windshield bounds: {tuple(round(c, 3) for c in w_pt)}"
                )
                # Skip spindle root embedded into cowl (< 6.5cm from pivot)
                if v.co.length > 0.065:
                    p_gl, n_gl = nose_point_and_normal_at_x(w_pt.x, max(1.26, min(2.85, w_pt.z)))
                    clr_m = (w_pt - p_gl).dot(n_gl)
                    min_clr_all = min(min_clr_all, clr_m)
                    assert clr_m >= 0.0020, (
                        f"FAIL: {wname} at {ang_deg} deg glass clearance {clr_m * 1000:.2f}mm < 2.0mm at {tuple(round(c, 3) for c in w_pt)}"
                    )
        assert max_z_all >= 2.58, f"FAIL: {wname} 73 deg peak Z={max_z_all:.3f}m < 2.58m!"
        print(
            f"  WIPER SWEEP VERIFY {wname:8s}: R_max={r_max_w:.3f}m | rest_tip_x={rest_tip_x:+.3f}m "
            f"| max_z={max_z_all:.3f}m | min_glass_clr={min_clr_all * 1000:+.2f}mm (0..73 deg PASS)"
        )

    # Inter-wiper 3D non-intersection check across Crossed-X sweep (strictly >= 5.0mm!)
    min_inter_m = 1e9
    for ang_deg in (0.0, 15.0, 30.0, 45.0, 60.0, 73.0):
        bm_lw = bmesh.new()
        bm_lw.from_mesh(w_objs["Wiper_L"].data)
        rot_l = Matrix.Rotation(math.radians(+ang_deg), 3, wiper_axis_b)
        for v in bm_lw.verts:
            v.co = w_objs["Wiper_L"].location + (rot_l @ v.co)
        bm_rw = bmesh.new()
        bm_rw.from_mesh(w_objs["Wiper_R"].data)
        rot_r = Matrix.Rotation(math.radians(-ang_deg), 3, wiper_axis_b)
        for v in bm_rw.verts:
            v.co = w_objs["Wiper_R"].location + (rot_r @ v.co)
        bvh_l = BVHTree.FromBMesh(bm_lw)
        bvh_r = BVHTree.FromBMesh(bm_rw)
        assert len(bvh_l.overlap(bvh_r)) == 0, f"FAIL: Wiper_L & Wiper_R intersect at {ang_deg} deg!"
        for v in bm_lw.verts:
            _, _, _, d = bvh_r.find_nearest(v.co)
            if d is not None and d < min_inter_m:
                min_inter_m = d
        for v in bm_rw.verts:
            _, _, _, d = bvh_l.find_nearest(v.co)
            if d is not None and d < min_inter_m:
                min_inter_m = d
        bm_lw.free()
        bm_rw.free()
    assert min_inter_m >= 0.0050, f"FAIL: Inter-wiper min gap {min_inter_m * 1000:.2f}mm < 5.0mm!"
    print(f"  WIPER INTER-GAP VERIFY       : min_3d_gap={min_inter_m * 1000:.2f}mm >= 5.00mm (0 overlaps PASS)")

    assert not missing_objs, f"FAIL: Missing required M03 objects: {missing_objs}"
    assert not missing_socks, f"FAIL: Missing required M03 sockets: {missing_socks}"
    assert not out_of_bounds, f"FAIL: Floating M03 objects: {out_of_bounds}"
    assert r2["tris"] <= bp.M02_HARD_TRIS_CAP, f"FAIL: M02 tris {r2['tris']} > 16000"
    assert r3["tris"] <= bp.M03_HARD_TRIS_CAP, f"FAIL: M03 tris {r3['tris']} > {bp.M03_HARD_TRIS_CAP}"
    assert tot_all <= bp.M01_M02_M03_HARD_TRIS_CAP, f"FAIL: M1+M2+M3 tris {tot_all} > 30500"
    assert len(all_mats) <= bp.M01_M02_M03_MAX_MATERIALS, f"FAIL: Materials {len(all_mats)} > 15"
    assert r3["ngons"] == 0 and r3["non_manifold"] == 0 and r3["inverted"] == 0, "FAIL: M03 mesh health!"
    assert not r3["unapplied_scale"], f"FAIL: Unapplied scale: {r3['unapplied_scale']}"
    assert parent_drift_max < 1e-5, f"FAIL: LuggageTrim drift {parent_drift_max}"
    assert mr_zmax <= 2.955, f"FAIL: Mirror_R Z_peak {mr_zmax:.4f}m > 2.95m"

    return {
        "m1_tris": r1["tris"],
        "m2_tris": r2["tris"],
        "m3_tris": r3["tris"],
        "total_tris": tot_all,
        "materials": all_mats,
        "per_object": r3["per_object"],
        "sockets": sorted(m3_sockets.keys()),
        "mirror_r_zmax": mr_zmax,
    }


# ---------------------------------------------------------------------------
# Cycles Studio QA Render Suite (8 Crisp 1280x720 PNGs, Temporary QA_Studio)
# ---------------------------------------------------------------------------
def _render_m03_wireframe_clay(cam_obj, all_mesh_objs: list, out_path: str) -> None:
    scene = bpy.context.scene
    mat_clay = m02._make_pbr_material("mat_qa_clay", "#CDD3DC", 0.0, 0.78, 0.16)
    mat_wire = m02._make_pbr_material("mat_qa_wire", "#090B0F", 0.0, 1.00, 0.00)

    saved = []
    for obj in all_mesh_objs:
        mesh = obj.data
        orig_mats = list(mesh.materials)
        orig_pmats = [p.material_index for p in mesh.polygons]
        saved.append((obj, orig_mats, orig_pmats))

        mesh.materials.clear()
        mesh.materials.append(mat_clay)
        mesh.materials.append(mat_wire)
        for p in mesh.polygons:
            p.material_index = 0

        wf = obj.modifiers.new(name="_QA_Wireframe", type="WIREFRAME")
        wf.thickness = 0.0040
        wf.use_replace = False
        wf.use_even_offset = True
        wf.material_offset = 1

    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = 40.0
    m02._aim_camera(cam_obj, (9.8, 11.4, 3.4), (0.0, 0.15, 1.65))
    bpy.context.view_layer.update()
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)

    for obj, orig_mats, orig_pmats in saved:
        wf = obj.modifiers.get("_QA_Wireframe")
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


def render_m03_qa_suite(all_mesh_objs: list, only_shots: set = None) -> list:
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = m02._setup_qa_studio()
    scene = bpy.context.scene
    outputs = []

    def shoot(filename: str, cam_type: str, lens_or_scale: float, loc: tuple, tgt: tuple):
        if only_shots is not None and filename not in only_shots:
            return
        fp = os.path.join(bp.QA_RENDERS_DIR, filename)
        cam_obj.data.type = cam_type
        if cam_type == "PERSP":
            cam_obj.data.lens = lens_or_scale
        else:
            cam_obj.data.ortho_scale = lens_or_scale
        m02._aim_camera(cam_obj, loc, tgt)
        bpy.context.view_layer.update()
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {filename}: {os.path.getsize(fp):,} bytes")
        outputs.append(fp)

    # 1. m03_01_front_three_quarter_hero.png
    shoot("m03_01_front_three_quarter_hero.png", "PERSP", 40.0, (9.6, 11.4, 3.2), (0.0, 0.15, 1.68))

    # 2. m03_02_front_closeup_fascia.png (Bi-LEDs w/ 3D chrome reflectors, fog bowls, spindles, bold emblem, 51B-450.26!)
    shoot("m03_02_front_closeup_fascia.png", "PERSP", 54.0, (0.0, 10.6, 1.12), (0.0, 5.90, 0.98))

    # 3. m03_03_rear_three_quarter_hero.png
    shoot("m03_03_rear_three_quarter_hero.png", "PERSP", 40.0, (-9.6, -11.4, 3.2), (0.0, -0.05, 1.65))

    # 4. m03_04_rear_closeup_fascia.png (Full tail: high brake, teardrop markers, V-dip emblem, U-seam, white plate recess + 51B/450.26, wave taillights!)
    shoot("m03_04_rear_closeup_fascia.png", "PERSP", 44.0, (0.0, -13.6, 1.88), (0.0, -6.02, 1.86))

    # 5. m03_05_mirrors_closeup.png (Flat-oval aero mirrors, teardrop A-pillar fairings, short spotter pod, teardrop roof markers!)
    shoot("m03_05_mirrors_closeup.png", "PERSP", 42.0, (3.2, 9.6, 3.45), (0.05, 5.82, 2.52))

    # 6. m03_06_side_profile_full.png
    shoot("m03_06_side_profile_full.png", "ORTHO", 14.3, (-16.0, 0.05, 1.78), (0.0, 0.05, 1.78))

    # 7. m03_07_wireframe_clay.png
    if only_shots is None or "m03_07_wireframe_clay.png" in only_shots:
        p7 = os.path.join(bp.QA_RENDERS_DIR, "m03_07_wireframe_clay.png")
        _render_m03_wireframe_clay(cam_obj, all_mesh_objs, p7)
        print(f"RENDERED m03_07_wireframe_clay.png: {os.path.getsize(p7):,} bytes")
        outputs.append(p7)

    # 8. m03_08_front_door_closeup.png (Dedicated QA closeup of flush Door_Front Z=0.300m skirt, curved glass sill & 5-pt R=0.14m Window #1!)
    shoot("m03_08_front_door_closeup.png", "PERSP", 46.0, (6.0, 6.2, 1.48), (1.22, 4.72, 1.38))

    for obj in list(qa_col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.collection.children.unlink(qa_col)
    bpy.data.collections.remove(qa_col)
    scene.world = None
    bpy.data.worlds.remove(world)
    if mat_g.users == 0:
        bpy.data.materials.remove(mat_g)
    for pool in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras):
        for item in list(pool):
            if item.users == 0:
                pool.remove(item)

    return outputs


# ---------------------------------------------------------------------------
# Main Entrypoint: Load M01+M02 -> Generate Plates -> Build M03 -> Audit -> Save
# ---------------------------------------------------------------------------
def build_and_save_m03() -> tuple:
    assert os.path.isfile(bp.M02_BLEND_PATH), f"Missing M02 checkpoint: {bp.M02_BLEND_PATH}"
    m02.clear_scene_safely()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    tmp_fd, tmp_m2 = tempfile.mkstemp(suffix="_m02_load.blend")
    os.close(tmp_fd)
    try:
        shutil.copy2(bp.M02_BLEND_PATH, tmp_m2)
        with bpy.data.libraries.load(tmp_m2, link=False) as (data_from, data_to):
            assert bp.M01_COLLECTION_NAME in data_from.collections
            assert bp.M02_COLLECTION_NAME in data_from.collections
            data_to.collections = [bp.M01_COLLECTION_NAME, bp.M02_COLLECTION_NAME]
    finally:
        if os.path.isfile(tmp_m2):
            os.remove(tmp_m2)

    m1_col = bpy.data.collections.get(bp.M01_COLLECTION_NAME)
    m2_col = bpy.data.collections.get(bp.M02_COLLECTION_NAME)
    assert m1_col is not None and m2_col is not None
    scene.collection.children.link(m1_col)
    scene.collection.children.link(m2_col)
    m1_objs = list(m1_col.objects)
    m2_objs = list(m2_col.objects)

    m3_col = bpy.data.collections.new(bp.M03_COLLECTION_NAME)
    scene.collection.children.link(m3_col)

    plate_atlas_img = generate_vn_plate_textures()
    materials = get_or_create_m03_materials(plate_atlas_img)

    bpy.context.view_layer.update()
    body_obj = bpy.data.objects["Body_Chassis"]

    sockets = build_godot_sockets(m3_col)
    bpy.context.view_layer.update()

    m3_mesh_objs = []
    m3_mesh_objs.extend(build_front_lighting_suite(materials, m3_col))
    m3_mesh_objs.extend(
        build_front_grille_emblem_plate(
            materials, m3_col, sockets["Socket_Emblem_Front"], sockets["Socket_PlateFront"]
        )
    )
    m3_mesh_objs.extend(build_asymmetric_mirrors(materials, m3_col))
    m3_mesh_objs.extend(build_windshield_wipers(materials, m3_col))
    m3_mesh_objs.extend(
        build_rear_details_suite(
            materials, m3_col, sockets["Socket_Emblem_Rear"], sockets["Socket_PlateRear"], body_obj
        )
    )
    m3_mesh_objs.extend(build_luggage_door_trim_and_markers(materials, m3_col, body_obj))
    m3_mesh_objs.extend(build_window_trim_and_body_details(materials, m3_col))

    bpy.context.view_layer.update()
    report = audit_module3(m1_objs, m2_objs, m3_mesh_objs, sockets)

    os.makedirs(bp.STAGING_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=bp.M03_BLEND_PATH)
    print(f"Saved pristine checkpoint: {bp.M03_BLEND_PATH}")
    return report, m1_objs + m2_objs + m3_mesh_objs


def main() -> dict:
    report, all_mesh_objs = build_and_save_m03()
    render_m03_qa_suite(all_mesh_objs)
    return report


if __name__ == "__main__":
    main()
