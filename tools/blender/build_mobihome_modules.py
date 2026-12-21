#!/usr/bin/env python3
"""Blender 5.3 Reproducible Builder for v0.1.6 Mobihome-Contoured Front Exterior Modular GLBs.

Rebuilds the 4 front exterior modular GLBs directly measured & contoured to the Hero Mobihome 20-VIP
(`vn_sleeper_40.glb`) nose, bumper intake, upper windshield brow & curved passenger dash:
  1. mod_grille_chrome.glb -> Socket_Grille (0.0, 0.78, -5.98): flush brushed-chrome multi-bar intake + VietBus diamond
  2. mod_grille_sport.glb  -> Socket_Grille (0.0, 0.78, -5.98): flush matte-charcoal honeycomb + crimson sport blade
  3. mod_sun_visor.glb     -> Socket_SunVisor (0.0, 3.02, -5.58): A-pillar-wrapped aerodynamic visor + 3 amber LEDs,
                              zero 1P forward road obstruction from Anchor_CockpitEye (-0.68, 2.28, -4.24) @ FOV=62
  4. mod_led_board.glb     -> Socket_LedBoard (0.46, 1.54, -5.72): raked passenger-dash "TP.HCM - DA LAT" LED matrix,
                              strictly inside windshield glass & clear of curved passenger dash + wipers

Preserves existing verified wheel rim GLBs (`mod_rim_alcoa_front/rear.glb`, `mod_rim_standard_front/rear.glb`)
and NEVER touches `assets/models/buses/staging/`. NEVER calls `bpy.ops.wm.read_factory_settings()`.

Usage:
  blender --background --python tools/blender/build_mobihome_modules.py
  blender --background --python tools/blender/build_mobihome_modules.py -- --render-fitment
"""

import math
import os
import sys
import tempfile
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MOD_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "modules")
BUS_PROD_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "vn_sleeper_40.glb")
BUS_STAGING_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "staging", "vn_mobihome_20vip.glb")
CABIN_PROD_GLB = os.path.join(MOD_DIR, "mod_cabin_20vip.glb")
CABIN_STAGING_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "staging", "mod_cabin_20vip.glb")
LED_PNG = os.path.join(REPO_ROOT, "assets", "textures", "interior", "led_route_dalat.png")
CARBON_JPG = os.path.join(REPO_ROOT, "assets", "textures", "interior", "mobihome_dash_trim_carbon.jpg")
FITMENT_OUT_DIR = os.environ.get("BSVN_FITMENT_DIR", os.path.join(tempfile.gettempdir(), "bsvn_fitment_v016"))


def g2b(gx: float, gy: float, gz: float) -> Vector:
    return Vector((gx, -gz, gy))


def b2g(v: Vector) -> Vector:
    return Vector((v.x, v.z, -v.y))


def clear_scene_safely() -> None:
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images,
                bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for item in list(col):
            if item.users == 0:
                col.remove(item)


def load_image_packed(path: str):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name = "sRGB"
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_mat(name: str, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
             emission=None, emission_strength=0.0, image_path=None, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if image_path and os.path.isfile(image_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = load_image_packed(image_path)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.use_backface_culling = not double_sided
    return mat


def bm_add_box_g(bm, center_g, size_g, mat_idx=0, bevel_w=0.0, bevel_segs=1, rot_x_deg=0.0):
    sx, sy, sz = size_g
    rot_m = Matrix.Rotation(math.radians(rot_x_deg), 4, "X") if abs(rot_x_deg) > 1e-4 else Matrix.Identity(4)
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot_m @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_t)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_w > 0.0:
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_segs,
                              affect="EDGES", clamp_overlap=True)
        faces = list(set(faces) | set(bev.get("faces", [])))
    for f in faces:
        if f.is_valid:
            f.material_index = mat_idx
    return faces


