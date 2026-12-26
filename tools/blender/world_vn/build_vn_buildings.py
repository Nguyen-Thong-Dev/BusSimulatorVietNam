#!/usr/bin/env python3
"""Blender 5.3 Builder for Modular Vietnamese Buildings Kit (v0.2.0).

Exports 5 modular GLBs into assets/world_vn/buildings/, ALL sharing the single
2048x2048 PBR atlas (mat_vn_buildings_atlas), front facade facing +Z in Godot,
origin centered at base flush Y = 0.0, strictly < 1,400 tris each:
  1. kit_vn_shophouse_a.glb         (3-story Saigon nha ong, 5.2m W x 11.2m H x 9.0m D)
  2. kit_vn_shophouse_b.glb         (4-story modern tiled facade, 5.6m W x 14.0m H x 9.5m D)
  3. kit_vn_shophouse_c.glb         (2-story suburban red-roof shop, 6.0m W x 7.8m H x 8.5m D)
  4. kit_vn_shophouse_d.glb         (3-story corner shophouse, 6.5m W x 11.5m H x 10.0m D, +Z & +X fronts)
  5. kit_vn_warehouse_suburban.glb  (16.0m W x 8.5m H x 14.0m D industrial workshop hall)

NEVER calls bpy.ops.wm.read_factory_settings().
"""

import os
import sys
import bmesh

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import glb_common as gc

# 2048x2048 Building Atlas UV Rects (top-down 4x4 grid, 512px tiles, safe 4px inset)
UV_SHOP_PHO      = gc.uv_rect(   0,    0,  512,  512, 2048, 4)
UV_SHOP_CAFE     = gc.uv_rect( 512,    0, 1024,  512, 2048, 4)
UV_SHOP_GROCERY  = gc.uv_rect(1024,    0, 1536,  512, 2048, 4)
UV_SHOP_COMTAM   = gc.uv_rect(1536,    0, 2048,  356, 2048, 4)
UV_SIGN_GARA     = gc.uv_rect(1542,  364, 2042,  506, 2048, 3)

UV_SIGN_PHO      = gc.uv_rect(  10,   12,  502,  148, 2048, 3)
UV_SIGN_CAFE     = gc.uv_rect( 522,   12, 1014,  148, 2048, 3)
UV_SIGN_GROCERY  = gc.uv_rect(1034,   12, 1526,  148, 2048, 3)
UV_SIGN_COMTAM   = gc.uv_rect(1546,   12, 2038,  132, 2048, 3)

UV_SHOP_PHO_LOW     = gc.uv_rect(   4,  208,  508,  508, 2048, 3)
UV_SHOP_CAFE_LOW    = gc.uv_rect( 516,  154, 1020,  508, 2048, 3)
UV_SHOP_GROCERY_LOW = gc.uv_rect(1028,  154, 1532,  508, 2048, 3)
UV_SHOP_COMTAM_LOW  = gc.uv_rect(1540,  136, 2044,  356, 2048, 3)

UV_FAC_CREAM     = gc.uv_rect(   0,  512,  512, 1024, 2048, 4)
UV_FAC_TILED     = gc.uv_rect( 512,  512, 1024, 1024, 2048, 4)
UV_FAC_MINT      = gc.uv_rect(1024,  512, 1536, 1024, 2048, 4)
UV_FAC_OCHRE     = gc.uv_rect(1536,  512, 2048, 1024, 2048, 4)

UV_ROOF_BLUE     = gc.uv_rect(   0, 1024,  512, 1536, 2048, 4)
UV_ROOF_RED      = gc.uv_rect( 512, 1024, 1024, 1536, 2048, 4)
UV_WH_WALL       = gc.uv_rect(1024, 1024, 1536, 1536, 2048, 4)
UV_WH_DOORS      = gc.uv_rect(1536, 1024, 2048, 1536, 2048, 4)

UV_WALL_CEMENT   = gc.uv_rect(   0, 1536,  512, 2048, 2048, 4)
UV_WALL_STUCCO   = gc.uv_rect( 512, 1536, 1024, 2048, 2048, 4)
UV_AWN_GREEN     = gc.uv_rect(1024, 1536, 1536, 1788, 2048, 4)
UV_AWN_ZINC      = gc.uv_rect(1024, 1796, 1536, 2048, 2048, 4)

UV_TRIM_INOX     = gc.uv_rect(1536, 1536, 2048, 1660, 2048, 4)
UV_TRIM_IRON     = gc.uv_rect(1536, 1668, 2048, 1788, 2048, 4)
UV_TRIM_CONC     = gc.uv_rect(1536, 1796, 2048, 1916, 2048, 4)
UV_TRIM_GLOW     = gc.uv_rect(1536, 1924, 2048, 2044, 2048, 4)


