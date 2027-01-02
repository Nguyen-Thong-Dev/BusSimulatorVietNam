#!/usr/bin/env python3
"""v0.2.10 (ADR-0008 Rev 6.2) Ultra-Light Belt 2-3 Depth Kit Builder (2 GLBs, +0 New Textures).

Authority: ADR-0008 Rev 6.2 (Physical Albedo & Natural Softness + Belt 2-3 Depth).
Builds 2 ultra-light Vietnamese Belt 2-3 GLBs into assets/world_vn/:
  1. assets/world_vn/foliage/forest_vn_bamboo_grove.glb
     - Vietnamese bamboo clump & wild brush thicket (~13.5m x 9.0m footprint, ~11.2m H, <= 240 tris)
     - 6 asymmetric bamboo culms + 27 tight-cropped octagonal leaf cards (dense core + arching plumes)
     - 100% Spherical/Radial Normals (apply_spherical_normals, >= 85% dot >= 0.65)
     - Soft terrain-blended Vertex AO base grounding (COLOR_0 min_luma ~0.66-0.70, zero neon green)
  2. assets/world_vn/buildings/kit_vn_corrugated_lot_fence.glb
     - Vietnamese corrugated tin / blue-grey zinc empty-lot perimeter hoarding fence
       (16.0m L x 2.40m H x 0.28m D, <= 220 tris, grounded flush at Y=0.0)
     - Concrete plinth footings + rusty steel posts/rails + alternating dusty blue-grey & zinc tin bays
     - Rev 6.1 apply_bevel_weighted_normals() + bake_vertex_ao_and_dirt() (0.0-0.8m foot dirt 0.62->1.00)
     - Rev 6.2 Physical Albedo calibration (baseColorFactor max <= 0.84 linear, effective sRGB <= 0.84)

ZERO new PBR texture files (+0 B VRAM): strictly reuses existing assets/world_vn/textures/* via
external relative ../textures/ URIs.
NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
"""

import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = tku.QA_DIR

