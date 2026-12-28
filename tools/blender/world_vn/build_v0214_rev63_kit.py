#!/usr/bin/env python3
"""v0.2.14 (Build 40, ADR-0008 Rev 6.3) World Kit & PBR Texture Builder.

Sole Blender 5.3 MCP asset generator for Shard 1C:
  - 5 Photorealistic Cycles-baked Square PoT PBR textures (`assets/world_vn/textures/vn_rev63_*`):
      1. vn_rev63_street_chaos_albedo.jpg     (1024x1024, ICC-free baseline JPEG)
      2. vn_rev63_street_chaos_normal.png     (512x512, lossless OpenGL RGB PNG)
      3. vn_rev63_riverbank_stone_albedo.jpg  (512x512, seamless tileable ICC-free JPEG)
      4. vn_rev63_riverbank_stone_normal.png  (512x512, seamless tileable OpenGL RGB PNG)
      5. vn_rev63_river_reeds_rgba.png        (512x512, RGBA PNG, alpha-dilated, 0 magenta bleed)
  - 12 NEW Stage-14 Rev 6.1/6.2/6.3 GLBs:
      * 3 Contiguous Multi-House VN Shophouse Rows (20-24m wall-to-wall)
      * 4 VN Street/Rooftop/Yard "Ordered Chaos" Clutter Props (<= 650 tris)
      * 2 Riverbank Foliage GLBs (alphaMode=MASK, alphaCutoff=0.22 <= 0.25, >= 85% Spherical Normals)
      * 3 Ultra-Light 3D Urban Verticality Silhouette Clusters (<= 750 tris)
  - 5 DIRECT BLENDER REMODELS of existing large-wall GLBs (exact footprint/pivot/orientation preserved):
      * heroes/hero_ben_xe_dong_nai_terminal.glb
      * buildings/kit_vn_kcn_factory_white_tall.glb
      * buildings/kit_vn_kcn_warehouse_twin.glb
      * buildings/kit_vn_eastbank_warehouse_teal.glb
      * buildings/kit_toe3_kcn_factory_wall_gate.glb

NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
Zero real copyrighted brands, zero political/flag imagery, zero Unicode emojis.
"""

import json
import math
import os
import random
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
WORLD_VN_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_VN_DIR, "textures")
HEROES_DIR = os.path.join(WORLD_VN_DIR, "heroes")
BUILDINGS_DIR = os.path.join(WORLD_VN_DIR, "buildings")
FOLIAGE_DIR = os.path.join(WORLD_VN_DIR, "foliage")
PROPS_DIR = os.path.join(WORLD_VN_DIR, "props")
SRC_TEX_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_qa")

