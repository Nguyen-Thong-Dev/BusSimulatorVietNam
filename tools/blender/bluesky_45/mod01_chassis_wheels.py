#!/usr/bin/env python3
"""Module 1 Builder for Bluesky 45-Seat Coach (bluesky_45).

Builds ONLY Module 1 inside Collection 'M01_Chassis_Wheels':
  - Wheel_FL, Wheel_FR : Single front commercial 295/80R22.5 steer wheels (32-seg outer
                         tires), convex 10-hole Alcoa alloy rims (r_hole=0.0265m),
                         chamfered dark center hubcaps, 10 hex chamfered lug nuts & drums.
  - Wheel_RL, Wheel_RR : Rear dual 295/80R22.5 wheels (32-seg outer, 24-seg inner,
                         3cm dual gap), deep-dish 10-hole Alcoa rims (r_hole=0.0240m),
                         protruding rear drive hubs, 10 hex chamfered lug nuts & drums.
  - Chassis_Underbody  : Drop-frame twin longitudinal rails (Z in [0.295..0.375m] across
                         pass-through luggage bay Y in [-2.02..+2.50], arching to Z=0.78m
                         over front & rear axles), low mid crossmembers, flat 2.36m-wide
                         luggage floor pan (Z_top=0.376m), drop-center front axle + tie-bar
                         + 2 front air bellows, rear drive axle + diff + trailing arms +
                         4 rear air bellows, 4 ultra-smooth 24-seg curved wheel-well liners
                         (R=0.585m, |X| <= 1.220m), 4 beveled rubber mudflaps, relocated
                         rear fuel tank & 2 front-bay air brake reservoirs, high-mounted
                         MAT_STEEL muffler tucked under rear engine floor, and curved
                         MAT_CHROME slash-cut left-offset tailpipe with dark inner bore.

Strict Safety & QA Compliance:
  - NEVER calls bpy.ops.wm.read_factory_settings().
  - No PIL/Pillow imports (Blender 5.3 native bpy/bmesh/mathutils/math only).
  - Exact Godot-ready Blender coordinates (+X right, +Y forward, +Z up, Z=0 ground).
  - Hard Module 1 budget: 7,000-7,900 tris (hard cap <= 8,000), max 5 PBR materials.
  - Hard Luggage Bay Clearance assertion: ZERO Chassis_Underbody vertices inside
    Y in [-1.98..+2.46] may exceed Z = 0.385m.
  - All objects Apply Scale (1,1,1), 100% outward normals, 0 N-gons, 0 non-manifold edges,
    Shade Smooth + sharp edges (> 40 deg) + Weighted Normal modifier (weight=50, keep_sharp=True).
  - Saves pristine checkpoint (M01_Chassis_Wheels only) to bluesky_45_m01.blend,
    then sets up temporary QA studio lighting/ground/camera to render 5 PNGs (1280x720)
    with Cycles + OpenImageDenoise and removes all temporary QA objects afterward.
"""

import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import blueprint as bp  # noqa: E402

# ---------------------------------------------------------------------------
# Material Slot Indices (Shared Registry, Strictly Max 5 Materials)
# ---------------------------------------------------------------------------
MAT_TIRE = 0
MAT_RIM = 1
MAT_STEEL = 2
MAT_WELL = 3
MAT_CHROME = 4


# ---------------------------------------------------------------------------
# Safe Scene Cleanup (NEVER calls read_factory_settings)
# ---------------------------------------------------------------------------
def clear_scene_safely() -> None:
    """Remove all objects, custom collections, and orphan data-blocks safely."""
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

    for block_pool in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.curves,
        bpy.data.images,
        bpy.data.worlds,
    ):
        for item in list(block_pool):
            if item.users == 0:
                block_pool.remove(item)


def get_or_create_collection(name: str):
    """Create a fresh collection linked directly to the active scene."""
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


# ---------------------------------------------------------------------------
# PBR Materials (Exactly 5 Clean Materials for Module 1)
# ---------------------------------------------------------------------------
def _make_pbr_material(
    name: str,
    hex_color: str,
    metallic: float,
    roughness: float,
    specular_ior: float = 0.5,
):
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

    mat.diffuse_color = rgba
    return mat


def create_module1_materials() -> list:
    """Create the 5 standardized PBR materials for Module 1."""
    return [
        # 0: mat_tire_rubber (#1E2024 matte vulcanized commercial rubber)
        _make_pbr_material("mat_tire_rubber", "#1E2024", 0.00, 0.85, 0.30),
        # 1: mat_rim_alloy (forged Alcoa machined satin-polished aluminum alloy)
        _make_pbr_material("mat_rim_alloy", "#B8C0CA", 0.90, 0.22, 0.55),
        # 2: mat_chassis_steel (satin dark charcoal-slate painted heavy chassis steel & heat-resistant muffler)
        _make_pbr_material("mat_chassis_steel", "#2D343E", 0.50, 0.46, 0.50),
        # 3: mat_wheelwell_dark (deep matte rubberized undercoating / wheelwell / drum)
        _make_pbr_material("mat_wheelwell_dark", "#131519", 0.00, 0.92, 0.20),
        # 4: mat_exhaust_chrome (polished stainless/chrome coach tailpipe & lug nuts)
        _make_pbr_material("mat_exhaust_chrome", "#D0D6DE", 0.96, 0.14, 0.60),
    ]


# ---------------------------------------------------------------------------
# Watertight BMesh Primitives (0 N-gons, 0 Non-Manifold, Verified Outward Normals)
# ---------------------------------------------------------------------------
def _ensure_island_outward(bm: bmesh.types.BMesh, faces: list) -> None:
    """Recalculate normals outward and guarantee strictly positive signed volume."""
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
    """Close a planar convex ring with (n - 2) clean triangles (zero N-gons)."""
    n = len(ring)
    out = []
    lo = 0
    hi = n - 1
    toggle = True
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


def add_revolved_x(
    bm: bmesh.types.BMesh,
    profile_rx: list,
    n_seg: int,
    mat_idx: int,
    closed_profile: bool = True,
    center_offset: Vector = Vector((0.0, 0.0, 0.0)),
    sharp_profile_indices: set = None,
) -> list:
    """Revolve a 2D (radius, x_coord) closed loop around X (exact +Z/-Z verts when n_seg%4==0)."""
    if sharp_profile_indices is None:
        sharp_profile_indices = set()

    rings = []
    for r, x in profile_rx:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            y = r * math.cos(ang)
            z = r * math.sin(ang)
            ring.append(bm.verts.new(Vector((x, y, z)) + center_offset))
        rings.append(ring)

    new_faces = []
    n_rings = len(rings)
    seg_count = n_rings if closed_profile else n_rings - 1
    for ri in range(seg_count):
        r0 = rings[ri]
        r1 = rings[(ri + 1) % n_rings]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = mat_idx
            f.smooth = True
            new_faces.append(f)

    bm.edges.ensure_lookup_table()
    for ri in sharp_profile_indices:
        if 0 <= ri < n_rings:
            ring = rings[ri]
            for i in range(n_seg):
                e = bm.edges.get((ring[i], ring[(i + 1) % n_seg]))
                if e is not None:
                    e.smooth = False

    _ensure_island_outward(bm, new_faces)
    return new_faces


