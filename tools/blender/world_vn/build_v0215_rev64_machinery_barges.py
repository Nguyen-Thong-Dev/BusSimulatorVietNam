#!/usr/bin/env python3
"""v0.2.15 (ADR-0008 Rev 6.4) Heavy Machinery, Port Cranes, Compound Yards & Dong Nai River Barges Builder.

Rebuilds ALL 12 blocky machinery, port crane, compound yard & river barge GLBs in assets/world_vn/
into crisp, detailed, realistic Hybrid/Procedural Blender 5.3 meshes with:
  - Dedicated glossy painted steel, hydraulic chrome, dark sky-reflective glass, matte rubber,
    and contoured marine steel hull PBR materials (ZERO building/concrete/wall atlases on any
    crane, excavator, roller, forklift, reach stacker, display truck, or barge hull/wheelhouse!).
  - Clean Rev 6.4 architectural materials (normalTexture.scale <= 0.38, metric subdivided panels)
    strictly restricted to the yard pads/sheds/warehouses/signs inside the 4 compound yards.
  - Smooth Face-Area Weighted Split Normals (Blender 5.3 native mesh.normals_split_custom_set)
    + BVH Baked Vertex AO & ground/waterline grime in COLOR_0.
  - Exact dimensional & axis-orientation preservation (ground_y = 0.000m, W x H x D within +/-10%).
  - Two 1920x1080 Cycles sunlit QA contact sheets rendered into gitignored _staging/world_vn_qa/.

Run strictly via Blender 5.3 CLI headless (never calls bpy.ops.wm.read_factory_settings()):
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_v0215_rev64_machinery_barges.py
"""

import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

REPO_ROOT = tku.REPO_ROOT
WORLD_VN_DIR = tku.WORLD_VN_DIR
PROPS_DIR = os.path.join(WORLD_VN_DIR, "props")
HEROES_DIR = os.path.join(WORLD_VN_DIR, "heroes")
LANDMARKS_DIR = os.path.join(WORLD_VN_DIR, "landmarks")
BUILDINGS_DIR = os.path.join(WORLD_VN_DIR, "buildings")
QA_DIR = tku.QA_DIR

g2b = tku.g2b

# Original reference bounding envelopes & target poly ranges
ASSET_SPECS = {
    "props/prop_vn_reach_stacker_port.glb":       {"min_tris": 1800, "max_tris": 3400, "orig_tris": 232, "orig_dims": (4.18, 7.53, 11.47)},
    "props/prop_vn_tower_crane.glb":              {"min_tris": 1800, "max_tris": 3400, "orig_tris": 250, "orig_dims": (26.00, 38.03, 3.07)},
    "heroes/hero_port_jib_crane_yellow.glb":      {"min_tris": 1900, "max_tris": 3500, "orig_tris": 302, "orig_dims": (10.98, 34.59, 18.35)},
    "landmarks/hero_port_jib_crane_pair.glb":     {"min_tris": 2600, "max_tris": 3750, "orig_tris": 284, "orig_dims": (13.75, 34.60, 18.20)},
    "heroes/hero_rtg_gantry_crane_orange.glb":    {"min_tris": 2000, "max_tris": 3600, "orig_tris": 420, "orig_dims": (18.50, 22.00, 10.80)},
    "buildings/kit_vn_excavator_yard_orange.glb": {"min_tris": 3600, "max_tris": 6800, "orig_tris": 488, "orig_dims": (22.04, 7.17, 14.82)},
    "buildings/kit_vn_excavator_yard_teal.glb":   {"min_tris": 3800, "max_tris": 6900, "orig_tris": 708, "orig_dims": (24.00, 6.93, 15.80)},
    "buildings/kit_vn_truck_showroom_lot.glb":    {"min_tris": 3800, "max_tris": 7200, "orig_tris": 610, "orig_dims": (26.00, 6.45, 15.80)},
    "buildings/kit_vn_warehouse_rusty_crane.glb": {"min_tris": 3200, "max_tris": 6800, "orig_tris": 538, "orig_dims": (24.00, 13.73, 16.02)},
    "landmarks/hero_river_barge_cargo.glb":       {"min_tris": 1400, "max_tris": 2600, "orig_tris": 214, "orig_dims": (38.00, 8.50, 11.40)},
    "heroes/hero_river_crane_barge.glb":          {"min_tris": 1900, "max_tris": 3500, "orig_tris": 350, "orig_dims": (11.84, 16.01, 36.00)},
    "heroes/hero_river_tug_barge.glb":            {"min_tris": 2000, "max_tris": 3500, "orig_tris": 312, "orig_dims": (10.90, 7.80, 38.22)},
}

# Material names that must stay clean white in COLOR_0 (matching SectorAssetBatcher VCOL_SKIP_MAT_KEYWORDS)
PRESERVE_WHITE_MATS = {
    "mat_mach_glass",
    "mat_mach_chrome_hydraulic",
    "mat_mach_rubber",
    "mat_veh_lights",
    "mat_veh_taillights",
    "mat_veh_plate_vn",
    "mat_yard_signs",
}

# Existing external UV regions (Blender UV space: V=0 bottom, V=1 top) strictly for yard architecture
UV_MAT_PLASTER = (0.02, 0.52, 0.48, 0.98)
UV_MAT_CONCRETE = (0.52, 0.27, 0.98, 0.48)
UV_MAT_ZINC_CORR = (0.27, 0.02, 0.48, 0.48)
UV_MAT_BLUE_CORR = (0.52, 0.02, 0.98, 0.23)
UV_MAT_GREEN_CORR = (0.02, 0.02, 0.23, 0.48)

UV_IND_WAREHOUSE = (0.26, 0.02, 0.48, 0.48)
UV_IND_SILVER = (0.08, 0.56, 0.48, 0.78)
UV_IND_WHITE_ALU = (0.52, 0.52, 0.98, 0.98)

UV_S2_DONG_NAM = (0.504, 0.629, 0.996, 0.746)
UV_S2_VINH_HUNG = (0.504, 0.504, 0.996, 0.621)
UV_S2_CHO_THUE = (0.504, 0.191, 0.746, 0.371)


# ===========================================================================
# 1. DEDICATED MACHINERY, AUTOMOTIVE, MARINE & CLEAN YARD PBR MATERIALS
# ===========================================================================

def make_solid_mat(
    name: str,
    color_lin,
    roughness: float,
    metallic: float,
    emissive=None,
    emission_strength: float = 0.0,
    specular: float = 0.52,
):
    """Create clean procedural PBR Principled BSDF material (ZERO wall normal maps!)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = (
        float(color_lin[0]), float(color_lin[1]), float(color_lin[2]), 1.0
    )
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = float(specular)
    if emissive is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (
            float(emissive[0]), float(emissive[1]), float(emissive[2]), 1.0
        )
        bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    mat.use_backface_culling = True
    return mat


def get_machinery_palette():
    """Return dict of dedicated clean PBR materials (calibrated physical linear albedo <= 0.70)."""
    return {
        # Glossy industrial & commercial enamels (roughness 0.28..0.36, metallic 0.26..0.40)
        "paint_yellow":  make_solid_mat("mat_mach_paint_yellow",  (0.64, 0.43, 0.03), 0.30, 0.32),
        "paint_orange":  make_solid_mat("mat_mach_paint_orange",  (0.64, 0.18, 0.02), 0.30, 0.34),
        "paint_teal":    make_solid_mat("mat_mach_paint_teal",    (0.03, 0.34, 0.36), 0.31, 0.34),
        "paint_red":     make_solid_mat("mat_mach_paint_red",     (0.50, 0.045, 0.035), 0.28, 0.36),
        "paint_blue":    make_solid_mat("mat_mach_paint_blue",    (0.04, 0.16, 0.46), 0.28, 0.36),
        "paint_emerald": make_solid_mat("mat_mach_paint_emerald", (0.04, 0.27, 0.13), 0.30, 0.30),
        "paint_white":   make_solid_mat("mat_mach_paint_white",   (0.58, 0.57, 0.54), 0.32, 0.26),
        "paint_green_fence": make_solid_mat("mat_mach_paint_green_fence", (0.24, 0.42, 0.30), 0.44, 0.28),
        "paint_blue_fence":  make_solid_mat("mat_mach_paint_blue_fence",  (0.05, 0.17, 0.40), 0.44, 0.30),
        # Structural steel, chrome hydraulics, glass, rubber, lights, plates
        "steel_dark":    make_solid_mat("mat_mach_steel_dark",    (0.042, 0.047, 0.054), 0.44, 0.68),
        "steel_grey":    make_solid_mat("mat_mach_steel_grey",    (0.24, 0.26, 0.29), 0.40, 0.74),
        "chrome":        make_solid_mat("mat_mach_chrome_hydraulic", (0.66, 0.68, 0.70), 0.12, 0.94, specular=0.85),
        "glass":         make_solid_mat("mat_mach_glass",         (0.014, 0.032, 0.048), 0.07, 0.22, specular=0.88),
        "rubber":        make_solid_mat("mat_mach_rubber",        (0.022, 0.024, 0.027), 0.86, 0.00, specular=0.22),
        "warning":       make_solid_mat("mat_mach_paint_yellow",  (0.64, 0.43, 0.03), 0.30, 0.32),
        "lights":        make_solid_mat("mat_veh_lights",         (0.64, 0.60, 0.50), 0.14, 0.05, (0.95, 0.88, 0.66), 1.35),
        "taillights":    make_solid_mat("mat_veh_taillights",     (0.46, 0.04, 0.03), 0.18, 0.05, (0.85, 0.08, 0.05), 0.95),
        "plate_vn":      make_solid_mat("mat_veh_plate_vn",       (0.62, 0.50, 0.08), 0.34, 0.18),
        "concrete_ballast": make_solid_mat("mat_mach_concrete_ballast", (0.30, 0.29, 0.27), 0.86, 0.00, specular=0.20),
        "wood_pallet":   make_solid_mat("mat_mach_wood_pallet",   (0.28, 0.18, 0.08), 0.82, 0.00, specular=0.20),
        # Marine vessel PBR materials (clean painted marine steel, ZERO concrete wall normals!)
        "hull_blue":     make_solid_mat("mat_marine_hull_blue",     (0.025, 0.078, 0.168), 0.42, 0.38),
        "hull_rust_red": make_solid_mat("mat_marine_hull_rust_red", (0.22, 0.046, 0.032), 0.50, 0.28),
        "deck_grey":     make_solid_mat("mat_marine_deck_grey",     (0.12, 0.14, 0.16), 0.52, 0.40),
        "wh_white":      make_solid_mat("mat_marine_wheelhouse_white", (0.55, 0.55, 0.53), 0.36, 0.22),
        "wh_teal":       make_solid_mat("mat_marine_wheelhouse_teal",  (0.028, 0.24, 0.27), 0.36, 0.26),
        "cargo_sand":    make_solid_mat("mat_marine_cargo_sand",    (0.26, 0.18, 0.10), 0.88, 0.00, specular=0.16),
        "cont_rust":     make_solid_mat("mat_marine_container_rust",  (0.32, 0.075, 0.042), 0.40, 0.44),
        "cont_navy":     make_solid_mat("mat_marine_container_navy",  (0.04, 0.11, 0.24), 0.40, 0.44),
    }


def make_yard_arch_mats():
    """Architectural PBR materials strictly for yard pads, sheds, warehouses & signs (normal_scale <= 0.36)."""
    m_roof = tku.make_external_pbr_mat(
        "mat_yard_roof_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        normal_strength=0.34,
    )
    m_ind = tku.make_external_pbr_mat(
        "mat_yard_industrial",
        albedo_path="vn_km02_industrial_albedo.jpg",
        normal_path="vn_km02_industrial_normal.png",
        orm_path="vn_km02_industrial_orm.png",
        normal_strength=0.36,
    )
    m_signs = tku.make_external_pbr_mat(
        "mat_yard_signs",
        albedo_path="vn_km02_signs_props_albedo.jpg",
        normal_path=None,
        orm_path=None,
        roughness=0.40,
        metallic=0.14,
    )
    return {"yard_roof": m_roof, "yard_ind": m_ind, "yard_signs": m_signs}


class MatRegistry:
    """Tracks only materials actually used by a given GLB to keep draw calls minimal & clean."""

    def __init__(self, palette: dict):
        self.palette = palette
        self.mats = []
        self.idx_map = {}

    def idx(self, key: str) -> int:
        mat = self.palette[key]
        mname = mat.name
        if mname not in self.idx_map:
            self.idx_map[mname] = len(self.mats)
            self.mats.append(mat)
        return self.idx_map[mname]


# ===========================================================================
# 2. RIGOROUS GODOT-SPACE 3D GEOMETRY TOOLKIT (det(g2b) == +1, CCW outward)
# ===========================================================================

def _xf_pt(pt_g, rot_y_deg: float = 0.0, origin_g=(0.0, 0.0, 0.0)):
    """Rotate a local Godot point around +Y by rot_y_deg and translate by origin_g."""
    x, y, z = float(pt_g[0]), float(pt_g[1]), float(pt_g[2])
    if abs(rot_y_deg) > 1e-6:
        rad = math.radians(rot_y_deg)
        c, s = math.cos(rad), math.sin(rad)
        rx = x * c + z * s
        rz = -x * s + z * c
        x, z = rx, rz
    return (x + origin_g[0], y + origin_g[1], z + origin_g[2])


def _make_face(bm, verts, mat_idx: int, uvs=None):
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    if uvs is not None:
        for lp, uv in zip(f.loops, uvs):
            lp[uv_layer].uv = uv
    else:
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.5)
    return f


def add_quad_g(bm, p0, p1, p2, p3, mat_idx: int, uv_rect=(0.0, 0.0, 1.0, 1.0), rot_y_deg=0.0, origin=(0.0, 0.0, 0.0)):
    pts = [_xf_pt(p, rot_y_deg, origin) for p in (p0, p1, p2, p3)]
    vs = [bm.verts.new(g2b(*p)) for p in pts]
    u0, v0, u1, v1 = uv_rect
    return _make_face(bm, vs, mat_idx, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))


def add_subdivided_quad_g(bm, p_bl, p_br, p_tr, p_tl, mat_idx: int, uv_rect=(0.0, 0.0, 1.0, 1.0), nx=1, ny=1, rot_y_deg=0.0, origin=(0.0, 0.0, 0.0)):
    """Emit nx x ny clean tiled quads so large architectural walls never stretch UV textures."""
    v_bl = Vector(p_bl)
    v_br = Vector(p_br)
    v_tr = Vector(p_tr)
    v_tl = Vector(p_tl)
    for iy in range(ny):
        ty0, ty1 = iy / float(ny), (iy + 1) / float(ny)
        for ix in range(nx):
            tx0, tx1 = ix / float(nx), (ix + 1) / float(nx)
            def bilerp(tx, ty):
                b = v_bl.lerp(v_br, tx)
                t = v_tl.lerp(v_tr, tx)
                return b.lerp(t, ty)
            add_quad_g(
                bm,
                bilerp(tx0, ty0), bilerp(tx1, ty0), bilerp(tx1, ty1), bilerp(tx0, ty1),
                mat_idx, uv_rect, rot_y_deg, origin,
            )


def add_box(
    bm,
    center,
    size,
    mat_idx: int,
    uv_rect=(0.0, 0.0, 1.0, 1.0),
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
    bevel: float = 0.0,
    skip_bottom: bool = False,
    local_euler_deg=(0.0, 0.0, 0.0),
):
    """Add an oriented box (optionally 1-segment beveled) in Godot space."""
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5

    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    for v in tmp.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel > 1e-4:
        b_clamped = min(float(bevel), min(hx, hy, hz) * 0.42)
        bmesh.ops.bevel(
            tmp,
            geom=list(tmp.edges),
            offset=b_clamped,
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        ngons = [f for f in tmp.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(tmp, faces=ngons)

    # Local Euler rotation in Godot space (X, Y, Z) -> translate to center -> assembly rot_y + origin -> g2b
    rx, ry, rz = [math.radians(a) for a in local_euler_deg]
    mat_loc = Euler((rx, ry, rz), "XYZ").to_matrix()
    u0, v0, u1, v1 = uv_rect
    uv_layer = bm.loops.layers.uv.verify()

    vmap = {}
    for v in tmp.verts:
        p_loc = mat_loc @ v.co + Vector((cx, cy, cz))
        p_g = _xf_pt((p_loc.x, p_loc.y, p_loc.z), rot_y_deg, origin)
        vmap[v.index] = bm.verts.new(g2b(*p_g))

    for f in tmp.faces:
        if skip_bottom and bevel <= 1e-4 and f.normal.y < -0.95:
            continue
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = mat_idx
        if len(f.verts) == 4:
            for lp, uv in zip(nf.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
        else:
            for lp in nf.loops:
                lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))
    tmp.free()


def add_prism_y(
    bm,
    poly_xz,
    y0: float,
    y1: float,
    mat_idx: int,
    top_scale: float = 1.0,
    top_shift=(0.0, 0.0),
    cap_bot: bool = True,
    cap_top: bool = True,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
    uv_rect=(0.0, 0.0, 1.0, 1.0),
):
    """Extrude/taper a 2D polygon in Godot XZ from y0 to y1 with guaranteed outward normals."""
    n = len(poly_xz)
    assert n >= 3
    # Signed area in XZ; for outward normals when going i->i+1 around bottom -> top,
    # cross(p[i+1]-p[i], +Y) points outward if polygon is CW in (X,Z) (CCW when viewed from +Y)!
    # Let's check: (+1,0,0) -> (0,0,-1) -> (-1,0,0) -> (0,0,+1):
    # edge (1,0,0)->(0,0,-1) = (-1,0,-1); cross((-1,0,-1), (0,1,0)) = (1,0,-1) outward!
    # Signed area sum(x0*z1 - x1*z0) for that square is -2 (< 0). So enforce signed_area < 0!
    area2 = sum(poly_xz[i][0] * poly_xz[(i + 1) % n][1] - poly_xz[(i + 1) % n][0] * poly_xz[i][1] for i in range(n))
    pts = list(poly_xz) if area2 < 0.0 else list(reversed(poly_xz))
    cx = sum(p[0] for p in pts) / n
    cz = sum(p[1] for p in pts) / n

    bot_v = []
    top_v = []
    for x, z in pts:
        pb = _xf_pt((x, y0, z), rot_y_deg, origin)
        tx = cx + (x - cx) * top_scale + top_shift[0]
        tz = cz + (z - cz) * top_scale + top_shift[1]
        pt = _xf_pt((tx, y1, tz), rot_y_deg, origin)
        bot_v.append(bm.verts.new(g2b(*pb)))
        top_v.append(bm.verts.new(g2b(*pt)))

    u0, v0, u1, v1 = uv_rect
    for i in range(n):
        j = (i + 1) % n
        _make_face(bm, (bot_v[i], bot_v[j], top_v[j], top_v[i]), mat_idx, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
    if cap_top:
        # Fan/triangulate top cap facing +Y (CCW viewed from +Y = order 0, 1, 2, ...)
        for i in range(1, n - 1):
            _make_face(bm, (top_v[0], top_v[i], top_v[i + 1]), mat_idx)
    if cap_bot:
        for i in range(1, n - 1):
            _make_face(bm, (bot_v[0], bot_v[i + 1], bot_v[i]), mat_idx)


def add_profile_extrude_x(
    bm,
    poly_zy,
    x0: float,
    x1: float,
    mat_idx: int,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
    cap_sides: bool = True,
):
    """Extrude a 2D side-profile polygon in Godot (Z, Y) along X from x0 to x1 (great for truck cabs, booms, hoods!)."""
    n = len(poly_zy)
    assert n >= 3
    # Viewed from +X, right=+Z? Actually (+Z) x (+Y) = (-X), so (+Y) x (+Z) = (+X).
    # In (z, y) plane, if area2 = sum(z0*y1 - z1*y0) < 0, then order is CCW when viewed from +X!
    area2 = sum(poly_zy[i][0] * poly_zy[(i + 1) % n][1] - poly_zy[(i + 1) % n][0] * poly_zy[i][1] for i in range(n))
    pts = list(poly_zy) if area2 < 0.0 else list(reversed(poly_zy))

    v_l = [bm.verts.new(g2b(*_xf_pt((x0, y, z), rot_y_deg, origin))) for z, y in pts]
    v_r = [bm.verts.new(g2b(*_xf_pt((x1, y, z), rot_y_deg, origin))) for z, y in pts]
    for i in range(n):
        j = (i + 1) % n
        # Outward normal around perimeter: v_r[i] -> v_r[j] -> v_l[j] -> v_l[i]
        # Let's check: top edge (+Z->-Z at +Y): v_r[i]=(x1,1,1), v_r[j]=(x1,1,-1), v_l[j]=(x0,1,-1):
        # e1 = (0,0,-2), e2 = (-1,0,-2) -> e1 x e2 = (0, +2, 0) = +Y outward! Exact!
        _make_face(bm, (v_r[i], v_r[j], v_l[j], v_l[i]), mat_idx)
    if cap_sides:
        # +X face (outward +X): order v_r[0], v_r[i], v_r[i+1] -> check: (1,0)->(0,1)->(-1,0) -> e1=(0,1,-1), e2=(0,0,-2) -> (+2,0,0) = +X!
        # Wait: let's check directly with dot product!
        p0 = v_r[0].co
        p1 = v_r[1].co
        p2 = v_r[2].co
        nx_dir = g2b(*_xf_pt((1.0, 0.0, 0.0), rot_y_deg, (0, 0, 0)))
        flip_r = (p1 - p0).cross(p2 - p0).dot(nx_dir) < 0.0
        for i in range(1, n - 1):
            if flip_r:
                _make_face(bm, (v_r[0], v_r[i + 1], v_r[i]), mat_idx)
                _make_face(bm, (v_l[0], v_l[i], v_l[i + 1]), mat_idx)
            else:
                _make_face(bm, (v_r[0], v_r[i], v_r[i + 1]), mat_idx)
                _make_face(bm, (v_l[0], v_l[i + 1], v_l[i]), mat_idx)


def add_cyl(
    bm,
    center,
    r0: float,
    r1: float,
    length: float,
    axis: str = "Y",
    segs: int = 16,
    mat_idx: int = 0,
    cap0: bool = True,
    cap1: bool = True,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Add a smooth tapered cylinder/cone along Godot X, Y, or Z with guaranteed outward normals."""
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    hl = float(length) * 0.5
    ring0 = []
    ring1 = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        if axis == "Y":
            p0 = (cx + r0 * ca, cy - hl, cz - r0 * sa)
            p1 = (cx + r1 * ca, cy + hl, cz - r1 * sa)
        elif axis == "X":
            p0 = (cx - hl, cy + r0 * ca, cz + r0 * sa)
            p1 = (cx + hl, cy + r1 * ca, cz + r1 * sa)
        else:  # "Z"
            p0 = (cx + r0 * ca, cy + r0 * sa, cz - hl)
            p1 = (cx + r1 * ca, cy + r1 * sa, cz + hl)
        ring0.append(bm.verts.new(g2b(*_xf_pt(p0, rot_y_deg, origin))))
        ring1.append(bm.verts.new(g2b(*_xf_pt(p1, rot_y_deg, origin))))

    # Check outward normal on first quad
    c_b = g2b(*_xf_pt((cx, cy, cz), rot_y_deg, origin))
    q_n = (ring0[1].co - ring0[0].co).cross(ring1[0].co - ring0[0].co)
    q_c = (ring0[0].co + ring0[1].co + ring1[0].co + ring1[1].co) * 0.25
    flip_side = q_n.dot(q_c - c_b) < 0.0

    for i in range(segs):
        j = (i + 1) % segs
        if flip_side:
            _make_face(bm, (ring0[j], ring0[i], ring1[i], ring1[j]), mat_idx)
        else:
            _make_face(bm, (ring0[i], ring0[j], ring1[j], ring1[i]), mat_idx)

    if cap0 and r0 > 1e-4:
        p_c0 = (cx, cy - hl, cz) if axis == "Y" else ((cx - hl, cy, cz) if axis == "X" else (cx, cy, cz - hl))
        vc0 = bm.verts.new(g2b(*_xf_pt(p_c0, rot_y_deg, origin)))
        out0 = vc0.co - c_b
        flip0 = (ring0[0].co - vc0.co).cross(ring0[1].co - vc0.co).dot(out0) < 0.0
        for i in range(segs):
            j = (i + 1) % segs
            _make_face(bm, (vc0, ring0[j], ring0[i]) if flip0 else (vc0, ring0[i], ring0[j]), mat_idx)

    if cap1 and r1 > 1e-4:
        p_c1 = (cx, cy + hl, cz) if axis == "Y" else ((cx + hl, cy, cz) if axis == "X" else (cx, cy, cz + hl))
        vc1 = bm.verts.new(g2b(*_xf_pt(p_c1, rot_y_deg, origin)))
        out1 = vc1.co - c_b
        flip1 = (ring1[0].co - vc1.co).cross(ring1[1].co - vc1.co).dot(out1) < 0.0
        for i in range(segs):
            j = (i + 1) % segs
            _make_face(bm, (vc1, ring1[j], ring1[i]) if flip1 else (vc1, ring1[i], ring1[j]), mat_idx)


