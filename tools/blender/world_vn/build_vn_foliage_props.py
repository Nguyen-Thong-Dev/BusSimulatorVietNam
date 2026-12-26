#!/usr/bin/env python3
"""Blender 5.3 Builder for Lowland Biome Foliage & Vietnamese Street Props (v0.2.0).

Exports 3 Foliage GLBs (assets/world_vn/foliage/, strictly alphaMode="MASK", doubleSided=true, ZERO BLEND):
  1. tree_vn_urban_shade.glb     (8.5-9.5m Saigon shade tree, <= 900 tris)
  2. tree_vn_banana_cluster.glb  (3.8-4.2m VN roadside banana grove cluster, <= 600 tris)
  3. shrub_vn_roadside.glb       (1.4-1.6m tropical roadside bush / elephant grass clump, <= 300 tris)

Exports 2 Street Prop GLBs (assets/world_vn/props/):
  4. prop_vn_utility_pole.glb    (9.5m VN concrete electric pole + crossbars + insulators + LED lamp arm, <= 500 tris)
  5. prop_vn_roadwork_barrier.glb(4.0m wide striped red-white VN roadwork barrier + reflective warning sign, <= 300 tris)

NEVER calls bpy.ops.wm.read_factory_settings().
"""

import math
import os
import sys
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import glb_common as gc

# UV Rects for 1024x1024 vn_foliage_atlas_rgba.png
UV_FOL_SHADE_BRANCH = gc.uv_rect(  8,   8, 504, 504, 1024, 2)
UV_FOL_BANANA_LEAF  = gc.uv_rect(516,   8,1016, 508, 1024, 2)
UV_FOL_SHRUB_CLUMP  = gc.uv_rect(  8, 516, 504,1016, 1024, 2)
UV_FOL_INNER_CROWN  = gc.uv_rect(520, 520,1016,1016, 1024, 2)

# UV Rects for 512x512 vn_foliage_bark_albedo.jpg
UV_BARK_TREE   = gc.uv_rect(  4,   4, 250, 508, 512, 2)
UV_BARK_BANANA = gc.uv_rect(260,   4, 508, 508, 512, 2)

# UV Rects for 1024x1024 vn_concrete_arch_* & vn_landmarks_signs_*
UV_POLE_CONC_BAND = gc.uv_rect(516, 772, 764,1020, 1024, 2)
UV_CONC_PLAIN     = gc.uv_rect(  8,   8, 504, 504, 1024, 2)
UV_STEEL_GALV     = gc.uv_rect(520, 520,1016, 760, 1024, 2)
UV_LED_WARM       = gc.uv_rect(772, 772,1016, 892, 1024, 2)
UV_LED_AMBER      = gc.uv_rect(772, 900,1016,1016, 1024, 2)

UV_BARRIER_WARN   = gc.uv_rect(678, 502,1022, 754, 1024, 2)
UV_BARRIER_STRIPE = gc.uv_rect(678, 766,1022,1022, 1024, 2)


def make_foliage_mask_mat():
    return gc.make_pbr_mat(
        name="mat_vn_foliage_mask",
        albedo_file="vn_foliage_atlas_rgba.png",
        metallic=0.0,
        roughness=0.68,
        use_alpha=True,
        double_sided=True,
    )


def make_bark_mat():
    return gc.make_pbr_mat(
        name="mat_vn_foliage_bark",
        albedo_file="vn_foliage_bark_albedo.jpg",
        metallic=0.0,
        roughness=0.88,
    )