def make_building_atlas_mat():
    return gc.make_pbr_mat(
        name="mat_vn_buildings_atlas",
        albedo_file="vn_buildings_atlas_albedo.jpg",
        normal_file="vn_buildings_atlas_normal.png",
        orm_file="vn_buildings_atlas_orm.png",
        emissive_file="vn_buildings_atlas_emissive.png",
        emission_strength=0.62,
        normal_strength=0.90,
    )


def add_inox_water_tank(bm, cx: float, y_base: float, cz: float):
    """Iconic Vietnamese stainless-steel rooftop water tank (bon nuoc Inox) on steel cradle."""
    # Steel legs
    for sx in (-0.36, 0.36):
        for sz in (-0.52, 0.52):
            gc.bm_add_box_uv_g(bm, (cx + sx, y_base + 0.32, cz + sz), (0.06, 0.64, 0.06), 0, UV_TRIM_IRON)
    # Horizontal stainless cylindrical tank
    gc.bm_add_cyl_uv_g(bm, (cx, y_base + 1.02, cz), 0.48, 0.48, 1.48, axis_g="Z", segs=10, mat_idx=0, uv_box=UV_TRIM_INOX)


def add_sloped_awning(bm, cx: float, y_back: float, y_front: float, z_back: float, z_front: float, width: float, uv_top):
    """Add an angled projecting shopfront awning with thin side cheeks and underside glow."""
    hw = width * 0.5
    thick = 0.08
    # Top sloped panel (facing +Y/+Z)
    gc.bm_add_quad_g(bm, (cx - hw, y_front, z_front), (cx + hw, y_front, z_front),
                     (cx + hw, y_back, z_back), (cx - hw, y_back, z_back), uv_top, 0)
    # Underside panel (facing -Y/-Z)
    gc.bm_add_quad_g(bm, (cx - hw, y_back - thick, z_back), (cx + hw, y_back - thick, z_back),
                     (cx + hw, y_front - thick, z_front), (cx - hw, y_front - thick, z_front), UV_TRIM_CONC, 0)
    # Front fascia lip (facing +Z)
    gc.bm_add_quad_g(bm, (cx - hw, y_front - 0.24, z_front), (cx + hw, y_front - 0.24, z_front),
                     (cx + hw, y_front, z_front), (cx - hw, y_front, z_front), uv_top, 0)
    # Left & Right side edges
    gc.bm_add_quad_g(bm, (cx + hw, y_front - thick, z_front), (cx + hw, y_back - thick, z_back),
                     (cx + hw, y_back, z_back), (cx + hw, y_front, z_front), UV_TRIM_IRON, 0)
    gc.bm_add_quad_g(bm, (cx - hw, y_back - thick, z_back), (cx - hw, y_front - thick, z_front),
                     (cx - hw, y_front, z_front), (cx - hw, y_back, z_back), UV_TRIM_IRON, 0)


def add_balcony_slab_and_rail(bm, cx: float, y_slab: float, z_wall: float, width: float, proj: float = 0.90,
                              rail_h: float = 0.92, glass_style: bool = False):
    """3D protruding Vietnamese balcony concrete slab + iron/glass balustrade."""
    zc = z_wall + proj * 0.5
    # Concrete floor slab
    gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.09, zc), (width, 0.18, proj), 0, UV_TRIM_CONC)
    # Side masonry wing walls or iron end rails
    z_out = z_wall + proj - 0.04
    hw = width * 0.5
    if glass_style:
        # Top stainless handrail + translucent dark glass front & side rails
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.18 + rail_h, z_out), (width, 0.06, 0.06), 0, UV_TRIM_INOX)
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.18 + rail_h * 0.48, z_out), (width - 0.12, rail_h - 0.10, 0.05), 0, UV_TRIM_IRON)
        for sx in (-hw + 0.04, hw - 0.04):
            gc.bm_add_box_uv_g(bm, (cx + sx, y_slab + 0.18 + rail_h, zc), (0.06, 0.06, proj), 0, UV_TRIM_INOX)
            gc.bm_add_box_uv_g(bm, (cx + sx, y_slab + 0.18 + rail_h * 0.48, zc), (0.05, rail_h - 0.10, proj - 0.08), 0, UV_TRIM_IRON)
    else:
        # Top & bottom wrought-iron bars + corner posts + 5 vertical pickets
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.18 + rail_h, z_out), (width, 0.055, 0.055), 0, UV_TRIM_IRON)
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.24, z_out), (width, 0.045, 0.045), 0, UV_TRIM_IRON)
        n_pick = 5
        for pi in range(n_pick):
            px = cx - hw + 0.06 + (width - 0.12) * (pi / (n_pick - 1))
            gc.bm_add_box_uv_g(bm, (px, y_slab + 0.18 + rail_h * 0.5, z_out), (0.045, rail_h, 0.045), 0, UV_TRIM_IRON)
        for sx in (-hw + 0.04, hw - 0.04):
            gc.bm_add_box_uv_g(bm, (cx + sx, y_slab + 0.18 + rail_h, zc), (0.05, 0.05, proj), 0, UV_TRIM_IRON)
            gc.bm_add_box_uv_g(bm, (cx + sx, y_slab + 0.24, zc), (0.045, 0.045, proj), 0, UV_TRIM_IRON)