def add_strut(
    bm,
    p0_g,
    p1_g,
    radius: float,
    mat_idx: int,
    sides: int = 4,
    cap: bool = False,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Add a 3D tubular/square structural truss strut between two Godot points."""
    a = g2b(*_xf_pt(p0_g, rot_y_deg, origin))
    b = g2b(*_xf_pt(p1_g, rot_y_deg, origin))
    vec = b - a
    if vec.length < 1e-4:
        return
    tan = vec.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    u = tan.cross(up).normalized()
    v = tan.cross(u).normalized()

    ang_off = math.pi * 0.25 if sides == 4 else 0.0
    r0 = []
    r1 = []
    for i in range(sides):
        ang = ang_off + 2.0 * math.pi * i / sides
        off = (u * math.cos(ang) + v * math.sin(ang)) * float(radius)
        r0.append(bm.verts.new(a + off))
        r1.append(bm.verts.new(b + off))

    mid = (a + b) * 0.5
    q_n = (r0[1].co - r0[0].co).cross(r1[0].co - r0[0].co)
    q_c = (r0[0].co + r0[1].co + r1[0].co + r1[1].co) * 0.25
    flip = q_n.dot(q_c - mid) < 0.0
    for i in range(sides):
        j = (i + 1) % sides
        _make_face(bm, (r0[j], r0[i], r1[i], r1[j]) if flip else (r0[i], r0[j], r1[j], r1[i]), mat_idx)
    if cap:
        # End caps
        for ring, end_dir in ((r0, -tan), (r1, tan)):
            f_flip = (ring[1].co - ring[0].co).cross(ring[2].co - ring[0].co).dot(end_dir) < 0.0
            for i in range(1, sides - 1):
                _make_face(bm, (ring[0], ring[i + 1], ring[i]) if f_flip else (ring[0], ring[i], ring[i + 1]), mat_idx)


def add_torus(
    bm,
    center,
    major_r: float,
    minor_r: float,
    axis: str = "X",
    maj_segs: int = 12,
    min_segs: int = 6,
    mat_idx: int = 0,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Add a clean 3D torus (ideal for rounded rubber tire fenders & marine life rings!)."""
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    rings = []
    for i in range(maj_segs):
        theta = 2.0 * math.pi * i / maj_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(min_segs):
            phi = 2.0 * math.pi * j / min_segs
            cp, sp = math.cos(phi), math.sin(phi)
            rr = major_r + minor_r * cp
            ax_off = minor_r * sp
            if axis == "X":
                p = (cx + ax_off, cy + rr * ct, cz + rr * st)
            elif axis == "Z":
                p = (cx + rr * ct, cy + rr * st, cz + ax_off)
            else:  # Y
                p = (cx + rr * ct, cy + ax_off, cz + rr * st)
            ring.append(bm.verts.new(g2b(*_xf_pt(p, rot_y_deg, origin))))
        rings.append(ring)

    # Check winding on patch (0,0) relative to major ring point
    m0 = g2b(*_xf_pt(
        (cx, cy + major_r, cz) if axis == "X" else ((cx + major_r, cy, cz) if axis == "Z" else (cx + major_r, cy, cz)),
        rot_y_deg, origin
    ))
    v00, v10, v11, v01 = rings[0][0], rings[1][0], rings[1][1], rings[0][1]
    qn = (v10.co - v00.co).cross(v01.co - v00.co)
    qc = (v00.co + v10.co + v11.co + v01.co) * 0.25
    flip = qn.dot(qc - m0) < 0.0

    for i in range(maj_segs):
        ni = (i + 1) % maj_segs
        for j in range(min_segs):
            nj = (j + 1) % min_segs
            if flip:
                _make_face(bm, (rings[i][j], rings[i][nj], rings[ni][nj], rings[ni][j]), mat_idx)
            else:
                _make_face(bm, (rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]), mat_idx)


def add_wheel_detailed(
    bm,
    center,
    radius: float,
    width: float,
    mat_rubber: int,
    mat_rim: int,
    mat_hub: int,
    segs: int = 14,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Build a smooth, beveled rubber tire with recessed steel wheel rim & protruding hubcap (axis = X)."""
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    r = float(radius)
    hw = float(width) * 0.5
    r_sh = r * 0.91
    r_rim = r * 0.48
    r_hub = r * 0.22

    # Profile stations along local X (from -hw to +hw): 6-ring crisp beveled tire + recessed rim dish!
    stations = [
        (-hw * 0.62, r_rim, mat_rubber),
        (-hw,        r_sh,  mat_rubber),
        (-hw * 0.80, r,     mat_rubber),
        (hw * 0.80,  r,     mat_rubber),
        (hw,         r_sh,  mat_rubber),
        (hw * 0.62,  r_rim, mat_rubber),
    ]
    rings = []
    for lx, lr, _ in stations:
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            p = (cx + lx, cy + lr * math.cos(ang), cz + lr * math.sin(ang))
            ring.append(bm.verts.new(g2b(*_xf_pt(p, rot_y_deg, origin))))
        rings.append(ring)

    c_b = g2b(*_xf_pt((cx, cy, cz), rot_y_deg, origin))
    # Verify outward radial direction on tread segment (index 2 -> 3)
    q_n = (rings[2][1].co - rings[2][0].co).cross(rings[3][0].co - rings[2][0].co)
    q_c = (rings[2][0].co + rings[2][1].co + rings[3][0].co + rings[3][1].co) * 0.25
    flip = q_n.dot(q_c - c_b) < 0.0

    for si in range(len(stations) - 1):
        m_i = mat_rubber
        for i in range(segs):
            j = (i + 1) % segs
            if flip:
                _make_face(bm, (rings[si][j], rings[si][i], rings[si + 1][i], rings[si + 1][j]), m_i)
            else:
                _make_face(bm, (rings[si][i], rings[si][j], rings[si + 1][j], rings[si + 1][i]), m_i)

    # Cap both recessed rim faces
    for end_idx, lx_cap in ((0, -hw * 0.62), (-1, hw * 0.62)):
        vc = bm.verts.new(g2b(*_xf_pt((cx + lx_cap, cy, cz), rot_y_deg, origin)))
        out_d = vc.co - c_b
        r_e = rings[end_idx]
        fl = (r_e[0].co - vc.co).cross(r_e[1].co - vc.co).dot(out_d) < 0.0
        for i in range(segs):
            j = (i + 1) % segs
            _make_face(bm, (vc, r_e[j], r_e[i]) if fl else (vc, r_e[i], r_e[j]), mat_rim)

    # Protruding planetary hub boss on outward side (+X if cx >= 0 else -X)
    hsgn = 1.0 if cx >= 0.0 else -1.0
    add_cyl(bm, (cx + hsgn * hw * 0.72, cy, cz), r_hub, r_hub * 0.85, hw * 0.34, axis="X", segs=8, mat_idx=mat_hub, rot_y_deg=rot_y_deg, origin=origin)


def add_hydraulic_cylinder(
    bm,
    p0_g,
    p1_g,
    barrel_r: float,
    rod_r: float,
    mat_barrel: int,
    mat_chrome: int,
    mat_pin: int,
    barrel_frac: float = 0.56,
    sides: int = 8,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Build a realistic 2-stage hydraulic cylinder (painted barrel + seal gland + gleaming chrome piston rod + pins)."""
    v0 = Vector(p0_g)
    v1 = Vector(p1_g)
    vm = v0.lerp(v1, barrel_frac)
    vg = v0.lerp(v1, min(0.95, barrel_frac + 0.04))
    add_strut(bm, v0, vm, barrel_r, mat_barrel, sides=sides, cap=True, rot_y_deg=rot_y_deg, origin=origin)
    add_strut(bm, vm, vg, barrel_r * 1.16, mat_pin, sides=sides, cap=True, rot_y_deg=rot_y_deg, origin=origin)
    add_strut(bm, vg, v1, rod_r, mat_chrome, sides=sides, cap=True, rot_y_deg=rot_y_deg, origin=origin)
    # Clevis pin eyes at both ends
    add_cyl(bm, v0, barrel_r * 1.05, barrel_r * 1.05, barrel_r * 2.4, axis="X", segs=6, mat_idx=mat_pin, rot_y_deg=rot_y_deg, origin=origin)
    add_cyl(bm, v1, rod_r * 1.45, rod_r * 1.45, barrel_r * 2.0, axis="X", segs=6, mat_idx=mat_pin, rot_y_deg=rot_y_deg, origin=origin)


def add_lattice_boom(
    bm,
    p0_g,
    p1_g,
    w0: float,
    h0: float,
    w1: float,
    h1: float,
    bays: int,
    mat_chord: int,
    mat_lace: int,
    chord_r: float = 0.13,
    lace_r: float = 0.068,
    four_chord: bool = True,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Build a true 3D open-lattice truss boom (3-chord or 4-chord) with full alternating diagonal lacing."""
    v0 = Vector(p0_g)
    v1 = Vector(p1_g)
    tan = (v1 - v0).normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(tan.y) < 0.92 else Vector((0.0, 0.0, 1.0))
    right = ref.cross(tan).normalized()
    up = tan.cross(right).normalized()

    if four_chord:
        base_offs = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
    else:
        base_offs = [(-0.5, -0.45), (0.5, -0.45), (0.0, 0.65)]
    nc = len(base_offs)

    def corner(t: float, ci: int) -> Vector:
        w = w0 * (1.0 - t) + w1 * t
        h = h0 * (1.0 - t) + h1 * t
        ox, oy = base_offs[ci]
        return v0.lerp(v1, t) + right * (ox * w) + up * (oy * h)

    # Main longitudinal chords
    for ci in range(nc):
        add_strut(bm, corner(0.0, ci), corner(1.0, ci), chord_r, mat_chord, sides=4, cap=True, rot_y_deg=rot_y_deg, origin=origin)

    # Crisp diagonal Warren lacing + bay collar rungs on every face
    for bi in range(bays):
        t0 = bi / float(bays)
        t1 = (bi + 1) / float(bays)
        for ci in range(nc):
            cn = (ci + 1) % nc
            if bi % 2 == 0:
                add_strut(bm, corner(t0, ci), corner(t1, cn), lace_r, mat_lace, sides=4, rot_y_deg=rot_y_deg, origin=origin)
            else:
                add_strut(bm, corner(t0, cn), corner(t1, ci), lace_r, mat_lace, sides=4, rot_y_deg=rot_y_deg, origin=origin)
            if bi == 0 or bi == bays - 1 or (bi % 2 == 0):
                t_ring = t1 if bi == bays - 1 else t0
                add_strut(bm, corner(t_ring, ci), corner(t_ring, cn), lace_r * 0.95, mat_lace, sides=4, rot_y_deg=rot_y_deg, origin=origin)


def add_hazard_bar(
    bm,
    center,
    w: float,
    h: float,
    d: float,
    mat_yellow: int,
    mat_dark: int,
    stripes: int = 5,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Build crisp physical alternating yellow/dark safety warning stripe blocks along X."""
    cx, cy, cz = center
    sw = w / float(stripes)
    for i in range(stripes):
        sx = cx - w * 0.5 + (i + 0.5) * sw
        add_box(bm, (sx, cy, cz), (sw * 0.98, h, d), mat_yellow if i % 2 == 0 else mat_dark, rot_y_deg=rot_y_deg, origin=origin)


def add_recessed_glaze_band(
    bm,
    center,
    w: float,
    h: float,
    depth: float,
    facing: str,
    mat_frame: int,
    mat_glass: int,
    mullions: int = 1,
    rot_y_deg: float = 0.0,
    origin=(0.0, 0.0, 0.0),
):
    """Add a crisp 3D framed recessed-look dark reflective window panel strictly proud of solid backing wall.

    Glass pane sits cleanly at +0.022m outside wall (zero occlusion/z-fighting!), surrounded by a
    deep 3D extruded perimeter bezel frame (+0.022..+depth m), mullions & top rain-drip sill casting
    real shadowed architectural recess depth onto the dark sky-reflective glazing!
    """
    cx, cy, cz = center
    hw, hh = w * 0.5, h * 0.5
    d_proud = max(0.075, float(depth))
    g_off = 0.022
    ft = 0.065  # perimeter frame bar thickness
    basis = {
        "+Z": (Vector((1, 0, 0)), Vector((0, 0, 1))),
        "-Z": (Vector((-1, 0, 0)), Vector((0, 0, -1))),
        "+X": (Vector((0, 0, -1)), Vector((1, 0, 0))),
        "-X": (Vector((0, 0, 1)), Vector((-1, 0, 0))),
    }
    u_ax, n_ax = basis[facing]
    v_ax = Vector((0, 1, 0))
    orig = Vector((cx, cy, cz))

    def pt(u, v, n):
        p = orig + u_ax * u + v_ax * v + n_ax * n
        return (p.x, p.y, p.z)

    def frame_bar(u0, u1, v0, v1, n0, n1):
        # Emit outward-facing box aligned to (u_ax, v_ax, n_ax)
        cu = 0.5 * (u0 + u1)
        cv = 0.5 * (v0 + v1)
        cn = 0.5 * (n0 + n1)
        p_c = orig + u_ax * cu + v_ax * cv + n_ax * cn
        su, sv, sn = abs(u1 - u0), abs(v1 - v0), abs(n1 - n0)
        if facing in ("+Z", "-Z"):
            add_box(bm, (p_c.x, p_c.y, p_c.z), (su, sv, sn), mat_frame, rot_y_deg=rot_y_deg, origin=origin)
        else:
            add_box(bm, (p_c.x, p_c.y, p_c.z), (sn, sv, su), mat_frame, rot_y_deg=rot_y_deg, origin=origin)

    # 1. Dark Sky-Reflective Glass Pane sitting cleanly proud of backing wall (+0.022m)
    add_quad_g(bm, pt(-hw, -hh, g_off), pt(hw, -hh, g_off), pt(hw, hh, g_off), pt(-hw, hh, g_off), mat_glass, rot_y_deg=rot_y_deg, origin=origin)

    # 2. Deep 3D Extruded Perimeter Frame Bezel & Overhanging Top Visor (casts crisp recess shadow!)
    frame_bar(-hw - ft, -hw, -hh - ft, hh + ft, 0.0, d_proud)
    frame_bar(hw, hw + ft, -hh - ft, hh + ft, 0.0, d_proud)
    frame_bar(-hw, hw, -hh - ft, -hh, 0.0, d_proud + 0.02)
    frame_bar(-hw - ft, hw + ft, hh, hh + ft, 0.0, d_proud + 0.04)

    # 3. Crisp Vertical Window Mullions sitting proud of glass
    for mi in range(mullions):
        mu = -hw + w * ((mi + 1) / float(mullions + 1))
        frame_bar(mu - 0.028, mu + 0.028, -hh, hh, g_off, g_off + d_proud * 0.55)


def add_sand_mound(
    bm,
    x0: float,
    x1: float,
    z0: float,
    z1: float,
    y_base: float,
    peak_h: float,
    nx: int,
    nz: int,
    mat_idx: int,
    peaks=2,
):
    """Build a natural smooth-shaded multi-ridge alluvial river sand/aggregate mound."""
    grid = []
    dx = x1 - x0
    dz = z1 - z0
    along_x = dx >= dz
    for ix in range(nx + 1):
        u = ix / float(nx)
        row = []
        for iz in range(nz + 1):
            v = iz / float(nz)
            # Smooth dome envelope fading cleanly to 0 at edges
            eu = math.sin(math.pi * u) ** 0.78
            ev = math.sin(math.pi * v) ** 0.78
            env = eu * ev
            # Subtle twin-peak / natural poured-heap undulation
            t_long = u if along_x else v
            t_lat = v if along_x else u
            wave = 0.84 + 0.16 * math.cos(2.0 * math.pi * peaks * t_long - 0.6)
            ripple = 0.05 * math.sin(5.0 * math.pi * t_long + 1.2) * math.sin(3.0 * math.pi * t_lat)
            h = peak_h * env * max(0.25, wave + ripple)
            px = x0 + u * dx
            pz = z0 + v * dz
            py = y_base + h
            row.append(bm.verts.new(g2b(px, py, pz)))
        grid.append(row)

    for ix in range(nx):
        for iz in range(nz):
            # Outward +Y normal: check cross(p(ix+1,iz)-p(ix,iz), p(ix,iz+1)-p(ix,iz)) = (+X) x (+Z) = (-Y)!
            # So reverse to (v00, v01, v11, v10) -> (+Z) x (+X) = (+Y) outward!
            _make_face(bm, (grid[ix][iz], grid[ix][iz + 1], grid[ix + 1][iz + 1], grid[ix + 1][iz]), mat_idx)


def add_railing_run(bm, p0_g, p1_g, height: float, posts: int, mat_idx: int, r: float = 0.032, rot_y_deg=0.0, origin=(0, 0, 0)):
    """Add crisp industrial safety handrail run with top rail, mid rail & vertical stanchions."""
    v0, v1 = Vector(p0_g), Vector(p1_g)
    add_strut(bm, v0 + Vector((0, height, 0)), v1 + Vector((0, height, 0)), r, mat_idx, sides=4, rot_y_deg=rot_y_deg, origin=origin)
    add_strut(bm, v0 + Vector((0, height * 0.52, 0)), v1 + Vector((0, height * 0.52, 0)), r * 0.75, mat_idx, sides=4, rot_y_deg=rot_y_deg, origin=origin)
    for i in range(max(2, posts)):
        t = i / float(max(1, posts - 1))
        pb = v0.lerp(v1, t)
        add_strut(bm, pb, pb + Vector((0, height, 0)), r * 0.85, mat_idx, sides=4, rot_y_deg=rot_y_deg, origin=origin)


def add_corrugated_container(bm, center, length: float, width: float, height: float, mat_body: int, mat_dark: int, along: str = "Z", ribs: int = 8):
    """Build a crisp unbranded corrugated steel ISO container with corner castings, 3D ribs & door lock bars."""
    cx, cy, cz = center
    if along == "Z":
        sx, sy, sz = width, height, length
    else:
        sx, sy, sz = length, height, width
    add_box(bm, (cx, cy, cz), (sx, sy, sz), mat_body, bevel=0.04)
    # 3D side corrugation ribs (pure painted steel, zero concrete/wall atlas!)
    for i in range(ribs):
        t = -0.43 + 0.86 * (i / float(max(1, ribs - 1)))
        if along == "Z":
            rz = cz + t * length
            add_box(bm, (cx + sx * 0.5 + 0.02, cy, rz), (0.04, sy * 0.86, 0.16), mat_body)
            add_box(bm, (cx - sx * 0.5 - 0.02, cy, rz), (0.04, sy * 0.86, 0.16), mat_body)
        else:
            rx = cx + t * length
            add_box(bm, (rx, cy, cz + sz * 0.5 + 0.02), (0.16, sy * 0.86, 0.04), mat_body)
            add_box(bm, (rx, cy, cz - sz * 0.5 - 0.02), (0.16, sy * 0.86, 0.04), mat_body)
    # 8 corner casting blocks & end door locking bars
    for ox in (-1, 1):
        for oy in (-1, 1):
            for oz in (-1, 1):
                add_box(bm, (cx + ox * (sx * 0.5 - 0.09), cy + oy * (sy * 0.5 - 0.09), cz + oz * (sz * 0.5 - 0.09)), (0.20, 0.20, 0.20), mat_dark)
    for lb in (-0.36, 0.36):
        if along == "Z":
            add_box(bm, (cx + lb, cy, cz - sz * 0.5 - 0.03), (0.05, sy * 0.82, 0.05), mat_dark)
        else:
            add_box(bm, (cx - sx * 0.5 - 0.03, cy, cz + lb), (0.05, sy * 0.82, 0.05), mat_dark)


# ===========================================================================
# 3. WEIGHTED NORMALS, BAKED VERTEX AO & REV 6.4 EXPORT / POST-VERIFICATION
# ===========================================================================

def apply_machinery_weighted_normals(obj, smooth_angle_deg: float = 46.0) -> None:
    """Apply clean Angle-Split Face-Area Weighted Normals in Blender 5.3 (native normals_split_custom_set)."""
    mesh = obj.data
    n_polys = len(mesh.polygons)
    if n_polys == 0:
        return
    mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
    mesh.update()

    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms = []
    p_weights = []
    for p in mesh.polygons:
        pn = p.normal.copy()
        if pn.length < 1e-6:
            pn = Vector((0.0, 0.0, 1.0))
        else:
            pn.normalize()
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)) ** 1.6)
        for vi in p.vertices:
            v_polys[vi].append(p.index)

    smooth_cos = math.cos(math.radians(smooth_angle_deg))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn = p_norms[p.index]
        for li in p.loop_indices:
            vi = mesh.loops[li].vertex_index
            acc = Vector((0.0, 0.0, 0.0))
            for pi_nb in v_polys[vi]:
                nb_n = p_norms[pi_nb]
                if pn.dot(nb_n) >= smooth_cos:
                    acc += nb_n * p_weights[pi_nb]
            if acc.length < 1e-6:
                acc = pn
            else:
                acc.normalize()
            loop_normals[li] = (acc.x, acc.y, acc.z)

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def finalize_and_export(
    obj_name: str,
    bm,
    mat_reg: MatRegistry,
    rel_path: str,
    dirt_height_m: float = 0.75,
    dirt_min: float = 0.72,
    ao_strength: float = 0.34,
    ground_dirt_tint=(0.95, 0.93, 0.89),
    smooth_deg: float = 46.0,
) -> dict:
    """Seat flush at Y=0.000, weld micro-doubles, apply weighted normals, bake BVH AO, export & verify GLB."""
    # Ensure exact ground seating at min_Z = 0.000 in Blender (= min_Y = 0.000 in Godot)
    min_z = min(v.co.z for v in bm.verts)
    if abs(min_z) > 1e-5:
        for v in bm.verts:
            v.co.z -= min_z

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0008)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=list(bm.edges))
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()

    mesh = bpy.data.meshes.new(obj_name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate(verbose=False)

    for m in mat_reg.mats:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(obj_name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()

    # Smooth / Face-Area Weighted Split Normals (Blender 5.3 native)
    apply_machinery_weighted_normals(obj, smooth_angle_deg=smooth_deg)

    # Baked Vertex AO & subtle ground/waterline grime into COLOR_0
    ao_info = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=dirt_height_m,
        dirt_min=dirt_min,
        ao_samples=16,
        ao_dist_m=2.2,
        ao_strength=ao_strength,
        preserve_white_materials=PRESERVE_WHITE_MATS,
        ground_dirt_tint=ground_dirt_tint,
    )

    out_path = os.path.join(WORLD_VN_DIR, *rel_path.split("/"))
    info = tku.export_toe3_glb([obj], out_path)

    # Post-export GLB hygiene audit: clamp architectural normalTexture.scale <= 0.38 & assert ZERO wall normals on machinery
    _audit_and_clamp_glb(out_path, rel_path, info)
    info["ao"] = ao_info
    info["mats"] = [m.name for m in mat_reg.mats]
    return info


def _audit_and_clamp_glb(glb_path: str, rel_path: str, info: dict) -> None:
    with open(glb_path, "rb") as f:
        data = f.read()
    jlen, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
    boff = 20 + jlen
    blen, _ = struct.unpack_from("<I4s", data, boff)
    bin_data = data[boff + 8:boff + 8 + blen]

    changed = False
    mats = gltf.get("materials", [])
    texs = gltf.get("textures", [])
    imgs = gltf.get("images", [])

    for im in imgs:
        assert "bufferView" not in im, f"Embedded binary image forbidden in {rel_path}"
        uri = im.get("uri", "")
        assert uri.startswith("../textures/"), f"Bad texture URI {uri} in {rel_path}"

    for m in mats:
        mname = m.get("name", "")
        assert not m.get("doubleSided", False), f"Opaque mat {mname} must have doubleSided=false in {rel_path}"
        if "normalTexture" in m:
            # ONLY mat_yard_* architectural shed/pad materials may carry a normalTexture!
            assert mname.startswith("mat_yard_"), f"Machinery/marine material '{mname}' in {rel_path} must NOT have wall normalTexture!"
            sc = float(m["normalTexture"].get("scale", 1.0))
            if sc > 0.38:
                m["normalTexture"]["scale"] = 0.36
                changed = True
        pbr = m.get("pbrMetallicRoughness", {})
        if "baseColorTexture" in pbr:
            assert mname.startswith("mat_yard_"), f"Machinery/marine material '{mname}' in {rel_path} must NOT use building texture atlas!"

    if changed:
        jbytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        jbytes += b" " * ((4 - (len(jbytes) % 4)) % 4)
        bpad = bin_data + (b"\x00" * ((4 - (len(bin_data) % 4)) % 4))
        tot = 12 + 8 + len(jbytes) + 8 + len(bpad)
        with open(glb_path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, tot))
            f.write(struct.pack("<I4s", len(jbytes), b"JSON"))
            f.write(jbytes)
            f.write(struct.pack("<I4s", len(bpad), b"BIN\x00"))
            f.write(bpad)
        info["bytes"] = os.path.getsize(glb_path)


