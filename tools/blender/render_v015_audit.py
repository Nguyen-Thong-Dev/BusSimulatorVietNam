#!/usr/bin/env python3
"""Blender 5.3 Cycles 6-Angle Visual Audit Renderer for v0.1.5 Unibody Sleeper Bus + Modular GLBs.

Imports the ACTUAL exported vn_sleeper_40.glb and mounts the ACTUAL exported modular GLBs onto
their Socket_* / Wheel_* nodes (matching Godot BusController.gd 1:1!) and renders 6 Cycles shots
into %TEMP% for visual inspection:
  1. audit_1_front34.png   - Front-3/4 exterior hero shot (Chrome Grille, Visor, LED Board, Alcoa Rims)
  2. audit_2_rear34.png    - Rear-3/4 exterior hero shot (Spoiler, Vertical LEDs, Flush Glass, Alcoa Rear)
  3. audit_3_wheeldoor.png - Side close-up on front circular wheel arch, Alcoa rim & front hydraulic door
  4. audit_4_cockpit1p.png - Exact 1P Driver Eye (-0.68, 2.20, -4.18) pitch -6.5 deg FOV 74 (1280x720)
  5. audit_5_dashclose.png - Close-up on 1P Dashboard (wood inlay, dash grain, 8 ISO switches, vents, wheel, stalks)
  6. audit_6_sport.png     - Sport variant check (Sport Matte-Black Honeycomb Grille + Carbon Dash Trim)
"""

import math
import os
import tempfile
import bpy
from mathutils import Vector, Euler

REPO_ROOT = r"C:\BusSimulatorVietNam"
BUS_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "vn_sleeper_40.glb")
MOD_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "modules")
CARBON_JPG = os.path.join(REPO_ROOT, "assets", "textures", "interior", "dash_trim_carbon.jpg")
OUT_DIR = tempfile.gettempdir()


def g2b(gx: float, gy: float, gz: float) -> Vector:
    return Vector((gx, -gz, gy))


def clear_scene():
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


def import_glb_parented(glb_path: str, parent_obj: bpy.types.Object, rot_z_rad: float = 0.0) -> list:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    added = [o for o in bpy.data.objects if o not in before]
    for o in added:
        if o.parent is None:
            o.parent = parent_obj
            o.location = Vector((0.0, 0.0, 0.0))
            o.rotation_mode = "XYZ"
            o.rotation_euler = Euler((0.0, 0.0, rot_z_rad), "XYZ")
    return added


