#!/usr/bin/env python3
"""Render a photorealistic, seamlessly tileable 2-Band 2.5D Distant Horizon Panorama Atlas
(1024x1024 Square PoT RGBA) for Bus Simulator Viet Nam v0.2.2 in Blender 5.3 Cycles.

Outputs (strictly aligned with ADR-0007 / ADR-0008):
  - _staging/world_vn_pbr_src/horizon_25d_urban_raw.png   (1024x512 Cycles RGBA)
  - _staging/world_vn_pbr_src/horizon_25d_river_raw.png   (1024x512 Cycles RGBA)
  - assets/world_vn/textures/vn_horizon_25d_albedo.png    (1024x1024 RGBA w/ 18-pass mipmap edge dilation)

Usage:
  1) Render both bands in Blender 5.3 Cycles:
       "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python tools/blender/world_vn/render_horizon_25d_atlas.py
  2) Post-process & combine via system Python (Pillow + NumPy):
       python tools/blender/world_vn/render_horizon_25d_atlas.py --postprocess

NEVER calls bpy.ops.wm.read_factory_settings(). Zero commercial brands, zero political symbols.
"""

import math
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
WORLD_VN_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
STAGING_SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
OUT_TEX_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")

RAW_URBAN_PATH = os.path.join(STAGING_SRC_DIR, "horizon_25d_urban_raw.png")
RAW_RIVER_PATH = os.path.join(STAGING_SRC_DIR, "horizon_25d_river_raw.png")
FINAL_ATLAS_PATH = os.path.join(OUT_TEX_DIR, "vn_horizon_25d_albedo.png")


