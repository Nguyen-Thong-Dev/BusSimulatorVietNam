#!/usr/bin/env python3
"""Render 4 Visual QA Contact Sheets of re-imported v0.2.0 World VN GLBs into _staging/world_vn_qa/.
NEVER writes anything into assets/. NEVER calls bpy.ops.wm.read_factory_settings().
"""

import math
import os
import sys
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import glb_common as gc


def setup_render_scene(sun_energy: float = 3.2, sky_col=(0.45, 0.62, 0.85), res_x: int = 1280, res_y: int = 720):
    gc.clear_scene_safely()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0
    scene.world = bpy.data.worlds.new("QA_World")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*sky_col, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Ensure all view-layer collections are visible
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = False
        lc.holdout = False
        lc.indirect_only = False

    # Sun light
    l_data = bpy.data.lights.new("Sun", type="SUN")
    l_data.energy = sun_energy
    l_obj = bpy.data.objects.new("Sun", l_data)
    bpy.context.collection.objects.link(l_obj)
    l_obj.rotation_euler = (math.radians(52), math.radians(15), math.radians(-35))

    # Neutral ground plane at Z = 0
    bpy.ops.mesh.primitive_plane_add(size=240.0, location=(0.0, 0.0, -0.01))
    gnd = bpy.context.active_object
    g_mat = bpy.data.materials.new("QA_Ground")
    g_mat.use_nodes = True
    g_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.28, 0.30, 0.27, 1.0)
    g_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
    gnd.data.materials.append(g_mat)


def import_glb_at(rel_path: str, loc_b=(0.0, 0.0, 0.0), rot_z_deg: float = 0.0):
    full = os.path.join(gc.WORLD_VN_DIR, *rel_path.split("/"))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=full)
    added = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in added if o.parent is None]
    for r in roots:
        r.rotation_mode = "XYZ"
        r.location = Vector(loc_b)
        r.rotation_euler.z += math.radians(rot_z_deg)
    return added


def render_from(cam_loc_b, target_b, out_name: str, lens: float = 38.0):
    cam_data = bpy.data.cameras.new("QA_Cam")
    cam_data.lens = lens
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("QA_Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector(cam_loc_b)
    direction = Vector(target_b) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    out_path = os.path.join(gc.QA_DIR, out_name)
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    print(f"[QA RENDER] Saved {out_path}")


def render_all_qa():
    # 1. Modular VN Buildings Street Lineup (front +Z in Godot = -Y in Blender!)
    setup_render_scene(sun_energy=3.4)
    import_glb_at("buildings/kit_vn_shophouse_a.glb", (-15.0, 0.0, 0.0))
    import_glb_at("buildings/kit_vn_shophouse_b.glb", ( -8.8, 0.0, 0.0))
    import_glb_at("buildings/kit_vn_shophouse_c.glb", ( -2.2, 0.0, 0.0))
    import_glb_at("buildings/kit_vn_shophouse_d.glb", (  5.2, 0.0, 0.0))
    import_glb_at("buildings/kit_vn_warehouse_suburban.glb", (19.5, 0.0, 0.0))
    render_from((2.5, -48.0, 12.0), (2.5, 0.0, 5.5), "qa_01_buildings.png", lens=32.0)

    # 2. Hero Ben Xe Mien Dong Moi Terminal + VN-OIL Gas Station (wider framing showing relocated price totem!)
    setup_render_scene(sun_energy=2.6, sky_col=(0.24, 0.34, 0.56))
    import_glb_at("landmarks/hero_bxmd_moi_terminal.glb", (-18.0, 4.0, 0.0))
    import_glb_at("landmarks/hero_vn_gas_station.glb", (26.0, 0.0, 0.0))
    render_from((7.0, -76.0, 18.0), (5.5, 2.0, 6.2), "qa_02_terminal_gas.png", lens=31.0)

    # 2b. Dedicated Close-Up Daytime + Nighttime QA of VN-OIL Gas Station (totem clearance & night LED glow!)
    setup_render_scene(sun_energy=2.8, sky_col=(0.40, 0.58, 0.82))
    import_glb_at("landmarks/hero_vn_gas_station.glb", (0.0, 0.0, 0.0))
    render_from((14.5, -24.0, 5.2), (4.5, -1.0, 3.3), "qa_05_gas_totem_day.png", lens=34.0)

    setup_render_scene(sun_energy=0.06, sky_col=(0.015, 0.022, 0.042))
    import_glb_at("landmarks/hero_vn_gas_station.glb", (0.0, 0.0, 0.0))
    render_from((11.5, -27.0, 4.6), (3.0, -1.0, 3.2), "qa_06_gas_station_night.png", lens=34.0)

    # 3. Hero Bridge Dong Nai Module (2 tiled spans!) + Overhead QCVN Gantry (both faces check!)
    setup_render_scene(sun_energy=3.0)
    # Remove ground plane so piers down to Y=-16m are clearly visible!
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    import_glb_at("landmarks/hero_bridge_dong_nai_module.glb", (0.0, 0.0, 0.0))
    import_glb_at("landmarks/hero_gantry_qcvn.glb", (0.0, -14.0, 0.0))
    import_glb_at("landmarks/hero_gantry_qcvn.glb", (0.0,  14.0, 0.0), rot_z_deg=180.0)
    render_from((34.0, -48.0, 14.0), (0.0, -2.0, 0.0), "qa_03_bridge_gantry.png", lens=30.0)

    # 4. Lowland Biome Foliage & Street Props Lineup
    setup_render_scene(sun_energy=3.2)
    import_glb_at("foliage/tree_vn_urban_shade.glb", (-7.5, 0.0, 0.0))
    import_glb_at("foliage/tree_vn_banana_cluster.glb", (-1.8, 0.0, 0.0))
    import_glb_at("foliage/shrub_vn_roadside.glb", (2.0, -1.2, 0.0))
    import_glb_at("props/prop_vn_utility_pole.glb", (5.5, 0.0, 0.0))
    import_glb_at("props/prop_vn_roadwork_barrier.glb", (9.2, -1.0, 0.0))
    render_from((1.5, -18.5, 4.8), (1.0, 0.0, 3.6), "qa_04_foliage_props.png", lens=34.0)


if __name__ == "__main__":
    render_all_qa()