def add_curved_foliage_card(
    bm,
    center_g: tuple,
    width: float,
    height: float,
    yaw_rad: float,
    pitch_rad: float,
    arch_depth: float,
    uv_box: tuple,
    mat_idx: int = 1,
    nx: int = 2,
    ny: int = 2,
):
    """Add a gently dome-curved foliage cluster card (nx x ny quads) oriented at (yaw, pitch)."""
    u0, v0, u1, v1 = uv_box
    cx, cy, cz = center_g
    # Local basis in Godot space: right (X'), up (Y'), normal (Z')
    cyaw, syaw = math.cos(yaw_rad), math.sin(yaw_rad)
    cp, sp = math.cos(pitch_rad), math.sin(pitch_rad)

    right = Vector((cyaw, 0.0, -syaw))
    fwd = Vector((syaw, 0.0, cyaw))
    up_t = Vector((fwd.x * (-sp), cp, fwd.z * (-sp)))
    nrm_t = Vector((fwd.x * cp, sp, fwd.z * cp))

    grid = []
    for iy in range(ny + 1):
        ty = iy / ny
        row = []
        for ix in range(nx + 1):
            tx = ix / nx
            lx = (tx - 0.5) * width
            ly = (ty - 0.15) * height
            # Subtle organic dome bend outward at center, drooping gently toward edges
            bend = arch_depth * (1.0 - 2.0 * ((tx - 0.5) ** 2 + (ty - 0.5) ** 2))
            p = Vector((cx, cy, cz)) + right * lx + up_t * ly + nrm_t * bend
            row.append(bm.verts.new(gc.g2b(p.x, p.y, p.z)))
        grid.append(row)

    uv_layer = bm.loops.layers.uv.verify()
    for iy in range(ny):
        tv0 = v0 + (v1 - v0) * (iy / ny)
        tv1 = v0 + (v1 - v0) * ((iy + 1) / ny)
        for ix in range(nx):
            tu0 = u0 + (u1 - u0) * (ix / nx)
            tu1 = u0 + (u1 - u0) * ((ix + 1) / nx)
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv


# ---------------------------------------------------------------------------
# 1. tree_vn_urban_shade.glb — 9.0m Lush Saigon Shade Tree (Cay Sao Den / Bang Lang)
# ---------------------------------------------------------------------------
def build_tree_urban_shade():
    gc.clear_scene_safely()
    m_bark = make_bark_mat()         # mat_idx = 0
    m_leaf = make_foliage_mask_mat() # mat_idx = 1
    bm = bmesh.new()

    # Main trunk rising organically from Y = 0.0 to crotch Y = 3.55m (buttressed base flare)
    trunk_pts = [
        (0.00, 0.00, 0.00),
        (0.03, 0.65, 0.02),
        (0.08, 1.85, 0.05),
        (0.05, 3.10, -0.02),
        (0.02, 3.65, -0.04),
    ]
    trunk_r = [0.36, 0.25, 0.22, 0.20, 0.17]
    gc.bm_add_tube_uv_g(bm, trunk_pts, trunk_r, segs=7, mat_idx=0, uv_box=UV_BARK_TREE, cap=True)

    # 4 spreading primary wooden scaffold limbs rising into the canopy crown
    limb_specs = [
        (0.25, 2.05, 5.95),
        (1.75, 2.25, 5.75),
        (3.35, 2.15, 6.10),
        (4.85, 1.95, 5.65),
    ]
    for ang, reach, top_y in limb_specs:
        dx, dz = math.cos(ang), math.sin(ang)
        pts = [
            (0.02, 3.45, -0.04),
            (dx * reach * 0.45, 4.65, dz * reach * 0.45),
            (dx * reach, top_y, dz * reach),
        ]
        gc.bm_add_tube_uv_g(bm, pts, [0.13, 0.095, 0.055], segs=5, mat_idx=0, uv_box=UV_BARK_TREE, cap=True)

    # Rich Multi-Tier Leafy Dome Canopy (Y = 3.6 .. 9.1m, ~6.4m wide spread)
    # Tier 1: Lower outer skirt (7 angled bough cards)
    for i in range(7):
        ang = (2.0 * math.pi * i / 7.0) + 0.15
        rad = 1.95
        cx = math.cos(ang) * rad
        cz = math.sin(ang) * rad
        cy = 4.35 + (i % 2) * 0.35
        add_curved_foliage_card(
            bm, (cx, cy, cz), width=3.15, height=2.95,
            yaw_rad=ang + math.pi * 0.5, pitch_rad=math.radians(24.0),
            arch_depth=0.45, uv_box=UV_FOL_SHADE_BRANCH, mat_idx=1, nx=2, ny=2,
        )

    # Tier 2: Mid lush crown ring (7 cards rotated half-step)
    for i in range(7):
        ang = (2.0 * math.pi * (i + 0.5) / 7.0)
        rad = 1.50
        cx = math.cos(ang) * rad
        cz = math.sin(ang) * rad
        cy = 5.85 + (i % 2) * 0.30
        add_curved_foliage_card(
            bm, (cx, cy, cz), width=3.05, height=2.85,
            yaw_rad=ang + math.pi * 0.5, pitch_rad=math.radians(38.0),
            arch_depth=0.48, uv_box=UV_FOL_SHADE_BRANCH, mat_idx=1, nx=2, ny=2,
        )

    # Tier 3: Upper sun-kissed dome cap (5 cards + 3 dense crossed inner crown fillers!)
    for i in range(5):
        ang = (2.0 * math.pi * i / 5.0) + 0.3
        rad = 0.78
        cx = math.cos(ang) * rad
        cz = math.sin(ang) * rad
        add_curved_foliage_card(
            bm, (cx, 7.15, cz), width=2.65, height=2.30,
            yaw_rad=ang + math.pi * 0.5, pitch_rad=math.radians(52.0),
            arch_depth=0.42, uv_box=UV_FOL_INNER_CROWN, mat_idx=1, nx=2, ny=2,
        )
    # 3 Vertical/Crossed Dense Core Canopy Cards eliminating any see-through hollow center
    for i in range(3):
        ang = math.pi * i / 3.0
        add_curved_foliage_card(
            bm, (0.0, 4.90, 0.0), width=4.20, height=3.85,
            yaw_rad=ang, pitch_rad=0.0,
            arch_depth=0.25, uv_box=UV_FOL_INNER_CROWN, mat_idx=1, nx=2, ny=2,
        )

    # Ensure trunk base rests strictly flush at Y >= 0.0
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0

    out_path = os.path.join(gc.FOLIAGE_DIR, "tree_vn_urban_shade.glb")
    return gc.export_world_glb(
        "Tree_VN_UrbanShade", bm, [m_bark, m_leaf], out_path,
        smooth=True, recalc_normals=False,
        foliage_mask_mats={"mat_vn_foliage_mask": 0.28},
    )