os.makedirs(SRC_TEX_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# PART 1: BLENDER 5.3 CYCLES PHOTOREALISTIC PBR TEXTURE BAKERS (ZERO PILLOW)
# ===========================================================================
def _setup_cycles_ortho_render(res_px: int, ortho_scale: float = 4.0, samples: int = 24,
                               transparent: bool = False, raw_normal: bool = False):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons.get("cycles")
        if prefs:
            cp = prefs.preferences
            cp.refresh_devices()
            has_gpu = any(d.use and d.type in ("OPTIX", "CUDA", "HIP") for d in cp.devices)
            sc.cycles.device = "GPU" if has_gpu else "CPU"
    except Exception:
        sc.cycles.device = "CPU"

    sc.cycles.samples = int(samples)
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = (not raw_normal)
    sc.cycles.max_bounces = 2 if not raw_normal else 0
    sc.cycles.diffuse_bounces = 2 if not raw_normal else 0
    sc.cycles.glossy_bounces = 1 if not raw_normal else 0
    sc.cycles.transmission_bounces = 0
    sc.cycles.transparent_max_bounces = 8

    sc.render.resolution_x = int(res_px)
    sc.render.resolution_y = int(res_px)
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = bool(transparent)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.render.image_settings.color_depth = "8"

    if raw_normal:
        sc.view_settings.view_transform = "Raw"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        sc.view_settings.gamma = 1.0
        sc.render.filter_size = 0.65
    else:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        sc.view_settings.gamma = 1.0
        sc.render.filter_size = 1.25

    # Clean neutral soft dome world (lighting-invariant PBR albedo!)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("Rev63BakeWorld")
    sc.world.use_nodes = True
    wnt = sc.world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.94, 0.94, 0.94, 1.0) if not raw_normal else (0.5, 0.5, 1.0, 1.0)
    wbg.inputs["Strength"].default_value = 0.92 if not raw_normal else 1.0
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Create orthographic top-down camera looking straight along -Z onto XY plane [-S/2..+S/2]
    cam_data = bpy.data.cameras.new("OrthoBakeCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = float(ortho_scale)
    cam_data.clip_start = 0.05
    cam_data.clip_end = 50.0
    cam_obj = bpy.data.objects.new("OrthoBakeCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, 0.0, 6.0)
    cam_obj.rotation_euler = (0.0, 0.0, 0.0)
    sc.camera = cam_obj

    if not raw_normal:
        # Soft overhead fill sun to give crisp subtle 3D micro-relief depth without directional skew
        sun_data = bpy.data.lights.new("SoftBakeSun", type="SUN")
        sun_data.energy = 0.38
        sun_data.angle = math.radians(38.0)
        sun_data.color = (1.0, 0.99, 0.96)
        sun_obj = bpy.data.objects.new("SoftBakeSun", sun_data)
        bpy.context.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(16.0), math.radians(-12.0), 0.0)
    return sc, cam_obj


def _make_dual_bake_mat(name: str, base_rgb, second_rgb=None, noise_scale=12.0, noise_detail=8.0,
                        bump_strength=0.25, bump_dist=0.015, roughness=0.82, metallic=0.0,
                        streak_y=0.0, voronoi_mix=0.0, voronoi_scale=18.0, ao_strength=0.45):
    """Create a rich Cycles procedural PBR material supporting BOTH Albedo AND OpenGL Normal baking!

    Stores a reference to the Bump output on mat['_bump_node_name'] and Principled on mat['_bsdf_node_name']
    so _switch_materials_to_normal_pass() can switch the ENTIRE scene to exact OpenGL tangent-space
    normal baking in 1 millisecond (capturing BOTH 3D geometry normals AND procedural micro-bump)!
    """
    import bpy
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Metallic"].default_value = float(metallic)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Primary multi-scale noise for authentic organic weathering
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = float(noise_scale)
    n1.inputs["Detail"].default_value = float(noise_detail)
    n1.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs["Vector"], n1.inputs["Vector"])

    # Fine micro-grain noise
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = float(noise_scale) * 4.5
    n2.inputs["Detail"].default_value = 9.0
    n2.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp.outputs["Vector"], n2.inputs["Vector"])

    # High-contrast macro blotch for authentic tropical dirt/rust patches
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = float(noise_scale) * 0.45
    n_macro.inputs["Detail"].default_value = 6.0
    n_macro.inputs["Roughness"].default_value = 0.68
    nt.links.new(mp.outputs["Vector"], n_macro.inputs["Vector"])
    cr_mac = nt.nodes.new("ShaderNodeValToRGB")
    cr_mac.color_ramp.elements[0].position = 0.30
    cr_mac.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cr_mac.color_ramp.elements[1].position = 0.72
    cr_mac.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n_macro.outputs["Fac"], cr_mac.inputs["Fac"])

    col_mix = nt.nodes.new("ShaderNodeMix")
    col_mix.data_type = "RGBA"
    col_mix.inputs["A"].default_value = (*base_rgb, 1.0)
    sec = second_rgb if second_rgb is not None else tuple(c * 0.65 for c in base_rgb)
    col_mix.inputs["B"].default_value = (*sec, 1.0)
    nt.links.new(cr_mac.outputs["Color"], col_mix.inputs["Factor"])

    # Layer fine speckle variation onto albedo so nothing ever looks flat/plastic
    speck_mix = nt.nodes.new("ShaderNodeMix")
    speck_mix.data_type = "RGBA"
    speck_mix.blend_type = "MULTIPLY"
    speck_mix.inputs["Factor"].default_value = 0.24
    nt.links.new(col_mix.outputs["Result"], speck_mix.inputs["A"])
    nt.links.new(n2.outputs["Fac"], speck_mix.inputs["B"])

    cur_col = speck_mix.outputs["Result"]
    cur_height = n1.outputs["Fac"]

    # Optional vertical rain-streak patina along Y (up in top-down ortho bake!)
    if streak_y > 0.01:
        mp_st = nt.nodes.new("ShaderNodeMapping")
        mp_st.inputs["Scale"].default_value = (14.0, 1.35, 1.0)
        nt.links.new(tc.outputs["Object"], mp_st.inputs["Vector"])
        n_st = nt.nodes.new("ShaderNodeTexNoise")
        n_st.inputs["Scale"].default_value = 3.2
        n_st.inputs["Detail"].default_value = 7.0
        n_st.inputs["Roughness"].default_value = 0.65
        nt.links.new(mp_st.outputs["Vector"], n_st.inputs["Vector"])
        cr_st = nt.nodes.new("ShaderNodeValToRGB")
        cr_st.color_ramp.elements[0].position = 0.42
        cr_st.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        cr_st.color_ramp.elements[1].position = 0.78
        cr_st.color_ramp.elements[1].color = (float(streak_y), float(streak_y), float(streak_y), 1.0)
        nt.links.new(n_st.outputs["Fac"], cr_st.inputs["Fac"])

        st_mix = nt.nodes.new("ShaderNodeMix")
        st_mix.data_type = "RGBA"
        st_mix.blend_type = "MULTIPLY"
        st_mix.inputs["B"].default_value = (0.48, 0.45, 0.39, 1.0)
        nt.links.new(cr_st.outputs["Color"], st_mix.inputs["Factor"])
        nt.links.new(cur_col, st_mix.inputs["A"])
        cur_col = st_mix.outputs["Result"]

    # Optional Voronoi mineral/pitting grain
    if voronoi_mix > 0.01:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = float(voronoi_scale)
        nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
        hm = nt.nodes.new("ShaderNodeMath")
        hm.operation = "MULTIPLY_ADD"
        hm.inputs[1].default_value = float(voronoi_mix)
        nt.links.new(vor.outputs["Distance"], hm.inputs[0])
        nt.links.new(cur_height, hm.inputs[2])
        cur_height = hm.outputs["Value"]

    # Combine micro-grain into bump height
    h_comb = nt.nodes.new("ShaderNodeMath")
    h_comb.operation = "MULTIPLY_ADD"
    h_comb.inputs[1].default_value = 0.35
    nt.links.new(n2.outputs["Fac"], h_comb.inputs[0])
    nt.links.new(cur_height, h_comb.inputs[2])

    # Crevice Ambient Occlusion baked gently into Albedo for deep photorealistic 3D relief
    if ao_strength > 0.01:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = 0.14
        ao_pow = nt.nodes.new("ShaderNodeMath")
        ao_pow.operation = "POWER"
        ao_pow.inputs[1].default_value = 1.6
        nt.links.new(ao.outputs["AO"], ao_pow.inputs[0])
        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.inputs["Factor"].default_value = float(ao_strength)
        nt.links.new(cur_col, ao_mix.inputs["A"])
        nt.links.new(ao_pow.outputs["Value"], ao_mix.inputs["B"])
        cur_col = ao_mix.outputs["Result"]

    nt.links.new(cur_col, bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = float(bump_strength)
    bump.inputs["Distance"].default_value = float(bump_dist)
    nt.links.new(h_comb.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Pre-wire OpenGL Normal-encode emission branch (world normal -> (N*0.5 + 0.5))
    vm_mul = nt.nodes.new("ShaderNodeVectorMath")
    vm_mul.operation = "SCALE"
    vm_mul.inputs["Scale"].default_value = 0.5
    nt.links.new(bump.outputs["Normal"], vm_mul.inputs[0])

    vm_add = nt.nodes.new("ShaderNodeVectorMath")
    vm_add.operation = "ADD"
    vm_add.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(vm_mul.outputs["Vector"], vm_add.inputs[0])

    em_nrm = nt.nodes.new("ShaderNodeEmission")
    em_nrm.inputs["Strength"].default_value = 1.0
    nt.links.new(vm_add.outputs["Vector"], em_nrm.inputs["Color"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat["bsdf_name"] = bsdf.name
    mat["nrm_em_name"] = em_nrm.name
    mat["out_name"] = out.name
    return mat


def _switch_all_mats_pass(mode: str = "albedo"):
    import bpy
    for mat in bpy.data.materials:
        if not mat.use_nodes or "out_name" not in mat:
            continue
        nt = mat.node_tree
        out = nt.nodes.get(mat["out_name"])
        if out is None:
            continue
        for lk in list(out.inputs["Surface"].links):
            nt.links.remove(lk)
        if mode == "normal":
            em = nt.nodes.get(mat["nrm_em_name"])
            if em:
                nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        else:
            bsdf = nt.nodes.get(mat["bsdf_name"])
            if bsdf:
                nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def _add_ortho_box(bm, cx, cy, z0, sx, sy, sz, mat_idx=0, bevel_top: float = 0.0):
    from mathutils import Vector
    hx, hy = sx * 0.5, sy * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    z1 = z0 + sz
    if bevel_top > 1e-4 and min(sx, sy) > bevel_top * 2.4:
        # Chamfered top perimeter so top-down normal map captures crisp 45-deg beveled ridges!
        bx, by = bevel_top, bevel_top
        v_bot = [
            bm.verts.new(Vector((x0, y0, z0))), bm.verts.new(Vector((x1, y0, z0))),
            bm.verts.new(Vector((x1, y1, z0))), bm.verts.new(Vector((x0, y1, z0))),
        ]
        v_mid = [
            bm.verts.new(Vector((x0, y0, z1 - min(sz * 0.45, bevel_top)))),
            bm.verts.new(Vector((x1, y0, z1 - min(sz * 0.45, bevel_top)))),
            bm.verts.new(Vector((x1, y1, z1 - min(sz * 0.45, bevel_top)))),
            bm.verts.new(Vector((x0, y1, z1 - min(sz * 0.45, bevel_top)))),
        ]
        v_top = [
            bm.verts.new(Vector((x0 + bx, y0 + by, z1))),
            bm.verts.new(Vector((x1 - bx, y0 + by, z1))),
            bm.verts.new(Vector((x1 - bx, y1 - by, z1))),
            bm.verts.new(Vector((x0 + bx, y1 - by, z1))),
        ]
        f_top = bm.faces.new(v_top)
        f_top.material_index = mat_idx
        for k in range(4):
            kn = (k + 1) % 4
            f_bev = bm.faces.new((v_mid[k], v_mid[kn], v_top[kn], v_top[k]))
            f_bev.material_index = mat_idx
            f_side = bm.faces.new((v_bot[k], v_bot[kn], v_mid[kn], v_mid[k]))
            f_side.material_index = mat_idx
        return
    v = [
        bm.verts.new(Vector((x0, y0, z0))), bm.verts.new(Vector((x1, y0, z0))),
        bm.verts.new(Vector((x1, y1, z0))), bm.verts.new(Vector((x0, y1, z0))),
        bm.verts.new(Vector((x0, y0, z1))), bm.verts.new(Vector((x1, y0, z1))),
        bm.verts.new(Vector((x1, y1, z1))), bm.verts.new(Vector((x0, y1, z1))),
    ]
    faces = [
        (4, 5, 6, 7),  # top (+Z)
        (0, 1, 5, 4),  # south (-Y)
        (2, 3, 7, 6),  # north (+Y)
        (1, 2, 6, 5),  # east (+X)
        (3, 0, 4, 7),  # west (-X)
    ]
    for fidx in faces:
        f = bm.faces.new([v[i] for i in fidx])
        f.material_index = mat_idx


def _add_corrugated_sheet(bm, x0, x1, y0, y1, z_base, amp, n_ribs, mat_idx=0, axis="X", steps_per_rib=6):
    """Build genuine 3D sinusoidal corrugated sheet geometry inside [x0..x1] x [y0..y1]."""
    from mathutils import Vector
    nx = int(n_ribs * steps_per_rib) if axis == "X" else 4
    ny = int(n_ribs * steps_per_rib) if axis == "Y" else 4
    grid = []
    for iy in range(ny + 1):
        row = []
        ty = iy / float(ny)
        yy = y0 + (y1 - y0) * ty
        for ix in range(nx + 1):
            tx = ix / float(nx)
            xx = x0 + (x1 - x0) * tx
            phase = (tx if axis == "X" else ty) * float(n_ribs) * 2.0 * math.pi
            zz = z_base + amp * (0.5 + 0.5 * math.sin(phase))
            row.append(bm.verts.new(Vector((xx, yy, zz))))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = mat_idx
            f.smooth = True


def bake_01_street_chaos_atlas() -> dict:
    """Bake 4x4 3D Cycles photorealistic VN Street Chaos Trim & Clutter Atlas (Albedo 1024 + Normal 512)."""
    import bmesh
    import bpy
    from mathutils import Vector
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import toe3_kit_utils as tku

    tku.clear_blender_scene()

    # Scene covers X in [-2.0..+2.0], Y in [-2.0..+2.0] (4x4 grid, each cell = 1.0m x 1.0m!)
    # Cell (col 0..3, row 0..3) -> x0 = -2.0 + col, y0 = -2.0 + row
    mats = [
        # 0: Rusty old galvanized zinc corrugated tin
        _make_dual_bake_mat("m_rust_zinc", (0.34, 0.33, 0.31), (0.28, 0.14, 0.08),
                            noise_scale=6.5, bump_strength=0.32, roughness=0.72, metallic=0.18, streak_y=0.55),
        # 1: Weathered dusty blue-slate corrugated tin
        _make_dual_bake_mat("m_blue_tin", (0.14, 0.22, 0.30), (0.24, 0.29, 0.33),
                            noise_scale=5.5, bump_strength=0.22, roughness=0.68, metallic=0.12, streak_y=0.45),
        # 2: Weathered brick-red / terracotta corrugated tin
        _make_dual_bake_mat("m_red_tin", (0.30, 0.11, 0.08), (0.20, 0.12, 0.09),
                            noise_scale=6.0, bump_strength=0.24, roughness=0.74, metallic=0.08, streak_y=0.42),
        # 3: Striped awning teal cloth
        _make_dual_bake_mat("m_awn_teal", (0.09, 0.26, 0.30), (0.13, 0.31, 0.34),
                            noise_scale=18.0, bump_strength=0.16, roughness=0.86, streak_y=0.28),
        # 4: Striped awning weathered warm ivory cloth (calibrated <= 0.78 sRGB!)
        _make_dual_bake_mat("m_awn_ivory", (0.50, 0.47, 0.40), (0.39, 0.36, 0.30),
                            noise_scale=16.0, bump_strength=0.16, roughness=0.88, streak_y=0.30),
        # 5: Metal rolling shutter galvanized grey
        _make_dual_bake_mat("m_shutter_grey", (0.31, 0.33, 0.34), (0.21, 0.23, 0.23),
                            noise_scale=9.0, bump_strength=0.20, roughness=0.65, metallic=0.18, streak_y=0.40),
        # 6: Dark shaded recess interior / gate backing
        _make_dual_bake_mat("m_dark_recess", (0.035, 0.04, 0.045), (0.06, 0.065, 0.07),
                            noise_scale=12.0, bump_strength=0.10, roughness=0.92),
        # 7: Vietnamese folding accordion gate painted teal-green iron
        _make_dual_bake_mat("m_gate_iron", (0.12, 0.24, 0.22), (0.19, 0.28, 0.25),
                            noise_scale=14.0, bump_strength=0.22, roughness=0.62, metallic=0.25),
        # 8: AC outdoor unit weathered off-white/beige enamel housing
        _make_dual_bake_mat("m_ac_body", (0.46, 0.45, 0.41), (0.35, 0.34, 0.30),
                            noise_scale=12.0, bump_strength=0.18, roughness=0.72, streak_y=0.32),
        # 9: Dark charcoal steel louver/fan blades/frame
        _make_dual_bake_mat("m_dark_steel", (0.08, 0.085, 0.09), (0.14, 0.14, 0.15),
                            noise_scale=15.0, bump_strength=0.18, roughness=0.64, metallic=0.28),
        # 10: Brushed inox stainless steel water tank (calibrated matte-satin, zero pure white!)
        _make_dual_bake_mat("m_inox_steel", (0.43, 0.45, 0.47), (0.34, 0.36, 0.38),
                            noise_scale=24.0, bump_strength=0.12, roughness=0.48, metallic=0.35),
        # 11: Aged warm ochre-cream Saigon plaster wall
        _make_dual_bake_mat("m_stucco_ochre", (0.50, 0.42, 0.28), (0.38, 0.31, 0.21),
                            noise_scale=7.5, bump_strength=0.34, roughness=0.90, streak_y=0.58, voronoi_mix=0.25),
        # 12: Weathered pale sage-grey shophouse stucco
        _make_dual_bake_mat("m_stucco_sage", (0.33, 0.39, 0.35), (0.24, 0.29, 0.26),
                            noise_scale=7.0, bump_strength=0.34, roughness=0.90, streak_y=0.55, voronoi_mix=0.22),
        # 13: Weathered dusty apricot-terracotta plaster wall
        _make_dual_bake_mat("m_stucco_terra", (0.44, 0.28, 0.20), (0.32, 0.19, 0.14),
                            noise_scale=8.0, bump_strength=0.36, roughness=0.90, streak_y=0.52, voronoi_mix=0.28),
        # 14: Glazed ceramic facade tile travertine/beige
        _make_dual_bake_mat("m_tile_beige", (0.42, 0.38, 0.32), (0.34, 0.30, 0.25),
                            noise_scale=14.0, bump_strength=0.14, roughness=0.58, streak_y=0.22),
        # 15: Tile grout mortar
        _make_dual_bake_mat("m_grout", (0.16, 0.15, 0.14), (0.11, 0.10, 0.095),
                            noise_scale=28.0, bump_strength=0.32, roughness=0.95),
        # 16: Neutral deep teal-green signboard enamel
        _make_dual_bake_mat("m_sign_teal", (0.055, 0.21, 0.17), (0.08, 0.25, 0.20),
                            noise_scale=10.0, bump_strength=0.14, roughness=0.72, streak_y=0.22),
        # 17: Neutral muted burgundy-red signboard enamel
        _make_dual_bake_mat("m_sign_red", (0.34, 0.075, 0.065), (0.25, 0.06, 0.05),
                            noise_scale=10.0, bump_strength=0.14, roughness=0.72, streak_y=0.22),
        # 18: Terracotta clay pot
        _make_dual_bake_mat("m_clay_pot", (0.38, 0.16, 0.09), (0.26, 0.11, 0.065),
                            noise_scale=12.0, bump_strength=0.32, roughness=0.86, voronoi_mix=0.25),
        # 19: Rough mossy concrete planter pot
        _make_dual_bake_mat("m_conc_pot", (0.28, 0.28, 0.26), (0.16, 0.19, 0.14),
                            noise_scale=11.0, bump_strength=0.40, roughness=0.92, voronoi_mix=0.35),
        # 20: Dusty cobalt-blue plastic stool/cooler
        _make_dual_bake_mat("m_plast_blue", (0.09, 0.19, 0.38), (0.13, 0.24, 0.42),
                            noise_scale=18.0, bump_strength=0.10, roughness=0.56),
        # 21: Dusty brick-red plastic stool/cooler
        _make_dual_bake_mat("m_plast_red", (0.39, 0.10, 0.09), (0.31, 0.08, 0.075),
                            noise_scale=18.0, bump_strength=0.10, roughness=0.56),
        # 22: Dusty traffic orange cone
        _make_dual_bake_mat("m_cone_orange", (0.56, 0.16, 0.03), (0.45, 0.13, 0.025),
                            noise_scale=14.0, bump_strength=0.14, roughness=0.66),
        # 23: Weathered mustard-yellow bumper stripe
        _make_dual_bake_mat("m_bumper_yellow", (0.52, 0.36, 0.06), (0.40, 0.27, 0.05),
                            noise_scale=12.0, bump_strength=0.28, roughness=0.86),
    ]

    bm = bmesh.new()

    # Solid dark backing slab across full 4x4m canvas so zero rays ever miss!
    _add_ortho_box(bm, 0.0, 0.0, -0.05, 4.10, 4.10, 0.05, mat_idx=6)

    # --- ROW 3 (y: +1.0..+2.0): CORRUGATED ROOFS & STRIPED AWNING ---
    # (0,3) Rusty old galvanized zinc corrugated tin (x: -2..-1, y: +1..+2)
    _add_corrugated_sheet(bm, -2.01, -0.99, 0.99, 2.01, 0.01, 0.026, n_ribs=14, mat_idx=0, axis="X")
    # Overlap lap seam & hex bolts across middle
    _add_ortho_box(bm, -1.50, 1.50, 0.032, 1.00, 0.022, 0.008, mat_idx=0)
    for bx in range(7):
        _add_ortho_box(bm, -1.92 + bx * 0.14, 1.50, 0.038, 0.018, 0.018, 0.010, mat_idx=9)

    # (1,3) Weathered blue-slate corrugated tin (x: -1..0, y: +1..+2)
    _add_corrugated_sheet(bm, -1.01, 0.01, 0.99, 2.01, 0.01, 0.026, n_ribs=14, mat_idx=1, axis="X")
    _add_ortho_box(bm, -0.50, 1.48, 0.032, 1.00, 0.020, 0.008, mat_idx=1)

    # (2,3) Weathered terracotta-red corrugated tin (x: 0..+1, y: +1..+2)
    _add_corrugated_sheet(bm, -0.01, 1.01, 0.99, 2.01, 0.01, 0.026, n_ribs=14, mat_idx=2, axis="X")
    _add_ortho_box(bm, 0.50, 1.52, 0.032, 1.00, 0.020, 0.008, mat_idx=2)

    # (3,3) Striped Vietnamese sidewalk tarp awning (x: +1..+2, y: +1..+2)
    n_stripes = 10
    sw = 1.00 / n_stripes
    for si in range(n_stripes):
        sx0 = 1.0 + si * sw
        sx1 = sx0 + sw
        _add_corrugated_sheet(bm, sx0, sx1, 0.99, 2.01, 0.01, 0.016, n_ribs=1, mat_idx=(3 if si % 2 == 0 else 4), axis="X", steps_per_rib=6)
    # Stitched horizontal hem bar near bottom of awning
    _add_ortho_box(bm, 1.50, 1.12, 0.024, 1.00, 0.025, 0.009, mat_idx=3)

    # --- ROW 2 (y: 0.0..+1.0): ROLLING SHUTTER, ACCORDION GATE, AC LOUVERS, INOX TANK ---
    # (0,2) Metal rolling shutter door (x: -2..-1, y: 0..+1): 20 horizontal slats + bottom pull bar
    _add_corrugated_sheet(bm, -2.01, -0.99, -0.01, 1.01, 0.01, 0.018, n_ribs=20, mat_idx=5, axis="Y", steps_per_rib=5)
    # Side vertical guide channels & bottom reinforcement rail
    _add_ortho_box(bm, -1.96, 0.50, 0.02, 0.07, 1.00, 0.028, mat_idx=9)
    _add_ortho_box(bm, -1.04, 0.50, 0.02, 0.07, 1.00, 0.028, mat_idx=9)
    _add_ortho_box(bm, -1.50, 0.06, 0.02, 0.96, 0.08, 0.026, mat_idx=9)
    _add_ortho_box(bm, -1.50, 0.14, 0.03, 0.14, 0.035, 0.015, mat_idx=10)

    # (1,2) Vietnamese folding iron accordion security gate (x: -1..0, y: 0..+1)
    _add_ortho_box(bm, -0.50, 0.50, 0.002, 0.98, 0.98, 0.006, mat_idx=6)
    # 9 vertical beveled steel U-channel pickets
    for gi in range(9):
        gx = -0.94 + gi * 0.11
        _add_ortho_box(bm, gx, 0.50, 0.012, 0.028, 0.96, 0.024, mat_idx=7, bevel_top=0.006)
    # Crisscross scissor diamond bars between vertical pickets
    for row_y in (0.18, 0.39, 0.60, 0.81):
        for gi in range(8):
            gx0 = -0.94 + gi * 0.11
            gx1 = gx0 + 0.11
            for sgn in (-1.0, 1.0):
                # Thin diagonal ribbon bar
                p0 = Vector((gx0, row_y - sgn * 0.065, 0.016))
                p1 = Vector((gx1, row_y + sgn * 0.065, 0.016))
                d = (p1 - p0)
                perp = Vector((-d.y, d.x, 0.0)).normalized() * 0.011
                ztop = Vector((0.0, 0.0, 0.014))
                v0 = bm.verts.new(p0 - perp + ztop)
                v1 = bm.verts.new(p1 - perp + ztop)
                v2 = bm.verts.new(p1 + perp + ztop)
                v3 = bm.verts.new(p0 + perp + ztop)
                f = bm.faces.new((v0, v1, v2, v3))
                f.material_index = 5
    # Top & bottom steel track rails
    _add_ortho_box(bm, -0.50, 0.96, 0.015, 0.98, 0.06, 0.030, mat_idx=7)
    _add_ortho_box(bm, -0.50, 0.04, 0.015, 0.98, 0.06, 0.030, mat_idx=7)

    # (2,2) AC outdoor unit fan grille (left half) + industrial exhaust louvers (right half) (x: 0..+1, y: 0..+1)
    _add_ortho_box(bm, 0.50, 0.50, 0.005, 1.00, 1.00, 0.016, mat_idx=8)
    # Left half: recessed dark fan shroud + 3 fan blades + concentric protective wire rings
    fcx, fcy = 0.27, 0.52
    # Dark circular recessed pit (16-gon)
    r_pit = 0.21
    pit_v = [bm.verts.new(Vector((fcx + r_pit * math.cos(2 * math.pi * k / 16), fcy + r_pit * math.sin(2 * math.pi * k / 16), 0.023))) for k in range(16)]
    f_pit = bm.faces.new(pit_v)
    f_pit.material_index = 6
    # 3 fan blades inside pit
    for bi in range(3):
        ang = bi * (2.0 * math.pi / 3.0) + 0.35
        ca, sa = math.cos(ang), math.sin(ang)
        pa, pb = Vector((-sa, ca, 0.0)), Vector((ca, sa, 0.0))
        bv = [
            bm.verts.new(Vector((fcx, fcy, 0.028)) + pa * 0.02 + pb * 0.03),
            bm.verts.new(Vector((fcx, fcy, 0.028)) + pa * 0.055 + pb * 0.18),
            bm.verts.new(Vector((fcx, fcy, 0.028)) - pa * 0.045 + pb * 0.19),
            bm.verts.new(Vector((fcx, fcy, 0.028)) - pa * 0.02 + pb * 0.03),
        ]
        fb = bm.faces.new(bv)
        fb.material_index = 9
    # Concentric grille rings + cross spokes
    for r_ring in (0.06, 0.11, 0.16, 0.21):
        for k in range(20):
            a0 = 2.0 * math.pi * k / 20.0
            a1 = 2.0 * math.pi * (k + 1) / 20.0
            p0 = Vector((fcx + r_ring * math.cos(a0), fcy + r_ring * math.sin(a0), 0.036))
            p1 = Vector((fcx + r_ring * math.cos(a1), fcy + r_ring * math.sin(a1), 0.036))
            n_out = Vector((math.cos(0.5 * (a0 + a1)), math.sin(0.5 * (a0 + a1)), 0.0)) * 0.007
            v = [bm.verts.new(p0 - n_out), bm.verts.new(p1 - n_out), bm.verts.new(p1 + n_out), bm.verts.new(p0 + n_out)]
            fr = bm.faces.new(v)
            fr.material_index = 9
    _add_ortho_box(bm, fcx, fcy, 0.033, 0.43, 0.012, 0.010, mat_idx=9)
    _add_ortho_box(bm, fcx, fcy, 0.033, 0.012, 0.43, 0.010, mat_idx=9)
    # Right half: stacked 3D angled sheet-metal industrial exhaust louvers (x: 0.54..0.96, y: 0.06..0.94)
    _add_ortho_box(bm, 0.75, 0.50, 0.022, 0.42, 0.88, 0.004, mat_idx=6)
    for li in range(14):
        ly = 0.10 + li * 0.061
        # Sloped louver fin catching top-down light cleanly
        v0 = bm.verts.new(Vector((0.55, ly - 0.024, 0.028)))
        v1 = bm.verts.new(Vector((0.95, ly - 0.024, 0.028)))
        v2 = bm.verts.new(Vector((0.95, ly + 0.022, 0.048)))
        v3 = bm.verts.new(Vector((0.55, ly + 0.022, 0.048)))
        fl = bm.faces.new((v0, v1, v2, v3))
        fl.material_index = 5
    # Perimeter frame around louver bank
    _add_ortho_box(bm, 0.545, 0.50, 0.024, 0.025, 0.90, 0.026, mat_idx=8)
    _add_ortho_box(bm, 0.955, 0.50, 0.024, 0.025, 0.90, 0.026, mat_idx=8)

    # (3,2) Stainless steel inox water tank ribbing (x: +1..+2, y: 0..+1)
    _add_ortho_box(bm, 1.50, 0.50, 0.01, 1.00, 1.00, 0.014, mat_idx=10)
    # 12 embossed circumferential stiffening ribs (classic Vietnamese inox water tank!)
    for ri in range(12):
        ry = 0.06 + ri * 0.08
        _add_corrugated_sheet(bm, 1.00, 2.00, ry - 0.018, ry + 0.018, 0.024, 0.014, n_ribs=1, mat_idx=10, axis="Y", steps_per_rib=6)

    # --- ROW 1 (y: -1.0..0.0): AGED VIETNAMESE STUCCO & CERAMIC TILE DADO ---
    # (0,1) Aged ochre-cream Saigon plaster (x: -2..-1, y: -1..0)
    _add_ortho_box(bm, -1.50, -0.50, 0.01, 1.00, 1.00, 0.020, mat_idx=11)
    # (1,1) Pale sage-grey shophouse stucco (x: -1..0, y: -1..0)
    _add_ortho_box(bm, -0.50, -0.50, 0.01, 1.00, 1.00, 0.020, mat_idx=12)
    # (2,1) Dusty terracotta-apricot plaster (x: 0..+1, y: -1..0)
    _add_ortho_box(bm, 0.50, -0.50, 0.01, 1.00, 1.00, 0.020, mat_idx=13)
    # (3,1) Ceramic shophouse facade tile dado with real 3D recessed grout (x: +1..+2, y: -1..0)
    _add_ortho_box(bm, 1.50, -0.50, 0.01, 1.00, 1.00, 0.010, mat_idx=15)
    nx_t, ny_t = 5, 8
    tw, th = 1.0 / nx_t, 1.0 / ny_t
    for ty in range(ny_t):
        x_off = 0.5 * tw if (ty % 2 == 1) else 0.0
        for tx in range(nx_t + 1):
            txc = 1.0 + (tx - 0.5) * tw + x_off
            tx0 = max(1.005, txc - tw * 0.47)
            tx1 = min(1.995, txc + tw * 0.47)
            if tx1 - tx0 < 0.025:
                continue
            tyc = -1.0 + (ty + 0.5) * th
            _add_ortho_box(bm, 0.5 * (tx0 + tx1), tyc, 0.019, tx1 - tx0, th * 0.88, 0.016, mat_idx=14, bevel_top=0.008)

    # --- ROW 0 (y: -2.0..-1.0): NEUTRAL SIGNBOARDS, POTS, STOOLS/COOLERS, CONES/BUMPERS ---
    # (0,0) Two neutral non-brand commercial fascia sign panels (x: -2..-1, y: -2..-1)
    # Upper panel (y: -1.48..-1.02): deep teal-green metal frame with ivory border & rivets
    _add_ortho_box(bm, -1.50, -1.25, 0.012, 0.96, 0.44, 0.018, mat_idx=4, bevel_top=0.010)
    _add_ortho_box(bm, -1.50, -1.25, 0.024, 0.88, 0.36, 0.012, mat_idx=16, bevel_top=0.008)
    _add_ortho_box(bm, -1.50, -1.11, 0.034, 0.82, 0.025, 0.006, mat_idx=23)
    # Lower panel (y: -1.98..-1.52): muted burgundy-red metal frame with warm cream stripe
    _add_ortho_box(bm, -1.50, -1.75, 0.012, 0.96, 0.44, 0.018, mat_idx=4, bevel_top=0.010)
    _add_ortho_box(bm, -1.50, -1.75, 0.024, 0.88, 0.36, 0.012, mat_idx=17, bevel_top=0.008)
    _add_ortho_box(bm, -1.50, -1.61, 0.034, 0.82, 0.028, 0.006, mat_idx=4)

    # (1,0) Left: ribbed terracotta clay pot; Right: rough mossy concrete pot (x: -1..0, y: -2..-1)
    _add_ortho_box(bm, -0.75, -1.50, 0.01, 0.48, 0.98, 0.016, mat_idx=18)
    for ry in (-1.85, -1.65, -1.35, -1.12):
        _add_ortho_box(bm, -0.75, ry, 0.025, 0.47, 0.045, 0.016, mat_idx=18, bevel_top=0.010)
    _add_ortho_box(bm, -0.25, -1.50, 0.01, 0.48, 0.98, 0.016, mat_idx=19)
    for ry in (-1.90, -1.10):
        _add_ortho_box(bm, -0.25, ry, 0.025, 0.47, 0.08, 0.018, mat_idx=19, bevel_top=0.012)

    # (2,0) Left: dusty blue plastic; Right: dusty red plastic + dark anodized stall frame (x: 0..+1, y: -2..-1)
    _add_ortho_box(bm, 0.25, -1.50, 0.01, 0.48, 0.98, 0.018, mat_idx=20)
    _add_ortho_box(bm, 0.75, -1.50, 0.01, 0.48, 0.98, 0.018, mat_idx=21)
    # Molded vertical stiffening flutes on stools/coolers
    for fx in (0.14, 0.25, 0.36):
        _add_ortho_box(bm, fx, -1.50, 0.026, 0.026, 0.90, 0.010, mat_idx=20, bevel_top=0.006)
    for fx in (0.64, 0.75, 0.86):
        _add_ortho_box(bm, fx, -1.50, 0.026, 0.026, 0.90, 0.010, mat_idx=21, bevel_top=0.006)

    # (3,0) Top half: traffic orange cone w/ grey reflective collar; Bottom half: yellow/black bumper block (x: +1..+2, y: -2..-1)
    _add_ortho_box(bm, 1.50, -1.25, 0.012, 0.98, 0.48, 0.018, mat_idx=22)
    _add_ortho_box(bm, 1.50, -1.24, 0.028, 0.98, 0.13, 0.007, mat_idx=4)
    # Bottom half: alternating diagonal-feel yellow & charcoal concrete wheel-stop bumper stripes
    _add_ortho_box(bm, 1.50, -1.75, 0.012, 0.98, 0.48, 0.018, mat_idx=23)
    for bi in range(4):
        bx = 1.12 + bi * 0.25
        _add_ortho_box(bm, bx, -1.75, 0.026, 0.12, 0.48, 0.010, mat_idx=9)

    mesh = bpy.data.meshes.new("StreetChaosAtlasMesh")
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("StreetChaosAtlasObj", mesh)
    bpy.context.collection.objects.link(obj)

    # Pass 1: Render 1024x1024 Albedo
    alb_src = os.path.join(SRC_TEX_DIR, "rev63_street_chaos_albedo_src.png")
    sc, _ = _setup_cycles_ortho_render(1024, ortho_scale=4.0, samples=20, transparent=False, raw_normal=False)
    _switch_all_mats_pass("albedo")
    sc.render.filepath = alb_src
    bpy.ops.render.render(write_still=True)

    # Pass 2: Render 512x512 Tangent-Space OpenGL Normal Map
    nrm_src = os.path.join(SRC_TEX_DIR, "rev63_street_chaos_normal_src.png")
    sc, _ = _setup_cycles_ortho_render(512, ortho_scale=4.0, samples=12, transparent=False, raw_normal=True)
    _switch_all_mats_pass("normal")
    sc.render.filepath = nrm_src
    bpy.ops.render.render(write_still=True)
    print(f"[BAKE] Street Chaos Atlas baked -> {alb_src}, {nrm_src}")
    return {"albedo_src": alb_src, "normal_src": nrm_src}


def _make_mossy_river_stone_mat(name: str, rock_a, rock_b, moss_rgb=(0.085, 0.135, 0.052),
                                  moss_z_max=0.14, noise_scale=11.0, bump_strength=0.62):
    """Photorealistic weathered granite/basalt/laterite boulder shader with height-crevice riverbank moss."""
    import bpy
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.89
    bsdf.inputs["Metallic"].default_value = 0.0

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Multi-scale mineral granite grain + Voronoi rock fractures
    n_mac = nt.nodes.new("ShaderNodeTexNoise")
    n_mac.inputs["Scale"].default_value = float(noise_scale)
    n_mac.inputs["Detail"].default_value = 10.0
    n_mac.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_mac.inputs["Vector"])

    n_speck = nt.nodes.new("ShaderNodeTexNoise")
    n_speck.inputs["Scale"].default_value = float(noise_scale) * 5.2
    n_speck.inputs["Detail"].default_value = 8.0
    n_speck.inputs["Roughness"].default_value = 0.75
    nt.links.new(geom.outputs["Position"], n_speck.inputs["Vector"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = float(noise_scale) * 1.4
    nt.links.new(geom.outputs["Position"], vor.inputs["Vector"])

    cr_rock = nt.nodes.new("ShaderNodeValToRGB")
    cr_rock.color_ramp.elements[0].position = 0.25
    cr_rock.color_ramp.elements[0].color = (*rock_b, 1.0)
    cr_rock.color_ramp.elements[1].position = 0.75
    cr_rock.color_ramp.elements[1].color = (*rock_a, 1.0)
    nt.links.new(n_mac.outputs["Fac"], cr_rock.inputs["Fac"])

    # Multiply crystalline mineral grain onto rock
    m_sp = nt.nodes.new("ShaderNodeMix")
    m_sp.data_type = "RGBA"
    m_sp.blend_type = "MULTIPLY"
    m_sp.inputs["Factor"].default_value = 0.34
    nt.links.new(cr_rock.outputs["Color"], m_sp.inputs["A"])
    nt.links.new(n_speck.outputs["Fac"], m_sp.inputs["B"])

    # Height + noise mask for natural patchy olive moss clinging to lower boulder flanks & crevices!
    n_moss = nt.nodes.new("ShaderNodeTexNoise")
    n_moss.inputs["Scale"].default_value = 5.5
    n_moss.inputs["Detail"].default_value = 8.0
    n_moss.inputs["Roughness"].default_value = 0.68
    nt.links.new(geom.outputs["Position"], n_moss.inputs["Vector"])

    m_z = nt.nodes.new("ShaderNodeMapRange")
    m_z.inputs["From Min"].default_value = 0.02
    m_z.inputs["From Max"].default_value = float(moss_z_max)
    m_z.inputs["To Min"].default_value = 1.0
    m_z.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], m_z.inputs["Value"])

    m_mf = nt.nodes.new("ShaderNodeMath")
    m_mf.operation = "MULTIPLY"
    nt.links.new(m_z.outputs["Result"], m_mf.inputs[0])
    nt.links.new(n_moss.outputs["Fac"], m_mf.inputs[1])

    cr_moss = nt.nodes.new("ShaderNodeValToRGB")
    cr_moss.color_ramp.elements[0].position = 0.24
    cr_moss.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cr_moss.color_ramp.elements[1].position = 0.62
    cr_moss.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1.0)
    nt.links.new(m_mf.outputs["Value"], cr_moss.inputs["Fac"])

    mix_moss = nt.nodes.new("ShaderNodeMix")
    mix_moss.data_type = "RGBA"
    mix_moss.inputs["B"].default_value = (*moss_rgb, 1.0)
    nt.links.new(cr_moss.outputs["Color"], mix_moss.inputs["Factor"])
    nt.links.new(m_sp.outputs["Result"], mix_moss.inputs["A"])

    # Strong crevice Ambient Occlusion baked into stone joints
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.22
    ao_pow = nt.nodes.new("ShaderNodeMath")
    ao_pow.operation = "POWER"
    ao_pow.inputs[1].default_value = 1.85
    nt.links.new(ao.outputs["AO"], ao_pow.inputs[0])

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.68
    nt.links.new(mix_moss.outputs["Result"], ao_mix.inputs["A"])
    nt.links.new(ao_pow.outputs["Value"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Deep craggy rock micro-fracture + grain bump
    h1 = nt.nodes.new("ShaderNodeMath")
    h1.operation = "MULTIPLY_ADD"
    h1.inputs[1].default_value = 0.45
    nt.links.new(vor.outputs["Distance"], h1.inputs[0])
    nt.links.new(n_mac.outputs["Fac"], h1.inputs[2])

    h2 = nt.nodes.new("ShaderNodeMath")
    h2.operation = "MULTIPLY_ADD"
    h2.inputs[1].default_value = 0.35
    nt.links.new(n_speck.outputs["Fac"], h2.inputs[0])
    nt.links.new(h1.outputs["Value"], h2.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = float(bump_strength)
    bump.inputs["Distance"].default_value = 0.032
    nt.links.new(h2.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    vm_mul = nt.nodes.new("ShaderNodeVectorMath")
    vm_mul.operation = "SCALE"
    vm_mul.inputs["Scale"].default_value = 0.5
    nt.links.new(bump.outputs["Normal"], vm_mul.inputs[0])
    vm_add = nt.nodes.new("ShaderNodeVectorMath")
    vm_add.operation = "ADD"
    vm_add.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(vm_mul.outputs["Vector"], vm_add.inputs[0])
    em_nrm = nt.nodes.new("ShaderNodeEmission")
    em_nrm.inputs["Strength"].default_value = 1.0
    nt.links.new(vm_add.outputs["Vector"], em_nrm.inputs["Color"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat["bsdf_name"] = bsdf.name
    mat["nrm_em_name"] = em_nrm.name
    mat["out_name"] = out.name
    return mat


def bake_02_riverbank_stone_seamless() -> dict:
    """Bake 100% seamlessly tileable high-detail 3D mossy Vietnamese riverbank rip-rap stone (Albedo + Normal 512x512)."""
    import bmesh
    import bpy
    from mathutils import Euler, Vector
    from mathutils.noise import noise as perlin_noise
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import toe3_kit_utils as tku

    tku.clear_blender_scene()

    m_silt = _make_mossy_river_stone_mat(
        "m_river_silt", (0.10, 0.095, 0.075), (0.055, 0.075, 0.042),
        moss_rgb=(0.075, 0.115, 0.045), moss_z_max=0.10, noise_scale=14.0, bump_strength=0.58
    )
    m_stone_a = _make_mossy_river_stone_mat(
        "m_stone_granite", (0.28, 0.27, 0.245), (0.15, 0.155, 0.14),
        moss_rgb=(0.085, 0.13, 0.050), moss_z_max=0.15, noise_scale=10.5, bump_strength=0.68
    )
    m_stone_b = _make_mossy_river_stone_mat(
        "m_stone_basalt", (0.19, 0.195, 0.185), (0.10, 0.105, 0.095),
        moss_rgb=(0.080, 0.125, 0.048), moss_z_max=0.16, noise_scale=12.0, bump_strength=0.70
    )
    m_stone_c = _make_mossy_river_stone_mat(
        "m_stone_laterite", (0.31, 0.22, 0.15), (0.17, 0.13, 0.09),
        moss_rgb=(0.090, 0.130, 0.052), moss_z_max=0.14, noise_scale=9.5, bump_strength=0.68
    )
    mats = [m_silt, m_stone_a, m_stone_b, m_stone_c]

    bm = bmesh.new()
    _add_ortho_box(bm, 0.0, 0.0, -0.10, 12.0, 12.0, 0.10, mat_idx=0)

    rng = random.Random(20260603)
    tile_s = 4.0

    stones = []
    grid_n = 9
    cell = tile_s / float(grid_n)
    for gy in range(grid_n):
        for gx in range(grid_n):
            cx = -2.0 + (gx + 0.5) * cell + rng.uniform(-0.34 * cell, 0.34 * cell)
            cy = -2.0 + (gy + 0.5) * cell + rng.uniform(-0.34 * cell, 0.34 * cell)
            rx = rng.uniform(0.21, 0.34)
            ry = rng.uniform(0.18, 0.31)
            rz = rng.uniform(0.14, 0.23)
            rot_z = rng.uniform(0.0, math.pi * 2.0)
            tilt_x = rng.uniform(-0.22, 0.22)
            tilt_y = rng.uniform(-0.22, 0.22)
            mat_i = rng.choices([1, 2, 3], weights=[46, 36, 18])[0]
            seed_i = rng.randint(1, 99999)
            stones.append((cx, cy, rx, ry, rz, rot_z, tilt_x, tilt_y, mat_i, seed_i))

    # Pack 42 smaller chinker river cobbles wedged into every gap between boulders
    for _ in range(42):
        stones.append((
            rng.uniform(-2.0, 2.0), rng.uniform(-2.0, 2.0),
            rng.uniform(0.09, 0.17), rng.uniform(0.08, 0.15), rng.uniform(0.07, 0.13),
            rng.uniform(0.0, 6.28), rng.uniform(-0.26, 0.26), rng.uniform(-0.26, 0.26),
            rng.choice([1, 2, 3]), rng.randint(1, 99999),
        ))

    def _add_faceted_rock(bm_dst, cx, cy, rx, ry, rz, rot_z, tilt_x, tilt_y, mat_i, seed_i):
        lrng = random.Random(seed_i)
        # Subdivisions=3 (162 verts) + smooth Perlin rock fracture displacement -> photorealistic natural river stone!
        ret = bmesh.ops.create_icosphere(bm_dst, subdivisions=3, radius=1.0)
        verts = ret["verts"]
        planes = []
        for _ in range(6):
            ang = lrng.uniform(0.0, 6.28)
            el = lrng.uniform(-0.2, 1.1)
            pn = Vector((math.cos(ang) * math.cos(el), math.sin(ang) * math.cos(el), math.sin(el))).normalized()
            planes.append((pn, lrng.uniform(0.66, 0.88)))
        rmat = Euler((tilt_x, tilt_y, rot_z), "XYZ").to_matrix()
        off_v = Vector((seed_i * 0.137, seed_i * 0.293, seed_i * 0.071))
        for v in verts:
            p = v.co.copy()
            for pn, pd in planes:
                d = p.dot(pn)
                if d > pd:
                    p -= pn * (d - pd) * 0.80
            n_val = perlin_noise(p * 1.9 + off_v) * 0.16 + perlin_noise(p * 4.2 - off_v) * 0.07
            p = Vector((p.x * rx * (1.0 + n_val), p.y * ry * (1.0 + n_val), p.z * rz * (1.0 + n_val)))
            p = rmat @ p
            v.co = Vector((cx + p.x, cy + p.y, 0.025 + p.z))
        vset = set(verts)
        for f in bm_dst.faces:
            if f.verts[0] in vset:
                f.material_index = mat_i
                f.smooth = True

    for (cx, cy, rx, ry, rz, rot_z, tx, ty, mat_i, seed_i) in stones:
        for ox in (-tile_s, 0.0, tile_s):
            for oy in (-tile_s, 0.0, tile_s):
                px, py = cx + ox, cy + oy
                if abs(px) <= 2.55 and abs(py) <= 2.55:
                    _add_faceted_rock(bm, px, py, rx, ry, rz, rot_z, tx, ty, mat_i, seed_i)

    mesh = bpy.data.meshes.new("RiverbankStoneMesh")
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("RiverbankStoneObj", mesh)
    bpy.context.collection.objects.link(obj)

    alb_src = os.path.join(SRC_TEX_DIR, "rev63_riverbank_stone_albedo_src.png")
    sc, _ = _setup_cycles_ortho_render(512, ortho_scale=tile_s, samples=28, transparent=False, raw_normal=False)
    _switch_all_mats_pass("albedo")
    sc.render.filepath = alb_src
    bpy.ops.render.render(write_still=True)

    nrm_src = os.path.join(SRC_TEX_DIR, "rev63_riverbank_stone_normal_src.png")
    sc, _ = _setup_cycles_ortho_render(512, ortho_scale=tile_s, samples=16, transparent=False, raw_normal=True)
    _switch_all_mats_pass("normal")
    sc.render.filepath = nrm_src
    bpy.ops.render.render(write_still=True)
    print(f"[BAKE] Riverbank Rip-Rap Stone baked -> {alb_src}, {nrm_src}")
    return {"albedo_src": alb_src, "normal_src": nrm_src}


def bake_03_river_reeds_and_hyacinth_rgba() -> dict:
    """Render 1024x1024 transparent-film 3D Cycles botanical sprite sheet for Vietnamese reeds & water hyacinth!

    4 Clean Quadrants (Blender UV: v=0 bottom, v=1 top):
      - TL (x:-2..0, y:0..+2): Tall Vietnamese river reeds clump (co lau/say) w/ silvery-buff feathery plumes
      - TR (x:0..+2, y:0..+2): Dense riverside sedge/reed cluster (co lac ven song) w/ ochre basal stalks
      - BL (x:-2..0, y:-2..0): Floating water hyacinth rosette (beo luc binh) w/ rounded leaves + lavender spike
      - BR (x:0..+2, y:-2..0): Lush side/oblique water hyacinth floating mat cluster
    """
    import bmesh
    import bpy
    from mathutils import Vector
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import toe3_kit_utils as tku

    tku.clear_blender_scene()

    # Natural desaturated Vietnamese tropical botanical materials (strictly zero neon green!)
    m_reed_green = _make_dual_bake_mat(
        "m_reed_green", (0.14, 0.21, 0.085), (0.09, 0.14, 0.055),
        noise_scale=12.0, bump_strength=0.18, roughness=0.72, ao_strength=0.35
    )
    m_reed_olive = _make_dual_bake_mat(
        "m_reed_olive", (0.20, 0.24, 0.10), (0.27, 0.24, 0.11),
        noise_scale=10.0, bump_strength=0.20, roughness=0.78, ao_strength=0.35
    )
    m_reed_dry = _make_dual_bake_mat(
        "m_reed_dry", (0.34, 0.28, 0.15), (0.24, 0.19, 0.10),
        noise_scale=14.0, bump_strength=0.22, roughness=0.84, ao_strength=0.35
    )
    m_plume_buff = _make_dual_bake_mat(
        "m_plume_buff", (0.48, 0.44, 0.35), (0.37, 0.33, 0.24),
        noise_scale=28.0, bump_strength=0.30, roughness=0.92, ao_strength=0.30
    )
    m_hyacinth_leaf = _make_dual_bake_mat(
        "m_hyacinth_leaf", (0.13, 0.22, 0.09), (0.17, 0.26, 0.11),
        noise_scale=16.0, bump_strength=0.16, roughness=0.52, ao_strength=0.38
    )
    m_hyacinth_stem = _make_dual_bake_mat(
        "m_hyacinth_stem", (0.19, 0.26, 0.12), (0.14, 0.19, 0.08),
        noise_scale=18.0, bump_strength=0.14, roughness=0.58, ao_strength=0.35
    )
    m_hyacinth_flower = _make_dual_bake_mat(
        "m_hyacinth_flower", (0.36, 0.30, 0.44), (0.46, 0.41, 0.50),
        noise_scale=24.0, bump_strength=0.12, roughness=0.74, ao_strength=0.25
    )
    m_cattail_brown = _make_dual_bake_mat(
        "m_cattail_brown", (0.17, 0.10, 0.055), (0.12, 0.07, 0.04),
        noise_scale=30.0, bump_strength=0.35, roughness=0.92, ao_strength=0.35
    )
    mats = [m_reed_green, m_reed_olive, m_reed_dry, m_plume_buff, m_hyacinth_leaf, m_hyacinth_stem, m_hyacinth_flower, m_cattail_brown]

    bm = bmesh.new()
    rng = random.Random(20260614)

    def _add_curved_blade(x0, y0, z0, length, width_base, lean_x, arch_y, mat_i, segs=7):
        """Add an arching tapered 3D botanical reed blade facing +Z camera."""
        prev_l, prev_r = None, None
        for i in range(segs + 1):
            t = i / float(segs)
            # Smooth arching trajectory in XY plane with subtle Z depth layering
            bx = x0 + lean_x * (t ** 1.35)
            by = y0 + length * t - arch_y * (t ** 2.4)
            bz = z0 + 0.08 * math.sin(t * math.pi)
            # Width tapers smoothly to sharp botanical tip
            w = width_base * math.sin(max(0.04, (1.0 - t * 0.96)) * math.pi * 0.5)
            # Tangent normal in XY for clean ribbon cross-section
            dx = lean_x * 1.35 * max(0.05, t ** 0.35)
            dy = length - arch_y * 2.4 * (t ** 1.4)
            ln = max(1e-4, math.hypot(dx, dy))
            px, py = -dy / ln, dx / ln
            vl = bm.verts.new(Vector((bx + px * w * 0.5, by + py * w * 0.5, bz)))
            vr = bm.verts.new(Vector((bx - px * w * 0.5, by - py * w * 0.5, bz)))
            if prev_l is not None:
                f = bm.faces.new((prev_l, prev_r, vr, vl))
                f.material_index = mat_i
                f.smooth = True
            prev_l, prev_r = vl, vr

    def _add_feathery_plume(x_top, y_top, z0, plume_h, lean_x):
        """Add a lush feathery silvery-buff Vietnamese co lau reed seed panicle."""
        # Central panicle stem
        _add_curved_blade(x_top, y_top - 0.04, z0 + 0.02, plume_h, 0.022, lean_x * 0.25, 0.05, mat_i=3, segs=5)
        # 18 feathery side plume branchlets fanning smoothly upward & outward
        for k in range(18):
            frac = k / 17.0
            side = -1.0 if (k % 2 == 0) else 1.0
            sx = x_top + lean_x * 0.25 * (frac ** 1.2)
            sy = y_top + plume_h * frac * 0.88
            fl_len = (0.14 + 0.16 * math.sin(frac * math.pi)) * rng.uniform(0.82, 1.15)
            fl_lean = side * (0.09 + 0.11 * (1.0 - 0.5 * frac)) + lean_x * 0.15
            _add_curved_blade(sx, sy, z0 + 0.03 + 0.01 * (k % 3), fl_len, 0.028, fl_lean, 0.04, mat_i=3, segs=4)

    def _add_hyacinth_leaf_petiole(cx, cy, z0, px_off, py_off, leaf_rx, leaf_ry, tilt_ang, mat_leaf=4, mat_stem=5):
        """Add a smooth 28-segment cupped glossy-veined oval hyacinth leaf + swollen bulbous green petiole."""
        # Bulbous swollen pear-shaped petiole stalk (classic Eichhornia crassipes!)
        _add_curved_blade(cx, cy, z0 - 0.04, math.hypot(px_off, py_off) * 0.92, 0.072, px_off * 0.88, 0.015, mat_i=mat_stem, segs=5)
        # Smooth 28-segment cupped glossy leaf with concentric inner ring for soft curved highlight & central midrib!
        lx, ly = cx + px_off, cy + py_off
        ca, sa = math.cos(tilt_ang), math.sin(tilt_ang)
        n_ring = 28
        center_v = bm.verts.new(Vector((lx, ly, z0 + 0.018)))
        inner_v = []
        outer_v = []
        for k in range(n_ring):
            a = 2.0 * math.pi * k / float(n_ring)
            # Authentic rounded-kidney water hyacinth silhouette (softly notched base at a=-pi/2)
            rad_mod = 1.0 + 0.11 * math.sin(a) - 0.07 * math.cos(2.0 * a) + 0.03 * math.sin(3.0 * a)
            for scale_r, dz_v, dst_list in ((0.52, 0.036, inner_v), (1.00, 0.068, outer_v)):
                ux = math.cos(a) * leaf_rx * rad_mod * scale_r
                uy = math.sin(a) * leaf_ry * rad_mod * scale_r
                wx = lx + ux * ca - uy * sa
                wy = ly + ux * sa + uy * ca
                # Gentle arched leaf cup + subtle parallel vein ripple
                wz = z0 + dz_v + 0.014 * abs(math.cos(a)) + 0.004 * math.sin(a * 10.0)
                dst_list.append(bm.verts.new(Vector((wx, wy, wz))))
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            f1 = bm.faces.new((center_v, inner_v[k], inner_v[kn]))
            f1.material_index = mat_leaf
            f1.smooth = True
            f2 = bm.faces.new((inner_v[k], outer_v[k], outer_v[kn], inner_v[kn]))
            f2.material_index = mat_leaf
            f2.smooth = True

    def _add_hyacinth_blossom_spike(bx, by, z0, h=0.36):
        """Add a soft muted lavender-white Vietnamese luc binh blossom spike (zero dark spots)."""
        _add_curved_blade(bx, by, z0 + 0.04, h * 0.62, 0.030, 0.015, 0.01, mat_i=5, segs=4)
        for fi in range(7):
            fy = by + h * (0.40 + 0.09 * fi)
            fx = bx + (-0.042 if fi % 2 == 0 else 0.042) * (1.0 - 0.07 * fi)
            # Smooth 10-sided lavender blossom rosette facing camera
            c_v = bm.verts.new(Vector((fx, fy, z0 + 0.105 + 0.004 * fi)))
            ring = []
            for k in range(10):
                ang = 2.0 * math.pi * k / 10.0 + fi * 0.35
                pr = 0.052 if (k % 2 == 0) else 0.028
                ring.append(bm.verts.new(Vector((fx + math.cos(ang) * pr, fy + math.sin(ang) * pr, z0 + 0.095 + 0.004 * fi))))
            for k in range(10):
                f = bm.faces.new((c_v, ring[k], ring[(k + 1) % 10]))
                f.material_index = 6
                f.smooth = True

    # --- QUADRANT TL (x:-2..0, y:0..+2): Tall Co Lau / Say River Reeds w/ Feathery Plumes ---
    # Generously padded inside x in [-1.84..-0.16], y in [0.10..1.88] (zero inter-quadrant bleed!)
    for i in range(44):
        frac = (i / 43.0) * 2.0 - 1.0
        bx = -1.00 + frac * 0.42 + rng.uniform(-0.06, 0.06)
        by = 0.10 + rng.uniform(0.0, 0.07)
        blen = rng.uniform(1.00, 1.52) * (1.0 - 0.20 * abs(frac))
        bw = rng.uniform(0.038, 0.072)
        blean = frac * rng.uniform(0.24, 0.46) + rng.uniform(-0.07, 0.07)
        barch = rng.uniform(0.14, 0.32)
        mi = rng.choices([0, 1, 2], weights=[52, 32, 16])[0]
        _add_curved_blade(bx, by, rng.uniform(-0.10, 0.10), blen, bw, blean, barch, mat_i=mi, segs=8)
    plume_specs = [
        (-1.24, 0.11, 1.14, -0.18, 0.42),
        (-1.06, 0.10, 1.28, -0.05, 0.45),
        (-0.88, 0.10, 1.24,  0.12, 0.44),
        (-0.74, 0.12, 1.08,  0.20, 0.38),
        (-1.14, 0.12, 1.04, -0.25, 0.35),
    ]
    for (px, py, sh, sl, ph) in plume_specs:
        _add_curved_blade(px, py, 0.12, sh, 0.028, sl, 0.05, mat_i=2, segs=6)
        _add_feathery_plume(px + sl, py + sh - 0.06, 0.14, ph, sl * 0.75)

    # --- QUADRANT TR (x:0..+2, y:0..+2): Dense Riverbank Sedge & Cattail Reeds ---
    for i in range(52):
        frac = (i / 51.0) * 2.0 - 1.0
        bx = 1.00 + frac * 0.46 + rng.uniform(-0.06, 0.06)
        by = 0.10 + rng.uniform(0.0, 0.07)
        blen = rng.uniform(0.88, 1.54) * (1.0 - 0.18 * abs(frac))
        bw = rng.uniform(0.042, 0.080)
        blean = frac * rng.uniform(0.22, 0.44) + rng.uniform(-0.06, 0.06)
        barch = rng.uniform(0.10, 0.28)
        mi = rng.choices([0, 1, 2], weights=[58, 28, 14])[0]
        _add_curved_blade(bx, by, rng.uniform(-0.12, 0.12), blen, bw, blean, barch, mat_i=mi, segs=8)
    # 3 dark-brown tropical reed cattail heads rising through sedges
    for (cx_t, cl_t, ch_t) in ((0.76, -0.10, 1.25), (1.04, 0.04, 1.40), (1.28, 0.16, 1.22)):
        _add_curved_blade(cx_t, 0.10, 0.14, ch_t, 0.028, cl_t, 0.03, mat_i=0, segs=5)
        _add_curved_blade(cx_t + cl_t, 0.10 + ch_t - 0.04, 0.16, 0.24, 0.072, cl_t * 0.15, 0.01, mat_i=7, segs=4)

    # --- QUADRANT BL (x:-2..0, y:-2..0): Water Hyacinth Rosette (Beo Luc Binh) w/ Lavender Blossoms ---
    # Centered around (-1.0, -1.05), cleanly padded inside x in [-1.88..-0.12], y in [-1.88..-0.12]
    hy_leaves_bl = [
        (-0.48,  0.18, 0.26, 0.23,  0.35), (-0.36, -0.26, 0.27, 0.23, -0.40),
        ( 0.02, -0.44, 0.28, 0.24,  0.05), ( 0.42, -0.22, 0.27, 0.23,  0.42),
        ( 0.50,  0.18, 0.26, 0.23, -0.35), ( 0.24,  0.46, 0.25, 0.23, -0.15),
        (-0.22,  0.48, 0.25, 0.22,  0.22), (-0.58, -0.04, 0.24, 0.21,  0.12),
        ( 0.58, -0.02, 0.24, 0.21, -0.10), (-0.18, -0.08, 0.23, 0.20,  0.30),
        ( 0.18, -0.06, 0.23, 0.20, -0.28), ( 0.00,  0.24, 0.24, 0.21,  0.04),
        (-0.34,  0.28, 0.22, 0.20,  0.45), ( 0.34,  0.28, 0.22, 0.20, -0.45),
        ( 0.00, -0.24, 0.22, 0.19,  0.00),
    ]
    for idx, (ox, oy, rx, ry, ang) in enumerate(hy_leaves_bl):
        _add_hyacinth_leaf_petiole(-1.00, -1.06, -0.05 + idx * 0.012, ox, oy, rx, ry, ang,
                                   mat_leaf=(4 if idx % 3 != 0 else 1), mat_stem=5)
    # 2 delicate muted lavender-white water hyacinth flower spikes
    _add_hyacinth_blossom_spike(-1.12, -1.02, 0.18, h=0.42)
    _add_hyacinth_blossom_spike(-0.84, -1.08, 0.19, h=0.38)

    # --- QUADRANT BR (x:0..+2, y:-2..0): Dense Floating Water Hyacinth Pad Cluster (Side/Oblique Profile) ---
    # Designed for low upright & angled floating mats along riverbanks (base at y=-1.86, mounded up to y=-0.38)
    hy_br_specs = [
        (0.46, -1.70, -0.10, 0.28, 0.24, 0.21,  0.32),
        (0.72, -1.72, -0.04, 0.44, 0.27, 0.24,  0.18),
        (1.00, -1.74,  0.02, 0.56, 0.28, 0.25,  0.02),
        (1.28, -1.72, -0.02, 0.46, 0.27, 0.24, -0.16),
        (1.54, -1.70, -0.08, 0.30, 0.24, 0.21, -0.32),
        (0.58, -1.76,  0.05, 0.62, 0.25, 0.22,  0.28),
        (0.86, -1.78,  0.08, 0.78, 0.27, 0.24,  0.10),
        (1.16, -1.78,  0.09, 0.76, 0.27, 0.24, -0.12),
        (1.42, -1.76,  0.05, 0.60, 0.25, 0.22, -0.26),
        (0.74, -1.80,  0.13, 0.94, 0.24, 0.21,  0.14),
        (1.02, -1.80,  0.15, 1.02, 0.26, 0.22,  0.00),
        (1.30, -1.80,  0.13, 0.92, 0.24, 0.21, -0.14),
        (0.40, -1.78,  0.02, 0.14, 0.22, 0.19,  0.40),
        (1.60, -1.78,  0.02, 0.14, 0.22, 0.19, -0.40),
    ]
    for idx, (bx, by, bz, oy, rx, ry, ang) in enumerate(hy_br_specs):
        ox = math.sin(ang) * oy * 0.35
        _add_hyacinth_leaf_petiole(bx, by, bz, ox, oy, rx, ry, ang,
                                   mat_leaf=(4 if idx % 3 != 0 else 1), mat_stem=5)
    # 1 subtle flower spike crowning the floating mat
    _add_hyacinth_blossom_spike(1.02, -1.16, 0.22, h=0.46)

    mesh = bpy.data.meshes.new("RiverReedsHyacinthMesh")
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("RiverReedsHyacinthObj", mesh)
    bpy.context.collection.objects.link(obj)

    reeds_src = os.path.join(SRC_TEX_DIR, "rev63_river_reeds_rgba_src.png")
    sc, _ = _setup_cycles_ortho_render(1024, ortho_scale=4.0, samples=28, transparent=True, raw_normal=False)
    _switch_all_mats_pass("albedo")
    sc.render.filepath = reeds_src
    bpy.ops.render.render(write_still=True)
    print(f"[BAKE] River Reeds & Water Hyacinth RGBA baked -> {reeds_src}")
    return {"reeds_src": reeds_src}


def bake_all_rev63_source_textures() -> dict:
    r1 = bake_01_street_chaos_atlas()
    r2 = bake_02_riverbank_stone_seamless()
    r3 = bake_03_river_reeds_and_hyacinth_rgba()
    return {**r1, **r2, **r3}


# ===========================================================================
# PART 2: SYSTEM PYTHON PBR COMPILER (Pillow + NumPy -> Square PoT, ICC-free, Alpha-Dilated)
# ===========================================================================
def compile_all_rev63_textures() -> dict:
    """Compile all 5 Cycles-baked source PNGs into Square PoT runtime PBRs in assets/world_vn/textures/."""
    import colorsys
    import numpy as np
    from PIL import Image

    os.makedirs(TEX_DIR, exist_ok=True)
    results = {}

    def _calibrate_and_save_albedo_jpg(src_png: str, out_jpg: str, dim: int, max_srgb_cap: float = 0.81):
        assert os.path.isfile(src_png), f"Missing Cycles source albedo: {src_png}"
        im = Image.open(src_png).convert("RGB")
        if im.size != (dim, dim):
            im = im.resize((dim, dim), Image.Resampling.LANCZOS)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        # Enforce ADR-0008 Rev 6.2 Physical Albedo ceiling (ZERO pure white!) via soft shoulder roll-off
        arr = np.where(arr > 0.72, 0.72 + (arr - 0.72) * ((max_srgb_cap - 0.72) / 0.28), arr)
        arr = np.clip(arr, 0.0, max_srgb_cap)
        out_u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
        Image.fromarray(out_u8, mode="RGB").save(
            out_jpg, format="JPEG", quality=88, subsampling=0, progressive=False, optimize=True
        )
        p95 = float(np.percentile(arr.max(axis=-1), 95))
        print(f"[COMPILE JPG] {os.path.basename(out_jpg):36s} | {dim}x{dim} | {os.path.getsize(out_jpg)/1024:6.1f} KB | p95_srgb={p95:.3f}")
        return out_jpg

    def _compile_opengl_normal_png(src_png: str, out_png: str, dim: int, strength_boost: float = 1.15):
        assert os.path.isfile(src_png), f"Missing Cycles source normal: {src_png}"
        im = Image.open(src_png).convert("RGB")
        if im.size != (dim, dim):
            im = im.resize((dim, dim), Image.Resampling.LANCZOS)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        # Decode -> normalize tangent-space vector -> subtle crisp boost -> re-encode OpenGL RGB
        nx = (arr[:, :, 0] * 2.0 - 1.0) * float(strength_boost)
        ny = (arr[:, :, 1] * 2.0 - 1.0) * float(strength_boost)
        nz = np.maximum(0.25, arr[:, :, 2] * 2.0 - 1.0)
        ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        nx /= ln
        ny /= ln
        nz /= ln
        enc = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
        out_u8 = np.clip(np.round(enc * 255.0), 0, 255).astype(np.uint8)
        Image.fromarray(out_u8, mode="RGB").save(out_png, format="PNG", optimize=True)
        mr, mg, mb = float(out_u8[:, :, 0].mean()), float(out_u8[:, :, 1].mean()), float(out_u8[:, :, 2].mean())
        print(f"[COMPILE NRM] {os.path.basename(out_png):36s} | {dim}x{dim} | {os.path.getsize(out_png)/1024:6.1f} KB | mean=({mr:.1f},{mg:.1f},{mb:.1f})")
        return out_png

    def _compile_river_reeds_rgba(src_png: str, out_png: str, dim: int = 512):
        assert os.path.isfile(src_png), f"Missing Cycles source RGBA reeds: {src_png}"
        im = Image.open(src_png).convert("RGBA")
        arr = np.asarray(im, dtype=np.float32)
        rgb_src = arr[:, :, :3] / 255.0
        a_src = arr[:, :, 3] / 255.0

        # Premultiplied-alpha LANCZOS downsampling (1024 -> 512) -> ZERO dark/white/magenta fringe!
        def _rs(ch):
            return np.asarray(Image.fromarray(ch.astype(np.float32), mode="F").resize((dim, dim), Image.Resampling.LANCZOS), dtype=np.float32)

        a_512 = np.clip(_rs(a_src), 0.0, 1.0)
        r_pm = _rs(rgb_src[:, :, 0] * a_src)
        g_pm = _rs(rgb_src[:, :, 1] * a_src)
        b_pm = _rs(rgb_src[:, :, 2] * a_src)

        valid = a_512 > 0.03
        safe_a = np.where(valid, a_512, 1.0)
        r_512 = np.where(valid, np.clip(r_pm / safe_a, 0.0, 0.80), 48.0 / 255.0)
        g_512 = np.where(valid, np.clip(g_pm / safe_a, 0.0, 0.80), 74.0 / 255.0)
        b_512 = np.where(valid, np.clip(b_pm / safe_a, 0.0, 0.80), 34.0 / 255.0)

        # Gentle Rev 6.2 natural tropical desaturation pass on visible pixels so mean HSV sat <= 0.50!
        luma = 0.2126 * r_512 + 0.7152 * g_512 + 0.0722 * b_512
        sat_keep = 0.82
        r_512 = np.clip(luma + (r_512 - luma) * sat_keep, 0.0, 0.80)
        g_512 = np.clip(luma + (g_512 - luma) * sat_keep, 0.0, 0.80)
        b_512 = np.clip(luma + (b_512 - luma) * sat_keep, 0.0, 0.80)

        # Clean alpha floor for crisp alphaCutoff=0.22 MASK rendering (keeps delicate reed plumes lush!)
        a_512 = np.where(a_512 < 0.06, 0.0, a_512)
        a_u8 = np.clip(np.round(a_512 * 255.0), 0, 255).astype(np.uint8)

        # Pre-fill alpha==0 with natural dark olive riverbank green (48, 74, 34) + 20-pass edge RGB dilation!
        rgb = np.stack([r_512 * 255.0, g_512 * 255.0, b_512 * 255.0], axis=-1).astype(np.float32)
        known = a_u8 >= 16
        rgb[~known] = np.array([48.0, 74.0, 34.0], dtype=np.float32)

        offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
        for _ in range(20):
            acc = np.zeros_like(rgb)
            cnt = np.zeros((dim, dim), dtype=np.float32)
            for dy, dx in offsets:
                y0_s, y1_s = max(0, -dy), min(dim, dim - dy)
                x0_s, x1_s = max(0, -dx), min(dim, dim - dx)
                y0_d, y1_d = max(0, dy), min(dim, dim + dy)
                x0_d, x1_d = max(0, dx), min(dim, dim + dx)
                nb_k = known[y0_s:y1_s, x0_s:x1_s]
                acc[y0_d:y1_d, x0_d:x1_d] += rgb[y0_s:y1_s, x0_s:x1_s] * nb_k[:, :, None]
                cnt[y0_d:y1_d, x0_d:x1_d] += nb_k.astype(np.float32)
            fill_mask = (~known) & (cnt > 0.0)
            if not np.any(fill_mask):
                break
            rgb[fill_mask] = acc[fill_mask] / cnt[fill_mask, None]
            known[fill_mask] = True

        rgb_u8 = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
        rgba_u8 = np.dstack([rgb_u8, a_u8])
        Image.fromarray(rgba_u8, mode="RGBA").save(out_png, format="PNG", optimize=True)

        # Print HSV saturation & quadrant UV bounds
        vis_mask = a_u8 >= 64
        vis_rgb = rgb_u8[vis_mask].astype(np.float32) / 255.0
        sats = [colorsys.rgb_to_hsv(float(p[0]), float(p[1]), float(p[2]))[1] for p in vis_rgb[::8]]
        mean_sat = sum(sats) / max(1, len(sats))
        print(f"[COMPILE RGBA] {os.path.basename(out_png):35s} | {dim}x{dim} | {os.path.getsize(out_png)/1024:6.1f} KB | mean_sat={mean_sat:.3f}")
        quads = {
            "TL_reeds_plume":    (0, 0, 256, 256),
            "TR_sedge_cattail":  (256, 0, 512, 256),
            "BL_hyacinth_top":   (0, 256, 256, 512),
            "BR_hyacinth_side":  (256, 256, 512, 512),
        }
        uv_bounds = {}
        for qn, (qx0, qy0, qx1, qy1) in quads.items():
            ys, xs = np.where(a_u8[qy0:qy1, qx0:qx1] > 28)
            if len(xs) > 0:
                px0 = max(qx0 + 2, qx0 + int(xs.min()) - 2)
                px1 = min(qx1 - 2, qx0 + int(xs.max()) + 3)
                py0 = max(qy0 + 2, qy0 + int(ys.min()) - 2)
                py1 = min(qy1 - 2, qy0 + int(ys.max()) + 3)
                uv_bounds[qn] = (round(px0 / 512.0, 4), round(1.0 - py1 / 512.0, 4), round(px1 / 512.0, 4), round(1.0 - py0 / 512.0, 4))
                print(f"  UV {qn:18s} = {uv_bounds[qn]}")
        return out_png, uv_bounds

    results["street_chaos_albedo"] = _calibrate_and_save_albedo_jpg(
        os.path.join(SRC_TEX_DIR, "rev63_street_chaos_albedo_src.png"),
        os.path.join(TEX_DIR, "vn_rev63_street_chaos_albedo.jpg"),
        1024, max_srgb_cap=0.80,
    )
    results["street_chaos_normal"] = _compile_opengl_normal_png(
        os.path.join(SRC_TEX_DIR, "rev63_street_chaos_normal_src.png"),
        os.path.join(TEX_DIR, "vn_rev63_street_chaos_normal.png"),
        512, strength_boost=1.20,
    )
    results["riverbank_stone_albedo"] = _calibrate_and_save_albedo_jpg(
        os.path.join(SRC_TEX_DIR, "rev63_riverbank_stone_albedo_src.png"),
        os.path.join(TEX_DIR, "vn_rev63_riverbank_stone_albedo.jpg"),
        512, max_srgb_cap=0.74,
    )
    results["riverbank_stone_normal"] = _compile_opengl_normal_png(
        os.path.join(SRC_TEX_DIR, "rev63_riverbank_stone_normal_src.png"),
        os.path.join(TEX_DIR, "vn_rev63_riverbank_stone_normal.png"),
        512, strength_boost=1.18,
    )
    reeds_out, reeds_uv = _compile_river_reeds_rgba(
        os.path.join(SRC_TEX_DIR, "rev63_river_reeds_rgba_src.png"),
        os.path.join(TEX_DIR, "vn_rev63_river_reeds_rgba.png"),
        512,
    )
    results["river_reeds_rgba"] = reeds_out
    results["river_reeds_uv"] = reeds_uv
    return results


# ===========================================================================
# PART 3: SHARED REV 6.1/6.2/6.3 BMESH & CALIBRATION HELPERS FOR ALL 17 GLBs
# ===========================================================================
# Verified UV rects on vn_rev63_street_chaos_albedo.jpg (1024x1024, Blender UV v=0 bot, v=1 top)
UV_SC_RUST_TIN      = (0.012, 0.762, 0.238, 0.988)
UV_SC_BLUE_TIN      = (0.262, 0.762, 0.488, 0.988)
UV_SC_RED_TIN       = (0.512, 0.762, 0.738, 0.988)
UV_SC_AWNING_STR    = (0.762, 0.762, 0.988, 0.988)

UV_SC_SHUTTER       = (0.012, 0.512, 0.238, 0.738)
UV_SC_ACCORDION     = (0.262, 0.512, 0.488, 0.738)
UV_SC_AC_FAN        = (0.506, 0.516, 0.630, 0.734)
UV_SC_LOUVER        = (0.642, 0.522, 0.736, 0.728)
UV_SC_AC_SIDE       = (0.510, 0.515, 0.560, 0.575)
UV_SC_INOX_TANK     = (0.762, 0.512, 0.988, 0.738)

UV_SC_STUCCO_OCHRE  = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE   = (0.262, 0.262, 0.488, 0.488)
UV_SC_STUCCO_TERRA  = (0.512, 0.262, 0.738, 0.488)
UV_SC_TILE_DADO     = (0.762, 0.262, 0.988, 0.488)

UV_SC_SIGN_TEAL     = (0.012, 0.132, 0.238, 0.238)
UV_SC_SIGN_RED      = (0.012, 0.012, 0.238, 0.118)
UV_SC_CLAY_POT      = (0.262, 0.012, 0.365, 0.238)
UV_SC_CONC_POT      = (0.385, 0.012, 0.488, 0.238)
UV_SC_PLAST_BLUE    = (0.512, 0.012, 0.615, 0.238)
UV_SC_PLAST_RED     = (0.635, 0.012, 0.738, 0.238)
UV_SC_CONE_ORANGE   = (0.762, 0.132, 0.988, 0.238)
UV_SC_BUMPER_YB     = (0.762, 0.012, 0.988, 0.118)

# Verified UV rects on vn_rev63_river_reeds_rgba.png (512x512 RGBA, alpha-dilated)
UV_REED_TL_PLUME    = (0.0273, 0.5195, 0.4551, 0.9688)
UV_REED_TR_SEDGE    = (0.5273, 0.5195, 0.9414, 0.9277)
UV_HYACINTH_BL_TOP  = (0.0410, 0.0605, 0.4570, 0.4238)
UV_HYACINTH_BR_SIDE = (0.5449, 0.0391, 0.9551, 0.3730)

# Verified UV rects on existing shared assets/world_vn/textures/ sheets
UV_ROOF_PLASTER     = (0.015, 0.515, 0.485, 0.985)  # vn_materials_roof_albedo.jpg
UV_ROOF_CONCRETE    = (0.515, 0.265, 0.985, 0.485)
UV_ROOF_DARK_STEEL  = (0.520, 0.020, 0.980, 0.230)
UV_ROOF_ZINC_CORR   = (0.264, 0.014, 0.486, 0.486)
UV_ROOF_GREEN_CORR  = (0.015, 0.015, 0.238, 0.485)
UV_ROOF_CLAY_TILE   = (0.515, 0.515, 0.985, 0.985)

UV_TRIM_WHITE_CONC  = (0.010, 0.834, 0.990, 0.990)  # vn_bonnuoc_architectural_trim_albedo.jpg
UV_TRIM_BLUE_STRIPE = (0.010, 0.794, 0.990, 0.816)
UV_TRIM_NAVY_ALU    = (0.010, 0.510, 0.990, 0.742)
UV_TRIM_FLUTED_SILV = (0.010, 0.264, 0.990, 0.476)
UV_TRIM_CREAM       = (0.010, 0.134, 0.990, 0.234)
UV_TRIM_PLINTH      = (0.010, 0.004, 0.990, 0.050)

UV_TR_METRO_BLUE    = (0.020, 0.020, 0.480, 0.240)  # vn_transit_arch_albedo.jpg
UV_TR_WHITE_ALU     = (0.520, 0.520, 0.980, 0.980)

UV_BR_TEAL_CORR     = (0.015, 0.260, 0.485, 0.485)  # vn_km04_bridge_river_albedo.jpg
UV_BR_CONC_WALL     = (0.015, 0.515, 0.485, 0.985)
UV_BR_DARK_STEEL    = (0.515, 0.265, 0.985, 0.485)

UV_IND_SILVER       = (0.085, 0.865, 0.488, 0.985)  # vn_km02_industrial_albedo.jpg (verified!)
UV_IND_WAREHOUSE    = (0.258, 0.008, 0.490, 0.490)
UV_IND_BLUE         = (0.512, 0.666, 0.988, 0.704)

UV_VT_ACP_WHITE     = (0.510, 0.510, 0.990, 0.990)  # vn_km05_vungtau_bienhoa_albedo.jpg (verified!)
UV_VT_CONC_FLYOVER  = (0.010, 0.010, 0.490, 0.490)
UV_VT_CORR_SILVER   = (0.508, 0.342, 0.992, 0.492)

TEX_URI_MAP_REV63 = {
    "vn_rev63_street_chaos_albedo.jpg":         "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":         "../textures/vn_rev63_street_chaos_normal.png",
    "vn_rev63_riverbank_stone_albedo.jpg":      "../textures/vn_rev63_riverbank_stone_albedo.jpg",
    "vn_rev63_riverbank_stone_normal.png":      "../textures/vn_rev63_riverbank_stone_normal.png",
    "vn_rev63_river_reeds_rgba.png":            "../textures/vn_rev63_river_reeds_rgba.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_transit_arch_albedo.jpg":               "../textures/vn_transit_arch_albedo.jpg",
    "vn_transit_arch_normal.png":               "../textures/vn_transit_arch_normal.png",
    "vn_transit_arch_orm.png":                  "../textures/vn_transit_arch_orm.png",
    "vn_km04_bridge_river_albedo.jpg":          "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":          "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":             "../textures/vn_km04_bridge_river_orm.png",
    "vn_km02_industrial_albedo.jpg":            "../textures/vn_km02_industrial_albedo.jpg",
    "vn_km02_industrial_normal.png":            "../textures/vn_km02_industrial_normal.png",
    "vn_km02_industrial_orm.png":               "../textures/vn_km02_industrial_orm.png",
    "vn_km05_vungtau_bienhoa_albedo.jpg":       "../textures/vn_km05_vungtau_bienhoa_albedo.jpg",
    "vn_km05_vungtau_bienhoa_normal.png":       "../textures/vn_km05_vungtau_bienhoa_normal.png",
    "vn_km05_vungtau_bienhoa_orm.png":          "../textures/vn_km05_vungtau_bienhoa_orm.png",
    "vn_foliage_bark_albedo.jpg":               "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png":               "../textures/vn_foliage_bark_normal.png",
}


def add_quad_g(bm, p_bl, p_br, p_tr, p_tl, uv_box, mat_idx=0):
    import toe3_kit_utils as tku
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    return f


def add_tri_g(bm, p0, p1, p2, uv_box, mat_idx=0):
    import toe3_kit_utils as tku
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (um, v1))):
        lp[uv_layer].uv = uv
    return f


def add_box_g(
    bm, center_g, size_g, uv_front, mat_idx=0,
    uv_back=None, uv_side=None, uv_top=None, uv_bottom=None,
    skip_front=False, skip_back=False, skip_left=False,
    skip_right=False, skip_top=False, skip_bottom=False,
):
    cx, cy, cz = center_g
    hx, hy, hz = size_g[0] * 0.5, size_g[1] * 0.5, size_g[2] * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    z0, z1 = cz - hz, cz + hz
    uv_back = uv_back or uv_front
    uv_side = uv_side or uv_front
    uv_top = uv_top or uv_side
    uv_bottom = uv_bottom or uv_top
    if not skip_front:
        add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_front, mat_idx)
    if not skip_back:
        add_quad_g(bm, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), uv_back, mat_idx)
    if not skip_right:
        add_quad_g(bm, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), uv_side, mat_idx)
    if not skip_left:
        add_quad_g(bm, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), uv_side, mat_idx)
    if not skip_top:
        add_quad_g(bm, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), uv_top, mat_idx)
    if not skip_bottom:
        add_quad_g(bm, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_bottom, mat_idx)


def add_cyl_g(bm, center_g, r_bot, r_top, height, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_SC_INOX_TANK, cap_bot=True, cap_top=True):
    """Build a right-handed cylinder/cone in Godot metric space along X, Y, or Z."""
    from mathutils import Vector
    import toe3_kit_utils as tku
    cx, cy, cz = center_g
    hh = height * 0.5
    ring0, ring1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        if axis_g == "Y":
            p0 = (cx + r_bot * ca, cy - hh, cz - r_bot * sa)
            p1 = (cx + r_top * ca, cy + hh, cz - r_top * sa)
        elif axis_g == "X":
            p0 = (cx - hh, cy + r_bot * ca, cz + r_bot * sa)
            p1 = (cx + hh, cy + r_top * ca, cz + r_top * sa)
        else:
            p0 = (cx + r_bot * ca, cy + r_bot * sa, cz - hh)
            p1 = (cx + r_top * ca, cy + r_top * sa, cz + hh)
        ring0.append(bm.verts.new(tku.g2b(*p0)))
        ring1.append(bm.verts.new(tku.g2b(*p1)))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        tu0 = u0 + (u1 - u0) * (k / float(segs))
        tu1 = u0 + (u1 - u0) * ((k + 1) / float(segs))
        f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
        f.material_index = mat_idx
        if axis_g == "X":
            # Map V along cylinder axis so horizontal atlas ribs (like inox tank) wrap circumferentially!
            uvs_f = ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))
        else:
            uvs_f = ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))
        for lp, uv in zip(f.loops, uvs_f):
            lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and r_bot > 1e-4:
        f = bm.faces.new(list(reversed(ring0)))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and r_top > 1e-4:
        f = bm.faces.new(ring1)
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_strut_g(bm, p0_g, p1_g, radius, segs, uv_box, mat_idx=0, cap_ends=False):
    """Build a 3D cylindrical/square steel strut between two Godot 3D points."""
    from mathutils import Vector
    import toe3_kit_utils as tku
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    d = b - a
    if d.length < 1e-5:
        return
    tan = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    s1 = tan.cross(up).normalized()
    s2 = s1.cross(tan).normalized()
    r0, r1 = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / float(segs)
        off = (s1 * math.cos(ang) + s2 * math.sin(ang)) * radius
        r0.append(bm.verts.new(a + off))
        r1.append(bm.verts.new(b + off))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
    if cap_ends:
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for ring in (list(reversed(r0)), r1):
            fc = bm.faces.new(ring)
            fc.material_index = mat_idx
            for lp in fc.loops:
                lp[uv_layer].uv = (um, vm)