def add_revolved_axis(
    bm: bmesh.types.BMesh,
    profile_ra: list,
    n_seg: int,
    mat_idx: int,
    origin: Vector,
    axis: Vector,
    cap_start_offset: float = None,
    cap_end_offset: float = None,
    flat_caps: bool = False,
    mat_cap_start: int = None,
    mat_cap_end: int = None,
) -> list:
    """Revolve a (radius, axial_pos) profile around any 3D axis (watertight, 0 N-gons)."""
    ax = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(ax.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = ax.cross(ref).normalized()
    v_dir = ax.cross(u).normalized()

    rings = []
    for r, a in profile_ra:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            pt = origin + ax * a + (u * math.cos(ang) + v_dir * math.sin(ang)) * r
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    new_faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = mat_idx
            f.smooth = True
            new_faces.append(f)

    m0 = mat_cap_start if mat_cap_start is not None else mat_idx
    m1 = mat_cap_end if mat_cap_end is not None else mat_idx

    if flat_caps:
        new_faces.extend(_cap_ring_triangles(bm, rings[0], m0, reverse=True))
        new_faces.extend(_cap_ring_triangles(bm, rings[-1], m1, reverse=False))
    else:
        if cap_start_offset is not None:
            c0 = bm.verts.new(origin + ax * cap_start_offset)
            r0 = rings[0]
            for i in range(n_seg):
                ni = (i + 1) % n_seg
                f = bm.faces.new((c0, r0[ni], r0[i]))
                f.material_index = m0
                f.smooth = True
                new_faces.append(f)
        if cap_end_offset is not None:
            c1 = bm.verts.new(origin + ax * cap_end_offset)
            r_last = rings[-1]
            for i in range(n_seg):
                ni = (i + 1) % n_seg
                f = bm.faces.new((c1, r_last[i], r_last[ni]))
                f.material_index = m1
                f.smooth = True
                new_faces.append(f)

    _ensure_island_outward(bm, new_faces)
    return new_faces


def add_chamfered_beam_sweep(bm: bmesh.types.BMesh, sections: list, mat_idx: int) -> list:
    """Sweep a closed chamfered cross-section along stations with clean triangulated ends."""
    n_pts = len(sections[0])
    rings = [[bm.verts.new(p) for p in sec] for sec in sections]

    new_faces = []
    for si in range(len(rings) - 1):
        r0, r1 = rings[si], rings[si + 1]
        for i in range(n_pts):
            ni = (i + 1) % n_pts
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = mat_idx
            f.smooth = True
            new_faces.append(f)

    new_faces.extend(_cap_ring_triangles(bm, rings[0], mat_idx, reverse=True))
    new_faces.extend(_cap_ring_triangles(bm, rings[-1], mat_idx, reverse=False))

    _ensure_island_outward(bm, new_faces)
    return new_faces


def chamfer6_flat_xz(cx: float, cy: float, cz: float, hw: float, hh: float, ch: float) -> list:
    """6-point flat-sided structural profile in XZ with beveled lower corners & flat top."""
    c = min(ch, hw * 0.42, hh * 0.42)
    return [
        Vector((cx - hw + c, cy, cz - hh)),
        Vector((cx + hw - c, cy, cz - hh)),
        Vector((cx + hw, cy, cz - hh + c)),
        Vector((cx + hw, cy, cz + hh)),
        Vector((cx - hw, cy, cz + hh)),
        Vector((cx - hw, cy, cz - hh + c)),
    ]


def add_beveled_prism_y(
    bm: bmesh.types.BMesh,
    center: Vector,
    size: Vector,
    chamfer: float,
    mat_idx: int,
) -> list:
    """Watertight 6-pt flat-sided chamfered solid extruded along Y (20 tris)."""
    hx, hy, hz = size.x * 0.5, size.y * 0.5, size.z * 0.5
    cx, cy, cz = center.x, center.y, center.z
    s0 = chamfer6_flat_xz(cx, cy - hy, cz, hx, hz, chamfer)
    s1 = chamfer6_flat_xz(cx, cy + hy, cz, hx, hz, chamfer)
    return add_chamfered_beam_sweep(bm, [s0, s1], mat_idx)


def add_beveled_prism_x(
    bm: bmesh.types.BMesh,
    center: Vector,
    size: Vector,
    chamfer: float,
    mat_idx: int,
) -> list:
    """Watertight 6-pt flat-sided chamfered solid extruded along X (20 tris)."""
    hx, hy, hz = size.x * 0.5, size.y * 0.5, size.z * 0.5
    cx, cy, cz = center.x, center.y, center.z
    c = min(chamfer, hy * 0.42, hz * 0.42)

    def sec_yz(x):
        return [
            Vector((x, cy - hy + c, cz - hz)),
            Vector((x, cy + hy - c, cz - hz)),
            Vector((x, cy + hy, cz - hz + c)),
            Vector((x, cy + hy, cz + hz)),
            Vector((x, cy - hy, cz + hz)),
            Vector((x, cy - hy, cz - hz + c)),
        ]

    return add_chamfered_beam_sweep(bm, [sec_yz(cx - hx), sec_yz(cx + hx)], mat_idx)


# ---------------------------------------------------------------------------
# Module 1 Part A: Commercial 295/80R22.5 Wheels & 10-Hole Alcoa Alloy Rims
# ---------------------------------------------------------------------------
def _add_tire(
    bm: bmesh.types.BMesh,
    side_sign: float,
    center_d: float,
    width: float,
    n_seg: int,
    is_outer_hero: bool,
) -> None:
    """Commercial 295/80R22.5 tire revolved around local X (Z_min == 0.0000m exact).

    Outer hero tires use 32 radial segments (divisible by 4 -> exact Z_min=0.0000m)
    with smooth organic pneumatic sidewalls & softly rounded shoulders.
    """
    hw = width * 0.5
    R = bp.TIRE_RADIUS  # 0.5100m exact

    if is_outer_hero:
        # 8-point closed smooth watertight radial profile (512 tris at 32 segs)
        profile_rd = [
            (0.283, center_d + hw * 0.74),     # 0: outer rim bead seat
            (0.312, center_d + hw * 0.91),     # 1: rim protector bead lip
            (0.398, center_d + hw * 1.000),    # 2: max outer sidewall bulge
            (0.484, center_d + hw * 0.855),    # 3: plump rounded outer shoulder
            (R,     center_d + hw * 0.430),    # 4: outer tread contact crown (R=0.5100m)
            (R,     center_d - hw * 0.430),    # 5: inner tread contact crown (R=0.5100m)
            (0.448, center_d - hw * 0.945),    # 6: inner rounded shoulder/sidewall
            (0.283, center_d - hw * 0.74),     # 7: inner rim bead seat
        ]
        sharp_idx = {0, 7}
    else:
        # 6-point closed watertight radial profile (288 tris at 24 segs)
        profile_rd = [
            (0.283, center_d + hw * 0.74),     # 0: outer bead
            (0.415, center_d + hw * 1.000),    # 1: outer sidewall bulge
            (R,     center_d + hw * 0.440),    # 2: outer tread crown (R=0.5100m)
            (R,     center_d - hw * 0.440),    # 3: inner tread crown (R=0.5100m)
            (0.415, center_d - hw * 1.000),    # 4: inner sidewall bulge
            (0.283, center_d - hw * 0.74),     # 5: inner bead
        ]
        sharp_idx = {0, 5}

    profile_rx = [(r, side_sign * d) for (r, d) in profile_rd]
    add_revolved_x(
        bm,
        profile_rx=profile_rx,
        n_seg=n_seg,
        mat_idx=MAT_TIRE,
        closed_profile=True,
        sharp_profile_indices=sharp_idx,
    )


def _add_hex_chamfered_lug_nut(
    bm: bmesh.types.BMesh,
    side_sign: float,
    base_d: float,
    height: float,
    r_bolt: float,
    angle: float,
    nut_radius: float = 0.0175,
) -> None:
    """Watertight 3D hexagonal chamfered commercial wheel lug nut (22 tris, 0 N-gons)."""
    cy = r_bolt * math.cos(angle)
    cz = r_bolt * math.sin(angle)
    d_base = base_d - 0.004
    d_shoulder = base_d + height * 0.75
    d_tip = base_d + height

    base_ring = []
    top_ring = []
    for k in range(6):
        a = angle + k * (math.pi / 3.0)
        dy = nut_radius * math.cos(a)
        dz = nut_radius * math.sin(a)
        base_ring.append(bm.verts.new(Vector((side_sign * d_base, cy + dy, cz + dz))))
        top_ring.append(
            bm.verts.new(Vector((side_sign * d_shoulder, cy + dy * 0.88, cz + dz * 0.88)))
        )

    c_tip = bm.verts.new(Vector((side_sign * d_tip, cy, cz)))

    faces = []
    for k in range(6):
        nk = (k + 1) % 6
        f_side = bm.faces.new((base_ring[k], base_ring[nk], top_ring[nk], top_ring[k]))
        f_side.material_index = MAT_CHROME
        f_side.smooth = True
        faces.append(f_side)

        f_top = bm.faces.new((top_ring[k], top_ring[nk], c_tip))
        f_top.material_index = MAT_CHROME
        f_top.smooth = True
        faces.append(f_top)

    faces.extend(_cap_ring_triangles(bm, base_ring, MAT_CHROME, reverse=True))
    _ensure_island_outward(bm, faces)


def _add_alcoa_10hole_rim(
    bm: bmesh.types.BMesh,
    side_sign: float,
    is_rear_deep_dish: bool,
) -> None:
    """Build a watertight 30-segment forged Alcoa 22.5-inch 10-hole alloy rim.

    Upgraded realistic vent hole radii (front 0.0265m, rear 0.0240m), crisp front
    hubcap rim chamfer ring, flush zero-starburst spider face, and 10 hex lug nuts.
    """
    n_seg = 30  # Exact multiple of 10 AND >= 24 segments

    if not is_rear_deep_dish:
        # Front Steer Wheel (pivot |X|=1.060m, outer tire |X|=1.210m -> hub <= 1.212m)
        lip_profile = [
            (0.284, 0.112),   # 0: outer bead seat
            (0.296, 0.126),   # 1: rolled alloy outer flange lip
            (0.262, 0.112),   # 2: outer edge of 10-hole convex spider
        ]
        r_spider_out, d_spider_out = 0.262, 0.112
        r_spider_in, d_spider_in = 0.094, 0.128   # gentle convex outward dish
        r_hole_c = 0.214
        hole_r = 0.0265                           # enlarged realistic Alcoa vent holes!
        hole_depth = 0.036
        # Machined chamfer ring on front center hubcap edge (world |X| <= 1.212m)
        hub_rings_spec = [
            (0.076, 0.145),   # hub outer cylindrical shoulder
            (0.068, 0.151),   # chamfered outer lip of front hubcap (world |X|=1.211m)
        ]
        r_bolt = 0.134
        nut_base_d = 0.124
        nut_height = 0.024
        r_back_drum = 0.236
        d_back_drum = -0.114
    else:
        # Rear Deep-Dish Dual Wheel (pivot |X|=1.000m, outer tire |X|=1.215m)
        lip_profile = [
            (0.284, 0.178),   # 0: outer bead seat
            (0.296, 0.194),   # 1: rolled alloy outer flange lip
            (0.246, 0.042),   # 2: 15cm deep-dish tapered funnel -> 10-hole spider
        ]
        r_spider_out, d_spider_out = 0.246, 0.042
        r_spider_in, d_spider_in = 0.096, 0.036
        r_hole_c = 0.203
        hole_r = 0.0240                           # enlarged realistic rear vent holes!
        hole_depth = 0.034
        hub_rings_spec = [
            (0.076, 0.148),   # bold protruding rear drive axle hub boss
        ]
        r_bolt = 0.132
        nut_base_d = 0.037
        nut_height = 0.036
        r_back_drum = 0.276
        d_back_drum = -0.356

    def make_ring(r: float, d: float) -> list:
        return [
            bm.verts.new(
                Vector((
                    side_sign * d,
                    r * math.cos(2.0 * math.pi * i / n_seg),
                    r * math.sin(2.0 * math.pi * i / n_seg),
                ))
            )
            for i in range(n_seg)
        ]

    all_rim_faces = []
    sharp_edge_pairs = []

    # 1. Outer rolled lip (and deep-dish funnel on rear)
    lip_rings = [make_ring(r, d) for (r, d) in lip_profile]
    for ri in range(len(lip_rings) - 1):
        r0, r1 = lip_rings[ri], lip_rings[ri + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = MAT_RIM
            f.smooth = True
            all_rim_faces.append(f)

    outer_spider_ring = lip_rings[-1]
    inner_spider_ring = make_ring(r_spider_in, d_spider_in)

    # 2. Glass-Smooth 10-Hole Alcoa Spider (flush quads + sharp-edged recessed cavities)
    hole_local_angles = [
        math.radians(157.5),
        math.radians(112.5),
        math.radians(67.5),
        math.radians(22.5),
        math.radians(-22.5),
        math.radians(-67.5),
        math.radians(-112.5),
        math.radians(-157.5),
    ]

    for sec in range(10):
        i0 = (sec * 3) % n_seg
        i1 = (sec * 3 + 1) % n_seg
        i2 = (sec * 3 + 2) % n_seg
        i3 = (sec * 3 + 3) % n_seg

        perim = [
            outer_spider_ring[i0],
            outer_spider_ring[i1],
            outer_spider_ring[i2],
            outer_spider_ring[i3],
            inner_spider_ring[i3],
            inner_spider_ring[i2],
            inner_spider_ring[i1],
            inner_spider_ring[i0],
        ]

        ang_c = 2.0 * math.pi * (sec + 0.5) / 10.0
        rad_dir = Vector((0.0, math.cos(ang_c), math.sin(ang_c)))
        tan_dir = Vector((0.0, -math.sin(ang_c), math.cos(ang_c)))
        center_yz = rad_dir * r_hole_c

        t_center = (r_hole_c - r_spider_in) / (r_spider_out - r_spider_in)
        d_hole_surf = d_spider_in + t_center * (d_spider_out - d_spider_in)

        hole_ring = []
        for ha in hole_local_angles:
            pt_yz = center_yz + (tan_dir * math.cos(ha) + rad_dir * math.sin(ha)) * hole_r
            r_pt = pt_yz.length
            t_rad = max(0.0, min(1.0, (r_pt - r_spider_in) / (r_spider_out - r_spider_in)))
            d_pt = d_spider_in + t_rad * (d_spider_out - d_spider_in)
            hole_ring.append(bm.verts.new(Vector((side_sign * d_pt, pt_yz.y, pt_yz.z))))

        dark_apex = bm.verts.new(
            Vector((side_sign * (d_hole_surf - hole_depth), center_yz.y, center_yz.z))
        )

        for j in range(8):
            nj = (j + 1) % 8
            f_face = bm.faces.new((perim[j], perim[nj], hole_ring[nj], hole_ring[j]))
            f_face.material_index = MAT_RIM
            f_face.smooth = True
            all_rim_faces.append(f_face)

            f_hole = bm.faces.new((hole_ring[j], hole_ring[nj], dark_apex))
            f_hole.material_index = MAT_WELL
            f_hole.smooth = True
            all_rim_faces.append(f_hole)

            sharp_edge_pairs.append((hole_ring[j], hole_ring[nj]))

    # 3. Dark Satin Metallic Center Hubcap (with chamfered edge on front) / Rear Drive Hub
    prev_ring = inner_spider_ring
    for i in range(n_seg):
        sharp_edge_pairs.append((inner_spider_ring[i], inner_spider_ring[(i + 1) % n_seg]))

    for (r_h, d_h) in hub_rings_spec:
        cur_ring = make_ring(r_h, d_h)
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f_wall = bm.faces.new((prev_ring[i], prev_ring[ni], cur_ring[ni], cur_ring[i]))
            f_wall.material_index = MAT_STEEL
            f_wall.smooth = True
            all_rim_faces.append(f_wall)
        prev_ring = cur_ring

    all_rim_faces.extend(_cap_ring_triangles(bm, prev_ring, MAT_STEEL, reverse=False))

    # 4. Watertight Back Barrel & Inner Dark Brake Drum Closure
    back_ring = make_ring(r_back_drum, d_back_drum)
    bead_ring = lip_rings[0]
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        f_bar = bm.faces.new((back_ring[i], back_ring[ni], bead_ring[ni], bead_ring[i]))
        f_bar.material_index = MAT_WELL
        f_bar.smooth = True
        all_rim_faces.append(f_bar)

    all_rim_faces.extend(_cap_ring_triangles(bm, back_ring, MAT_WELL, reverse=True))
    _ensure_island_outward(bm, all_rim_faces)

    bm.edges.ensure_lookup_table()
    for va, vb in sharp_edge_pairs:
        e = bm.edges.get((va, vb))
        if e is not None:
            e.smooth = False

    # 5. 10 Hexagonal Chamfered Chrome Lug Nuts (evenly spaced every 36 deg)
    for k in range(10):
        _add_hex_chamfered_lug_nut(
            bm,
            side_sign=side_sign,
            base_d=nut_base_d,
            height=nut_height,
            r_bolt=r_bolt,
            angle=2.0 * math.pi * k / 10.0,
            nut_radius=0.0175,
        )


def finalize_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    location: Vector,
    materials: list,
    collection,
    sharp_angle_deg: float = bp.M01_SHARP_ANGLE_DEG,
):
    """Finalize BMesh -> Object with smooth shading, sharp edges (>40 deg on technical parts,
    organic smooth on tire rubber), Weighted Normal, Scale (1,1,1), exact pivot, and materials."""
    bm.normal_update()

    sharp_rad = math.radians(sharp_angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            f0, f1 = e.link_faces[0], e.link_faces[1]
            if f0.material_index == MAT_TIRE and f1.material_index == MAT_TIRE:
                continue
            if e.calc_face_angle(0.0) > sharp_rad:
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
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    collection.objects.link(obj)

    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.weight = 50
    wn.keep_sharp = True

    return obj


def build_wheel_object(name: str, pivot: tuple, is_rear: bool, materials: list, collection):
    """Build one complete wheel assembly with exact blueprint pivot at origin."""
    side_sign = -1.0 if pivot[0] < 0.0 else 1.0
    bm = bmesh.new()

    if not is_rear:
        # Front single steer tire: 32 segs (divisible by 4 -> exact Z_min=0.0000m)
        _add_tire(bm, side_sign, 0.0, bp.FRONT_TIRE_WIDTH, n_seg=32, is_outer_hero=True)
        _add_alcoa_10hole_rim(bm, side_sign, is_rear_deep_dish=False)
    else:
        # Rear outer tire: 32 segs; Rear inner tire: 24 segs (both divisible by 4)
        _add_tire(
            bm, side_sign, bp.REAR_DUAL_OUTER_OFFSET_X, bp.REAR_TIRE_WIDTH,
            n_seg=32, is_outer_hero=True,
        )
        _add_tire(
            bm, side_sign, -bp.REAR_DUAL_INNER_OFFSET_X, bp.REAR_TIRE_WIDTH,
            n_seg=24, is_outer_hero=False,
        )
        _add_alcoa_10hole_rim(bm, side_sign, is_rear_deep_dish=True)

    return finalize_mesh_object(name, bm, Vector(pivot), materials, collection)


# ---------------------------------------------------------------------------
# Module 1 Part B: Drop-Frame Chassis, Axles, Air Suspension, 24-Seg Wheel Wells,
#                  Mudflaps, Relocated Fuel/Air Tanks & High Muffler + Chrome Tip
# ---------------------------------------------------------------------------
def _add_wheel_well_liner(
    bm: bmesh.types.BMesh,
    side_sign: float,
    axle_y: float,
    arch_radius: float,
    inner_x_abs: float,
    outer_x_abs: float,
    n_arc: int = 24,
) -> None:
    """Build 1 ultra-smooth 24-segment watertight curved wheel-well liner with welded bulkhead.

    Inner curve strictly matches arch_radius (0.585m) centered at (axle_y, Z=0.51).
    Outer X strictly capped at outer_x_abs (1.220m <= 1.22m).
    24 arc segments over 222 deg = 9.25 deg/seg -> silky circular arch in close-ups!
    """
    z_c = bp.TIRE_RADIUS
    t = bp.WHEEL_WELL_THICKNESS
    r_in = arch_radius
    r_out = arch_radius + t

    sin_a0 = (bp.SKIRT_BOTTOM_Z - z_c) / r_in
    a_start = math.asin(max(-0.95, min(0.95, sin_a0)))
    a_end = math.pi - a_start

    x_out = side_sign * outer_x_abs
    x_in = side_sign * inner_x_abs
    x_in_back = side_sign * (inner_x_abs - t)

    in_outer = []
    out_outer = []
    in_inner = []
    out_inner = []

    for i in range(n_arc + 1):
        ang = a_start + (a_end - a_start) * (i / n_arc)
        ca, sa = math.cos(ang), math.sin(ang)
        y_in = axle_y + r_in * ca
        z_in = z_c + r_in * sa
        y_out = axle_y + r_out * ca
        z_out = max(bp.SKIRT_BOTTOM_Z, z_c + r_out * sa)

        in_outer.append(bm.verts.new(Vector((x_out, y_in, z_in))))
        out_outer.append(bm.verts.new(Vector((x_out, y_out, z_out))))
        in_inner.append(bm.verts.new(Vector((x_in, y_in, z_in))))
        out_inner.append(bm.verts.new(Vector((x_in_back, y_out, z_out))))

    faces = []
    for i in range(n_arc):
        f_ceil = bm.faces.new((in_outer[i], in_outer[i + 1], in_inner[i + 1], in_inner[i]))
        f_top = bm.faces.new((out_inner[i], out_inner[i + 1], out_outer[i + 1], out_outer[i]))
        f_lip = bm.faces.new((out_outer[i], out_outer[i + 1], in_outer[i + 1], in_outer[i]))
        for f in (f_ceil, f_top, f_lip):
            f.material_index = MAT_WELL
            f.smooth = True
            faces.append(f)

    faces.extend(_cap_ring_triangles(bm, in_inner, MAT_WELL, reverse=False))
    faces.extend(_cap_ring_triangles(bm, out_inner, MAT_WELL, reverse=True))

    for verts in (
        (in_outer[0], out_outer[0], out_inner[0], in_inner[0]),
        (in_inner[-1], out_inner[-1], out_outer[-1], in_outer[-1]),
        (in_inner[0], out_inner[0], out_inner[-1], in_inner[-1]),
    ):
        f = bm.faces.new(verts)
        f.material_index = MAT_WELL
        f.smooth = True
        faces.append(f)

    _ensure_island_outward(bm, faces)


def _add_air_bellow(bm: bmesh.types.BMesh, center_xy: tuple, z_bot: float, z_top: float, radius: float) -> None:
    """Watertight 16-segment rolling-lobe pneumatic air-suspension bellow (tucked under chassis)."""
    h = z_top - z_bot
    add_revolved_axis(
        bm,
        profile_ra=[
            (radius * 0.88, z_bot + h * 0.06),
            (radius * 1.00, z_bot + h * 0.94),
        ],
        n_seg=16,
        mat_idx=MAT_TIRE,
        origin=Vector((center_xy[0], center_xy[1], 0.0)),
        axis=Vector((0.0, 0.0, 1.0)),
        flat_caps=True,
        mat_cap_start=MAT_STEEL,
        mat_cap_end=MAT_STEEL,
    )


def _add_left_exhaust_system(bm: bmesh.types.BMesh) -> None:
    """Build high-mounted MAT_STEEL muffler tucked under rear engine bay + gleaming
    24-seg curved MAT_CHROME slash-cut tailpipe with deep matte dark MAT_WELL bore.

    - Muffler (16-seg, MAT_STEEL): tucked high at Z=0.475m, Y in [-4.45..-5.35],
      inlet seamlessly anchored into rear engine tray (zero floating gap, high clearance).
    - Tailpipe (24-seg, MAT_CHROME): curves cleanly down from muffler exit (-5.35, Z=0.46)
      to slash-cut exit at EXHAUST_TIP_POS = (-0.82, -6.00, 0.29).
    """
    ex_x, ex_y, ex_z = bp.EXHAUST_TIP_POS  # (-0.82, -6.00, 0.29)
    r_pipe = bp.EXHAUST_PIPE_RADIUS        # 0.054m
    r_muf = 0.098

    # 1. High-mounted heat-resistant dark steel muffler (16-seg, tucked at Z=0.475m)
    n_muf = 16
    muf_stations = [
        (Vector((ex_x + 0.05, -4.26, 0.600)), r_pipe * 0.92, -32.0),  # 0: inlet tucked in engine tray
        (Vector((ex_x + 0.02, -4.45, 0.475)), r_muf,           0.0),  # 1: muffler front
        (Vector((ex_x + 0.02, -5.35, 0.470)), r_muf,           0.0),  # 2: muffler rear
    ]
    muf_rings = []
    for pos, rad, tilt_deg in muf_stations:
        tr = math.radians(tilt_deg)
        ct, st = math.cos(tr), math.sin(tr)
        ring = []
        for i in range(n_muf):
            ang = 2.0 * math.pi * i / n_muf
            dx = rad * math.cos(ang)
            dz0 = rad * math.sin(ang)
            ring.append(bm.verts.new(Vector((pos.x + dx, pos.y - dz0 * st, pos.z + dz0 * ct))))
        muf_rings.append(ring)

    muf_faces = []
    for si in range(len(muf_rings) - 1):
        r0, r1 = muf_rings[si], muf_rings[si + 1]
        for i in range(n_muf):
            ni = (i + 1) % n_muf
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = MAT_STEEL
            f.smooth = True
            muf_faces.append(f)
    muf_faces.extend(_cap_ring_triangles(bm, muf_rings[0], MAT_STEEL, reverse=True))
    muf_faces.extend(_cap_ring_triangles(bm, muf_rings[-1], MAT_STEEL, reverse=False))
    _ensure_island_outward(bm, muf_faces)

    # 2. Gleaming 24-seg curved chrome tailpipe + angled slash-cut mouth + dark inner bore
    n_tip = 24
    tip_stations = [
        (Vector((ex_x + 0.02, -5.30, 0.455)), r_pipe * 0.96, -24.0, 0.00),  # 0: rooted inside steel muffler
        (Vector((ex_x,        -5.58, 0.335)), r_pipe,        -16.0, 0.00),  # 1: smooth downward bend
        (Vector((ex_x,        ex_y,  ex_z)),  r_pipe,          0.0, 0.42),  # 2: slash-cut chrome mouth
    ]
    tip_rings = []
    for pos, rad, tilt_deg, slash_k in tip_stations:
        tr = math.radians(tilt_deg)
        ct, st = math.cos(tr), math.sin(tr)
        ring = []
        for i in range(n_tip):
            ang = 2.0 * math.pi * i / n_tip
            dx = rad * math.cos(ang)
            dz0 = rad * math.sin(ang)
            dy = -dz0 * st - slash_k * dz0
            dz = dz0 * ct
            ring.append(bm.verts.new(Vector((pos.x + dx, pos.y + dy, pos.z + dz))))
        tip_rings.append(ring)

    tip_faces = []
    for si in range(len(tip_rings) - 1):
        r0, r1 = tip_rings[si], tip_rings[si + 1]
        for i in range(n_tip):
            ni = (i + 1) % n_tip
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = MAT_CHROME
            f.smooth = True
            tip_faces.append(f)

    # Cap hidden inner root inside muffler
    tip_faces.extend(_cap_ring_triangles(bm, tip_rings[0], MAT_CHROME, reverse=True))

    # Deep matte dark hollow exhaust bore receding 22cm inside chrome tailpipe
    c_bore = bm.verts.new(Vector((ex_x, ex_y + 0.22, ex_z + 0.02)))
    r_mouth = tip_rings[-1]
    for i in range(n_tip):
        ni = (i + 1) % n_tip
        f = bm.faces.new((c_bore, r_mouth[i], r_mouth[ni]))
        f.material_index = MAT_WELL
        f.smooth = True
        tip_faces.append(f)

    _ensure_island_outward(bm, tip_faces)


def build_chassis_underbody(materials: list, collection):
    """Build complete Drop-Frame Chassis_Underbody mesh at world origin (0, 0, 0)."""
    bm = bmesh.new()

    # ------------------------------------------------------------------
    # 1. Twin Drop-Frame Longitudinal Rails (Y=+5.60..-5.80)
    #    - Mid luggage section Y in [-2.04..+2.52]: Z_center=0.335, H=0.080
    #      -> Z in [0.295..0.375m] (100% open pass-through luggage bay!)
    #    - Smoothly arches up to Z_center=0.78m over front (+3.35) & rear (-2.85) axles
    # ------------------------------------------------------------------
    rail_hw = bp.CHASSIS_RAIL_WIDTH * 0.5          # 0.0475m
    hh_axle = bp.CHASSIS_RAIL_HEIGHT_AXLE * 0.5    # 0.095m
    hh_drop = bp.CHASSIS_RAIL_HEIGHT_DROP * 0.5    # 0.040m
    rail_ch = 0.014

    rail_stations = [
        # (Y, Z_center, half_height)
        (bp.CHASSIS_Y_FRONT, 0.745, hh_axle),             # +5.60 -> Z [0.650..0.840]
        (bp.FRONT_AXLE_Y,    0.780, hh_axle),             # +3.35 -> Z [0.685..0.875]
        (2.52,               bp.CHASSIS_RAIL_DROP_Z, hh_drop),  # +2.52 -> Z [0.295..0.375]
        (-2.04,              bp.CHASSIS_RAIL_DROP_Z, hh_drop),  # -2.04 -> Z [0.295..0.375]
        (bp.REAR_AXLE_Y,     0.780, hh_axle),             # -2.85 -> Z [0.685..0.875]
        (bp.CHASSIS_Y_REAR,  0.725, hh_axle),             # -5.80 -> Z [0.630..0.820]
    ]
    for side in (-1.0, 1.0):
        cx = side * bp.CHASSIS_RAIL_X
        secs = [
            chamfer6_flat_xz(cx, y, cz, rail_hw, hh, rail_ch)
            for (y, cz, hh) in rail_stations
        ]
        add_chamfered_beam_sweep(bm, secs, MAT_STEEL)

    # ------------------------------------------------------------------
    # 2. Four Beveled Crossmembers (2 high overhang + 2 low drop-frame at Z=0.335m)
    # ------------------------------------------------------------------
    cross_span = (bp.CHASSIS_RAIL_X - rail_hw) * 2.0 + 0.02
    for (cy, cz, ch_h) in (
        (5.48,  0.745, 0.145),
        (2.50,  bp.CHASSIS_RAIL_DROP_Z, 0.076),  # Z in [0.297..0.373m] <= 0.375m
        (-2.02, bp.CHASSIS_RAIL_DROP_Z, 0.076),  # Z in [0.297..0.373m] <= 0.375m
        (-5.68, 0.725, 0.145),
    ):
        add_beveled_prism_x(
            bm,
            center=Vector((0.0, cy, cz)),
            size=Vector((cross_span, 0.082, ch_h)),
            chamfer=0.012,
            mat_idx=MAT_STEEL,
        )

    # ------------------------------------------------------------------
    # 3. Front Drop-Center Axle Beam + Forged Tie-Bar + 2 Front Air Bellows (16-seg)
    # ------------------------------------------------------------------
    fy = bp.FRONT_AXLE_Y
    front_axle_pts = [
        (-0.84, 0.51, 0.044, 0.052),
        (-0.38, 0.39, 0.040, 0.048),
        (0.38,  0.39, 0.040, 0.048),
        (0.84,  0.51, 0.044, 0.052),
    ]
    fa_secs = []
    for (x, cz, hy_a, hz_a) in front_axle_pts:
        c = 0.012
        fa_secs.append([
            Vector((x, fy - hy_a + c, cz - hz_a)),
            Vector((x, fy + hy_a - c, cz - hz_a)),
            Vector((x, fy + hy_a, cz - hz_a + c)),
            Vector((x, fy + hy_a, cz + hz_a)),
            Vector((x, fy - hy_a, cz + hz_a)),
            Vector((x, fy - hy_a, cz - hz_a + c)),
        ])
    add_chamfered_beam_sweep(bm, fa_secs, MAT_STEEL)

    add_beveled_prism_x(
        bm,
        center=Vector((0.0, fy - 0.19, 0.42)),
        size=Vector((1.58, 0.038, 0.036)),
        chamfer=0.009,
        mat_idx=MAT_STEEL,
    )

    for side in (-1.0, 1.0):
        _add_air_bellow(bm, (side * bp.CHASSIS_RAIL_X, fy), 0.45, 0.695, 0.118)

    # ------------------------------------------------------------------
    # 4. Rear Drive Axle (16-seg) + Diff Pumpkin (16-seg) + Trailing Arms + 4 Bellows
    # ------------------------------------------------------------------
    ry = bp.REAR_AXLE_Y
    add_revolved_axis(
        bm,
        profile_ra=[(0.068, -0.62), (0.068, 0.62)],
        n_seg=16,
        mat_idx=MAT_STEEL,
        origin=Vector((0.0, ry, 0.51)),
        axis=Vector((1.0, 0.0, 0.0)),
        flat_caps=True,
    )
    add_revolved_axis(
        bm,
        profile_ra=[(0.178, -0.105), (0.178, 0.105)],
        n_seg=16,
        mat_idx=MAT_STEEL,
        origin=Vector((0.0, ry, 0.51)),
        axis=Vector((0.0, 1.0, 0.0)),
        cap_start_offset=-0.22,
        cap_end_offset=0.22,
    )

    for side in (-1.0, 1.0):
        rx = side * bp.CHASSIS_RAIL_X
        add_beveled_prism_y(
            bm,
            center=Vector((rx, ry, 0.45)),
            size=Vector((0.125, 1.06, 0.085)),
            chamfer=0.015,
            mat_idx=MAT_STEEL,
        )
        _add_air_bellow(bm, (rx, ry + 0.43), 0.48, 0.70, 0.116)
        _add_air_bellow(bm, (rx, ry - 0.43), 0.48, 0.70, 0.116)

    # ------------------------------------------------------------------
    # 5. Sealed Underbody Floor Pans
    #    - Mid luggage floor lowered to center Z=0.348, thick 0.056 -> Z_top=0.376m,
    #      width 2.36m (|X|<=1.18m), Y in [-2.02..+2.50] for 6 opening luggage doors!
    # ------------------------------------------------------------------
    add_beveled_prism_y(
        bm,
        center=Vector((0.0, 4.84, 0.615)),
        size=Vector((1.56, 1.44, 0.055)),   # Z_bottom=0.5875m sits flush on front air tanks (Z_top=0.592m)
        chamfer=0.016,
        mat_idx=MAT_WELL,
    )
    add_beveled_prism_y(
        bm,
        center=Vector((0.0, 0.24, 0.348)),
        size=Vector((2.36, 4.52, 0.056)),   # Y in [-2.02..+2.50], Z in [0.320..0.376m]
        chamfer=0.018,
        mat_idx=MAT_WELL,
    )
    add_beveled_prism_y(
        bm,
        center=Vector((0.0, -4.74, 0.615)),
        size=Vector((1.72, 2.02, 0.055)),   # Rear engine bay undertray above fuel tank & muffler
        chamfer=0.016,
        mat_idx=MAT_WELL,
    )

    # ------------------------------------------------------------------
    # 6. Four Ultra-Smooth 24-Seg Curved Wheel Well Liners (R=0.585m, |X| <= 1.220m)
    # ------------------------------------------------------------------
    for side in (-1.0, 1.0):
        _add_wheel_well_liner(
            bm, side, bp.FRONT_AXLE_Y, bp.WHEEL_ARCH_RADIUS_F,
            bp.WHEEL_WELL_INNER_X_F, bp.WHEEL_WELL_OUTER_X, n_arc=24,
        )
        _add_wheel_well_liner(
            bm, side, bp.REAR_AXLE_Y, bp.WHEEL_ARCH_RADIUS_R,
            bp.WHEEL_WELL_INNER_X_R, bp.WHEEL_WELL_OUTER_X, n_arc=24,
        )

    # ------------------------------------------------------------------
    # 7. Four Beveled Rubber Mudflaps (Z_bottom = 0.160m exact behind each wheel)
    # ------------------------------------------------------------------
    flap_h = 0.340
    flap_cz = bp.MUDFLAP_BOTTOM_Z + flap_h * 0.5  # 0.330m -> Z_bottom = 0.160m
    for side in (-1.0, 1.0):
        add_beveled_prism_x(
            bm,
            center=Vector((side * 1.045, 2.735, flap_cz)),
            size=Vector((0.330, 0.022, flap_h)),
            chamfer=0.007,
            mat_idx=MAT_WELL,
        )
        add_beveled_prism_x(
            bm,
            center=Vector((side * 0.910, -3.465, flap_cz)),
            size=Vector((0.600, 0.022, flap_h)),
            chamfer=0.007,
            mat_idx=MAT_WELL,
        )

    # ------------------------------------------------------------------
    # 8. Relocated Diesel Fuel Tank & 2 Air Brake Reservoir Tanks
    #    (100% OUTSIDE Luggage Bay Y in [-2.02..+2.50]!)
    # ------------------------------------------------------------------
    # Diesel fuel tank neatly tucked behind rear axle on right under engine bay
    add_beveled_prism_y(
        bm,
        center=Vector((0.25, -3.95, 0.56)),
        size=Vector((0.62, 0.90, 0.24)),    # Y in [-4.40..-3.50], Z in [0.44..0.68]
        chamfer=0.026,
        mat_idx=MAT_STEEL,
    )
    # 2 cylindrical air brake reservoirs (16-seg) tucked neatly under front cab floor (Z <= 0.60m)
    for tx in (-0.20, 0.20):
        add_revolved_axis(
            bm,
            profile_ra=[(0.092, -0.34), (0.092, 0.34)],
            n_seg=16,
            mat_idx=MAT_STEEL,
            origin=Vector((tx, 4.50, 0.50)),  # Z in [0.408..0.592m <= 0.60m], Y in [4.16..4.84]
            axis=Vector((0.0, 1.0, 0.0)),
            flat_caps=True,
        )

    # ------------------------------------------------------------------
    # 9. High-Mounted Steel Muffler + Curved 24-Seg Chrome Slash-Cut Tailpipe
    # ------------------------------------------------------------------
    _add_left_exhaust_system(bm)

    return finalize_mesh_object(
        "Chassis_Underbody",
        bm,
        Vector((0.0, 0.0, 0.0)),
        materials,
        collection,
    )


# ---------------------------------------------------------------------------
# Comprehensive Automated QA Audit (Tris, AABB, Materials, Normals, Scale,
# N-gons, AND Hard P0 Luggage Bay Clearance Z_max <= 0.385m Assertion)
# ---------------------------------------------------------------------------
def audit_module1(objects: list) -> dict:
    """Compute exact evaluated triangle counts, world AABB, normals, scale,
    material slots, and P0 Luggage Bay Clearance assertion."""
    depsgraph = bpy.context.evaluated_depsgraph_get()

    per_obj = {}
    total_tris = 0
    total_ngons = 0
    total_inverted_islands = 0
    total_non_manifold = 0
    unapplied_scale = []
    used_materials = set()

    bb_min = Vector((1e9, 1e9, 1e9))
    bb_max = Vector((-1e9, -1e9, -1e9))

    # P0 Luggage Bay Clearance metrics for Chassis_Underbody inside Y in [-1.98..+2.46]
    lug_y_min, lug_y_max = bp.LUGGAGE_CLEARANCE_CHECK_Y
    lug_z_limit = bp.LUGGAGE_CLEARANCE_MAX_Z
    lug_z_max = -1e9
    lug_vert_violations = 0
    lug_edge_violations = 0

    for obj in objects:
        if (obj.scale - Vector((1.0, 1.0, 1.0))).length > 1e-5:
            unapplied_scale.append((obj.name, tuple(obj.scale)))

        eval_obj = obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()
        eval_mesh.calc_loop_triangles()
        tri_count = len(eval_mesh.loop_triangles)
        ngons = sum(1 for p in eval_mesh.polygons if len(p.vertices) > 4)

        mat_w = obj.matrix_world
        world_verts = [mat_w @ v.co for v in eval_mesh.vertices]
        for wco in world_verts:
            bb_min.x = min(bb_min.x, wco.x)
            bb_min.y = min(bb_min.y, wco.y)
            bb_min.z = min(bb_min.z, wco.z)
            bb_max.x = max(bb_max.x, wco.x)
            bb_max.y = max(bb_max.y, wco.y)
            bb_max.z = max(bb_max.z, wco.z)

        if obj.name == "Chassis_Underbody":
            for wco in world_verts:
                if lug_y_min <= wco.y <= lug_y_max:
                    lug_z_max = max(lug_z_max, wco.z)
                    if wco.z > lug_z_limit:
                        lug_vert_violations += 1
            # Also verify no edge passes through Y in [-1.98..+2.46] above lug_z_limit
            for e in eval_mesh.edges:
                p0 = world_verts[e.vertices[0]]
                p1 = world_verts[e.vertices[1]]
                dy = p1.y - p0.y
                # Clip segment parameter t in [0, 1] to y in [lug_y_min, lug_y_max]
                if abs(dy) < 1e-9:
                    if lug_y_min <= p0.y <= lug_y_max:
                        z_hi = max(p0.z, p1.z)
                        lug_z_max = max(lug_z_max, z_hi)
                        if z_hi > lug_z_limit:
                            lug_edge_violations += 1
                else:
                    t0 = (lug_y_min - p0.y) / dy
                    t1 = (lug_y_max - p0.y) / dy
                    ta = max(0.0, min(t0, t1))
                    tb = min(1.0, max(t0, t1))
                    if ta <= tb:
                        za = p0.z + ta * (p1.z - p0.z)
                        zb = p0.z + tb * (p1.z - p0.z)
                        z_hi = max(za, zb)
                        lug_z_max = max(lug_z_max, z_hi)
                        if z_hi > lug_z_limit:
                            lug_edge_violations += 1

        obj_mats = set()
        for p in eval_mesh.polygons:
            if 0 <= p.material_index < len(eval_mesh.materials):
                m = eval_mesh.materials[p.material_index]
                if m is not None:
                    obj_mats.add(m.name)
                    used_materials.add(m.name)

        bm = bmesh.new()
        bm.from_mesh(eval_mesh)
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)

        visited = set()
        inv_islands = 0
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
                verts = cf.verts
                v0 = verts[0].co
                for idx in range(1, len(verts) - 1):
                    vol += v0.dot(verts[idx].co.cross(verts[idx + 1].co)) / 6.0
            if vol < -1e-7:
                inv_islands += 1
        bm.free()

        eval_obj.to_mesh_clear()

        per_obj[obj.name] = {
            "tris": tri_count,
            "ngons": ngons,
            "non_manifold_edges": non_manifold,
            "inverted_islands": inv_islands,
            "pivot": tuple(round(c, 4) for c in obj.location),
            "materials": sorted(obj_mats),
        }
        total_tris += tri_count
        total_ngons += ngons
        total_non_manifold += non_manifold
        total_inverted_islands += inv_islands

    report = {
        "per_object": per_obj,
        "total_tris": total_tris,
        "bbox_min": (round(bb_min.x, 4), round(bb_min.y, 4), round(bb_min.z, 4)),
        "bbox_max": (round(bb_max.x, 4), round(bb_max.y, 4), round(bb_max.z, 4)),
        "used_materials": sorted(used_materials),
        "total_ngons": total_ngons,
        "total_non_manifold": total_non_manifold,
        "total_inverted_islands": total_inverted_islands,
        "unapplied_scale": unapplied_scale,
        "luggage_bay_z_max": round(lug_z_max, 4),
        "luggage_bay_vert_violations": lug_vert_violations,
        "luggage_bay_edge_violations": lug_edge_violations,
    }

    # Hard P0 & QA assertions
    assert lug_vert_violations == 0 and lug_edge_violations == 0 and lug_z_max <= lug_z_limit, (
        f"P0 FAIL: Luggage Bay Clearance violated! Y in [{lug_y_min}, {lug_y_max}] "
        f"z_max={lug_z_max:.4f}m > {lug_z_limit}m "
        f"(vert_viol={lug_vert_violations}, edge_viol={lug_edge_violations})"
    )
    assert total_tris <= bp.M01_HARD_TRIS_CAP, f"FAIL: total_tris={total_tris} > {bp.M01_HARD_TRIS_CAP}"
    assert max(abs(bb_min.x), abs(bb_max.x)) <= bp.M01_MAX_ABS_X + 1e-4, "FAIL: |X_max| > 1.220m"
    assert abs(bb_min.z - bp.M01_REQUIRED_Z_MIN) < 1e-4, f"FAIL: Z_min={bb_min.z} != 0.000m"
    assert total_ngons == 0 and total_non_manifold == 0 and total_inverted_islands == 0, "FAIL: Mesh health"
    assert not unapplied_scale and len(used_materials) <= bp.M01_MAX_MATERIALS, "FAIL: Scale/Materials"

    return report


def print_audit_report(report: dict) -> None:
    print("=" * 72)
    print("BLUESKY_45 MODULE 1 QA AUDIT REPORT (DROP-FRAME + P1 POLISH)")
    print("=" * 72)
    for name, info in report["per_object"].items():
        print(
            f"  {name:20s} | tris={info['tris']:5d} | pivot={info['pivot']} "
            f"| ngons={info['ngons']} | non_manif={info['non_manifold_edges']} "
            f"| inv_islands={info['inverted_islands']}"
        )
    print("-" * 72)
    print(f"  TOTAL MODULE 1 TRIS  : {report['total_tris']} (target 7000-7900, hard <= 8000)")
    print(f"  BBOX MIN (X, Y, Z)   : {report['bbox_min']}")
    print(f"  BBOX MAX (X, Y, Z)   : {report['bbox_max']}")
    max_abs_x = max(abs(report["bbox_min"][0]), abs(report["bbox_max"][0]))
    print(f"  MAX |X|              : {max_abs_x:.4f} m (limit <= 1.2200 m)")
    print(f"  Z_MIN                : {report['bbox_min'][2]:.4f} m (required == 0.0000 m)")
    print(
        f"  LUGGAGE CLEARANCE    : PASS (Y in [-1.98..+2.46] Z_max = "
        f"{report['luggage_bay_z_max']:.4f} m <= 0.3850 m, "
        f"vert_viol={report['luggage_bay_vert_violations']}, "
        f"edge_viol={report['luggage_bay_edge_violations']})"
    )
    print(f"  MATERIAL SLOTS ({len(report['used_materials'])})   : {report['used_materials']}")
    print(f"  TOTAL N-GONS         : {report['total_ngons']}")
    print(f"  NON-MANIFOLD EDGES   : {report['total_non_manifold']}")
    print(f"  INVERTED NORMALS     : {report['total_inverted_islands']}")
    print(f"  UNAPPLIED SCALES     : {report['unapplied_scale']}")
    print("=" * 72)


# ---------------------------------------------------------------------------
# Studio QA Lighting & 5-Angle 1280x720 Cycles Render Pipeline (Temporary QA_Studio)
# ---------------------------------------------------------------------------
def _aim_camera(cam_obj, location: tuple, target: tuple) -> None:
    loc = Vector(location)
    tgt = Vector(target)
    cam_obj.location = loc
    direction = (tgt - loc).normalized()
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _setup_qa_studio() -> tuple:
    """Create balanced neutral automotive studio lighting, Z=0 floor, and Cycles camera."""
    scene = bpy.context.scene
    qa_col = get_or_create_collection("QA_Studio")

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 2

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
        scene.view_settings.exposure = -0.15
    except Exception:
        scene.view_settings.exposure = -0.15

    world = bpy.data.worlds.new("QA_Studio_World")
    world.use_nodes = True
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.48, 0.51, 0.56, 1.0)
        bg.inputs["Strength"].default_value = 0.65
    scene.world = world

    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=1, y_segments=1, size=70.0)
    for v in bm_g.verts:
        v.co.z = -0.0008
    me_g = bpy.data.meshes.new("QA_Studio_Ground_Mesh")
    bm_g.to_mesh(me_g)
    bm_g.free()
    mat_g = _make_pbr_material("mat_qa_ground", "#ADB3BC", 0.0, 0.88, 0.20)
    me_g.materials.append(mat_g)
    ground_obj = bpy.data.objects.new("QA_Studio_Ground", me_g)
    qa_col.objects.link(ground_obj)

    def add_area_light(name, loc, target, energy, size_x, size_y, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.shape = "RECTANGLE"
        ldata.size = size_x
        ldata.size_y = size_y
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        qa_col.objects.link(lobj)
        _aim_camera(lobj, loc, target)
        return lobj

    add_area_light("QA_Key_FrontLeft",   (-7.5,  8.5, 6.2), (0.0, 0.0, 0.5), 1450.0, 6.5, 4.0, (1.00, 0.99, 0.96))
    add_area_light("QA_Fill_FrontRight", (8.5,   6.0, 4.8), (0.0, 0.0, 0.5), 680.0,  7.0, 4.5, (0.94, 0.97, 1.00))
    add_area_light("QA_Rim_RearLeft",    (-7.2, -9.2, 4.6), (0.0, -2.8, 0.5), 1150.0, 6.0, 3.8, (0.97, 0.99, 1.00))
    add_area_light("QA_Low_SideFill",    (-5.2, -0.5, 0.95), (0.0, -0.5, 0.50), 360.0, 10.0, 1.4, (0.96, 0.98, 1.00))

    cam_data = bpy.data.cameras.new("QA_Camera")
    cam_data.clip_start = 0.05
    cam_data.clip_end = 200.0
    cam_obj = bpy.data.objects.new("QA_Camera", cam_data)
    qa_col.objects.link(cam_obj)
    scene.camera = cam_obj

    return qa_col, cam_obj, world, mat_g


def _render_wireframe_clay(cam_obj, vehicle_objs: list, out_path: str) -> None:
    """Render clean light studio clay + crisp dark black quad wireframe overlay."""
    scene = bpy.context.scene
    mat_clay = _make_pbr_material("mat_qa_clay", "#CDD3DC", 0.0, 0.78, 0.18)
    mat_wire = _make_pbr_material("mat_qa_wire", "#090B0F", 0.0, 1.00, 0.00)

    saved_state = []
    for obj in vehicle_objs:
        mesh = obj.data
        orig_mats = list(mesh.materials)
        orig_poly_mats = [p.material_index for p in mesh.polygons]
        saved_state.append((obj, orig_mats, orig_poly_mats))

        mesh.materials.clear()
        mesh.materials.append(mat_clay)
        mesh.materials.append(mat_wire)
        for p in mesh.polygons:
            p.material_index = 0

        wf = obj.modifiers.new(name="_QA_Wireframe", type="WIREFRAME")
        wf.thickness = 0.0055
        wf.use_replace = False
        wf.use_even_offset = True
        wf.material_offset = 1

    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = 42.0
    _aim_camera(cam_obj, (-9.8, 10.6, 3.4), (0.0, -0.25, 0.52))
    bpy.context.view_layer.update()
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)

    for obj, orig_mats, orig_poly_mats in saved_state:
        wf = obj.modifiers.get("_QA_Wireframe")
        if wf is not None:
            obj.modifiers.remove(wf)
        mesh = obj.data
        mesh.materials.clear()
        for m in orig_mats:
            mesh.materials.append(m)
        for p, midx in zip(mesh.polygons, orig_poly_mats):
            p.material_index = midx

    bpy.data.materials.remove(mat_clay)
    bpy.data.materials.remove(mat_wire)