# ---------------------------------------------------------------------------
# 2. tree_vn_banana_cluster.glb — 4.0m Vietnamese Roadside Banana Grove Cluster
# ---------------------------------------------------------------------------
def build_tree_banana_cluster():
    gc.clear_scene_safely()
    m_bark = make_bark_mat()         # mat_idx = 0
    m_leaf = make_foliage_mask_mat() # mat_idx = 1
    bm = bmesh.new()

    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = UV_FOL_BANANA_LEAF
    um = 0.5 * (u0 + u1)

    # 4 clustered curved banana pseudostems grounded cleanly at Y = 0.0 (total height ~4.0m!)
    stems = [
        # (bx, bz, lean_x, lean_z, height, r_base, n_leaves, yaw_offset)
        ( 0.00,  0.00,  0.14,  0.10, 3.05, 0.15, 6, 0.10),
        ( 0.44, -0.26,  0.36, -0.20, 2.55, 0.13, 5, 0.65),
        (-0.40, -0.24, -0.34, -0.22, 2.15, 0.12, 5, 1.25),
        (-0.10,  0.44, -0.10,  0.34, 1.65, 0.10, 4, 2.00),
    ]

    for bx, bz, lx, lz, h, rb, n_leaves, yaw0 in stems:
        pts = [
            (bx, 0.00, bz),
            (bx + lx * 0.35, h * 0.42, bz + lz * 0.35),
            (bx + lx * 0.80, h * 0.78, bz + lz * 0.80),
            (bx + lx, h, bz + lz),
        ]
        gc.bm_add_tube_uv_g(bm, pts, [rb, rb * 0.82, rb * 0.68, rb * 0.54], segs=6, mat_idx=0, uv_box=UV_BARK_BANANA, cap=True)
        cx, cy, cz = pts[-1]

        # Arching V-folded lush banana leaves fanning out from crown!
        for li in range(n_leaves):
            yaw = yaw0 + (2.0 * math.pi * li / n_leaves) + (li % 2) * 0.14
            dx, dz = math.cos(yaw), math.sin(yaw)
            rx, rz = -dz, dx
            # Mix upright young inner leaves and gracefully drooping outer leaves
            is_upper = (li % 2 == 0)
            flen = (1.88 if h > 2.3 else 1.48) * (0.94 if is_upper else 1.08)
            fwid = flen * 0.44
            pitch_deg = 62.0 if is_upper else 34.0
            droop_deg = 38.0 if is_upper else 66.0
            n_st = 3

            left_v, mid_v, right_v = [], [], []
            for st in range(n_st + 1):
                s = st / n_st
                horiz = flen * s * math.cos(math.radians(pitch_deg * (1.0 - 0.55 * s)))
                vert = flen * s * math.sin(math.radians(pitch_deg)) - 0.52 * flen * (s ** 1.95) * math.sin(math.radians(droop_deg))
                hw = fwid * 0.5 * (0.35 + 0.65 * math.sin(min(1.0, s * 1.04) * math.pi * 0.90))
                v_fold = 0.07 * hw
                px = cx + dx * horiz
                py = cy + vert
                pz = cz + dz * horiz
                mid_v.append(bm.verts.new(gc.g2b(px, py + 0.02, pz)))
                left_v.append(bm.verts.new(gc.g2b(px - rx * hw, py - v_fold, pz - rz * hw)))
                right_v.append(bm.verts.new(gc.g2b(px + rx * hw, py - v_fold, pz + rz * hw)))

            for st in range(n_st):
                tv0 = v0 + (v1 - v0) * (st / n_st)
                tv1 = v0 + (v1 - v0) * ((st + 1) / n_st)
                fl = bm.faces.new((left_v[st], mid_v[st], mid_v[st + 1], left_v[st + 1]))
                fl.material_index = 1
                for lp, uv in zip(fl.loops, ((u0, tv0), (um, tv0), (um, tv1), (u0, tv1))):
                    lp[uv_layer].uv = uv
                fr = bm.faces.new((mid_v[st], right_v[st], right_v[st + 1], mid_v[st + 1]))
                fr.material_index = 1
                for lp, uv in zip(fr.loops, ((um, tv0), (u1, tv0), (u1, tv1), (um, tv1))):
                    lp[uv_layer].uv = uv

    # Ensure banana base rests strictly flush at Y >= 0.0
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0

    out_path = os.path.join(gc.FOLIAGE_DIR, "tree_vn_banana_cluster.glb")
    return gc.export_world_glb(
        "Tree_VN_BananaCluster", bm, [m_bark, m_leaf], out_path,
        smooth=True, recalc_normals=False,
        foliage_mask_mats={"mat_vn_foliage_mask": 0.28},
    )