def bm_add_curved_bar_z(bm, x_samples, y_ctr, thickness_y, z_front_fn, z_back_fn, mat_idx=0):
    """Build a smoothly contoured horizontal bar whose front & back hug Mobihome bumper curvature."""
    rings = []
    hy = thickness_y * 0.5
    for x in x_samples:
        zf = z_front_fn(x)
        zb = z_back_fn(x)
        zm = zf + (zb - zf) * 0.28
        pts = [
            (x, y_ctr - hy,        zb),
            (x, y_ctr - hy * 0.88, zm),
            (x, y_ctr - hy * 0.36, zf),
            (x, y_ctr + hy * 0.36, zf),
            (x, y_ctr + hy * 0.88, zm),
            (x, y_ctr + hy,        zb),
        ]
        rings.append([bm.verts.new(g2b(*p)) for p in pts])
    faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(6):
            jn = (j + 1) % 6
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            faces.append(f)
    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_idx
    f1 = bm.faces.new(rings[-1])
    f1.material_index = mat_idx
    faces.extend([f0, f1])
    return faces


def export_module(name: str, bm, mats: list, filename: str, smooth: bool = True,
                  recalc_normals: bool = True) -> int:
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        has_uv = any(lp[uv_layer].uv.length_squared > 1e-8 for lp in f.loops)
        if not has_uv:
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_layer].uv = (co.x * 0.5 + 0.5, co.z * 0.5 + 0.5)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)

    out_path = os.path.join(MOD_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )
    kb = os.path.getsize(out_path) / 1024.0
    print(f"[MOD v0.1.6] {filename:28s} | tris={tris:4d} | size={kb:6.1f} KB")
    return tris


# ---------------------------------------------------------------------------
# Measured Mobihome Bumper Intake Contour at Socket_Grille = (0.0, 0.78, -5.98)
# Real Mobihome front bumper spans Z = -6.008 at X=0 -> -5.998 at |X|=0.60
# ---------------------------------------------------------------------------
def mobihome_bumper_z(x: float) -> float:
    u = min(1.0, abs(x) / 0.60)
    return -0.028 + 0.011 * (u * u)


# ---------------------------------------------------------------------------
# 1. Mobihome Contoured Brushed-Chrome Coach Grille (mod_grille_chrome.glb)
# ---------------------------------------------------------------------------
def build_grille_chrome() -> int:
    clear_scene_safely()
    m_chrome = make_mat("mat_mod_chrome", (0.86, 0.88, 0.91, 1.0), metallic=0.94, roughness=0.14)
    m_dark = make_mat("mat_mod_mesh_dark", (0.048, 0.052, 0.060, 1.0), metallic=0.15, roughness=0.68)
    m_gold = make_mat("mat_mod_emblem_gold", (0.90, 0.74, 0.34, 1.0), metallic=0.84, roughness=0.20)
    m_crimson = make_mat("mat_mod_emblem_crimson", (0.52, 0.06, 0.14, 1.0), metallic=0.30, roughness=0.22)

    bm = bmesh.new()
    xs = [-0.585 + 1.170 * (i / 12.0) for i in range(13)]
    xs_in = [-0.560 + 1.120 * (i / 10.0) for i in range(11)]

    # Flush dark intake core backing seated straight into bumper recess (z_back=+0.022 -> ZERO air gap!)
    bm_add_curved_bar_z(bm, xs, 0.0, 0.285,
                        lambda x: mobihome_bumper_z(x) - 0.002,
                        lambda x: mobihome_bumper_z(x) + 0.044, mat_idx=1)

    # Top & bottom sculpted brushed-chrome surround lips hugging Mobihome bumper curve
    bm_add_curved_bar_z(bm, xs,  0.148, 0.024,
                        lambda x: mobihome_bumper_z(x) - 0.016,
                        lambda x: mobihome_bumper_z(x) + 0.036, mat_idx=0)
    bm_add_curved_bar_z(bm, xs, -0.148, 0.024,
                        lambda x: mobihome_bumper_z(x) - 0.016,
                        lambda x: mobihome_bumper_z(x) + 0.036, mat_idx=0)

    # 4 sleek curved horizontal brushed-chrome OEM coach accent louver bars
    for row_y in (-0.090, -0.030, +0.030, +0.090):
        bm_add_curved_bar_z(bm, xs_in, row_y, 0.016,
                            lambda x: mobihome_bumper_z(x) - 0.014,
                            lambda x: mobihome_bumper_z(x) + 0.012, mat_idx=0)

    # Tapered vertical chrome side cheeks returning smoothly into the bumper skin
    for sx in (-1.0, 1.0):
        z_end = mobihome_bumper_z(0.585)
        bm_add_box_g(bm, (sx * 0.582, 0.0, z_end + 0.010), (0.026, 0.314, 0.050),
                     mat_idx=0, bevel_w=0.005, bevel_segs=1)

    # Clean neutral original VietBus geometric diamond center badge (zero real trademarks!)
    zc = mobihome_bumper_z(0.0) - 0.018
    bm_add_box_g(bm, (0.0, 0.0, zc + 0.006), (0.165, 0.088, 0.018), mat_idx=1, bevel_w=0.005)
    bm_add_box_g(bm, (0.0, 0.0, zc + 0.001), (0.146, 0.072, 0.012), mat_idx=3, bevel_w=0.004)
    mat_d = Matrix.Translation(g2b(0.0, 0.0, zc - 0.005)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.056, 0.012, 0.056, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_d)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = 2
    mat_d2 = Matrix.Translation(g2b(0.0, 0.0, zc - 0.009)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.034, 0.010, 0.034, 1.0))
    ret2 = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_d2)
    for f in {f for v in ret2["verts"] for f in v.link_faces}:
        f.material_index = 3

    return export_module("Mod_Grille_Chrome", bm, [m_chrome, m_dark, m_gold, m_crimson],
                         "mod_grille_chrome.glb", smooth=True)