# ===========================================================================
# 4. REUSABLE HIGH-DETAIL SUB-ASSEMBLIES (EXCAVATOR, ROLLER, TRUCK, FORKLIFT)
# ===========================================================================

def build_excavator_assembly(
    bm,
    reg: MatRegistry,
    pos_g,
    yaw_deg: float,
    scale: float,
    paint_key: str,
    boom_pitch: float = 1.25,
    accent_key: str = "steel_dark",
):
    """Build a crisp ~1,750-tri Hybrid 3D Vietnamese crawler excavator (Zero building textures!).
    Local frame: tracks along Z, cab on -X front, boom reaching +Z & up +Y.
    """
    m_paint = reg.idx(paint_key)
    m_acc = reg.idx(accent_key)
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chrome = reg.idx("chrome")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    ox, oy, oz = pos_g
    s = float(scale)

    def S(v):
        return (v[0] * s, v[1] * s, v[2] * s)

    def R(x):
        return x * s

    # 1. Tracked Undercarriage (H-frame + twin sprocketed steel crawler tracks with grouser pads!)
    for sx in (-1.08, 1.08):
        # Track main side frame beam
        add_box(bm, S((sx, 0.44, 0.0)), S((0.50, 0.44, 3.25)), m_dark, bevel=R(0.05), rot_y_deg=yaw_deg, origin=pos_g)
        # Front idler & rear drive sprocket wheels (smooth 12-seg cylinders + toothed hubs!)
        add_cyl(bm, S((sx, 0.44, 1.62)), R(0.43), R(0.43), R(0.62), axis="X", segs=12, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
        add_cyl(bm, S((sx, 0.44, -1.62)), R(0.44), R(0.44), R(0.62), axis="X", segs=12, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
        add_cyl(bm, S((sx, 0.44, -1.62)), R(0.24), R(0.24), R(0.68), axis="X", segs=8, mat_idx=m_grey, rot_y_deg=yaw_deg, origin=pos_g)
        # Upper & lower rubber-steel grouser track runs + 5 bottom carrier rollers + 2 top rollers!
        add_box(bm, S((sx, 0.07, 0.0)), S((0.64, 0.14, 3.28)), m_rub, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, S((sx, 0.84, 0.0)), S((0.64, 0.11, 3.28)), m_rub, rot_y_deg=yaw_deg, origin=pos_g)
        for rz in (-1.10, -0.55, 0.0, 0.55, 1.10):
            add_cyl(bm, S((sx, 0.21, rz)), R(0.11), R(0.11), R(0.56), axis="X", segs=8, mat_idx=m_grey, rot_y_deg=yaw_deg, origin=pos_g)
        for rz in (-0.65, 0.65):
            add_cyl(bm, S((sx, 0.72, rz)), R(0.09), R(0.09), R(0.54), axis="X", segs=8, mat_idx=m_grey, rot_y_deg=yaw_deg, origin=pos_g)
        # Segmented exterior grouser cleats on top & ends (crisp mechanical texture!)
        for gz in (-1.40, -0.84, -0.28, 0.28, 0.84, 1.40):
            add_box(bm, S((sx, 0.90, gz)), S((0.66, 0.04, 0.16)), m_dark, rot_y_deg=yaw_deg, origin=pos_g)

    # Cross carbody X-frame + slewing ring bearing turntable
    add_box(bm, S((0.0, 0.54, 0.0)), S((2.05, 0.34, 1.45)), m_dark, bevel=R(0.04), rot_y_deg=yaw_deg, origin=pos_g)
    add_cyl(bm, S((0.0, 0.88, -0.05)), R(0.72), R(0.76), R(0.38), axis="Y", segs=14, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)

    # 2. Upper Rotating House, Sculpted Rounded Counterweight, Engine Hood & Exhaust Stack!
    # Main deck chassis
    add_box(bm, S((0.0, 1.24, -0.28)), S((2.58, 0.42, 3.05)), m_paint, bevel=R(0.08), rot_y_deg=yaw_deg, origin=pos_g)
    # Sculpted curved-back heavy rear counterweight prism (7-point smooth rounded stern!)
    cw_poly = []
    for k in range(7):
        ang = math.radians(-180.0 + k * 30.0)
        cw_poly.append((1.28 * math.cos(ang), -1.60 + 0.58 * math.sin(ang)))
    cw_poly.extend([(1.28, -1.05), (-1.28, -1.05)])
    add_prism_y(bm, [S((p[0], 0, p[1]))[::2] for p in cw_poly], R(1.06), R(2.12), m_paint, rot_y_deg=yaw_deg, origin=pos_g)
    # Recessed dark counterweight stripe + rear warning taillights
    add_box(bm, S((0.0, 1.56, -2.14)), S((1.65, 0.26, 0.10)), m_acc, rot_y_deg=yaw_deg, origin=pos_g)
    for lx in (-0.88, 0.88):
        add_box(bm, S((lx, 1.88, -2.02)), S((0.24, 0.14, 0.12)), m_tail, rot_y_deg=yaw_deg, origin=pos_g)

    # Right & center engine bay cowling with sloped hood, louvers & chrome exhaust pipe
    add_box(bm, S((0.46, 1.86, -0.35)), S((1.55, 0.92, 2.25)), m_paint, bevel=R(0.10), rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, S((0.46, 2.34, -0.45)), S((1.25, 0.16, 1.65)), m_dark, bevel=R(0.04), rot_y_deg=yaw_deg, origin=pos_g)
    # Louver intake bars on engine side
    for lz in (-1.05, -0.75, -0.45, -0.15):
        add_box(bm, S((1.25, 1.86, lz)), S((0.06, 0.58, 0.14)), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    # Vertical chrome exhaust stack + cylindrical air intake pre-cleaner
    add_cyl(bm, S((0.55, 2.75, -0.95)), R(0.075), R(0.068), R(0.88), axis="Y", segs=10, mat_idx=m_chrome, rot_y_deg=yaw_deg, origin=pos_g)
    add_cyl(bm, S((0.95, 2.55, -0.62)), R(0.14), R(0.14), R(0.42), axis="Y", segs=10, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    # Catwalk safety handrail along right side of upper deck
    add_railing_run(bm, S((1.22, 2.30, -1.20)), S((1.22, 2.30, 0.85)), R(0.55), 3, m_dark, r=R(0.028), rot_y_deg=yaw_deg, origin=pos_g)

    # 3. Offset Left-Front Glazed ROPS Operator Cab (recessed dark reflective glass + pillars + seat + worklights!)
    cab_cx, cab_cz = -0.72, 0.35
    add_box(bm, S((cab_cx, 1.66, cab_cz)), S((1.06, 0.54, 1.68)), m_paint, bevel=R(0.06), rot_y_deg=yaw_deg, origin=pos_g)
    # Cab roof with front sun visor overhang
    add_box(bm, S((cab_cx, 3.04, cab_cz - 0.02)), S((1.08, 0.14, 1.78)), m_paint, bevel=R(0.05), rot_y_deg=yaw_deg, origin=pos_g)
    # 4 slim ROPS corner pillars framing recessed panoramic glass!
    for px in (-0.48, 0.48):
        for pz in (-0.78, 0.78):
            add_strut(bm, S((cab_cx + px, 1.90, cab_cz + pz)), S((cab_cx + px, 3.02, cab_cz + pz * 0.90)), R(0.048), m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
    # Recessed dark reflective glass panes (front sloped windshield, left door, right side, rear window)
    add_quad_g(bm, S((cab_cx - 0.44, 1.92, cab_cz + 0.78)), S((cab_cx + 0.44, 1.92, cab_cz + 0.78)),
               S((cab_cx + 0.44, 2.98, cab_cz + 0.68)), S((cab_cx - 0.44, 2.98, cab_cz + 0.68)), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
    add_quad_g(bm, S((cab_cx - 0.47, 1.92, cab_cz - 0.72)), S((cab_cx - 0.47, 1.92, cab_cz + 0.74)),
               S((cab_cx - 0.47, 2.98, cab_cz + 0.66)), S((cab_cx - 0.47, 2.98, cab_cz - 0.68)), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
    add_quad_g(bm, S((cab_cx + 0.47, 1.92, cab_cz + 0.74)), S((cab_cx + 0.47, 1.92, cab_cz - 0.72)),
               S((cab_cx + 0.47, 2.98, cab_cz - 0.68)), S((cab_cx + 0.47, 2.98, cab_cz + 0.66)), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
    add_quad_g(bm, S((cab_cx + 0.44, 1.92, cab_cz - 0.74)), S((cab_cx - 0.44, 1.92, cab_cz - 0.74)),
               S((cab_cx - 0.44, 2.98, cab_cz - 0.70)), S((cab_cx + 0.44, 2.98, cab_cz - 0.70)), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
    # Cab roof worklights + front guard mirror arm
    for lx in (-0.30, 0.30):
        add_box(bm, S((cab_cx + lx, 3.12, cab_cz + 0.86)), S((0.16, 0.11, 0.10)), m_lit, rot_y_deg=yaw_deg, origin=pos_g)

    # 4. Swan-Neck Curved Hydraulic Boom + Articulated Dipper Stick + 3 Chrome Hydraulic Cylinders + Toothed Bucket!
    bx = 0.24
    # Base boom clevis mount
    add_box(bm, S((bx, 1.72, 0.82)), S((0.56, 0.68, 0.66)), m_dark, bevel=R(0.05), rot_y_deg=yaw_deg, origin=pos_g)
    # Multi-segment curved swan-neck boom geometry (p_base -> p_elbow -> p_tip)
    p_base = Vector((bx, 1.85, 0.92))
    p_elbow = Vector((bx, 1.85 + 2.55 * boom_pitch, 2.15))
    p_tip = Vector((bx, 1.85 + 3.55 * boom_pitch, 4.15))
    p_stick_end = Vector((bx, 1.85 + 1.15 * boom_pitch, 5.15))

    # Build thick contoured boom beams with tapered box sections
    add_strut(bm, S(p_base), S(p_elbow), R(0.32), m_paint, sides=4, cap=True, rot_y_deg=yaw_deg, origin=pos_g)
    add_strut(bm, S(p_elbow), S(p_tip), R(0.26), m_paint, sides=4, cap=True, rot_y_deg=yaw_deg, origin=pos_g)
    # Pivot boss cylinders at elbow & boom-tip joints
    add_cyl(bm, S(p_elbow), R(0.28), R(0.28), R(0.56), axis="X", segs=10, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    add_cyl(bm, S(p_tip), R(0.24), R(0.24), R(0.54), axis="X", segs=10, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    # Dipper stick arm (extends above p_tip as lever lug for stick cylinder!)
    p_stick_top = p_tip + Vector((0.0, 0.72, -0.34))
    add_strut(bm, S(p_stick_top), S(p_tip), R(0.20), m_paint, sides=4, cap=True, rot_y_deg=yaw_deg, origin=pos_g)
    add_strut(bm, S(p_tip), S(p_stick_end), R(0.18), m_paint, sides=4, cap=True, rot_y_deg=yaw_deg, origin=pos_g)

    # Twin Boom Lift Hydraulic Cylinders (gleaming chrome piston rods!)
    for cx_off in (-0.34, 0.34):
        c0 = Vector((bx + cx_off, 1.55, 1.25))
        c1 = p_base.lerp(p_elbow, 0.74) + Vector((cx_off, -0.18, 0.22))
        add_hydraulic_cylinder(bm, S(c0), S(c1), R(0.11), R(0.068), m_paint, m_chrome, m_dark, 0.56, sides=8, rot_y_deg=yaw_deg, origin=pos_g)
    # Stick Hydraulic Cylinder (mounted on top spine of boom -> stick top lug!)
    sc0 = p_base.lerp(p_elbow, 0.65) + Vector((0.0, 0.38, -0.18))
    add_hydraulic_cylinder(bm, S(sc0), S(p_stick_top), R(0.105), R(0.065), m_paint, m_chrome, m_dark, 0.54, sides=8, rot_y_deg=yaw_deg, origin=pos_g)
    # Bucket Curl Hydraulic Cylinder + H-link linkage
    bc0 = p_tip + Vector((0.0, 0.14, 0.28))
    bc1 = p_tip.lerp(p_stick_end, 0.72) + Vector((0.0, 0.28, 0.34))
    add_hydraulic_cylinder(bm, S(bc0), S(bc1), R(0.088), R(0.055), m_paint, m_chrome, m_dark, 0.56, sides=8, rot_y_deg=yaw_deg, origin=pos_g)
    add_strut(bm, S(bc1), S(p_stick_end + Vector((0.0, -0.18, 0.24))), R(0.055), m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)

    # Curved Heavy Steel Digging Bucket + 5 Forged Teeth!
    bk_c = p_stick_end + Vector((0.0, -0.45, -0.05))
    bk_prof = [
        (0.32, 0.56), (0.58, 0.16), (0.52, -0.34), (0.12, -0.58),
        (-0.46, -0.46), (-0.58, -0.22), (-0.18, -0.34), (0.28, -0.22), (0.34, 0.18), (0.14, 0.48),
    ]
    bk_prof_s = [(bk_c.z * s + z * s, bk_c.y * s + y * s) for z, y in bk_prof]
    add_profile_extrude_x(bm, bk_prof_s, (bx - 0.56) * s, (bx + 0.56) * s, m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    # 5 sharp forged steel bucket teeth along cutting lip
    for ti in range(5):
        tx = bx - 0.44 + ti * 0.22
        add_box(bm, S((tx, bk_c.y - 0.38, bk_c.z - 0.62)), S((0.09, 0.12, 0.26)), m_grey, bevel=R(0.02), rot_y_deg=yaw_deg, origin=pos_g)


def build_road_roller_assembly(bm, reg: MatRegistry, pos_g, yaw_deg: float):
    """Build a crisp ~980-tri yellow vibratory single-drum road roller (Zero building textures!)."""
    m_yel = reg.idx("paint_yellow")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chr = reg.idx("chrome")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    # 1. Heavy Machined Steel Compactor Front Drum (smooth 16-seg cylinder + bolted end flanges + yoke!)
    add_cyl(bm, (0.0, 0.72, 1.55), 0.72, 0.72, 2.08, axis="X", segs=16, mat_idx=m_grey, rot_y_deg=yaw_deg, origin=pos_g)
    for sx in (-1.04, 1.04):
        add_cyl(bm, (sx, 0.72, 1.55), 0.50, 0.50, 0.10, axis="X", segs=12, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
        # Side fork yoke plates gripping drum
        add_box(bm, (sx * 1.12, 0.88, 1.55), (0.14, 0.62, 0.86), m_yel, bevel=0.03, rot_y_deg=yaw_deg, origin=pos_g)
    # Front bumper/scraper beam & front yoke crossbeam
    add_box(bm, (0.0, 1.24, 2.38), (2.34, 0.24, 0.22), m_yel, bevel=0.04, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.0, 1.18, 0.72), (2.30, 0.36, 0.42), m_yel, bevel=0.05, rot_y_deg=yaw_deg, origin=pos_g)

    # 2. Articulated Center Pivot Joint + Twin Chrome Steering Hydraulic Cylinders!
    add_cyl(bm, (0.0, 1.02, 0.15), 0.26, 0.26, 0.68, axis="Y", segs=10, mat_idx=m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    for sx in (-0.52, 0.52):
        add_hydraulic_cylinder(bm, (sx * 0.9, 0.96, 0.62), (sx * 1.1, 0.96, -0.38), 0.08, 0.05, m_dark, m_chr, m_dark, 0.55, sides=6, rot_y_deg=yaw_deg, origin=pos_g)

    # 3. Rear Tapered Yellow Engine Hood, Louvers, Chrome Exhaust & Rear Drive Tires!
    add_box(bm, (0.0, 1.10, -0.95), (1.76, 0.64, 2.25), m_dark, bevel=0.06, rot_y_deg=yaw_deg, origin=pos_g)
    hood_prof = [(-0.45, 1.38), (-0.45, 2.18), (-1.92, 2.02), (-2.12, 1.42)]
    add_profile_extrude_x(bm, hood_prof, -0.82, 0.82, m_yel, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.0, 1.72, -2.13), (1.32, 0.52, 0.08), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    add_cyl(bm, (0.48, 2.48, -1.35), 0.065, 0.06, 0.78, axis="Y", segs=8, mat_idx=m_chr, rot_y_deg=yaw_deg, origin=pos_g)
    for lx in (-0.52, 0.52):
        add_box(bm, (lx, 1.98, -2.08), (0.18, 0.12, 0.08), m_tail, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (lx, 1.34, 2.46), (0.18, 0.12, 0.08), m_lit, rot_y_deg=yaw_deg, origin=pos_g)

    # 2 Giant Lugged Rear Rubber Drive Wheels (flush at Y=0.0!)
    for wx in (-0.98, 0.98):
        add_wheel_detailed(bm, (wx, 0.66, -1.22), 0.66, 0.46, m_rub, m_yel, m_dark, segs=12, rot_y_deg=yaw_deg, origin=pos_g)

    # 4. Operator Platform, Seat, Steering Console, 4-Post ROPS Frame & Contoured Canopy Roof
    add_box(bm, (0.0, 1.72, -0.10), (0.58, 0.54, 0.54), m_dark, bevel=0.06, rot_y_deg=yaw_deg, origin=pos_g)
    add_strut(bm, (0.0, 1.42, 0.35), (0.0, 2.05, 0.18), 0.045, m_dark, sides=6, rot_y_deg=yaw_deg, origin=pos_g)
    add_torus(bm, (0.0, 2.08, 0.16), 0.20, 0.03, axis="Y", maj_segs=10, min_segs=5, mat_idx=m_rub, rot_y_deg=yaw_deg, origin=pos_g)
    for px in (-0.68, 0.68):
        for pz in (-0.58, 0.52):
            add_strut(bm, (px, 1.42, pz), (px * 0.94, 2.98, pz * 0.92), 0.048, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.0, 3.04, -0.02), (1.58, 0.14, 1.62), m_yel, bevel=0.05, rot_y_deg=yaw_deg, origin=pos_g)
    add_cyl(bm, (0.0, 3.18, 0.45), 0.08, 0.07, 0.16, axis="Y", segs=8, mat_idx=m_lit, rot_y_deg=yaw_deg, origin=pos_g)


def build_commercial_truck_assembly(
    bm,
    reg: MatRegistry,
    pos_g,
    yaw_deg: float,
    paint_key: str,
    body_type: str = "box",
):
    """Build a crisp ~1,750-tri curved cab-over Vietnamese commercial display truck (+Z forward, Zero building textures!)."""
    m_paint = reg.idx(paint_key)
    m_white = reg.idx("paint_white")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chr = reg.idx("chrome")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")
    m_plate = reg.idx("plate_vn")

    # 1. Heavy Ladder Chassis Rails, Fuel Tank, Battery Box & Rear Bumper (Z in [-3.9..+3.1m])
    for sx in (-0.42, 0.42):
        add_box(bm, (sx, 0.72, -0.35), (0.14, 0.24, 6.75), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    add_cyl(bm, (-0.82, 0.68, -0.15), 0.24, 0.24, 1.15, axis="Z", segs=10, mat_idx=m_grey, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.82, 0.68, -0.05), (0.36, 0.34, 0.78), m_dark, bevel=0.03, rot_y_deg=yaw_deg, origin=pos_g)
    # Side steel underrun safety rails
    for sx in (-1.04, 1.04):
        for hy in (0.48, 0.70):
            add_box(bm, (sx, hy, -0.35), (0.05, 0.09, 2.20), m_grey, rot_y_deg=yaw_deg, origin=pos_g)

    # 2. 6 Smooth Lugged Rubber Truck Wheels (front singles + rear duals, flush at Y=0.0!)
    # Front steer axle (Z = +2.10m, R=0.48m)
    for wx in (-0.94, 0.94):
        add_wheel_detailed(bm, (wx, 0.48, 2.10), 0.48, 0.30, m_rub, m_grey, m_chr, segs=14, rot_y_deg=yaw_deg, origin=pos_g)
    # Rear heavy dual drive axle (Z = -1.95m, 4 tires!)
    for wx in (-1.02, -0.68, 0.68, 1.02):
        add_wheel_detailed(bm, (wx, 0.48, -1.95), 0.48, 0.28, m_rub, m_grey, m_dark, segs=14, rot_y_deg=yaw_deg, origin=pos_g)

    # 3. Sleek Curved Cab-Over-Engine Aerodynamic Truck Cab (Z in [+1.05..+3.18m], W=2.16m, H=2.65m)
    cab_prof = [
        (1.08, 0.84), (3.12, 0.84), (3.18, 1.48), (3.08, 1.66),
        (2.74, 2.48), (2.42, 2.66), (1.16, 2.66), (1.08, 2.50),
    ]
    add_profile_extrude_x(bm, cab_prof, -1.06, 1.06, m_paint, rot_y_deg=yaw_deg, origin=pos_g)
    # Sculpted curved lower front bumper with recessed fog lights & brand-free VN commercial yellow plate!
    add_box(bm, (0.0, 0.66, 3.16), (2.22, 0.42, 0.34), m_dark, bevel=0.06, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.0, 0.62, 3.34), (0.48, 0.14, 0.03), m_plate, rot_y_deg=yaw_deg, origin=pos_g)
    for lx in (-0.82, 0.82):
        add_box(bm, (lx, 0.72, 3.32), (0.34, 0.16, 0.06), m_lit, bevel=0.02, rot_y_deg=yaw_deg, origin=pos_g)
        # Step wells behind front bumper
        add_box(bm, (lx * 1.24, 0.68, 2.62), (0.14, 0.34, 0.50), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    # Recessed horizontal chrome-slat radiator grille on cab nose!
    add_box(bm, (0.0, 1.26, 3.16), (1.68, 0.56, 0.06), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    for gy in (1.08, 1.20, 1.32, 1.44):
        add_box(bm, (0.0, gy, 3.20), (1.58, 0.045, 0.04), m_chr, rot_y_deg=yaw_deg, origin=pos_g)

    # Panoramic Dark Reflective Windshield & Side Door Glass + A-Pillars + Wipers!
    add_quad_g(bm, (-0.96, 1.68, 3.10), (0.96, 1.68, 3.10), (0.92, 2.44, 2.77), (-0.92, 2.44, 2.77), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
    for sx in (-1.07, 1.07):
        if sx < 0:
            add_quad_g(bm, (sx, 1.68, 1.72), (sx, 1.68, 2.94), (sx, 2.42, 2.68), (sx, 2.42, 1.72), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
        else:
            add_quad_g(bm, (sx, 1.68, 2.94), (sx, 1.68, 1.72), (sx, 2.42, 1.72), (sx, 2.42, 2.68), m_glass, rot_y_deg=yaw_deg, origin=pos_g)
        # Wing side mirror on tubular C-arm
        add_strut(bm, (sx * 0.99, 2.38, 2.72), (sx * 1.24, 2.30, 2.92), 0.02, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
        add_strut(bm, (sx * 0.99, 1.72, 2.86), (sx * 1.24, 1.82, 2.92), 0.02, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (sx * 1.24, 2.06, 2.92), (0.10, 0.44, 0.16), m_dark, bevel=0.02, rot_y_deg=yaw_deg, origin=pos_g)
    # Aerodynamic roof wind fairing deflector
    fair_prof = [(1.18, 2.66), (2.42, 2.66), (1.42, 3.38), (1.18, 3.38)]
    add_profile_extrude_x(bm, fair_prof, -0.96, 0.96, m_white if body_type == "box" else m_paint, rot_y_deg=yaw_deg, origin=pos_g)

    # 4. Rear Commercial Cargo Body (either Corrugated Aluminum Box Van or Ribbed Dropside Flatbed!)
    if body_type == "box":
        # Corrugated aluminum cargo box (Z in [-3.82..+0.92m], W=2.24m, H=2.36m, Y=0.92..3.28m)
        add_box(bm, (0.0, 2.10, -1.45), (2.24, 2.36, 4.74), m_white, bevel=0.05, rot_y_deg=yaw_deg, origin=pos_g)
        # Side structural vertical stiffening ribs & top aluminum trim rail
        for rz in (-3.45, -2.75, -2.05, -1.35, -0.65, 0.05, 0.68):
            add_box(bm, (-1.13, 2.10, rz), (0.04, 2.12, 0.12), m_grey, rot_y_deg=yaw_deg, origin=pos_g)
            add_box(bm, (1.13, 2.10, rz), (0.04, 2.12, 0.12), m_grey, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (0.0, 3.28, -1.45), (2.28, 0.08, 4.78), m_grey, rot_y_deg=yaw_deg, origin=pos_g)
        # Rear twin cargo doors & chrome lock rods
        for rx in (-0.36, 0.36):
            add_box(bm, (rx, 2.10, -3.84), (0.045, 2.08, 0.045), m_chr, rot_y_deg=yaw_deg, origin=pos_g)
    else:
        # Steel Flatbed / Dropside Cargo Deck with front headache rack & folding ribbed dropside panels!
        add_box(bm, (0.0, 0.96, -1.45), (2.26, 0.16, 4.74), m_dark, bevel=0.03, rot_y_deg=yaw_deg, origin=pos_g)
        # Front steel headboard / headache protective rack behind cab
        add_box(bm, (0.0, 1.88, 0.88), (2.22, 1.68, 0.10), m_grey, bevel=0.02, rot_y_deg=yaw_deg, origin=pos_g)
        for hx in (-0.85, -0.28, 0.28, 0.85):
            add_box(bm, (hx, 1.92, 0.92), (0.06, 1.62, 0.08), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
        # Left, right & rear ribbed folding steel dropside panels (H=0.72m)
        for sx in (-1.09, 1.09):
            add_box(bm, (sx, 1.40, -1.45), (0.08, 0.72, 4.66), m_grey, bevel=0.02, rot_y_deg=yaw_deg, origin=pos_g)
            for rz in (-3.35, -2.10, -0.85, 0.35):
                add_box(bm, (sx * 1.03, 1.40, rz), (0.06, 0.72, 0.10), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (0.0, 1.40, -3.78), (2.22, 0.72, 0.08), m_grey, bevel=0.02, rot_y_deg=yaw_deg, origin=pos_g)

    # Rear mudflaps, steel underrun bumper, VN plate & red taillights
    add_box(bm, (0.0, 0.56, -3.80), (2.06, 0.16, 0.16), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    for lx in (-0.82, 0.82):
        add_box(bm, (lx, 0.62, -3.88), (0.30, 0.14, 0.06), m_tail, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (lx, 0.34, -2.52), (0.48, 0.42, 0.04), m_rub, rot_y_deg=yaw_deg, origin=pos_g)


def build_forklift_assembly(bm, reg: MatRegistry, pos_g, yaw_deg: float):
    """Build a crisp ~850-tri orange warehouse counterbalance forklift with chrome mast & timber pallet."""
    m_org = reg.idx("paint_orange")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chr = reg.idx("chrome")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_wood = reg.idx("wood_pallet")

    # Contoured counterweight chassis body (Z in [-1.55..+0.85m])
    add_box(bm, (0.0, 0.66, -0.25), (1.28, 0.62, 2.05), m_org, bevel=0.09, rot_y_deg=yaw_deg, origin=pos_g)
    # Rounded heavy rear counterweight
    cw = [(-0.62, -1.15), (0.62, -1.15), (0.52, -1.56), (0.0, -1.68), (-0.52, -1.56)]
    add_prism_y(bm, cw, 0.32, 1.12, m_org, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.0, 1.05, -0.35), (0.96, 0.24, 1.05), m_dark, bevel=0.05, rot_y_deg=yaw_deg, origin=pos_g)
    # Driver seat & steering wheel
    add_box(bm, (0.0, 1.38, -0.45), (0.50, 0.48, 0.48), m_dark, bevel=0.05, rot_y_deg=yaw_deg, origin=pos_g)
    add_strut(bm, (0.0, 1.05, 0.35), (0.0, 1.56, 0.16), 0.04, m_dark, sides=6, rot_y_deg=yaw_deg, origin=pos_g)
    add_torus(bm, (0.0, 1.58, 0.15), 0.16, 0.025, axis="Y", maj_segs=8, min_segs=5, mat_idx=m_rub, rot_y_deg=yaw_deg, origin=pos_g)

    # 4 smooth rubber wheels (larger front drive, compact rear steer, flush at Y=0.0)
    for wx in (-0.64, 0.64):
        add_wheel_detailed(bm, (wx, 0.36, 0.66), 0.36, 0.24, m_rub, m_grey, m_dark, segs=12, rot_y_deg=yaw_deg, origin=pos_g)
    for wx in (-0.56, 0.56):
        add_wheel_detailed(bm, (wx, 0.28, -1.06), 0.28, 0.20, m_rub, m_grey, m_dark, segs=10, rot_y_deg=yaw_deg, origin=pos_g)

    # 4-Post Overhead ROPS Guard Cage + Roof Worklights
    for px in (-0.56, 0.56):
        add_strut(bm, (px, 0.96, -1.10), (px * 0.92, 2.22, -0.96), 0.045, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
        add_strut(bm, (px, 0.96, 0.52), (px * 0.92, 2.22, 0.38), 0.045, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
        add_strut(bm, (px * 0.92, 2.22, -0.96), (px * 0.92, 2.22, 0.38), 0.045, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (px * 0.85, 2.15, 0.44), (0.12, 0.10, 0.09), m_lit, rot_y_deg=yaw_deg, origin=pos_g)
    for gz in (-0.80, -0.42, -0.04, 0.32):
        add_strut(bm, (-0.52, 2.22, gz), (0.52, 2.22, gz), 0.032, m_dark, sides=4, rot_y_deg=yaw_deg, origin=pos_g)

    # Twin Vertical Mast Rails + Center Chrome Hydraulic Lift Piston + Backrest + Steel Forks + Pallet!
    for mx in (-0.36, 0.36):
        add_box(bm, (mx, 1.56, 1.02), (0.11, 2.68, 0.16), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    add_hydraulic_cylinder(bm, (0.0, 0.48, 1.02), (0.0, 2.55, 1.02), 0.068, 0.045, m_dark, m_chr, m_dark, 0.55, sides=8, rot_y_deg=yaw_deg, origin=pos_g)
    add_box(bm, (0.0, 0.86, 1.15), (1.06, 0.68, 0.08), m_dark, rot_y_deg=yaw_deg, origin=pos_g)
    for fx in (-0.34, 0.34):
        add_box(bm, (fx, 0.48, 1.15), (0.11, 0.56, 0.06), m_grey, rot_y_deg=yaw_deg, origin=pos_g)
        add_box(bm, (fx, 0.22, 1.72), (0.12, 0.055, 1.18), m_grey, rot_y_deg=yaw_deg, origin=pos_g)
    # Loaded timber pallet resting on forks
    add_box(bm, (0.0, 0.34, 1.76), (1.16, 0.14, 1.12), m_wood, bevel=0.02, rot_y_deg=yaw_deg, origin=pos_g)


# ===========================================================================
# 5. ALL 12 TARGET GLB BUILDERS (EXACT DIMENSIONS, ORIENTATIONS & POLYCAPS)
# ===========================================================================

def build_01_reach_stacker_port() -> dict:
    """1. props/prop_vn_reach_stacker_port.glb (1,800-3,400 tris; W~4.2, H~7.5, D~11.5, +Z forward)."""
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_org = reg.idx("paint_orange")
    m_yel = reg.idx("paint_yellow")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chr = reg.idx("chrome")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_warn = reg.idx("warning")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")
    m_cont = reg.idx("cont_rust")

    # 1. Heavy Port Steel Chassis, Stepped Side Decks, Mudguards, Fuel Tanks & Rear Counterweight
    add_box(bm, (0.0, 1.14, -1.62), (2.78, 0.92, 7.65), m_dark, bevel=0.08)
    # Sculpted curved yellow-orange engine hood cowling
    hood_prof = [(-4.85, 1.56), (0.15, 1.56), (0.05, 2.38), (-3.85, 2.52), (-4.95, 2.28)]
    add_profile_extrude_x(bm, hood_prof, -1.36, 1.36, m_yel)
    # Recessed side louver vents & access step ladders + catwalk handrails
    for sx in (-1.39, 1.39):
        for lz in (-3.6, -3.1, -2.6, -2.1):
            add_box(bm, (sx, 2.02, lz), (0.05, 0.54, 0.24), m_dark)
        add_box(bm, (sx * 1.06, 0.88, -1.05), (0.36, 0.42, 1.55), m_grey, bevel=0.04)
        add_railing_run(bm, (sx * 1.05, 1.62, -4.40), (sx * 1.05, 1.62, -0.35), 0.72, 4, m_dark, r=0.03)
    # Vertical chrome exhaust muffler & air intake canister
    add_cyl(bm, (-0.98, 3.02, -3.55), 0.11, 0.10, 1.25, axis="Y", segs=10, mat_idx=m_chr)
    add_cyl(bm, (0.98, 2.75, -3.45), 0.18, 0.18, 0.54, axis="Y", segs=10, mat_idx=m_dark)

    # Heavy Sculpted Curved Rear Counterweight (Z in [-5.68..-4.78m]) with crisp Yellow/Black Hazard Bar!
    cw_poly = [(-1.54, -4.78), (1.54, -4.78), (1.42, -5.54), (0.72, -5.70), (-0.72, -5.70), (-1.42, -5.54)]
    add_prism_y(bm, cw_poly, 0.96, 2.36, m_org)
    add_hazard_bar(bm, (0.0, 1.32, -5.66), 2.35, 0.42, 0.12, m_warn, m_dark, stripes=7)
    for lx in (-1.15, 1.15):
        add_box(bm, (lx, 2.05, -5.62), (0.26, 0.16, 0.10), m_tail)

    # 2. 6 Giant Smooth Lugged Rubber Port Tires (Front DUALS + Rear STEER, flush at Y=0.000!)
    # Front heavy dual drive wheels (4 tires, R=0.92m, outer X reaches +-2.05m -> W=4.10m!)
    for wx in (-1.78, -1.24, 1.24, 1.78):
        add_wheel_detailed(bm, (wx, 0.92, 1.62), 0.92, 0.46, m_rub, m_yel, m_dark, segs=12)
    # Rear heavy steer wheels (2 wide tires, R=0.82m)
    for wx in (-1.44, 1.44):
        add_wheel_detailed(bm, (wx, 0.82, -3.72), 0.82, 0.56, m_rub, m_yel, m_dark, segs=12)
    # Heavy front drive axle housing & flared steel wheel fenders
    add_cyl(bm, (0.0, 0.92, 1.62), 0.28, 0.28, 2.80, axis="X", segs=10, mat_idx=m_dark)
    for sx in (-1.52, 1.52):
        add_box(bm, (sx, 1.94, 1.62), (1.06, 0.10, 1.55), m_dark, bevel=0.03)

    # 3. Elevated Panoramic Sliding Operator Cab (mid-chassis Z=+0.35m, Y=2.05..3.92m)
    cab_prof = [(-0.68, 2.05), (1.35, 2.05), (1.52, 2.66), (1.12, 3.84), (-0.56, 3.84), (-0.68, 3.60)]
    add_profile_extrude_x(bm, cab_prof, -0.84, 0.84, m_org)
    # Panoramic recessed dark reflective glass windshield, skylight & side windows!
    add_quad_g(bm, (-0.76, 2.68, 1.53), (0.76, 2.68, 1.53), (0.72, 3.74, 1.15), (-0.72, 3.74, 1.15), m_glass)
    add_quad_g(bm, (-0.72, 3.85, 1.08), (0.72, 3.85, 1.08), (0.72, 3.85, 0.22), (-0.72, 3.85, 0.22), m_glass)
    for sx in (-0.85, 0.85):
        if sx < 0:
            add_quad_g(bm, (sx, 2.62, -0.48), (sx, 2.62, 1.38), (sx, 3.72, 1.06), (sx, 3.72, -0.44), m_glass)
        else:
            add_quad_g(bm, (sx, 2.62, 1.38), (sx, 2.62, -0.48), (sx, 3.72, -0.44), (sx, 3.72, 1.06), m_glass)
    # Cab worklights, roof amber strobe beacon & twin side mirrors
    for lx in (-0.58, 0.58):
        add_box(bm, (lx, 3.82, 1.24), (0.18, 0.12, 0.10), m_lit)
        add_box(bm, (lx * 1.72, 3.22, 1.36), (0.10, 0.36, 0.14), m_dark, bevel=0.02)
        add_strut(bm, (lx * 1.44, 3.22, 1.24), (lx * 1.72, 3.22, 1.36), 0.02, m_dark, sides=4)
    add_cyl(bm, (0.0, 3.96, -0.22), 0.09, 0.08, 0.20, axis="Y", segs=8, mat_idx=m_lit)

    # 4. Heavy 2-Stage Telescoping Hydraulic Boom + Twin Gleaming Chrome Lift Cylinders!
    # Rear boom pivot pedestal tower
    add_box(bm, (0.0, 2.45, -4.35), (1.36, 1.35, 1.10), m_dark, bevel=0.06)
    add_cyl(bm, (0.0, 2.75, -4.45), 0.24, 0.24, 1.48, axis="X", segs=10, mat_idx=m_grey)
    # Outer yellow heavy box boom + inner telescoped dark-steel extension boom
    add_strut(bm, (0.0, 2.75, -4.45), (0.0, 5.45, -0.15), 0.54, m_yel, sides=4, cap=True)
    add_strut(bm, (0.0, 5.35, -0.30), (0.0, 7.12, 2.65), 0.40, m_dark, sides=4, cap=True)
    # Twin thick hydraulic lift cylinders (painted orange barrels + gleaming polished chrome rods!)
    for cx in (-0.74, 0.74):
        add_hydraulic_cylinder(bm, (cx, 1.56, 0.35), (cx, 5.32, 0.05), 0.16, 0.105, m_org, m_chr, m_dark, 0.54, sides=10)

    # 5. Detailed Telescopic Container Spreader Head & Lifted Corrugated Unbranded 20ft Shipping Container!
    # Positioned cleanly forward over front drive axle (Z in [-0.7..+5.7m]) so cab, boom & twin chrome rams shine clearly!
    add_cyl(bm, (0.0, 7.05, 2.48), 0.52, 0.58, 0.42, axis="Y", segs=12, mat_idx=m_dark)
    add_box(bm, (0.0, 7.22, 2.48), (2.56, 0.44, 6.20), m_dark, bevel=0.05)
    add_box(bm, (0.0, 7.26, 2.48), (1.20, 0.34, 6.45), m_yel, bevel=0.04)
    for tz in (-0.65, 5.62):
        add_box(bm, (0.0, 7.08, tz), (2.58, 0.54, 0.42), m_org, bevel=0.04)
    # Lifted unbranded corrugated rust-red shipping container (6.2m 20ft ISO container, Y=4.32..6.86m, Z=[-0.6..+5.6m])
    add_corrugated_container(bm, (0.0, 5.58, 2.48), 6.24, 2.44, 2.54, m_cont, m_dark, along="Z", ribs=8)

    return finalize_and_export("Prop_VN_ReachStacker_Port", bm, reg, "props/prop_vn_reach_stacker_port.glb", dirt_height_m=0.80, dirt_min=0.74)


def build_02_tower_crane() -> dict:
    """2. props/prop_vn_tower_crane.glb (1,800-3,400 tris; X=[-7.5..+18.5], H=38.0, D~3.1)."""
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_yel = reg.idx("paint_yellow")
    m_org = reg.idx("paint_orange")
    m_wht = reg.idx("paint_white")
    m_red = reg.idx("paint_red")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_conc = reg.idx("concrete_ballast")
    m_tail = reg.idx("taillights")
    m_lit = reg.idx("lights")

    # 1. Stepped Cruciform Steel Base + 4 Beveled Concrete Ballast Slabs (Y=0.0..1.2m)
    add_box(bm, (0.0, 0.38, 0.0), (2.90, 0.76, 2.90), m_conc, bevel=0.06, skip_bottom=True)
    for sx in (-0.92, 0.92):
        for sz in (-0.92, 0.92):
            add_box(bm, (sx, 0.92, sz), (0.86, 0.42, 0.86), m_conc, bevel=0.04)
    add_box(bm, (0.0, 1.05, 0.0), (1.88, 0.32, 1.88), m_dark, bevel=0.04)

    # 2. Tall 14-Bay Open-Lattice Yellow Steel Tower Mast (Y=1.2..34.4m, 1.50x1.50m)
    add_lattice_boom(
        bm, (0.0, 1.20, 0.0), (0.0, 34.40, 0.0),
        1.52, 1.52, 1.52, 1.52, bays=14,
        mat_chord=m_yel, mat_lace=m_yel, chord_r=0.11, lace_r=0.055, four_chord=True,
    )
    # Climbing collar cage at Y=30.5..33.4m + internal vertical ladder rails
    add_box(bm, (0.0, 32.80, 0.0), (1.92, 0.22, 1.92), m_org, bevel=0.03)
    add_strut(bm, (-0.18, 1.2, -0.58), (-0.18, 34.0, -0.58), 0.035, m_grey, sides=4)
    add_strut(bm, (0.18, 1.2, -0.58), (0.18, 34.0, -0.58), 0.035, m_grey, sides=4)

    # 3. Slewing Ring Drum, Service Platform w/ Railings & Glazed Operator Cabin!
    add_cyl(bm, (0.0, 34.45, 0.0), 1.08, 1.08, 0.65, axis="Y", segs=14, mat_idx=m_dark)
    add_box(bm, (0.0, 34.05, 0.0), (2.40, 0.14, 2.40), m_grey, bevel=0.02)
    add_railing_run(bm, (-1.15, 34.12, -1.15), (1.15, 34.12, -1.15), 0.95, 3, m_yel, r=0.028)
    add_railing_run(bm, (-1.15, 34.12, 1.15), (1.15, 34.12, 1.15), 0.95, 3, m_yel, r=0.028)

    # Side-mounted Glazed White Operator Cabin (+X, +Z side of mast)
    add_box(bm, (1.42, 33.10, 0.94), (1.48, 2.15, 1.44), m_wht, bevel=0.06)
    add_recessed_glaze_band(bm, (2.15, 33.25, 0.94), 1.16, 1.38, 0.08, "+X", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (1.42, 33.30, 1.65), 1.18, 1.24, 0.08, "+Z", m_dark, m_glass, mullions=1)
    add_box(bm, (1.52, 34.22, 0.94), (1.66, 0.12, 1.58), m_yel, bevel=0.03)
    add_box(bm, (1.42, 32.02, 1.25), (0.30, 0.16, 0.14), m_lit)

    # 4. Tapered 4-Chord Open-Lattice Apex Cathead Spire (Y=34.8..38.0m) + Red Aviation Beacon!
    add_lattice_boom(
        bm, (0.0, 34.80, 0.0), (0.0, 37.90, 0.0),
        1.48, 1.48, 0.34, 0.34, bays=3,
        mat_chord=m_yel, mat_lace=m_yel, chord_r=0.095, lace_r=0.05, four_chord=True,
    )
    add_cyl(bm, (0.0, 38.02, 0.0), 0.14, 0.12, 0.24, axis="Y", segs=8, mat_idx=m_tail)

    # 5. Full 26.0m Triangular 3-Chord Open-Lattice Jib (+X) & Counter-Jib (-X)
    add_lattice_boom(
        bm, (0.0, 35.15, 0.0), (18.50, 35.15, 0.0),
        1.32, 1.38, 1.05, 1.08, bays=11,
        mat_chord=m_yel, mat_lace=m_yel, chord_r=0.09, lace_r=0.048, four_chord=False,
    )
    add_lattice_boom(
        bm, (0.0, 35.15, 0.0), (-7.50, 35.15, 0.0),
        1.32, 1.24, 1.32, 1.16, bays=4,
        mat_chord=m_yel, mat_lace=m_yel, chord_r=0.09, lace_r=0.048, four_chord=False,
    )
    # Cathead pendant steel tie-rods (double tension lines forward & aft)
    for pz in (-0.28, 0.28):
        add_strut(bm, (0.0, 37.75, pz * 0.5), (14.4, 35.75, pz), 0.042, m_grey, sides=4)
        add_strut(bm, (0.0, 37.75, pz * 0.5), (-6.8, 35.75, pz), 0.042, m_grey, sides=4)
    # Hoist winch motor drum + 4 Slatted Concrete Counterweight Blocks at -X
    add_box(bm, (-3.15, 35.25, 0.0), (1.45, 0.95, 1.18), m_dark, bevel=0.05)
    add_cyl(bm, (-3.15, 35.30, 0.0), 0.36, 0.36, 1.32, axis="Z", segs=10, mat_idx=m_grey)
    for ci in range(4):
        cx = -5.10 - ci * 0.62
        add_box(bm, (cx, 35.35, 0.0), (0.48, 1.72, 1.62), m_conc, bevel=0.04)

    # 6. Traveling Red Trolley Carriage + Twin Wire Hoist Ropes + Multi-Sheave Hook Block!
    tx = 12.50
    add_box(bm, (tx, 34.42, 0.0), (1.28, 0.38, 1.36), m_red, bevel=0.04)
    for wz in (-0.64, 0.64):
        for wx in (-0.42, 0.42):
            add_cyl(bm, (tx + wx, 34.62, wz), 0.14, 0.14, 0.10, axis="Z", segs=8, mat_idx=m_dark)
    # Twin taut steel hoist cables descending to Y=25.4m
    for cz in (-0.18, 0.18):
        add_strut(bm, (tx, 34.25, cz), (tx, 25.45, cz), 0.032, m_grey, sides=4)
    # Yellow/Black Striped Pulley Hook Block + Forged Curved Steel Crane Hook!
    add_box(bm, (tx, 25.15, 0.0), (0.58, 0.72, 0.42), m_yel, bevel=0.05)
    add_box(bm, (tx, 25.15, 0.0), (0.62, 0.20, 0.44), m_dark)
    add_cyl(bm, (tx, 25.15, 0.0), 0.24, 0.24, 0.48, axis="X", segs=10, mat_idx=m_grey)
    # Curved forged hook shape
    add_strut(bm, (tx, 24.78, 0.0), (tx, 24.42, 0.0), 0.075, m_dark, sides=6)
    add_strut(bm, (tx, 24.42, 0.0), (tx + 0.18, 24.16, 0.0), 0.07, m_dark, sides=6)
    add_strut(bm, (tx + 0.18, 24.16, 0.0), (tx - 0.16, 24.08, 0.0), 0.065, m_dark, sides=6)
    add_strut(bm, (tx - 0.16, 24.08, 0.0), (tx - 0.24, 24.30, 0.0), 0.055, m_dark, sides=6)

    return finalize_and_export("Prop_VN_TowerCrane", bm, reg, "props/prop_vn_tower_crane.glb", dirt_height_m=1.20, dirt_min=0.72)


def build_03_port_jib_crane_yellow() -> dict:
    """3. heroes/hero_port_jib_crane_yellow.glb (1,900-3,500 tris; W~11.0, H~34.6, D~18.3, boom +Z)."""
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_yel = reg.idx("paint_yellow")
    m_org = reg.idx("paint_orange")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_warn = reg.idx("warning")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    # 1. 4-Legged Traveling Portal Rail Gantry Base (X in [-5.4..+5.4], Z in [-4.5..+4.5], Y=0..8.8m)
    for bx in (-4.85, 4.85):
        for bz in (-3.90, 3.90):
            # Multi-wheel rail bogie truck with 2 flanged steel rail wheels seated flush at Y=0.0!
            add_box(bm, (bx, 0.72, bz), (1.18, 0.62, 1.98), m_dark, bevel=0.05)
            add_hazard_bar(bm, (bx, 0.56, bz + (1.02 if bz > 0 else -1.02)), 1.06, 0.26, 0.08, m_warn, m_dark, stripes=5)
            for wz in (-0.58, 0.58):
                add_cyl(bm, (bx, 0.36, bz + wz), 0.36, 0.36, 0.88, axis="X", segs=12, mat_idx=m_grey)
                add_cyl(bm, (bx, 0.36, bz + wz), 0.41, 0.41, 0.10, axis="X", segs=12, mat_idx=m_dark)
        # Side longitudinal rail tie beam
        add_strut(bm, (bx, 0.90, -3.90), (bx, 0.90, 3.90), 0.24, m_org, sides=4)

    # 4 Tapered Orange-Yellow Portal Legs + Cross-Bracing + Mid Platform + Circular Slewing Pedestal!
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_strut(bm, (sx * 4.85, 0.96, sz * 3.90), (sx * 1.95, 8.65, sz * 1.95), 0.44, m_org, sides=4, cap=True)
    # Cross tie beams & K-bracing at Y=5.4m
    for sz in (-1.0, 1.0):
        add_strut(bm, (-3.45, 5.20, sz * 2.95), (3.45, 5.20, sz * 2.95), 0.24, m_org, sides=4)
        add_strut(bm, (-2.60, 8.60, sz * 1.95), (0.0, 5.20, sz * 2.95), 0.16, m_yel, sides=4)
        add_strut(bm, (2.60, 8.60, sz * 1.95), (0.0, 5.20, sz * 2.95), 0.16, m_yel, sides=4)
    for sx in (-1.0, 1.0):
        add_strut(bm, (sx * 3.45, 5.20, -2.95), (sx * 3.45, 5.20, 2.95), 0.22, m_org, sides=4)
    # Slewing deck collar + service walkway railing + access ladder
    add_box(bm, (0.0, 8.85, 0.0), (4.80, 0.62, 4.80), m_yel, bevel=0.06)
    add_cyl(bm, (0.0, 9.48, 0.0), 1.85, 1.75, 0.72, axis="Y", segs=16, mat_idx=m_dark)
    add_railing_run(bm, (-2.35, 9.16, 2.35), (2.35, 9.16, 2.35), 0.95, 4, m_grey, r=0.03)
    add_railing_run(bm, (-2.35, 9.16, -2.35), (2.35, 9.16, -2.35), 0.95, 4, m_grey, r=0.03)

    # 2. Rotating Golden-Yellow Machinery House, Panoramic Glazed Cab & Rear Ballast Counterweight!
    add_box(bm, (0.0, 12.45, -0.58), (3.30, 5.20, 5.20), m_yel, bevel=0.09)
    # Recessed roof louver housing & vertical exhaust
    add_box(bm, (0.0, 15.22, -1.05), (2.30, 0.42, 3.20), m_dark, bevel=0.04)
    add_cyl(bm, (1.15, 15.65, -2.10), 0.14, 0.13, 1.05, axis="Y", segs=10, mat_idx=m_grey)
    # Rear twin steel cantilever counterweight beams + sculpted dark ballast block (Z=-6.9m)
    for sx in (-1.05, 1.05):
        add_strut(bm, (sx, 14.60, -2.60), (sx, 13.70, -6.45), 0.26, m_org, sides=4, cap=True)
    add_box(bm, (0.0, 13.15, -6.28), (3.12, 2.32, 1.78), m_dark, bevel=0.08)
    add_hazard_bar(bm, (0.0, 12.38, -7.16), 2.75, 0.42, 0.08, m_warn, m_dark, stripes=7)

    # Forward Cantilevered Panoramic Operator Cab (+Z at Y=12.4..14.9m)
    cab_prof = [(1.85, 12.30), (3.45, 12.30), (3.85, 13.15), (3.45, 14.78), (1.85, 14.78)]
    add_profile_extrude_x(bm, cab_prof, -1.08, 1.08, m_yel)
    add_quad_g(bm, (-0.98, 13.18, 3.87), (0.98, 13.18, 3.87), (0.98, 14.62, 3.49), (-0.98, 14.62, 3.49), m_glass)
    add_quad_g(bm, (-0.98, 12.36, 3.47), (0.98, 12.36, 3.47), (0.98, 13.14, 3.87), (-0.98, 13.14, 3.87), m_glass)
    add_recessed_glaze_band(bm, (-1.08, 13.75, 2.78), 1.38, 1.24, 0.08, "-X", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (1.08, 13.75, 2.78), 1.38, 1.24, 0.08, "+X", m_dark, m_glass, mullions=1)
    for lx in (-0.75, 0.75):
        add_box(bm, (lx, 14.88, 3.55), (0.24, 0.14, 0.12), m_lit)

    # 3. Apex A-Frame Luffing Mast (Y=15.0..21.8m) + Sheave Wheels + Beacon!
    for sx in (-1.28, 1.28):
        add_strut(bm, (sx, 15.05, 0.45), (sx * 0.32, 21.65, -0.60), 0.20, m_yel, sides=4, cap=True)
        add_strut(bm, (sx, 15.05, -2.75), (sx * 0.32, 21.65, -0.60), 0.18, m_yel, sides=4, cap=True)
    add_strut(bm, (-0.52, 21.65, -0.60), (0.52, 21.65, -0.60), 0.22, m_dark, sides=6, cap=True)
    for sx in (-0.32, 0.32):
        add_cyl(bm, (sx, 21.65, -0.60), 0.44, 0.44, 0.14, axis="X", segs=12, mat_idx=m_grey)
    add_cyl(bm, (0.0, 22.15, -0.60), 0.14, 0.12, 0.26, axis="Y", segs=8, mat_idx=m_tail)

    # 4. Soaring 9-Bay 4-Chord Open-Lattice Luffing Jib Boom (Y=14.4..34.2m, Z=+1.4..+10.7m)
    p0 = Vector((0.0, 14.40, 1.40))
    p1 = Vector((0.0, 34.15, 10.70))
    add_lattice_boom(
        bm, p0, p1, 2.04, 1.68, 0.92, 0.84, bays=9,
        mat_chord=m_yel, mat_lace=m_org, chord_r=0.14, lace_r=0.072, four_chord=True,
    )
    # Boom tip head block & twin grooved pulley sheaves
    add_box(bm, (0.0, 34.22, 10.75), (1.16, 0.64, 0.92), m_org, bevel=0.05)
    for sx in (-0.34, 0.34):
        add_cyl(bm, (sx, 34.25, 10.95), 0.46, 0.46, 0.14, axis="X", segs=12, mat_idx=m_grey)

    # Twin Taut Luffing Wire Ropes + Twin Vertical Hoist Ropes + Detailed Hinged Clamshell Grab!
    for sx in (-0.34, 0.34):
        add_strut(bm, (sx, 21.70, -0.55), (sx, 34.10, 10.65), 0.045, m_grey, sides=4)
        add_strut(bm, (sx, 34.10, 10.95), (sx, 19.65, 10.95), 0.042, m_grey, sides=4)
    # Clamshell bulk cargo grab bucket hovering at Y=18.5m
    gc_y, gc_z = 19.0, 10.95
    add_box(bm, (0.0, gc_y + 0.55, gc_z), (1.10, 0.42, 0.64), m_yel, bevel=0.04)
    for sz in (-0.42, 0.42):
        # Twin angled curved clamshell jaws
        add_box(bm, (0.0, gc_y - 0.38, gc_z + sz), (1.42, 0.98, 0.54), m_org, bevel=0.05, local_euler_deg=(24.0 if sz > 0 else -24.0, 0.0, 0.0))
        add_strut(bm, (0.0, gc_y + 0.45, gc_z), (0.0, gc_y - 0.12, gc_z + sz * 1.45), 0.055, m_dark, sides=4)

    return finalize_and_export("Hero_PortJibCrane_Yellow", bm, reg, "heroes/hero_port_jib_crane_yellow.glb", dirt_height_m=1.10, dirt_min=0.72)


def build_04_port_jib_crane_pair() -> dict:
    """4. landmarks/hero_port_jib_crane_pair.glb (2,600-3,750 tris; W~13.7, H~34.6, D~18.2, boom +Z).
    Soaring off-white & navy-blue double-link level-luffing wharf crane spanning wide quay truck lane!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_wht = reg.idx("paint_white")
    m_blu = reg.idx("paint_blue")
    m_org = reg.idx("paint_orange")
    m_yel = reg.idx("paint_yellow")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_warn = reg.idx("warning")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    # 1. Wide 4-Legged Portal Rail Gantry spanning quay lane (X=[-6.8..+6.8], Z=[-5.5..+5.5], Y=0..9.0m)
    for bx in (-6.15, 6.15):
        for bz in (-4.75, 4.75):
            # Articulated 4-wheel bogie beam (16 steel flanged rail wheels total!)
            add_box(bm, (bx, 0.72, bz), (1.28, 0.64, 2.30), m_dark, bevel=0.05)
            add_hazard_bar(bm, (bx, 0.56, bz + (1.18 if bz > 0 else -1.18)), 1.12, 0.28, 0.08, m_warn, m_dark, stripes=5)
            for wz in (-0.72, 0.72):
                add_cyl(bm, (bx, 0.36, bz + wz), 0.36, 0.36, 0.96, axis="X", segs=12, mat_idx=m_grey)
                add_cyl(bm, (bx, 0.36, bz + wz), 0.42, 0.42, 0.12, axis="X", segs=12, mat_idx=m_dark)
        add_strut(bm, (bx, 0.95, -4.75), (bx, 0.95, 4.75), 0.26, m_blu, sides=4)
    # Power cable reel drum mounted on left portal sill
    add_cyl(bm, (-6.15, 1.85, 0.0), 0.68, 0.68, 0.52, axis="X", segs=14, mat_idx=m_org)

    # 4 Inclined Tapered White Portal Legs + Arched Cross Girders + Circular Railed Service Deck!
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_strut(bm, (sx * 6.15, 0.98, sz * 4.75), (sx * 2.15, 8.85, sz * 2.15), 0.48, m_wht, sides=4, cap=True)
    for sz in (-1.0, 1.0):
        add_strut(bm, (-4.15, 5.45, sz * 3.45), (4.15, 5.45, sz * 3.45), 0.28, m_blu, sides=4)
        add_strut(bm, (-3.10, 8.80, sz * 2.15), (0.0, 5.45, sz * 3.45), 0.18, m_wht, sides=4)
        add_strut(bm, (3.10, 8.80, sz * 2.15), (0.0, 5.45, sz * 3.45), 0.18, m_wht, sides=4)
    for sx in (-1.0, 1.0):
        add_strut(bm, (sx * 4.15, 5.45, -3.45), (sx * 4.15, 5.45, 3.45), 0.24, m_blu, sides=4)
    # Access stair flight rising up left portal flank
    add_strut(bm, (-5.55, 1.15, 3.60), (-2.45, 8.85, 2.25), 0.12, m_grey, sides=4)
    add_strut(bm, (-5.55, 2.10, 3.60), (-2.45, 9.80, 2.25), 0.05, m_org, sides=4)

    # Slewing deck collar + circular turret column + service handrails
    add_box(bm, (0.0, 9.10, 0.0), (5.20, 0.68, 5.20), m_wht, bevel=0.06)
    add_cyl(bm, (0.0, 9.80, 0.0), 2.05, 1.92, 0.85, axis="Y", segs=16, mat_idx=m_dark)
    for sx in (-2.52, 2.52):
        add_railing_run(bm, (sx, 9.44, -2.52), (sx, 9.44, 2.52), 0.96, 4, m_blu, r=0.032)
    for sz in (-2.52, 2.52):
        add_railing_run(bm, (-2.52, 9.44, sz), (2.52, 9.44, sz), 0.96, 4, m_blu, r=0.032)

    # 2. Rotating Off-White/Navy Machinery House, Panoramic Glazed Cab & Movable Balance Counterweight!
    add_box(bm, (0.0, 12.90, -0.58), (3.55, 5.60, 5.35), m_wht, bevel=0.10)
    add_box(bm, (0.0, 14.80, -0.58), (3.65, 0.64, 5.45), m_blu, bevel=0.04)
    add_box(bm, (0.0, 15.86, -1.05), (2.55, 0.42, 3.45), m_dark, bevel=0.04)
    # Rear twin balance counterweight beams + sculpted counterweight
    for sx in (-1.15, 1.15):
        add_strut(bm, (sx, 15.20, -2.65), (sx, 14.20, -6.55), 0.28, m_wht, sides=4, cap=True)
    add_box(bm, (0.0, 13.60, -6.38), (3.24, 2.45, 1.82), m_dark, bevel=0.08)
    add_hazard_bar(bm, (0.0, 12.78, -7.28), 2.90, 0.42, 0.08, m_warn, m_dark, stripes=7)

    # Forward Cantilevered Panoramic Operator Cabin (+Z at Y=12.6..15.3m)
    cab_prof = [(1.95, 12.65), (3.60, 12.65), (4.05, 13.55), (3.60, 15.18), (1.95, 15.18)]
    add_profile_extrude_x(bm, cab_prof, -1.16, 1.16, m_wht)
    add_quad_g(bm, (-1.04, 13.58, 4.07), (1.04, 13.58, 4.07), (1.04, 15.02, 3.64), (-1.04, 15.02, 3.64), m_glass)
    add_quad_g(bm, (-1.04, 12.72, 3.62), (1.04, 12.72, 3.62), (1.04, 13.54, 4.07), (-1.04, 13.54, 4.07), m_glass)
    add_recessed_glaze_band(bm, (-1.16, 14.12, 2.86), 1.48, 1.28, 0.08, "-X", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (1.16, 14.12, 2.86), 1.48, 1.28, 0.08, "+X", m_dark, m_glass, mullions=1)
    for lx in (-0.82, 0.82):
        add_box(bm, (lx, 15.30, 3.66), (0.24, 0.14, 0.12), m_lit)

    # 3. Apex A-Frame Mast (Y=15.6..22.2m) + Double-Link Level-Luffing Open-Lattice Main Boom + Fly-Jib!
    for sx in (-1.38, 1.38):
        add_strut(bm, (sx, 15.65, 0.45), (sx * 0.34, 22.10, -0.60), 0.22, m_wht, sides=4, cap=True)
        add_strut(bm, (sx, 15.65, -2.85), (sx * 0.34, 22.10, -0.60), 0.20, m_wht, sides=4, cap=True)
    add_strut(bm, (-0.58, 22.10, -0.60), (0.58, 22.10, -0.60), 0.22, m_dark, sides=6, cap=True)
    for sx in (-0.36, 0.36):
        add_cyl(bm, (sx, 22.10, -0.60), 0.46, 0.46, 0.14, axis="X", segs=12, mat_idx=m_grey)
    add_cyl(bm, (0.0, 22.62, -0.60), 0.14, 0.12, 0.26, axis="Y", segs=8, mat_idx=m_tail)

    # Lower 8-Bay 4-Chord Open-Lattice Main Luffing Boom -> Articulated Duckbill Fly-Jib Tip!
    p_base = Vector((0.0, 14.80, 1.45))
    p_knee = Vector((0.0, 29.80, 7.65))
    p_tip = Vector((0.0, 34.30, 10.75))
    add_lattice_boom(
        bm, p_base, p_knee, 2.15, 1.72, 1.35, 1.18, bays=8,
        mat_chord=m_wht, mat_lace=m_wht, chord_r=0.14, lace_r=0.072, four_chord=True,
    )
    add_lattice_boom(
        bm, p_knee, p_tip, 1.24, 1.02, 0.72, 0.64, bays=4,
        mat_chord=m_wht, mat_lace=m_blu, chord_r=0.11, lace_r=0.058, four_chord=True,
    )
    # Parallel level-luffing back-stay link rods from A-frame apex to knee/fly-jib tail!
    p_fly_tail = p_knee + Vector((0.0, 1.85, -1.65))
    add_strut(bm, (0.0, 29.80, 7.65), p_fly_tail, 0.22, m_blu, sides=4, cap=True)
    for sx in (-0.42, 0.42):
        add_strut(bm, (sx, 22.10, -0.60), (sx, p_fly_tail.y, p_fly_tail.z), 0.085, m_wht, sides=4)
        add_strut(bm, (sx, p_fly_tail.y, p_fly_tail.z), (sx, 34.30, 10.75), 0.065, m_grey, sides=4)
        add_cyl(bm, (sx, 34.30, 10.85), 0.46, 0.46, 0.14, axis="X", segs=12, mat_idx=m_grey)
        add_strut(bm, (sx, 34.20, 10.90), (sx, 19.60, 10.90), 0.044, m_grey, sides=4)

    # Heavy Yellow/Black Cargo Hook Block + Spreader Beam hanging at Y=19.2m!
    add_box(bm, (0.0, 19.20, 10.90), (1.35, 0.84, 0.72), m_yel, bevel=0.05)
    add_hazard_bar(bm, (0.0, 19.20, 11.28), 1.24, 0.34, 0.06, m_warn, m_dark, stripes=5)
    add_box(bm, (0.0, 18.25, 10.90), (2.40, 0.34, 0.42), m_org, bevel=0.04)
    for hx in (-0.95, 0.95):
        add_strut(bm, (hx, 18.08, 10.90), (hx, 17.55, 10.90), 0.06, m_dark, sides=6)

    return finalize_and_export("Hero_PortJibCrane_Pair", bm, reg, "landmarks/hero_port_jib_crane_pair.glb", dirt_height_m=1.10, dirt_min=0.72)


def build_05_rtg_gantry_crane_orange() -> dict:
    """5. heroes/hero_rtg_gantry_crane_orange.glb (2,000-3,600 tris; W~18.5, H~22.0, D~10.8)."""
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_org = reg.idx("paint_orange")
    m_wht = reg.idx("paint_white")
    m_yel = reg.idx("paint_yellow")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chr = reg.idx("chrome")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_warn = reg.idx("warning")
    m_lit = reg.idx("lights")

    # 1. Twin Lower Rubber-Tyred Bogie Sill Beams at X = +-8.45m (8 giant smooth tires flush at Y=0.0!)
    for sx in (-8.45, 8.45):
        add_box(bm, (sx, 1.84, 0.0), (1.46, 1.04, 10.65), m_org, bevel=0.06)
        for wz in (-4.45, -2.55, 2.55, 4.45):
            # Giant smooth lugged rubber RTG tire (R=0.72m) + hydraulic steering yoke!
            add_wheel_detailed(bm, (sx, 0.72, wz), 0.72, 0.58, m_rub, m_yel, m_dark, segs=10)
            add_cyl(bm, (sx, 1.24, wz), 0.24, 0.28, 0.34, axis="Y", segs=6, mat_idx=m_dark)
        # Anti-collision wheel skirts & yellow/black hazard bumpers at front/rear sill ends!
        for gz in (-3.50, 3.50):
            add_box(bm, (sx, 1.18, gz), (1.56, 0.38, 3.25), m_org)
        for ez in (-5.35, 5.35):
            add_hazard_bar(bm, (sx, 1.72, ez), 1.44, 0.42, 0.14, m_warn, m_dark, stripes=5)

    # Detailed White Diesel-Electric Powerpack Generator House on Left Sill (X=-8.45m)
    add_box(bm, (-8.45, 3.22, 0.0), (1.52, 1.72, 3.90), m_wht, bevel=0.07)
    for lz in (-1.35, -0.75, -0.15, 0.45, 1.05):
        add_box(bm, (-7.68, 3.22, lz), (0.05, 0.92, 0.34), m_dark)
        add_box(bm, (-9.22, 3.22, lz), (0.05, 0.92, 0.34), m_dark)
    add_cyl(bm, (-8.45, 4.45, -1.25), 0.12, 0.11, 0.85, axis="Y", segs=8, mat_idx=m_chr)

    # 2. 4 Tapered Safety-Orange A-Frame Portal Legs + Mid Tie-Beams + Gussets + Safety Ladder!
    for sx in (-1.0, 1.0):
        bx = sx * 8.45
        tx = sx * 8.15
        for sz in (-1.0, 1.0):
            add_strut(bm, (bx, 2.25, sz * 4.55), (tx, 19.65, sz * 1.48), 0.50, m_org, sides=4, cap=True)
            # Base gusset plates
            add_box(bm, (bx, 2.55, sz * 4.45), (1.28, 0.62, 1.15), m_dark)
        # Mid-height horizontal tie beam & diagonal wind X-braces on each flank
        add_strut(bm, (sx * 8.30, 11.00, -3.05), (sx * 8.30, 11.00, 3.05), 0.28, m_org, sides=4)
        add_strut(bm, (sx * 8.36, 6.40, -3.80), (sx * 8.30, 11.00, 0.0), 0.14, m_dark, sides=4)
        add_strut(bm, (sx * 8.36, 6.40, 3.80), (sx * 8.30, 11.00, 0.0), 0.14, m_dark, sides=4)
    # Access ladder rising up left front portal leg with safety hoops!
    add_strut(bm, (-8.85, 2.35, 4.55), (-8.55, 19.60, 1.65), 0.045, m_grey, sides=4)
    add_strut(bm, (-8.85, 2.35, 4.10), (-8.55, 19.60, 1.20), 0.045, m_grey, sides=4)
    for hi in range(4):
        t = (hi + 1) / 5.0
        add_torus(bm, (-8.85 + 0.30 * t, 2.35 + 17.25 * t, 4.32 - 2.90 * t), 0.36, 0.03, axis="Y", maj_segs=6, min_segs=4, mat_idx=m_grey)

    # 3. Twin Parallel Box-Girder Overhead Bridge Beams (W=18.5m, Y=19.4..21.0m) + Ribbed Stiffeners + Catwalk!
    for bz in (-1.55, 1.55):
        add_box(bm, (0.0, 20.25, bz), (18.50, 1.56, 0.78), m_org, bevel=0.05)
        # External vertical plate stiffener ribs along both bridge beams
        for rx in (-7.2, -3.6, 0.0, 3.6, 7.2):
            add_box(bm, (rx, 20.25, bz + (0.41 if bz > 0 else -0.41)), (0.14, 1.42, 0.08), m_dark)
    for ex in (-8.35, 8.35):
        add_box(bm, (ex, 20.25, 0.0), (0.92, 1.48, 3.92), m_org, bevel=0.05)
    # Full-span overhead safety catwalk handrails & 4 corner work floodlights
    add_railing_run(bm, (-8.60, 21.03, -1.94), (8.60, 21.03, -1.94), 0.96, 8, m_grey, r=0.03)
    for lx in (-7.8, 7.8):
        for lz in (-1.92, 1.92):
            add_box(bm, (lx, 19.35, lz), (0.34, 0.22, 0.16), m_lit)

    # 4. Traveling Hoist Trolley, Winch Drums, Underslung Glazed Operator Cabin & ISO Container Spreader!
    tx = 1.20
    add_box(bm, (tx, 21.38, 0.0), (4.50, 0.56, 3.68), m_org, bevel=0.05)
    add_box(bm, (tx, 21.74, -0.35), (2.80, 0.48, 2.15), m_wht, bevel=0.05)
    for dx in (-0.85, 0.85):
        add_cyl(bm, (tx + dx, 21.38, 0.95), 0.42, 0.42, 1.25, axis="Z", segs=10, mat_idx=m_dark)
    # Underslung panoramic glass operator cabin (+Z side, Y=16.85..19.05m)
    add_box(bm, (tx, 17.92, 2.38), (2.28, 2.08, 1.96), m_wht, bevel=0.06)
    add_recessed_glaze_band(bm, (tx, 17.92, 3.35), 1.98, 1.62, 0.08, "+Z", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (tx - 1.13, 17.92, 2.38), 1.62, 1.62, 0.08, "-X", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (tx + 1.13, 17.92, 2.38), 1.62, 1.62, 0.08, "+X", m_dark, m_glass, mullions=1)
    add_box(bm, (tx, 19.04, 2.38), (2.42, 0.18, 2.10), m_org, bevel=0.04)

    # 4 Anti-Sway Hoist Wire Ropes -> Telescopic ISO Container Spreader Frame (Y=13.55m)!
    for cx in (-0.28, 2.68):
        for cz in (-1.08, 1.08):
            add_strut(bm, (cx, 20.85, cz * 1.18), (cx, 13.78, cz), 0.042, m_grey, sides=4)
    # Spreader central powerpack + telescopic beams + yellow/black twistlock flipper ends!
    add_box(bm, (tx, 13.55, 0.0), (2.95, 0.56, 3.60), m_dark, bevel=0.05)
    add_box(bm, (tx, 13.55, 0.0), (1.35, 0.44, 6.38), m_yel, bevel=0.04)
    for sz in (-3.15, 3.15):
        add_box(bm, (tx, 13.45, sz), (2.98, 0.62, 0.48), m_org, bevel=0.04)
        add_hazard_bar(bm, (tx, 13.45, sz + (0.26 if sz > 0 else -0.26)), 2.84, 0.36, 0.06, m_warn, m_dark, stripes=7)

    return finalize_and_export("Hero_RTG_GantryCrane_Orange", bm, reg, "heroes/hero_rtg_gantry_crane_orange.glb", dirt_height_m=1.10, dirt_min=0.72)


def build_06_excavator_yard_orange() -> dict:
    """6. buildings/kit_vn_excavator_yard_orange.glb (3,600-6,800 tris; W~22.0, H~7.1, D~14.8).
    Clean Rev 6.4 yard shed/fence + 2 detailed 1,750+ tri golden-orange crawler excavators!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    pal.update(make_yard_arch_mats())
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_roof = reg.idx("yard_roof")
    m_signs = reg.idx("yard_signs")
    m_fg = reg.idx("paint_green_fence")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_wood = reg.idx("wood_pallet")

    # 1. Subdivided Clean Concrete Yard Pad (22.0 x 14.8m, Y=0.0..0.12m, metric 4x3 tiling!)
    add_subdivided_quad_g(bm, (-11.0, 0.12, 7.4), (11.0, 0.12, 7.4), (11.0, 0.12, -7.4), (-11.0, 0.12, -7.4), m_roof, UV_MAT_CONCRETE, nx=4, ny=3)
    # Curb edges around pad
    add_quad_g(bm, (-11.0, 0.0, 7.4), (11.0, 0.0, 7.4), (11.0, 0.12, 7.4), (-11.0, 0.12, 7.4), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (11.0, 0.0, -7.4), (-11.0, 0.0, -7.4), (-11.0, 0.12, -7.4), (11.0, 0.12, -7.4), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (-11.0, 0.0, -7.4), (-11.0, 0.0, 7.4), (-11.0, 0.12, 7.4), (-11.0, 0.12, -7.4), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (11.0, 0.0, 7.4), (11.0, 0.0, -7.4), (11.0, 0.12, -7.4), (11.0, 0.12, 7.4), m_roof, UV_MAT_CONCRETE)

    # 2. Authentic Pale-Green 3D Steel Picket Front Fence (Z=+7.25m) + Concrete Gate Pillars!
    for gx in (-10.82, 2.65, 6.85, 10.82):
        add_box(bm, (gx, 1.24, 7.25), (0.36, 2.28, 0.36), m_roof, UV_MAT_CONCRETE, bevel=0.03, skip_bottom=True)
    # Left long fence span (X=-10.65..+2.45m) & right wing (X=+7.05..+10.65m) with real 3D rails + pickets!
    for x0, x1, npick in ((-10.62, 2.45, 22), (7.05, 10.62, 7)):
        xm = 0.5 * (x0 + x1)
        w = x1 - x0
        add_box(bm, (xm, 0.36, 7.25), (w, 0.44, 0.16), m_roof, UV_MAT_CONCRETE, skip_bottom=True)
        for ry in (0.85, 1.92):
            add_box(bm, (xm, ry, 7.25), (w, 0.06, 0.06), m_fg)
        for pi in range(npick):
            px = x0 + 0.20 + (w - 0.40) * (pi / float(max(1, npick - 1)))
            add_box(bm, (px, 1.38, 7.25), (0.045, 1.56, 0.045), m_fg)

    # 3. Rear-Left Weathered Yard Office Shack (X=-8.0m, Z=-4.6m, clean plaster/zinc + recessed window + sign!)
    add_box(bm, (-8.0, 1.68, -4.60), (5.20, 3.12, 4.20), m_roof, UV_MAT_PLASTER, bevel=0.04, skip_bottom=True)
    add_recessed_glaze_band(bm, (-8.0, 1.85, -2.50), 2.20, 1.15, 0.14, "+Z", m_dark, m_glass, mullions=2)
    # Sloped corrugated zinc roof with overhang
    add_box(bm, (-8.0, 3.44, -4.25), (5.80, 0.14, 5.45), m_roof, UV_MAT_ZINC_CORR, local_euler_deg=(6.5, 0.0, 0.0))
    for px in (-10.45, -5.55):
        add_cyl(bm, (px, 1.66, -1.80), 0.065, 0.065, 3.08, axis="Y", segs=8, mat_idx=m_grey)
    # Crisp "CONG TY TNHH CO GIOI VINH HUNG" Signboard (mat_yard_signs, ZERO normal map!)
    add_box(bm, (-8.0, 3.74, -1.66), (4.84, 0.98, 0.12), m_dark)
    add_quad_g(bm, (-10.38, 3.27, -1.59), (-5.62, 3.27, -1.59), (-5.62, 4.21, -1.59), (-10.38, 4.21, -1.59), m_signs, UV_S2_VINH_HUNG)

    # Spare toothed excavator bucket resting on timber skids in front-left corner
    add_box(bm, (-8.6, 0.22, 4.6), (1.35, 0.18, 1.25), m_wood)
    add_box(bm, (-8.6, 0.72, 4.6), (1.10, 0.85, 0.96), m_dark, bevel=0.06)

    # 4. 2 Detailed ~1,750+ Tri Golden-Orange Crawler Excavators (posed dynamically with raised booms!)
    build_excavator_assembly(bm, reg, (-3.45, 0.12, 1.95), yaw_deg=18.0, scale=1.02, paint_key="paint_orange", boom_pitch=1.18)
    build_excavator_assembly(bm, reg, (5.15, 0.12, -0.45), yaw_deg=-20.0, scale=1.06, paint_key="paint_orange", boom_pitch=1.16)

    return finalize_and_export("Kit_VN_ExcavatorYard_Orange", bm, reg, "buildings/kit_vn_excavator_yard_orange.glb", dirt_height_m=0.80, dirt_min=0.72)


def build_07_excavator_yard_teal() -> dict:
    """7. buildings/kit_vn_excavator_yard_teal.glb (3,800-6,900 tris; W~24.0, H~6.9, D~15.8).
    Clean Rev 6.4 yard guard booth/sign/umbrella + 2 detailed 1,750+ tri teal excavators + yellow road roller!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    pal.update(make_yard_arch_mats())
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_roof = reg.idx("yard_roof")
    m_ind = reg.idx("yard_ind")
    m_signs = reg.idx("yard_signs")
    m_em = reg.idx("paint_emerald")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")

    # 1. Subdivided Clean Concrete Yard Pad (24.0 x 15.8m, Y=0.0..0.12m)
    add_subdivided_quad_g(bm, (-12.0, 0.12, 7.9), (12.0, 0.12, 7.9), (12.0, 0.12, -7.9), (-12.0, 0.12, -7.9), m_roof, UV_MAT_CONCRETE, nx=4, ny=3)
    add_quad_g(bm, (-12.0, 0.0, 7.9), (12.0, 0.0, 7.9), (12.0, 0.12, 7.9), (-12.0, 0.12, 7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (12.0, 0.0, -7.9), (-12.0, 0.0, -7.9), (-12.0, 0.12, -7.9), (12.0, 0.12, -7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (-12.0, 0.0, -7.9), (-12.0, 0.0, 7.9), (-12.0, 0.12, 7.9), (-12.0, 0.12, -7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (12.0, 0.0, 7.9), (12.0, 0.0, -7.9), (12.0, 0.12, -7.9), (12.0, 0.12, 7.9), m_roof, UV_MAT_CONCRETE)

    # 2. Front-Left Corrugated Security Guard Booth (X=-9.6m, Z=+4.2m) w/ Recessed Glass + Sloped Zinc Roof
    add_box(bm, (-9.60, 1.50, 4.20), (3.40, 2.76, 3.60), m_ind, UV_IND_WAREHOUSE, bevel=0.04, skip_bottom=True)
    add_recessed_glaze_band(bm, (-9.60, 1.72, 6.00), 1.85, 1.08, 0.14, "+Z", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (-7.90, 1.72, 4.20), 1.65, 1.08, 0.14, "+X", m_dark, m_glass, mullions=1)
    add_box(bm, (-9.60, 3.10, 4.30), (4.10, 0.14, 4.40), m_roof, UV_MAT_ZINC_CORR, local_euler_deg=(6.0, 0.0, 0.0))

    # 3. Iconic Emerald-Green Vietnamese Patio Umbrella + Steel-Framed "CO GIOI VINH HUNG" Signboard!
    add_cyl(bm, (-6.20, 1.25, 5.60), 0.04, 0.04, 2.30, axis="Y", segs=8, mat_idx=m_grey)
    add_cyl(bm, (-6.20, 2.48, 5.60), 1.42, 0.06, 0.48, axis="Y", segs=8, mat_idx=m_em)
    for bx in (-8.40, -0.60):
        add_cyl(bm, (bx, 3.05, 7.10), 0.11, 0.10, 5.90, axis="Y", segs=10, mat_idx=m_grey)
        add_strut(bm, (bx, 0.12, 6.20), (bx, 3.60, 7.10), 0.055, m_grey, sides=4)
    add_box(bm, (-4.50, 4.95, 7.18), (9.24, 2.28, 0.16), m_dark)
    add_quad_g(bm, (-9.08, 3.85, 7.27), (0.08, 3.85, 7.27), (0.08, 6.05, 7.27), (-9.08, 6.05, 7.27), m_signs, UV_S2_VINH_HUNG)

    # 4. 2 Detailed ~1,750+ Tri Teal-Cyan Crawler Excavators + 1 Detailed ~980 Tri Yellow Road Roller!
    build_excavator_assembly(bm, reg, (-3.60, 0.12, -2.35), yaw_deg=16.0, scale=1.04, paint_key="paint_teal", boom_pitch=1.16, accent_key="paint_orange")
    build_excavator_assembly(bm, reg, (6.80, 0.12, -1.60), yaw_deg=-24.0, scale=0.96, paint_key="paint_teal", boom_pitch=1.14, accent_key="paint_yellow")
    build_road_roller_assembly(bm, reg, (3.45, 0.12, 4.15), yaw_deg=-12.0)

    return finalize_and_export("Kit_VN_ExcavatorYard_Teal", bm, reg, "buildings/kit_vn_excavator_yard_teal.glb", dirt_height_m=0.80, dirt_min=0.72)


def build_08_truck_showroom_lot() -> dict:
    """8. buildings/kit_vn_truck_showroom_lot.glb (3,800-7,200 tris; W~26.0, H~6.45, D~15.8).
    Clean Rev 6.4 showroom building (normalTexture.scale <= 0.35) + 2 detailed 1,750+ tri curved commercial trucks!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    pal.update(make_yard_arch_mats())
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_roof = reg.idx("yard_roof")
    m_signs = reg.idx("yard_signs")
    m_fg = reg.idx("paint_green_fence")
    m_red = reg.idx("paint_red")
    m_wht = reg.idx("paint_white")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")

    # 1. Clean Subdivided Concrete Display Apron (26.0 x 15.8m, Y=0.0..0.16m)
    add_subdivided_quad_g(bm, (-13.0, 0.16, 7.9), (13.0, 0.16, 7.9), (13.0, 0.16, -7.9), (-13.0, 0.16, -7.9), m_roof, UV_MAT_CONCRETE, nx=5, ny=3)
    add_quad_g(bm, (-13.0, 0.0, 7.9), (13.0, 0.0, 7.9), (13.0, 0.16, 7.9), (-13.0, 0.16, 7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (13.0, 0.0, -7.9), (-13.0, 0.0, -7.9), (-13.0, 0.16, -7.9), (13.0, 0.16, -7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (-13.0, 0.0, -7.9), (-13.0, 0.0, 7.9), (-13.0, 0.16, 7.9), (-13.0, 0.16, -7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (13.0, 0.0, 7.9), (13.0, 0.0, -7.9), (13.0, 0.16, -7.9), (13.0, 0.16, 7.9), m_roof, UV_MAT_CONCRETE)

    # 2. Clean Rev 6.4 Steel-and-Glass Commercial Showroom & Open Canopy (Z=-7.6..-2.2m, H=6.45m)
    # Rear subdivided plaster/corrugated wall (metric 4-bay paneling -> zero stretching!)
    add_subdivided_quad_g(bm, (-11.7, 0.16, -7.32), (11.7, 0.16, -7.32), (11.7, 5.20, -7.32), (-11.7, 5.20, -7.32), m_roof, UV_MAT_PLASTER, nx=4, ny=1)
    add_subdivided_quad_g(bm, (11.7, 0.16, -7.58), (-11.7, 0.16, -7.58), (-11.7, 5.20, -7.58), (11.7, 5.20, -7.58), m_roof, UV_MAT_PLASTER, nx=4, ny=1)
    add_quad_g(bm, (-11.7, 0.16, -7.58), (-11.7, 0.16, -7.32), (-11.7, 5.20, -7.32), (-11.7, 5.20, -7.58), m_roof, UV_MAT_PLASTER)
    add_quad_g(bm, (11.7, 0.16, -7.32), (11.7, 0.16, -7.58), (11.7, 5.20, -7.58), (11.7, 5.20, -7.32), m_roof, UV_MAT_PLASTER)

    # Left Enclosed Glazed Dealership Office Wing (X in [-11.5..-3.7m], Z in [-7.3..-2.8m])
    add_box(bm, (-7.60, 2.38, -5.05), (7.60, 4.44, 4.40), m_wht, bevel=0.05, skip_bottom=True)
    # 3D Recessed Panoramic Showroom Glass Curtain Wall on +Z & +X faces!
    add_recessed_glaze_band(bm, (-7.60, 2.35, -2.84), 6.60, 3.45, 0.18, "+Z", m_dark, m_glass, mullions=3)
    add_recessed_glaze_band(bm, (-3.79, 2.35, -5.05), 3.40, 3.25, 0.16, "+X", m_dark, m_glass, mullions=1)
    # Bold steel canopy columns + roof purlin beams
    for cx in (-11.4, -3.8, 3.8, 11.4):
        add_box(bm, (cx, 2.68, -2.75), (0.32, 5.04, 0.32), m_grey, bevel=0.03, skip_bottom=True)
        add_strut(bm, (cx, 5.10, -2.75), (cx, 6.22, -7.45), 0.16, m_grey, sides=4)
    # Sloped blue corrugated steel canopy roof (metric 4x1 tiling, rising to Y=6.45m!)
    add_box(bm, (0.0, 5.80, -5.02), (24.0, 0.16, 5.78), m_roof, UV_MAT_BLUE_CORR, local_euler_deg=(12.8, 0.0, 0.0))
    # Crisp Red Dealership Fascia Banner ("DAI LY XE TAI DONG NAM", ZERO normal map!)
    add_box(bm, (3.60, 5.56, -2.20), (13.90, 1.38, 0.14), m_red, bevel=0.02)
    add_quad_g(bm, (-3.28, 4.91, -2.12), (10.48, 4.91, -2.12), (10.48, 6.21, -2.12), (-3.28, 6.21, -2.12), m_signs, UV_S2_DONG_NAM)

    # 3. Low Pale-Green Front Picket Fence & Twin Red Dealership Banner Flagpoles (Z=+7.6m)
    for x0, x1 in ((-12.6, -5.0), (5.0, 12.6)):
        xm = 0.5 * (x0 + x1)
        add_box(bm, (xm, 0.42, 7.72), (x1 - x0, 0.52, 0.14), m_roof, UV_MAT_CONCRETE, skip_bottom=True)
        add_box(bm, (xm, 1.18, 7.72), (x1 - x0, 0.05, 0.05), m_fg)
        for pi in range(11):
            px = x0 + 0.25 + (x1 - x0 - 0.50) * (pi / 10.0)
            add_box(bm, (px, 0.92, 7.72), (0.04, 0.62, 0.04), m_fg)
    for bx in (-4.60, 4.60):
        add_cyl(bm, (bx, 2.48, 7.48), 0.06, 0.05, 4.64, axis="Y", segs=8, mat_idx=m_grey)
        add_box(bm, (bx + (0.46 if bx > 0 else -0.46), 3.65, 7.48), (0.86, 2.08, 0.05), m_red, bevel=0.01)

    # 4. 2 Detailed ~1,750+ Tri Curved Commercial Trucks Parked Proudly on Display Apron!
    build_commercial_truck_assembly(bm, reg, (-7.40, 0.16, 2.15), yaw_deg=16.0, paint_key="paint_blue", body_type="box")
    build_commercial_truck_assembly(bm, reg, (5.80, 0.16, 2.25), yaw_deg=-15.0, paint_key="paint_red", body_type="flatbed")

    return finalize_and_export("Kit_VN_TruckShowroomLot", bm, reg, "buildings/kit_vn_truck_showroom_lot.glb", dirt_height_m=0.80, dirt_min=0.72)


def build_09_warehouse_rusty_crane() -> dict:
    """9. buildings/kit_vn_warehouse_rusty_crane.glb (3,200-6,800 tris; W~24.0, H~13.7, D~16.0).
    Clean Rev 6.4 industrial warehouse (normalTexture.scale <= 0.38) + detailed open-truss yellow/orange
    overhead gantry crane, hoist trolley, steel coils & yard forklift!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    pal.update(make_yard_arch_mats())
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_roof = reg.idx("yard_roof")
    m_ind = reg.idx("yard_ind")
    m_signs = reg.idx("yard_signs")
    m_yel = reg.idx("paint_yellow")
    m_org = reg.idx("paint_orange")
    m_fb = reg.idx("paint_blue_fence")
    m_wht = reg.idx("paint_white")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_wood = reg.idx("wood_pallet")

    # 1. Clean Subdivided Concrete Yard Pad (24.0 x 15.8m, Y=0.0..0.16m)
    add_subdivided_quad_g(bm, (-12.0, 0.16, 7.9), (12.0, 0.16, 7.9), (12.0, 0.16, -7.9), (-12.0, 0.16, -7.9), m_roof, UV_MAT_CONCRETE, nx=4, ny=3)
    add_quad_g(bm, (-12.0, 0.0, 7.9), (12.0, 0.0, 7.9), (12.0, 0.16, 7.9), (-12.0, 0.16, 7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (12.0, 0.0, -7.9), (-12.0, 0.0, -7.9), (-12.0, 0.16, -7.9), (12.0, 0.16, -7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (-12.0, 0.0, -7.9), (-12.0, 0.0, 7.9), (-12.0, 0.16, 7.9), (-12.0, 0.16, -7.9), m_roof, UV_MAT_CONCRETE)
    add_quad_g(bm, (12.0, 0.0, 7.9), (12.0, 0.0, -7.9), (12.0, 0.16, -7.9), (12.0, 0.16, 7.9), m_roof, UV_MAT_CONCRETE)

    # 2. Clean Rev 6.4 Industrial Warehouse Bay (W=21.4m, D=10.2m, Z=-7.6..+2.6m, eave Y=6.8m, ridge Y=9.0m)
    # Metric subdivided corrugated side/front/back cladding (4x2 -> ZERO stretched crops, normalTexture.scale <= 0.36!)
    add_subdivided_quad_g(bm, (-10.7, 0.16, 2.6), (10.7, 0.16, 2.6), (10.7, 6.85, 2.6), (-10.7, 6.85, 2.6), m_ind, UV_IND_WAREHOUSE, nx=4, ny=1)
    add_subdivided_quad_g(bm, (10.7, 0.16, -7.6), (-10.7, 0.16, -7.6), (-10.7, 6.85, -7.6), (10.7, 6.85, -7.6), m_ind, UV_IND_WAREHOUSE, nx=4, ny=1)
    add_subdivided_quad_g(bm, (-10.7, 0.16, -7.6), (-10.7, 0.16, 2.6), (-10.7, 6.85, 2.6), (-10.7, 6.85, -7.6), m_ind, UV_IND_SILVER, nx=2, ny=1)
    add_subdivided_quad_g(bm, (10.7, 0.16, 2.6), (10.7, 0.16, -7.6), (10.7, 6.85, -7.6), (10.7, 6.85, 2.6), m_ind, UV_IND_SILVER, nx=2, ny=1)
    # Gable triangles on -X and +X ends
    for gx, flip in ((-10.7, False), (10.7, True)):
        va = bm.verts.new(g2b(gx, 6.85, -7.6))
        vb = bm.verts.new(g2b(gx, 6.85, 2.6))
        vc = bm.verts.new(g2b(gx, 9.00, -2.5))
        _make_face(bm, (vb, va, vc) if flip else (va, vb, vc), m_ind, ((0.26, 0.02), (0.48, 0.02), (0.37, 0.32)))
    # Pitched zinc corrugated gable roof panels + ridge vent monitor
    add_box(bm, (0.0, 7.92, 0.15), (21.9, 0.14, 5.75), m_roof, UV_MAT_ZINC_CORR, local_euler_deg=(22.8, 0.0, 0.0))
    add_box(bm, (0.0, 7.92, -5.15), (21.9, 0.14, 5.75), m_roof, UV_MAT_ZINC_CORR, local_euler_deg=(-22.8, 0.0, 0.0))
    add_box(bm, (0.0, 9.25, -2.50), (14.5, 0.56, 1.45), m_grey, bevel=0.04)
    # Steel structural corner/bay pilasters + 2 Recessed Corrugated Truck Bay Rolling Shutters + Clerestory Glass!
    for px in (-10.7, -3.55, 3.55, 10.7):
        add_box(bm, (px, 3.50, 2.66), (0.36, 6.68, 0.24), m_dark, skip_bottom=True)
    for sx in (-6.6, 6.6):
        add_box(bm, (sx, 2.32, 2.64), (4.45, 4.30, 0.18), m_dark, skip_bottom=True)
        add_box(bm, (sx, 2.32, 2.66), (4.10, 4.05, 0.06), m_grey, skip_bottom=True)
        for ry in (0.7, 1.3, 1.9, 2.5, 3.1, 3.7):
            add_box(bm, (sx, ry, 2.71), (4.06, 0.05, 0.04), m_dark)
    add_recessed_glaze_band(bm, (-6.6, 5.55, 2.62), 3.80, 0.96, 0.12, "+Z", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (6.6, 5.55, 2.62), 3.80, 0.96, 0.12, "+Z", m_dark, m_glass, mullions=2)

    # Crisp "CHO THUE KHO BAI NHA XUONG" Signboard on front-left fence & upper warehouse fascia (mat_yard_signs)!
    add_box(bm, (-6.20, 2.48, 7.78), (3.86, 2.42, 0.10), m_wht)
    add_quad_g(bm, (-8.08, 1.32, 7.84), (-4.32, 1.32, 7.84), (-4.32, 3.64, 7.84), (-8.08, 3.64, 7.84), m_signs, UV_S2_CHO_THUE)
    add_box(bm, (0.0, 5.75, 2.76), (4.60, 2.20, 0.12), m_wht)
    add_quad_g(bm, (-2.24, 4.70, 2.83), (2.24, 4.70, 2.83), (2.24, 6.80, 2.83), (-2.24, 6.80, 2.83), m_signs, UV_S2_CHO_THUE)
    for px in (-11.7, -5.8, 0.1, 5.3, 11.7):
        add_box(bm, (px, 1.28, 7.72), (0.34, 2.24, 0.34), m_wht, bevel=0.03, skip_bottom=True)
    for x0, x1, npick in ((-11.5, -0.08, 16), (5.5, 11.5, 9)):
        xm = 0.5 * (x0 + x1)
        w = x1 - x0
        add_box(bm, (xm, 0.36, 7.72), (w, 0.40, 0.14), m_roof, UV_MAT_CONCRETE, skip_bottom=True)
        for ry in (0.78, 1.98):
            add_box(bm, (xm, ry, 7.72), (w, 0.06, 0.06), m_fb)
        for pi in range(npick):
            px = x0 + 0.18 + (w - 0.36) * (pi / float(max(1, npick - 1)))
            add_box(bm, (px, 1.38, 7.72), (0.04, 1.56, 0.04), m_fb)

    # 3. Detailed Open-Truss Yellow/Orange Overhead Yard Gantry Crane + Hoist Trolley + Lifted Steel Coil!
    # A-frame portal legs spanning front loading yard apron (X=-9.2..+9.2m, Z=3.4..6.5m, H=7.6m)
    for sx in (-9.2, 9.2):
        add_box(bm, (sx, 0.42, 4.95), (0.58, 0.52, 3.30), m_dark, bevel=0.04)
        add_strut(bm, (sx, 0.62, 3.55), (sx, 7.35, 4.95), 0.18, m_org, sides=4, cap=True)
        add_strut(bm, (sx, 0.62, 6.35), (sx, 7.35, 4.95), 0.18, m_org, sides=4, cap=True)
        add_strut(bm, (sx, 3.95, 4.25), (sx, 3.95, 5.65), 0.11, m_yel, sides=4)
    # 8-bay open-truss Warren-braced overhead crane bridge girder spanning X=-9.6..+9.6m!
    add_lattice_boom(
        bm, (-9.6, 7.45, 4.95), (9.6, 7.45, 4.95),
        0.92, 0.95, 0.92, 0.95, bays=8,
        mat_chord=m_yel, mat_lace=m_org, chord_r=0.095, lace_r=0.052, four_chord=True,
    )
    # Traveling electric hoist trolley + winch drum + wire ropes + lifted heavy steel coil!
    hx = -1.6
    add_box(bm, (hx, 6.95, 4.95), (1.45, 0.62, 1.18), m_org, bevel=0.04)
    add_cyl(bm, (hx, 6.95, 4.95), 0.28, 0.28, 0.95, axis="Z", segs=10, mat_idx=m_dark)
    for dx in (-0.32, 0.32):
        add_strut(bm, (hx + dx, 6.65, 4.95), (hx + dx, 3.95, 4.95), 0.03, m_grey, sides=4)
    add_box(bm, (hx, 3.85, 4.95), (0.95, 0.32, 0.42), m_yel, bevel=0.03)
    # Lifted galvanized steel coil suspended beneath crane hook!
    add_cyl(bm, (hx, 2.95, 4.95), 0.68, 0.68, 1.25, axis="X", segs=16, mat_idx=m_grey)
    add_cyl(bm, (hx, 2.95, 4.95), 0.28, 0.28, 1.28, axis="X", segs=10, mat_idx=m_dark)

    # Iconic Soaring Angled 4-Chord Open-Lattice Crane Boom rising above warehouse up to Y=13.6m!
    add_lattice_boom(
        bm, (5.2, 4.4, -7.2), (-1.4, 13.50, -1.6),
        0.96, 0.96, 0.54, 0.54, bays=7,
        mat_chord=m_yel, mat_lace=m_org, chord_r=0.085, lace_r=0.046, four_chord=True,
    )
    add_box(bm, (-1.4, 13.52, -1.6), (0.84, 0.56, 0.78), m_org, bevel=0.04)
    add_cyl(bm, (-1.4, 13.52, -1.6), 0.32, 0.32, 0.14, axis="X", segs=10, mat_idx=m_grey)
    add_strut(bm, (-1.4, 13.20, -1.6), (-1.4, 9.65, -1.6), 0.038, m_grey, sides=4)

    # 4. Ground Steel Coils on Timber Chocks + Detailed Orange Yard Forklift (~850 tris)!
    for cx, cz in ((-6.6, 5.1), (-5.1, 5.1), (-5.85, 6.3)):
        add_box(bm, (cx, 0.24, cz), (1.15, 0.16, 0.85), m_wood)
        add_cyl(bm, (cx, 0.92, cz), 0.62, 0.62, 1.12, axis="X", segs=14, mat_idx=m_grey)
        add_cyl(bm, (cx, 0.92, cz), 0.24, 0.24, 1.15, axis="X", segs=8, mat_idx=m_dark)
    build_forklift_assembly(bm, reg, (4.45, 0.16, 5.45), yaw_deg=-34.0)

    return finalize_and_export("Kit_VN_Warehouse_RustyCrane", bm, reg, "buildings/kit_vn_warehouse_rusty_crane.glb", dirt_height_m=0.80, dirt_min=0.72)


def _add_contoured_barge_hull_z(
    bm,
    reg: MatRegistry,
    z_stern: float,
    z_bow: float,
    half_w: float,
    y_deck: float,
    y_bow_sheer: float,
    is_tug: bool = False,
):
    """Build a smoothly lofted chined marine steel hull along Godot Z (waterline Y=0.0, ZERO wall normals!)."""
    m_red = reg.idx("hull_rust_red")
    m_blu = reg.idx("hull_blue")
    m_deck = reg.idx("deck_grey")
    m_dark = reg.idx("steel_dark")

    # Longitudinal hull stations (z, width_scale_deck, width_scale_waterline, deck_y)
    L = z_bow - z_stern
    if is_tug:
        stations = [
            (z_stern,              0.74, 0.62, y_deck + 0.12),
            (z_stern + L * 0.12,   0.94, 0.84, y_deck + 0.04),
            (z_stern + L * 0.35,   1.00, 0.92, y_deck),
            (z_stern + L * 0.72,   1.00, 0.92, y_deck + 0.08),
            (z_stern + L * 0.92,   0.92, 0.80, y_bow_sheer - 0.10),
            (z_bow,                0.76, 0.64, y_bow_sheer),
        ]
    else:
        stations = [
            (z_stern,              0.74, 0.66, y_deck + 0.10),
            (z_stern + L * 0.08,   0.96, 0.90, y_deck + 0.02),
            (z_stern + L * 0.25,   1.00, 0.94, y_deck),
            (z_stern + L * 0.74,   1.00, 0.94, y_deck),
            (z_stern + L * 0.88,   0.88, 0.78, y_deck + (y_bow_sheer - y_deck) * 0.45),
            (z_stern + L * 0.96,   0.64, 0.48, y_deck + (y_bow_sheer - y_deck) * 0.85),
            (z_bow,                0.38, 0.18, y_bow_sheer),
        ]

    # Build 3 vertical belts: waterline anti-fouling red (Y=0..0.68m), blue freeboard (0.68..deck_y), deck cap!
    y_boot = 0.68
    ns = len(stations)
    rings_w0 = []
    rings_w1 = []
    rings_dk = []
    for z, ws_d, ws_w, dy in stations:
        w0 = half_w * ws_w
        w1 = half_w * (ws_w * 0.35 + ws_d * 0.65)
        w2 = half_w * ws_d
        rings_w0.append((bm.verts.new(g2b(-w0, 0.0, z)), bm.verts.new(g2b(w0, 0.0, z))))
        rings_w1.append((bm.verts.new(g2b(-w1, y_boot, z)), bm.verts.new(g2b(w1, y_boot, z))))
        rings_dk.append((bm.verts.new(g2b(-w2, dy, z)), bm.verts.new(g2b(w2, dy, z))))

    # Port (-X) & Starboard (+X) hull planking strips + top non-slip steel deck
    for i in range(ns - 1):
        # Port side (-X outward): (i, bot) -> (i+1, bot) -> (i+1, top) -> (i, top) -> (+Z) x (+Y) = (-X) outward!
        _make_face(bm, (rings_w0[i][0], rings_w0[i + 1][0], rings_w1[i + 1][0], rings_w1[i][0]), m_red)
        _make_face(bm, (rings_w1[i][0], rings_w1[i + 1][0], rings_dk[i + 1][0], rings_dk[i][0]), m_blu)
        # Starboard side (+X outward): (i+1, bot) -> (i, bot) -> (i, top) -> (i+1, top) -> (-Z) x (+Y) = (+X) outward!
        _make_face(bm, (rings_w0[i + 1][1], rings_w0[i][1], rings_w1[i][1], rings_w1[i + 1][1]), m_red)
        _make_face(bm, (rings_w1[i + 1][1], rings_w1[i][1], rings_dk[i][1], rings_dk[i + 1][1]), m_blu)
        # Deck (+Y outward): (port_i, port_i+1, stbd_i+1, stbd_i) -> (+Z) x (+X) = (+Y)!
        _make_face(bm, (rings_dk[i][0], rings_dk[i + 1][0], rings_dk[i + 1][1], rings_dk[i][1]), m_deck)

    # Stern transom (-Z outward) & Bow stem (+Z outward)
    _make_face(bm, (rings_w0[0][1], rings_w0[0][0], rings_w1[0][0], rings_w1[0][1]), m_red)
    _make_face(bm, (rings_w1[0][1], rings_w1[0][0], rings_dk[0][0], rings_dk[0][1]), m_blu)
    _make_face(bm, (rings_w0[-1][0], rings_w0[-1][1], rings_w1[-1][1], rings_w1[-1][0]), m_red)
    _make_face(bm, (rings_w1[-1][0], rings_w1[-1][1], rings_dk[-1][1], rings_dk[-1][0]), m_blu)

    # Welded steel rub-rail along deck edge on both sides
    for i in range(ns - 1):
        z0, ws0, _, dy0 = stations[i]
        z1, ws1, _, dy1 = stations[i + 1]
        for sgn in (-1.0, 1.0):
            add_strut(bm, (sgn * half_w * ws0, dy0 - 0.08, z0), (sgn * half_w * ws1, dy1 - 0.08, z1), 0.11, m_dark, sides=4)


def _add_contoured_barge_hull_x(
    bm,
    reg: MatRegistry,
    x_stern: float,
    x_bow: float,
    half_w: float,
    y_deck: float,
    y_bow_sheer: float,
):
    """Build a smoothly lofted chined marine steel hull oriented ALONG Godot X (bow at +X, stern at -X)."""
    m_red = reg.idx("hull_rust_red")
    m_blu = reg.idx("hull_blue")
    m_deck = reg.idx("deck_grey")
    m_dark = reg.idx("steel_dark")

    L = x_bow - x_stern
    stations = [
        (x_stern,              0.74, 0.66, y_deck + 0.12),
        (x_stern + L * 0.08,   0.96, 0.90, y_deck + 0.02),
        (x_stern + L * 0.24,   1.00, 0.94, y_deck),
        (x_stern + L * 0.74,   1.00, 0.94, y_deck),
        (x_stern + L * 0.87,   0.88, 0.78, y_deck + (y_bow_sheer - y_deck) * 0.45),
        (x_stern + L * 0.95,   0.64, 0.48, y_deck + (y_bow_sheer - y_deck) * 0.84),
        (x_bow,                0.38, 0.18, y_bow_sheer),
    ]
    y_boot = 0.68
    ns = len(stations)
    rings_w0, rings_w1, rings_dk = [], [], []
    for x, ws_d, ws_w, dy in stations:
        w0 = half_w * ws_w
        w1 = half_w * (ws_w * 0.35 + ws_d * 0.65)
        w2 = half_w * ws_d
        # Index 0 = +Z flank, Index 1 = -Z flank
        rings_w0.append((bm.verts.new(g2b(x, 0.0, w0)), bm.verts.new(g2b(x, 0.0, -w0))))
        rings_w1.append((bm.verts.new(g2b(x, y_boot, w1)), bm.verts.new(g2b(x, y_boot, -w1))))
        rings_dk.append((bm.verts.new(g2b(x, dy, w2)), bm.verts.new(g2b(x, dy, -w2))))

    for i in range(ns - 1):
        # +Z side outward: (+X) x (+Y) = (+Z)! So (i, bot) -> (i+1, bot) -> (i+1, top) -> (i, top)
        _make_face(bm, (rings_w0[i][0], rings_w0[i + 1][0], rings_w1[i + 1][0], rings_w1[i][0]), m_red)
        _make_face(bm, (rings_w1[i][0], rings_w1[i + 1][0], rings_dk[i + 1][0], rings_dk[i][0]), m_blu)
        # -Z side outward: (-X) x (+Y) = (-Z)! So (i+1, bot) -> (i, bot) -> (i, top) -> (i+1, top)
        _make_face(bm, (rings_w0[i + 1][1], rings_w0[i][1], rings_w1[i][1], rings_w1[i + 1][1]), m_red)
        _make_face(bm, (rings_w1[i + 1][1], rings_w1[i][1], rings_dk[i][1], rings_dk[i + 1][1]), m_blu)
        # Deck (+Y outward): (+X) x (-Z) = (+Y)! So (i,+Z) -> (i+1,+Z) -> (i+1,-Z) -> (i,-Z)
        _make_face(bm, (rings_dk[i][0], rings_dk[i + 1][0], rings_dk[i + 1][1], rings_dk[i][1]), m_deck)

    # Stern (-X outward) & Bow (+X outward)
    _make_face(bm, (rings_w0[0][1], rings_w0[0][0], rings_w1[0][0], rings_w1[0][1]), m_red)
    _make_face(bm, (rings_w1[0][1], rings_w1[0][0], rings_dk[0][0], rings_dk[0][1]), m_blu)
    _make_face(bm, (rings_w0[-1][0], rings_w0[-1][1], rings_w1[-1][1], rings_w1[-1][0]), m_red)
    _make_face(bm, (rings_w1[-1][0], rings_w1[-1][1], rings_dk[-1][1], rings_dk[-1][0]), m_blu)

    for i in range(ns - 1):
        x0, ws0, _, dy0 = stations[i]
        x1, ws1, _, dy1 = stations[i + 1]
        for sgn in (-1.0, 1.0):
            add_strut(bm, (x0, dy0 - 0.08, sgn * half_w * ws0), (x1, dy1 - 0.08, sgn * half_w * ws1), 0.11, m_dark, sides=4)


def build_10_river_barge_cargo() -> dict:
    """10. landmarks/hero_river_barge_cargo.glb (1,400-2,600 tris; X=[-19..+19] W=38.0, H=8.5, D=11.4).
    Contoured marine steel hull (bow +X), coaming wall, heaped sand/stone cargo, rubber tire fenders,
    aft glazed wheelhouse w/ teal roof overhang, mast, exhaust pipe & orange-red life rings!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_red = reg.idx("hull_rust_red")
    m_deck = reg.idx("deck_grey")
    m_wht = reg.idx("wh_white")
    m_teal = reg.idx("wh_teal")
    m_sand = reg.idx("cargo_sand")
    m_org = reg.idx("paint_orange")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    # 1. Contoured Marine Steel Hull along X (X=[-19.0..+19.0], W_z=11.4m, Y_deck=2.45m, Bow sheer=3.00m)
    _add_contoured_barge_hull_x(bm, reg, -19.0, 19.0, 5.65, 2.45, 3.00)

    # 2. Ribbed Cargo Hold Coaming Walls (X=[-10.8..+13.2m], Z=[-4.65..+4.65m], Y=2.45..3.52m) + External Ribs!
    for sz in (-4.65, 4.65):
        add_box(bm, (1.20, 2.98, sz), (24.00, 1.08, 0.34), m_red, skip_bottom=True)
        add_box(bm, (1.20, 3.54, sz), (24.16, 0.12, 0.44), m_deck)
        for rx in (-9.6, -6.0, -2.4, 1.2, 4.8, 8.4, 12.0):
            add_box(bm, (rx, 2.96, sz + (0.24 if sz > 0 else -0.24)), (0.14, 0.98, 0.24), m_red)
    for cx in (-10.65, 13.05):
        add_box(bm, (cx, 2.98, 0.0), (0.34, 1.08, 9.50), m_red, skip_bottom=True)

    # 3. Sculpted Heaped Alluvial River Sand/Stone Cargo Mound inside Open Hold (Y=3.1..5.45m!)
    add_sand_mound(bm, -10.45, 12.85, -4.45, 4.45, 3.05, 2.38, nx=10, nz=5, mat_idx=m_sand, peaks=2)

    # 4. 10 Smooth Cylindrical Rubber Tire Fenders along Hull Sides & Bow + Deck Mooring Bollards + Bow Winch!
    for sz in (-5.68, 5.68):
        for fx in (-12.5, -5.5, 1.5, 8.5):
            add_torus(bm, (fx, 1.72, sz), 0.48, 0.20, axis="Z", maj_segs=8, min_segs=5, mat_idx=m_rub)
    for bz in (-1.20, 1.20):
        add_torus(bm, (18.92, 2.15, bz), 0.48, 0.20, axis="X", maj_segs=8, min_segs=5, mat_idx=m_rub)
    # Bow anchor windlass winch + 4 twin-post mooring bollards
    add_box(bm, (15.40, 3.05, 0.0), (1.35, 0.65, 1.65), m_dark)
    add_cyl(bm, (15.40, 3.15, 0.0), 0.34, 0.34, 2.20, axis="Z", segs=10, mat_idx=m_grey)
    for bx, bz in ((14.6, 3.6), (14.6, -3.6), (-17.6, 3.8), (-17.6, -3.8)):
        add_box(bm, (bx, 2.65, bz), (0.85, 0.16, 0.42), m_dark)
        add_cyl(bm, (bx - 0.22, 2.92, bz), 0.12, 0.12, 0.45, axis="Y", segs=6, mat_idx=m_dark)
        add_cyl(bm, (bx + 0.22, 2.92, bz), 0.12, 0.12, 0.45, axis="Y", segs=6, mat_idx=m_dark)

    # 5. Aft 2-Tier Glazed Vietnamese Wheelhouse (X=[-17.5..-12.2m], Y=2.45..8.50m) + Mast, Exhaust & Life Rings!
    # Lower crew cabin + recessed porthole/rectangular windows + side safety railings
    add_box(bm, (-14.95, 3.82, 0.0), (5.00, 2.74, 7.60), m_wht, bevel=0.07, skip_bottom=True)
    add_recessed_glaze_band(bm, (-14.95, 4.10, 3.80), 3.40, 0.86, 0.10, "+Z", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (-14.95, 4.10, -3.80), 3.40, 0.86, 0.10, "-Z", m_dark, m_glass, mullions=2)
    add_railing_run(bm, (-17.4, 5.20, 3.72), (-12.5, 5.20, 3.72), 0.90, 4, m_wht, r=0.03)
    add_railing_run(bm, (-17.4, 5.20, -3.72), (-12.5, 5.20, -3.72), 0.90, 4, m_wht, r=0.03)
    # 2 Bright Orange-Red Toroidal Life Rings mounted on cabin flanks!
    for sz in (-3.88, 3.88):
        add_torus(bm, (-13.20, 4.35, sz), 0.36, 0.09, axis="Z", maj_segs=8, min_segs=5, mat_idx=m_org)

    # Upper Bridge Wheelhouse with wrap-around dark reflective recessed glazing & cantilevered teal roof overhang!
    add_box(bm, (-14.70, 6.22, 0.0), (3.55, 2.10, 5.75), m_wht, bevel=0.06, skip_bottom=True)
    add_recessed_glaze_band(bm, (-12.92, 6.45, 0.0), 4.95, 1.04, 0.12, "+X", m_dark, m_glass, mullions=3)
    add_recessed_glaze_band(bm, (-14.65, 6.45, 2.88), 2.85, 1.04, 0.12, "+Z", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (-14.65, 6.45, -2.88), 2.85, 1.04, 0.12, "-Z", m_dark, m_glass, mullions=2)
    # Cantilevered marine teal roof overhang + bridge sun visor
    add_box(bm, (-14.45, 7.36, 0.0), (4.55, 0.22, 6.55), m_teal, bevel=0.05)
    # Angled cylindrical diesel exhaust funnel + navigation mast w/ cross-yard & beacons (up to Y=8.50m!)
    add_cyl(bm, (-16.25, 7.82, -1.45), 0.30, 0.24, 1.25, axis="Y", segs=12, mat_idx=m_org)
    add_cyl(bm, (-16.25, 8.35, -1.45), 0.16, 0.16, 0.32, axis="Y", segs=10, mat_idx=m_dark)
    add_strut(bm, (-13.60, 7.42, 0.0), (-14.10, 8.50, 0.0), 0.065, m_wht, sides=6)
    add_strut(bm, (-13.95, 8.15, -1.25), (-13.95, 8.15, 1.25), 0.04, m_wht, sides=4)
    add_cyl(bm, (-14.10, 8.54, 0.0), 0.09, 0.09, 0.14, axis="Y", segs=6, mat_idx=m_lit)
    add_box(bm, (-12.90, 7.22, 2.85), (0.18, 0.16, 0.14), m_tail)
    add_box(bm, (-12.90, 7.22, -2.85), (0.18, 0.16, 0.14), m_lit)

    return finalize_and_export(
        "Hero_RiverBarge_Cargo", bm, reg, "landmarks/hero_river_barge_cargo.glb",
        dirt_height_m=0.68, dirt_min=0.66, ao_strength=0.34, ground_dirt_tint=(0.86, 0.90, 0.86),
    )


def build_11_river_crane_barge() -> dict:
    """11. heroes/hero_river_crane_barge.glb (1,900-3,500 tris; W~11.8, H~16.0, D=36.0 along Z).
    Contoured marine steel barge hull + rubber fenders + aft glazed wheelhouse + detailed deck-mounted
    open-lattice marine jib crane w/ operator cab, hoist cables & clamshell grab + sand cargo hold!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_red = reg.idx("hull_rust_red")
    m_deck = reg.idx("deck_grey")
    m_wht = reg.idx("wh_white")
    m_teal = reg.idx("wh_teal")
    m_sand = reg.idx("cargo_sand")
    m_org = reg.idx("paint_orange")
    m_yel = reg.idx("paint_yellow")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_chr = reg.idx("chrome")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    # 1. Contoured Marine Steel Pontoon Hull along Z (W=11.6m, Z=[-18..+18m], Y_deck=2.20m)
    _add_contoured_barge_hull_z(bm, reg, -18.0, 18.0, 5.75, 2.20, 2.65, is_tug=False)
    # 8 Cylindrical Rubber Tire Fenders along hull flanks + Bow/Stern Bollards!
    for sx in (-5.78, 5.78):
        for fz in (-11.0, -3.5, 4.0, 11.0):
            add_torus(bm, (sx, 1.50, fz), 0.46, 0.19, axis="X", maj_segs=8, min_segs=5, mat_idx=m_rub)
    for bx, bz in ((-3.8, 15.2), (3.8, 15.2), (-3.8, -16.2), (3.8, -16.2)):
        add_box(bm, (bx, 2.38, bz), (0.44, 0.16, 0.85), m_dark)
        add_cyl(bm, (bx, 2.65, bz - 0.22), 0.11, 0.11, 0.44, axis="Y", segs=6, mat_idx=m_dark)
        add_cyl(bm, (bx, 2.65, bz + 0.22), 0.11, 0.11, 0.44, axis="Y", segs=6, mat_idx=m_dark)

    # 2. Aft Glazed Vietnamese Crew Wheelhouse (Z=[-15.6..-11.4m], Y=2.20..5.85m) + Life Rings & Exhaust!
    add_box(bm, (0.0, 3.60, -13.55), (6.50, 2.80, 3.95), m_wht, bevel=0.06, skip_bottom=True)
    add_recessed_glaze_band(bm, (0.0, 3.92, -11.58), 4.65, 1.12, 0.12, "+Z", m_dark, m_glass, mullions=3)
    add_recessed_glaze_band(bm, (-3.25, 3.92, -13.55), 2.40, 1.02, 0.10, "-X", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (3.25, 3.92, -13.55), 2.40, 1.02, 0.10, "+X", m_dark, m_glass, mullions=1)
    add_box(bm, (0.0, 5.08, -13.45), (7.10, 0.22, 4.55), m_teal, bevel=0.05)
    add_cyl(bm, (-1.85, 5.65, -14.65), 0.24, 0.20, 1.05, axis="Y", segs=10, mat_idx=m_org)
    add_strut(bm, (0.0, 5.18, -12.60), (0.0, 6.45, -12.60), 0.055, m_wht, sides=6)
    for sx in (-3.34, 3.34):
        add_torus(bm, (sx, 3.55, -14.80), 0.34, 0.085, axis="X", maj_segs=8, min_segs=5, mat_idx=m_org)

    # 3. Forward Ribbed Steel Sand Cargo Hopper Hold + Sculpted Alluvial River Sand Mound (Z=[+4.4..+14.0m])!
    for sx in (-4.15, 4.15):
        add_box(bm, (sx, 3.25, 9.25), (0.34, 2.15, 9.50), m_red, skip_bottom=True)
        for rz in (5.6, 8.0, 10.4, 12.8):
            add_strut(bm, (sx + (0.95 if sx > 0 else -0.95), 2.22, rz), (sx + (0.16 if sx > 0 else -0.16), 4.15, rz), 0.09, m_dark, sides=4)
    for cz in (4.55, 13.95):
        add_box(bm, (0.0, 3.25, cz), (8.60, 2.15, 0.34), m_red, skip_bottom=True)
    add_sand_mound(bm, -3.95, 3.95, 4.75, 13.75, 3.90, 2.02, nx=7, nz=7, mat_idx=m_sand, peaks=1)

    # 4. Detailed Deck-Mounted Open-Lattice Marine Jib Crane (Z=-4.2m, boom soaring to Y=15.9m, Z=+8.5m)!
    # Heavy bolted pedestal column + circular deck collar + service platform w/ railing
    add_cyl(bm, (0.0, 3.35, -4.20), 1.72, 1.55, 2.35, axis="Y", segs=16, mat_idx=m_dark)
    add_cyl(bm, (0.0, 4.65, -4.20), 1.65, 1.65, 0.42, axis="Y", segs=16, mat_idx=m_grey)
    # Rotating safety-orange crane machinery house + counterweight + exhaust + glazed side operator cab!
    add_box(bm, (0.0, 6.02, -4.85), (3.45, 2.48, 4.85), m_org, bevel=0.08)
    add_box(bm, (0.0, 5.85, -7.25), (3.25, 1.85, 0.95), m_dark, bevel=0.06)
    add_cyl(bm, (-1.15, 7.65, -6.10), 0.14, 0.13, 0.95, axis="Y", segs=8, mat_idx=m_chr)
    # Offset right-front glazed operator cab (+X, +Z side of machinery house)
    add_box(bm, (1.58, 6.18, -2.75), (1.26, 2.02, 1.82), m_yel, bevel=0.05)
    add_recessed_glaze_band(bm, (1.58, 6.26, -1.84), 1.02, 1.48, 0.08, "+Z", m_dark, m_glass, mullions=1)
    add_recessed_glaze_band(bm, (2.21, 6.26, -2.75), 1.45, 1.48, 0.08, "+X", m_dark, m_glass, mullions=1)
    add_box(bm, (1.58, 7.26, -2.10), (0.28, 0.14, 0.12), m_lit)

    # Twin-Leg A-Frame Gantry Mast (Y=7.2..10.8m) + 8-Bay 4-Chord Open-Lattice Orange Jib Boom!
    for sx in (-1.22, 1.22):
        add_strut(bm, (sx, 7.22, -5.95), (sx * 0.28, 10.75, -5.45), 0.16, m_org, sides=4, cap=True)
        add_strut(bm, (sx, 7.22, -3.75), (sx * 0.28, 10.75, -5.45), 0.14, m_org, sides=4, cap=True)
        add_cyl(bm, (sx * 0.30, 10.75, -5.45), 0.36, 0.36, 0.12, axis="X", segs=10, mat_idx=m_grey)
    add_cyl(bm, (0.0, 11.15, -5.45), 0.10, 0.09, 0.20, axis="Y", segs=8, mat_idx=m_tail)

    p0 = Vector((0.0, 5.45, -2.40))
    p1 = Vector((0.0, 15.85, 8.45))
    add_lattice_boom(
        bm, p0, p1, 1.56, 1.32, 0.82, 0.72, bays=8,
        mat_chord=m_org, mat_lace=m_yel, chord_r=0.11, lace_r=0.056, four_chord=True,
    )
    # Boom tip head pulley sheaves + twin luffing & hoist wire cables + Hinged Open-Jaw Clamshell Grab!
    add_box(bm, (0.0, 15.88, 8.50), (1.02, 0.56, 0.76), m_dark, bevel=0.04)
    for sx in (-0.28, 0.28):
        add_cyl(bm, (sx, 15.88, 8.65), 0.38, 0.38, 0.12, axis="X", segs=10, mat_idx=m_grey)
        add_strut(bm, (sx, 10.75, -5.40), (sx, 15.80, 8.40), 0.04, m_grey, sides=4)
        add_strut(bm, (sx, 15.80, 8.65), (sx, 9.15, 8.65), 0.038, m_grey, sides=4)
    # Detailed suspended open-jaw steel clamshell grab hovering right over sand hopper!
    gy, gz = 8.45, 8.65
    add_box(bm, (0.0, gy + 0.65, gz), (1.08, 0.38, 0.62), m_yel, bevel=0.04)
    for sz in (-0.46, 0.46):
        add_box(bm, (0.0, gy - 0.32, gz + sz), (1.62, 1.04, 0.62), m_dark, bevel=0.05, local_euler_deg=(28.0 if sz > 0 else -28.0, 0.0, 0.0))
        add_strut(bm, (0.0, gy + 0.52, gz), (0.0, gy - 0.05, gz + sz * 1.48), 0.05, m_grey, sides=4)

    return finalize_and_export(
        "Hero_River_CraneBarge", bm, reg, "heroes/hero_river_crane_barge.glb",
        dirt_height_m=0.68, dirt_min=0.66, ao_strength=0.34, ground_dirt_tint=(0.86, 0.90, 0.86),
    )


def build_12_river_tug_barge() -> dict:
    """12. heroes/hero_river_tug_barge.glb (2,000-3,500 tris; W~10.9, H=7.80, D~38.2 along Z).
    Detailed twin-funnel marine pusher tugboat (aft -Z) with rounded rubber bow push-fenders,
    stepped 2-deck glazed wheelhouse, radar mast & life rings pushing a contoured steel cargo barge (+Z)!
    """
    tku.clear_blender_scene()
    pal = get_machinery_palette()
    reg = MatRegistry(pal)
    bm = bmesh.new()

    m_red = reg.idx("hull_rust_red")
    m_deck = reg.idx("deck_grey")
    m_wht = reg.idx("wh_white")
    m_teal = reg.idx("wh_teal")
    m_sand = reg.idx("cargo_sand")
    m_org = reg.idx("paint_orange")
    m_yel = reg.idx("paint_yellow")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_rub = reg.idx("rubber")
    m_lit = reg.idx("lights")
    m_tail = reg.idx("taillights")

    # =========================================================================
    # PART A: PUSHED CONTOURED STEEL CARGO BARGE (Forward Z in [-7.6..+19.0m])
    # =========================================================================
    _add_contoured_barge_hull_z(bm, reg, -7.60, 19.00, 5.25, 2.25, 2.75, is_tug=False)
    # Ribbed cargo coaming walls (Z in [-5.8..+13.2m], X in [-4.35..+4.35m]) + external brace stiffeners!
    for sx in (-4.35, 4.35):
        add_box(bm, (sx, 2.78, 3.70), (0.32, 1.06, 19.00), m_red, skip_bottom=True)
        add_box(bm, (sx, 3.34, 3.70), (0.42, 0.12, 19.12), m_deck)
        for rz in (-4.2, -0.4, 3.4, 7.2, 11.0):
            add_box(bm, (sx + (0.22 if sx > 0 else -0.22), 2.76, rz), (0.22, 0.96, 0.14), m_red)
    for cz in (-5.65, 13.05):
        add_box(bm, (0.0, 2.78, cz), (9.00, 1.06, 0.32), m_red, skip_bottom=True)
    # Natural undulating twin-ridge alluvial river sand/stone cargo mound!
    add_sand_mound(bm, -4.15, 4.15, -5.45, 12.85, 2.85, 2.30, nx=6, nz=10, mat_idx=m_sand, peaks=2)

    # Rounded Black Rubber Bow & Flank Tire Fenders + Bow Mooring Winch & Bollards on Barge!
    for bx in (-1.25, 0.0, 1.25):
        add_torus(bm, (bx, 1.90, 19.06), 0.44, 0.18, axis="Z", maj_segs=8, min_segs=5, mat_idx=m_rub)
    for sx in (-5.30, 5.30):
        for fz in (-2.5, 4.5, 11.5):
            add_torus(bm, (sx, 1.56, fz), 0.44, 0.18, axis="X", maj_segs=8, min_segs=5, mat_idx=m_rub)
    add_box(bm, (0.0, 2.76, 15.65), (1.45, 0.56, 1.15), m_dark)

    # =========================================================================
    # PART B: DETAILED TWIN-FUNNEL MARINE PUSHER TUGBOAT (Aft Z in [-19.0..-7.7m])
    # =========================================================================
    _add_contoured_barge_hull_z(bm, reg, -19.00, -7.75, 4.25, 2.20, 2.55, is_tug=True)
    # Twin Heavy Vertical Steel Pushing Knees coupled to Barge Stern w/ Rounded Rubber Push-Fenders!
    for kx in (-1.95, 1.95):
        add_box(bm, (kx, 2.52, -7.88), (0.68, 2.38, 0.62), m_dark)
        for fy in (1.75, 2.55, 3.25):
            add_cyl(bm, (kx, fy, -7.56), 0.28, 0.28, 0.72, axis="X", segs=8, mat_idx=m_rub)
    # 6 Rounded Rubber Side Tire Fenders around Pusher Tug Hull + Tow Mooring Winch!
    for sx in (-4.32, 4.32):
        for fz in (-16.2, -12.6, -9.2):
            add_torus(bm, (sx, 1.52, fz), 0.42, 0.18, axis="X", maj_segs=8, min_segs=5, mat_idx=m_rub)
    # Wrap-around rounded stern rubber bumper rail
    add_box(bm, (0.0, 1.72, -19.02), (5.60, 0.46, 0.34), m_rub, bevel=0.10)

    # Stepped 2-Deck Glazed Tugboat Wheelhouse (Deck 1: Y=2.2..4.4m, Deck 2 Bridge: Y=4.4..6.55m)
    # Deck 1: White crew accommodation house + recessed side windows + deck handrails + 2 orange life rings!
    add_box(bm, (0.0, 3.30, -13.10), (5.80, 2.22, 6.20), m_wht, bevel=0.07, skip_bottom=True)
    add_box(bm, (0.0, 2.45, -13.10), (5.92, 0.34, 6.32), m_teal)
    add_recessed_glaze_band(bm, (-2.90, 3.55, -12.80), 3.60, 0.74, 0.10, "-X", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (2.90, 3.55, -12.80), 3.60, 0.74, 0.10, "+X", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (0.0, 3.55, -10.00), 4.10, 0.74, 0.10, "+Z", m_dark, m_glass, mullions=2)
    for sx in (-2.98, 2.98):
        add_torus(bm, (sx, 3.38, -15.30), 0.34, 0.085, axis="X", maj_segs=8, min_segs=5, mat_idx=m_org)
    # Upper deck safety perimeter railings
    add_railing_run(bm, (-2.82, 4.42, -16.10), (-2.82, 4.42, -10.10), 0.88, 4, m_wht, r=0.028)
    add_railing_run(bm, (2.82, 4.42, -16.10), (2.82, 4.42, -10.10), 0.88, 4, m_wht, r=0.028)
    add_railing_run(bm, (-2.82, 4.42, -16.10), (2.82, 4.42, -16.10), 0.88, 4, m_wht, r=0.028)

    # Deck 2: Panoramic Glazed Elevated Bridge Wheelhouse + Cantilevered Teal Roof Overhang!
    add_box(bm, (0.0, 5.42, -12.15), (4.45, 2.02, 3.85), m_wht, bevel=0.06, skip_bottom=True)
    add_recessed_glaze_band(bm, (0.0, 5.65, -10.22), 3.85, 0.96, 0.12, "+Z", m_dark, m_glass, mullions=3)
    add_recessed_glaze_band(bm, (-2.22, 5.65, -12.15), 3.05, 0.96, 0.12, "-X", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (2.22, 5.65, -12.15), 3.05, 0.96, 0.12, "+X", m_dark, m_glass, mullions=2)
    add_recessed_glaze_band(bm, (0.0, 5.65, -14.08), 3.20, 0.82, 0.10, "-Z", m_dark, m_glass, mullions=2)
    # Cantilevered marine teal roof slab + forward sun visor
    add_box(bm, (0.0, 6.50, -11.95), (5.05, 0.22, 4.55), m_teal, bevel=0.05)

    # Twin Signature Angled Cylindrical Marine Exhaust Funnels (Orange + Dark-Steel Cowl Bands!)
    for fx in (-1.45, 1.45):
        add_cyl(bm, (fx, 5.62, -15.05), 0.48, 0.36, 2.35, axis="Y", segs=12, mat_idx=m_org)
        add_cyl(bm, (fx, 6.55, -15.05), 0.39, 0.37, 0.34, axis="Y", segs=12, mat_idx=m_dark)
        add_cyl(bm, (fx, 6.95, -15.05), 0.18, 0.16, 0.56, axis="Y", segs=8, mat_idx=m_grey)

    # Radar & Navigation Mast w/ Rotating T-Bar Scanner + Navigation Beacons (exact H=7.80m!)
    add_strut(bm, (0.0, 6.58, -11.65), (0.0, 7.75, -12.05), 0.07, m_wht, sides=6)
    add_strut(bm, (-0.55, 6.58, -12.25), (0.0, 7.45, -11.95), 0.045, m_wht, sides=4)
    add_strut(bm, (0.55, 6.58, -12.25), (0.0, 7.45, -11.95), 0.045, m_wht, sides=4)
    add_strut(bm, (-1.15, 7.42, -11.95), (1.15, 7.42, -11.95), 0.04, m_wht, sides=4)
    # Radar scanner bar + masthead light + port/starboard navigation lights
    add_box(bm, (0.0, 7.12, -11.62), (1.05, 0.12, 0.16), m_yel, bevel=0.02)
    add_cyl(bm, (0.0, 7.78, -12.05), 0.09, 0.09, 0.14, axis="Y", segs=6, mat_idx=m_lit)
    add_box(bm, (-2.38, 6.32, -10.35), (0.16, 0.16, 0.18), m_tail)
    add_box(bm, (2.38, 6.32, -10.35), (0.16, 0.16, 0.18), m_lit)

    return finalize_and_export(
        "Hero_River_TugBarge", bm, reg, "heroes/hero_river_tug_barge.glb",
        dirt_height_m=0.68, dirt_min=0.66, ao_strength=0.34, ground_dirt_tint=(0.86, 0.90, 0.86),
    )


# ===========================================================================
# 6. CYCLES SUNLIT QA CONTACT SHEET RENDERER (1920x1080 -> _staging/world_vn_qa/)
# ===========================================================================

def _setup_cycles_sunlit_scene(water_mode: bool = False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.15

    # Warm sunlit Vietnamese tropical sky world
    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(38.0)
    sky.sun_rotation = math.radians(42.0)
    sky.air_density = 1.15
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Crisp afternoon tropical sunlight + soft sky fill
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.8
    sun_d.angle = math.radians(1.2)
    sun_d.color = (1.0, 0.96, 0.89)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(48.0), math.radians(12.0), math.radians(-38.0)), "XYZ")

    # Studio asphalt/concrete pad OR Dong Nai river water surface at Z = 0.0
    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=1, y_segments=1, size=220.0)
    m_g = bpy.data.meshes.new("QA_Ground_Mesh")
    bm_g.to_mesh(m_g)
    bm_g.free()
    if water_mode:
        mat_g = make_solid_mat("qa_river_water", (0.045, 0.115, 0.115), 0.14, 0.05, specular=0.72)
    else:
        mat_g = make_solid_mat("qa_asphalt_stage", (0.18, 0.185, 0.19), 0.86, 0.00, specular=0.22)
    m_g.materials.append(mat_g)
    obj_g = bpy.data.objects.new("QA_Ground", m_g)
    obj_g.location = (0.0, 0.0, -0.015)
    bpy.context.collection.objects.link(obj_g)


def _wire_vertex_color_for_cycles(objs):
    """Multiply glTF COLOR_0 baked AO into Base Color inside Cycles so QA matches Godot Live Vulkan."""
    for obj in objs:
        if obj.type != "MESH" or obj.data is None:
            continue
        if not obj.data.color_attributes:
            continue
        cname = obj.data.color_attributes[0].name
        for mat in obj.data.materials:
            if mat is None or not mat.use_nodes or mat.name in PRESERVE_WHITE_MATS:
                continue
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            bc_in = bsdf.inputs["Base Color"]
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = cname
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            if bc_in.is_linked:
                src_sock = bc_in.links[0].from_socket
                nt.links.remove(bc_in.links[0])
                nt.links.new(src_sock, mix.inputs["A"])
            else:
                mix.inputs["A"].default_value = tuple(bc_in.default_value)
            nt.links.new(vc.outputs["Color"], mix.inputs["B"])
            nt.links.new(mix.outputs["Result"], bc_in)


def _render_single_tile(glb_rel: str, tile_w: int, tile_h: int, azim_deg: float, elev_deg: float, zoom: float, water_mode: bool, tmp_png: str, focus_shift=(0.0, 0.0, 0.0)):
    tku.clear_blender_scene()
    _setup_cycles_sunlit_scene(water_mode=water_mode)

    fp = os.path.join(WORLD_VN_DIR, *glb_rel.split("/"))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=fp)
    new_objs = [o for o in bpy.data.objects if o not in before]
    _wire_vertex_color_for_cycles(new_objs)

    # Compute world AABB of imported asset in Blender coords
    xs, ys, zs = [], [], []
    for o in new_objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            wc = o.matrix_world @ Vector(c)
            xs.append(wc.x)
            ys.append(wc.y)
            zs.append(wc.z)
    cx = 0.5 * (min(xs) + max(xs)) + focus_shift[0]
    cy = 0.5 * (min(ys) + max(ys)) + focus_shift[1]
    cz = 0.5 * (min(zs) + max(zs)) + focus_shift[2]
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    rad = max(1.5, 0.5 * math.sqrt(dx * dx + dy * dy + dz * dz))

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam_d.lens = 42.0
    cam_d.clip_start = 0.1
    cam_d.clip_end = 1000.0
    cam_o = bpy.data.objects.new("QA_Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    bpy.context.scene.camera = cam_o

    dist = (rad * 2.55) / max(0.35, zoom)
    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    target = Vector((cx, cy, cz))
    cam_pos = target + Vector((
        dist * math.cos(el) * math.cos(az),
        dist * math.cos(el) * math.sin(az),
        dist * math.sin(el),
    ))
    cam_o.location = cam_pos
    direction = (target - cam_pos).normalized()
    cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    scene = bpy.context.scene
    scene.render.resolution_x = tile_w
    scene.render.resolution_y = tile_h
    scene.render.resolution_percentage = 100
    scene.render.filepath = tmp_png
    bpy.ops.render.render(write_still=True)

    img = bpy.data.images.load(tmp_png)
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((tile_h, tile_w, 4))
    bpy.data.images.remove(img)
    return arr


def _save_contact_sheet(tiles_rgba, cols: int, rows: int, out_png: str):
    """Composite row-major (H, W, 4) float32 RGBA tiles cleanly into a 1920x1080 PNG via bpy.data.images."""
    th, tw, _ = tiles_rgba[0].shape
    full_w = tw * cols
    full_h = th * rows
    canvas = np.zeros((full_h, full_w, 4), dtype=np.float32)
    canvas[:, :, 3] = 1.0

    # Blender images store row 0 at BOTTOM! So row r=0 (top row of grid) goes to y=[full_h-th .. full_h]
    for idx, tile in enumerate(tiles_rgba):
        r = idx // cols
        c = idx % cols
        y0 = (rows - 1 - r) * th
        x0 = c * tw
        canvas[y0:y0 + th, x0:x0 + tw, :] = tile
        # Crisp 2px dark divider border between tiles
        canvas[y0:y0 + 2, x0:x0 + tw, :3] = 0.08
        canvas[y0 + th - 2:y0 + th, x0:x0 + tw, :3] = 0.08
        canvas[y0:y0 + th, x0:x0 + 2, :3] = 0.08
        canvas[y0:y0 + th, x0 + tw - 2:x0 + tw, :3] = 0.08

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    out_img = bpy.data.images.new("QA_Composite", width=full_w, height=full_h, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_png
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[QA SHEET] Saved {out_png} ({full_w}x{full_h}, {os.path.getsize(out_png)/1024:.1f} KB)")


def render_qa_contact_sheets():
    """Render both mandatory 1920x1080 Cycles sunlit QA contact sheets into _staging/world_vn_qa/."""
    os.makedirs(QA_DIR, exist_ok=True)
    tmp_tile = os.path.join(QA_DIR, "_tmp_v0215_tile.png")

    # Sheet 1: 9 Heavy Machinery, Port Cranes & Compound Yards (3x3 @ 640x360 = 1920x1080)
    sheet1_specs = [
        ("props/prop_vn_reach_stacker_port.glb",       -52.0, 22.0, 1.04),
        ("props/prop_vn_tower_crane.glb",              -58.0, 14.0, 0.72),
        ("heroes/hero_port_jib_crane_yellow.glb",      -38.0, 15.0, 0.74),
        ("landmarks/hero_port_jib_crane_pair.glb",     -38.0, 15.0, 0.74),
        ("heroes/hero_rtg_gantry_crane_orange.glb",    -52.0, 18.0, 0.76),
        ("buildings/kit_vn_excavator_yard_orange.glb", -62.0, 25.0, 1.15),
        ("buildings/kit_vn_excavator_yard_teal.glb",   -62.0, 25.0, 1.15),
        ("buildings/kit_vn_truck_showroom_lot.glb",    -64.0, 24.0, 1.15),
        ("buildings/kit_vn_warehouse_rusty_crane.glb", -56.0, 23.0, 1.06),
    ]
    tiles1 = []
    for rel, az, el, zm in sheet1_specs:
        print(f"[QA 1/2] Rendering tile: {rel}")
        tiles1.append(_render_single_tile(rel, 640, 360, az, el, zm, water_mode=False, tmp_png=tmp_tile))
    _save_contact_sheet(tiles1, 3, 3, os.path.join(QA_DIR, "v0215_machinery_cranes_qa.png"))

    # Sheet 2: 3 Dong Nai River Barges from 3/4 oblique bridge-deck views + close-up hero (2x2 @ 960x540 = 1920x1080)
    sheet2_specs = [
        ("landmarks/hero_river_barge_cargo.glb", -55.0, 24.0, 1.08, (0.0, 0.0, 0.0)),
        ("heroes/hero_river_crane_barge.glb",    -34.0, 22.0, 0.96, (0.0, 0.0, 0.0)),
        ("heroes/hero_river_tug_barge.glb",      -34.0, 22.0, 1.06, (0.0, 0.0, 0.0)),
        ("heroes/hero_river_tug_barge.glb",      -42.0, 18.0, 2.35, (0.0, 11.5, 1.8)),  # Close-up on twin-funnel tugboat wheelhouse!
    ]
    tiles2 = []
    for rel, az, el, zm, sh in sheet2_specs:
        print(f"[QA 2/2] Rendering river tile: {rel} (zoom={zm})")
        tiles2.append(_render_single_tile(rel, 960, 540, az, el, zm, water_mode=True, tmp_png=tmp_tile, focus_shift=sh))
    _save_contact_sheet(tiles2, 2, 2, os.path.join(QA_DIR, "v0215_river_barges_qa.png"))

    if os.path.isfile(tmp_tile):
        os.remove(tmp_tile)


# ===========================================================================
# 7. MAIN ENTRYPOINT & FULL AUDIT TABLE
# ===========================================================================

def main():
    args = sys.argv[1:]
    qa_only = "--qa-only" in args
    skip_qa = "--skip-qa" in args

    builders = [
        ("props/prop_vn_reach_stacker_port.glb",       build_01_reach_stacker_port),
        ("props/prop_vn_tower_crane.glb",              build_02_tower_crane),
        ("heroes/hero_port_jib_crane_yellow.glb",      build_03_port_jib_crane_yellow),
        ("landmarks/hero_port_jib_crane_pair.glb",     build_04_port_jib_crane_pair),
        ("heroes/hero_rtg_gantry_crane_orange.glb",    build_05_rtg_gantry_crane_orange),
        ("buildings/kit_vn_excavator_yard_orange.glb", build_06_excavator_yard_orange),
        ("buildings/kit_vn_excavator_yard_teal.glb",   build_07_excavator_yard_teal),
        ("buildings/kit_vn_truck_showroom_lot.glb",    build_08_truck_showroom_lot),
        ("buildings/kit_vn_warehouse_rusty_crane.glb", build_09_warehouse_rusty_crane),
        ("landmarks/hero_river_barge_cargo.glb",       build_10_river_barge_cargo),
        ("heroes/hero_river_crane_barge.glb",          build_11_river_crane_barge),
        ("heroes/hero_river_tug_barge.glb",            build_12_river_tug_barge),
    ]

    results = {}
    errors = []
    if not qa_only:
        print("=== BUILDING ALL 12 REV 6.4 MACHINERY, PORT CRANE, COMPOUND YARD & RIVER BARGE GLBs ===")
        for rel, fn in builders:
            info = fn()
            results[rel] = info
            spec = ASSET_SPECS[rel]
            tris = info["tris"]
            ax, ay, az = info["aabb"]["x"], info["aabb"]["y"], info["aabb"]["z"]
            w, h, d = ax[1] - ax[0], ay[1] - ay[0], az[1] - az[0]
            ow, oh, od = spec["orig_dims"]
            if not (spec["min_tris"] <= tris <= spec["max_tris"]):
                errors.append(f"[POLY] {rel}: {tris} tris outside [{spec['min_tris']}..{spec['max_tris']}]")
            if abs(ay[0]) > 0.015:
                errors.append(f"[GROUND] {rel}: min_Y={ay[0]:.4f} != 0.000")
            for lbl, nv, ov in (("W", w, ow), ("H", h, oh), ("D", d, od)):
                if abs(nv - ov) / max(0.5, ov) > 0.14:
                    errors.append(f"[DIM] {rel}: {lbl}={nv:.2f}m deviates >14% from orig {ov:.2f}m")

        print("\n=== SUMMARY TABLE (12 REV 6.4 ASSETS) ===")
        for rel, _ in builders:
            info = results[rel]
            spec = ASSET_SPECS[rel]
            ax, ay, az = info["aabb"]["x"], info["aabb"]["y"], info["aabb"]["z"]
            w, h, d = ax[1] - ax[0], ay[1] - ay[0], az[1] - az[0]
            print(
                f"  {rel:44s} | {spec['orig_tris']:3d}->{info['tris']:4d} tris [{spec['min_tris']}..{spec['max_tris']}] | "
                f"{info['bytes']/1024:6.1f} KB | {w:4.1f}x{h:4.1f}x{d:4.1f}m | Y0={ay[0]:.3f} | mats={len(info['mats'])}"
            )

        if errors:
            print("\n[WARN/FAIL] Constraint mismatches detected:")
            for e in errors:
                print("  -", e)

    if not skip_qa:
        print("\n=== RENDERING 2x 1920x1080 CYCLES SUNLIT QA CONTACT SHEETS ===")
        render_qa_contact_sheets()

    if errors:
        sys.exit(1)
    print("\n[PASS] ALL 12 REV 6.4 MACHINERY, CRANE, YARD & RIVER BARGE GLBs BUILT & VERIFIED 100%!")


if __name__ == "__main__":
    main()