def add_sloped_roof_z(bm, x0, x1, y_front, z_front, y_back, z_back, thick, uv_top, uv_bot, uv_edge, mat_idx=0):
    """Add a solid watertight sloped corrugated roof/awning slab sloping along Z (z_front > z_back)."""
    t = float(thick)
    # Top (+Y normal), Bottom (-Y normal), Front (+Z), Back (-Z), Left (-X), Right (+X)
    add_quad_g(bm, (x0, y_front, z_front), (x1, y_front, z_front), (x1, y_back, z_back), (x0, y_back, z_back), uv_top, mat_idx)
    add_quad_g(bm, (x0, y_back - t, z_back), (x1, y_back - t, z_back), (x1, y_front - t, z_front), (x0, y_front - t, z_front), uv_bot, mat_idx)
    add_quad_g(bm, (x0, y_front - t, z_front), (x1, y_front - t, z_front), (x1, y_front, z_front), (x0, y_front, z_front), uv_edge, mat_idx)
    add_quad_g(bm, (x1, y_back - t, z_back), (x0, y_back - t, z_back), (x0, y_back, z_back), (x1, y_back, z_back), uv_edge, mat_idx)
    add_quad_g(bm, (x0, y_back - t, z_back), (x0, y_front - t, z_front), (x0, y_front, z_front), (x0, y_back, z_back), uv_edge, mat_idx)
    add_quad_g(bm, (x1, y_front - t, z_front), (x1, y_back - t, z_back), (x1, y_back, z_back), (x1, y_front, z_front), uv_edge, mat_idx)