def add_pitched_roof(bm, cx: float, y_eave: float, y_ridge: float, cz: float, width: float, depth: float,
                     uv_roof, uv_gable, eave_overhang: float = 0.45):
    """Pitched Vietnamese corrugated metal roof (ridge along X, sloping forward +Z and backward -Z)."""
    hw = width * 0.5 + 0.18
    hd = depth * 0.5 + eave_overhang
    z_f = cz + hd
    z_b = cz - hd
    thick = 0.10
    # Front roof slope (+Z)
    gc.bm_add_quad_g(bm, (cx - hw, y_eave, z_f), (cx + hw, y_eave, z_f),
                     (cx + hw, y_ridge, cz), (cx - hw, y_ridge, cz), uv_roof, 0)
    # Rear roof slope (-Z)
    gc.bm_add_quad_g(bm, (cx + hw, y_eave, z_b), (cx - hw, y_eave, z_b),
                     (cx - hw, y_ridge, cz), (cx + hw, y_ridge, cz), uv_roof, 0)
    # Underside eaves
    gc.bm_add_quad_g(bm, (cx - hw, y_ridge - thick, cz), (cx + hw, y_ridge - thick, cz),
                     (cx + hw, y_eave - thick, z_f), (cx - hw, y_eave - thick, z_f), UV_TRIM_CONC, 0)
    gc.bm_add_quad_g(bm, (cx + hw, y_ridge - thick, cz), (cx - hw, y_ridge - thick, cz),
                     (cx - hw, y_eave - thick, z_b), (cx + hw, y_eave - thick, z_b), UV_TRIM_CONC, 0)
    # Fascia front/back lips
    gc.bm_add_quad_g(bm, (cx - hw, y_eave - thick, z_f), (cx + hw, y_eave - thick, z_f),
                     (cx + hw, y_eave, z_f), (cx - hw, y_eave, z_f), UV_TRIM_CONC, 0)
    gc.bm_add_quad_g(bm, (cx + hw, y_eave - thick, z_b), (cx - hw, y_eave - thick, z_b),
                     (cx - hw, y_eave, z_b), (cx + hw, y_eave, z_b), UV_TRIM_CONC, 0)
    # Left & Right gable triangles flush with main walls
    whw = width * 0.5
    whd = depth * 0.5
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_gable
    # Right gable (+X)
    vr = [bm.verts.new(gc.g2b(cx + whw, y_eave, cz + whd)),
          bm.verts.new(gc.g2b(cx + whw, y_eave, cz - whd)),
          bm.verts.new(gc.g2b(cx + whw, y_ridge - 0.04, cz))]
    fr = bm.faces.new(vr)
    fr.material_index = 0
    for lp, uv in zip(fr.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
        lp[uv_layer].uv = uv
    # Left gable (-X)
    vl = [bm.verts.new(gc.g2b(cx - whw, y_eave, cz - whd)),
          bm.verts.new(gc.g2b(cx - whw, y_eave, cz + whd)),
          bm.verts.new(gc.g2b(cx - whw, y_ridge - 0.04, cz))]
    fl = bm.faces.new(vl)
    fl.material_index = 0
    for lp, uv in zip(fl.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
        lp[uv_layer].uv = uv


# ---------------------------------------------------------------------------
# 1. kit_vn_shophouse_a.glb — 3-Story Saigon Nha Ong (~5.2m W x 11.2m H x 9.0m D)
# ---------------------------------------------------------------------------
def build_shophouse_a():
    gc.clear_scene_safely()
    mat = make_building_atlas_mat()
    bm = bmesh.new()

    W, D = 5.2, 9.0
    # Ground floor recessed shopfront (Y = 0.0 .. 3.4m), recess 0.45m behind main Z=+4.5
    gc.bm_add_box_uv_g(bm, (0.0, 1.70, -0.22), (W, 3.40, D - 0.44), 0,
                       uv_front=UV_SHOP_PHO_LOW, uv_back=UV_WALL_STUCCO,
                       uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, skip_bottom=True)
    # Framing ground-floor concrete pilasters at front corners
    for sx in (-W * 0.5 + 0.22, W * 0.5 - 0.22):
        gc.bm_add_box_uv_g(bm, (sx, 1.70, D * 0.5 - 0.22), (0.44, 3.40, 0.44), 0, UV_TRIM_CONC, skip_bottom=True)
    # Glowing shopfront soffit light under signboard
    gc.bm_add_box_uv_g(bm, (0.0, 3.12, D * 0.5 - 0.10), (W - 0.88, 0.08, 0.48), 0, UV_TRIM_GLOW)
    # Bold projecting Vietnamese PHO GIA TRUYEN signboard box mounted cleanly BELOW 2F balcony slab (Y=2.66..3.42)
    gc.bm_add_box_uv_g(bm, (0.0, 3.04, D * 0.5 + 0.16), (W + 0.08, 0.78, 0.28), 0,
                       uv_front=UV_SIGN_PHO, uv_back=UV_TRIM_IRON, uv_left=UV_TRIM_IRON,
                       uv_right=UV_TRIM_IRON, uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)
    # Projecting green-white striped retractable canvas awning below signboard (Z=+4.50..+5.72)
    add_sloped_awning(bm, 0.0, 2.66, 2.26, D * 0.5, D * 0.5 + 1.22, W - 0.16, UV_AWN_GREEN)

    # Floor 2 (Y = 3.40 .. 6.60) & Floor 3 (Y = 6.60 .. 9.80)
    for fi, y0 in enumerate((3.40, 6.60)):
        gc.bm_add_box_uv_g(bm, (0.0, y0 + 1.60, 0.0), (W, 3.20, D), 0,
                           uv_front=UV_FAC_CREAM, uv_back=UV_WALL_STUCCO,
                           uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT,
                           uv_top=UV_TRIM_CONC, skip_bottom=True)
        # 3D protruding balcony & wrought iron railing
        add_balcony_slab_and_rail(bm, 0.0, y0 + 0.02, D * 0.5, W - 0.24, proj=0.88, rail_h=0.90, glass_style=False)
        # Concrete cornice ledge above floor
        gc.bm_add_box_uv_g(bm, (0.0, y0 + 3.12, D * 0.5 + 0.14), (W + 0.16, 0.18, 0.28), 0, UV_TRIM_CONC)
        # 3D AC outdoor unit mounted on front right wall
        gc.bm_add_box_uv_g(bm, (W * 0.5 - 0.65, y0 + 1.45, D * 0.5 + 0.16), (0.72, 0.52, 0.28), 0, UV_TRIM_CONC)

    # Pitched Vietnamese Blue Corrugated Metal Roof (Y = 9.80 .. 11.20)
    add_pitched_roof(bm, 0.0, 9.80, 11.20, 0.0, W, D, UV_ROOF_BLUE, UV_WALL_CEMENT, eave_overhang=0.55)
    # Rear rooftop stainless-steel Inox water tank on concrete plinth
    add_inox_water_tank(bm, -0.95, 9.82, -2.55)

    out_path = os.path.join(gc.BUILDINGS_DIR, "kit_vn_shophouse_a.glb")
    return gc.export_world_glb(
        "Kit_VN_Shophouse_A", bm, [mat], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
    )


# ---------------------------------------------------------------------------
# 2. kit_vn_shophouse_b.glb — 4-Story Modern Tiled Facade (~5.6m W x 14.0m H x 9.5m D)
# ---------------------------------------------------------------------------
def build_shophouse_b():
    gc.clear_scene_safely()
    mat = make_building_atlas_mat()
    bm = bmesh.new()

    W, D = 5.6, 9.5
    # Ground floor recessed modern cafe shopfront (Y = 0.0 .. 3.55)
    gc.bm_add_box_uv_g(bm, (0.0, 1.775, -0.35), (W, 3.55, D - 0.70), 0,
                       uv_front=UV_SHOP_CAFE_LOW, uv_back=UV_WALL_STUCCO,
                       uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, skip_bottom=True)
    for sx in (-W * 0.5 + 0.28, W * 0.5 - 0.28):
        gc.bm_add_box_uv_g(bm, (sx, 1.775, D * 0.5 - 0.35), (0.56, 3.55, 0.70), 0, UV_TRIM_IRON, skip_bottom=True)
    # Modern cantilevered cafe entrance canopy + proud illuminated CA PHE CAO NGUYEN fascia in front of balcony!
    gc.bm_add_box_uv_g(bm, (0.0, 3.22, D * 0.5 + 0.46), (W + 0.10, 0.22, 1.15), 0,
                       uv_front=UV_TRIM_IRON, uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)
    gc.bm_add_box_uv_g(bm, (0.0, 3.66, D * 0.5 + 0.88), (W + 0.12, 0.86, 0.26), 0,
                       uv_front=UV_SIGN_CAFE, uv_left=UV_TRIM_IRON, uv_right=UV_TRIM_IRON,
                       uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)

    # Floors 2, 3, 4 (Y = 3.55 .. 13.00, 3.15m per floor) with recessed balcony frame box!
    for y0 in (3.55, 6.70, 9.85):
        # Main floor volume slightly recessed at front to create deep architectural balcony loggia
        gc.bm_add_box_uv_g(bm, (0.0, y0 + 1.575, -0.25), (W, 3.15, D - 0.50), 0,
                           uv_front=UV_FAC_TILED, uv_back=UV_WALL_STUCCO,
                           uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, skip_bottom=True)
        # Side architectural masonry frame fins framing the recessed balcony
        for sx in (-W * 0.5 + 0.22, W * 0.5 - 0.22):
            gc.bm_add_box_uv_g(bm, (sx, y0 + 1.575, D * 0.5 - 0.05), (0.44, 3.15, 0.65), 0, UV_TRIM_CONC)
        # Sleek glass/inox balcony slab & rail
        add_balcony_slab_and_rail(bm, 0.0, y0 + 0.02, D * 0.5 - 0.30, W - 0.50, proj=0.72, rail_h=0.92, glass_style=True)

    # Modern rooftop terrace parapet + decorative steel sun-pergola frame (Y = 13.00 .. 14.00)
    gc.bm_add_box_uv_g(bm, (0.0, 13.14, 0.0), (W + 0.10, 0.28, D + 0.16), 0, UV_TRIM_CONC)
    # Front/Side/Rear parapet walls
    gc.bm_add_box_uv_g(bm, (0.0, 13.62, D * 0.5 - 0.08), (W, 0.72, 0.22), 0, UV_TRIM_CONC)
    gc.bm_add_box_uv_g(bm, (0.0, 13.62, -D * 0.5 + 0.08), (W, 0.72, 0.22), 0, UV_TRIM_CONC)
    for sx in (-W * 0.5 + 0.11, W * 0.5 - 0.11):
        gc.bm_add_box_uv_g(bm, (sx, 13.56, 0.0), (0.22, 0.60, D - 0.32), 0, UV_TRIM_CONC)
    # Modern steel roof pergola louvers at Y=13.94
    for pz in (D * 0.5 - 0.55, D * 0.5 - 1.15, D * 0.5 - 1.75):
        gc.bm_add_box_uv_g(bm, (0.0, 13.94, pz), (W - 0.24, 0.10, 0.12), 0, UV_TRIM_IRON)
    # Rooftop stair bulkhead & Inox tank at rear
    gc.bm_add_box_uv_g(bm, (0.0, 13.58, -2.20), (2.60, 0.84, 3.10), 0, UV_WALL_STUCCO, uv_top=UV_ROOF_BLUE)
    add_inox_water_tank(bm, 1.35, 13.28, -3.10)

    out_path = os.path.join(gc.BUILDINGS_DIR, "kit_vn_shophouse_b.glb")
    return gc.export_world_glb(
        "Kit_VN_Shophouse_B", bm, [mat], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
    )


# ---------------------------------------------------------------------------
# 3. kit_vn_shophouse_c.glb — 2-Story Suburban Red-Roof Shop (~6.0m W x 7.8m H x 8.5m D)
# ---------------------------------------------------------------------------
def build_shophouse_c():
    gc.clear_scene_safely()
    mat = make_building_atlas_mat()
    bm = bmesh.new()

    W, D = 6.0, 8.5
    # Ground floor grocery shop with roller door (Y = 0.0 .. 3.30)
    gc.bm_add_box_uv_g(bm, (0.0, 1.65, -0.15), (W, 3.30, D - 0.30), 0,
                       uv_front=UV_SHOP_GROCERY_LOW, uv_back=UV_WALL_STUCCO,
                       uv_left=UV_WALL_STUCCO, uv_right=UV_WALL_STUCCO, skip_bottom=True)
    for sx in (-W * 0.5 + 0.24, W * 0.5 - 0.24):
        gc.bm_add_box_uv_g(bm, (sx, 1.65, D * 0.5 - 0.15), (0.48, 3.30, 0.30), 0, UV_TRIM_CONC, skip_bottom=True)
    # Bold TAP HOA PHUONG NAM signboard
    gc.bm_add_box_uv_g(bm, (0.0, 3.45, D * 0.5 + 0.14), (W + 0.12, 0.90, 0.26), 0,
                       uv_front=UV_SIGN_GROCERY, uv_left=UV_TRIM_IRON, uv_right=UV_TRIM_IRON,
                       uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)
    # Iconic Vietnamese suburban corrugated galvanized zinc front awning on slim steel posts!
    add_sloped_awning(bm, 0.0, 3.05, 2.52, D * 0.5, D * 0.5 + 1.65, W + 0.10, UV_AWN_ZINC)
    for sx in (-W * 0.5 + 0.15, W * 0.5 - 0.15):
        gc.bm_add_cyl_uv_g(bm, (sx, 1.24, D * 0.5 + 1.55), 0.045, 0.045, 2.48, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TRIM_IRON)

    # Floor 2 suburban pastel mint facade (Y = 3.30 .. 6.35)
    gc.bm_add_box_uv_g(bm, (0.0, 4.825, 0.0), (W, 3.05, D), 0,
                       uv_front=UV_FAC_MINT, uv_back=UV_WALL_STUCCO,
                       uv_left=UV_WALL_STUCCO, uv_right=UV_WALL_STUCCO, skip_bottom=True)
    # Concrete rain hood (o vang) projecting above 2F window
    gc.bm_add_box_uv_g(bm, (0.0, 5.56, D * 0.5 + 0.28), (3.85, 0.14, 0.56), 0, UV_TRIM_CONC)
    # Subtle window sill
    gc.bm_add_box_uv_g(bm, (0.0, 4.18, D * 0.5 + 0.12), (3.70, 0.12, 0.24), 0, UV_TRIM_CONC)

    # Terracotta Red Pitched Vietnamese Roof (Y = 6.35 .. 7.80)
    add_pitched_roof(bm, 0.0, 6.35, 7.80, 0.0, W, D, UV_ROOF_RED, UV_WALL_STUCCO, eave_overhang=0.58)
    add_inox_water_tank(bm, 1.40, 6.38, -2.55)

    out_path = os.path.join(gc.BUILDINGS_DIR, "kit_vn_shophouse_c.glb")
    return gc.export_world_glb(
        "Kit_VN_Shophouse_C", bm, [mat], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
    )


# ---------------------------------------------------------------------------
# 4. kit_vn_shophouse_d.glb — 3-Story Corner Shophouse (~6.5m W x 11.5m H x 10.0m D)
#    Wrapped street facades on BOTH +Z (primary front) AND +X (corner side)!
# ---------------------------------------------------------------------------
def build_shophouse_d():
    gc.clear_scene_safely()
    mat = make_building_atlas_mat()
    bm = bmesh.new()

    W, D = 6.5, 10.0
    # Ground floor (Y = 0.0 .. 3.55): COM TAM SAI GON on +Z AND wrapped shopfront on +X!
    gc.bm_add_box_uv_g(bm, (-0.12, 1.775, -0.12), (W - 0.24, 3.55, D - 0.24), 0,
                       uv_front=UV_SHOP_COMTAM_LOW, uv_back=UV_WALL_STUCCO,
                       uv_left=UV_WALL_CEMENT, uv_right=UV_SHOP_CAFE_LOW, skip_bottom=True)
    # Corner column at (+W/2, +D/2) + end pilasters
    for cx, cz in ((W * 0.5 - 0.26, D * 0.5 - 0.26), (-W * 0.5 + 0.24, D * 0.5 - 0.24), (W * 0.5 - 0.24, -D * 0.5 + 0.24)):
        gc.bm_add_box_uv_g(bm, (cx, 1.775, cz), (0.50, 3.55, 0.50), 0, UV_TRIM_CONC, skip_bottom=True)
    # Wrapped corner signboard mounted cleanly BELOW 2F balcony slab (Y=2.76..3.54, zero rail overlap!)
    gc.bm_add_box_uv_g(bm, (0.0, 3.15, D * 0.5 + 0.18), (W + 0.14, 0.80, 0.28), 0,
                       uv_front=UV_SIGN_COMTAM, uv_left=UV_TRIM_IRON, uv_right=UV_TRIM_IRON,
                       uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)
    gc.bm_add_box_uv_g(bm, (W * 0.5 + 0.18, 3.15, 0.50), (0.28, 0.80, D - 1.20), 0,
                       uv_right=UV_SIGN_COMTAM, uv_front=UV_TRIM_IRON, uv_back=UV_TRIM_IRON,
                       uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)
    # Front +Z green awning neatly below signboard
    add_sloped_awning(bm, -0.10, 2.74, 2.34, D * 0.5, D * 0.5 + 1.15, W - 0.45, UV_AWN_GREEN)

    # Floors 2 & 3 (Y = 3.55 .. 9.95, 3.20m each) — Warm ochre stucco wrapped around +Z & +X!
    for y0 in (3.55, 6.75):
        gc.bm_add_box_uv_g(bm, (0.0, y0 + 1.60, 0.0), (W, 3.20, D), 0,
                           uv_front=UV_FAC_OCHRE, uv_back=UV_WALL_STUCCO,
                           uv_left=UV_WALL_CEMENT, uv_right=UV_FAC_OCHRE, skip_bottom=True)
        # Wrapped concrete floor band & balcony on +Z
        gc.bm_add_box_uv_g(bm, (0.08, y0 + 0.08, 0.08), (W + 0.28, 0.18, D + 0.28), 0, UV_TRIM_CONC)
        add_balcony_slab_and_rail(bm, 0.0, y0 + 0.02, D * 0.5, W - 0.50, proj=0.80, rail_h=0.90, glass_style=False)
        # Side balcony on +X corner
        gc.bm_add_box_uv_g(bm, (W * 0.5 + 0.36, y0 + 0.09, 0.0), (0.72, 0.18, 4.40), 0, UV_TRIM_CONC)
        gc.bm_add_box_uv_g(bm, (W * 0.5 + 0.68, y0 + 1.02, 0.0), (0.06, 0.06, 4.40), 0, UV_TRIM_IRON)
        for pz in (-2.15, -1.08, 0.0, 1.08, 2.15):
            gc.bm_add_box_uv_g(bm, (W * 0.5 + 0.68, y0 + 0.60, pz), (0.05, 0.84, 0.05), 0, UV_TRIM_IRON)

    # Decorative neo-Vietnamese corner parapet + pitched terracotta roof (Y = 9.95 .. 11.50)
    gc.bm_add_box_uv_g(bm, (0.0, 10.22, D * 0.5 - 0.10), (W + 0.12, 0.56, 0.24), 0, UV_TRIM_CONC)
    gc.bm_add_box_uv_g(bm, (W * 0.5 - 0.10, 10.22, 0.0), (0.24, 0.56, D + 0.12), 0, UV_TRIM_CONC)
    add_pitched_roof(bm, 0.0, 10.10, 11.50, 0.0, W, D, UV_ROOF_RED, UV_WALL_STUCCO, eave_overhang=0.45)

    out_path = os.path.join(gc.BUILDINGS_DIR, "kit_vn_shophouse_d.glb")
    return gc.export_world_glb(
        "Kit_VN_Shophouse_D", bm, [mat], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
    )


# ---------------------------------------------------------------------------
# 5. kit_vn_warehouse_suburban.glb — Industrial Workshop Hall (16m W x 8.5m H x 14m D)
# ---------------------------------------------------------------------------
def build_warehouse_suburban():
    gc.clear_scene_safely()
    mat = make_building_atlas_mat()
    bm = bmesh.new()

    W, D = 16.0, 14.0
    H_EAVE = 6.10
    H_RIDGE = 8.50

    # Main industrial hall body (Y = 0.0 .. 6.10)
    # Front (+Z) shows twin wide steel roller bay doors; Left/Right/Back show ribbed steel + clerestory windows
    gc.bm_add_box_uv_g(bm, (0.0, H_EAVE * 0.5, 0.0), (W, H_EAVE, D), 0,
                       uv_front=UV_WH_DOORS, uv_back=UV_WH_WALL,
                       uv_left=UV_WH_WALL, uv_right=UV_WH_WALL, skip_bottom=True, skip_top=True)
    # Concrete structural perimeter columns (every 4m along sides & front)
    for sx in (-W * 0.5, 0.0, W * 0.5):
        gc.bm_add_box_uv_g(bm, (sx, H_EAVE * 0.5, D * 0.5 + 0.04), (0.48, H_EAVE, 0.40), 0, UV_TRIM_CONC, skip_bottom=True)
    for sx in (-W * 0.5 - 0.04, W * 0.5 + 0.04):
        for sz in (-4.6, 0.0, 4.6):
            gc.bm_add_box_uv_g(bm, (sx, H_EAVE * 0.5, sz), (0.36, H_EAVE, 0.42), 0, UV_TRIM_CONC, skip_bottom=True)

    # Bold industrial fascia signboard above roller doors: GARA O TO VIET (Y=5.15..6.45)
    gc.bm_add_box_uv_g(bm, (0.0, 5.82, D * 0.5 + 0.24), (11.60, 1.38, 0.34), 0,
                       uv_front=UV_SIGN_GARA, uv_left=UV_TRIM_IRON, uv_right=UV_TRIM_IRON,
                       uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW)
    # Front projecting steel loading-bay rain canopy (Y=4.85..5.10, Z=+7.0..+9.0 — >= 4.75m clear!)
    add_sloped_awning(bm, 0.0, 5.12, 4.82, D * 0.5, D * 0.5 + 2.00, W - 0.60, UV_AWN_ZINC)
    # Steel diagonal tie-rods supporting canopy
    for sx in (-5.8, 0.0, 5.8):
        gc.bm_add_beam_g(bm, (sx, 6.05, D * 0.5), (sx, 4.92, D * 0.5 + 1.80), 0.07, 0, UV_TRIM_IRON)

    # Wide industrial gable roof (ridge along Z so front +Z displays classic warehouse triangular gable!)
    hw = W * 0.5 + 0.55
    hd = D * 0.5 + 0.45
    thick = 0.14
    # Right roof slope (+X)
    gc.bm_add_quad_g(bm, (hw, H_EAVE, hd), (hw, H_EAVE, -hd),
                     (0.0, H_RIDGE, -hd), (0.0, H_RIDGE, hd), UV_ROOF_BLUE, 0)
    # Left roof slope (-X)
    gc.bm_add_quad_g(bm, (-hw, H_EAVE, -hd), (-hw, H_EAVE, hd),
                     (0.0, H_RIDGE, hd), (0.0, H_RIDGE, -hd), UV_ROOF_BLUE, 0)
    # Roof undersides
    gc.bm_add_quad_g(bm, (0.0, H_RIDGE - thick, hd), (0.0, H_RIDGE - thick, -hd),
                     (hw, H_EAVE - thick, -hd), (hw, H_EAVE - thick, hd), UV_TRIM_CONC, 0)
    gc.bm_add_quad_g(bm, (0.0, H_RIDGE - thick, -hd), (0.0, H_RIDGE - thick, hd),
                     (-hw, H_EAVE - thick, hd), (-hw, H_EAVE - thick, -hd), UV_TRIM_CONC, 0)
    # Front (+Z) & Rear (-Z) gable triangular walls
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = UV_WH_WALL
    vf = [bm.verts.new(gc.g2b(-W * 0.5, H_EAVE, D * 0.5)),
          bm.verts.new(gc.g2b( W * 0.5, H_EAVE, D * 0.5)),
          bm.verts.new(gc.g2b(0.0, H_RIDGE - 0.06, D * 0.5))]
    ff = bm.faces.new(vf)
    ff.material_index = 0
    for lp, uv in zip(ff.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
        lp[uv_layer].uv = uv
    vb = [bm.verts.new(gc.g2b( W * 0.5, H_EAVE, -D * 0.5)),
          bm.verts.new(gc.g2b(-W * 0.5, H_EAVE, -D * 0.5)),
          bm.verts.new(gc.g2b(0.0, H_RIDGE - 0.06, -D * 0.5))]
    fb = bm.faces.new(vb)
    fb.material_index = 0
    for lp, uv in zip(fb.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
        lp[uv_layer].uv = uv
    # Ridge ventilation monitor cap along top
    gc.bm_add_box_uv_g(bm, (0.0, H_RIDGE + 0.14, 0.0), (1.40, 0.34, D - 1.20), 0, UV_AWN_ZINC, uv_top=UV_ROOF_BLUE)

    out_path = os.path.join(gc.BUILDINGS_DIR, "kit_vn_warehouse_suburban.glb")
    return gc.export_world_glb(
        "Kit_VN_Warehouse_Suburban", bm, [mat], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
    )


def build_all_buildings():
    results = [
        build_shophouse_a(),
        build_shophouse_b(),
        build_shophouse_c(),
        build_shophouse_d(),
        build_warehouse_suburban(),
    ]
    print("[BUILDINGS] All 5 modular VN building GLBs exported cleanly.")
    return results


if __name__ == "__main__":
    build_all_buildings()