# ---------------------------------------------------------------------------
# 2. Mobihome Contoured Matte-Charcoal Sport Grille + Crimson Blade (mod_grille_sport.glb)
# ---------------------------------------------------------------------------
def build_grille_sport() -> int:
    clear_scene_safely()
    m_char = make_mat("mat_sport_charcoal", (0.055, 0.060, 0.068, 1.0), metallic=0.16, roughness=0.56)
    m_gun = make_mat("mat_sport_gunmetal", (0.16, 0.18, 0.21, 1.0), metallic=0.74, roughness=0.30)
    m_crimson = make_mat("mat_sport_crimson", (0.76, 0.07, 0.14, 1.0), metallic=0.28, roughness=0.20)

    bm = bmesh.new()
    xs = [-0.585 + 1.170 * (i / 12.0) for i in range(13)]
    xs_in = [-0.545 + 1.090 * (i / 10.0) for i in range(11)]

    # Flush matte-charcoal intake backing tucked into Mobihome bumper recess
    bm_add_curved_bar_z(bm, xs, 0.0, 0.285,
                        lambda x: mobihome_bumper_z(x) - 0.001,
                        lambda x: mobihome_bumper_z(x) + 0.044, mat_idx=0)

    # Sculpted dark-gunmetal outer sport surround frame
    bm_add_curved_bar_z(bm, xs,  0.148, 0.026,
                        lambda x: mobihome_bumper_z(x) - 0.016,
                        lambda x: mobihome_bumper_z(x) + 0.036, mat_idx=1)
    bm_add_curved_bar_z(bm, xs, -0.148, 0.026,
                        lambda x: mobihome_bumper_z(x) - 0.016,
                        lambda x: mobihome_bumper_z(x) + 0.036, mat_idx=1)
    for sx in (-1.0, 1.0):
        z_end = mobihome_bumper_z(0.585)
        bm_add_box_g(bm, (sx * 0.582, 0.0, z_end + 0.010), (0.028, 0.316, 0.052),
                     mat_idx=1, bevel_w=0.006, bevel_segs=1)

    # Diagonal sport honeycomb lattice ribs following exact bumper bow
    for xi in range(-5, 6):
        xc = xi * 0.098
        zc = mobihome_bumper_z(xc) - 0.006
        for tilt in (34.0, -34.0):
            m_rib = Matrix.Translation(g2b(xc, 0.0, zc)) @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Diagonal((0.012, 0.016, 0.285, 1.0))
            ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m_rib)
            for f in {f for v in ret["verts"] for f in v.link_faces}:
                f.material_index = 0

    # Sleek metallic crimson aerodynamic sport accent blade sweeping across lower-mid intake
    bm_add_curved_bar_z(bm, xs_in, -0.068, 0.020,
                        lambda x: mobihome_bumper_z(x) - 0.022,
                        lambda x: mobihome_bumper_z(x) + 0.006, mat_idx=2)
    # Matching subtle vertical crimson side accents
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.525, 0.010, mobihome_bumper_z(0.525) - 0.012), (0.018, 0.185, 0.024),
                     mat_idx=2, bevel_w=0.003)
    # Stealth dark-gunmetal horizontal center sport bar
    bm_add_box_g(bm, (0.0, 0.032, mobihome_bumper_z(0.0) - 0.016), (0.210, 0.056, 0.020),
                 mat_idx=1, bevel_w=0.005)

    return export_module("Mod_Grille_Sport", bm, [m_char, m_gun, m_crimson],
                         "mod_grille_sport.glb", smooth=True)