def add_gable_roof_g(bm, cx, cz, w, d, y_eave, ridge_h, over_x, over_z, uv_roof, uv_gable, mat_roof=0, mat_gable=0, ridge_along="X", thick=0.12):
    """Build a crisp watertight pitched gable roof in Godot space (ridge along X or Z)."""
    hx = w * 0.5 + over_x
    hz = d * 0.5 + over_z
    t = float(thick)
    if ridge_along == "X":
        # Front slope (+Z), Back slope (-Z)
        add_sloped_roof_z(bm, cx - hx, cx + hx, y_eave, cz + hz, y_eave + ridge_h, cz, t, uv_roof, uv_roof, uv_roof, mat_roof)
        add_sloped_roof_z(bm, cx - hx, cx + hx, y_eave + ridge_h, cz, y_eave, cz - hz, t, uv_roof, uv_roof, uv_roof, mat_roof)
        # Left & Right gable triangles
        g_hx, g_hz = w * 0.5, d * 0.5
        add_tri_g(bm, (cx - g_hx, y_eave, cz - g_hz), (cx - g_hx, y_eave, cz + g_hz), (cx - g_hx, y_eave + ridge_h, cz), uv_gable, mat_gable)
        add_tri_g(bm, (cx + g_hx, y_eave, cz + g_hz), (cx + g_hx, y_eave, cz - g_hz), (cx + g_hx, y_eave + ridge_h, cz), uv_gable, mat_gable)
    else:
        # Ridge along Z: Left slope (-X), Right slope (+X)
        x0, x1 = cx - hx, cx + hx
        z0, z1 = cz - hz, cz + hz
        yr = y_eave + ridge_h
        # Right slope (+X)
        add_quad_g(bm, (cx, yr, z1), (x1, y_eave, z1), (x1, y_eave, z0), (cx, yr, z0), uv_roof, mat_roof)
        add_quad_g(bm, (x1, y_eave - t, z1), (cx, yr - t, z1), (cx, yr - t, z0), (x1, y_eave - t, z0), uv_roof, mat_roof)
        add_quad_g(bm, (x1, y_eave - t, z1), (x1, y_eave - t, z0), (x1, y_eave, z0), (x1, y_eave, z1), uv_roof, mat_roof)
        # Left slope (-X)
        add_quad_g(bm, (x0, y_eave, z1), (cx, yr, z1), (cx, yr, z0), (x0, y_eave, z0), uv_roof, mat_roof)
        add_quad_g(bm, (cx, yr - t, z1), (x0, y_eave - t, z1), (x0, y_eave - t, z0), (cx, yr - t, z0), uv_roof, mat_roof)
        add_quad_g(bm, (x0, y_eave - t, z0), (x0, y_eave - t, z1), (x0, y_eave, z1), (x0, y_eave, z0), uv_roof, mat_roof)
        # Front (+Z) & Back (-Z) gable triangles
        g_hx, g_hz = w * 0.5, d * 0.5
        add_tri_g(bm, (cx - g_hx, y_eave, cz + g_hz), (cx + g_hx, y_eave, cz + g_hz), (cx, yr, cz + g_hz), uv_gable, mat_gable)
        add_tri_g(bm, (cx + g_hx, y_eave, cz - g_hz), (cx - g_hx, y_eave, cz - g_hz), (cx, yr, cz - g_hz), uv_gable, mat_gable)


def add_inox_water_tank_g(bm, cx, y_base, cz, mat_sc=0, mat_steel=1, scale=1.0, axis="X"):
    """Compact authentic Vietnamese stainless inox water tank on elevated steel tripod/quad stand."""
    s = float(scale)
    leg_h = 0.72 * s
    r_tank = 0.48 * s
    l_tank = 1.38 * s
    dx = 0.44 * s if axis == "X" else 0.34 * s
    dz = 0.34 * s if axis == "X" else 0.44 * s
    # 4 sturdy steel stand legs + cross ring
    for sx in (-dx, dx):
        for sz in (-dz, dz):
            add_strut_g(bm, (cx + sx * 1.12, y_base, cz + sz * 1.12), (cx + sx * 0.90, y_base + leg_h + 0.14 * s, cz + sz * 0.90), 0.032 * s, 4, UV_ROOF_DARK_STEEL, mat_steel)
    add_box_g(bm, (cx, y_base + leg_h, cz), (dx * 2.0, 0.06 * s, dz * 2.0), UV_ROOF_DARK_STEEL, mat_steel)
    # Horizontal ribbed stainless steel inox drum
    add_cyl_g(bm, (cx, y_base + leg_h + r_tank, cz), r_tank, r_tank, l_tank, axis_g=axis, segs=8, mat_idx=mat_sc, uv_box=UV_SC_INOX_TANK)
    # Top filler hatch cap
    add_cyl_g(bm, (cx, y_base + leg_h + r_tank * 2.0 + 0.05 * s, cz), 0.16 * s, 0.15 * s, 0.10 * s, axis_g="Y", segs=6, mat_idx=mat_sc, uv_box=UV_SC_INOX_TANK)


def add_ac_condenser_g(bm, cx, cy, cz, facing="+Z", mat_sc=0, mat_steel=1, scale=1.0):
    """Authentic wall/roof-mounted Vietnamese AC outdoor unit with fan grille & L-brackets."""
    s = float(scale)
    w, h, d = 0.82 * s, 0.56 * s, 0.32 * s
    if facing == "+Z":
        add_box_g(bm, (cx, cy, cz), (w, h, d), UV_SC_AC_FAN, mat_sc, uv_back=UV_SC_AC_SIDE, uv_side=UV_SC_LOUVER, uv_top=UV_SC_AC_SIDE, uv_bottom=UV_SC_AC_SIDE)
        for bx in (-0.30 * s, 0.30 * s):
            add_box_g(bm, (cx + bx, cy - h * 0.5 - 0.03 * s, cz - 0.02 * s), (0.05 * s, 0.05 * s, d + 0.06 * s), UV_ROOF_DARK_STEEL, mat_steel)
    elif facing == "-Z":
        add_box_g(bm, (cx, cy, cz), (w, h, d), UV_SC_AC_SIDE, mat_sc, uv_back=UV_SC_AC_FAN, uv_side=UV_SC_LOUVER, uv_top=UV_SC_AC_SIDE, uv_bottom=UV_SC_AC_SIDE)
    elif facing == "+X":
        add_box_g(bm, (cx, cy, cz), (d, h, w), UV_SC_LOUVER, mat_sc, uv_side=UV_SC_AC_FAN, uv_top=UV_SC_AC_SIDE, uv_bottom=UV_SC_AC_SIDE)
    else:
        add_box_g(bm, (cx, cy, cz), (d, h, w), UV_SC_LOUVER, mat_sc, uv_side=UV_SC_AC_FAN, uv_top=UV_SC_AC_SIDE, uv_bottom=UV_SC_AC_SIDE)


def bm_to_object(name: str, bm, mats: list, smooth: bool = False, vcol=(1.0, 1.0, 1.0, 1.0)):
    import bmesh
    import bpy
    import toe3_kit_utils as tku
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.loops.layers.uv.verify()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    tku.set_vertex_color(obj, rgba=vcol, layer_name="Color")
    return obj


def apply_rain_streaks_and_ao(obj, dirt_height_m=0.95, dirt_min=0.56, ao_dist_m=2.20, ao_strength=0.44,
                              rain_streak_strength=0.14, preserve_white_materials=None):
    """Bake BVH Crevice AO + Ground Dirt + vertical tropical monsoon rain-streak weathering into COLOR_0."""
    import toe3_kit_utils as tku
    res = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=dirt_height_m,
        dirt_min=dirt_min,
        ao_samples=16,
        ao_dist_m=ao_dist_m,
        ao_strength=ao_strength,
        preserve_white_materials=preserve_white_materials,
    )
    if rain_streak_strength <= 1e-4:
        return res
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is None:
        return res
    white_set = set(preserve_white_materials or ())
    mat_names = [m.name if m is not None else "" for m in mesh.materials]
    zs = [v.co.z for v in mesh.vertices]
    z_max = max(zs) if zs else 1.0
    n_loops = len(mesh.loops)
    buf = [1.0] * (n_loops * 4)
    col_attr.data.foreach_get("color", buf)
    for poly in mesh.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        if mname in white_set:
            continue
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            # Multi-frequency vertical streak pattern along X/Y (horizontal world axes) + eave/parapet drip darkening
            st = 0.5 + 0.5 * math.sin(v.x * 1.45 + v.y * 1.15) * math.cos(v.x * 0.62 - v.y * 0.85)
            # Subtle darkening near top parapet drip line (top 18% of height) + mid-height streak variation
            top_drip = 0.08 * max(0.0, (v.z - z_max * 0.78) / max(0.5, z_max * 0.22))
            fac = max(0.72, 1.0 - float(rain_streak_strength) * st - top_drip)
            b = li * 4
            buf[b] = max(0.30, buf[b] * fac)
            buf[b + 1] = max(0.30, buf[b + 1] * fac * 0.99)
            buf[b + 2] = max(0.28, buf[b + 2] * fac * 0.96)
    col_attr.data.foreach_set("color", buf)
    mesh.update()
    return res


def patch_glb_base_color_factors(glb_path: str, factor_map: dict) -> None:
    """Write calibrated ADR-0008 Rev 6.2 linear baseColorFactor values into exported binary GLB."""
    with open(glb_path, "rb") as f:
        data = f.read()
    magic, version, _length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header in {glb_path}"
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON"
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
    assert bin_type == b"BIN\x00"
    bin_data = data[bin_off + 8:bin_off + 8 + bin_len]

    patched = 0
    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname in factor_map:
            pbr = mat.setdefault("pbrMetallicRoughness", {})
            pbr["baseColorFactor"] = [round(float(c), 4) for c in factor_map[mname]]
            patched += 1
    assert patched == len(factor_map), f"Expected to patch {len(factor_map)} mats in {glb_path}, got {patched}"

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
    bin_padded = bin_data + (b"\x00" * ((4 - (len(bin_data) % 4)) % 4))
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_padded)
    with open(glb_path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_padded), b"BIN\x00"))
        f.write(bin_padded)


def _make_standard_rev63_mats():
    import toe3_kit_utils as tku
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.82, metallic=0.0, double_sided=False, normal_strength=0.95,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_rev63_roof_conc",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False, normal_strength=0.85,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_rev63_reflective_glass",
        tint=(0.09, 0.17, 0.22, 1.0), roughness=0.09, metallic=0.18,
    )
    return m_sc, m_roof, m_glass


def _add_shophouse_unit(bm, x_center, w, d, z_front, floors, wall_uv, roof_uv, awning_uv,
                        sign_uv, ground_gate_uv, has_balcony=True, has_cage=False, has_tank=True,
                        has_ac=True, has_steps=False, mat_sc=0, mat_roof=1, mat_glass=2):
    """Build one authentic wall-to-wall Vietnamese shophouse unit (0 gaps to neighbors!)."""
    import toe3_kit_utils as tku
    floor_h = 3.25
    gnd_h = 3.65
    h_wall = gnd_h + max(0, floors - 1) * floor_h
    z_back = z_front - d
    z_mid = 0.5 * (z_front + z_back)

    # 1. Ground concrete plinth & optional front sidewalk entry steps (flush Y=0.000m!)
    plinth_h = 0.32 if has_steps else 0.18
    add_box_g(bm, (x_center, plinth_h * 0.5, z_mid), (w, plinth_h, d), UV_ROOF_CONCRETE, mat_roof, skip_bottom=True)
    if has_steps:
        add_box_g(bm, (x_center, 0.08, z_front + 0.32), (w - 0.18, 0.16, 0.64), UV_ROOF_CONCRETE, mat_roof, skip_bottom=True)
        add_box_g(bm, (x_center, 0.24, z_front + 0.14), (w - 0.18, 0.16, 0.28), UV_ROOF_CONCRETE, mat_roof, skip_bottom=True)

    # 2. Inner recessed structural wall core (pulled 0.18m behind z_front -> clean 16cm recessed openings!)
    add_box_g(bm, (x_center, plinth_h + (h_wall - plinth_h) * 0.5, z_mid - 0.09), (w, h_wall - plinth_h, d - 0.18),
              wall_uv, mat_sc, uv_top=UV_SC_CONC_POT, skip_bottom=True)

    # 3. Ground floor facade (ceramic tile dado pilasters + deep 18cm recessed rolling shutter/accordion gate)
    gw = w - 1.10
    pil_w = 0.55
    for sx in (-1.0, 1.0):
        px = x_center + sx * (w * 0.5 - pil_w * 0.5)
        add_box_g(bm, (px, plinth_h + (gnd_h - plinth_h) * 0.5, z_front - 0.09), (pil_w, gnd_h - plinth_h, 0.18),
                  UV_SC_TILE_DADO, mat_sc, skip_back=True, skip_bottom=True)
    # Recessed ground shutter/accordion door panel at z_front - 0.18m + header lintel
    gate_h = 2.75
    add_box_g(bm, (x_center, plinth_h + gate_h + (gnd_h - plinth_h - gate_h) * 0.5, z_front - 0.09),
              (gw, gnd_h - plinth_h - gate_h, 0.18), wall_uv, mat_sc, skip_back=True)
    add_quad_g(bm, (x_center - gw * 0.5, plinth_h, z_front - 0.175), (x_center + gw * 0.5, plinth_h, z_front - 0.175),
               (x_center + gw * 0.5, plinth_h + gate_h, z_front - 0.175), (x_center - gw * 0.5, plinth_h + gate_h, z_front - 0.175),
               ground_gate_uv, mat_sc)
    # Gate jamb reveals
    add_quad_g(bm, (x_center - gw * 0.5, plinth_h, z_front - 0.18), (x_center - gw * 0.5, plinth_h, z_front),
               (x_center - gw * 0.5, plinth_h + gate_h, z_front), (x_center - gw * 0.5, plinth_h + gate_h, z_front - 0.18), UV_SC_TILE_DADO, mat_sc)
    add_quad_g(bm, (x_center + gw * 0.5, plinth_h, z_front), (x_center + gw * 0.5, plinth_h, z_front - 0.18),
               (x_center + gw * 0.5, plinth_h + gate_h, z_front - 0.18), (x_center + gw * 0.5, plinth_h + gate_h, z_front), UV_SC_TILE_DADO, mat_sc)

    # 4. 3D Layered Neutral Vietnamese Commercial Fascia Signboard (0 real brands!)
    sign_y = gnd_h - 0.10
    add_box_g(bm, (x_center, sign_y, z_front + 0.12), (w - 0.24, 1.02, 0.22), sign_uv, mat_sc, uv_side=UV_SC_CONC_POT, uv_top=UV_SC_CONC_POT)

    # 5. Projecting Striped Tarp or Corrugated Street Awning (2.05m projection + twin diagonal steel braces!)
    awn_y_hi = sign_y - 0.52
    awn_y_lo = awn_y_hi - 0.54
    awn_proj = 2.05
    add_sloped_roof_z(bm, x_center - w * 0.48, x_center + w * 0.48, awn_y_lo, z_front + awn_proj,
                      awn_y_hi, z_front + 0.02, 0.06, awning_uv, UV_SC_INOX_TANK, UV_SC_CONC_POT, mat_sc)
    for bx in (x_center - w * 0.40, x_center + w * 0.40):
        add_strut_g(bm, (bx, awn_y_lo - 0.45, z_front + 0.02), (bx, awn_y_lo - 0.03, z_front + awn_proj - 0.18), 0.028, 4, UV_ROOF_DARK_STEEL, mat_roof)

    # 6. Upper Floors (2F..4F): 16cm Recessed Sky-Reflective Windows, Balconies, Iron Grilles & Wall AC Units
    for fi in range(1, floors):
        fy0 = gnd_h + (fi - 1) * floor_h
        fy1 = fy0 + floor_h
        wy0 = fy0 + 0.85
        wy1 = fy1 - 0.58
        wyc = 0.5 * (wy0 + wy1)
        wh = wy1 - wy0
        # Front 16cm masonry surround framing 2 clean recessed openings per unit
        add_box_g(bm, (x_center, 0.5 * (fy0 + wy0), z_front - 0.08), (w, wy0 - fy0, 0.16), wall_uv, mat_sc, skip_back=True)
        add_box_g(bm, (x_center, 0.5 * (wy1 + fy1), z_front - 0.08), (w, fy1 - wy1, 0.16), wall_uv, mat_sc, skip_back=True)
        win_w = min(2.15, (w - 1.50) * 0.5)
        w_off = w * 0.24
        # Left, Center, Right vertical window-band piers (zero Z-fighting!)
        x_l0, x_l1 = x_center - w * 0.5, x_center - w_off - win_w * 0.5
        x_c0, x_c1 = x_center - w_off + win_w * 0.5, x_center + w_off - win_w * 0.5
        x_r0, x_r1 = x_center + w_off + win_w * 0.5, x_center + w * 0.5
        for xa, xb in ((x_l0, x_l1), (x_c0, x_c1), (x_r0, x_r1)):
            if xb - xa > 0.04:
                add_box_g(bm, (0.5 * (xa + xb), wyc, z_front - 0.08), (xb - xa, wh, 0.16), wall_uv, mat_sc, skip_back=True, skip_top=True, skip_bottom=True)
        for wx in (x_center - w_off, x_center + w_off):
            tku.build_recessed_window_cutout(
                bm, center_g=(wx, wyc, z_front), width_m=win_w, height_m=wh, depth_m=0.16, facing="+Z",
                mat_wall_idx=mat_sc, mat_frame_idx=mat_roof, mat_glass_idx=mat_glass,
                uv_jamb=wall_uv, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE,
                mullions=1, frame_proud_m=0.04, sill_overhang_m=0.09, add_lintel_hood=(not has_balcony), add_outer_frame_bars=False,
            )

        # Projecting Concrete Balcony Slab + Iron Balustrade (or Tiger-Cage Balcony Grille!)
        if has_balcony:
            b_proj = 0.95
            add_box_g(bm, (x_center, fy0 + 0.09, z_front + b_proj * 0.5), (w - 0.18, 0.18, b_proj), UV_ROOF_CONCRETE, mat_roof)
            # Top & bottom steel balcony rails + posts
            rail_y = fy0 + 1.02
            add_box_g(bm, (x_center, rail_y, z_front + b_proj - 0.05), (w - 0.24, 0.06, 0.06), UV_ROOF_DARK_STEEL, mat_roof)
            add_box_g(bm, (x_center, fy0 + 0.34, z_front + b_proj - 0.05), (w - 0.24, 0.05, 0.05), UV_ROOF_DARK_STEEL, mat_roof)
            for pi in range(5):
                px = x_center - (w - 0.32) * 0.5 + (w - 0.32) * (pi / 4.0)
                add_box_g(bm, (px, fy0 + 0.56, z_front + b_proj - 0.05), (0.05, 0.88, 0.05), UV_ROOF_DARK_STEEL, mat_roof)
            for sx in (-1.0, 1.0):
                px_e = x_center + sx * (w * 0.5 - 0.14)
                add_box_g(bm, (px_e, rail_y, z_front + b_proj * 0.5), (0.06, 0.06, b_proj), UV_ROOF_DARK_STEEL, mat_roof)
            if has_cage and fi == 1:
                # Iconic Vietnamese iron balcony security cage frame (chuong cop)
                add_box_g(bm, (x_center, fy1 - 0.18, z_front + b_proj - 0.05), (w - 0.24, 0.05, 0.05), UV_ROOF_DARK_STEEL, mat_roof)
                for pi in range(4):
                    px = x_center - (w - 0.40) * 0.5 + (w - 0.40) * (pi / 3.0)
                    add_box_g(bm, (px, fy0 + 1.95, z_front + b_proj - 0.05), (0.04, 1.85, 0.04), UV_ROOF_DARK_STEEL, mat_roof)

        # Wall-mounted AC outdoor condenser unit tucked neatly on balcony flank!
        if has_ac and fi == 1:
            add_ac_condenser_g(bm, x_center + w * 0.34, fy0 + 0.62, z_front + 0.22, facing="+Z", mat_sc=mat_sc, mat_steel=mat_roof, scale=0.95)

    # 7. Rooftop Parapet, Mixed Sloped Corrugated Tin Roof & Stainless Inox Water Tank!
    add_box_g(bm, (x_center, h_wall + 0.32, z_front - 0.16), (w, 0.64, 0.32), wall_uv, mat_sc, uv_top=UV_SC_CONC_POT, skip_bottom=True)
    # Sloped corrugated tin roof shedding rain toward rear or front (classic Saigon tin roof!)
    add_sloped_roof_z(bm, x_center - w * 0.49, x_center + w * 0.49, h_wall + 1.15, z_front + 0.35,
                      h_wall + 0.38, z_back - 0.25, 0.10, roof_uv, UV_SC_INOX_TANK, UV_SC_CONC_POT, mat_sc)
    # Steel purlin posts supporting raised tin roof
    for sx in (-1.0, 1.0):
        add_box_g(bm, (x_center + sx * (w * 0.44), h_wall + 0.56, z_front - 0.16), (0.10, 1.08, 0.10), UV_ROOF_DARK_STEEL, mat_roof)
    if has_tank:
        # Rooftop inox water tank perched toward rear terrace on concrete bulkhead/stand
        add_inox_water_tank_g(bm, x_center - w * 0.18, h_wall + 0.62, z_back + 2.40, mat_sc=mat_sc, mat_steel=mat_roof, scale=0.88, axis="X")


