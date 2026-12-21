#!/usr/bin/env python3
"""Blender 5.3 Builder Script for 8 Swappable Modular Bus Attachment GLBs (v0.1.5).

Outputs into assets/models/buses/modules/ (all < 1800 tris, local origin (0,0,0), Godot -Z forward):
  1. mod_grille_chrome.glb      (Socket_Grille: sculpted curved multi-bar satin-chrome coach grille)
  2. mod_grille_sport.glb       (Socket_Grille: matte-black sport honeycomb grille + sunset-orange trim blade)
  3. mod_sun_visor.glb          (Socket_SunVisor: aerodynamic curved fiberglass visor + 3 glowing amber LEDs)
  4. mod_led_board.glb          (Socket_LedBoard: beveled housing + glowing "TP.HCM - DA LAT" LED matrix)
  5. mod_rim_alcoa_front.glb    (Wheel_FL/FR hub: polished 10-lug deep Alcoa forged aluminum front rim, face +X)
  6. mod_rim_alcoa_rear.glb     (Wheel_RL/RR hub: deep concave dual-wheel 10-lug Alcoa rear alloy rim, face +X)
  7. mod_rim_standard_front.glb (Wheel_FL/FR hub: classic satin-silver steel front rim + chrome hubcap, face +X)
  8. mod_rim_standard_rear.glb  (Wheel_RL/RR hub: classic deep-dish dual-rear steel rim + hub cover, face +X)

RIM ORIENTATION CONVENTION (Frozen v0.1.5):
  All 4 rim GLBs have their outer decorative wheel face oriented toward +X (right side of bus) centered at (0,0,0).
  BusController mounts at rot_y = 0 on Wheel_FR / Wheel_RR, and rot_y = PI on Wheel_FL / Wheel_RL.

NEVER calls bpy.ops.wm.read_factory_settings().
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = r"C:\BusSimulatorVietNam"
MOD_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "modules")
LED_PNG = os.path.join(REPO_ROOT, "assets", "textures", "interior", "led_route_dalat.png")
os.makedirs(MOD_DIR, exist_ok=True)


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


def bm_add_box_g(bm, center_g, size_g, mat_idx=0, bevel_w=0.0, bevel_segs=1):
    sx, sy, sz = size_g
    mat_t = Matrix.Translation(g2b(*center_g)) @ Matrix.Diagonal((sx, sz, sy, 1.0))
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


def bm_add_cyl_g(bm, center_g, r1, r2, depth, axis_g="X", segs=24, mat_idx=0, cap_ends=True):
    if axis_g == "Y":
        rot = Matrix.Identity(4)
    elif axis_g == "X":
        rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
    else:
        rot = Matrix.Rotation(math.radians(90.0), 4, "X")
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth, matrix=mat_t
    )
    faces = list({f for v in ret["verts"] for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    return faces


def bm_add_revolve_x(bm, profile_xr: list, segs: int = 32, mat_idx: int = 0, closed_profile: bool = False):
    """Revolve a 2D (x, radius) profile smoothly around the X axle axis."""
    rings = []
    for s in range(segs):
        a = 2.0 * math.pi * s / segs
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new(g2b(px, pr * sa, pr * ca)) for px, pr in profile_xr])
    faces = []
    n_p = len(profile_xr)
    limit = n_p if closed_profile else n_p - 1
    for s in range(segs):
        sn = (s + 1) % segs
        for j in range(limit):
            jn = (j + 1) % n_p
            if profile_xr[j][1] < 1e-5 and profile_xr[jn][1] < 1e-5:
                continue
            try:
                f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][jn], rings[s][jn]))
                f.material_index = mat_idx
                faces.append(f)
            except ValueError:
                pass
    return faces


def bm_add_curved_bar_z(bm, x_samples, y_ctr, thickness_y, depth_z, bow_fn, mat_idx=0):
    """Build a smoothly curved horizontal bar following bow_fn(x) along the nose."""
    rings = []
    hy = thickness_y * 0.5
    hz = depth_z * 0.5
    for x in x_samples:
        zc = bow_fn(x)
        # 6-point rounded bar section facing -Z
        pts = [
            (x, y_ctr - hy,        zc + hz),
            (x, y_ctr - hy * 0.85, zc - hz * 0.65),
            (x, y_ctr - hy * 0.35, zc - hz),
            (x, y_ctr + hy * 0.35, zc - hz),
            (x, y_ctr + hy * 0.85, zc - hz * 0.65),
            (x, y_ctr + hy,        zc + hz),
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
    # Cap both ends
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
    # Assign simple box UVs only to faces without explicit UV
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
    print(f"[MOD] {filename:28s} | tris={tris:4d} | size={kb:6.1f} KB")
    return tris


# Nose bow curve helper matching Socket_Grille at (0.0, 0.96, -6.04)
def nose_bow_z(x: float) -> float:
    u = x / 0.66
    return -0.048 * (1.0 - min(1.0, u * u))


# ---------------------------------------------------------------------------
# 1. Chrome Multi-Bar Coach Grille (mod_grille_chrome.glb)
# ---------------------------------------------------------------------------
def build_grille_chrome():
    clear_scene_safely()
    m_chrome = make_mat("mat_mod_chrome", (0.86, 0.88, 0.90, 1.0), metallic=0.94, roughness=0.14)
    m_dark = make_mat("mat_mod_mesh_dark", (0.045, 0.050, 0.058, 1.0), metallic=0.12, roughness=0.72)
    m_gold = make_mat("mat_mod_emblem_gold", (0.94, 0.72, 0.22, 1.0), metallic=0.82, roughness=0.22)
    m_teal = make_mat("mat_mod_emblem_teal", (0.055, 0.36, 0.40, 1.0), metallic=0.35, roughness=0.26)

    bm = bmesh.new()
    xs = [-0.64 + 1.28 * (i / 12.0) for i in range(13)]
    # Curved dark radiator backing mesh behind chrome louvers
    bm_add_curved_bar_z(bm, xs, 0.0, 0.34, 0.016, lambda x: nose_bow_z(x) + 0.022, mat_idx=1)

    # Top & bottom sculpted swept chrome surround bezel lips
    bm_add_curved_bar_z(bm, xs,  0.175, 0.028, 0.036, lambda x: nose_bow_z(x) - 0.004, mat_idx=0)
    bm_add_curved_bar_z(bm, xs, -0.175, 0.028, 0.036, lambda x: nose_bow_z(x) - 0.004, mat_idx=0)
    # 5 horizontal sculpted satin-chrome louver bars
    for row_y in (-0.115, -0.058, 0.0, 0.058, 0.115):
        xs_in = [-0.61 + 1.22 * (i / 10.0) for i in range(11)]
        bm_add_curved_bar_z(bm, xs_in, row_y, 0.018, 0.028, lambda x: nose_bow_z(x) - 0.002, mat_idx=0)
    # Left & right vertical tapered chrome side cheeks
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.635, 0.0, nose_bow_z(0.635) + 0.002), (0.030, 0.37, 0.038),
                     mat_idx=0, bevel_w=0.006)
    # Central original VietBus sculpted geometric diamond emblem badge (zero real trademarks!)
    zc = nose_bow_z(0.0) - 0.022
    bm_add_box_g(bm, (0.0, 0.01, zc + 0.008), (0.20, 0.11, 0.020), mat_idx=3, bevel_w=0.006)
    # Rotated diamond frame (45 deg)
    mat_d = Matrix.Translation(g2b(0.0, 0.01, zc - 0.004)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.068, 0.016, 0.068, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_d)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = 2
    mat_d2 = Matrix.Translation(g2b(0.0, 0.01, zc - 0.010)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.042, 0.012, 0.042, 1.0))
    ret2 = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_d2)
    for f in {f for v in ret2["verts"] for f in v.link_faces}:
        f.material_index = 3

    export_module("Mod_Grille_Chrome", bm, [m_chrome, m_dark, m_gold, m_teal], "mod_grille_chrome.glb", smooth=True)


# ---------------------------------------------------------------------------
# 2. Matte-Black Honeycomb Sport Grille + Orange Trim Blade (mod_grille_sport.glb)
# ---------------------------------------------------------------------------
def build_grille_sport():
    clear_scene_safely()
    m_black = make_mat("mat_sport_black", (0.042, 0.046, 0.052, 1.0), metallic=0.14, roughness=0.58)
    m_gun = make_mat("mat_sport_gunmetal", (0.14, 0.16, 0.19, 1.0), metallic=0.72, roughness=0.34)
    m_orange = make_mat("mat_sport_orange", (0.94, 0.34, 0.08, 1.0), metallic=0.22, roughness=0.22)

    bm = bmesh.new()
    xs = [-0.64 + 1.28 * (i / 12.0) for i in range(13)]
    # Matte black sport radiator core backing
    bm_add_curved_bar_z(bm, xs, 0.0, 0.34, 0.014, lambda x: nose_bow_z(x) + 0.024, mat_idx=0)
    # Sculpted gunmetal outer sport frame
    bm_add_curved_bar_z(bm, xs,  0.175, 0.030, 0.040, lambda x: nose_bow_z(x) - 0.004, mat_idx=1)
    bm_add_curved_bar_z(bm, xs, -0.175, 0.030, 0.040, lambda x: nose_bow_z(x) - 0.004, mat_idx=1)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.635, 0.0, nose_bow_z(0.635)), (0.034, 0.37, 0.042), mat_idx=1, bevel_w=0.008)

    # Diagonal lattice sport mesh ribs across curved face
    for xi in range(-5, 6):
        xc = xi * 0.105
        zc = nose_bow_z(xc) + 0.004
        for tilt in (32.0, -32.0):
            m_rib = Matrix.Translation(g2b(xc, 0.0, zc)) @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Diagonal((0.014, 0.020, 0.34, 1.0))
            ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m_rib)
            for f in {f for v in ret["verts"] for f in v.link_faces}:
                f.material_index = 0

    # Signature Sunset-Orange aerodynamic sport accent blade sweeping across lower-mid grille!
    xs_o = [-0.58 + 1.16 * (i / 10.0) for i in range(11)]
    bm_add_curved_bar_z(bm, xs_o, -0.075, 0.026, 0.038, lambda x: nose_bow_z(x) - 0.014, mat_idx=2)
    # Side vertical orange sport intake fangs
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.56, 0.02, nose_bow_z(0.56) - 0.010), (0.022, 0.24, 0.032), mat_idx=2, bevel_w=0.004)
    # Stealth dark-gunmetal geometric sport center bar
    bm_add_box_g(bm, (0.0, 0.04, nose_bow_z(0.0) - 0.016), (0.24, 0.072, 0.024), mat_idx=1, bevel_w=0.006)

    export_module("Mod_Grille_Sport", bm, [m_black, m_gun, m_orange], "mod_grille_sport.glb", smooth=True)


# ---------------------------------------------------------------------------
# 3. Aerodynamic Curved Sun Visor + 3 Glowing Amber LEDs (mod_sun_visor.glb)
# ---------------------------------------------------------------------------
def build_sun_visor():
    clear_scene_safely()
    m_teal = make_mat("mat_visor_body", (0.045, 0.31, 0.36, 1.0), metallic=0.25, roughness=0.20)
    m_dark = make_mat("mat_visor_under", (0.085, 0.092, 0.102, 1.0), metallic=0.05, roughness=0.72)
    m_orange = make_mat("mat_visor_accent", (0.94, 0.36, 0.08, 1.0), metallic=0.22, roughness=0.22)
    m_led = make_mat("mat_visor_amber_led", (1.0, 0.66, 0.10, 1.0), metallic=0.0, roughness=0.16,
                     emission=(1.0, 0.60, 0.06, 1.0), emission_strength=3.6)

    bm = bmesh.new()
    # Sculpted aerodynamic fiberglass sun visor hugging flush brow Socket_SunVisor (0.0, 3.10, -5.72)
    # Extends unmistakably ~20cm forward ahead of flush roof brow with curved wrap-around side cheeks!
    n_x = 20
    rings = []
    for i in range(n_x + 1):
        u = -1.0 + 2.0 * (i / n_x)  # -1..+1
        x = u * 1.19
        # Hugs curved windshield header & wraps cleanly back around rounded A-pillar shoulders
        z_back = 0.03 + 0.15 * (u * u)
        ext = 0.22 * (1.0 - 0.32 * (u * u)) + 0.04
        # Sculpted wrap-down side cheeks at outer corners
        y_drop = -0.095 * (abs(u) ** 2.6)
        pts = [
            (x,  0.105 + y_drop, z_back + 0.03),
            (x,  0.092 + y_drop, z_back - ext * 0.42),
            (x,  0.044 + y_drop, z_back - ext * 0.86),
            (x, -0.018 + y_drop, z_back - ext),
            (x, -0.042 + y_drop, z_back - ext * 0.90),
            (x, -0.018 + y_drop, z_back - ext * 0.45),
            (x,  0.025 + y_drop, z_back + 0.02),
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

    # 3 Vivid Glowing Amber LED Roof Clearance Marker Lights recessed along extended visor nose!
    for lx in (-0.32, 0.0, 0.32):
        u = lx / 1.19
        z_nose = 0.03 + 0.15 * (u * u) - (0.22 * (1.0 - 0.32 * (u * u)) + 0.04)
        bm_add_box_g(bm, (lx, 0.014, z_nose + 0.018), (0.105, 0.032, 0.024), mat_idx=1, bevel_w=0.004)
        bm_add_box_g(bm, (lx, 0.014, z_nose + 0.004), (0.084, 0.020, 0.016), mat_idx=3, bevel_w=0.003)

    export_module("Mod_SunVisor", bm, [m_teal, m_dark, m_orange, m_led], "mod_sun_visor.glb", smooth=True)


# ---------------------------------------------------------------------------
# 4. Glowing Route LED Board ("TP.HCM - DA LAT", mod_led_board.glb)
# ---------------------------------------------------------------------------
def build_led_board():
    clear_scene_safely()
    m_case = make_mat("mat_led_housing", (0.055, 0.062, 0.072, 1.0), metallic=0.32, roughness=0.52)
    m_screen = make_mat("mat_led_matrix", (1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.22,
                        image_path=LED_PNG, emission_strength=2.6, double_sided=True)

    bm = bmesh.new()
    # Slim beveled aluminum LED matrix housing (0.72m W x 0.18m H x 0.052m D)
    # Local origin (0,0,0) sits on Socket_LedBoard (lower-right inside windshield, facing -Z!)
    bm_add_box_g(bm, (0.0, 0.09, 0.026), (0.72, 0.18, 0.048), mat_idx=0, bevel_w=0.008, bevel_segs=2)
    # Dual slim mounting feet resting cleanly on passenger dashboard cowl
    for fx in (-0.24, 0.24):
        bm_add_box_g(bm, (fx, 0.006, 0.028), (0.08, 0.014, 0.075), mat_idx=0, bevel_w=0.002)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Front glowing LED matrix screen facing strictly -Z (out through windshield!)
    # When viewed from -Z looking toward +Z: screen-left is +X, screen-right is -X!
    hw, y0, y1, zf = 0.34, 0.016, 0.164, -0.001
    verts = [bm.verts.new(g2b(*p)) for p in ((hw, y0, zf), (-hw, y0, zf), (-hw, y1, zf), (hw, y1, zf))]
    f_led = bm.faces.new(verts)
    f_led.material_index = 1
    uv_l = bm.loops.layers.uv.verify()
    for lp, uv in zip(f_led.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_l].uv = uv
    bm.normal_update()
    if b2g(f_led.normal).z > 0.0:
        f_led.normal_flip()

    export_module("Mod_LedBoard", bm, [m_case, m_screen], "mod_led_board.glb",
                  smooth=True, recalc_normals=False)


# ---------------------------------------------------------------------------
# 5-8. Modular Wheel Rim GLBs (ALL outer decorative face pointing +X!)
# ---------------------------------------------------------------------------
def build_rim_alcoa_front():
    """Mirror-polished forged aluminum Alcoa 10-lug front coach rim (outer face +X)."""
    clear_scene_safely()
    m_alcoa = make_mat("mat_alcoa_polish", (0.90, 0.92, 0.95, 1.0), metallic=0.96, roughness=0.10)
    m_chrome = make_mat("mat_alcoa_chrome", (0.95, 0.96, 0.98, 1.0), metallic=0.98, roughness=0.07)
    m_dark = make_mat("mat_alcoa_recess", (0.045, 0.050, 0.056, 1.0), metallic=0.20, roughness=0.68)

    bm = bmesh.new()
    # Sculpted convex Alcoa forged aluminum front rim profile revolved around X axis!
    # Outer tire bead radius = 0.285m, front tire width = 0.30m (outer rim lip at x = +0.145m)
    prof = [
        (-0.125, 0.282),
        (-0.125, 0.268),
        ( 0.040, 0.262),
        ( 0.095, 0.256),
        ( 0.138, 0.284),  # sculpted outer rim flange bead lip
        ( 0.148, 0.284),
        ( 0.148, 0.266),
        ( 0.128, 0.242),  # smooth Alcoa bell curve
        ( 0.112, 0.195),
        ( 0.130, 0.145),  # raised bolt-circle shoulder
        ( 0.136, 0.105),
        ( 0.118, 0.092),
    ]
    bm_add_revolve_x(bm, prof, segs=24, mat_idx=0)
    # Machined polished central bearing hub cap dome (+X)
    cap_prof = [
        (0.118, 0.092), (0.148, 0.088), (0.166, 0.072), (0.172, 0.042), (0.174, 0.002)
    ]
    bm_add_revolve_x(bm, cap_prof, segs=18, mat_idx=1)

    # 10 iconic circular Alcoa ventilation hand-hole dark recesses + 10 chrome bullet lug nut caps!
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        # Hand hole at r = 0.212m
        hy, hz = math.sin(a) * 0.212, math.cos(a) * 0.212
        bm_add_cyl_g(bm, (0.119, hy, hz), 0.025, 0.024, 0.018, axis_g="X", segs=8, mat_idx=2)
        # Chrome hex lug nut cover at r = 0.136m (staggered 18 deg)
        al = a + math.pi / 10.0
        ly, lz = math.sin(al) * 0.136, math.cos(al) * 0.136
        bm_add_cyl_g(bm, (0.145, ly, lz), 0.014, 0.012, 0.032, axis_g="X", segs=6, mat_idx=1)

    export_module("Mod_Rim_Alcoa_Front", bm, [m_alcoa, m_chrome, m_dark], "mod_rim_alcoa_front.glb", smooth=True)


def build_rim_alcoa_rear():
    """Deep-dish sculpted dual-wheel Alcoa 10-lug rear coach alloy rim (outer face +X, bright sunlit dish)."""
    clear_scene_safely()
    m_alcoa = make_mat("mat_alcoa_polish", (0.91, 0.93, 0.96, 1.0), metallic=0.92, roughness=0.14)
    m_chrome = make_mat("mat_alcoa_chrome", (0.96, 0.97, 0.99, 1.0), metallic=0.96, roughness=0.09)
    m_dark = make_mat("mat_alcoa_recess", (0.045, 0.050, 0.056, 1.0), metallic=0.20, roughness=0.68)

    bm = bmesh.new()
    # Dual rear tires span x in [-0.285..+0.285]; sculpted forged Alcoa dish steps cleanly from +0.280 to +0.155
    # so sunlight catches the bright brushed aluminum cone, 10 ventilation holes, 10 chrome lug caps & hub!
    prof = [
        (-0.265, 0.280),
        ( 0.268, 0.280),
        ( 0.282, 0.284),  # outer bead lip
        ( 0.282, 0.262),
        ( 0.238, 0.242),  # bright sculpted stepped Alcoa outer cone
        ( 0.178, 0.214),
        ( 0.155, 0.178),  # bolt circle face
        ( 0.155, 0.096),
    ]
    bm_add_revolve_x(bm, prof, segs=24, mat_idx=0)
    # Heavy gleaming chrome planetary drive axle hub housing (+X)
    hub_prof = [
        (0.155, 0.096), (0.228, 0.092), (0.256, 0.080), (0.266, 0.062), (0.270, 0.002)
    ]
    bm_add_revolve_x(bm, hub_prof, segs=18, mat_idx=1)

    # 10 recessed cooling hand-holes on bright tapered cone + 10 gleaming chrome lug nut caps
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        hy, hz = math.sin(a) * 0.212, math.cos(a) * 0.212
        bm_add_cyl_g(bm, (0.194, hy, hz), 0.024, 0.022, 0.024, axis_g="X", segs=8, mat_idx=2)
        al = a + math.pi / 10.0
        ly, lz = math.sin(al) * 0.138, math.cos(al) * 0.138
        bm_add_cyl_g(bm, (0.178, ly, lz), 0.015, 0.013, 0.044, axis_g="X", segs=6, mat_idx=1)

    export_module("Mod_Rim_Alcoa_Rear", bm, [m_alcoa, m_chrome, m_dark], "mod_rim_alcoa_rear.glb", smooth=True)


def build_rim_standard_front():
    """Classic satin-silver commercial steel front bus rim with chrome hubcap (outer face +X)."""
    clear_scene_safely()
    m_steel = make_mat("mat_steel_silver", (0.68, 0.71, 0.75, 1.0), metallic=0.74, roughness=0.34)
    m_chrome = make_mat("mat_hub_chrome", (0.90, 0.92, 0.95, 1.0), metallic=0.95, roughness=0.12)
    m_dark = make_mat("mat_steel_dark", (0.06, 0.065, 0.072, 1.0), metallic=0.30, roughness=0.62)

    bm = bmesh.new()
    prof = [
        (-0.125, 0.280), (0.135, 0.282), (0.144, 0.280),
        (0.144, 0.264), (0.116, 0.240), (0.124, 0.155), (0.112, 0.095),
    ]
    bm_add_revolve_x(bm, prof, segs=28, mat_idx=0)
    # Contoured chrome center hubcap dome
    cap_prof = [
        (0.112, 0.098), (0.138, 0.094), (0.156, 0.072), (0.162, 0.032), (0.164, 0.002)
    ]
    bm_add_revolve_x(bm, cap_prof, segs=20, mat_idx=1)
    for i in range(8):
        a = 2.0 * math.pi * i / 8.0
        bm_add_cyl_g(bm, (0.116, math.sin(a) * 0.205, math.cos(a) * 0.205), 0.028, 0.026, 0.016, axis_g="X", segs=10, mat_idx=2)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        bm_add_cyl_g(bm, (0.132, math.sin(a) * 0.134, math.cos(a) * 0.134), 0.012, 0.012, 0.024, axis_g="X", segs=6, mat_idx=2)

    export_module("Mod_Rim_Standard_Front", bm, [m_steel, m_chrome, m_dark], "mod_rim_standard_front.glb", smooth=True)


def build_rim_standard_rear():
    """Classic heavy-duty satin-silver dual-rear steel rim with central axle cover (outer face +X)."""
    clear_scene_safely()
    m_steel = make_mat("mat_steel_silver", (0.66, 0.69, 0.73, 1.0), metallic=0.74, roughness=0.36)
    m_dark = make_mat("mat_steel_dark", (0.06, 0.065, 0.072, 1.0), metallic=0.30, roughness=0.62)

    bm = bmesh.new()
    prof = [
        (-0.265, 0.278), (0.272, 0.280), (0.280, 0.262),
        (0.195, 0.238), (0.105, 0.205), (0.088, 0.165), (0.088, 0.095),
    ]
    bm_add_revolve_x(bm, prof, segs=28, mat_idx=0)
    hub_prof = [
        (0.088, 0.096), (0.185, 0.090), (0.212, 0.074), (0.216, 0.002)
    ]
    bm_add_revolve_x(bm, hub_prof, segs=20, mat_idx=1)
    for i in range(8):
        a = 2.0 * math.pi * i / 8.0
        bm_add_cyl_g(bm, (0.145, math.sin(a) * 0.208, math.cos(a) * 0.208), 0.026, 0.024, 0.020, axis_g="X", segs=10, mat_idx=1)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        bm_add_cyl_g(bm, (0.106, math.sin(a) * 0.138, math.cos(a) * 0.138), 0.013, 0.013, 0.036, axis_g="X", segs=6, mat_idx=1)

    export_module("Mod_Rim_Standard_Rear", bm, [m_steel, m_dark], "mod_rim_standard_rear.glb", smooth=True)


def build_all_modules():
    build_grille_chrome()
    build_grille_sport()
    build_sun_visor()
    build_led_board()
    build_rim_alcoa_front()
    build_rim_alcoa_rear()
    build_rim_standard_front()
    build_rim_standard_rear()
    print("[MODULES] All 8 swappable modular bus GLBs exported cleanly.")


if __name__ == "__main__":
    build_all_modules()
