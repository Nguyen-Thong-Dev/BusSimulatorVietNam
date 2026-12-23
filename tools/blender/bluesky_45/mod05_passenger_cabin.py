"""Module 5: 45-Seat Passenger Cabin (`M05_Passenger_Cabin`) for `bluesky_45`.

Builds the complete authentic Vietnamese Thaco Bluesky 45-seat passenger interior
on top of the pristine Module 4 checkpoint (`bluesky_45_m04.blend`):
  - Updates `mat_glass_tinted` (7 side panes + rear window) Alpha: 0.78 -> 0.50
    for crisp exterior see-through visibility into the red seats & blue curtains.
  - Preserves 100% of M01, M02, M03, M04 geometry & Rev 8 `Anchor_CockpitEye`.
  - Pure-NumPy 512x256 cabin blue-LED + `VIETBUS EXPRESS` 24" overhead TV texture
    packed onto `mat_led_cabin_blue` (keeps M05 strictly <= 4 new materials!).
  - 40 instanced 2+2 ergonomic sculpted red-velvet seats sharing 1 single mesh
    data-block (`Proto_Seat_Bluesky`, ~156 tris each, `unique_seat_meshes == 1`)
    + Row 11 5-seat contiguous rear bench (`Seat_RearBench_5`).
  - 14 instanced royal-blue tied-back pleated curtains (`Cabin_Curtain_L1..L7`,
    `Cabin_Curtain_R1..R7`, sharing `Proto_Curtain_L/R`).
  - Sculpted curved overhead luggage racks w/ dual warm+blue LED cove strips &
    20 passenger AC service pods (`Cabin_Overhead_Racks`).
  - Vaulted S-step inner ceiling w/ central luminous LED spine (`Cabin_Ceiling_LED`),
    2 recessed emergency roof hatches (`Roof_Hatch_Front`, `Roof_Hatch_Rear`),
    and 24" front overhead passenger TV (`Cabin_Overhead_TV`).
  - Wine-red speckled aisle floor, 2 raised seating decks w/ glowing blue LED step
    strips, lower suede wall trims, rear surround & right front modesty glass partition.

Safety invariants:
  - NEVER calls bpy.ops.wm.read_factory_settings().
  - NEVER imports PIL/Pillow (pure NumPy + bpy.data.images).
  - Strictly enforces M05 in [8800..10500] tris, Total M01..M05 <= 48700 tris,
    0 N-gons / non-manifold / inverted normals, 0 exterior clipping, Apply Scale (1,1,1).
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

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import blueprint as bp
import mod02_exterior_shell as m02
import mod03_exterior_details as m03
import mod04_cockpit_dash as m04


# Local material index table for Module 5 meshes
MAT_CURTAIN = 0      # mat_curtain_blue   (#143B94 royal blue pleated curtain)
MAT_SUEDE = 1        # mat_cabin_suede    (#A6ADB8 light grey ceiling/racks/walls)
MAT_LED_BLUE = 2     # mat_led_cabin_blue (emissive #28A8FF strip + VIETBUS TV atlas)
MAT_LED_WARM = 3     # mat_led_cabin_warm (emissive #FFB248 warm indirect cove LED)
MAT_SEAT = 4         # mat_seat_red       (reused M04 ribbed burgundy seats + wine floor)
MAT_VINYL = 5        # mat_dash_vinyl     (reused M04 matte charcoal seat backs/armrests)
MAT_TRIM = 6         # mat_trim_black     (reused M03/M04 dark trim/gaskets/TV bezel)
MAT_STEEL = 7        # mat_chassis_steel  (reused M01 seat pedestals & mounts)
MAT_CHROME = 8       # mat_exhaust_chrome (reused M01 handrails & hangers)
MAT_LED_WHT = 9      # mat_led_white      (reused M03 central spine frosted white diffuser)
MAT_WS_GLASS = 10    # mat_glass_windshield (reused M04 clear partition safety glass)

BLUE_LED_UV = (0.02, 0.20, 0.09, 0.80)
TV_SCREEN_UV = (74.0 / 512.0, 10.0 / 256.0, 502.0 / 512.0, 246.0 / 256.0)


# ---------------------------------------------------------------------------
# Exterior Envelope Helpers (Exact M02 Formulas -> Zero Exterior Clipping!)
# ---------------------------------------------------------------------------
def eval_outer_roof_z(abs_x: float, y: float) -> float:
    """Exact exterior roof height Z(abs_x, y) interpolated from M02 roof_profile_xz_at_y."""
    pts = [m02.roof_profile_xz_at_y(k, y) for k in range(14)]
    # pts[0] has |x|=1.202, z=2.740 -> pts[13] has |x|=0.0, z=roof_deck_z(y)
    ax = max(0.0, abs_x)
    if ax >= abs(pts[0][0]):
        return pts[0][1]
    for i in range(13):
        x0, z0 = abs(pts[i][0]), pts[i][1]
        x1, z1 = abs(pts[i + 1][0]), pts[i + 1][1]
        if x0 >= ax >= x1:
            span = max(x0 - x1, 1e-6)
            t = (x0 - ax) / span
            return z0 + t * (z1 - z0)
    return pts[-1][1]


def eval_inner_rear_y(x_world: float, z_world: float, clearance: float = 0.045) -> float:
    """Return minimum safe interior Y (>= this value stays strictly inside curved rear tail)."""
    w_half = m02.flank_half_width(min(2.74, max(0.30, z_world)))
    u_est = max(-0.92, min(0.92, x_world / max(w_half, 0.5)))
    for _ in range(4):
        x0, _ = m02.eval_rear_xy(u_est, min(3.15, z_world))
        x1, _ = m02.eval_rear_xy(u_est + 0.005, min(3.15, z_world))
        dxd = (x1 - x0) / 0.005
        if abs(dxd) > 1e-4:
            u_est = max(-0.96, min(0.96, u_est - (x0 - x_world) / dxd))
    _, y_surf = m02.eval_rear_xy(u_est, min(3.15, z_world))
    return y_surf + clearance


def eval_cabin_ceiling_z(abs_x: float, y: float) -> float:
    """Smooth vaulted inner ceiling Z(abs_x, y) staying >= 11cm inside exterior roof
    and blending cleanly to Z=3.10m at Y=3.76m to join M04 cockpit ceiling seamlessly."""
    z_out = eval_outer_roof_z(abs_x, y)
    # Standard inner offset: -0.14m below outer skin (high deck ~3.41m -> rear deck ~3.12m)
    z_base = z_out - 0.140
    # Smooth down-sweep near front junction Y in [2.60 .. 3.76] to meet M04 ceiling (3.10 - 0.14*(|x|/1.08)^2.2)
    if y > 2.60:
        t = max(0.0, min(1.0, (y - 2.60) / (3.76 - 2.60)))
        s = t * t * (3.0 - 2.0 * t)
        z_m4 = 3.105 - 0.140 * ((min(1.08, abs_x) / 1.08) ** 2.2)
        z_base = z_base * (1.0 - s) + z_m4 * s
    # Keep strictly inside outer skin with generous >= 9cm margin
    return min(z_base, z_out - 0.090)


# ---------------------------------------------------------------------------
# Pure-NumPy 512x256 Cabin Blue-LED + 24" Overhead TV Texture (`VIETBUS EXPRESS`)
# ---------------------------------------------------------------------------
def generate_m05_tv_led_texture():
    os.makedirs(bp.TEXTURES_DIR, exist_ok=True)
    w, h = 512, 256
    tex = np.zeros((h, w, 4), dtype=np.float32)
    tex[:, :, 3] = 1.0

    # Left band (x in [0..60]): pure luminous cyan-blue (#28A8FF) for all blue LED cove/step strips!
    blue_led = (0.16, 0.66, 1.00, 1.0)
    m04._draw_rect(tex, 0, 0, 62, h, blue_led)

    # Right region (x in [72..504], y in [8..248]): Crisp Dark-Blue `VIETBUS EXPRESS` 24" TV Display!
    m04._draw_rect(tex, 72, 8, 504, 248, (0.025, 0.055, 0.115, 1.0))
    m04._draw_box_outline(tex, 72, 8, 504, 248, 2, (0.18, 0.56, 0.92, 1.0))

    # Top header bar
    m04._draw_rect(tex, 74, 10, 502, 58, (0.055, 0.155, 0.340, 1.0))
    m04._draw_rect(tex, 74, 56, 502, 60, (0.20, 0.72, 1.00, 1.0))
    m04._draw_str(tex, "VIETBUS EXPRESS", 215.0, 33.0, 11.5, 18.0, 1.8, (0.94, 0.97, 1.00, 1.0))
    m04._draw_str(tex, "22C  08:30", 436.0, 33.0, 7.2, 12.0, 1.15, (0.68, 0.92, 1.00, 1.0))

    # Center route card: SAI GON -> DA LAT
    m04._draw_rect(tex, 92, 74, 484, 198, (0.036, 0.082, 0.168, 1.0))
    m04._draw_box_outline(tex, 92, 74, 484, 198, 1, (0.16, 0.42, 0.74, 1.0))
    m04._draw_str(tex, "SAI GON", 162.0, 106.0, 10.0, 16.0, 1.6, (0.96, 0.98, 1.00, 1.0))
    m04._draw_str(tex, "DA LAT", 412.0, 106.0, 10.0, 16.0, 1.6, (0.96, 0.98, 1.00, 1.0))
    m04._draw_seg(tex, (236.0, 106.0), (336.0, 106.0), 2.2, (0.24, 0.78, 1.00, 1.0))
    m04._draw_seg(tex, (324.0, 98.0), (338.0, 106.0), 2.2, (0.24, 0.78, 1.00, 1.0))
    m04._draw_seg(tex, (324.0, 114.0), (338.0, 106.0), 2.2, (0.24, 0.78, 1.00, 1.0))

    # Stylized route progress tracker w/ 3 glowing nodes
    m04._draw_seg(tex, (124.0, 150.0), (452.0, 150.0), 2.5, (0.14, 0.34, 0.56, 1.0))
    m04._draw_seg(tex, (124.0, 150.0), (288.0, 150.0), 3.0, (1.00, 0.72, 0.24, 1.0))
    m04._draw_arc(tex, 124.0, 150.0, 0.0, 7.5, (0.24, 0.86, 0.54, 1.0), soft=1.0)
    m04._draw_arc(tex, 288.0, 150.0, 0.0, 8.5, (1.00, 0.74, 0.24, 1.0), soft=1.0)
    m04._draw_arc(tex, 452.0, 150.0, 0.0, 7.5, (0.24, 0.72, 1.00, 1.0), soft=1.0)
    m04._draw_str(tex, "45 VIP SEATS  -  FREE WIFI", 288.0, 180.0, 6.8, 11.0, 1.05, (0.86, 0.92, 0.98, 1.0))

    # Bottom marquee bar
    m04._draw_rect(tex, 74, 210, 502, 246, (0.050, 0.120, 0.250, 1.0))
    m04._draw_str(tex, "WELCOME ABOARD  -  FASTEN SEATBELT", 288.0, 228.0, 6.4, 10.2, 1.0, (1.00, 0.80, 0.36, 1.0))

    fp = os.path.join(bp.TEXTURES_DIR, "bluesky_cabin_tv_led_512x256.png")
    img = m04._save_numpy_rgba_to_blender_image(
        "bluesky_cabin_tv_led_512x256", np.flipud(tex), fp, keep_packed=True
    )
    return img


# ---------------------------------------------------------------------------
# Materials Setup (Strictly 4 New M05 Materials + Update `mat_glass_tinted`)
# ---------------------------------------------------------------------------
def update_tinted_passenger_glass() -> None:
    """Update M02 `mat_glass_tinted` to authentic automotive emerald tint (#102422,
    Alpha=0.46, Roughness=0.025, Coat=0.90, IOR=1.52) matching the 3 real Bluesky photos
    while clearly revealing the 45 red seats, 14 blue curtains & LED spine inside!"""
    mat = bpy.data.materials["mat_glass_tinted"]
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    assert bsdf is not None, "Missing BSDF on mat_glass_tinted!"
    rgba = bp.hex_to_linear_rgba("#102422", 1.0)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.025
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.68
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.52
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.90
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.015
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.0
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = bp.GLASS_TINTED_ALPHA_M05
    mat.diffuse_color = (rgba[0], rgba[1], rgba[2], bp.GLASS_TINTED_ALPHA_M05)


def soften_velvet_seat_texture() -> None:
    """Gently soften high-contrast zebra rib striping on the fabric half (x < 512) of
    `mat_seat_red` (`bluesky_interior_red_floor_512x256.png`) into plush fine-woven burgundy
    velvet while keeping the right wine-red speckled floor & yellow nosing 100% unchanged!"""
    mat = bpy.data.materials.get("mat_seat_red")
    if mat is None or not mat.use_nodes:
        return
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Roughness"].default_value = 0.78
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.02
    tex_node = next((n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image is not None), None)
    if tex_node is None:
        return
    img = tex_node.image
    w, h = img.size[0], img.size[1]
    if w != 1024 or h != 512:
        return
    px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    xx_s = np.arange(512, dtype=np.float32)[None, :]
    yy_s = np.arange(512, dtype=np.float32)[:, None]
    # Subtle plush coach velvet micro-rib (gentle 0.024 amplitude instead of harsh 0.10 zebra!)
    rib = 0.5 + 0.5 * np.cos(2.0 * math.pi * xx_s / 18.0)
    weave = 0.006 * np.sin(xx_s * 1.6) * np.sin(yy_s * 1.6)
    px[:, :512, 0] = np.clip(0.325 + 0.024 * rib + weave, 0.0, 1.0)
    px[:, :512, 1] = np.clip(0.056 + 0.006 * rib + weave * 0.35, 0.0, 1.0)
    px[:, :512, 2] = np.clip(0.082 + 0.008 * rib + weave * 0.45, 0.0, 1.0)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    if img.filepath:
        try:
            img.save_render(bpy.path.abspath(img.filepath)) if False else img.save()
        except Exception:
            pass


def get_or_create_m05_materials(img_tv_led) -> list:
    soften_velvet_seat_texture()
    # 4 New M05 Materials (Total Scene Materials = 20 + 4 = 24 <= 24!)
    m_curtain = m02._make_pbr_material(
        "mat_curtain_blue", "#1B4CC4", metallic=0.0, roughness=0.80, specular_ior=0.22
    )
    m_suede = m02._make_pbr_material(
        "mat_cabin_suede", "#A6ADB8", metallic=0.0, roughness=0.75, specular_ior=0.26
    )
    m_led_blue = m04._make_textured_pbr_material(
        "mat_led_cabin_blue", img_tv_led, metallic=0.0, roughness=0.18,
        coat_weight=0.25, coat_roughness=0.06, emission_strength=2.2,
    )
    m_led_warm = m02._make_pbr_material(
        "mat_led_cabin_warm", "#FFB248", metallic=0.0, roughness=0.22, specular_ior=0.40
    )
    bsdf_w = next((n for n in m_led_warm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_w is not None and "Emission Color" in bsdf_w.inputs:
        bsdf_w.inputs["Emission Color"].default_value = bp.hex_to_linear_rgba("#FFB248", 1.0)
        bsdf_w.inputs["Emission Strength"].default_value = 2.2

    return [
        m_curtain,
        m_suede,
        m_led_blue,
        m_led_warm,
        bpy.data.materials["mat_seat_red"],
        bpy.data.materials["mat_dash_vinyl"],
        bpy.data.materials["mat_trim_black"],
        bpy.data.materials["mat_chassis_steel"],
        bpy.data.materials["mat_exhaust_chrome"],
        bpy.data.materials["mat_led_white"],
        bpy.data.materials["mat_glass_windshield"],
    ]


# ---------------------------------------------------------------------------
# Compact BMesh Helpers & Clean Finalization / Parenting to Socket_CabinInterior
# ---------------------------------------------------------------------------
def _assign_uv_rect_to_faces(faces: list, uv_layer, uv_rect: tuple) -> None:
    u0, v0, u1, v1 = uv_rect
    uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    for f in faces:
        for loop in f.loops:
            loop[uv_layer].uv = (uc, vc)


def _add_uv_box_world(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Vector,
    size: Vector,
    mat_idx: int,
    u_range: tuple,
    v_range: tuple = (0.0, 1.0),
    chamfer: float = 0.0,
) -> list:
    faces = m02.add_solid_box_beveled(bm, center=center, size=size, chamfer=chamfer, mat_idx=mat_idx)
    u0, u1 = u_range
    v0, v1 = v_range
    hx, hy = max(0.5 * size.x, 1e-4), max(0.5 * size.y, 1e-4)
    for f in faces:
        for loop in f.loops:
            co = loop.vert.co
            fu = max(0.0, min(1.0, (co.x - center.x + hx) / (2.0 * hx)))
            fv = max(0.0, min(1.0, (co.y - center.y + hy) / (2.0 * hy)))
            loop[uv_layer].uv = (u0 + fu * (u1 - u0), v0 + fv * (v1 - v0))
    return faces


def _build_mesh_datablock(
    mesh_name: str,
    bm: bmesh.types.BMesh,
    pivot: Vector,
    materials: list,
    sharp_angle_deg: float = bp.M01_SHARP_ANGLE_DEG,
    sharp_on_mat_seam: bool = True,
    always_smooth_mats: set = None,
):
    """Finalize a reusable Mesh data-block shifted to `pivot`, keeping only used materials.
    Any edge touching a face in `always_smooth_mats` is strictly guaranteed `smooth = True`
    (ZERO sharp creases on red velvet upholstery or soft pleated drapery!)."""
    if pivot.length > 1e-9:
        bmesh.ops.translate(bm, verts=bm.verts, vec=-pivot)

    bm.normal_update()
    used_indices = sorted({f.material_index for f in bm.faces})
    remap = {old_i: new_i for new_i, old_i in enumerate(used_indices)}
    smooth_remapped = {remap[m] for m in (always_smooth_mats or set()) if m in remap}
    for f in bm.faces:
        f.material_index = remap[f.material_index]
        f.smooth = True

    sharp_rad = math.radians(sharp_angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            m0_i, m1_i = e.link_faces[0].material_index, e.link_faces[1].material_index
            if m0_i in smooth_remapped or m1_i in smooth_remapped:
                e.smooth = True
            elif sharp_on_mat_seam and m0_i != m1_i:
                e.smooth = False
            else:
                e.smooth = e.calc_face_angle(0.0) < sharp_rad
        else:
            e.smooth = False

    me = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(me)
    bm.free()
    for old_i in used_indices:
        me.materials.append(materials[old_i])
    me.update()
    return me


def _spawn_m05_object(name: str, mesh, world_loc: Vector, collection, parent_socket):
    obj = bpy.data.objects.new(name, mesh)
    obj.location = world_loc
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    collection.objects.link(obj)

    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    wn.weight = 50
    wn.keep_sharp = True

    if parent_socket is not None:
        obj.parent = parent_socket
        obj.matrix_parent_inverse = parent_socket.matrix_world.inverted()
    return obj


def _finalize_m05_single(
    name: str,
    bm: bmesh.types.BMesh,
    pivot: Vector,
    materials: list,
    collection,
    parent_socket,
    sharp_angle_deg: float = bp.M01_SHARP_ANGLE_DEG,
    sharp_on_mat_seam: bool = True,
    always_smooth_mats: set = None,
):
    me = _build_mesh_datablock(
        f"{name}_Mesh", bm, pivot, materials,
        sharp_angle_deg=sharp_angle_deg,
        sharp_on_mat_seam=sharp_on_mat_seam,
        always_smooth_mats=always_smooth_mats,
    )
    return _spawn_m05_object(name, me, pivot, collection, parent_socket)


def _cap_nring_quads(bm: bmesh.types.BMesh, ring: list, mat_idx: int, reverse: bool = False) -> list:
    """Cap a convex 6-, 7-, or 8-vertex ring with clean quads/tris (ZERO N-gons, minimal tris!)."""
    n = len(ring)
    polys = []
    if n == 6:
        polys = [(ring[0], ring[1], ring[2], ring[3]), (ring[0], ring[3], ring[4], ring[5])]
    elif n == 7:
        polys = [
            (ring[0], ring[1], ring[2], ring[3]),
            (ring[0], ring[3], ring[4], ring[5]),
            (ring[0], ring[5], ring[6]),
        ]
    elif n == 8:
        polys = [
            (ring[0], ring[1], ring[2], ring[3]),
            (ring[0], ring[3], ring[4], ring[7]),
            (ring[4], ring[5], ring[6], ring[7]),
        ]
    else:
        return m02._cap_ring_triangles(bm, ring, mat_idx, reverse=reverse)
    out = []
    for verts in polys:
        f = bm.faces.new(tuple(reversed(verts)) if reverse else verts)
        f.material_index = mat_idx
        f.smooth = True
        out.append(f)
    return out


def _add_loft_lean(
    bm: bmesh.types.BMesh,
    sections: list,
    cap_start_mat: int,
    cap_end_mat: int,
    face_mat_fn,
) -> list:
    """Closed watertight loft of 6/7/8-pt rings capped with clean quad/tri caps (ZERO N-gons)."""
    n_p = len(sections[0])
    v_rings = [[bm.verts.new(p) for p in sec] for sec in sections]
    faces = []
    for si in range(len(sections) - 1):
        r0, r1 = v_rings[si], v_rings[si + 1]
        for pi in range(n_p):
            np_i = (pi + 1) % n_p
            f = bm.faces.new((r0[pi], r0[np_i], r1[np_i], r1[pi]))
            f.material_index = face_mat_fn(si, pi)
            f.smooth = True
            faces.append(f)
    faces.extend(_cap_nring_quads(bm, v_rings[0], cap_start_mat, reverse=True))
    faces.extend(_cap_nring_quads(bm, v_rings[-1], cap_end_mat, reverse=False))
    m02._ensure_island_outward(bm, faces)
    return faces


# ---------------------------------------------------------------------------
# Plush Rounded Sculpted Coach Seat Builder (Rev 2: 192 tris, 100% Smooth Foam!)
# ---------------------------------------------------------------------------
def _add_sculpted_coach_seat_unit(
    bm: bmesh.types.BMesh,
    uv_layer,
    origin: Vector,
    width: float = 0.424,
    include_armrests: tuple = (-1.0, 1.0),
    include_pedestal: bool = True,
    include_grab_handle: bool = True,
) -> None:
    """Build ONE plush softly rounded Thaco Bluesky touring coach seat unit (192 tris):
      - Plush 7-pt waterfall-knee rounded cushion (52 tris, 100% smooth velvet red top/sides!)
      - Plush 8-pt 5-station winged backrest + domed pillow headrest (76 tris, upper 2/3 red
        front AND back, ZERO sharp edges on upholstery!)
      - Top-back arched passenger grab rail (12 tris, signature Bluesky detail in m05_01!)
      - Twin sleek curved rounded ergonomic armrests (2 x 20 = 40 tris, ZERO 90-deg blocks!)
      - Slender smooth tubular steel pedestal leg anchored to deck z=0 (12 tris)
    """
    hw = 0.5 * width

    # 1. Plush Rounded Waterfall-Knee Cushion (4 lateral rings x 7-pt soft waterfall oval = 52 tris!)
    cush_profile_yz = [
        ( 0.246, 0.344),  # 0: rounded front lower knee roll
        ( 0.228, 0.392),  # 1: soft front upper waterfall knee crest
        ( 0.105, 0.412),  # 2: plush front thigh pillow crown
        (-0.145, 0.390),  # 3: ergonomic bucket hip pocket
        (-0.210, 0.345),  # 4: rounded rear cushion tuck
        (-0.145, 0.298),  # 5: underside rear
        ( 0.165, 0.302),  # 6: underside front
    ]
    cush_secs = []
    for (fx, lift_bol, y_scale, z_round) in (
        (-1.00, 0.002, 0.86, -0.018),
        (-0.66, 0.020, 1.00,  0.005),
        ( 0.66, 0.020, 1.00,  0.005),
        ( 1.00, 0.002, 0.86, -0.018),
    ):
        lx = hw * fx
        ring = []
        for pi, (py, pz) in enumerate(cush_profile_yz):
            bol = lift_bol if pi in (2, 3) else 0.0
            zr = z_round if pi in (0, 1, 2, 3) else 0.0
            ring.append(origin + Vector((lx, py * y_scale, pz + bol + zr)))
        cush_secs.append(ring)

    def cush_mat(si, pi):
        # Wrap red velvet all the way around front waterfall knee & sides; charcoal only on hidden bottom!
        return MAT_VINYL if pi in (4, 5) else MAT_SEAT

    c_faces = _add_loft_lean(bm, cush_secs, MAT_SEAT, MAT_SEAT, cush_mat)
    for f in c_faces:
        for loop in f.loops:
            if f.material_index == MAT_SEAT:
                rel = loop.vert.co - origin
                fu = max(0.0, min(1.0, (rel.x + hw) / max(width, 1e-4)))
                fv = max(0.0, min(1.0, (rel.y + 0.22) / 0.48))
                loop[uv_layer].uv = (0.04 + fu * 0.38, fv)
            else:
                loop[uv_layer].uv = (0.01, 0.01)

    # 2. Plush 8-Point 5-Station Winged Backrest + Domed Pillow Headrest (76 tris, ZERO sharp edges!)
    #    Upper 2/3 (si >= 1, Z >= 0.59m) wrapped in warm burgundy velvet FRONT & BACK -> vibrant m05_01!
    back_stations = [
        # (z_loc, y_center, half_w, front_d, back_d, wing_fwd)
        (0.350, -0.175, hw * 0.90, 0.046, 0.044, 0.016),  # 0: lumbar base tucked cleanly into cushion
        (0.585, -0.232, hw * 0.99, 0.044, 0.052, 0.038),  # 1: plush bolstered mid-back (lower kick-shell ends here!)
        (0.780, -0.280, hw * 0.92, 0.046, 0.048, 0.028),  # 2: softly rounded shoulder wings
        (0.920, -0.314, hw * 0.72, 0.056, 0.046, 0.010),  # 3: plump rounded pillow headrest cheeks
        (0.980, -0.328, hw * 0.44, 0.026, 0.024, 0.002),  # 4: softly arched pillow dome crown!
    ]
    back_secs = []
    for (zl, yc, bhw, fd, bd, wf) in back_stations:
        ring = [
            origin + Vector((-bhw,        yc + fd + wf,       zl)),  # 0: left front bolster wing
            origin + Vector((-bhw * 0.42, yc + fd,            zl)),  # 1: left concave cradle
            origin + Vector(( bhw * 0.42, yc + fd,            zl)),  # 2: right concave cradle
            origin + Vector(( bhw,        yc + fd + wf,       zl)),  # 3: right front bolster wing
            origin + Vector(( bhw * 0.88, yc - bd * 0.45,     zl)),  # 4: right rounded rear cheek
            origin + Vector(( bhw * 0.48, yc - bd,            zl)),  # 5: right rounded back curve
            origin + Vector((-bhw * 0.48, yc - bd,            zl)),  # 6: left rounded back curve
            origin + Vector((-bhw * 0.88, yc - bd * 0.45,     zl)),  # 7: left rounded rear cheek
        ]
        back_secs.append(ring)

    def back_mat(si, pi):
        # Upper 2/3 (si >= 1: z=0.585..0.980) AND front cradle + both rounded side bolsters -> MAT_SEAT!
        # Only lower rear kick-panel (si == 0, rear faces 4,5,6) uses sleek charcoal MAT_VINYL!
        if si == 0 and pi in (4, 5, 6):
            return MAT_VINYL
        return MAT_SEAT

    b_faces = _add_loft_lean(bm, back_secs, MAT_VINYL, MAT_SEAT, back_mat)
    for f in b_faces:
        for loop in f.loops:
            if f.material_index == MAT_SEAT:
                rel = loop.vert.co - origin
                fu = max(0.0, min(1.0, (rel.x + hw) / max(width, 1e-4)))
                fv = max(0.0, min(1.0, (rel.z - 0.35) / 0.64))
                loop[uv_layer].uv = (0.04 + fu * 0.38, fv)
            else:
                loop[uv_layer].uv = (0.01, 0.01)

    # 2B. Signature Top-Back Rounded Passenger Grab Handle (12 tris, visible across all 40 seats in m05_01!)
    if include_grab_handle:
        gh_r0 = [
            bm.verts.new(origin + Vector((-0.105, -0.352, 0.904))),
            bm.verts.new(origin + Vector((-0.105, -0.376, 0.908))),
            bm.verts.new(origin + Vector((-0.105, -0.376, 0.924))),
            bm.verts.new(origin + Vector((-0.105, -0.352, 0.922))),
        ]
        gh_r1 = [
            bm.verts.new(origin + Vector(( 0.105, -0.352, 0.904))),
            bm.verts.new(origin + Vector(( 0.105, -0.376, 0.908))),
            bm.verts.new(origin + Vector(( 0.105, -0.376, 0.924))),
            bm.verts.new(origin + Vector(( 0.105, -0.352, 0.922))),
        ]
        ghf = []
        for pi in range(4):
            np_i = (pi + 1) % 4
            f = bm.faces.new((gh_r0[pi], gh_r0[np_i], gh_r1[np_i], gh_r1[pi]))
            f.material_index = MAT_VINYL
            f.smooth = True
            ghf.append(f)
        for fc in (bm.faces.new(tuple(reversed(gh_r0))), bm.faces.new(tuple(gh_r1))):
            fc.material_index = MAT_VINYL
            fc.smooth = True
            ghf.append(fc)
        m02._ensure_island_outward(bm, ghf)
        _assign_uv_rect_to_faces(ghf, uv_layer, (0.0, 0.0, 0.02, 0.02))

    # 3. Twin Sleek Curved Ergonomic Rounded Armrests (2 segments, rotated smooth diamond-oval = 20 tris each!)
    for sgn in include_armrests:
        ax = sgn * (hw - 0.008)
        arm_rings = []
        for (ay, az, arx, arz, x_in) in (
            (-0.220, 0.566, 0.015, 0.018, -sgn * 0.015),  # smoothly anchored inside backrest bolster
            (-0.015, 0.556, 0.017, 0.016,  0.000),        # gently arched ergonomic elbow pad
            ( 0.148, 0.520, 0.012, 0.011,  0.000),        # curved tapered rounded front knuckle!
        ):
            # 45-deg oval diamond ring -> smooth-shaded tubular curve (ZERO 90-deg square stick look!)
            arm_rings.append([
                bm.verts.new(origin + Vector((ax + x_in,       ay, az - arz))),
                bm.verts.new(origin + Vector((ax + x_in + arx, ay, az))),
                bm.verts.new(origin + Vector((ax + x_in,       ay, az + arz))),
                bm.verts.new(origin + Vector((ax + x_in - arx, ay, az))),
            ])
        af = []
        for si in range(2):
            r0, r1 = arm_rings[si], arm_rings[si + 1]
            for pi in range(4):
                np_i = (pi + 1) % 4
                f = bm.faces.new((r0[pi], r0[np_i], r1[np_i], r1[pi]))
                f.material_index = MAT_VINYL
                f.smooth = True
                af.append(f)
        for fc in (bm.faces.new(tuple(reversed(arm_rings[0]))), bm.faces.new(tuple(arm_rings[-1]))):
            fc.material_index = MAT_VINYL
            fc.smooth = True
            af.append(fc)
        m02._ensure_island_outward(bm, af)
        _assign_uv_rect_to_faces(af, uv_layer, (0.0, 0.0, 0.02, 0.02))

    # 4. Slender Smooth Tubular Steel Pedestal Leg (12 tris, slim 4.8cm dia round-shaded column!)
    if include_pedestal:
        leg_rings = [
            [
                bm.verts.new(origin + Vector(( 0.000, -0.088, 0.000))),
                bm.verts.new(origin + Vector(( 0.036, -0.052, 0.000))),
                bm.verts.new(origin + Vector(( 0.000, -0.016, 0.000))),
                bm.verts.new(origin + Vector((-0.036, -0.052, 0.000))),
            ],
            [
                bm.verts.new(origin + Vector(( 0.000, -0.058, 0.312))),
                bm.verts.new(origin + Vector(( 0.026, -0.028, 0.312))),
                bm.verts.new(origin + Vector(( 0.000,  0.002, 0.312))),
                bm.verts.new(origin + Vector((-0.026, -0.028, 0.312))),
            ],
        ]
        lf = []
        for pi in range(4):
            np_i = (pi + 1) % 4
            f = bm.faces.new((leg_rings[0][pi], leg_rings[0][np_i], leg_rings[1][np_i], leg_rings[1][pi]))
            f.material_index = MAT_STEEL
            f.smooth = True
            lf.append(f)
        for fc in (bm.faces.new(tuple(reversed(leg_rings[0]))), bm.faces.new(tuple(leg_rings[1]))):
            fc.material_index = MAT_STEEL
            fc.smooth = True
            lf.append(fc)
        m02._ensure_island_outward(bm, lf)
        _assign_uv_rect_to_faces(lf, uv_layer, (0.0, 0.0, 0.02, 0.02))


# ---------------------------------------------------------------------------
# Part 1: 40 Instanced 2+2 Seats (`Proto_Seat_Bluesky`) + Seamless Row 11 Bench 5
# ---------------------------------------------------------------------------
def build_45_passenger_seats(materials: list, collection, parent_socket) -> tuple:
    # A. Build ONE shared prototype mesh data-block (`Proto_Seat_Bluesky`, 192 tris, 100% smooth upholstery!)
    bm_proto = bmesh.new()
    uv_proto = bm_proto.loops.layers.uv.verify()
    _add_sculpted_coach_seat_unit(
        bm_proto, uv_proto, Vector((0.0, 0.0, 0.0)),
        width=0.422, include_armrests=(-1.0, 1.0), include_pedestal=True, include_grab_handle=True,
    )
    # Force smooth=True on ALL red velvet upholstery, armrests & slim steel column -> pillowy foam shading!
    seat_mesh = _build_mesh_datablock(
        "Proto_Seat_Bluesky", bm_proto, Vector((0.0, 0.0, 0.0)), materials,
        sharp_angle_deg=78.0, sharp_on_mat_seam=False,
        always_smooth_mats={MAT_SEAT, MAT_VINYL, MAT_STEEL},
    )

    instanced_seats = []
    for r in range(bp.CABIN_ROW_COUNT_2X2):
        y_row = bp.CABIN_ROW1_Y - r * bp.CABIN_ROW_PITCH
        row_tag = f"{r + 1:02d}"
        specs = (
            (f"Seat_L{row_tag}_W", -bp.CABIN_SEAT_X_WINDOW),
            (f"Seat_L{row_tag}_A", -bp.CABIN_SEAT_X_AISLE),
            (f"Seat_R{row_tag}_A",  bp.CABIN_SEAT_X_AISLE),
            (f"Seat_R{row_tag}_W",  bp.CABIN_SEAT_X_WINDOW),
        )
        for s_name, sx in specs:
            obj = _spawn_m05_object(
                s_name, seat_mesh, Vector((sx, y_row, bp.CABIN_SEAT_DECK_Z)),
                collection, parent_socket,
            )
            instanced_seats.append(obj)

    # B. Row 11: Seamless Full-Width 5-Seat Rear Coach Bench (`Seat_RearBench_5`, ~700 tris)
    bm_rb = bmesh.new()
    uv_rb = bm_rb.loops.layers.uv.verify()
    by = bp.CABIN_REAR_BENCH_Y
    bz = bp.CABIN_SEAT_DECK_Z

    # Full-width continuous rear platform base SEALING the rear aisle end completely (ZERO black gap in m05_02!)
    _add_uv_box_world(
        bm_rb, uv_rb,
        center=Vector((0.0, by - 0.14, 0.5 * (1.365 + bz))),
        size=Vector((2.320, 0.720, bz - 1.365)),
        mat_idx=MAT_SEAT, u_range=(0.52, 0.92), v_range=(0.02, 0.98),
    )
    _add_uv_box_world(
        bm_rb, uv_rb,
        center=Vector((0.0, by + 0.215, bz + 0.004)),
        size=Vector((0.520, 0.036, 0.008)),
        mat_idx=MAT_SEAT, u_range=(0.955, 0.992),
    )
    plinth_f = m02.add_solid_box_beveled(
        bm_rb, center=Vector((0.0, by - 0.05, bz + 0.155)),
        size=Vector((2.260, 0.460, 0.310)), chamfer=0.0, mat_idx=MAT_VINYL,
    )
    _assign_uv_rect_to_faces(plinth_f, uv_rb, (0.0, 0.0, 0.02, 0.02))

    for i_s, bx in enumerate(bp.CABIN_REAR_BENCH_XS):
        arms = ()
        if i_s == 0:
            arms = (-1.0,)
        elif i_s == len(bp.CABIN_REAR_BENCH_XS) - 1:
            arms = (1.0,)
        _add_sculpted_coach_seat_unit(
            bm_rb, uv_rb, Vector((bx, by, bz)),
            width=0.440, include_armrests=arms, include_pedestal=False, include_grab_handle=False,
        )

    bench_obj = _finalize_m05_single(
        "Seat_RearBench_5", bm_rb, Vector((0.0, by, bz)),
        materials, collection, parent_socket,
        sharp_angle_deg=78.0, sharp_on_mat_seam=False,
        always_smooth_mats={MAT_SEAT, MAT_VINYL},
    )
    return instanced_seats, bench_obj


# ---------------------------------------------------------------------------
# Part 2: 14 Instanced Soft Sinusoidal Royal-Blue Curtains (`Proto_Curtain_L/R`)
# ---------------------------------------------------------------------------
def _build_curtain_prototype(mesh_name: str, side_sign: float, materials: list):
    """Build ONE watertight 56-tri soft sinusoidal tied-back royal-blue curtain mesh:
    3 billowing vertical drapery waves flared softly top & bottom, gracefully gathered
    at waist by a curved warm-gold woven tie-back cord, ZERO sharp edges on drapery!"""
    bm = bmesh.new()
    uv_c = bm.loops.layers.uv.verify()
    z_bot, z_top = bp.CABIN_CURTAIN_Z_RANGE
    z_mid = 0.5 * (z_bot + z_top)

    # 5 vertical stations -> 4 segments x 6-pt undulating pleated ring + 8 cap tris = 56 tris!
    stations = [
        (z_bot,         0.165, 0.032, 0.000),  # 0: softly flared billowing bottom hem
        (z_mid - 0.042, 0.062, 0.028, 0.006),  # 1: gathered waist lower cord edge
        (z_mid,         0.056, 0.031, 0.009),  # 2: curved tie-back waist cinch
        (z_mid + 0.042, 0.062, 0.028, 0.006),  # 3: gathered waist upper cord edge
        (z_top,         0.145, 0.028, 0.000),  # 4: pleated top curtain header
    ]
    inw = -side_sign

    secs = []
    for (zl, hy, depth, strap_proud) in stations:
        # Deep sinusoidal 3-pleat wave cross-section (soft billowing highlights under smooth shading!)
        ring = [
            Vector((inw * (depth * 1.05 + strap_proud), -hy,        zl)),  # 0: rear soft pleat crest
            Vector((inw * (depth * 0.14 + strap_proud), -hy * 0.42, zl)),  # 1: deep inner drapery trough
            Vector((inw * (depth * 1.15 + strap_proud),  0.0,       zl)),  # 2: center billowing crest
            Vector((inw * (depth * 0.14 + strap_proud),  hy * 0.42, zl)),  # 3: front drapery trough
            Vector((inw * (depth * 1.05 + strap_proud),  hy,        zl)),  # 4: front soft pleat crest
            Vector((-inw * 0.006,                        0.0,       zl)),  # 5: clean glass-side spine
        ]
        secs.append(ring)

    def curt_mat(si, pi):
        # Compact curved waist tie-back band (si == 1,2) in warm woven gold (`MAT_SEAT` gold band UV)!
        return MAT_SEAT if si in (1, 2) else MAT_CURTAIN

    faces = _add_loft_lean(bm, secs, MAT_CURTAIN, MAT_CURTAIN, curt_mat)
    for f in faces:
        if f.material_index == MAT_SEAT:
            for loop in f.loops:
                loop[uv_c].uv = (0.972, 0.50)  # subtle warm woven gold tie-back cord!
        else:
            for loop in f.loops:
                loop[uv_c].uv = (0.01, 0.01)

    return _build_mesh_datablock(
        mesh_name, bm, Vector((0.0, 0.0, 0.0)), materials,
        sharp_angle_deg=90.0, sharp_on_mat_seam=False,
        always_smooth_mats={MAT_CURTAIN, MAT_SEAT},
    )


def build_14_blue_curtains(materials: list, collection, parent_socket) -> list:
    me_l = _build_curtain_prototype("Proto_Curtain_L", -1.0, materials)
    me_r = _build_curtain_prototype("Proto_Curtain_R",  1.0, materials)

    curtains = []
    for idx, yc in enumerate(bp.CABIN_CURTAIN_YS, start=1):
        curtains.append(
            _spawn_m05_object(
                f"Cabin_Curtain_L{idx}", me_l, Vector((-bp.CABIN_CURTAIN_X_ABS, yc, 0.0)),
                collection, parent_socket,
            )
        )
        curtains.append(
            _spawn_m05_object(
                f"Cabin_Curtain_R{idx}", me_r, Vector(( bp.CABIN_CURTAIN_X_ABS, yc, 0.0)),
                collection, parent_socket,
            )
        )
    return curtains


# ---------------------------------------------------------------------------
# Part 3: Cabin Floor, Raised Seat Decks, Blue LED Strips, Side/Rear Walls
#         & Right Front Modesty Glass Partition (`Cabin_Shell_Interior`)
# ---------------------------------------------------------------------------
def build_cabin_shell_interior(materials: list, collection, parent_socket):
    bm = bmesh.new()
    uv_sh = bm.loops.layers.uv.verify()

    y_front = bp.COCKPIT_PARTITION_Y - 0.02  # ~3.77m (joins M04 aisle steps seamlessly!)
    y_rear_aisle = -4.92                     # ends cleanly at Row 11 bench plinth
    y_rear_deck = -5.66
    y_mid_aisle = 0.5 * (y_front + y_rear_aisle)
    l_aisle = y_front - y_rear_aisle
    y_mid_deck = 0.5 * (y_front + y_rear_deck)
    l_deck = y_front - y_rear_deck

    # 1. Center Aisle Floor (Z = 1.380m, tiled into 3 clean [0.02..0.98] UV tiles -> ZERO EXTEND-clamp streaks!)
    n_fl_tiles = 3
    dy_a = l_aisle / float(n_fl_tiles)
    for ti_f in range(n_fl_tiles):
        ya_c = y_rear_aisle + (ti_f + 0.5) * dy_a
        _add_uv_box_world(
            bm, uv_sh,
            center=Vector((0.0, ya_c, bp.PASSENGER_FLOOR_Z - 0.012)),
            size=Vector((2.0 * bp.CABIN_AISLE_HALF_W + 0.02, dy_a, 0.024)),
            mat_idx=MAT_SEAT, u_range=(0.52, 0.92), v_range=(0.02, 0.98),
        )

    # 2. Left & Right Raised Seat Decks (Z = 1.440m) + Yellow Step Nosing + Glowing Blue LED Aisle Strips!
    dy_d = l_deck / float(n_fl_tiles)
    for sgn in (-1.0, 1.0):
        x_in = bp.CABIN_AISLE_HALF_W
        x_out = 1.195
        w_dk = x_out - x_in
        xc_dk = sgn * 0.5 * (x_in + x_out)
        for ti_f in range(n_fl_tiles):
            yd_c = y_rear_deck + (ti_f + 0.5) * dy_d
            _add_uv_box_world(
                bm, uv_sh,
                center=Vector((xc_dk, yd_c, 0.5 * (1.356 + bp.CABIN_SEAT_DECK_Z))),
                size=Vector((w_dk, dy_d, bp.CABIN_SEAT_DECK_Z - 1.356)),
                mat_idx=MAT_SEAT, u_range=(0.52, 0.92), v_range=(0.02, 0.98),
            )
        # Anti-slip safety-yellow edge nosing along inner lip of seat deck
        _add_uv_box_world(
            bm, uv_sh,
            center=Vector((sgn * (x_in + 0.018), y_mid_aisle, bp.CABIN_SEAT_DECK_Z + 0.004)),
            size=Vector((0.036, l_aisle, 0.008)),
            mat_idx=MAT_SEAT, u_range=(0.955, 0.992),
        )
        # Glowing cyan-blue LED strip running along vertical riser of aisle walkway!
        led_f = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * (x_in - 0.005), y_mid_aisle, 1.412)),
            size=Vector((0.010, l_aisle - 0.08, 0.016)), chamfer=0.0, mat_idx=MAT_LED_BLUE,
        )
        _assign_uv_rect_to_faces(led_f, uv_sh, BLUE_LED_UV)

        # 3. Lower Suede Interior Side Wall Trim (Z = 1.44 .. 1.855) & Dark Rounded Window Sill Rail
        w_low_f = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * 1.196, y_mid_deck, 1.648)),
            size=Vector((0.026, l_deck, 0.415)), chamfer=0.0, mat_idx=MAT_SUEDE,
        )
        _assign_uv_rect_to_faces(w_low_f, uv_sh, (0.0, 0.0, 0.02, 0.02))
        sill_f = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * 1.184, y_mid_deck, 1.856)),
            size=Vector((0.048, l_deck, 0.022)), chamfer=0.0, mat_idx=MAT_VINYL,
        )
        _assign_uv_rect_to_faces(sill_f, uv_sh, (0.0, 0.0, 0.02, 0.02))

        # 4. Slim Interior Suede Window Pillar Trims at the 6 Window Mullions (strictly inside 2.74m tumblehome!)
        for ym in (2.70, 1.30, -0.10, -1.50, -2.90, -4.30):
            pf = m02.add_solid_box_beveled(
                bm, center=Vector((sgn * 1.166, ym, 2.295)),
                size=Vector((0.022, 0.044, 0.860)), chamfer=0.0, mat_idx=MAT_SUEDE,
            )
            _assign_uv_rect_to_faces(pf, uv_sh, (0.0, 0.0, 0.02, 0.02))

    # 5. Rear Interior Bulkhead Wall Surrounding Rear Window + Rear Parcel Shelf Behind Row 11
    #    Curved safely inside eval_rear_xy(u, z) + 0.065m (ZERO rear exterior clipping!)
    #    A. Lower rear bulkhead (Z = 1.44 .. 2.21, full cabin width)
    rb_o, rb_i = [], []
    for zr in (1.440, 2.215):
        ro, ri = [], []
        for xr in (-1.16, -0.78, 0.0, 0.78, 1.16):
            yr = max(-5.90, eval_inner_rear_y(xr, zr, clearance=0.070))
            ro.append(Vector((xr, yr + 0.026, zr)))
            ri.append(Vector((xr, yr,         zr)))
        rb_o.append(ro)
        rb_i.append(ri)
    rf_lo = m02.add_curved_solid_sheet(bm, rb_o, rb_i, MAT_SUEDE, MAT_VINYL, MAT_SUEDE)
    _assign_uv_rect_to_faces(rf_lo, uv_sh, (0.0, 0.0, 0.02, 0.02))

    #    B. Left & Right Rear D-Pillar Suede Cheeks framing rear window (|X| in [0.76..1.14], Z = 2.21..2.86)
    for sgn in (-1.0, 1.0):
        dp_o, dp_i = [], []
        for zr in (2.215, 2.860):
            ro, ri = [], []
            x_pair = (0.76 * sgn, 1.13 * sgn) if sgn > 0 else (-1.13, -0.76)
            for xr in x_pair:
                yr = max(-5.88, eval_inner_rear_y(xr, zr, clearance=0.070))
                ro.append(Vector((xr, yr + 0.028, zr)))
                ri.append(Vector((xr, yr,         zr)))
            dp_o.append(ro)
            dp_i.append(ri)
        rf_dp = m02.add_curved_solid_sheet(bm, dp_o, dp_i, MAT_SUEDE, MAT_VINYL, MAT_SUEDE)
        _assign_uv_rect_to_faces(rf_dp, uv_sh, (0.0, 0.0, 0.02, 0.02))

    #    C. Rear Window Upper Suede Header (Z = 2.84 .. 3.08) + Dark Rear Parcel Shelf (Z = 2.02)
    rh_o, rh_i = [], []
    for zr in (2.845, 3.065):
        ro, ri = [], []
        for xr in (-0.98, -0.48, 0.0, 0.48, 0.98):
            yr = max(-5.84, eval_inner_rear_y(xr, min(3.05, zr), clearance=0.085))
            ro.append(Vector((xr, yr + 0.026, zr)))
            ri.append(Vector((xr, yr,         zr)))
        rh_o.append(ro)
        rh_i.append(ri)
    rf_hi = m02.add_curved_solid_sheet(bm, rh_o, rh_i, MAT_SUEDE, MAT_VINYL, MAT_SUEDE)
    _assign_uv_rect_to_faces(rf_hi, uv_sh, (0.0, 0.0, 0.02, 0.02))

    shelf_f = m02.add_solid_box_beveled(
        bm, center=Vector((0.0, -5.660, 2.185)), size=Vector((2.140, 0.340, 0.032)),
        chamfer=0.0, mat_idx=MAT_VINYL,
    )
    _assign_uv_rect_to_faces(shelf_f, uv_sh, (0.0, 0.0, 0.02, 0.02))

    # 6. Right Front Modesty Partition Behind Stepwell (Y = COCKPIT_PARTITION_Y = 3.790, X in [0.36..1.14])
    #    Mirrors M04 driver rear partition cleanly with suede lower panel + clear safety glass + curved chrome rail!
    py = bp.COCKPIT_PARTITION_Y
    rp_lo = m02.add_solid_box_beveled(
        bm, center=Vector((0.750, py, 1.560)), size=Vector((0.780, 0.032, 0.400)),
        chamfer=0.0, mat_idx=MAT_SUEDE,
    )
    rp_gl = m02.add_solid_box_beveled(
        bm, center=Vector((0.750, py, 1.970)), size=Vector((0.720, 0.010, 0.380)),
        chamfer=0.0, mat_idx=MAT_WS_GLASS,
    )
    _assign_uv_rect_to_faces(rp_lo + rp_gl, uv_sh, (0.0, 0.0, 0.02, 0.02))
    r_rail = [
        Vector((0.365, py, 1.380)),
        Vector((0.365, py, 2.155)),
        Vector((0.415, py, 2.195)),
        Vector((1.088, py, 2.195)),
        Vector((1.138, py, 2.155)),
        Vector((1.138, py, 1.740)),
    ]
    m03.add_swept_aero_tube(bm, r_rail, rx=0.014, rz=0.014, n_seg=6, mat_idx=MAT_CHROME)
    m03.add_swept_aero_tube(
        bm, [Vector((0.365, py, 1.760)), Vector((1.140, py, 1.760))],
        rx=0.013, rz=0.013, n_seg=6, mat_idx=MAT_CHROME,
    )

    for f in bm.faces:
        if f.material_index not in (MAT_SEAT, MAT_LED_BLUE):
            for loop in f.loops:
                loop[uv_sh].uv = (0.01, 0.01)

    return _finalize_m05_single(
        "Cabin_Shell_Interior", bm, Vector((0.0, 0.0, 0.0)),
        materials, collection, parent_socket, sharp_angle_deg=44.0,
    )


# ---------------------------------------------------------------------------
# Part 4: Sculpted Curved Overhead Luggage Racks w/ Dual Warm+Blue LED Strips
#         & 20 Passenger AC Service Pods (`Cabin_Overhead_Racks`)
# ---------------------------------------------------------------------------
def build_cabin_overhead_racks(materials: list, collection, parent_socket):
    bm = bmesh.new()
    uv_rk = bm.loops.layers.uv.verify()

    y0, y1 = bp.CABIN_RACK_Y_RANGE  # (-5.50 .. +3.74)
    y_stations = [y0, y1]

    for sgn in (-1.0, 1.0):
        # 1. Continuous Lofted Sculpted Overhead Luggage Tray (8-pt ergonomic profile, suede + dark grab lip)
        #    X from outer cantrail (1.145m) sweeping smoothly inward to rounded grab lip (0.485m), Z in [2.66..2.85].
        #    Note: stays cleanly below exterior roof cantrail (at |X|=1.145, outer roof Z >= 2.94m -> >=12cm clearance!).
        prof_xz = [
            (1.145, 2.742),  # 0: outer bottom corner above window header
            (0.920, 2.695),  # 1: sloped AC diffuser belly
            (0.620, 2.668),  # 2: inner curved underside
            (0.492, 2.688),  # 3: rounded grab-rail lip lower
            (0.478, 2.742),  # 4: rounded grab-rail lip outer crest
            (0.515, 2.785),  # 5: raised luggage retainer rim top
            (0.660, 2.735),  # 6: recessed luggage tray floor
            (1.145, 2.815),  # 7: outer upper tray back
        ]
        rack_secs = []
        for y in y_stations:
            # Slight graceful front/rear end taper (5cm inward tuck at ends)
            end_t = 0.025 if (y <= y0 + 0.01 or y >= y1 - 0.01) else 0.0
            ring = [Vector((sgn * (px - end_t if pi in (0, 7) else px), y, pz)) for pi, (px, pz) in enumerate(prof_xz)]
            if sgn < 0.0:
                ring.reverse()
            rack_secs.append(ring)

        def rk_mat(si, pi):
            # Inner rounded handrail lip -> dark charcoal vinyl; tray body -> light suede grey!
            lip_idxs = (3, 4) if sgn > 0.0 else (2, 3)
            return MAT_VINYL if pi in lip_idxs else MAT_SUEDE

        rf = m04.add_lofted_closed_solid(bm, rack_secs, MAT_SUEDE, MAT_SUEDE, MAT_SUEDE, face_mat_fn=rk_mat)
        _assign_uv_rect_to_faces(rf, uv_rk, (0.0, 0.0, 0.02, 0.02))

        # 2. Dual Continuous Glowing Accent LED Strips along Rack Inner Edge (Blue Lower + Warm Amber Upper!)
        y_mid = 0.5 * (y0 + y1)
        l_rk = (y1 - y0) - 0.14
        f_blue = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * 0.472, y_mid, 2.712)),
            size=Vector((0.012, l_rk, 0.014)), chamfer=0.0, mat_idx=MAT_LED_BLUE,
        )
        _assign_uv_rect_to_faces(f_blue, uv_rk, BLUE_LED_UV)

        f_warm = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * 0.512, y_mid, 2.794)),
            size=Vector((0.016, l_rk, 0.014)), chamfer=0.0, mat_idx=MAT_LED_WARM,
        )
        _assign_uv_rect_to_faces(f_warm, uv_rk, (0.0, 0.0, 0.02, 0.02))

        # 3. Seamless Flush Under-Rack AC Diffuser Channel + 10 Compact Round AC Nozzles & Continuous Reading Light Strip!
        #    (Replaces clunky protruding black bricks with smooth integrated coach service strip!)
        f_ch = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * 0.805, y_mid, 2.681)),
            size=Vector((0.155, l_rk, 0.012)), chamfer=0.0, mat_idx=MAT_VINYL,
        )
        f_rstrip = m02.add_solid_box_beveled(
            bm, center=Vector((sgn * 0.748, y_mid, 2.674)),
            size=Vector((0.014, l_rk - 0.16, 0.006)), chamfer=0.0, mat_idx=MAT_LED_WHT,
        )
        _assign_uv_rect_to_faces(f_ch + f_rstrip, uv_rk, (0.0, 0.0, 0.02, 0.02))
        for r in range(bp.CABIN_ROW_COUNT_2X2):
            yp = bp.CABIN_ROW1_Y - r * bp.CABIN_ROW_PITCH - 0.06
            # Lean 5-sided smooth flush round AC nozzle ring (16 tris each, smooth round look!)
            rn_top = [
                bm.verts.new(Vector((sgn * 0.825 + 0.026 * math.cos(2 * math.pi * k / 5),
                                     yp + 0.026 * math.sin(2 * math.pi * k / 5), 2.680)))
                for k in range(5)
            ]
            rn_bot = [
                bm.verts.new(Vector((sgn * 0.825 + 0.021 * math.cos(2 * math.pi * k / 5),
                                     yp + 0.021 * math.sin(2 * math.pi * k / 5), 2.668)))
                for k in range(5)
            ]
            nf_list = []
            for k in range(5):
                nk = (k + 1) % 5
                f = bm.faces.new((rn_top[k], rn_top[nk], rn_bot[nk], rn_bot[k]))
                f.material_index = MAT_SUEDE
                f.smooth = True
                nf_list.append(f)
            for (ring_c, mat_c, rev_c) in ((rn_top, MAT_SUEDE, False), (rn_bot, MAT_TRIM, True)):
                p1 = (ring_c[0], ring_c[1], ring_c[2], ring_c[3])
                p2 = (ring_c[0], ring_c[3], ring_c[4])
                for vp in (p1, p2):
                    fc = bm.faces.new(tuple(reversed(vp)) if rev_c else vp)
                    fc.material_index = mat_c
                    fc.smooth = True
                    nf_list.append(fc)
            m02._ensure_island_outward(bm, nf_list)
            _assign_uv_rect_to_faces(nf_list, uv_rk, (0.0, 0.0, 0.02, 0.02))

        # 4. 3 Sleek Curved Satin-Aluminum Support Brackets Arching Smoothly Into Vaulted Ceiling!
        for yh in (2.80, -0.50, -3.80):
            z_ceil = eval_cabin_ceiling_z(0.560, yh)
            zm = 0.5 * (2.775 + z_ceil)
            m03.add_swept_aero_tube(
                bm,
                [
                    Vector((sgn * 0.518, yh, 2.772)),
                    Vector((sgn * 0.502, yh, zm)),
                    Vector((sgn * 0.558, yh, z_ceil + 0.010)),
                ],
                rx=0.009, rz=0.014, n_seg=6, mat_idx=MAT_SUEDE,
            )

    for f in bm.faces:
        if f.material_index != MAT_LED_BLUE:
            for loop in f.loops:
                loop[uv_rk].uv = (0.01, 0.01)

    return _finalize_m05_single(
        "Cabin_Overhead_Racks", bm, Vector((0.0, 0.0, 0.0)),
        materials, collection, parent_socket, sharp_angle_deg=44.0,
    )


# ---------------------------------------------------------------------------
# Part 5: Vaulted S-Step Inner Ceiling + Central LED Spine (`Cabin_Ceiling_LED`),
#         2 Roof Emergency Hatches & 24" Front Overhead TV (`Cabin_Overhead_TV`)
# ---------------------------------------------------------------------------
def build_ceiling_hatches_and_tv(materials: list, collection, parent_socket) -> list:
    objs = []

    # A. Vaulted S-Step Inner Ceiling + Central Luminous LED Spine (`Cabin_Ceiling_LED`)
    bm_c = bmesh.new()
    uv_c = bm_c.loops.layers.uv.verify()

    y_cl = [-5.56, -2.70, -1.20, -0.30, 1.20, 2.60, 3.76]
    x_cl = [-1.08, -0.78, -0.38, 0.0, 0.38, 0.78, 1.08]
    c_in, c_out = [], []
    for y in y_cl:
        ri, ro = [], []
        for x in x_cl:
            zc = eval_cabin_ceiling_z(abs(x), y)
            ri.append(Vector((x, y, zc)))
            ro.append(Vector((x, y, zc + 0.022)))
        c_in.append(ri)
        c_out.append(ro)
    cf = m02.add_curved_solid_sheet(bm_c, c_out, c_in, MAT_SUEDE, MAT_SUEDE, MAT_SUEDE)
    _assign_uv_rect_to_faces(cf, uv_c, (0.0, 0.0, 0.02, 0.02))

    # Central Luminous Spine Segments (skipping cleanly around Roof_Hatch_Front Y=1.20 & Roof_Hatch_Rear Y=-2.70!)
    spine_spans = (
        (-5.38, -3.12),   # Rear spine segment behind rear hatch
        (-2.28, -1.20),   # Mid-rear low-roof segment
        (-1.20, -0.28),   # S-step transition segment!
        (-0.28,  0.78),   # Mid-front high-roof segment
        ( 1.62,  3.48),   # Front high-roof segment up to TV!
    )
    for (ya, yb) in spine_spans:
        ys_seg = [ya, 0.5 * (ya + yb), yb] if (ya <= -0.30 and yb >= -1.15 and ya > -1.30) else [ya, yb]
        # Frosted white central light housing w/ glowing warm-amber beveled side coves!
        w_secs = []
        for yv in ys_seg:
            zc = eval_cabin_ceiling_z(0.0, yv)
            w_secs.append([
                Vector((-0.185, yv, zc + 0.004)),
                Vector(( 0.185, yv, zc + 0.004)),
                Vector(( 0.130, yv, zc - 0.034)),
                Vector((-0.130, yv, zc - 0.034)),
            ])
        wf = m04.add_lofted_closed_solid(
            bm_c, w_secs, MAT_SUEDE, MAT_SUEDE, MAT_SUEDE,
            face_mat_fn=lambda si, pi: MAT_LED_WHT if pi == 2 else (MAT_LED_WARM if pi in (1, 3) else MAT_SUEDE),
        )
        _assign_uv_rect_to_faces(wf, uv_c, (0.0, 0.0, 0.02, 0.02))

        # Twin Crisp Cyan-Blue Accent Trim Rails Flanking the Glowing Central Spine!
        for sgn in (-1.0, 1.0):
            blue_secs = []
            for yv in ys_seg:
                zc = eval_cabin_ceiling_z(0.21, yv)
                blue_secs.append([
                    Vector((sgn * 0.200, yv, zc - 0.002)),
                    Vector((sgn * 0.226, yv, zc - 0.002)),
                    Vector((sgn * 0.226, yv, zc - 0.018)),
                    Vector((sgn * 0.200, yv, zc - 0.018)),
                ])
                if sgn < 0.0:
                    blue_secs[-1].reverse()
            f_bs = m04.add_lofted_closed_solid(bm_c, blue_secs, MAT_LED_BLUE)
            _assign_uv_rect_to_faces(f_bs, uv_c, BLUE_LED_UV)

    for f in bm_c.faces:
        if f.material_index != MAT_LED_BLUE:
            for loop in f.loops:
                loop[uv_c].uv = (0.01, 0.01)

    objs.append(
        _finalize_m05_single(
            "Cabin_Ceiling_LED", bm_c, Vector((0.0, 0.0, 0.0)),
            materials, collection, parent_socket, sharp_angle_deg=44.0,
        )
    )

    # B. Two Sleek Flush-Recessed Ceiling-Colored Roof Emergency Hatches (`Roof_Hatch_Front/Rear`)
    #    ZERO protruding black box! Thin suede ceiling frame flush at zc w/ soft recessed luminous skylight inset!
    for (h_name, yh) in (("Roof_Hatch_Front", bp.CABIN_HATCH_FRONT_Y), ("Roof_Hatch_Rear", bp.CABIN_HATCH_REAR_Y)):
        bm_h = bmesh.new()
        uv_h = bm_h.loops.layers.uv.verify()
        zc = eval_cabin_ceiling_z(0.0, yh)
        piv = Vector((0.0, yh, zc))
        # Outer thin ceiling-matched suede trim collar sitting flush at ceiling plane (only 6mm proud!)
        f_rim = m03.add_compact_beveled_box(
            bm_h, piv + Vector((0.0, 0.0, 0.008)),
            Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
            sx=0.580, sy=0.500, sz=0.024, chamfer=0.008, mat_idx=MAT_SUEDE,
        )
        # Subtle recessed bright skylight groove glow ring tucked flush inside suede collar!
        f_glow = m02.add_solid_box_beveled(
            bm_h, center=piv + Vector((0.0, 0.0, -0.004)),
            size=Vector((0.500, 0.420, 0.008)), chamfer=0.0, mat_idx=MAT_LED_WHT,
        )
        # Inner clean flush suede emergency hatch panel resting cleanly inside glowing recess groove!
        f_lid = m03.add_compact_beveled_box(
            bm_h, piv + Vector((0.0, 0.0, -0.006)),
            Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0)),
            sx=0.455, sy=0.375, sz=0.014, chamfer=0.005, mat_idx=MAT_SUEDE,
        )
        _assign_uv_rect_to_faces(f_rim + f_glow + f_lid, uv_h, (0.0, 0.0, 0.02, 0.02))
        objs.append(
            _finalize_m05_single(h_name, bm_h, piv, materials, collection, parent_socket)
        )

    # C. Front Overhead 24-Inch Passenger LCD TV (`Cabin_Overhead_TV` w/ Pure-NumPy `VIETBUS EXPRESS` Display!)
    bm_tv = bmesh.new()
    uv_tv = bm_tv.loops.layers.uv.verify()
    tv_piv = Vector(bp.CABIN_TV_POS)
    # Tilted gently -7 deg down toward passengers (normal faces -Y slightly downward!)
    tv_rot = Matrix.Rotation(math.radians(7.0), 3, "X")
    tv_x = Vector((1.0, 0.0, 0.0))
    tv_n = (tv_rot @ Vector((0.0, -1.0, 0.0))).normalized()
    tv_z = (tv_rot @ Vector((0.0, 0.0, 1.0))).normalized()

    # Slim rounded glossy black monitor housing (0.60m x 0.34m x 0.036m)
    m03.add_compact_beveled_box(
        bm_tv, tv_piv, tv_x, tv_n, tv_z,
        sx=0.600, sy=0.036, sz=0.336, chamfer=0.012, mat_idx=MAT_TRIM,
    )
    # Crisp luminous 24" display panel facing passengers (-Y) mapped to `VIETBUS EXPRESS`!
    m04.add_uv_textured_panel(
        bm_tv, uv_tv,
        center=tv_piv + tv_n * 0.019,
        x_ax=tv_x, n_out=tv_n, z_up=tv_z,
        w=0.552, h=0.292, thick=0.004,
        uv_rect=TV_SCREEN_UV, mat_front=MAT_LED_BLUE, mat_body=MAT_TRIM,
    )
    # Twin brushed-chrome suspension hanger rods cleanly anchoring TV to front vaulted ceiling!
    z_tv_ceil = eval_cabin_ceiling_z(0.16, tv_piv.y)
    for sx_r in (-0.165, 0.165):
        m03.add_swept_aero_tube(
            bm_tv,
            [
                Vector((sx_r, tv_piv.y, tv_piv.z + 0.155)),
                Vector((sx_r, tv_piv.y, z_tv_ceil + 0.015)),
            ],
            rx=0.010, rz=0.010, n_seg=8, mat_idx=MAT_CHROME,
        )
    # Small speaker/status bar accent below TV bezel
    m02.add_solid_box_beveled(
        bm_tv, center=tv_piv - tv_z * 0.160 + tv_n * 0.012,
        size=Vector((0.180, 0.010, 0.012)), chamfer=0.0, mat_idx=MAT_SUEDE,
    )

    for f in bm_tv.faces:
        if f.material_index != MAT_LED_BLUE:
            for loop in f.loops:
                loop[uv_tv].uv = (0.01, 0.01)

    objs.append(
        _finalize_m05_single("Cabin_Overhead_TV", bm_tv, tv_piv, materials, collection, parent_socket)
    )
    return objs


# ---------------------------------------------------------------------------
# Comprehensive Module 5 + Full-Vehicle M01..M05 QA Audit (Hard Mobile Caps!)
# ---------------------------------------------------------------------------
def audit_module5(
    m1_objs: list,
    m2_objs: list,
    m3_objs: list,
    m4_objs: list,
    m5_mesh_objs: list,
    instanced_seats: list,
    instanced_curtains: list,
) -> dict:
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def scan_group(objs: list) -> dict:
        per_obj = {}
        tot_tris = tot_ngons = tot_nm = tot_inv = 0
        unapplied = []
        mats = set()
        for obj in objs:
            if obj.type != "MESH":
                continue
            if any(abs(s - 1.0) > 1e-4 for s in obj.scale):
                unapplied.append((obj.name, tuple(round(s, 4) for s in obj.scale)))
            for m in obj.data.materials:
                if m is not None:
                    mats.add(m.name)
            ev = obj.evaluated_get(depsgraph)
            me = ev.to_mesh()
            tris = sum(len(p.vertices) - 2 for p in me.polygons)
            ngons = sum(1 for p in me.polygons if len(p.vertices) > 4)
            bm = bmesh.new()
            bm.from_mesh(me)
            nm = sum(1 for e in bm.edges if not e.is_manifold)
            inv = 0
            visited = set()
            for f in bm.faces:
                if f in visited:
                    continue
                comp, stack = [], [f]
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
    r4 = scan_group(m4_objs)
    r5 = scan_group(m5_mesh_objs)
    all_mats = sorted(r1["materials"] | r2["materials"] | r3["materials"] | r4["materials"] | r5["materials"])
    tot_all = r1["tris"] + r2["tris"] + r3["tris"] + r4["tris"] + r5["tris"]

    unique_seat_meshes = len({o.data for o in instanced_seats})
    unique_curtain_meshes = len({o.data for o in instanced_curtains})
    unique_m5_meshes = len({o.data for o in m5_mesh_objs})

    # ZERO EXTERIOR CLIPPING CHECK across ALL vertices of ALL M05 objects (seats, curtains, racks, ceiling, walls!)
    clipping_violations = []
    for obj in m5_mesh_objs:
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        mw = obj.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            if w.z < 1.350:
                clipping_violations.append((obj.name, "Z_LUGGAGE_HIT", tuple(round(c, 3) for c in w)))
                break
            if w.y > 3.850:
                clipping_violations.append((obj.name, "Y_COCKPIT_HIT", tuple(round(c, 3) for c in w)))
                break
            if w.z <= 2.740:
                max_x = m02.flank_half_width(w.z) - 0.020
                if abs(w.x) > max_x:
                    clipping_violations.append((obj.name, "X_FLANK_OUT", tuple(round(c, 3) for c in w), round(max_x, 3)))
                    break
            else:
                max_z = eval_outer_roof_z(abs(w.x), w.y) - 0.025
                if w.z > max_z:
                    clipping_violations.append((obj.name, "Z_ROOF_OUT", tuple(round(c, 3) for c in w), round(max_z, 3)))
                    break
            if w.y < -5.20:
                min_y = eval_inner_rear_y(w.x, min(3.15, w.z), clearance=0.025)
                if w.y < min_y:
                    clipping_violations.append((obj.name, "Y_REAR_OUT", tuple(round(c, 3) for c in w), round(min_y, 3)))
                    break
        ev.to_mesh_clear()

    # Verify M04 Anchor_CockpitEye & mat_glass_tinted Alpha == 0.50
    eye_emp = bpy.data.objects["Anchor_CockpitEye"]
    eye_drift = (eye_emp.location - Vector(bp.ANCHOR_COCKPIT_EYE)).length
    mat_gt = bpy.data.materials["mat_glass_tinted"]
    bsdf_gt = next((n for n in mat_gt.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    gt_alpha = bsdf_gt.inputs["Alpha"].default_value

    seat_tris_total = sum(r5["per_object"][o.name]["tris"] for o in instanced_seats)
    curt_tris_total = sum(r5["per_object"][o.name]["tris"] for o in instanced_curtains)
    single_seat_tris = r5["per_object"][instanced_seats[0].name]["tris"]
    single_curt_tris = r5["per_object"][instanced_curtains[0].name]["tris"]

    print("=" * 86)
    print("BLUESKY_45 MODULE 5 (REV 2 PLUSH 45-SEAT PASSENGER CABIN) QA AUDIT (M01..M05)")
    print("=" * 86)
    print(f"  40x Instanced 2+2 Seats      : {seat_tris_total:5d} tris ({single_seat_tris} tris/seat, unique_meshes={unique_seat_meshes})")
    print(f"  Seat_RearBench_5             : {r5['per_object']['Seat_RearBench_5']['tris']:5d} tris")
    print(f"  14x Instanced Blue Curtains  : {curt_tris_total:5d} tris ({single_curt_tris} tris/curtain, unique_meshes={unique_curtain_meshes})")
    for kname in (
        "Cabin_Shell_Interior", "Cabin_Overhead_Racks", "Cabin_Ceiling_LED",
        "Roof_Hatch_Front", "Roof_Hatch_Rear", "Cabin_Overhead_TV",
    ):
        inf = r5["per_object"][kname]
        print(f"  {kname:28s} : {inf['tris']:5d} tris | ng={inf['ngons']} nm={inf['non_manifold']} inv={inf['inverted']}")
    print("-" * 86)
    print(f"  M01 CHASSIS & WHEELS         : {r1['tris']:6d} tris (preserved untouched)")
    print(f"  M02 EXTERIOR SHELL           : {r2['tris']:6d} tris (mat_glass_tinted Alpha={gt_alpha:.2f})")
    print(f"  M03 EXTERIOR DETAILS         : {r3['tris']:6d} tris (preserved untouched)")
    print(f"  M04 COCKPIT & DASH           : {r4['tris']:6d} tris (Anchor_CockpitEye drift={eye_drift:.6f}m)")
    print(f"  M05 PASSENGER CABIN (TOTAL)  : {r5['tris']:6d} tris (target 10500-11600, hard <= {bp.M05_HARD_TRIS_CAP})")
    print(f"  TOTAL FULL BUS (M01..M05)    : {tot_all:6d} tris (HARD CAP <= {bp.M01_TO_M05_HARD_TRIS_CAP}, mobile < 50000!)")
    print(f"  M05 UNIQUE MESH DATA-BLOCKS  : {unique_m5_meshes:6d} (40 seats -> {unique_seat_meshes}, 14 curtains -> {unique_curtain_meshes})")
    print(f"  TOTAL SCENE MATERIALS ({len(all_mats):2d})   : {all_mats} (limit <= 24)")
    print(f"  M05 N-GONS / NM / INV        : {r5['ngons']} / {r5['non_manifold']} / {r5['inverted']}")
    print(f"  M05 EXTERIOR CLIPPING        : {clipping_violations}")
    print("=" * 86)

    assert len(instanced_seats) == 40, f"Expected 40 instanced 2+2 seats, got {len(instanced_seats)}"
    assert unique_seat_meshes == 1, f"FAIL: 40 seats must share 1 unique mesh data-block, got {unique_seat_meshes}"
    assert len(instanced_curtains) == 14, f"Expected 14 curtains, got {len(instanced_curtains)}"
    assert unique_curtain_meshes <= 2, f"FAIL: 14 curtains must share <= 2 meshes, got {unique_curtain_meshes}"
    assert r1["tris"] == 7870, f"FAIL: M01 altered ({r1['tris']} != 7870)!"
    assert r2["tris"] <= 15800, f"FAIL: M02 tris {r2['tris']} > 15800!"
    assert r3["tris"] <= 6800, f"FAIL: M03 tris {r3['tris']} > 6800!"
    assert (r1["tris"] + r2["tris"] + r3["tris"]) <= 30500, (
        f"FAIL: M01+M02+M03 tris {r1['tris']+r2['tris']+r3['tris']} > 30500!"
    )
    assert r4["tris"] == 7782, f"FAIL: M04 altered ({r4['tris']} != 7782)!"
    assert eye_drift < 1e-5, f"FAIL: Anchor_CockpitEye altered (drift={eye_drift})"
    assert abs(gt_alpha - bp.GLASS_TINTED_ALPHA_M05) < 1e-4, (
        f"FAIL: mat_glass_tinted Alpha={gt_alpha} != {bp.GLASS_TINTED_ALPHA_M05}"
    )
    assert bp.M05_TARGET_TRIS_MIN <= r5["tris"] <= bp.M05_HARD_TRIS_CAP, (
        f"FAIL: M05 tris {r5['tris']} outside [{bp.M05_TARGET_TRIS_MIN}..{bp.M05_HARD_TRIS_CAP}]!"
    )
    assert tot_all <= bp.M01_TO_M05_HARD_TRIS_CAP, f"FAIL: Total bus tris {tot_all} > {bp.M01_TO_M05_HARD_TRIS_CAP}!"
    assert len(all_mats) <= bp.M01_TO_M05_MAX_MATERIALS, f"FAIL: Total materials {len(all_mats)} > {bp.M01_TO_M05_MAX_MATERIALS}!"
    assert r5["ngons"] == 0 and r5["non_manifold"] == 0 and r5["inverted"] == 0, "FAIL: M05 mesh topology!"
    assert not r5["unapplied_scale"], f"FAIL: Unapplied scale: {r5['unapplied_scale']}"
    assert not clipping_violations, f"FAIL: M05 exterior clipping detected: {clipping_violations}"

    return {
        "m1_tris": r1["tris"], "m2_tris": r2["tris"], "m3_tris": r3["tris"],
        "m4_tris": r4["tris"], "m5_tris": r5["tris"], "total_tris": tot_all,
        "unique_seat_meshes": unique_seat_meshes, "unique_curtain_meshes": unique_curtain_meshes,
        "unique_m5_meshes": unique_m5_meshes, "all_materials": all_mats,
        "single_seat_tris": single_seat_tris, "single_curt_tris": single_curt_tris,
    }


# ---------------------------------------------------------------------------
# Cycles QA Render Suite (6x 1280x720, Bright Interior LEDs & Exterior See-Through)
# ---------------------------------------------------------------------------
def _render_m05_wireframe_cabin(cam_obj, m5_meshes: list, out_path: str) -> None:
    scene = bpy.context.scene
    mat_clay = m02._make_pbr_material("mat_qa_clay5", "#CFD5DE", 0.0, 0.78, 0.16)
    mat_wire = m02._make_pbr_material("mat_qa_wire5", "#0A0C10", 0.0, 1.00, 0.00)

    # Because 40 seats share 1 mesh data-block & 14 curtains share 2, save/override per UNIQUE mesh!
    uniq_meshes = list({o.data for o in m5_meshes})
    saved_me = []
    for me in uniq_meshes:
        orig_mats = list(me.materials)
        orig_pmats = [p.material_index for p in me.polygons]
        saved_me.append((me, orig_mats, orig_pmats))
        me.materials.clear()
        me.materials.append(mat_clay)
        me.materials.append(mat_wire)
        for p in me.polygons:
            p.material_index = 0

    for obj in m5_meshes:
        wf = obj.modifiers.new(name="_QA_Wireframe5", type="WIREFRAME")
        wf.thickness = 0.0022
        wf.use_replace = False
        wf.use_even_offset = True
        wf.material_offset = 1

    cam_obj.data.type = "PERSP"
    cam_obj.data.sensor_fit = "AUTO"
    cam_obj.data.lens = 19.0
    m02._aim_camera(cam_obj, (0.00, -4.65, 2.38), (0.00, 2.20, 2.05))
    bpy.context.view_layer.update()
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)

    for obj in m5_meshes:
        wf = obj.modifiers.get("_QA_Wireframe5")
        if wf is not None:
            obj.modifiers.remove(wf)
    for me, orig_mats, orig_pmats in saved_me:
        me.materials.clear()
        for m in orig_mats:
            me.materials.append(m)
        for p, mi in zip(me.polygons, orig_pmats):
            p.material_index = mi
    bpy.data.materials.remove(mat_clay)
    bpy.data.materials.remove(mat_wire)


def render_m05_qa_suite(m5_meshes: list, only_shots: tuple = None) -> list:
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = m02._setup_qa_studio()
    scene = bpy.context.scene
    outputs = []

    # Bright natural studio daylight sky so interior & exterior see-through look crisp and clean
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
    cr.elements[0].color = (0.48, 0.68, 0.90, 1.0)
    cr.elements[1].position = 0.14
    cr.elements[1].color = (0.20, 0.46, 0.86, 1.0)
    e_z = cr.elements.new(0.65)
    e_z.color = (0.08, 0.24, 0.62, 1.0)
    w_nt.links.new(w_tc.outputs["Generated"], w_sep.inputs["Vector"])
    w_nt.links.new(w_sep.outputs["Z"], w_ramp.inputs["Fac"])
    w_nt.links.new(w_ramp.outputs["Color"], w_bg.inputs["Color"])
    w_bg.inputs["Strength"].default_value = 1.15
    w_nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    ext_lights = []
    for obj in list(qa_col.objects):
        if obj.type == "LIGHT" and obj.data.type == "AREA":
            ext_lights.append((obj, obj.data.energy))
            obj.visible_camera = False
            obj.visible_glossy = False

    # Soft ceiling cabin fill lights running down aisle (illuminates red seats & blue curtains both inside & see-through!)
    cab_lights = []
    for idx_l, yl in enumerate((3.10, 1.10, -0.90, -2.90, -4.60)):
        ld = bpy.data.lights.new(name=f"QA_CabinLight_{idx_l}", type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = 0.52
        ld.size_y = 1.45
        ld.energy = 68.0
        ld.color = (1.00, 0.97, 0.92)
        lo = bpy.data.objects.new(f"QA_CabinLight_{idx_l}", ld)
        lo.location = Vector((0.0, yl, eval_cabin_ceiling_z(0.0, yl) - 0.10))
        lo.rotation_euler = (0.0, 0.0, 0.0)
        lo.visible_camera = False
        lo.visible_glossy = False
        lo.visible_transmission = False
        qa_col.objects.link(lo)
        cab_lights.append(lo)

    def set_mode(is_interior: bool):
        ext_sc = 0.45 if is_interior else 1.00
        cab_e = 96.0 if is_interior else 155.0  # bright natural interior fill + crisp exterior see-through!
        for lo, orig_e in ext_lights:
            lo.data.energy = orig_e * ext_sc
        for lo in cab_lights:
            lo.data.energy = cab_e

    def shoot(filename: str, loc: tuple, tgt: tuple, cam_type: str = "PERSP", lens_or_scale: float = 22.0, is_interior: bool = True):
        if only_shots is not None and filename not in only_shots:
            return
        set_mode(is_interior)
        fp = os.path.join(bp.QA_RENDERS_DIR, filename)
        cam_obj.data.type = cam_type
        cam_obj.data.sensor_fit = "AUTO"
        if cam_type == "PERSP":
            cam_obj.data.lens = lens_or_scale
        else:
            cam_obj.data.ortho_scale = lens_or_scale
        cam_obj.data.clip_start = 0.05
        m02._aim_camera(cam_obj, loc, tgt)
        bpy.context.view_layer.update()
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {filename}: {os.path.getsize(fp):,} bytes")
        outputs.append(fp)

    # 1. m05_01_cabin_rear_to_front.png (1:1 Match to taimods.com Thaco Bluesky aisle vista -> TV + 40 red seats + 14 blue curtains + LED spine!)
    shoot("m05_01_cabin_rear_to_front.png", (0.00, -4.65, 2.38), (0.00, 2.60, 2.08), "PERSP", 19.0, is_interior=True)

    # 2. m05_02_cabin_front_to_rear.png (Front aisle looking straight back to Row 11 5-seat bench, 2 roof hatches, LED aisle & rear glass!)
    shoot("m05_02_cabin_front_to_rear.png", (0.00, 3.30, 2.42), (0.00, -4.60, 1.98), "PERSP", 19.5, is_interior=True)

    # 3. m05_03_seat_and_curtain_closeup.png (Hero closeup of 2 plush red seats, armrests, steel leg, royal-blue tied curtain & curved rack!)
    shoot("m05_03_seat_and_curtain_closeup.png", (-0.24, 2.52, 2.20), (0.76, 1.24, 2.02), "PERSP", 22.0, is_interior=True)

    # 4. m05_04_exterior_3q_seethrough.png (Full uncropped exterior 3/4 verifying Alpha=0.50 side glass reveals red seats & blue curtains!)
    shoot("m05_04_exterior_3q_seethrough.png", (-9.8, 11.4, 3.20), (0.0, -0.15, 1.85), "PERSP", 36.0, is_interior=False)

    # 5. m05_05_exterior_side_seethrough.png (Side ortho across all 7 passenger panes showing evenly spaced red seats & 7 blue curtains!)
    shoot("m05_05_exterior_side_seethrough.png", (-15.0, -0.30, 1.95), (0.0, -0.30, 1.95), "ORTHO", 13.4, is_interior=False)

    # 6. m05_06_wireframe_cabin.png (Clay + Wireframe wide cabin topology check!)
    if only_shots is None or "m05_06_wireframe_cabin.png" in only_shots:
        set_mode(True)
        fp6 = os.path.join(bp.QA_RENDERS_DIR, "m05_06_wireframe_cabin.png")
        _render_m05_wireframe_cabin(cam_obj, m5_meshes, fp6)
        print(f"RENDERED m05_06_wireframe_cabin.png: {os.path.getsize(fp6):,} bytes")
        outputs.append(fp6)

    # Purge ALL temporary QA objects, world & orphan data-blocks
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


def render_ext_v2_qa_suite(only_shots: tuple = None) -> list:
    """Render the 6 real-photo 1:1 exterior QA shots (`ext_v2_01..06`, 1280x720, Cycles + OIDN,
    bright natural Vietnamese daytime blue sky + warm cabin interior glow) directly from the
    completed `bluesky_45_m05.blend` scene! Purges all temporary QA objects cleanly on exit."""
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = m02._setup_qa_studio()
    scene = bpy.context.scene
    outputs = []

    # Crisp natural daytime blue sky + warm sunlight key matching the 3 real Bluesky exterior photos!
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
    cr.elements[0].color = (0.58, 0.75, 0.94, 1.0)
    cr.elements[1].position = 0.16
    cr.elements[1].color = (0.24, 0.52, 0.88, 1.0)
    e_z = cr.elements.new(0.65)
    e_z.color = (0.09, 0.28, 0.68, 1.0)
    w_nt.links.new(w_tc.outputs["Generated"], w_sep.inputs["Vector"])
    w_nt.links.new(w_sep.outputs["Z"], w_ramp.inputs["Fac"])
    w_nt.links.new(w_ramp.outputs["Color"], w_bg.inputs["Color"])
    w_bg.inputs["Strength"].default_value = 1.25
    w_nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Clean light-concrete showroom ground plane so coach contrast pops naturally
    bsdf_g = next((n for n in mat_g.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_g is not None:
        bsdf_g.inputs["Base Color"].default_value = bp.hex_to_linear_rgba("#B4BAC2", 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.86

    # Directional natural sunlight + clean sky-friendly area fills (hidden from glossy/camera)
    for obj in list(qa_col.objects):
        if obj.type == "LIGHT":
            obj.visible_camera = False
            obj.visible_glossy = False
            obj.data.energy *= 0.82

    sun_d = bpy.data.lights.new(name="QA_DaySun", type="SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(1.6)
    sun_d.color = (1.00, 0.98, 0.94)
    sun_o = bpy.data.objects.new("QA_DaySun", sun_d)
    qa_col.objects.link(sun_o)
    m02._aim_camera(sun_o, (14.0, 12.0, 18.0), (0.0, 0.0, 1.5))

    # Interior fill lights so 45 red seats, blue curtains & cockpit gleam realistically through emerald glass!
    for idx_l, yl in enumerate((4.60, 2.40, 0.20, -2.00, -4.40)):
        ld = bpy.data.lights.new(name=f"QA_ExtCabFill_{idx_l}", type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = 0.55
        ld.size_y = 1.50
        ld.energy = 145.0
        ld.color = (1.00, 0.97, 0.93)
        lo = bpy.data.objects.new(f"QA_ExtCabFill_{idx_l}", ld)
        lo.location = Vector((0.0, yl, 2.95 if yl > 3.8 else (eval_cabin_ceiling_z(0.0, yl) - 0.10)))
        lo.rotation_euler = (0.0, 0.0, 0.0)
        lo.visible_camera = False
        lo.visible_glossy = False
        lo.visible_transmission = False
        qa_col.objects.link(lo)

    try:
        scene.view_settings.exposure = -0.32
    except Exception:
        pass

    def shoot(filename: str, loc: tuple, tgt: tuple, cam_type: str = "PERSP", lens_or_scale: float = 38.0, sun_pos: tuple = None):
        if only_shots is not None and filename not in only_shots:
            return
        if sun_pos is not None:
            m02._aim_camera(sun_o, sun_pos, (0.0, 0.0, 1.5))
        fp = os.path.join(bp.QA_RENDERS_DIR, filename)
        cam_obj.data.type = cam_type
        cam_obj.data.sensor_fit = "AUTO"
        if cam_type == "PERSP":
            cam_obj.data.lens = lens_or_scale
        else:
            cam_obj.data.ortho_scale = lens_or_scale
        cam_obj.data.clip_start = 0.05
        m02._aim_camera(cam_obj, loc, tgt)
        bpy.context.view_layer.update()
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {filename}: {os.path.getsize(fp):,} bytes")
        outputs.append(fp)

    # 1. ext_v2_01_front_right_3q.png (1:1 Match to f026b4de.jpg: thick right mirror, curved Door_Front, amber brow, sill trim!)
    shoot("ext_v2_01_front_right_3q.png", (7.4, 12.2, 2.25), (0.0, 0.35, 1.72), "PERSP", 42.0, sun_pos=(15.0, 14.0, 16.0))

    # 2. ext_v2_02_front_left_3q.png (1:1 Match to ce4032dc.jpg: compact left mirror, driver curve, Z=1.35m seam, rear side vent — full Mirror_R uncropped!)
    shoot("ext_v2_02_front_left_3q.png", (-8.4, 13.0, 2.25), (0.20, 0.40, 1.72), "PERSP", 40.0, sun_pos=(-15.0, 14.0, 16.0))

    # 3. ext_v2_03_rear_right_3q.png (1:1 Match to 21d982b8.jpg: white 2-step spoiler crown + black underside + 2 wing LEDs, Win #7 upsweep, 5 white slats, stepped bumper!)
    shoot("ext_v2_03_rear_right_3q.png", (7.4, -12.4, 2.20), (0.0, -0.45, 1.72), "PERSP", 42.0, sun_pos=(14.0, -14.0, 16.0))

    # 4. ext_v2_04_front_fascia_mirrors_closeup.png (Hero closeup: nose, thick mirrors, 3D windshield gasket + sunstrip, double-arm wipers, amber brow lamps & full 51B-450.26!)
    shoot("ext_v2_04_front_fascia_mirrors_closeup.png", (2.8, 12.6, 2.00), (0.0, 5.75, 1.78), "PERSP", 40.0, sun_pos=(10.0, 14.0, 16.0))

    # 5. ext_v2_05_rear_fascia_closeup.png (Hero rear straight-on: 5 white slats + keyhole, 2 wing red LEDs, C-shape ruby taillights, 51B/450.26 & stepped bumper!)
    shoot("ext_v2_05_rear_fascia_closeup.png", (0.0, -13.2, 1.85), (0.0, -6.02, 1.82), "PERSP", 44.0, sun_pos=(8.0, -15.0, 16.0))

    # 6. ext_v2_06_side_ortho_full.png (Full right-side ortho: Window #7 upsweep, Window #1 arc, 3D gaskets/mullions/sill trim, Door_Front, rear vent, 45 red seats!)
    shoot("ext_v2_06_side_ortho_full.png", (16.0, -0.05, 1.85), (0.0, -0.05, 1.85), "ORTHO", 13.6, sun_pos=(16.0, 6.0, 18.0))

    # Purge ALL temporary QA objects, world & orphan data-blocks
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


def render_ext_v3_qa_suite(only_shots: tuple = None) -> list:
    """Render the 7 Rev 4 Exterior Closed & Rearward-Open-Doors QA PNGs (`ext_v3_01..07`,
    1280x720, Cycles 64 samples + OIDN, natural daytime blue sky + cabin interior glow)
    directly from completed `bluesky_45_m05.blend`. Restores 100% doors to CLOSED 0 deg
    and purges all temporary QA objects cleanly on exit!"""
    os.makedirs(bp.QA_RENDERS_DIR, exist_ok=True)
    qa_col, cam_obj, world, mat_g = m02._setup_qa_studio()
    scene = bpy.context.scene
    scene.cycles.samples = 64
    outputs = []

    # Bright natural Vietnamese daytime blue sky + warm directional sun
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
    cr.elements[0].color = (0.58, 0.75, 0.94, 1.0)
    cr.elements[1].position = 0.16
    cr.elements[1].color = (0.24, 0.52, 0.88, 1.0)
    e_z = cr.elements.new(0.65)
    e_z.color = (0.09, 0.28, 0.68, 1.0)
    w_nt.links.new(w_tc.outputs["Generated"], w_sep.inputs["Vector"])
    w_nt.links.new(w_sep.outputs["Z"], w_ramp.inputs["Fac"])
    w_nt.links.new(w_ramp.outputs["Color"], w_bg.inputs["Color"])
    w_bg.inputs["Strength"].default_value = 1.25
    w_nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    bsdf_g = next((n for n in mat_g.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_g is not None:
        bsdf_g.inputs["Base Color"].default_value = bp.hex_to_linear_rgba("#B4BAC2", 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.86

    for obj in list(qa_col.objects):
        if obj.type == "LIGHT":
            obj.visible_camera = False
            obj.visible_glossy = False
            obj.data.energy *= 0.82

    sun_d = bpy.data.lights.new(name="QA_DaySun_V3", type="SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(1.6)
    sun_d.color = (1.00, 0.98, 0.94)
    sun_o = bpy.data.objects.new("QA_DaySun_V3", sun_d)
    qa_col.objects.link(sun_o)
    m02._aim_camera(sun_o, (14.0, 12.0, 18.0), (0.0, 0.0, 1.5))

    for idx_l, yl in enumerate((4.60, 2.40, 0.20, -2.00, -4.40)):
        ld = bpy.data.lights.new(name=f"QA_ExtV3CabFill_{idx_l}", type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = 0.55
        ld.size_y = 1.50
        ld.energy = 145.0
        ld.color = (1.00, 0.97, 0.93)
        lo = bpy.data.objects.new(f"QA_ExtV3CabFill_{idx_l}", ld)
        lo.location = Vector((0.0, yl, 2.95 if yl > 3.8 else (eval_cabin_ceiling_z(0.0, yl) - 0.10)))
        lo.rotation_euler = (0.0, 0.0, 0.0)
        lo.visible_camera = False
        lo.visible_glossy = False
        lo.visible_transmission = False
        qa_col.objects.link(lo)

    try:
        scene.view_settings.exposure = -0.32
    except Exception:
        pass

    o_df = bpy.data.objects["Door_Front"]
    o_arm = bpy.data.objects["Door_Front_Arm"]
    lug_r_names = ("LuggageDoor_R1", "LuggageDoor_R2", "LuggageDoor_R3")

    saved_df = (o_df.location.copy(), o_df.rotation_euler.copy())
    saved_arm = (o_arm.location.copy(), o_arm.rotation_euler.copy())
    saved_lugs = {ln: (bpy.data.objects[ln].location.copy(), bpy.data.objects[ln].rotation_euler.copy()) for ln in lug_r_names}

    def set_doors_pose(open_front: bool = False, open_luggage_r: bool = False):
        # Always reset cleanly first
        o_df.location, o_df.rotation_euler = saved_df[0].copy(), saved_df[1].copy()
        o_arm.location, o_arm.rotation_euler = saved_arm[0].copy(), saved_arm[1].copy()
        for ln, (loc0, rot0) in saved_lugs.items():
            lo = bpy.data.objects[ln]
            lo.location, lo.rotation_euler = loc0.copy(), rot0.copy()

        if open_front:
            # Authentic Coach Swing-Plug REARWARD Opening (-118 deg around rear stepwell arm shaft):
            # Door_Front swings outward (+X ~ +0.214m) & slides REARWARD (-Y ~ -0.772m) parallel to B-pillar!
            ang_open = math.radians(bp.DOOR_FRONT_OPEN_ANGLE_DEG)
            o_arm.rotation_euler = Euler((0.0, 0.0, ang_open), "XYZ")
            p_arm = Vector(bp.DOOR_FRONT_ARM_PIVOT)
            p_att = Vector(bp.DOOR_FRONT_ARM_ATTACH)
            v_arm = Vector((p_att.x - p_arm.x, p_att.y - p_arm.y, 0.0))
            v_arm_rot = Euler((0.0, 0.0, ang_open), "XYZ").to_matrix() @ v_arm
            delta_door = v_arm_rot - v_arm
            o_df.location = saved_df[0] + delta_door
            o_df.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")

        if open_luggage_r:
            # Pantograph upward-lifting right luggage bay doors (LuggageTrim_R1..R3 ride rigidly at 0.000m drift!)
            for ln in lug_r_names:
                lo = bpy.data.objects[ln]
                lo.location = saved_lugs[ln][0] + Vector((0.24, 0.0, 0.86))
                lo.rotation_euler = Euler((0.0, math.radians(8.0), 0.0), "XYZ")

        bpy.context.view_layer.update()

    def shoot(
        filename: str, loc: tuple, tgt: tuple, lens: float = 42.0,
        sun_pos: tuple = None, open_front: bool = False, open_luggage_r: bool = False,
    ):
        if only_shots is not None and filename not in only_shots:
            return
        set_doors_pose(open_front=open_front, open_luggage_r=open_luggage_r)
        if sun_pos is not None:
            m02._aim_camera(sun_o, sun_pos, (0.0, 0.0, 1.5))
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

    try:
        # 1. ext_v3_01_front_right_closed.png (3/4 front-right CLOSED — thick mirrors, flush door, 3D trim!)
        shoot("ext_v3_01_front_right_closed.png", (7.4, 12.2, 2.25), (0.0, 0.35, 1.72), 42.0, sun_pos=(15.0, 14.0, 16.0))

        # 2. ext_v3_02_door_closed_closeup.png (HERO CLOSEUP Door_Front CLOSED — 100% flush 6mm front seam & A-pillar align!)
        shoot("ext_v3_02_door_closed_closeup.png", (5.4, 6.9, 1.48), (1.18, 4.98, 1.42), 46.0, sun_pos=(14.0, 12.0, 14.0))

        # 3. ext_v3_03_door_open_rearward.png (HERO CLOSEUP Door_Front OPEN REARWARD -Y — wide open stepwell, rear arm, 0 wheel hit!)
        shoot("ext_v3_03_door_open_rearward.png", (5.8, 7.6, 1.48), (1.12, 4.78, 1.38), 40.0, sun_pos=(14.0, 12.0, 14.0), open_front=True)

        # 4. ext_v3_04_all_doors_open_right.png (FULL RIGHT 3/4 — Door_Front OPEN REARWARD + 3 Luggage Doors OPEN UPWARD!)
        shoot("ext_v3_04_all_doors_open_right.png", (8.8, 8.6, 2.10), (0.20, 1.10, 1.45), 38.0, sun_pos=(15.0, 12.0, 16.0), open_front=True, open_luggage_r=True)

        # 5. ext_v3_05_rear_right_3q.png (3/4 rear-right — subtle white rear vent, recessed wing red LEDs, Win #7 upsweep!)
        shoot("ext_v3_05_rear_right_3q.png", (7.4, -12.4, 2.20), (0.0, -0.45, 1.72), 42.0, sun_pos=(14.0, -14.0, 16.0))

        # 6. ext_v3_06_rear_closeup.png (Straight-on rear — 2 wing red LEDs strictly inside black spoiler, 5 white slats, C-taillights!)
        shoot("ext_v3_06_rear_closeup.png", (0.0, -13.2, 1.85), (0.0, -6.02, 1.82), 44.0, sun_pos=(8.0, -15.0, 16.0))

        # 7. ext_v3_07_front_closeup.png (Straight-on front — stocky mirrors, balanced symmetrical double wipers, 19cm amber brow!)
        shoot("ext_v3_07_front_closeup.png", (0.0, 13.0, 1.88), (0.0, 5.80, 1.80), 42.0, sun_pos=(9.0, 15.0, 16.0))
    finally:
        # GUARANTEE 100% doors restored to CLOSED 0 deg even on interruption!
        set_doors_pose(open_front=False, open_luggage_r=False)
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
# Main Entrypoint: Load M01..M04 -> Update Glass Alpha=0.50 -> Build M05 -> Save
# ---------------------------------------------------------------------------
def build_and_save_m05() -> tuple:
    assert os.path.isfile(bp.M04_BLEND_PATH), f"Missing M04 checkpoint: {bp.M04_BLEND_PATH}"
    m02.clear_scene_safely()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    tmp_fd, tmp_m4 = tempfile.mkstemp(suffix="_m04_load.blend")
    os.close(tmp_fd)
    try:
        shutil.copy2(bp.M04_BLEND_PATH, tmp_m4)
        with bpy.data.libraries.load(tmp_m4, link=False) as (data_from, data_to):
            for col_name in (
                bp.M01_COLLECTION_NAME, bp.M02_COLLECTION_NAME,
                bp.M03_COLLECTION_NAME, bp.M04_COLLECTION_NAME,
            ):
                assert col_name in data_from.collections, f"Missing collection {col_name} in M04 blend"
            data_to.collections = [
                bp.M01_COLLECTION_NAME, bp.M02_COLLECTION_NAME,
                bp.M03_COLLECTION_NAME, bp.M04_COLLECTION_NAME,
            ]
    finally:
        if os.path.isfile(tmp_m4):
            os.remove(tmp_m4)

    m1_col = bpy.data.collections[bp.M01_COLLECTION_NAME]
    m2_col = bpy.data.collections[bp.M02_COLLECTION_NAME]
    m3_col = bpy.data.collections[bp.M03_COLLECTION_NAME]
    m4_col = bpy.data.collections[bp.M04_COLLECTION_NAME]
    for col in (m1_col, m2_col, m3_col, m4_col):
        scene.collection.children.link(col)

    m1_objs = list(m1_col.objects)
    m2_objs = list(m2_col.objects)
    m3_objs = list(m3_col.objects)
    m4_objs = list(m4_col.objects)

    sock_cabin = bpy.data.objects.get("Socket_CabinInterior")
    assert sock_cabin is not None, "Missing Socket_CabinInterior from M03!"
    assert sock_cabin.location.length < 1e-4, f"Unexpected Socket_CabinInterior loc: {sock_cabin.location}"

    m5_col = bpy.data.collections.new(bp.M05_COLLECTION_NAME)
    scene.collection.children.link(m5_col)

    update_tinted_passenger_glass()
    img_tv_led = generate_m05_tv_led_texture()
    materials = get_or_create_m05_materials(img_tv_led)

    instanced_seats, rear_bench = build_45_passenger_seats(materials, m5_col, sock_cabin)
    instanced_curtains = build_14_blue_curtains(materials, m5_col, sock_cabin)
    shell_obj = build_cabin_shell_interior(materials, m5_col, sock_cabin)
    racks_obj = build_cabin_overhead_racks(materials, m5_col, sock_cabin)
    ceil_objs = build_ceiling_hatches_and_tv(materials, m5_col, sock_cabin)

    m5_mesh_objs = (
        instanced_seats
        + [rear_bench]
        + instanced_curtains
        + [shell_obj, racks_obj]
        + ceil_objs
    )

    bpy.context.view_layer.update()
    report = audit_module5(
        m1_objs, m2_objs, m3_objs, m4_objs,
        m5_mesh_objs, instanced_seats, instanced_curtains,
    )

    os.makedirs(bp.STAGING_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=bp.M05_BLEND_PATH)
    print(f"Saved pristine Module 5 checkpoint: {bp.M05_BLEND_PATH}")
    return report, m5_mesh_objs


def main() -> dict:
    report, m5_meshes = build_and_save_m05()
    render_m05_qa_suite(m5_meshes)
    return report


if __name__ == "__main__":
    main()