# ===========================================================================
# 12 NEW STAGE-14 GLBs (3 Shophouse Rows, 4 Chaos Props, 2 River Foliage, 3 Skyline)
# ===========================================================================
def build_new_01_shophouse_row_3u_a() -> dict:
    """21.0m W x 11.0m D wall-to-wall 2F-4F-3F Vietnamese urban shophouse row (<= 4,500 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc, m_roof, m_glass = _make_standard_rev63_mats()
    bm = bmesh.new()

    # 3 contiguous wall-to-wall units: L(7.0m, 2F) + C(7.2m, 4F) + R(6.8m, 3F) = 21.0m total!
    # X spans [-10.5..+10.5], Z_back=-5.5, Z_front=+4.0 (+2.05m awning -> Z_max=+6.05m, D~11.5m)
    _add_shophouse_unit(bm, -7.00, 7.00, 9.40, 3.80, floors=2, wall_uv=UV_SC_STUCCO_OCHRE,
                        roof_uv=UV_SC_RED_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_TEAL,
                        ground_gate_uv=UV_SC_SHUTTER, has_balcony=True, has_cage=False, has_tank=True, has_ac=True)
    _add_shophouse_unit(bm, 0.10, 7.20, 9.60, 4.00, floors=4, wall_uv=UV_SC_STUCCO_SAGE,
                        roof_uv=UV_SC_BLUE_TIN, awning_uv=UV_SC_BLUE_TIN, sign_uv=UV_SC_SIGN_RED,
                        ground_gate_uv=UV_SC_ACCORDION, has_balcony=True, has_cage=True, has_tank=True, has_ac=True)
    _add_shophouse_unit(bm, 7.10, 6.80, 9.40, 3.80, floors=3, wall_uv=UV_SC_STUCCO_TERRA,
                        roof_uv=UV_SC_RUST_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_TEAL,
                        ground_gate_uv=UV_SC_SHUTTER, has_balcony=True, has_cage=False, has_tank=True, has_ac=True)

    obj = bm_to_object("Kit_VN_ShophouseRow_3U_A", bm, [m_sc, m_roof, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.024, angle_limit_deg=35.0, only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=0.65, max_edge_count=64)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.95, dirt_min=0.56, ao_dist_m=2.20, ao_strength=0.44, rain_streak_strength=0.14, preserve_white_materials={"mat_rev63_reflective_glass"})
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_3u_a.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.84, 0.83, 0.81, 1.0], "mat_rev63_roof_conc": [0.76, 0.75, 0.73, 1.0]})
    return res


def build_new_02_shophouse_row_3u_b() -> dict:
    """22.0m W x 11.0m D wall-to-wall 3F-2F-4F Vietnamese commercial shophouses w/ iron balconies & shutters."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc, m_roof, m_glass = _make_standard_rev63_mats()
    bm = bmesh.new()

    # L(7.4m, 3F) + C(7.2m, 2F) + R(7.4m, 4F) = 22.0m total!
    _add_shophouse_unit(bm, -7.30, 7.40, 9.50, 3.90, floors=3, wall_uv=UV_SC_STUCCO_SAGE,
                        roof_uv=UV_SC_RUST_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_RED,
                        ground_gate_uv=UV_SC_ACCORDION, has_balcony=True, has_cage=True, has_tank=True, has_ac=True)
    _add_shophouse_unit(bm, 0.00, 7.20, 9.20, 3.70, floors=2, wall_uv=UV_SC_STUCCO_TERRA,
                        roof_uv=UV_SC_RED_TIN, awning_uv=UV_SC_RUST_TIN, sign_uv=UV_SC_SIGN_TEAL,
                        ground_gate_uv=UV_SC_SHUTTER, has_balcony=False, has_cage=False, has_tank=False, has_ac=True)
    _add_shophouse_unit(bm, 7.30, 7.40, 9.60, 4.00, floors=4, wall_uv=UV_SC_STUCCO_OCHRE,
                        roof_uv=UV_SC_BLUE_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_RED,
                        ground_gate_uv=UV_SC_SHUTTER, has_balcony=True, has_cage=True, has_tank=True, has_ac=True)

    obj = bm_to_object("Kit_VN_ShophouseRow_3U_B", bm, [m_sc, m_roof, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.024, angle_limit_deg=35.0, only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=0.65, max_edge_count=64)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.95, dirt_min=0.56, ao_dist_m=2.20, ao_strength=0.44, rain_streak_strength=0.14, preserve_white_materials={"mat_rev63_reflective_glass"})
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_3u_b.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.84, 0.83, 0.81, 1.0], "mat_rev63_roof_conc": [0.76, 0.75, 0.73, 1.0]})
    return res


def build_new_03_shophouse_row_4u_low() -> dict:
    """24.0m W x 10.5m D 4 contiguous 1F-2F suburban QL.1A/Bien Hoa/Ho Nai tin-roof shops w/ awnings & steps."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc, m_roof, m_glass = _make_standard_rev63_mats()
    bm = bmesh.new()

    # 4 contiguous 6.0m units = 24.0m total: 1F - 2F - 1F - 2F with concrete steps & deep street awnings!
    specs = [
        (-9.00, 6.00, 1, UV_SC_STUCCO_OCHRE, UV_SC_RUST_TIN, UV_SC_AWNING_STR, UV_SC_SIGN_TEAL, UV_SC_ACCORDION, False, True),
        (-3.00, 6.00, 2, UV_SC_STUCCO_SAGE,  UV_SC_BLUE_TIN, UV_SC_BLUE_TIN,   UV_SC_SIGN_RED,  UV_SC_SHUTTER,   True,  True),
        ( 3.00, 6.00, 1, UV_SC_STUCCO_TERRA, UV_SC_RED_TIN,  UV_SC_AWNING_STR, UV_SC_SIGN_TEAL, UV_SC_SHUTTER,   False, False),
        ( 9.00, 6.00, 2, UV_SC_STUCCO_OCHRE, UV_SC_RUST_TIN, UV_SC_RUST_TIN,   UV_SC_SIGN_RED,  UV_SC_ACCORDION, True,  True),
    ]
    for (xc, uw, fl, wuv, ruv, auv, suv, guv, balc, tank) in specs:
        _add_shophouse_unit(bm, xc, uw, 8.60, 3.40, floors=fl, wall_uv=wuv, roof_uv=ruv, awning_uv=auv,
                            sign_uv=suv, ground_gate_uv=guv, has_balcony=balc, has_cage=False,
                            has_tank=tank, has_ac=(fl == 2), has_steps=True)

    obj = bm_to_object("Kit_VN_ShophouseRow_4U_Low", bm, [m_sc, m_roof, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.022, angle_limit_deg=35.0, only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=0.60, max_edge_count=56)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.90, dirt_min=0.56, ao_dist_m=2.00, ao_strength=0.44, rain_streak_strength=0.14, preserve_white_materials={"mat_rev63_reflective_glass"})
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_4u_low.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.84, 0.83, 0.81, 1.0], "mat_rev63_roof_conc": [0.76, 0.75, 0.73, 1.0]})
    return res


def build_new_04_prop_sidewalk_clutter_pots() -> dict:
    """Cluster of terracotta/concrete potted ornamental plants, low plastic stools/table & neutral sidewalk board (<= 650 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.78, metallic=0.0, double_sided=False, normal_strength=0.90,
    )
    m_fol = tku.make_external_pbr_mat(
        "mat_rev63_ornamental_shrub",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.86, metallic=0.0, double_sided=False, normal_strength=0.75,
    )
    bm = bmesh.new()

    def _add_potted_plant(px, pz, r_pot, h_pot, pot_uv, shrub_h):
        # Tapered octagonal terracotta or concrete planter pot + rim collar
        add_cyl_g(bm, (px, h_pot * 0.5, pz), r_pot * 0.76, r_pot, h_pot, axis_g="Y", segs=8, mat_idx=0, uv_box=pot_uv)
        add_cyl_g(bm, (px, h_pot - 0.04, pz), r_pot * 1.06, r_pot * 1.08, 0.09, axis_g="Y", segs=8, mat_idx=0, uv_box=pot_uv)
        # Sculpted multi-tiered ornamental tropical shrub crown (matte natural olive!)
        add_cyl_g(bm, (px, h_pot + 0.14, pz), 0.055, 0.04, 0.30, axis_g="Y", segs=5, mat_idx=0, uv_box=UV_SC_CLAY_POT)
        for ti, (ty, tr, th) in enumerate(((0.28, r_pot * 1.15, shrub_h * 0.45), (0.58, r_pot * 0.85, shrub_h * 0.42), (0.82, r_pot * 0.48, shrub_h * 0.32))):
            add_cyl_g(bm, (px + (0.04 if ti == 1 else 0.0), h_pot + ty * shrub_h, pz), tr, tr * 0.55, th, axis_g="Y", segs=7, mat_idx=1, uv_box=UV_ROOF_PLASTER)

    _add_potted_plant(-1.18, -0.10, 0.30, 0.52, UV_SC_CLAY_POT, 0.68)
    _add_potted_plant(-0.55, -0.35, 0.25, 0.44, UV_SC_CONC_POT, 0.54)

    # Low Vietnamese molded plastic sidewalk table (center-right) + 3 low plastic stools (blue & brick-red!)
    tx, tz = 0.35, 0.15
    add_box_g(bm, (tx, 0.46, tz), (0.64, 0.05, 0.46), UV_SC_PLAST_BLUE, 0)
    for lx in (-0.26, 0.26):
        for lz in (-0.18, 0.18):
            add_box_g(bm, (tx + lx, 0.22, tz + lz), (0.045, 0.44, 0.045), UV_SC_PLAST_BLUE, 0, skip_bottom=True)
    for (sx, sz, suv) in ((0.02, 0.56, UV_SC_PLAST_RED), (0.76, 0.48, UV_SC_PLAST_RED), (0.42, -0.32, UV_SC_PLAST_BLUE)):
        add_box_g(bm, (sx, 0.26, sz), (0.28, 0.045, 0.28), suv, 0)
        for lx in (-0.11, 0.11):
            for lz in (-0.11, 0.11):
                add_box_g(bm, (sx + lx, 0.125, sz + lz), (0.032, 0.25, 0.032), suv, 0, skip_bottom=True)

    # Neutral A-frame sidewalk board (zero real brands!)
    bx, bz = 1.28, -0.18
    add_box_g(bm, (bx, 0.48, bz + 0.12), (0.58, 0.90, 0.05), UV_SC_SIGN_TEAL, 0, uv_side=UV_SC_AC_SIDE)
    add_box_g(bm, (bx, 0.48, bz - 0.12), (0.58, 0.90, 0.05), UV_SC_SIGN_TEAL, 0, uv_side=UV_SC_AC_SIDE)
    for lx in (-0.25, 0.25):
        add_strut_g(bm, (bx + lx, 0.0, bz + 0.22), (bx + lx, 0.94, bz + 0.02), 0.022, 4, UV_SC_AC_SIDE, 0)
        add_strut_g(bm, (bx + lx, 0.0, bz - 0.22), (bx + lx, 0.94, bz - 0.02), 0.022, 4, UV_SC_AC_SIDE, 0)

    obj = bm_to_object("Prop_VN_SidewalkClutterPots", bm, [m_sc, m_fol], smooth=False)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.55, dirt_min=0.58, ao_dist_m=1.10, ao_strength=0.45, rain_streak_strength=0.04)
    out_path = os.path.join(PROPS_DIR, "prop_vn_sidewalk_clutter_pots.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {
        "mat_rev63_street_chaos": [0.84, 0.83, 0.81, 1.0],
        "mat_rev63_ornamental_shrub": [0.22, 0.34, 0.16, 1.0],  # Natural desaturated olive shrub!
    })
    return res


def build_new_05_prop_sidewalk_awning_stall() -> dict:
    """Sidewalk striped tarp awning canopy frame + beverage stall counter, cooler & stools (<= 650 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.80, metallic=0.0, double_sided=False, normal_strength=0.90,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_rev63_stall_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.68, metallic=0.18, double_sided=False,
    )
    bm = bmesh.new()

    # 4 galvanized corner poles (front H=2.25m, rear H=2.62m) + perimeter eaves frame
    for (px, pz, ph) in ((-1.75, 1.05, 2.25), (1.75, 1.05, 2.25), (-1.75, -1.05, 2.62), (1.75, -1.05, 2.62)):
        add_cyl_g(bm, (px, ph * 0.5, pz), 0.032, 0.032, ph, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_ROOF_DARK_STEEL)
    add_strut_g(bm, (-1.75, 2.22, 1.05), (1.75, 2.22, 1.05), 0.026, 4, UV_ROOF_DARK_STEEL, 1)
    add_strut_g(bm, (-1.75, 2.58, -1.05), (1.75, 2.58, -1.05), 0.026, 4, UV_ROOF_DARK_STEEL, 1)
    add_strut_g(bm, (-1.75, 2.22, 1.05), (-1.75, 2.58, -1.05), 0.026, 4, UV_ROOF_DARK_STEEL, 1)
    add_strut_g(bm, (1.75, 2.22, 1.05), (1.75, 2.58, -1.05), 0.026, 4, UV_ROOF_DARK_STEEL, 1)

    # Sloped striped Vietnamese tarp canopy + scalloped front valance flap
    add_sloped_roof_z(bm, -1.88, 1.88, 2.26, 1.18, 2.65, -1.16, 0.05, UV_SC_AWNING_STR, UV_SC_AWNING_STR, UV_SC_AWNING_STR, 0)
    add_box_g(bm, (0.0, 2.11, 1.16), (3.76, 0.28, 0.04), UV_SC_AWNING_STR, 0)

    # Beverage stall metal counter cart + glass-free sheltered top shelf + neutral sign front!
    add_box_g(bm, (-0.35, 0.45, -0.15), (1.65, 0.88, 0.72), UV_SC_SIGN_TEAL, 0, uv_back=UV_SC_INOX_TANK, uv_side=UV_SC_INOX_TANK, uv_top=UV_SC_INOX_TANK, skip_bottom=True)
    add_box_g(bm, (-0.35, 0.92, -0.15), (1.72, 0.06, 0.78), UV_SC_INOX_TANK, 0)
    # Upper beverage cabinet box on left half of cart
    add_box_g(bm, (-0.75, 1.26, -0.18), (0.78, 0.62, 0.54), UV_SC_AC_SIDE, 0)
    # Red insulated plastic ice beverage cooler box (thung da) + stacked blue crate
    add_box_g(bm, (0.98, 0.30, -0.25), (0.72, 0.58, 0.48), UV_SC_PLAST_RED, 0, uv_top=UV_SC_AC_SIDE, skip_bottom=True)
    add_box_g(bm, (0.98, 0.62, -0.25), (0.75, 0.07, 0.51), UV_SC_AC_SIDE, 0)
    add_box_g(bm, (1.02, 0.19, 0.48), (0.48, 0.36, 0.36), UV_SC_PLAST_BLUE, 0, skip_bottom=True)
    # 2 low plastic stools out front for customers
    for (sx, sz, suv) in ((-0.85, 0.68, UV_SC_PLAST_BLUE), (0.12, 0.72, UV_SC_PLAST_RED)):
        add_box_g(bm, (sx, 0.25, sz), (0.28, 0.045, 0.28), suv, 0)
        for lx in (-0.11, 0.11):
            for lz in (-0.11, 0.11):
                add_box_g(bm, (sx + lx, 0.12, sz + lz), (0.03, 0.24, 0.03), suv, 0, skip_bottom=True)

    obj = bm_to_object("Prop_VN_SidewalkAwningStall", bm, [m_sc, m_steel], smooth=False)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.75, dirt_min=0.56, ao_dist_m=1.40, ao_strength=0.45, rain_streak_strength=0.06)
    out_path = os.path.join(PROPS_DIR, "prop_vn_sidewalk_awning_stall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.84, 0.83, 0.81, 1.0], "mat_rev63_stall_steel": [0.74, 0.74, 0.72, 1.0]})
    return res


def build_new_06_prop_rooftop_tank_ac_cluster() -> dict:
    """Elevated stainless inox water tank on steel tripod + 2 AC condenser units + PVC roof vent pipe (<= 650 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.62, metallic=0.20, double_sided=False, normal_strength=0.90,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_rev63_rooftop_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.76, metallic=0.14, double_sided=False,
    )
    bm = bmesh.new()

    # Low weathered concrete rooftop equipment plinth (flush Y=0.000m!)
    add_box_g(bm, (0.0, 0.06, 0.0), (2.75, 0.12, 1.70), UV_ROOF_CONCRETE, 1, skip_bottom=True)
    # Main horizontal ribbed stainless steel inox water tank on 4-leg elevated steel stand (left/center)
    add_inox_water_tank_g(bm, -0.42, 0.12, -0.08, mat_sc=0, mat_steel=1, scale=1.18, axis="X")
    # Vertical galvanized supply/overflow riser pipe + gooseneck roof vent stack
    add_cyl_g(bm, (-1.15, 0.72, 0.42), 0.045, 0.045, 1.22, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_ROOF_DARK_STEEL)
    add_cyl_g(bm, (-1.15, 1.38, 0.42), 0.10, 0.04, 0.14, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_ROOF_DARK_STEEL)
    # Twin AC outdoor condenser units stacked/paired on steel rack (right side)
    add_box_g(bm, (0.86, 0.16, 0.08), (0.94, 0.08, 0.88), UV_ROOF_DARK_STEEL, 1)
    add_ac_condenser_g(bm, 0.86, 0.49, 0.24, facing="+Z", mat_sc=0, mat_steel=1, scale=1.05)
    add_ac_condenser_g(bm, 0.86, 0.49, -0.34, facing="-Z", mat_sc=0, mat_steel=1, scale=1.05)
    # Insulated refrigerant conduit loop linking AC units to roof entry curb
    add_strut_g(bm, (1.28, 0.42, 0.20), (1.28, 0.12, -0.10), 0.030, 4, UV_ROOF_DARK_STEEL, 1)

    obj = bm_to_object("Prop_VN_RooftopTankACCluster", bm, [m_sc, m_steel], smooth=False)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.65, dirt_min=0.58, ao_dist_m=1.40, ao_strength=0.44, rain_streak_strength=0.06)
    out_path = os.path.join(PROPS_DIR, "prop_vn_rooftop_tank_ac_cluster.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.82, 0.82, 0.81, 1.0], "mat_rev63_rooftop_steel": [0.74, 0.74, 0.72, 1.0]})
    return res


def build_new_07_prop_yard_guard_booth_cones() -> dict:
    """Corrugated metal/glass yard guard booth + 3 orange safety cones + 2 painted concrete bumper blocks (<= 650 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc, m_roof, m_glass = _make_standard_rev63_mats()
    bm = bmesh.new()

    # 1. Compact Corrugated Metal & Aluminum Yard Guard Booth (X in [-2.0..-0.2], Z in [-0.95..+0.95], H=2.82m)
    gx, gz = -1.10, -0.05
    add_box_g(bm, (gx, 0.08, gz), (2.05, 0.16, 1.85), UV_ROOF_CONCRETE, 1, skip_bottom=True)
    # Lower blue corrugated metal body skirt (Y=0.16..1.18m)
    add_box_g(bm, (gx, 0.67, gz), (1.84, 1.02, 1.64), UV_SC_BLUE_TIN, 0, skip_bottom=True)
    # Corner aluminum mullions (Y=1.18..2.32m) framing 3-sided reflective observation glass!
    for cx in (-0.88, 0.88):
        for cz in (-0.78, 0.78):
            add_box_g(bm, (gx + cx, 1.75, gz + cz), (0.09, 1.14, 0.09), UV_ROOF_DARK_STEEL, 1)
    # Recessed reflective glass panes on front (+Z), right (+X), left (-X) + solid rear corrugated wall (-Z)
    add_quad_g(bm, (gx - 0.84, 1.18, gz + 0.76), (gx + 0.84, 1.18, gz + 0.76), (gx + 0.84, 2.30, gz + 0.76), (gx - 0.84, 2.30, gz + 0.76), (0, 0, 1, 1), 2)
    add_quad_g(bm, (gx + 0.86, 1.18, gz + 0.74), (gx + 0.86, 1.18, gz - 0.74), (gx + 0.86, 2.30, gz - 0.74), (gx + 0.86, 2.30, gz + 0.74), (0, 0, 1, 1), 2)
    add_quad_g(bm, (gx - 0.86, 1.18, gz - 0.74), (gx - 0.86, 1.18, gz + 0.74), (gx - 0.86, 2.30, gz + 0.74), (gx - 0.86, 2.30, gz - 0.74), (0, 0, 1, 1), 2)
    add_box_g(bm, (gx, 1.75, gz - 0.78), (1.84, 1.14, 0.09), UV_SC_BLUE_TIN, 0)
    # Overhanging sloped corrugated guardhouse roof canopy (Y=2.36..2.80m)
    add_box_g(bm, (gx, 2.38, gz), (1.96, 0.14, 1.76), UV_ROOF_DARK_STEEL, 1)
    add_sloped_roof_z(bm, gx - 1.24, gx + 1.24, 2.48, gz + 1.24, 2.82, gz - 1.12, 0.08, UV_SC_RUST_TIN, UV_SC_INOX_TANK, UV_SC_CONC_POT, 0)

    # 2. 3 Tapered Octagonal Traffic Safety Cones (X in [+0.45..+2.15])
    for (cx, cz) in ((0.45, 0.75), (1.30, 0.82), (2.10, 0.65)):
        add_box_g(bm, (cx, 0.025, cz), (0.38, 0.05, 0.38), UV_ROOF_DARK_STEEL, 1, skip_bottom=True)
        add_cyl_g(bm, (cx, 0.38, cz), 0.14, 0.032, 0.66, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_SC_CONE_ORANGE)

    # 3. 2 Beveled Yellow-and-Black Painted Precast Concrete Wheel-Stop Bumper Blocks
    for (bx, bz) in ((0.85, -0.45), (1.85, -0.45)):
        add_box_g(bm, (bx, 0.09, bz), (0.78, 0.18, 0.24), UV_SC_BUMPER_YB, 0, skip_bottom=True)

    obj = bm_to_object("Prop_VN_YardGuardBoothCones", bm, [m_sc, m_roof, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.018, angle_limit_deg=35.0, only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=0.35, max_edge_count=24)
    apply_rain_streaks_and_ao(obj, dirt_height_m=0.75, dirt_min=0.56, ao_dist_m=1.60, ao_strength=0.45, rain_streak_strength=0.06, preserve_white_materials={"mat_rev63_reflective_glass"})
    out_path = os.path.join(PROPS_DIR, "prop_vn_yard_guard_booth_cones.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.84, 0.83, 0.81, 1.0], "mat_rev63_roof_conc": [0.74, 0.74, 0.72, 1.0]})
    return res


def _bake_foliage_root_ao(obj, height_full_m: float, min_root: float = 0.60, max_tip: float = 0.96):
    """Bake natural soft ground/waterline darkening into COLOR_0 for lush riverbank foliage."""
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    n_loops = len(mesh.loops)
    buf = [1.0] * (n_loops * 4)
    inv_h = 1.0 / max(0.10, float(height_full_m))
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            t = max(0.0, min(1.0, (v.z + 0.04) * inv_h))
            s = t * t * (3.0 - 2.0 * t)
            lum = min_root + (max_tip - min_root) * s
            b = li * 4
            buf[b] = lum * 0.96
            buf[b + 1] = lum
            buf[b + 2] = lum * 0.92
            buf[b + 3] = 1.0
    col_attr.data.foreach_set("color", buf)
    mesh.update()


def build_new_08_foliage_river_reeds_clump() -> dict:
    """Lush Vietnamese riverside reeds/sedges (co lau/say) ~4.5m W x 1.5-2.4m H, <= 500 tris, MASK alphaCutoff=0.22."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_reeds = tku.make_external_pbr_mat(
        "mat_rev63_river_reeds_mask",
        albedo_path="vn_rev63_river_reeds_rgba.png",
        roughness=0.76, metallic=0.0, alpha_mask=True, double_sided=True,
    )
    bm = bmesh.new()
    rng = random.Random(20260618)

    # 5 organic sub-clumps spanning ~4.4m W x 2.8m D; 32 tight octagonal cards = 192 tris (<= 500 cap!)
    # Higher central plumes (2.1-2.4m), mid-ring sedges (1.6-1.95m), outer lush fringe (1.35-1.65m)!
    sub_clumps = [
        ( 0.00,  0.00, 2.35, 1.55, 8, True),
        (-1.25,  0.35, 2.05, 1.45, 6, True),
        ( 1.28, -0.25, 2.15, 1.48, 6, True),
        (-1.82, -0.58, 1.65, 1.32, 6, False),
        ( 1.78,  0.55, 1.72, 1.35, 6, False),
    ]
    for (sx, sz, h_base, w_base, n_cards, use_plume) in sub_clumps:
        for ci in range(n_cards):
            yaw = (ci / float(n_cards)) * 180.0 + rng.uniform(-14.0, 14.0)
            yr = math.radians(yaw)
            tilt = math.radians(rng.uniform(4.0, 14.0))
            sh = h_base * rng.uniform(0.86, 1.04)
            sw = w_base * rng.uniform(0.88, 1.10)
            cx = sx + rng.uniform(-0.22, 0.22)
            cz = sz + rng.uniform(-0.22, 0.22)
            cy = sh * 0.48 - 0.02
            n_dir = (math.cos(yr) * math.cos(tilt), math.sin(tilt), math.sin(yr) * math.cos(tilt))
            up_dir = (-math.cos(yr) * math.sin(tilt), math.cos(tilt), -math.sin(yr) * math.sin(tilt))
            uv = UV_REED_TL_PLUME if (use_plume and ci % 2 == 0) else UV_REED_TR_SEDGE
            tku.bm_add_tight_leaf_card_g(bm, (cx, cy, cz), sw, sh, n_dir, up_dir, uv, mat_idx=0, corner_cut=0.22)

    # Seat root vertices cleanly near Y = -0.02..0.00m so reeds root cleanly into sloped riverbanks!
    for v in bm.verts:
        if v.co.z < -0.025:
            v.co.z = -0.022

    obj = bm_to_object("Foliage_VN_RiverReedsClump", bm, [m_reeds], smooth=True)
    tku.apply_spherical_normals(obj, center=None, blend=0.94, upward_bias=0.16)
    _bake_foliage_root_ao(obj, height_full_m=1.80, min_root=0.58, max_tip=0.96)

    out_path = os.path.join(FOLIAGE_DIR, "foliage_vn_river_reeds_clump.glb")
    res = tku.export_toe3_glb(
        [obj], out_path, tex_uri_map=TEX_URI_MAP_REV63,
        foliage_mats={"mat_rev63_river_reeds_mask": 0.22},
    )
    patch_glb_base_color_factors(out_path, {"mat_rev63_river_reeds_mask": [0.82, 0.84, 0.80, 1.0]})
    return res