# ---------------------------------------------------------------------------
# 3. shrub_vn_roadside.glb — 1.55m Tropical Roadside Bush / Elephant Grass Clump
# ---------------------------------------------------------------------------
def build_shrub_roadside():
    gc.clear_scene_safely()
    m_leaf = make_foliage_mask_mat() # mat_idx = 0 (single material!)
    bm = bmesh.new()

    # Outer splayed ring of 6 gently arched tropical grass/shrub fronds grounded flush at Y = 0.0
    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0
        rad = 0.36
        cx = math.cos(ang) * rad
        cz = math.sin(ang) * rad
        add_curved_foliage_card(
            bm, (cx, 0.18, cz), width=1.42, height=1.36,
            yaw_rad=ang + math.pi * 0.5, pitch_rad=math.radians(22.0),
            arch_depth=0.22, uv_box=UV_FOL_SHRUB_CLUMP, mat_idx=0, nx=2, ny=2,
        )

    # Inner upright crossed lush clump cards reaching Y = 1.55m
    for i in range(4):
        ang = math.pi * i / 4.0 + 0.22
        add_curved_foliage_card(
            bm, (0.0, 0.22, 0.0), width=1.48, height=1.46,
            yaw_rad=ang, pitch_rad=math.radians(5.0),
            arch_depth=0.14, uv_box=UV_FOL_SHRUB_CLUMP, mat_idx=0, nx=2, ny=2,
        )

    # Subtle lower grounding cap card tucked inside the clump so top-down view looks full without poking above blades!
    add_curved_foliage_card(
        bm, (0.0, 0.42, 0.0), width=1.10, height=1.10,
        yaw_rad=0.4, pitch_rad=math.radians(78.0),
        arch_depth=0.14, uv_box=UV_FOL_INNER_CROWN, mat_idx=0, nx=2, ny=2,
    )

    # Ensure strictly Y >= 0.0 (clamp any lower vertex sag from pitch)
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0

    out_path = os.path.join(gc.FOLIAGE_DIR, "shrub_vn_roadside.glb")
    return gc.export_world_glb(
        "Shrub_VN_Roadside", bm, [m_leaf], out_path,
        smooth=True, recalc_normals=False,
        foliage_mask_mats={"mat_vn_foliage_mask": 0.28},
    )


