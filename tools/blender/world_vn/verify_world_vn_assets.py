#!/usr/bin/env python3
"""Automated Binary GLB, Clearance, Foliage MASK, Baked Vertex AO,
Reflective Glass, Rev 6.2 Physical Albedo, Rev 6.4/6.5/6.6 PBR Normals, Smooth LOD0 Traffic Vehicles & Square PoT Texture Verifier
for Bus Simulator Viet Nam v0.2.28 (`assets/world_vn/` + `assets/models/traffic/`).

Authority: ADR-0008 Rev 4..Rev 6.6.
Verifies ALL 81 Square PoT PBR textures (<= 48.00 MB VRAM), ALL 254 World VN GLBs (total assets/world_vn/ <= 48.00 MB),
ALL 3 shared Automotive PBR Atlas textures (`vn_traffic_auto_atlas_*`), and ALL 7 Smooth LOD0 Base Traffic GLBs in
`assets/models/traffic/`, including strict drive-through clearance checks,
stage >= 8 Baked Vertex AO/Ground Dirt (`COLOR_0`), reflective glass roughness (<= 0.16),
stage >= 10 Rev 6.2 Physical Albedo & Natural Softness, foliage alpha-dilate (incl. 2048 foliage atlas) & `meshes/generate_lods=false`,
Hard CI Gate `[REV64_PBR_NORMAL]` (architectural & automotive normal mean_slope <= 0.08, micro normal <= 0.05,
ALL `*_normal.png.import` `compress/high_quality=true`), and
Hard CI Gate `[REV64_VEHICLE_QUALITY]` (7 Smooth LOD0 Base Traffic GLBs + 14 Hybrid 3D machinery/crane/barge/vessel/yard/motorbike-row GLBs).
Note (ADR-0008 Rev 6.5/6.6): Foliage canopy shading & wind are enforced by `shaders/vn_foliage_mobile.gdshader`,
and architectural weathering / parallax interiors / wall `normal_scale <= 0.45` are enforced at runtime by
`SectorAssetSanitizer.gd` & `SectorShaderBinder.gd`.
Runs cleanly in system Python (zero Blender dependency). Exit code 0 = 100% PASS.
"""

import colorsys
import json
import math
import os
import struct
import sys

try:
    from PIL import Image
except ImportError:
    Image = None

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WORLD_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_DIR, "textures")
TRAFFIC_DIR = os.path.join(REPO_ROOT, "assets", "models", "traffic")

# ADR-0008 Rev 6.4 PBR Normal & Hybrid 3D Vehicle Hard CI Gate Constants
REV64_ARCH_NORMAL_MAPS = (
    "vn_facades_res_normal.png",
    "vn_facades_com_normal.png",
    "vn_transit_arch_normal.png",
    "vn_materials_roof_normal.png",
    "vn_km02_industrial_normal.png",
    "vn_km02_suburban_normal.png",
    "vn_km03_port_logistics_normal.png",
    "vn_km03_tanvan_urban_normal.png",
    "vn_km04_bridge_river_normal.png",
    "vn_km05_vungtau_bienhoa_normal.png",
    "vn_ql20_rubber_bark_normal.png",
    "vn_langa_raft_pbr_normal.png",
    "vn_dabachong_granite_normal.png",
    "vn_pass_gabion_wall_normal.png",
    "vn_baoloc_basalt_cliff_normal.png",
    "vn_baoloc_mossy_bark_normal.png",
)
REV64_ARCH_MEAN_SLOPE_MAX = 0.08
REV64_MICRO_MEAN_SLOPE_MAX = 0.05

REV64_TRAFFIC_MIN_TRIS = 1200
REV64_TRAFFIC_MAX_TRIS = 7200
REV66_TRAFFIC_BIKE_MIN_TRIS = 2400
REV66_TRAFFIC_BIKE_MAX_TRIS = 4200
REV66_TRAFFIC_4W_MIN_TRIS = 3800
REV66_TRAFFIC_4W_MAX_TRIS = 7200
REV66_WORLD_TEX_VRAM_CAP_MB = 48.00
REV66_WORLD_DISK_CAP_MB = 48.00
REV64_PAINT_ROUGH_MIN = 0.20
REV64_PAINT_ROUGH_MAX = 0.38
REV64_PAINT_NORMAL_SCALE_MAX = 0.15
REV64_VEH_GLASS_ROUGH_MAX = 0.12
REV64_VEH_RUBBER_ROUGH_MIN = 0.80

EXPECTED_TRAFFIC_TEX_DIMS = {
    "vn_traffic_auto_atlas_albedo.jpg": 1024,
    "vn_traffic_auto_atlas_orm.png": 512,
    "vn_traffic_auto_atlas_normal.png": 512,
}

REV64_FORBIDDEN_TRAFFIC_MAT_TOKENS = (
    "mat_km02_",
    "mat_km03_",
    "mat_km04_",
    "mat_km05_",
    "mat_facades_",
    "mat_transit_arch",
)
REV64_FORBIDDEN_MACHINERY_MAT_TOKENS = (
    "mat_km02_industrial",
    "mat_km03_port_logistics",
    "mat_km04_bridge_river",
    "mat_km05_vungtau_bienhoa",
    "mat_facades_",
    "mat_transit_arch",
)

EXPECTED_TRAFFIC_GLBS = {
    "traffic_vn_motorbike.glb": {
        "min_tris": REV66_TRAFFIC_BIKE_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_BIKE_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_F", "Wheel_R"),
        "require_glass": False,
    },
    "traffic_vn_sedan.glb": {
        "min_tris": REV66_TRAFFIC_4W_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_4W_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
        "require_glass": True,
    },
    "traffic_vn_suv_pickup.glb": {
        "min_tris": REV66_TRAFFIC_4W_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_4W_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
        "require_glass": True,
    },
    "traffic_vn_box_truck.glb": {
        "min_tris": REV66_TRAFFIC_4W_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_4W_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
        "require_glass": True,
    },
    "traffic_vn_flatbed_truck.glb": {
        "min_tris": REV66_TRAFFIC_4W_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_4W_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
        "require_glass": True,
    },
    "traffic_vn_container_tractor.glb": {
        "min_tris": REV66_TRAFFIC_4W_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_4W_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
        "require_glass": True,
    },
    "traffic_vn_coach_45.glb": {
        "min_tris": REV66_TRAFFIC_4W_MIN_TRIS,
        "max_tris": REV66_TRAFFIC_4W_MAX_TRIS,
        "required_nodes": ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
        "require_glass": True,
    },
}

EXPECTED_TEX_DIMS = {
    # Stage 1 (22 Square PoT PBR maps)
    "vn_facades_res_albedo.jpg":      1024,
    "vn_facades_res_normal.png":       512,
    "vn_facades_res_orm.png":          256,
    "vn_facades_res_emissive.png":     256,
    "vn_facades_com_albedo.jpg":      1024,
    "vn_facades_com_normal.png":       512,
    "vn_facades_com_orm.png":          256,
    "vn_facades_com_emissive.png":     256,
    "vn_transit_arch_albedo.jpg":     1024,
    "vn_transit_arch_normal.png":      512,
    "vn_transit_arch_orm.png":         256,
    "vn_transit_arch_emissive.png":    256,
    "vn_materials_roof_albedo.jpg":   1024,
    "vn_materials_roof_normal.png":    512,
    "vn_materials_roof_orm.png":       256,
    "vn_signs_props_albedo.jpg":      1024,
    "vn_signs_props_emissive.png":     256,
    "vn_foliage_atlas_rgba.png":      2048,
    "vn_foliage_bark_albedo.jpg":      512,
    "vn_foliage_bark_normal.png":      256,
    "vn_sidewalk_brick_albedo.jpg":    512,
    "vn_sidewalk_brick_normal.png":    256,
    # Stage 2 (10 Square PoT PBR maps)
    "vn_km02_industrial_albedo.jpg":  1024,
    "vn_km02_industrial_normal.png":   512,
    "vn_km02_industrial_orm.png":      256,
    "vn_km02_industrial_emissive.png": 256,
    "vn_km02_suburban_albedo.jpg":    1024,
    "vn_km02_suburban_normal.png":     512,
    "vn_km02_suburban_orm.png":        256,
    "vn_km02_suburban_emissive.png":   256,
    "vn_km02_signs_props_albedo.jpg": 1024,
    "vn_km02_signs_props_emissive.png": 256,
    # Stage 3 (10 Square PoT PBR maps — 100% Brand-Free & Political-Free)
    "vn_km03_port_logistics_albedo.jpg":   1024,
    "vn_km03_port_logistics_normal.png":    512,
    "vn_km03_port_logistics_orm.png":       256,
    "vn_km03_port_logistics_emissive.png":  256,
    "vn_km03_tanvan_urban_albedo.jpg":     1024,
    "vn_km03_tanvan_urban_normal.png":      512,
    "vn_km03_tanvan_urban_orm.png":         256,
    "vn_km03_tanvan_urban_emissive.png":    256,
    "vn_km03_signs_props_albedo.jpg":      1024,
    "vn_km03_signs_props_emissive.png":     256,
    # Stage 4 (6 Square PoT PBR maps — 100% Brand-Free & Political-Free)
    "vn_km04_bridge_river_albedo.jpg":     1024,
    "vn_km04_bridge_river_normal.png":      512,
    "vn_km04_bridge_river_orm.png":         256,
    "vn_km04_bridge_river_emissive.png":    256,
    "vn_km04_signs_props_albedo.jpg":      1024,
    "vn_km04_signs_props_emissive.png":     256,
    # Stage 5 (6 Square PoT PBR maps — 100% Brand-Free & Political-Free)
    "vn_km05_vungtau_bienhoa_albedo.jpg":   1024,
    "vn_km05_vungtau_bienhoa_normal.png":    512,
    "vn_km05_vungtau_bienhoa_orm.png":       256,
    "vn_km05_vungtau_bienhoa_emissive.png":  256,
    "vn_km05_signs_props_albedo.jpg":       1024,
    "vn_km05_signs_props_emissive.png":      256,
    # v0.2.2 2.5D Distant Skyline Horizon Panorama (1 Square PoT RGBA PNG)
    "vn_horizon_25d_albedo.png":            1024,
    # v0.2.6 TOE3 Shared Tileable Micro-Detail OpenGL Normal (1 Square PoT RGB PNG, +0.09 MB VRAM)
    "vn_detail_micro_normal.png":            256,
    # v0.2.7 ADR-0008 Rev 6.1 TOE3 Roadside Verge Grass & Weed Cutout Atlas (1 Square PoT RGBA PNG, alpha_dilated)
    "vn_verge_grass_atlas_rgba.png":         512,
    # v0.2.8 seg_02_km02 Nga Tu Bon Nuoc Regional Trim-Sheet & QCVN 41:2019 Sign Atlas (2 Square PoT JPEGs, 0 brands)
    "vn_bonnuoc_architectural_trim_albedo.jpg": 512,
    "vn_bonnuoc_qcvn_signs_albedo.jpg":         512,
    # v0.2.14 ADR-0008 Rev 6.3 Street Chaos Trim, Seamless Riverbank Rip-Rap Stone & River Reeds/Hyacinth RGBA (5 Square PoT PBRs)
    "vn_rev63_street_chaos_albedo.jpg":         1024,
    "vn_rev63_street_chaos_normal.png":          512,
    "vn_rev63_riverbank_stone_albedo.jpg":       512,
    "vn_rev63_riverbank_stone_normal.png":       512,
    "vn_rev63_river_reeds_rgba.png":             512,
    # v0.2.16 seg_03_ql20_langa Km 01 Regional QL.20 Rubber Bark / Bamboo / Fruit-Crate Trim Sheet (2 Square PoT PBRs)
    "vn_ql20_rubber_bark_albedo.jpg":            512,
    "vn_ql20_rubber_bark_normal.png":            512,
    # v0.2.17 seg_03_ql20_langa Km 02 Cau La Nga & Lang Be Ho Tri An Raft Trim Sheet (2 Square PoT PBRs)
    "vn_langa_raft_pbr_albedo.jpg":              512,
    "vn_langa_raft_pbr_normal.png":              512,
    # v0.2.19-v0.2.20 seg_03_ql20_langa Km 03 Da Ba Chong & TT. Dinh Quan Weathered Granite PBRs (1024 albedo + 256 bilateral normal)
    "vn_dabachong_granite_albedo.jpg":          1024,
    "vn_dabachong_granite_normal.png":           256,
    # v0.2.22 Stage-19B QL.20 VN Town & Orchard Signboard Atlas (1 Square PoT 1024 JPEG, 0 brands)
    "vn_ql20_town_signs_albedo.jpg":            1024,
    # v0.2.23 ADR-0008 Rev 6.6 Pillar 3 4-Room VN Parallax Interior Atlas (2 Square PoT maps; VRAM pool <= 48.00 MB)
    "vn_parallax_interiors_albedo.jpg":         1024,
    "vn_parallax_interiors_emissive.png":        512,
    # v0.2.24 Stage-20 Mountain Pass Reusable PBRs (3 Square PoT maps: gabion/concrete retaining wall + QCVN pass signs)
    "vn_pass_gabion_wall_albedo.jpg":            512,
    "vn_pass_gabion_wall_normal.png":            256,
    "vn_pass_qcvn_signs_albedo.jpg":            1024,
    # v0.2.28 Stage-23A Deo Bao Loc Master Mountain Pass PBRs (5 Square PoT maps: wet basalt, mossy bark, QCVN Bao Loc signs/trim)
    "vn_baoloc_basalt_cliff_albedo.jpg":        1024,
    "vn_baoloc_basalt_cliff_normal.png":         512,
    "vn_baoloc_mossy_bark_albedo.jpg":           256,
    "vn_baoloc_mossy_bark_normal.png":           256,
    "vn_baoloc_pass_signs_albedo.jpg":          1024,
}

ALPHA_DILATED_TEX = {
    "vn_foliage_atlas_rgba.png",
    "vn_verge_grass_atlas_rgba.png",
    "vn_rev63_river_reeds_rgba.png",
}