def build_new_09_foliage_water_hyacinth_patch() -> dict:
    """Floating cluster of Vietnamese water hyacinth pads (beo luc binh) ~3.5m x 2.5m x 0.24m H, <= 350 tris, alphaCutoff=0.22."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_hy = tku.make_external_pbr_mat(
        "mat_rev63_water_hyacinth_mask",
        albedo_path="vn_rev63_river_reeds_rgba.png",
        roughness=0.62, metallic=0.0, alpha_mask=True, double_sided=True,
    )
    bm = bmesh.new()
    rng = random.Random(20260619)

    # 1. Floating top-oblique rosette pad cards (14 gently mounded cards forming a natural 3.5m x 2.5m organic drift!)
    pad_specs = [
        ( 0.00,  0.00, 1.25, 1.15, 0.09), (-0.82,  0.22, 1.15, 1.05, 0.07),
        ( 0.88, -0.18, 1.18, 1.08, 0.07), (-0.35, -0.62, 1.08, 0.98, 0.06),
        ( 0.42,  0.65, 1.08, 0.96, 0.06), (-1.28, -0.35, 0.96, 0.88, 0.05),
        ( 1.26,  0.38, 0.98, 0.90, 0.05), (-0.98,  0.72, 0.88, 0.82, 0.045),
        ( 1.05, -0.72, 0.92, 0.84, 0.045), (0.05, -0.92, 0.86, 0.80, 0.045),
        (-0.18,  0.90, 0.86, 0.78, 0.045), (-1.45,  0.18, 0.78, 0.72, 0.04),
        ( 1.44, -0.16, 0.78, 0.74, 0.04), ( 0.48, -0.45, 0.94, 0.88, 0.065),
    ]
    for idx, (px, pz, pw, pd, py) in enumerate(pad_specs):
        ang = rng.uniform(0.0, 360.0)
        ar = math.radians(ang)
        # Nearly horizontal card tilted subtly outward (~10 deg) so floating rosette stays lush & low (~0.02..0.18m)
        t_out = math.radians(rng.uniform(5.0, 12.0))
        n_dir = (math.cos(ar) * math.sin(t_out), math.cos(t_out), math.sin(ar) * math.sin(t_out))
        up_dir = (math.sin(ar), 0.0, -math.cos(ar))
        tku.bm_add_tight_leaf_card_g(bm, (px, py, pz), pw, pd, n_dir, up_dir, UV_HYACINTH_BL_TOP, mat_idx=0, corner_cut=0.26)

    # 2. 10 low upright side-profile hyacinth leaf & blossom cards (~0.24m tall) so mats read richly from driver eye level!
    for idx in range(10):
        a = (idx / 10.0) * math.pi * 2.0 + rng.uniform(-0.18, 0.18)
        rad = rng.uniform(0.25, 1.05)
        cx = math.cos(a) * rad * 1.25
        cz = math.sin(a) * rad * 0.82
        sh = rng.uniform(0.20, 0.28)
        sw = rng.uniform(0.68, 0.92)
        yr = a + rng.uniform(-0.35, 0.35)
        n_dir = (math.cos(yr) * 0.94, 0.34, math.sin(yr) * 0.94)
        up_dir = (-math.cos(yr) * 0.34, 0.94, -math.sin(yr) * 0.34)
        tku.bm_add_tight_leaf_card_g(bm, (cx, sh * 0.48, cz), sw, sh, n_dir, up_dir, UV_HYACINTH_BR_SIDE, mat_idx=0, corner_cut=0.24)

    for v in bm.verts:
        if v.co.z < -0.012:
            v.co.z = -0.010

    obj = bm_to_object("Foliage_VN_WaterHyacinthPatch", bm, [m_hy], smooth=True)
    # Use centroid radial spherical normals w/ small upward_bias=0.10 so flat patch keeps >=95% dot>=0.65!
    tku.apply_spherical_normals(obj, center=None, blend=0.96, upward_bias=0.10)
    _bake_foliage_root_ao(obj, height_full_m=0.26, min_root=0.64, max_tip=0.95)

    out_path = os.path.join(FOLIAGE_DIR, "foliage_vn_water_hyacinth_patch.glb")
    res = tku.export_toe3_glb(
        [obj], out_path, tex_uri_map=TEX_URI_MAP_REV63,
        foliage_mats={"mat_rev63_water_hyacinth_mask": 0.22},
    )
    patch_glb_base_color_factors(out_path, {"mat_rev63_water_hyacinth_mask": [0.80, 0.83, 0.78, 1.0]})
    return res


def build_new_10_midrise_cluster_6f() -> dict:
    """Ultra-light Belt 2.5/3 cluster of 3 staggered 5F-8F VN apartment/office blocks (~32x22m, H=18-27m, <= 750 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc, m_roof, _ = _make_standard_rev63_mats()
    m_glass = tku.make_reflective_glass_mat(
        "mat_rev63_midrise_glass", tint=(0.05, 0.095, 0.135, 1.0), roughness=0.09, metallic=0.22,
    )
    bm = bmesh.new()

    # 3 staggered blocks: Left 6F (H=19.2m), Center-Rear 8F (H=26.4m), Right-Front 5F (H=17.4m)
    blocks = [
        (-9.60, -1.80, 11.80, 11.40, 19.20, 6, UV_SC_STUCCO_OCHRE),
        ( 0.80, -4.60, 12.60, 12.20, 26.40, 8, UV_SC_STUCCO_SAGE),
        ( 9.80,  4.40, 11.60, 11.20, 17.40, 5, UV_SC_STUCCO_TERRA),
    ]
    for (cx, cz, bw, bd, bh, n_fl, wuv) in blocks:
        add_box_g(bm, (cx, bh * 0.5, cz), (bw, bh, bd), wuv, 0, uv_top=UV_SC_CONC_POT, skip_bottom=True)
        # Central concrete vertical mullion fin dividing facade into 2 clean apartment bays!
        add_box_g(bm, (cx, bh * 0.5, cz + bd * 0.5 + 0.08), (0.65, bh - 0.6, 0.16), UV_ROOF_CONCRETE, 1, skip_bottom=True)
        fl_h = bh / float(n_fl)
        for fi in range(1, n_fl):
            wy = fi * fl_h + fl_h * 0.45
            add_quad_g(bm, (cx - bw * 0.44, wy - 0.50, cz + bd * 0.5 + 0.03), (cx + bw * 0.44, wy - 0.50, cz + bd * 0.5 + 0.03),
                       (cx + bw * 0.44, wy + 0.50, cz + bd * 0.5 + 0.03), (cx - bw * 0.44, wy + 0.50, cz + bd * 0.5 + 0.03), (0, 0, 1, 1), 2)
            add_quad_g(bm, (cx + bw * 0.44, wy - 0.50, cz - bd * 0.5 - 0.03), (cx - bw * 0.44, wy - 0.50, cz - bd * 0.5 - 0.03),
                       (cx - bw * 0.44, wy + 0.50, cz - bd * 0.5 - 0.03), (cx + bw * 0.44, wy + 0.50, cz - bd * 0.5 - 0.03), (0, 0, 1, 1), 2)
            if fi % 2 == 1:
                add_box_g(bm, (cx, fi * fl_h, cz), (bw + 0.36, 0.24, bd + 0.36), UV_ROOF_CONCRETE, 1)
        add_box_g(bm, (cx, bh + 0.38, cz), (bw + 0.22, 0.76, bd + 0.22), UV_ROOF_CONCRETE, 1, skip_bottom=True)
        add_box_g(bm, (cx - bw * 0.16, bh + 1.85, cz - bd * 0.14), (bw * 0.36, 2.30, bd * 0.34), wuv, 0, uv_top=UV_SC_CONC_POT, skip_bottom=True)
        add_cyl_g(bm, (cx + bw * 0.22, bh + 1.35, cz + bd * 0.12), 0.52, 0.52, 1.35, axis_g="X", segs=6, mat_idx=0, uv_box=UV_SC_INOX_TANK)

    obj = bm_to_object("Kit_VN_MidriseCluster_6F", bm, [m_sc, m_roof, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.04, angle_limit_deg=35.0, only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=4.0, max_edge_count=16)
    apply_rain_streaks_and_ao(obj, dirt_height_m=2.20, dirt_min=0.58, ao_dist_m=4.00, ao_strength=0.42, rain_streak_strength=0.14, preserve_white_materials={"mat_rev63_midrise_glass"})
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_midrise_cluster_6f.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.80, 0.80, 0.78, 1.0], "mat_rev63_roof_conc": [0.74, 0.74, 0.72, 1.0]})
    return res


def build_new_11_skyline_cluster_15f() -> dict:
    """Ultra-light Belt 3 skyline cluster of 3 staggered 12F-18F urban high-rise towers (~40x26m, H=42-62m, <= 750 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_trim = tku.make_external_pbr_mat(
        "mat_rev63_skyline_concrete",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84, metallic=0.0, double_sided=False,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_skyline_facade",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.82, metallic=0.0, double_sided=False, normal_strength=0.70,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_rev63_skyline_glass",
        tint=(0.045, 0.085, 0.125, 1.0), roughness=0.09, metallic=0.24,
    )
    bm = bmesh.new()

    # 3 dramatic staggered high-rises: 12F (42m), 18F (60m), 15F (50m) within 40x26m envelope!
    towers = [
        (-12.60,  3.20, 12.40, 12.60, 42.00, 6, UV_SC_STUCCO_SAGE),
        (  0.60, -4.40, 14.80, 14.40, 60.00, 9, UV_SC_STUCCO_OCHRE),
        ( 13.00,  4.20, 12.80, 12.80, 50.00, 7, UV_SC_STUCCO_TERRA),
    ]
    for (cx, cz, tw, td, th, n_sp, wuv) in towers:
        add_box_g(bm, (cx, 3.25, cz), (tw + 1.40, 6.50, td + 1.40), UV_TRIM_PLINTH, 0, skip_bottom=True)
        add_box_g(bm, (cx, th * 0.5, cz), (tw, th, td), wuv, 1, uv_top=UV_SC_CONC_POT, skip_bottom=True)
        # Vertical concrete structural center pier dividing glass curtain wall into realistic twin shafts!
        add_box_g(bm, (cx, 6.5 + (th - 6.5) * 0.5, cz), (1.15, th - 6.5, td + 0.34), UV_TRIM_WHITE_CONC, 0)
        add_box_g(bm, (cx, 6.5 + (th - 6.5) * 0.5, cz), (tw + 0.34, th - 6.5, 1.15), UV_TRIM_WHITE_CONC, 0)
        # Dark slate sky-reflective glass curtain walls on all 4 sides
        add_quad_g(bm, (cx - tw * 0.38, 7.0, cz + td * 0.5 + 0.04), (cx + tw * 0.38, 7.0, cz + td * 0.5 + 0.04),
                   (cx + tw * 0.38, th - 2.0, cz + td * 0.5 + 0.04), (cx - tw * 0.38, th - 2.0, cz + td * 0.5 + 0.04), (0, 0, 1, 1), 2)
        add_quad_g(bm, (cx + tw * 0.38, 7.0, cz - td * 0.5 - 0.04), (cx - tw * 0.38, 7.0, cz - td * 0.5 - 0.04),
                   (cx - tw * 0.38, th - 2.0, cz - td * 0.5 - 0.04), (cx + tw * 0.38, th - 2.0, cz - td * 0.5 - 0.04), (0, 0, 1, 1), 2)
        add_quad_g(bm, (cx + tw * 0.5 + 0.04, 7.0, cz + td * 0.36), (cx + tw * 0.5 + 0.04, 7.0, cz - td * 0.36),
                   (cx + tw * 0.5 + 0.04, th - 2.0, cz - td * 0.36), (cx + tw * 0.5 + 0.04, th - 2.0, cz + td * 0.36), (0, 0, 1, 1), 2)
        add_quad_g(bm, (cx - tw * 0.5 - 0.04, 7.0, cz - td * 0.36), (cx - tw * 0.5 - 0.04, 7.0, cz + td * 0.36),
                   (cx - tw * 0.5 - 0.04, th - 2.0, cz + td * 0.36), (cx - tw * 0.5 - 0.04, th - 2.0, cz - td * 0.36), (0, 0, 1, 1), 2)
        # Rhythmic horizontal concrete floor-slab spandrel bands (every 2 floors -> crisp human-scale skyline!)
        for si in range(1, n_sp + 1):
            sy = 7.0 + (th - 9.0) * (si / float(n_sp + 1))
            add_box_g(bm, (cx, sy, cz), (tw + 0.42, 0.52, td + 0.42), UV_TRIM_WHITE_CONC, 0)
        # Stepped crown mechanical penthouse + rooftop parapet fin
        add_box_g(bm, (cx, th + 1.15, cz), (tw + 0.35, 2.30, td + 0.35), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
        add_box_g(bm, (cx, th + 3.20, cz), (tw * 0.52, 2.40, td * 0.48), UV_TRIM_NAVY_ALU, 0, skip_bottom=True)

    obj = bm_to_object("Kit_VN_SkylineCluster_15F", bm, [m_trim, m_sc, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.05, angle_limit_deg=35.0, only_materials={"mat_rev63_skyline_facade"}, min_edge_len_m=8.0, max_edge_count=12)
    apply_rain_streaks_and_ao(obj, dirt_height_m=4.50, dirt_min=0.58, ao_dist_m=6.00, ao_strength=0.40, rain_streak_strength=0.12, preserve_white_materials={"mat_rev63_skyline_glass"})
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_skyline_cluster_15f.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_skyline_concrete": [0.74, 0.74, 0.72, 1.0], "mat_rev63_skyline_facade": [0.78, 0.78, 0.76, 1.0]})
    return res


def build_new_12_kcn_vertical_silhouette() -> dict:
    """Industrial KCN vertical silhouette cluster: tall factory bay + twin silos + 28m smokestack + overhead crane (<= 750 tris)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()
    m_sc, m_roof, m_glass = _make_standard_rev63_mats()
    bm = bmesh.new()

    # 1. Tall corrugated main factory hall (X in [-17.5..+2.5], Z in [-8.0..+8.0], H=12.6m)
    add_box_g(bm, (-7.50, 0.90, 0.0), (20.20, 1.80, 16.20), UV_ROOF_CONCRETE, 1, skip_bottom=True)
    add_box_g(bm, (-7.50, 6.20, 0.0), (19.80, 8.80, 15.80), UV_SC_BLUE_TIN, 0, skip_bottom=True)
    # 3D wall pilasters & dark reflective clerestory ribbon
    for px in (-17.20, -10.80, -4.20, 2.20):
        add_box_g(bm, (px, 5.40, 8.05), (0.55, 10.60, 0.35), UV_ROOF_CONCRETE, 1, skip_bottom=True)
        add_box_g(bm, (px, 5.40, -8.05), (0.55, 10.60, 0.35), UV_ROOF_CONCRETE, 1, skip_bottom=True)
    add_quad_g(bm, (-16.8, 8.6, 7.95), (1.8, 8.6, 7.95), (1.8, 10.0, 7.95), (-16.8, 10.0, 7.95), (0, 0, 1, 1), 2)
    add_gable_roof_g(bm, -7.50, 0.0, 19.80, 15.80, 10.60, 2.40, 0.35, 0.35, UV_SC_RUST_TIN, UV_SC_BLUE_TIN, mat_roof=0, mat_gable=0, ridge_along="X", thick=0.14)
    # Raised clerestory skylight ridge monitor
    add_box_g(bm, (-7.50, 13.35, 0.0), (14.20, 1.15, 2.60), UV_SC_LOUVER, 0, uv_top=UV_SC_RUST_TIN, skip_bottom=True)

    # 2. Twin Tall Cylindrical Steel Storage Silos (H=21.5m, R=2.55m) + elevated steel catwalk bridge
    for sz in (-4.40, 4.40):
        add_cyl_g(bm, (7.60, 1.60, sz), 2.65, 2.65, 3.20, axis_g="Y", segs=10, mat_idx=1, uv_box=UV_ROOF_CONCRETE)
        add_cyl_g(bm, (7.60, 11.40, sz), 2.55, 2.55, 16.40, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_SC_INOX_TANK)
        add_cyl_g(bm, (7.60, 20.55, sz), 2.60, 0.35, 1.90, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_SC_RUST_TIN)
    add_box_g(bm, (7.60, 19.90, 0.0), (1.40, 0.55, 9.20), UV_ROOF_DARK_STEEL, 1)

    # 3. Tall 28.0m Tapered Industrial Exhaust Smokestack w/ Muted Warning Bands (X=+14.8, Z=-6.4)
    add_box_g(bm, (14.80, 1.20, -6.40), (3.40, 2.40, 3.40), UV_ROOF_CONCRETE, 1, skip_bottom=True)
    # 4 stacked tapered bands alternating muted concrete/steel & terracotta warning stripes (sRGB <= 0.80!)
    stack_segs = [(2.4, 9.6, 1.18, 0.96, UV_ROOF_CONCRETE, 1), (9.6, 16.4, 0.96, 0.78, UV_SC_SIGN_RED, 0),
                  (16.4, 22.8, 0.78, 0.62, UV_SC_AC_SIDE, 0), (22.8, 28.0, 0.62, 0.48, UV_SC_SIGN_RED, 0)]
    for (y0, y1, r0, r1, uv_s, mi) in stack_segs:
        add_cyl_g(bm, (14.80, 0.5 * (y0 + y1), -6.40), r0, r1, y1 - y0, axis_g="Y", segs=8, mat_idx=mi, uv_box=uv_s)

    # 4. Overhead Steel Gantry Crane Portal Frame spanning adjacent loading yard (X=+11.5..+17.6, Z=+1.5..+10.5, H=14.4m)
    for lx in (12.20, 17.40):
        for lz in (2.20, 9.80):
            add_strut_g(bm, (lx, 0.0, lz), (lx, 13.80, lz), 0.24, 4, UV_SC_BLUE_TIN, 0)
        add_box_g(bm, (lx, 13.90, 6.00), (0.55, 0.75, 8.60), UV_SC_BLUE_TIN, 0)
    # Overhead traveling bridge crane girder + trolley hoist
    add_box_g(bm, (14.80, 14.35, 5.40), (6.60, 0.95, 1.10), UV_SC_BUMPER_YB, 0)
    add_box_g(bm, (14.40, 13.45, 5.40), (1.40, 0.85, 1.25), UV_ROOF_DARK_STEEL, 1)

    obj = bm_to_object("Kit_VN_KCN_VerticalSilhouette", bm, [m_sc, m_roof, m_glass], smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.035, angle_limit_deg=35.0, only_materials={"mat_rev63_roof_conc"}, min_edge_len_m=3.0, max_edge_count=12)
    apply_rain_streaks_and_ao(obj, dirt_height_m=2.00, dirt_min=0.56, ao_dist_m=3.80, ao_strength=0.44, rain_streak_strength=0.14, preserve_white_materials={"mat_rev63_reflective_glass"})
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_kcn_vertical_silhouette.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {"mat_rev63_street_chaos": [0.82, 0.81, 0.79, 1.0], "mat_rev63_roof_conc": [0.74, 0.74, 0.72, 1.0]})
    return res