# ---------------------------------------------------------------------------
# 4. prop_vn_utility_pole.glb — 9.5m Authentic VN Concrete Electric Pole
#    Tapered centrifugal concrete pole + black/white base bands + dual galvanized crossbars
#    + 6 ceramic insulators + coiled telecom box + curved LED street-lamp arm facing -Z!
# ---------------------------------------------------------------------------
def build_utility_pole():
    gc.clear_scene_safely()
    m_arch = gc.make_pbr_mat(
        name="mat_vn_concrete_arch",
        albedo_file="vn_concrete_arch_albedo.jpg",
        normal_file="vn_concrete_arch_normal.png",
        orm_file="vn_concrete_arch_orm.png",
        emissive_file="vn_concrete_arch_emissive.png",
        emission_strength=2.2,
        normal_strength=0.80,
    )
    bm = bmesh.new()

    # Tapered 9.50m centrifugal concrete pole flush at Y = 0.0
    # Lower 2.2m has classic Vietnamese black-white safety visibility bands!
    gc.bm_add_cyl_uv_g(bm, (0.0, 1.10, 0.0), 0.175, 0.155, 2.20, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_POLE_CONC_BAND)
    gc.bm_add_cyl_uv_g(bm, (0.0, 5.85, 0.0), 0.155, 0.100, 7.30, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_CONC_PLAIN)

    # Classic Vietnamese pole-mounted telecom/power distribution box at Y = 4.65m
    gc.bm_add_box_uv_g(bm, (0.0, 4.65, 0.22), (0.36, 0.52, 0.24), 0, UV_STEEL_GALV)

    # Dual Galvanized Steel Electric Cross-Arms at Y = 8.40m and Y = 9.15m (spanning along X: -1.10..+1.10)
    for cy, span in ((8.40, 2.20), (9.15, 1.80)):
        gc.bm_add_box_uv_g(bm, (0.0, cy, 0.0), (span, 0.09, 0.09), 0, UV_STEEL_GALV)
        # Angled V-brace struts supporting crossbar
        hw = span * 0.34
        gc.bm_add_beam_g(bm, (0.0, cy - 0.55, 0.0), (-hw, cy - 0.03, 0.0), 0.045, 0, UV_STEEL_GALV)
        gc.bm_add_beam_g(bm, (0.0, cy - 0.55, 0.0), ( hw, cy - 0.03, 0.0), 0.045, 0, UV_STEEL_GALV)
        # 3 Ceramic Pin Insulators perched atop each crossbar
        for ix in (-span * 0.42, 0.0, span * 0.42):
            gc.bm_add_cyl_uv_g(bm, (ix, cy + 0.14, 0.0), 0.055, 0.038, 0.18, axis_g="Y", segs=7, mat_idx=0, uv_box=UV_LED_AMBER)

    # Curved Galvanized Street-Lamp Arm mounted at Y = 6.95m projecting 1.65m toward -Z (over the road!)
    arm_pts = [
        (0.0, 6.95, -0.10),
        (0.0, 7.35, -0.45),
        (0.0, 7.62, -1.00),
        (0.0, 7.72, -1.62),
    ]
    gc.bm_add_tube_uv_g(bm, arm_pts, [0.048, 0.042, 0.036, 0.032], segs=6, mat_idx=0, uv_box=UV_STEEL_GALV, cap=True)
    # Street-lamp cobra head + warm glowing LED diffuser facing down
    gc.bm_add_box_uv_g(bm, (0.0, 7.73, -1.78), (0.28, 0.10, 0.52), 0, UV_STEEL_GALV)
    gc.bm_add_box_uv_g(bm, (0.0, 7.67, -1.78), (0.20, 0.03, 0.38), 0, UV_LED_WARM)

    out_path = os.path.join(gc.PROPS_DIR, "prop_vn_utility_pole.glb")
    return gc.export_world_glb(
        "Prop_VN_UtilityPole", bm, [m_arch], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
    )