# =============================================================================
# PART 1: BLENDER 5.3 CYCLES PANORAMA SCENE BUILDER & RENDERER
# =============================================================================
def _run_blender_renders():
    import bmesh
    import bpy
    from mathutils import Vector

    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import glb_common as gc

    os.makedirs(STAGING_SRC_DIR, exist_ok=True)
    os.makedirs(OUT_TEX_DIR, exist_ok=True)

    # Saigon / Dong Nai tropical daylight atmospheric perspective haze (linear RGB)
    HAZE_URBAN_LIN = (0.44, 0.57, 0.72, 1.0)
    HAZE_RIVER_LIN = (0.36, 0.51, 0.55, 1.0)

    def setup_cycles_scene(exposure: float = 0.22, samples: int = 64):
        gc.clear_scene_safely()
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.015
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 4
        scene.cycles.transparent_max_bounces = 48
        scene.render.film_transparent = True
        scene.render.use_compositing = False
        scene.render.use_sequencer = False
        scene.render.resolution_x = 1024
        scene.render.resolution_y = 512
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "8"
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "None"
        except Exception:
            pass
        scene.view_settings.exposure = exposure
        scene.view_settings.gamma = 1.0

        for lc in bpy.context.view_layer.layer_collection.children:
            lc.exclude = False
            lc.holdout = False
            lc.indirect_only = False

        # Tropical daylight sky dome (invisible to camera via film_transparent=True,
        # illuminates all building sides & canopy shadows with realistic Saigon sky bounce)
        world = bpy.data.worlds.new("Horizon_Tropical_World")
        scene.world = world
        nt = world.node_tree
        nt.nodes.clear()

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tex_coord.outputs["Generated"], sep_xyz.inputs["Vector"])

        ramp_sky = nt.nodes.new("ShaderNodeValToRGB")
        ramp_sky.color_ramp.elements[0].position = 0.0
        ramp_sky.color_ramp.elements[0].color = (0.76, 0.85, 0.96, 1.0)
        ramp_sky.color_ramp.elements[1].position = 0.65
        ramp_sky.color_ramp.elements[1].color = (0.34, 0.58, 0.94, 1.0)
        nt.links.new(sep_xyz.outputs["Z"], ramp_sky.inputs["Fac"])

        gt_zero = nt.nodes.new("ShaderNodeMath")
        gt_zero.operation = "GREATER_THAN"
        gt_zero.inputs[1].default_value = 0.0
        nt.links.new(sep_xyz.outputs["Z"], gt_zero.inputs[0])

        bg_sky = nt.nodes.new("ShaderNodeBackground")
        bg_sky.inputs["Strength"].default_value = 0.95
        nt.links.new(ramp_sky.outputs["Color"], bg_sky.inputs["Color"])

        bg_gnd = nt.nodes.new("ShaderNodeBackground")
        bg_gnd.inputs["Color"].default_value = (0.24, 0.34, 0.20, 1.0)
        bg_gnd.inputs["Strength"].default_value = 0.55

        mix_world = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(gt_zero.outputs["Value"], mix_world.inputs["Fac"])
        nt.links.new(bg_gnd.outputs["Background"], mix_world.inputs[1])
        nt.links.new(bg_sky.outputs["Background"], mix_world.inputs[2])

        out_w = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(mix_world.outputs["Shader"], out_w.inputs["Surface"])

        # Bright warm-neutral tropical Saigon afternoon sun from upper-front-left
        # Strong directional angle gives 3/4 buildings crisp sunlit fronts & atmospheric shaded flanks
        sun_data = bpy.data.lights.new("TropicalSun", type="SUN")
        sun_data.energy = 3.85
        sun_data.color = (1.0, 0.955, 0.87)
        sun_data.angle = math.radians(2.2)
        sun_obj = bpy.data.objects.new("TropicalSun", sun_data)
        bpy.context.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(44.0), math.radians(12.0), math.radians(-38.0))

        # Subtle cool opposite-side hemisphere lift (keeps shadowed side walls readable without flattening)
        fill_data = bpy.data.lights.new("SkyFill", type="SUN")
        fill_data.energy = 0.28
        fill_data.color = (0.72, 0.86, 1.0)
        fill_data.angle = math.radians(40.0)
        fill_data.use_shadow = False
        fill_obj = bpy.data.objects.new("SkyFill", fill_data)
        bpy.context.collection.objects.link(fill_obj)
        fill_obj.rotation_euler = (math.radians(56.0), math.radians(-16.0), math.radians(142.0))

        return scene

    def setup_ortho_camera(w_span: float, z_bottom: float = 0.0, cam_y: float = -180.0):
        h_span = w_span * 0.5  # 1024x512 = exact 2:1
        cam_data = bpy.data.cameras.new("HorizonOrthoCam")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = w_span
        cam_data.sensor_fit = "HORIZONTAL"
        cam_data.clip_start = 1.0
        cam_data.clip_end = 600.0
        cam = bpy.data.objects.new("HorizonOrthoCam", cam_data)
        bpy.context.collection.objects.link(cam)
        cam.location = Vector((0.0, cam_y, z_bottom + h_span * 0.5))
        cam.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        bpy.context.scene.camera = cam
        return cam

    def calibrate_material_for_daylight(
        mat,
        haze_strength: float,
        haze_col,
        is_foliage: bool,
        tint_rgb=(1.0, 1.0, 1.0),
        neutralize_sign_text: bool = False,
    ):
        """Daylight-calibrate imported GLB materials:
        - Disable daytime window emission
        - Optionally replace readable signboards on 360-tiled horizon landmarks with clean glass/cladding
        - Harden foliage alpha cutoff (0.45) to match Godot ALPHA_SCISSOR_THRESHOLD
        - Apply organic per-instance tint (e.g. subtle varied tropical foliage greens)
        - Apply subtle distance-based Saigon/Dong Nai aerial perspective haze
        """
        if not mat or not mat.node_tree:
            return
        nt = mat.node_tree
        bsdf = None
        for n in nt.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bsdf = n
                break
        if bsdf is None:
            return

        # 1. Disable daytime window emissive glow
        em_str = bsdf.inputs.get("Emission Strength")
        if em_str is not None:
            for lk in list(em_str.links):
                nt.links.remove(lk)
            em_str.default_value = 0.0

        # 2. Detect texture classes on this material
        has_foliage_tex = False
        has_sign_tex = False
        for n in nt.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                nm = n.image.name.lower()
                if "foliage_atlas" in nm:
                    has_foliage_tex = True
                if "signs_props" in nm:
                    has_sign_tex = True

        # Replace repeating readable text signs on distant tiled horizon buildings with clean glass/metal
        bc_inp = bsdf.inputs.get("Base Color")
        if neutralize_sign_text and has_sign_tex and bc_inp is not None:
            for lk in list(bc_inp.links):
                nt.links.remove(lk)
            bc_inp.default_value = (0.14, 0.25, 0.36, 1.0)
            r_inp = bsdf.inputs.get("Roughness")
            if r_inp is not None and not r_inp.is_linked:
                r_inp.default_value = 0.25

        # 3. Crisp foliage alpha scissor + vibrant tropical leaf shading
        alpha_inp = bsdf.inputs.get("Alpha")
        if (is_foliage or has_foliage_tex) and alpha_inp is not None and alpha_inp.is_linked:
            src_sock = alpha_inp.links[0].from_socket
            nt.links.remove(alpha_inp.links[0])
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.45
            nt.links.new(src_sock, gt.inputs[0])
            nt.links.new(gt.outputs["Value"], alpha_inp)
            r_inp = bsdf.inputs.get("Roughness")
            if r_inp is not None and not r_inp.is_linked:
                r_inp.default_value = 0.66
            spec_inp = bsdf.inputs.get("Specular IOR Level")
            if spec_inp is not None:
                spec_inp.default_value = 0.22

        # 4. Apply subtle organic tint multiplier (breaks clone uniformity on foliage/buildings)
        if bc_inp is not None and any(abs(c - 1.0) > 0.005 for c in tint_rgb):
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type = "RGBA"
            mul.blend_type = "MULTIPLY"
            mul.inputs["Factor"].default_value = 1.0
            mul.inputs["B"].default_value = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
            if bc_inp.is_linked:
                old_lk = bc_inp.links[0]
                src_s = old_lk.from_socket
                nt.links.remove(old_lk)
                nt.links.new(src_s, mul.inputs["A"])
            else:
                mul.inputs["A"].default_value = tuple(bc_inp.default_value)
            nt.links.new(mul.outputs["Result"], bc_inp)

        # 5. Subtle distance-based tropical Saigon / Dong Nai aerial perspective haze
        if haze_strength > 0.001 and bc_inp is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MIX"
            mix.inputs["Factor"].default_value = haze_strength
            mix.inputs["B"].default_value = haze_col
            if bc_inp.is_linked:
                old_lk = bc_inp.links[0]
                src_s = old_lk.from_socket
                nt.links.remove(old_lk)
                nt.links.new(src_s, mix.inputs["A"])
            else:
                mix.inputs["A"].default_value = tuple(bc_inp.default_value)
            nt.links.new(mix.outputs["Result"], bc_inp)

    template_cache = {}
    mat_variant_cache = {}

    def get_variant_mat(orig_mat, haze_strength: float, haze_col, is_foliage: bool, tint_rgb, neutralize_sign: bool):
        key = (
            orig_mat.name,
            round(haze_strength, 3),
            tuple(round(c, 3) for c in haze_col),
            is_foliage,
            tuple(round(c, 2) for c in tint_rgb),
            neutralize_sign,
        )
        if key in mat_variant_cache:
            return mat_variant_cache[key]
        m = orig_mat.copy()
        m.name = f"{orig_mat.name}_v{len(mat_variant_cache)}"
        calibrate_material_for_daylight(m, haze_strength, haze_col, is_foliage, tint_rgb, neutralize_sign)
        mat_variant_cache[key] = m
        return m

    def load_glb_template(rel_path: str):
        if rel_path in template_cache:
            return template_cache[rel_path]
        full_path = os.path.join(WORLD_VN_DIR, *rel_path.split("/"))
        assert os.path.isfile(full_path), f"Missing GLB: {full_path}"
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full_path)
        added = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        parts = []
        for o in added:
            if o.type == "MESH" and o.data is not None:
                parts.append((o.data, o.matrix_world.copy()))
        for o in added:
            bpy.data.objects.remove(o, do_unlink=True)
        template_cache[rel_path] = parts
        return parts

    def place_tiled_glb(
        rel_path: str,
        x: float,
        y: float,
        z: float,
        w_span: float,
        scale=(1.0, 1.0, 1.0),
        rot_z_deg: float = 0.0,
        tilt_x_deg: float = 0.0,
        tilt_y_deg: float = 0.0,
        haze: float = 0.0,
        haze_col=HAZE_URBAN_LIN,
        tint_rgb=(1.0, 1.0, 1.0),
        neutralize_sign: bool = False,
    ):
        """Place a GLB at (x, y, z) AND duplicate wrap-around copies at (x - w_span) and (x + w_span)
        so geometry, sunlight shadows, and AO wrap 100% seamlessly left-to-right."""
        if isinstance(scale, (int, float)):
            scale = (float(scale), float(scale), float(scale))
        is_foliage = rel_path.startswith("foliage/")
        parts = load_glb_template(rel_path)

        hazed_parts = []
        for mesh_data, local_mat in parts:
            m_copy = mesh_data.copy()
            for i in range(len(m_copy.materials)):
                if m_copy.materials[i] is not None:
                    m_copy.materials[i] = get_variant_mat(
                        m_copy.materials[i], haze, haze_col, is_foliage, tint_rgb, neutralize_sign
                    )
            hazed_parts.append((m_copy, local_mat))

        for tile_shift in (-w_span, 0.0, w_span):
            px = x + tile_shift
            if px < -w_span * 1.15 or px > w_span * 1.15:
                continue
            parent = bpy.data.objects.new(f"Inst_{os.path.basename(rel_path)}_{int(px)}", None)
            bpy.context.collection.objects.link(parent)
            parent.location = Vector((px, y, z))
            parent.rotation_mode = "XYZ"
            parent.rotation_euler = (
                math.radians(tilt_x_deg),
                math.radians(tilt_y_deg),
                math.radians(rot_z_deg),
            )
            parent.scale = Vector(scale)
            for idx, (m_data, local_mat) in enumerate(hazed_parts):
                child = bpy.data.objects.new(f"{parent.name}_m{idx}", m_data)
                bpy.context.collection.objects.link(child)
                child.parent = parent
                child.matrix_basis = local_mat

    def make_periodic_ridge_mesh(
        name: str,
        w_span: float,
        y_front: float,
        y_back: float,
        z_bottom: float,
        height_fn,
        mat,
        nx: int = 240,
        ny: int = 14,
    ):
        """Create a seamlessly periodic 3D undulating hill/embankment/foliage-backing mesh
        spanning [-1.5 * w_span, +1.5 * w_span] with exact period w_span."""
        bm = bmesh.new()
        x_min = -1.5 * w_span
        x_max = 1.5 * w_span
        total_nx = nx * 3
        grid = []
        for iy in range(ny + 1):
            ty = iy / float(ny)
            row = []
            for ix in range(total_nx + 1):
                u = ix / float(total_nx)
                x = x_min + u * (x_max - x_min)
                phase = (x / w_span) * 2.0 * math.pi
                y = y_front + ty * (y_back - y_front)
                ridge_h = height_fn(phase, ty)
                if iy == 0:
                    z = z_bottom
                else:
                    slope_f = math.pow(ty, 0.72)
                    z = z_bottom + (ridge_h - z_bottom) * slope_f
                v = bm.verts.new((x, y, z))
                row.append((v, x / w_span, ty))
            grid.append(row)

        uv_layer = bm.loops.layers.uv.verify()
        for iy in range(ny):
            for ix in range(total_nx):
                v00, u00, t00 = grid[iy][ix]
                v10, u10, t10 = grid[iy][ix + 1]
                v11, u11, t11 = grid[iy + 1][ix + 1]
                v01, u01, t01 = grid[iy + 1][ix]
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                for loop, (uu, vv) in zip(f.loops, ((u00, t00), (u10, t10), (u11, t11), (u01, t01))):
                    loop[uv_layer].uv = (uu * 6.0, vv * 2.0)

        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj

    def make_tropical_foliage_wall_mat(
        name: str,
        color_low,
        color_mid,
        color_high,
        haze_col,
        haze_top: float = 0.0,
        noise_scale: float = 0.14,
        bump_strength: float = 0.65,
    ):
        """Photorealistic tropical forested hillside / undergrowth material with periodic
        seamless multi-octave canopy mottling and natural aerial perspective gradient."""
        mat = bpy.data.materials.new(name)
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.92
        bsdf.inputs["Specular IOR Level"].default_value = 0.12
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tex_coord.outputs["UV"], sep_uv.inputs["Vector"])

        # Seamless circular UV mapping along X (cos/sin of 2*pi*x/w_span) -> ZERO seam!
        mul_tau = nt.nodes.new("ShaderNodeMath")
        mul_tau.operation = "MULTIPLY"
        mul_tau.inputs[1].default_value = 2.0 * math.pi / 6.0
        nt.links.new(sep_uv.outputs["X"], mul_tau.inputs[0])

        cos_u = nt.nodes.new("ShaderNodeMath")
        cos_u.operation = "COSINE"
        nt.links.new(mul_tau.outputs["Value"], cos_u.inputs[0])

        sin_u = nt.nodes.new("ShaderNodeMath")
        sin_u.operation = "SINE"
        nt.links.new(mul_tau.outputs["Value"], sin_u.inputs[0])

        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(cos_u.outputs["Value"], comb.inputs["X"])
        nt.links.new(sin_u.outputs["Value"], comb.inputs["Y"])
        nt.links.new(sep_uv.outputs["Y"], comb.inputs["Z"])

        noise_macro = nt.nodes.new("ShaderNodeTexNoise")
        noise_macro.inputs["Scale"].default_value = noise_scale * 22.0
        noise_macro.inputs["Detail"].default_value = 9.0
        noise_macro.inputs["Roughness"].default_value = 0.68
        nt.links.new(comb.outputs["Vector"], noise_macro.inputs["Vector"])

        noise_micro = nt.nodes.new("ShaderNodeTexNoise")
        noise_micro.inputs["Scale"].default_value = noise_scale * 130.0
        noise_micro.inputs["Detail"].default_value = 12.0
        noise_micro.inputs["Roughness"].default_value = 0.76
        nt.links.new(comb.outputs["Vector"], noise_micro.inputs["Vector"])

        mix_n = nt.nodes.new("ShaderNodeMix")
        mix_n.data_type = "FLOAT"
        mix_n.inputs["Factor"].default_value = 0.42
        nt.links.new(noise_macro.outputs["Fac"], mix_n.inputs["A"])
        nt.links.new(noise_micro.outputs["Fac"], mix_n.inputs["B"])

        ramp_col = nt.nodes.new("ShaderNodeValToRGB")
        ramp_col.color_ramp.elements[0].position = 0.24
        ramp_col.color_ramp.elements[0].color = color_low
        e_mid = ramp_col.color_ramp.elements.new(0.52)
        e_mid.color = color_mid
        ramp_col.color_ramp.elements[2].position = 0.78
        ramp_col.color_ramp.elements[2].color = color_high
        nt.links.new(mix_n.outputs["Result"], ramp_col.inputs["Fac"])

        if haze_top > 0.001:
            mul_v = nt.nodes.new("ShaderNodeMath")
            mul_v.operation = "MULTIPLY"
            mul_v.inputs[1].default_value = haze_top * 0.55
            nt.links.new(sep_uv.outputs["Y"], mul_v.inputs[0])

            clamp_h = nt.nodes.new("ShaderNodeClamp")
            clamp_h.inputs["Min"].default_value = haze_top * 0.28
            clamp_h.inputs["Max"].default_value = haze_top
            nt.links.new(mul_v.outputs["Value"], clamp_h.inputs["Value"])

            mix_haze = nt.nodes.new("ShaderNodeMix")
            mix_haze.data_type = "RGBA"
            nt.links.new(clamp_h.outputs["Result"], mix_haze.inputs["Factor"])
            nt.links.new(ramp_col.outputs["Color"], mix_haze.inputs["A"])
            mix_haze.inputs["B"].default_value = haze_col
            nt.links.new(mix_haze.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(ramp_col.outputs["Color"], bsdf.inputs["Base Color"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.55
        nt.links.new(mix_n.outputs["Result"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        return mat

    # Subtle tropical foliage color tints so adjacent crowns look organically diverse
    FOLIAGE_TINTS = (
        (1.04, 1.06, 0.92),  # sunlit warm emerald
        (0.84, 0.94, 0.80),  # deep tropical banyan green
        (1.10, 1.04, 0.84),  # warm golden-olive sunlit crown
        (0.92, 1.02, 0.90),  # rich rainforest green
        (0.78, 0.88, 0.76),  # shaded deep canopy green
        (1.00, 1.00, 0.95),  # neutral natural leaf
    )

    # -------------------------------------------------------------------------
    # BAND 1: ORGANIC LOWLAND VIETNAMESE SUBURBAN / KCN & MISTY HILLS HORIZON (1024x512)
    # v0.2.27 ADR-0008 Rev 6.6: Eliminates giant sharp pale-blue skyscraper cutouts!
    # Multi-tier silhouette: foreground dense tropical canopy + undulating low/mid VN rooftops
    # nestled among foliage -> soft misty forested rolling hills (~32-40% height, >=54% clean sky!).
    # -------------------------------------------------------------------------
    def render_band_urban():
        print("=== [BAND 1/2] Building Organic Lowland VN Rooflines, Canopy & Misty Hills Horizon (v0.2.27) ===")
        template_cache.clear()
        mat_variant_cache.clear()

        W_SPAN = 180.0  # H_SPAN = 90.0 m (Z in [0..90 m]; bottom 18% = 16.2 m; soft hills crest 28..37m -> >=55% clean sky!)
        scene = setup_cycles_scene(exposure=0.20, samples=64)
        setup_ortho_camera(W_SPAN, z_bottom=0.0, cam_y=-175.0)

        # 1. FAR BACKGROUND SOFT MISTY FORESTED HILLS (Y = 104..148 m, Z = -4..28..36.5 m = 31..40.5% height!)
        # Replaces tall rectangular pale-blue towers with natural rolling Dong Nai / Thu Duc wooded hills
        # whose warm-olive-to-haze-blue ridge contour dissolves seamlessly into AgX daylight sky & DEM plains!
        mat_urban_far_hills = make_tropical_foliage_wall_mat(
            "Urban_Far_Misty_Hills",
            color_low=(0.042, 0.088, 0.048, 1.0),
            color_mid=(0.078, 0.135, 0.076, 1.0),
            color_high=(0.132, 0.190, 0.118, 1.0),
            haze_col=HAZE_URBAN_LIN,
            haze_top=0.44,
            noise_scale=0.16,
            bump_strength=0.76,
        )
        make_periodic_ridge_mesh(
            "Urban_Far_Misty_Hills_Mesh",
            W_SPAN,
            y_front=102.0,
            y_back=148.0,
            z_bottom=-4.0,
            height_fn=lambda ph, ty: (
                30.5
                + 3.6 * math.sin(ph * 1.0 + 0.5)
                + 2.2 * math.cos(ph * 2.0 - 0.8)
                + 1.4 * math.sin(ph * 3.0 + 1.4)
                + 0.8 * math.cos(ph * 5.0 + 0.3)
                + (0.65 * math.sin(ph * 25.0) + 0.42 * math.cos(ph * 43.0 + 0.6) + 0.28 * math.sin(ph * 69.0)) * ty
            ),
            mat=mat_urban_far_hills,
            nx=320,
            ny=16,
        )

        # Secondary mid-distant wooded ridge (Y = 76..102 m, Z = -4..23..28.5 m) softening roofline transitions
        mat_urban_mid_ridge = make_tropical_foliage_wall_mat(
            "Urban_Mid_Wooded_Ridge",
            color_low=(0.032, 0.076, 0.032, 1.0),
            color_mid=(0.062, 0.128, 0.052, 1.0),
            color_high=(0.108, 0.184, 0.078, 1.0),
            haze_col=HAZE_URBAN_LIN,
            haze_top=0.26,
            noise_scale=0.20,
            bump_strength=0.80,
        )
        make_periodic_ridge_mesh(
            "Urban_Mid_Wooded_Ridge_Mesh",
            W_SPAN,
            y_front=74.0,
            y_back=102.0,
            z_bottom=-4.0,
            height_fn=lambda ph, ty: (
                24.8
                + 2.4 * math.cos(ph * 1.0 - 0.7)
                + 1.5 * math.sin(ph * 2.0 + 1.2)
                + 0.9 * math.cos(ph * 4.0 + 0.5)
                + (0.52 * math.sin(ph * 29.0 + 0.3) + 0.32 * math.cos(ph * 55.0)) * ty
            ),
            mat=mat_urban_mid_ridge,
            nx=280,
            ny=12,
        )

        # Soft distant 3D woodland tree crowns along the misty hill crest so top edge is 100% feathery organic foliage!
        for i in range(16):
            hx = -90.0 + (i + 0.42) * (W_SPAN / 16.0)
            ph = (hx / W_SPAN) * 2.0 * math.pi
            ridge_z = 21.5 + 2.8 * math.sin(ph + 0.5) + 1.6 * math.cos(ph * 2.0 - 0.8)
            rel = "foliage/forest_vn_hill_grove.glb" if i % 2 == 0 else "foliage/kit_vn_riverbank_treeline_grove.glb"
            sc = 1.06 + 0.20 * math.sin(i * 1.7)
            place_tiled_glb(
                rel,
                hx,
                96.0 + (i % 3) * 4.0,
                ridge_z,
                W_SPAN,
                scale=(sc * 1.24, sc, sc * 0.95),
                rot_z_deg=(i * 53.0) % 360.0,
                haze=0.32,
                haze_col=HAZE_URBAN_LIN,
                tint_rgb=FOLIAGE_TINTS[i % len(FOLIAGE_TINTS)],
            )

        # 2. MIDGROUND LOW-PROFILE VIETNAMESE ROOFTOP & KCN LAYER (Y = 42..66 m, max <=23m -> nestled organically under misty hills!)
        # Zero giant flat-roofed skyscrapers; only authentic low/mid shophouses, tiled roofs, sawtooth factories & leafy clusters!
        urban_mg = [
            ("buildings/kit_vn_belt3_cluster_urban.glb",           -78.0, 56.0, 6.2, (1.12, 1.12, 1.08),   4.0, 0.14, (1.01, 0.99, 0.94)),
            ("buildings/kit_vn_bienhoa_terrace_3f_balcony.glb",    -58.0, 44.0, 6.0, (1.16, 1.16, 1.14),  10.0, 0.08, (1.02, 0.98, 0.93)),
            ("buildings/kit_vn_house_2f_thai_roof.glb",            -44.0, 43.0, 6.6, (1.28, 1.28, 1.28),  -8.0, 0.07, (1.04, 0.99, 0.92)),
            ("buildings/kit_vn_townhouse_a.glb",                   -31.0, 42.0, 6.2, (1.18, 1.18, 1.15),   8.0, 0.07, (1.01, 0.99, 0.95)),
            ("buildings/kit_vn_townhouse_b.glb",                   -22.0, 44.0, 6.0, (1.14, 1.14, 1.12), -10.0, 0.08, (0.99, 0.99, 0.98)),
            ("buildings/kit_vn_house_2f_thai_roof.glb",            -11.0, 42.0, 6.8, (1.24, 1.24, 1.26),   6.0, 0.07, (1.03, 0.98, 0.91)),
            ("buildings/kit_vn_belt3_kcn_industrial_cluster.glb",   12.0, 58.0, 6.2, (1.12, 1.12, 1.08),  -5.0, 0.14, (0.99, 0.99, 0.98)),
            ("buildings/kit_vn_kcn_factory_white_tall.glb",         30.0, 48.0, 6.0, (1.10, 1.10, 1.06),  -9.0, 0.10, (0.98, 0.98, 0.96)),
            ("buildings/kit_vn_belt3_port_horizon.glb",             50.0, 56.0, 6.2, (1.08, 1.08, 1.04),   5.0, 0.13, (0.99, 0.99, 0.97)),
            ("buildings/kit_vn_townhouse_c.glb",                    62.0, 42.0, 6.6, (1.22, 1.22, 1.20), -11.0, 0.07, (1.03, 0.98, 0.93)),
            ("buildings/kit_vn_kcn_solar_factory_silos.glb",        76.0, 48.0, 6.2, (1.10, 1.10, 1.08),   8.0, 0.11, (0.99, 0.99, 0.98)),
            ("buildings/kit_vn_house_2f_thai_roof.glb",             89.0, 43.0, 6.4, (1.22, 1.22, 1.22),  12.0, 0.08, (1.02, 0.98, 0.92)),
        ]
        for rel, x, y, z, sc, rz, hz, t_rgb in urban_mg:
            place_tiled_glb(
                rel, x, y, z, W_SPAN, scale=sc, rot_z_deg=rz, haze=hz, haze_col=HAZE_URBAN_LIN,
                tint_rgb=t_rgb, neutralize_sign=True,
            )

        # Interlocking midground leafy woodland groves weaving organically BETWEEN low rooftops!
        for i in range(10):
            mx = -90.0 + (i + 0.50) * (W_SPAN / 10.0)
            sc = 1.08 + 0.22 * math.cos(i * 1.9 + 0.4)
            rel = "foliage/tree_vn_banyan_dense.glb" if i % 2 == 0 else "foliage/forest_vn_hill_grove.glb"
            place_tiled_glb(
                rel,
                mx,
                50.0 + (i % 3) * 3.0,
                7.2 + (i % 2) * 1.8,
                W_SPAN,
                scale=(sc * 1.18, sc, sc * 1.06),
                rot_z_deg=(i * 67.0 + 21.0) % 360.0,
                haze=0.10,
                haze_col=HAZE_URBAN_LIN,
                tint_rgb=FOLIAGE_TINTS[(i + 2) % len(FOLIAGE_TINTS)],
            )

        # 3. SOLID OPAQUE HORIZON GROUND BACKING BEHIND MIDGROUND (Y = 66..74 m, Z = -2..16.8 m = 18.7% height)
        # Guarantees 100.0% solid alpha=255 across bottom 18% with zero pinholes while keeping midground unobstructed!
        mat_deep_hedge = make_tropical_foliage_wall_mat(
            "Urban_Deep_Canopy_Backdrop",
            color_low=(0.022, 0.056, 0.018, 1.0),
            color_mid=(0.048, 0.105, 0.034, 1.0),
            color_high=(0.095, 0.165, 0.058, 1.0),
            haze_col=HAZE_URBAN_LIN,
            haze_top=0.08,
            noise_scale=0.18,
            bump_strength=0.68,
        )
        make_periodic_ridge_mesh(
            "Urban_Backdrop_Base",
            W_SPAN,
            y_front=64.0,
            y_back=73.0,
            z_bottom=-2.0,
            height_fn=lambda ph, ty: 16.9 + 0.55 * math.sin(ph * 3.0 + 0.4) + 0.35 * math.cos(ph * 7.0),
            mat=mat_deep_hedge,
            nx=180,
            ny=8,
        )

        # Low lush dark tropical undergrowth bank right behind foreground trunks (Z = -2..9.2 m)
        mat_undergrowth = make_tropical_foliage_wall_mat(
            "Urban_Fg_Undergrowth",
            color_low=(0.018, 0.045, 0.014, 1.0),
            color_mid=(0.042, 0.094, 0.028, 1.0),
            color_high=(0.085, 0.148, 0.044, 1.0),
            haze_col=HAZE_URBAN_LIN,
            haze_top=0.0,
            noise_scale=0.26,
            bump_strength=0.75,
        )
        make_periodic_ridge_mesh(
            "Urban_Fg_Undergrowth_Mesh",
            W_SPAN,
            y_front=25.0,
            y_back=33.0,
            z_bottom=-2.0,
            height_fn=lambda ph, ty: 8.8 + 1.1 * math.sin(ph * 4.0) + 0.6 * math.cos(ph * 9.0 + 1.1),
            mat=mat_undergrowth,
            nx=180,
            ny=8,
        )

        # 4. FOREGROUND SOLID LUSH TROPICAL TREE CANOPY (organic undulating heights + rich green variety!)
        # Back grove clusters (varied scales so the treeline undulates naturally between 11m and 19m!)
        for i in range(11):
            gx = -90.0 + (i + 0.42) * (W_SPAN / 11.0)
            wave = 0.24 * math.sin(i * 1.6 + 0.3) + 0.14 * math.cos(i * 2.9)
            sc = 1.02 + wave
            rz = (i * 53.0 + 14.0) % 360.0
            place_tiled_glb(
                "foliage/forest_vn_hill_grove.glb",
                gx,
                21.0 + (i % 3) * 2.2,
                0.2 + max(0.0, wave * 4.0),
                W_SPAN,
                scale=(sc * 1.12, sc, sc * 1.04),
                rot_z_deg=rz,
                haze=0.01,
                haze_col=HAZE_URBAN_LIN,
                tint_rgb=FOLIAGE_TINTS[i % len(FOLIAGE_TINTS)],
            )

        # Front sunlit tropical tree belt: irregular organic spacing, varied heights (10..18m), diverse foliage tints
        fg_urban_trees = [
            # (rel, x, y, z, scale_xyz, rot_z, tint_idx)
            ("foliage/tree_vn_banyan_dense.glb",       -84.0, 12.0, -0.4, (1.36, 1.20, 1.28),  22.0, 1),
            ("foliage/tree_vn_oil_shade.glb",          -74.5, 16.5,  0.4, (1.32, 1.15, 1.48),  95.0, 0),
            ("foliage/tree_vn_terminalia_canopy.glb",  -66.0, 10.5, -1.6, (1.15, 1.05, 0.98), 165.0, 2),
            ("foliage/tree_vn_banyan_dense.glb",       -56.0, 13.5, -0.8, (1.28, 1.12, 1.12), 240.0, 3),
            ("foliage/forest_vn_hill_grove.glb",       -45.5, 15.0, -1.2, (1.02, 0.95, 1.08),  40.0, 4),
            ("foliage/tree_vn_oil_shade.glb",          -36.0, 11.0,  0.6, (1.42, 1.22, 1.56), 130.0, 0),
            ("foliage/tree_vn_terminalia_canopy.glb",  -27.0, 14.0, -1.8, (1.18, 1.05, 0.96), 290.0, 1),
            ("foliage/tree_vn_banyan_dense.glb",       -17.5, 10.0, -0.6, (1.38, 1.18, 1.22),  68.0, 2),
            ("foliage/tree_vn_oil_shade.glb",           -7.5, 16.0,  0.2, (1.22, 1.10, 1.32), 188.0, 4),
            ("foliage/tree_vn_terminalia_canopy.glb",    2.0, 12.0, -1.0, (1.35, 1.15, 1.24), 312.0, 3),
            ("foliage/tree_vn_banyan_dense.glb",        12.5, 14.5, -1.8, (1.16, 1.04, 0.98), 105.0, 0),
            ("foliage/forest_vn_hill_grove.glb",        22.0, 16.0, -0.6, (1.08, 1.00, 1.16), 215.0, 1),
            ("foliage/tree_vn_oil_shade.glb",           32.0, 11.5,  0.8, (1.38, 1.20, 1.62),  52.0, 2),
            ("foliage/tree_vn_terminalia_canopy.glb",   41.5, 13.0, -1.4, (1.22, 1.10, 1.05), 174.0, 4),
            ("foliage/tree_vn_banyan_dense.glb",        51.0, 10.5, -0.5, (1.40, 1.20, 1.32), 278.0, 0),
            ("foliage/tree_vn_oil_shade.glb",           61.0, 15.0, -0.8, (1.18, 1.08, 1.20),  15.0, 3),
            ("foliage/tree_vn_terminalia_canopy.glb",   70.5, 12.0,  0.2, (1.32, 1.18, 1.36), 142.0, 1),
            ("foliage/tree_vn_banyan_dense.glb",        80.5, 11.0, -1.2, (1.26, 1.12, 1.10), 232.0, 2),
            ("foliage/forest_vn_hill_grove.glb",        89.0, 14.5, -1.4, (1.05, 0.96, 1.02),  84.0, 4),
        ]
        for rel, x, y, z, sc, rz, tidx in fg_urban_trees:
            place_tiled_glb(
                rel, x, y, z, W_SPAN, scale=sc, rot_z_deg=rz, haze=0.0, haze_col=HAZE_URBAN_LIN,
                tint_rgb=FOLIAGE_TINTS[tidx % len(FOLIAGE_TINTS)],
            )

        # Organic deep leafy skirting along Z = 0..6 m (varied wide overlapping groves, zero repetitive spheres!)
        for i in range(13):
            sx = -90.0 + (i + 0.35 + 0.12 * math.sin(i * 2.1)) * (W_SPAN / 13.0)
            rel = "foliage/forest_vn_hill_grove.glb" if i % 2 == 0 else "foliage/tree_vn_terminalia_canopy.glb"
            s = 0.92 + 0.22 * math.cos(i * 1.8)
            place_tiled_glb(
                rel,
                sx,
                5.5 + (i % 3) * 1.4,
                -4.2 + 0.8 * math.sin(i * 2.3),
                W_SPAN,
                scale=(s * 1.30, s * 0.95, s * 0.88),
                rot_z_deg=(i * 77.0) % 360.0,
                haze=0.0,
                haze_col=HAZE_URBAN_LIN,
                tint_rgb=FOLIAGE_TINTS[(i + 2) % len(FOLIAGE_TINTS)],
            )

        scene.render.filepath = RAW_URBAN_PATH
        bpy.ops.render.render(write_still=True)
        print(f"[CYCLES] Saved Band 1 Urban -> {RAW_URBAN_PATH}")

    # -------------------------------------------------------------------------
    # BAND 2: DONG NAI TROPICAL RIVERBANKS, WOODLAND & DISTANT LOW HILLS (1024x512)
    # -------------------------------------------------------------------------
    def render_band_river():
        print("=== [BAND 2/2] Building Dong Nai Tropical Riverbanks, Woodland & Low Hills ===")
        template_cache.clear()
        mat_variant_cache.clear()

        W_SPAN = 128.0  # H_SPAN = 64.0 m (Z in [0..64 m]; bottom 25% = 16.0 m; hills ~42..46% = 27..29.5 m)
        scene = setup_cycles_scene(exposure=0.22, samples=64)
        setup_ortho_camera(W_SPAN, z_bottom=0.0, cam_y=-155.0)

        # 1. FAR BACKGROUND GENTLE MISTY GREEN FORESTED HILL RIDGE (Y = 92..124 m, solid Z=-4..~24..28.5m = 38..45% height!)
        # High-frequency periodic vertex micro-displacement simulates distant jungle treetop contour (NO smooth CG dome!)
        mat_far_hills = make_tropical_foliage_wall_mat(
            "DongNai_Far_Misty_Hills",
            color_low=(0.036, 0.095, 0.044, 1.0),
            color_mid=(0.072, 0.150, 0.068, 1.0),
            color_high=(0.128, 0.218, 0.096, 1.0),
            haze_col=HAZE_RIVER_LIN,
            haze_top=0.30,
            noise_scale=0.18,
            bump_strength=0.80,
        )
        make_periodic_ridge_mesh(
            "DongNai_Far_Hills_Mesh",
            W_SPAN,
            y_front=88.0,
            y_back=124.0,
            z_bottom=-4.0,
            height_fn=lambda ph, ty: (
                25.8
                + 2.4 * math.sin(ph * 1.0 + 0.6)
                + 1.6 * math.cos(ph * 2.0 - 0.9)
                + 1.1 * math.sin(ph * 3.0 + 1.5)
                + 0.6 * math.cos(ph * 5.0 + 0.2)
                # Fine periodic forested treetop micro-undulation on the horizon crest
                + (0.55 * math.sin(ph * 23.0) + 0.38 * math.cos(ph * 41.0 + 0.7) + 0.24 * math.sin(ph * 67.0)) * ty
            ),
            mat=mat_far_hills,
            nx=320,
            ny=16,
        )

        # Secondary mid-distant wooded ridge (Y = 66..88 m, Z=-4..~21..24.5 m) for lush layered valley depth!
        mat_mid_hills = make_tropical_foliage_wall_mat(
            "DongNai_Mid_Wooded_Ridge",
            color_low=(0.028, 0.078, 0.028, 1.0),
            color_mid=(0.062, 0.138, 0.048, 1.0),
            color_high=(0.115, 0.205, 0.072, 1.0),
            haze_col=HAZE_RIVER_LIN,
            haze_top=0.17,
            noise_scale=0.22,
            bump_strength=0.85,
        )
        make_periodic_ridge_mesh(
            "DongNai_Mid_Ridge_Mesh",
            W_SPAN,
            y_front=64.0,
            y_back=88.0,
            z_bottom=-4.0,
            height_fn=lambda ph, ty: (
                21.2
                + 2.1 * math.cos(ph * 1.0 - 0.5)
                + 1.4 * math.sin(ph * 2.0 + 1.1)
                + 0.8 * math.cos(ph * 4.0 + 0.4)
                + (0.48 * math.sin(ph * 29.0 + 0.4) + 0.30 * math.cos(ph * 53.0)) * ty
            ),
            mat=mat_mid_hills,
            nx=280,
            ny=12,
        )

        # Misty distant 3D forest crowns perched along the hill ridges so the entire horizon silhouette is 100% organic foliage!
        for i in range(14):
            hx = -64.0 + (i + 0.45) * (W_SPAN / 14.0)
            ph = (hx / W_SPAN) * 2.0 * math.pi
            ridge_z = 16.5 + 2.0 * math.sin(ph + 0.6) + 1.2 * math.cos(ph * 2.0 - 0.9)
            rel = "foliage/forest_vn_hill_grove.glb" if i % 2 == 0 else "foliage/kit_vn_riverbank_treeline_grove.glb"
            sc = 1.02 + 0.20 * math.sin(i * 1.9)
            place_tiled_glb(
                rel,
                hx,
                84.0 + (i % 3) * 4.0,
                ridge_z,
                W_SPAN,
                scale=(sc * 1.22, sc, sc * 0.92),
                rot_z_deg=(i * 59.0) % 360.0,
                haze=0.24,
                haze_col=HAZE_RIVER_LIN,
                tint_rgb=FOLIAGE_TINTS[i % len(FOLIAGE_TINTS)],
            )

        # Mid-slope woodland groves (Y = 44..60 m)
        for i in range(13):
            mx = -64.0 + (i + 0.25) * (W_SPAN / 13.0)
            rel = "foliage/kit_vn_riverbank_treeline_grove.glb" if i % 2 == 0 else "foliage/forest_vn_hill_grove.glb"
            sc = 1.12 + 0.22 * math.cos(i * 2.1)
            place_tiled_glb(
                rel,
                mx,
                46.0 + (i % 3) * 4.0,
                7.0 + (i % 3) * 1.6,
                W_SPAN,
                scale=(sc * 1.14, sc, sc * 1.08),
                rot_z_deg=(i * 73.0 + 18.0) % 360.0,
                haze=0.08,
                haze_col=HAZE_RIVER_LIN,
                tint_rgb=FOLIAGE_TINTS[(i + 1) % len(FOLIAGE_TINTS)],
            )

        # 2. SCATTERED DISTANT VIETNAMESE RIVERSIDE HOUSES / WAREHOUSES (peeking organically through palms & greenery!)
        # Angled naturally with neutralized signs so only authentic rural Vietnamese roofs & upper walls peek through!
        river_houses = [
            ("buildings/kit_vn_house_2f_thai_roof.glb",   -43.0, 32.0, 4.4, (1.14, 1.14, 1.18),  -18.0, 0.05, (1.04, 0.99, 0.94)),
            ("buildings/kit_vn_eastbank_port_shed.glb",    -5.0, 35.0, 4.2, (0.95, 0.95, 1.04),   14.0, 0.06, (1.00, 0.98, 0.95)),
            ("buildings/kit_vn_shophouse_1f_tin.glb",      26.0, 31.0, 5.4, (1.16, 1.16, 1.24),  -24.0, 0.05, (1.02, 0.98, 0.92)),
            ("buildings/kit_vn_house_2f_thai_roof.glb",    50.0, 34.0, 4.4, (1.02, 1.02, 1.06),   22.0, 0.05, (1.03, 0.98, 0.93)),
        ]
        for rel, x, y, z, sc, rz, hz, t_rgb in river_houses:
            place_tiled_glb(
                rel, x, y, z, W_SPAN, scale=sc, rot_z_deg=rz, haze=hz, haze_col=HAZE_RIVER_LIN,
                tint_rgb=t_rgb, neutralize_sign=True,
            )

        # 3. SOLID ALLUVIAL RIVERBANK EARTH & LUSH TROPICAL GRASS BASE (Y = 3..25 m, Z = -2..5.5 m)
        mat_riverbank_earth = make_tropical_foliage_wall_mat(
            "DongNai_Riverbank_Earth_Grass",
            color_low=(0.058, 0.052, 0.028, 1.0),   # dark wet alluvial riverbank earth at waterline
            color_mid=(0.052, 0.102, 0.032, 1.0),   # lush riverside reeds & moss
            color_high=(0.088, 0.165, 0.046, 1.0),  # sunlit tropical riverbank grass
            haze_col=HAZE_RIVER_LIN,
            haze_top=0.0,
            noise_scale=0.32,
            bump_strength=0.80,
        )
        make_periodic_ridge_mesh(
            "DongNai_Riverbank_Slope",
            W_SPAN,
            y_front=2.5,
            y_back=24.0,
            z_bottom=-2.0,
            height_fn=lambda ph, ty: 4.8 + 0.9 * math.sin(ph * 3.0 + 0.7) + 0.5 * math.cos(ph * 7.0),
            mat=mat_riverbank_earth,
            nx=180,
            ny=10,
        )

        # 4. FOREGROUND LUSH RIVERSIDE WOODLAND, BANYANS & TAMARINDS (organic asymmetric clusters, NO marching bushes!)
        river_canopy = [
            ("foliage/tree_vn_banyan_dense.glb",              -59.5, 16.0,  0.8, (1.52, 1.30, 1.42),  25.0, 1),
            ("foliage/tree_vn_tamarind_overhang.glb",         -49.0, 20.0,  1.4, (1.42, 1.25, 1.35), -35.0, 0),
            ("foliage/kit_vn_riverbank_treeline_grove.glb",   -35.5, 17.5,  0.4, (1.24, 1.12, 1.18),  12.0, 3),
            ("foliage/tree_vn_banyan_dense.glb",              -23.0, 14.5,  0.6, (1.58, 1.32, 1.48), 110.0, 4),
            ("foliage/tree_vn_tamarind_overhang.glb",         -13.5, 19.0,  1.2, (1.36, 1.20, 1.28),  60.0, 2),
            ("foliage/forest_vn_hill_grove.glb",                5.5, 20.5,  0.5, (1.28, 1.15, 1.24), 195.0, 0),
            ("foliage/tree_vn_banyan_dense.glb",               17.0, 15.0,  0.6, (1.48, 1.28, 1.36), -80.0, 1),
            ("foliage/tree_vn_tamarind_overhang.glb",          26.5, 16.5, -1.2, (1.22, 1.10, 1.05), 145.0, 2),
            ("foliage/tree_vn_tamarind_overhang.glb",          34.5, 18.5,  1.2, (1.46, 1.25, 1.40),  42.0, 3),
            ("foliage/kit_vn_riverbank_treeline_grove.glb",    43.0, 20.5,  0.4, (1.22, 1.12, 1.16), 145.0, 4),
            ("foliage/tree_vn_banyan_dense.glb",               57.5, 15.5,  0.8, (1.44, 1.25, 1.32), 220.0, 0),
        ]
        for rel, x, y, z, sc, rz, tidx in river_canopy:
            place_tiled_glb(
                rel, x, y, z, W_SPAN, scale=sc, rot_z_deg=rz, haze=0.0, haze_col=HAZE_RIVER_LIN,
                tint_rgb=FOLIAGE_TINTS[tidx % len(FOLIAGE_TINTS)],
            )

        # Organic shoreline foliage skirting (broad overlapping riverbank groves & tamarinds at varied heights - ZERO uniform balls!)
        shore_skirting = [
            ("foliage/kit_vn_riverbank_treeline_grove.glb", -56.0, 8.5, -4.5, (1.18, 0.95, 0.92),  35.0, 4),
            ("foliage/tree_vn_tamarind_overhang.glb",       -42.0, 7.5, -5.2, (1.15, 0.90, 0.86), 140.0, 1),
            ("foliage/forest_vn_hill_grove.glb",            -28.0, 8.0, -4.8, (1.10, 0.92, 0.88), 260.0, 0),
            ("foliage/kit_vn_riverbank_treeline_grove.glb", -11.0, 7.8, -5.0, (1.14, 0.92, 0.86),  75.0, 3),
            ("foliage/tree_vn_banyan_dense.glb",              3.0, 7.0, -4.0, (1.35, 1.00, 0.95), 190.0, 2),
            ("foliage/forest_vn_hill_grove.glb",             16.5, 8.2, -4.6, (1.16, 0.94, 0.90), 310.0, 4),
            ("foliage/kit_vn_riverbank_treeline_grove.glb",  33.0, 7.6, -4.8, (1.22, 0.95, 0.88), 115.0, 1),
            ("foliage/tree_vn_tamarind_overhang.glb",        48.5, 7.2, -5.0, (1.24, 0.94, 0.90),  20.0, 0),
            ("foliage/forest_vn_hill_grove.glb",             61.0, 8.0, -4.6, (1.12, 0.92, 0.88), 225.0, 3),
        ]
        for rel, x, y, z, sc, rz, tidx in shore_skirting:
            place_tiled_glb(
                rel, x, y, z, W_SPAN, scale=sc, rot_z_deg=rz, haze=0.0, haze_col=HAZE_RIVER_LIN,
                tint_rgb=FOLIAGE_TINTS[tidx % len(FOLIAGE_TINTS)],
            )

        # 5. ICONIC LEANING COCONUT PALMS & ROYAL PALMS (gracefully breaking the misty hill skyline!)
        # Tallest coconut palms reach ~32-34m (50-53% band height -> ~47% crisp transparent sky above!)
        river_palms = [
            # (rel, x, y, z, scale, rot_z, tilt_x, tilt_y, tint_idx)
            ("foliage/tree_vn_coconut_palm.glb",  -54.0, 13.5, 2.0, 2.15,  20.0,  2.0, -10.5, 0),
            ("foliage/tree_vn_coconut_palm.glb",  -48.0, 15.5, 2.4, 2.55, 135.0, -2.5,   8.0, 2),
            ("foliage/tree_vn_royal_palm.glb",    -37.0, 14.5, 2.5, 2.05,  45.0,  1.0,  -2.5, 3),
            ("foliage/tree_vn_coconut_palm.glb",  -27.0, 13.0, 2.2, 2.38, 210.0,  2.5,  12.0, 0),
            ("foliage/tree_vn_royal_palm.glb",    -18.0, 16.0, 2.4, 2.20, -30.0, -1.5,   3.0, 1),
            ("foliage/tree_vn_coconut_palm.glb",   -9.0, 14.0, 2.2, 1.98,  85.0,  2.0,  -8.5, 2),
            ("foliage/tree_vn_coconut_palm.glb",    2.0, 14.5, 2.4, 2.60, 175.0, -2.0,  10.0, 0),
            ("foliage/tree_vn_royal_palm.glb",     11.5, 13.8, 2.4, 2.00,  15.0,  1.0,  -2.0, 3),
            ("foliage/tree_vn_coconut_palm.glb",   20.5, 15.0, 2.2, 2.42, 260.0, -2.5,  -7.5, 2),
            ("foliage/tree_vn_coconut_palm.glb",   29.0, 13.5, 2.4, 2.05,  60.0,  3.0,  11.0, 0),
            ("foliage/tree_vn_royal_palm.glb",     45.0, 14.5, 2.4, 2.15, 120.0, -1.0,   2.5, 1),
            ("foliage/tree_vn_coconut_palm.glb",   53.5, 13.5, 2.2, 2.48, 305.0,  2.0,  -9.0, 0),
            ("foliage/tree_vn_coconut_palm.glb",   61.5, 15.5, 2.4, 2.05,  40.0, -2.0,   7.0, 2),
        ]
        for rel, x, y, z, s, rz, tx, ty, tidx in river_palms:
            place_tiled_glb(
                rel, x, y, z, W_SPAN,
                scale=(s, s, s),
                rot_z_deg=rz,
                tilt_x_deg=tx,
                tilt_y_deg=ty,
                haze=0.0,
                haze_col=HAZE_RIVER_LIN,
                tint_rgb=FOLIAGE_TINTS[tidx % len(FOLIAGE_TINTS)],
            )

        scene.render.filepath = RAW_RIVER_PATH
        bpy.ops.render.render(write_still=True)
        print(f"[CYCLES] Saved Band 2 River/Hills -> {RAW_RIVER_PATH}")

    render_band_urban()
    render_band_river()
    print("=== Cycles rendering complete! ===")


# =============================================================================
# PART 2: PYTHON / PILLOW + NUMPY POST-PROCESS & 18-PASS ANTI-HALO DILATION
# =============================================================================
def _dilate_band_rgb(rgba_arr, passes: int = 18):
    """Anti-halo mipmap padding (ADR-0008):
    For EVERY pixel with alpha < 128, dilate RGB colors outward from neighboring opaque
    silhouette edge pixels (18 passes), wrapping seamlessly left-to-right across X and
    clamping vertically so top/bottom edges never bleed across bands.
    """
    import numpy as np

    h, w, _ = rgba_arr.shape
    rgb = rgba_arr[:, :, :3].astype(np.float32)
    alpha = rgba_arr[:, :, 3]
    valid = alpha >= 128

    # Step 1: Pre-fill distant transparent sky pixels (>18 px above silhouette) with a smooth
    # horizontally-wrapping top-silhouette average per column so deep GPU mipmaps (Mip 5..9)
    # NEVER average black (0,0,0), harsh white (255,255,255), or noisy 1-px vertical streaks!
    opaque_mean = rgb[valid].mean(axis=0) if np.any(valid) else np.array([110.0, 125.0, 115.0], dtype=np.float32)
    col_top_rgb = np.broadcast_to(opaque_mean, (w, 3)).copy()
    for x in range(w):
        ys = np.flatnonzero(valid[:, x])
        if ys.size > 0:
            # Average top 4 opaque pixels in column to avoid single-leaf noise
            col_top_rgb[x] = rgb[ys[: min(4, ys.size)], x].mean(axis=0)
    # Circular horizontal smooth (radius=12 px) so distant sky fill wraps seamlessly across X
    smooth_top = np.zeros_like(col_top_rgb)
    for dx in range(-12, 13):
        smooth_top += np.roll(col_top_rgb, dx, axis=0)
    col_top_rgb = smooth_top / 25.0

    rgb_dil = np.where(valid[:, :, None], rgb, col_top_rgb[None, :, :])

    # Step 2: 18-pass 8-neighbor isotropic dilation outward from opaque silhouette pixels (alpha >= 128)
    # Horizontal: circular wrap (np.roll along axis=1) to preserve seamless left-right tiling.
    # Vertical: clamped (zero bleed between top & bottom of band).
    dil_valid = valid.copy()
    for _ in range(passes):
        if np.all(dil_valid):
            break
        acc = np.zeros_like(rgb_dil)
        cnt = np.zeros((h, w), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sv_x = np.roll(dil_valid, dx, axis=1)
            sr_x = np.roll(rgb_dil, dx, axis=1)
            if dy == -1:
                sv = np.zeros_like(sv_x)
                sr = np.zeros_like(sr_x)
                sv[1:, :] = sv_x[:-1, :]
                sr[1:, :] = sr_x[:-1, :]
            elif dy == 1:
                sv = np.zeros_like(sv_x)
                sr = np.zeros_like(sr_x)
                sv[:-1, :] = sv_x[1:, :]
                sr[:-1, :] = sr_x[1:, :]
            else:
                sv = sv_x
                sr = sr_x
            m = sv & (~dil_valid)
            acc += sr * m[:, :, None]
            cnt += m.astype(np.float32)
        upd = cnt > 0
        rgb_dil = np.where(upd[:, :, None], acc / np.maximum(cnt[:, :, None], 1.0), rgb_dil)
        dil_valid = dil_valid | upd

    out = np.concatenate([np.clip(rgb_dil, 0.0, 255.0).astype(np.uint8), alpha[:, :, None]], axis=-1)
    return out


def _audit_band(name: str, arr, min_opaque_bottom_frac: float):
    import numpy as np

    h, w, _ = arr.shape
    alpha = arr[:, :, 3]
    rgb = arr[:, :, :3]

    opaque_rows = np.flatnonzero(np.any(alpha >= 128, axis=1))
    first_opaque_y = int(opaque_rows[0]) if opaque_rows.size > 0 else h
    sky_clear_pct = 100.0 * first_opaque_y / float(h)

    bot_rows = int(math.floor(h * min_opaque_bottom_frac))
    bot_slice = alpha[h - bot_rows :, :]
    bot_min_alpha = int(bot_slice.min())
    bot_opaque_pct = 100.0 * float(np.mean(bot_slice == 255))

    seam_rgb_l1 = float(np.mean(np.abs(rgb[:, 0].astype(np.float32) - rgb[:, -1].astype(np.float32))))
    seam_a_l1 = float(np.mean(np.abs(alpha[:, 0].astype(np.float32) - alpha[:, -1].astype(np.float32))))

    trans = alpha < 128
    black_trans = int(np.sum(trans & (rgb[:, :, 0] == 0) & (rgb[:, :, 1] == 0) & (rgb[:, :, 2] == 0)))

    print(
        f"  [{name:5s}] {w}x{h} | top_sky_clear={sky_clear_pct:5.1f}% (y<{first_opaque_y}) "
        f"| bot_{int(min_opaque_bottom_frac*100)}%_minA={bot_min_alpha} ({bot_opaque_pct:.2f}% solid) "
        f"| seam_L1(rgb={seam_rgb_l1:.2f}, a={seam_a_l1:.2f}) | black_trans_px={black_trans}"
    )
    assert first_opaque_y > 16, f"{name}: top silhouette clipped too close to top edge (y={first_opaque_y})!"
    assert bot_min_alpha == 255, f"{name}: transparent hole detected in bottom {int(min_opaque_bottom_frac*100)}% (minA={bot_min_alpha})!"
    assert black_trans == 0, f"{name}: found {black_trans} pure-black transparent pixels (halo risk)!"


def run_postprocess():
    import numpy as np
    from PIL import Image

    assert os.path.isfile(RAW_URBAN_PATH), f"Missing raw urban render: {RAW_URBAN_PATH}"
    assert os.path.isfile(RAW_RIVER_PATH), f"Missing raw river render: {RAW_RIVER_PATH}"

    urban_im = Image.open(RAW_URBAN_PATH).convert("RGBA")
    river_im = Image.open(RAW_RIVER_PATH).convert("RGBA")
    assert urban_im.size == (1024, 512), f"Urban raw must be 1024x512, got {urban_im.size}"
    assert river_im.size == (1024, 512), f"River raw must be 1024x512, got {river_im.size}"

    print("=== Post-Processing 2-Band Horizon Atlas (18-Pass Anti-Halo Mipmap Padding) ===")
    urban_dil = _dilate_band_rgb(np.asarray(urban_im), passes=18)
    river_dil = _dilate_band_rgb(np.asarray(river_im), passes=18)

    _audit_band("URBAN", urban_dil, min_opaque_bottom_frac=0.18)
    _audit_band("RIVER", river_dil, min_opaque_bottom_frac=0.25)

    combined = np.vstack([urban_dil, river_dil])
    assert combined.shape == (1024, 1024, 4), f"Unexpected atlas shape: {combined.shape}"

    os.makedirs(OUT_TEX_DIR, exist_ok=True)
    out_im = Image.fromarray(combined, mode="RGBA")
    out_im.save(FINAL_ATLAS_PATH, format="PNG", optimize=True)
    sz = os.path.getsize(FINAL_ATLAS_PATH)
    print(f"[ATLAS OK] Saved {FINAL_ATLAS_PATH} | 1024x1024 RGBA | {sz:,} bytes ({sz / 1024.0:.1f} KB)")


def main():
    argv = sys.argv[1:]
    if "--postprocess" in argv:
        run_postprocess()
        return

    in_blender = False
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False

    if in_blender:
        _run_blender_renders()
        if "--no-postprocess" not in argv:
            res = subprocess.run(["python", os.path.abspath(__file__), "--postprocess"], check=False)
            if res.returncode != 0:
                raise RuntimeError(f"Post-process failed with exit code {res.returncode}")
    else:
        run_postprocess()


if __name__ == "__main__":
    main()