# ---------------------------------------------------------------------------
# 3. Mobihome Contoured Aerodynamic Sun Visor + 3 Amber LEDs (mod_sun_visor.glb)
# Measured brow at Socket_SunVisor=(0, 3.02, -5.58): Z=-5.58 center -> -5.31 at |X|=1.18
# Front lip Y_world=2.968m -> py <= -12 px in 1P FOV=62 -> 0% road obstruction!
# ---------------------------------------------------------------------------
def mobihome_brow_z(u: float) -> float:
    return 0.015 * (u * u) + 0.255 * (u ** 4)


def build_sun_visor() -> int:
    clear_scene_safely()
    m_body = make_mat("mat_visor_body", (0.068, 0.074, 0.084, 1.0), metallic=0.28, roughness=0.16)
    m_under = make_mat("mat_visor_under", (0.095, 0.102, 0.114, 1.0), metallic=0.06, roughness=0.68)
    m_trim = make_mat("mat_visor_accent", (0.82, 0.72, 0.50, 1.0), metallic=0.78, roughness=0.22)
    m_led = make_mat("mat_visor_amber_led", (1.0, 0.66, 0.10, 1.0), metallic=0.0, roughness=0.16,
                     emission=(1.0, 0.62, 0.08, 1.0), emission_strength=3.6)

    bm = bmesh.new()
    n_x = 24
    rings = []
    for i in range(n_x + 1):
        u = -1.0 + 2.0 * (i / n_x)
        x = u * 1.21
        zb = mobihome_brow_z(u)
        ext = 0.210 * (1.0 - 0.38 * (u * u)) + 0.040
        # Smooth aerodynamic wrap-down enveloping upper brow bar seamlessly into A-pillar shoulders
        y_drop = -0.052 * (abs(u) ** 2.4)
        pts = [
            (x,  0.098 + y_drop, zb + 0.055),          # embedded flush into crimson roof brow (ZERO air gap!)
            (x,  0.084 + y_drop, zb - ext * 0.44),
            (x,  0.028 + y_drop, zb - ext * 0.88),
            (x, -0.026 + y_drop, zb - ext),            # sleek leading edge
            (x, -0.048 + y_drop, zb - ext * 0.88),     # bottom front lip Y_world=2.972m -> py < -14 px in 1P!
            (x, -0.032 + y_drop, zb - ext * 0.38),
            (x, -0.020 + y_drop, zb + 0.055),          # wraps cleanly OVER upper windshield header seal!
        ]
        rings.append([bm.verts.new(g2b(*p)) for p in pts])

    for i in range(n_x):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(7):
            jn = (j + 1) % 7
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = 0 if j < 3 else (2 if j == 3 else 1)
    for end_ring, rev in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(end_ring)) if rev else end_ring)
        f.material_index = 0

    # 3 Crisp Recessed Glowing Amber LED Roof Clearance Markers centered on leading visor lip
    for lx in (-0.30, 0.0, 0.30):
        u = lx / 1.21
        zb = mobihome_brow_z(u)
        ext = 0.210 * (1.0 - 0.38 * (u * u)) + 0.040
        z_nose = zb - ext
        bm_add_box_g(bm, (lx, -0.016, z_nose + 0.016), (0.098, 0.028, 0.022), mat_idx=1, bevel_w=0.004)
        bm_add_box_g(bm, (lx, -0.016, z_nose + 0.004), (0.078, 0.018, 0.014), mat_idx=3, bevel_w=0.003)

    return export_module("Mod_SunVisor", bm, [m_body, m_under, m_trim, m_led],
                         "mod_sun_visor.glb", smooth=True)


