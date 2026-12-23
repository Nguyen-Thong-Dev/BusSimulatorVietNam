#!/usr/bin/env python3
"""Module 2 (Rev 2) Builder for Bluesky 45-Seat Coach (bluesky_45).

Loads pristine Module 1 checkpoint (bluesky_45_m01.blend, preserving M01_Chassis_Wheels
100% untouched) and builds authentic Thaco Bluesky TB120S-inspired sculpted exterior
inside Collection 'M02_Exterior_Shell':
  1. Body_Chassis        : Sculpted parametric unibody (zero box-stacking):
                           - Integrated high-brow front roof (8-row R~0.44m forehead dome
                             sweeping continuously to Z=3.550m at Y=+4.75m, full width
                             with R~0.36m rounded shoulders, running to Y=-0.35m then
                             stepping smoothly down via aerodynamic S-curve to Z=3.260m
                             at Y=-1.15m..rear).
                           - Refined 0.88m passenger window band (Z in [1.860..2.740m]),
                             wrap-around glossy black A-pillars (mat_trim_black), wide
                             rounded-corner arched windshield (|X|~1.13m), signature
                             16cm slanted painted B-pillar sword on BOTH sides with soft
                             S-curve root fillet into Z=1.860m, slim rear D-pillar
                             (glass extends to Y=-5.78m).
                           - Organic 16-pt Cat-Eye headlight pockets (|X|=0.52..1.19m,
                             Z=0.62..1.06m), rounded-corner inverted-trapezoid grille
                             (Z=0.58..0.86m), front bumper character crease, rounded
                             lower intake & angled trapezoid fog-lamp pockets.
                           - Wide V-curved glossy black rear glass surround (|X|<=1.16m,
                             Z=2.02..2.90m) framing rounded inverted-trapezoid rear window,
                             smooth flush integrated rear roof spoiler (zero pointy ears!)
                             with high-mount brake pocket, bold slanted-top wrap-around
                             rear taillight pockets (Z=0.50..1.16->0.96m), wide rounded
                             engine grille, rounded plate recess & rear bumper crease.
                           - 4x24-seg circular wheel arches with concentric quad rings,
                             stamped 1.4cm flared brows & 3.2cm inward flanges mating M1.
                           - Watertight hollow cabin shell + 3-step Front Stepwell.
  2. Roof_AC_Pod         : Flush low-profile condenser louver hatch seated cleanly on the
                           Z=3.550m high-brow roof deck (Y in [-0.50..+3.20m], Z<=3.575m).
  3. Glass_Exterior      : Wide arched rounded-corner windshield, 7-pane side glazing
                           (Z=1.86..2.74m) + low driver window, rounded trapezoid rear
                           glass, inset 7mm inside rubber gaskets (0 Z-fighting).
  4. LuggageBay_Interior : Pass-through 3-bay luggage compartment (Z=0.380..1.350m).
  5. Door_Front          : Deep panoramic glass down to Z=0.84m + slim Z=1.48m transom bar,
                           Pivot at (1.210, 5.640, 1.500).
  6. Door_Front_Arm      : Twin-tube curved pneumatic pantograph door hinge arm,
                           Pivot at (1.060, 5.480, 0.720).
  7..12. LuggageDoor_L1..L3, LuggageDoor_R1..R3 : 6 curved watertight luggage bay doors
                           with realistic ergonomic handle pockets at Z in [0.66..0.74m]
                           (leaving Z~0.50m clear for M3 side marker reflectors),
                           Pivots at (+-1.215, Y_center, 1.340).

Strict Safety & QA Compliance:
  - NEVER calls bpy.ops.wm.read_factory_settings(). No PIL/Pillow.
  - Budget: M02 13,500-15,800 tris (hard <= 16,000); M1+M2 <= 24,000; materials <= 9.
  - 0 N-gons, 0 non-manifold edges, 0 inverted normals, Apply Scale (1,1,1), WeightedNormal.
  - Saves closed-doors checkpoint to bluesky_45_m02.blend & renders 8 Cycles QA PNGs.
"""

import math
import os
import shutil
import sys
import tempfile

import bpy
import bmesh
from mathutils import Euler, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import blueprint as bp  # noqa: E402

# ---------------------------------------------------------------------------
# Module 2 Material Slot Registry (4 New + 2 Reused M1 -> Total M1+M2 = 9 <= 9)
# ---------------------------------------------------------------------------
MAT_BODY = 0     # livery_body
MAT_GLASS = 1    # mat_glass_tinted
MAT_TRIM = 2     # mat_trim_black
MAT_AC = 3       # mat_ac_white
MAT_WELL = 4     # mat_wheelwell_dark (reused M1)
MAT_STEEL = 5    # mat_chassis_steel (reused M1)
MAT_ALLOY = 6    # mat_rim_alloy (reused M1 for OEM roof AC fan center hubs)


# ---------------------------------------------------------------------------
# Parametric Coach Surface Equations (Single Source of Truth — Bluesky Rev 2)
# ---------------------------------------------------------------------------
def flank_half_width(z: float) -> float:
    """Smooth automotive flank half-width |X(z)| for Z in [0.300..2.740].

    - Z in [0.300..0.440]: lower skirt tuck-in 1.225 -> 1.246m
    - Z in [0.440..1.860]: gentle convex barrel swell peaking at 1.250m around Z=1.15m,
                           easing cleanly to 1.242m at beltline Z=1.860m
    - Z in [1.860..2.740]: smooth convex window tumblehome 1.242 -> 1.202m
    """
    zc = max(0.300, min(2.740, z))
    if zc <= 0.440:
        t = (zc - 0.300) / 0.140
        return 1.225 + 0.021 * math.sin(0.5 * math.pi * t)
    if zc <= 1.860:
        t = (zc - 0.440) / 1.420
        return 1.246 * (1.0 - t) + 1.242 * t + 0.006 * math.sin(math.pi * t)
    t = (zc - 1.860) / (2.740 - 1.860)
    return 1.242 - 0.040 * (0.35 * t + 0.65 * t * t)


def side_window_bottom_z(y: float) -> float:
    """Authentic Bluesky rear window #7 smooth bottom upsweep (both sides):
    Z = 1.860m for Y >= -4.40m, curving smoothly upward via cubic smoothstep
    to Z = 2.000m at the slim D-pillar corner (Y = -5.78m)."""
    if y >= -4.40:
        return bp.BELTLINE_Z
    t = max(0.0, min(1.0, (-4.40 - y) / (-4.40 - bp.DPILLAR_Y_BOTTOM)))
    s = t * t * (3.0 - 2.0 * t)
    return bp.BELTLINE_Z + 0.140 * s


def door_front_front_edge_y(z: float) -> float:
    """Exact front jamb line of Door_Front on the flat right flank (strictly behind nose corner):
      - Z <= 1.175m: crisp vertical front edge at Y = 5.500m (leaves solid flush painted fender
        return strip ahead of door from Z=0.300..1.175m -> ZERO black wedge gap!)
      - Z >= 1.175m: parallel to raked black A-pillar at front_flank_seam_y(z) - 0.058m
        (C0 exact continuity at Z=1.175m: 5.558 - 0.058 = 5.500m!)."""
    if z <= 1.175:
        return 5.500
    return front_flank_seam_y(z) - 0.058


def door_front_glass_bottom_z(yf: float) -> float:
    """Smooth C1 upward-sweeping lower glass sill of Door_Front (0.860m rear -> 1.175m front)
    arriving 100% FLUSH & TANGENT to the lower black A-pillar line (Z=1.175m, ZERO step!)."""
    t_c = max(0.0, min(1.0, (yf - 0.10) / 0.90))
    s = t_c * t_c * (3.0 - 2.0 * t_c)
    return 0.860 + (1.175 - 0.860) * s


def driver_window_bottom_z(yf: float) -> float:
    """Smooth upward-sweeping lower glass sill of Left Driver Window matching ce4032dc.jpg."""
    t_c = max(0.0, min(1.0, yf))
    return 1.050 + 0.125 * (t_c ** 1.65)


def roof_step_factor(y: float) -> float:
    """Smooth aerodynamic S-curve blend between high front roof (1.0 for Y >= -0.35m)
    and lower rear roof (0.0 for Y <= -1.15m)."""
    if y >= bp.ROOF_STEP_Y_FRONT:
        return 1.0
    if y <= bp.ROOF_STEP_Y_REAR:
        return 0.0
    t = (y - bp.ROOF_STEP_Y_REAR) / (bp.ROOF_STEP_Y_FRONT - bp.ROOF_STEP_Y_REAR)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def roof_deck_z(y: float) -> float:
    """Integrated Bluesky roof deck centerline height: 3.550m front -> 3.260m rear."""
    return bp.ROOF_LOW_Z + (bp.ROOF_HIGH_Z - bp.ROOF_LOW_Z) * roof_step_factor(y)


def roof_profile_xz_at_y(ti: int, y: float) -> tuple:
    """Evaluate 26-span (ti = 0..26, 13 per half) integrated high-brow cantrail & roof profile.

    Half-profile (ti = 0..13 from left window top to centerline):
      - ti = 0     : window top (1.202, 2.740)
      - ti = 1     : upper painted side brow continuing tumblehome up to cantrail tangent
      - ti = 2..7  : 6 large smooth circular cantrail arc segments (R ~ 0.36m!)
      - ti = 7..13 : 6 gently crowned roof deck segments up to roof_deck_z(y) (3.550 / 3.260m)
    """
    sign = -1.0 if ti <= 13 else 1.0
    k = ti if ti <= 13 else (26 - ti)  # 0 (side) .. 13 (center)
    f = roof_step_factor(y)

    z_top = bp.ROOF_LOW_Z + (bp.ROOF_HIGH_Z - bp.ROOF_LOW_Z) * f     # 3.260 -> 3.550m
    z_brow = 2.910 + 0.145 * f                                        # 2.910 -> 3.055m (softer lower cantrail start!)
    x_brow = 1.192 - 0.016 * f                                        # 1.192 -> 1.176m
    rx = 0.355 + 0.025 * f                                            # 0.355 -> 0.380m (large smooth R~0.38m shoulder!)
    rz = (z_top - 0.024) - z_brow                                     # 0.326 -> 0.471m smooth generous dome!
    x_sh_top = x_brow - rx                                            # ~ 0.837 -> 0.796m

    if k == 0:
        return (sign * 1.202, 2.740)
    if k == 1:
        return (sign * x_brow, z_brow)
    if k <= 7:
        t = (k - 1) / 6.0  # 6 smooth circular cantrail arc segments!
        ang = t * (0.5 * math.pi)
        ax = x_sh_top + rx * math.cos(ang)
        z = z_brow + rz * math.sin(ang)
        return (sign * ax, z)
    t = (k - 7) / 6.0      # 6 smooth roof crown segments to centerline!
    ax = x_sh_top * (1.0 - t)
    z = (z_top - 0.022) + 0.022 * math.sin(0.5 * math.pi * t)
    return (sign * ax, z)


def roof_z_on_high_deck(abs_x: float) -> float:
    """Exact height Z of the high-brow front roof deck (f=1.0) for |X| <= 0.796m."""
    ax = min(0.796, max(0.0, abs_x))
    t = 1.0 - (ax / 0.796)
    return (bp.ROOF_HIGH_Z - 0.024) + 0.024 * math.sin(0.5 * math.pi * t)


def nose_center_y(z: float) -> float:
    """Vertical centerline profile Y_center(z) of the 2-axis curved Bluesky nose.

    - Z = 0.300 -> 5.936m (bumper chin)
    - Z = 0.560 -> 6.032m (+ 0.008m bumper crease = 6.0400m exact!)
    - Z = 1.260 -> 5.955m (windshield cowl)
    - Z = 1.260..2.875 -> 12-deg curved panoramic windshield (+2.4cm bow) to Y = 5.640m
    """
    zc = max(0.300, min(2.890, z))
    if zc <= 0.560:
        t = (zc - 0.300) / 0.260
        return 5.936 + 0.096 * math.sin(0.5 * math.pi * t)
    if zc <= 1.260:
        t = (zc - 0.560) / 0.700
        return 6.032 - 0.077 * (0.5 - 0.5 * math.cos(math.pi * t))
    t = (zc - 1.260) / (2.890 - 1.260)
    return 5.955 * (1.0 - t) + 5.640 * t + 0.024 * math.sin(math.pi * t)


def nose_crown_and_corner(z: float) -> tuple:
    """Smooth horizontal nose crown & rounded A-pillar corner radii."""
    zc = max(0.300, min(2.740, z))
    if zc <= 1.260:
        return (0.190, 0.230, 0.210)
    t = (zc - 1.260) / (2.740 - 1.260)
    s = 0.5 - 0.5 * math.cos(math.pi * t)
    return (0.190 - 0.045 * s, 0.230 - 0.015 * s, 0.210 - 0.045 * s)


def front_flank_seam_y(z: float) -> float:
    zc = max(0.300, min(2.740, z))
    yc = nose_center_y(zc)
    crown, _, ry = nose_crown_and_corner(zc)
    return yc - crown - ry


def eval_nose_xy(u: float, z: float, extra_y: float = 0.0) -> tuple:
    """Evaluate (x, y) across 2-axis curved front nose & 6-seg R=0.23m corner wrap."""
    sign = 1.0 if u >= 0.0 else -1.0
    au = min(1.0, abs(u))
    w = flank_half_width(min(2.740, z))
    yc = nose_center_y(min(2.890, z)) + extra_y
    crown, rx, ry = nose_crown_and_corner(min(2.740, z))
    x_flat = w - rx

    if au <= 0.60:
        t = au / 0.60
        x = sign * (x_flat * t)
        y = yc - crown * (t * t)
        return (x, y)

    ang = ((au - 0.60) / 0.40) * (0.5 * math.pi)
    x = sign * (x_flat + rx * math.sin(ang))
    y = (yc - crown - ry) + ry * math.cos(ang)
    return (x, y)


def rear_center_y(z: float) -> float:
    """Vertical centerline profile Y_center(z) of curved Bluesky rear tail.
    Lower bumper shelf steps cleanly aft -2.6cm at Z <= 0.50m to Y = -6.1400m exact!"""
    zc = max(0.300, min(3.160, z))
    if zc <= 0.500:
        t = (zc - 0.300) / 0.200
        return -6.098 - 0.016 * math.sin(0.5 * math.pi * t)
    if zc <= 1.250:
        t = (zc - 0.500) / 0.750
        return -6.114 + 0.010 * t
    t = (zc - 1.250) / (3.160 - 1.250)
    return -6.104 + 0.092 * (0.55 * t + 0.45 * t * t)


def rear_bumper_extra_y(u: float, z: float) -> float:
    """Stepped rear bumper aft protrusion (~2.6cm at Z <= 0.50m wrapping both corners)."""
    if z > 0.515:
        return 0.0
    au = abs(u)
    if au <= 0.70:
        w_bmp = 1.0
    elif au <= 0.96:
        w_bmp = 0.5 + 0.5 * math.cos(math.pi * (au - 0.70) / 0.26)
    else:
        w_bmp = 0.0
    if z <= 0.315:
        return -0.022 * w_bmp
    return -0.026 * w_bmp


def eval_rear_xy(u: float, z: float, extra_y: float = 0.0) -> tuple:
    """Evaluate (x, y) across curved rear tail & 6-seg R=0.20m rear corners."""
    sign = 1.0 if u >= 0.0 else -1.0
    au = min(1.0, abs(u))
    w = flank_half_width(min(2.740, z))
    yc = rear_center_y(min(3.160, z)) + extra_y
    crown = 0.070
    rx, ry = 0.200, 0.200
    x_flat = w - rx

    if au <= 0.60:
        t = au / 0.60
        x = sign * (x_flat * t)
        y = yc + crown * (t * t)
        return (x, y)

    ang = ((au - 0.60) / 0.40) * (0.5 * math.pi)
    x = sign * (x_flat + rx * math.sin(ang))
    y = (yc + crown + ry) - ry * math.cos(ang)
    return (x, y)


def rear_flank_seam_y(z: float) -> float:
    zc = max(0.300, min(2.740, z))
    return rear_center_y(zc) + 0.070 + 0.200