# ===========================================================================
# PART 4: 5 DIRECT BLENDER REMODELS OF EXISTING LARGE-WALL GLBs
# (EXACT FOOTPRINT, PIVOT & ORIENTATION PRESERVED -> ZERO BROKEN PLACEMENTS!)
# ===========================================================================
def build_remodel_01_ben_xe_dong_nai_terminal() -> dict:
    """Remodel hero_ben_xe_dong_nai_terminal.glb (EXACT W=34.0m, H=15.65m, D=14.17m, front canopy +Z!)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_plaster = tku.make_external_pbr_mat(
        "mat_bxdn_plaster_matte", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86, metallic=0.0, double_sided=False,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_bxdn_street_chaos", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png", roughness=0.76, metallic=0.08, double_sided=False, normal_strength=0.95,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_bxdn_roof_concrete", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png", orm_path="vn_materials_roof_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_bxdn_reflective_glass", tint=(0.08, 0.21, 0.25, 1.0), roughness=0.09, metallic=0.18,
    )
    mats = [m_plaster, m_sc, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Locked Footprint: X in [-17.0..+17.0], Y in [0.0..15.65], Z in [-7.15..+7.02]
    z_back, z_front = -6.80, 3.60
    x_l, x_r = -16.65, 16.65

    # A. Stepped Weathered Concrete Terminal Base Plinth (34.0 x 0.42 x 14.0m, flush Y=0.000m)
    add_box_g(bm, (0.0, 0.21, 0.0), (34.00, 0.42, 14.00), UV_TRIM_PLINTH, 0, skip_bottom=True)
    # Recessed Inner Structural Core (inset 0.24m behind z_front -> deep 18cm window & shutter cutouts!)
    add_box_g(bm, (0.0, 7.45, -1.60), (32.82, 14.06, 9.92), UV_TRIM_CREAM, 0, skip_bottom=True)

    # B. Deep 3D Projecting Concrete Structural Columns/Pilasters Dividing ALL 7 Bays (0.40m proud!)
    bay_xs = (-13.20, -8.80, -4.40, 0.00, 4.40, 8.80, 13.20)
    pier_xs = (-15.825, -11.00, -6.60, -2.20, 2.20, 6.60, 11.00, 15.825)
    pier_ws = (1.65, 1.20, 1.20, 1.20, 1.20, 1.20, 1.20, 1.65)

    for px in pier_xs:
        is_hero_col = abs(abs(px) - 6.60) < 0.2 or abs(px) > 15.0
        col_d = 0.44 if is_hero_col else 0.34
        col_w = 0.88 if is_hero_col else 0.66
        add_box_g(bm, (px, 7.45, z_front + col_d * 0.5), (col_w, 14.12, col_d), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)
        # Fluted vertical dark-grey shadow reveal inset down center of each pilaster
        add_box_g(bm, (px, 7.45, z_front + col_d + 0.015), (0.12, 13.80, 0.03), UV_TRIM_PLINTH, 0, skip_back=True, skip_bottom=True)

    # C. 4-Story Front Facade: 18cm Recessed Reflective Glass + Ground Rolling Shutters + Deep Spandrel Cornices!
    floor_specs = [
        (0.42,  0.54,  3.42,  4.02, True),
        (4.02,  4.84,  6.92,  7.52, False),
        (7.52,  8.34, 10.42, 11.02, False),
        (11.02, 11.84, 13.92, 14.48, False),
    ]
    for f_idx, (fy0, wy0, wy1, fy1, is_gnd) in enumerate(floor_specs):
        if wy0 > fy0 + 0.02:
            add_box_g(bm, (0.0, 0.5 * (fy0 + wy0), z_front - 0.09), (33.30, wy0 - fy0, 0.18), UV_TRIM_CREAM, 0, skip_back=True)
        add_box_g(bm, (0.0, 0.5 * (wy1 + fy1), z_front - 0.09), (33.30, fy1 - wy1, 0.18), UV_TRIM_WHITE_CONC, 0, skip_back=True)
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        for px, pw in zip(pier_xs, pier_ws):
            add_box_g(bm, (px, wyc, z_front - 0.09), (pw, wh, 0.18), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_top=True, skip_bottom=True)
        # Deep projecting sun-breaker horizontal cornice ledges across all upper floors!
        if f_idx >= 1:
            add_box_g(bm, (0.0, fy0 + 0.18, z_front + 0.24), (33.75, 0.34, 0.46), UV_TRIM_WHITE_CONC, 0, uv_bottom=UV_TRIM_PLINTH, skip_back=True)
            # Subtle warm ceramic tile spandrel accent strip beneath windows
            add_box_g(bm, (0.0, fy0 + 0.52, z_front + 0.03), (33.10, 0.38, 0.06), UV_SC_TILE_DADO, 1, skip_back=True)
        for bx in bay_xs:
            if is_gnd and abs(bx) > 10.0:
                # Outer ground service bays feature authentic 18cm recessed rolling metal shutters!
                add_quad_g(bm, (bx - 1.58, 0.54, z_front - 0.175), (bx + 1.58, 0.54, z_front - 0.175),
                           (bx + 1.58, 3.42, z_front - 0.175), (bx - 1.58, 3.42, z_front - 0.175), UV_SC_SHUTTER, 1)
                add_quad_g(bm, (bx - 1.58, 0.54, z_front - 0.18), (bx - 1.58, 0.54, z_front),
                           (bx - 1.58, 3.42, z_front), (bx - 1.58, 3.42, z_front - 0.18), UV_TRIM_WHITE_CONC, 0)
                add_quad_g(bm, (bx + 1.58, 0.54, z_front), (bx + 1.58, 0.54, z_front - 0.18),
                           (bx + 1.58, 3.42, z_front - 0.18), (bx + 1.58, 3.42, z_front), UV_TRIM_WHITE_CONC, 0)
            else:
                tku.build_recessed_window_cutout(
                    bm, center_g=(bx, wyc, z_front), width_m=3.20, height_m=wh, depth_m=0.18, facing="+Z",
                    mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
                    uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_WHITE_CONC,
                    mullions=2, frame_proud_m=0.05, sill_overhang_m=0.10, add_lintel_hood=False, add_outer_frame_bars=False,
                )

    # Neutral teal signage fascia band above 1F canopy (0 brands!)
    add_box_g(bm, (0.0, 4.46, z_front + 0.14), (12.60, 0.52, 0.22), UV_SC_SIGN_TEAL, 1, skip_back=True)

    # D. Side Flanks (+-X) & Rear Facade (-Z) with Deep Pilasters, Cornice Bands & 18cm Recessed Windows
    side_zs = (-4.00, 0.80)
    for sx, facing_s in ((x_l, "-X"), (x_r, "+X")):
        inward_x = sx + (0.09 if sx < 0 else -0.09)
        out_dir = -1.0 if sx < 0 else 1.0
        skip_kw = {"skip_right": True} if sx < 0 else {"skip_left": True}
        add_box_g(bm, (inward_x, 2.22, -1.60), (0.18, 3.60, 10.40), UV_TRIM_CREAM, 0, skip_bottom=True, **skip_kw)
        for pz_p in (-6.50, -1.60, 3.30):
            add_box_g(bm, (sx + out_dir * 0.16, 7.45, pz_p), (0.32, 14.06, 0.64), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
        for fy0, wy0, wy1, fy1, _ in floor_specs[1:]:
            add_box_g(bm, (inward_x, 0.5 * (fy0 + wy0), -1.60), (0.18, wy0 - fy0, 10.40), UV_TRIM_CREAM, 0, **skip_kw)
            add_box_g(bm, (inward_x, 0.5 * (wy1 + fy1), -1.60), (0.18, fy1 - wy1, 10.40), UV_TRIM_WHITE_CONC, 0, **skip_kw)
            add_box_g(bm, (sx + out_dir * 0.14, fy0 + 0.16, -1.60), (0.28, 0.28, 10.60), UV_TRIM_WHITE_CONC, 0)
            wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
            for pz0, pz1 in ((-6.80, -5.40), (-2.60, -0.60), (2.20, 3.60)):
                add_box_g(bm, (inward_x, wyc, 0.5 * (pz0 + pz1)), (0.18, wh, pz1 - pz0), UV_TRIM_WHITE_CONC, 0, skip_top=True, skip_bottom=True, **skip_kw)
            for bz in side_zs:
                tku.build_recessed_window_cutout(
                    bm, center_g=(sx, wyc, bz), width_m=2.80, height_m=wh, depth_m=0.18, facing=facing_s,
                    mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
                    uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_WHITE_CONC,
                    mullions=1, frame_proud_m=0.048, sill_overhang_m=0.08, add_lintel_hood=False, add_outer_frame_bars=False,
                )

    # Deep rear facade relief pilasters & horizontal spandrel ribs + rear exhaust louver bays
    for fy0, _, _, _, _ in floor_specs[1:]:
        add_box_g(bm, (0.0, fy0 + 0.18, z_back - 0.16), (33.60, 0.34, 0.32), UV_TRIM_WHITE_CONC, 0, skip_front=True)
    for rx in (-15.80, -11.00, -4.40, 0.0, 4.40, 11.00, 15.80):
        add_box_g(bm, (rx, 7.45, z_back - 0.16), (0.64, 14.06, 0.32), UV_TRIM_WHITE_CONC, 0, skip_front=True, skip_bottom=True)
    for rx in (-7.70, 7.70):
        add_box_g(bm, (rx, 5.80, z_back - 0.08), (3.40, 1.50, 0.14), UV_SC_LOUVER, 1, skip_front=True)

    # E. Projecting Steel-Truss Passenger Boarding Entrance Canopy (Z=+3.60..+6.98m, soffit Y >= 4.22m!)
    # Top weathered corrugated steel canopy deck + deep framed signage fascia lip
    add_box_g(bm, (0.0, 4.78, 5.30), (24.00, 0.30, 3.36), UV_SC_INOX_TANK, 1, uv_back=UV_SC_INOX_TANK, uv_side=UV_SC_INOX_TANK, uv_top=UV_SC_BLUE_TIN, uv_bottom=UV_SC_INOX_TANK)
    # Deep front neutral architectural fascia header (0 brands!)
    add_box_g(bm, (0.0, 4.76, 6.96), (23.80, 0.62, 0.12), UV_SC_SIGN_TEAL, 1, uv_side=UV_SC_INOX_TANK, skip_back=True)
    # Exposed 3D steel space-truss beams underneath canopy (Y=4.26..4.66m)
    for tx in (-10.40, -6.80, -3.60, 0.0, 3.60, 6.80, 10.40):
        add_strut_g(bm, (tx, 4.28, 3.62), (tx, 4.28, 6.85), 0.06, 4, UV_ROOF_DARK_STEEL, 2)
        add_strut_g(bm, (tx, 4.28, 4.20), (tx, 4.64, 5.40), 0.045, 4, UV_ROOF_DARK_STEEL, 2)
        add_strut_g(bm, (tx, 4.64, 5.40), (tx, 4.28, 6.60), 0.045, 4, UV_ROOF_DARK_STEEL, 2)
    add_strut_g(bm, (-10.60, 4.28, 6.32), (10.60, 4.28, 6.32), 0.08, 4, UV_ROOF_DARK_STEEL, 2)
    # 4 Sturdy Beveled Concrete Colonnade Columns with steel capital brackets
    for cx in (-10.40, -3.60, 3.60, 10.40):
        add_box_g(bm, (cx, 0.74, 6.32), (0.72, 0.64, 0.72), UV_TRIM_PLINTH, 0, skip_bottom=True)
        add_box_g(bm, (cx, 2.64, 6.32), (0.54, 3.16, 0.54), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
        add_box_g(bm, (cx, 4.18, 6.32), (0.74, 0.24, 0.74), UV_ROOF_DARK_STEEL, 2)

    # F. Rooftop Parapet Coping, Pediment Crown, Twin HVAC Chillers & Twin Stainless Inox Water Tanks (Y <= 15.65m!)
    add_box_g(bm, (0.0, 14.66, -1.60), (34.00, 0.36, 11.10), UV_TRIM_WHITE_CONC, 0, skip_top=True)
    add_quad_g(bm, (-17.00, 14.84, 3.95), (17.00, 14.84, 3.95), (17.00, 14.84, -7.15), (-17.00, 14.84, -7.15), UV_ROOF_CONCRETE, 2)
    # Stepped parapet walls + projecting coping caps
    add_box_g(bm, (0.0, 15.08, 3.66), (33.80, 0.48, 0.36), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm, (0.0, 15.35, 3.66), (33.96, 0.08, 0.48), UV_TRIM_PLINTH, 0)
    add_box_g(bm, (0.0, 15.04, -6.86), (33.80, 0.40, 0.36), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm, (-16.72, 15.04, -1.60), (0.36, 0.40, 10.20), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm, (16.72, 15.04, -1.60), (0.36, 0.40, 10.20), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # Central civic parapet pediment (Y <= 15.65m!)
    add_box_g(bm, (0.0, 15.48, 3.66), (14.40, 0.34, 0.42), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (0.0, 15.22, 3.88), (13.80, 0.16, 0.08), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)
    # Rooftop Stairwell Bulkhead + 3 Detailed HVAC Chiller Units + Twin Horizontal Inox Water Tanks!
    add_box_g(bm, (-11.20, 15.24, -4.40), (4.20, 0.80, 2.80), UV_ROOF_CONCRETE, 2, skip_bottom=True)
    for hx in (6.40, 9.80, 13.00):
        add_box_g(bm, (hx, 15.22, -4.20), (2.10, 0.76, 1.50), UV_SC_AC_FAN, 1, uv_back=UV_SC_LOUVER, uv_side=UV_SC_LOUVER, uv_top=UV_SC_AC_SIDE, skip_bottom=True)
    for tx in (-4.80, -2.20):
        add_cyl_g(bm, (tx, 15.24, -4.60), 0.38, 0.38, 1.80, axis_g="X", segs=8, mat_idx=1, uv_box=UV_SC_INOX_TANK)

    obj = bm_to_object("Hero_BenXe_DongNai_Terminal", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.028, angle_limit_deg=35.0, only_materials={"mat_bxdn_plaster_matte"}, min_edge_len_m=0.70, max_edge_count=56)
    apply_rain_streaks_and_ao(obj, dirt_height_m=1.15, dirt_min=0.52, ao_dist_m=2.60, ao_strength=0.46, rain_streak_strength=0.18, preserve_white_materials={"mat_bxdn_reflective_glass"})

    out_path = os.path.join(HEROES_DIR, "hero_ben_xe_dong_nai_terminal.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {
        "mat_bxdn_plaster_matte": [0.76, 0.75, 0.72, 1.0],
        "mat_bxdn_street_chaos":  [0.82, 0.81, 0.79, 1.0],
        "mat_bxdn_roof_concrete": [0.72, 0.72, 0.70, 1.0],
    })
    return res


def build_remodel_02_kcn_factory_white_tall() -> dict:
    """Remodel kit_vn_kcn_factory_white_tall.glb (EXACT W=32.1m, H=16.0m, D=20.0m, +Z front!)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_vt = tku.make_external_pbr_mat(
        "mat_km05_vungtau_bienhoa", albedo_path="vn_km05_vungtau_bienhoa_albedo.jpg",
        normal_path="vn_km05_vungtau_bienhoa_normal.png", orm_path="vn_km05_vungtau_bienhoa_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png", roughness=0.78, metallic=0.10, double_sided=False, normal_strength=0.95,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png", orm_path="vn_materials_roof_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_kcn_factory_glass", tint=(0.10, 0.18, 0.24, 1.0), roughness=0.10, metallic=0.18,
    )
    mats = [m_vt, m_sc, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Locked Footprint: X in [-16.0..+16.0], Y in [0.0..16.0], Z in [-10.0..+10.0]
    # 1. Industrial Concrete Pad (32.0 x 0.34 x 20.0m) + Heavy Concrete Lower Dado Plinth (Y=0.34..1.90m)
    add_box_g(bm, (0.0, 0.17, 0.0), (32.00, 0.34, 20.00), UV_ROOF_CONCRETE, 2, skip_bottom=True)
    add_box_g(bm, (-1.20, 1.12, 0.0), (29.52, 1.56, 19.12), UV_ROOF_CONCRETE, 2, skip_bottom=True)

    # 2. Main Multi-Story Weathered Concrete/Cladding Factory Hall (X=-1.20, 29.2x12.86x18.8m)
    add_box_g(bm, (-1.20, 6.77, 0.0), (29.20, 12.86, 18.80), UV_VT_ACP_WHITE, 0, skip_bottom=True)

    # 3. Deep 3D Structural Concrete Wall Pilasters on ALL 4 SIDES + Horizontal Fascia Bands!
    for px in (-15.72, -10.00, -4.20, 1.60, 7.40, 13.32):
        for sz in (-9.55, 9.55):
            add_box_g(bm, (px, 6.77, sz), (0.72, 12.88, 0.44), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)
    for pz in (-6.20, 0.0, 6.20):
        add_box_g(bm, (-15.92, 6.77, pz), (0.44, 12.88, 0.72), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)
        add_box_g(bm, (13.52, 6.77, pz), (0.44, 12.88, 0.72), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)
    # 3 Projecting Horizontal Structural Fascia / Drip Bands wrapping entire factory perimeter!
    for fy in (4.55, 8.85, 13.06):
        add_box_g(bm, (-1.20, fy, 0.0), (29.75, 0.34, 19.35), UV_VT_CONC_FLYOVER, 0)

    # 4. Recessed Loading Dock Shutters + Corrugated Rain Awnings + Diagonal Steel Brackets along +Z!
    for dx in (-7.10, 4.50):
        # Projecting concrete dock frame creating deep 24cm physical shutter recess!
        add_box_g(bm, (dx - 2.52, 2.24, 9.52), (0.44, 3.80, 0.28), UV_ROOF_CONCRETE, 2, skip_bottom=True)
        add_box_g(bm, (dx + 2.52, 2.24, 9.52), (0.44, 3.80, 0.28), UV_ROOF_CONCRETE, 2, skip_bottom=True)
        add_box_g(bm, (dx, 4.24, 9.52), (5.48, 0.36, 0.28), UV_ROOF_CONCRETE, 2)
        # Shutter panel recessed cleanly behind piers
        add_quad_g(bm, (dx - 2.30, 0.34, 9.42), (dx + 2.30, 0.34, 9.42), (dx + 2.30, 4.06, 9.42), (dx - 2.30, 4.06, 9.42), UV_SC_SHUTTER, 1)
        # Cantilevered sloped corrugated steel rain awning over each dock (tucked strictly inside Z <= +10.00m!)
        add_sloped_roof_z(bm, dx - 2.95, dx + 2.95, 4.32, 9.98, 4.58, 9.40, 0.09, UV_SC_BLUE_TIN, UV_SC_INOX_TANK, UV_SC_CONC_POT, 1)
        for sx in (-2.55, 2.55):
            add_strut_g(bm, (dx + sx, 5.15, 9.42), (dx + sx, 4.36, 9.92), 0.04, 4, UV_ROOF_DARK_STEEL, 2)

    # 5. Recessed 3D Wall Exhaust Louver Housings & High Clerestory Reflective Glass Windows (+Z, -Z, -X)
    for ly in (6.65, 10.85):
        for bx in (-12.85, -7.10, -1.30, 4.50, 10.35):
            # Front (+Z) & Rear (-Z) framed exhaust louver or clerestory glass bays
            is_louver = (ly < 8.0 and abs(bx) > 5.0)
            if is_louver:
                add_box_g(bm, (bx, ly, 9.48), (4.20, 1.55, 0.18), UV_SC_LOUVER, 1, uv_side=UV_SC_CONC_POT)
                add_box_g(bm, (bx, ly, -9.48), (4.20, 1.55, 0.18), UV_SC_LOUVER, 1, uv_side=UV_SC_CONC_POT)
            else:
                # 3D window frame box + recessed dark sky-reflective glass
                add_box_g(bm, (bx, ly + 0.78, 9.50), (4.40, 0.14, 0.24), UV_ROOF_CONCRETE, 2)
                add_box_g(bm, (bx, ly - 0.78, 9.50), (4.40, 0.14, 0.24), UV_ROOF_CONCRETE, 2)
                add_quad_g(bm, (bx - 2.10, ly - 0.71, 9.43), (bx + 2.10, ly - 0.71, 9.43), (bx + 2.10, ly + 0.71, 9.43), (bx - 2.10, ly + 0.71, 9.43), (0, 0, 1, 1), 3)
                add_quad_g(bm, (bx + 2.10, ly - 0.71, -9.43), (bx - 2.10, ly - 0.71, -9.43), (bx - 2.10, ly + 0.71, -9.43), (bx + 2.10, ly + 0.71, -9.43), (0, 0, 1, 1), 3)
    # West flank (-X) wall exhaust louver banks
    for lz in (-3.10, 3.10):
        add_box_g(bm, (-15.88, 7.20, lz), (0.18, 1.80, 4.20), UV_SC_LOUVER, 1)

    # 6. External Galvanized Steel Access Staircase along +X Flank (exact X in [+13.4..+15.9m]!)
    for ly in (4.50, 9.00):
        add_box_g(bm, (14.65, ly, 0.0), (2.40, 0.18, 3.20), UV_ROOF_ZINC_CORR, 2)
    for lx in (13.60, 15.70):
        for lz in (-1.50, 1.50):
            add_strut_g(bm, (lx, 0.34, lz), (lx, 10.20, lz), 0.11, 4, UV_ROOF_DARK_STEEL, 2)
    add_strut_g(bm, (14.65, 0.34, 5.40), (14.65, 4.50, 1.50), 0.24, 4, UV_ROOF_ZINC_CORR, 2)
    add_strut_g(bm, (14.65, 4.50, -1.50), (14.65, 9.00, -5.40), 0.24, 4, UV_ROOF_ZINC_CORR, 2)

    # 7. Low-Slope Corrugated Roof + 3 Raised Exhaust Monitors + 4 Rotary Stainless Rooftop Turbine Vents (Y <= 16.0m!)
    add_gable_roof_g(bm, -1.20, 0.0, 29.40, 19.00, 13.20, 1.75, 0.30, 0.35, UV_VT_CORR_SILVER, UV_VT_ACP_WHITE, mat_roof=0, mat_gable=0, ridge_along="X", thick=0.14)
    for mx in (-9.60, -1.20, 7.20):
        add_box_g(bm, (mx, 15.22, 0.0), (5.80, 1.25, 3.20), UV_SC_LOUVER, 1, skip_bottom=True)
        add_box_g(bm, (mx, 15.90, 0.0), (6.30, 0.16, 3.60), UV_VT_CORR_SILVER, 0)
    # 4 Rotary steel turbine vents flanking the monitors
    for vx in (-12.40, -5.40, 3.00, 10.40):
        add_cyl_g(bm, (vx, 14.55, 4.20), 0.45, 0.45, 0.65, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_SC_INOX_TANK)
        add_cyl_g(bm, (vx, 15.05, 4.20), 0.56, 0.36, 0.40, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_SC_INOX_TANK)

    obj = bm_to_object("Kit_VN_KCN_Factory_WhiteTall", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.026, angle_limit_deg=35.0, only_materials={"mat_km05_vungtau_bienhoa"}, min_edge_len_m=0.70, max_edge_count=48)
    apply_rain_streaks_and_ao(obj, dirt_height_m=1.40, dirt_min=0.48, ao_dist_m=2.80, ao_strength=0.48, rain_streak_strength=0.20, preserve_white_materials={"mat_kcn_factory_glass"})

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_kcn_factory_white_tall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {
        "mat_km05_vungtau_bienhoa": [0.76, 0.75, 0.72, 1.0],
        "mat_rev63_street_chaos":   [0.82, 0.81, 0.79, 1.0],
        "mat_materials_roof":       [0.74, 0.73, 0.71, 1.0],
    })
    return res