def aim_camera(cam_obj, pos_g, target_g, fov_v_deg=45.0):
    cam_obj.data.sensor_fit = "VERTICAL"
    cam_obj.data.lens_unit = "FOV"
    cam_obj.data.angle = math.radians(fov_v_deg)
    p = g2b(*pos_g)
    t = g2b(*target_g)
    cam_obj.location = p
    direction = (t - p).normalized()
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def run_audit_renders():
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=BUS_GLB)

    def find_obj(name):
        return bpy.data.objects.get(name)

    # Mount default Luxury modules exactly as BusController.gd does!
    grille_objs = import_glb_parented(os.path.join(MOD_DIR, "mod_grille_chrome.glb"), find_obj("Socket_Grille"))
    import_glb_parented(os.path.join(MOD_DIR, "mod_sun_visor.glb"), find_obj("Socket_SunVisor"))
    import_glb_parented(os.path.join(MOD_DIR, "mod_led_board.glb"), find_obj("Socket_LedBoard"))

    # Mount Alcoa rims (Face +X on FR/RR rot=0; Face -X on FL/RL rot_z=PI in Blender = rot_y=PI in Godot!)
    import_glb_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_front.glb"), find_obj("Wheel_FR"), 0.0)
    import_glb_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_front.glb"), find_obj("Wheel_FL"), math.pi)
    import_glb_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_rear.glb"),  find_obj("Wheel_RR"), 0.0)
    import_glb_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_rear.glb"),  find_obj("Wheel_RL"), math.pi)

    # Add clean matte asphalt studio floor plane at Y = 0.000
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "AuditAsphaltFloor"
    m_fl = bpy.data.materials.new("AuditFloorMat")
    m_fl.use_nodes = True
    bsdf_f = m_fl.node_tree.nodes.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs["Base Color"].default_value = (0.14, 0.15, 0.16, 1.0)
        bsdf_f.inputs["Roughness"].default_value = 0.84
    floor.data.materials.append(m_fl)

    # Studio Vietnam sunlit sky + warm sun + gentle interior cab fill
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.cycles.use_denoising = True
    except Exception:
        pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = scene.world or bpy.data.worlds.new("AuditWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.50, 0.68, 0.85, 1.0)
        bg.inputs[1].default_value = 0.95

    sun_d = bpy.data.lights.new("AuditSun", type="SUN")
    sun_d.energy = 3.8
    sun_d.color = (1.0, 0.96, 0.88)
    sun_o = bpy.data.objects.new("AuditSun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(44), math.radians(16), math.radians(-38)), "XYZ")

    fill_d = bpy.data.lights.new("AuditCabFill", type="POINT")
    fill_d.energy = 42.0
    fill_d.shadow_soft_size = 0.55
    fill_o = bpy.data.objects.new("AuditCabFill", fill_d)
    bpy.context.collection.objects.link(fill_o)
    fill_o.location = g2b(-0.25, 2.50, -4.65)

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.clip_start = 0.05
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o

    def snap(fname):
        outp = os.path.join(OUT_DIR, fname)
        scene.render.filepath = outp
        bpy.ops.render.render(write_still=True)
        print(f"[AUDIT RENDER] {outp}")

    # 1. Front-3/4 exterior hero shot
    aim_camera(cam_o, (5.8, 2.15, -10.8), (0.0, 1.75, -1.2), fov_v_deg=34.0)
    snap("v015_audit_1_front34.png")

    # 2. Rear-3/4 exterior hero shot
    aim_camera(cam_o, (-6.2, 2.35, 10.6), (0.0, 1.75, 1.0), fov_v_deg=34.0)
    snap("v015_audit_2_rear34.png")

    # 3. Side close-up on front wheel arch, Alcoa rim & front hydraulic door
    aim_camera(cam_o, (4.3, 1.25, -4.55), (1.15, 1.15, -4.20), fov_v_deg=38.0)
    snap("v015_audit_3_wheeldoor.png")

    # 4. Exact 1P Driver Eye (-0.68, 2.20, -4.18), pitch -6.5 deg, FOV 74 deg (1280x720)!
    cam_d.sensor_fit = "VERTICAL"
    cam_d.lens_unit = "FOV"
    cam_d.angle = math.radians(74.0)
    cam_o.location = g2b(-0.68, 2.20, -4.18)
    cam_o.rotation_euler = Euler((math.radians(83.5), 0.0, 0.0), "XYZ")
    snap("v015_audit_4_cockpit1p.png")

    # 5. Close-up on 1P Dashboard (wood inlay, dash grain, 8 ISO switches, vents, 4-spoke wheel, stalks)
    aim_camera(cam_o, (-0.28, 2.02, -4.46), (-0.42, 1.72, -5.28), fov_v_deg=48.0)
    snap("v015_audit_5_dashclose.png")

    # 6. Sport variant check: Swap Chrome Grille -> Sport Honeycomb Grille & Wood Trim -> Woven Carbon!
    for o in grille_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    import_glb_parented(os.path.join(MOD_DIR, "mod_grille_sport.glb"), find_obj("Socket_Grille"))
    m_trim = bpy.data.materials.get("mat_dash_trim")
    if m_trim and m_trim.use_nodes:
        for node in m_trim.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                node.image = bpy.data.images.load(CARBON_JPG, check_existing=False)
    # Render Sport front nose close-up + Carbon dash check side-by-side (2 quick shots: 6a front sport, 6b carbon dash)
    aim_camera(cam_o, (3.2, 1.55, -8.8), (0.0, 1.15, -5.8), fov_v_deg=32.0)
    snap("v015_audit_6a_sport_grille.png")
    aim_camera(cam_o, (-0.12, 1.98, -4.55), (-0.18, 1.72, -5.30), fov_v_deg=42.0)
    snap("v015_audit_6b_carbon_dash.png")

    print("[AUDIT] All Cycles verification renders completed!")


if __name__ == "__main__":
    run_audit_renders()