# ---------------------------------------------------------------------------
# Material Creation & Preservation (4 New + Reused M1 -> Total M1+M2 = 9)
# ---------------------------------------------------------------------------
def _make_pbr_material(
    name: str,
    hex_color: str,
    metallic: float,
    roughness: float,
    specular_ior: float = 0.5,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.06,
    alpha: float = 1.0,
    ior: float = 1.45,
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
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha

    mat.diffuse_color = (rgba[0], rgba[1], rgba[2], alpha)
    return mat


def get_or_create_m02_materials() -> list:
    livery = _make_pbr_material(
        "livery_body", "#F2F4F7",
        metallic=0.22, roughness=0.20, specular_ior=0.55,
        coat_weight=0.85, coat_roughness=0.06,
    )
    glass = _make_pbr_material(
        "mat_glass_tinted", "#102422",
        metallic=0.04, roughness=0.025, specular_ior=0.68,
        coat_weight=0.90, coat_roughness=0.015, alpha=0.46, ior=1.52,
    )
    bsdf_gl = next((n for n in glass.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_gl is not None and "Transmission Weight" in bsdf_gl.inputs:
        bsdf_gl.inputs["Transmission Weight"].default_value = 0.0
    # Glossy automotive black pillar trim / frit / lamp pocket surround
    trim = _make_pbr_material(
        "mat_trim_black", "#111317",
        metallic=0.06, roughness=0.34, specular_ior=0.45,
        coat_weight=0.45, coat_roughness=0.08,
    )
    ac_white = _make_pbr_material(
        "mat_ac_white", "#E8ECF0",
        metallic=0.08, roughness=0.28, specular_ior=0.50,
        coat_weight=0.30, coat_roughness=0.10,
    )
    well = bpy.data.materials.get("mat_wheelwell_dark") or _make_pbr_material(
        "mat_wheelwell_dark", "#131519", 0.0, 0.92, 0.20
    )
    steel = bpy.data.materials.get("mat_chassis_steel") or _make_pbr_material(
        "mat_chassis_steel", "#2D343E", 0.50, 0.46, 0.50
    )
    alloy = bpy.data.materials.get("mat_rim_alloy") or _make_pbr_material(
        "mat_rim_alloy", "#B8C0CA", 0.88, 0.24, 0.55
    )
    return [livery, glass, trim, ac_white, well, steel, alloy]


# ---------------------------------------------------------------------------
# Watertight BMesh Utilities (0 N-gons, 0 Non-Manifold, Outward Normals)
# ---------------------------------------------------------------------------
def clear_scene_safely() -> None:
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene_root = bpy.context.scene.collection
    for col in list(scene_root.children):
        scene_root.children.unlink(col)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for pool in (
        bpy.data.meshes, bpy.data.materials, bpy.data.lights,
        bpy.data.cameras, bpy.data.curves, bpy.data.images, bpy.data.worlds,
    ):
        for item in list(pool):
            if item.users == 0:
                pool.remove(item)


def _ensure_island_outward(bm: bmesh.types.BMesh, faces: list) -> None:
    if not faces:
        return
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    vol = 0.0
    for f in faces:
        verts = f.verts
        if len(verts) < 3:
            continue
        v0 = verts[0].co
        for i in range(1, len(verts) - 1):
            vol += v0.dot(verts[i].co.cross(verts[i + 1].co)) / 6.0
    if vol < -1e-9:
        bmesh.ops.reverse_faces(bm, faces=faces)


def _cap_ring_triangles(bm: bmesh.types.BMesh, ring: list, mat_idx: int, reverse: bool = False) -> list:
    n = len(ring)
    out = []
    lo, hi, toggle = 0, n - 1, True
    while hi - lo >= 2:
        if toggle:
            tri = (ring[lo], ring[lo + 1], ring[hi])
            lo += 1
        else:
            tri = (ring[lo], ring[hi - 1], ring[hi])
            hi -= 1
        toggle = not toggle
        if reverse:
            tri = (tri[0], tri[2], tri[1])
        f = bm.faces.new(tri)
        f.material_index = mat_idx
        f.smooth = True
        out.append(f)
    return out


def add_clean_box(
    bm: bmesh.types.BMesh,
    center: Vector,
    size: Vector,
    mat_idx: int,
) -> list:
    """Watertight 12-tri rectangular box (0 duplicate verts, 0 N-gons, outward normals)."""
    hx, hy, hz = size.x * 0.5, size.y * 0.5, size.z * 0.5
    cx, cy, cz = center.x, center.y, center.z
    r0 = [
        bm.verts.new(Vector((cx - hx, cy - hy, cz - hz))),
        bm.verts.new(Vector((cx + hx, cy - hy, cz - hz))),
        bm.verts.new(Vector((cx + hx, cy - hy, cz + hz))),
        bm.verts.new(Vector((cx - hx, cy - hy, cz + hz))),
    ]
    r1 = [
        bm.verts.new(Vector((cx - hx, cy + hy, cz - hz))),
        bm.verts.new(Vector((cx + hx, cy + hy, cz - hz))),
        bm.verts.new(Vector((cx + hx, cy + hy, cz + hz))),
        bm.verts.new(Vector((cx - hx, cy + hy, cz + hz))),
    ]
    faces = []
    for i in range(4):
        ni = (i + 1) % 4
        f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    for cap in ((r0[3], r0[2], r0[1], r0[0]), (r1[0], r1[1], r1[2], r1[3])):
        f = bm.faces.new(cap)
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    _ensure_island_outward(bm, faces)
    return faces


def add_solid_box_beveled(
    bm: bmesh.types.BMesh,
    center: Vector,
    size: Vector,
    chamfer: float,
    mat_idx: int,
) -> list:
    hx, hy, hz = size.x * 0.5, size.y * 0.5, size.z * 0.5
    cx, cy, cz = center.x, center.y, center.z
    c = min(chamfer, hx * 0.42, hz * 0.42)

    def sec(y):
        return [
            bm.verts.new(Vector((cx - hx + c, y, cz - hz))),
            bm.verts.new(Vector((cx + hx - c, y, cz - hz))),
            bm.verts.new(Vector((cx + hx, y, cz - hz + c))),
            bm.verts.new(Vector((cx + hx, y, cz + hz))),
            bm.verts.new(Vector((cx - hx, y, cz + hz))),
            bm.verts.new(Vector((cx - hx, y, cz - hz + c))),
        ]

    r0, r1 = sec(cy - hy), sec(cy + hy)
    faces = []
    for i in range(6):
        ni = (i + 1) % 6
        f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    faces.extend(_cap_ring_triangles(bm, r0, mat_idx, reverse=True))
    faces.extend(_cap_ring_triangles(bm, r1, mat_idx, reverse=False))
    _ensure_island_outward(bm, faces)
    return faces


def add_curved_solid_sheet(
    bm: bmesh.types.BMesh,
    outer_grid: list,
    inner_grid: list,
    mat_outer: int,
    mat_inner: int,
    mat_rim: int,
    outer_face_mat_fn=None,
    inner_face_mat_fn=None,
) -> list:
    """Create a 100% watertight solid thick curved sheet from matching (n_r x n_c) grids."""
    n_r = len(outer_grid)
    n_c = len(outer_grid[0])
    vo = [[bm.verts.new(outer_grid[r][c]) for c in range(n_c)] for r in range(n_r)]
    vi = [[bm.verts.new(inner_grid[r][c]) for c in range(n_c)] for r in range(n_r)]

    faces = []
    edge_count = {}
    edge_verts = {}

    for r in range(n_r - 1):
        for c in range(n_c - 1):
            a, b, d, e = vo[r][c], vo[r][c + 1], vo[r + 1][c + 1], vo[r + 1][c]
            ai, bi, di, ei = vi[r][c], vi[r][c + 1], vi[r + 1][c + 1], vi[r + 1][c]
            mo = outer_face_mat_fn(r, c) if outer_face_mat_fn else mat_outer
            mi = inner_face_mat_fn(r, c) if inner_face_mat_fn else mat_inner

            fo = bm.faces.new((a, b, d, e))
            fo.material_index = mo
            fo.smooth = True
            faces.append(fo)

            fi = bm.faces.new((ei, di, bi, ai))
            fi.material_index = mi
            fi.smooth = True
            faces.append(fi)

            for (k0, k1, v0o, v1o, v0i, v1i) in (
                ((r, c), (r, c + 1), a, b, ai, bi),
                ((r, c + 1), (r + 1, c + 1), b, d, bi, di),
                ((r + 1, c + 1), (r + 1, c), d, e, di, ei),
                ((r + 1, c), (r, c), e, a, ei, ai),
            ):
                undir = (k0, k1) if k0 < k1 else (k1, k0)
                edge_count[undir] = edge_count.get(undir, 0) + 1
                edge_verts[undir] = (v0o, v1o, v0i, v1i)

    for undir, cnt in edge_count.items():
        if cnt == 1:
            v0o, v1o, v0i, v1i = edge_verts[undir]
            fr = bm.faces.new((v1o, v0o, v0i, v1i))
            fr.material_index = mat_rim
            fr.smooth = True
            faces.append(fr)

    _ensure_island_outward(bm, faces)
    return faces


def finalize_m02_object(
    name: str,
    bm: bmesh.types.BMesh,
    pivot: Vector,
    materials: list,
    collection,
    sharp_angle_deg: float = bp.M01_SHARP_ANGLE_DEG,
):
    if pivot.length > 1e-9:
        for v in bm.verts:
            v.co -= pivot

    bm.normal_update()
    sharp_rad = math.radians(sharp_angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            f0, f1 = e.link_faces[0], e.link_faces[1]
            if e.calc_face_angle(0.0) > sharp_rad:
                e.smooth = False
            elif f0.material_index != f1.material_index and (
                f0.material_index == MAT_TRIM or f1.material_index == MAT_TRIM
            ):
                # Keep wrap-around black A-pillar & black rear surround seamlessly smooth!
                if e.calc_face_angle(0.0) > math.radians(24.0):
                    e.smooth = False
        else:
            e.smooth = False

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for mat in materials:
        mesh.materials.append(mat)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = pivot
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    collection.objects.link(obj)

    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.weight = 50
    wn.keep_sharp = True
    return obj


# ---------------------------------------------------------------------------
# Pure Quad/Tri Rational-Arc Rounded-Corner Pocket Extrusion (0 Booleans, 0 N-gons!)
# ---------------------------------------------------------------------------
def extrude_recessed_pocket(
    bm: bmesh.types.BMesh,
    target_faces: list,
    bevel_inset: float,
    bevel_depth: float,
    pocket_depth: float,
    mat_lip: int,
    mat_inner: int,
    fillet_radius: float = 0.028,
    corner_segs: int = 3,
) -> None:
    """Replace a connected quad patch on a curved outer shell with a true multi-segment
    circular-fillet recessed pocket (3-4 curved segments per corner, 0 45-deg octagon chops,
    0 N-gons, 0 non-manifold edges, 100% outward normals!)."""
    valid_faces = [f for f in target_faces if f.is_valid]
    if not valid_faces:
        return

    face_set = set(valid_faces)
    bm.normal_update()

    # 1. Extract ordered CCW outer boundary loop & per-vertex outward surface normals
    next_map = {}
    v_normals = {}
    for f in valid_faces:
        fn = f.normal.copy()
        for loop in f.loops:
            v0 = loop.vert
            v_normals[v0] = v_normals.get(v0, Vector((0.0, 0.0, 0.0))) + fn
            if sum(1 for lf in loop.edge.link_faces if lf in face_set) == 1:
                next_map[v0] = loop.link_loop_next.vert

    if not next_map:
        return

    start_v = next(iter(next_map))
    outer_loop = []
    cur = start_v
    for _ in range(len(next_map) + 2):
        outer_loop.append(cur)
        cur = next_map[cur]
        if cur == start_v:
            break
    if len(outer_loop) < 4:
        return

    n_out = len(outer_loop)
    outer_set = set(outer_loop)
    for v in outer_loop:
        v_normals[v] = v_normals[v].normalized() if v_normals[v].length > 1e-6 else Vector((0.0, 1.0, 0.0))

    # Collect purely interior verts & edges before removing valid_faces
    interior_verts = set()
    for f in valid_faces:
        for v in f.verts:
            if v not in outer_set:
                interior_verts.add(v)
    for f in valid_faces:
        bm.faces.remove(f)
    for v in interior_verts:
        if v.is_valid:
            bm.verts.remove(v)
    # Remove any dangling interior edges between outer verts
    for i in range(n_out):
        v0 = outer_loop[i]
        for e in list(v0.link_edges):
            if len(e.link_faces) == 0:
                bm.edges.remove(e)

    # 2. Build beveled & rational-circular-fillet inner lip loop (3 smooth curved arc segments per corner!)
    lip_groups = []   # per outer vertex i: list of 1 (straight) or (corner_segs+1) (fillet arc) BMVerts
    lip_normals = {}  # lip BMVert -> local outward surface normal

    for i in range(n_out):
        v_prev = outer_loop[(i - 1) % n_out]
        v_cur = outer_loop[i]
        v_next = outer_loop[(i + 1) % n_out]
        n_i = v_normals[v_cur]

        e_in = v_prev.co - v_cur.co
        e_out = v_next.co - v_cur.co
        len_in = e_in.length
        len_out = e_out.length
        u_in = e_in / max(len_in, 1e-6)
        u_out = e_out / max(len_out, 1e-6)

        # Inward tangent perpendicular to boundary in tangent plane (CCW outer -> inward is n x tang)
        t_prev = (-u_in).normalized()
        t_next = u_out.normalized()
        in_prev = n_i.cross(t_prev)
        in_next = n_i.cross(t_next)
        if in_prev.length > 1e-6:
            in_prev.normalize()
        if in_next.length > 1e-6:
            in_next.normalize()

        cos_ang = max(-1.0, min(1.0, u_in.dot(u_out)))
        # Detect geometric corner (interior angle < ~130 deg -> cos_ang > -0.64)
        is_corner = (fillet_radius > 0.002 and corner_segs >= 2 and cos_ang > -0.64)

        if not is_corner:
            in_avg = in_prev + in_next
            if in_avg.length > 1e-6:
                in_avg.normalize()
            else:
                in_avg = in_prev
            p_lip = v_cur.co + in_avg * bevel_inset - n_i * bevel_depth
            vl = bm.verts.new(p_lip)
            lip_groups.append([vl])
            lip_normals[vl] = n_i
        else:
            # Corner apex shifted inward by bevel_inset along both walls, then filleted by exact circular arc!
            bis = (in_prev + in_next)
            if bis.length > 1e-6:
                bis.normalize()
                sin_h = max(0.35, bis.dot(in_prev))
                p_apex = v_cur.co + bis * (bevel_inset / sin_h) - n_i * bevel_depth
            else:
                p_apex = v_cur.co - n_i * bevel_depth

            r_eff = min(fillet_radius, 0.36 * len_in, 0.36 * len_out)
            p_a = p_apex + u_in * r_eff
            p_b = p_apex + u_out * r_eff
            w_arc = 0.70710678  # exact rational quadratic Bezier weight for circular arc!

            arc_verts = []
            for s in range(corner_segs + 1):
                t = s / float(corner_segs)
                mt = 1.0 - t
                w0 = mt * mt
                w1 = 2.0 * w_arc * mt * t
                w2 = t * t
                p_arc = (w0 * p_a + w1 * p_apex + w2 * p_b) / (w0 + w1 + w2)
                va = bm.verts.new(p_arc)
                arc_verts.append(va)
                lip_normals[va] = n_i
            lip_groups.append(arc_verts)

    # 3. Stitch outer_loop -> lip_loop (pure quads along edges + pure triangles around fillet arcs!)
    for i in range(n_out):
        ni = (i + 1) % n_out
        v_o0, v_o1 = outer_loop[i], outer_loop[ni]
        grp0, grp1 = lip_groups[i], lip_groups[ni]

        # Main edge quad connecting outer edge i->ni to lip_last[i] -> lip_first[ni]
        fq = bm.faces.new((v_o0, v_o1, grp1[0], grp0[-1]))
        fq.material_index = mat_lip
        fq.smooth = True

        # Corner fillet fan triangles at corner i (exact outward CCW winding!)
        if len(grp0) > 1:
            for k in range(len(grp0) - 1):
                ft = bm.faces.new((v_o0, grp0[k + 1], grp0[k]))
                ft.material_index = mat_lip
                ft.smooth = True

    # Flatten lip_loop in CCW order and extrude smoothly inward by -pocket_depth
    lip_loop = [v for grp in lip_groups for v in grp]
    n_lip = len(lip_loop)
    floor_loop = []
    for vl in lip_loop:
        nl = lip_normals[vl]
        floor_loop.append(bm.verts.new(vl.co - nl * pocket_depth))

    for i in range(n_lip):
        ni = (i + 1) % n_lip
        fw = bm.faces.new((lip_loop[i], lip_loop[ni], floor_loop[ni], floor_loop[i]))
        fw.material_index = mat_inner
        fw.smooth = True

    # Cap recessed pocket floor cleanly with pure triangles (curved center hub -> follows nose/rear arc!)
    c_floor = sum((v.co for v in floor_loop), Vector((0.0, 0.0, 0.0))) / float(n_lip)
    # Slightly bow pocket floor center outward along mean normal to match curved nose/rear smoothly
    n_avg = sum((lip_normals[v] for v in lip_loop), Vector((0.0, 0.0, 0.0)))
    if n_avg.length > 1e-6:
        n_avg.normalize()
    vc = bm.verts.new(c_floor)
    for i in range(n_lip):
        ni = (i + 1) % n_lip
        fc = bm.faces.new((floor_loop[i], floor_loop[ni], vc))
        fc.material_index = mat_inner
        fc.smooth = True


# ---------------------------------------------------------------------------
# Wheel Arch 24-Segment Concentric Pure-Quad Cutout with Stamped 1.4cm Flare
# ---------------------------------------------------------------------------
def _build_wheel_arch_quad_patch(
    bm: bmesh.types.BMesh,
    side_sign: float,
    axle_y: float,
    y_rear: float,
    y_front: float,
    z_rows_lower: list,
    vert_lookup: dict,
    outer_faces_list: list,
) -> list:
    r_arch = bp.WHEEL_ARCH_RADIUS_F  # 0.585m
    z_c = bp.TIRE_RADIUS             # 0.510m
    sin_a0 = (bp.SKIRT_BOTTOM_Z - z_c) / r_arch
    a_front = math.asin(sin_a0)
    a_rear = math.pi - a_front

    outer_perim = []
    for zi in range(len(z_rows_lower)):
        outer_perim.append(vert_lookup[(side_sign, "arch_edge", y_rear, z_rows_lower[zi])])
    z_top = z_rows_lower[-1]
    for ti in range(1, 10):
        outer_perim.append(vert_lookup[(side_sign, "arch_top", axle_y, ti)])
    outer_perim.append(vert_lookup[(side_sign, "arch_edge", y_front, z_top)])
    for zi in range(len(z_rows_lower) - 2, -1, -1):
        outer_perim.append(vert_lookup[(side_sign, "arch_edge", y_front, z_rows_lower[zi])])

    assert len(outer_perim) == 25

    # Stamped rounded automotive wheel brow: subtle -2mm crease -> crisp +1.2cm flare -> soft lip
    # Peak |X| strictly <= 1.261m (<= 1.262m cap!)
    ring_specs = [
        (0.646, -0.002),  # subtle stamped fender character trough
        (0.606, +0.013),  # rounded 1.5cm total relief wheel-arch brow crest!
        (r_arch, 0.000),  # crisp arch opening edge matching M1 R=0.585m 1:1
    ]
    rings = []
    for (rad, flare_dx) in ring_specs:
        ring = []
        for i in range(25):
            ang = a_rear + (a_front - a_rear) * (i / 24.0)
            y = axle_y + rad * math.cos(ang)
            z = max(bp.SKIRT_BOTTOM_Z, z_c + rad * math.sin(ang))
            if i == 0 or i == 24:
                z = bp.SKIRT_BOTTOM_Z
            flare_fade = math.sin(math.pi * (i / 24.0)) ** 0.50
            x_abs = min(1.261, flank_half_width(z) + flare_dx * flare_fade)
            ring.append(bm.verts.new(Vector((side_sign * x_abs, y, z))))
        rings.append(ring)

    all_rings = [outer_perim] + rings
    for ri in range(len(all_rings) - 1):
        r0, r1 = all_rings[ri], all_rings[ri + 1]
        for i in range(24):
            quad = (r0[i], r0[i + 1], r1[i + 1], r1[i]) if side_sign > 0 else (r0[i + 1], r0[i], r1[i], r1[i + 1])
            f = bm.faces.new(quad)
            f.material_index = MAT_BODY
            f.smooth = True
            outer_faces_list.append(f)

    return rings[-1]


def _build_3step_front_stepwell(bm: bmesh.types.BMesh) -> None:
    """Watertight 3-step boarding staircase inside right front doorway (Y in [4.62..5.50], Z=0.31->0.96m)
    with solid rear bulkhead at Y=4.615m anchoring Door_Front_Arm (rearward swing-plug hinge!)."""
    steps = [
        (0.96, 1.19, 0.31, 0.37),
        (0.80, 0.99, 0.31, 0.57),
        (0.64, 0.83, 0.31, 0.77),
        (0.46, 0.67, 0.31, 0.96),
    ]
    for (x0, x1, z0, z1) in steps:
        add_clean_box(
            bm,
            center=Vector((0.5 * (x0 + x1), 5.06, 0.5 * (z0 + z1))),
            size=Vector((x1 - x0, 0.88, z1 - z0)),
            mat_idx=MAT_WELL,
        )
        add_clean_box(
            bm,
            center=Vector((x1 - 0.016, 5.06, z1 + 0.004)),
            size=Vector((0.028, 0.84, 0.012)),
            mat_idx=MAT_STEEL,
        )
    # Rear stepwell bulkhead (Y=4.615m, hosts Door_Front_Arm pivot at (1.06, 4.74, 0.72)!)
    add_clean_box(
        bm, center=Vector((0.83, 4.615, 0.64)), size=Vector((0.76, 0.032, 0.68)),
        mat_idx=MAT_WELL,
    )
    # Front stepwell bulkhead (Y=5.510m, flush behind painted white front fender jamb!)
    add_clean_box(
        bm, center=Vector((0.83, 5.515, 0.64)), size=Vector((0.76, 0.032, 0.68)),
        mat_idx=MAT_WELL,
    )


# ---------------------------------------------------------------------------
# Part 1: Master Bluesky TB120S Sculpted Unibody (`Body_Chassis`)
# ---------------------------------------------------------------------------
def build_body_chassis_bluesky(materials: list, collection):
    """Build Rev 2 Thaco Bluesky TB120S unibody on a 26-span unified grid (13 per half:
    7 front/rear face + 6 corner wrap; 6 cantrail + 6 crown + 1 side-brow on roof)."""
    bm = bmesh.new()
    outer_faces = []
    vert_lookup = {}

    # Lower 8 Z-rows (7 spans -> 7 + 10 + 7 = 24 exact wheel arch boundary!)
    z_lower = [0.300, 0.355, 0.525, 0.580, 0.720, 0.860, 1.050, 1.340]
    # Upper 6 Z-rows (Z = 1.60 .. 2.740m -> refined 0.88m window height 1.860..2.740!)
    z_upper_fixed = [1.600, 1.860, 2.080, 2.340, 2.580, 2.740]
    z_all_fixed = z_lower + z_upper_fixed  # 14 rows (0..13)

    # 26-span horizontal parameter u across Nose & Rear (27 verts, 13 per half: 7 face + 6 corner)
    u_pos = [
        0.000, 0.115, 0.220, 0.295, 0.335, 0.395, 0.495, 0.600,
        0.6667, 0.7333, 0.8000, 0.8667, 0.9333, 1.0000,
    ]
    u_full = [-u for u in reversed(u_pos[1:])] + u_pos  # 27 verts, 26 spans (-1 .. +1)
    n_u = len(u_full)  # 27

    # Longitudinal Y stations (Rear -> Front):
    # Includes 3 smooth Window #7 upsweep stations (-5.32, -4.86, -4.40) for Z: 1.86 -> 2.00m,
    # 5 smooth S-curve roof step-down stations in [-1.15 .. -0.35],
    # slim D-pillar at Y = -5.78/-5.68, and slanted 16cm painted B-pillar at Y = 4.32..4.64!
    y_rear_upsweep = [-5.32, -4.86, -4.40]
    y_arch_r_top = [-3.68 + (i / 10.0) * (-2.02 - (-3.68)) for i in range(11)]
    # Lean flat-deck luggage bay stations (-2.02 .. +2.50) preserving full 5-span roof S-curve!
    y_lug_stations = [-2.02, -1.15, -0.95, -0.75, -0.55, -0.35, 1.05, 2.50]
    y_arch_f_top = [2.50 + (i / 10.0) * (4.10 - 2.50) for i in range(11)]
    # B-pillar & ultra-smooth 5-point circular quarter-arc fillet (R=0.14m) on Window #1!
    # Strictly monotonic in Y at ALL Z (Door_Front rear edge shifted cleanly to Y=4.62m):
    #   4.10 < 4.15 < 4.20 < 4.25 < 4.30 < 4.33..4.46 (B-pillar rear) < 4.47..4.60 (B-pillar front) < 4.62
    y_bpillar_stations = [4.10, 4.15, 4.20, 4.25, 4.30, 4.46, 4.60, 4.62]

    upper_y_specs = (
        [("rear_frac", 0.0), ("dpillar", 0.0)]
        + [("fixed", y) for y in y_rear_upsweep]           # -5.32, -4.86, -4.40 (Window #7 upsweep!)
        + [("fixed", y) for y in y_arch_r_top[:-1]]        # -3.68 .. (10 spans to -2.02)
        + [("fixed", y) for y in y_lug_stations[:-1]]      # -2.02 .. (7 spans incl. roof S-step!)
        + [("fixed", y) for y in y_arch_f_top[:-1]]        # +2.50 .. (10 spans to +4.10)
        + [("fixed", y) for y in y_bpillar_stations[:-1]]  # +4.10 .. (7 spans to +4.62)
        + [("door_frac", f) for f in (0.0, 0.34, 0.68, 1.0)]  # Y = 4.62 .. door_front_front_edge_y(z)
        + [("front_seam", 1.0)]                                # Y = front_flank_seam_y(z) (flush fender/A-pillar jamb!)
    )
    n_uy = len(upper_y_specs)
    idx_dpillar = 1
    idx_up1 = 2
    idx_up2 = 3
    idx_up3 = 4
    idx_arch_r0 = 5
    idx_arch_r1 = idx_arch_r0 + 10
    idx_lug0 = idx_arch_r1
    idx_lug1 = idx_lug0 + (len(y_lug_stations) - 1)
    idx_arch_f0 = idx_lug1
    idx_arch_f1 = idx_arch_f0 + 10
    idx_sf1 = idx_arch_f1 + 1         # Y = 4.15 (circular arc fillet pt 1)
    idx_sf2 = idx_arch_f1 + 2         # Y = 4.20 (circular arc fillet pt 2)
    idx_sf3 = idx_arch_f1 + 3         # Y = 4.25 (circular arc fillet pt 3)
    idx_sf4 = idx_arch_f1 + 4         # Y = 4.30 (circular arc fillet pt 4, strictly < 4.33 at Z=2.74!)
    idx_bp_rear = idx_arch_f1 + 5     # B-pillar slanted rear edge (4.46 bot -> 4.33 top!)
    idx_bp_front = idx_arch_f1 + 6    # B-pillar slanted front edge (4.60 bot -> 4.47 top!)
    idx_door0 = idx_arch_f1 + 7       # Vertical Door_Front rear hinge edge (Y = 4.620 exact!)
    idx_door1 = idx_door0 + 3         # Flush Door_Front front jamb (Y = door_front_front_edge_y(z)!)

    def eval_upper_y(yi: int, z: float) -> float:
        kind, val = upper_y_specs[yi]
        if kind == "dpillar":
            z_dp_bot = side_window_bottom_z(bp.DPILLAR_Y_BOTTOM)  # 2.000m!
            if z <= z_dp_bot:
                return bp.DPILLAR_Y_BOTTOM
            t = (z - z_dp_bot) / (bp.WINDOW_TOP_Z - z_dp_bot)
            return bp.DPILLAR_Y_BOTTOM + t * (bp.DPILLAR_Y_TOP - bp.DPILLAR_Y_BOTTOM)
        if kind == "rear_frac":
            y0 = rear_flank_seam_y(min(2.740, z))
            return y0 + val * (-3.68 - y0)
        if kind == "door_frac":
            y1 = door_front_front_edge_y(min(2.740, z))
            return 4.620 + val * (y1 - 4.620)
        if kind == "front_seam":
            return front_flank_seam_y(min(2.740, z))
        # Slanted painted B-pillar columns (14cm wide sword strictly > 4.30 and < 4.62 at EVERY Z!)
        if yi == idx_bp_rear:
            if z <= 1.340:
                return 4.460
            t = min(1.0, (z - 1.340) / (bp.WINDOW_TOP_Z - 1.340))
            return 4.460 - 0.130 * (0.25 * t + 0.75 * (0.5 - 0.5 * math.cos(math.pi * t)))  # -> 4.330!
        if yi == idx_bp_front:
            if z <= bp.SCURVE_LOW_Z:
                return 4.600
            t = min(1.0, (z - bp.SCURVE_LOW_Z) / (bp.WINDOW_TOP_Z - bp.SCURVE_LOW_Z))
            return 4.600 - 0.130 * (0.25 * t + 0.75 * (0.5 - 0.5 * math.cos(math.pi * t)))  # -> 4.470!
        return val

    # ------------------------------------------------------------------
    # 1. Both Side Flanks (Left=-1, Right=+1) + Slanted B-Pillar + 4x24-Seg Arches
    # ------------------------------------------------------------------
    arch_lip_rings = {}
    flank_front_edge = {}
    flank_rear_edge = {}
    flank_top_row = {}

    for side in (-1.0, 1.0):
        ugrid = [[None] * n_uy for _ in range(7)]

        for yi in range(n_uy):
            if yi in (0, idx_dpillar, idx_up1, idx_up2, idx_up3):
                # Smooth Window #7 upsweep Z: 1.860m (Y=-4.40) -> 2.000m (Y=-5.78 D-pillar)
                yv_ref = bp.DPILLAR_Y_BOTTOM if yi <= idx_dpillar else upper_y_specs[yi][1]
                z_b = side_window_bottom_z(yv_ref)
                z_col = [
                    1.340,
                    0.5 * (1.340 + z_b),
                    z_b,
                    z_b + 0.25 * (2.740 - z_b),
                    z_b + 0.54 * (2.740 - z_b),
                    z_b + 0.82 * (2.740 - z_b),
                    2.740,
                ]
            elif yi <= idx_arch_f1:
                z_col = [1.340, 1.600, 1.860, 2.080, 2.340, 2.580, 2.740]
            elif yi == idx_sf1:
                # 5-point true circular fillet R=0.14m on Window #1 front-bottom corner (pt 1: tangent lift)
                z_col = [1.340, 1.604, 1.868, 2.088, 2.344, 2.582, 2.740]
            elif yi == idx_sf2:
                # Circular fillet pt 2 (+3.0cm curve)
                z_col = [1.340, 1.615, 1.890, 2.106, 2.354, 2.587, 2.740]
            elif yi == idx_sf3:
                # Circular fillet pt 3 (+6.8cm curve)
                z_col = [1.340, 1.630, 1.928, 2.140, 2.375, 2.596, 2.740]
            elif yi == idx_sf4:
                # Circular fillet pt 4 (+11.8cm smooth tangent into B-pillar)
                z_col = [1.340, 1.648, 1.978, 2.182, 2.400, 2.605, 2.740]
            elif yi == idx_bp_rear:
                # Rear edge of slanted painted B-pillar: smooth curved transition into R=0.14m arc
                z_col = [1.220, 1.600, 2.045, 2.230, 2.425, 2.610, 2.740]
            elif yi == idx_bp_front:
                z_col = [0.860, 1.050, 1.480, 1.880, 2.260, 2.560, 2.740]
            else:
                # Smooth upward curved sill arriving at EXACT Z=1.175m on BOTH idx_door1 & front_seam!
                kind_y, val_y = upper_y_specs[yi]
                if kind_y == "front_seam" or (side > 0 and yi == idx_door1):
                    z_sill = 1.175
                else:
                    ff = val_y * 0.94 if kind_y == "door_frac" else 0.0
                    z_sill = driver_window_bottom_z(ff)
                z_col = [0.860, z_sill, 1.480, 1.880, 2.260, 2.560, 2.740]

            for ri, z in enumerate(z_col):
                y = eval_upper_y(yi, z)
                v = bm.verts.new(Vector((side * flank_half_width(z), y, z)))
                ugrid[ri][yi] = v
                if ri == 0 and upper_y_specs[yi][0] == "fixed":
                    yv = upper_y_specs[yi][1]
                    for ay in (-3.68, -2.02, 2.50, 4.10):
                        if abs(yv - ay) < 1e-4:
                            vert_lookup[(side, "arch_edge", ay, 1.340)] = v

        for ti in range(1, 10):
            vert_lookup[(side, "arch_top", bp.REAR_AXLE_Y, ti)] = ugrid[0][idx_arch_r0 + ti]
            vert_lookup[(side, "arch_top", bp.FRONT_AXLE_Y, ti)] = ugrid[0][idx_arch_f0 + ti]

        # Stitch upper flank faces:
        # - Main 7-pane passenger window: OPEN for yi in [1 .. idx_bp_rear-1], ri >= 2 (Z = 1.86..2.74m!)
        # - Slanted White Painted B-Pillar (yi == idx_bp_rear): SOLID livery_body ALL THE WAY UP!
        # - Wedge between B-pillar front & Door_Front (yi == idx_bp_front):
        #     * Left (-X): OPEN for ri >= 1 (Z = 1.050..2.740m driver window right up to B-pillar!)
        #     * Right (+X): SOLID glossy MAT_TRIM for ri >= 1 (sleek black filler behind Door_Front!)
        # - Ahead of Door_Front rear (yi >= idx_door0):
        #     * Left (-X): OPEN for ri >= 1 (low driver window Z = 1.050..2.740m!)
        #     * Right (+X): COMPLETELY OPEN for Door_Front (Z = 0.33..2.74m!)
        for yi in range(n_uy - 1):
            for ri in range(6):
                is_open = False
                face_mat = MAT_BODY

                if idx_dpillar <= yi < idx_bp_rear:
                    if ri >= 2:
                        is_open = True
                elif yi == idx_bp_rear:
                    # Iconic 16cm slanted painted B-pillar sword (solid livery_body!)
                    is_open = False
                    face_mat = MAT_BODY
                elif yi == idx_bp_front:
                    if side < 0:
                        if ri >= 1:
                            is_open = True
                    else:
                        is_open = False
                        face_mat = MAT_TRIM if ri >= 1 else MAT_BODY
                elif idx_door0 <= yi < idx_door1:
                    if side < 0:
                        if ri >= 1:
                            is_open = True
                    else:
                        is_open = True
                elif yi >= idx_door1:
                    if side < 0:
                        if ri >= 1:
                            is_open = True
                    else:
                        # Flush right front A-pillar & fender return jamb (WHITE <=1.175m, BLACK >=1.175m!)
                        is_open = False
                        face_mat = MAT_TRIM if ri >= 1 else MAT_BODY

                if is_open:
                    continue

                a, b = ugrid[ri][yi], ugrid[ri][yi + 1]
                d, e = ugrid[ri + 1][yi + 1], ugrid[ri + 1][yi]
                quad = (a, b, d, e) if side > 0 else (b, a, e, d)
                f = bm.faces.new(quad)
                f.material_index = face_mat
                f.smooth = True
                outer_faces.append(f)

        # Lower Flank columns (Z = 0.300 .. 1.340)
        def make_lower_col(y_fn, top_vert, arch_key_y=None):
            col = []
            for zi in range(len(z_lower) - 1):
                z = z_lower[zi]
                v = bm.verts.new(Vector((side * flank_half_width(z), y_fn(z), z)))
                col.append(v)
                if arch_key_y is not None:
                    vert_lookup[(side, "arch_edge", arch_key_y, z)] = v
            col.append(top_vert)
            if arch_key_y is not None:
                vert_lookup[(side, "arch_edge", arch_key_y, z_lower[-1])] = top_vert
            return col

        c_rear_seam = make_lower_col(lambda z: rear_flank_seam_y(z), ugrid[0][0])
        c_dpillar = make_lower_col(lambda z: bp.DPILLAR_Y_BOTTOM, ugrid[0][idx_dpillar])
        c_up1 = make_lower_col(lambda z: -5.32, ugrid[0][idx_up1])
        c_up2 = make_lower_col(lambda z: -4.86, ugrid[0][idx_up2])
        c_up3 = make_lower_col(lambda z: -4.40, ugrid[0][idx_up3])
        c_r_back = make_lower_col(lambda z: -3.68, ugrid[0][idx_arch_r0], arch_key_y=-3.68)
        c_r_front = make_lower_col(lambda z: -2.02, ugrid[0][idx_arch_r1], arch_key_y=-2.02)
        c_f_back = make_lower_col(lambda z: 2.50, ugrid[0][idx_arch_f0], arch_key_y=2.50)
        c_f_front = make_lower_col(lambda z: 4.10, ugrid[0][idx_arch_f1], arch_key_y=4.10)

        # Lower columns under 5-pt R=0.14m fillet & slanted B-pillar (4.10 .. 4.68)
        bp_cols = [c_f_front]
        for yi_b in (idx_sf1, idx_sf2, idx_sf3, idx_sf4, idx_bp_rear, idx_bp_front, idx_door0):
            top_v = ugrid[0][yi_b]
            top_z = top_v.co.z
            yv = top_v.co.y
            col = []
            for zi in range(len(z_lower) - 1):
                fz = (z_lower[zi] - 0.300) / (1.340 - 0.300)
                z = 0.300 + fz * (top_z - 0.300)
                col.append(bm.verts.new(Vector((side * flank_half_width(z), yv, z))))
            col.append(top_v)
            bp_cols.append(col)

        # Front seam lower column runs cleanly up to ugrid[0][n_uy-1] (Z = 0.860m)
        z_front_lower = [0.300, 0.355, 0.525, 0.580, 0.650, 0.720, 0.790, 0.860]
        c_front_seam = []
        for zi in range(len(z_front_lower) - 1):
            zf = z_front_lower[zi]
            c_front_seam.append(bm.verts.new(Vector((side * flank_half_width(zf), front_flank_seam_y(zf), zf))))
        c_front_seam.append(ugrid[0][n_uy - 1])

        # Flush Door_Front front-jamb lower column (vertical Y = 5.500m from Z=0.300..0.860m!)
        c_door1_lower = []
        for zi in range(len(z_front_lower) - 1):
            zf = z_front_lower[zi]
            c_door1_lower.append(bm.verts.new(Vector((side * flank_half_width(zf), door_front_front_edge_y(zf), zf))))
        c_door1_lower.append(ugrid[0][idx_door1])

        def stitch_cols(col_a, col_b):
            for zi in range(len(col_a) - 1):
                a, b = col_a[zi], col_b[zi]
                d, e = col_b[zi + 1], col_a[zi + 1]
                quad = (a, b, d, e) if side > 0 else (b, a, e, d)
                f = bm.faces.new(quad)
                f.material_index = MAT_BODY
                f.smooth = True
                outer_faces.append(f)

        stitch_cols(c_rear_seam, c_dpillar)
        stitch_cols(c_dpillar, c_up1)
        stitch_cols(c_up1, c_up2)
        stitch_cols(c_up2, c_up3)
        stitch_cols(c_up3, c_r_back)

        arch_lip_rings[(side, "R")] = _build_wheel_arch_quad_patch(
            bm, side, bp.REAR_AXLE_Y, -3.68, -2.02, z_lower, vert_lookup, outer_faces
        )
        arch_lip_rings[(side, "F")] = _build_wheel_arch_quad_patch(
            bm, side, bp.FRONT_AXLE_Y, 2.50, 4.10, z_lower, vert_lookup, outer_faces
        )

        for k in range(len(bp_cols) - 1):
            stitch_cols(bp_cols[k], bp_cols[k + 1])

        if side < 0:
            # Left Driver Side lower panel below Z=1.05m driver window
            fd_cols = [bp_cols[-1]]
            for fi_idx, fk in ((1, 0.34), (2, 0.68)):
                top_v = ugrid[0][idx_door0 + fi_idx]
                top_z = top_v.co.z
                col = []
                for zi in range(len(z_front_lower) - 1):
                    zf = z_front_lower[zi]
                    y = 4.620 + fk * (door_front_front_edge_y(zf) - 4.620)
                    col.append(bm.verts.new(Vector((side * flank_half_width(zf), y, zf))))
                col.append(top_v)
                fd_cols.append(col)
            fd_cols.append(c_door1_lower)
            fd_cols.append(c_front_seam)
            for k in range(len(fd_cols) - 1):
                stitch_cols(fd_cols[k], fd_cols[k + 1])
        else:
            # Right Side (+X): SOLID FLUSH WHITE FRONT FENDER RETURN JAMB ahead of Door_Front (5.500 -> front_seam!)
            # Eliminates the lower-front black wedge gap 100%!
            stitch_cols(c_door1_lower, c_front_seam)

        flank_front_edge[side] = c_front_seam[:-1] + [ugrid[ri][n_uy - 1] for ri in range(7)]
        flank_rear_edge[side] = c_rear_seam[:-1] + [ugrid[ri][0] for ri in range(7)]
        flank_top_row[side] = [ugrid[6][yi] for yi in range(n_uy)]

    # ------------------------------------------------------------------
    # 2. Integrated High-Brow Roof (3.550m Front -> S-Curve Step-Down -> 3.260m Rear)
    #    26-span continuous cantrail + crown grid (100% strictly monotonic Y -> 0 foldback!)
    # ------------------------------------------------------------------
    roof_grid = []
    for yi in range(n_uy):
        row = []
        v_l = flank_top_row[-1.0][yi]
        v_r = flank_top_row[1.0][yi]
        y_side = v_l.co.y
        row.append(v_l)

        # Compute strictly monotonic center Y across ALL stations -> guaranteed ZERO foldback!
        if yi == n_uy - 1:
            y_center_target = 4.760
        elif yi >= idx_door0:
            frac_f = upper_y_specs[yi][1]  # 0.0, 0.34, 0.68, 1.0
            y_center_target = 4.420 + frac_f * (4.700 - 4.420)  # 4.42 -> 4.700 -> 4.760m!
        elif yi == idx_bp_front:
            y_center_target = 4.355
        elif yi == idx_bp_rear:
            y_center_target = 4.295
        elif yi == idx_sf4:
            y_center_target = 4.255
        elif yi == idx_sf3:
            y_center_target = 4.215
        elif yi == idx_sf2:
            y_center_target = 4.175
        elif yi == idx_sf1:
            y_center_target = 4.135
        elif yi == 0:
            y_center_target = -5.500  # Gentle rear spoiler root!
        elif yi == idx_dpillar:
            y_center_target = -5.420
        elif yi == idx_up1:
            y_center_target = -5.300
        else:
            y_center_target = y_side

        for ti in range(1, n_u - 1):
            # Evaluate Y smoothly arched across X from y_side (edges) to y_center_target (center)
            x_tmp, _ = roof_profile_xz_at_y(ti, y_side)
            t_c = max(0.0, 1.0 - (abs(x_tmp) / 1.202) ** 2)
            y = y_side + (y_center_target - y_side) * t_c
            x, z = roof_profile_xz_at_y(ti, y)
            row.append(bm.verts.new(Vector((x, y, z))))
        row.append(v_r)
        roof_grid.append(row)

    # Strict monotonicity guard: verify ZERO roof cantrail foldback at every single (yi, ti)!
    for yi in range(n_uy - 1):
        for ti in range(n_u):
            assert roof_grid[yi + 1][ti].co.y > roof_grid[yi][ti].co.y + 1e-4, (
                f"Roof foldback at yi={yi}->{yi+1}, ti={ti}: "
                f"{roof_grid[yi][ti].co.y:.4f} vs {roof_grid[yi+1][ti].co.y:.4f}"
            )

    for yi in range(n_uy - 1):
        for ti in range(n_u - 1):
            a, b = roof_grid[yi][ti], roof_grid[yi][ti + 1]
            d, e = roof_grid[yi + 1][ti + 1], roof_grid[yi + 1][ti]
            f = bm.faces.new((a, b, d, e))
            f.material_index = MAT_BODY
            f.smooth = True
            outer_faces.append(f)

    # ------------------------------------------------------------------
    # 3. Curved 2-Axis Bluesky Nose, Gloss Black Wrap-Around A-Pillars,
    #    Organic 16-pt Cat-Eye Headlights & 8-Row High-Brow Forehead Dome (Z->3.550m!)
    # ------------------------------------------------------------------
    # Rows 0..13 match flank_front_edge[-1/+1][0..13]
    # Rows 14..20 = 7 intermediate forehead dome rows -> Row 21 = roof_grid[-1] (8 smooth arc spans!)
    n_nose_rows = 22
    nose_grid = [[None] * n_u for _ in range(n_nose_rows)]

    # Centerline front fascia Z-rows (refined sleek intake Z=0.370..0.515 & wider fog pockets!):
    z_nose_center = [
        0.300, 0.368, 0.515, 0.580, 0.720, 0.860, 1.110,  # 0..6
        1.190, 1.265, 1.620, 2.020, 2.440, 2.740, 2.875,  # 7..13
    ]

    for ri in range(14):
        nose_grid[ri][0] = flank_front_edge[-1.0][ri]
        nose_grid[ri][n_u - 1] = flank_front_edge[1.0][ri]
        z_side_edge = flank_front_edge[1.0][ri].co.z
        z_mid = z_nose_center[ri]

        for ui in range(1, n_u - 1):
            u = u_full[ui]
            au = abs(u)
            sgn = 1.0 if u >= 0.0 else -1.0
            u_eval = u
            extra_y = 0.0

            # Smooth blend from front fascia center height to side A-pillar seam height:
            # For rows 8..13 (wrap-around glass/A-pillar zone), ease smoothly from |u|=0.66 -> 1.0
            # with gentle power so bottom of black A-pillar stays cleanly above Cat-Eye outer tip!
            if ri == 8:
                t_edge = max(0.0, (au - 0.68) / 0.32) ** 1.55
            elif 9 <= ri <= 13:
                t_edge = max(0.0, (au - 0.66) / 0.34)
                t_edge = 0.5 - 0.5 * math.cos(math.pi * t_edge)
            elif ri in (6, 7):
                t_edge = max(0.0, (au - 0.78) / 0.22) ** 1.45
            else:
                t_edge = max(0.0, (au - 0.72) / 0.28) ** 1.4
            z = z_mid * (1.0 - t_edge) + z_side_edge * t_edge

            # Sculptural front bumper character crease below headlights & grille (Z=0.58m -> max Y = 6.040m!)
            if ri == 3:
                extra_y = 0.011 * max(0.0, 1.0 - (au / 0.92) ** 2)

            # 1. Central Inverted-Trapezoid Grille (Z=0.58..0.86, W=0.86m bot -> 0.98m top)
            if ui in (10, 16) and ri in (3, 4, 5):
                t_gr = (ri - 3) / 2.0
                u_abs_gr = 0.260 + 0.036 * t_gr  # |X| ~ 0.43m bot -> 0.49m top!
                u_eval = sgn * u_abs_gr

            # 2. Sleeker Wider Horizontal Trapezoid Fog Lamps (|X|=0.62..1.05m, Z=0.368..0.515m)
            if ui in (8, 18) and ri in (1, 2):
                u_eval = sgn * (0.365 if ri == 1 else 0.388)
            if ui in (6, 20) and ri in (1, 2):
                u_eval = sgn * (0.635 if ri == 1 else 0.620)
            # Tighten lower center intake width cleanly to embrace VN 47cm front plate (|X| <= 0.31m!)
            if ui in (11, 15) and ri in (1, 2):
                u_eval = sgn * 0.185

            # 3. Organic Sweeping Cat-Eye Headlight Contour (|X|=0.52..1.18m, Z=0.62..1.05m!)
            #    Peak sits cleanly on pocket outer edge (au=0.733..0.800), then eases down smoothly
            #    into flank seam so ri=5 ALWAYS stays strictly below ri=6 with ZERO corner specks!
            if 0.33 <= au <= 0.96 and ri in (3, 4, 5):
                if au <= 0.805:
                    t_eye = max(0.0, min(1.0, (au - 0.335) / (0.800 - 0.335)))
                    z_bot_eye = 0.620 + 0.165 * (t_eye ** 1.35)      # organic convex lower belly: 0.62 -> 0.785m!
                    z_top_eye = 0.715 + 0.335 * (t_eye ** 0.78)      # sweeping cat-eye brow arch: 0.715 -> 1.050m!
                    if ri == 3:
                        z = z_bot_eye
                    elif ri == 4:
                        z = 0.5 * (z_bot_eye + z_top_eye)
                    elif ri == 5:
                        z = z_top_eye
                else:
                    t_f = (au - 0.800) / (1.0 - 0.800)
                    s_f = 0.5 - 0.5 * math.cos(math.pi * t_f)
                    if ri == 3:
                        z = 0.785 * (1.0 - s_f) + z_side_edge * s_f
                    elif ri == 4:
                        z = 0.917 * (1.0 - s_f) + z_side_edge * s_f
                    elif ri == 5:
                        z = 1.050 * (1.0 - s_f) + z_side_edge * s_f

            # 4. Wide Panoramic Windshield Top Arch (+3.5cm gentle crown, smoothly blending to 2.74m sides!)
            if ri == 13:
                if au <= 0.66:
                    t_arch = 1.0 - (au / 0.66) ** 2
                    z = 2.845 + 0.032 * t_arch  # 2.845 corners -> 2.877m center!
                else:
                    t_s = (au - 0.66) / 0.34
                    s_s = 0.5 - 0.5 * math.cos(math.pi * t_s)
                    z = 2.845 * (1.0 - s_s) + 2.740 * s_s

            # Strict vertical separation guard on nose rows 1..13 -> guaranteed ZERO self-crossing!
            if ri >= 1:
                z_prev = nose_grid[ri - 1][ui].co.z
                if z < z_prev + 0.030:
                    z = z_prev + 0.030

            x, y = eval_nose_xy(u_eval, z, extra_y=extra_y)
            nose_grid[ri][ui] = bm.verts.new(Vector((x, y, z)))

    # Assert strict vertical monotonicity across every nose fascia column (0 foldback specks!)
    for ri in range(13):
        for ui in range(1, n_u - 1):
            assert nose_grid[ri + 1][ui].co.z > nose_grid[ri][ui].co.z + 0.015, (
                f"Nose Z-crossing at ri={ri}->{ri+1}, ui={ui}: "
                f"{nose_grid[ri][ui].co.z:.4f} vs {nose_grid[ri+1][ui].co.z:.4f}"
            )

    # Row 21 is roof_grid[-1] (exact 27 shared vertices at high-brow roof Z=3.550m, Y=4.76m!)
    for ui in range(n_u):
        nose_grid[21][ui] = roof_grid[-1][ui]

    # Rows 14..20: 8-span large-radius (R~0.44m) integrated high-brow forehead dome!
    # Smooth convex quarter-ellipse with zero upper-corner dimple!
    for ui in range(n_u):
        p0 = nose_grid[13][ui].co
        p1 = nose_grid[21][ui].co
        if ui == 0 or ui == n_u - 1:
            for br in range(14, 21):
                nose_grid[br][ui] = nose_grid[13][ui]
        else:
            for br in range(14, 21):
                t = (br - 13) / 8.0  # 8 smooth loft steps!
                ang = t * (0.5 * math.pi)
                x = p0.x + (p1.x - p0.x) * (1.0 - math.cos(ang) ** 1.05)
                y = p1.y + (p0.y - p1.y) * (math.cos(ang) ** 0.88)
                z = p0.z + (p1.z - p0.z) * (math.sin(ang) ** 0.92)
                nose_grid[br][ui] = bm.verts.new(Vector((x, y, z)))

    # Stitch Nose Quads, Apply Wrap-Around Gloss Black A-Pillars & Collect 6 Front Pockets!
    pocket_grille = []
    pocket_hl_l = []
    pocket_hl_r = []
    pocket_intake = []
    pocket_fog_l = []
    pocket_fog_r = []

    for ri in range(21):
        for ui in range(n_u - 1):
            # Wide Panoramic Windshield OPEN aperture: rows 8..12 (Z=1.265..2.875), cols 4..21 (|X|~1.13m!)
            if 8 <= ri <= 12 and 4 <= ui <= 21:
                continue

            a, b = nose_grid[ri][ui], nose_grid[ri][ui + 1]
            d, e = nose_grid[ri + 1][ui + 1], nose_grid[ri + 1][ui]
            if ri >= 13 and (a == e or b == d):
                verts = []
                for v in (a, b, d, e):
                    if not verts or verts[-1] != v:
                        verts.append(v)
                if len(verts) == 4 and verts[0] == verts[-1]:
                    verts.pop()
                if len(verts) < 3:
                    continue
                verts.reverse()
                f = bm.faces.new(verts)
            else:
                f = bm.faces.new((b, a, e, d))

            # Clean Wrap-around Gloss Black A-Pillars: STRICTLY rows 8..12 (100% aligned with
            # windshield Z=1.265..2.875 & side driver sill Z=1.050..2.740 -> ZERO spikes or notches!)
            if 8 <= ri <= 12 and (ui <= 3 or ui >= 22):
                f.material_index = MAT_TRIM
            else:
                f.material_index = MAT_BODY
            f.smooth = True
            outer_faces.append(f)

            # Classify the 6 Front Recessed Pockets (all >= 2x2 or 4x1 quads for smooth corner rounding!)
            # u_full[13] = 0.0:
            #   Lower intake (|X| <= 0.36): cols 11..14 (ui=11,12,13,14 -> 4 cols wide)
            #   Fog Lamps (|X|=0.62..0.98): Left cols 6..7, Right cols 18..19
            #   Central Grille (|X|<=0.49): cols 10..15 (6 cols x 2 rows)
            #   Cat-Eye Headlights (|X|=0.52..1.19): Left cols 4..8, Right cols 17..21 (5 cols x 2 rows!)
            if ri == 1 and 11 <= ui <= 14:
                pocket_intake.append(f)
            elif ri == 1 and 6 <= ui <= 7:
                pocket_fog_l.append(f)
            elif ri == 1 and 18 <= ui <= 19:
                pocket_fog_r.append(f)
            elif ri in (3, 4) and 10 <= ui <= 15:
                pocket_grille.append(f)
            elif ri in (3, 4) and 4 <= ui <= 8:
                pocket_hl_l.append(f)
            elif ri in (3, 4) and 17 <= ui <= 21:
                pocket_hl_r.append(f)

    # ------------------------------------------------------------------
    # 4. Curved Bluesky Rear Tail: Wide V-Curve Black Glass Surround,
    #    Flush Smooth Integrated Tail Spoiler (ZERO Pointy Ears!),
    #    Bold Slanted-Top Wrap-Around Taillights, Engine Grille & Plate!
    # ------------------------------------------------------------------
    n_rear_rows = 20  # 0..13 tail + 14..18 smooth spoiler + 19 roof_grid[0]
    rear_grid = [[None] * n_u for _ in range(n_rear_rows)]

    # Custom Rear Z-rows aligned with flank_rear_edge[0..13]:
    # Rear plate recess tightened to Z=[0.605..0.835m] (23cm tall, hugs 16.5cm 2-row VN plate in livery_body!)
    z_rear_center = [
        0.300, 0.360, 0.495, 0.605, 0.835, 1.140, 1.440,
        1.640, 1.860, 2.020, 2.240, 2.540, 2.820, 2.900,
    ]

    for ri in range(14):
        rear_grid[ri][0] = flank_rear_edge[-1.0][ri]
        rear_grid[ri][n_u - 1] = flank_rear_edge[1.0][ri]
        z_side_edge = flank_rear_edge[1.0][ri].co.z
        z_mid = z_rear_center[ri]

        for ui in range(1, n_u - 1):
            u = u_full[ui]
            au = abs(u)
            sgn = 1.0 if u >= 0.0 else -1.0
            u_eval = u
            extra_y = 0.0

            t_edge = max(0.0, (au - 0.78) / 0.22) ** 1.4
            z = z_mid * (1.0 - t_edge) + z_side_edge * t_edge

            # Stepped Rear Bumper Shelf (~2.6cm aft at Z <= 0.50m wrapping cleanly around corners, 21d982b8.jpg!)
            if ri in (0, 1, 2):
                extra_y = rear_bumper_extra_y(u, z)

            # Tighten rear license plate recess width to ~0.43m (|X| <= 0.215m, u = +-0.128 -> hugs 0.33m VN plate!)
            if ri in (3, 4) and ui in (11, 15):
                u_eval = sgn * 0.132

            # Bold Slanted-Top Wrap-Around Rear Taillights (Z=0.50..1.15 outer -> 0.95 inner at |X|=0.80!)
            if ri == 5 and 0.49 <= au <= 0.96:
                t_tl = max(0.0, min(1.0, (au - 0.495) / (0.867 - 0.495)))
                s_tl = 0.5 - 0.5 * math.cos(math.pi * t_tl)
                z = 0.955 + 0.195 * (0.40 * t_tl + 0.60 * s_tl)  # silky slanted diagonal top!

            # Wide V-Curve Black Rear Glass Surround Bottom (row 9: 2.02m center -> 2.16m edges)
            if ri == 9 and au <= 0.82:
                t_vb = au / 0.82
                z = 2.020 + 0.140 * (t_vb ** 1.45)

            # Flush Inverted-Trapezoid Rear Window inside black surround (cols 6..20, rows 10..12)
            if 10 <= ri <= 12 and 6 <= ui <= 20:
                t_tr = (ri - 10) / 2.0
                u_eval = u * (0.87 + 0.13 * t_tr)
                if ri == 10:
                    t_vw = abs(u_eval) / 0.52
                    z = 2.235 + 0.045 * (t_vw * t_vw)
                elif ri == 12:
                    t_wt = max(0.0, 1.0 - (abs(u_eval) / 0.60) ** 2)
                    z = 2.805 + 0.025 * t_wt

            x, y = eval_rear_xy(u_eval, min(3.16, z), extra_y=extra_y)
            rear_grid[ri][ui] = bm.verts.new(Vector((x, y, z)))

    # Row 19 is roof_grid[0] (exact 27 shared vertices at Z = 3.260m rear roof!)
    for ui in range(n_u):
        rear_grid[19][ui] = roof_grid[0][ui]

    # Rows 14..18: Sleek Low-Rise Flush Integrated Rear Tail Spoiler (ZERO ears, ZERO ducktail lip!)
    # Flows gently from Z=3.260m roof to sleek Z=3.315m brow (only +5.5cm swell!), Y_tip = -6.136m exact!
    for ui in range(n_u):
        if ui == 0 or ui == n_u - 1:
            for sr in range(14, 19):
                rear_grid[sr][ui] = rear_grid[13][ui]
        else:
            p_bot = rear_grid[13][ui].co
            p_roof = rear_grid[19][ui].co
            au = abs(u_full[ui])
            # Smooth bell-shaped central brow overhang: 1.0 across center |u|<=0.48, smoothly 0.0 at sides!
            if au <= 0.48:
                w_sp = 1.0
            else:
                t_sp = (au - 0.48) / 0.52
                w_sp = 0.5 + 0.5 * math.cos(math.pi * t_sp)

            y_tip = -6.135 + 0.065 * (au * au)
            # Subtle 2-step sculpted center crown on white spoiler top matching 21d982b8.jpg!
            if au <= 0.36:
                w_step2 = 1.0
            elif au <= 0.62:
                w_step2 = 0.5 + 0.5 * math.cos(math.pi * (au - 0.36) / 0.26)
            else:
                w_step2 = 0.0
            z_sp_top = (3.306 + 0.022 * w_step2) * w_sp + p_roof.z * (1.0 - w_sp)
            z_sp_bot = 3.168 * w_sp + (p_bot.z + 0.30 * (p_roof.z - p_bot.z)) * (1.0 - w_sp)

            sp_specs = [
                # 14: smooth gloss-black underside curve above rear glass
                (p_bot.x * 0.992, p_bot.y - 0.032 * w_sp, p_bot.z + 0.32 * (z_sp_bot - p_bot.z) + 0.11 * w_sp),
                # 15: lower rear trailing black fascia (hosts twin corner wing red LED brake bars in M3!)
                (p_bot.x * 0.982, y_tip * w_sp + p_bot.y * (1.0 - w_sp), z_sp_bot),
                # 16: upper rear trailing white edge (softly rolled into 2-step white crown!)
                (p_bot.x * 0.972, (y_tip + 0.018) * w_sp + p_bot.y * (1.0 - w_sp), z_sp_top - 0.022 * w_sp),
                # 17: smooth 2-step sculpted white spoiler top crest (flows gently into rear roof!)
                (p_roof.x * 0.98 + p_bot.x * 0.02, (-5.92 + 0.08 * au * au) * w_sp + p_roof.y * (1.0 - w_sp), z_sp_top),
                # 18: seamless long aerodynamic merge onto Z=3.26m rear roof deck (Y=-5.72)
                (p_roof.x, (-5.72 + 0.05 * au * au) * w_sp + p_roof.y * (1.0 - w_sp), p_roof.z + 0.028 * w_sp),
            ]
            for k, (sx, sy, sz) in enumerate(sp_specs):
                rear_grid[14 + k][ui] = bm.verts.new(Vector((sx, sy, sz)))

    pocket_rear_grille = []
    pocket_rear_plate = []
    pocket_tail_l = []
    pocket_tail_r = []

    for ri in range(19):
        for ui in range(n_u - 1):
            # Rounded Inverted-Trapezoid Rear Window OPEN aperture (rows 10..11, cols 6..19)
            if ri in (10, 11) and 6 <= ui <= 19:
                continue

            a, b = rear_grid[ri][ui], rear_grid[ri][ui + 1]
            d, e = rear_grid[ri + 1][ui + 1], rear_grid[ri + 1][ui]
            if ri >= 13 and (a == e or b == d):
                verts = []
                for v in (a, b, d, e):
                    if not verts or verts[-1] != v:
                        verts.append(v)
                if len(verts) == 4 and verts[0] == verts[-1]:
                    verts.pop()
                if len(verts) < 3:
                    continue
                f = bm.faces.new(verts)
            else:
                f = bm.faces.new((a, b, d, e))

            # Wide V-Curve Glossy Black Rear Glass Surround + Gloss-Black Spoiler Underside Fascia
            # beneath the crisp WHITE 2-step painted spoiler crown (ri=15..18 -> MAT_BODY, 21d982b8.jpg!)
            if 9 <= ri <= 14 and 3 <= ui <= 22:
                f.material_index = MAT_TRIM
            else:
                f.material_index = MAT_BODY
            f.smooth = True
            outer_faces.append(f)

            # Classify the 4 Rear Recessed Pockets (wing corner spoiler LEDs sit flush on black fascia in M3):
            if ri == 5 and 9 <= ui <= 16:
                pocket_rear_grille.append(f)        # Wide engine cooling grille |X| <= 0.54m, Z=1.14..1.44
            elif ri == 3 and 11 <= ui <= 14:
                pocket_rear_plate.append(f)         # Rear license plate Z=0.58..0.88
            elif ri in (2, 3, 4) and 2 <= ui <= 6:
                pocket_tail_l.append(f)             # Bold slanted-top corner taillight Left
            elif ri in (2, 3, 4) and 19 <= ui <= 23:
                pocket_tail_r.append(f)             # Bold slanted-top corner taillight Right

    # ------------------------------------------------------------------
    # 5. Watertight Hollow Shell Solidification (Zero Non-Manifold, Zero Poke-Through!)
    # ------------------------------------------------------------------
    bmesh.ops.recalc_face_normals(bm, faces=outer_faces)
    bm.normal_update()

    coach_mid = Vector((0.0, 0.0, 1.75))
    if sum((f.calc_center_median() - coach_mid).dot(f.normal) for f in outer_faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=outer_faces)
        bm.normal_update()

    arch_vert_side = {}
    for (side, _), ring in arch_lip_rings.items():
        for v in ring:
            arch_vert_side[v] = side

    v_to_inner = {}
    for v in list(bm.verts):
        n = v.normal
        if v in arch_vert_side:
            co_in = Vector((arch_vert_side[v] * 1.218, v.co.y, v.co.z))
        else:
            thick = 0.028
            if (v.co.y > 5.45 and v.co.z < 1.30) or (v.co.y < -5.80 and v.co.z < 1.70) or (v.co.y < -5.96 and v.co.z > 3.16):
                thick = 0.058
            co_in = v.co - n * thick
        v_to_inner[v] = bm.verts.new(co_in)

    for f in list(outer_faces):
        fi = bm.faces.new([v_to_inner[v] for v in reversed(f.verts)])
        fi.material_index = MAT_WELL
        fi.smooth = True

    bm.edges.ensure_lookup_table()
    for f in list(outer_faces):
        for loop in f.loops:
            if len(loop.edge.link_faces) == 1:
                v0, v1 = loop.vert, loop.link_loop_next.vert
                fr = bm.faces.new((v1, v0, v_to_inner[v0], v_to_inner[v1]))
                fr.material_index = MAT_TRIM
                fr.smooth = True

    # ------------------------------------------------------------------
    # 6. Extrude All 11 Smooth Multi-Segment Circular-Fillet Pockets (0 Octagon Cuts!)
    #    Rear Plate Recess strictly painted MAT_BODY (livery_body pearlescent white!)
    # ------------------------------------------------------------------
    extrude_recessed_pocket(bm, pocket_grille, 0.010, 0.008, 0.040, MAT_BODY, MAT_TRIM, fillet_radius=0.032, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_hl_l,   0.009, 0.007, 0.044, MAT_BODY, MAT_TRIM, fillet_radius=0.026, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_hl_r,   0.009, 0.007, 0.044, MAT_BODY, MAT_TRIM, fillet_radius=0.026, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_intake, 0.008, 0.006, 0.036, MAT_BODY, MAT_TRIM, fillet_radius=0.024, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_fog_l,  0.008, 0.006, 0.038, MAT_BODY, MAT_TRIM, fillet_radius=0.026, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_fog_r,  0.008, 0.006, 0.038, MAT_BODY, MAT_TRIM, fillet_radius=0.026, corner_segs=3)

    extrude_recessed_pocket(bm, pocket_rear_grille, 0.009, 0.006, 0.038, MAT_BODY, MAT_TRIM, fillet_radius=0.030, corner_segs=3)
    # CRITICAL QA FIX: Rear plate recess painted body-color livery_body with smooth R=2.8cm rounded corners!
    extrude_recessed_pocket(bm, pocket_rear_plate,  0.009, 0.006, 0.032, MAT_BODY, MAT_BODY, fillet_radius=0.028, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_tail_l,      0.009, 0.006, 0.040, MAT_BODY, MAT_TRIM, fillet_radius=0.028, corner_segs=3)
    extrude_recessed_pocket(bm, pocket_tail_r,      0.009, 0.006, 0.040, MAT_BODY, MAT_TRIM, fillet_radius=0.028, corner_segs=3)

    _ensure_island_outward(bm, list(bm.faces))

    # ------------------------------------------------------------------
    # 7. Append Watertight 3-Step Front Boarding Stepwell inside Right Doorway
    # ------------------------------------------------------------------
    _build_3step_front_stepwell(bm)

    return finalize_m02_object(
        "Body_Chassis", bm, Vector((0.0, 0.0, 0.0)), materials, collection
    )


# ---------------------------------------------------------------------------
# Part 2: 3D OEM Aerodynamic Roof AC Pod (3 Recessed Condenser Fans, Side/End
#         Cooling Louvers) + Exterior Rear Roof Emergency Hatch (`Roof_AC_Pod`)
# ---------------------------------------------------------------------------
def _add_triangular_bar(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    rx: float,
    rz: float,
    mat_idx: int,
    up_hint: Vector = Vector((0.0, 0.0, 1.0)),
) -> list:
    """Watertight 8-tri sleek 3-sided smooth-shaded bar/blade/louver (0 N-gons, 0 non-manifold)."""
    tang = (p1 - p0)
    if tang.length < 1e-6:
        return []
    tang.normalize()
    ref = up_hint if abs(tang.dot(up_hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
    u = tang.cross(ref).normalized()
    v = tang.cross(u).normalized()

    def ring_at(pt):
        return [
            bm.verts.new(pt - u * rx - v * (rz * 0.58)),
            bm.verts.new(pt + u * rx - v * (rz * 0.58)),
            bm.verts.new(pt + v * rz),
        ]

    r0, r1 = ring_at(p0), ring_at(p1)
    faces = []
    for i in range(3):
        ni = (i + 1) % 3
        f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    for cap in ((r0[2], r0[1], r0[0]), (r1[0], r1[1], r1[2])):
        fc = bm.faces.new(cap)
        fc.material_index = mat_idx
        fc.smooth = True
        faces.append(fc)
    _ensure_island_outward(bm, faces)
    return faces


def _add_pitched_fan_blade(
    bm: bmesh.types.BMesh,
    center: Vector,
    angle_rad: float,
    r_inner: float,
    r_outer: float,
    half_chord: float,
    pitch_dz: float,
    mat_idx: int,
) -> list:
    """Watertight 8-tri aerodynamically pitched turbine fan blade radiating from hub."""
    rad_v = Vector((math.cos(angle_rad), math.sin(angle_rad), 0.0))
    tan_v = Vector((-math.sin(angle_rad), math.cos(angle_rad), 0.0))
    z_v = Vector((0.0, 0.0, 1.0))

    def sec_at(r, chord_scale):
        hc = half_chord * chord_scale
        p = center + rad_v * r
        return [
            bm.verts.new(p - tan_v * hc - z_v * pitch_dz),
            bm.verts.new(p + tan_v * hc + z_v * pitch_dz),
            bm.verts.new(p + z_v * (0.005 + 0.35 * pitch_dz)),
        ]

    r0 = sec_at(r_inner, 0.62)
    r1 = sec_at(r_outer, 1.05)
    faces = []
    for i in range(3):
        ni = (i + 1) % 3
        f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    for cap in ((r0[2], r0[1], r0[0]), (r1[0], r1[1], r1[2])):
        fc = bm.faces.new(cap)
        fc.material_index = mat_idx
        fc.smooth = True
        faces.append(fc)
    _ensure_island_outward(bm, faces)
    return faces


def build_roof_ac_pod(materials: list, collection):
    """Sculpted OEM 3D Roof AC Pod (livery_body white fairing, Y in [-0.45..+3.25],
    |X| <= 0.78m, height ~0.075m above Z=3.550m) with:
      - 3 deeply recessed circular condenser fan wells (Y=+2.02, +1.32, +0.62, R=0.285m)
        each housing a 4-blade pitched black fan, metallic alloy center hub & protective X-guard.
      - Recessed dark flank & nose/tail cooling vents overlaid with raised white louver ribs.
      - Exterior rear roof emergency hatch cover at Y=-2.70m on rear roof Z=3.260m (+2.2cm proud,
        white painted top with thin black rubber gasket collar matching interior Roof_Hatch_Rear).
    Lean mobile budget ~460-480 tris, 100% watertight, 0 N-gons, 0 non-manifold!"""
    bm = bmesh.new()

    # ------------------------------------------------------------------
    # 1. Aerodynamic White Shroud w/ 3 TRUE Recessed Circular Fan Wells!
    #    Fan zone: Y in [0.27..2.37] divided into 3 cells of 0.70m x 0.70m
    #    centered at Y = 2.02, 1.32, 0.62 (|X| <= 0.35m).
    #    Outer white aerodynamic shoulders: |X| in [0.35..0.78m], sloped front
    #    nose Y in [2.37..3.25m], sloped rear tail Y in [-0.45..0.27m].
    # ------------------------------------------------------------------
    h_top = 0.075
    z_crown = bp.ROOF_HIGH_Z + h_top  # 3.625m

    def shroud_top_z(ax: float, y: float) -> float:
        zr = roof_z_on_high_deck(min(0.79, abs(ax)))
        # Longitudinal nose/tail aerodynamic slope
        if y > 2.48:
            t_y = max(0.0, min(1.0, (y - 2.48) / (3.25 - 2.48)))
            fy = 0.14 + 0.86 * math.cos(0.5 * math.pi * t_y)
        elif y < 0.16:
            t_y = max(0.0, min(1.0, (0.16 - y) / (0.16 - (-0.45))))
            fy = 0.14 + 0.86 * math.cos(0.5 * math.pi * t_y)
        else:
            fy = 1.0
        # Lateral rounded fairing shoulder drop
        if abs(ax) <= 0.44:
            fx = 1.0
        else:
            t_x = max(0.0, min(1.0, (abs(ax) - 0.44) / (0.78 - 0.44)))
            fx = 0.12 + 0.88 * math.cos(0.5 * math.pi * t_x)
        return zr + h_top * fy * fx

    # Build lean continuous outer shroud shell with 3 open 0.70x0.70m fan bay apertures on top
    # Each bay's 4 corners stitch 1:1 to a silky 12-segment circular fan well (16 tris/surround,
    # 100% manifold, 0 T-junctions, keeping total Roof_AC_Pod lean at ~480 tris!).
    y_vals = [-0.45, 0.27, 0.97, 1.67, 2.37, 3.25]
    x_vals = [-0.78, -0.66, -0.35, 0.35, 0.66, 0.78]
    n_ry = len(y_vals)
    n_cx = len(x_vals)

    top_grid = [
        [bm.verts.new(Vector((xv, yv, shroud_top_z(xv, yv)))) for xv in x_vals]
        for yv in y_vals
    ]

    shroud_faces = []
    for ry in range(n_ry - 1):
        for cx in range(n_cx - 1):
            # Skip the 3 central fan bay cells (cx == 2, ry in 1, 2, 3) -> filled by 12-seg circular wells!
            if cx == 2 and ry in (1, 2, 3):
                continue
            v00 = top_grid[ry][cx]
            v10 = top_grid[ry][cx + 1]
            v11 = top_grid[ry + 1][cx + 1]
            v01 = top_grid[ry + 1][cx]
            f = bm.faces.new((v00, v10, v11, v01))
            # Keep nose/tail aerodynamic slopes CLEAN WHITE (MAT_BODY); recess ONLY the 2 side cooling louver beds!
            is_side_vent = (cx in (1, 3) and ry in (1, 2, 3))
            f.material_index = MAT_TRIM if is_side_vent else MAT_BODY
            f.smooth = True
            shroud_faces.append(f)

    # Seal outer perimeter down to roof-seat skirt & single closed bottom plane (0 non-manifold!)
    perim_top = []
    for cx in range(n_cx):
        perim_top.append(top_grid[0][cx])
    for ry in range(1, n_ry):
        perim_top.append(top_grid[ry][n_cx - 1])
    for cx in range(n_cx - 2, -1, -1):
        perim_top.append(top_grid[n_ry - 1][cx])
    for ry in range(n_ry - 2, 0, -1):
        perim_top.append(top_grid[ry][0])

    perim_bot = [
        bm.verts.new(Vector((v.co.x, v.co.y, roof_z_on_high_deck(min(0.79, abs(v.co.x))) - 0.010)))
        for v in perim_top
    ]
    n_per = len(perim_top)
    for i in range(n_per):
        ni = (i + 1) % n_per
        f = bm.faces.new((perim_top[i], perim_bot[i], perim_bot[ni], perim_top[ni]))
        f.material_index = MAT_BODY
        f.smooth = True
        shroud_faces.append(f)
    shroud_faces.extend(_cap_ring_triangles(bm, perim_bot, MAT_BODY, reverse=False))

    # 2. Stitch 3 TRUE Deeply Recessed 12-Segment Circular Condenser Fan Wells!
    #    Each 12-gon aligns corners at -135, -45, +45, +135 deg -> clean manifold stitching to
    #    the 4 bay corners (BL, BR, TR, TL) using 1 quad + 2 tris per side (16 tris/surround!).
    r_fan = bp.AC_FAN_RADIUS  # 0.285m
    z_well_floor = bp.ROOF_HIGH_Z + 0.016
    for ry in (1, 2, 3):  # Y = 0.62, 1.32, 2.02
        yc = 0.5 * (y_vals[ry] + y_vals[ry + 1])
        v_bl = top_grid[ry][2]
        v_br = top_grid[ry][3]
        v_tr = top_grid[ry + 1][3]
        v_tl = top_grid[ry + 1][2]
        corners = (v_bl, v_br, v_tr, v_tl)

        rim_ring = []
        floor_ring = []
        for k in range(12):
            ang = math.radians(-135.0 + 30.0 * k)
            ca, sa = math.cos(ang), math.sin(ang)
            cx_r, cy_r = r_fan * ca, yc + r_fan * sa
            z_lip = shroud_top_z(cx_r, cy_r) - 0.008  # crisp white chamfered intake lip
            rim_ring.append(bm.verts.new(Vector((cx_r, cy_r, z_lip))))
            cx_f, cy_f = (r_fan - 0.016) * ca, yc + (r_fan - 0.016) * sa
            floor_ring.append(bm.verts.new(Vector((cx_f, cy_f, z_well_floor))))

        # Connect 4 outer bay edges to 12-seg circular throat lip (100% manifold, 0 T-junctions!)
        for side_i in range(4):
            ca_v = corners[side_i]
            cb_v = corners[(side_i + 1) % 4]
            k0 = side_i * 3
            c0, c1, c2, c3 = rim_ring[k0], rim_ring[k0 + 1], rim_ring[k0 + 2], rim_ring[(k0 + 3) % 12]
            for verts in ((ca_v, c1, c0), (ca_v, cb_v, c2, c1), (cb_v, c3, c2)):
                fs = bm.faces.new(verts)
                fs.material_index = MAT_BODY
                fs.smooth = True
                shroud_faces.append(fs)

        # Deep dark circular recessed well wall + closed floor
        for k in range(12):
            nk = (k + 1) % 12
            f_wall = bm.faces.new((rim_ring[k], rim_ring[nk], floor_ring[nk], floor_ring[k]))
            f_wall.material_index = MAT_TRIM
            f_wall.smooth = True
            shroud_faces.append(f_wall)
        shroud_faces.extend(_cap_ring_triangles(bm, floor_ring, MAT_TRIM, reverse=False))

    _ensure_island_outward(bm, shroud_faces)

    # 3. Inside Each of the 3 Recessed Fan Wells: 4-Blade Black Fan + Metallic Alloy Hub + Slim X-Guard!
    for yc in bp.AC_FAN_CENTERS_Y:
        z_hub_base = bp.ROOF_HIGH_Z + 0.018
        z_blade = bp.ROOF_HIGH_Z + 0.036
        z_guard = shroud_top_z(0.0, yc) - 0.010

        # A. 4-Blade Aerodynamically Pitched Black Condenser Fan (4 x 8 = 32 tris/fan)
        for bi in range(4):
            ang_b = math.radians(22.0 + 90.0 * bi)
            _add_pitched_fan_blade(
                bm, Vector((0.0, yc, z_blade)), ang_b,
                r_inner=0.052, r_outer=r_fan - 0.032, half_chord=0.044, pitch_dz=0.008,
                mat_idx=MAT_TRIM,
            )

        # B. Metallic Alloy Center Motor Hub Cap (6-seg smooth cylinder = 16 tris/fan)
        r_hb = 0.068
        hb_bot = [
            bm.verts.new(Vector((r_hb * math.cos(2 * math.pi * k / 6), yc + r_hb * math.sin(2 * math.pi * k / 6), z_hub_base)))
            for k in range(6)
        ]
        hb_top = [
            bm.verts.new(Vector(((r_hb * 0.86) * math.cos(2 * math.pi * k / 6), yc + (r_hb * 0.86) * math.sin(2 * math.pi * k / 6), z_blade + 0.018)))
            for k in range(6)
        ]
        hb_f = []
        for k in range(6):
            nk = (k + 1) % 6
            f = bm.faces.new((hb_bot[k], hb_bot[nk], hb_top[nk], hb_top[k]))
            f.material_index = MAT_ALLOY
            f.smooth = True
            hb_f.append(f)
        hb_f.extend(_cap_ring_triangles(bm, hb_bot, MAT_ALLOY, reverse=True))
        hb_f.extend(_cap_ring_triangles(bm, hb_top, MAT_ALLOY, reverse=False))
        _ensure_island_outward(bm, hb_f)

        # C. Slim Protective Cross-Guard Struts Spanning Each Fan Aperture (2 x 8 = 16 tris/fan)
        rg = r_fan - 0.010
        for ang_g in (math.radians(45.0), math.radians(135.0)):
            dx_g = rg * math.cos(ang_g)
            dy_g = rg * math.sin(ang_g)
            _add_triangular_bar(
                bm,
                Vector((-dx_g, yc - dy_g, z_guard)),
                Vector(( dx_g, yc + dy_g, z_guard)),
                rx=0.007, rz=0.007, mat_idx=MAT_TRIM,
            )

    # 4. Raised White Aerodynamic Louver Ribs Over Side Dark Cooling Vents + Compact Framed Nose/Tail Intake Grilles!
    for sgn in (-1.0, 1.0):
        for lx_abs in (0.42, 0.51, 0.60):
            xl = sgn * lx_abs
            zl = shroud_top_z(xl, 1.32) + 0.004
            _add_triangular_bar(
                bm,
                Vector((xl, 0.36, zl)),
                Vector((xl, 2.28, zl)),
                rx=0.017, rz=0.009, mat_idx=MAT_BODY,
            )
    # Compact framed dark condenser intake/exhaust louver slots on sloped white nose & tail (ZERO huge black blocks!)
    for (ly_c, half_y_slot) in ((2.64, 0.145), (-0.02, 0.135)):
        z_f = shroud_top_z(0.0, ly_c + half_y_slot) + 0.001
        z_r = shroud_top_z(0.0, ly_c - half_y_slot) + 0.001
        zm = 0.5 * (z_f + z_r)
        # Compact dark vent bed inset on sloped white nose/tail
        add_clean_box(
            bm, center=Vector((0.0, ly_c, zm - 0.003)),
            size=Vector((0.58, 2.0 * half_y_slot, 0.012)), mat_idx=MAT_TRIM,
        )
        # 2 crisp raised white aerodynamic louver slats across each compact dark slot!
        for dy_s in (-0.048, 0.048):
            zs = shroud_top_z(0.0, ly_c + dy_s) + 0.005
            _add_triangular_bar(
                bm,
                Vector((-0.27, ly_c + dy_s, zs)),
                Vector(( 0.27, ly_c + dy_s, zs)),
                rx=0.014, rz=0.008, mat_idx=MAT_BODY,
            )

    # 5. Exterior Rear Roof Emergency Hatch Cover (Y = -2.70m on rear roof Z = 3.260m,
    #    matching interior Roof_Hatch_Rear! Rounded 8-pt white lid +2.2cm proud w/ thin black gasket!)
    yh = bp.ROOF_HATCH_REAR_EXT_Y
    hx_h, hy_h, ch_h = 0.315, 0.275, 0.045
    pts_h_2d = [
        (-hx_h + ch_h, -hy_h), ( hx_h - ch_h, -hy_h),
        ( hx_h, -hy_h + ch_h), ( hx_h,  hy_h - ch_h),
        ( hx_h - ch_h,  hy_h), (-hx_h + ch_h,  hy_h),
        (-hx_h,  hy_h - ch_h), (-hx_h, -hy_h + ch_h),
    ]

    def rear_roof_z(abs_x: float) -> float:
        ax = min(0.837, max(0.0, abs_x))
        t = 1.0 - (ax / 0.837)
        return (bp.ROOF_LOW_Z - 0.022) + 0.022 * math.sin(0.5 * math.pi * t)

    h_rings = []
    ring_cfgs = [
        (1.03, -0.008, MAT_TRIM),   # embedded rubber gasket base
        (1.02,  0.007, MAT_TRIM),   # crisp thin black rubber perimeter gasket
        (0.95,  0.022, MAT_BODY),   # painted white rounded hatch lid (+2.2cm proud!)
    ]
    for (sc, dz, _) in ring_cfgs:
        h_rings.append([
            bm.verts.new(Vector((px * sc, yh + py * sc, rear_roof_z(abs(px * sc)) + dz)))
            for (px, py) in pts_h_2d
        ])
    hf = []
    for ri_h in range(len(ring_cfgs) - 1):
        ra, rb = h_rings[ri_h], h_rings[ri_h + 1]
        mi = ring_cfgs[ri_h + 1][2]
        for i in range(8):
            ni = (i + 1) % 8
            f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
            f.material_index = mi
            f.smooth = True
            hf.append(f)
    hf.extend(_cap_ring_triangles(bm, h_rings[0], MAT_TRIM, reverse=True))
    hf.extend(_cap_ring_triangles(bm, h_rings[-1], MAT_BODY, reverse=False))
    _ensure_island_outward(bm, hf)

    return finalize_m02_object(
        "Roof_AC_Pod", bm, Vector((0.0, 0.0, 0.0)), materials, collection
    )


# ---------------------------------------------------------------------------
# Part 3: Curved Flush Glazing System (`Glass_Exterior`)
# ---------------------------------------------------------------------------
def build_glass_exterior(materials: list, collection):
    """Build wide arched rounded-corner windshield (|X|~1.13m), refined 0.88m 7-pane
    side glazing (Z=1.86..2.74m, ending at slim D-pillar Y=-5.78m & slanted B-pillar),
    low driver side glass (Z=1.05..2.74m), and rounded inverted-trapezoid rear window."""
    bm = bmesh.new()
    inset = 0.008
    thick = 0.008

    # 1. Wide Curved 2-Axis Panoramic Windshield (|u| <= 0.733 -> |X| ~ 1.13m, seamless fit!)
    u_ws = [-0.735 + (i / 12.0) * 1.470 for i in range(13)]
    z_ws = [1.260, 1.340, 1.800, 2.340, 2.770, 2.875]
    ws_out, ws_in = [], []
    for ri_z, z_b in enumerate(z_ws):
        ro, ri = [], []
        for u in u_ws:
            au = abs(u)
            z = z_b
            if ri_z == len(z_ws) - 1:
                if au <= 0.66:
                    t_a = 1.0 - (au / 0.66) ** 2
                    z = 2.845 + 0.032 * t_a
                else:
                    t_s = (au - 0.66) / 0.34
                    s_s = 0.5 - 0.5 * math.cos(math.pi * t_s)
                    z = 2.845 * (1.0 - s_s) + 2.740 * s_s
            elif ri_z == 0 and au > 0.66:
                t_s = (au - 0.66) / 0.34
                s_s = 0.5 - 0.5 * math.cos(math.pi * t_s)
                z = 1.260 * (1.0 - s_s) + 1.170 * s_s
            x, y = eval_nose_xy(u, z)
            nx = -0.35 * u
            ny = -math.sqrt(max(0.2, 1.0 - nx * nx))
            n_in = Vector((nx, ny, -0.10)).normalized()
            p0 = Vector((x, y, z)) + n_in * inset
            ro.append(p0)
            ri.append(p0 + n_in * thick)
        ws_out.append(ro)
        ws_in.append(ri)

    def ws_mat(r, c):
        if r == 0 or r == len(z_ws) - 2 or c == 0 or c == len(u_ws) - 2:
            return MAT_TRIM
        return MAT_GLASS

    add_curved_solid_sheet(bm, ws_out, ws_in, MAT_GLASS, MAT_GLASS, MAT_TRIM, outer_face_mat_fn=ws_mat, inner_face_mat_fn=ws_mat)

    # 2. Left & Right Refined 0.88m 7-Pane Passenger Windows with 5-Point R=0.14m Corner Arc
    #    AND Smooth Window #7 Bottom Upsweep (1.860m at Y=-4.40 -> 2.000m at D-pillar Y=-5.78)!
    pane_splits = [-5.70 + k * (4.10 - (-5.70)) / 7.0 for k in range(1, 7)]
    y_pass = [-5.78, -5.32, -4.86, -4.40]
    for ys in pane_splits:
        y_pass.extend([ys - 0.018, ys + 0.018])
    y_pass.extend([4.10, 4.15, 4.20, 4.25, 4.30, 4.45])
    mullion_cols = {4 + 2 * k for k in range(6)}

    z_fracs = [0.0, 0.055, 0.945, 1.0]  # lean 3-row glazing
    for side in (-1.0, 1.0):
        sg_out, sg_in = [], []
        for zf in z_fracs:
            ro, ri = [], []
            for ci, yb in enumerate(y_pass):
                # Window #7 upsweep (ci <= 3) & 5-point true circular fillet R=0.14m on Window #1!
                z_lo = side_window_bottom_z(yb) - 0.005
                n_yp = len(y_pass)
                if ci == n_yp - 5:
                    z_lo = 1.863
                elif ci == n_yp - 4:
                    z_lo = 1.885
                elif ci == n_yp - 3:
                    z_lo = 1.923
                elif ci == n_yp - 2:
                    z_lo = 1.973
                elif ci == n_yp - 1:
                    z_lo = 2.040
                z_hi = 2.745
                z = z_lo + zf * (z_hi - z_lo)
                y = yb
                if ci == 0:
                    z_dp0 = side_window_bottom_z(bp.DPILLAR_Y_BOTTOM)
                    t_dp = max(0.0, (z - z_dp0) / (2.740 - z_dp0))
                    y = bp.DPILLAR_Y_BOTTOM + t_dp * (bp.DPILLAR_Y_TOP - bp.DPILLAR_Y_BOTTOM)
                elif ci == n_yp - 1:
                    t_bp = max(0.0, min(1.0, (z - 1.340) / (2.740 - 1.340)))
                    y = 4.465 - 0.130 * (0.25 * t_bp + 0.75 * (0.5 - 0.5 * math.cos(math.pi * t_bp)))
                x_abs = flank_half_width(z) - inset
                ro.append(Vector((side * x_abs, y, z)))
                ri.append(Vector((side * (x_abs - thick), y, z)))
            sg_out.append(ro)
            sg_in.append(ri)

        def pg_mat(r, c):
            if r == 0 or r == len(z_fracs) - 2 or c in mullion_cols:
                return MAT_TRIM
            return MAT_GLASS

        add_curved_solid_sheet(bm, sg_out, sg_in, MAT_GLASS, MAT_GLASS, MAT_TRIM, outer_face_mat_fn=pg_mat, inner_face_mat_fn=pg_mat)

    # 3. Left Low Driver Side Window (smooth curved upward lower sill into A-pillar matching ce4032dc.jpg!)
    dg_out, dg_in = [], []
    zf_drv = [0.0, 0.04, 0.96, 1.0]
    for zf in zf_drv:
        ro, ri = [], []
        for yf in (0.0, 0.25, 0.50, 0.75, 1.0):
            z_bot_d = driver_window_bottom_z(yf) - 0.005
            z = z_bot_d + zf * (2.745 - z_bot_d)
            t_bp = max(0.0, min(1.0, (z - 1.050) / (2.740 - 1.050)))
            y_back = 4.600 - 0.130 * (0.25 * t_bp + 0.75 * (0.5 - 0.5 * math.cos(math.pi * t_bp))) - 0.005
            y_front = front_flank_seam_y(z) + 0.005
            y = y_back + yf * (y_front - y_back)
            x_abs = flank_half_width(z) - inset
            ro.append(Vector((-x_abs, y, z)))
            ri.append(Vector((-(x_abs - thick), y, z)))
        dg_out.append(ro)
        dg_in.append(ri)

    def drv_mat(r, c):
        if r == 0 or r == len(zf_drv) - 2:
            return MAT_TRIM
        return MAT_GLASS

    add_curved_solid_sheet(bm, dg_out, dg_in, MAT_GLASS, MAT_GLASS, MAT_TRIM, outer_face_mat_fn=drv_mat, inner_face_mat_fn=drv_mat)

    # 4. Rear Rounded Inverted-Trapezoid Window (nested cleanly inside wide V-curve black surround)
    u_rw = [-0.60 + (i / 8.0) * 1.20 for i in range(9)]
    zf_rw = [0.0, 0.08, 0.92, 1.0]
    rw_out, rw_in = [], []
    for zf in zf_rw:
        ro, ri = [], []
        for u in u_rw:
            u_eff = u * (0.87 + 0.13 * zf)
            t_vw = abs(u_eff) / 0.52
            z_bot = 2.230 + 0.045 * (t_vw * t_vw)
            z_top = 2.805 + 0.025 * max(0.0, 1.0 - (abs(u_eff) / 0.60) ** 2)
            z = z_bot + zf * (z_top - z_bot)
            x, y = eval_rear_xy(u_eff, min(3.15, z))
            p0 = Vector((x, y + inset, z))
            ro.append(p0)
            ri.append(p0 + Vector((0.0, thick, 0.0)))
        rw_out.append(ro)
        rw_in.append(ri)

    def rw_mat(r, c):
        if r == 0 or r == len(zf_rw) - 2 or c == 0 or c == len(u_rw) - 2:
            return MAT_TRIM
        return MAT_GLASS

    add_curved_solid_sheet(bm, rw_out, rw_in, MAT_GLASS, MAT_GLASS, MAT_TRIM, outer_face_mat_fn=rw_mat, inner_face_mat_fn=rw_mat)

    return finalize_m02_object(
        "Glass_Exterior", bm, Vector((0.0, 0.0, 0.0)), materials, collection
    )


# ---------------------------------------------------------------------------
# Part 4: Deep-Glass Front Passenger Door (`Door_Front`) & Arm (`Door_Front_Arm`)
# ---------------------------------------------------------------------------
def build_door_front(materials: list, collection):
    """Build authentic Bluesky flush-skirt deep-glass REARWARD swing-plug Door_Front
    (+X, Y in [4.626..door_front_front_edge_y(z)-0.006], Z in [0.304..2.734], Pivot at REAR hinge (1.21, 4.64, 1.50)):
      - Front edge sits 100% FLUSH on the flat flank with uniform 6mm shutline all the way down to Z=0.300m
        against Body_Chassis's painted white front fender jamb (ZERO black wedge gap!).
      - Curved lower black glass trim meets Body_Chassis's black A-pillar bottom at EXACT Z=1.175m (ZERO step!)."""
    bm = bmesh.new()
    gap = 0.006
    thick = 0.024

    # Rows 0..10: lower white panel 0.304..door_front_glass_bottom_z (meets 1.175m flush at front!),
    # black lower glass trim, lower glass, slim transom 1.48, upper glass, top trim
    z_rows_base = [0.304, 0.560, 0.860, 0.896, 1.180, 1.460, 1.500, 1.920, 2.340, 2.685, 2.734]
    y_fracs = [0.0, 0.05, 0.26, 0.48, 0.72, 0.94, 1.0]

    g_out, g_in = [], []
    for ri, z_b in enumerate(z_rows_base):
        is_glass_row = ri in (3, 4, 5, 7, 8, 9)
        ro, ri_row = [], []
        for ci, yf in enumerate(y_fracs):
            # Smooth C1 upward curve reaching EXACT Z=1.175m at yf=1.0 -> seamless merge with A-pillar!
            z = z_b
            lift = door_front_glass_bottom_z(yf) - 0.860
            if ri == 1:
                z = 0.560 + 0.35 * lift
            elif ri in (2, 3):
                z = z_b + lift
            elif ri == 4:
                z = max(z_b, door_front_glass_bottom_z(yf) + 0.145)
            y_back = 4.620 + gap
            y_front = door_front_front_edge_y(z) - gap
            x_surf = flank_half_width(z)
            y = y_back + yf * (y_front - y_back)
            dx_in = 0.006 if (is_glass_row and 1 <= ci <= len(y_fracs) - 2) else 0.0
            if ri in (0, len(z_rows_base) - 1) or ci in (0, len(y_fracs) - 1):
                dx_in += 0.0025
            ro.append(Vector((x_surf - dx_in, y, z)))
            ri_row.append(Vector((x_surf - thick, y, z)))
        g_out.append(ro)
        g_in.append(ri_row)

    def door_outer_mat(r, c):
        # Flush white painted skirt ALL THE WAY down to Z=0.304m & meeting white fender at Z=1.175m!
        if r <= 1:
            return MAT_BODY
        if r in (2, 5, 9) or c in (0, len(y_fracs) - 2):
            return MAT_TRIM
        return MAT_GLASS

    def door_inner_mat(r, c):
        if r in (3, 4, 6, 7, 8) and 1 <= c <= len(y_fracs) - 3:
            return MAT_GLASS
        if r in (2, 5, 9) or c in (0, len(y_fracs) - 2):
            return MAT_TRIM
        return MAT_WELL

    add_curved_solid_sheet(
        bm, g_out, g_in, MAT_BODY, MAT_WELL, MAT_TRIM,
        outer_face_mat_fn=door_outer_mat, inner_face_mat_fn=door_inner_mat,
    )

    return finalize_m02_object(
        "Door_Front", bm, Vector(bp.DOOR_FRONT_PIVOT), materials, collection
    )


def build_door_front_arm(materials: list, collection):
    """Watertight twin-tube curved pneumatic REARWARD swing-plug door hinge arm anchored solidly
    to the REAR bulkhead of the front stepwell at (1.060, 4.740, 0.720) -> Door_Front bracket at (1.185, 5.190, 0.900)."""
    bm = bmesh.new()
    pivot = Vector(bp.DOOR_FRONT_ARM_PIVOT)

    def add_tube_sweep(pts: list, radius: float, n_seg: int = 16, mat_idx: int = MAT_STEEL):
        rings = []
        for idx, p in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            u = tang.cross(ref).normalized()
            v = tang.cross(u).normalized()
            rings.append([
                bm.verts.new(p + (u * math.cos(2 * math.pi * i / n_seg) + v * math.sin(2 * math.pi * i / n_seg)) * radius)
                for i in range(n_seg)
            ])
        faces = []
        for si in range(len(rings) - 1):
            r0, r1 = rings[si], rings[si + 1]
            for i in range(n_seg):
                ni = (i + 1) % n_seg
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                f.material_index = mat_idx
                f.smooth = True
                faces.append(f)
        faces.extend(_cap_ring_triangles(bm, rings[0], mat_idx, reverse=True))
        faces.extend(_cap_ring_triangles(bm, rings[-1], mat_idx, reverse=False))
        _ensure_island_outward(bm, faces)

    # Vertical pneumatic drive shaft mounted firmly on rear stepwell wall (1.060, 4.740)
    add_tube_sweep([Vector((1.060, 4.740, 0.56)), Vector((1.060, 4.740, 0.94))], 0.022, 12, MAT_STEEL)
    # Twin curved swing-plug parallel arms reaching forward & outward to inner Door_Front bracket (1.185, 5.190, 0.900)
    for dz in (0.0, 0.085):
        arm_pts = [
            Vector((1.060, 4.740, 0.720 + dz)),
            Vector((1.092, 4.900, 0.775 + dz)),
            Vector((1.142, 5.055, 0.840 + dz)),
            Vector((1.185, 5.190, 0.900 + dz)),
        ]
        add_tube_sweep(arm_pts, 0.014, 12, MAT_STEEL)

    # Mounting bracket plate mating cleanly onto inner face of Door_Front at (1.185, 5.190, 0.942)
    add_clean_box(
        bm, center=Vector((1.185, 5.190, 0.942)), size=Vector((0.018, 0.090, 0.125)),
        mat_idx=MAT_STEEL,
    )

    return finalize_m02_object("Door_Front_Arm", bm, pivot, materials, collection)


# ---------------------------------------------------------------------------
# Part 5: Six Curved Luggage Bay Doors (Handles Positioned at Z in [0.66..0.74m]!)
# ---------------------------------------------------------------------------
def build_luggage_door(
    name: str,
    side_sign: float,
    y_min: float,
    y_max: float,
    pivot: tuple,
    materials: list,
    collection,
):
    """Watertight curved luggage bay door matching flank curvature 1:1, with ergonomic
    recessed matte-black handle pocket at Z in [0.66..0.74m] (leaving Z~0.50m clean
    for Module 3 amber side-marker reflectors)."""
    bm = bmesh.new()
    gap_y = 0.004
    y0, y1 = y_min + gap_y, y_max - gap_y
    z0, z1 = bp.LUGGAGE_DOOR_Z_RANGE[0] + 0.004, bp.LUGGAGE_DOOR_Z_RANGE[1] - 0.004
    thick = 0.022

    # Lean curved flank profile + handle pocket strictly at Z in [0.660..0.740m] (rows 2..3)!
    z_rows = [z0, 0.440, 0.660, 0.740, 1.060, z1]
    y_fracs = [0.0, 0.435, 0.50, 0.565, 1.0]

    g_out, g_in = [], []
    for ri, z in enumerate(z_rows):
        x_surf = flank_half_width(z)
        ro, ri_row = [], []
        for ci, yf in enumerate(y_fracs):
            y = y0 + yf * (y1 - y0)
            bevel_in = 0.004 if (ri in (0, len(z_rows) - 1) or ci in (0, len(y_fracs) - 1)) else 0.0
            if ri in (2, 3) and ci == 2:
                bevel_in += 0.008
            ro.append(Vector((side_sign * (x_surf - bevel_in), y, z)))
            ri_row.append(Vector((side_sign * (x_surf - thick), y, z)))
        g_out.append(ro)
        g_in.append(ri_row)

    def lug_outer_mat(r, c):
        if r == 2 and c in (1, 2):  # Z in [0.660..0.740m] recessed matte-black handle!
            return MAT_TRIM
        return MAT_BODY

    add_curved_solid_sheet(
        bm, g_out, g_in, MAT_BODY, MAT_WELL, MAT_TRIM, outer_face_mat_fn=lug_outer_mat
    )

    return finalize_m02_object(name, bm, Vector(pivot), materials, collection)


# ---------------------------------------------------------------------------
# Part 6: Pass-Through 3-Bay Luggage Interior (`LuggageBay_Interior`)
# ---------------------------------------------------------------------------
def build_luggage_bay_interior(materials: list, collection):
    bm = bmesh.new()
    y_min, y_max = bp.LUGGAGE_BAY_Y_RANGE
    y_mid = 0.5 * (y_min + y_max)
    y_len = y_max - y_min
    z_fl = bp.LUGGAGE_FLOOR_Z
    z_cl = bp.LUGGAGE_CEILING_Z

    add_clean_box(
        bm, center=Vector((0.0, y_mid, z_fl + 0.008)), size=Vector((2.40, y_len, 0.016)),
        mat_idx=MAT_WELL,
    )
    for rx in (-0.90, -0.45, 0.0, 0.45, 0.90):
        add_clean_box(
            bm, center=Vector((rx, y_mid, z_fl + 0.018)), size=Vector((0.036, y_len - 0.08, 0.008)),
            mat_idx=MAT_STEEL,
        )
    add_clean_box(
        bm, center=Vector((0.0, y_mid, z_cl + 0.014)), size=Vector((2.42, y_len, 0.028)),
        mat_idx=MAT_WELL,
    )
    bh_h = z_cl - z_fl
    bh_cz = 0.5 * (z_fl + z_cl)
    add_clean_box(
        bm, center=Vector((0.0, y_max - 0.014, bh_cz)), size=Vector((2.40, 0.028, bh_h)),
        mat_idx=MAT_WELL,
    )
    add_clean_box(
        bm, center=Vector((0.0, y_min + 0.014, bh_cz)), size=Vector((2.40, 0.028, bh_h)),
        mat_idx=MAT_WELL,
    )
    for py in (1.000, -0.510):
        for sx in (-1.170, 1.170):
            add_clean_box(
                bm, center=Vector((sx, py, bh_cz)), size=Vector((0.055, 0.038, bh_h)),
                mat_idx=MAT_STEEL,
            )
        add_clean_box(
            bm, center=Vector((0.0, py, z_cl - 0.028)), size=Vector((2.28, 0.038, 0.052)),
            mat_idx=MAT_STEEL,
        )

    return finalize_m02_object(
        "LuggageBay_Interior", bm, Vector((0.0, 0.0, 0.0)), materials, collection
    )


# ---------------------------------------------------------------------------
# Comprehensive Module 2 + Combined M1+M2 QA Audit (Strict Assertions)
# ---------------------------------------------------------------------------
def audit_module2(m1_objs: list, m2_objs: list) -> dict:
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def scan_group(objs):
        per_obj = {}
        tot_tris = tot_ngons = tot_nm = tot_inv = 0
        unapplied = []
        mats = set()
        bmin = Vector((1e9, 1e9, 1e9))
        bmax = Vector((-1e9, -1e9, -1e9))

        for obj in objs:
            if (obj.scale - Vector((1.0, 1.0, 1.0))).length > 1e-5:
                unapplied.append((obj.name, tuple(obj.scale)))

            ev = obj.evaluated_get(depsgraph)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            tris = len(me.loop_triangles)
            ngons = sum(1 for p in me.polygons if len(p.vertices) > 4)

            mw = obj.matrix_world
            for v in me.vertices:
                w = mw @ v.co
                bmin.x, bmin.y, bmin.z = min(bmin.x, w.x), min(bmin.y, w.y), min(bmin.z, w.z)
                bmax.x, bmax.y, bmax.z = max(bmax.x, w.x), max(bmax.y, w.y), max(bmax.z, w.z)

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
                "pivot": tuple(round(c, 4) for c in obj.location),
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
            "bbox_min": bmin,
            "bbox_max": bmax,
        }

    r1 = scan_group(m1_objs)
    r2 = scan_group(m2_objs)
    all_mats = sorted(r1["materials"] | r2["materials"])
    comb_min = Vector((
        min(r1["bbox_min"].x, r2["bbox_min"].x),
        min(r1["bbox_min"].y, r2["bbox_min"].y),
        min(r1["bbox_min"].z, r2["bbox_min"].z),
    ))
    comb_max = Vector((
        max(r1["bbox_max"].x, r2["bbox_max"].x),
        max(r1["bbox_max"].y, r2["bbox_max"].y),
        max(r1["bbox_max"].z, r2["bbox_max"].z),
    ))

    body_obj = bpy.data.objects["Body_Chassis"]
    ev_b = body_obj.evaluated_get(depsgraph)
    me_b = ev_b.to_mesh()
    b_min = Vector((1e9, 1e9, 1e9))
    b_max = Vector((-1e9, -1e9, -1e9))
    for v in me_b.vertices:
        w = body_obj.matrix_world @ v.co
        b_min.x, b_min.y, b_min.z = min(b_min.x, w.x), min(b_min.y, w.y), min(b_min.z, w.z)
        b_max.x, b_max.y, b_max.z = max(b_max.x, w.x), max(b_max.y, w.y), max(b_max.z, w.z)
    # Also verify zero forehead inner-wall foldbacks
    forehead_pokes = sum(
        1 for p in me_b.polygons
        if p.material_index < len(me_b.materials)
        and me_b.materials[p.material_index].name == "mat_wheelwell_dark"
        and p.center.z > 3.40 and p.center.y > 4.50 and p.normal.z > 0.1
    )
    ev_b.to_mesh_clear()

    report = {
        "m1": r1,
        "m2": r2,
        "m1_tris": r1["tris"],
        "m2_tris": r2["tris"],
        "total_tris": r1["tris"] + r2["tris"],
        "body_bbox_min": tuple(round(c, 4) for c in b_min),
        "body_bbox_max": tuple(round(c, 4) for c in b_max),
        "comb_bbox_min": tuple(round(c, 4) for c in comb_min),
        "comb_bbox_max": tuple(round(c, 4) for c in comb_max),
        "all_materials": all_mats,
        "forehead_pokes": forehead_pokes,
    }

    print("=" * 78)
    print("BLUESKY_45 MODULE 2 (REV 2) QA AUDIT REPORT (M01 + M02 COMBINED)")
    print("=" * 78)
    for name, info in r2["per_object"].items():
        print(
            f"  {name:20s} | tris={info['tris']:5d} | pivot={info['pivot']} "
            f"| ngons={info['ngons']} | nm={info['non_manifold']} | inv={info['inverted']}"
        )
    print("-" * 78)
    print(f"  M01 CHASSIS & WHEELS : {report['m1_tris']:6d} tris (preserved untouched)")
    print(f"  M02 EXTERIOR SHELL   : {report['m2_tris']:6d} tris (target 13500-15800, hard <= 16000)")
    print(f"  TOTAL M01 + M02      : {report['total_tris']:6d} tris (hard <= 24000)")
    print(f"  BODY_CHASSIS BBOX    : MIN={report['body_bbox_min']}  MAX={report['body_bbox_max']}")
    print(f"  FULL COACH BBOX      : MIN={report['comb_bbox_min']}  MAX={report['comb_bbox_max']}")
    print(f"  COACH LENGTH (Y)     : {report['comb_bbox_max'][1] - report['comb_bbox_min'][1]:.4f} m (spec 12.1800 m)")
    print(f"  TOTAL MATERIALS ({len(all_mats)})  : {all_mats} (limit <= 9)")
    print(f"  M02 N-GONS / NM / INV: {r2['ngons']} / {r2['non_manifold']} / {r2['inverted']} | forehead_pokes={forehead_pokes}")
    print(f"  UNAPPLIED SCALES     : {r1['unapplied_scale'] + r2['unapplied_scale']}")
    print("=" * 78)

    missing = [n for n in bp.M02_REQUIRED_OBJECTS if n not in r2["per_object"]]
    assert not missing, f"FAIL: Missing required M02 objects: {missing}"
    assert r2["tris"] <= bp.M02_HARD_TRIS_CAP, f"FAIL: M02 tris {r2['tris']} > {bp.M02_HARD_TRIS_CAP}"
    assert report["total_tris"] <= bp.M01_M02_HARD_TRIS_CAP, f"FAIL: M1+M2 tris {report['total_tris']} > 24000"
    assert len(all_mats) <= bp.M01_M02_MAX_MATERIALS, f"FAIL: Materials {len(all_mats)} > 9"
    assert r2["ngons"] == 0 and r2["non_manifold"] == 0 and r2["inverted"] == 0, "FAIL: Mesh health"
    assert forehead_pokes == 0, f"FAIL: Forehead foldback pokes={forehead_pokes}"
    assert not r2["unapplied_scale"] and not r1["unapplied_scale"], "FAIL: Unapplied scale!"
    assert abs(comb_min.z) < 1e-4, f"FAIL: Full coach Z_min={comb_min.z} != 0.000m"
    assert max(abs(b_min.x), abs(b_max.x)) <= 1.263, f"FAIL: Body |X| > 1.262m ({b_min.x}, {b_max.x})"

    return report


# ---------------------------------------------------------------------------
# Cycles Studio QA Rendering Suite (8 Crisp 1280x720 PNGs, Temporary QA_Studio)
# ---------------------------------------------------------------------------
def _aim_camera(cam_obj, location: tuple, target: tuple) -> None:
    loc = Vector(location)
    tgt = Vector(target)
    cam_obj.location = loc
    cam_obj.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()


def _setup_qa_studio() -> tuple:
    scene = bpy.context.scene
    qa_col = bpy.data.collections.new("QA_Studio")
    scene.collection.children.link(qa_col)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 44
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 6

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    try:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            scene.view_settings.look = "None"
        scene.view_settings.exposure = -0.25
    except Exception:
        scene.view_settings.exposure = -0.25

    world = bpy.data.worlds.new("QA_Studio_World")
    world.use_nodes = True
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.44, 0.48, 0.54, 1.0)
        bg.inputs["Strength"].default_value = 0.62
    scene.world = world

    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=1, y_segments=1, size=80.0)
    for v in bm_g.verts:
        v.co.z = -0.0008
    me_g = bpy.data.meshes.new("QA_Studio_Ground_Mesh")
    bm_g.to_mesh(me_g)
    bm_g.free()
    mat_g = _make_pbr_material("mat_qa_ground", "#9EA6B2", 0.0, 0.88, 0.18)
    me_g.materials.append(mat_g)
    ground_obj = bpy.data.objects.new("QA_Studio_Ground", me_g)
    qa_col.objects.link(ground_obj)

    def add_area(name, loc, target, energy, sx, sy, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        qa_col.objects.link(lo)
        _aim_camera(lo, loc, target)
        return lo

    add_area("QA_Overhead_Strip", (0.0,   0.0,  9.5), (0.0, 0.0, 1.6), 1900.0, 2.2, 13.5, (1.00, 0.99, 0.98))
    add_area("QA_Key_FrontLeft",  (-9.0, 10.0,  6.0), (0.0, 0.5, 1.6), 1600.0, 6.5,  4.0, (1.00, 0.98, 0.95))
    add_area("QA_Fill_FrontRight",(9.5,   9.0,  5.0), (0.0, 0.5, 1.6), 1200.0, 6.5,  4.0, (0.94, 0.97, 1.00))
    add_area("QA_Rim_RearRight",  (8.5, -10.5,  5.5), (0.0, -1.5, 1.6), 1500.0, 6.5,  4.0, (0.98, 0.99, 1.00))
    add_area("QA_Rim_RearLeft",   (-8.5,-10.0,  4.5), (0.0, -2.0, 1.5), 1100.0, 6.0,  3.5, (0.96, 0.98, 1.00))

    cam_data = bpy.data.cameras.new("QA_Camera")
    cam_data.clip_start = 0.05
    cam_data.clip_end = 250.0
    cam_obj = bpy.data.objects.new("QA_Camera", cam_data)
    qa_col.objects.link(cam_obj)
    scene.camera = cam_obj

    return qa_col, cam_obj, world, mat_g


def _render_wireframe_clay(cam_obj, all_objs: list, out_path: str) -> None:
    scene = bpy.context.scene
    mat_clay = _make_pbr_material("mat_qa_clay", "#CDD3DC", 0.0, 0.78, 0.16)
    mat_wire = _make_pbr_material("mat_qa_wire", "#090B0F", 0.0, 1.00, 0.00)

    saved = []
    for obj in all_objs:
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
        wf.thickness = 0.0045
        wf.use_replace = False
        wf.use_even_offset = True
        wf.material_offset = 1

    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = 40.0
    _aim_camera(cam_obj, (-9.8, 11.2, 3.6), (0.0, -0.1, 1.65))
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


def render_m02_qa_suite(all_objs: list) -> list:
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = _setup_qa_studio()
    scene = bpy.context.scene
    outputs = []

    def shoot(filename: str, cam_type: str, lens_or_scale: float, loc: tuple, tgt: tuple):
        fp = os.path.join(bp.QA_RENDERS_DIR, filename)
        cam_obj.data.type = cam_type
        if cam_type == "PERSP":
            cam_obj.data.lens = lens_or_scale
        else:
            cam_obj.data.ortho_scale = lens_or_scale
        _aim_camera(cam_obj, loc, tgt)
        bpy.context.view_layer.update()
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        outputs.append(fp)

    # 1. m02_01_front_three_quarter.png
    shoot("m02_01_front_three_quarter.png", "PERSP", 40.0, (-9.6, 11.2, 3.3), (0.0, -0.10, 1.68))

    # 2. m02_02_rear_three_quarter.png
    shoot("m02_02_rear_three_quarter.png", "PERSP", 40.0, (9.6, -11.4, 3.3), (0.0, 0.05, 1.68))

    # 3. m02_03_side_ortho_left.png
    shoot("m02_03_side_ortho_left.png", "ORTHO", 14.0, (-16.0, -0.05, 1.78), (0.0, -0.05, 1.78))

    # 4. m02_04_front_elevation.png
    shoot("m02_04_front_elevation.png", "PERSP", 44.0, (0.0, 16.0, 1.80), (0.0, 5.80, 1.78))

    # 5. m02_05_rear_elevation.png
    shoot("m02_05_rear_elevation.png", "PERSP", 44.0, (0.0, -16.2, 1.80), (0.0, -5.90, 1.76))

    # 6a. m02_06a_luggage_open_left.png
    lug_l_names = ("LuggageDoor_L1", "LuggageDoor_L2", "LuggageDoor_L3")
    saved_tf = {}
    for ln in lug_l_names:
        o = bpy.data.objects[ln]
        saved_tf[ln] = (o.location.copy(), o.rotation_euler.copy())
        o.location = o.location + Vector((-0.24, 0.0, 0.86))
        o.rotation_euler = Euler((0.0, math.radians(-8.0), 0.0), "XYZ")

    shoot("m02_06a_luggage_open_left.png", "PERSP", 36.0, (-7.2, 3.6, 1.50), (-0.3, 0.15, 0.92))

    for ln, (oloc, orot) in saved_tf.items():
        o = bpy.data.objects[ln]
        o.location = oloc
        o.rotation_euler = orot

    # 6b. m02_06b_front_door_open_right.png
    o_df = bpy.data.objects["Door_Front"]
    o_arm = bpy.data.objects["Door_Front_Arm"]
    df_loc0, df_rot0 = o_df.location.copy(), o_df.rotation_euler.copy()
    arm_loc0, arm_rot0 = o_arm.location.copy(), o_arm.rotation_euler.copy()

    ang_open = math.radians(112.0)
    o_arm.rotation_euler = Euler((0.0, 0.0, ang_open), "XYZ")
    v_arm = Vector((1.182 - 1.060, 5.160 - 5.480, 0.0))
    v_arm_rot = Euler((0.0, 0.0, ang_open), "XYZ").to_matrix() @ v_arm
    delta_door = v_arm_rot - v_arm
    o_df.location = df_loc0 + delta_door + Vector((0.025, 0.0, 0.0))
    o_df.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")

    shoot("m02_06b_front_door_open_right.png", "PERSP", 36.0, (6.2, 7.6, 1.65), (1.05, 5.20, 1.45))

    o_df.location, o_df.rotation_euler = df_loc0, df_rot0
    o_arm.location, o_arm.rotation_euler = arm_loc0, arm_rot0

    # 7. m02_07_wireframe_clay.png
    p7 = os.path.join(bp.QA_RENDERS_DIR, "m02_07_wireframe_clay.png")
    _render_wireframe_clay(cam_obj, all_objs, p7)
    outputs.append(p7)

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
# Main Entrypoint: Load M01 -> Build M02 Rev 2 -> Audit -> Save -> Render 8 PNGs
# ---------------------------------------------------------------------------
def build_and_save_m02() -> tuple:
    """Load M01 -> Build M02 Rev 3 -> Audit -> Save pristine closed-doors bluesky_45_m02.blend."""
    assert os.path.isfile(bp.M01_BLEND_PATH), f"Missing M01 checkpoint: {bp.M01_BLEND_PATH}"
    clear_scene_safely()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    tmp_fd, tmp_m1 = tempfile.mkstemp(suffix="_m01_load.blend")
    os.close(tmp_fd)
    try:
        shutil.copy2(bp.M01_BLEND_PATH, tmp_m1)
        with bpy.data.libraries.load(tmp_m1, link=False) as (data_from, data_to):
            assert bp.M01_COLLECTION_NAME in data_from.collections
            data_to.collections = [bp.M01_COLLECTION_NAME]
    finally:
        if os.path.isfile(tmp_m1):
            os.remove(tmp_m1)

    m1_col = bpy.data.collections.get(bp.M01_COLLECTION_NAME)
    assert m1_col is not None
    scene.collection.children.link(m1_col)
    m1_objs = list(m1_col.objects)

    m2_col = bpy.data.collections.new(bp.M02_COLLECTION_NAME)
    scene.collection.children.link(m2_col)

    materials = get_or_create_m02_materials()

    body = build_body_chassis_bluesky(materials, m2_col)
    ac_pod = build_roof_ac_pod(materials, m2_col)
    glass = build_glass_exterior(materials, m2_col)
    lug_int = build_luggage_bay_interior(materials, m2_col)
    door_f = build_door_front(materials, m2_col)
    door_arm = build_door_front_arm(materials, m2_col)

    m2_objs = [body, ac_pod, glass, lug_int, door_f, door_arm]

    bay_specs = (
        ("LuggageDoor_L1", -1.0,  1.01,  2.50),
        ("LuggageDoor_L2", -1.0, -0.50,  0.99),
        ("LuggageDoor_L3", -1.0, -2.02, -0.52),
        ("LuggageDoor_R1",  1.0,  1.01,  2.50),
        ("LuggageDoor_R2",  1.0, -0.50,  0.99),
        ("LuggageDoor_R3",  1.0, -2.02, -0.52),
    )
    for (dname, sgn, y0, y1) in bay_specs:
        m2_objs.append(
            build_luggage_door(dname, sgn, y0, y1, bp.LUGGAGE_DOOR_PIVOTS[dname], materials, m2_col)
        )

    report = audit_module2(m1_objs, m2_objs)

    os.makedirs(bp.STAGING_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=bp.M02_BLEND_PATH)
    print(f"Saved pristine checkpoint: {bp.M02_BLEND_PATH}")
    return report, m1_objs, m2_objs


def main() -> dict:
    report, m1_objs, m2_objs = build_and_save_m02()

    rendered = render_m02_qa_suite(m1_objs + m2_objs)
    print(f"Rendered {len(rendered)} QA PNGs:")
    for rp in rendered:
        sz = os.path.getsize(rp) if os.path.isfile(rp) else 0
        print(f"  {rp} ({sz:,} bytes)")

    return report


if __name__ == "__main__":
    main()