def build_remodel_03_kcn_warehouse_twin() -> dict:
    """Remodel kit_vn_kcn_warehouse_twin.glb (EXACT W=32.1m, H=10.76m, D=20.5m, twin-gable +Z docks!)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_ind = tku.make_external_pbr_mat(
        "mat_km02_industrial", albedo_path="vn_km02_industrial_albedo.jpg",
        normal_path="vn_km02_industrial_normal.png", orm_path="vn_km02_industrial_orm.png",
        roughness=0.80, metallic=0.10, double_sided=False,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png", roughness=0.78, metallic=0.10, double_sided=False, normal_strength=0.95,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png", orm_path="vn_materials_roof_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_wh_twin_glass", tint=(0.10, 0.18, 0.24, 1.0), roughness=0.10, metallic=0.18,
    )
    mats = [m_ind, m_sc, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Locked Footprint: X in [-16.05..+16.05], Y in [0.0..10.76], Z in [-10.08..+10.42]
    # 1. Concrete Foundation Base & Twin-Bay Warehouse Shell (Z in [-9.6..+8.0m], eave Y=7.46m)
    add_box_g(bm, (0.0, 0.85, -0.80), (31.80, 1.70, 17.80), UV_ROOF_CONCRETE, 2, skip_bottom=True)
    add_box_g(bm, (0.0, 4.58, -0.80), (31.40, 5.76, 17.40), UV_IND_SILVER, 0, uv_back=UV_IND_WAREHOUSE, uv_side=UV_IND_WAREHOUSE, skip_bottom=True)

    # 2. Rhythmic 3D Structural Steel Columns & Galvanized Gutter Downspouts Around ALL 4 Walls!
    for px in (-15.72, -10.50, -5.25, 0.0, 5.25, 10.50, 15.72):
        add_box_g(bm, (px, 4.55, -9.65), (0.48, 5.85, 0.34), UV_IND_BLUE, 0, skip_bottom=True)
        add_box_g(bm, (px, 4.55, 8.05), (0.48, 5.85, 0.34), UV_IND_BLUE, 0, skip_bottom=True)
    for pz in (-9.40, -5.10, -0.80, 3.50, 7.80):
        add_box_g(bm, (-15.86, 4.55, pz), (0.34, 5.85, 0.48), UV_IND_BLUE, 0, skip_bottom=True)
        add_box_g(bm, (15.86, 4.55, pz), (0.34, 5.85, 0.48), UV_IND_BLUE, 0, skip_bottom=True)
        # Galvanized downspout pipes running down side eaves from roof gutter to ground!
        if abs(pz) < 7.0:
            add_cyl_g(bm, (-16.00, 3.70, pz + 0.42), 0.06, 0.06, 7.40, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_SC_INOX_TANK)
            add_cyl_g(bm, (16.00, 3.70, pz + 0.42), 0.06, 0.06, 7.40, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_SC_INOX_TANK)
    # Horizontal mid-wall steel girt trim & eave fascia gutter troughs
    add_box_g(bm, (0.0, 4.70, -0.80), (31.65, 0.22, 17.65), UV_IND_BLUE, 0)
    add_box_g(bm, (-15.95, 7.36, -0.80), (0.20, 0.24, 18.20), UV_ROOF_DARK_STEEL, 2)
    add_box_g(bm, (15.95, 7.36, -0.80), (0.20, 0.24, 18.20), UV_ROOF_DARK_STEEL, 2)
    # Side wall exhaust louvers breaking up long flanks
    for pz in (-7.20, -2.95, 1.35, 5.65):
        add_box_g(bm, (-15.76, 5.80, pz), (0.14, 1.25, 2.80), UV_SC_LOUVER, 1)
        add_box_g(bm, (15.76, 5.80, pz), (0.14, 1.25, 2.80), UV_SC_LOUVER, 1)

    # 3. Twin Side-by-Side Pitched Corrugated Zinc Gable Roofs + Raised Ridge Louver Vents + 4 Rotary Turbines!
    for rx in (-7.90, 7.90):
        add_gable_roof_g(bm, rx, -0.80, 15.80, 17.60, 7.46, 2.65, 0.22, 0.42, UV_SC_RUST_TIN, UV_IND_SILVER, mat_roof=1, mat_gable=0, ridge_along="Z", thick=0.14)
        # Raised ventilated steel ridge monitor cap
        add_box_g(bm, (rx, 10.28, -0.80), (1.40, 0.48, 12.60), UV_SC_LOUVER, 1, uv_top=UV_SC_INOX_TANK, skip_bottom=True)
        # 2 Rotary turbine vents per ridge (max Y <= 10.74m!)
        for vz in (-4.80, 3.20):
            add_cyl_g(bm, (rx, 10.56, vz), 0.48, 0.36, 0.38, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_SC_INOX_TANK)

    # 4. Raised Front Loading Dock Platform + 3 Recessed Rolling Bay Shutters + Truss-Braced Loading Canopy!
    add_box_g(bm, (-3.60, 0.55, 9.10), (23.80, 1.10, 2.40), UV_ROOF_CONCRETE, 2, skip_bottom=True)
    for dx in (-11.20, -3.60, 4.00):
        # Deep concrete dock doorway framing + recessed rolling shutter + yellow/black rubber bumper blocks!
        add_box_g(bm, (dx - 2.35, 3.05, 8.02), (0.36, 3.90, 0.28), UV_IND_BLUE, 0)
        add_box_g(bm, (dx + 2.35, 3.05, 8.02), (0.36, 3.90, 0.28), UV_IND_BLUE, 0)
        add_box_g(bm, (dx, 5.10, 8.02), (5.06, 0.32, 0.28), UV_IND_BLUE, 0)
        add_quad_g(bm, (dx - 2.18, 1.10, 7.94), (dx + 2.18, 1.10, 7.94), (dx + 2.18, 4.94, 7.94), (dx - 2.18, 4.94, 7.94), UV_SC_SHUTTER, 1)
        for bx_o in (-1.65, 1.65):
            add_box_g(bm, (dx + bx_o, 0.92, 10.35), (0.45, 0.32, 0.14), UV_SC_BUMPER_YB, 1)
    # Truss-braced cantilevered steel loading bay canopy (Z=+7.88..+10.35m)
    add_sloped_roof_z(bm, -15.60, 8.20, 5.22, 10.35, 5.76, 7.88, 0.12, UV_SC_BLUE_TIN, UV_SC_INOX_TANK, UV_SC_CONC_POT, 1)
    for tx in (-14.80, -7.40, 0.20, 7.60):
        add_strut_g(bm, (tx, 6.72, 7.92), (tx, 5.28, 10.15), 0.055, 4, UV_ROOF_DARK_STEEL, 2)

    # 5. Front-Right Dispatch Office Porch w/ 16cm Recessed Reflective Glass Windows & AC Outdoor Unit!
    add_box_g(bm, (12.40, 2.00, 9.05), (6.40, 4.00, 2.30), UV_SC_STUCCO_SAGE, 1, skip_bottom=True)
    add_box_g(bm, (12.40, 4.14, 9.15), (6.68, 0.30, 2.55), UV_IND_BLUE, 0)
    # Recessed dispatch window frame + reflective glass on front (+Z)
    add_box_g(bm, (12.40, 3.05, 10.22), (4.20, 0.14, 0.20), UV_ROOF_CONCRETE, 2)
    add_box_g(bm, (12.40, 1.55, 10.22), (4.20, 0.14, 0.20), UV_ROOF_CONCRETE, 2)
    add_quad_g(bm, (10.45, 1.62, 10.22), (14.35, 1.62, 10.22), (14.35, 2.98, 10.22), (10.45, 2.98, 10.22), (0, 0, 1, 1), 3)
    add_ac_condenser_g(bm, 15.72, 2.80, 9.10, facing="+X", mat_sc=1, mat_steel=2, scale=0.95)

    obj = bm_to_object("Kit_VN_KCN_Warehouse_Twin", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.024, angle_limit_deg=35.0, only_materials={"mat_km02_industrial"}, min_edge_len_m=0.65, max_edge_count=48)
    apply_rain_streaks_and_ao(obj, dirt_height_m=1.25, dirt_min=0.50, ao_dist_m=2.50, ao_strength=0.46, rain_streak_strength=0.18, preserve_white_materials={"mat_wh_twin_glass"})

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_kcn_warehouse_twin.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {
        "mat_km02_industrial":    [0.78, 0.78, 0.76, 1.0],
        "mat_rev63_street_chaos": [0.82, 0.81, 0.79, 1.0],
        "mat_materials_roof":     [0.74, 0.73, 0.71, 1.0],
    })
    return res


def build_remodel_04_eastbank_warehouse_teal() -> dict:
    """Remodel kit_vn_eastbank_warehouse_teal.glb (EXACT W=28.3m, H=10.20m, D=16.65m, +Z front!)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_br = tku.make_external_pbr_mat(
        "mat_km04_bridge_river", albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png", orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.80, metallic=0.10, double_sided=False,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png", roughness=0.78, metallic=0.10, double_sided=False, normal_strength=0.95,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png", orm_path="vn_materials_roof_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_eastbank_wh_glass", tint=(0.09, 0.19, 0.22, 1.0), roughness=0.10, metallic=0.18,
    )
    mats = [m_br, m_sc, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Locked Footprint: X in [-14.15..+14.15], Y in [0.0..10.20], Z in [-8.40..+8.25]
    # 1. Raised Concrete Loading Platform (28.0x16.5m, H=0.70m) + Concrete Lower Dado Plinth Band (Y=0.70..2.15m)!
    add_box_g(bm, (0.0, 0.35, 0.0), (28.00, 0.70, 16.50), UV_ROOF_CONCRETE, 2, skip_bottom=True)
    add_box_g(bm, (0.0, 1.425, -0.40), (27.92, 1.45, 15.32), UV_BR_CONC_WALL, 0, skip_bottom=True)
    # Main Turquoise Corrugated-Steel Warehouse Hall (27.6x6.75x15.0m, Y=0.70..7.45m)
    add_box_g(bm, (0.0, 4.78, -0.40), (27.60, 5.34, 15.00), UV_BR_TEAL_CORR, 0, skip_bottom=True)

    # 2. Deep 3D Wall Buttresses & Horizontal Girt Trim Wrapping ALL 4 Facades!
    for px in (-13.70, -9.12, -4.56, 0.0, 4.56, 9.12, 13.70):
        add_box_g(bm, (px, 4.08, 7.22), (0.50, 6.76, 0.38), UV_BR_CONC_WALL, 0, skip_bottom=True)
        add_box_g(bm, (px, 4.08, -8.02), (0.50, 6.76, 0.38), UV_BR_CONC_WALL, 0, skip_bottom=True)
    for pz in (-7.60, -4.00, -0.40, 3.20, 6.80):
        add_box_g(bm, (-13.94, 4.08, pz), (0.38, 6.76, 0.50), UV_BR_CONC_WALL, 0, skip_bottom=True)
        add_box_g(bm, (13.94, 4.08, pz), (0.38, 6.76, 0.50), UV_BR_CONC_WALL, 0, skip_bottom=True)
    # Horizontal concrete dado cap + upper eave fascia band
    add_box_g(bm, (0.0, 2.18, -0.40), (28.08, 0.16, 15.48), UV_ROOF_CONCRETE, 2)
    add_box_g(bm, (0.0, 7.34, -0.40), (28.05, 0.24, 15.45), UV_ROOF_DARK_STEEL, 2)

    # 3. 3 Deeply Recessed Loading Dock Shutters + Corrugated Rain Awnings + Steel Struts along +Z!
    for dx in (-6.84, 0.0, 6.84):
        add_box_g(bm, (dx - 2.15, 2.75, 7.24), (0.34, 4.10, 0.28), UV_ROOF_CONCRETE, 2, skip_bottom=True)
        add_box_g(bm, (dx + 2.15, 2.75, 7.24), (0.34, 4.10, 0.28), UV_ROOF_CONCRETE, 2, skip_bottom=True)
        add_box_g(bm, (dx, 4.92, 7.24), (4.64, 0.30, 0.28), UV_ROOF_CONCRETE, 2)
        add_quad_g(bm, (dx - 1.98, 0.70, 7.16), (dx + 1.98, 0.70, 7.16), (dx + 1.98, 4.78, 7.16), (dx - 1.98, 4.78, 7.16), UV_SC_SHUTTER, 1)
        # Cantilevered sloped corrugated awning over dock (stays strictly inside Z <= +8.25m!)
        add_sloped_roof_z(bm, dx - 2.45, dx + 2.45, 5.02, 8.24, 5.38, 7.12, 0.09, UV_SC_RUST_TIN, UV_SC_INOX_TANK, UV_SC_CONC_POT, 1)
        for sx in (-2.05, 2.05):
            add_strut_g(bm, (dx + sx, 6.18, 7.14), (dx + sx, 5.08, 8.12), 0.04, 4, UV_ROOF_DARK_STEEL, 2)

    # 4. Recessed Side Clerestory Reflective Glass Windows & Side/Rear Exhaust Louver Shutters!
    for sx_s, f_out in ((-13.86, -1.0), (13.86, 1.0)):
        for pz in (-5.80, -2.20, 1.40, 5.00):
            add_box_g(bm, (sx_s + f_out * 0.05, 6.20, pz), (0.14, 0.14, 2.70), UV_ROOF_CONCRETE, 2)
            add_box_g(bm, (sx_s + f_out * 0.05, 5.02, pz), (0.14, 0.14, 2.70), UV_ROOF_CONCRETE, 2)
            gx_p = sx_s + f_out * 0.01
            if f_out > 0:
                add_quad_g(bm, (gx_p, 5.09, pz + 1.28), (gx_p, 5.09, pz - 1.28), (gx_p, 6.13, pz - 1.28), (gx_p, 6.13, pz + 1.28), (0, 0, 1, 1), 3)
            else:
                add_quad_g(bm, (gx_p, 5.09, pz - 1.28), (gx_p, 5.09, pz + 1.28), (gx_p, 6.13, pz + 1.28), (gx_p, 6.13, pz - 1.28), (0, 0, 1, 1), 3)
    for rx in (-6.84, 0.0, 6.84):
        add_box_g(bm, (rx, 5.65, -7.96), (3.40, 1.25, 0.16), UV_SC_LOUVER, 1)

    # 5. Pitched Galvanized Corrugated Gable Roof + Raised Ventilated Skylight Ridge Monitor (Y <= 10.20m!)
    add_gable_roof_g(bm, 0.0, -0.40, 27.60, 15.10, 7.45, 2.02, 0.34, 0.42, UV_SC_RUST_TIN, UV_BR_TEAL_CORR, mat_roof=1, mat_gable=0, ridge_along="X", thick=0.14)
    add_box_g(bm, (0.0, 9.74, -0.40), (20.40, 0.80, 2.40), UV_SC_LOUVER, 1, uv_top=UV_SC_INOX_TANK, skip_bottom=True)
    add_box_g(bm, (0.0, 10.14, -0.40), (20.80, 0.10, 2.68), UV_ROOF_ZINC_CORR, 2)

    obj = bm_to_object("Kit_VN_Eastbank_WarehouseTeal", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.024, angle_limit_deg=35.0, only_materials={"mat_km04_bridge_river"}, min_edge_len_m=0.65, max_edge_count=48)
    apply_rain_streaks_and_ao(obj, dirt_height_m=1.35, dirt_min=0.48, ao_dist_m=2.60, ao_strength=0.48, rain_streak_strength=0.20, preserve_white_materials={"mat_eastbank_wh_glass"})

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_eastbank_warehouse_teal.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {
        "mat_km04_bridge_river":  [0.78, 0.79, 0.78, 1.0],
        "mat_rev63_street_chaos": [0.82, 0.81, 0.79, 1.0],
        "mat_materials_roof":     [0.74, 0.73, 0.71, 1.0],
    })
    return res


def build_remodel_05_kcn_factory_wall_gate() -> dict:
    """Remodel kit_toe3_kcn_factory_wall_gate.glb (EXACT W=18.0m, X[-9..+9], Z[-2.35..+1.21m], +Z front!)."""
    import bmesh
    import toe3_kit_utils as tku
    tku.clear_blender_scene()

    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png", orm_path="vn_materials_roof_orm.png",
        roughness=0.82, metallic=0.0, double_sided=False,
    )
    m_tr = tku.make_external_pbr_mat(
        "mat_transit_arch", albedo_path="vn_transit_arch_albedo.jpg",
        normal_path="vn_transit_arch_normal.png", orm_path="vn_transit_arch_orm.png",
        roughness=0.72, metallic=0.05, double_sided=False,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png", roughness=0.76, metallic=0.12, double_sided=False, normal_strength=0.90,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass", tint=(0.14, 0.22, 0.30, 1.0), roughness=0.09, metallic=0.18,
    )
    mats = [m_roof, m_tr, m_sc, m_glass]
    bm = bmesh.new()

    # Exact Modular Width: X in [-9.00..+9.00m], Z in [-2.35..+1.21m], grounded flush Y=0.000m
    # A. LEFT GUARDHOUSE (X=-8.85..-4.75, Z=-2.10..+0.65) w/ Deep Guard Window Overhang + Rooftop Tank + Wall AC!
    add_box_g(bm, (-6.80, 0.275, -0.725), (3.85, 0.55, 2.60), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
    add_box_g(bm, (-6.875, 1.80, -0.80), (3.65, 2.50, 2.40), UV_ROOF_PLASTER, 0, skip_bottom=True)
    # 15cm wall surrounds for front (+Z) and gate-facing (+X) guard observation windows
    add_box_g(bm, (-6.80, 0.85, 0.475), (3.80, 0.60, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_bottom=True, skip_top=True)
    add_box_g(bm, (-6.80, 2.665, 0.475), (3.80, 0.77, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-8.50, 1.715, 0.475), (0.40, 1.13, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-5.10, 1.715, 0.475), (0.40, 1.13, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-4.975, 0.85, -0.725), (0.15, 0.60, 2.55), UV_ROOF_PLASTER, 0, skip_left=True, skip_bottom=True, skip_top=True)
    add_box_g(bm, (-4.975, 2.665, -0.725), (0.15, 0.77, 2.55), UV_ROOF_PLASTER, 0, skip_left=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-4.975, 1.715, -1.825), (0.15, 1.13, 0.35), UV_ROOF_PLASTER, 0, skip_left=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-4.975, 1.715, 0.375), (0.15, 1.13, 0.35), UV_ROOF_PLASTER, 0, skip_left=True, skip_top=True, skip_bottom=True)

    tku.build_recessed_window_cutout(
        bm, center_g=(-6.80, 1.715, 0.55), width_m=3.00, height_m=1.13, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=3,
        uv_jamb=UV_ROOF_PLASTER, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE,
        mullions=2, frame_proud_m=0.045, sill_overhang_m=0.12, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-4.90, 1.715, -0.725), width_m=1.85, height_m=1.13, depth_m=0.15, facing="+X",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=3,
        uv_jamb=UV_ROOF_PLASTER, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE,
        mullions=1, frame_proud_m=0.045, sill_overhang_m=0.10, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    # Projecting 3D Corrugated Guard-Window Sun/Rain Overhang Awning + Steel Brackets (+Z, Z <= +1.20m!)
    add_sloped_roof_z(bm, -8.65, -4.95, 2.30, 1.20, 2.56, 0.54, 0.06, UV_SC_BLUE_TIN, UV_SC_INOX_TANK, UV_SC_CONC_POT, 2)
    for bx in (-8.40, -5.20):
        add_strut_g(bm, (bx, 2.02, 0.55), (bx, 2.28, 1.12), 0.028, 4, UV_ROOF_DARK_STEEL, 0)
    # Wall-mounted AC outdoor unit on rear-left guardhouse wall (-X)
    add_ac_condenser_g(bm, -8.84, 2.05, -1.15, facing="-X", mat_sc=2, mat_steel=0, scale=0.80)

    # Guardhouse Roof + Compact Rooftop Inox Water Tank on Steel Frame & Roof Vent Pipe!
    add_box_g(bm, (-6.80, 2.95, -0.725), (3.94, 0.22, 2.70), UV_TR_METRO_BLUE, 1)
    add_sloped_roof_z(bm, -9.00, -4.55, 3.22, 0.95, 3.85, -0.725, 0.08, UV_ROOF_GREEN_CORR, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)
    add_sloped_roof_z(bm, -9.00, -4.55, 3.85, -0.725, 3.22, -2.35, 0.08, UV_ROOF_GREEN_CORR, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)
    add_tri_g(bm, (-8.72, 3.06, -2.02), (-8.72, 3.06, 0.58), (-8.72, 3.80, -0.725), UV_ROOF_PLASTER, 0)
    add_tri_g(bm, (-4.88, 3.06, 0.58), (-4.88, 3.06, -2.02), (-4.88, 3.80, -0.725), UV_ROOF_PLASTER, 0)
    # Elevated rooftop inox tank + steel vent stack perched on rear guardhouse slope
    add_inox_water_tank_g(bm, -7.50, 3.45, -1.45, mat_sc=2, mat_steel=0, scale=0.68, axis="X")
    add_cyl_g(bm, (-5.70, 3.95, -1.55), 0.045, 0.045, 0.95, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_ROOF_DARK_STEEL)

    # B. RECESSED SLIDING STEEL FACTORY GATE (X=-4.55..+1.35) w/ Deeper Stepped Gate Pillars!
    for px in (-4.42, 1.38):
        add_box_g(bm, (px, 0.30, -0.15), (0.66, 0.60, 0.66), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 1.65, -0.15), (0.58, 2.10, 0.58), UV_ROOF_PLASTER, 0, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 2.76, -0.15), (0.74, 0.16, 0.74), UV_ROOF_CONCRETE, 0)
        add_box_g(bm, (px, 2.90, -0.15), (0.52, 0.12, 0.52), UV_TR_METRO_BLUE, 1)
    add_box_g(bm, (-1.52, 0.025, -0.52), (5.50, 0.05, 0.28), UV_ROOF_CONCRETE, 0, skip_bottom=True)
    add_box_g(bm, (-1.58, 0.44, -0.52), (5.05, 0.72, 0.08), UV_ROOF_DARK_STEEL, 0)
    add_box_g(bm, (-1.58, 2.24, -0.52), (5.05, 0.08, 0.08), UV_ROOF_DARK_STEEL, 0)
    add_box_g(bm, (-1.58, 1.54, -0.52), (5.05, 0.06, 0.07), UV_ROOF_DARK_STEEL, 0)
    for gx in (-4.06, -3.24, -2.42, -1.58, -0.74, 0.08, 0.90):
        add_box_g(bm, (gx, 1.50, -0.52), (0.065, 1.44, 0.065), UV_ROOF_DARK_STEEL, 0, skip_top=True, skip_bottom=True)

    # C. CENTER-RIGHT MONUMENT WALL W/ DEEPER STEPPED WALL PILASTERS, RELIEF PLAQUE & PLANTER (X=+1.64..+5.70)
    add_box_g(bm, (3.67, 0.26, 0.00), (4.06, 0.52, 0.36), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
    add_box_g(bm, (3.67, 1.56, 0.00), (4.06, 2.08, 0.34), UV_ROOF_PLASTER, 0, skip_bottom=True)
    add_box_g(bm, (3.67, 2.68, 0.00), (4.22, 0.16, 0.48), UV_ROOF_CONCRETE, 0)
    # Deeper stepped relief pilasters framing the feature wall
    for px in (1.76, 3.67, 5.58):
        add_box_g(bm, (px, 1.40, 0.04), (0.42, 2.52, 0.48), UV_ROOF_PLASTER, 0, skip_bottom=True)
    add_box_g(bm, (3.67, 1.72, 0.28), (3.30, 0.92, 0.08), UV_SC_SIGN_TEAL, 2, skip_back=True)
    add_box_g(bm, (3.67, 0.20, 0.68), (3.85, 0.40, 1.00), UV_ROOF_CONCRETE, 0, skip_bottom=True)
    add_box_g(bm, (3.67, 0.43, 0.68), (3.94, 0.06, 1.06), UV_ROOF_PLASTER, 0)
    add_box_g(bm, (3.67, 0.62, 0.68), (3.55, 0.34, 0.78), UV_ROOF_GREEN_CORR, 0, skip_bottom=True)

    # D. RIGHT PERIMETER WALL BAYS W/ DEEP PILASTERS & SECURITY PICKETS (X=+5.70..+9.00m)
    add_box_g(bm, (7.35, 0.24, 0.00), (3.30, 0.48, 0.30), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
    add_box_g(bm, (7.35, 0.83, 0.00), (3.30, 0.70, 0.28), UV_ROOF_PLASTER, 0, skip_bottom=True)
    add_box_g(bm, (7.35, 1.22, 0.00), (3.34, 0.08, 0.38), UV_ROOF_CONCRETE, 0, skip_bottom=True)
    for px in (5.72, 7.35, 8.73):
        add_box_g(bm, (px, 0.28, 0.00), (0.48, 0.56, 0.48), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 1.50, 0.00), (0.44, 1.88, 0.44), UV_ROOF_PLASTER, 0, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 2.50, 0.00), (0.54, 0.12, 0.54), UV_ROOF_CONCRETE, 0)
    add_box_g(bm, (7.28, 2.28, 0.00), (3.08, 0.06, 0.06), UV_ROOF_DARK_STEEL, 0)
    add_box_g(bm, (7.28, 1.38, 0.00), (3.08, 0.05, 0.05), UV_ROOF_DARK_STEEL, 0)
    for fx in (6.12, 6.53, 6.94, 7.76, 8.17, 8.48):
        add_box_g(bm, (fx, 1.83, 0.00), (0.04, 0.86, 0.04), UV_ROOF_DARK_STEEL, 0, skip_top=True, skip_bottom=True)

    obj = bm_to_object("Kit_TOE3_KCN_FactoryWallGate", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(obj, width_m=0.022, angle_limit_deg=35.0, only_materials={"mat_materials_roof", "mat_transit_arch"}, min_edge_len_m=0.70, max_edge_count=20)
    apply_rain_streaks_and_ao(obj, dirt_height_m=1.10, dirt_min=0.48, ao_dist_m=2.00, ao_strength=0.46, rain_streak_strength=0.14, preserve_white_materials={"mat_toe3_reflective_glass"})

    out_path = os.path.join(BUILDINGS_DIR, "kit_toe3_kcn_factory_wall_gate.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_REV63)
    patch_glb_base_color_factors(out_path, {
        "mat_materials_roof":     [0.76, 0.75, 0.72, 1.0],
        "mat_transit_arch":       [0.78, 0.78, 0.76, 1.0],
        "mat_rev63_street_chaos": [0.82, 0.81, 0.79, 1.0],
    })
    return res


def build_all_17_rev63_glbs() -> list:
    """Build all 12 NEW Stage-14 GLBs + 5 DIRECT REMODELS of existing large-wall GLBs."""
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    builders = [
        build_new_01_shophouse_row_3u_a,
        build_new_02_shophouse_row_3u_b,
        build_new_03_shophouse_row_4u_low,
        build_new_04_prop_sidewalk_clutter_pots,
        build_new_05_prop_sidewalk_awning_stall,
        build_new_06_prop_rooftop_tank_ac_cluster,
        build_new_07_prop_yard_guard_booth_cones,
        build_new_08_foliage_river_reeds_clump,
        build_new_09_foliage_water_hyacinth_patch,
        build_new_10_midrise_cluster_6f,
        build_new_11_skyline_cluster_15f,
        build_new_12_kcn_vertical_silhouette,
        build_remodel_01_ben_xe_dong_nai_terminal,
        build_remodel_02_kcn_factory_white_tall,
        build_remodel_03_kcn_warehouse_twin,
        build_remodel_04_eastbank_warehouse_teal,
        build_remodel_05_kcn_factory_wall_gate,
    ]
    results = []
    for fn in builders:
        print(f"\n>>> Building {fn.__name__} ...")
        results.append(fn())
    return results


def render_rev63_qa_sheets() -> list:
    """Render 3 Cycles QA showcase sheets strictly into _staging/world_vn_qa/ (NEVER inside assets/!)."""
    import bpy
    from mathutils import Vector
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import toe3_kit_utils as tku

    sheets = [
        ("rev63_qa_sheet_1_shophouses_and_props.png", [
            (os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_3u_a.glb"),   (-24.0,  10.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_3u_b.glb"),   (  0.0,  10.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_4u_low.glb"), ( 25.0,  10.0, 0.0)),
            (os.path.join(PROPS_DIR,     "prop_vn_sidewalk_clutter_pots.glb"),   (-14.0, -9.0, 0.0)),
            (os.path.join(PROPS_DIR,     "prop_vn_sidewalk_awning_stall.glb"),   ( -5.0, -9.0, 0.0)),
            (os.path.join(PROPS_DIR,     "prop_vn_rooftop_tank_ac_cluster.glb"), (  4.0, -9.0, 0.0)),
            (os.path.join(PROPS_DIR,     "prop_vn_yard_guard_booth_cones.glb"),  ( 14.0, -9.0, 0.0)),
        ], (0.0, -34.0, 22.0), (0.0, 2.0, 4.5), 32.0),
        ("rev63_qa_sheet_2_foliage_and_skyline.png", [
            (os.path.join(BUILDINGS_DIR, "kit_vn_midrise_cluster_6f.glb"),       (-42.0,  18.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_skyline_cluster_15f.glb"),      (  0.0,  22.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_kcn_vertical_silhouette.glb"),  ( 44.0,  18.0, 0.0)),
        ], (0.0, -108.0, 44.0), (0.0, 18.0, 22.0), 30.0),
        ("rev63_qa_sheet_3_remodeled_large_walls.png", [
            (os.path.join(HEROES_DIR,    "hero_ben_xe_dong_nai_terminal.glb"),   (-38.0,  14.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_kcn_factory_white_tall.glb"),   (  0.0,  14.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_kcn_warehouse_twin.glb"),       ( 38.0,  14.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_vn_eastbank_warehouse_teal.glb"),  (-18.0, -16.0, 0.0)),
            (os.path.join(BUILDINGS_DIR, "kit_toe3_kcn_factory_wall_gate.glb"),  ( 18.0, -16.0, 0.0)),
        ], (0.0, -68.0, 30.0), (0.0, 2.0, 5.5), 32.0),
        ("rev63_qa_sheet_4_riverbank_foliage_closeup.png", [
            (os.path.join(FOLIAGE_DIR,   "foliage_vn_river_reeds_clump.glb"),    (-2.8,  1.2, 0.0)),
            (os.path.join(FOLIAGE_DIR,   "foliage_vn_river_reeds_clump.glb"),    ( 2.8,  1.8, 0.0)),
            (os.path.join(FOLIAGE_DIR,   "foliage_vn_water_hyacinth_patch.glb"), (-1.4, -2.2, 0.0)),
            (os.path.join(FOLIAGE_DIR,   "foliage_vn_water_hyacinth_patch.glb"), ( 2.0, -2.6, 0.0)),
        ], (0.0, -11.5, 4.2), (0.0, 0.0, 0.7), 35.0),
    ]

    out_paths = []
    for (fname, items, cam_pos, tgt_pos, lens_mm) in sheets:
        tku.clear_blender_scene()
        # Ground reference pad
        bpy.ops.mesh.primitive_plane_add(size=240.0, location=(0.0, 0.0, -0.01))
        g_obj = bpy.context.active_object
        g_mat = bpy.data.materials.new("QA_GroundMat")
        g_mat.use_nodes = True
        bsdf = next(n for n in g_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0.24, 0.25, 0.22, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.92
        g_obj.data.materials.append(g_mat)

        for (glb_p, loc) in items:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=glb_p)
            new_objs = [o for o in bpy.data.objects if o not in before and o.parent is None]
            for o in new_objs:
                o.location = (loc[0], loc[1], loc[2])

        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "GPU"
        sc.cycles.samples = 24
        sc.cycles.use_denoising = True
        sc.render.resolution_x = 1280
        sc.render.resolution_y = 720
        sc.render.film_transparent = False
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.exposure = -0.2

        if sc.world is None:
            sc.world = bpy.data.worlds.new("QAWorld")
        sc.world.use_nodes = True
        wnt = sc.world.node_tree
        wnt.nodes.clear()
        wout = wnt.nodes.new("ShaderNodeOutputWorld")
        wbg = wnt.nodes.new("ShaderNodeBackground")
        wbg.inputs["Color"].default_value = (0.52, 0.64, 0.78, 1.0)
        wbg.inputs["Strength"].default_value = 0.65
        wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

        sun_d = bpy.data.lights.new("QASun", type="SUN")
        sun_d.energy = 3.2
        sun_d.angle = math.radians(2.0)
        sun_o = bpy.data.objects.new("QASun", sun_d)
        bpy.context.collection.objects.link(sun_o)
        sun_o.rotation_euler = (math.radians(48.0), math.radians(18.0), math.radians(-32.0))

        cam_d = bpy.data.cameras.new("QACam")
        cam_d.lens = float(lens_mm)
        cam_d.clip_end = 500.0
        cam_o = bpy.data.objects.new("QACam", cam_d)
        bpy.context.collection.objects.link(cam_o)
        cam_o.location = Vector(cam_pos)
        direction = Vector(tgt_pos) - Vector(cam_pos)
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam_o

        out_fp = os.path.join(QA_DIR, fname)
        sc.render.filepath = out_fp
        bpy.ops.render.render(write_still=True)
        out_paths.append(out_fp)
        print(f"[QA RENDER] Saved {out_fp}")
    return out_paths


if __name__ == "__main__":
    if "--compile-textures" in sys.argv:
        compile_all_rev63_textures()
    elif "--bake-textures" in sys.argv:
        bake_all_rev63_source_textures()
    elif "--build-glbs" in sys.argv:
        build_all_17_rev63_glbs()
    elif "--render-qa" in sys.argv:
        render_rev63_qa_sheets()