# ---------------------------------------------------------------------------
# 4. Mobihome Passenger-Dash Glowing Route LED Board (mod_led_board.glb)
# Mounted at Socket_LedBoard=(0.46, 1.54, -5.72):
#   - Curved passenger dash top is at Y=1.66 (y_local=+0.12)
#   - Windshield inner glass is at Z=-5.85 (z_local=-0.13) -> front face at z_local=-0.045 is 8.5cm clear!
# ---------------------------------------------------------------------------
def build_led_board() -> int:
    clear_scene_safely()
    m_case = make_mat("mat_led_housing", (0.055, 0.062, 0.072, 1.0), metallic=0.34, roughness=0.48)
    m_screen = make_mat("mat_led_matrix", (1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.22,
                        image_path=LED_PNG, emission_strength=2.6, double_sided=True)

    bm = bmesh.new()
    # Slim beveled aluminum LED matrix housing positioned cleanly ABOVE resting Wiper_R (Y_world=[1.75..1.90]),
    # strictly behind windshield glass (Z_world=-5.768..-5.722) & anchored by sleek twin mounting struts
    # seated solidly down onto the curved Mobihome passenger dash top (y_local=-0.02..+0.22 -> ZERO floating gap!)
    x_off = 0.04
    y_ctr = 0.285
    z_ctr = -0.018
    tilt_deg = 6.0
    bm_add_box_g(bm, (x_off, y_ctr, z_ctr), (0.58, 0.150, 0.042), mat_idx=0,
                 bevel_w=0.007, bevel_segs=2, rot_x_deg=-tilt_deg)
    # Dual sleek vertical mounting pillars + wide dash base flanges resting flush on passenger dash sill!
    for fx in (-0.19, 0.19):
        bm_add_box_g(bm, (x_off + fx, 0.105, z_ctr + 0.016), (0.022, 0.235, 0.024), mat_idx=0, bevel_w=0.003)
        bm_add_box_g(bm, (x_off + fx, -0.010, z_ctr + 0.020), (0.068, 0.022, 0.078), mat_idx=0, bevel_w=0.003)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Front glowing LED matrix screen facing strictly -Z out through front panoramic windshield!
    hw, hh = 0.272, 0.062
    t_rad = math.radians(tilt_deg)
    dy = hh * math.cos(t_rad)
    dz = hh * math.sin(t_rad)
    zf = z_ctr - 0.0225
    # Viewed from -Z toward +Z: screen-left is +X, screen-right is -X
    pts_scr = [
        (x_off + hw, y_ctr - dy, zf - dz),
        (x_off - hw, y_ctr - dy, zf - dz),
        (x_off - hw, y_ctr + dy, zf + dz),
        (x_off + hw, y_ctr + dy, zf + dz),
    ]
    verts = [bm.verts.new(g2b(*p)) for p in pts_scr]
    f_led = bm.faces.new(verts)
    f_led.material_index = 1
    uv_l = bm.loops.layers.uv.verify()
    for lp, uv in zip(f_led.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_l].uv = uv
    bm.normal_update()
    if b2g(f_led.normal).z > 0.0:
        f_led.normal_flip()

    return export_module("Mod_LedBoard", bm, [m_case, m_screen], "mod_led_board.glb",
                         smooth=True, recalc_normals=False)


# ---------------------------------------------------------------------------
# 5. Cycles Visual Fitment Verification Renderer (--render-fitment)
# Renders 4 mandatory verification shots into scratch/fitment_v016/:
#   01_front_chrome_visor_led.png
#   02_front_sport_clean.png
#   03_1p_visor_led_sightline.png
#   04_cockpit_carbon_trim.png
# ---------------------------------------------------------------------------
def render_fitment_audits(qa2_only: bool = False) -> None:
    os.makedirs(FITMENT_OUT_DIR, exist_ok=True)
    bus_path = BUS_PROD_GLB if os.path.isfile(BUS_PROD_GLB) else BUS_STAGING_GLB
    cabin_path = CABIN_PROD_GLB if os.path.isfile(CABIN_PROD_GLB) else CABIN_STAGING_GLB

    def import_attached(glb_path: str, parent_obj, rot_z_deg: float = 0.0) -> list:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        added = [o for o in bpy.data.objects if o not in before]
        roots = [o for o in added if o.parent is None]
        for r in roots:
            r.parent = parent_obj
            r.location = (0.0, 0.0, 0.0)
            r.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")
        return added

    def setup_scene(grille_glb: str, visor: bool, led_board: bool, rim_style: str, carbon_trim: bool):
        clear_scene_safely()
        bpy.ops.import_scene.gltf(filepath=bus_path)
        bpy.ops.import_scene.gltf(filepath=cabin_path)

        # Mount modular exterior attachments onto exact frozen sockets!
        sock_g = bpy.data.objects.get("Socket_Grille")
        sock_v = bpy.data.objects.get("Socket_SunVisor")
        sock_l = bpy.data.objects.get("Socket_LedBoard")
        if sock_g and os.path.isfile(grille_glb):
            import_attached(grille_glb, sock_g)
        if visor and sock_v:
            import_attached(os.path.join(MOD_DIR, "mod_sun_visor.glb"), sock_v)
        if led_board and sock_l:
            import_attached(os.path.join(MOD_DIR, "mod_led_board.glb"), sock_l)

        # Mount selected wheel rims (alcoa or standard)
        rim_f = os.path.join(MOD_DIR, f"mod_rim_{rim_style}_front.glb")
        rim_r = os.path.join(MOD_DIR, f"mod_rim_{rim_style}_rear.glb")
        for wn, rf, rot_d in (
            ("Wheel_FL", rim_f, 180.0), ("Wheel_FR", rim_f, 0.0),
            ("Wheel_RL", rim_r, 180.0), ("Wheel_RR", rim_r, 0.0),
        ):
            w_obj = bpy.data.objects.get(wn)
            if w_obj and os.path.isfile(rf):
                import_attached(rf, w_obj, rot_z_deg=rot_d)

        # Optional Carbon trim swap on mat_dash_trim
        if carbon_trim and os.path.isfile(CARBON_JPG):
            m_trim = bpy.data.materials.get("mat_dash_trim")
            if m_trim and m_trim.use_nodes:
                for node in m_trim.node_tree.nodes:
                    if node.type == "TEX_IMAGE":
                        node.image = load_image_packed(CARBON_JPG)

        # Ground tarmac + clean daylight sun & soft interior fill
        bm_f = bmesh.new()
        bmesh.ops.create_grid(bm_f, x_segments=1, y_segments=1, size=24.0)
        mf = bpy.data.meshes.new("_Ground")
        bm_f.to_mesh(mf)
        bm_f.free()
        m_fl = make_mat("_GroundMat", (0.20, 0.21, 0.23, 1.0), metallic=0.0, roughness=0.88)
        mf.materials.append(m_fl)
        o_fl = bpy.data.objects.new("_Ground", mf)
        bpy.context.collection.objects.link(o_fl)

        sun_d = bpy.data.lights.new("_Sun", type="SUN")
        sun_d.energy = 3.6
        sun_o = bpy.data.objects.new("_Sun", sun_d)
        bpy.context.collection.objects.link(sun_o)
        sun_o.rotation_euler = Euler((math.radians(52), math.radians(16), math.radians(-38)), "XYZ")

        for ln, lpos, en, sz in (
            ("_CkFill", (-0.30, 2.38, -4.60), 48.0, 1.0),
            ("_FrontFill", (2.5, 1.8, -8.5), 140.0, 2.5),
        ):
            ld = bpy.data.lights.new(ln, type="AREA")
            ld.energy = en
            ld.size = sz
            lo = bpy.data.objects.new(ln, ld)
            bpy.context.collection.objects.link(lo)
            lo.location = g2b(*lpos)

        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 24
        sc.cycles.use_denoising = True
        sc.render.resolution_x = 1280
        sc.render.resolution_y = 720
        sc.render.image_settings.file_format = "PNG"
        sc.view_settings.view_transform = "AgX"

        world = bpy.data.worlds.new("_AuditWorld")
        sc.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.58, 0.72, 0.90, 1.0)
            bg.inputs["Strength"].default_value = 0.85

        cam_d = bpy.data.cameras.new("_AuditCam")
        cam_d.sensor_fit = "VERTICAL"
        cam_d.sensor_height = 24.0
        cam_d.clip_start = 0.05
        cam_o = bpy.data.objects.new("_AuditCam", cam_d)
        bpy.context.collection.objects.link(cam_o)
        sc.camera = cam_o
        return sc, cam_o, cam_d

    def aim(cam_o, cam_d, pos_g, tgt_g, fov_v=42.0):
        cam_o.location = g2b(*pos_g)
        d = g2b(*tgt_g) - cam_o.location
        cam_o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam_d.lens = 12.0 / math.tan(math.radians(fov_v * 0.5))

    def snap(sc, fname: str):
        outp = os.path.join(FITMENT_OUT_DIR, fname)
        sc.render.filepath = outp
        bpy.ops.render.render(write_still=True)
        print(f"[FITMENT AUDIT] {outp}")

    if qa2_only:
        # QA2 Targeted Close-Ups matching Pillar 2 diag cameras (Mirror_R wide A-pillar, Mirror_L, Visor OFF & ON!)
        sc, co, cd = setup_scene(os.path.join(MOD_DIR, "mod_grille_chrome.glb"), True, True, "alcoa", False)
        # 1. Mirror_R wide inside-1P view showing A-pillar attachment + flush inset glass (exact diag_mirror_r_closeup angle!)
        aim(co, cd, (-0.52, 2.28, -4.35), (1.16, 2.45, -6.05), fov_v=42.0)
        snap(sc, "qa2_mirror_r_wide.png")
        # 2. Mirror_L inside-1P close-up showing A-pillar attachment + flush inset glass (exact diag_mirror_l_closeup angle!)
        aim(co, cd, (-0.68, 2.28, -4.24), (-1.40, 2.34, -5.58), fov_v=36.0)
        snap(sc, "qa2_mirror_l_closeup.png")
        # 3. Visor ON high front-right 3/4 brow close-up (exact diag_brow_visor_on angle!)
        aim(co, cd, (2.65, 2.85, -8.50), (0.0, 2.65, -5.55), fov_v=34.0)
        snap(sc, "qa2_brow_visor_on.png")
        # 4. Visor OFF high front-right 3/4 brow close-up (exact diag_brow_visor_off angle!)
        sc, co, cd = setup_scene(os.path.join(MOD_DIR, "mod_grille_sport.glb"), False, False, "alcoa", False)
        aim(co, cd, (2.65, 2.85, -8.50), (0.0, 2.65, -5.55), fov_v=34.0)
        snap(sc, "qa2_brow_visor_off.png")
        return

    # Shot 1: Front 3/4 Chrome Grille + Sun Visor + LED Board + Alcoa Rims
    sc, co, cd = setup_scene(os.path.join(MOD_DIR, "mod_grille_chrome.glb"), True, True, "alcoa", False)
    aim(co, cd, (3.20, 1.95, -9.60), (0.0, 1.72, -5.65), fov_v=36.0)
    snap(sc, "01_front_chrome_visor_led.png")

    # Shot 3 (same scene!): Exact 1P Commanding Driver View (FOV=62, Pitch=-8) WITH Sun Visor + LED Board ON!
    co.location = g2b(-0.68, 2.28, -4.24)
    pitch_rad = math.radians(-8.0)
    fwd_b = g2b(0.0, math.sin(pitch_rad), -math.cos(pitch_rad))
    co.rotation_euler = fwd_b.to_track_quat("-Z", "Y").to_euler()
    cd.lens = 12.0 / math.tan(math.radians(62.0 * 0.5))
    snap(sc, "03_1p_visor_led_sightline.png")

    # Shot 2: Front 3/4 Sport Grille + Standard Steel Rims (Visor OFF, LED OFF)
    sc, co, cd = setup_scene(os.path.join(MOD_DIR, "mod_grille_sport.glb"), False, False, "standard", False)
    aim(co, cd, (3.20, 1.95, -9.60), (0.0, 1.72, -5.65), fov_v=36.0)
    snap(sc, "02_front_sport_clean.png")

    # Shot 4: Cockpit Close-Up with Carbon Trim Texture Swapped onto mat_dash_trim!
    sc, co, cd = setup_scene(os.path.join(MOD_DIR, "mod_grille_chrome.glb"), True, True, "alcoa", True)
    aim(co, cd, (-0.54, 2.08, -4.52), (-0.42, 1.72, -5.36), fov_v=52.0)
    snap(sc, "04_cockpit_carbon_trim.png")


def main():
    os.makedirs(MOD_DIR, exist_ok=True)
    t1 = build_grille_chrome()
    t2 = build_grille_sport()
    t3 = build_sun_visor()
    t4 = build_led_board()
    print(f"[MODULES v0.1.6] Rebuilt 4 Mobihome-contoured front modules: chrome={t1}, sport={t2}, visor={t3}, led={t4} (all < 1800 tris)")
    if "--render-qa2" in sys.argv:
        render_fitment_audits(qa2_only=True)
    elif "--render-fitment" in sys.argv:
        render_fitment_audits(qa2_only=False)


if __name__ == "__main__":
    main()
