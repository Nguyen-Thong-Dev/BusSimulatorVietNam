"""Cockpit v2 preview: shared scene setup, fixed QA cameras, lighting rigs and render helper.

Run inside Blender 5.3 (via MCP exec). Never calls read_factory_settings().
Coordinates are Blender Z-up as produced by the Khronos glTF importer
(bus forward = +Y here = Godot -Z after export).
"""
import math
import os

import bpy
from mathutils import Vector, Euler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
GLB_SRC = os.path.join(ROOT, "assets", "models", "buses", "vn_bluesky_45.glb")
STAGE = os.path.join(ROOT, "_staging", "cockpit_v2")
RENDERS = os.path.join(STAGE, "renders")
TEX_DIR = os.path.join(STAGE, "textures")

EYE = Vector((-0.64, 4.18, 2.14))      # Anchor_CockpitEye
EYE_PITCH = -14.0                       # extras.pitch_deg
EYE_YAW = -2.0                          # extras.yaw_deg
WHEEL_PIVOT = Vector((-0.64, 4.84, 1.64))
# Godot steer axis (0, sin47, cos47) -> Blender (x, -z, y)
# afternoon sun from rear-left-high: enters the driver side window, rakes wheel + fascia
SUN_DIR = Vector((0.62, 0.60, -0.42)).normalized()
DAY_SKY = 0.20
DAY_SUN = 22.0
STEER_AXIS = Vector((0.0, -math.cos(math.radians(47.0)), math.sin(math.radians(47.0)))).normalized()

COCKPIT_NODES = [
    "Cockpit_Interior", "Dash_Trim_Inlay", "SteeringWheel", "Stalk_Left", "Stalk_Right",
    "Pedal_Gas", "Pedal_Brake", "GearLever", "ParkingBrakeLever", "Needle_Speed", "Needle_RPM",
    "Dash_LCD_Surface", "Dash_Backlight", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard",
    "Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder", "Seat_Driver",
]
PIVOT_CHECK = COCKPIT_NODES + ["Anchor_CockpitEye", "Mirror_L", "Mirror_R", "MirrorSurface_L", "MirrorSurface_R"]

# name: (location, look_at or None, pitch, yaw, vfov)
CAMERAS = {
    "01_1p_fov52_day": (EYE, None, EYE_PITCH, EYE_YAW, 52.0),
    "02_1p_fov52_night": (EYE, None, EYE_PITCH, EYE_YAW, 52.0),
    "03_wheel_closeup": (Vector((-0.43, 4.50, 1.96)), Vector((-0.68, 4.86, 1.62)), None, None, 40.0),
    "04_driver_seat": (Vector((0.05, 5.02, 1.98)), Vector((-0.64, 4.12, 1.30)), None, None, 50.0),
    "05_left_apillar_console": (EYE + Vector((0.05, 0.0, 0.0)), Vector((-1.12, 4.95, 1.45)), None, None, 52.0),
    "06_cluster_closeup": (Vector((-0.64, 4.98, 1.70)), Vector((-0.64, 5.42, 1.47)), None, None, 42.0),
}


def _set_engine_cycles(scene, samples=96):
    try:
        scene.render.engine = "CYCLES"
    except TypeError as exc:
        print("engine set failed", exc)
    cp = bpy.context.preferences.addons["cycles"].preferences
    try:
        cp.compute_device_type = "OPTIX"
        cp.get_devices()
        for d in cp.devices:
            d.use = d.type in ("OPTIX",)
        scene.cycles.device = "GPU"
    except Exception as exc:  # noqa: BLE001
        print("GPU setup failed, CPU fallback", exc)
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"


def ensure_cameras():
    col = bpy.data.collections.get("CV2_QA")
    if col is None:
        col = bpy.data.collections.new("CV2_QA")
        bpy.context.scene.collection.children.link(col)
    for name, (loc, tgt, pitch, yaw, vfov) in CAMERAS.items():
        cname = "CV2_CAM_" + name
        cam = bpy.data.objects.get(cname)
        if cam is None:
            cd = bpy.data.cameras.new(cname)
            cam = bpy.data.objects.new(cname, cd)
            col.objects.link(cam)
        cd = cam.data
        cd.sensor_fit = "VERTICAL"
        cd.angle_y = math.radians(vfov)
        cd.clip_start = 0.02
        cd.clip_end = 500.0
        cam.location = loc
        if tgt is not None:
            d = (tgt - loc).normalized()
            cam.rotation_mode = "QUATERNION"
            cam.rotation_quaternion = d.to_track_quat("-Z", "Y")
        else:
            cam.rotation_mode = "XYZ"
            cam.rotation_euler = Euler((math.radians(90.0 + pitch), 0.0, math.radians(yaw)), "XYZ")
    return col