# ---------------------------------------------------------------------------
# 5. prop_vn_roadwork_barrier.glb — 4.0m Wide Striped Red-White VN Roadwork Barrier
#    Symmetrical dual-faced (+Z and -Z) striped boards + CONG TRUONG DANG THI CONG sign + amber beacons
# ---------------------------------------------------------------------------
def build_roadwork_barrier():
    gc.clear_scene_safely()
    m_arch = gc.make_pbr_mat(
        name="mat_vn_concrete_arch",
        albedo_file="vn_concrete_arch_albedo.jpg",
        normal_file="vn_concrete_arch_normal.png",
        orm_file="vn_concrete_arch_orm.png",
        emissive_file="vn_concrete_arch_emissive.png",
        emission_strength=2.4,
        normal_strength=0.75,
    )
    m_sign = gc.make_pbr_mat(
        name="mat_vn_landmarks_signs",
        albedo_file="vn_landmarks_signs_albedo.jpg",
        emissive_file="vn_landmarks_signs_emissive.png",
        metallic=0.12,
        roughness=0.35,
        emission_strength=0.75,
    )
    bm = bmesh.new()

    # 3 Heavy Welded Steel A-Frame Support Stands (X = -1.85, 0.0, +1.85) grounded flush at Y = 0.0
    for sx in (-1.85, 0.0, 1.85):
        # Ground runner base bar (Z: -0.42..+0.42, Y = 0.0..0.06)
        gc.bm_add_box_uv_g(bm, (sx, 0.03, 0.0), (0.08, 0.06, 0.84), 0, UV_STEEL_GALV, skip_bottom=True)
        # Twin angled A-frame legs converging at Y = 1.32m
        gc.bm_add_beam_g(bm, (sx, 0.04, -0.38), (sx, 1.32, -0.04), 0.055, 0, UV_STEEL_GALV)
        gc.bm_add_beam_g(bm, (sx, 0.04,  0.38), (sx, 1.32,  0.04), 0.055, 0, UV_STEEL_GALV)

    # Twin Full-Width 4.00m Red-White Diagonal Striped Hazard Boards (X: -2.00..+2.00)
    # Lower rail (Y = 0.44..0.72), Upper rail (Y = 0.92..1.24)
    for by, bh in ((0.58, 0.28), (1.08, 0.32)):
        gc.bm_add_box_uv_g(bm, (0.0, by, 0.0), (4.00, bh, 0.09), 1,
                           uv_front=UV_BARRIER_STRIPE, uv_back=UV_BARRIER_STRIPE,
                           uv_left=UV_BARRIER_STRIPE, uv_right=UV_BARRIER_STRIPE,
                           uv_top=UV_BARRIER_STRIPE, uv_bottom=UV_BARRIER_STRIPE)

    # Centered High-Visibility QCVN Roadwork Warning Panel (CONG TRUONG DANG THI CONG, Y = 1.24..1.92)
    gc.bm_add_box_uv_g(bm, (0.0, 1.58, 0.0), (1.36, 0.68, 0.07), 1,
                       uv_front=UV_BARRIER_WARN, uv_back=UV_BARRIER_WARN,
                       uv_left=UV_BARRIER_STRIPE, uv_right=UV_BARRIER_STRIPE,
                       uv_top=UV_BARRIER_STRIPE, uv_bottom=UV_BARRIER_STRIPE)

    # Twin Glowing Amber Warning Beacon Lamps atop end posts (X = +-1.85, Y = 1.32..1.52)
    for sx in (-1.85, 1.85):
        gc.bm_add_cyl_uv_g(bm, (sx, 1.35, 0.0), 0.065, 0.065, 0.08, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_STEEL_GALV)
        gc.bm_add_cyl_uv_g(bm, (sx, 1.46, 0.0), 0.068, 0.050, 0.14, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_LED_AMBER)

    out_path = os.path.join(gc.PROPS_DIR, "prop_vn_roadwork_barrier.glb")
    return gc.export_world_glb(
        "Prop_VN_RoadworkBarrier", bm, [m_arch, m_sign], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
    )


def build_all_foliage_and_props():
    results = [
        build_tree_urban_shade(),
        build_tree_banana_cluster(),
        build_shrub_roadside(),
        build_utility_pole(),
        build_roadwork_barrier(),
    ]
    print("[FOLIAGE+PROPS] All 3 foliage + 2 prop GLBs exported cleanly.")
    return results


if __name__ == "__main__":
    build_all_foliage_and_props()