EXPECTED_GLBS = {
    # --- STAGE 1: 23 GLBs (7 Landmarks, 7 Buildings, 4 Foliage, 5 Props; parked_coach moved to Base traffic/) ---
    "landmarks/hero_bxmd_moi_terminal.glb":   {"max_tris": 8000, "ground_y": (0.0, 0.05), "stage": 1},
    "landmarks/hero_bxmd_gate.glb":           {"max_tris": 2200, "ground_y": (0.0, 0.05), "stage": 1},
    "landmarks/hero_metro_suoi_tien.glb":     {"max_tris": 7000, "ground_y": (0.0, 0.05), "stage": 1},
    "landmarks/hero_metro_viaduct_span.glb":  {"max_tris": 3200, "ground_y": (-1.55, -1.45), "stage": 1},
    "landmarks/hero_bv_ung_buou_cs2.glb":     {"max_tris": 3600, "ground_y": (0.0, 0.05), "stage": 1},
    "landmarks/hero_red_showroom_corner.glb": {"max_tris": 2600, "ground_y": (0.0, 0.05), "stage": 1},
    "landmarks/hero_gantry_qcvn_km01.glb":    {"max_tris": 2200, "ground_y": (0.0, 0.05), "stage": 1},
    "buildings/kit_vn_townhouse_a.glb":       {"max_tris": 2400, "ground_y": (0.0, 0.05), "stage": 1},
    "buildings/kit_vn_townhouse_b.glb":       {"max_tris": 2600, "ground_y": (0.0, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 1},
    "buildings/kit_vn_townhouse_c.glb":       {"max_tris": 2200, "ground_y": (0.0, 0.05), "stage": 1},
    "buildings/kit_vn_corner_cafe.glb":       {"max_tris": 2400, "ground_y": (0.0, 0.05), "stage": 1},
    "buildings/kit_vn_shop_steel_depot.glb":  {"max_tris": 2000, "ground_y": (0.0, 0.05), "stage": 1},
    "buildings/kit_vn_machinery_yard.glb":    {"max_tris": 2800, "ground_y": (0.0, 0.05), "stage": 1},
    "buildings/kit_vn_highrise_tower.glb":    {"max_tris": 2400, "ground_y": (0.0, 0.05), "stage": 1},
    "foliage/tree_vn_oil_shade.glb":          {"max_tris": 850,  "ground_y": (0.0, 0.05), "foliage": True, "require_color_0": True, "stage": 1},
    "foliage/tree_vn_royal_palm.glb":         {"max_tris": 680,  "ground_y": (0.0, 0.05), "foliage": True, "require_color_0": True, "stage": 1},
    "foliage/shrub_vn_bougainvillea.glb":     {"max_tris": 420,  "ground_y": (0.0, 0.05), "foliage": True, "require_color_0": True, "stage": 1},
    "foliage/shrub_vn_conical_bxmd.glb":      {"max_tris": 340,  "ground_y": (0.0, 0.05), "foliage": True, "require_color_0": True, "stage": 1},
    "props/prop_vn_traffic_light.glb":        {"max_tris": 480,  "ground_y": (0.0, 0.05), "stage": 1},
    "props/prop_vn_lamp_y_arm.glb":           {"max_tris": 380,  "ground_y": (0.0, 0.05), "lamp": True, "stage": 1},
    "props/prop_vn_lamp_single_curved.glb":   {"max_tris": 320,  "ground_y": (0.0, 0.05), "lamp": True, "stage": 1},
    "props/prop_vn_utility_pole.glb":         {"max_tris": 480,  "ground_y": (0.0, 0.05), "stage": 1},
    "props/prop_vn_roadwork_barrier.glb":     {"max_tris": 300,  "ground_y": (0.0, 0.05), "stage": 1},

    # --- STAGE 2: 27 GLBs (8 Landmarks, 12 Buildings, 3 Foliage, 4 Props; flatbed moved to Base traffic/) ---
    # 8 Stage-2 Landmarks
    "landmarks/hero_den_hung_gate.glb":          {"max_tris": 2400, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_tram_xang_hiep_phu.glb":     {"max_tris": 2600, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_tram_xang_binh_an.glb":      {"max_tris": 2400, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_gara_binh_an.glb":           {"max_tris": 2600, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_nha_may_ngk_saigon.glb":     {"max_tris": 2400, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_dai_ly_xe_tai_dongnam.glb":  {"max_tris": 2200, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_tong_kho_dai_an.glb":        {"max_tris": 1800, "ground_y": (-0.08, 0.04), "stage": 2},
    "landmarks/hero_kcn_factory_blue_white.glb": {"max_tris": 2200, "ground_y": (-0.08, 0.04), "stage": 2},
    # 12 Stage-2 Buildings / Yards / Belt-3
    "buildings/kit_vn_truck_showroom_lot.glb":    {"min_tris": 3000, "max_tris": 7500, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "stage": 2},
    "buildings/kit_vn_hydraulic_shop_yellow.glb": {"max_tris": 1600, "ground_y": (-0.08, 0.04), "stage": 2},
    "buildings/kit_vn_crimson_metal_hall.glb":    {"max_tris": 1800, "ground_y": (-0.08, 0.04), "stage": 2},
    "buildings/kit_vn_excavator_yard_orange.glb": {"min_tris": 3000, "max_tris": 7500, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "stage": 2},
    "buildings/kit_vn_excavator_yard_teal.glb":   {"min_tris": 3000, "max_tris": 7500, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "stage": 2},
    "buildings/kit_vn_warehouse_rusty_crane.glb": {"min_tris": 3000, "max_tris": 7500, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "require_color_0": True, "require_baked_ao": True, "stage": 2},
    "buildings/kit_vn_corner_house_concrete.glb": {"max_tris": 1800, "ground_y": (-0.08, 0.04), "stage": 2},
    "buildings/kit_vn_shophouse_1f_tin.glb":      {"max_tris": 1500, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 2},
    "buildings/kit_vn_house_2f_thai_roof.glb":    {"max_tris": 1900, "ground_y": (-0.08, 0.04), "stage": 2},
    "buildings/kit_vn_house_3f_shutter.glb":      {"max_tris": 1900, "ground_y": (-0.08, 0.04), "stage": 2},
    "buildings/kit_vn_kcn_warehouse_twin.glb":    {"max_tris": 1900, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 2},
    "buildings/kit_vn_belt3_cluster_urban.glb":   {"max_tris": 220,  "ground_y": (-0.08, 0.04), "stage": 2},
    # 3 Stage-2 Foliage / Forest
    "foliage/tree_vn_coconut_palm.glb":           {"max_tris": 260,  "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "stage": 2},
    "foliage/tree_vn_banyan_dense.glb":           {"max_tris": 340,  "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "stage": 2},
    "foliage/forest_vn_hill_grove.glb":           {"max_tris": 320,  "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "stage": 2},
    # 4 Stage-2 Highway Props
    "props/prop_vn_billboard_truss.glb":          {"max_tris": 900,  "ground_y": (-0.08, 0.04), "stage": 2},
    "props/prop_vn_tower_crane.glb":              {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 2},
    "props/prop_vn_gantry_lane_blue.glb":         {"max_tris": 600,  "ground_y": (-0.08, 0.04), "stage": 2},
    "props/prop_vn_bus_stop_shelter.glb":         {"max_tris": 750,  "ground_y": (-0.08, 0.04), "stage": 2},

    # --- STAGE 3: 27 GLBs (8 Landmarks, 12 Buildings, 2 Foliage, 5 Props; container_tractor moved to Base traffic/) ---
    # 8 Stage-3 Landmarks
    "landmarks/hero_tan_van_overpass_gantry.glb":   {"max_tris": 950,  "ground_y": (-0.08, 0.04), "stage": 3},
    "landmarks/hero_tram_xang_nam_dong.glb":        {"max_tris": 1400, "ground_y": (-0.08, 0.04), "stage": 3},
    "landmarks/hero_port_gate_tan_phuc.glb":        {"max_tris": 1000, "ground_y": (-0.08, 0.04), "stage": 3},
    "landmarks/hero_tan_van_terracotta_villa.glb":  {"max_tris": 1400, "ground_y": (-0.08, 0.04), "stage": 3},
    "landmarks/hero_port_admin_hiproof.glb":        {"max_tris": 1000, "ground_y": (-0.08, 0.04), "stage": 3},
    "landmarks/hero_port_jib_crane_pair.glb":       {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 3},
    "landmarks/hero_port_warehouse_dock.glb":       {"max_tris": 1150, "ground_y": (-0.08, 0.04), "stage": 3},
    "landmarks/hero_river_barge_cargo.glb":         {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 3},
    # 12 Stage-3 Buildings / Container Stacks / Yards / Belt-3
    "buildings/kit_vn_container_stack_4h_a.glb":       {"max_tris": 280,  "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_container_stack_4h_b.glb":       {"max_tris": 280,  "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_container_stack_3h_lshape.glb":  {"max_tris": 700,  "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_machinery_yard_accordion.glb":   {"max_tris": 1200, "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_aggregate_yard_fence.glb":       {"max_tris": 800,  "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_tire_rim_shop_tanvan.glb":       {"max_tris": 1000, "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_eatery_com_binh_dan.glb":        {"max_tris": 900,  "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_blue_tin_garage_shop.glb":       {"max_tris": 850,  "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 3},
    "buildings/kit_vn_tanvan_townhouse_2f_balcony.glb": {"max_tris": 900, "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_tanvan_shophouse_3f_glass.glb":  {"max_tris": 900,  "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 3},
    "buildings/kit_vn_highrise_bienhoa_grey.glb":      {"max_tris": 520,  "ground_y": (-0.08, 0.04), "stage": 3},
    "buildings/kit_vn_belt3_port_horizon.glb":         {"max_tris": 160,  "ground_y": (-0.08, 0.04), "stage": 3},
    # 2 Stage-3 Foliage GLBs
    "foliage/tree_vn_tamarind_overhang.glb":        {"max_tris": 320,  "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "stage": 3},
    "foliage/shrub_vn_highway_hedge.glb":           {"max_tris": 140,  "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "stage": 3},
    # 5 Stage-3 Highway & Port Props
    "props/prop_vn_billboard_frame_bare.glb":       {"max_tris": 360,  "ground_y": (-0.08, 0.04), "stage": 3},
    "props/prop_vn_billboard_safety_mono.glb":      {"max_tris": 450,  "ground_y": (-0.08, 0.04), "stage": 3},
    "props/prop_vn_telecom_tower_lattice.glb":      {"max_tris": 280,  "ground_y": (-0.08, 0.04), "stage": 3},
    "props/prop_vn_sign_urban_zone.glb":            {"max_tris": 280,  "ground_y": (-0.08, 0.04), "stage": 3},
    "props/prop_vn_reach_stacker_port.glb":         {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.08, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 3},

    # --- STAGE 4: 26 GLBs (10 Heroes, 10 Buildings, 1 Foliage, 5 Props; chassis_flatbed moved to Base traffic/) ---
    # 10 Stage-4 Heroes (assets/world_vn/heroes/)
    "heroes/hero_dong_nai_bridge_pier.glb":         {"max_tris": 420,  "ground_y": (-0.05, 0.04), "stage": 4},
    "heroes/hero_bridge_dongnai_parapet_span.glb":  {"max_tris": 380,  "ground_y": (-0.05, 0.04), "stage": 4},
    "heroes/hero_bridge_abutment_wing.glb":         {"max_tris": 320,  "ground_y": (-0.05, 0.04), "stage": 4},
    "heroes/hero_bridge_entry_gantry.glb":          {"max_tris": 480,  "ground_y": (-0.05, 0.04), "stage": 4},
    "heroes/hero_westbank_twin_towers.glb":         {"max_tris": 680,  "ground_y": (-0.05, 0.04), "stage": 4},
    "heroes/hero_rtg_gantry_crane_orange.glb":      {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.05, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 4},
    "heroes/hero_port_jib_crane_yellow.glb":        {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.05, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 4},
    "heroes/hero_river_crane_barge.glb":            {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.05, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 4},
    "heroes/hero_river_tug_barge.glb":              {"min_tris": 1200, "max_tris": 3800, "ground_y": (-0.05, 0.04), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 4},
    "heroes/hero_eastbank_port_colonnade.glb":      {"max_tris": 540,  "ground_y": (-0.05, 0.04), "stage": 4},
    # 10 Stage-4 Buildings / Yards / Riverbank
    "buildings/kit_vn_lube_parts_shop.glb":         {"max_tris": 480,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_tire_eatery_row_west.glb":    {"max_tris": 520,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_service_canopy_yellow.glb":   {"max_tris": 420,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_cafe_2f_green.glb":           {"max_tris": 480,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_westbank_yard_office.glb":    {"max_tris": 380,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_port_office_2f_grey.glb":     {"max_tris": 420,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_eastbank_warehouse_teal.glb": {"max_tris": 1200,  "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 4},
    "buildings/kit_vn_eastbank_ochre_compound.glb": {"max_tris": 400,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_eastbank_port_shed.glb":      {"max_tris": 380,  "ground_y": (-0.05, 0.04), "stage": 4},
    "buildings/kit_vn_river_seawall_wharf.glb":     {"max_tris": 220,  "ground_y": (-1.05, -0.95), "stage": 4},
    # 1 Stage-4 Foliage
    "foliage/kit_vn_riverbank_treeline_grove.glb":  {"max_tris": 340,  "ground_y": (-0.05, 0.04), "foliage": True, "require_color_0": True, "stage": 4},
    # 5 Stage-4 Bridge / River / Highway Props
    "props/prop_vn_highmast_floodlight.glb":        {"max_tris": 260,  "ground_y": (-0.05, 0.04), "lamp": True, "stage": 4},
    "props/prop_vn_bridge_lamp_single.glb":         {"max_tris": 160,  "ground_y": (-0.05, 0.04), "lamp": True, "stage": 4},
    "props/prop_vn_bridge_camera_arm.glb":          {"max_tris": 200,  "ground_y": (-0.05, 0.04), "stage": 4},
    "props/prop_vn_twin_billboard_eastbank.glb":    {"max_tris": 340,  "ground_y": (-0.05, 0.04), "stage": 4},
    "props/prop_vn_river_buoy_marker.glb":          {"max_tris": 140,  "ground_y": (-0.05, 0.04), "stage": 4},

    # --- STAGE 5: 26 NEW GLBs (10 Heroes, 10 Buildings, 1 Foliage, 5 Props) ---
    # 10 Stage-5 Heroes (assets/world_vn/heroes/)
    "heroes/hero_vungtau_flyover_pier.glb":         {"max_tris": 420,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_vungtau_flyover_xbrace.glb":       {"max_tris": 480,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_vungtau_qcvn_gantry.glb":          {"max_tris": 560,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_bienhoa_wave_glass_tower.glb":     {"max_tris": 980,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_bienhoa_plaza_wing.glb":           {"max_tris": 720,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_tram_xang_bienhoa_dong.glb":       {"max_tris": 920,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_tram_dung_bienhoa.glb":            {"max_tris": 950,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_vungtau_roundabout_park.glb":      {"max_tris": 760,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_vungtau_office_tower_nw.glb":      {"max_tris": 680,  "ground_y": (-0.05, 0.04), "stage": 5},
    "heroes/hero_kcn_bienhoa_gateway.glb":          {"max_tris": 520,  "ground_y": (-0.05, 0.04), "stage": 5},
    # 10 Stage-5 Buildings / Commercial / Industrial / Belt-3
    "buildings/kit_vn_dongnai_toll_canopy.glb":          {"max_tris": 580, "ground_y": (-0.05, 0.04), "stage": 5},
    "buildings/kit_vn_bienhoa_shophouse_4f_cream.glb":   {"max_tris": 1500, "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 5},
    "buildings/kit_vn_vungtau_fuel_canopy_nw.glb":       {"max_tris": 640, "ground_y": (-0.05, 0.04), "stage": 5},
    "buildings/kit_vn_kcn_showroom_white_blue.glb":      {"max_tris": 1100, "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 5},
    "buildings/kit_vn_kcn_factory_white_tall.glb":       {"max_tris": 1500, "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 5},
    "buildings/kit_vn_kcn_solar_factory_silos.glb":      {"max_tris": 640, "ground_y": (-0.05, 0.04), "stage": 5},
    "buildings/kit_vn_bienhoa_shop_striped_awning.glb":  {"max_tris": 1100, "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 5},
    "buildings/kit_vn_bienhoa_terrace_3f_balcony.glb":   {"max_tris": 1350, "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 5},
    "buildings/kit_vn_bienhoa_commercial_2f_corner.glb": {"max_tris": 1400, "ground_y": (-0.05, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 5},
    "buildings/kit_vn_belt3_kcn_industrial_cluster.glb": {"max_tris": 200, "ground_y": (-0.05, 0.04), "stage": 5},
    # 1 Stage-5 Foliage
    "foliage/tree_vn_terminalia_canopy.glb":             {"max_tris": 340, "ground_y": (-0.05, 0.04), "foliage": True, "require_color_0": True, "stage": 5},
    # 5 Stage-5 Street & Interchange Props
    "props/prop_vn_orange_white_barrier_row.glb":        {"max_tris": 220, "ground_y": (-0.05, 0.04), "stage": 5},
    "props/prop_vn_sidewalk_drink_stall.glb":            {"max_tris": 380, "ground_y": (-0.05, 0.04), "stage": 5},
    "props/prop_vn_sign_pedestrian_vn.glb":              {"max_tris": 160, "ground_y": (-0.05, 0.04), "stage": 5},
    "props/prop_vn_solar_median_lamp.glb":               {"max_tris": 260, "ground_y": (-0.05, 0.04), "lamp": True, "stage": 5},
    "props/prop_vn_gantry_ql1_ql51_sign.glb":            {"max_tris": 340, "ground_y": (-0.05, 0.04), "stage": 5},

    # --- v0.2.2 KM 01 REALISM UPGRADE: 7 URBAN LIFE GLBs (3 Buildings, 4 Props; sedan moved to Base traffic/) ---
    "buildings/kit_vn_alley_shophouse_row_a.glb":        {"max_tris": 1100, "ground_y": (-0.02, 0.02), "stage": 6},
    "buildings/kit_vn_alley_shophouse_row_b.glb":        {"max_tris": 1100, "ground_y": (-0.02, 0.02), "stage": 6},
    "buildings/kit_vn_belt2_neighborhood_block.glb":     {"max_tris": 600,  "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 6},
    "props/prop_vn_motorbike_row.glb":                   {"min_tris": 2000, "max_tris": 7500, "ground_y": (-0.02, 0.02), "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 6},
    "props/prop_vn_sidewalk_cafe_set.glb":               {"max_tris": 280,  "ground_y": (-0.02, 0.02), "stage": 6},
    "props/prop_vn_tree_planter_curb.glb":               {"max_tris": 60,   "ground_y": (-0.02, 0.02), "stage": 6},
    "props/prop_vn_utility_cabinet.glb":                 {"max_tris": 120,  "ground_y": (-0.02, 0.02), "stage": 6},

    # --- v0.2.2 KM 03 LIVING RIVER PORT & UNDER-BRIDGE KIT: 5 GLBs (trailer_convoy moved to Base traffic/) ---
    "buildings/kit_vn_port_container_canyon_5h.glb":     {"max_tris": 420,  "max_mats": 1, "ground_y": (-0.02, 0.02), "stage": 7},
    "buildings/kit_vn_port_weighbridge_booth.glb":       {"max_tris": 320,  "max_mats": 2, "ground_y": (-0.02, 0.02), "stage": 7},
    "props/prop_vn_port_quay_bollard_fender.glb":        {"max_tris": 180,  "max_mats": 1, "ground_y": (-0.02, 0.02), "stage": 7},
    "props/prop_vn_port_cargo_stack.glb":                {"max_tris": 280,  "max_mats": 1, "ground_y": (-0.02, 0.02), "stage": 7},
    "props/prop_vn_underbridge_clearance_sign.glb":      {"max_tris": 180,  "max_mats": 1, "ground_y": (-0.02, 0.02), "stage": 7},

    # --- v0.2.6 TOE3 SAMPLE MODULAR ARCHITECTURE & FOLIAGE KIT: 5 NEW GLBs (+0 albedo VRAM!) ---
    "modular/kit_toe3_facade_wall_4m.glb":               {"max_tris": 680,  "max_mats": 2, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 8},
    "modular/kit_toe3_roof_tin_gable.glb":               {"max_tris": 380,  "max_mats": 1, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 8},
    "modular/kit_toe3_awning_corrugated.glb":            {"max_tris": 280,  "max_mats": 1, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 8},
    "modular/kit_toe3_balcony_rail.glb":                 {"max_tris": 420,  "max_mats": 2, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 8},
    "foliage/tree_vn_toe3_spherical_canopy.glb":         {"max_tris": 420,  "max_mats": 2, "ground_y": (-0.01, 0.01), "foliage": True, "require_color_0": True, "stage": 8},

    # --- v0.2.7 seg_02_bienhoa_daugay KM 01 TARGETED TOE3 & VERGE KIT: 9 NEW GLBs (+1 Verge Atlas PBR) ---
    "heroes/hero_kcn_bienhoa2_arch_gate.glb":            {"max_tris": 2400, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "buildings/kit_toe3_kcn_factory_wall_gate.glb":      {"max_tris": 950,  "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "buildings/kit_toe3_kcn_silo_mega_plant.glb":        {"max_tris": 1800, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "foliage/tree_vn_toe3_frangipani_verge.glb":         {"min_tris": 320, "max_tris": 450, "max_mats": 2, "ground_y": (-0.01, 0.01), "foliage": True, "require_color_0": True, "stage": 9},
    "foliage/tree_vn_toe3_ashoka_columnar.glb":          {"min_tris": 280, "max_tris": 400, "max_mats": 2, "ground_y": (-0.01, 0.01), "foliage": True, "require_color_0": True, "stage": 9},
    "props/prop_vn_hv_lattice_pylon.glb":                {"max_tris": 650,  "max_mats": 1, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "foliage/grass_vn_toe3_verge_tuft_a.glb":            {"min_tris": 24,  "max_tris": 120, "max_mats": 1, "ground_y": (-0.03, 0.02), "foliage": True, "require_color_0": True, "stage": 9},
    "foliage/grass_vn_toe3_verge_tuft_b.glb":            {"min_tris": 24,  "max_tris": 120, "max_mats": 1, "ground_y": (-0.03, 0.02), "foliage": True, "require_color_0": True, "stage": 9},
    "foliage/shrub_vn_toe3_verge_weed_c.glb":            {"min_tris": 24,  "max_tris": 140, "max_mats": 1, "ground_y": (-0.03, 0.02), "foliage": True, "require_color_0": True, "stage": 9},

    # --- v0.2.8 seg_02_bienhoa_daugay KM 02 (NGA TU BON NUOC) TARGETED TOE3 KIT: 8 NEW GLBs (+2 Regional 512 PBRs) ---
    "heroes/hero_bon_nuoc_water_tower.glb":              {"max_tris": 1800, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "heroes/hero_bon_nuoc_reservoir_drum.glb":           {"max_tris": 1400, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "heroes/hero_kcn_bh2_mushroom_tower.glb":            {"max_tris": 1100, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "heroes/hero_bon_nuoc_showroom_se.glb":              {"max_tris": 2600, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "heroes/hero_bon_nuoc_ne_park_gateway.glb":          {"max_tris": 1600, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "buildings/kit_toe3_bon_nuoc_shophouse_3f.glb":      {"max_tris": 1600, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "props/prop_vn_gantry_bon_nuoc_qcvn.glb":            {"max_tris": 1400, "ground_y": (-0.08, 0.04), "require_color_0": True, "require_baked_ao": True, "stage": 9},
    "foliage/shrub_vn_toe3_conical_topiary.glb":         {"max_tris": 380, "max_mats": 2, "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "require_baked_ao": True, "stage": 9},

    # --- v0.2.10 ADR-0008 REV 6.2 BELT 2-3 DEPTH KIT: 2 NEW GLBs (+0 PBRs, Physical Albedo & Softness Gate) ---
    "foliage/forest_vn_bamboo_grove.glb":                {"max_tris": 240, "max_mats": 2, "ground_y": (-0.08, 0.04), "foliage": True, "require_color_0": True, "require_baked_ao": True, "stage": 10},
    "buildings/kit_vn_corrugated_lot_fence.glb":         {"max_tris": 220, "max_mats": 2, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 10},

    # --- v0.2.11 seg_02b_tamhiep_daugiay KM 03 (TAM HIEP) REV 6.1/6.2 HEROES: 5 NEW GLBs (+0 PBRs) ---
    "heroes/hero_tamhiep_roundabout_island.glb":         {"max_tris": 3200, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 11},
    "heroes/hero_tamhiep_portal_gantry.glb":             {"max_tris": 2600, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 11},
    "heroes/hero_tamhiep_welcome_arch.glb":              {"max_tris": 2600, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 11},
    "heroes/hero_ben_xe_dong_nai_terminal.glb":          {"max_tris": 4500, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 11},
    "heroes/hero_tram_xang_suoi_linh.glb":               {"max_tris": 3400, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 11},

    # --- v0.2.12 seg_02b_tamhiep_daugiay KM 04 (NGA TU AMATA) REV 6.1/6.2 HEROES: 4 NEW GLBs (+0 PBRs) ---
    "heroes/hero_amata_kcn_gatehouse.glb":               {"max_tris": 2600, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 12},
    "heroes/hero_amata_admin_tower.glb":                 {"max_tris": 2800, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 12},
    "heroes/hero_amata_qcvn_gantry.glb":                 {"max_tris": 1600, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 12},
    "heroes/hero_honai_garage_bay.glb":                  {"max_tris": 2400, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 12},

    # --- v0.2.13 seg_02b_tamhiep_daugiay KM 05 (BOT TRANG BOM & DAU GIAY) REV 6.1/6.2 HEROES: 4 NEW GLBs (+0 PBRs) ---
    "heroes/hero_bot_trangbom_plaza.glb":                {"max_tris": 3800, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 13},
    "heroes/hero_daugiay_roundabout_island.glb":         {"max_tris": 2800, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 13},
    "heroes/hero_daugiay_qcvn_gantry.glb":               {"max_tris": 1800, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 13},
    "heroes/hero_tram_dung_dau_giay.glb":                {"max_tris": 3200, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 13},

    # --- v0.2.14 ADR-0008 REV 6.3 WORLD KIT: 12 NEW STAGE-14 GLBs (+5 Rev 6.3 PBRs, +5 Large-Wall Remodels) ---
    "buildings/kit_vn_shophouse_row_3u_a.glb":           {"max_tris": 4500, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "buildings/kit_vn_shophouse_row_3u_b.glb":           {"max_tris": 4500, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "buildings/kit_vn_shophouse_row_4u_low.glb":         {"max_tris": 4200, "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "props/prop_vn_sidewalk_clutter_pots.glb":           {"max_tris": 650,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "props/prop_vn_sidewalk_awning_stall.glb":           {"max_tris": 650,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "props/prop_vn_rooftop_tank_ac_cluster.glb":         {"max_tris": 650,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "props/prop_vn_yard_guard_booth_cones.glb":          {"max_tris": 650,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "foliage/foliage_vn_river_reeds_clump.glb":          {"max_tris": 500,  "max_mats": 1, "ground_y": (-0.04, 0.04), "foliage": True, "alpha_cutoff_range": (0.15, 0.25), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "foliage/foliage_vn_water_hyacinth_patch.glb":       {"max_tris": 350,  "max_mats": 1, "ground_y": (-0.04, 0.04), "foliage": True, "alpha_cutoff_range": (0.15, 0.25), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "buildings/kit_vn_midrise_cluster_6f.glb":           {"max_tris": 750,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "buildings/kit_vn_skyline_cluster_15f.glb":          {"max_tris": 750,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},
    "buildings/kit_vn_kcn_vertical_silhouette.glb":      {"max_tris": 750,  "ground_y": (-0.02, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 14},

    # --- v0.2.16 seg_03_ql20_langa KM 01 (QL.20 RUNG CAO SU & PHO CHO KIEM TAN) STAGE-15 KIT: 7 NEW GLBs (+2 Regional 512 PBRs) ---
    "foliage/tree_vn_rubber_single.glb":                 {"min_tris": 320,  "max_tris": 500,  "max_mats": 2, "ground_y": (-0.04, 0.04), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 15},
    "foliage/forest_vn_rubber_row_3t.glb":               {"min_tris": 600,  "max_tris": 920,  "max_mats": 2, "ground_y": (-0.04, 0.04), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 15},
    "heroes/hero_kiem_tan_market_hall.glb":              {"min_tris": 2200, "max_tris": 3600, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 15},
    "heroes/hero_ql20_hammock_cafe_stall.glb":           {"min_tris": 1600, "max_tris": 2800, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 15},
    "heroes/hero_kiem_tan_fuel_station.glb":             {"min_tris": 2200, "max_tris": 3500, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 15},
    "heroes/hero_ql20_kiemtan_qcvn_gantry.glb":          {"min_tris": 1100, "max_tris": 2000, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 15},
    "modular/kit_vn_ql20_fruit_stall_canopy.glb":        {"min_tris": 550,  "max_tris": 1100, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 15},

    # --- v0.2.17 seg_03_ql20_langa KM 02 (CAU LA NGA & LANG BE HO TRI AN) STAGE-16 KIT: 6 NEW GLBs (+2 Regional 512 PBRs) ---
    "heroes/hero_langa_floating_raft_house.glb":         {"min_tris": 1400, "max_tris": 2400, "ground_y": (-0.40, -0.30), "require_color_0": True, "require_baked_ao": True, "stage": 16},
    "modular/kit_vn_langa_raft_cluster_3u.glb":          {"min_tris": 1200, "max_tris": 2200, "ground_y": (-0.40, -0.30), "require_color_0": True, "require_baked_ao": True, "stage": 16},
    "heroes/hero_langa_fishing_boat.glb":                {"min_tris": 1300, "max_tris": 2400, "ground_y": (-0.46, -0.38), "require_color_0": True, "rev64_machinery": True, "rev64_pure_machinery": True, "stage": 16},
    "modular/kit_vn_langa_old_bridge_span.glb":          {"min_tris": 1000, "max_tris": 1800, "ground_y": (-14.10, -13.90), "require_color_0": True, "require_baked_ao": True, "stage": 16},
    "heroes/hero_langa_bridge_portal.glb":               {"min_tris": 900,  "max_tris": 1600, "ground_y": (-1.85, -1.75), "require_color_0": True, "require_baked_ao": True, "stage": 16},
    "heroes/hero_langa_viewpoint_rest_pavilion.glb":     {"min_tris": 1600, "max_tris": 2600, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 16},

    # --- v0.2.18-v0.2.20 STAGE-17 KIT: 1 Rev 6.5 Understory GLB + 8 seg_03 Km 03 (Da Ba Chong & TT. Dinh Quan) GLBs (+2 Granite PBRs) ---
    "foliage/shrub_vn_rubber_understory_strip.glb":      {"min_tris": 140,  "max_tris": 240,  "max_mats": 2, "max_kb": 350.0, "ground_y": (-0.04, 0.04), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 17},
    "heroes/hero_dabachong_three_boulders.glb":          {"min_tris": 2400, "max_tris": 3800, "ground_y": (-3.50, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "modular/kit_vn_granite_boulder_cluster.glb":        {"min_tris": 1200, "max_tris": 2200, "ground_y": (-3.50, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "heroes/hero_dabachong_chevron_cliff.glb":           {"min_tris": 1200, "max_tris": 2200, "ground_y": (-2.80, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "heroes/hero_dabachong_park_gate.glb":               {"min_tris": 700,  "max_tris": 1500, "ground_y": (-0.40, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "heroes/hero_dinhquan_repair_garage.glb":            {"min_tris": 1600, "max_tris": 3200, "ground_y": (-0.40, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "heroes/hero_dinhquan_market_hall.glb":              {"min_tris": 1800, "max_tris": 3400, "ground_y": (-0.60, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "modular/kit_vn_dinhquan_town_shophouse_row.glb":    {"min_tris": 1600, "max_tris": 3200, "ground_y": (-1.40, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},
    "props/prop_vn_granite_roadside_boulder.glb":        {"min_tris": 800,  "max_tris": 1600, "ground_y": (-2.40, 0.05), "require_color_0": True, "require_baked_ao": True, "stage": 17},

    # --- v0.2.21 STAGE-18 KIT: 6 seg_04_tanphu_madagui Km 01 (Vuon Trai Cay & TT. Tan Phu) GLBs (+0 PBRs) ---
    "foliage/tree_vn_orchard_durian_rambutan.glb":       {"min_tris": 280,  "max_tris": 480,  "max_mats": 2, "ground_y": (-0.40, -0.30), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 18},
    "foliage/forest_vn_orchard_grove_3t.glb":            {"min_tris": 480,  "max_tris": 820,  "max_mats": 2, "ground_y": (-0.45, -0.35), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 18},
    "props/prop_vn_durian_fruit_stall.glb":              {"min_tris": 550,  "max_tris": 950,  "ground_y": (-0.35, -0.25), "require_color_0": True, "require_baked_ao": True, "stage": 18},
    "heroes/hero_tanphu_bus_station.glb":                {"min_tris": 1800, "max_tris": 2800, "ground_y": (-0.55, -0.45), "require_color_0": True, "require_baked_ao": True, "stage": 18},
    "heroes/hero_tanphu_market_hall.glb":                {"min_tris": 1800, "max_tris": 2600, "ground_y": (-0.55, -0.45), "require_color_0": True, "require_baked_ao": True, "stage": 18},
    "heroes/hero_tanphu_cattien_gantry.glb":             {"min_tris": 1100, "max_tris": 1800, "ground_y": (-0.65, -0.55), "require_color_0": True, "require_baked_ao": True, "stage": 18},
    # --- v0.2.22 STAGE-19 KIT: 6 seg_04_tanphu_madagui Km 02 (Ranh Gioi Lam Dong & Madagui) GLBs (+0 PBRs) ---
    "foliage/tree_vn_bamboo_clump_tall.glb":             {"min_tris": 420,  "max_tris": 680,  "max_mats": 2, "ground_y": (-0.35, -0.25), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 19},
    "foliage/forest_vn_rainforest_canopy_3t.glb":        {"min_tris": 700,  "max_tris": 960,  "max_mats": 2, "ground_y": (-0.40, -0.30), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 19},
    "heroes/hero_madagui_lamdong_border_gantry.glb":     {"min_tris": 1500, "max_tris": 2150, "ground_y": (-0.02, 0.02),  "require_color_0": True, "require_baked_ao": True, "stage": 19},
    "heroes/hero_madagui_fuel_station.glb":              {"min_tris": 2200, "max_tris": 3050, "ground_y": (-0.02, 0.02),  "require_color_0": True, "require_baked_ao": True, "stage": 19},
    "heroes/hero_madagui_eco_forest_gate.glb":           {"min_tris": 1800, "max_tris": 2650, "ground_y": (-0.02, 0.02),  "require_color_0": True, "require_baked_ao": True, "stage": 19},
    "heroes/hero_madagui_rest_stop.glb":                 {"min_tris": 2400, "max_tris": 3250, "ground_y": (-0.02, 0.02),  "require_color_0": True, "require_baked_ao": True, "stage": 19},
    # --- v0.2.22 STAGE-19B KIT: 5 QL.20 VN Town Shophouse, Signboard, Banana & Orchard Fence GLBs (+1 1024 Albedo PBR) ---
    "buildings/kit_vn_ql20_shophouse_row_a.glb":         {"min_tris": 1500, "max_tris": 2700, "ground_y": (-0.60, -0.35), "require_color_0": True, "require_baked_ao": True, "stage": 20},
    "buildings/kit_vn_ql20_shophouse_row_b.glb":         {"min_tris": 1700, "max_tris": 2900, "ground_y": (-0.60, -0.35), "require_color_0": True, "require_baked_ao": True, "stage": 20},
    "props/prop_vn_shop_signboard_cluster.glb":          {"min_tris": 280,  "max_tris": 720,  "ground_y": (-0.30, 0.05),  "require_color_0": True, "require_baked_ao": True, "stage": 20},
    "foliage/foliage_vn_banana_clump.glb":               {"min_tris": 240,  "max_tris": 520,  "max_mats": 2, "ground_y": (-0.42, -0.24), "foliage": True, "alpha_cutoff_range": (0.20, 0.50), "require_color_0": True, "stage": 20},
    "props/prop_vn_orchard_b40_fence.glb":               {"min_tris": 220,  "max_tris": 580,  "ground_y": (-0.40, -0.20), "require_color_0": True, "require_baked_ao": True, "stage": 20},
    # --- v0.2.24 STAGE-20 MOUNTAIN PASS KIT (stage=21): 11 Reusable Highland Pass & Macro Foliage GLBs (+3 PBRs) ---
    "buildings/kit_vn_pass_rock_cut_cliff.glb":          {"min_tris": 700,  "max_tris": 1250, "ground_y": (-1.25, -1.15), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "buildings/kit_vn_pass_gabion_retaining_wall.glb":   {"min_tris": 550,  "max_tris": 950,  "ground_y": (-1.05, -0.95), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "props/prop_vn_pass_convex_mirror.glb":              {"min_tris": 420,  "max_tris": 680,  "ground_y": (-0.40, -0.30), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "props/prop_vn_pass_chevron_sign.glb":               {"min_tris": 180,  "max_tris": 340,  "ground_y": (-0.40, -0.30), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "props/prop_vn_pass_chevron_sign_left.glb":          {"min_tris": 180,  "max_tris": 340,  "ground_y": (-0.40, -0.30), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "props/prop_vn_pass_slope_sign_set.glb":             {"min_tris": 320,  "max_tris": 520,  "ground_y": (-0.90, -0.80), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "foliage/foliage_vn_wild_banana_slope_clump.glb":    {"min_tris": 420,  "max_tris": 620,  "max_mats": 2, "ground_y": (-0.65, -0.55), "foliage": True, "alpha_cutoff_range": (0.25, 0.50), "require_color_0": True, "stage": 21},
    "foliage/forest_vn_macro_jungle_carpet.glb":         {"min_tris": 220,  "max_tris": 320,  "max_mats": 2, "ground_y": (0.0, 0.05),    "foliage": True, "alpha_cutoff_range": (0.25, 0.50), "require_color_0": True, "stage": 21},
    "foliage/shrub_vn_pass_verge_ferns_strip.glb":       {"min_tris": 150,  "max_tris": 240,  "max_mats": 1, "ground_y": (0.0, 0.05),    "foliage": True, "alpha_cutoff_range": (0.25, 0.50), "require_color_0": True, "stage": 21},
    "heroes/hero_deochuoi_summit_viewpoint.glb":         {"min_tris": 2200, "max_tris": 3100, "ground_y": (-0.45, -0.35), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    "heroes/hero_deochuoi_escape_ramp_portal.glb":       {"min_tris": 900,  "max_tris": 1500, "ground_y": (-0.80, -0.70), "require_color_0": True, "require_baked_ao": True, "stage": 21},
    # --- v0.2.25 STAGE-21 URBAN & KCN REV 6.6 KIT (stage=22): 4 Reusable Urban Shophouse, Showroom & KCN Complex GLBs (+0 PBRs) ---
    "buildings/kit_vn_urban_shophouse_row_a.glb":        {"min_tris": 1400, "max_tris": 2200, "ground_y": (-0.50, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 22},
    "buildings/kit_vn_urban_shophouse_row_b.glb":        {"min_tris": 1400, "max_tris": 2200, "ground_y": (-0.50, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 22},
    "buildings/kit_vn_ql1a_highway_showroom.glb":        {"min_tris": 1100, "max_tris": 1900, "ground_y": (-0.50, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 22},
    "buildings/kit_vn_kcn_rev66_factory_complex.glb":    {"min_tris": 1500, "max_tris": 2300, "ground_y": (-0.50, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 22},
    # --- v0.2.27 STAGE-22 BELT 2-3 LONG-RANGE DEPTH STRIPS (stage=23): 4 Ultra-Light Depth Strip GLBs (+0 PBRs) ---
    "buildings/kit_vn_belt3_urban_horizon_strip.glb":    {"min_tris": 260, "max_tris": 380, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 23},
    "buildings/kit_vn_belt3_kcn_horizon_strip.glb":      {"min_tris": 240, "max_tris": 360, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 23},
    "buildings/kit_vn_belt2_town_roofline_strip.glb":    {"min_tris": 280, "max_tris": 390, "ground_y": (-0.01, 0.01), "require_color_0": True, "require_baked_ao": True, "stage": 23},
    "foliage/forest_vn_belt3_canopy_strip.glb":          {"min_tris": 220, "max_tris": 340, "max_mats": 2, "ground_y": (-0.08, 0.04), "foliage": True, "alpha_cutoff_range": (0.25, 0.50), "require_color_0": True, "stage": 23},
    # --- v0.2.28 STAGE-23A DEO BAO LOC HIGHLAND & PASS KIT (stage=24): 6 Reusable Mountain Pass & Rainforest GLBs (+5 PBRs) ---
    "buildings/kit_vn_baoloc_wet_basalt_cliff.glb":      {"min_tris": 900,  "max_tris": 1450, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 24},
    "buildings/kit_vn_pass_concrete_buttress_wall.glb":  {"min_tris": 650,  "max_tris": 1050, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 24},
    "foliage/tree_vn_baoloc_rainforest_giant.glb":       {"min_tris": 700,  "max_tris": 1150, "max_mats": 2, "ground_y": (-0.02, 0.02), "foliage": True, "alpha_cutoff_range": (0.35, 0.50), "require_color_0": True, "stage": 24},
    "foliage/forest_vn_baoloc_ridge_massif.glb":         {"min_tris": 500,  "max_tris": 900,  "max_mats": 2, "ground_y": (-0.02, 0.02), "foliage": True, "alpha_cutoff_range": (0.35, 0.50), "require_color_0": True, "stage": 24},
    "heroes/hero_baoloc_foot_gateway_gantry.glb":        {"min_tris": 1000, "max_tris": 1650, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 24},
    "heroes/hero_baoloc_foot_rest_station.glb":          {"min_tris": 2200, "max_tris": 3400, "ground_y": (-0.02, 0.02), "require_color_0": True, "require_baked_ao": True, "stage": 24},
}


def parse_glb(glb_path: str):
    with open(glb_path, "rb") as f:
        data = f.read()
    if len(data) < 20:
        raise ValueError("File too small")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Bad GLB header: magic={magic!r}, version={version}")
    if length != len(data):
        raise ValueError(f"GLB length mismatch: header={length} vs file={len(data)}")
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    if json_type != b"JSON":
        raise ValueError(f"Missing JSON chunk: {json_type!r}")
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_data = b""
    if bin_off + 8 <= len(data):
        bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
        if bin_type == b"BIN\x00":
            bin_data = data[bin_off + 8:bin_off + 8 + bin_len]
    return gltf, bin_data, len(data)


def read_accessor_vec2(gltf, bin_data, acc_idx):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 8)
    return [struct.unpack_from("<ff", bin_data, offset + i * stride) for i in range(acc["count"])]


def read_accessor_vec3(gltf, bin_data, acc_idx):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    return [struct.unpack_from("<fff", bin_data, offset + i * stride) for i in range(acc["count"])]


def count_tris_and_aabb(gltf, bin_data):
    tris = 0
    all_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pts = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            all_pts.extend(pts)
            if "indices" in prim:
                tris += gltf["accessors"][prim["indices"]]["count"] // 3
            else:
                tris += len(pts) // 3
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    aabb = ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))
    return tris, aabb, all_pts


def read_accessor_color_rgb(gltf, bin_data, acc_idx):
    """Read glTF 2.0 COLOR_0 accessor (VEC3/VEC4; UNSIGNED_BYTE, UNSIGNED_SHORT, or FLOAT) as normalized RGB."""
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    acc_type = acc.get("type", "VEC4")
    if acc_type == "VEC3":
        n_comps = 3
    elif acc_type == "VEC4":
        n_comps = 4
    else:
        raise ValueError(f"Unsupported COLOR_0 accessor type: {acc_type}")

    ctype = acc.get("componentType")
    if ctype == 5121:      # UNSIGNED_BYTE
        fmt_ch, comp_sz, scale = "B", 1, 1.0 / 255.0
    elif ctype == 5123:    # UNSIGNED_SHORT
        fmt_ch, comp_sz, scale = "H", 2, 1.0 / 65535.0
    elif ctype == 5126:    # FLOAT
        fmt_ch, comp_sz, scale = "f", 4, 1.0
    else:
        raise ValueError(f"Unsupported COLOR_0 componentType: {ctype}")

    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or (n_comps * comp_sz)
    fmt = "<" + (fmt_ch * n_comps)
    out = []
    for i in range(acc["count"]):
        vals = struct.unpack_from(fmt, bin_data, offset + i * stride)
        out.append((vals[0] * scale, vals[1] * scale, vals[2] * scale))
    return out


def verify_baked_vertex_ao(
    gltf,
    bin_data,
    rel: str,
    errors: list,
    min_span: float = 0.08,
    max_min_luma: float = 0.82,
):
    """Verify stage >= 8 architectural/hero/modular GLB has real baked vertex AO/ground dirt in COLOR_0."""
    lumas = []
    missing_prims = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "COLOR_0" not in attrs:
                missing_prims += 1
                continue
            try:
                cols = read_accessor_color_rgb(gltf, bin_data, attrs["COLOR_0"])
            except Exception as exc:
                errors.append(f"[BAKED_AO] {rel} failed reading COLOR_0 accessor: {exc}")
                continue
            for r, g, b in cols:
                lumas.append(0.2126 * r + 0.7152 * g + 0.0722 * b)

    if missing_prims > 0:
        errors.append(
            f"[BAKED_AO] {rel}: {missing_prims} primitive(s) missing COLOR_0 baked AO/dirt stream (ADR-0008 Rev 6.1)"
        )
    if not lumas:
        errors.append(
            f"[BAKED_AO] {rel}: no COLOR_0 vertices found to verify baked AO/dirt (ADR-0008 Rev 6.1)"
        )
        return 0.0, 0.0, 0.0

    min_luma = min(lumas)
    max_luma = max(lumas)
    span = max_luma - min_luma
    if span < min_span:
        errors.append(
            f"[BAKED_AO] {rel}: COLOR_0 luminance span {span:.3f} < {min_span:.2f} "
            f"(min={min_luma:.3f}, max={max_luma:.3f}) — flat white/uniform mesh lacks baked AO/dirt (ADR-0008 Rev 6.1)"
        )
    if min_luma > max_min_luma:
        errors.append(
            f"[BAKED_AO] {rel}: COLOR_0 min luminance {min_luma:.3f} > {max_min_luma:.2f} "
            f"(max={max_luma:.3f}) — missing ground dirt / crevice darkening (ADR-0008 Rev 6.1)"
        )
    return min_luma, max_luma, span


def verify_reflective_glass_materials(gltf, rel: str, errors: list, max_roughness: float = 0.16) -> int:
    """Verify stage >= 8 architectural glass/window/glaze materials have reflective roughness <= 0.16."""
    glass_checked = 0
    for mat in gltf.get("materials", []):
        mname = str(mat.get("name") or "")
        ml = mname.lower()
        if not any(tok in ml for tok in ("glass", "window", "glaze")):
            continue
        pbr = mat.get("pbrMetallicRoughness") or {}
        if "metallicRoughnessTexture" in pbr:
            continue
        glass_checked += 1
        rf = float(pbr.get("roughnessFactor", 1.0))
        if rf > max_roughness:
            errors.append(
                f"[GLASS] {rel} material '{mname}' roughnessFactor={rf:.2f} > {max_roughness:.2f} "
                f"(ADR-0008 Rev 6.1 requires reflective sky glass separated from matte plaster)"
            )
    return glass_checked


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def verify_physical_albedo_and_softness(
    gltf,
    bin_data,
    glb_fp: str,
    rel: str,
    spec: dict,
    errors: list,
):
    """ADR-0008 Rev 6.2 permanent Physical Albedo & Natural Softness Gate for all stage >= 10 GLBs.

    Enforces:
      1. baseColorFactor never uses harsh pure white:
         - Textured PBR: max(R,G,B) <= 0.86 linear (explicit calibrated factor required)
         - Untextured PBR: max(R,G,B) <= 0.70 linear (calibrated sRGB <= 0.854)
      2. Foliage MASK materials forbid neon hyper-saturated baseColorFactor & effective texture albedo.
      3. Textured materials' effective albedo across used UV coordinates stays <= 0.85 sRGB (95th pct).
      4. Non-glass untextured-ORM opaque materials maintain natural roughnessFactor >= 0.45.
    """
    mats = gltf.get("materials", [])
    textures = gltf.get("textures", [])
    images = gltf.get("images", [])
    is_fol_glb = bool(spec.get("foliage", False))

    # Map material index -> list of UV coordinates from primitives referencing that material
    mat_uvs = {}
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            attrs = prim.get("attributes", {})
            if mi >= 0 and "TEXCOORD_0" in attrs:
                uvs = read_accessor_vec2(gltf, bin_data, attrs["TEXCOORD_0"])
                mat_uvs.setdefault(mi, []).extend(uvs)

    max_bcf_seen = 0.0
    max_eff_p95_srgb = 0.0
    for mi, mat in enumerate(mats):
        mname = str(mat.get("name") or f"mat_{mi}")
        ml = mname.lower()
        pbr = mat.get("pbrMetallicRoughness") or {}
        bcf = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        br, bg, bb = float(bcf[0]), float(bcf[1]), float(bcf[2])
        max_lin = max(br, bg, bb)
        if max_lin > max_bcf_seen:
            max_bcf_seen = max_lin
        has_tex = "baseColorTexture" in pbr
        is_fol_mat = is_fol_glb or (mat.get("alphaMode") == "MASK")
        is_glass = any(tok in ml for tok in ("glass", "window", "glaze"))

        # 1. baseColorFactor pure-white gate
        if not has_tex:
            srgb_max = _linear_to_srgb(max_lin)
            if max_lin > 0.70 or srgb_max > 0.855:
                errors.append(
                    f"[REV62_ALBEDO] {rel} untextured material '{mname}' baseColorFactor={bcf[:3]} "
                    f"(sRGB max={srgb_max:.3f} > 0.85; ADR-0008 Rev 6.2 forbids pure white)"
                )
        else:
            if max_lin > 0.86:
                errors.append(
                    f"[REV62_ALBEDO] {rel} material '{mname}' baseColorFactor={bcf[:3]} "
                    f"(max linear={max_lin:.3f} > 0.86; calibrate physical baseColorFactor per ADR-0008 Rev 6.2)"
                )

        # 2. Foliage neon hyper-saturation gate on baseColorFactor
        sr_f, sg_f, sb_f = _linear_to_srgb(br), _linear_to_srgb(bg), _linear_to_srgb(bb)
        _hf, sf, vf = colorsys.rgb_to_hsv(sr_f, sg_f, sb_f)
        if is_fol_mat and ((sf > 0.55 and vf > 0.60) or (sg_f > 0.82 and sg_f > max(sr_f, sb_f) * 1.45)):
            errors.append(
                f"[REV62_FOLIAGE] {rel} foliage material '{mname}' baseColorFactor sRGB=({sr_f:.2f},{sg_f:.2f},{sb_f:.2f}) "
                f"sat={sf:.2f} val={vf:.2f} looks neon/hyper-saturated (ADR-0008 Rev 6.2)"
            )

        # 3. Natural roughness softness gate (non-glass, non-ORM; exempts glossy marine/vehicle paint & chrome on Hybrid 3D vessels/machinery)
        is_veh_gloss = bool(spec.get("rev64_pure_machinery")) and any(
            tok in ml for tok in ("paint", "chrome", "engine", "metal", "steel")
        )
        if not is_glass and not is_veh_gloss and "metallicRoughnessTexture" not in pbr:
            rf = float(pbr.get("roughnessFactor", 1.0))
            if rf < 0.45:
                errors.append(
                    f"[REV62_SOFTNESS] {rel} matte material '{mname}' roughnessFactor={rf:.2f} < 0.45 "
                    f"(ADR-0008 Rev 6.2 forbids glossy CG plastic on matte world surfaces)"
                )

        # 4. Effective sampled texture * baseColorFactor physical sRGB & foliage saturation gate
        if has_tex and Image is not None:
            tex_idx = pbr["baseColorTexture"].get("index", -1)
            if 0 <= tex_idx < len(textures):
                src_idx = textures[tex_idx].get("source", -1)
                if 0 <= src_idx < len(images):
                    uri = images[src_idx].get("uri", "")
                    tex_fp = os.path.normpath(os.path.join(os.path.dirname(glb_fp), uri))
                    uvs = mat_uvs.get(mi, [])
                    if os.path.isfile(tex_fp) and uvs:
                        with Image.open(tex_fp) as im_src:
                            im_rgba = im_src.convert("RGBA")
                            tw, th = im_rgba.size
                            px = im_rgba.load()
                        # Sample both vertex UVs and midpoint UVs inside each used UV span
                        sample_max_srgb = []
                        sample_fol_sats = []
                        # Build grid across used UVs (deduplicated step)
                        u_min = min(u for u, _ in uvs)
                        u_max = max(u for u, _ in uvs)
                        v_min = min(v for _, v in uvs)
                        v_max = max(v for _, v in uvs)
                        pts_uv = list(uvs)
                        for gi in range(6):
                            for gj in range(6):
                                pts_uv.append((
                                    u_min + (u_max - u_min) * (gi + 0.5) / 6.0,
                                    v_min + (v_max - v_min) * (gj + 0.5) / 6.0,
                                ))
                        for u, v in pts_uv:
                            ix = max(0, min(tw - 1, int((u % 1.0) * (tw - 1))))
                            iy = max(0, min(th - 1, int((v % 1.0) * (th - 1))))
                            r8, g8, b8, a8 = px[ix, iy]
                            if is_fol_mat and a8 < 115:
                                continue
                            er = _linear_to_srgb(_srgb_to_linear(r8 / 255.0) * br)
                            eg = _linear_to_srgb(_srgb_to_linear(g8 / 255.0) * bg)
                            eb = _linear_to_srgb(_srgb_to_linear(b8 / 255.0) * bb)
                            sample_max_srgb.append(max(er, eg, eb))
                            if is_fol_mat:
                                sample_fol_sats.append(colorsys.rgb_to_hsv(er, eg, eb)[1])
                        if sample_max_srgb:
                            sample_max_srgb.sort()
                            p95 = sample_max_srgb[min(len(sample_max_srgb) - 1, int(0.95 * len(sample_max_srgb)))]
                            if p95 > max_eff_p95_srgb:
                                max_eff_p95_srgb = p95
                            if p95 > 0.85:
                                errors.append(
                                    f"[REV62_ALBEDO] {rel} material '{mname}' effective p95 sRGB={p95:.3f} > 0.85 "
                                    f"(ADR-0008 Rev 6.2 forbids pure-white clipped surfaces)"
                                )
                        if is_fol_mat and sample_fol_sats:
                            mean_sat = sum(sample_fol_sats) / float(len(sample_fol_sats))
                            if mean_sat > 0.62:
                                errors.append(
                                    f"[REV62_FOLIAGE] {rel} foliage material '{mname}' effective mean HSV saturation={mean_sat:.3f} > 0.62 "
                                    f"(ADR-0008 Rev 6.2 requires desaturated natural tropical foliage)"
                                )

    return max_bcf_seen, max_eff_p95_srgb


def verify_alpha_dilated_rgba(png_path: str, fn: str, errors: list) -> None:
    """Verify alpha==0 pixels in cutout RGBA foliage/verge atlas are color-dilated (no black fringe halos)."""
    with Image.open(png_path) as im_rgba:
        raw = im_rgba.convert("RGBA").tobytes()
    total_px = len(raw) // 4
    zero_cnt = 0
    black_zero = 0
    sum_g = 0
    for i in range(0, len(raw), 4):
        if raw[i + 3] == 0:
            zero_cnt += 1
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            sum_g += g
            if r <= 3 and g <= 3 and b <= 3:
                black_zero += 1
    if total_px > 0 and zero_cnt > 0:
        black_frac = black_zero / float(zero_cnt)
        mean_g = sum_g / float(zero_cnt)
        if black_frac > 0.05 or mean_g < 15.0:
            errors.append(
                f"[TEX] {fn} failed alpha_dilated check: {black_frac*100:.1f}% black alpha==0 pixels, "
                f"mean_g={mean_g:.1f} (pre-fill alpha==0 with foliage green + edge dilation)"
            )


def measure_normal_mean_slope(png_path: str) -> float:
    """Measure mean tangent-space slope sqrt(nx^2 + ny^2) on an RGB OpenGL normal map PNG."""
    if Image is None:
        raise RuntimeError("Pillow (PIL) is required to measure normal map slope")
    with Image.open(png_path) as im_src:
        raw = im_src.convert("RGB").tobytes()
    n_px = max(1, len(raw) // 3)
    slope_sum = 0.0
    inv1275 = 2.0 / 255.0
    for i in range(0, len(raw), 3):
        nx = raw[i] * inv1275 - 1.0
        ny = raw[i + 1] * inv1275 - 1.0
        slope_sum += math.hypot(nx, ny)
    return slope_sum / float(n_px)


def verify_rev64_normal_maps(tex_dir: str, errors: list, pre_import_mode: bool = False) -> dict:
    """ADR-0008 Rev 6.4 Hard CI Gate [REV64_PBR_NORMAL] for normal maps & .import high-quality compression."""
    slopes = {}
    for fn in REV64_ARCH_NORMAL_MAPS:
        fp = os.path.join(tex_dir, fn)
        if not os.path.isfile(fp):
            errors.append(f"[REV64_PBR_NORMAL] Missing architectural normal map: {fn}")
            continue
        ms = measure_normal_mean_slope(fp)
        slopes[fn] = ms
        if ms > REV64_ARCH_MEAN_SLOPE_MAX:
            errors.append(
                f"[REV64_PBR_NORMAL] Architectural normal '{fn}' mean_slope={ms:.4f} > {REV64_ARCH_MEAN_SLOPE_MAX:.2f} "
                f"(ADR-0008 Rev 6.4 requires bilateral edge-aware normals to prevent crumpled-paper walls)"
            )

    micro_fn = "vn_detail_micro_normal.png"
    micro_fp = os.path.join(tex_dir, micro_fn)
    if not os.path.isfile(micro_fp):
        errors.append(f"[REV64_PBR_NORMAL] Missing micro detail normal map: {micro_fn}")
    else:
        ms_micro = measure_normal_mean_slope(micro_fp)
        slopes[micro_fn] = ms_micro
        if ms_micro > REV64_MICRO_MEAN_SLOPE_MAX:
            errors.append(
                f"[REV64_PBR_NORMAL] Detail micro normal '{micro_fn}' mean_slope={ms_micro:.4f} > {REV64_MICRO_MEAN_SLOPE_MAX:.2f} "
                f"(ADR-0008 Rev 6.4 requires soft micro plaster grain)"
            )

    normal_pngs = sorted(
        fn for fn in os.listdir(tex_dir)
        if fn.endswith("_normal.png") and os.path.isfile(os.path.join(tex_dir, fn))
    ) if os.path.isdir(tex_dir) else []
    hq_checked = 0
    for nfn in normal_pngs:
        imp_fp = os.path.join(tex_dir, nfn + ".import")
        if not os.path.isfile(imp_fp):
            if not pre_import_mode:
                errors.append(f"[REV64_PBR_NORMAL] Missing .import for normal map '{nfn}' (requires compress/high_quality=true)")
            continue
        hq_checked += 1
        try:
            imp_txt = open(imp_fp, "r", encoding="utf-8").read()
        except OSError as exc:
            errors.append(f"[REV64_PBR_NORMAL] Failed reading {nfn}.import: {exc}")
            continue
        if "compress/high_quality=true" not in imp_txt:
            errors.append(
                f"[REV64_PBR_NORMAL] Normal map '{nfn}.import' missing 'compress/high_quality=true' "
                f"(ADR-0008 Rev 6.4 requires HQ ETC2/BPTC normal compression)"
            )

    return {"slopes": slopes, "hq_checked": hq_checked, "normal_count": len(normal_pngs)}


def _mat4_mul(a: list, b: list) -> list:
    return [
        [
            a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c] + a[r][3] * b[3][c]
            for c in range(4)
        ]
        for r in range(4)
    ]


def _node_local_mat4(node: dict) -> list:
    if "matrix" in node and len(node["matrix"]) == 16:
        m = node["matrix"]
        return [[float(m[c * 4 + r]) for c in range(4)] for r in range(4)]
    tx, ty, tz = [float(v) for v in node.get("translation", (0.0, 0.0, 0.0))]
    qx, qy, qz, qw = [float(v) for v in node.get("rotation", (0.0, 0.0, 0.0, 1.0))]
    sx, sy, sz = [float(v) for v in node.get("scale", (1.0, 1.0, 1.0))]
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return [
        [(1.0 - 2.0 * (yy + zz)) * sx, 2.0 * (xy - wz) * sy,           2.0 * (xz + wy) * sz,           tx],
        [2.0 * (xy + wz) * sx,         (1.0 - 2.0 * (xx + zz)) * sy,   2.0 * (yz - wx) * sz,           ty],
        [2.0 * (xz - wy) * sx,         2.0 * (yz + wx) * sy,           (1.0 - 2.0 * (xx + yy)) * sz,   tz],
        [0.0, 0.0, 0.0, 1.0],
    ]


def count_tris_and_world_aabb(gltf: dict, bin_data: bytes):
    """Count triangles and compute glTF node-world-transformed AABB (handles wheel node translations)."""
    nodes = gltf.get("nodes", [])
    parents = {}
    for idx, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parents[ch] = idx
    world_cache = {}

    def _get_world(idx: int) -> list:
        if idx in world_cache:
            return world_cache[idx]
        lm = _node_local_mat4(nodes[idx])
        wm = _mat4_mul(_get_world(parents[idx]), lm) if idx in parents else lm
        world_cache[idx] = wm
        return wm

    tris = 0
    all_pts = []
    visited_mesh_nodes = False
    for idx, nd in enumerate(nodes):
        if "mesh" not in nd:
            continue
        visited_mesh_nodes = True
        wm = _get_world(idx)
        mesh = gltf["meshes"][nd["mesh"]]
        for prim in mesh.get("primitives", []):
            pts = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            for x, y, z in pts:
                all_pts.append((
                    wm[0][0] * x + wm[0][1] * y + wm[0][2] * z + wm[0][3],
                    wm[1][0] * x + wm[1][1] * y + wm[1][2] * z + wm[1][3],
                    wm[2][0] * x + wm[2][1] * y + wm[2][2] * z + wm[2][3],
                ))
            if "indices" in prim:
                tris += gltf["accessors"][prim["indices"]]["count"] // 3
            else:
                tris += len(pts) // 3

    if not visited_mesh_nodes:
        return count_tris_and_aabb(gltf, bin_data)
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    aabb = ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))
    return tris, aabb, all_pts


def verify_rev64_traffic_glb(
    gltf: dict,
    bin_data: bytes,
    glb_fp: str,
    fname: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
) -> tuple:
    """ADR-0008 Rev 6.4 Hard CI Gate [REV64_VEHICLE_QUALITY] for Base Traffic GLBs in assets/models/traffic/."""
    tris, (ax, ay, az), pts = count_tris_and_world_aabb(gltf, bin_data)
    min_t = int(spec.get("min_tris", REV64_TRAFFIC_MIN_TRIS))
    max_t = int(spec.get("max_tris", REV64_TRAFFIC_MAX_TRIS))
    if not (min_t <= tris <= max_t):
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {fname}: {tris} tris outside Hybrid 3D budget [{min_t}..{max_t}]"
        )
    if not (-0.005 <= ay[0] <= 0.005):
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {fname}: world ground_y={ay[0]:.4f} outside [-0.005..+0.005]"
        )
    for p in pts:
        if any(c != c for c in p):
            errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: contains NaN vertex coordinates")
            break
    for im_ent in gltf.get("images", []):
        if "bufferView" in im_ent:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: embedded texture binary forbidden on Base traffic GLB ({im_ent})"
            )
            continue
        uri = str(im_ent.get("uri") or "").strip()
        if uri not in EXPECTED_TRAFFIC_TEX_DIMS:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: unexpected external image URI '{uri}' "
                f"(allowed shared automotive atlas: {sorted(EXPECTED_TRAFFIC_TEX_DIMS)})"
            )
            continue
        resolved_im = os.path.normpath(os.path.join(os.path.dirname(glb_fp), uri))
        if os.path.isfile(glb_fp) and not os.path.isfile(resolved_im):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: missing referenced automotive atlas file '{uri}'"
            )

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "COLOR_0" not in prim.get("attributes", {}):
                errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: primitive missing required COLOR_0 stream")
                break

    node_names = {str(n.get("name") or "") for n in gltf.get("nodes", [])}
    missing_nodes = [rn for rn in spec.get("required_nodes", ()) if rn not in node_names]
    if missing_nodes:
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {fname}: missing required v0.3.0-ready node(s): {missing_nodes} (found {sorted(node_names)})"
        )

    mats = gltf.get("materials", [])
    by_name = {}
    for m in mats:
        mname = str(m.get("name") or "")
        ml = mname.lower()
        by_name[ml] = m
        if m.get("doubleSided", False):
            errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: material '{mname}' has forbidden doubleSided=true")
        if any(tok in ml for tok in REV64_FORBIDDEN_TRAFFIC_MAT_TOKENS):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: forbidden wall/building atlas material '{mname}' on traffic vehicle"
            )

    paint_m = by_name.get("mat_veh_paint")
    if paint_m is None:
        errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: missing dedicated glossy 'mat_veh_paint' material")
    else:
        pbr = paint_m.get("pbrMetallicRoughness") or {}
        rf = float(pbr.get("roughnessFactor", 1.0))
        if not (REV64_PAINT_ROUGH_MIN - 1e-4 <= rf <= REV64_PAINT_ROUGH_MAX + 1e-4):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_paint roughnessFactor={rf:.3f} outside [{REV64_PAINT_ROUGH_MIN:.2f}..{REV64_PAINT_ROUGH_MAX:.2f}]"
            )
        nt = paint_m.get("normalTexture")
        if isinstance(nt, dict):
            nsc = float(nt.get("scale", 1.0))
            if nsc > REV64_PAINT_NORMAL_SCALE_MAX + 1e-4:
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_paint normalTexture.scale={nsc:.3f} > {REV64_PAINT_NORMAL_SCALE_MAX:.2f}"
                )

    glass_m = by_name.get("mat_veh_glass")
    if spec.get("require_glass", True) and glass_m is None:
        errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: missing reflective 'mat_veh_glass' material")
    elif glass_m is not None:
        grf = float((glass_m.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 1.0))
        if grf > REV64_VEH_GLASS_ROUGH_MAX + 1e-4:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_glass roughnessFactor={grf:.3f} > {REV64_VEH_GLASS_ROUGH_MAX:.2f}"
            )

    rubber_m = by_name.get("mat_veh_rubber")
    if rubber_m is None:
        errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: missing matte 'mat_veh_rubber' material")
    else:
        rrf = float((rubber_m.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 0.0))
        if rrf < REV64_VEH_RUBBER_ROUGH_MIN - 1e-4:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_rubber roughnessFactor={rrf:.3f} < {REV64_VEH_RUBBER_ROUGH_MIN:.2f}"
            )

    if not pre_import_mode:
        imp_fp = glb_fp + ".import"
        if not os.path.isfile(imp_fp):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}.import missing (requires meshes/generate_lods=true; run Godot --import)"
            )
        else:
            try:
                imp_txt = open(imp_fp, "r", encoding="utf-8").read()
                if "meshes/generate_lods=true" not in imp_txt:
                    errors.append(
                        f"[REV64_VEHICLE_QUALITY] {fname}.import must set meshes/generate_lods=true (ADR-0008 Rev 6.4)"
                    )
            except OSError as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {fname}.import: {exc}")

    return tris, (ax, ay, az), len(mats)


def verify_rev66_traffic_atlas(traffic_dir: str, errors: list, pre_import_mode: bool = False) -> dict:
    """ADR-0008 Rev 6.6 Hard CI Gate verifying shared Automotive PBR Atlas in assets/models/traffic/."""
    stats = {"count": 0, "bytes": 0, "vram_mb": 0.0, "normal_slope": 0.0, "hq_normal": False}
    if not os.path.isdir(traffic_dir):
        errors.append(f"[REV66_TRAFFIC_ATLAS] Missing traffic directory: {traffic_dir}")
        return stats

    for fn, exp_dim in sorted(EXPECTED_TRAFFIC_TEX_DIMS.items()):
        fp = os.path.join(traffic_dir, fn)
        if not os.path.isfile(fp):
            errors.append(f"[REV66_TRAFFIC_ATLAS] Missing required shared automotive atlas texture: assets/models/traffic/{fn}")
            continue
        stats["count"] += 1
        sz = os.path.getsize(fp)
        stats["bytes"] += sz
        with Image.open(fp) as im:
            w, h = im.size
            mode = im.mode
        if w != exp_dim or h != exp_dim:
            errors.append(
                f"[REV66_TRAFFIC_ATLAS] Dimension mismatch for {fn}: got {w}x{h}, expected {exp_dim}x{exp_dim}"
            )
        if fn.lower().endswith((".jpg", ".jpeg")):
            check_jpeg_baseline_no_icc(fp, errors)
        if fn.endswith("_orm.png") and mode != "RGB":
            errors.append(f"[REV66_TRAFFIC_ATLAS] {fn} must be RGB PNG, got mode={mode}")
        if fn.endswith("_normal.png"):
            if mode != "RGB":
                errors.append(f"[REV66_TRAFFIC_ATLAS] {fn} must be RGB PNG, got mode={mode}")
            else:
                slope = measure_normal_mean_slope(fp)
                stats["normal_slope"] = slope
                if slope > REV64_ARCH_MEAN_SLOPE_MAX:
                    errors.append(
                        f"[REV64_PBR_NORMAL] Automotive atlas normal '{fn}' mean_slope={slope:.4f} > {REV64_ARCH_MEAN_SLOPE_MAX:.2f}"
                    )
        if not pre_import_mode:
            imp_fp = fp + ".import"
            if not os.path.isfile(imp_fp):
                errors.append(f"[REV66_TRAFFIC_ATLAS] Missing .import for assets/models/traffic/{fn}")
            else:
                try:
                    imp_txt = open(imp_fp, "r", encoding="utf-8").read()
                    if "compress/mode=2" not in imp_txt:
                        errors.append(f"[REV66_TRAFFIC_ATLAS] {fn}.import missing compress/mode=2")
                    if fn.endswith("_normal.png"):
                        if "compress/high_quality=true" not in imp_txt:
                            errors.append(
                                f"[REV64_PBR_NORMAL] Automotive atlas normal '{fn}.import' missing compress/high_quality=true"
                            )
                        else:
                            stats["hq_normal"] = True
                except OSError as exc:
                    errors.append(f"[REV66_TRAFFIC_ATLAS] Failed reading {fn}.import: {exc}")
        vram_mb = (w * h * 1.0 * 1.3333) / (1024.0 * 1024.0)
        stats["vram_mb"] += vram_mb
        print(f"  OK traffic/{fn:34s} | {w:4d}x{h:<4d} | {sz/1024:6.1f} KB | ~{vram_mb:.2f} MB VRAM")

    return stats


def verify_rev64_machinery_glb(
    gltf: dict,
    glb_fp: str,
    rel: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
) -> None:
    """ADR-0008 Rev 6.4 Hard CI Gate [REV64_VEHICLE_QUALITY] for 13 rebuilt machinery/crane/barge/yard/motorbike-row GLBs."""
    if spec.get("rev64_pure_machinery"):
        for m in gltf.get("materials", []):
            mname = str(m.get("name") or "")
            ml = mname.lower()
            if any(tok in ml for tok in REV64_FORBIDDEN_MACHINERY_MAT_TOKENS):
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] {rel}: pure machinery/crane/barge GLB uses forbidden wall/building atlas '{mname}'"
                )
        for im_ent in gltf.get("images", []):
            uri_l = str(im_ent.get("uri") or "").lower()
            if any(
                tok in uri_l
                for tok in (
                    "vn_km02_industrial",
                    "vn_km03_port_logistics",
                    "vn_km04_bridge_river",
                    "vn_km05_vungtau_bienhoa",
                    "vn_facades_",
                    "vn_transit_arch",
                )
            ):
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] {rel}: pure machinery/crane/barge GLB references forbidden wall/building texture '{uri_l}'"
                )
        for mesh in gltf.get("meshes", []):
            for prim in mesh.get("primitives", []):
                if "COLOR_0" not in prim.get("attributes", {}):
                    errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: rebuilt machinery GLB missing COLOR_0 stream")
                    break

    if not pre_import_mode:
        imp_fp = glb_fp + ".import"
        if not os.path.isfile(imp_fp):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {rel}.import missing (rebuilt Rev 6.4 asset requires meshes/generate_lods=true)"
            )
        else:
            try:
                imp_txt = open(imp_fp, "r", encoding="utf-8").read()
                if "meshes/generate_lods=true" not in imp_txt:
                    errors.append(
                        f"[REV64_VEHICLE_QUALITY] {rel}.import must set meshes/generate_lods=true (ADR-0008 Rev 6.4)"
                    )
            except OSError as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {rel}.import: {exc}")


def check_jpeg_baseline_no_icc(jpg_path: str, errors: list):
    with open(jpg_path, "rb") as f:
        data = f.read()
    if not data.startswith(b"\xff\xd8"):
        errors.append(f"[JPG] Bad SOI header: {jpg_path}")
        return
    if b"ICC_PROFILE" in data:
        errors.append(f"[JPG] Embedded ICC profile found in {os.path.basename(jpg_path)}")
    i = 2
    found_sof0 = False
    while i < len(data) - 4:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if marker == 0xDA:
            break
        seg_len = struct.unpack_from(">H", data, i)[0]
        if marker == 0xC0:
            found_sof0 = True
        elif marker == 0xC2:
            errors.append(f"[JPG] Progressive JPEG (SOF2) forbidden in {os.path.basename(jpg_path)}")
        i += seg_len
    if not found_sof0:
        errors.append(f"[JPG] Missing baseline SOF0 marker in {os.path.basename(jpg_path)}")


def main() -> int:
    pre_import_mode = "--pre-import" in sys.argv[1:]
    errors = []
    if Image is None:
        print("[FAIL] Pillow (PIL) is required to verify textures in verify_world_vn_assets.py.")
        return 1

    print(f"=== 1. Verifying {len(EXPECTED_TEX_DIMS)} Photorealistic Square PoT PBR Textures in assets/world_vn/textures/ ===")
    tex_bytes = 0
    est_vram_mb = 0.0
    found_tex = set()
    if not os.path.isdir(TEX_DIR):
        errors.append(f"Missing texture dir: {TEX_DIR}")
    else:
        for fn in sorted(os.listdir(TEX_DIR)):
            if fn.endswith(".import"):
                continue
            fp = os.path.join(TEX_DIR, fn)
            if not os.path.isfile(fp):
                continue
            found_tex.add(fn)
            sz = os.path.getsize(fp)
            tex_bytes += sz
            with Image.open(fp) as im:
                w, h = im.size
                mode = im.mode
            is_pot = (w == h) and (w > 0) and ((w & (w - 1)) == 0)
            if not is_pot:
                errors.append(f"[TEX] Non-square/non-PoT texture {fn}: {w}x{h}")
            exp_dim = EXPECTED_TEX_DIMS.get(fn)
            if exp_dim is None:
                errors.append(f"[TEX] Unexpected extra texture file: {fn}")
            elif w != exp_dim or h != exp_dim:
                errors.append(f"[TEX] Dimension mismatch for {fn}: got {w}x{h}, expected {exp_dim}x{exp_dim}")
            if fn.lower().endswith((".jpg", ".jpeg")):
                check_jpeg_baseline_no_icc(fp, errors)
            if fn in ("vn_foliage_atlas_rgba.png", "vn_horizon_25d_albedo.png", "vn_verge_grass_atlas_rgba.png", "vn_rev63_river_reeds_rgba.png") and mode != "RGBA":
                errors.append(f"[TEX] {fn} must be RGBA PNG, got mode={mode}")
            if fn in ALPHA_DILATED_TEX and mode == "RGBA":
                verify_alpha_dilated_rgba(fp, fn, errors)
            if fn in ("vn_detail_micro_normal.png", "vn_rev63_street_chaos_normal.png", "vn_rev63_riverbank_stone_normal.png", "vn_ql20_rubber_bark_normal.png", "vn_langa_raft_pbr_normal.png", "vn_dabachong_granite_normal.png", "vn_baoloc_basalt_cliff_normal.png", "vn_baoloc_mossy_bark_normal.png"):
                if mode != "RGB":
                    errors.append(f"[TEX] {fn} must be RGB PNG, got mode={mode}")
                else:
                    with Image.open(fp) as im_n:
                        raw = im_n.tobytes()
                    n_px = max(1, len(raw) // 3)
                    mr = sum(raw[0::3]) / n_px
                    mg = sum(raw[1::3]) / n_px
                    mb = sum(raw[2::3]) / n_px
                    min_b = 235.0 if fn == "vn_detail_micro_normal.png" else 210.0
                    if not (120.0 <= mr <= 136.0 and 120.0 <= mg <= 136.0 and mb >= min_b):
                        errors.append(f"[TEX] {fn} unbalanced OpenGL normal mean=({mr:.1f},{mg:.1f},{mb:.1f})")
            vram_mb = (w * h * 1.0 * 1.3333) / (1024.0 * 1024.0)
            est_vram_mb += vram_mb
            print(f"  OK {fn:34s} | {w:4d}x{h:<4d} | {sz/1024:6.1f} KB | ~{vram_mb:.2f} MB VRAM")
        for req_fn in sorted(EXPECTED_TEX_DIMS):
            if req_fn not in found_tex:
                errors.append(f"[TEX] Missing required texture: {req_fn}")

    print(f"  Texture Count: {len(found_tex)}/{len(EXPECTED_TEX_DIMS)} | Est VRAM (8bpp BPTC/ASTC + mips): {est_vram_mb:.2f} MB (cap <= {REV66_WORLD_TEX_VRAM_CAP_MB:.2f} MB)")
    if len(found_tex) != len(EXPECTED_TEX_DIMS):
        errors.append(f"[TEX] Expected exactly {len(EXPECTED_TEX_DIMS)} textures, found {len(found_tex)}")
    if est_vram_mb > REV66_WORLD_TEX_VRAM_CAP_MB:
        errors.append(f"[VRAM] Estimated World VN texture VRAM {est_vram_mb:.2f} MB exceeds {REV66_WORLD_TEX_VRAM_CAP_MB:.2f} MB budget!")

    rev64_nrm = verify_rev64_normal_maps(TEX_DIR, errors, pre_import_mode=pre_import_mode)
    arch_slopes = [rev64_nrm["slopes"][k] for k in REV64_ARCH_NORMAL_MAPS if k in rev64_nrm["slopes"]]
    max_arch_slope = max(arch_slopes) if arch_slopes else 0.0
    micro_slope = rev64_nrm["slopes"].get("vn_detail_micro_normal.png", 0.0)
    print(
        f"  [REV64_PBR_NORMAL] Arch{len(REV64_ARCH_NORMAL_MAPS)} max_mean_slope={max_arch_slope:.4f} (<=0.08) | "
        f"micro_normal={micro_slope:.4f} (<=0.05) | HQ normal imports={rev64_nrm['hq_checked']}/{rev64_nrm['normal_count']}"
    )

    print(f"\n=== 2. Verifying ALL {len(EXPECTED_GLBS)} Photorealistic World VN GLBs (ADR-0008 Rev 6.6) ===")
    glb_bytes = 0
    total_tris = 0
    s2_bytes = 0
    s2_tris = 0
    s3_bytes = 0
    s3_tris = 0
    s4_bytes = 0
    s4_tris = 0
    s5_bytes = 0
    s5_tris = 0
    s6_bytes = 0
    s6_tris = 0
    s7_bytes = 0
    s7_tris = 0
    s8_bytes = 0
    s8_tris = 0
    s9_bytes = 0
    s9_tris = 0
    s10_bytes = 0
    s10_tris = 0
    s11_bytes = 0
    s11_tris = 0
    s12_bytes = 0
    s12_tris = 0
    s13_bytes = 0
    s13_tris = 0
    s14_bytes = 0
    s14_tris = 0
    s15_bytes = 0
    s15_tris = 0
    s16_bytes = 0
    s16_tris = 0
    s17_bytes = 0
    s17_tris = 0
    s18_bytes = 0
    s18_tris = 0
    s19_bytes = 0
    s19_tris = 0
    s20_bytes = 0
    s20_tris = 0
    s21_bytes = 0
    s21_tris = 0
    s22_bytes = 0
    s22_tris = 0
    s23_bytes = 0
    s23_tris = 0
    s24_bytes = 0
    s24_tris = 0
    for rel, spec in EXPECTED_GLBS.items():
        fp = os.path.join(WORLD_DIR, *rel.split("/"))
        if not os.path.isfile(fp):
            errors.append(f"[GLB] Missing deliverable: assets/world_vn/{rel}")
            continue
        try:
            gltf, bin_data, fsize = parse_glb(fp)
        except Exception as exc:
            errors.append(f"[GLB] Invalid GLB {rel}: {exc}")
            continue

        glb_bytes += fsize
        tris, (ax, ay, az), pts = count_tris_and_aabb(gltf, bin_data)
        total_tris += tris
        if spec.get("stage") == 2:
            s2_bytes += fsize
            s2_tris += tris
        elif spec.get("stage") == 3:
            s3_bytes += fsize
            s3_tris += tris
        elif spec.get("stage") == 4:
            s4_bytes += fsize
            s4_tris += tris
        elif spec.get("stage") == 5:
            s5_bytes += fsize
            s5_tris += tris
        elif spec.get("stage") == 6:
            s6_bytes += fsize
            s6_tris += tris
        elif spec.get("stage") == 7:
            s7_bytes += fsize
            s7_tris += tris
        elif spec.get("stage") == 8:
            s8_bytes += fsize
            s8_tris += tris
        elif spec.get("stage") == 9:
            s9_bytes += fsize
            s9_tris += tris
        elif spec.get("stage") == 10:
            s10_bytes += fsize
            s10_tris += tris
        elif spec.get("stage") == 11:
            s11_bytes += fsize
            s11_tris += tris
        elif spec.get("stage") == 12:
            s12_bytes += fsize
            s12_tris += tris
        elif spec.get("stage") == 13:
            s13_bytes += fsize
            s13_tris += tris
        elif spec.get("stage") == 14:
            s14_bytes += fsize
            s14_tris += tris
        elif spec.get("stage") == 15:
            s15_bytes += fsize
            s15_tris += tris
        elif spec.get("stage") == 16:
            s16_bytes += fsize
            s16_tris += tris
        elif spec.get("stage") == 17:
            s17_bytes += fsize
            s17_tris += tris
        elif spec.get("stage") == 18:
            s18_bytes += fsize
            s18_tris += tris
        elif spec.get("stage") == 19:
            s19_bytes += fsize
            s19_tris += tris
        elif spec.get("stage") == 20:
            s20_bytes += fsize
            s20_tris += tris
        elif spec.get("stage") == 21:
            s21_bytes += fsize
            s21_tris += tris
        elif spec.get("stage") == 22:
            s22_bytes += fsize
            s22_tris += tris
        elif spec.get("stage") == 23:
            s23_bytes += fsize
            s23_tris += tris
        elif spec.get("stage") == 24:
            s24_bytes += fsize
            s24_tris += tris
        mats = gltf.get("materials", [])

        if tris > spec["max_tris"]:
            errors.append(f"[POLY] {rel}: {tris} tris > cap {spec['max_tris']}")
        if "min_tris" in spec and tris < spec["min_tris"]:
            errors.append(f"[POLY] {rel}: {tris} tris < floor {spec['min_tris']}")
        if "max_mats" in spec and len(mats) > spec["max_mats"]:
            errors.append(f"[MATS] {rel}: {len(mats)} materials > cap {spec['max_mats']}")
        if "max_kb" in spec and (fsize / 1024.0) > float(spec["max_kb"]):
            errors.append(f"[SIZE] {rel}: {fsize/1024.0:.1f} KB > cap {float(spec['max_kb']):.1f} KB")
        lo_y, hi_y = spec["ground_y"]
        tol = 0.05 if spec.get("stage") == 1 else 0.005
        if not (lo_y - tol <= ay[0] <= hi_y + tol):
            errors.append(f"[GROUND] {rel}: min Y={ay[0]:.3f} outside {spec['ground_y']}")

        # Check for NaN vertices
        for p in pts:
            if any(c != c for c in p):
                errors.append(f"[NAN] {rel} contains NaN vertex coordinates!")
                break

        # Strictly verify ALL textures are external relative ../textures/<file> URIs (NEVER embedded!)
        for im_ent in gltf.get("images", []):
            if "bufferView" in im_ent:
                errors.append(f"[URI] Embedded texture binary forbidden in {rel}: {im_ent}")
            uri = im_ent.get("uri", "")
            if not uri.startswith("../textures/"):
                errors.append(f"[URI] Expected relative '../textures/' URI in {rel}, got '{uri}'")
            else:
                resolved = os.path.normpath(os.path.join(os.path.dirname(fp), uri))
                if not os.path.isfile(resolved):
                    errors.append(f"[URI] Missing referenced texture {uri} in {rel}")

        # Foliage MASK vs Opaque CULL_BACK checks
        if spec.get("foliage"):
            found_mask = False
            co_lo, co_hi = spec.get("alpha_cutoff_range", (0.35, 0.50))
            for m in mats:
                am = m.get("alphaMode", "OPAQUE")
                if am == "BLEND":
                    errors.append(f"[FOLIAGE] {rel} material '{m.get('name')}' uses forbidden alphaMode=BLEND!")
                if am == "MASK":
                    found_mask = True
                    co = float(m.get("alphaCutoff", 0.5))
                    if not (co_lo <= co <= co_hi):
                        errors.append(f"[FOLIAGE] {rel} alphaCutoff={co} outside [{co_lo:.2f}..{co_hi:.2f}]")
                    if not m.get("doubleSided", False):
                        errors.append(f"[FOLIAGE] {rel} MASK material missing doubleSided=true")
            if not found_mask:
                errors.append(f"[FOLIAGE] {rel} has no alphaMode=MASK material")
        else:
            for m in mats:
                if m.get("doubleSided", False):
                    errors.append(f"[CULL] Opaque GLB {rel} material '{m.get('name')}' has doubleSided=true")

        # Lamp emissive check
        if spec.get("lamp"):
            has_lamp_em = any(
                m.get("name") == "mat_lamp_emissive"
                and (not m.get("pbrMetallicRoughness", {}).get("baseColorTexture"))
                and any(float(c) > 0.05 for c in m.get("emissiveFactor", [0, 0, 0]))
                for m in mats
            )
            if not has_lamp_em:
                errors.append(f"[LAMP] {rel} missing untextured emissive 'mat_lamp_emissive' material!")

        # Vertex color COLOR_0 check for TOE3 MultiMesh tint_rgb-ready kits & 100% (32/32) foliage GLBs
        if spec.get("require_color_0") or spec.get("foliage"):
            has_c0 = all(
                "COLOR_0" in prim.get("attributes", {})
                for mesh in gltf.get("meshes", [])
                for prim in mesh.get("primitives", [])
            )
            if not has_c0:
                errors.append(f"[COLOR_0] {rel} missing required COLOR_0 vertex color stream for TOE3/foliage AO!")

        # Specific clearance & contract checks (Stage 1..17 + Rev 6.1 Baked AO & Glass + Rev 6.4/6.5 Machinery & Foliage LODs)
        extra_note = ""
        if spec.get("rev64_machinery"):
            verify_rev64_machinery_glb(gltf, fp, rel, spec, errors, pre_import_mode=pre_import_mode)
            extra_note += " | rev64_mach=OK"
        if spec.get("foliage") and spec.get("stage", 0) >= 8:
            imp_fp = fp + ".import"
            if not os.path.isfile(imp_fp):
                if pre_import_mode and spec.get("stage", 0) >= 10:
                    extra_note += " | import=PENDING(--pre-import)"
                else:
                    errors.append(
                        f"[FOLIAGE_IMPORT] {rel}.import missing (ADR-0008 Rev 6.1 requires meshes/generate_lods=false on all stage>=8 foliage)"
                    )
            else:
                try:
                    imp_txt = open(imp_fp, "r", encoding="utf-8").read()
                    if "meshes/generate_lods=false" not in imp_txt:
                        errors.append(
                            f"[FOLIAGE_IMPORT] {rel}.import must set meshes/generate_lods=false (ADR-0008 Rev 6.1)"
                        )
                except OSError as exc:
                    errors.append(f"[FOLIAGE_IMPORT] Failed reading {rel}.import: {exc}")
        if spec.get("require_baked_ao"):
            ao_min, ao_max, ao_span = verify_baked_vertex_ao(gltf, bin_data, rel, errors)
            extra_note += f" | baked_ao=[{ao_min:.2f}..{ao_max:.2f}] (span={ao_span:.2f})"
        if spec.get("stage", 0) >= 8 and not spec.get("foliage"):
            g_cnt = verify_reflective_glass_materials(gltf, rel, errors)
            if g_cnt > 0:
                extra_note += f" | glass_mats={g_cnt}"
        if spec.get("stage", 0) >= 10:
            bcf_max, eff_p95 = verify_physical_albedo_and_softness(gltf, bin_data, fp, rel, spec, errors)
            extra_note += f" | rev62_bcf<={bcf_max:.2f} eff_p95={eff_p95:.2f}"
        if rel == "landmarks/hero_bxmd_moi_terminal.glb":
            apron_blockers = [p for p in pts if p[2] > 3.20 and 0.05 < p[1] < 5.60]
            canopy_ys = [p[1] for p in pts if p[2] > 4.5 and p[1] > 1.0]
            min_clear = min(canopy_ys) if canopy_ys else 0.0
            if apron_blockers:
                errors.append(f"[CLEAR] BXMD Terminal apron Z>3.2 obstructed below Y=5.60m by {len(apron_blockers)} verts!")
            if min_clear < 5.80:
                errors.append(f"[CLEAR] BXMD Terminal outer canopy clearance {min_clear:.2f}m < 5.80m")
            extra_note = f" | canopy_clear={min_clear:.2f}m"
        elif rel == "landmarks/hero_bxmd_gate.glb":
            gate_blockers = [p for p in pts if abs(p[0]) <= 7.00 and p[1] < 6.40]
            gate_over = [p[1] for p in pts if abs(p[0]) <= 7.00]
            min_clear = min(gate_over) if gate_over else 0.0
            if gate_blockers:
                errors.append(f"[CLEAR] BXMD Gate opening |X|<=7.0 Y<6.40 obstructed by {len(gate_blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] BXMD Gate overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note = f" | clear_W>=14.0m clear_H={min_clear:.2f}m"
        elif rel == "landmarks/hero_metro_viaduct_span.glb":
            span_l = az[1] - az[0]
            span_w = ax[1] - ax[0]
            if abs(span_l - 32.0) > 0.25:
                errors.append(f"[VIADUCT] Length {span_l:.2f}m != 32.0m")
            if abs(span_w - 10.6) > 0.35:
                errors.append(f"[VIADUCT] Width {span_w:.2f}m != 10.6m")
            side_over = [p[1] for p in pts if abs(p[0]) >= 2.00 and p[1] > 2.50]
            min_clear = min(side_over) if side_over else 0.0
            if min_clear < 6.80:
                errors.append(f"[VIADUCT] Underside clear_H {min_clear:.2f}m < 6.80m")
            extra_note = f" | L={span_l:.1f}m W={span_w:.1f}m clear_H={min_clear:.2f}m Y0={ay[0]:.2f}m"
        elif rel == "landmarks/hero_gantry_qcvn_km01.glb":
            span_w = ax[1] - ax[0]
            if abs(span_w - 24.5) > 0.30:
                errors.append(f"[GANTRY] Width {span_w:.2f}m != 24.5m")
            over_ys = [p[1] for p in pts if abs(p[0]) <= 11.0]
            min_clear = min(over_ys) if over_ys else 0.0
            if min_clear < 6.40:
                errors.append(f"[GANTRY] Overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note = f" | span_W={span_w:.1f}m clear_H={min_clear:.2f}m"
        elif rel == "props/prop_vn_traffic_light.glb":
            arm_ys = [p[1] for p in pts if p[0] < -1.15]
            min_clear = min(arm_ys) if arm_ys else 0.0
            if min_clear < 5.50:
                errors.append(f"[TRAFFIC_LIGHT] Cantilever overhang clearance {min_clear:.2f}m < 5.50m")
            if ax[0] > -5.15:
                errors.append(f"[TRAFFIC_LIGHT] Cantilever arm -X reach {ax[0]:.2f}m > -5.15m (expect ~-5.2m)")
            mat_names = [m.get("name", "") for m in mats]
            if mat_names != ["mat_signs_props", "mat_traffic_countdown_live"]:
                errors.append(f"[TRAFFIC_LIGHT] Expected mats ['mat_signs_props', 'mat_traffic_countdown_live'], got {mat_names}")
            live_pos_uv = []
            for mesh in gltf.get("meshes", []):
                for prim in mesh.get("primitives", []):
                    if prim.get("material") == 1:
                        p_arr = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
                        uv_arr = read_accessor_vec2(gltf, bin_data, prim["attributes"]["TEXCOORD_0"])
                        live_pos_uv.extend(zip(p_arr, uv_arr))
            if not live_pos_uv:
                errors.append("[TRAFFIC_LIGHT] No geometry bound to mat_traffic_countdown_live!")
            else:
                has_pos_z = any(p[2] > 0.05 for p, _ in live_pos_uv)
                has_neg_z = any(p[2] < -0.05 for p, _ in live_pos_uv)
                if not (has_pos_z and has_neg_z):
                    errors.append(f"[TRAFFIC_LIGHT] Live display missing dual faces (+Z={has_pos_z}, -Z={has_neg_z})")
                ov_lens = [(p, uv) for p, uv in live_pos_uv if p[0] < -3.0 and uv[0] <= 0.42]
                ov_cnt = [(p, uv) for p, uv in live_pos_uv if p[0] < -2.5 and uv[0] >= 0.44]
                if not ov_lens or not ov_cnt:
                    errors.append("[TRAFFIC_LIGHT] Missing overhead 3-lens or 2-digit countdown UV islands!")
                else:
                    y_hi = max(p[1] for p, _ in ov_lens)
                    y_lo = min(p[1] for p, _ in ov_lens)
                    v_top = [uv[1] for p, uv in ov_lens if abs(p[1] - y_hi) < 0.02]
                    v_bot = [uv[1] for p, uv in ov_lens if abs(p[1] - y_lo) < 0.02]
                    if not v_top or max(v_top) > 0.06:
                        errors.append(f"[TRAFFIC_LIGHT] 3-lens top glTF V={v_top} (must be <=0.06 for Red TOP)")
                    if not v_bot or min(v_bot) < 0.94:
                        errors.append(f"[TRAFFIC_LIGHT] 3-lens bot glTF V={v_bot} (must be >=0.94 for Green BOTTOM)")
            extra_note = f" | reach_X={ax[0]:.2f}m clear={min_clear:.2f}m"
        # --- STAGE 2 STRICT DRIVE-THROUGH & CLEARANCE CHECKS ---
        elif rel == "landmarks/hero_den_hung_gate.glb":
            blockers = [p for p in pts if abs(p[0]) <= 5.50 and p[1] < 6.50]
            over = [p[1] for p in pts if abs(p[0]) <= 5.50]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Den Hung Gate opening |X|<=5.5 Y<6.5 obstructed by {len(blockers)} verts!")
            if min_clear < 6.50:
                errors.append(f"[CLEAR] Den Hung Gate overhead clearance {min_clear:.2f}m < 6.50m")
            extra_note = f" | clear_W>=11.0m clear_H={min_clear:.2f}m"
        elif rel == "landmarks/hero_tram_xang_hiep_phu.glb":
            blockers = [p for p in pts if abs(p[2]) <= 4.50 and p[1] < 5.20]
            over = [p[1] for p in pts if abs(p[2]) <= 4.50]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Hiep Phu Fuel Pad lane |Z|<=4.5 Y<5.2 obstructed by {len(blockers)} verts!")
            if min_clear < 5.20:
                errors.append(f"[CLEAR] Hiep Phu Fuel Pad overhead clearance {min_clear:.2f}m < 5.20m")
            extra_note = f" | lane_Z=[-4.5..+4.5] clear_H={min_clear:.2f}m"
        elif rel == "landmarks/hero_gara_binh_an.glb":
            # Flush floor pit decal <= 0.05m allowed; strictly zero obstruction 0.05m < Y < 5.50m!
            blockers = [p for p in pts if abs(p[0]) <= 3.80 and 0.05 < p[1] < 5.50]
            over = [p[1] for p in pts if abs(p[0]) <= 3.80 and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Gara Binh An repair lane |X|<=3.8 0.05<Y<5.5 obstructed by {len(blockers)} verts!")
            if min_clear < 5.50:
                errors.append(f"[CLEAR] Gara Binh An overhead clearance {min_clear:.2f}m < 5.50m")
            extra_note = f" | bay_X=[-3.8..+3.8] clear_H={min_clear:.2f}m"
        elif rel == "landmarks/hero_tong_kho_dai_an.glb":
            blockers = [p for p in pts if abs(p[0]) <= 6.00 and p[1] < 5.40]
            over = [p[1] for p in pts if abs(p[0]) <= 6.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tong Kho Dai An portal |X|<=6.0 Y<5.4 obstructed by {len(blockers)} verts!")
            if min_clear < 5.40:
                errors.append(f"[CLEAR] Tong Kho Dai An overhead clearance {min_clear:.2f}m < 5.40m")
            extra_note = f" | clear_W>=12.0m clear_H={min_clear:.2f}m"
        elif rel == "props/prop_vn_gantry_lane_blue.glb":
            over = [p[1] for p in pts if p[0] < -1.00]
            min_clear = min(over) if over else 0.0
            if min_clear < 5.40:
                errors.append(f"[CLEAR] Blue Lane Gantry arm clearance {min_clear:.2f}m < 5.40m")
            if ax[0] > -8.00:
                errors.append(f"[GANTRY] Blue Lane Gantry arm -X reach {ax[0]:.2f}m > -8.00m")
            extra_note = f" | reach_X={ax[0]:.2f}m clear_H={min_clear:.2f}m"
        # --- STAGE 3 STRICT DRIVE-THROUGH & CLEARANCE CHECKS ---
        elif rel == "landmarks/hero_tan_van_overpass_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) < 12.20 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) < 12.20]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tan Van Overpass Gantry span |X|<12.2 Y<6.4 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Tan Van Overpass Gantry overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note = f" | clear_W>=24.4m clear_H={min_clear:.2f}m"
        elif rel == "landmarks/hero_tram_xang_nam_dong.glb":
            blockers = [p for p in pts if abs(p[2]) <= 4.50 and p[1] < 5.40]
            over = [p[1] for p in pts if abs(p[2]) <= 4.50]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Nam Dong Fuel Pad lane |Z|<=4.5 Y<5.4 obstructed by {len(blockers)} verts!")
            if min_clear < 5.40:
                errors.append(f"[CLEAR] Nam Dong Fuel Pad overhead clearance {min_clear:.2f}m < 5.40m")
            extra_note = f" | lane_Z=[-4.5..+4.5] clear_H={min_clear:.2f}m"
        elif rel == "landmarks/hero_port_gate_tan_phuc.glb":
            blockers = [p for p in pts if abs(p[0]) <= 6.50 and p[1] < 5.80]
            over = [p[1] for p in pts if abs(p[0]) <= 6.50]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Port Gate Tan Phuc opening |X|<=6.5 Y<5.8 obstructed by {len(blockers)} verts!")
            if min_clear < 5.80:
                errors.append(f"[CLEAR] Port Gate Tan Phuc overhead clearance {min_clear:.2f}m < 5.80m")
            extra_note = f" | clear_W>=13.0m clear_H={min_clear:.2f}m"
        # --- STAGE 4 STRICT DRIVE-THROUGH & BRIDGE MODULE CHECKS ---
        elif rel == "heroes/hero_bridge_entry_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) <= 12.60 and p[1] < 6.80]
            over = [p[1] for p in pts if abs(p[0]) <= 12.60]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Bridge Entry Gantry span |X|<=12.6 Y<6.8 obstructed by {len(blockers)} verts!")
            if min_clear < 6.80:
                errors.append(f"[CLEAR] Bridge Entry Gantry overhead clearance {min_clear:.2f}m < 6.80m")
            extra_note = f" | clear_W>=25.2m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_bridge_dongnai_parapet_span.glb":
            span_l = az[1] - az[0]
            if abs(span_l - 30.0) > 0.15:
                errors.append(f"[BRIDGE] Parapet span length {span_l:.2f}m != 30.0m")
            if ax[0] < -0.02 or ax[1] > 2.25:
                errors.append(f"[BRIDGE] Parapet span X={ax} outside [0.0..+2.15m]")
            extra_note = f" | L={span_l:.1f}m X=[{ax[0]:.2f}..{ax[1]:.2f}] H={ay[1]:.2f}m"
        # --- STAGE 5 STRICT DRIVE-THROUGH, FLYOVER & INTERCHANGE CHECKS ---
        elif rel == "heroes/hero_vungtau_flyover_pier.glb":
            blockers = [p for p in pts if abs(p[0]) <= 4.05 and p[1] < 5.35]
            if blockers:
                errors.append(f"[CLEAR] Vung Tau Flyover Pier center gap |X|<=4.05 Y<5.35 obstructed by {len(blockers)} verts!")
            extra_note = f" | center_gap>=8.2m cap_W={ax[1]-ax[0]:.1f}m H={ay[1]:.2f}m"
        elif rel == "heroes/hero_vungtau_flyover_xbrace.glb":
            span_l = az[1] - az[0]
            span_w = ax[1] - ax[0]
            if abs(span_l - 30.0) > 0.15 or abs(span_w - 22.2) > 0.25:
                errors.append(f"[FLYOVER] X-Brace dims W={span_w:.2f} L={span_l:.2f} != 22.2x30.0m")
            extra_note = f" | W={span_w:.1f}m L={span_l:.1f}m H={ay[1]:.2f}m"
        elif rel == "heroes/hero_vungtau_qcvn_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) <= 12.50 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) <= 12.50]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Vung Tau QCVN Gantry |X|<=12.5 Y<6.4 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Vung Tau QCVN Gantry overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note = f" | span_W={ax[1]-ax[0]:.1f}m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_tram_xang_bienhoa_dong.glb":
            blockers = [p for p in pts if (-7.50 <= p[2] <= -1.50) and p[1] < 5.55]
            over = [p[1] for p in pts if (-7.50 <= p[2] <= -1.50)]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Bien Hoa Dong Fuel Pad lane Z in [-7.5..-1.5] Y<5.55 obstructed by {len(blockers)} verts!")
            if min_clear < 5.55:
                errors.append(f"[CLEAR] Bien Hoa Dong Fuel Pad overhead clearance {min_clear:.2f}m < 5.55m")
            extra_note = f" | lane_Z=[-7.5..-1.5] clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_tram_dung_bienhoa.glb":
            blockers = [p for p in pts if (-7.50 <= p[2] <= -1.00) and p[1] < 5.50]
            over = [p[1] for p in pts if (-7.50 <= p[2] <= -1.00)]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Bien Hoa Rest Bay lane Z in [-7.5..-1.0] Y<5.50 obstructed by {len(blockers)} verts!")
            if min_clear < 5.50:
                errors.append(f"[CLEAR] Bien Hoa Rest Bay overhead clearance {min_clear:.2f}m < 5.50m")
            extra_note = f" | bay_Z=[-7.5..-1.0] clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_kcn_bienhoa_gateway.glb":
            blockers = [p for p in pts if abs(p[0]) <= 7.00 and p[1] < 5.60]
            over = [p[1] for p in pts if abs(p[0]) <= 7.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] KCN Bien Hoa Gateway |X|<=7.0 Y<5.6 obstructed by {len(blockers)} verts!")
            if min_clear < 5.60:
                errors.append(f"[CLEAR] KCN Bien Hoa Gateway overhead clearance {min_clear:.2f}m < 5.60m")
            extra_note = f" | clear_W>=14.0m clear_H={min_clear:.2f}m"
        elif rel == "buildings/kit_vn_dongnai_toll_canopy.glb":
            blockers = [p for p in pts if (1.15 <= abs(p[0]) <= 10.20) and p[1] < 5.50]
            over = [p[1] for p in pts if (1.15 <= abs(p[0]) <= 10.20)]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Dong Nai Toll Canopy lanes obstructed below Y=5.50m by {len(blockers)} verts!")
            if min_clear < 5.50:
                errors.append(f"[CLEAR] Dong Nai Toll Canopy overhead clearance {min_clear:.2f}m < 5.50m")
            extra_note = f" | dual_lanes_9.0m clear_H={min_clear:.2f}m"
        elif rel == "props/prop_vn_gantry_ql1_ql51_sign.glb":
            over = [p[1] for p in pts if p[0] < -1.00]
            min_clear = min(over) if over else 0.0
            if min_clear < 5.40:
                errors.append(f"[CLEAR] QL1/QL51 Cantilever Sign clearance {min_clear:.2f}m < 5.40m")
            if ax[0] > -8.50:
                errors.append(f"[GANTRY] QL1/QL51 Cantilever -X reach {ax[0]:.2f}m > -8.50m")
            extra_note = f" | reach_X={ax[0]:.2f}m clear_H={min_clear:.2f}m"
        elif rel == "props/prop_vn_underbridge_clearance_sign.glb":
            blockers = [p for p in pts if abs(p[0]) <= 4.95 and p[1] < 4.99]
            over = [p[1] for p in pts if abs(p[0]) <= 4.95]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Under-Bridge Clearance Portal |X|<=4.95 Y<4.99 obstructed by {len(blockers)} verts!")
            if min_clear < 5.00:
                errors.append(f"[CLEAR] Under-Bridge Clearance Portal overhead headroom {min_clear:.2f}m < 5.00m")
            extra_note = f" | clear_W>=9.9m clear_H={min_clear:.2f}m mats={len(mats)}"
        elif rel == "heroes/hero_kcn_bienhoa2_arch_gate.glb":
            left_blockers = [p for p in pts if (-10.00 <= p[0] <= -1.10) and p[1] < 6.40]
            right_blockers = [p for p in pts if (1.10 <= p[0] <= 10.00) and p[1] < 6.40]
            center_pier_xs = [abs(p[0]) for p in pts if abs(p[0]) < 1.10 and p[1] < 6.40]
            center_half_w = max(center_pier_xs) if center_pier_xs else 0.0
            over_l = [p[1] for p in pts if (-10.00 <= p[0] <= -1.10)]
            over_r = [p[1] for p in pts if (1.10 <= p[0] <= 10.00)]
            min_clear_l = min(over_l) if over_l else 0.0
            min_clear_r = min(over_r) if over_r else 0.0
            min_clear = min(min_clear_l, min_clear_r)
            if left_blockers:
                errors.append(f"[CLEAR] KCN BH2 Arch Gate left bay X in [-10.0..-1.1] Y<6.40 obstructed by {len(left_blockers)} verts!")
            if right_blockers:
                errors.append(f"[CLEAR] KCN BH2 Arch Gate right bay X in [+1.1..+10.0] Y<6.40 obstructed by {len(right_blockers)} verts!")
            if center_half_w > 0.90:
                errors.append(f"[CLEAR] KCN BH2 Arch Gate central pier width {center_half_w*2:.2f}m > 1.80m cap!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] KCN BH2 Arch Gate overhead clearance {min_clear:.2f}m < 6.40m (L={min_clear_l:.2f}m, R={min_clear_r:.2f}m)")
            extra_note += f" | dual_bays>=8.9m pier_W={center_half_w*2:.2f}m clear_H={min_clear:.2f}m"
        elif rel == "props/prop_vn_gantry_bon_nuoc_qcvn.glb":
            span_w = ax[1] - ax[0]
            if abs(span_w - 27.60) > 0.30:
                errors.append(f"[GANTRY] Bon Nuoc QCVN Gantry width {span_w:.2f}m != 27.60m")
            blockers = [p for p in pts if abs(p[0]) < 12.80 and p[1] < 6.60]
            over = [p[1] for p in pts if abs(p[0]) <= 12.20]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Bon Nuoc QCVN Gantry drive-through |X|<12.80 Y<6.60 obstructed by {len(blockers)} verts!")
            if min_clear < 6.60:
                errors.append(f"[CLEAR] Bon Nuoc QCVN Gantry overhead clearance {min_clear:.2f}m < 6.60m")
            extra_note += f" | span_W={span_w:.1f}m clear_W>=24.4m clear_H={min_clear:.2f}m"
        # --- v0.2.11 seg_02b KM 03 (TAM HIEP) STRICT DRIVE-THROUGH & CLEARANCE CHECKS ---
        elif rel == "heroes/hero_tamhiep_portal_gantry.glb":
            span_w = ax[1] - ax[0]
            if abs(span_w - 20.00) > 0.30:
                errors.append(f"[GANTRY] Tam Hiep Portal Gantry width {span_w:.2f}m != 20.00m")
            blockers = [p for p in pts if abs(p[0]) <= 9.10 and p[1] < 5.40]
            over = [p[1] for p in pts if abs(p[0]) <= 9.10]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tam Hiep Portal Gantry drive-through |X|<=9.10 Y<5.40 obstructed by {len(blockers)} verts!")
            if min_clear < 5.40:
                errors.append(f"[CLEAR] Tam Hiep Portal Gantry overhead clearance {min_clear:.2f}m < 5.40m")
            extra_note += f" | span_W={span_w:.1f}m clear_W>=18.2m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_tamhiep_welcome_arch.glb":
            span_w = ax[1] - ax[0]
            if abs(span_w - 22.00) > 0.30:
                errors.append(f"[ARCH] Tam Hiep Welcome Arch width {span_w:.2f}m != 22.00m")
            blockers = [p for p in pts if abs(p[0]) <= 9.35 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) <= 9.35]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tam Hiep Welcome Arch drive-through |X|<=9.35 Y<6.40 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Tam Hiep Welcome Arch overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note += f" | span_W={span_w:.1f}m clear_W>=18.7m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_tram_xang_suoi_linh.glb":
            blockers = [p for p in pts if (1.00 <= p[2] <= 6.80) and p[1] < 5.10]
            over = [p[1] for p in pts if (1.00 <= p[2] <= 5.40)]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Suoi Linh Fuel Station front lane Z in [1.0..6.8] Y<5.10 obstructed by {len(blockers)} verts!")
            if min_clear < 5.10:
                errors.append(f"[CLEAR] Suoi Linh Fuel Station canopy clearance {min_clear:.2f}m < 5.10m")
            extra_note += f" | lane_Z=[1.0..6.8] clear_H={min_clear:.2f}m"
        # --- v0.2.12 seg_02b KM 04 (NGA TU AMATA) STRICT DRIVE-THROUGH & CLEARANCE CHECKS ---
        elif rel == "heroes/hero_amata_kcn_gatehouse.glb":
            blockers = [p for p in pts if abs(p[0]) <= 8.20 and p[1] < 5.50]
            over = [p[1] for p in pts if abs(p[0]) <= 8.20]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Amata KCN Gatehouse boulevard |X|<=8.20 Y<5.50 obstructed by {len(blockers)} verts!")
            if min_clear < 5.50:
                errors.append(f"[CLEAR] Amata KCN Gatehouse canopy clearance {min_clear:.2f}m < 5.50m")
            extra_note += f" | clear_W>=16.4m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_amata_qcvn_gantry.glb":
            span_w = ax[1] - ax[0]
            if span_w < 24.40:
                errors.append(f"[GANTRY] Amata QCVN Gantry width {span_w:.2f}m < 24.40m")
            blockers = [p for p in pts if abs(p[0]) <= 12.10 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) <= 12.10]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Amata QCVN Gantry 6-lane span |X|<=12.10 Y<6.40 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Amata QCVN Gantry overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note += f" | span_W={span_w:.1f}m clear_W>=24.2m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_honai_garage_bay.glb":
            blockers = [p for p in pts if (-8.60 <= p[0] <= 0.60) and 0.05 < p[1] < 5.30]
            over = [p[1] for p in pts if (-8.60 <= p[0] <= 0.60) and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Ho Nai Garage Bay lane X in [-8.6..+0.6] 0.05<Y<5.30 obstructed by {len(blockers)} verts!")
            if min_clear < 5.30:
                errors.append(f"[CLEAR] Ho Nai Garage Bay overhead clearance {min_clear:.2f}m < 5.30m")
            extra_note += f" | bay_W=9.2m clear_H={min_clear:.2f}m"
        # --- v0.2.13 seg_02b KM 05 (BOT TRANG BOM & DAU GIAY) STRICT CLEARANCE & HEIGHT-CAP CHECKS ---
        elif rel == "heroes/hero_bot_trangbom_plaza.glb":
            # Verify ALL 4 wide 4.30m drive-through lanes centered at X = -8.55, -2.85, +2.85, +8.55m (+/-2.10m clear!)
            lane_centers = (-8.55, -2.85, 2.85, 8.55)
            min_lane_clear = 999.0
            for lc in lane_centers:
                blockers = [p for p in pts if abs(p[0] - lc) <= 2.10 and p[1] < 5.65]
                over = [p[1] for p in pts if abs(p[0] - lc) <= 2.10]
                lc_clear = min(over) if over else 0.0
                if blockers:
                    errors.append(f"[CLEAR] BOT Trang Bom lane X={lc:+.2f} (+/-2.10m) Y<5.65 obstructed by {len(blockers)} verts!")
                if lc_clear < 5.65:
                    errors.append(f"[CLEAR] BOT Trang Bom lane X={lc:+.2f} overhead clearance {lc_clear:.2f}m < 5.65m")
                min_lane_clear = min(min_lane_clear, lc_clear)
            extra_note += f" | 4x4.30m_lanes clear_H={min_lane_clear:.2f}m"
        elif rel == "heroes/hero_daugiay_roundabout_island.glb":
            diam_x = ax[1] - ax[0]
            diam_z = az[1] - az[0]
            if abs(diam_x - 31.00) > 0.30 or abs(diam_z - 31.00) > 0.30:
                errors.append(f"[ROUNDABOUT] Dau Giay Island diameter {diam_x:.2f}x{diam_z:.2f}m != 31.00m (R=15.5m)")
            if ay[1] > 4.20:
                errors.append(f"[CLEAR] Dau Giay Roundabout Island maxY={ay[1]:.2f}m > 4.20m bridge soffit cap!")
            extra_note += f" | R={0.5*diam_x:.2f}m maxY={ay[1]:.2f}m<=4.20m"
        elif rel == "heroes/hero_daugiay_qcvn_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) <= 12.20 and p[1] < 6.50]
            over = [p[1] for p in pts if abs(p[0]) <= 12.20]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Dau Giay QCVN Gantry 6-lane span |X|<=12.20 Y<6.50 obstructed by {len(blockers)} verts!")
            if min_clear < 6.50:
                errors.append(f"[CLEAR] Dau Giay QCVN Gantry overhead clearance {min_clear:.2f}m < 6.50m")
            extra_note += f" | span_W={ax[1]-ax[0]:.1f}m clear_W>=24.4m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_tram_dung_dau_giay.glb":
            blockers = [p for p in pts if (-5.10 <= p[0] <= 5.10) and 0.05 < p[1] < 5.45]
            over = [p[1] for p in pts if (-5.10 <= p[0] <= 5.10) and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tram Dung Dau Giay coach bay X in [-5.1..+5.1] 0.05<Y<5.45 obstructed by {len(blockers)} verts!")
            if min_clear < 5.45:
                errors.append(f"[CLEAR] Tram Dung Dau Giay coach canopy clearance {min_clear:.2f}m < 5.45m")
            extra_note += f" | bay_W>=10.2m clear_H={min_clear:.2f}m"
        # --- v0.2.16 seg_03_ql20_langa KM 01 (QL.20 KIEM TAN) STRICT DRIVE-THROUGH & CLEARANCE CHECKS ---
        elif rel == "heroes/hero_kiem_tan_fuel_station.glb":
            blockers = [p for p in pts if (-3.90 <= p[2] <= 1.50) and p[1] < 5.45]
            over = [p[1] for p in pts if (-3.90 <= p[2] <= 1.50)]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Kiem Tan Fuel Station central coach lane Z in [-3.90..+1.50] Y<5.45 obstructed by {len(blockers)} verts!")
            if min_clear < 5.45:
                errors.append(f"[CLEAR] Kiem Tan Fuel Station canopy clearance {min_clear:.2f}m < 5.45m")
            extra_note += f" | lane_Z=[-3.95..+1.55] (5.50m) clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_ql20_kiemtan_qcvn_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) <= 7.60 and p[1] < 6.30]
            over = [p[1] for p in pts if abs(p[0]) <= 7.60]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] QL.20 Kiem Tan QCVN Gantry drive-through |X|<=7.60 Y<6.30 obstructed by {len(blockers)} verts!")
            if min_clear < 6.30:
                errors.append(f"[CLEAR] QL.20 Kiem Tan QCVN Gantry overhead clearance {min_clear:.2f}m < 6.30m")
            extra_note += f" | clear_W>=15.2m clear_H={min_clear:.2f}m"
        # --- v0.2.17 seg_03_ql20_langa KM 02 (CAU LA NGA & LANG BE HO TRI AN) STRICT CLEARANCE & VESSEL CHECKS ---
        elif rel == "heroes/hero_langa_fishing_boat.glb":
            if gltf.get("images"):
                errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: fishing boat must use dedicated marine PBR with 0 wall/building textures!")
            paint_mats = [m for m in mats if "paint" in str(m.get("name", "")).lower()]
            if not paint_mats:
                errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: missing dedicated semi-gloss marine paint material")
            for pm in paint_mats:
                rf = float((pm.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 1.0))
                if not (REV64_PAINT_ROUGH_MIN - 1e-4 <= rf <= REV64_PAINT_ROUGH_MAX + 1e-4):
                    errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: marine paint '{pm.get('name')}' roughness={rf:.2f} outside [0.20..0.38]")
            glass_mats_b = [m for m in mats if "glass" in str(m.get("name", "")).lower()]
            for gm in glass_mats_b:
                grf = float((gm.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 1.0))
                if grf > REV64_VEH_GLASS_ROUGH_MAX + 1e-4:
                    errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: marine glass '{gm.get('name')}' roughness={grf:.2f} > 0.12")
            extra_note += f" | marine_pbr=OK paint_mats={len(paint_mats)}"
        elif rel == "modular/kit_vn_langa_old_bridge_span.glb":
            span_l = az[1] - az[0]
            span_w = ax[1] - ax[0]
            if abs(span_l - 34.50) > 0.20 or abs(span_w - 7.80) > 0.20:
                errors.append(f"[BRIDGE] Old Cau La Nga span dims W={span_w:.2f} L={span_l:.2f} != 7.80x34.50m")
            if ay[1] < 0.95:
                errors.append(f"[BRIDGE] Old Cau La Nga span railing maxY={ay[1]:.2f}m < 0.95m")
            extra_note += f" | L={span_l:.1f}m W={span_w:.1f}m piers_Y={ay[0]:.1f}m rail_H={ay[1]:.2f}m"
        elif rel == "heroes/hero_langa_bridge_portal.glb":
            blockers = [p for p in pts if abs(p[0]) <= 7.50 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) <= 7.50]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] La Nga Bridge Portal drive-through |X|<=7.50 Y<6.40 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] La Nga Bridge Portal overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note += f" | clear_W>=15.0m clear_H={min_clear:.2f}m"
        # --- v0.2.19 seg_03_ql20_langa KM 03 (DA BA CHONG & TT. DINH QUAN) STRICT DRIVE-THROUGH CLEARANCE CHECK ---
        elif rel == "heroes/hero_dinhquan_repair_garage.glb":
            blockers = [p for p in pts if abs(p[0]) <= 5.30 and 0.05 < p[1] < 5.95]
            over = [p[1] for p in pts if abs(p[0]) <= 5.30 and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Dinh Quan Repair Garage drive-through |X|<=5.30 0.05<Y<5.95 obstructed by {len(blockers)} verts!")
            if min_clear < 5.95:
                errors.append(f"[CLEAR] Dinh Quan Repair Garage overhead clearance {min_clear:.2f}m < 5.95m")
            extra_note += f" | bay_W>=10.6m clear_H={min_clear:.2f}m"
        # --- v0.2.21 seg_04_tanphu_madagui KM 01 (TT. TAN PHU & NGA BA CAT TIEN) STRICT DRIVE-THROUGH CLEARANCE CHECKS ---
        elif rel == "heroes/hero_tanphu_bus_station.glb":
            blockers = [p for p in pts if (0.25 <= p[2] <= 6.15) and 0.05 < p[1] < 6.00]
            over = [p[1] for p in pts if (0.25 <= p[2] <= 6.15) and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tan Phu Bus Station coach bay Z in [+0.25..+6.15] 0.05<Y<6.00 obstructed by {len(blockers)} verts!")
            if min_clear < 6.00:
                errors.append(f"[CLEAR] Tan Phu Bus Station canopy clearance {min_clear:.2f}m < 6.00m")
            extra_note += f" | lane_Z=[+0.25..+6.15](5.90m>=5.8m) clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_tanphu_cattien_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) < 7.60 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) < 7.60]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Tan Phu Cat Tien Gantry span |X|<7.60 Y<6.40 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Tan Phu Cat Tien Gantry overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note += f" | clear_W>=15.2m clear_H={min_clear:.2f}m"
        # --- v0.2.22 seg_04_tanphu_madagui KM 02 (RANH GIOI LAM DONG & MADAGUI) STRICT CLEARANCE CHECKS ---
        elif rel == "heroes/hero_madagui_lamdong_border_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) < 7.60 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) < 7.60]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Madagui Lam Dong Border Gantry span |X|<7.60 Y<6.40 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Madagui Lam Dong Border Gantry overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note += f" | clear_W>=15.2m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_madagui_fuel_station.glb":
            blockers = [p for p in pts if abs(p[0]) < 10.20 and (3.00 <= p[2] <= 7.20) and 0.05 < p[1] < 5.95]
            over = [p[1] for p in pts if abs(p[0]) < 10.20 and (3.00 <= p[2] <= 7.20) and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Madagui Fuel Station drive-through lane Z in [+3.0..+7.2] 0.05<Y<5.95 obstructed by {len(blockers)} verts!")
            if min_clear < 5.95:
                errors.append(f"[CLEAR] Madagui Fuel Station canopy clearance {min_clear:.2f}m < 5.95m")
            extra_note += f" | lane_Z=[+3.0..+7.2] clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_madagui_eco_forest_gate.glb":
            blockers = [p for p in pts if abs(p[0]) < 4.75 and 0.05 < p[1] < 5.25]
            over = [p[1] for p in pts if abs(p[0]) < 4.75 and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Madagui Eco Forest Gate portal |X|<4.75 0.05<Y<5.25 obstructed by {len(blockers)} verts!")
            if min_clear < 5.25:
                errors.append(f"[CLEAR] Madagui Eco Forest Gate portal clearance {min_clear:.2f}m < 5.25m")
            extra_note += f" | portal_W>=9.5m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_madagui_rest_stop.glb":
            blockers = [p for p in pts if abs(p[0]) < 12.00 and (0.20 <= p[2] <= 7.20) and 0.05 < p[1] < 6.10]
            over = [p[1] for p in pts if abs(p[0]) < 12.00 and (0.20 <= p[2] <= 7.20) and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Madagui Rest Stop coach bay |X|<12.0 Z in [+0.2..+7.2] 0.05<Y<6.10 obstructed by {len(blockers)} verts!")
            if min_clear < 6.10:
                errors.append(f"[CLEAR] Madagui Rest Stop canopy clearance {min_clear:.2f}m < 6.10m")
            extra_note += f" | bay_W>=24m clear_H={min_clear:.2f}m"
        # --- v0.2.24 seg_04_tanphu_madagui KM 03 DEO CHUOI STRICT CLEARANCE CHECKS ---
        elif rel == "heroes/hero_deochuoi_escape_ramp_portal.glb":
            blockers = [p for p in pts if abs(p[0]) < 5.10 and 0.05 < p[1] < 6.00]
            over = [p[1] for p in pts if abs(p[0]) < 5.10 and p[1] > 1.00]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Deo Chuoi Escape Ramp Portal |X|<5.10 Y<6.00 obstructed by {len(blockers)} verts!")
            if min_clear < 6.00:
                errors.append(f"[CLEAR] Deo Chuoi Escape Ramp Portal clearance {min_clear:.2f}m < 6.00m")
            extra_note += f" | clear_W>=10.2m clear_H={min_clear:.2f}m"
        elif rel == "heroes/hero_deochuoi_summit_viewpoint.glb":
            bay_blockers = [p for p in pts if p[2] > 3.80 and p[1] > 0.05]
            if bay_blockers:
                errors.append(f"[CLEAR] Deo Chuoi Summit Viewpoint front coach bay Z>3.80 obstructed by {len(bay_blockers)} verts!")
            extra_note += f" | front_bay_Z_max={az[1]:.2f}m<=3.80m"
        # --- v0.2.28 seg_05_deo_baoloc KM 01 STAGE-23A STRICT DRIVE-THROUGH CLEARANCE CHECKS ---
        elif rel == "heroes/hero_baoloc_foot_gateway_gantry.glb":
            blockers = [p for p in pts if abs(p[0]) < 7.60 and p[1] < 6.40]
            over = [p[1] for p in pts if abs(p[0]) < 7.60]
            min_clear = min(over) if over else 0.0
            if blockers:
                errors.append(f"[CLEAR] Bao Loc Foot Gateway Gantry span |X|<7.60 Y<6.40 obstructed by {len(blockers)} verts!")
            if min_clear < 6.40:
                errors.append(f"[CLEAR] Bao Loc Foot Gateway Gantry overhead clearance {min_clear:.2f}m < 6.40m")
            extra_note += f" | clear_W>=15.2m clear_H={min_clear:.2f}m"

        print(
            f"  OK {rel:44s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:6.1f} KB | "
            f"W={ax[1]-ax[0]:4.1f} H={ay[1]-ay[0]:4.1f} D={az[1]-az[0]:4.1f}{extra_note}"
        )

    # === 2B. Verify Shared Automotive PBR Atlas + ALL 7 Smooth LOD0 Base Traffic GLBs in assets/models/traffic/ ===
    print(f"\n=== 2B. Verifying Shared Automotive PBR Atlas ({len(EXPECTED_TRAFFIC_TEX_DIMS)}) + ALL {len(EXPECTED_TRAFFIC_GLBS)} Smooth LOD0 Base Traffic GLBs ([REV64_VEHICLE_QUALITY]) ===")
    traffic_atlas_stats = verify_rev66_traffic_atlas(TRAFFIC_DIR, errors, pre_import_mode=pre_import_mode)
    print(
        f"  [REV66_TRAFFIC_ATLAS] {traffic_atlas_stats['count']}/{len(EXPECTED_TRAFFIC_TEX_DIMS)} maps | "
        f"VRAM ~{traffic_atlas_stats['vram_mb']:.2f} MB | normal_slope={traffic_atlas_stats['normal_slope']:.4f} (<=0.08) | "
        f"hq_import={traffic_atlas_stats['hq_normal']}"
    )
    traffic_bytes = 0
    traffic_tris = 0
    if not os.path.isdir(TRAFFIC_DIR):
        errors.append(f"[REV64_VEHICLE_QUALITY] Missing Base traffic directory: {TRAFFIC_DIR}")
    else:
        for tfn, tspec in EXPECTED_TRAFFIC_GLBS.items():
            tfp = os.path.join(TRAFFIC_DIR, tfn)
            if not os.path.isfile(tfp):
                errors.append(f"[REV64_VEHICLE_QUALITY] Missing Base traffic GLB: assets/models/traffic/{tfn}")
                continue
            try:
                tgltf, tbin, tsize = parse_glb(tfp)
            except Exception as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Invalid Base traffic GLB {tfn}: {exc}")
                continue
            t_tris, (tax, tay, taz), t_mats = verify_rev64_traffic_glb(
                tgltf, tbin, tfp, tfn, tspec, errors, pre_import_mode=pre_import_mode
            )
            traffic_bytes += tsize
            traffic_tris += t_tris
            imp_note = "import=SKIP(--pre-import)" if pre_import_mode else "import=LOD_OK"
            print(
                f"  OK traffic/{tfn:34s} | {t_tris:4d}/{tspec['max_tris']:4d} tris | {tsize/1024:5.1f} KB | "
                f"W={tax[1]-tax[0]:4.2f} H={tay[1]-tay[0]:4.2f} D={taz[1]-taz[0]:5.2f} | mats={t_mats} | {imp_note}"
            )
        extra_traffic = [
            fn for fn in sorted(os.listdir(TRAFFIC_DIR))
            if fn.endswith(".glb") and fn not in EXPECTED_TRAFFIC_GLBS
        ]
        if extra_traffic:
            errors.append(f"[REV64_VEHICLE_QUALITY] Unexpected extra GLB(s) in assets/models/traffic/: {extra_traffic}")
    traffic_mb = traffic_bytes / (1024.0 * 1024.0)

    # Check total disk payload (excluding .import)
    total_all = 0
    extra_glbs = []
    for root, _, files in os.walk(WORLD_DIR):
        for fn in files:
            if fn.endswith(".import"):
                continue
            fp = os.path.join(root, fn)
            total_all += os.path.getsize(fp)
            if fn.endswith(".glb"):
                rel_p = os.path.relpath(fp, WORLD_DIR).replace("\\", "/")
                if rel_p not in EXPECTED_GLBS:
                    extra_glbs.append(rel_p)
    if extra_glbs:
        errors.append(f"[GLB] Unexpected extra GLBs in assets/world_vn/: {extra_glbs}")

    total_mb = total_all / (1024.0 * 1024.0)
    glb_mb = glb_bytes / (1024.0 * 1024.0)
    s2_mb = s2_bytes / (1024.0 * 1024.0)
    s3_mb = s3_bytes / (1024.0 * 1024.0)
    s4_mb = s4_bytes / (1024.0 * 1024.0)
    s5_mb = s5_bytes / (1024.0 * 1024.0)
    s6_mb = s6_bytes / (1024.0 * 1024.0)
    s7_mb = s7_bytes / (1024.0 * 1024.0)
    s8_mb = s8_bytes / (1024.0 * 1024.0)
    s9_mb = s9_bytes / (1024.0 * 1024.0)
    s10_mb = s10_bytes / (1024.0 * 1024.0)
    s11_mb = s11_bytes / (1024.0 * 1024.0)
    s12_mb = s12_bytes / (1024.0 * 1024.0)
    s13_mb = s13_bytes / (1024.0 * 1024.0)
    s14_mb = s14_bytes / (1024.0 * 1024.0)
    s15_mb = s15_bytes / (1024.0 * 1024.0)
    s16_mb = s16_bytes / (1024.0 * 1024.0)
    s17_mb = s17_bytes / (1024.0 * 1024.0)
    s18_mb = s18_bytes / (1024.0 * 1024.0)
    s19_mb = s19_bytes / (1024.0 * 1024.0)
    s20_mb = s20_bytes / (1024.0 * 1024.0)
    s21_mb = s21_bytes / (1024.0 * 1024.0)
    s22_mb = s22_bytes / (1024.0 * 1024.0)
    s23_mb = s23_bytes / (1024.0 * 1024.0)
    s24_mb = s24_bytes / (1024.0 * 1024.0)
    print("\n=== 3. Total World VN + Base Traffic Payload Summary (ADR-0008 Rev 6.6) ===")
    print(
        f"  {len(EXPECTED_TEX_DIMS)} Textures: {tex_bytes/1048576:.2f} MB (VRAM ~{est_vram_mb:.2f} MB <= {REV66_WORLD_TEX_VRAM_CAP_MB:.2f} MB) | "
        f"{len(EXPECTED_GLBS)} World VN GLBs: {glb_mb:.2f} MB ({total_tris:,d} tris) | "
        f"{len(EXPECTED_TRAFFIC_GLBS)} Base Traffic GLBs: {traffic_mb:.2f} MB ({traffic_tris:,d} tris) | "
        f"S2 27 GLBs: {s2_mb:.2f} MB <= 3.80 MB ({s2_tris:,d} tris <= 40,000) | "
        f"S3 27 GLBs: {s3_mb:.2f} MB <= 3.00 MB ({s3_tris:,d} tris <= 22,000) | "
        f"S4 26 GLBs: {s4_mb:.2f} MB <= 3.00 MB ({s4_tris:,d} tris <= 24,000) | "
        f"S5 26 GLBs: {s5_mb:.2f} MB <= 3.00 MB ({s5_tris:,d} tris <= 16,000) | "
        f"v0.2.2 Urban 7 GLBs: {s6_mb:.2f} MB <= 1.20 MB ({s6_tris:,d} tris <= 11,000) | "
        f"v0.2.2 Port/Bridge 5 GLBs: {s7_mb:.2f} MB <= 0.50 MB ({s7_tris:,d} tris <= 1,800) | "
        f"v0.2.6 TOE3 5 GLBs: {s8_mb:.2f} MB <= 0.80 MB ({s8_tris:,d} tris <= 2,200) | "
        f"v0.2.7-v0.2.8 seg_02 Km 01-02 & Verge 17 GLBs: {s9_mb:.2f} MB <= 2.40 MB ({s9_tris:,d} tris <= 18,000) | "
        f"v0.2.10 Rev 6.2 Belt 2-3 2 GLBs: {s10_mb:.2f} MB <= 0.40 MB ({s10_tris:,d} tris <= 460) | "
        f"v0.2.11 seg_02b Km 03 5 Heroes: {s11_mb:.2f} MB <= 1.50 MB ({s11_tris:,d} tris <= 16,300) | "
        f"v0.2.12 seg_02b Km 04 4 Heroes: {s12_mb:.2f} MB <= 1.20 MB ({s12_tris:,d} tris <= 9,400) | "
        f"v0.2.13 seg_02b Km 05 4 Heroes: {s13_mb:.2f} MB <= 1.50 MB ({s13_tris:,d} tris <= 11,600) | "
        f"v0.2.14 Rev 6.3 Kit 12 GLBs: {s14_mb:.2f} MB <= 2.50 MB ({s14_tris:,d} tris <= 18,900) | "
        f"v0.2.16 seg_03 Km 01 QL.20 7 GLBs: {s15_mb:.2f} MB <= 2.00 MB ({s15_tris:,d} tris <= 15,700) | "
        f"v0.2.17 seg_03 Km 02 La Nga 6 GLBs: {s16_mb:.2f} MB <= 2.00 MB ({s16_tris:,d} tris <= 13,000) | "
        f"v0.2.18-v0.2.20 Stage-17 9 GLBs: {s17_mb:.2f} MB <= 2.60 MB ({s17_tris:,d} tris <= 18,500) | "
        f"v0.2.21 Stage-18 Tan Phu 6 GLBs: {s18_mb:.2f} MB <= 1.60 MB ({s18_tris:,d} tris <= 9,600) | "
        f"v0.2.22 Stage-19 Madagui 6 GLBs: {s19_mb:.2f} MB <= 1.60 MB ({s19_tris:,d} tris <= 12,500) | "
        f"v0.2.22 Stage-19B VN Town 5 GLBs: {s20_mb:.2f} MB <= 1.60 MB ({s20_tris:,d} tris <= 8,000) | "
        f"v0.2.24 Stage-20 Mountain Pass 11 GLBs: {s21_mb:.2f} MB <= 1.60 MB ({s21_tris:,d} tris <= 10,500) | "
        f"v0.2.25 Stage-21 Urban/KCN 4 GLBs: {s22_mb:.2f} MB <= 1.20 MB ({s22_tris:,d} tris <= 8,600) | "
        f"v0.2.27 Stage-22 Belt 2-3 Depth 4 GLBs: {s23_mb:.2f} MB <= 0.50 MB ({s23_tris:,d} tris <= 1,500) | "
        f"v0.2.28 Stage-23A Bao Loc 6 GLBs: {s24_mb:.2f} MB <= 1.50 MB ({s24_tris:,d} tris <= 9,600) | "
        f"TOTAL assets/world_vn/: {total_mb:.2f} MB (cap <= {REV66_WORLD_DISK_CAP_MB:.2f} MB)"
    )
    if s2_tris > 40000:
        errors.append(f"[POLY] Stage-2 27 GLBs total {s2_tris:,d} tris exceeds 40,000 cap!")
    if s2_mb > 3.80:
        errors.append(f"[SIZE] Stage-2 27 GLBs disk {s2_mb:.2f} MB exceeds 3.80 MB cap!")
    if s3_tris > 22000:
        errors.append(f"[POLY] Stage-3 27 GLBs total {s3_tris:,d} tris exceeds 22,000 cap!")
    if s3_mb > 3.00:
        errors.append(f"[SIZE] Stage-3 27 GLBs disk {s3_mb:.2f} MB exceeds 3.00 MB cap!")
    if s4_tris > 24000:
        errors.append(f"[POLY] Stage-4 26 GLBs total {s4_tris:,d} tris exceeds 24,000 cap!")
    if s4_mb > 3.00:
        errors.append(f"[SIZE] Stage-4 26 GLBs disk {s4_mb:.2f} MB exceeds 3.00 MB cap!")
    if s5_tris > 16000:
        errors.append(f"[POLY] Stage-5 26 GLBs total {s5_tris:,d} tris exceeds 16,000 cap!")
    if s5_mb > 3.00:
        errors.append(f"[SIZE] Stage-5 26 GLBs disk {s5_mb:.2f} MB exceeds 3.00 MB cap!")
    if s6_tris > 11000:
        errors.append(f"[POLY] v0.2.2 Urban 7 GLBs total {s6_tris:,d} tris exceeds 11,000 cap!")
    if s6_mb > 1.20:
        errors.append(f"[SIZE] v0.2.2 Urban 7 GLBs disk {s6_mb:.2f} MB exceeds 1.20 MB cap!")
    if s7_tris > 1800:
        errors.append(f"[POLY] v0.2.2 Port/Bridge 5 GLBs total {s7_tris:,d} tris exceeds 1,800 cap!")
    if s7_mb > 0.50:
        errors.append(f"[SIZE] v0.2.2 Port/Bridge 5 GLBs disk {s7_mb:.2f} MB exceeds 0.50 MB cap!")
    if s8_tris > 2200:
        errors.append(f"[POLY] v0.2.6 TOE3 5 GLBs total {s8_tris:,d} tris exceeds 2,200 cap!")
    if s8_mb > 0.80:
        errors.append(f"[SIZE] v0.2.6 TOE3 5 GLBs disk {s8_mb:.2f} MB exceeds 0.80 MB cap!")
    if s9_tris > 18000:
        errors.append(f"[POLY] v0.2.7-v0.2.8 seg_02 Km 01-02 & Verge 17 GLBs total {s9_tris:,d} tris exceeds 18,000 cap!")
    if s9_mb > 2.40:
        errors.append(f"[SIZE] v0.2.7-v0.2.8 seg_02 Km 01-02 & Verge 17 GLBs disk {s9_mb:.2f} MB exceeds 2.40 MB cap!")
    if s10_tris > 460:
        errors.append(f"[POLY] v0.2.10 Rev 6.2 Belt 2-3 2 GLBs total {s10_tris:,d} tris exceeds 460 cap!")
    if s10_mb > 0.40:
        errors.append(f"[SIZE] v0.2.10 Rev 6.2 Belt 2-3 2 GLBs disk {s10_mb:.2f} MB exceeds 0.40 MB cap!")
    if s11_tris > 16300:
        errors.append(f"[POLY] v0.2.11 seg_02b Km 03 5 Heroes total {s11_tris:,d} tris exceeds 16,300 cap!")
    if s11_mb > 1.50:
        errors.append(f"[SIZE] v0.2.11 seg_02b Km 03 5 Heroes disk {s11_mb:.2f} MB exceeds 1.50 MB cap!")
    if s12_tris > 9400:
        errors.append(f"[POLY] v0.2.12 seg_02b Km 04 4 Heroes total {s12_tris:,d} tris exceeds 9,400 cap!")
    if s12_mb > 1.20:
        errors.append(f"[SIZE] v0.2.12 seg_02b Km 04 4 Heroes disk {s12_mb:.2f} MB exceeds 1.20 MB cap!")
    if s13_tris > 11600:
        errors.append(f"[POLY] v0.2.13 seg_02b Km 05 4 Heroes total {s13_tris:,d} tris exceeds 11,600 cap!")
    if s13_mb > 1.50:
        errors.append(f"[SIZE] v0.2.13 seg_02b Km 05 4 Heroes disk {s13_mb:.2f} MB exceeds 1.50 MB cap!")
    if s14_tris > 18900:
        errors.append(f"[POLY] v0.2.14 Rev 6.3 Kit 12 GLBs total {s14_tris:,d} tris exceeds 18,900 cap!")
    if s14_mb > 2.50:
        errors.append(f"[SIZE] v0.2.14 Rev 6.3 Kit 12 GLBs disk {s14_mb:.2f} MB exceeds 2.50 MB cap!")
    if s15_tris > 15700:
        errors.append(f"[POLY] v0.2.16 seg_03 Km 01 QL.20 7 GLBs total {s15_tris:,d} tris exceeds 15,700 cap!")
    if s15_mb > 2.00:
        errors.append(f"[SIZE] v0.2.16 seg_03 Km 01 QL.20 7 GLBs disk {s15_mb:.2f} MB exceeds 2.00 MB cap!")
    if s16_tris > 13000:
        errors.append(f"[POLY] v0.2.17 seg_03 Km 02 La Nga 6 GLBs total {s16_tris:,d} tris exceeds 13,000 cap!")
    if s16_mb > 2.00:
        errors.append(f"[SIZE] v0.2.17 seg_03 Km 02 La Nga 6 GLBs disk {s16_mb:.2f} MB exceeds 2.00 MB cap!")
    if s17_tris > 18500:
        errors.append(f"[POLY] v0.2.18-v0.2.20 Stage-17 9 GLBs total {s17_tris:,d} tris exceeds 18,500 cap!")
    if s17_mb > 2.60:
        errors.append(f"[SIZE] v0.2.18-v0.2.20 Stage-17 9 GLBs disk {s17_mb:.2f} MB exceeds 2.60 MB cap!")
    if s18_tris > 9600:
        errors.append(f"[POLY] v0.2.21 Stage-18 Tan Phu 6 GLBs total {s18_tris:,d} tris exceeds 9,600 cap!")
    if s18_mb > 1.60:
        errors.append(f"[SIZE] v0.2.21 Stage-18 Tan Phu 6 GLBs disk {s18_mb:.2f} MB exceeds 1.60 MB cap!")
    if s19_tris > 12500:
        errors.append(f"[POLY] v0.2.22 Stage-19 Madagui 6 GLBs total {s19_tris:,d} tris exceeds 12,500 cap!")
    if s19_mb > 1.60:
        errors.append(f"[SIZE] v0.2.22 Stage-19 Madagui 6 GLBs disk {s19_mb:.2f} MB exceeds 1.60 MB cap!")
    if s20_tris > 8000:
        errors.append(f"[POLY] v0.2.22 Stage-19B VN Town 5 GLBs total {s20_tris:,d} tris exceeds 8,000 cap!")
    if s20_mb > 1.60:
        errors.append(f"[SIZE] v0.2.22 Stage-19B VN Town 5 GLBs disk {s20_mb:.2f} MB exceeds 1.60 MB cap!")
    if s21_tris > 10500:
        errors.append(f"[POLY] v0.2.24 Stage-20 Mountain Pass 11 GLBs total {s21_tris:,d} tris exceeds 10,500 cap!")
    if s21_mb > 1.60:
        errors.append(f"[SIZE] v0.2.24 Stage-20 Mountain Pass 11 GLBs disk {s21_mb:.2f} MB exceeds 1.60 MB cap!")
    if s22_tris > 8600:
        errors.append(f"[POLY] v0.2.25 Stage-21 Urban/KCN 4 GLBs total {s22_tris:,d} tris exceeds 8,600 cap!")
    if s22_mb > 1.20:
        errors.append(f"[SIZE] v0.2.25 Stage-21 Urban/KCN 4 GLBs disk {s22_mb:.2f} MB exceeds 1.20 MB cap!")
    if s23_tris > 1500:
        errors.append(f"[POLY] v0.2.27 Stage-22 Belt 2-3 Depth 4 GLBs total {s23_tris:,d} tris exceeds 1,500 cap!")
    if s23_mb > 0.50:
        errors.append(f"[SIZE] v0.2.27 Stage-22 Belt 2-3 Depth 4 GLBs disk {s23_mb:.2f} MB exceeds 0.50 MB cap!")
    if s24_tris > 9600:
        errors.append(f"[POLY] v0.2.28 Stage-23A Bao Loc 6 GLBs total {s24_tris:,d} tris exceeds 9,600 cap!")
    if s24_mb > 1.50:
        errors.append(f"[SIZE] v0.2.28 Stage-23A Bao Loc 6 GLBs disk {s24_mb:.2f} MB exceeds 1.50 MB cap!")
    if glb_mb > 24.00:
        errors.append(f"[SIZE] Total {len(EXPECTED_GLBS)} World VN GLBs {glb_mb:.2f} MB exceeds 24.00 MB cap!")
    if total_mb > REV66_WORLD_DISK_CAP_MB:
        errors.append(f"[SIZE] Total assets/world_vn/ {total_mb:.2f} MB exceeds {REV66_WORLD_DISK_CAP_MB:.2f} MB cap!")

    if errors:
        print("\n[FAIL] Verification Errors:")
        for e in errors:
            print("  -", e)
        return 1

    print(
        f"\n[PASS] ALL {len(EXPECTED_GLBS)} WORLD VN GLBs + {len(EXPECTED_TRAFFIC_GLBS)} BASE TRAFFIC GLBs + "
        f"{len(EXPECTED_TEX_DIMS)} WORLD VN + {len(EXPECTED_TRAFFIC_TEX_DIMS)} AUTO ATLAS SQUARE POT PBR TEXTURES PASSED 100% OF REV 6.6 CHECKS!"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