def ensure_lighting(mode="day"):
    sc = bpy.context.scene
    world = bpy.data.worlds.get("CV2_World") or bpy.data.worlds.new("CV2_World")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    try:
        sky.sky_type = "MULTIPLE_SCATTERING"
    except Exception:  # noqa: BLE001
        pass
    try:
        sky.sun_elevation = math.radians(40.0)
        sky.sun_rotation = math.radians(150.0)
        sky.sun_disc = False
    except Exception:  # noqa: BLE001
        pass
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    sun = bpy.data.objects.get("CV2_Sun")
    if sun is None:
        ld = bpy.data.lights.new("CV2_Sun", "SUN")
        sun = bpy.data.objects.new("CV2_Sun", ld)
        bpy.data.collections["CV2_QA"].objects.link(sun)
    sun.data.angle = math.radians(1.2)
    # sun comes from front-left-high, rakes through windshield onto dash/wheel
    sun.rotation_mode = "QUATERNION"
    sun.rotation_quaternion = SUN_DIR.to_track_quat("-Z", "Y")
    night_lamp = bpy.data.objects.get("CV2_CabinDim")
    if night_lamp is None:
        ld = bpy.data.lights.new("CV2_CabinDim", "POINT")
        night_lamp = bpy.data.objects.new("CV2_CabinDim", ld)
        bpy.data.collections["CV2_QA"].objects.link(night_lamp)
    night_lamp.location = Vector((-0.55, 4.35, 2.85))
    night_lamp.data.shadow_soft_size = 0.25
    night_lamp.data.color = (1.0, 0.86, 0.68)
    if mode == "day":
        bg.inputs[1].default_value = DAY_SKY
        sun.data.energy = DAY_SUN
        sun.hide_render = False
        night_lamp.hide_render = True
    else:
        bg.inputs[1].default_value = 0.0035
        sun.hide_render = True
        night_lamp.hide_render = False
        night_lamp.data.energy = 4.0


def ensure_ground():
    gr = bpy.data.objects.get("CV2_Ground")
    if gr is None:
        me = bpy.data.meshes.new("CV2_Ground")
        s = 200.0
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        gr = bpy.data.objects.new("CV2_Ground", me)
        bpy.data.collections["CV2_QA"].objects.link(gr)
        m = bpy.data.materials.new("CV2_GroundMat")
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (0.16, 0.16, 0.16, 1.0)
        b.inputs["Roughness"].default_value = 0.9
        me.materials.append(m)
    return gr


def render_set(prefix, names=None, samples=96, scene_name=None):
    if scene_name:
        bpy.context.window.scene = bpy.data.scenes[scene_name]
    sc = bpy.context.scene
    _set_engine_cycles(sc, samples)
    ensure_cameras()
    ensure_ground()
    os.makedirs(RENDERS, exist_ok=True)
    out = []
    for name in (names or list(CAMERAS.keys())):
        ensure_lighting("night" if "night" in name else "day")
        sc.camera = bpy.data.objects["CV2_CAM_" + name]
        sc.render.filepath = os.path.join(RENDERS, f"{prefix}_{name}.png")
        bpy.ops.render.render(write_still=True)
        out.append(sc.render.filepath)
    ensure_lighting("day")
    return out


_QUEUE = []


def _tick():
    if not _QUEUE:
        return None
    prefix, name, samples, scn = _QUEUE.pop(0)
    try:
        render_set(prefix, [name], samples, scn)
    except Exception as exc:  # noqa: BLE001
        print("async render failed", name, exc)
    if not _QUEUE:
        with open(os.path.join(RENDERS, "_queue_done.txt"), "w", encoding="ascii") as fh:
            fh.write("done\n")
        return None
    return 0.5


def render_async(prefix, names=None, samples=96, scene_name=None):
    """Queue renders on a Blender timer so MCP calls return immediately (avoids 3 min MCP timeout)."""
    flag = os.path.join(RENDERS, "_queue_done.txt")
    if os.path.exists(flag):
        os.remove(flag)
    for n in (names or list(CAMERAS.keys())):
        _QUEUE.append((prefix, n, samples, scene_name))
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.5)
    return len(_QUEUE)


def snapshot_pivots():
    snap = {}
    for n in PIVOT_CHECK:
        o = bpy.data.objects.get(n)
        if o is None:
            snap[n] = None
            continue
        snap[n] = (
            tuple(o.matrix_world.translation),
            tuple(o.matrix_world.to_quaternion()),
            o.parent.name if o.parent else None,
        )
    return snap