os.makedirs(BUILDINGS_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV RECTS ON EXISTING assets/world_vn/textures/ SHEETS (+0 NEW TEX)
# Blender UV space: v=0.0 bottom, v=1.0 top
# ===========================================================================
# 1. vn_foliage_atlas_rgba.png (1024x1024 RGBA)
UV_FOL_LEAF_A_TIGHT = (0.0352, 0.5547, 0.4688, 0.9346)   # Upper-left dense wild tropical brush
UV_FOL_FROND_TR = (0.5303, 0.5527, 0.9707, 0.9395)       # Upper-right feathery arching bamboo/palm fronds
UV_FOL_LEAF_B_TIGHT = (0.5654, 0.0352, 0.9453, 0.4688)   # Lower-right layered leafy clusters

# 2. vn_foliage_bark_albedo.jpg (512x512)
UV_BAMBOO_CULM_NODES = (0.525, 0.020, 0.975, 0.980)      # Right half: natural ringed culm/stem texture

# 3. vn_km03_port_logistics_albedo.jpg (1024x1024) + normal + orm
UV_CORR_BLUE_GREY = (0.025, 0.892, 0.475, 0.984)         # Weathered dusty blue-grey vertical corrugated tin
UV_CORR_ZINC_DUSTY = (0.514, 0.775, 0.658, 0.985)        # Weathered galvanized zinc vertical corrugated tin
UV_CORR_ZINC_ALT = (0.520, 0.782, 0.652, 0.978)          # Offset galvanized zinc crop (same rib frequency!)
UV_RUSTY_STEEL = (0.515, 0.585, 0.655, 0.715)            # Pure dark weathered steel with natural rust patina

# 4. vn_materials_roof_albedo.jpg (1024x1024) + normal + orm
UV_CONCRETE_PLINTH = (0.520, 0.270, 0.980, 0.480)        # Weathered precast matte concrete (ORM rough~0.91)
UV_CONCRETE_TOP = (0.525, 0.275, 0.975, 0.360)           # Concrete footing top cap

TEX_URI_MAP = {
    "vn_foliage_atlas_rgba.png": "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg": "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png": "../textures/vn_foliage_bark_normal.png",
    "vn_km03_port_logistics_albedo.jpg": "../textures/vn_km03_port_logistics_albedo.jpg",
    "vn_km03_port_logistics_normal.png": "../textures/vn_km03_port_logistics_normal.png",
    "vn_km03_port_logistics_orm.png": "../textures/vn_km03_port_logistics_orm.png",
    "vn_materials_roof_albedo.jpg": "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png": "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png": "../textures/vn_materials_roof_orm.png",
}


# ===========================================================================
# COMPACT BMESH & POST-EXPORT PHYSICAL ALBEDO CALIBRATION HELPERS
# ===========================================================================
def add_quad_g(bm, p_bl, p_br, p_tr, p_tl, uv_box, mat_idx=0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    return f


def add_box_g(
    bm,
    center_g,
    size_g,
    uv_front,
    mat_idx=0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    uv_bottom=None,
    skip_front=False,
    skip_back=False,
    skip_left=False,
    skip_right=False,
    skip_top=False,
    skip_bottom=False,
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


def add_tapered_tube_g(bm, pts_g, radii, segs, uv_box, mat_idx=0, cap_bot=False, cap_top=False):
    """Sweep a smooth tapered culm/stem along Godot points with clean cylindrical UV mapping."""
    pts_b = [tku.g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i]
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = [
            bm.verts.new(
                p + (side * math.cos(2.0 * math.pi * s / segs) + up2 * math.sin(2.0 * math.pi * s / segs)) * r
            )
            for s in range(segs)
        ]
        rings.append(ring)

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    n_len = max(1, len(rings) - 1)
    for i in range(n_len):
        r0, r1 = rings[i], rings[i + 1]
        tv0 = v0 + (v1 - v0) * (i / n_len)
        tv1 = v0 + (v1 - v0) * ((i + 1) / n_len)
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv

    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and len(rings) >= 2:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and len(rings) >= 2:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def bm_to_object(name: str, bm, mats: list, smooth: bool = False, vcol=(1.0, 1.0, 1.0, 1.0)):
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


def patch_glb_base_color_factors(glb_path: str, factor_map: dict) -> None:
    """Write calibrated ADR-0008 Rev 6.2 linear baseColorFactor values into an exported binary GLB."""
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
    assert patched == len(factor_map), (
        f"Expected to patch {len(factor_map)} materials in {glb_path}, patched {patched}"
    )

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


def bake_bamboo_base_ao(
    obj,
    height_full_m: float,
    base_rgb=(0.56, 0.59, 0.50),
    top_rgb=(0.94, 0.96, 0.88),
    radial_core_darken: float = 0.0,
    layer_name: str = "Color",
) -> dict:
    """Bake natural ground-root & core-shade Vertex AO into COLOR_0 (Blender Z-up local space)."""
    mesh = obj.data
    col_attr = mesh.color_attributes.get(layer_name)
    if col_attr is not None and (col_attr.domain != "CORNER" or col_attr.data_type != "BYTE_COLOR"):
        mesh.color_attributes.remove(col_attr)
        col_attr = None
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name=layer_name, type="BYTE_COLOR", domain="CORNER")

    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    rx = max(1.0, 0.5 * (max(xs) - min(xs)))
    ry = max(1.0, 0.5 * (max(ys) - min(ys)))

    n_loops = len(mesh.loops)
    c_flat = [1.0] * (n_loops * 4)
    min_l, max_l = 1.0, 0.0
    for li in range(n_loops):
        v = mesh.vertices[mesh.loops[li].vertex_index].co
        h = max(0.0, float(v.z))
        t = min(1.0, h / max(0.5, float(height_full_m)))
        s = t * t * (3.0 - 2.0 * t)

        # Gentle interior clump shadow so outer plumes read softer and deeper than inner core
        if radial_core_darken > 0.0:
            rn = min(1.0, math.sqrt(((v.x - cx) / rx) ** 2 + ((v.y - cy) / ry) ** 2))
            core_f = 1.0 - radial_core_darken * (1.0 - rn) * (1.0 - 0.55 * s)
        else:
            core_f = 1.0

        rc = max(0.38, min(1.0, (base_rgb[0] + (top_rgb[0] - base_rgb[0]) * s) * core_f))
        gc = max(0.40, min(1.0, (base_rgb[1] + (top_rgb[1] - base_rgb[1]) * s) * core_f))
        bc = max(0.34, min(1.0, (base_rgb[2] + (top_rgb[2] - base_rgb[2]) * s) * core_f))
        base = li * 4
        c_flat[base] = rc
        c_flat[base + 1] = gc
        c_flat[base + 2] = bc
        c_flat[base + 3] = 1.0
        lv = 0.2126 * rc + 0.7152 * gc + 0.0722 * bc
        if lv < min_l:
            min_l = lv
        if lv > max_l:
            max_l = lv

    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()
    return {"min_luma": round(min_l, 3), "max_luma": round(max_l, 3), "span": round(max_l - min_l, 3)}


# ===========================================================================
# 1. forest_vn_bamboo_grove.glb (~14.0m x 9.0m, H~11.6m, <= 240 tris)
# ===========================================================================
def build_01_forest_vn_bamboo_grove() -> dict:
    tku.clear_blender_scene()

    m_culm = tku.make_external_pbr_mat(
        "mat_bamboo_culm",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.78,
        metallic=0.0,
        alpha_mask=False,
        double_sided=False,
        normal_strength=0.90,
    )
    m_fol = tku.make_external_pbr_mat(
        "mat_bamboo_foliage_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.72,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    # --- A. 6 Slender Asymmetric Bamboo Culms (6 x 12 = 72 tris, rooted at Y=-0.075m) ---
    # 2 upright central-core culms + 4 unevenly arching outer culms -> dense organic thicket
    # silhouette (zero hollow center ring; all tips tucked cleanly inside upper feathery plumes).
    bm_culm = bmesh.new()
    culm_specs = [
        # 2 Tall Upright Central-Core Culms (break hollow center & anchor asymmetric main peak)
        ([(-0.55, -0.075,  0.10), (-0.30, 5.15,  0.18), (-0.85, 9.55, -0.25)], [0.115, 0.078, 0.032]),
        ([( 0.75, -0.075, -0.25), ( 0.95, 4.85, -0.35), ( 1.50, 8.90, -0.60)], [0.110, 0.075, 0.030]),
        # 4 Unevenly Arching Outer Culms (asymmetric West-tall -> East-stepped Vietnamese bamboo thicket)
        ([(-1.75, -0.075,  0.30), (-2.65, 4.35,  0.55), (-4.15, 7.95,  0.85)], [0.105, 0.072, 0.030]),
        ([(-2.35, -0.075, -0.55), (-3.55, 3.55, -1.05), (-4.95, 6.55, -1.45)], [0.100, 0.068, 0.028]),
        ([( 2.05, -0.075,  0.45), ( 3.00, 4.00,  0.85), ( 4.35, 7.40,  1.25)], [0.105, 0.070, 0.028]),
        ([( 1.45, -0.075, -0.95), ( 2.30, 3.85, -1.70), ( 3.45, 7.00, -2.35)], [0.100, 0.068, 0.028]),
    ]
    for pts_g, radii in culm_specs:
        add_tapered_tube_g(
            bm_culm,
            pts_g,
            radii,
            segs=3,
            uv_box=UV_BAMBOO_CULM_NODES,
            mat_idx=0,
            cap_bot=False,
            cap_top=False,
        )

    # Seat all culm root base vertices cleanly at Y=-0.075m (Blender Z=-0.075; inside ground_y [-0.08..0.04])
    for v in bm_culm.verts:
        if v.co.z < 0.20:
            v.co.z = -0.075

    culm_obj = bm_to_object("Forest_VN_Bamboo_Culms", bm_culm, [m_culm], smooth=True)
    culm_ao = bake_bamboo_base_ao(
        culm_obj,
        height_full_m=4.2,
        base_rgb=(0.66, 0.70, 0.58),
        top_rgb=(0.94, 0.96, 0.87),
        radial_core_darken=0.05,
    )

    # --- B. 27 Tight-Cropped Octagonal Feathery Bamboo & Wild Brush Cards (27 x 6 = 162 tris) ---
    # Total GLB tris = 72 + 162 = 234 tris (strictly <= 240 tris!).
    bm_crown = bmesh.new()
    crown_center_g = Vector((-0.25, 4.95, 0.0))

    def add_bamboo_card(cx, cy, cz, sw, sh, yaw_jitter_deg, pitch_jitter_deg, roll_deg, uv_rect, ccut=0.33):
        pos = Vector((cx, cy, cz))
        rad = pos - crown_center_g
        if rad.length < 1e-4:
            rad = Vector((0.0, 1.0, 0.0))
        else:
            rad.normalize()

        horiz = Vector((rad.x, 0.0, rad.z))
        if horiz.length < 1e-4:
            horiz = Vector((1.0, 0.0, 0.0))
        else:
            horiz.normalize()
        tang = Vector((-horiz.z, 0.0, horiz.x))

        yr = math.radians(yaw_jitter_deg)
        pr = math.radians(pitch_jitter_deg)
        n_dir = rad * math.cos(yr) + tang * math.sin(yr)
        n_dir = (n_dir + Vector((0.0, math.sin(pr), 0.0))).normalized()

        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.90 else Vector((0.0, 0.0, 1.0))
        right0 = base_up.cross(n_dir).normalized()
        up0 = n_dir.cross(right0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (up0 * math.cos(rr) + right0 * math.sin(rr)).normalized()

        tku.bm_add_tight_leaf_card_g(
            bm_crown,
            center_g=(cx, cy, cz),
            size_w=sw,
            size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect,
            mat_idx=0,
            corner_cut=ccut,
        )

    def add_oriented_core_card(cx, cy, cz, sw, sh, yaw_deg, tilt_up_deg, roll_deg, uv_rect, ccut=0.33):
        """Place a dense interior crossed/angled feathery leaf card at explicit azimuth to eliminate center holes."""
        yr = math.radians(yaw_deg)
        tr = math.radians(tilt_up_deg)
        n_dir = Vector((math.cos(yr) * math.cos(tr), math.sin(tr), math.sin(yr) * math.cos(tr))).normalized()
        base_up = Vector((0.0, 1.0, 0.0))
        right0 = base_up.cross(n_dir).normalized()
        up0 = n_dir.cross(right0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (up0 * math.cos(rr) + right0 * math.sin(rr)).normalized()
        tku.bm_add_tight_leaf_card_g(
            bm_crown,
            center_g=(cx, cy, cz),
            size_w=sw,
            size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect,
            mat_idx=0,
            corner_cut=ccut,
        )

    # Tier 0: Dense Interior Core Crossed/Angled Foliage (5 overlapping lush cards through center — ZERO donut hole!)
    core_specs = [
        (-0.45, 4.65,  0.35, 5.20, 4.75,   8.0,  6.0,  10.0, UV_FOL_LEAF_A_TIGHT),
        ( 0.55, 5.35, -0.30, 5.10, 4.65,  68.0,  8.0, -12.0, UV_FOL_FROND_TR),
        (-0.70, 6.65, -0.20, 5.05, 4.65, 128.0, 10.0,  14.0, UV_FOL_LEAF_B_TIGHT),
        ( 0.35, 7.65,  0.25, 4.95, 4.60, 178.0, 12.0, -10.0, UV_FOL_FROND_TR),
        ( 0.05, 3.25,  0.10, 4.60, 3.85,  38.0,  4.0,   8.0, UV_FOL_LEAF_B_TIGHT),
    ]
    for sp in core_specs:
        add_oriented_core_card(*sp)

    # Tier 1: Soft Ground-Hugging Wild Brush Cushion seated flush at Y=-0.075m..+1.8m (6 irregular upright cards; NO bowl!)
    tier1_specs = [
        (-2.85, 1.02,  1.20, 3.40, 2.55,  22.0,  5.0,   6.0, UV_FOL_LEAF_A_TIGHT),
        (-0.85, 1.12,  1.85, 3.65, 2.70,  86.0,  4.0,  -8.0, UV_FOL_LEAF_B_TIGHT),
        ( 1.95, 0.98,  1.50, 3.45, 2.50, 148.0,  6.0,  10.0, UV_FOL_LEAF_A_TIGHT),
        ( 2.85, 1.08, -0.95, 3.50, 2.60, 208.0,  5.0,  -6.0, UV_FOL_LEAF_B_TIGHT),
        ( 0.35, 1.15, -1.95, 3.70, 2.75, 268.0,  4.0,   8.0, UV_FOL_LEAF_A_TIGHT),
        (-2.65, 1.04, -1.35, 3.45, 2.55, 326.0,  6.0,  -8.0, UV_FOL_LEAF_B_TIGHT),
    ]
    for sp in tier1_specs:
        add_oriented_core_card(*sp)

    # Tier 2: Asymmetric Mid-Canopy Arching Bamboo Plumes (9 cards draping down seamlessly into core & understory)
    tier2_specs = [
        (-5.15, 4.55,  0.40, 5.00, 4.45,  14.0,  5.0,  12.0, UV_FOL_FROND_TR),
        (-3.55, 5.25,  2.15, 4.85, 4.40, -16.0,  6.0, -12.0, UV_FOL_FROND_TR),
        (-0.95, 4.55,  2.55, 4.80, 4.35,  14.0,  4.0,  10.0, UV_FOL_LEAF_A_TIGHT),
        ( 2.15, 4.65,  2.35, 4.75, 4.30, -15.0,  5.0, -12.0, UV_FOL_FROND_TR),
        ( 4.65, 4.40,  1.20, 4.75, 4.25,  16.0,  5.0,  14.0, UV_FOL_FROND_TR),
        ( 4.95, 4.35, -1.15, 4.80, 4.30, -14.0,  5.0, -14.0, UV_FOL_FROND_TR),
        ( 2.95, 4.95, -2.45, 4.75, 4.30,  15.0,  6.0,  10.0, UV_FOL_LEAF_B_TIGHT),
        (-0.25, 5.10, -2.65, 4.90, 4.40, -16.0,  5.0, -12.0, UV_FOL_FROND_TR),
        (-3.75, 4.75, -1.95, 4.80, 4.35,  14.0,  5.0,  12.0, UV_FOL_LEAF_A_TIGHT),
    ]
    for sp in tier2_specs:
        add_bamboo_card(*sp)

    # Tier 3: Asymmetric Upper Sunlit Feathery Bamboo Plumes (7 cards: tall West-Center ~11.6m, stepped East ~9.8m)
    tier3_specs = [
        (-4.05, 7.65, -0.25, 5.05, 4.60,  14.0, 10.0,  14.0, UV_FOL_FROND_TR),
        (-2.15, 8.95,  1.45, 5.05, 4.65, -16.0, 11.0, -12.0, UV_FOL_FROND_TR),
        (-1.25, 9.45, -1.35, 5.10, 4.65,  14.0, 11.0,  10.0, UV_FOL_FROND_TR),
        (-0.35, 9.90,  0.15, 5.05, 4.65,  24.0,  9.0,  14.0, UV_FOL_FROND_TR),
        ( 1.95, 8.55,  1.35, 4.85, 4.45,  16.0, 10.0,  14.0, UV_FOL_FROND_TR),
        ( 3.65, 7.45, -0.45, 4.85, 4.40, -15.0, 10.0, -14.0, UV_FOL_FROND_TR),
        ( 1.65, 8.15, -1.65, 4.85, 4.45,  14.0, 11.0,  12.0, UV_FOL_LEAF_B_TIGHT),
    ]
    for sp in tier3_specs:
        add_bamboo_card(*sp)

    # Seat lowest understory card corners cleanly at Y=-0.075m (sunk slightly into DEM grass; inside [-0.08..0.04]!)
    for v in bm_crown.verts:
        if v.co.z < -0.075:
            v.co.z = -0.075

    crown_obj = bm_to_object("Forest_VN_Bamboo_Canopy", bm_crown, [m_fol], smooth=True)

    # 1. Bake 100% TOE3 Spherical / Radial Normals onto canopy leaf cards (Blender 5.3 native!)
    sph_stats = tku.apply_spherical_normals(
        crown_obj,
        center=None,
        blend=0.92,
        upward_bias=0.18,
    )

    # 2. Bake gentle grounded natural bamboo olive Vertex AO into COLOR_0 (min_luma ~0.66-0.70, blends with sunlit DEM grass!)
    crown_ao = bake_bamboo_base_ao(
        crown_obj,
        height_full_m=5.2,
        base_rgb=(0.68, 0.72, 0.61),
        top_rgb=(0.95, 0.97, 0.89),
        radial_core_darken=0.06,
    )

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_bamboo_grove.glb")
    res = tku.export_toe3_glb(
        [culm_obj, crown_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP,
        foliage_mats={"mat_bamboo_foliage_mask": 0.45},
    )

    # Apply Rev 6.2 Physical Albedo & Natural Softness baseColorFactor calibration (zero neon, <= 0.86 lin)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_bamboo_culm": [0.72, 0.78, 0.56, 1.0],
            "mat_bamboo_foliage_mask": [0.78, 0.82, 0.68, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["spherical_stats"] = sph_stats
    res["culm_ao"] = culm_ao
    res["crown_ao"] = crown_ao
    print(f"  [BAMBOO] sph={sph_stats} | culm_ao={culm_ao} | crown_ao={crown_ao}")
    return res


# ===========================================================================
# 2. kit_vn_corrugated_lot_fence.glb (16.0m L x 2.40m H x 0.28m D, <= 220 tris)
# ===========================================================================
def build_02_kit_vn_corrugated_lot_fence() -> dict:
    tku.clear_blender_scene()

    m_metal = tku.make_external_pbr_mat(
        "mat_lot_fence_metal",
        albedo_path="vn_km03_port_logistics_albedo.jpg",
        normal_path="vn_km03_port_logistics_normal.png",
        orm_path="vn_km03_port_logistics_orm.png",
        roughness=0.58,
        metallic=0.18,
        alpha_mask=False,
        double_sided=False,
        normal_strength=0.95,
    )
    m_concrete = tku.make_external_pbr_mat(
        "mat_lot_fence_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.90,
        metallic=0.0,
        alpha_mask=False,
        double_sided=False,
        normal_strength=0.85,
    )

    bm = bmesh.new()

    # Exact envelope: X in [-8.00..+8.00] (16.0m L), Y in [0.00..2.40] (2.40m H), Z in [-0.14..+0.14] (0.28m D)
    # 1. Continuous ground-seated concrete plinth curb (Y: 0.000..0.34, Z: -0.11..+0.11) — mat 1 (concrete)
    add_box_g(
        bm,
        (0.0, 0.17, 0.0),
        (16.00, 0.34, 0.22),
        UV_CONCRETE_PLINTH,
        mat_idx=1,
        uv_back=UV_CONCRETE_PLINTH,
        uv_side=UV_CONCRETE_PLINTH,
        uv_top=UV_CONCRETE_TOP,
        skip_bottom=True,
    )

    # 2. Five wider concrete footing blocks anchoring each rusty steel post (Y: 0.000..0.42, Z: -0.14..+0.14)
    post_xs = (-7.80, -3.90, 0.00, 3.90, 7.80)
    for px in post_xs:
        add_box_g(
            bm,
            (px, 0.21, 0.0),
            (0.40, 0.42, 0.28),
            UV_CONCRETE_PLINTH,
            mat_idx=1,
            uv_back=UV_CONCRETE_PLINTH,
            uv_side=UV_CONCRETE_PLINTH,
            uv_top=UV_CONCRETE_TOP,
            skip_bottom=True,
        )

    # 3. Five rusty steel H-posts rising from concrete footings to top rail (Y: 0.38..2.36, Z: -0.09..+0.05) — mat 0
    for px in post_xs:
        add_box_g(
            bm,
            (px, 1.37, -0.02),
            (0.11, 1.98, 0.14),
            UV_RUSTY_STEEL,
            mat_idx=0,
            uv_back=UV_RUSTY_STEEL,
            uv_side=UV_RUSTY_STEEL,
            skip_top=True,
            skip_bottom=True,
        )

    # 4. Four corrugated tin hoarding bays alternating dusty blue-grey & weathered galvanized zinc sheets
    #    Split horizontally at Y=0.84m so baked ground-splash dirt (0.0-0.8m) holds crisp vertical falloff!
    bay_specs = [
        (-7.745, -3.955,  0.006, UV_CORR_BLUE_GREY),
        (-3.845, -0.055, -0.006, UV_CORR_ZINC_ALT),
        ( 0.055,  3.845,  0.006, UV_CORR_BLUE_GREY),
        ( 3.955,  7.745, -0.006, UV_CORR_ZINC_DUSTY),
    ]
    y_bot, y_mid, y_top = 0.34, 0.84, 2.33
    t_sheet = 0.022
    for x0, x1, z_off, uv_sheet in bay_specs:
        zf = z_off + t_sheet
        zb = z_off - t_sheet
        u0, v0, u1, v1 = uv_sheet
        v_split = v0 + (v1 - v0) * ((y_mid - y_bot) / (y_top - y_bot))
        uv_lo = (u0, v0, u1, v_split)
        uv_hi = (u0, v_split, u1, v1)
        # Front face (+Z outward): lower splash band + upper sheet
        add_quad_g(bm, (x0, y_bot, zf), (x1, y_bot, zf), (x1, y_mid, zf), (x0, y_mid, zf), uv_lo, mat_idx=0)
        add_quad_g(bm, (x0, y_mid, zf), (x1, y_mid, zf), (x1, y_top, zf), (x0, y_top, zf), uv_hi, mat_idx=0)
        # Back face (-Z outward): lower splash band + upper sheet
        add_quad_g(bm, (x1, y_bot, zb), (x0, y_bot, zb), (x0, y_mid, zb), (x1, y_mid, zb), uv_lo, mat_idx=0)
        add_quad_g(bm, (x1, y_mid, zb), (x0, y_mid, zb), (x0, y_top, zb), (x1, y_top, zb), uv_hi, mat_idx=0)

    # 5. Full-length rusty steel top capping channel (Y: 2.32..2.40, Z: -0.055..+0.055)
    add_box_g(
        bm,
        (0.0, 2.36, 0.0),
        (16.00, 0.08, 0.11),
        UV_RUSTY_STEEL,
        mat_idx=0,
        uv_back=UV_RUSTY_STEEL,
        uv_side=UV_RUSTY_STEEL,
        uv_top=UV_RUSTY_STEEL,
        skip_bottom=True,
    )

    # 6. Rear horizontal rusty steel mid-height structural purlin rail (Y: 1.24..1.32, Z: -0.10..-0.025)
    add_box_g(
        bm,
        (0.0, 1.28, -0.0625),
        (15.60, 0.08, 0.075),
        UV_RUSTY_STEEL,
        mat_idx=0,
        uv_back=UV_RUSTY_STEEL,
        uv_top=UV_RUSTY_STEEL,
        uv_bottom=UV_RUSTY_STEEL,
        skip_front=True,
        skip_left=True,
        skip_right=True,
    )

    obj = bm_to_object("Kit_VN_CorrugatedLotFence", bm, [m_metal, m_concrete], smooth=False)

    # Rev 6.1 Beveled silhouettes + Face-Area Weighted Split Normals (Blender 5.3 native)
    bev_stats = tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.016,
        angle_limit_deg=35.0,
        min_edge_len_m=0.38,
        max_edge_count=12,
    )

    # Rev 6.1 BVH Raytraced Crevice AO + 0.0-0.8m Ground Foot Dirt (0.62 -> 1.00) in COLOR_0
    ao_stats = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.80,
        dirt_min=0.62,
        ao_samples=16,
        ao_dist_m=1.60,
        ao_strength=0.38,
        ground_dirt_tint=(0.95, 0.91, 0.84),
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_corrugated_lot_fence.glb")
    res = tku.export_toe3_glb(
        [obj],
        out_path,
        tex_uri_map=TEX_URI_MAP,
    )

    # Apply Rev 6.2 Physical Albedo & Natural Softness baseColorFactor calibration (sRGB <= 0.84, max lin <= 0.84)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_lot_fence_metal": [0.72, 0.75, 0.77, 1.0],
            "mat_lot_fence_concrete": [0.78, 0.76, 0.73, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel_stats"] = bev_stats
    res["ao_stats"] = ao_stats
    print(f"  [LOT_FENCE] bevel={bev_stats} | ao={ao_stats}")
    return res


# ===========================================================================
# RUNNER & CYCLES DAYLIGHT QA CONTACT SHEET
# Output strictly under _staging/world_vn_qa/v0210_rev62_belt23_qa.png!
# ===========================================================================
def build_all_2_rev62_glbs() -> list:
    print("=== BUILDING 2 v0.2.10 REV 6.2 BELT 2-3 GLBs (0 NEW TEXTURES) ===")
    results = [
        build_01_forest_vn_bamboo_grove(),
        build_02_kit_vn_corrugated_lot_fence(),
    ]
    tku.clear_blender_scene()
    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: 2/2 REV 6.2 BELT 2-3 GLBs | Total Tris={tot_tris} | Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):36s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:4.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:3d} | {r['bytes']/1024:4.1f} KB | "
            f"COLOR_0={r['color_0_luma']}"
        )
    return results


def render_qa_contact_sheet() -> str:
    """Import BOTH exported GLBs into a sunlit Vietnamese lot diorama & render 1280x720 Cycles QA PNG."""
    os.makedirs(QA_DIR, exist_ok=True)
    tku.clear_blender_scene()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("QA_Rev62_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.48, 0.69, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.72
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Raking warm tropical afternoon sun revealing corrugated normal ribs, concrete AO & spherical bamboo crown
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.6
    sun_d.angle = math.radians(1.6)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(46.0), math.radians(20.0), math.radians(-38.0))

    # Ground plane with natural dusty red-grey Vietnamese shoulder dirt/gravel tone
    bpy.ops.mesh.primitive_plane_add(size=240.0, location=(0.0, 0.0, -0.005))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_GroundDirt")
    gm.use_nodes = True
    bsdf_g = gm.node_tree.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.31, 0.30, 0.25, 1.0)
    bsdf_g.inputs["Roughness"].default_value = 0.93
    gnd.data.materials.append(gm)

    def import_glb(rel_path, loc_g=(0.0, 0.0, 0.0), rot_y_deg=0.0, scale=1.0):
        full = os.path.join(tku.WORLD_VN_DIR, *rel_path.split("/"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full)
        added = [o for o in bpy.data.objects if o not in before]
        loc_b = tku.g2b(*loc_g)
        for r in [o for o in added if o.parent is None]:
            r.rotation_mode = "XYZ"
            r.location = loc_b
            r.rotation_euler.z += math.radians(rot_y_deg)
            r.scale = Vector((scale, scale, scale))
        return added

    # 1. Foreground Left-Center: Front 3/4 view of kit_vn_corrugated_lot_fence.glb (full 16m span + footing detail)
    import_glb("buildings/kit_vn_corrugated_lot_fence.glb", (-4.8, 0.0, 5.2), rot_y_deg=12.0)
    # Second fence segment angled into lot depth showing back purlin & post framing
    import_glb("buildings/kit_vn_corrugated_lot_fence.glb", (-13.6, 0.0, -3.5), rot_y_deg=102.0)

    # 2. Right-Center Hero Showcase: Standalone full forest_vn_bamboo_grove.glb showing culms + feathery plumes
    import_glb("foliage/forest_vn_bamboo_grove.glb", (8.2, 0.0, 1.0), rot_y_deg=-15.0, scale=1.0)

    # 3. Mid-Back Belt-2 Diorama Context: Second bamboo grove peeking naturally behind the corrugated lot fence!
    import_glb("foliage/forest_vn_bamboo_grove.glb", (-6.8, 0.0, -3.2), rot_y_deg=142.0, scale=0.92)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 26.0
    cd.clip_end = 500.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(1.8, 4.0, 24.5)
    target = tku.g2b(1.0, 3.6, 1.2)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "v0210_rev62_belt23_qa.png")
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print(f"[QA RENDER] Saved {out_p}")
    tku.clear_blender_scene()
    return out_p


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheet()
        return
    build_all_2_rev62_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