def render_qa_suite(vehicle_objs: list) -> list:
    """Render all 5 mandatory 1280x720 QA PNGs and clean up temporary QA_Studio."""
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = _setup_qa_studio()
    scene = bpy.context.scene
    outputs = []

    # 1. m01_01_three_quarter_front.png (Full 12m drop-frame chassis & 4 wheels)
    p1 = os.path.join(bp.QA_RENDERS_DIR, "m01_01_three_quarter_front.png")
    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = 42.0
    _aim_camera(cam_obj, (-9.8, 10.6, 3.4), (0.0, -0.25, 0.52))
    bpy.context.view_layer.update()
    scene.render.filepath = p1
    bpy.ops.render.render(write_still=True)
    outputs.append(p1)

    # 2. m01_02_side_ortho.png (Strict orthographic side elevation showing clear drop-frame bay)
    p2 = os.path.join(bp.QA_RENDERS_DIR, "m01_02_side_ortho.png")
    cam_obj.data.type = "ORTHO"
    cam_obj.data.ortho_scale = 13.6
    _aim_camera(cam_obj, (-14.0, -0.18, 0.56), (0.0, -0.18, 0.56))
    bpy.context.view_layer.update()
    scene.render.filepath = p2
    bpy.ops.render.render(write_still=True)
    outputs.append(p2)

    # 3. m01_03_closeup_front_wheel.png (32-seg tire, 24-seg arch, enlarged 10-hole rim, chamfer hub)
    p3 = os.path.join(bp.QA_RENDERS_DIR, "m01_03_closeup_front_wheel.png")
    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = 45.0
    _aim_camera(cam_obj, (-3.45, 4.75, 0.70), (-1.02, 3.24, 0.54))
    bpy.context.view_layer.update()
    scene.render.filepath = p3
    bpy.ops.render.render(write_still=True)
    outputs.append(p3)

    # 4. m01_04_closeup_rear_dual_wheel.png (Deep-dish 10-lug dual wheel + tucked steel muffler + chrome tip)
    p4 = os.path.join(bp.QA_RENDERS_DIR, "m01_04_closeup_rear_dual_wheel.png")
    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = 35.0
    _aim_camera(cam_obj, (-3.45, -7.75, 0.62), (-0.70, -4.05, 0.45))
    bpy.context.view_layer.update()
    scene.render.filepath = p4
    bpy.ops.render.render(write_still=True)
    outputs.append(p4)

    # 5. m01_05_wireframe_clay.png (3/4 clay + razor-sharp black quad wireframe overlay)
    p5 = os.path.join(bp.QA_RENDERS_DIR, "m01_05_wireframe_clay.png")
    _render_wireframe_clay(cam_obj, vehicle_objs, p5)
    outputs.append(p5)

    # Clean up temporary QA_Studio completely so live scene matches saved .blend
    for obj in list(qa_col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.collection.children.unlink(qa_col)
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
# Main Entrypoint
# ---------------------------------------------------------------------------
def main() -> dict:
    clear_scene_safely()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    m01_col = get_or_create_collection(bp.M01_COLLECTION_NAME)
    materials = create_module1_materials()

    wheel_fl = build_wheel_object("Wheel_FL", bp.WHEEL_FL, False, materials, m01_col)
    wheel_fr = build_wheel_object("Wheel_FR", bp.WHEEL_FR, False, materials, m01_col)
    wheel_rl = build_wheel_object("Wheel_RL", bp.WHEEL_RL, True, materials, m01_col)
    wheel_rr = build_wheel_object("Wheel_RR", bp.WHEEL_RR, True, materials, m01_col)
    chassis = build_chassis_underbody(materials, m01_col)

    vehicle_objs = [wheel_fl, wheel_fr, wheel_rl, wheel_rr, chassis]

    report = audit_module1(vehicle_objs)
    print_audit_report(report)

    # Save pristine Module 1 checkpoint (strictly M01_Chassis_Wheels only, zero QA clutter)
    os.makedirs(bp.STAGING_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=bp.M01_BLEND_PATH)
    print(f"Saved pristine checkpoint: {bp.M01_BLEND_PATH}")

    # Render 5 Cycles studio QA PNGs
    rendered_paths = render_qa_suite(vehicle_objs)
    print("Rendered 5 QA PNGs:")
    for rp in rendered_paths:
        sz = os.path.getsize(rp) if os.path.isfile(rp) else 0
        print(f"  {rp} ({sz:,} bytes)")

    return report


if __name__ == "__main__":
    main()
