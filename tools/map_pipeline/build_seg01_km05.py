#!/usr/bin/env python3
"""Deterministic Stage 1 + Stage 2 + Stage 3 + Stage 4 + Stage 5 (Km 0.00 - Km 5.20) Street-View Corridor Builder
(v0.2.1, ADR-0008 Rev 5.2 — Complete seg_01_tphcm_bxmd Finale).

Reads `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` (preserving Stages 1-4 mainline `s = 0..4,158.7 m`
100% identically) AND `_staging/geo/seg_01_km05_real_geo.json` (expanded bbox & AWS Terrarium 30m DEM
`nx=100, nz=82` covering full `0.00 -> 5.20 km`) and deterministically generates:
  1. `data/routes/rt01_saigon_dalat/route_manifest.json` (5,200.0 m, 17 zones [4 selectable], 15 POIs)
  2. `data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json`

Non-negotiable ADR-0008 Rev 5.2 invariants enforced automatically:
  - Continuous Km 0.00 -> Km 5.20 real-GPS Xa Lo Ha Noi -> Cau Song Dong Nai (453 m) -> East Bank TP. Bien Hoa
    -> Multi-Level Cau Vuot & Vong Xoay Nga Tu Vung Tau -> QL.1A / KCN Bien Hoa + LIVE East-Bank FuelPad
    + LIVE Bien Hoa Coach RestBay + Final seg_01 Turnaround & connector_out (s = 5,200.0 m), preserving
    100% of Stages 1-4 (`s = 0.0..4,158.7 m`) identically.
  - 5 seamlessly stitched mainline edges (0.000 m seam error, max grade <= 2.85% <= 3.0%, min_R >= 750 m):
      * `ml_xalo_km04_west`    (s = 0.0 -> 3,705.7 m, express_6lane, 22.6 m, bridge=false)
      * `ml_cau_dong_nai`      (s = 3,705.7 -> 4,158.7 m, 453.0 m river bridge, bridge=true)
      * `ml_xalo_km05_east`    (s = 4,158.7 -> 4,640.0 m, C2 left curve -69.0 -> -46.5 deg R_min >= 800 m)
      * `ml_cau_vuot_vung_tau` (s = 4,640.0 -> 4,940.0 m, 300.0 m flyover viaduct, Y=11.4->13.4->11.2 m, bridge=true)
      * `ml_ql1a_kcn_bienhoa`  (s = 4,940.0 -> 5,200.0 m, express_6lane NE -46.5 deg -> n_ml_5200)
      + Connected ground bypasses (`sr_vungtau_ground_se/nw`), perpendicular underpass cross-road
        `sr_ql51_levanduyet_underpass` (`Y=6.20 m`, `5.70 m` vertical headroom under 60 m central pier span!),
        LIVE `apron_bienhoa_fuel_e`, LIVE `apron_bienhoa_rest_e`, and `km05_turnaround_loop` (`min_R >= 20.5 m`).
  - ALL 133 verified photorealistic Blender 5.3 GLBs (24 Stg1 + 28 Stg2 + 28 Stg3 + 27 Stg4 + 26 Stg5) placed
    with 0 SAT overlaps, 0 road encroachments, 0 `city_blocks`, 0 `treeline_curtains`, 16/16 BEFORE-intersection
    traffic lights (`dot >= 0.999`), 0 emojis, and 100% Stage 3+ Political & Commercial IP Neutrality.
  - Complete `survey_evidence` for `km01..km05` (50 verified real SHA-256 hashes!).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REAL_GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_01_tphcm_bxmd_real_geo.json")
REAL_GEO_KM05_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_01_km05_real_geo.json")
MANIFEST_OUT_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
SECTOR_OUT_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]")
FORBIDDEN_BRAND_RE = re.compile(
    r"\b(petrolimex|pvoil|saigon\s*petro|comeco|maersk|gemadept|tan\s*cang|thaco|hyundai|maxxis|elig|kixx|samsora|hoa\s*phat|thep\s*mien\s*nam|truong\s*thinh|castrol|red\s*bull|ubnd|big\s*c|go!\s*dong\s*nai|lotte|cgv|cadivi)\b",
    re.IGNORECASE,
)

TOTAL_LENGTH_M = 5200.0
STAGE2_END_S = 2100.0
STAGE3_END_S = 3200.0
BRIDGE_START_S = 3705.7
BRIDGE_END_S = 4158.7
BRIDGE_CREST_S = 3900.0
CURVE_START_S = 2100.0
CURVE_END_S = 2750.0
TARGET_ENE_YAW_DEG = -69.0

# Stage 5 Alignment & Multi-Level Interchange Constants (Km 4.20 - Km 5.20)
CURVE2_START_S = 4220.0
CURVE2_END_S = 4640.0
TARGET_NE_YAW_DEG = -46.5
FLYOVER_START_S = 4640.0
FLYOVER_END_S = 4940.0
FLYOVER_CREST_S = 4790.0
VUNG_TAU_GROUND_Y = 6.20
TOLL_CANOPY_S = 4365.0
VUNG_TAU_GANTRY_S = 4565.0
JCT_7_VUNG_TAU_S = 4790.0
BIEN_HOA_FUEL_S = 5066.0
BIEN_HOA_FUEL_LAT = 25.0
BIEN_HOA_FUEL_Y = 8.70
BIEN_HOA_REST_S = 5126.0
BIEN_HOA_REST_LAT = 26.0
BIEN_HOA_REST_Y = 9.05
QL1_QL51_SIGN_S = 5095.0
TURNAROUND_KM05_S = 5178.0
BARRIER_KM05_S = 5204.5

WATER_Y_M = 1.80
SHOULDER_SPLIT_S = 680.0
GANTRY_S = 695.0
JCT_1_S = 345.0    # Nut Giao Duong So 13 / Xa Lo Ha Noi
JCT_2_S = 780.0    # Nga Ba Thong Nhat / Binh An (Km 0.8)
JCT_3_S = 1385.0   # Nga Ba Duong Thong Nhat / KCN Binh An
JCT_4_S = 1605.0   # Nga Ba Duong So 4 / Gara Binh An Loop
GANTRY_LANE_S = 1352.0
DEN_HUNG_S = 1185.0
GARA_S = 1520.0
GARA_LAT = -48.0
HIEP_PHU_S = 1960.0
HIEP_PHU_LAT = 35.0

# Stage 3 Key Stations (Km 2.10 - Km 3.20)
TAN_VAN_GANTRY_S = 2308.0
JCT_5_S = 2360.0        # Nga Ba Tan Van (DT.743 NW)
NAM_DONG_S = 2445.0     # LIVE Fuel Pad: Tram Xang Dau Nam Dong (SE)
NAM_DONG_LAT = 36.0
ICD_IN_S = 2520.0       # ICD Container Port Loop SE entry
JCT_6_S = 2960.0        # ICD Container Port Loop SE exit rejoin

# Stage 4 Key Stations (Km 3.20 - Km 4.20)
BRIDGE_GANTRY_S = 3640.0
TURNAROUND_KM04_S = 4178.0
BARRIER_KM04_S = 4196.0

# Real Xa Lo Ha Noi GPS origin & true NE corridor axis (s <= 2,100 m exact preservation!)
ML_ORIGIN_X = -99.26
ML_ORIGIN_Z = 37.52
ML_FWD_X = 0.5844398
ML_FWD_Z = -0.8114370
ML_RIGHT_X = 0.8114370
ML_RIGHT_Z = 0.5844398

# Complete 133 Blender 5.3 GLB catalog paths (24 Stg1 + 28 Stg2 + 28 Stg3 + 27 Stg4 + 26 Stg5)
ASSET_PATHS: dict[str, str] = {
    # 7 Stage 1 Heroes
    "hero_bxmd_moi_terminal": "res://assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb",
    "hero_bxmd_gate": "res://assets/world_vn/landmarks/hero_bxmd_gate.glb",
    "hero_bv_ung_buou_cs2": "res://assets/world_vn/landmarks/hero_bv_ung_buou_cs2.glb",
    "hero_metro_suoi_tien": "res://assets/world_vn/landmarks/hero_metro_suoi_tien.glb",
    "hero_metro_viaduct_span": "res://assets/world_vn/landmarks/hero_metro_viaduct_span.glb",
    "hero_red_showroom_corner": "res://assets/world_vn/landmarks/hero_red_showroom_corner.glb",
    "hero_gantry_qcvn_km01": "res://assets/world_vn/landmarks/hero_gantry_qcvn_km01.glb",
    # 8 Stage 2 Heroes
    "hero_den_hung_gate": "res://assets/world_vn/landmarks/hero_den_hung_gate.glb",
    "hero_tram_xang_hiep_phu": "res://assets/world_vn/landmarks/hero_tram_xang_hiep_phu.glb",
    "hero_tram_xang_binh_an": "res://assets/world_vn/landmarks/hero_tram_xang_binh_an.glb",
    "hero_gara_binh_an": "res://assets/world_vn/landmarks/hero_gara_binh_an.glb",
    "hero_nha_may_ngk_saigon": "res://assets/world_vn/landmarks/hero_nha_may_ngk_saigon.glb",
    "hero_dai_ly_xe_tai_dongnam": "res://assets/world_vn/landmarks/hero_dai_ly_xe_tai_dongnam.glb",
    "hero_tong_kho_dai_an": "res://assets/world_vn/landmarks/hero_tong_kho_dai_an.glb",
    "hero_kcn_factory_blue_white": "res://assets/world_vn/landmarks/hero_kcn_factory_blue_white.glb",
    # 8 Stage 3 Heroes
    "hero_tan_van_overpass_gantry": "res://assets/world_vn/landmarks/hero_tan_van_overpass_gantry.glb",
    "hero_tram_xang_nam_dong": "res://assets/world_vn/landmarks/hero_tram_xang_nam_dong.glb",
    "hero_port_gate_tan_phuc": "res://assets/world_vn/landmarks/hero_port_gate_tan_phuc.glb",
    "hero_tan_van_terracotta_villa": "res://assets/world_vn/landmarks/hero_tan_van_terracotta_villa.glb",
    "hero_port_admin_hiproof": "res://assets/world_vn/landmarks/hero_port_admin_hiproof.glb",
    "hero_port_jib_crane_pair": "res://assets/world_vn/landmarks/hero_port_jib_crane_pair.glb",
    "hero_port_warehouse_dock": "res://assets/world_vn/landmarks/hero_port_warehouse_dock.glb",
    "hero_river_barge_cargo": "res://assets/world_vn/landmarks/hero_river_barge_cargo.glb",
    # 10 NEW Stage 4 Heroes (assets/world_vn/heroes/)
    "hero_dong_nai_bridge_pier": "res://assets/world_vn/heroes/hero_dong_nai_bridge_pier.glb",
    "hero_bridge_dongnai_parapet_span": "res://assets/world_vn/heroes/hero_bridge_dongnai_parapet_span.glb",
    "hero_bridge_abutment_wing": "res://assets/world_vn/heroes/hero_bridge_abutment_wing.glb",
    "hero_bridge_entry_gantry": "res://assets/world_vn/heroes/hero_bridge_entry_gantry.glb",
    "hero_westbank_twin_towers": "res://assets/world_vn/heroes/hero_westbank_twin_towers.glb",
    "hero_rtg_gantry_crane_orange": "res://assets/world_vn/heroes/hero_rtg_gantry_crane_orange.glb",
    "hero_port_jib_crane_yellow": "res://assets/world_vn/heroes/hero_port_jib_crane_yellow.glb",
    "hero_river_crane_barge": "res://assets/world_vn/heroes/hero_river_crane_barge.glb",
    "hero_river_tug_barge": "res://assets/world_vn/heroes/hero_river_tug_barge.glb",
    "hero_eastbank_port_colonnade": "res://assets/world_vn/heroes/hero_eastbank_port_colonnade.glb",
    # 10 NEW Stage 5 Heroes (assets/world_vn/heroes/)
    "hero_vungtau_flyover_pier": "res://assets/world_vn/heroes/hero_vungtau_flyover_pier.glb",
    "hero_vungtau_flyover_xbrace": "res://assets/world_vn/heroes/hero_vungtau_flyover_xbrace.glb",
    "hero_vungtau_qcvn_gantry": "res://assets/world_vn/heroes/hero_vungtau_qcvn_gantry.glb",
    "hero_bienhoa_wave_glass_tower": "res://assets/world_vn/heroes/hero_bienhoa_wave_glass_tower.glb",
    "hero_bienhoa_plaza_wing": "res://assets/world_vn/heroes/hero_bienhoa_plaza_wing.glb",
    "hero_tram_xang_bienhoa_dong": "res://assets/world_vn/heroes/hero_tram_xang_bienhoa_dong.glb",
    "hero_tram_dung_bienhoa": "res://assets/world_vn/heroes/hero_tram_dung_bienhoa.glb",
    "hero_vungtau_roundabout_park": "res://assets/world_vn/heroes/hero_vungtau_roundabout_park.glb",
    "hero_vungtau_office_tower_nw": "res://assets/world_vn/heroes/hero_vungtau_office_tower_nw.glb",
    "hero_kcn_bienhoa_gateway": "res://assets/world_vn/heroes/hero_kcn_bienhoa_gateway.glb",
    # 7 Stage 1 Buildings
    "kit_vn_townhouse_a": "res://assets/world_vn/buildings/kit_vn_townhouse_a.glb",
    "kit_vn_townhouse_b": "res://assets/world_vn/buildings/kit_vn_townhouse_b.glb",
    "kit_vn_townhouse_c": "res://assets/world_vn/buildings/kit_vn_townhouse_c.glb",
    "kit_vn_corner_cafe": "res://assets/world_vn/buildings/kit_vn_corner_cafe.glb",
    "kit_vn_highrise_tower": "res://assets/world_vn/buildings/kit_vn_highrise_tower.glb",
    "kit_vn_shop_steel_depot": "res://assets/world_vn/buildings/kit_vn_shop_steel_depot.glb",
    "kit_vn_machinery_yard": "res://assets/world_vn/buildings/kit_vn_machinery_yard.glb",
    # 12 Stage 2 Buildings / Yards / Belt-3
    "kit_vn_truck_showroom_lot": "res://assets/world_vn/buildings/kit_vn_truck_showroom_lot.glb",
    "kit_vn_hydraulic_shop_yellow": "res://assets/world_vn/buildings/kit_vn_hydraulic_shop_yellow.glb",
    "kit_vn_crimson_metal_hall": "res://assets/world_vn/buildings/kit_vn_crimson_metal_hall.glb",
    "kit_vn_excavator_yard_orange": "res://assets/world_vn/buildings/kit_vn_excavator_yard_orange.glb",
    "kit_vn_excavator_yard_teal": "res://assets/world_vn/buildings/kit_vn_excavator_yard_teal.glb",
    "kit_vn_warehouse_rusty_crane": "res://assets/world_vn/buildings/kit_vn_warehouse_rusty_crane.glb",
    "kit_vn_corner_house_concrete": "res://assets/world_vn/buildings/kit_vn_corner_house_concrete.glb",
    "kit_vn_shophouse_1f_tin": "res://assets/world_vn/buildings/kit_vn_shophouse_1f_tin.glb",
    "kit_vn_house_2f_thai_roof": "res://assets/world_vn/buildings/kit_vn_house_2f_thai_roof.glb",
    "kit_vn_house_3f_shutter": "res://assets/world_vn/buildings/kit_vn_house_3f_shutter.glb",
    "kit_vn_kcn_warehouse_twin": "res://assets/world_vn/buildings/kit_vn_kcn_warehouse_twin.glb",
    "kit_vn_belt3_cluster_urban": "res://assets/world_vn/buildings/kit_vn_belt3_cluster_urban.glb",
    # 12 Stage 3 Buildings / Container Stacks / Yards / Belt-3
    "kit_vn_container_stack_4h_a": "res://assets/world_vn/buildings/kit_vn_container_stack_4h_a.glb",
    "kit_vn_container_stack_4h_b": "res://assets/world_vn/buildings/kit_vn_container_stack_4h_b.glb",
    "kit_vn_container_stack_3h_lshape": "res://assets/world_vn/buildings/kit_vn_container_stack_3h_lshape.glb",
    "kit_vn_machinery_yard_accordion": "res://assets/world_vn/buildings/kit_vn_machinery_yard_accordion.glb",
    "kit_vn_aggregate_yard_fence": "res://assets/world_vn/buildings/kit_vn_aggregate_yard_fence.glb",
    "kit_vn_tire_rim_shop_tanvan": "res://assets/world_vn/buildings/kit_vn_tire_rim_shop_tanvan.glb",
    "kit_vn_eatery_com_binh_dan": "res://assets/world_vn/buildings/kit_vn_eatery_com_binh_dan.glb",
    "kit_vn_blue_tin_garage_shop": "res://assets/world_vn/buildings/kit_vn_blue_tin_garage_shop.glb",
    "kit_vn_tanvan_townhouse_2f_balcony": "res://assets/world_vn/buildings/kit_vn_tanvan_townhouse_2f_balcony.glb",
    "kit_vn_tanvan_shophouse_3f_glass": "res://assets/world_vn/buildings/kit_vn_tanvan_shophouse_3f_glass.glb",
    "kit_vn_highrise_bienhoa_grey": "res://assets/world_vn/buildings/kit_vn_highrise_bienhoa_grey.glb",
    "kit_vn_belt3_port_horizon": "res://assets/world_vn/buildings/kit_vn_belt3_port_horizon.glb",
    # 10 NEW Stage 4 Buildings / Yards / Riverbank
    "kit_vn_lube_parts_shop": "res://assets/world_vn/buildings/kit_vn_lube_parts_shop.glb",
    "kit_vn_tire_eatery_row_west": "res://assets/world_vn/buildings/kit_vn_tire_eatery_row_west.glb",
    "kit_vn_service_canopy_yellow": "res://assets/world_vn/buildings/kit_vn_service_canopy_yellow.glb",
    "kit_vn_cafe_2f_green": "res://assets/world_vn/buildings/kit_vn_cafe_2f_green.glb",
    "kit_vn_westbank_yard_office": "res://assets/world_vn/buildings/kit_vn_westbank_yard_office.glb",
    "kit_vn_port_office_2f_grey": "res://assets/world_vn/buildings/kit_vn_port_office_2f_grey.glb",
    "kit_vn_eastbank_warehouse_teal": "res://assets/world_vn/buildings/kit_vn_eastbank_warehouse_teal.glb",
    "kit_vn_eastbank_ochre_compound": "res://assets/world_vn/buildings/kit_vn_eastbank_ochre_compound.glb",
    "kit_vn_eastbank_port_shed": "res://assets/world_vn/buildings/kit_vn_eastbank_port_shed.glb",
    "kit_vn_river_seawall_wharf": "res://assets/world_vn/buildings/kit_vn_river_seawall_wharf.glb",
    # 10 NEW Stage 5 Buildings / Commercial / Industrial / Belt-3
    "kit_vn_dongnai_toll_canopy": "res://assets/world_vn/buildings/kit_vn_dongnai_toll_canopy.glb",
    "kit_vn_bienhoa_shophouse_4f_cream": "res://assets/world_vn/buildings/kit_vn_bienhoa_shophouse_4f_cream.glb",
    "kit_vn_vungtau_fuel_canopy_nw": "res://assets/world_vn/buildings/kit_vn_vungtau_fuel_canopy_nw.glb",
    "kit_vn_kcn_showroom_white_blue": "res://assets/world_vn/buildings/kit_vn_kcn_showroom_white_blue.glb",
    "kit_vn_kcn_factory_white_tall": "res://assets/world_vn/buildings/kit_vn_kcn_factory_white_tall.glb",
    "kit_vn_kcn_solar_factory_silos": "res://assets/world_vn/buildings/kit_vn_kcn_solar_factory_silos.glb",
    "kit_vn_bienhoa_shop_striped_awning": "res://assets/world_vn/buildings/kit_vn_bienhoa_shop_striped_awning.glb",
    "kit_vn_bienhoa_terrace_3f_balcony": "res://assets/world_vn/buildings/kit_vn_bienhoa_terrace_3f_balcony.glb",
    "kit_vn_bienhoa_commercial_2f_corner": "res://assets/world_vn/buildings/kit_vn_bienhoa_commercial_2f_corner.glb",
    "kit_vn_belt3_kcn_industrial_cluster": "res://assets/world_vn/buildings/kit_vn_belt3_kcn_industrial_cluster.glb",
    # 4 Stage 1 Foliage
    "tree_vn_oil_shade": "res://assets/world_vn/foliage/tree_vn_oil_shade.glb",
    "tree_vn_royal_palm": "res://assets/world_vn/foliage/tree_vn_royal_palm.glb",
    "shrub_vn_conical_bxmd": "res://assets/world_vn/foliage/shrub_vn_conical_bxmd.glb",
    "shrub_vn_bougainvillea": "res://assets/world_vn/foliage/shrub_vn_bougainvillea.glb",
    # 3 Stage 2 Foliage
    "tree_vn_coconut_palm": "res://assets/world_vn/foliage/tree_vn_coconut_palm.glb",
    "tree_vn_banyan_dense": "res://assets/world_vn/foliage/tree_vn_banyan_dense.glb",
    "forest_vn_hill_grove": "res://assets/world_vn/foliage/forest_vn_hill_grove.glb",
    # 2 Stage 3 Foliage
    "tree_vn_tamarind_overhang": "res://assets/world_vn/foliage/tree_vn_tamarind_overhang.glb",
    "shrub_vn_highway_hedge": "res://assets/world_vn/foliage/shrub_vn_highway_hedge.glb",
    # 1 NEW Stage 4 Foliage
    "kit_vn_riverbank_treeline_grove": "res://assets/world_vn/foliage/kit_vn_riverbank_treeline_grove.glb",
    # 1 NEW Stage 5 Foliage
    "tree_vn_terminalia_canopy": "res://assets/world_vn/foliage/tree_vn_terminalia_canopy.glb",
    # 6 Stage 1 Props
    "prop_vn_traffic_light": "res://assets/world_vn/props/prop_vn_traffic_light.glb",
    "prop_vn_lamp_y_arm": "res://assets/world_vn/props/prop_vn_lamp_y_arm.glb",
    "prop_vn_lamp_single_curved": "res://assets/world_vn/props/prop_vn_lamp_single_curved.glb",
    "prop_vn_utility_pole": "res://assets/world_vn/props/prop_vn_utility_pole.glb",
    "prop_vn_parked_coach": "res://assets/world_vn/props/prop_vn_parked_coach.glb",
    "prop_vn_roadwork_barrier": "res://assets/world_vn/props/prop_vn_roadwork_barrier.glb",
    # 5 Stage 2 Props
    "prop_vn_billboard_truss": "res://assets/world_vn/props/prop_vn_billboard_truss.glb",
    "prop_vn_tower_crane": "res://assets/world_vn/props/prop_vn_tower_crane.glb",
    "prop_vn_gantry_lane_blue": "res://assets/world_vn/props/prop_vn_gantry_lane_blue.glb",
    "prop_vn_bus_stop_shelter": "res://assets/world_vn/props/prop_vn_bus_stop_shelter.glb",
    "prop_vn_parked_flatbed_truck": "res://assets/world_vn/props/prop_vn_parked_flatbed_truck.glb",
    # 6 Stage 3 Highway & Port Props
    "prop_vn_billboard_frame_bare": "res://assets/world_vn/props/prop_vn_billboard_frame_bare.glb",
    "prop_vn_billboard_safety_mono": "res://assets/world_vn/props/prop_vn_billboard_safety_mono.glb",
    "prop_vn_telecom_tower_lattice": "res://assets/world_vn/props/prop_vn_telecom_tower_lattice.glb",
    "prop_vn_sign_urban_zone": "res://assets/world_vn/props/prop_vn_sign_urban_zone.glb",
    "prop_vn_reach_stacker_port": "res://assets/world_vn/props/prop_vn_reach_stacker_port.glb",
    "prop_vn_parked_container_tractor": "res://assets/world_vn/props/prop_vn_parked_container_tractor.glb",
    # 6 NEW Stage 4 Bridge / River / Highway Props
    "prop_vn_highmast_floodlight": "res://assets/world_vn/props/prop_vn_highmast_floodlight.glb",
    "prop_vn_bridge_lamp_single": "res://assets/world_vn/props/prop_vn_bridge_lamp_single.glb",
    "prop_vn_bridge_camera_arm": "res://assets/world_vn/props/prop_vn_bridge_camera_arm.glb",
    "prop_vn_twin_billboard_eastbank": "res://assets/world_vn/props/prop_vn_twin_billboard_eastbank.glb",
    "prop_vn_river_buoy_marker": "res://assets/world_vn/props/prop_vn_river_buoy_marker.glb",
    "prop_vn_parked_chassis_flatbed": "res://assets/world_vn/props/prop_vn_parked_chassis_flatbed.glb",
    # 5 NEW Stage 5 Street & Interchange Props
    "prop_vn_orange_white_barrier_row": "res://assets/world_vn/props/prop_vn_orange_white_barrier_row.glb",
    "prop_vn_sidewalk_drink_stall": "res://assets/world_vn/props/prop_vn_sidewalk_drink_stall.glb",
    "prop_vn_sign_pedestrian_vn": "res://assets/world_vn/props/prop_vn_sign_pedestrian_vn.glb",
    "prop_vn_solar_median_lamp": "res://assets/world_vn/props/prop_vn_solar_median_lamp.glb",
    "prop_vn_gantry_ql1_ql51_sign": "res://assets/world_vn/props/prop_vn_gantry_ql1_ql51_sign.glb",
}

# Exact binary GLB local-space footprint envelopes (width_X, depth_Z) for ALL 133 GLBs
FOOTPRINTS_XZ: dict[str, tuple[float, float]] = {
    # Stage 1
    "hero_bxmd_moi_terminal": (76.40, 24.43),
    "hero_bxmd_gate": (22.50, 5.20),
    "hero_bv_ung_buou_cs2": (48.00, 19.06),
    "hero_metro_suoi_tien": (24.04, 88.00),
    "hero_metro_viaduct_span": (10.60, 32.00),
    "hero_red_showroom_corner": (18.44, 15.42),
    "hero_gantry_qcvn_km01": (24.50, 1.40),
    "kit_vn_townhouse_a": (7.02, 11.74),
    "kit_vn_townhouse_b": (7.20, 12.36),
    "kit_vn_townhouse_c": (8.96, 11.06),
    "kit_vn_corner_cafe": (10.86, 11.83),
    "kit_vn_highrise_tower": (24.40, 18.35),
    "kit_vn_shop_steel_depot": (14.70, 12.71),
    "kit_vn_machinery_yard": (22.15, 15.63),
    # Stage 2 Heroes
    "hero_den_hung_gate": (22.47, 4.95),
    "hero_tram_xang_hiep_phu": (24.46, 17.33),
    "hero_tram_xang_binh_an": (21.82, 15.73),
    "hero_gara_binh_an": (20.50, 22.42),
    "hero_nha_may_ngk_saigon": (62.40, 26.07),
    "hero_dai_ly_xe_tai_dongnam": (32.00, 17.80),
    "hero_tong_kho_dai_an": (22.10, 5.40),
    "hero_kcn_factory_blue_white": (46.70, 28.30),
    # Stage 2 Buildings / Yards / Belt-3
    "kit_vn_truck_showroom_lot": (26.00, 15.80),
    "kit_vn_hydraulic_shop_yellow": (16.00, 11.80),
    "kit_vn_crimson_metal_hall": (18.05, 13.80),
    "kit_vn_excavator_yard_orange": (22.04, 14.82),
    "kit_vn_excavator_yard_teal": (24.00, 15.80),
    "kit_vn_warehouse_rusty_crane": (24.00, 16.02),
    "kit_vn_corner_house_concrete": (10.83, 10.86),
    "kit_vn_shophouse_1f_tin": (10.31, 11.11),
    "kit_vn_house_2f_thai_roof": (9.00, 12.34),
    "kit_vn_house_3f_shutter": (7.60, 12.03),
    "kit_vn_kcn_warehouse_twin": (32.10, 20.51),
    "kit_vn_belt3_cluster_urban": (36.20, 21.00),
    # Stage 2 Foliage & Props
    "tree_vn_coconut_palm": (8.30, 8.65),
    "tree_vn_banyan_dense": (11.63, 10.96),
    "forest_vn_hill_grove": (22.94, 19.01),
    "prop_vn_billboard_truss": (10.50, 2.18),
    "prop_vn_tower_crane": (26.00, 3.07),
    "prop_vn_gantry_lane_blue": (8.84, 0.68),
    "prop_vn_bus_stop_shelter": (5.51, 2.20),
    "prop_vn_parked_flatbed_truck": (2.72, 11.89),
    # Stage 3 Heroes (8)
    "hero_tan_van_overpass_gantry": (25.96, 1.95),
    "hero_tram_xang_nam_dong": (24.74, 17.27),
    "hero_port_gate_tan_phuc": (22.62, 5.95),
    "hero_tan_van_terracotta_villa": (24.04, 15.80),
    "hero_port_admin_hiproof": (22.70, 14.70),
    "hero_port_jib_crane_pair": (13.75, 18.20),
    "hero_port_warehouse_dock": (42.50, 24.34),
    "hero_river_barge_cargo": (38.00, 11.40),
    # Stage 3 Buildings / Stacks / Yards / Belt-3 (12)
    "kit_vn_container_stack_4h_a": (15.00, 9.00),
    "kit_vn_container_stack_4h_b": (15.00, 9.00),
    "kit_vn_container_stack_3h_lshape": (18.00, 14.00),
    "kit_vn_machinery_yard_accordion": (24.00, 15.50),
    "kit_vn_aggregate_yard_fence": (22.10, 15.07),
    "kit_vn_tire_rim_shop_tanvan": (14.00, 11.52),
    "kit_vn_eatery_com_binh_dan": (12.16, 11.20),
    "kit_vn_blue_tin_garage_shop": (16.42, 12.78),
    "kit_vn_tanvan_townhouse_2f_balcony": (9.65, 11.80),
    "kit_vn_tanvan_shophouse_3f_glass": (8.61, 11.88),
    "kit_vn_highrise_bienhoa_grey": (28.40, 20.00),
    "kit_vn_belt3_port_horizon": (42.00, 24.00),
    # Stage 3 Foliage (2) & Highway/Port Props (6)
    "tree_vn_tamarind_overhang": (14.34, 13.16),
    "shrub_vn_highway_hedge": (7.95, 1.85),
    "prop_vn_billboard_frame_bare": (11.13, 2.20),
    "prop_vn_billboard_safety_mono": (11.00, 1.96),
    "prop_vn_telecom_tower_lattice": (4.50, 4.50),
    "prop_vn_sign_urban_zone": (1.60, 0.30),
    "prop_vn_reach_stacker_port": (4.18, 11.47),
    "prop_vn_parked_container_tractor": (2.60, 15.02),
    # Stage 4 Heroes (10)
    "hero_dong_nai_bridge_pier": (25.00, 4.20),
    "hero_bridge_dongnai_parapet_span": (2.15, 30.00),
    "hero_bridge_abutment_wing": (14.00, 8.00),
    "hero_bridge_entry_gantry": (26.64, 1.92),
    "hero_westbank_twin_towers": (42.40, 18.40),
    "hero_rtg_gantry_crane_orange": (18.50, 10.80),
    "hero_port_jib_crane_yellow": (10.98, 18.35),
    "hero_river_crane_barge": (11.84, 36.00),
    "hero_river_tug_barge": (10.90, 38.22),
    "hero_eastbank_port_colonnade": (24.00, 14.00),
    # Stage 4 Buildings / Yards / Riverbank (10)
    "kit_vn_lube_parts_shop": (14.00, 11.50),
    "kit_vn_tire_eatery_row_west": (18.30, 11.65),
    "kit_vn_service_canopy_yellow": (18.04, 12.56),
    "kit_vn_cafe_2f_green": (12.10, 11.80),
    "kit_vn_westbank_yard_office": (14.00, 10.50),
    "kit_vn_port_office_2f_grey": (24.00, 11.72),
    "kit_vn_eastbank_warehouse_teal": (28.30, 16.65),
    "kit_vn_eastbank_ochre_compound": (24.00, 16.16),
    "kit_vn_eastbank_port_shed": (26.60, 15.10),
    "kit_vn_river_seawall_wharf": (8.66, 40.00),
    # Stage 4 Foliage (1) & Props (6)
    "kit_vn_riverbank_treeline_grove": (26.96, 17.75),
    "prop_vn_highmast_floodlight": (3.12, 2.65),
    "prop_vn_bridge_lamp_single": (3.03, 0.38),
    "prop_vn_bridge_camera_arm": (5.08, 1.10),
    "prop_vn_twin_billboard_eastbank": (23.00, 2.20),
    "prop_vn_river_buoy_marker": (2.04, 2.04),
    "prop_vn_parked_chassis_flatbed": (2.60, 14.18),
    # Stage 5 Heroes (10)
    "hero_vungtau_flyover_pier": (14.50, 3.20),
    "hero_vungtau_flyover_xbrace": (22.20, 30.00),
    "hero_vungtau_qcvn_gantry": (26.60, 1.93),
    "hero_bienhoa_wave_glass_tower": (32.00, 22.00),
    "hero_bienhoa_plaza_wing": (44.00, 22.10),
    "hero_tram_xang_bienhoa_dong": (24.90, 17.55),
    "hero_tram_dung_bienhoa": (28.24, 16.47),
    "hero_vungtau_roundabout_park": (27.30, 28.00),
    "hero_vungtau_office_tower_nw": (22.00, 16.00),
    "hero_kcn_bienhoa_gateway": (24.05, 5.80),
    # Stage 5 Buildings / Commercial / Industrial / Belt-3 (10)
    "kit_vn_dongnai_toll_canopy": (26.00, 12.00),
    "kit_vn_bienhoa_shophouse_4f_cream": (16.00, 12.65),
    "kit_vn_vungtau_fuel_canopy_nw": (20.24, 14.00),
    "kit_vn_kcn_showroom_white_blue": (26.00, 15.00),
    "kit_vn_kcn_factory_white_tall": (32.20, 20.00),
    "kit_vn_kcn_solar_factory_silos": (36.25, 22.43),
    "kit_vn_bienhoa_shop_striped_awning": (14.00, 11.50),
    "kit_vn_bienhoa_terrace_3f_balcony": (12.00, 11.50),
    "kit_vn_bienhoa_commercial_2f_corner": (14.00, 12.00),
    "kit_vn_belt3_kcn_industrial_cluster": (41.78, 24.00),
    # Stage 5 Foliage (1) & Props (5)
    "tree_vn_terminalia_canopy": (13.92, 13.39),
    "prop_vn_orange_white_barrier_row": (5.96, 0.60),
    "prop_vn_sidewalk_drink_stall": (3.41, 2.88),
    "prop_vn_sign_pedestrian_vn": (0.88, 0.30),
    "prop_vn_solar_median_lamp": (5.46, 1.12),
    "prop_vn_gantry_ql1_ql51_sign": (9.19, 0.99),
}

# Local Z-center offsets for asymmetric hero envelopes (verified from binary GLB AABBs)
HERO_LOCAL_Z_OFFSET: dict[str, float] = {
    "hero_tram_xang_hiep_phu": -2.34,
    "hero_tram_xang_binh_an": -1.02,
    "hero_bv_ung_buou_cs2": 1.92,
    "hero_tan_van_overpass_gantry": 0.12,
    "hero_tram_xang_nam_dong": -2.37,
    "hero_port_admin_hiproof": -0.10,
    "hero_port_jib_crane_pair": 1.85,
    "hero_port_warehouse_dock": -0.21,
    "hero_bridge_entry_gantry": 0.11,
    "hero_port_jib_crane_yellow": 2.00,
    "hero_river_tug_barge": 0.11,
    "hero_vungtau_qcvn_gantry": 0.11,
    "hero_bienhoa_plaza_wing": -0.05,
    "hero_tram_xang_bienhoa_dong": -0.08,
    "hero_tram_dung_bienhoa": 0.12,
}

# Natural Saigon sunlit stucco/cladding tint variations [0.90..1.06]
ST_TINTS: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.05, 0.99, 0.92],
    [0.93, 1.01, 0.96],
    [0.94, 0.97, 1.04],
    [1.04, 0.95, 0.90],
    [0.97, 0.96, 0.91],
    [0.91, 0.95, 0.99],
    [1.02, 1.01, 0.93],
)


def r2(v: float) -> float:
    return round(float(v), 2)


def r4(v: float) -> float:
    return round(float(v), 4)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def cosine_ease(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return 0.5 * (1.0 - math.cos(math.pi * t))


def c2_arc_ease(u: float) -> float:
    """C2-smooth clothoid-like heading ease: cosine ramp in [0..0.25], constant curvature [0.25..0.75],
    cosine ramp out [0.75..1.0]. Max dw/du = 4/3 -> guarantees R_min = 840.4 m >= 750 m across 650 m!"""
    t = clamp(u, 0.0, 1.0)
    if t <= 0.0:
        return 0.0
    if t <= 0.25:
        return (0.5 * t - math.sin(4.0 * math.pi * t) / (8.0 * math.pi)) / 0.75
    if t <= 0.75:
        return (0.125 + (t - 0.25)) / 0.75
    if t < 1.0:
        d = t - 0.75
        return (0.625 + 0.5 * d + math.sin(4.0 * math.pi * d) / (8.0 * math.pi)) / 0.75
    return 1.0


def wrap_pi(rad: float) -> float:
    return math.atan2(math.sin(rad), math.cos(rad))


def normalize2(x: float, z: float) -> tuple[float, float]:
    l = math.hypot(x, z)
    if l < 1e-9:
        return (0.0, -1.0)
    return (x / l, z / l)


def right_from_fwd(tx: float, tz: float) -> tuple[float, float]:
    return (-tz, tx)


def yaw_from_tangent(tx: float, tz: float) -> float:
    return wrap_pi(math.atan2(-tx, -tz))


def yaw_facing_dir(dx: float, dz: float) -> float:
    nx, nz = normalize2(dx, dz)
    return wrap_pi(math.atan2(nx, nz))


def dist_point_to_segment_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    if l2 < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0)
    return math.hypot(px - (ax + abx * t), pz - (az + abz * t))


def sample_edge_catmull_xz(pts_xyzb: list[list[float]], substeps: int = 6) -> list[tuple[float, float]]:
    n = len(pts_xyzb)
    if n < 2:
        return [(float(p[0]), float(p[2])) for p in pts_xyzb]
    out: list[tuple[float, float]] = []
    for seg in range(n - 1):
        p0 = pts_xyzb[max(seg - 1, 0)]
        p1 = pts_xyzb[seg]
        p2 = pts_xyzb[min(seg + 1, n - 1)]
        p3 = pts_xyzb[min(seg + 2, n - 1)]
        sub_end = substeps if seg < n - 2 else (substeps + 1)
        for sub in range(sub_end):
            t = sub / float(substeps)
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2.0 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            z = 0.5 * (
                (2.0 * p1[2])
                + (-p0[2] + p2[2]) * t
                + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2
                + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3
            )
            out.append((x, z))
    return out


def sample_polyline_at_s(pts_xyzb: list[list[float]], s_query: float) -> dict:
    cum = [0.0]
    for i in range(1, len(pts_xyzb)):
        dx = pts_xyzb[i][0] - pts_xyzb[i - 1][0]
        dy = pts_xyzb[i][1] - pts_xyzb[i - 1][1]
        dz = pts_xyzb[i][2] - pts_xyzb[i - 1][2]
        cum.append(cum[-1] + math.sqrt(dx * dx + dy * dy + dz * dz))
    total = cum[-1]
    sq = clamp(s_query, 0.0, total)
    idx = 0
    for i in range(len(cum) - 1):
        if cum[i] <= sq <= cum[i + 1]:
            idx = i
            break
    ds = max(1e-6, cum[idx + 1] - cum[idx])
    t = clamp((sq - cum[idx]) / ds, 0.0, 1.0)
    a, b = pts_xyzb[idx], pts_xyzb[idx + 1]
    x = a[0] + (b[0] - a[0]) * t
    y = a[1] + (b[1] - a[1]) * t
    z = a[2] + (b[2] - a[2]) * t
    tx, tz = normalize2(b[0] - a[0], b[2] - a[2])
    rx, rz = right_from_fwd(tx, tz)
    return {
        "s_m": sq,
        "total_length_m": total,
        "x": x,
        "y": y,
        "z": z,
        "tx": tx,
        "tz": tz,
        "rx": rx,
        "rz": rz,
        "yaw": yaw_from_tangent(tx, tz),
    }


def compute_min_turn_radius_xz(pts_xyzb: list[list[float]]) -> float:
    min_r = 1e9
    for i in range(1, len(pts_xyzb) - 1):
        ax, az = pts_xyzb[i - 1][0], pts_xyzb[i - 1][2]
        bx, bz = pts_xyzb[i][0], pts_xyzb[i][2]
        cx, cz = pts_xyzb[i + 1][0], pts_xyzb[i + 1][2]
        ab = math.hypot(bx - ax, bz - az)
        bc = math.hypot(cx - bx, cz - bz)
        ca = math.hypot(ax - cx, az - cz)
        area2 = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
        if area2 > 1e-4:
            rad = (ab * bc * ca) / (2.0 * area2)
            if rad < min_r:
                min_r = rad
    return min_r


def hermite_point_xz(
    p0: tuple[float, float],
    m0: tuple[float, float],
    p1: tuple[float, float],
    m1: tuple[float, float],
    t: float,
) -> tuple[float, float]:
    t2 = t * t
    t3 = t2 * t
    h00 = 2.0 * t3 - 3.0 * t2 + 1.0
    h10 = t3 - 2.0 * t2 + t
    h01 = -2.0 * t3 + 3.0 * t2
    h11 = t3 - t2
    return (
        h00 * p0[0] + h10 * m0[0] + h01 * p1[0] + h11 * m1[0],
        h00 * p0[1] + h10 * m0[1] + h01 * p1[1] + h11 * m1[1],
    )


def resolve_zone_for_s(s_m: float) -> str:
    if s_m < 345.0:
        return "bxmd_moi"
    if s_m < GANTRY_S:
        return "ga_suoi_tien"
    if s_m < 1060.0:
        return "xa_lo_ha_noi"
    if s_m < 1460.0:
        return "kcn_binh_an"
    if s_m < 1860.0:
        return "gara_binh_an"
    if s_m < 2150.0:
        return "tram_xang_hiep_phu"
    if s_m < 2415.0:
        return "nga_ba_tan_van"
    if s_m < 2525.0:
        return "tram_xang_nam_dong"
    if s_m < 2720.0:
        return "icd_tan_van"
    if s_m < STAGE3_END_S:
        return "cau_vuot_tan_van"
    if s_m < BRIDGE_START_S:
        return "cau_dong_nai_west"
    if s_m < BRIDGE_END_S:
        return "cau_song_dong_nai"
    if s_m < FLYOVER_START_S:
        return "bien_hoa_eastbank"
    if s_m < FLYOVER_END_S:
        return "cau_vuot_vung_tau"
    if s_m < 5090.0:
        return "tram_xang_bien_hoa"
    if s_m < 5155.0:
        return "kcn_bien_hoa"
    return "tram_dung_bien_hoa"


class RealCorridorSampler:
    """Continuous Real-GPS Xa Lo Ha Noi -> Cau Song Dong Nai -> Cau Vuot Nga Tu Vung Tau -> KCN Bien Hoa (s = 0..5,500 m):
      - s <= 2,100 m: EXACT Stage 1+2 straight-axis alignment & raw DEM elevation (0.000 m shift).
      - s = 2,100..2,750 m: G2-smooth right-hand sweeping arc (-35.76 deg -> -69.0 deg ENE, R_min = 840.4 m).
      - s = 2,750..4,220 m: straight ENE heading (-69.0 deg, forward [+0.9336, -0.3584]), preserving Cau Song Dong Nai
        (3,705.7..4,158.7 m) 100% identically!
      - s = 4,220..4,640 m: 2nd C2-smooth left sweeping curve (-69.0 deg ENE -> -46.5 deg NE, R_min = 802.1 m >= 750 m!).
      - s = 4,640..5,500 m: straight NE heading (-46.5 deg) across Cau Vuot Nga Tu Vung Tau & QL.1A / KCN Bien Hoa!
      - Smooth C1 elevation profile (max longitudinal grade <= 2.85% <= 3.0% everywhere):
          * s = 0..4,158.7 m: 100% IDENTICAL to Stage 1-4!
          * s = 4,158.7..4,340.0 m: C1 Hermite descent 10.20 m (slope -2.55%) -> 6.80 m (slope 0.0%)
          * s = 4,340.0..4,420.0 m: East-Bank Boulevard & Toll Plaza gentle 6.80 m -> 7.00 m
          * s = 4,420.0..4,640.0 m: SW Flyover Ramp C2 climb 7.00 m -> 11.40 m (max grade 2.67%!)
          * s = 4,640.0..4,940.0 m: Cau Vuot Nga Tu Vung Tau 300 m viaduct:
              - 4,640..4,760: C2 climb 11.40 -> 13.40 m (max grade 2.22%)
              - 4,760..4,820: FLAT 13.40 m central 60 m crest over QL.51/Le Van Duyet underpass (5.72 m clearance!)
              - 4,820..4,940: C2 descent 13.40 -> 11.20 m (max grade 2.44%)
          * s = 4,940.0..5,060.0 m: NE Flyover Descent Ramp C2 11.20 m -> 8.70 m (max grade 2.78%!)
          * s = 5,060.0..5,200.0 m: QL.1A / KCN Bien Hoa smooth rise 8.70 m -> 9.20 m (matching rising Bien Hoa DEM!).
    """

    def __init__(self, raw_mainline: list[dict]) -> None:
        self.s_src = [float(p["s_m"]) for p in raw_mainline]
        self.y_src = [float(p["y"]) for p in raw_mainline]
        self.total_len = TOTAL_LENGTH_M
        self.yaw_ml = yaw_from_tangent(ML_FWD_X, ML_FWD_Z)
        self.yaw_ene = math.radians(TARGET_ENE_YAW_DEG)
        self.yaw_ne = math.radians(TARGET_NE_YAW_DEG)
        self.y_at_2100 = self._sample_raw_y(STAGE2_END_S)

        # Precompute high-precision arc-length centerline LUT for s in [2100.0 .. 5500.0] (ds = 0.25 m)
        self.lut_s0 = STAGE2_END_S
        self.lut_ds = 0.25
        self.lut_n = int(round((5500.0 - STAGE2_END_S) / self.lut_ds))
        cx = ML_ORIGIN_X + ML_FWD_X * STAGE2_END_S
        cz = ML_ORIGIN_Z + ML_FWD_Z * STAGE2_END_S
        self.lut_x: list[float] = [cx]
        self.lut_z: list[float] = [cz]
        for k in range(self.lut_n):
            sa = self.lut_s0 + k * self.lut_ds
            sb = sa + self.lut_ds
            sm = 0.5 * (sa + sb)
            txa, tza = self._tangent_at(sa)
            txm, tzm = self._tangent_at(sm)
            txb, tzb = self._tangent_at(sb)
            cx += (txa + 4.0 * txm + txb) * (self.lut_ds / 6.0)
            cz += (tza + 4.0 * tzm + tzb) * (self.lut_ds / 6.0)
            self.lut_x.append(cx)
            self.lut_z.append(cz)

        # Coarse centerline samples every 10 m for fast exact to_slat() projection
        self._coarse_s = [float(s) for s in range(0, 5510, 10)]
        self._coarse_xz = [self._center_xz(s) for s in self._coarse_s]

    def _sample_raw_y(self, s_m: float) -> float:
        sq = clamp(s_m, self.s_src[0], self.s_src[-1])
        lo, hi = 0, len(self.s_src) - 2
        while lo < hi:
            mid = (lo + hi + 1) >> 1
            if self.s_src[mid] <= sq:
                lo = mid
            else:
                hi = mid - 1
        ds = max(1e-6, self.s_src[lo + 1] - self.s_src[lo])
        t = clamp((sq - self.s_src[lo]) / ds, 0.0, 1.0)
        return self.y_src[lo] + (self.y_src[lo + 1] - self.y_src[lo]) * t

    def heading_yaw(self, s_m: float) -> float:
        if s_m <= CURVE_START_S:
            return self.yaw_ml
        if s_m < CURVE_END_S:
            u = (s_m - CURVE_START_S) / (CURVE_END_S - CURVE_START_S)
            return self.yaw_ml + (self.yaw_ene - self.yaw_ml) * c2_arc_ease(u)
        if s_m <= CURVE2_START_S:
            return self.yaw_ene
        if s_m < CURVE2_END_S:
            u = (s_m - CURVE2_START_S) / (CURVE2_END_S - CURVE2_START_S)
            return self.yaw_ene + (self.yaw_ne - self.yaw_ene) * c2_arc_ease(u)
        return self.yaw_ne

    def _tangent_at(self, s_m: float) -> tuple[float, float]:
        if s_m <= CURVE_START_S:
            return (ML_FWD_X, ML_FWD_Z)
        yw = self.heading_yaw(s_m)
        return (-math.sin(yw), -math.cos(yw))

    def _center_xz(self, s_m: float) -> tuple[float, float]:
        if s_m <= STAGE2_END_S:
            return (ML_ORIGIN_X + ML_FWD_X * s_m, ML_ORIGIN_Z + ML_FWD_Z * s_m)
        rel = s_m - self.lut_s0
        max_rel = self.lut_n * self.lut_ds
        if rel <= max_rel:
            fidx = rel / self.lut_ds
            i0 = min(self.lut_n - 1, max(0, int(math.floor(fidx))))
            t = fidx - i0
            return (
                self.lut_x[i0] + (self.lut_x[i0 + 1] - self.lut_x[i0]) * t,
                self.lut_z[i0] + (self.lut_z[i0 + 1] - self.lut_z[i0]) * t,
            )
        extra = rel - max_rel
        tx, tz = self._tangent_at(5500.0)
        return (self.lut_x[-1] + tx * extra, self.lut_z[-1] + tz * extra)

    def sample_y(self, s_m: float) -> float:
        if s_m <= STAGE2_END_S:
            return self._sample_raw_y(s_m)
        if s_m <= 2530.0:
            u = (s_m - STAGE2_END_S) / (2530.0 - STAGE2_END_S)
            return self.y_at_2100 + (3.01 - self.y_at_2100) * cosine_ease(u)
        if s_m <= 2820.0:
            u = (s_m - 2530.0) / (2820.0 - 2530.0)
            return 3.01 + (8.20 - 3.01) * cosine_ease(u)
        if s_m <= STAGE3_END_S:
            u = (s_m - 2820.0) / (STAGE3_END_S - 2820.0)
            return 8.20 + (10.68 - 8.20) * cosine_ease(u)
        # Stage 4 West Approach & Cau Song Dong Nai 453.0 m Arch (100% IDENTICAL!)
        if s_m <= 3490.0:
            u = (s_m - STAGE3_END_S) / (3490.0 - STAGE3_END_S)
            return 10.68 + (13.55 - 10.68) * cosine_ease(u)
        if s_m <= BRIDGE_START_S:
            u = (s_m - 3490.0) / (BRIDGE_START_S - 3490.0)
            return 13.55 + (12.10 - 13.55) * cosine_ease(u)
        if s_m <= BRIDGE_CREST_S:
            u = (s_m - BRIDGE_START_S) / (BRIDGE_CREST_S - BRIDGE_START_S)
            return 12.10 + (13.50 - 12.10) * cosine_ease(u)
        if s_m <= BRIDGE_END_S:
            u = (s_m - BRIDGE_CREST_S) / (BRIDGE_END_S - BRIDGE_CREST_S)
            return 13.50 - 3.30 * (u * u)
        # Stage 5 East-Bank Descent: C1 Hermite from 10.20 m (slope -2.55%) -> 6.80 m (slope 0.0%) @ s = 4,340 m
        if s_m <= 4340.0:
            L = 4340.0 - BRIDGE_END_S  # 181.3 m
            t = (s_m - BRIDGE_END_S) / L
            m0 = -2.0 * 3.30 / (BRIDGE_END_S - BRIDGE_CREST_S) * L  # scaled tangent
            t2 = t * t
            t3 = t2 * t
            return (2.0 * t3 - 3.0 * t2 + 1.0) * 10.20 + (t3 - 2.0 * t2 + t) * m0 + (-2.0 * t3 + 3.0 * t2) * 6.80
        # Stage 5 East-Bank Boulevard & Toll Canopy (4,340..4,420 m): gentle 6.80 -> 7.00 m
        if s_m <= 4420.0:
            u = (s_m - 4340.0) / 80.0
            return 6.80 + 0.20 * cosine_ease(u)
        # Stage 5 SW Ramp climb onto Cau Vuot Nga Tu Vung Tau (4,420..4,640 m): 7.00 -> 11.40 m (max grade 2.67%)
        if s_m <= FLYOVER_START_S:
            u = (s_m - 4420.0) / (FLYOVER_START_S - 4420.0)
            return 7.00 + (11.40 - 7.00) * c2_arc_ease(u)
        # Stage 5 Cau Vuot Nga Tu Vung Tau Viaduct (4,640..4,940 m):
        # 4,640..4,760: 11.40 -> 13.40 m; 4,760..4,820: FLAT 13.40 m crest; 4,820..4,940: 13.40 -> 11.20 m!
        if s_m <= 4760.0:
            u = (s_m - FLYOVER_START_S) / (4760.0 - FLYOVER_START_S)
            return 11.40 + (13.40 - 11.40) * c2_arc_ease(u)
        if s_m <= 4820.0:
            return 13.40
        if s_m <= FLYOVER_END_S:
            u = (s_m - 4820.0) / (FLYOVER_END_S - 4820.0)
            return 13.40 + (11.20 - 13.40) * c2_arc_ease(u)
        # Stage 5 NE Descent Ramp onto QL.1A / KCN Bien Hoa (4,940..5,060 m): 11.20 -> 8.70 m (max grade 2.78%)
        if s_m <= 5060.0:
            u = (s_m - FLYOVER_END_S) / (5060.0 - FLYOVER_END_S)
            return 11.20 + (8.70 - 11.20) * c2_arc_ease(u)
        # Stage 5 QL.1A / KCN Bien Hoa gentle rise to Bien Hoa terrace (5,060..5,200 m): 8.70 -> 9.20 m
        if s_m <= TOTAL_LENGTH_M:
            u = (s_m - 5060.0) / (TOTAL_LENGTH_M - 5060.0)
            return 8.70 + (9.20 - 8.70) * cosine_ease(u)
        return 9.20

    def sample(self, s_m: float, lat_m: float = 0.0, y_override: float | None = None) -> dict:
        if s_m <= STAGE2_END_S:
            x = ML_ORIGIN_X + ML_FWD_X * s_m + ML_RIGHT_X * lat_m
            z = ML_ORIGIN_Z + ML_FWD_Z * s_m + ML_RIGHT_Z * lat_m
            tx, tz = ML_FWD_X, ML_FWD_Z
            rx, rz = ML_RIGHT_X, ML_RIGHT_Z
            yw = self.yaw_ml
        else:
            cx, cz = self._center_xz(s_m)
            tx, tz = self._tangent_at(s_m)
            rx, rz = right_from_fwd(tx, tz)
            yw = self.heading_yaw(s_m)
            x = cx + rx * lat_m
            z = cz + rz * lat_m
        y = self.sample_y(s_m) if y_override is None else y_override
        return {
            "s_m": s_m,
            "lat_m": lat_m,
            "x": x,
            "y": y,
            "z": z,
            "tx": tx,
            "tz": tz,
            "rx": rx,
            "rz": rz,
            "yaw": yw,
            "width_m": 22.6,
            "zone": resolve_zone_for_s(s_m),
        }

    def xz(self, s_m: float, lat_m: float) -> tuple[float, float]:
        if s_m <= STAGE2_END_S:
            return (
                ML_ORIGIN_X + ML_FWD_X * s_m + ML_RIGHT_X * lat_m,
                ML_ORIGIN_Z + ML_FWD_Z * s_m + ML_RIGHT_Z * lat_m,
            )
        cx, cz = self._center_xz(s_m)
        tx, tz = self._tangent_at(s_m)
        rx, rz = right_from_fwd(tx, tz)
        return (cx + rx * lat_m, cz + rz * lat_m)

    def nw_face_yaw(self, s_m: float) -> float:
        f = self.sample(s_m, 0.0)
        return yaw_facing_dir(f["rx"], f["rz"])

    def se_face_yaw(self, s_m: float) -> float:
        f = self.sample(s_m, 0.0)
        return yaw_facing_dir(-f["rx"], -f["rz"])

    def to_slat(self, x: float, z: float) -> tuple[float, float]:
        best_i = 0
        best_d2 = 1e30
        for i, (cx, cz) in enumerate(self._coarse_xz):
            d2 = (x - cx) * (x - cx) + (z - cz) * (z - cz)
            if d2 < best_d2:
                best_d2 = d2
                best_i = i
        s_est = self._coarse_s[best_i]
        for _ in range(4):
            cx, cz = self._center_xz(s_est)
            tx, tz = self._tangent_at(s_est)
            ds = (x - cx) * tx + (z - cz) * tz
            s_est = clamp(s_est + ds, -50.0, 5550.0)
            if abs(ds) < 1e-4:
                break
        cx, cz = self._center_xz(s_est)
        tx, tz = self._tangent_at(s_est)
        rx, rz = right_from_fwd(tx, tz)
        lat = (x - cx) * rx + (z - cz) * rz
        return (s_est, lat)


class DemSampler:
    """Bilinear sampler matching DemTerrainMesher.gd rows_s_to_n convention."""

    def __init__(self, bbox: dict, dem_grid: dict) -> None:
        self.x_min = float(bbox["x_min"])
        self.x_max = float(bbox["x_max"])
        self.z_min = float(bbox["z_min"])
        self.z_max = float(bbox["z_max"])
        self.nx = int(dem_grid["nx"])
        self.nz = int(dem_grid["nz"])
        self.rows = dem_grid["rows_s_to_n"]

    def sample(self, x: float, z: float) -> float:
        u = clamp((x - self.x_min) / max(1e-4, self.x_max - self.x_min), 0.0, 1.0)
        v = clamp((self.z_max - z) / max(1e-4, self.z_max - self.z_min), 0.0, 1.0)
        fx = u * (self.nx - 1)
        fz = v * (self.nz - 1)
        ix = min(self.nx - 2, max(0, int(math.floor(fx))))
        iz = min(self.nz - 2, max(0, int(math.floor(fz))))
        tx = fx - ix
        tz = fz - iz
        h00 = float(self.rows[iz][ix])
        h10 = float(self.rows[iz][ix + 1])
        h01 = float(self.rows[iz + 1][ix])
        h11 = float(self.rows[iz + 1][ix + 1])
        return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - tz) + (h01 * (1.0 - tx) + h11 * tx) * tz


def build_reclaimed_dem_rows(cor: RealCorridorSampler, bbox: dict, dg: dict) -> list[list[float]]:
    """Preserve Stage 1-3 DEM cells untouched; reclaim Stage 4 West/East bank port decks (>= 3.65 m)
    and carve the entire Song Dong Nai main channel (s = 3,708..4,156 m, lat = +-440 m) cleanly below
    water_y_m = 1.80 m (<= -1.40 m) so ZERO dry-ground strips EVER poke through the river water!"""
    nx = int(dg["nx"])
    nz = int(dg["nz"])
    x_min, x_max = float(bbox["x_min"]), float(bbox["x_max"])
    z_min, z_max = float(bbox["z_min"]), float(bbox["z_max"])
    rows_out: list[list[float]] = []
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        src_row = dg["rows_s_to_n"][iz]
        dst_row: list[float] = []
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            h = float(src_row[ix])
            if x > 980.0 and z < -1500.0:
                s_c, lat_c = cor.to_slat(x, z)
                # Stage 3 reclaimed ICD Port / Tan Van lowland (preserved 100%)
                if 2090.0 <= s_c <= 3200.0:
                    in_river_icd = (2500.0 <= s_c <= 2980.0) and (lat_c >= 132.0)
                    if not in_river_icd and -210.0 <= lat_c <= 130.0:
                        blend_s = smoothstep(clamp((s_c - 2090.0) / 60.0, 0.0, 1.0))
                        if h < 2.55:
                            h = h + (2.55 - h) * blend_s
                # Stage 4 West-Bank Approach & Container Port dry land (s = 3,200..3,696 m)
                elif 3200.0 < s_c <= 3696.0 and -260.0 <= lat_c <= 260.0:
                    bank_taper = smoothstep(clamp((3696.0 - s_c) / 10.0, 0.0, 1.0))
                    dry_floor = 3.70 if s_c >= 3520.0 else 3.20
                    if h < dry_floor:
                        h = h + (dry_floor - h) * bank_taper
                # Stage 4 Song Dong Nai Main River Channel: carve cleanly below water_y = 1.80 m!
                elif 3696.0 < s_c < 4155.0 and -460.0 <= lat_c <= 460.0:
                    t_west = smoothstep(clamp((s_c - 3696.0) / 8.0, 0.0, 1.0))
                    t_east = smoothstep(clamp((4155.0 - s_c) / 8.0, 0.0, 1.0))
                    t_lat = smoothstep(clamp((460.0 - abs(lat_c)) / 20.0, 0.0, 1.0))
                    carve_w = min(t_west, t_east) * t_lat
                    bed_y = -2.20
                    h = min(h, h * (1.0 - carve_w) + bed_y * carve_w)
                # Stage 4-5 East-Bank TP. Bien Hoa Landing -> Nga Tu Vung Tau Interchange -> KCN Bien Hoa & Turnaround!
                elif 4155.0 <= s_c <= 4480.0 and -260.0 <= lat_c <= 260.0:
                    bank_taper = smoothstep(clamp((s_c - 4155.0) / 4.0, 0.0, 1.0))
                    emb_l = smoothstep(clamp((52.0 - abs(lat_c)) / 24.0, 0.0, 1.0))
                    road_y_eb = cor.sample_y(clamp(s_c, BRIDGE_END_S, 4480.0)) - 0.08
                    dry_floor = 4.60 + max(0.0, road_y_eb - 4.60) * emb_l
                    if h < dry_floor:
                        h = h + (dry_floor - h) * bank_taper
                elif 4480.0 < s_c <= 4960.0 and -260.0 <= lat_c <= 260.0:
                    # Flat reclaimed Nga Tu Vung Tau Ground Interchange & Roundabout Plaza (Y = 6.10 m flush beneath 6.20 m roads!)
                    # After s = 4,885 m on outer flanks (|lat| >= 14 m), rise smoothly with sr_vungtau_ground_se/nw toward 9.3 m!
                    w_l = smoothstep(clamp((185.0 - abs(lat_c)) / 45.0, 0.0, 1.0))
                    if s_c > 4885.0 and abs(lat_c) >= 13.0:
                        u_climb = smoothstep(clamp((s_c - 4885.0) / 127.0, 0.0, 1.0))
                        side_blend = smoothstep(clamp((abs(lat_c) - 13.0) / 5.0, 0.0, 1.0))
                        y_bypass = VUNG_TAU_GROUND_Y + (9.35 - VUNG_TAU_GROUND_Y) * u_climb
                        target_y = (VUNG_TAU_GROUND_Y - 0.10) * (1.0 - side_blend) + (y_bypass - 0.10) * side_blend
                    else:
                        target_y = VUNG_TAU_GROUND_Y - 0.10
                    h = h * (1.0 - w_l) + target_y * w_l
                elif 4960.0 < s_c <= 5420.0 and -260.0 <= lat_c <= 260.0:
                    # Smooth QL.1A / KCN Bien Hoa rising terrace + flush Turnaround Loop pad (ZERO cyan gaps, ZERO cliffs!)
                    w_l = smoothstep(clamp((125.0 - abs(lat_c)) / 42.0, 0.0, 1.0))
                    t_ramp = smoothstep(clamp((s_c - 4960.0) / 52.0, 0.0, 1.0))
                    road_y_kcn = cor.sample_y(clamp(s_c, 5012.0, TOTAL_LENGTH_M)) - 0.08
                    if 5150.0 <= s_c <= 5268.0 and abs(lat_c) <= 56.0:
                        # Strictly flush underneath entire km05_turnaround_loop (s=5178..5242, |lat|<=45 m)!
                        w_ta = smoothstep(clamp((56.0 - abs(lat_c)) / 10.0, 0.0, 1.0))
                        target_y = road_y_kcn
                        h = h * (1.0 - w_ta) + target_y * w_ta
                    else:
                        y_start_edge = VUNG_TAU_GROUND_Y + (9.35 - VUNG_TAU_GROUND_Y) * smoothstep((4960.0 - 4885.0) / 127.0) - 0.10
                        y_base = (VUNG_TAU_GROUND_Y - 0.10) if abs(lat_c) < 13.0 else y_start_edge
                        target_y = y_base * (1.0 - t_ramp) + road_y_kcn * t_ramp
                        h = h * (1.0 - w_l) + target_y * w_l
            dst_row.append(r2(h))
        rows_out.append(dst_row)
    return rows_out


class EdgeClearanceIndex:
    """Exact Catmull-Rom clearance index over all drivable road edges (with AABB fast reject)."""

    def __init__(self, edges: list[dict]) -> None:
        self.edges = edges
        self.polylines: list[tuple[str, float, bool, list[tuple[float, float]], float, float, float, float]] = []
        for e in edges:
            pts = sample_edge_catmull_xz(e["control_points"], substeps=6)
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            self.polylines.append((
                e["id"], float(e["width_m"]) * 0.5, bool(e.get("is_mainline", False)), pts,
                min(xs), max(xs), min(zs), max(zs),
            ))

    def min_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> tuple[float, str]:
        best_c = 1e18
        hit_id = ""
        for eid, hw, _, pts, x0, x1, z0, z1 in self.polylines:
            if ignore_ids and eid in ignore_ids:
                continue
            dx = (x0 - px) if px < x0 else ((px - x1) if px > x1 else 0.0)
            dz = (z0 - pz) if pz < z0 else ((pz - z1) if pz > z1 else 0.0)
            if math.hypot(dx, dz) - hw >= best_c:
                continue
            for i in range(len(pts) - 1):
                d = dist_point_to_segment_xz(px, pz, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                c = d - hw
                if c < best_c:
                    best_c = c
                    hit_id = eid
        return best_c, hit_id


def obb_corners_xz(cx: float, cz: float, w: float, d: float, yaw_rad: float) -> list[tuple[float, float]]:
    rx_x, rx_z = math.cos(yaw_rad), -math.sin(yaw_rad)
    rz_x, rz_z = math.sin(yaw_rad), math.cos(yaw_rad)
    hw, hd = w * 0.5, d * 0.5
    return [
        (cx - rx_x * hw - rz_x * hd, cz - rx_z * hw - rz_z * hd),
        (cx + rx_x * hw - rz_x * hd, cz + rx_z * hw - rz_z * hd),
        (cx + rx_x * hw + rz_x * hd, cz + rx_z * hw + rz_z * hd),
        (cx - rx_x * hw + rz_x * hd, cz - rx_z * hw + rz_z * hd),
    ]


def obb_overlap_sat(a: tuple[float, float, float, float, float], b: tuple[float, float, float, float, float], pad: float = 0.0) -> bool:
    ax, az, aw, ad, ay = a
    bx, bz, bw, bd, by = b
    ra = 0.5 * math.hypot(aw + 2.0 * pad, ad + 2.0 * pad)
    rb = 0.5 * math.hypot(bw, bd)
    if math.hypot(ax - bx, az - bz) > ra + rb + 0.25:
        return False
    ca = obb_corners_xz(ax, az, aw + 2.0 * pad, ad + 2.0 * pad, ay)
    cb = obb_corners_xz(bx, bz, bw, bd, by)
    axes = [
        (math.cos(ay), -math.sin(ay)),
        (math.sin(ay), math.cos(ay)),
        (math.cos(by), -math.sin(by)),
        (math.sin(by), math.cos(by)),
    ]
    for nx, nz in axes:
        pa = [p[0] * nx + p[1] * nz for p in ca]
        pb = [p[0] * nx + p[1] * nz for p in cb]
        if max(pa) <= min(pb) + 1e-4 or max(pb) <= min(pa) + 1e-4:
            return False
    return True


def hero_world_obb(h: dict, extra_pad: float = 0.0) -> tuple[float, float, float, float, float]:
    """Compute exact world-space OBB accounting for local Z-center offset of asymmetric heroes."""
    atype = str(h["asset"])
    hw, hd = FOOTPRINTS_XZ.get(atype, (16.0, 16.0))
    yw = float(h["yaw_rad"])
    z_off = HERO_LOCAL_Z_OFFSET.get(atype, 0.0)
    cx = float(h["pos"][0]) + math.sin(yw) * z_off
    cz = float(h["pos"][2]) + math.cos(yw) * z_off
    return (cx, cz, hw + extra_pad, hd + extra_pad, yw)


def port_ground_y(s_m: float) -> float:
    """Realistic waterfront ICD Tan Van container port elevation below elevated Cau Vuot Tan Van."""
    if s_m <= 2570.0:
        return 3.01
    if s_m <= 2810.0:
        u = (s_m - 2570.0) / (2810.0 - 2570.0)
        return 3.01 + (3.45 - 3.01) * cosine_ease(u)
    return 3.45


def build_road_graph(cor: RealCorridorSampler, dem: DemSampler) -> tuple[dict, dict]:
    """Build continuous Km 0.00 -> Km 5.20 multi-lane Xa Lo Ha Noi -> Cau Song Dong Nai (453 m) ->
    East Bank TP. Bien Hoa -> Multi-Level Cau Vuot & Vong Xoay Nga Tu Vung Tau -> QL.1A / KCN Bien Hoa."""
    # 1a. ml_xalo_km04_west: s = 0.0 -> 3,705.7 m (100% IDENTICAL to Stage 1-4!)
    cp_ml_west: list[list[float]] = []
    for i in range(161):  # s = 0, 20, ..., 3200 m (100% identical to Stage 1-3!)
        s_i = STAGE3_END_S * (i / 160.0)
        f = cor.sample(s_i, 0.0)
        cp_ml_west.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])
    n_west_ext = 25
    for k in range(1, n_west_ext + 1):
        s_i = STAGE3_END_S + (BRIDGE_START_S - STAGE3_END_S) * (k / float(n_west_ext))
        f = cor.sample(s_i, 0.0)
        cp_ml_west.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 1b. ml_cau_dong_nai: s = 3,705.7 -> 4,158.7 m (EXACT 453.0 m twin-span river bridge, 0.000 m seam!)
    cp_bridge: list[list[float]] = [list(cp_ml_west[-1])]
    n_br = 22  # ~20.59 m spacing across smooth river bridge arch
    for k in range(1, n_br + 1):
        s_i = BRIDGE_START_S + (BRIDGE_END_S - BRIDGE_START_S) * (k / float(n_br))
        f = cor.sample(s_i, 0.0)
        cp_bridge.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 1c. ml_xalo_km05_east: s = 4,158.7 -> 4,640.0 m (481.3 m East-Bank Avenue + C2 left curve + SW flyover ramp!)
    cp_ml_east: list[list[float]] = [list(cp_bridge[-1])]
    n_east = 24  # ~20.05 m spacing
    for k in range(1, n_east + 1):
        s_i = BRIDGE_END_S + (FLYOVER_START_S - BRIDGE_END_S) * (k / float(n_east))
        f = cor.sample(s_i, 0.0)
        cp_ml_east.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 1d. ml_cau_vuot_vung_tau: s = 4,640.0 -> 4,940.0 m (300.0 m elevated flyover viaduct, 0.000 m seam!)
    cp_flyover: list[list[float]] = [list(cp_ml_east[-1])]
    n_fo = 15  # exact 20.0 m spacing across Cau Vuot Nga Tu Vung Tau
    for k in range(1, n_fo + 1):
        s_i = FLYOVER_START_S + (FLYOVER_END_S - FLYOVER_START_S) * (k / float(n_fo))
        f = cor.sample(s_i, 0.0)
        cp_flyover.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 1e. ml_ql1a_kcn_bienhoa: s = 4,940.0 -> 5,200.0 m (260.0 m NE descent ramp -> QL.1A / KCN Bien Hoa -> n_ml_5200!)
    cp_ml_kcn: list[list[float]] = [list(cp_flyover[-1])]
    n_kcn = 13  # exact 20.0 m spacing
    for k in range(1, n_kcn + 1):
        s_i = FLYOVER_END_S + (TOTAL_LENGTH_M - FLYOVER_END_S) * (k / float(n_kcn))
        f = cor.sample(s_i, 0.0)
        cp_ml_kcn.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 2. bxmd_moi_apron (Stage 1 preserved 100%)
    apron_y = 19.32
    apron_lat = 98.0
    cp_apron: list[list[float]] = []
    for s_a in (60.0, 76.0, 92.0, 108.0, 124.0, 140.0, 156.0):
        f = cor.sample(s_a, apron_lat, y_override=apron_y)
        cp_apron.append([r2(f["x"]), r2(apron_y), r2(f["z"]), 0.0])

    # 3. duong_so_13_exit (Stage 1 preserved 100%)
    theta_deg = 40.0
    theta = math.radians(theta_deg)
    diag_s, diag_lat = math.cos(theta), -math.sin(theta)
    r_turn = 52.0
    t_cut = r_turn * math.tan(theta * 0.5)
    end_lat = 10.2
    d_out = (apron_lat - end_lat) / math.sin(theta)
    v_s = JCT_1_S - d_out * diag_s
    arc_start_s = v_s - t_cut
    arc_cx_s = arc_start_s
    arc_cx_lat = apron_lat - r_turn

    ds13_slat: list[tuple[float, float]] = []
    for k in range(5):
        u = k / 4.0
        ds13_slat.append((156.0 + (arc_start_s - 156.0) * u, apron_lat))
    for k in range(1, 7):
        ang = theta * (k / 6.0)
        ds13_slat.append((arc_cx_s + r_turn * math.sin(ang), arc_cx_lat + r_turn * math.cos(ang)))
    a_end_s, a_end_lat = ds13_slat[-1]
    for k in range(1, 8):
        u = k / 7.0
        ds13_slat.append((a_end_s + (JCT_1_S - a_end_s) * u, a_end_lat + (end_lat - a_end_lat) * u))

    y_jct1 = cor.sample_y(JCT_1_S) - 0.015
    cum_ds13 = [0.0]
    for i in range(1, len(ds13_slat)):
        cum_ds13.append(cum_ds13[-1] + math.hypot(ds13_slat[i][0] - ds13_slat[i - 1][0], ds13_slat[i][1] - ds13_slat[i - 1][1]))
    tot_ds13 = cum_ds13[-1]
    cp_ds13: list[list[float]] = []
    for i, (si, li) in enumerate(ds13_slat):
        if i == 0:
            cp_ds13.append(list(cp_apron[-1]))
            continue
        u_elev = smoothstep(clamp((cum_ds13[i] - 40.0) / max(1.0, tot_ds13 - 40.0), 0.0, 1.0))
        yi = apron_y + (y_jct1 - apron_y) * u_elev
        x, z = cor.xz(si, li)
        cp_ds13.append([r2(x), r2(yi), r2(z), 0.0])

    # 4. Dual Continuous Parallel Frontage Roads (brick 0..680 m -> gravel 680..3,160 m, merging cleanly before West Approach!)
    def build_frontage_pair(side: int) -> tuple[list[list[float]], list[list[float]]]:
        lat_par = side * 16.6
        cp_urb: list[list[float]] = []
        n_u = 34
        for k in range(n_u + 1):
            sk = SHOULDER_SPLIT_S * (k / float(n_u))
            f = cor.sample(sk, lat_par)
            cp_urb.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

        cp_ind: list[list[float]] = [list(cp_urb[-1])]
        s_steps = list(range(700, 3121, 20))
        if s_steps[-1] != 3122:
            s_steps.append(3122)
        for sk_i in s_steps:
            f = cor.sample(float(sk_i), lat_par)
            cp_ind.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])
        for k in range(1, 6):
            u = k / 5.0
            sk = 3122.0 + 38.0 * u
            lat_k = side * (16.6 - 6.4 * smoothstep(u))
            f = cor.sample(sk, lat_k)
            cp_ind.append([r2(f["x"]), r2(f["y"] - 0.015 * smoothstep(u)), r2(f["z"]), 0.0])
        return cp_urb, cp_ind

    cp_sh_r_urb, cp_sh_r_ind = build_frontage_pair(1)
    cp_sh_l_urb, cp_sh_l_ind = build_frontage_pair(-1)

    # 4b. Clean junction crossovers & express->SE frontage slip exits
    def build_cross_conn(s_c: float) -> list[list[float]]:
        yc = cor.sample_y(s_c) - 0.015
        pts = []
        for lat_c in (16.6, 14.4, 12.2, 10.0):
            x, z = cor.xz(s_c, lat_c)
            pts.append([r2(x), r2(yc), r2(z), 0.0])
        return pts

    def build_slip_exit_r(s0: float, s1: float) -> list[list[float]]:
        pts = []
        for k in range(7):
            u = k / 6.0
            sk = s0 + (s1 - s0) * u
            lk = 9.8 + 6.8 * smoothstep(u)
            f = cor.sample(sk, lk)
            pts.append([r2(f["x"]), r2(f["y"] - 0.012), r2(f["z"]), 0.0])
        return pts

    cp_conn_r780 = build_cross_conn(JCT_2_S)
    cp_conn_r1385 = build_cross_conn(JCT_3_S)
    cp_conn_r1605 = build_cross_conn(JCT_4_S)
    cp_conn_r2360 = build_cross_conn(JCT_5_S)
    cp_conn_r2960 = build_cross_conn(JCT_6_S)
    cp_slip_den_hung = build_slip_exit_r(1120.0, 1156.0)
    cp_slip_hiep_phu = build_slip_exit_r(1862.0, 1898.0)
    cp_slip_tan_van = build_slip_exit_r(2248.0, 2284.0)

    # 5. sr_thong_nhat_w (Stage 1 preserved 100%)
    y_jct2 = cor.sample_y(JCT_2_S) - 0.015
    tn_skew = math.radians(10.0)
    tn_dir_s, tn_dir_lat = math.sin(tn_skew), -math.cos(tn_skew)
    cp_tn: list[list[float]] = []
    y_prev_tn = y_jct2
    for k in range(9):
        d_k = 130.0 * (k / 8.0)
        sk = JCT_2_S + tn_dir_s * d_k
        lk = -10.2 + tn_dir_lat * d_k
        x, z = cor.xz(sk, lk)
        if k == 0:
            yk = y_jct2
        else:
            y_dem = max(WATER_Y_M + 0.9, clamp(dem.sample(x, z), y_jct2 - 1.2, y_jct2 + 2.4))
            blend = smoothstep(clamp((d_k - 14.0) / 55.0, 0.0, 1.0))
            yk = clamp(y_jct2 + (y_dem - y_jct2) * blend, y_prev_tn - 0.45, y_prev_tn + 0.45)
        y_prev_tn = yk
        cp_tn.append([r2(x), r2(yk), r2(z), 0.0])

    # 6. Stage 2 Stop 8: plaza_den_hung_e (Preserved 100%)
    y_dh = cor.sample_y(DEN_HUNG_S)
    dh_slat: list[tuple[float, float]] = [(1158.0, 16.6)]
    for k in range(7):
        ang = (math.pi * 0.5) * (k / 6.0)
        dh_slat.append((1163.0 + 22.0 * math.sin(ang), 38.6 - 22.0 * math.cos(ang)))
    for lat_k in (46.0, 56.0, 66.0):
        dh_slat.append((DEN_HUNG_S, lat_k))
    for k in range(1, 13):
        ang = math.pi * (k / 12.0)
        dh_slat.append((1206.0 - 21.0 * math.cos(ang), 66.0 + 21.0 * math.sin(ang)))
    for lat_k in (56.0, 46.0, 38.6):
        dh_slat.append((1227.0, lat_k))
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        dh_slat.append((1249.0 - 22.0 * math.cos(ang), 38.6 - 22.0 * math.sin(ang)))
    dh_slat.append((1254.0, 16.6))
    cp_den_hung = [[r2(cor.xz(si, li)[0]), r2(y_dh), r2(cor.xz(si, li)[1]), 0.0] for si, li in dh_slat]

    # 7. Stage 2 Stop 10-12 Connected NW Repair Loop (Preserved 100%)
    y_jct3 = cor.sample_y(JCT_3_S) - 0.012
    y_gara = cor.sample_y(GARA_S)
    y_jct4 = cor.sample_y(JCT_4_S) - 0.012
    r_gl = 20.0

    dt_slat: list[tuple[float, float]] = [(JCT_3_S, -10.2), (JCT_3_S, -19.0), (JCT_3_S, -28.0)]
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        dt_slat.append((JCT_3_S + r_gl * (1.0 - math.cos(ang)), -28.0 - r_gl * math.sin(ang)))
    cp_duong_tn: list[list[float]] = []
    for i, (si, li) in enumerate(dt_slat):
        u = i / float(len(dt_slat) - 1)
        yi = y_jct3 + (y_gara - y_jct3) * smoothstep(u)
        x, z = cor.xz(si, li)
        cp_duong_tn.append([r2(x), r2(yi), r2(z), 0.0])

    cp_gara_loop: list[list[float]] = [list(cp_duong_tn[-1])]
    for k in range(1, 10):
        sk = 1405.0 + 180.0 * (k / 9.0)
        x, z = cor.xz(sk, GARA_LAT)
        cp_gara_loop.append([r2(x), r2(y_gara), r2(z), 0.0])

    ds4_slat: list[tuple[float, float]] = []
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        ds4_slat.append((1585.0 + r_gl * math.sin(ang), -28.0 - r_gl * math.cos(ang)))
    ds4_slat.extend([(JCT_4_S, -19.0), (JCT_4_S, -10.2)])
    cp_duong_so4: list[list[float]] = [list(cp_gara_loop[-1])]
    for i, (si, li) in enumerate(ds4_slat):
        u = (i + 1) / float(len(ds4_slat))
        yi = y_gara + (y_jct4 - y_gara) * smoothstep(u)
        x, z = cor.xz(si, li)
        cp_duong_so4.append([r2(x), r2(yi), r2(z), 0.0])

    # 8. Stage 2 Stop 15: apron_hiep_phu_fuel_e (Preserved 100%)
    y_hp = cor.sample_y(HIEP_PHU_S)
    cp_hp_fuel: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        sk = 1900.0 + 48.0 * u
        lk = 16.6 + (HIEP_PHU_LAT - 16.6) * smoothstep(u)
        x, z = cor.xz(sk, lk)
        cp_hp_fuel.append([r2(x), r2(y_hp), r2(z), 0.0])
    for sk in (1956.0, HIEP_PHU_S, 1964.0, 1972.0):
        x, z = cor.xz(sk, HIEP_PHU_LAT)
        cp_hp_fuel.append([r2(x), r2(y_hp), r2(z), 0.0])
    for k in range(1, 8):
        u = k / 7.0
        sk = 1972.0 + 48.0 * u
        lk = HIEP_PHU_LAT - (HIEP_PHU_LAT - 16.6) * smoothstep(u)
        x, z = cor.xz(sk, lk)
        cp_hp_fuel.append([r2(x), r2(y_hp), r2(z), 0.0])

    # 9. Stage 3 Stop 19: sr_dt743_tan_van_w (Preserved 100%)
    f_j5 = cor.sample(JCT_5_S, 0.0)
    y_jct5 = f_j5["y"] - 0.015
    dt743_skew = math.radians(8.0)
    dt743_dx, dt743_dz = normalize2(
        -f_j5["rx"] * math.cos(dt743_skew) + f_j5["tx"] * math.sin(dt743_skew),
        -f_j5["rz"] * math.cos(dt743_skew) + f_j5["tz"] * math.sin(dt743_skew),
    )
    f_j5_in = cor.sample(JCT_5_S, -10.2)
    cp_dt743: list[list[float]] = []
    y_prev_dt = y_jct5
    for k in range(9):
        d_k = 115.0 * (k / 8.0)
        x = f_j5_in["x"] + dt743_dx * d_k
        z = f_j5_in["z"] + dt743_dz * d_k
        if k == 0:
            yk = y_jct5
        else:
            y_dem = max(WATER_Y_M + 0.85, clamp(dem.sample(x, z), y_jct5 - 0.8, y_jct5 + 2.0))
            blend = smoothstep(clamp((d_k - 14.0) / 55.0, 0.0, 1.0))
            yk = clamp(y_jct5 + (y_dem - y_jct5) * blend, y_prev_dt - 0.40, y_prev_dt + 0.40)
        y_prev_dt = yk
        cp_dt743.append([r2(x), r2(yk), r2(z), 0.0])

    # 10. Stage 3 Stop 20: apron_nam_dong_fuel_e (Preserved 100%)
    f_nd = cor.sample(NAM_DONG_S, NAM_DONG_LAT)
    y_nd = f_nd["y"]
    f_nd_in = cor.sample(2382.0, 16.6)
    f_nd_out = cor.sample(2508.0, 16.6)
    p_nd_c = (f_nd["x"], f_nd["z"])
    t_nd = (f_nd["tx"], f_nd["tz"])
    p_nd_s0 = (p_nd_c[0] - t_nd[0] * 12.0, p_nd_c[1] - t_nd[1] * 12.0)
    p_nd_s1 = (p_nd_c[0] + t_nd[0] * 12.0, p_nd_c[1] + t_nd[1] * 12.0)
    p_in = (f_nd_in["x"], f_nd_in["z"])
    p_out = (f_nd_out["x"], f_nd_out["z"])
    d_in = math.hypot(p_nd_s0[0] - p_in[0], p_nd_s0[1] - p_in[1]) * 0.85
    d_out = math.hypot(p_out[0] - p_nd_s1[0], p_out[1] - p_nd_s1[1]) * 0.85

    cp_nd_fuel: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        px, pz = hermite_point_xz(
            p_in, (f_nd_in["tx"] * d_in, f_nd_in["tz"] * d_in),
            p_nd_s0, (t_nd[0] * d_in, t_nd[1] * d_in), u,
        )
        cp_nd_fuel.append([r2(px), r2(y_nd), r2(pz), 0.0])
    for dl in (-6.0, 0.0, 6.0, 12.0):
        px = p_nd_c[0] + t_nd[0] * dl
        pz = p_nd_c[1] + t_nd[1] * dl
        cp_nd_fuel.append([r2(px), r2(y_nd), r2(pz), 0.0])
    for k in range(1, 8):
        u = k / 7.0
        px, pz = hermite_point_xz(
            p_nd_s1, (t_nd[0] * d_out, t_nd[1] * d_out),
            p_out, (f_nd_out["tx"] * d_out, f_nd_out["tz"] * d_out), u,
        )
        cp_nd_fuel.append([r2(px), r2(y_nd), r2(pz), 0.0])

    # 11. Stage 3 Stops 19-24: sr_icd_port_loop_e (Preserved 100%)
    f_pin = cor.sample(ICD_IN_S, 16.6)
    o_x, o_z = f_pin["x"], f_pin["z"]
    t0_x, t0_z = f_pin["tx"], f_pin["tz"]
    r0_x, r0_z = f_pin["rx"], f_pin["rz"]
    r_pe = 20.5

    def port_local(u_m: float, v_m: float) -> tuple[float, float]:
        return (o_x + t0_x * u_m + r0_x * v_m, o_z + t0_z * u_m + r0_z * v_m)

    port_pts_xz: list[tuple[float, float]] = []
    for k in range(7):
        ang = (math.pi * 0.5) * (k / 6.0)
        port_pts_xz.append(port_local(r_pe * math.sin(ang), r_pe * (1.0 - math.cos(ang))))
    for vm in (23.25, 26.0, 28.75, 31.5):
        port_pts_xz.append(port_local(r_pe, vm))
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        port_pts_xz.append(port_local(2.0 * r_pe - r_pe * math.cos(ang), 31.5 + r_pe * math.sin(ang)))

    pg_x, pg_z = port_local(r_pe, 26.0)
    pg_s, pg_lat = cor.to_slat(pg_x, pg_z)
    port_gate_frame = {
        "x": pg_x,
        "y": port_ground_y(pg_s),
        "z": pg_z,
        "s_m": pg_s,
        "lat_m": pg_lat,
        "yaw": yaw_facing_dir(-r0_x, -r0_z),
        "tx": r0_x,
        "tz": r0_z,
    }

    s_join, lat_join = cor.to_slat(*port_pts_xz[-1])
    s_exit_arc = JCT_6_S - 21.0
    n_spine = 19
    for k in range(1, n_spine + 1):
        u = k / float(n_spine)
        sk = s_join + (s_exit_arc - s_join) * u
        blend_lat = smootherstep(clamp((sk - s_join) / 70.0, 0.0, 1.0))
        lk = lat_join + (60.0 - lat_join) * blend_lat
        port_pts_xz.append(cor.xz(sk, lk))

    r_px = 21.0
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        sk = s_exit_arc + r_px * math.sin(ang)
        lk = 39.0 + r_px * math.cos(ang)
        port_pts_xz.append(cor.xz(sk, lk))
    for lk in (28.0, 16.6):
        port_pts_xz.append(cor.xz(JCT_6_S, lk))

    cum_p = [0.0]
    for i in range(1, len(port_pts_xz)):
        cum_p.append(cum_p[-1] + math.hypot(port_pts_xz[i][0] - port_pts_xz[i - 1][0], port_pts_xz[i][1] - port_pts_xz[i - 1][1]))
    tot_p = cum_p[-1]
    y_jct6 = cor.sample_y(JCT_6_S) - 0.012
    ramp_start_d = tot_p - 195.0
    cp_icd_port: list[list[float]] = []
    for i, (px, pz) in enumerate(port_pts_xz):
        d_i = cum_p[i]
        si_p, _ = cor.to_slat(px, pz)
        if d_i <= ramp_start_d:
            yi = port_ground_y(si_p)
        else:
            u_r = clamp((d_i - ramp_start_d) / max(1.0, tot_p - ramp_start_d), 0.0, 1.0)
            yi = 3.45 + (y_jct6 - 3.45) * cosine_ease(u_r)
        if i == 0:
            yi = f_pin["y"]
        elif i == len(port_pts_xz) - 1:
            yi = y_jct6
        cp_icd_port.append([r2(px), r2(yi), r2(pz), 0.0])

    # 12. Stage 5 Connected Multi-Level Nga Tu Vung Tau Ground Bypasses (SE & NW), Underpass Cross-Road,
    #     LIVE Bien Hoa Fuel Apron, LIVE Bien Hoa Coach Rest Apron & Final seg_01 Turnaround Loop!
    def build_vungtau_ground_bypass(side: float) -> list[list[float]]:
        """Branches smoothly off ml_xalo_km05_east @ s=4,465 m (lat=+-10.2 -> +-18.5 m, descending to Y=6.20 m),
        runs straight past Stop 41-44 ground junction (s=4,790 m), climbs smoothly back onto ml_ql1a_kcn_bienhoa
        @ s=5,012 m (lat=+-18.5 -> +-10.2 m, min_R >= 65 m, max grade <= 2.5%, 8 m BEFORE fuel apron)."""
        s_in, s_flat0, s_flat1, s_out = 4465.0, 4525.0, 4955.0, 5012.0
        y_in = cor.sample_y(s_in) - 0.015
        y_out = cor.sample_y(s_out) - 0.015
        pts: list[list[float]] = []
        # Flare out & descend gently from y_in (~7.18 m) -> VUNG_TAU_GROUND_Y (6.20 m) over 60 m
        for k in range(5):
            u = k / 4.0
            sk = s_in + (s_flat0 - s_in) * u
            lk = side * (10.2 + 8.3 * smoothstep(u))
            yk = y_in + (VUNG_TAU_GROUND_Y - y_in) * cosine_ease(u)
            x, z = cor.xz(sk, lk)
            pts.append([r2(x), r2(yk), r2(z), 0.0])
        # Ground-level bypass along |lat|=18.5 m (Y=6.20 m through s=4,885 m, then gentle climb 6.20 -> y_out!)
        s_mid_list = [
            4555.0, 4590.0, 4625.0, 4660.0, 4695.0, 4730.0, 4760.0, 4790.0,
            4820.0, 4855.0, 4885.0, 4910.0, 4932.0, 4955.0,
        ]
        for sk in s_mid_list:
            if sk <= 4885.0:
                yk = VUNG_TAU_GROUND_Y
            else:
                u_c = clamp((sk - 4885.0) / (s_out - 4885.0), 0.0, 1.0)
                yk = VUNG_TAU_GROUND_Y + (y_out - VUNG_TAU_GROUND_Y) * cosine_ease(u_c)
            x, z = cor.xz(sk, side * 18.5)
            pts.append([r2(x), r2(yk), r2(z), 0.0])
        # Smooth merge back onto ml_ql1a_kcn_bienhoa (lat=+-18.5 -> +-10.2 m over 57 m, flush to exact road Y!)
        for k in range(1, 5):
            u = k / 4.0
            sk = s_flat1 + (s_out - s_flat1) * u
            lk = side * (18.5 - 8.3 * smoothstep(u))
            u_c = clamp((sk - 4885.0) / (s_out - 4885.0), 0.0, 1.0)
            y_ramp = VUNG_TAU_GROUND_Y + (y_out - VUNG_TAU_GROUND_Y) * cosine_ease(u_c)
            y_ml = cor.sample_y(sk) - 0.015
            yk = y_ramp * (1.0 - smoothstep(u)) + y_ml * smoothstep(u)
            x, z = cor.xz(sk, lk)
            pts.append([r2(x), r2(yk), r2(z), 0.0])
        return pts

    cp_vt_se = build_vungtau_ground_bypass(1.0)
    cp_vt_nw = build_vungtau_ground_bypass(-1.0)

    # 13. Perpendicular Underpass Cross-Road: QL.51 <-> Duong Le Van Duyet (s = 4,790.0 m, lat = -105 -> +115 m, Y = 6.20 m!)
    #     Passes DIRECTLY underneath flat 13.40 m crest of ml_cau_vuot_vung_tau (60 m clear pier span, 5.72 m headroom!)
    cp_underpass: list[list[float]] = []
    for lat_u in (-105.0, -85.0, -65.0, -45.0, -25.0, -18.5, 0.0, 18.5, 35.0, 55.0, 75.0, 95.0, 115.0):
        x, z = cor.xz(JCT_7_VUNG_TAU_S, lat_u)
        cp_underpass.append([r2(x), r2(VUNG_TAU_GROUND_Y), r2(z), 0.0])

    # 14. LIVE East-Bank Fuel Station Apron (apron_bienhoa_fuel_e, s = 5,020..5,102 m, lat = +10.2 -> +25.0 -> +26.0 m!)
    #     Starts 8 m AFTER sr_vungtau_ground_se completes merge (s=5,012 m) -> ZERO weave!
    #     Passes DIRECTLY beneath hero_tram_xang_bienhoa_dong's clear fuel bay (Z in [-7.5..-1.5], lat = +25.0 m, Y = 8.70 m)!
    f_bf_in = cor.sample(5020.0, 10.2)
    f_bf_c = cor.sample(BIEN_HOA_FUEL_S, BIEN_HOA_FUEL_LAT, y_override=BIEN_HOA_FUEL_Y)
    p_bf_in = (f_bf_in["x"], f_bf_in["z"])
    p_bf_s0 = cor.xz(5056.0, BIEN_HOA_FUEL_LAT)
    d_bf_in = math.hypot(p_bf_s0[0] - p_bf_in[0], p_bf_s0[1] - p_bf_in[1]) * 0.85
    cp_bh_fuel: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        px, pz = hermite_point_xz(
            p_bf_in, (f_bf_in["tx"] * d_bf_in, f_bf_in["tz"] * d_bf_in),
            p_bf_s0, (f_bf_c["tx"] * d_bf_in, f_bf_c["tz"] * d_bf_in), u,
        )
        yk = (f_bf_in["y"] - 0.012) + (BIEN_HOA_FUEL_Y - (f_bf_in["y"] - 0.012)) * cosine_ease(u)
        cp_bh_fuel.append([r2(px), r2(yk), r2(pz), 0.0])
    for sk in (5062.0, BIEN_HOA_FUEL_S, 5071.0, 5076.0):
        x, z = cor.xz(sk, BIEN_HOA_FUEL_LAT)
        cp_bh_fuel.append([r2(x), r2(BIEN_HOA_FUEL_Y), r2(z), 0.0])
    # Smooth service-drive link into LIVE Bien Hoa Coach Rest Bay (5,076..5,102 m, lat 25.0 -> 26.0 m, Y 8.70 -> 9.05 m)
    for k in range(1, 5):
        u = k / 4.0
        sk = 5076.0 + 26.0 * u
        lk = BIEN_HOA_FUEL_LAT + (BIEN_HOA_REST_LAT - BIEN_HOA_FUEL_LAT) * smoothstep(u)
        yk = BIEN_HOA_FUEL_Y + (BIEN_HOA_REST_Y - BIEN_HOA_FUEL_Y) * cosine_ease(u)
        x, z = cor.xz(sk, lk)
        cp_bh_fuel.append([r2(x), r2(yk), r2(z), 0.0])

    # 15. LIVE Bien Hoa Coach Rest Stop Apron (apron_bienhoa_rest_e, s = 5,102..5,176 m, 0.000 m seam!)
    #     Completes merge onto ml_ql1a_kcn_bienhoa @ s=5,176 m (2 m BEFORE km05_turnaround_loop starts @ 5,178 m -> ZERO crossing!)
    #     Passes DIRECTLY beneath hero_tram_dung_bienhoa's shaded canopy (Z in [-7.5..-1.0], lat = +26.0 m, Y = 9.05 m)!
    f_br_c = cor.sample(BIEN_HOA_REST_S, BIEN_HOA_REST_LAT, y_override=BIEN_HOA_REST_Y)
    f_br_out = cor.sample(5176.0, 10.2)
    cp_bh_rest: list[list[float]] = [list(cp_bh_fuel[-1])]
    for sk in (5112.0, 5120.0, BIEN_HOA_REST_S, 5133.0, 5139.0):
        x, z = cor.xz(sk, BIEN_HOA_REST_LAT)
        cp_bh_rest.append([r2(x), r2(BIEN_HOA_REST_Y), r2(z), 0.0])
    p_br_s1 = cor.xz(5139.0, BIEN_HOA_REST_LAT)
    p_br_out = (f_br_out["x"], f_br_out["z"])
    d_br_out = math.hypot(p_br_out[0] - p_br_s1[0], p_br_out[1] - p_br_s1[1]) * 0.85
    for k in range(1, 8):
        u = k / 7.0
        px, pz = hermite_point_xz(
            p_br_s1, (f_br_c["tx"] * d_br_out, f_br_c["tz"] * d_br_out),
            p_br_out, (f_br_out["tx"] * d_br_out, f_br_out["tz"] * d_br_out), u,
        )
        yk = BIEN_HOA_REST_Y + ((f_br_out["y"] - 0.012) - BIEN_HOA_REST_Y) * cosine_ease(u)
        cp_bh_rest.append([r2(px), r2(yk), r2(pz), 0.0])

    # 16. Final seg_01 Frontier: km05_turnaround_loop (w = 11.0 m, min_R >= 21.0 m >= 20.5 m, smooth grade!)
    #     Starts at s = 5,178.0 m (cleanly AFTER apron_bienhoa_rest_e @ 5,176 m!), flares to R = 21.5 m (apex s = 5,241.5 m)!
    ta5_s0 = 5178.0
    ta5_flare = 42.0
    ta5_r = 21.5
    y_ta5_start = cor.sample_y(ta5_s0)
    y_ta5_apex = 9.20
    cp_ta5: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        sk = ta5_s0 + ta5_flare * u
        lk = 6.0 + (ta5_r - 6.0) * smootherstep(u)
        yk = y_ta5_start + (y_ta5_apex - y_ta5_start) * smoothstep(u)
        x, z = cor.xz(sk, lk)
        cp_ta5.append([r2(x), r2(yk), r2(z), 0.0])
    for k in range(1, 13):
        ang = math.pi * (k / 12.0)
        sk = (ta5_s0 + ta5_flare) + ta5_r * math.sin(ang)
        lk = ta5_r * math.cos(ang)
        x, z = cor.xz(sk, lk)
        cp_ta5.append([r2(x), r2(y_ta5_apex), r2(z), 0.0])
    for k in range(1, 8):
        u = k / 7.0
        sk = ta5_s0 + ta5_flare * (1.0 - u)
        lk = -ta5_r + (ta5_r - 6.0) * smootherstep(u)
        yk = y_ta5_apex + (y_ta5_start - y_ta5_apex) * smoothstep(u)
        x, z = cor.xz(sk, lk)
        cp_ta5.append([r2(x), r2(yk), r2(z), 0.0])

    nodes = [
        {"id": "n_ml_0", "pos": cp_ml_west[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_3705", "pos": cp_ml_west[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_4158", "pos": cp_bridge[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_4640", "pos": cp_ml_east[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_4940", "pos": cp_flyover[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_5200", "pos": cp_ml_kcn[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_in", "pos": cp_apron[0][:3], "kind": "terminal", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_out", "pos": cp_apron[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_ds13_xlhn", "pos": cp_ds13[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_0", "pos": cp_sh_r_urb[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_680", "pos": cp_sh_r_urb[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_3160", "pos": cp_sh_r_ind[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_0", "pos": cp_sh_l_urb[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_680", "pos": cp_sh_l_urb[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_3160", "pos": cp_sh_l_ind[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r780_e", "pos": cp_conn_r780[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r780_w", "pos": cp_conn_r780[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1385_e", "pos": cp_conn_r1385[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1385_w", "pos": cp_conn_r1385[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1605_e", "pos": cp_conn_r1605[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1605_w", "pos": cp_conn_r1605[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r2360_e", "pos": cp_conn_r2360[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r2360_w", "pos": cp_conn_r2360[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r2960_e", "pos": cp_conn_r2960[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r2960_w", "pos": cp_conn_r2960[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_dh_in", "pos": cp_slip_den_hung[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_dh_out", "pos": cp_slip_den_hung[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_hp_in", "pos": cp_slip_hiep_phu[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_hp_out", "pos": cp_slip_hiep_phu[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_tv_in", "pos": cp_slip_tan_van[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_tv_out", "pos": cp_slip_tan_van[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_thong_nhat", "pos": cp_tn[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_thong_nhat_end", "pos": cp_tn[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_den_hung_in", "pos": cp_den_hung[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_den_hung_out", "pos": cp_den_hung[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_duong_tn", "pos": cp_duong_tn[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_loop_in", "pos": cp_duong_tn[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_loop_out", "pos": cp_gara_loop[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_duong_so4", "pos": cp_duong_so4[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_hp_fuel_in", "pos": cp_hp_fuel[0][:3], "kind": "fuel", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_hp_fuel_out", "pos": cp_hp_fuel[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_dt743_tv", "pos": cp_dt743[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_dt743_tv_end", "pos": cp_dt743[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_nd_fuel_in", "pos": cp_nd_fuel[0][:3], "kind": "fuel", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_nd_fuel_out", "pos": cp_nd_fuel[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_icd_port_in", "pos": cp_icd_port[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_icd_port_out", "pos": cp_icd_port[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_vt_se_in", "pos": cp_vt_se[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_vt_se_out", "pos": cp_vt_se[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_vt_nw_in", "pos": cp_vt_nw[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_vt_nw_out", "pos": cp_vt_nw[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_underpass_nw", "pos": cp_underpass[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_underpass_se", "pos": cp_underpass[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bh_fuel_in", "pos": cp_bh_fuel[0][:3], "kind": "fuel", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bh_fuel_rest_join", "pos": cp_bh_fuel[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bh_rest_out", "pos": cp_bh_rest[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_km05_in", "pos": cp_ta5[0][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_km05_out", "pos": cp_ta5[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
    ]

    # IMPORTANT: Keep the 5 connected mainline edges consecutive (indices 0..4) so RoadGraph
    # stitches 0.0 -> 3,705.7 -> 4,158.7 -> 4,640.0 -> 4,940.0 -> 5,200.0 m with 0.000 m seam error!
    edges = [
        {
            "id": "ml_xalo_km04_west",
            "from": "n_ml_0",
            "to": "n_ml_3705",
            "profile": "express_6lane",
            "lanes_fwd": 3,
            "lanes_rev": 3,
            "width_m": 22.6,
            "median_mesh_fence": True,
            "speed_limit_kmh": 60,
            "speed_zones": [
                {"s_start_m": 0.0, "s_end_m": GANTRY_S, "speed_limit_kmh": 60},
                {"s_start_m": GANTRY_S, "s_end_m": 2280.0, "speed_limit_kmh": 80},
                {"s_start_m": 2280.0, "s_end_m": BRIDGE_START_S, "speed_limit_kmh": 60},
            ],
            "bridge": False,
            "is_mainline": True,
            "zone_id": "ga_suoi_tien",
            "s_start_m": 0.0,
            "s_end_m": BRIDGE_START_S,
            "control_points": cp_ml_west,
        },
        {
            "id": "ml_cau_dong_nai",
            "from": "n_ml_3705",
            "to": "n_ml_4158",
            "profile": "express_6lane",
            "lanes_fwd": 3,
            "lanes_rev": 3,
            "width_m": 22.6,
            "outer_jersey": False,
            "median_mesh_fence": False,
            "speed_limit_kmh": 60,
            "bridge": True,
            "is_mainline": True,
            "zone_id": "cau_song_dong_nai",
            "s_start_m": BRIDGE_START_S,
            "s_end_m": BRIDGE_END_S,
            "control_points": cp_bridge,
        },
        {
            "id": "ml_xalo_km05_east",
            "from": "n_ml_4158",
            "to": "n_ml_4640",
            "profile": "express_6lane",
            "lanes_fwd": 3,
            "lanes_rev": 3,
            "width_m": 22.6,
            "outer_jersey": False,
            "median_mesh_fence": True,
            "speed_limit_kmh": 60,
            "bridge": False,
            "is_mainline": True,
            "zone_id": "bien_hoa_eastbank",
            "s_start_m": BRIDGE_END_S,
            "s_end_m": FLYOVER_START_S,
            "control_points": cp_ml_east,
        },
        {
            "id": "ml_cau_vuot_vung_tau",
            "from": "n_ml_4640",
            "to": "n_ml_4940",
            "profile": "express_6lane",
            "lanes_fwd": 3,
            "lanes_rev": 3,
            "width_m": 22.6,
            "outer_jersey": False,
            "median_mesh_fence": False,
            "speed_limit_kmh": 60,
            "bridge": True,
            "is_mainline": True,
            "zone_id": "cau_vuot_vung_tau",
            "s_start_m": FLYOVER_START_S,
            "s_end_m": FLYOVER_END_S,
            "control_points": cp_flyover,
        },
        {
            "id": "ml_ql1a_kcn_bienhoa",
            "from": "n_ml_4940",
            "to": "n_ml_5200",
            "profile": "express_6lane",
            "lanes_fwd": 3,
            "lanes_rev": 3,
            "width_m": 22.6,
            "outer_jersey": False,
            "median_mesh_fence": True,
            "speed_limit_kmh": 60,
            "bridge": False,
            "is_mainline": True,
            "zone_id": "kcn_bien_hoa",
            "s_start_m": FLYOVER_END_S,
            "s_end_m": TOTAL_LENGTH_M,
            "control_points": cp_ml_kcn,
        },
        {
            "id": "bxmd_moi_apron",
            "from": "n_bxmd_apron_in",
            "to": "n_bxmd_apron_out",
            "profile": "plaza_apron",
            "lanes_fwd": 3,
            "lanes_rev": 0,
            "width_m": 24.0,
            "speed_limit_kmh": 20,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "bxmd_moi",
            "s_start_m": 60.0,
            "control_points": cp_apron,
        },
        {
            "id": "duong_so_13_exit",
            "from": "n_bxmd_apron_out",
            "to": "n_jct_ds13_xlhn",
            "profile": "urban_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 15.0,
            "outer_shoulder": "brick",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "bxmd_moi",
            "s_start_m": 156.0,
            "control_points": cp_ds13,
        },
        {
            "id": "song_hanh_right_e",
            "from": "n_sh_r_0",
            "to": "n_sh_r_680",
            "profile": "frontage_2lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 7.4,
            "outer_shoulder": "brick",
            "sidewalk_side": "right",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "ga_suoi_tien",
            "s_start_m": 0.0,
            "control_points": cp_sh_r_urb,
        },
        {
            "id": "song_hanh_right_e_ind",
            "from": "n_sh_r_680",
            "to": "n_sh_r_3160",
            "profile": "frontage_2lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 7.4,
            "outer_shoulder": "gravel",
            "sidewalk_side": "right",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": SHOULDER_SPLIT_S,
            "control_points": cp_sh_r_ind,
        },
        {
            "id": "song_hanh_left_w",
            "from": "n_sh_l_0",
            "to": "n_sh_l_680",
            "profile": "frontage_2lane",
            "lanes_fwd": 0,
            "lanes_rev": 2,
            "width_m": 7.4,
            "outer_shoulder": "brick",
            "sidewalk_side": "left",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "ga_suoi_tien",
            "s_start_m": 0.0,
            "control_points": cp_sh_l_urb,
        },
        {
            "id": "song_hanh_left_w_ind",
            "from": "n_sh_l_680",
            "to": "n_sh_l_3160",
            "profile": "frontage_2lane",
            "lanes_fwd": 0,
            "lanes_rev": 2,
            "width_m": 7.4,
            "outer_shoulder": "gravel",
            "sidewalk_side": "left",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": SHOULDER_SPLIT_S,
            "control_points": cp_sh_l_ind,
        },
        {
            "id": "conn_sh_r_780",
            "from": "n_conn_r780_e",
            "to": "n_conn_r780_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "xa_lo_ha_noi",
            "s_start_m": JCT_2_S,
            "control_points": cp_conn_r780,
        },
        {
            "id": "sr_thong_nhat_w",
            "from": "n_jct_thong_nhat",
            "to": "n_thong_nhat_end",
            "profile": "urban_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 13.0,
            "outer_shoulder": "brick",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "xa_lo_ha_noi",
            "s_start_m": JCT_2_S,
            "control_points": cp_tn,
        },
        {
            "id": "conn_sh_r_1135",
            "from": "n_slip_dh_in",
            "to": "n_slip_dh_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 8.0,
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": 1120.0,
            "control_points": cp_slip_den_hung,
        },
        {
            "id": "plaza_den_hung_e",
            "from": "n_den_hung_in",
            "to": "n_den_hung_out",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 14.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": 1158.0,
            "control_points": cp_den_hung,
        },
        {
            "id": "conn_sh_r_1385",
            "from": "n_conn_r1385_e",
            "to": "n_conn_r1385_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": JCT_3_S,
            "control_points": cp_conn_r1385,
        },
        {
            "id": "sr_duong_thong_nhat_w",
            "from": "n_jct_duong_tn",
            "to": "n_gara_loop_in",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.5,
            "outer_shoulder": "brick",
            "sidewalk_side": "both",
            "speed_limit_kmh": 35,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": JCT_3_S,
            "control_points": cp_duong_tn,
        },
        {
            "id": "sr_gara_binh_an_loop",
            "from": "n_gara_loop_in",
            "to": "n_gara_loop_out",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.5,
            "outer_shoulder": "gravel",
            "sidewalk_side": "none",
            "speed_limit_kmh": 25,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "gara_binh_an",
            "s_start_m": 1405.0,
            "control_points": cp_gara_loop,
        },
        {
            "id": "sr_duong_so_4_w",
            "from": "n_gara_loop_out",
            "to": "n_jct_duong_so4",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.5,
            "outer_shoulder": "brick",
            "sidewalk_side": "both",
            "speed_limit_kmh": 35,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "gara_binh_an",
            "s_start_m": 1585.0,
            "control_points": cp_duong_so4,
        },
        {
            "id": "conn_sh_r_1605",
            "from": "n_conn_r1605_e",
            "to": "n_conn_r1605_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "gara_binh_an",
            "s_start_m": JCT_4_S,
            "control_points": cp_conn_r1605,
        },
        {
            "id": "conn_sh_r_1880",
            "from": "n_slip_hp_in",
            "to": "n_slip_hp_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 8.0,
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_hiep_phu",
            "s_start_m": 1862.0,
            "control_points": cp_slip_hiep_phu,
        },
        {
            "id": "apron_hiep_phu_fuel_e",
            "from": "n_hp_fuel_in",
            "to": "n_hp_fuel_out",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 11.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 20,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_hiep_phu",
            "s_start_m": 1900.0,
            "control_points": cp_hp_fuel,
        },
        {
            "id": "conn_sh_r_2265",
            "from": "n_slip_tv_in",
            "to": "n_slip_tv_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 8.0,
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "nga_ba_tan_van",
            "s_start_m": 2248.0,
            "control_points": cp_slip_tan_van,
        },
        {
            "id": "conn_sh_r_2360",
            "from": "n_conn_r2360_e",
            "to": "n_conn_r2360_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "nga_ba_tan_van",
            "s_start_m": JCT_5_S,
            "control_points": cp_conn_r2360,
        },
        {
            "id": "sr_dt743_tan_van_w",
            "from": "n_jct_dt743_tv",
            "to": "n_dt743_tv_end",
            "profile": "urban_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 13.0,
            "outer_shoulder": "brick",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "nga_ba_tan_van",
            "s_start_m": JCT_5_S,
            "control_points": cp_dt743,
        },
        {
            "id": "apron_nam_dong_fuel_e",
            "from": "n_nd_fuel_in",
            "to": "n_nd_fuel_out",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 11.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 20,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_nam_dong",
            "s_start_m": 2382.0,
            "control_points": cp_nd_fuel,
        },
        {
            "id": "sr_icd_port_loop_e",
            "from": "n_icd_port_in",
            "to": "n_icd_port_out",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 11.0,
            "outer_shoulder": "gravel",
            "sidewalk_side": "none",
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "icd_tan_van",
            "s_start_m": ICD_IN_S,
            "control_points": cp_icd_port,
        },
        {
            "id": "conn_sh_r_2960",
            "from": "n_conn_r2960_e",
            "to": "n_conn_r2960_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "cau_vuot_tan_van",
            "s_start_m": JCT_6_S,
            "control_points": cp_conn_r2960,
        },
        {
            "id": "sr_vungtau_ground_se",
            "from": "n_vt_se_in",
            "to": "n_vt_se_out",
            "profile": "frontage_2lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 8.0,
            "outer_shoulder": "brick",
            "sidewalk_side": "right",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "vong_xoay_vung_tau",
            "s_start_m": 4465.0,
            "control_points": cp_vt_se,
        },
        {
            "id": "sr_vungtau_ground_nw",
            "from": "n_vt_nw_in",
            "to": "n_vt_nw_out",
            "profile": "frontage_2lane",
            "lanes_fwd": 0,
            "lanes_rev": 2,
            "width_m": 8.0,
            "outer_shoulder": "brick",
            "sidewalk_side": "left",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "vong_xoay_vung_tau",
            "s_start_m": 4465.0,
            "control_points": cp_vt_nw,
        },
        {
            "id": "sr_ql51_levanduyet_underpass",
            "from": "n_underpass_nw",
            "to": "n_underpass_se",
            "profile": "side_road",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 13.0,
            "outer_shoulder": "brick",
            "sidewalk_side": "both",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "vong_xoay_vung_tau",
            "s_start_m": JCT_7_VUNG_TAU_S,
            "control_points": cp_underpass,
        },
        {
            "id": "apron_bienhoa_fuel_e",
            "from": "n_bh_fuel_in",
            "to": "n_bh_fuel_rest_join",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 11.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 25,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_bien_hoa",
            "s_start_m": 5014.0,
            "control_points": cp_bh_fuel,
        },
        {
            "id": "apron_bienhoa_rest_e",
            "from": "n_bh_fuel_rest_join",
            "to": "n_bh_rest_out",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 11.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 20,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_dung_bien_hoa",
            "s_start_m": 5102.0,
            "control_points": cp_bh_rest,
        },
        {
            "id": "km05_turnaround_loop",
            "from": "n_turnaround_km05_in",
            "to": "n_turnaround_km05_out",
            "profile": "turnaround_loop",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 11.0,
            "outer_shoulder": "gravel",
            "sidewalk_side": "both",
            "speed_limit_kmh": 25,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_bien_hoa",
            "s_start_m": ta5_s0,
            "control_points": cp_ta5,
        },
    ]

    f_end = cor.sample(TOTAL_LENGTH_M, 0.0)
    connector_out = {
        "node_id": "n_ml_5200",
        "edge_id": "ml_ql1a_kcn_bienhoa",
        "s_m": TOTAL_LENGTH_M,
        "pos": cp_ml_kcn[-1][:3],
        "tangent": [r4(f_end["tx"]), 0.0, r4(f_end["tz"])],
        "yaw_rad": r4(f_end["yaw"]),
        "yaw_deg": r2(math.degrees(f_end["yaw"])),
        "profile": "express_6lane",
        "width_m": 22.6,
    }

    graph = {
        "nodes": nodes,
        "edges": edges,
        "sector_connectors": {"in": None, "out": connector_out},
    }

    gara_pit = cor.sample(GARA_S, GARA_LAT, y_override=y_gara)
    hp_pad = cor.sample(HIEP_PHU_S, HIEP_PHU_LAT, y_override=y_hp)
    nd_pad = cor.sample(NAM_DONG_S, NAM_DONG_LAT, y_override=y_nd)
    bh_fuel_pad = cor.sample(BIEN_HOA_FUEL_S, BIEN_HOA_FUEL_LAT, y_override=BIEN_HOA_FUEL_Y)
    bh_rest_pad = cor.sample(BIEN_HOA_REST_S, BIEN_HOA_REST_LAT, y_override=BIEN_HOA_REST_Y)
    meta = {
        "apron_y": apron_y,
        "apron_lat": apron_lat,
        "apron_spawn": sample_polyline_at_s(cp_apron, 26.0),
        "apron_rest": sample_polyline_at_s(cp_apron, 54.0),
        "gate_sample": sample_polyline_at_s(cp_ds13, 26.0),
        "ds13_cps": cp_ds13,
        "ds13_len": tot_ds13,
        "tn_cps": cp_tn,
        "tn_len": sample_polyline_at_s(cp_tn, 0.0)["total_length_m"],
        "gara_loop_cps": cp_gara_loop,
        "gara_pit": gara_pit,
        "gara_y": y_gara,
        "hp_pad": hp_pad,
        "hp_y": y_hp,
        "dh_y": y_dh,
        "dt743_cps": cp_dt743,
        "dt743_len": sample_polyline_at_s(cp_dt743, 0.0)["total_length_m"],
        "nd_pad": nd_pad,
        "nd_y": y_nd,
        "icd_port_cps": cp_icd_port,
        "icd_port_len": tot_p,
        "port_gate_frame": port_gate_frame,
        "vt_se_cps": cp_vt_se,
        "vt_nw_cps": cp_vt_nw,
        "underpass_cps": cp_underpass,
        "bh_fuel_cps": cp_bh_fuel,
        "bh_rest_cps": cp_bh_rest,
        "bh_fuel_pad": bh_fuel_pad,
        "bh_rest_pad": bh_rest_pad,
        "ta5_cps": cp_ta5,
        "connector_out": connector_out,
        "edges_by_id": {e["id"]: e for e in edges},
    }
    return graph, meta


def build_hero_placements(cor: RealCorridorSampler, dem: DemSampler, meta: dict) -> list[dict]:
    """Place ALL Unique Landmark Heroes (11 Stg1 + 9 Stg2 + 12 Stg3 + 12 Stg4 + 8 Stg5 = 52 hero instances;
    repeated river-bridge & flyover structural modules — parapet spans, piers, abutment wings, xbrace bays —
    are batched in MultiMesh `props` for optimal Draw Calls!)."""
    heroes: list[dict] = []
    ay = meta["apron_y"]
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)

    # =========================================================================
    # STAGE 1 HEROES (11 instances — Preserved 100%)
    # =========================================================================
    bx_x, bx_z = cor.xz(108.0, meta["apron_lat"] + 21.5)
    heroes.append({
        "id": "hero_bxmd_moi_terminal",
        "asset": "hero_bxmd_moi_terminal",
        "asset_type": "hero_bxmd_moi_terminal",
        "glb_path": ASSET_PATHS["hero_bxmd_moi_terminal"],
        "pos": [r2(bx_x), r2(ay), r2(bx_z)],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 54.0,
        "s_m": 108.0,
        "label_vi": "Bến Xe Miền Đông Mới",
        "label_en": "New Mien Dong Bus Terminal",
    })

    gs = meta["gate_sample"]
    heroes.append({
        "id": "hero_bxmd_gate",
        "asset": "hero_bxmd_gate",
        "asset_type": "hero_bxmd_gate",
        "glb_path": ASSET_PATHS["hero_bxmd_gate"],
        "pos": [r2(gs["x"]), r2(gs["y"]), r2(gs["z"])],
        "yaw_rad": r4(gs["yaw"]),
        "yaw_deg": r2(math.degrees(gs["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 182.0,
        "label_vi": "Cổng Bến Xe Miền Đông Mới",
        "label_en": "New Mien Dong Terminal Gate",
    })

    ds_mid = sample_polyline_at_s(meta["ds13_cps"], 136.0)
    bv_x = ds_mid["x"] + ds_mid["rx"] * 34.0
    bv_z = ds_mid["z"] + ds_mid["rz"] * 34.0
    bv_y = r2(ds_mid["y"] * 0.75 + dem.sample(bv_x, bv_z) * 0.25)
    bv_yaw = yaw_facing_dir(-ds_mid["rx"], -ds_mid["rz"])
    heroes.append({
        "id": "hero_bv_ung_buou_cs2",
        "asset": "hero_bv_ung_buou_cs2",
        "asset_type": "hero_bv_ung_buou_cs2",
        "glb_path": ASSET_PATHS["hero_bv_ung_buou_cs2"],
        "pos": [r2(bv_x), bv_y, r2(bv_z)],
        "yaw_rad": r4(bv_yaw),
        "yaw_deg": r2(math.degrees(bv_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 32.0,
        "s_m": 285.0,
        "label_vi": "Bệnh Viện Đa Khoa Cơ Sở 2",
        "label_en": "General Hospital Campus 2",
    })

    sr_f = cor.sample(392.0, 53.5)
    sr_y = r2(sr_f["y"] * 0.75 + dem.sample(sr_f["x"], sr_f["z"]) * 0.25)
    heroes.append({
        "id": "hero_red_showroom_corner",
        "asset": "hero_red_showroom_corner",
        "asset_type": "hero_red_showroom_corner",
        "glb_path": ASSET_PATHS["hero_red_showroom_corner"],
        "pos": [r2(sr_f["x"]), sr_y, r2(sr_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 392.0,
        "label_vi": "Showroom Ô Tô Thủ Đức",
        "label_en": "Thu Duc Auto Showroom",
    })

    st_f = cor.sample(490.0, 37.5)
    heroes.append({
        "id": "hero_metro_suoi_tien",
        "asset": "hero_metro_suoi_tien",
        "asset_type": "hero_metro_suoi_tien",
        "glb_path": ASSET_PATHS["hero_metro_suoi_tien"],
        "pos": [r2(st_f["x"]), r2(st_f["y"]), r2(st_f["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "length_m": 88.0,
        "width_m": 24.04,
        "s_m": 490.0,
        "label_vi": "Ga Metro Bến Xe Suối Tiên",
        "label_en": "Suoi Tien Terminal Metro Station",
    })

    for idx_v, sv, latv, dyaw_deg, scz_v in (
        (1, 356.4, 37.5, 0.0, 1.12),
        (2, 392.2, 37.5, 0.0, 1.12),
        (3, 428.1, 37.5, 0.0, 1.12),
        (4, 549.5, 39.8, -14.0, 1.02),
        (5, 578.8, 52.8, -34.0, 1.02),
    ):
        fv = cor.sample(sv, latv)
        vyaw = wrap_pi(cor.yaw_ml + math.radians(dyaw_deg))
        heroes.append({
            "id": f"hero_metro_viaduct_span_{idx_v:02d}",
            "asset": "hero_metro_viaduct_span",
            "asset_type": "hero_metro_viaduct_span",
            "glb_path": ASSET_PATHS["hero_metro_viaduct_span"],
            "pos": [r2(fv["x"]), r2(fv["y"]), r2(fv["z"])],
            "yaw_rad": r4(vyaw),
            "yaw_deg": r2(math.degrees(vyaw)),
            "scale": [1.0, 1.0, scz_v],
            "s_m": r2(sv),
            "label_vi": f"Cầu Cạn Metro Tuyến 1 #{idx_v}",
            "label_en": f"Metro Line 1 Viaduct Span #{idx_v}",
        })

    gf = cor.sample(GANTRY_S, 0.0)
    heroes.append({
        "id": "hero_gantry_qcvn_km01",
        "asset": "hero_gantry_qcvn_km01",
        "asset_type": "hero_gantry_qcvn_km01",
        "glb_path": ASSET_PATHS["hero_gantry_qcvn_km01"],
        "pos": [r2(gf["x"]), r2(gf["y"]), r2(gf["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "span_width_m": 24.5,
        "s_m": GANTRY_S,
        "sign_text_vi": "XA LO HA NOI - QL1A | 80 / 60 KM/H | DONG NAI",
    })

    # =========================================================================
    # STAGE 2 HEROES (9 instances — Preserved 100%)
    # =========================================================================
    for idx_k, sk, latk in ((1, 1118.0, -68.0), (2, 1320.0, -45.5)):
        fk = cor.sample(sk, latk)
        yk = r2(fk["y"] * 0.75 + dem.sample(fk["x"], fk["z"]) * 0.25)
        heroes.append({
            "id": f"hero_kcn_factory_blue_white_{idx_k:02d}",
            "asset": "hero_kcn_factory_blue_white",
            "asset_type": "hero_kcn_factory_blue_white",
            "glb_path": ASSET_PATHS["hero_kcn_factory_blue_white"],
            "pos": [r2(fk["x"]), yk, r2(fk["z"])],
            "yaw_rad": r4(nw_face_yaw),
            "yaw_deg": r2(math.degrees(nw_face_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "pad_radius_m": 44.0,
            "s_m": r2(sk),
            "label_vi": f"Nhà Máy KCN Bình An #{idx_k}",
            "label_en": f"Binh An Industrial Plant #{idx_k}",
        })

    dh_f = cor.sample(DEN_HUNG_S, 46.0, y_override=meta["dh_y"])
    heroes.append({
        "id": "hero_den_hung_gate",
        "asset": "hero_den_hung_gate",
        "asset_type": "hero_den_hung_gate",
        "glb_path": ASSET_PATHS["hero_den_hung_gate"],
        "pos": [r2(dh_f["x"]), r2(dh_f["y"]), r2(dh_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 38.0,
        "s_m": DEN_HUNG_S,
        "label_vi": "Cổng Đền Tưởng Niệm Các Vua Hùng",
        "label_en": "Hung Kings Memorial Park Gate",
    })

    txba_f = cor.sample(1495.0, 35.5)
    heroes.append({
        "id": "hero_tram_xang_binh_an",
        "asset": "hero_tram_xang_binh_an",
        "asset_type": "hero_tram_xang_binh_an",
        "glb_path": ASSET_PATHS["hero_tram_xang_binh_an"],
        "pos": [r2(txba_f["x"]), r2(txba_f["y"]), r2(txba_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 32.0,
        "s_m": 1495.0,
        "label_vi": "Cửa Hàng Xăng Dầu Bình An",
        "label_en": "Binh An Petrol Station",
    })

    gp = meta["gara_pit"]
    heroes.append({
        "id": "hero_gara_binh_an",
        "asset": "hero_gara_binh_an",
        "asset_type": "hero_gara_binh_an",
        "glb_path": ASSET_PATHS["hero_gara_binh_an"],
        "pos": [r2(gp["x"]), r2(gp["y"]), r2(gp["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 34.0,
        "s_m": GARA_S,
        "label_vi": "Gara Ô Tô Bình An",
        "label_en": "Binh An Coach Repair Garage",
    })

    tk_f = cor.sample(1825.0, -30.5)
    heroes.append({
        "id": "hero_tong_kho_dai_an",
        "asset": "hero_tong_kho_dai_an",
        "asset_type": "hero_tong_kho_dai_an",
        "glb_path": ASSET_PATHS["hero_tong_kho_dai_an"],
        "pos": [r2(tk_f["x"]), r2(tk_f["y"]), r2(tk_f["z"])],
        "yaw_rad": r4(nw_face_yaw),
        "yaw_deg": r2(math.degrees(nw_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 30.0,
        "s_m": 1825.0,
        "label_vi": "Tổng Kho Đại An",
        "label_en": "Dai An Logistics Depot Gate",
    })

    ngk_f = cor.sample(1948.0, -44.5)
    heroes.append({
        "id": "hero_nha_may_ngk_saigon",
        "asset": "hero_nha_may_ngk_saigon",
        "asset_type": "hero_nha_may_ngk_saigon",
        "glb_path": ASSET_PATHS["hero_nha_may_ngk_saigon"],
        "pos": [r2(ngk_f["x"]), r2(ngk_f["y"]), r2(ngk_f["z"])],
        "yaw_rad": r4(nw_face_yaw),
        "yaw_deg": r2(math.degrees(nw_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 48.0,
        "s_m": 1948.0,
        "label_vi": "Nhà Máy Nước Giải Khát Sài Gòn",
        "label_en": "Saigon Beverage Plant",
    })

    hp = meta["hp_pad"]
    heroes.append({
        "id": "hero_tram_xang_hiep_phu",
        "asset": "hero_tram_xang_hiep_phu",
        "asset_type": "hero_tram_xang_hiep_phu",
        "glb_path": ASSET_PATHS["hero_tram_xang_hiep_phu"],
        "pos": [r2(hp["x"]), r2(hp["y"]), r2(hp["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 42.0,
        "s_m": HIEP_PHU_S,
        "label_vi": "Trạm Xăng Dầu Hiệp Phú 2",
        "label_en": "Hiep Phu 2 Fuel Station",
    })

    dn_f = cor.sample(2020.0, 42.5)
    heroes.append({
        "id": "hero_dai_ly_xe_tai_dongnam",
        "asset": "hero_dai_ly_xe_tai_dongnam",
        "asset_type": "hero_dai_ly_xe_tai_dongnam",
        "glb_path": ASSET_PATHS["hero_dai_ly_xe_tai_dongnam"],
        "pos": [r2(dn_f["x"]), r2(dn_f["y"]), r2(dn_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 32.0,
        "s_m": 2020.0,
        "label_vi": "Đại Lý Xe Tải Đông Nam",
        "label_en": "Dong Nam Commercial Truck Dealership",
    })

    # =========================================================================
    # STAGE 3 HEROES (12 instances — Preserved 100%)
    # =========================================================================
    ftvg = cor.sample(TAN_VAN_GANTRY_S, 0.0)
    heroes.append({
        "id": "hero_tan_van_overpass_gantry",
        "asset": "hero_tan_van_overpass_gantry",
        "asset_type": "hero_tan_van_overpass_gantry",
        "glb_path": ASSET_PATHS["hero_tan_van_overpass_gantry"],
        "pos": [r2(ftvg["x"]), r2(ftvg["y"]), r2(ftvg["z"])],
        "yaw_rad": r4(ftvg["yaw"]),
        "yaw_deg": r2(math.degrees(ftvg["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "span_width_m": 25.96,
        "s_m": TAN_VAN_GANTRY_S,
        "sign_text_vi": "QL.1A TP. BIEN HOA - DA LAT | DT.743 / CANG BEN SONG",
    })

    nd = meta["nd_pad"]
    nd_yaw = cor.se_face_yaw(NAM_DONG_S)
    heroes.append({
        "id": "hero_tram_xang_nam_dong",
        "asset": "hero_tram_xang_nam_dong",
        "asset_type": "hero_tram_xang_nam_dong",
        "glb_path": ASSET_PATHS["hero_tram_xang_nam_dong"],
        "pos": [r2(nd["x"]), r2(nd["y"]), r2(nd["z"])],
        "yaw_rad": r4(nd_yaw),
        "yaw_deg": r2(math.degrees(nd_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 42.0,
        "s_m": NAM_DONG_S,
        "label_vi": "Trạm Xăng Dầu Nam Đông",
        "label_en": "Nam Dong Fuel Station",
    })

    pgf = meta["port_gate_frame"]
    heroes.append({
        "id": "hero_port_gate_tan_phuc",
        "asset": "hero_port_gate_tan_phuc",
        "asset_type": "hero_port_gate_tan_phuc",
        "glb_path": ASSET_PATHS["hero_port_gate_tan_phuc"],
        "pos": [r2(pgf["x"]), r2(pgf["y"]), r2(pgf["z"])],
        "yaw_rad": r4(pgf["yaw"]),
        "yaw_deg": r2(math.degrees(pgf["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 34.0,
        "s_m": r2(pgf["s_m"]),
        "label_vi": "Cổng Bãi Container Tân Phúc",
        "label_en": "Tan Phuc Container Depot Gate",
    })

    wh_s, wh_lat = 2620.0, 91.0
    f_wh = cor.sample(wh_s, wh_lat, y_override=port_ground_y(wh_s))
    wh_yaw = cor.se_face_yaw(wh_s)
    heroes.append({
        "id": "hero_port_warehouse_dock",
        "asset": "hero_port_warehouse_dock",
        "asset_type": "hero_port_warehouse_dock",
        "glb_path": ASSET_PATHS["hero_port_warehouse_dock"],
        "pos": [r2(f_wh["x"]), r2(f_wh["y"]), r2(f_wh["z"])],
        "yaw_rad": r4(wh_yaw),
        "yaw_deg": r2(math.degrees(wh_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 44.0,
        "s_m": wh_s,
        "label_vi": "Kho Cảng Hàng Hóa Bến Sông",
        "label_en": "Ben Song Cargo Port Warehouse",
    })

    vl_s, vl_lat = 2780.0, 84.5
    f_vl = cor.sample(vl_s, vl_lat, y_override=port_ground_y(vl_s))
    vl_yaw = cor.se_face_yaw(vl_s)
    heroes.append({
        "id": "hero_tan_van_terracotta_villa",
        "asset": "hero_tan_van_terracotta_villa",
        "asset_type": "hero_tan_van_terracotta_villa",
        "glb_path": ASSET_PATHS["hero_tan_van_terracotta_villa"],
        "pos": [r2(f_vl["x"]), r2(f_vl["y"]), r2(f_vl["z"])],
        "yaw_rad": r4(vl_yaw),
        "yaw_deg": r2(math.degrees(vl_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 30.0,
        "s_m": vl_s,
        "label_vi": "Nhà Điều Hành Mái Ngói Tân Vạn",
        "label_en": "Tan Van Terracotta Waterfront Hall",
    })

    pa_s, pa_lat = 2826.0, 84.5
    f_pa = cor.sample(pa_s, pa_lat, y_override=port_ground_y(pa_s))
    pa_yaw = cor.se_face_yaw(pa_s)
    heroes.append({
        "id": "hero_port_admin_hiproof",
        "asset": "hero_port_admin_hiproof",
        "asset_type": "hero_port_admin_hiproof",
        "glb_path": ASSET_PATHS["hero_port_admin_hiproof"],
        "pos": [r2(f_pa["x"]), r2(f_pa["y"]), r2(f_pa["z"])],
        "yaw_rad": r4(pa_yaw),
        "yaw_deg": r2(math.degrees(pa_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 28.0,
        "s_m": pa_s,
        "label_vi": "Văn Phòng Cảng Bến Sông",
        "label_en": "Ben Song Port Administration Office",
    })

    for idx_c, sc_j, lat_j, ang_j in (
        (1, 2652.0, 121.0, 14.0),
        (2, 2708.0, 121.0, -18.0),
        (3, 2766.0, 121.0, 22.0),
        (4, 2838.0, 121.0, -12.0),
    ):
        fc = cor.sample(sc_j, lat_j, y_override=2.55)
        cyaw = wrap_pi(cor.nw_face_yaw(sc_j) + math.radians(ang_j))
        heroes.append({
            "id": f"hero_port_jib_crane_pair_{idx_c:02d}",
            "asset": "hero_port_jib_crane_pair",
            "asset_type": "hero_port_jib_crane_pair",
            "glb_path": ASSET_PATHS["hero_port_jib_crane_pair"],
            "pos": [r2(fc["x"]), r2(fc["y"]), r2(fc["z"])],
            "yaw_rad": r4(cyaw),
            "yaw_deg": r2(math.degrees(cyaw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": sc_j,
            "label_vi": f"Cẩu Bến Cảng Bến Sông #{idx_c}",
            "label_en": f"Ben Song Port Jib Crane #{idx_c}",
        })

    for idx_b, sb_r, lat_b, ang_b in (
        (1, 2682.0, 152.0, 4.0),
        (2, 2806.0, 152.0, -6.0),
    ):
        fb = cor.sample(sb_r, lat_b, y_override=WATER_Y_M)
        byaw = wrap_pi(cor.se_face_yaw(sb_r) + math.radians(ang_b))
        heroes.append({
            "id": f"hero_river_barge_cargo_{idx_b:02d}",
            "asset": "hero_river_barge_cargo",
            "asset_type": "hero_river_barge_cargo",
            "glb_path": ASSET_PATHS["hero_river_barge_cargo"],
            "pos": [r2(fb["x"]), r2(WATER_Y_M), r2(fb["z"])],
            "yaw_rad": r4(byaw),
            "yaw_deg": r2(math.degrees(byaw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": sb_r,
            "label_vi": f"Sà Lan Container Sông Đồng Nai #{idx_b}",
            "label_en": f"Dong Nai River Container Barge #{idx_b}",
        })

    # =========================================================================
    # STAGE 4 UNIQUE LANDMARK HEROES (12 instances across 7 landmark GLBs;
    # 30 parapet spans + 7 bridge piers + 4 abutment wings batched in `props`!)
    # =========================================================================
    bridge_yaw = cor.yaw_ene

    # 24. hero_bridge_entry_gantry (Stop 31 @ s = 3,640 m, lat = 0.0, +Z signs facing oncoming NB drivers!)
    fbeg = cor.sample(BRIDGE_GANTRY_S, 0.0)
    heroes.append({
        "id": "hero_bridge_entry_gantry",
        "asset": "hero_bridge_entry_gantry",
        "asset_type": "hero_bridge_entry_gantry",
        "glb_path": ASSET_PATHS["hero_bridge_entry_gantry"],
        "pos": [r2(fbeg["x"]), r2(fbeg["y"]), r2(fbeg["z"])],
        "yaw_rad": r4(fbeg["yaw"]),
        "yaw_deg": r2(math.degrees(fbeg["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "span_width_m": 26.64,
        "s_m": BRIDGE_GANTRY_S,
        "sign_text_vi": "QL.1A CAU DONG NAI 453m | TP. BIEN HOA - NGA TU VUNG TAU 1.0 KM",
    })

    # 25. hero_westbank_twin_towers (Prominent NW Belt 2-3 @ s = 3,505 m, lat = -88.0 m!)
    ftw = cor.sample(3505.0, -88.0)
    y_tw = max(4.2, dem.sample(ftw["x"], ftw["z"]) - 0.15)
    tw_yaw = cor.nw_face_yaw(3505.0)
    heroes.append({
        "id": "hero_westbank_twin_towers",
        "asset": "hero_westbank_twin_towers",
        "asset_type": "hero_westbank_twin_towers",
        "glb_path": ASSET_PATHS["hero_westbank_twin_towers"],
        "pos": [r2(ftw["x"]), r2(y_tw), r2(ftw["z"])],
        "yaw_rad": r4(tw_yaw),
        "yaw_deg": r2(math.degrees(tw_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 26.0,
        "s_m": 3505.0,
        "label_vi": "Cụm Cao Ốc Ven Sông Bờ Tây",
        "label_en": "West-Bank Riverside Twin Towers",
    })

    # 26. hero_rtg_gantry_crane_orange (2x iconic orange RTG cranes straddling SE West-Bank container yard!)
    for idx_r, sr_rtg, lat_rtg in ((1, 3574.0, 62.0), (2, 3628.0, 62.0)):
        frtg = cor.sample(sr_rtg, lat_rtg)
        rtg_yaw = cor.se_face_yaw(sr_rtg)
        bw_r, bd_r = FOOTPRINTS_XZ["hero_rtg_gantry_crane_orange"]
        y_rtg_min = min(dem.sample(px, pz) for px, pz in obb_corners_xz(frtg["x"], frtg["z"], bw_r, bd_r, rtg_yaw))
        y_rtg = max(3.75, min(dem.sample(frtg["x"], frtg["z"]), y_rtg_min) - 0.12)
        heroes.append({
            "id": f"hero_rtg_gantry_crane_orange_{idx_r:02d}",
            "asset": "hero_rtg_gantry_crane_orange",
            "asset_type": "hero_rtg_gantry_crane_orange",
            "glb_path": ASSET_PATHS["hero_rtg_gantry_crane_orange"],
            "pos": [r2(frtg["x"]), r2(y_rtg), r2(frtg["z"])],
            "yaw_rad": r4(rtg_yaw),
            "yaw_deg": r2(math.degrees(rtg_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "pad_radius_m": 16.0,
            "s_m": sr_rtg,
            "label_vi": f"Cẩu RTG Cảng Bờ Tây #{idx_r}",
            "label_en": f"West-Bank Port RTG Crane #{idx_r}",
        })

    # 27. hero_port_jib_crane_yellow (3x slewing yellow river-port lattice jib cranes on West & East wharves!)
    #     Local +Z carries the angled boom: point booms over the Dong Nai River water!
    for idx_j, sj, latj, jyaw in (
        (1, 3672.0, 86.0, wrap_pi(bridge_yaw + math.pi + math.radians(14.0))),  # West Bank SE wharf -> +fwd river
        (2, 4188.0, 68.0, wrap_pi(bridge_yaw + math.radians(-16.0))),            # East Bank SE wharf -> -fwd river
        (3, 4194.0, 118.0, wrap_pi(bridge_yaw + math.radians(18.0))),            # East Bank SE deep wharf -> -fwd river
    ):
        fj = cor.sample(sj, latj)
        bw_j, bd_j = FOOTPRINTS_XZ["hero_port_jib_crane_yellow"]
        y_j_min = min(dem.sample(px, pz) for px, pz in obb_corners_xz(fj["x"], fj["z"], bw_j, bd_j, jyaw))
        yj = max(3.65, min(dem.sample(fj["x"], fj["z"]), y_j_min) - 0.10)
        heroes.append({
            "id": f"hero_port_jib_crane_yellow_{idx_j:02d}",
            "asset": "hero_port_jib_crane_yellow",
            "asset_type": "hero_port_jib_crane_yellow",
            "glb_path": ASSET_PATHS["hero_port_jib_crane_yellow"],
            "pos": [r2(fj["x"]), r2(yj), r2(fj["z"])],
            "yaw_rad": r4(jyaw),
            "yaw_deg": r2(math.degrees(jyaw)),
            "scale": [1.0, 1.0, 1.0],
            "pad_radius_m": 14.0,
            "s_m": sj,
            "label_vi": f"Cẩu Cần Trục Bờ Sông Đồng Nai #{idx_j}",
            "label_en": f"Dong Nai Riverfront Jib Crane #{idx_j}",
        })

    # 28. hero_river_crane_barge (2x floating crane pontoon barges @ y=1.80 m downstream SE & upstream NW!)
    for idx_cb, scb, latcb, ang_cb in (
        (1, 3862.0, 96.0, 82.0),     # Downstream SE clearly visible from right bridge lane!
        (2, 3992.0, -108.0, -98.0),  # Upstream NW clearly visible from left bridge lane!
    ):
        fcb = cor.sample(scb, latcb, y_override=WATER_Y_M)
        cbyaw = wrap_pi(bridge_yaw + math.radians(ang_cb))
        heroes.append({
            "id": f"hero_river_crane_barge_{idx_cb:02d}",
            "asset": "hero_river_crane_barge",
            "asset_type": "hero_river_crane_barge",
            "glb_path": ASSET_PATHS["hero_river_crane_barge"],
            "pos": [r2(fcb["x"]), r2(WATER_Y_M), r2(fcb["z"])],
            "yaw_rad": r4(cbyaw),
            "yaw_deg": r2(math.degrees(cbyaw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": scb,
            "label_vi": f"Sà Lan Cẩu Sông Đồng Nai #{idx_cb}",
            "label_en": f"Dong Nai River Crane Barge #{idx_cb}",
        })

    # 29. hero_river_tug_barge (2x self-propelled sand/cargo barges @ y=1.80 m upstream NW & downstream SE!)
    for idx_tb, stb, lattb, ang_tb in (
        (1, 3838.0, -88.0, -84.0),   # Upstream NW steaming toward bridge span!
        (2, 4042.0, 114.0, 96.0),    # Downstream SE passing East-Bank port cranes!
    ):
        ftb = cor.sample(stb, lattb, y_override=WATER_Y_M)
        tbyaw = wrap_pi(bridge_yaw + math.radians(ang_tb))
        heroes.append({
            "id": f"hero_river_tug_barge_{idx_tb:02d}",
            "asset": "hero_river_tug_barge",
            "asset_type": "hero_river_tug_barge",
            "glb_path": ASSET_PATHS["hero_river_tug_barge"],
            "pos": [r2(ftb["x"]), r2(WATER_Y_M), r2(ftb["z"])],
            "yaw_rad": r4(tbyaw),
            "yaw_deg": r2(math.degrees(tbyaw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": stb,
            "label_vi": f"Sà Lan Chở Cát Sông Đồng Nai #{idx_tb}",
            "label_en": f"Dong Nai Self-Propelled Cargo Barge #{idx_tb}",
        })

    # 30. hero_eastbank_port_colonnade (Stop 35 NW 2F colonnaded port building overlooking East Bank!)
    fcol = cor.sample(4206.0, -64.0)
    y_col = max(3.75, dem.sample(fcol["x"], fcol["z"]) - 0.12)
    col_yaw = cor.nw_face_yaw(4206.0)
    heroes.append({
        "id": "hero_eastbank_port_colonnade",
        "asset": "hero_eastbank_port_colonnade",
        "asset_type": "hero_eastbank_port_colonnade",
        "glb_path": ASSET_PATHS["hero_eastbank_port_colonnade"],
        "pos": [r2(fcol["x"]), r2(y_col), r2(fcol["z"])],
        "yaw_rad": r4(col_yaw),
        "yaw_deg": r2(math.degrees(col_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 4206.0,
        "label_vi": "Nhà Điều Hành Cảng Hàng Hóa Bờ Đông",
        "label_en": "East-Bank Cargo Port Colonnade",
    })

    # =========================================================================
    # STAGE 5 UNIQUE LANDMARK HEROES (8 instances across 8 landmark GLBs;
    # 7 flyover piers + 18 flyover xbrace bays + 20 parapet spans batched in `props`!)
    # =========================================================================
    # 31. hero_vungtau_qcvn_gantry (Stop 40 @ s = 4,565 m, lat = 0.0, +Z signs facing oncoming NB drivers!)
    fvtg = cor.sample(VUNG_TAU_GANTRY_S, 0.0)
    heroes.append({
        "id": "hero_vungtau_qcvn_gantry",
        "asset": "hero_vungtau_qcvn_gantry",
        "asset_type": "hero_vungtau_qcvn_gantry",
        "glb_path": ASSET_PATHS["hero_vungtau_qcvn_gantry"],
        "pos": [r2(fvtg["x"]), r2(fvtg["y"]), r2(fvtg["z"])],
        "yaw_rad": r4(fvtg["yaw"]),
        "yaw_deg": r2(math.degrees(fvtg["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "span_width_m": 26.60,
        "s_m": VUNG_TAU_GANTRY_S,
        "sign_text_vi": "QL.1A CAU VUOT NGA TU VUNG TAU | DAU GIAY - DA LAT / TP. BIEN HOA / QL.51",
    })

    # 32. hero_vungtau_roundabout_park (Stop 43-44 SE @ s = 4,845 m, lat = +42.0 m, ground Y = 6.20 m!)
    frbp = cor.sample(4845.0, 42.0, y_override=VUNG_TAU_GROUND_Y)
    heroes.append({
        "id": "hero_vungtau_roundabout_park",
        "asset": "hero_vungtau_roundabout_park",
        "asset_type": "hero_vungtau_roundabout_park",
        "glb_path": ASSET_PATHS["hero_vungtau_roundabout_park"],
        "pos": [r2(frbp["x"]), r2(VUNG_TAU_GROUND_Y), r2(frbp["z"])],
        "yaw_rad": r4(frbp["yaw"]),
        "yaw_deg": r2(math.degrees(frbp["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 19.0,
        "s_m": 4845.0,
        "label_vi": "Vòng Xoay Công Viên Xanh Ngã Tư Vũng Tàu",
        "label_en": "Vung Tau Junction Civic Fountain Park",
    })

    # 33. hero_vungtau_office_tower_nw (Stop 43 NW @ s = 4,838 m, lat = -50.0 m, ground Y = 6.20 m!)
    fvot = cor.sample(4838.0, -50.0, y_override=VUNG_TAU_GROUND_Y)
    vot_yaw = cor.nw_face_yaw(4838.0)
    heroes.append({
        "id": "hero_vungtau_office_tower_nw",
        "asset": "hero_vungtau_office_tower_nw",
        "asset_type": "hero_vungtau_office_tower_nw",
        "glb_path": ASSET_PATHS["hero_vungtau_office_tower_nw"],
        "pos": [r2(fvot["x"]), r2(VUNG_TAU_GROUND_Y), r2(fvot["z"])],
        "yaw_rad": r4(vot_yaw),
        "yaw_deg": r2(math.degrees(vot_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 4838.0,
        "label_vi": "Cao Ốc Văn Phòng Vũng Tàu",
        "label_en": "Vung Tau Commercial Office Tower",
    })

    # 34. hero_bienhoa_plaza_wing (Stop 45 SE @ s = 4,895 m, lat = +66.0 m, facing NW toward QL.1A!)
    fbpw = cor.sample(4895.0, 66.0, y_override=6.30)
    bpw_yaw = cor.se_face_yaw(4895.0)
    heroes.append({
        "id": "hero_bienhoa_plaza_wing",
        "asset": "hero_bienhoa_plaza_wing",
        "asset_type": "hero_bienhoa_plaza_wing",
        "glb_path": ASSET_PATHS["hero_bienhoa_plaza_wing"],
        "pos": [r2(fbpw["x"]), r2(6.30), r2(fbpw["z"])],
        "yaw_rad": r4(bpw_yaw),
        "yaw_deg": r2(math.degrees(bpw_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 28.0,
        "s_m": 4895.0,
        "label_vi": "Siêu Thị & Khu Vui Chơi Đồng Nai",
        "label_en": "Dong Nai Commercial Plaza Wing",
    })

    # 35. hero_bienhoa_wave_glass_tower (Stop 45 SE @ s = 4,948 m, lat = +62.0 m, iconic curved wave roofline!)
    fbwt = cor.sample(4948.0, 62.0, y_override=6.50)
    bwt_yaw = cor.se_face_yaw(4948.0)
    heroes.append({
        "id": "hero_bienhoa_wave_glass_tower",
        "asset": "hero_bienhoa_wave_glass_tower",
        "asset_type": "hero_bienhoa_wave_glass_tower",
        "glb_path": ASSET_PATHS["hero_bienhoa_wave_glass_tower"],
        "pos": [r2(fbwt["x"]), r2(6.50), r2(fbwt["z"])],
        "yaw_rad": r4(bwt_yaw),
        "yaw_deg": r2(math.degrees(bwt_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 24.0,
        "s_m": 4948.0,
        "label_vi": "Trung Tâm Thương Mại Đồng Nai",
        "label_en": "Dong Nai Wave Glass Commercial Tower",
    })

    # 36. hero_tram_xang_bienhoa_dong (Stop 45 SE LIVE FuelPad @ s = 5,066 m, apron lat = +25.0 m!
    #     Local -Z is the front highway-facing drive-through bay (Z in [-7.5..-1.5], center Z = -4.5 m),
    #     and local +Z is the rear cashier office (Z = +6.5 m). Using yaw = nw_face_yaw (+Z -> +right SE)
    #     with origin at lat = +29.5 m places the clear drive-through bay EXACTLY at lat = +25.0 m!)
    fbhf = cor.sample(BIEN_HOA_FUEL_S, BIEN_HOA_FUEL_LAT + 4.5, y_override=BIEN_HOA_FUEL_Y)
    bhf_yaw = cor.nw_face_yaw(BIEN_HOA_FUEL_S)
    heroes.append({
        "id": "hero_tram_xang_bienhoa_dong",
        "asset": "hero_tram_xang_bienhoa_dong",
        "asset_type": "hero_tram_xang_bienhoa_dong",
        "glb_path": ASSET_PATHS["hero_tram_xang_bienhoa_dong"],
        "pos": [r2(fbhf["x"]), r2(BIEN_HOA_FUEL_Y), r2(fbhf["z"])],
        "yaw_rad": r4(bhf_yaw),
        "yaw_deg": r2(math.degrees(bhf_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 20.0,
        "s_m": BIEN_HOA_FUEL_S,
        "label_vi": "Trạm Xăng Dầu Đồng Nai Đông",
        "label_en": "Dong Nai East Fuel Station",
    })

    # 37. hero_tram_dung_bienhoa (Stop 46 SE LIVE RestBay +6h @ s = 5,126 m, apron lat = +26.0 m!
    #     Local -Z is the front shaded coach canopy bay (Z in [-7.5..-1.0], center Z = -4.25 m),
    #     and local +Z is the rear terracotta pavilion lounge (Z = +4.7 m). Using yaw = nw_face_yaw
    #     with origin at lat = +30.25 m aligns the clear shaded bay EXACTLY over lat = +26.0 m!)
    fbhr = cor.sample(BIEN_HOA_REST_S, BIEN_HOA_REST_LAT + 4.25, y_override=BIEN_HOA_REST_Y)
    bhr_yaw = cor.nw_face_yaw(BIEN_HOA_REST_S)
    heroes.append({
        "id": "hero_tram_dung_bienhoa",
        "asset": "hero_tram_dung_bienhoa",
        "asset_type": "hero_tram_dung_bienhoa",
        "glb_path": ASSET_PATHS["hero_tram_dung_bienhoa"],
        "pos": [r2(fbhr["x"]), r2(BIEN_HOA_REST_Y), r2(fbhr["z"])],
        "yaw_rad": r4(bhr_yaw),
        "yaw_deg": r2(math.degrees(bhr_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 22.0,
        "s_m": BIEN_HOA_REST_S,
        "label_vi": "Trạm Dừng Nghỉ Xe Khách Biên Hòa",
        "label_en": "Bien Hoa Coach Rest Stop",
    })

    # 38. hero_kcn_bienhoa_gateway (Stop 46 NW @ s = 5,115 m, lat = -36.0 m facing QL.1A!)
    fkcn = cor.sample(5115.0, -36.0)
    kcn_yaw = cor.nw_face_yaw(5115.0)
    heroes.append({
        "id": "hero_kcn_bienhoa_gateway",
        "asset": "hero_kcn_bienhoa_gateway",
        "asset_type": "hero_kcn_bienhoa_gateway",
        "glb_path": ASSET_PATHS["hero_kcn_bienhoa_gateway"],
        "pos": [r2(fkcn["x"]), r2(fkcn["y"]), r2(fkcn["z"])],
        "yaw_rad": r4(kcn_yaw),
        "yaw_deg": r2(math.degrees(kcn_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 16.0,
        "s_m": 5115.0,
        "label_vi": "Cổng Khu Công Nghiệp Biên Hòa",
        "label_en": "Bien Hoa Industrial Park Gateway",
    })

    return heroes


def build_buildings(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    heroes: list[dict],
    meta: dict,
    rng: random.Random,
    rng_km03: random.Random,
    rng_km04: random.Random,
    rng_km05: random.Random,
) -> tuple[list[dict], list[tuple[float, float, float, float, float]]]:
    """Place ALL terrestrial building GLBs across 3 Belts (Km 0.00-5.20) with ZERO city_blocks & ZERO overlaps."""
    placed: list[dict] = []
    obbs: list[tuple[float, float, float, float, float]] = []
    first_path_emitted: set[str] = set()

    # Seed OBB exclusion list with EVERY landmark hero
    for h in heroes:
        atype = h["asset"]
        if atype in (
            "hero_gantry_qcvn_km01",
            "hero_tan_van_overpass_gantry",
            "hero_bridge_entry_gantry",
            "hero_vungtau_qcvn_gantry",
        ):
            continue
        if atype == "hero_metro_viaduct_span":
            obbs.append((h["pos"][0], h["pos"][2], 12.0, 36.0, float(h["yaw_rad"])))
            continue
        obbs.append(hero_world_obb(h, extra_pad=4.0))

    bx_cx, bx_cz = cor.xz(108.0, 108.0)
    bxmd_compound_obb = (bx_cx, bx_cz, 62.0, 138.0, cor.yaw_ml)

    tint_idx = 0
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)

    def try_place(
        cx: float,
        cz: float,
        y_ref: float,
        yaw_rad: float,
        asset: str,
        s_m: float,
        belt: int,
        sc_xz: float = 1.0,
        sc_y: float = 1.0,
        min_road_clear: float = 2.6,
        pad_obb: float = 0.8,
        is_skyline: bool = False,
        y_exact: float | None = None,
    ) -> bool:
        nonlocal tint_idx
        bw, bd = FOOTPRINTS_XZ[asset]
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = wrap_pi(yaw_rad)

        c0, _ = edge_idx.min_clearance(cx, cz)
        if c0 < min_road_clear + 1.5:
            return False
        for px, pz in obb_corners_xz(cx, cz, ew, ed, yw):
            cp, _ = edge_idx.min_clearance(px, pz)
            if cp < min_road_clear:
                return False

        cand = (cx, cz, ew, ed, yw)
        if obb_overlap_sat(cand, bxmd_compound_obb, pad=pad_obb):
            return False
        for prev in obbs:
            if obb_overlap_sat(cand, prev, pad=pad_obb):
                return False

        if y_exact is not None:
            yg = y_exact
        else:
            y_dem = dem.sample(cx, cz)
            if s_m > STAGE3_END_S:
                # Stage 4 hillside & riverbank grounding: anchor to lowest footprint corner so ZERO corners float!
                y_corner_min = min(dem.sample(px, pz) for px, pz in obb_corners_xz(cx, cz, ew, ed, yw))
                y_low = min(y_dem, y_corner_min)
                if is_skyline or belt == 3:
                    yg = max(WATER_Y_M + 0.55, y_low - 0.28)
                elif belt == 2:
                    yg = max(WATER_Y_M + 0.55, y_low - 0.22)
                else:
                    t_sh = smoothstep(clamp((c0 - 3.4) / 18.0, 0.0, 1.0))
                    y_blend = y_ref * (1.0 - t_sh) + y_low * t_sh
                    yg = max(WATER_Y_M + 0.55, min(y_blend, y_low) - 0.18)
            elif s_m > STAGE2_END_S:
                if is_skyline or belt == 3:
                    yg = max(WATER_Y_M + 0.45, y_dem - 0.35)
                elif belt == 2:
                    yg = max(WATER_Y_M + 0.45, min(y_ref, y_dem) - 0.25 if abs(y_ref - y_dem) > 2.2 else y_dem - 0.22)
                else:
                    t_sh = smoothstep(clamp((c0 - 3.4) / 18.0, 0.0, 1.0))
                    yg = (y_ref * (1.0 - t_sh) + y_dem * t_sh) - 0.22
                    yg = max(WATER_Y_M + 0.45, yg)
            else:
                if is_skyline or belt == 3:
                    yg = max(WATER_Y_M + 0.45, y_ref * 0.40 + y_dem * 0.60 - 0.25)
                else:
                    yg = y_ref * 0.80 + y_dem * 0.20 - 0.14
                    if abs(yg - y_ref) > 1.6:
                        yg = y_ref - 0.14
                    yg = max(WATER_Y_M + 0.4, yg)

        tint = ST_TINTS[tint_idx % len(ST_TINTS)]
        tint_idx += 1
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(cx), r2(yg), r2(cz)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [r2(sc_xz), r2(sc_y), r2(sc_xz)],
            "tint_rgb": [r2(tint[0]), r2(tint[1]), r2(tint[2])],
            "s_m": r2(s_m),
            "belt": belt,
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        if is_skyline or belt == 3:
            item["is_skyline"] = True
        placed.append(item)
        obbs.append(cand)
        return True

    # =========================================================================
    # PART 1: STAGE 1 BELT 1 (Km 0.00 - Km 1.05 — Preserved 100%)
    # =========================================================================
    for s_cc, lat_cc in ((195.0, -29.5), (345.0, -29.8), (520.0, -29.5), (655.0, -29.5), (754.0, -30.5), (806.0, -30.5)):
        f = cor.sample(s_cc, lat_cc)
        try_place(
            f["x"], f["z"], f["y"], nw_face_yaw, "kit_vn_corner_cafe", s_cc, belt=1,
            sc_xz=round(rng.uniform(0.96, 1.04), 2), sc_y=round(rng.uniform(0.96, 1.05), 2),
            min_road_clear=2.6, pad_obb=1.2,
        )

    th_cycle = (
        "kit_vn_townhouse_a",
        "kit_vn_townhouse_b",
        "kit_vn_townhouse_c",
        "kit_vn_townhouse_b",
        "kit_vn_townhouse_a",
        "kit_vn_townhouse_c",
    )
    s_cur = 36.0
    th_i = 0
    while s_cur <= 828.0:
        if abs(s_cur - JCT_2_S) < 28.0:
            s_cur += 14.0
            continue
        asset = th_cycle[th_i % len(th_cycle)]
        lat_v = -rng.uniform(28.0, 31.8)
        yaw_j = nw_face_yaw + math.radians(rng.uniform(-2.2, 2.2))
        sc_xz = round(rng.uniform(0.95, 1.08), 2)
        sc_y = round(rng.uniform(0.92, 1.12), 2)
        f = cor.sample(s_cur, lat_v)
        if try_place(f["x"], f["z"], f["y"], yaw_j, asset, s_cur, belt=1, sc_xz=sc_xz, sc_y=sc_y, min_road_clear=2.6, pad_obb=0.9):
            th_i += 1
            s_cur += rng.uniform(14.5, 18.5) if (th_i % 4 == 0) else rng.uniform(9.8, 12.6)
        else:
            s_cur += 7.5

    tn_cps = meta["tn_cps"]
    for side_tn in (-1, 1):
        for idx_t, d_t in enumerate((38.0, 52.0, 68.0, 84.0, 100.0)):
            smp = sample_polyline_at_s(tn_cps, d_t)
            asset = "kit_vn_corner_cafe" if idx_t == 0 else th_cycle[(idx_t + (side_tn + 1)) % len(th_cycle)]
            lat_off = side_tn * (16.2 if asset == "kit_vn_corner_cafe" else rng.uniform(14.6, 16.4))
            px = smp["x"] + smp["rx"] * lat_off
            pz = smp["z"] + smp["rz"] * lat_off
            face_v = (-smp["rx"], -smp["rz"]) if side_tn > 0 else (smp["rx"], smp["rz"])
            try_place(
                px, pz, smp["y"], yaw_facing_dir(face_v[0], face_v[1]),
                asset, JCT_2_S, belt=1,
                sc_xz=round(rng.uniform(0.95, 1.05), 2), sc_y=round(rng.uniform(0.94, 1.08), 2),
                min_road_clear=2.6, pad_obb=1.0,
            )

    for s_sd in (645.0, 735.0):
        f = cor.sample(s_sd, 32.5)
        try_place(f["x"], f["z"], f["y"], se_face_yaw, "kit_vn_shop_steel_depot", s_sd, belt=1, min_road_clear=2.8, pad_obb=1.5)

    se_spots_km01 = [
        (55.0, 30.5, "kit_vn_townhouse_b"),
        (72.0, 30.0, "kit_vn_townhouse_c"),
        (92.0, 31.0, "kit_vn_townhouse_a"),
        (115.0, 30.5, "kit_vn_corner_cafe"),
        (140.0, 31.0, "kit_vn_townhouse_b"),
        (165.0, 30.0, "kit_vn_townhouse_c"),
        (205.0, 31.0, "kit_vn_townhouse_a"),
        (230.0, 30.5, "kit_vn_townhouse_c"),
        (260.0, 31.0, "kit_vn_corner_cafe"),
        (588.0, 30.5, "kit_vn_corner_cafe"),
        (612.0, 30.0, "kit_vn_townhouse_c"),
        (676.0, 30.0, "kit_vn_townhouse_a"),
        (696.0, 30.5, "kit_vn_townhouse_c"),
        (764.0, 30.5, "kit_vn_corner_cafe"),
        (806.0, 30.5, "kit_vn_townhouse_c"),
    ]
    for s_se, lat_se, asset_se in se_spots_km01:
        f = cor.sample(s_se, lat_se)
        try_place(
            f["x"], f["z"], f["y"], se_face_yaw + math.radians(rng.uniform(-1.8, 1.8)),
            asset_se, s_se, belt=1,
            sc_xz=round(rng.uniform(0.96, 1.05), 2), sc_y=round(rng.uniform(0.95, 1.08), 2),
            min_road_clear=2.6, pad_obb=1.1,
        )

    for d_d13, atype_d13 in ((112.0, "kit_vn_townhouse_c"), (134.0, "kit_vn_townhouse_a"), (156.0, "kit_vn_townhouse_b")):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_d13)
        px = smp["x"] - smp["rx"] * 18.0
        pz = smp["z"] - smp["rz"] * 18.0
        try_place(px, pz, smp["y"], yaw_facing_dir(smp["rx"], smp["rz"]), atype_d13, 270.0, belt=1, sc_xz=0.98, sc_y=0.96, min_road_clear=2.8, pad_obb=1.2)

    for s_yd, lat_yd, yaw_yd in (
        (868.0, 36.5, se_face_yaw),
        (952.0, 36.5, se_face_yaw),
        (878.0, -36.5, nw_face_yaw),
        (962.0, -36.5, nw_face_yaw),
    ):
        f = cor.sample(s_yd, lat_yd)
        ok = try_place(f["x"], f["z"], f["y"], yaw_yd, "kit_vn_machinery_yard", s_yd, belt=1, min_road_clear=3.0, pad_obb=1.6)
        assert ok, f"Failed placing Stage 1 kit_vn_machinery_yard at s={s_yd}, lat={lat_yd}"

    for s_sub, lat_sub, yaw_sub, atype_sub in (
        (838.0, 31.5, se_face_yaw, "kit_vn_townhouse_c"),
        (910.0, 32.0, se_face_yaw, "kit_vn_shophouse_1f_tin"),
        (992.0, 32.5, se_face_yaw, "kit_vn_house_2f_thai_roof"),
        (1030.0, 32.0, se_face_yaw, "kit_vn_shophouse_1f_tin"),
        (842.0, -31.5, nw_face_yaw, "kit_vn_townhouse_c"),
        (920.0, -32.0, nw_face_yaw, "kit_vn_shophouse_1f_tin"),
        (998.0, -32.5, nw_face_yaw, "kit_vn_house_2f_thai_roof"),
        (1038.0, -32.0, nw_face_yaw, "kit_vn_corner_house_concrete"),
    ):
        f = cor.sample(s_sub, lat_sub)
        try_place(f["x"], f["z"], f["y"], yaw_sub, atype_sub, s_sub, belt=1, min_road_clear=2.8, pad_obb=1.4)

    # =========================================================================
    # PART 2: STAGE 2 BELT 1 (Stops 7..16, s = 1,060..2,090 m — Preserved 100%)
    # =========================================================================
    stage2_belt1_nw: list[tuple[float, float, str]] = [
        (1096.0, -35.0, "kit_vn_truck_showroom_lot"),
        (1134.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (1158.0, -31.0, "kit_vn_corner_house_concrete"),
        (1194.0, -33.5, "kit_vn_crimson_metal_hall"),
        (1242.0, -37.5, "kit_vn_kcn_warehouse_twin"),
        (1278.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (1360.0, -32.0, "kit_vn_hydraulic_shop_yellow"),
        (1408.0, -30.5, "kit_vn_corner_house_concrete"),
        (1426.0, -30.5, "kit_vn_shophouse_1f_tin"),
        (1448.0, -32.5, "kit_vn_crimson_metal_hall"),
        (1474.0, -31.0, "kit_vn_house_2f_thai_roof"),
        (1490.0, -31.0, "kit_vn_house_3f_shutter"),
        (1552.0, -30.8, "kit_vn_shophouse_1f_tin"),
        (1572.0, -31.0, "kit_vn_house_2f_thai_roof"),
        (1632.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (1652.0, -31.0, "kit_vn_house_3f_shutter"),
        (1674.0, -31.0, "kit_vn_house_2f_thai_roof"),
        (1714.0, -36.5, "kit_vn_warehouse_rusty_crane"),
        (1746.0, -31.0, "kit_vn_house_3f_shutter"),
        (1766.0, -31.0, "kit_vn_corner_house_concrete"),
        (1882.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (2008.0, -31.5, "kit_vn_corner_house_concrete"),
        (2052.0, -38.5, "kit_vn_truck_showroom_lot"),
    ]
    for s_b, lat_b, asset_b in stage2_belt1_nw:
        f = cor.sample(s_b, lat_b)
        ok = try_place(
            f["x"], f["z"], f["y"], nw_face_yaw + math.radians(rng.uniform(-1.5, 1.5)),
            asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2,
        )
        assert ok, f"Failed placing Stage 2 Belt 1 NW {asset_b} at s={s_b}, lat={lat_b}"

    stage2_belt1_se: list[tuple[float, float, str]] = [
        (1088.0, 35.5, "kit_vn_machinery_yard"),
        (1126.0, 32.0, "kit_vn_shophouse_1f_tin"),
        (1296.0, 35.5, "kit_vn_excavator_yard_orange"),
        (1328.0, 34.5, "kit_vn_shop_steel_depot"),
        (1360.0, 35.5, "kit_vn_excavator_yard_orange"),
        (1402.0, 36.0, "kit_vn_excavator_yard_teal"),
        (1444.0, 32.5, "kit_vn_hydraulic_shop_yellow"),
        (1538.0, 36.0, "kit_vn_excavator_yard_teal"),
        (1578.0, 32.5, "kit_vn_shophouse_1f_tin"),
        (1612.0, 36.0, "kit_vn_excavator_yard_teal"),
        (1648.0, 36.0, "kit_vn_machinery_yard"),
        (1694.0, 37.5, "kit_vn_warehouse_rusty_crane"),
        (1726.0, 35.0, "kit_vn_shop_steel_depot"),
        (1756.0, 37.5, "kit_vn_warehouse_rusty_crane"),
        (1796.0, 32.5, "kit_vn_house_2f_thai_roof"),
        (1820.0, 32.5, "kit_vn_shophouse_1f_tin"),
        (1852.0, 40.5, "kit_vn_kcn_warehouse_twin"),
        (2062.0, 44.5, "kit_vn_excavator_yard_teal"),
    ]
    for s_b, lat_b, asset_b in stage2_belt1_se:
        f = cor.sample(s_b, lat_b)
        ok = try_place(
            f["x"], f["z"], f["y"], se_face_yaw + math.radians(rng.uniform(-1.5, 1.5)),
            asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2,
        )
        assert ok, f"Failed placing Stage 2 Belt 1 SE {asset_b} at s={s_b}, lat={lat_b}"

    # =========================================================================
    # PART 3: STAGE 1 + STAGE 2 BELT 2 & BELT 3 (Km 0.00 - Km 2.10 — Preserved 100%)
    # =========================================================================
    b2_res_cycle = (
        "kit_vn_house_2f_thai_roof",
        "kit_vn_house_3f_shutter",
        "kit_vn_shophouse_1f_tin",
        "kit_vn_corner_house_concrete",
    )
    for idx_n, s_n in enumerate(range(42, 825, 28)):
        if abs(s_n - JCT_2_S) < 38.0:
            continue
        asset = b2_res_cycle[idx_n % len(b2_res_cycle)]
        lat_n = (-55.0, -72.0, -86.0)[idx_n % 3]
        f = cor.sample(float(s_n), lat_n + rng.uniform(-3.0, 3.0))
        try_place(
            f["x"], f["z"], f["y"], nw_face_yaw + math.radians(rng.uniform(-4.0, 4.0)),
            asset, float(s_n), belt=2, sc_xz=round(rng.uniform(0.96, 1.06), 2),
            sc_y=round(rng.uniform(0.94, 1.08), 2), min_road_clear=4.0, pad_obb=2.2,
        )

    for s_k, lat_k, atype_k in (
        (865.0, -68.0, "kit_vn_kcn_warehouse_twin"),
        (925.0, -66.0, "kit_vn_house_2f_thai_roof"),
        (965.0, -70.0, "kit_vn_kcn_warehouse_twin"),
        (1025.0, -68.0, "kit_vn_house_3f_shutter"),
    ):
        f = cor.sample(s_k, lat_k)
        try_place(f["x"], f["z"], f["y"], nw_face_yaw, atype_k, s_k, belt=2, min_road_clear=4.5, pad_obb=2.5)

    for s_se2, lat_se2, atype_se2 in (
        (430.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (490.0, 76.0, "kit_vn_house_2f_thai_roof"),
        (545.0, 76.0, "kit_vn_house_3f_shutter"),
        (635.0, 72.0, "kit_vn_kcn_warehouse_twin"),
        (705.0, 70.0, "kit_vn_shophouse_1f_tin"),
        (755.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (835.0, 72.0, "kit_vn_house_2f_thai_roof"),
        (895.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (965.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (1025.0, 72.0, "kit_vn_shophouse_1f_tin"),
    ):
        f = cor.sample(s_se2, lat_se2)
        try_place(f["x"], f["z"], f["y"], se_face_yaw, atype_se2, s_se2, belt=2, min_road_clear=4.5, pad_obb=2.5)

    for s_b, lat_b, atype_b in (
        (1062.0, -70.0, "kit_vn_kcn_warehouse_twin"),
        (1188.0, -72.0, "kit_vn_kcn_warehouse_twin"),
        (1248.0, -74.0, "kit_vn_house_2f_thai_roof"),
        (1320.0, -82.0, "kit_vn_kcn_warehouse_twin"),
        (1425.0, -72.0, "kit_vn_house_2f_thai_roof"),
        (1455.0, -74.0, "kit_vn_house_3f_shutter"),
        (1495.0, -76.0, "kit_vn_kcn_warehouse_twin"),
        (1555.0, -76.0, "kit_vn_kcn_warehouse_twin"),
        (1635.0, -70.0, "kit_vn_house_2f_thai_roof"),
        (1690.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (1755.0, -72.0, "kit_vn_kcn_warehouse_twin"),
        (1825.0, -68.0, "kit_vn_kcn_warehouse_twin"),
        (1885.0, -74.0, "kit_vn_house_2f_thai_roof"),
        (1948.0, -82.0, "kit_vn_kcn_warehouse_twin"),
        (2015.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (2068.0, -76.0, "kit_vn_house_3f_shutter"),
    ):
        f = cor.sample(s_b, lat_b)
        try_place(f["x"], f["z"], f["y"], nw_face_yaw, atype_b, s_b, belt=2, min_road_clear=4.5, pad_obb=2.5)

    for s_b, lat_b, atype_b in (
        (1495.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (1560.0, 74.0, "kit_vn_house_2f_thai_roof"),
        (1620.0, 76.0, "kit_vn_kcn_warehouse_twin"),
        (1705.0, 76.0, "kit_vn_kcn_warehouse_twin"),
        (1780.0, 74.0, "kit_vn_house_2f_thai_roof"),
        (1855.0, 78.0, "kit_vn_kcn_warehouse_twin"),
        (1955.0, 78.0, "kit_vn_kcn_warehouse_twin"),
        (2030.0, 80.0, "kit_vn_kcn_warehouse_twin"),
    ):
        f = cor.sample(s_b, lat_b)
        try_place(f["x"], f["z"], f["y"], se_face_yaw, atype_b, s_b, belt=2, min_road_clear=4.5, pad_obb=2.5)

    for idx_u, s_u in enumerate(range(55, 2110, 68)):
        lat_u = -116.0 if (idx_u % 2 == 0) else -138.0
        f = cor.sample(float(s_u), lat_u + rng.uniform(-4.0, 4.0))
        yaw_u = nw_face_yaw + math.radians(rng.uniform(-12.0, 12.0))
        try_place(
            f["x"], f["z"], f["y"], yaw_u, "kit_vn_belt3_cluster_urban", float(s_u), belt=3,
            sc_xz=round(rng.uniform(0.95, 1.15), 2), sc_y=round(rng.uniform(0.88, 1.22), 2),
            min_road_clear=12.0, pad_obb=4.0, is_skyline=True,
        )

    se_belt3_s = list(range(240, 1020, 76)) + list(range(1500, 2110, 72))
    for idx_u, s_u in enumerate(se_belt3_s):
        lat_u = 118.0 if (idx_u % 2 == 0) else 142.0
        f = cor.sample(float(s_u), lat_u + rng.uniform(-4.0, 4.0))
        yaw_u = se_face_yaw + math.radians(rng.uniform(-12.0, 12.0))
        try_place(
            f["x"], f["z"], f["y"], yaw_u, "kit_vn_belt3_cluster_urban", float(s_u), belt=3,
            sc_xz=round(rng.uniform(0.95, 1.15), 2), sc_y=round(rng.uniform(0.88, 1.22), 2),
            min_road_clear=12.0, pad_obb=4.0, is_skyline=True,
        )

    for s_hr, lat_hr, yaw_hr, sxz_hr, sy_hr in (
        (540.0, -185.0, nw_face_yaw + math.radians(15.0), 1.05, 1.12),
        (690.0, -215.0, nw_face_yaw - math.radians(10.0), 1.00, 1.24),
        (865.0, -195.0, nw_face_yaw + math.radians(22.0), 1.08, 1.18),
        (970.0, 225.0, se_face_yaw - math.radians(18.0), 1.02, 1.15),
        (1340.0, -195.0, nw_face_yaw + math.radians(12.0), 1.04, 1.16),
        (1795.0, -185.0, nw_face_yaw - math.radians(16.0), 1.06, 1.22),
        (1995.0, -195.0, nw_face_yaw + math.radians(18.0), 1.02, 1.18),
        (2085.0, 185.0, se_face_yaw - math.radians(14.0), 1.05, 1.20),
    ):
        f = cor.sample(s_hr, lat_hr)
        ok = try_place(
            f["x"], f["z"], f["y"], yaw_hr, "kit_vn_highrise_tower", s_hr, belt=3,
            sc_xz=sxz_hr, sc_y=sy_hr, min_road_clear=35.0, pad_obb=8.0, is_skyline=True,
        )
        assert ok, f"Failed placing skyline kit_vn_highrise_tower at s={s_hr}, lat={lat_hr}"

    # =========================================================================
    # PART 4: STAGE 3 BELT 1, 2 & 3 (s = 2,110..3,165 m — Preserved 100%,
    #         temporary s=3,262..3,310 horizon placeholders cleanly removed!)
    # =========================================================================
    stage3_belt1_nw: list[tuple[float, float, str]] = [
        (2134.0, -37.0, "kit_vn_machinery_yard_accordion"),
        (2172.0, -32.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2202.0, -32.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (2242.0, -37.0, "kit_vn_machinery_yard_accordion"),
        (2278.0, -32.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (2302.0, -32.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2324.0, -32.0, "kit_vn_shophouse_1f_tin"),
        (2402.0, -32.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2446.0, -37.0, "kit_vn_aggregate_yard_fence"),
        (2486.0, -33.5, "kit_vn_blue_tin_garage_shop"),
        (2516.0, -32.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (2556.0, -37.0, "kit_vn_container_stack_3h_lshape"),
        (2596.0, -37.0, "kit_vn_aggregate_yard_fence"),
        (2642.0, -32.5, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2672.0, -32.5, "kit_vn_tanvan_shophouse_3f_glass"),
        (2704.0, -34.0, "kit_vn_blue_tin_garage_shop"),
        (2734.0, -32.5, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2772.0, -33.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (2810.0, -33.5, "kit_vn_eatery_com_binh_dan"),
        (2850.0, -33.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2892.0, -34.0, "kit_vn_blue_tin_garage_shop"),
        (2924.0, -33.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (3006.0, -33.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (3042.0, -34.0, "kit_vn_tire_rim_shop_tanvan"),
        (3080.0, -33.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (3118.0, -34.0, "kit_vn_eatery_com_binh_dan"),
        (3150.0, -33.5, "kit_vn_tanvan_shophouse_3f_glass"),
    ]
    for s_b, lat_b, asset_b in stage3_belt1_nw:
        f = cor.sample(s_b, lat_b)
        yaw_b = cor.nw_face_yaw(s_b) + math.radians(rng_km03.uniform(-1.5, 1.5))
        ok = try_place(f["x"], f["z"], f["y"], yaw_b, asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2)
        assert ok, f"Failed placing Stage 3 Belt 1 NW {asset_b} at s={s_b}, lat={lat_b}"

    dt_cycle = (
        "kit_vn_tanvan_townhouse_2f_balcony",
        "kit_vn_tanvan_shophouse_3f_glass",
        "kit_vn_eatery_com_binh_dan",
        "kit_vn_blue_tin_garage_shop",
    )
    dt743_cps = meta["dt743_cps"]
    for side_d in (-1, 1):
        for idx_d, d_m in enumerate((42.0, 62.0, 82.0)):
            smp = sample_polyline_at_s(dt743_cps, d_m)
            asset_d = dt_cycle[(idx_d + (1 if side_d > 0 else 0)) % len(dt_cycle)]
            lat_off = side_d * 17.5
            px = smp["x"] + smp["rx"] * lat_off
            pz = smp["z"] + smp["rz"] * lat_off
            fv = (-smp["rx"], -smp["rz"]) if side_d > 0 else (smp["rx"], smp["rz"])
            try_place(
                px, pz, smp["y"], yaw_facing_dir(fv[0], fv[1]),
                asset_d, JCT_5_S, belt=1, min_road_clear=2.6, pad_obb=1.2,
            )

    stage3_belt1_se: list[tuple[float, float, str]] = [
        (2132.0, 37.5, "kit_vn_machinery_yard_accordion"),
        (2174.0, 34.5, "kit_vn_blue_tin_garage_shop"),
        (2216.0, 37.5, "kit_vn_machinery_yard_accordion"),
        (2258.0, 35.0, "kit_vn_container_stack_4h_a"),
        (2292.0, 35.0, "kit_vn_container_stack_4h_b"),
        (2326.0, 37.0, "kit_vn_container_stack_3h_lshape"),
        (2360.0, 35.0, "kit_vn_container_stack_4h_a"),
        (2596.0, 35.5, "kit_vn_container_stack_4h_a"),
        (2632.0, 35.5, "kit_vn_container_stack_4h_b"),
        (2672.0, 37.5, "kit_vn_container_stack_3h_lshape"),
        (2872.0, 36.0, "kit_vn_blue_tin_garage_shop"),
        (2908.0, 35.5, "kit_vn_container_stack_4h_a"),
        (3000.0, 33.0, "kit_vn_tire_rim_shop_tanvan"),
        (3028.0, 33.0, "kit_vn_eatery_com_binh_dan"),
        (3060.0, 34.0, "kit_vn_blue_tin_garage_shop"),
        (3090.0, 33.0, "kit_vn_tire_rim_shop_tanvan"),
        (3120.0, 33.5, "kit_vn_eatery_com_binh_dan"),
        (3150.0, 34.5, "kit_vn_blue_tin_garage_shop"),
    ]
    for s_b, lat_b, asset_b in stage3_belt1_se:
        f = cor.sample(s_b, lat_b)
        yaw_b = cor.se_face_yaw(s_b) + math.radians(rng_km03.uniform(-1.5, 1.5))
        y_ovr = port_ground_y(s_b) if (2580.0 <= s_b <= 2700.0) else None
        ok = try_place(
            f["x"], f["z"], f["y"], yaw_b, asset_b, s_b, belt=1,
            min_road_clear=2.6, pad_obb=1.2, y_exact=y_ovr,
        )
        assert ok, f"Failed placing Stage 3 Belt 1 SE {asset_b} at s={s_b}, lat={lat_b}"

    stage3_belt2_nw = [
        (2135.0, -72.0, "kit_vn_kcn_warehouse_twin"),
        (2205.0, -70.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2255.0, -74.0, "kit_vn_container_stack_3h_lshape"),
        (2305.0, -70.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (2445.0, -72.0, "kit_vn_aggregate_yard_fence"),
        (2505.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (2575.0, -74.0, "kit_vn_container_stack_4h_a"),
        (2640.0, -70.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2710.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (2785.0, -72.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (2855.0, -74.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (2925.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (3010.0, -72.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (3085.0, -74.0, "kit_vn_tanvan_shophouse_3f_glass"),
        (3155.0, -74.0, "kit_vn_kcn_warehouse_twin"),
    ]
    for s_b, lat_b, atype_b in stage3_belt2_nw:
        f = cor.sample(s_b, lat_b)
        try_place(f["x"], f["z"], f["y"], cor.nw_face_yaw(s_b), atype_b, s_b, belt=2, min_road_clear=4.5, pad_obb=2.4)

    stage3_belt2_se = [
        (2140.0, 76.0, "kit_vn_kcn_warehouse_twin"),
        (2205.0, 76.0, "kit_vn_container_stack_4h_a"),
        (2255.0, 78.0, "kit_vn_container_stack_4h_b"),
        (2315.0, 78.0, "kit_vn_container_stack_3h_lshape"),
        (2370.0, 80.0, "kit_vn_container_stack_4h_a"),
        (2430.0, 78.0, "kit_vn_container_stack_4h_b"),
        (2485.0, 80.0, "kit_vn_container_stack_4h_a"),
        (2574.0, 96.0, "kit_vn_container_stack_4h_a"),
        (2674.0, 82.0, "kit_vn_container_stack_4h_b"),
        (2710.0, 82.0, "kit_vn_container_stack_4h_a"),
        (2742.0, 86.0, "kit_vn_container_stack_3h_lshape"),
        (2680.0, 102.0, "kit_vn_container_stack_4h_a"),
        (2724.0, 102.0, "kit_vn_container_stack_4h_b"),
        (2872.0, 86.0, "kit_vn_container_stack_4h_a"),
        (2908.0, 88.0, "kit_vn_container_stack_4h_b"),
        (2946.0, 90.0, "kit_vn_container_stack_3h_lshape"),
        (3012.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (3082.0, 74.0, "kit_vn_tanvan_townhouse_2f_balcony"),
        (3142.0, 78.0, "kit_vn_kcn_warehouse_twin"),
    ]
    for s_b, lat_b, atype_b in stage3_belt2_se:
        f = cor.sample(s_b, lat_b)
        y_ovr = port_ground_y(s_b) if (2200.0 <= s_b <= 2960.0) else None
        try_place(
            f["x"], f["z"], f["y"], cor.se_face_yaw(s_b), atype_b, s_b, belt=2,
            min_road_clear=4.5, pad_obb=2.2, y_exact=y_ovr,
        )

    for idx_u, s_u in enumerate(range(2160, 3230, 74)):
        lat_u = -118.0 if (idx_u % 2 == 0) else -142.0
        f = cor.sample(float(s_u), lat_u + rng_km03.uniform(-4.0, 4.0))
        yaw_u = cor.nw_face_yaw(float(s_u)) + math.radians(rng_km03.uniform(-10.0, 10.0))
        try_place(
            f["x"], f["z"], f["y"], yaw_u, "kit_vn_belt3_cluster_urban", float(s_u), belt=3,
            sc_xz=round(rng_km03.uniform(0.96, 1.14), 2), sc_y=round(rng_km03.uniform(0.90, 1.18), 2),
            min_road_clear=12.0, pad_obb=4.0, is_skyline=True,
        )

    for s_ph, lat_ph in (
        (2210.0, 120.0), (2295.0, 124.0), (2385.0, 124.0), (2475.0, 124.0),
        (2560.0, 122.0), (2895.0, 124.0), (2985.0, 124.0), (3075.0, 128.0), (3165.0, 130.0),
    ):
        f = cor.sample(s_ph, lat_ph)
        y_ph = 2.55 if s_ph <= 2960.0 else None
        ok = try_place(
            f["x"], f["z"], f["y"], cor.se_face_yaw(s_ph), "kit_vn_belt3_port_horizon", s_ph, belt=3,
            sc_xz=1.0, sc_y=1.0, min_road_clear=14.0, pad_obb=4.0, is_skyline=True, y_exact=y_ph,
        )
        assert ok, f"Failed placing kit_vn_belt3_port_horizon at s={s_ph}, lat={lat_ph}"

    # Preserved Stage 3 Belt 3 Bien Hoa highrises (ONLY the 5 temporary placeholders at s=3262..3310 removed!)
    for s_hr, lat_hr, dyaw, sxz, sy in (
        (2310.0, -188.0, 12.0, 1.02, 1.10),
        (2640.0, -182.0, -10.0, 1.05, 1.16),
        (2840.0, -195.0, 16.0, 1.00, 1.22),
        (3060.0, -185.0, -14.0, 1.04, 1.14),
        (2980.0, 195.0, -16.0, 1.02, 1.16),
        (3215.0, 175.0, 10.0, 1.06, 1.20),
    ):
        f = cor.sample(s_hr, lat_hr)
        base_yaw = cor.nw_face_yaw(s_hr) if lat_hr < 0 else cor.se_face_yaw(s_hr)
        ok = try_place(
            f["x"], f["z"], f["y"], wrap_pi(base_yaw + math.radians(dyaw)),
            "kit_vn_highrise_bienhoa_grey", s_hr, belt=3,
            sc_xz=sxz, sc_y=sy, min_road_clear=35.0, pad_obb=8.0, is_skyline=True,
        )
        assert ok, f"Failed placing Stage 3 kit_vn_highrise_bienhoa_grey at s={s_hr}, lat={lat_hr}"

    # =========================================================================
    # PART 5: STAGE 4 WEST APPROACH BELT 1 & 2 (Stops 27..31, s = 3,200..3,685 m)
    #         ZERO adjacent duplicates in Belt 1, 100% Brand-Free & Political-Free!
    # =========================================================================
    stage4_west_b1_se: list[tuple[float, float, str]] = [
        # Stop 27: Lube & Parts Shop DAI PHAT w/ oil drum stacks
        (3236.0, 26.5, "kit_vn_lube_parts_shop"),
        # Stop 28: Tire/Eatery Row (VA VO BEN SONG + COM TRUA TAI XE)
        (3290.0, 27.0, "kit_vn_tire_eatery_row_west"),
        # Stop 29: Yellow Service Bay Canopy + 2F Green Garden Cafe (CA PHE SAN VUON)
        (3348.0, 27.5, "kit_vn_service_canopy_yellow"),
        (3404.0, 27.0, "kit_vn_cafe_2f_green"),
        # Stop 30: West-Bank Container Yard Office (CANG CONTAINER BO TAY) + Containers
        (3456.0, 27.5, "kit_vn_westbank_yard_office"),
        (3508.0, 28.5, "kit_vn_container_stack_4h_a"),
        (3546.0, 28.5, "kit_vn_container_stack_4h_b"),
        # Stop 31: Long 2F Grey Port Office flanking West-Bank Container Port & Orange RTG cranes!
        (3614.0, 29.0, "kit_vn_port_office_2f_grey"),
    ]
    for s_b, lat_b, asset_b in stage4_west_b1_se:
        f = cor.sample(s_b, lat_b)
        yaw_b = cor.se_face_yaw(s_b) + math.radians(rng_km04.uniform(-1.2, 1.2))
        ok = try_place(f["x"], f["z"], f["y"], yaw_b, asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2)
        assert ok, f"Failed placing Stage 4 West Belt 1 SE {asset_b} at s={s_b}, lat={lat_b}"

    stage4_west_b1_nw: list[tuple[float, float, str]] = [
        # Stop 27-28 NW: Yard office, yellow service canopy, lube shop, green cafe
        (3242.0, -27.5, "kit_vn_westbank_yard_office"),
        (3298.0, -28.0, "kit_vn_service_canopy_yellow"),
        (3354.0, -27.5, "kit_vn_lube_parts_shop"),
        (3406.0, -27.0, "kit_vn_cafe_2f_green"),
        # Stop 29-30 NW: Container depot stacks beneath soaring hero_westbank_twin_towers!
        (3454.0, -29.0, "kit_vn_container_stack_4h_b"),
        (3494.0, -29.0, "kit_vn_container_stack_4h_a"),
        (3552.0, -29.5, "kit_vn_port_office_2f_grey"),
        (3618.0, -30.5, "kit_vn_container_stack_3h_lshape"),
    ]
    for s_b, lat_b, asset_b in stage4_west_b1_nw:
        f = cor.sample(s_b, lat_b)
        yaw_b = cor.nw_face_yaw(s_b) + math.radians(rng_km04.uniform(-1.2, 1.2))
        ok = try_place(f["x"], f["z"], f["y"], yaw_b, asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2)
        assert ok, f"Failed placing Stage 4 West Belt 1 NW {asset_b} at s={s_b}, lat={lat_b}"

    # Stage 4 West-Bank Belt 2 (Container yards around orange RTG cranes + NW industrial sheds)
    stage4_west_b2: list[tuple[float, float, str, int]] = [
        # SE West-Bank Container Port Yard around RTG cranes (s=3574 & 3628, lat=+62)
        (3250.0, 66.0, "kit_vn_kcn_warehouse_twin", 1),
        (3325.0, 68.0, "kit_vn_container_stack_3h_lshape", 1),
        (3395.0, 68.0, "kit_vn_port_office_2f_grey", 1),
        (3472.0, 64.0, "kit_vn_container_stack_4h_a", 1),
        (3515.0, 64.0, "kit_vn_container_stack_4h_b", 1),
        (3565.0, 92.0, "kit_vn_container_stack_4h_a", 1),
        (3612.0, 92.0, "kit_vn_container_stack_4h_b", 1),
        (3652.0, 118.0, "kit_vn_container_stack_3h_lshape", 1),
        # NW West-Bank Logistics Depot (keeping s=3460..3550, lat=-88 open for hero_westbank_twin_towers!)
        (3255.0, -68.0, "kit_vn_kcn_warehouse_twin", -1),
        (3335.0, -70.0, "kit_vn_container_stack_3h_lshape", -1),
        (3405.0, -68.0, "kit_vn_container_stack_4h_a", -1),
        (3595.0, -72.0, "kit_vn_container_stack_4h_b", -1),
        (3648.0, -74.0, "kit_vn_westbank_yard_office", -1),
    ]
    for s_b, lat_b, atype_b, side_b in stage4_west_b2:
        f = cor.sample(s_b, lat_b)
        yw = cor.se_face_yaw(s_b) if side_b > 0 else cor.nw_face_yaw(s_b)
        try_place(f["x"], f["z"], f["y"], yw, atype_b, s_b, belt=2, min_road_clear=4.5, pad_obb=2.2)

    # West-Bank Belt 3 urban/port horizon clusters (s = 3,260..3,630 m)
    for s_u, lat_u, atype_u in (
        (3280.0, -124.0, "kit_vn_belt3_cluster_urban"),
        (3385.0, -134.0, "kit_vn_belt3_cluster_urban"),
        (3580.0, -138.0, "kit_vn_belt3_cluster_urban"),
        (3290.0, 126.0, "kit_vn_belt3_port_horizon"),
        (3415.0, 130.0, "kit_vn_belt3_port_horizon"),
        (3545.0, 134.0, "kit_vn_belt3_port_horizon"),
    ):
        f = cor.sample(s_u, lat_u)
        yw = cor.nw_face_yaw(s_u) if lat_u < 0 else cor.se_face_yaw(s_u)
        try_place(f["x"], f["z"], f["y"], yw, atype_u, s_u, belt=3, min_road_clear=12.0, pad_obb=4.0, is_skyline=True)

    # =========================================================================
    # PART 6: STAGE 4 EAST BANK TP. BIEN HOA GATEWAY (Stops 35-36, s = 4,185..4,360 m)
    #         All 3 iconic East-Bank buildings + Port Containers + Bien Hoa Skyline!
    # =========================================================================
    east_bank_buildings: list[tuple[float, float, str, int, int]] = [
        # NW East Bank (flanking hero_eastbank_port_colonnade @ s=4206, lat=-64!)
        (4248.0, -68.0, "kit_vn_eastbank_warehouse_teal", -1, 2),
        (4252.0, -38.0, "kit_vn_eastbank_ochre_compound", -1, 1),
        (4292.0, -44.0, "kit_vn_eastbank_port_shed", -1, 1),
        (4298.0, -82.0, "kit_vn_container_stack_4h_a", -1, 2),
        # SE East Bank Port Terminal (visible approaching & landing off Cau Song Dong Nai!)
        (4216.0, 74.0, "kit_vn_eastbank_port_shed", 1, 2),
        (4256.0, 42.0, "kit_vn_eastbank_ochre_compound", 1, 1),
        (4260.0, 82.0, "kit_vn_eastbank_warehouse_teal", 1, 2),
        (4218.0, 108.0, "kit_vn_container_stack_4h_b", 1, 2),
        (4258.0, 118.0, "kit_vn_container_stack_3h_lshape", 1, 2),
        (4302.0, 48.0, "kit_vn_lube_parts_shop", 1, 1),
    ]
    for s_b, lat_b, asset_b, side_b, belt_b in east_bank_buildings:
        f = cor.sample(s_b, lat_b)
        yw = cor.nw_face_yaw(s_b) if side_b < 0 else cor.se_face_yaw(s_b)
        bw_e, bd_e = FOOTPRINTS_XZ[asset_b]
        y_eb_min = min(dem.sample(px, pz) for px, pz in obb_corners_xz(f["x"], f["z"], bw_e, bd_e, yw))
        y_eb = max(3.60, min(dem.sample(f["x"], f["z"]), y_eb_min) - 0.14)
        ok = try_place(
            f["x"], f["z"], f["y"], yw, asset_b, s_b, belt=belt_b,
            min_road_clear=3.0, pad_obb=1.5, y_exact=y_eb,
        )
        assert ok, f"Failed placing Stage 4 East Bank {asset_b} at s={s_b}, lat={lat_b}"

    # Stage 4 East-Bank Belt 3 TP. Bien Hoa Skyline (temporary km04 roadway-blocking horizon clusters removed!)
    for s_hr, lat_hr, atype_hr, dyaw, sxz, sy in (
        (4318.0, -162.0, "kit_vn_highrise_tower", 18.0, 1.04, 1.12),
        (4362.0, -112.0, "kit_vn_highrise_bienhoa_grey", -24.0, 0.96, 0.90),
        (4370.0, 148.0, "kit_vn_highrise_tower", -28.0, 0.98, 1.02),
    ):
        f = cor.sample(s_hr, lat_hr)
        base_yaw = cor.nw_face_yaw(s_hr) if lat_hr < 0 else cor.se_face_yaw(s_hr)
        ok = try_place(
            f["x"], f["z"], f["y"], wrap_pi(base_yaw + math.radians(dyaw)),
            atype_hr, s_hr, belt=3,
            sc_xz=sxz, sc_y=sy, min_road_clear=32.0, pad_obb=8.0, is_skyline=True,
        )
        assert ok, f"Failed placing East Bank Bien Hoa skyline {atype_hr} at s={s_hr}, lat={lat_hr}"

    # =========================================================================
    # PART 7: STAGE 5 BELT 1, 2 & 3 (Stops 37..46, s = 4,325..5,340 m)
    #         East-Bank Bien Hoa -> Multi-Level Nga Tu Vung Tau -> QL.1A / KCN Bien Hoa!
    #         ZERO adjacent duplicates in Belt 1, 100% Brand-Free & Political-Free!
    # =========================================================================
    stage5_b1_nw: list[tuple[float, float, str, float | None]] = [
        # Stop 37-39 NW: Bien Hoa shophouse terraces, striped awning shops, corner commercial blocks
        (4338.0, -34.0, "kit_vn_bienhoa_terrace_3f_balcony", None),
        (4386.0, -34.0, "kit_vn_bienhoa_shop_striped_awning", None),
        (4432.0, -34.0, "kit_vn_bienhoa_terrace_3f_balcony", None),
        (4476.0, -36.5, "kit_vn_bienhoa_commercial_2f_corner", None),
        # Stop 40-42 NW flanking sr_vungtau_ground_nw (lat=-18.5, outer edge -22.5 -> set at -36..-41 m, Y=6.20 m!)
        (4522.0, -38.5, "kit_vn_bienhoa_shophouse_4f_cream", VUNG_TAU_GROUND_Y),
        (4566.0, -37.0, "kit_vn_bienhoa_terrace_3f_balcony", VUNG_TAU_GROUND_Y),
        (4606.0, -37.5, "kit_vn_bienhoa_commercial_2f_corner", VUNG_TAU_GROUND_Y),
        (4648.0, -37.0, "kit_vn_bienhoa_terrace_3f_balcony", VUNG_TAU_GROUND_Y),
        (4688.0, -37.5, "kit_vn_bienhoa_shop_striped_awning", VUNG_TAU_GROUND_Y),
        # Stop 42 NW: Iconic scenic green-and-red neutral fuel canopy (TRAM XANG BAC VUNG TAU)!
        (4738.0, -39.5, "kit_vn_vungtau_fuel_canopy_nw", VUNG_TAU_GROUND_Y),
        # Stop 44 NW past Duong Le Van Duyet & hero_vungtau_office_tower_nw (s=4838, lat=-50):
        (4886.0, -37.5, "kit_vn_bienhoa_commercial_2f_corner", VUNG_TAU_GROUND_Y),
        (4930.0, -38.5, "kit_vn_bienhoa_shophouse_4f_cream", VUNG_TAU_GROUND_Y),
        # Stop 45-46 NW: White-Blue KCN Truck Showroom + Tall White Factory (flanking hero_kcn_bienhoa_gateway @ 5115!)
        (4994.0, -36.5, "kit_vn_kcn_showroom_white_blue", None),
        (5058.0, -42.5, "kit_vn_kcn_factory_white_tall", None),
        (5174.0, -45.5, "kit_vn_kcn_factory_white_tall", None),
    ]
    for s_b, lat_b, asset_b, y_ovr in stage5_b1_nw:
        f = cor.sample(s_b, lat_b)
        yaw_b = cor.nw_face_yaw(s_b) + math.radians(rng_km05.uniform(-1.0, 1.0))
        ok = try_place(
            f["x"], f["z"], f["y"], yaw_b, asset_b, s_b, belt=1,
            min_road_clear=2.6, pad_obb=1.2, y_exact=y_ovr,
        )
        assert ok, f"Failed placing Stage 5 Belt 1 NW {asset_b} at s={s_b}, lat={lat_b}"

    stage5_b1_se: list[tuple[float, float, str, float | None]] = [
        # Stop 37-39 SE: Bien Hoa corner shops, terraces & striped awning depots
        (4344.0, 34.5, "kit_vn_bienhoa_commercial_2f_corner", None),
        (4388.0, 34.0, "kit_vn_bienhoa_terrace_3f_balcony", None),
        (4426.0, 34.5, "kit_vn_bienhoa_shop_striped_awning", None),
        (4466.0, 36.5, "kit_vn_bienhoa_commercial_2f_corner", None),
        (4502.0, 37.5, "kit_vn_bienhoa_shop_striped_awning", VUNG_TAU_GROUND_Y),
        # Stop 40-42 SE flanking sr_vungtau_ground_se (lat=+18.5, outer edge +22.5 -> set at +37..+40 m, Y=6.20 m!)
        (4546.0, 38.0, "kit_vn_bienhoa_commercial_2f_corner", VUNG_TAU_GROUND_Y),
        (4592.0, 39.0, "kit_vn_bienhoa_shophouse_4f_cream", VUNG_TAU_GROUND_Y),
        (4640.0, 38.0, "kit_vn_bienhoa_commercial_2f_corner", VUNG_TAU_GROUND_Y),
        (4692.0, 39.0, "kit_vn_bienhoa_shophouse_4f_cream", VUNG_TAU_GROUND_Y),
        (4744.0, 38.0, "kit_vn_bienhoa_commercial_2f_corner", VUNG_TAU_GROUND_Y),
    ]
    for s_b, lat_b, asset_b, y_ovr in stage5_b1_se:
        f = cor.sample(s_b, lat_b)
        yaw_b = cor.se_face_yaw(s_b) + math.radians(rng_km05.uniform(-1.0, 1.0))
        ok = try_place(
            f["x"], f["z"], f["y"], yaw_b, asset_b, s_b, belt=1,
            min_road_clear=2.6, pad_obb=1.2, y_exact=y_ovr,
        )
        assert ok, f"Failed placing Stage 5 Belt 1 SE {asset_b} at s={s_b}, lat={lat_b}"

    # Underpass Cross-Road Frontage (Duong Le Van Duyet NW & QL.51 SE @ s = 4,790 m, Y = 6.20 m!)
    up_cps = meta["underpass_cps"]
    for side_u in (-1, 1):
        for idx_u, d_u in enumerate((26.0, 48.0, 178.0, 198.0)):
            smp = sample_polyline_at_s(up_cps, d_u)
            asset_u = (
                "kit_vn_bienhoa_commercial_2f_corner",
                "kit_vn_bienhoa_terrace_3f_balcony",
                "kit_vn_bienhoa_shophouse_4f_cream",
                "kit_vn_bienhoa_shop_striped_awning",
            )[(idx_u + (1 if side_u > 0 else 0)) % 4]
            lat_off = side_u * 18.5
            px = smp["x"] + smp["rx"] * lat_off
            pz = smp["z"] + smp["rz"] * lat_off
            fv = (-smp["rx"], -smp["rz"]) if side_u > 0 else (smp["rx"], smp["rz"])
            try_place(
                px, pz, VUNG_TAU_GROUND_Y, yaw_facing_dir(fv[0], fv[1]),
                asset_u, JCT_7_VUNG_TAU_S, belt=2, min_road_clear=3.0, pad_obb=1.5, y_exact=VUNG_TAU_GROUND_Y,
            )

    # Stage 5 Belt 2: KCN Solar Factories w/ Silos, Tall White Factories, Bien Hoa Residential & Warehouses!
    stage5_b2: list[tuple[float, float, str, int, float | None]] = [
        # NW Belt 2 (Bien Hoa urban + KCN Bien Hoa industrial zone!)
        (4365.0, -76.0, "kit_vn_kcn_warehouse_twin", -1, None),
        (4440.0, -78.0, "kit_vn_bienhoa_shophouse_4f_cream", -1, None),
        (4520.0, -78.0, "kit_vn_bienhoa_terrace_3f_balcony", -1, VUNG_TAU_GROUND_Y),
        (4605.0, -82.0, "kit_vn_kcn_warehouse_twin", -1, VUNG_TAU_GROUND_Y),
        (4690.0, -80.0, "kit_vn_bienhoa_shophouse_4f_cream", -1, VUNG_TAU_GROUND_Y),
        (4892.0, -84.0, "kit_vn_kcn_factory_white_tall", -1, VUNG_TAU_GROUND_Y),
        (4985.0, -86.0, "kit_vn_kcn_solar_factory_silos", -1, None),
        (5068.0, -90.0, "kit_vn_kcn_solar_factory_silos", -1, None),
        (5142.0, -88.0, "kit_vn_kcn_warehouse_twin", -1, None),
        # SE Belt 2 (Depot yards + solar factory behind LIVE Fuel & Rest Stop!)
        (4355.0, 78.0, "kit_vn_kcn_warehouse_twin", 1, None),
        (4435.0, 78.0, "kit_vn_eastbank_warehouse_teal", 1, None),
        (4525.0, 82.0, "kit_vn_kcn_warehouse_twin", 1, VUNG_TAU_GROUND_Y),
        (4615.0, 82.0, "kit_vn_bienhoa_shophouse_4f_cream", 1, VUNG_TAU_GROUND_Y),
        (4700.0, 84.0, "kit_vn_bienhoa_terrace_3f_balcony", 1, VUNG_TAU_GROUND_Y),
        (5018.0, 78.0, "kit_vn_kcn_factory_white_tall", 1, None),
        (5082.0, 82.0, "kit_vn_kcn_solar_factory_silos", 1, None),
        (5154.0, 84.0, "kit_vn_kcn_warehouse_twin", 1, None),
    ]
    for s_b, lat_b, asset_b, side_b, y_ovr in stage5_b2:
        f = cor.sample(s_b, lat_b)
        yw = cor.nw_face_yaw(s_b) if side_b < 0 else cor.se_face_yaw(s_b)
        ok = try_place(
            f["x"], f["z"], f["y"], yw, asset_b, s_b, belt=2,
            min_road_clear=4.5, pad_obb=2.2, y_exact=y_ovr,
        )
        assert ok, f"Failed placing Stage 5 Belt 2 {asset_b} at s={s_b}, lat={lat_b}"

    # Stage 5 Belt 3: Ultra-Low-Poly KCN Bien Hoa Industrial Clusters (<=200 tris!) & Bien Hoa Skyline!
    kcn_b3_placed = 0
    for s_u, lat_u, atype_u in (
        (4455.0, -132.0, "kit_vn_belt3_cluster_urban"),
        (4595.0, -138.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (4725.0, -142.0, "kit_vn_belt3_cluster_urban"),
        (4885.0, -140.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5025.0, -142.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5165.0, -142.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5275.0, -110.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (4465.0, 132.0, "kit_vn_belt3_port_horizon"),
        (4605.0, 138.0, "kit_vn_belt3_cluster_urban"),
        (4720.0, 146.0, "kit_vn_belt3_cluster_urban"),
        (4890.0, 138.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5030.0, 138.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5170.0, 138.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5285.0, 96.0, "kit_vn_belt3_kcn_industrial_cluster"),
        (5315.0, 0.0, "kit_vn_belt3_kcn_industrial_cluster"),
    ):
        f = cor.sample(s_u, lat_u)
        yw = cor.nw_face_yaw(s_u) if lat_u < 0 else (cor.se_face_yaw(s_u) if lat_u > 0 else f["yaw"])
        if try_place(f["x"], f["z"], f["y"], yw, atype_u, s_u, belt=3, min_road_clear=14.0, pad_obb=4.0, is_skyline=True):
            if atype_u == "kit_vn_belt3_kcn_industrial_cluster":
                kcn_b3_placed += 1
    assert kcn_b3_placed >= 6, f"Expected >= 6 kit_vn_belt3_kcn_industrial_cluster, got {kcn_b3_placed}"

    # Varied Bien Hoa Skyline High-Rise Towers flanking Nga Tu Vung Tau & KCN Bien Hoa Horizon
    for s_hr, lat_hr, atype_hr, dyaw, sxz, sy in (
        (4660.0, -196.0, "kit_vn_highrise_bienhoa_grey", 14.0, 1.02, 1.08),
        (4920.0, -204.0, "kit_vn_highrise_tower", -16.0, 1.00, 1.14),
        (4680.0, 196.0, "kit_vn_highrise_bienhoa_grey", -18.0, 1.04, 1.10),
        (5295.0, -172.0, "kit_vn_highrise_bienhoa_grey", 22.0, 0.98, 1.04),
        (5310.0, 168.0, "kit_vn_highrise_tower", -20.0, 1.02, 1.12),
    ):
        f = cor.sample(s_hr, lat_hr)
        base_yaw = cor.nw_face_yaw(s_hr) if lat_hr < 0 else cor.se_face_yaw(s_hr)
        ok = try_place(
            f["x"], f["z"], f["y"], wrap_pi(base_yaw + math.radians(dyaw)),
            atype_hr, s_hr, belt=3,
            sc_xz=sxz, sc_y=sy, min_road_clear=32.0, pad_obb=8.0, is_skyline=True,
        )
        assert ok, f"Failed placing Stage 5 Bien Hoa skyline {atype_hr} at s={s_hr}, lat={lat_hr}"

    return placed, obbs


def build_traffic_and_street_props(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    heroes: list[dict],
    building_obbs: list[tuple[float, float, float, float, float]],
    meta: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict], dict]:
    """Build 16 BEFORE-intersection countdown traffic lights, Stage 4 Cau Song Dong Nai bridge modules,
    Stage 5 Cau Vuot Nga Tu Vung Tau flyover modules (20 parapet spans, 18 xbrace bays, 7 piers, 14 lamps),
    East-Bank toll canopy, solar median lamps, QL1/QL51 cantilever sign, underpass barriers, drink stalls,
    pedestrian signs, poles, wires, fences, MSE ramp retaining walls & QCVN road_details."""
    props: list[dict] = []
    first_path_emitted: set[str] = set()
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)
    bridge_yaw = cor.yaw_ene

    def add_prop(asset: str, x: float, y: float, z: float, yaw_rad: float, s_m: float, extra: dict | None = None) -> None:
        yw = wrap_pi(yaw_rad)
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "prop_type": asset,
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "s_m": r2(s_m),
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        if extra:
            item.update(extra)
        props.append(item)

    # 1. Explicit Median Breaks (6 signalized mainline intersections + Stage 5 Toll Canopy @ 4,365 m + Km 5.2 Turnaround!)
    median_breaks = [
        {"s_start_m": 325.0, "s_end_m": 365.0},
        {"s_start_m": 760.0, "s_end_m": 800.0},
        {"s_start_m": 1367.0, "s_end_m": 1403.0},
        {"s_start_m": 1587.0, "s_end_m": 1623.0},
        {"s_start_m": 2342.0, "s_end_m": 2378.0},
        {"s_start_m": 2942.0, "s_end_m": 2978.0},
        {"s_start_m": 4355.0, "s_end_m": 4375.0},
        {"s_start_m": 5150.0, "s_end_m": 5200.0},
    ]

    # 2. Open-Median Zebra Crosswalks (6 mainline intersections + 2 ground-level Nga Tu Vung Tau bypass crossings!)
    fcw_vt_se = cor.sample(4775.0, 18.5, y_override=VUNG_TAU_GROUND_Y)
    fcw_vt_nw = cor.sample(4805.0, -18.5, y_override=VUNG_TAU_GROUND_Y)
    crosswalks = [
        {"edge_id": "ml_xalo_km04_west", "s_m": 330.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 360.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 765.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 795.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 765.0, "lateral_m": 16.6, "width_m": 7.4, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 795.0, "lateral_m": -16.6, "width_m": 7.4, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 1372.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 1398.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 1592.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 1618.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 2347.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 2373.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 2947.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km04_west", "s_m": 2973.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {
            "pos": [r2(fcw_vt_se["x"]), r2(VUNG_TAU_GROUND_Y), r2(fcw_vt_se["z"])],
            "yaw_rad": r4(fcw_vt_se["yaw"]), "s_m": 4775.0, "width_m": 8.0, "length_m": 3.4, "skip_median": False,
        },
        {
            "pos": [r2(fcw_vt_nw["x"]), r2(VUNG_TAU_GROUND_Y), r2(fcw_vt_nw["z"])],
            "yaw_rad": r4(wrap_pi(fcw_vt_nw["yaw"] + math.pi)), "s_m": 4805.0, "width_m": 8.0, "length_m": 3.4, "skip_median": False,
        },
    ]

    # 3. ALL 16 QCVN 41:2019 BEFORE-Intersection Animated Countdown Traffic Lights (14 Stg1-4 + 2 Stg5 Nga Tu Vung Tau!)
    traffic_light_specs = [
        (325.0, 11.60, "nb", JCT_1_S, 326.0, 0.0, "express", None),
        (365.0, -11.60, "sb", JCT_1_S, 364.0, 0.0, "express", None),
        (760.0, 11.60, "nb", JCT_2_S, 761.0, 14.0, "express", None),
        (760.0, 20.65, "nb", JCT_2_S, 761.0, 14.0, "frontage_se", None),
        (800.0, -11.60, "sb", JCT_2_S, 799.0, 14.0, "express", None),
        (800.0, -20.65, "sb", JCT_2_S, 799.0, 14.0, "frontage_nw", None),
        (1369.0, 11.60, "nb", JCT_3_S, 1370.0, 24.0, "express", None),
        (1401.0, -11.60, "sb", JCT_3_S, 1400.0, 24.0, "express", None),
        (1589.0, 11.60, "nb", JCT_4_S, 1590.0, 36.0, "express", None),
        (1621.0, -11.60, "sb", JCT_4_S, 1620.0, 36.0, "express", None),
        (2342.0, 11.60, "nb", JCT_5_S, 2343.0, 10.0, "express", None),
        (2378.0, -11.60, "sb", JCT_5_S, 2377.0, 10.0, "express", None),
        (2944.0, 11.60, "nb", JCT_6_S, 2945.0, 30.0, "express", None),
        (2976.0, -11.60, "sb", JCT_6_S, 2975.0, 30.0, "express", None),
        # Stage 5 Ground-Level Nga Tu Vung Tau Junction (s = 4,790 m, Y = 6.20 m, STRICTLY BEFORE stop lines!)
        (4772.0, 22.90, "nb", JCT_7_VUNG_TAU_S, 4773.0, 18.0, "vungtau_ground_se", VUNG_TAU_GROUND_Y),
        (4808.0, -22.90, "sb", JCT_7_VUNG_TAU_S, 4807.0, 18.0, "vungtau_ground_nw", VUNG_TAU_GROUND_Y),
    ]
    for s_tl, lat_tl, dir_tl, jct_s, sl_s, phase_s, lgrp, y_ovr in traffic_light_specs:
        ft = cor.sample(s_tl, lat_tl, y_override=y_ovr)
        yaw_tl = ft["yaw"] if dir_tl == "nb" else wrap_pi(ft["yaw"] + math.pi)
        add_prop(
            "prop_vn_traffic_light",
            ft["x"], ft["y"], ft["z"],
            yaw_tl, s_tl,
            {
                "phase_offset_s": r2(phase_s),
                "junction_s_m": r2(jct_s),
                "stop_line_s_m": r2(sl_s),
                "approach_dir": dir_tl,
                "lane_group": lgrp,
                "lat_m": r2(lat_tl),
            },
        )

    # 3b. prop_vn_gantry_lane_blue at s = 1,352 m (Stage 2 preserved)
    fg_blue = cor.sample(GANTRY_LANE_S, 12.2)
    add_prop(
        "prop_vn_gantry_lane_blue",
        fg_blue["x"], fg_blue["y"], fg_blue["z"],
        fg_blue["yaw"], GANTRY_LANE_S,
        {"lat_m": 12.2, "approach_dir": "nb"},
    )

    # =========================================================================
    # STAGE 4 REAL CAU SONG DONG NAI (453 m) BRIDGE STRUCTURAL MODULES (MultiMesh Batched!)
    # =========================================================================

    # 3c. 15 Pairs (30 instances) of hero_bridge_dongnai_parapet_span along BOTH outer edges of ml_cau_dong_nai!
    #     - Right SE edge (lat = +11.30 m): yaw = bridge_yaw -> local +X extends outward SE!
    #     - Left NW edge  (lat = -11.30 m): yaw = bridge_yaw + pi -> local +X extends outward NW!
    #     - y = deck_y - 0.04 m (red-white curb kisses outer asphalt edge, sidewalk flush at deck_y + 0.16 m!)
    for pi in range(15):
        s_span = 3720.7 + pi * 30.0
        for side_s, yw_s in ((1.0, bridge_yaw), (-1.0, wrap_pi(bridge_yaw + math.pi))):
            fp_sp = cor.sample(s_span, side_s * 11.30)
            add_prop(
                "hero_bridge_dongnai_parapet_span",
                fp_sp["x"], fp_sp["y"] - 0.04, fp_sp["z"],
                yw_s, s_span,
                {"bridge_side": "se" if side_s > 0 else "nw"},
            )

    # 3d. 7 Heavy Twin-Column Concrete River Piers (hero_dong_nai_bridge_pier) underneath ml_cau_dong_nai!
    #     y = deck_y - 14.15 m -> pier cap top (Y=+13.5 m) meets box girder underside at deck_y - 0.65 m
    #     cleanly while pier pile-cap base extends deeply below water_y = 1.80 m!
    for s_pier in (3740.0, 3805.0, 3870.0, 3935.0, 4000.0, 4065.0, 4125.0):
        fp_p = cor.sample(s_pier, 0.0)
        add_prop(
            "hero_dong_nai_bridge_pier",
            fp_p["x"], fp_p["y"] - 14.15, fp_p["z"],
            bridge_yaw, s_pier,
        )

    # 3e. 4 Concrete Bridge Abutment Wings (hero_bridge_abutment_wing) flanking West (3,703 m) & East (4,161 m)!
    #     - West Abutment: yaw = bridge_yaw + pi (+Z breast wall faces +fwd river; -Z wingwalls taper into West bank!)
    #     - East Abutment: yaw = bridge_yaw      (+Z breast wall faces -fwd river; -Z wingwalls taper into East bank!)
    #     - y = deck_y - 9.12 m -> top coping sits cleanly at deck_y - 0.12 m (never pokes through road asphalt!)
    for s_ab, yw_ab, bank_lbl in (
        (3703.0, wrap_pi(bridge_yaw + math.pi), "west"),
        (4161.0, bridge_yaw, "east"),
    ):
        for lat_ab in (-12.0, 12.0):
            fa = cor.sample(s_ab, lat_ab)
            add_prop(
                "hero_bridge_abutment_wing",
                fa["x"], fa["y"] - 9.12, fa["z"],
                yw_ab, s_ab,
                {"abutment_bank": bank_lbl},
            )

    # 3f. 22 Single-Arm Curved Bridge Streetlamps (prop_vn_bridge_lamp_single) every 42 m on BOTH bridge sidewalks!
    #     - Right SE (lat = +12.35 m): yaw = bridge_yaw -> -X luminaire arm reaches inward NW over right lanes!
    #     - Left NW  (lat = -12.35 m): yaw = bridge_yaw + pi -> -X luminaire arm reaches inward SE over left lanes!
    #     - Seated flush on bridge sidewalk at y = deck_y + 0.16 m!
    for s_bl in range(3726, 4150, 42):
        sf_bl = float(s_bl)
        for side_l, yw_l in ((1.0, bridge_yaw), (-1.0, wrap_pi(bridge_yaw + math.pi))):
            fbl = cor.sample(sf_bl, side_l * 12.35)
            add_prop(
                "prop_vn_bridge_lamp_single",
                fbl["x"], fbl["y"] + 0.16, fbl["z"],
                yw_l, sf_bl,
                {"bridge_side": "se" if side_l > 0 else "nw"},
            )

    # 3g. 10 Concrete Riverbank Seawall Wharf Sections (kit_vn_river_seawall_wharf @ y = WATER_Y_M = 1.80 m!)
    #     Local +X has marine rubber fenders -> West Bank faces +fwd (bridge_yaw + pi/2); East Bank faces -fwd (bridge_yaw - pi/2)!
    for s_sw, yw_sw, lats_sw in (
        (3703.5, wrap_pi(bridge_yaw + math.pi * 0.5), (-96.0, -56.0, 56.0, 96.0, 136.0)),
        (4160.5, wrap_pi(bridge_yaw - math.pi * 0.5), (-96.0, -56.0, 56.0, 96.0, 136.0)),
    ):
        for lat_sw in lats_sw:
            fsw = cor.sample(s_sw, lat_sw, y_override=WATER_Y_M)
            add_prop("kit_vn_river_seawall_wharf", fsw["x"], WATER_Y_M, fsw["z"], yw_sw, s_sw)

    # 3h. 3 Red-White Striped River Channel Navigation Buoys (prop_vn_river_buoy_marker @ y = WATER_Y_M = 1.80 m!)
    for s_buoy, lat_buoy in ((3835.0, 42.0), (3965.0, -44.0), (4065.0, 48.0)):
        fbu = cor.sample(s_buoy, lat_buoy, y_override=WATER_Y_M)
        add_prop("prop_vn_river_buoy_marker", fbu["x"], WATER_Y_M, fbu["z"], bridge_yaw, s_buoy)

    # 3i. 4 Tall 22 m High-Mast 6-Floodlight Poles (prop_vn_highmast_floodlight): 3x West median + 1x East landing!
    highmast_s_median = (3255.0, 3440.0, 3610.0)
    for s_hm in highmast_s_median:
        fhm = cor.sample(s_hm, 0.0)
        add_prop("prop_vn_highmast_floodlight", fhm["x"], fhm["y"], fhm["z"], fhm["yaw"], s_hm, {"on_median": True})
    fhm_e = cor.sample(4184.0, -24.5)
    add_prop("prop_vn_highmast_floodlight", fhm_e["x"], max(3.75, dem.sample(fhm_e["x"], fhm_e["z"])), fhm_e["z"], bridge_yaw, 4184.0)

    # 3j. 2 Bridge-Approach Camera & Loudspeaker Arms (prop_vn_bridge_camera_arm: -X arm inward, +Z facing oncoming!)
    fca_se = cor.sample(3272.0, 13.6)
    add_prop("prop_vn_bridge_camera_arm", fca_se["x"], fca_se["y"], fca_se["z"], bridge_yaw, 3272.0, {"approach_dir": "nb"})
    fca_nw = cor.sample(3522.0, -13.6)
    add_prop("prop_vn_bridge_camera_arm", fca_nw["x"], fca_nw["y"], fca_nw["z"], wrap_pi(bridge_yaw + math.pi), 3522.0, {"approach_dir": "sb"})

    # 3k. Asymmetric East-Bank Welcome Billboard SE (prop_vn_twin_billboard_eastbank, +Z facing drivers crossing bridge!)
    #     + Contrasting NW Safety Mono Billboard (zero mirrored duplicate twin billboards!)
    ftbb = cor.sample(4208.0, 38.0)
    ytbb = max(3.75, dem.sample(ftbb["x"], ftbb["z"]) - 0.12)
    add_prop("prop_vn_twin_billboard_eastbank", ftbb["x"], ytbb, ftbb["z"], wrap_pi(bridge_yaw + math.radians(14.0)), 4208.0)
    fsb_e = cor.sample(4196.0, -34.0)
    ysb_e = max(3.75, dem.sample(fsb_e["x"], fsb_e["z"]) - 0.10)
    add_prop("prop_vn_billboard_safety_mono", fsb_e["x"], ysb_e, fsb_e["z"], wrap_pi(bridge_yaw - math.radians(14.0)), 4196.0)

    # 3l. 2 Parked 40ft Skeletal Container Flatbed Chassis (seated firmly on West Approach yards well off road curb!)
    for s_cf, lat_cf, dir_cf in ((3322.0, 20.6, 0.0), (3530.0, -20.8, 180.0)):
        fcf = cor.sample(s_cf, lat_cf)
        ycf = min(fcf["y"], dem.sample(fcf["x"], fcf["z"]))
        add_prop("prop_vn_parked_chassis_flatbed", fcf["x"], max(3.70, ycf), fcf["z"], wrap_pi(bridge_yaw + math.radians(dir_cf)), s_cf)

    # 3m. Parked Roadside Trucks & Tractors along West Approach yards (rich Belt-1 roadside realism!)
    for s_tk, lat_tk, dir_tk, atype_tk in (
        (3264.0, 20.4, 0.0, "prop_vn_parked_flatbed_truck"),
        (3378.0, 20.4, 0.0, "prop_vn_parked_container_tractor"),
        (3374.0, -20.6, 180.0, "prop_vn_parked_flatbed_truck"),
    ):
        ftk = cor.sample(s_tk, lat_tk)
        ytk = min(ftk["y"], dem.sample(ftk["x"], ftk["z"]))
        add_prop(atype_tk, ftk["x"], max(3.70, ytk), ftk["z"], wrap_pi(bridge_yaw + math.radians(dir_tk)), s_tk)

    # =========================================================================
    # STAGE 5 MULTI-LEVEL CAU VUOT NGA TU VUNG TAU FLYOVER & STREET PROPS (Km 4.20 - 5.20)
    # =========================================================================
    flyover_yaw = cor.yaw_ne

    # 3n. Stop 38 Neutral East-Bank Highway Checkpoint/Toll Canopy (kit_vn_dongnai_toll_canopy @ s = 4,365 m, 0 collider!)
    ftoll = cor.sample(TOLL_CANOPY_S, 0.0)
    add_prop(
        "kit_vn_dongnai_toll_canopy",
        ftoll["x"], ftoll["y"], ftoll["z"],
        ftoll["yaw"], TOLL_CANOPY_S,
        {"on_road_canopy": True},
    )

    # 3o. 10 Pairs (20 instances) of hero_bridge_dongnai_parapet_span along BOTH outer edges of ml_cau_vuot_vung_tau!
    for pi in range(10):
        s_span = FLYOVER_START_S + 15.0 + pi * 30.0  # 4655, 4685, ..., 4925 m
        dy_sp = cor.sample_y(s_span + 15.0) - cor.sample_y(s_span - 15.0)
        slope_pitch = math.atan2(dy_sp, 30.0)
        for side_s, yw_s, p_sign in ((1.0, flyover_yaw, 1.0), (-1.0, wrap_pi(flyover_yaw + math.pi), -1.0)):
            fp_sp = cor.sample(s_span, side_s * 11.30)
            add_prop(
                "hero_bridge_dongnai_parapet_span",
                fp_sp["x"], fp_sp["y"] - 0.06, fp_sp["z"],
                yw_s, s_span,
                {"bridge_side": "se" if side_s > 0 else "nw", "flyover": True, "pitch_rad": r4(p_sign * slope_pitch)},
            )

    # 3p. 18 MultiMesh instances of hero_vungtau_flyover_xbrace underneath ml_cau_vuot_vung_tau (4,640..4,940 m)!
    #     - 2 full-scale 30 m bays across flat 13.40 m central crest (s = 4,775 & 4,805 m -> 5.48 m underpass headroom!)
    #     - 16 half-length 15 m bays (scale_z=0.51) pitched cleanly to exact road grade (top >= 27 cm below asphalt!).
    xbrace_specs: list[tuple[float, float, float]] = []
    for k in range(8):
        xbrace_specs.append((4647.5 + k * 15.0, 7.5, 0.51))
    xbrace_specs.append((4775.0, 15.0, 1.0))
    xbrace_specs.append((4805.0, 15.0, 1.0))
    for k in range(8):
        xbrace_specs.append((4827.5 + k * 15.0, 7.5, 0.51))
    for s_xb, half_len, sc_z in xbrace_specs:
        dy_xb = cor.sample_y(s_xb + half_len) - cor.sample_y(s_xb - half_len)
        pitch_xb = math.atan2(dy_xb, 2.0 * half_len)
        y_xb = cor.sample_y(s_xb) - 1.72
        fxb = cor.sample(s_xb, 0.0, y_override=y_xb)
        add_prop(
            "hero_vungtau_flyover_xbrace",
            fxb["x"], y_xb, fxb["z"],
            flyover_yaw, s_xb,
            {"scale": [1.0, 1.0, sc_z], "pitch_rad": r4(pitch_xb), "flyover": True},
        )

    # 3q. 7 Heavy Twin-Column Flyover Piers (hero_vungtau_flyover_pier) underneath ml_cau_vuot_vung_tau!
    #     Wide 60.0 m central clear span across s = 4,760..4,820 m directly over s = 4,790 m QL.51 underpass!
    #     Pier bearings (Y=+7.60) kiss steel I-girders cleanly at deck_y - 1.55 while bases seat solidly below 6.20 m!
    for s_pier in (4648.0, 4685.0, 4722.0, 4760.0, 4820.0, 4874.0, 4928.0):
        deck_y_p = cor.sample_y(s_pier)
        y_pier = deck_y_p - 9.15
        fp_p = cor.sample(s_pier, 0.0, y_override=y_pier)
        add_prop(
            "hero_vungtau_flyover_pier",
            fp_p["x"], y_pier, fp_p["z"],
            flyover_yaw, s_pier,
            {"flyover": True},
        )

    # 3r. 14 Single-Arm Curved Bridge Lamps (prop_vn_bridge_lamp_single) along BOTH outer curbs of ml_cau_vuot_vung_tau!
    for s_bl in range(4658, 4930, 44):  # 4658, 4702, 4746, 4790, 4834, 4878, 4922 -> 7 pairs = 14 lamps!
        sf_bl = float(s_bl)
        for side_l, yw_l in ((1.0, flyover_yaw), (-1.0, wrap_pi(flyover_yaw + math.pi))):
            fbl = cor.sample(sf_bl, side_l * 12.35)
            add_prop(
                "prop_vn_bridge_lamp_single",
                fbl["x"], fbl["y"] + 0.16, fbl["z"],
                yw_l, sf_bl,
                {"bridge_side": "se" if side_l > 0 else "nw", "flyover": True},
            )

    # 3s. Stage 5 Solar-Topped Highway Median Lamps (prop_vn_solar_median_lamp along East-Bank & QL.1A/KCN median!)
    for s_sml in list(range(4225, 4620, 42)) + list(range(4965, 5148, 42)):
        sf_sml = float(s_sml)
        if abs(sf_sml - TOLL_CANOPY_S) < 22.0 or abs(sf_sml - VUNG_TAU_GANTRY_S) < 16.0:
            continue
        fsml = cor.sample(sf_sml, 0.0)
        add_prop("prop_vn_solar_median_lamp", fsml["x"], fsml["y"], fsml["z"], fsml["yaw"], sf_sml, {"on_median": True})

    # 3t. Stage 5 Secondary Blue QCVN Cantilever Highway Sign (prop_vn_gantry_ql1_ql51_sign @ s = 5,095 m, lat = +12.2 m!)
    fqls = cor.sample(QL1_QL51_SIGN_S, 12.2)
    add_prop(
        "prop_vn_gantry_ql1_ql51_sign",
        fqls["x"], fqls["y"], fqls["z"],
        fqls["yaw"], QL1_QL51_SIGN_S,
        {"lat_m": 12.2, "approach_dir": "nb"},
    )

    # 3u. Stage 5 Interlocking Orange-White Interchange Barrier Rows (prop_vn_orange_white_barrier_row under flyover piers!)
    for s_ow, lat_ow, dy_ow in (
        (4775.0, -5.4, 0.0), (4775.0, 5.4, 0.0),
        (4805.0, -5.4, 0.0), (4805.0, 5.4, 0.0),
        (4760.0, 0.0, 90.0), (4820.0, 0.0, 90.0),
    ):
        fow = cor.sample(s_ow, lat_ow, y_override=VUNG_TAU_GROUND_Y)
        add_prop(
            "prop_vn_orange_white_barrier_row",
            fow["x"], VUNG_TAU_GROUND_Y, fow["z"],
            wrap_pi(flyover_yaw + math.radians(dy_ow)), s_ow,
        )

    # 3v. Stage 5 Sidewalk Iced-Tea Drink Stalls (prop_vn_sidewalk_drink_stall along Stop 39/41 SE & Rest Stop!)
    for s_ds, lat_ds, y_ds in (
        (4444.0, 25.0, None),
        (4520.0, 26.8, VUNG_TAU_GROUND_Y),
        (4616.0, 26.8, VUNG_TAU_GROUND_Y),
        (4666.0, 26.8, VUNG_TAU_GROUND_Y),
        (5096.0, 35.5, BIEN_HOA_REST_Y),
    ):
        fds = cor.sample(s_ds, lat_ds, y_override=y_ds)
        add_prop("prop_vn_sidewalk_drink_stall", fds["x"], fds["y"], fds["z"], cor.se_face_yaw(s_ds), s_ds)

    # 3w. Stage 5 QCVN Blue Pedestrian Crossing Signs (prop_vn_sign_pedestrian_vn @ Stop 44 SE & NW!)
    fped_se = cor.sample(4768.0, 23.6, y_override=VUNG_TAU_GROUND_Y)
    add_prop("prop_vn_sign_pedestrian_vn", fped_se["x"], VUNG_TAU_GROUND_Y, fped_se["z"], flyover_yaw, 4768.0, {"approach_dir": "nb"})
    fped_nw = cor.sample(4812.0, -23.6, y_override=VUNG_TAU_GROUND_Y)
    add_prop("prop_vn_sign_pedestrian_vn", fped_nw["x"], VUNG_TAU_GROUND_Y, fped_nw["z"], wrap_pi(flyover_yaw + math.pi), 4812.0, {"approach_dir": "sb"})

    # 3x. Stage 5 Roadside Bus Shelters, Billboards & Parked Coaches at Bien Hoa Rest Stop!
    for s_bs5, lat_bs5, y_bs5 in ((4408.0, 23.5, None), (4660.0, -25.2, VUNG_TAU_GROUND_Y)):
        fbs5 = cor.sample(s_bs5, lat_bs5, y_override=y_bs5)
        ywb = cor.se_face_yaw(s_bs5) if lat_bs5 > 0 else cor.nw_face_yaw(s_bs5)
        add_prop("prop_vn_bus_stop_shelter", fbs5["x"], fbs5["y"], fbs5["z"], ywb, s_bs5)
    for s_bb5, lat_bb5, ang_bb5 in ((4482.0, -26.5, -14.0), (5032.0, -24.5, -16.0)):
        fbb5 = cor.sample(s_bb5, lat_bb5)
        add_prop("prop_vn_billboard_safety_mono", fbb5["x"], fbb5["y"], fbb5["z"], wrap_pi(fbb5["yaw"] + math.radians(ang_bb5)), s_bb5)
    # Parked touring coach resting beside LIVE Bien Hoa Rest Pavilion (well clear of active drive-through lane lat=26.0!)
    fpc_bh = cor.sample(5100.0, 34.5, y_override=BIEN_HOA_REST_Y)
    add_prop("prop_vn_parked_coach", fpc_bh["x"], BIEN_HOA_REST_Y, fpc_bh["z"], flyover_yaw, 5100.0, {"in_terminal_bay": True})

    # 4. Parked Coaches at BXMD Moi (Stage 1 preserved)
    ay = meta["apron_y"]
    ap_lat = meta["apron_lat"]
    for sc, lc, ang_deg in (
        (66.0, ap_lat + 7.2, -32.0), (134.0, ap_lat + 7.2, -32.0), (146.0, ap_lat + 7.2, -32.0),
        (68.0, ap_lat - 7.2, 32.0), (132.0, ap_lat - 7.2, 32.0), (144.0, ap_lat - 7.2, 32.0),
    ):
        cx, cz = cor.xz(sc, lc)
        add_prop("prop_vn_parked_coach", cx, ay, cz, wrap_pi(cor.yaw_ml + math.radians(ang_deg)), sc, {"in_terminal_bay": True})

    # 4b. Stage 2 Highway Props (Preserved 100%)
    for s_bb, lat_bb, yaw_bb in (
        (1290.0, -25.8, wrap_pi(nw_face_yaw - math.radians(18.0))),
        (1564.0, 26.2, wrap_pi(se_face_yaw + math.radians(18.0))),
        (1728.0, 26.2, wrap_pi(se_face_yaw + math.radians(14.0))),
        (2036.0, -27.0, wrap_pi(nw_face_yaw - math.radians(15.0))),
    ):
        fbb = cor.sample(s_bb, lat_bb)
        add_prop("prop_vn_billboard_truss", fbb["x"], fbb["y"], fbb["z"], yaw_bb, s_bb)

    for s_tc, lat_tc, yaw_tc in (
        (740.0, -142.0, wrap_pi(cor.yaw_ml + math.radians(28.0))),
        (1835.0, -114.0, wrap_pi(cor.yaw_ml - math.radians(35.0))),
        (1965.0, -126.0, wrap_pi(cor.yaw_ml + math.radians(52.0))),
    ):
        ftc = cor.sample(s_tc, lat_tc)
        ytc = max(WATER_Y_M + 0.5, dem.sample(ftc["x"], ftc["z"]))
        add_prop("prop_vn_tower_crane", ftc["x"], ytc, ftc["z"], yaw_tc, s_tc)

    for s_bs, lat_bs, yaw_bs in (
        (1142.0, 23.0, se_face_yaw), (1344.0, -23.0, nw_face_yaw), (1892.0, 23.0, se_face_yaw),
    ):
        fbs = cor.sample(s_bs, lat_bs)
        add_prop("prop_vn_bus_stop_shelter", fbs["x"], fbs["y"], fbs["z"], yaw_bs, s_bs)

    for s_ft, lat_ft, yaw_ft in (
        (1118.0, -24.4, wrap_pi(cor.yaw_ml + math.pi)), (1522.0, 24.4, cor.yaw_ml),
        (1558.0, -60.5, cor.yaw_ml), (1684.0, -24.2, wrap_pi(cor.yaw_ml + math.pi)),
        (1842.0, 24.2, cor.yaw_ml), (2038.0, 24.4, cor.yaw_ml),
    ):
        fft = cor.sample(s_ft, lat_ft)
        add_prop("prop_vn_parked_flatbed_truck", fft["x"], fft["y"], fft["z"], yaw_ft, s_ft)

    # 4c. Stage 3 Highway & Port Props (Preserved 100%; Stage 4 s=3,658 embankment billboard grounded solidly in terrain!)
    for s_bsm, lat_bsm, ang_off in (
        (2158.0, -25.6, -16.0), (2468.0, -25.8, -14.0), (2906.0, -26.0, -16.0),
        (3658.0, 26.5, 14.0),  # Stop 31 front-facing safety billboard beside West-Bank port!
    ):
        fm = cor.sample(s_bsm, lat_bsm)
        y_bsm = max(WATER_Y_M + 0.50, dem.sample(fm["x"], fm["z"]) - 0.35) if s_bsm >= 3200.0 else fm["y"]
        add_prop("prop_vn_billboard_safety_mono", fm["x"], y_bsm, fm["z"], wrap_pi(fm["yaw"] + math.radians(ang_off)), s_bsm)

    for s_bfb, lat_bfb, ang_off in (
        (2574.0, 25.0, 14.0), (2696.0, 25.5, 16.0), (2852.0, 25.5, 12.0), (3044.0, 25.5, 15.0),
    ):
        fb = cor.sample(s_bfb, lat_bfb)
        add_prop("prop_vn_billboard_frame_bare", fb["x"], fb["y"], fb["z"], wrap_pi(fb["yaw"] + math.radians(ang_off)), s_bfb)

    f_uz_nb = cor.sample(2420.0, 21.8)
    add_prop("prop_vn_sign_urban_zone", f_uz_nb["x"], f_uz_nb["y"], f_uz_nb["z"], f_uz_nb["yaw"], 2420.0, {"approach_dir": "nb"})
    f_uz_sb = cor.sample(2426.0, -21.8)
    add_prop("prop_vn_sign_urban_zone", f_uz_sb["x"], f_uz_sb["y"], f_uz_sb["z"], wrap_pi(f_uz_sb["yaw"] + math.pi), 2426.0, {"approach_dir": "sb"})

    for s_tt, lat_tt in ((3136.0, 52.0), (2676.0, -98.0)):
        ftt = cor.sample(s_tt, lat_tt)
        ytt = max(WATER_Y_M + 0.5, dem.sample(ftt["x"], ftt["z"]) - 0.15)
        add_prop("prop_vn_telecom_tower_lattice", ftt["x"], ytt, ftt["z"], ftt["yaw"], s_tt)

    for s_rs, lat_rs, ang_rs in ((2582.0, 82.5, 24.0), (2656.0, 98.0, -32.0), (2752.0, 105.0, 78.0)):
        frs = cor.sample(s_rs, lat_rs, y_override=port_ground_y(s_rs))
        add_prop("prop_vn_reach_stacker_port", frs["x"], frs["y"], frs["z"], wrap_pi(cor.se_face_yaw(s_rs) + math.radians(ang_rs)), s_rs)

    for s_ct, lat_ct, dir_ct, use_port_y in (
        (2298.0, 24.8, 0.0, False), (2614.0, 48.0, 0.0, True),
        (2714.0, 48.0, 0.0, True), (2756.0, 48.0, 180.0, True), (2888.0, 24.6, 0.0, False),
    ):
        y_ct = port_ground_y(s_ct) if use_port_y else None
        fct = cor.sample(s_ct, lat_ct, y_override=y_ct)
        add_prop("prop_vn_parked_container_tractor", fct["x"], fct["y"], fct["z"], wrap_pi(fct["yaw"] + math.radians(dir_ct)), s_ct)

    for s_bs3, lat_bs3 in ((2264.0, -23.2), (3014.0, 23.2)):
        fbs3 = cor.sample(s_bs3, lat_bs3)
        y_bs3 = cor.nw_face_yaw(s_bs3) if lat_bs3 < 0 else cor.se_face_yaw(s_bs3)
        add_prop("prop_vn_bus_stop_shelter", fbs3["x"], fbs3["y"], fbs3["z"], y_bs3, s_bs3)

    # 5. Street Lamps (Y-arm central median along ALL ml_xalo_km04_west 0..3,680 m, skipping gantries & highmasts!)
    for d_l in (56.0, 92.0, 128.0, 164.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_l)
        add_prop("prop_vn_lamp_y_arm", smp["x"], smp["y"], smp["z"], smp["yaw"], 156.0 + d_l, {"on_median": True})

    s_l = 35.0
    while s_l <= 3680.0:
        in_brk = any((b["s_start_m"] - 6.0) <= s_l <= (b["s_end_m"] + 6.0) for b in median_breaks)
        near_gantry = any(abs(s_l - gs_m) < 16.0 for gs_m in (GANTRY_S, TAN_VAN_GANTRY_S, BRIDGE_GANTRY_S))
        near_hm = any(abs(s_l - hm_s) < 22.0 for hm_s in highmast_s_median)
        if not in_brk and not near_gantry and not near_hm:
            fl = cor.sample(s_l, 0.0)
            add_prop("prop_vn_lamp_y_arm", fl["x"], fl["y"], fl["z"], fl["yaw"], s_l, {"on_median": True})
        s_l += 44.0

    for s_c in range(380, 645, 32):
        fc = cor.sample(float(s_c), 21.3)
        add_prop("prop_vn_lamp_single_curved", fc["x"], fc["y"] + 0.12, fc["z"], cor.yaw_ml, float(s_c))

    for s_c in range(820, 3110, 48):
        sf = float(s_c)
        if any(abs(sf - js) < 28.0 for js in (JCT_2_S, JCT_3_S, JCT_4_S, JCT_5_S, JCT_6_S)):
            continue
        if not (1152.0 <= sf <= 1258.0 or 1894.0 <= sf <= 2026.0 or 2376.0 <= sf <= 2555.0):
            fc_e = cor.sample(sf, 21.4)
            if edge_idx.min_clearance(fc_e["x"], fc_e["z"])[0] >= 1.0:
                add_prop("prop_vn_lamp_single_curved", fc_e["x"], fc_e["y"], fc_e["z"], fc_e["yaw"], sf)
        fc_w = cor.sample(sf, -21.4)
        if edge_idx.min_clearance(fc_w["x"], fc_w["z"])[0] >= 1.0:
            add_prop("prop_vn_lamp_single_curved", fc_w["x"], fc_w["y"], fc_w["z"], wrap_pi(fc_w["yaw"] + math.pi), sf)

    # 6. Roadwork Barriers (South boundary + sr_thong_nhat_w + sr_dt743_tan_van_w + Stage 5 Underpass Stubs + Km 5.2 Frontier!
    #    Stage 4's temporary 5 barriers at s = 4,196 m are cleanly REMOVED!)
    tn_bar = sample_polyline_at_s(meta["tn_cps"], meta["tn_len"] - 10.0)
    for lb in (-3.0, 0.0, 3.0):
        add_prop(
            "prop_vn_roadwork_barrier",
            tn_bar["x"] + tn_bar["rx"] * lb, tn_bar["y"], tn_bar["z"] + tn_bar["rz"] * lb,
            tn_bar["yaw"], JCT_2_S, {"blocks_closed_arm": True, "stub_edge_id": "sr_thong_nhat_w"},
        )

    dt_bar = sample_polyline_at_s(meta["dt743_cps"], meta["dt743_len"] - 10.0)
    for lb in (-3.0, 0.0, 3.0):
        add_prop(
            "prop_vn_roadwork_barrier",
            dt_bar["x"] + dt_bar["rx"] * lb, dt_bar["y"], dt_bar["z"] + dt_bar["rz"] * lb,
            dt_bar["yaw"], JCT_5_S, {"blocks_closed_arm": True, "stub_edge_id": "sr_dt743_tan_van_w"},
        )

    # Stage 5 Underpass Cross-Road Stub Caps (3 barriers on NW Le Van Duyet @ lat=-95 m + 3 on SE QL.51 @ lat=+105 m!)
    for lat_stub, stub_yaw in ((-95.0, cor.se_face_yaw(JCT_7_VUNG_TAU_S)), (105.0, cor.nw_face_yaw(JCT_7_VUNG_TAU_S))):
        for ds_b in (-3.2, 0.0, 3.2):
            fsb = cor.sample(JCT_7_VUNG_TAU_S + ds_b, lat_stub, y_override=VUNG_TAU_GROUND_Y)
            add_prop(
                "prop_vn_roadwork_barrier",
                fsb["x"], VUNG_TAU_GROUND_Y, fsb["z"],
                stub_yaw, JCT_7_VUNG_TAU_S, {"blocks_closed_arm": True, "stub_edge_id": "sr_ql51_levanduyet_underpass"},
            )

    # Final seg_01 Frontier Barriers at s = 5,196 m across ml_ql1a_kcn_bienhoa!
    for lb in (-8.0, -4.0, 0.0, 4.0, 8.0):
        fb = cor.sample(BARRIER_KM05_S, lb)
        add_prop(
            "prop_vn_roadwork_barrier",
            fb["x"], fb["y"], fb["z"],
            fb["yaw"], BARRIER_KM05_S, {"blocks_closed_arm": True, "stub_edge_id": "ml_ql1a_kcn_bienhoa"},
        )

    for lb in (-16.6, -5.0, 0.0, 5.0, 16.6):
        fb = cor.sample(8.0, lb)
        add_prop(
            "prop_vn_roadwork_barrier",
            fb["x"], fb["y"], fb["z"],
            wrap_pi(cor.yaw_ml + math.pi), 8.0, {"blocks_closed_arm": True, "stub_edge_id": "south_boundary"},
        )

    # 7. Continuous VN Utility Poles & Sagging Overhead Power/Telecom Wires (Km 0.00 -> West Approach Km 3.62)
    pole_groups: dict[str, list[tuple[float, float, float, float]]] = {}

    def try_add_pole(gid: str, along_key: float, px: float, py: float, pz: float, yaw_r: float, s_m: float) -> bool:
        if edge_idx.min_clearance(px, pz)[0] < 1.6:
            return False
        for p in props:
            if p["asset"] in (
                "prop_vn_traffic_light", "prop_vn_lamp_single_curved", "prop_vn_utility_pole",
                "prop_vn_bus_stop_shelter", "prop_vn_billboard_truss",
                "prop_vn_billboard_frame_bare", "prop_vn_billboard_safety_mono", "prop_vn_sign_urban_zone",
                "prop_vn_bridge_camera_arm", "prop_vn_parked_chassis_flatbed",
            ):
                if math.hypot(px - p["pos"][0], pz - p["pos"][2]) < 4.5:
                    return False
        for bx, bz, bw, bd, byaw in building_obbs:
            if obb_overlap_sat((px, pz, 1.2, 1.2, 0.0), (bx, bz, bw, bd, byaw), pad=0.6):
                return False
        add_prop("prop_vn_utility_pole", px, py, pz, yaw_r, s_m)
        pole_groups.setdefault(gid, []).append((along_key, px, py, pz))
        return True

    for d_p in (60.0, 96.0, 132.0, 168.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_p)
        try_add_pole("ds13_se", d_p, smp["x"] + smp["rx"] * 9.8, smp["y"], smp["z"] + smp["rz"] * 9.8, smp["yaw"], 156.0 + d_p)

    for s_lo, s_hi, gid in (
        (36.0, 290.0, "xlhn_se_sw"), (575.0, 1130.0, "xlhn_se_mid1"),
        (1268.0, 1875.0, "xlhn_se_mid2"), (2040.0, 2345.0, "xlhn_se_stg3a"),
        (2575.0, 2930.0, "xlhn_se_stg3b"), (2985.0, 3115.0, "xlhn_se_stg3c"),
    ):
        s_p = s_lo
        while s_p <= s_hi:
            if all(abs(s_p - js) >= 24.0 for js in (JCT_2_S, JCT_3_S, JCT_4_S, JCT_5_S, JCT_6_S)):
                fp = cor.sample(s_p, 22.4)
                try_add_pole(gid, s_p, fp["x"], fp["y"], fp["z"], fp["yaw"], s_p)
            s_p += 38.0

    # Stage 4 West Approach SE & NW utility poles (s = 3,215..3,590 m, clear of shops & bridge approach!)
    for s_p in range(3215, 3600, 42):
        sf_p = float(s_p)
        for side_p, gid_p in ((1.0, "xlhn_se_stg4"), (-1.0, "xlhn_nw_stg4")):
            fp = cor.sample(sf_p, side_p * 16.5)
            yw_p = fp["yaw"] if side_p > 0 else wrap_pi(fp["yaw"] + math.pi)
            try_add_pole(gid_p, sf_p, fp["x"], fp["y"], fp["z"], yw_p, sf_p)

    # Stage 5 East-Bank Bien Hoa & Ground Interchange Utility Poles + Sagging Wires (s = 4,240..5,150 m)
    for s_p in range(4240, 4460, 42):
        sf_p = float(s_p)
        for side_p, gid_p in ((1.0, "xlhn_se_stg5a"), (-1.0, "xlhn_nw_stg5a")):
            fp = cor.sample(sf_p, side_p * 17.5)
            yw_p = fp["yaw"] if side_p > 0 else wrap_pi(fp["yaw"] + math.pi)
            try_add_pole(gid_p, sf_p, fp["x"], fp["y"], fp["z"], yw_p, sf_p)
    for s_p in range(4540, 4950, 44):
        sf_p = float(s_p)
        if abs(sf_p - JCT_7_VUNG_TAU_S) < 28.0:
            continue
        for side_p, gid_p in ((1.0, "vt_se_ground"), (-1.0, "vt_nw_ground")):
            fp = cor.sample(sf_p, side_p * 25.0, y_override=VUNG_TAU_GROUND_Y)
            yw_p = fp["yaw"] if side_p > 0 else wrap_pi(fp["yaw"] + math.pi)
            try_add_pole(gid_p, sf_p, fp["x"], VUNG_TAU_GROUND_Y, fp["z"], yw_p, sf_p)
    for s_p in range(4990, 5160, 42):
        sf_p = float(s_p)
        fp = cor.sample(sf_p, -17.5)
        try_add_pole("kcn_nw_stg5", sf_p, fp["x"], fp["y"], fp["z"], wrap_pi(fp["yaw"] + math.pi), sf_p)

    for s_lo, s_hi, gid in (
        (36.0, 742.0, "xlhn_nw_sw"), (818.0, 1345.0, "xlhn_nw_mid1"),
        (1420.0, 1572.0, "xlhn_nw_mid2"), (1640.0, 2325.0, "xlhn_nw_ne1"),
        (2395.0, 2930.0, "xlhn_nw_stg3a"), (2990.0, 3115.0, "xlhn_nw_stg3b"),
    ):
        s_p = s_lo
        while s_p <= s_hi:
            fp = cor.sample(s_p, -22.4)
            try_add_pole(gid, s_p, fp["x"], fp["y"], fp["z"], wrap_pi(fp["yaw"] + math.pi), s_p)
            s_p += 38.0

    for s_p in (1418.0, 1456.0, 1492.0, 1548.0, 1580.0):
        fp = cor.sample(s_p, -57.2, y_override=meta["gara_y"])
        try_add_pole("gara_loop_nw", s_p, fp["x"], fp["y"], fp["z"], wrap_pi(cor.yaw_ml + math.pi), s_p)

    for d_p in (34.0, 70.0, 106.0):
        smp = sample_polyline_at_s(meta["tn_cps"], d_p)
        try_add_pole("tn_n", d_p, smp["x"] + smp["rx"] * 8.6, smp["y"], smp["z"] + smp["rz"] * 8.6, smp["yaw"], JCT_2_S)

    for d_p in (32.0, 68.0, 98.0):
        smp = sample_polyline_at_s(meta["dt743_cps"], d_p)
        try_add_pole("dt743_n", d_p, smp["x"] + smp["rx"] * 8.6, smp["y"], smp["z"] + smp["rz"] * 8.6, smp["yaw"], JCT_5_S)

    overhead_wires: list[dict] = []
    for gid, plist in pole_groups.items():
        plist.sort(key=lambda t: t[0])
        for i in range(len(plist) - 1):
            _, x0, y0, z0 = plist[i]
            _, x1, y1, z1 = plist[i + 1]
            dist = math.hypot(x1 - x0, z1 - z0)
            if not (15.0 <= dist <= 72.0):
                continue
            if any(edge_idx.min_clearance(x0 + (x1 - x0) * u, z0 + (z1 - z0) * u)[0] < 1.0 for u in (0.25, 0.50, 0.75)):
                continue
            overhead_wires.append({
                "mode": "pole_span",
                "bundle": True,
                "p0": [r2(x0), r2(y0), r2(z0)],
                "p1": [r2(x1), r2(y1), r2(z1)],
                "sag_m": r2(clamp(dist * 0.016, 0.35, 0.90)),
            })

    # 8. ALL 10 Authentic PBR Perimeter Fence Styles (Stages 1-3 + Stage 4 West-Bank Port Perimeter!)
    fences: list[dict] = []

    def add_fence(kind: str, pts_xz: list[tuple[float, float]], height_m: float, y_ovr: float | None = None) -> None:
        pts_r = [[r2(p[0]), r2(p[1])] for p in pts_xz]
        for i in range(len(pts_r) - 1):
            ax, az = pts_r[i]
            bx, bz = pts_r[i + 1]
            n_chk = max(2, int(math.ceil(math.hypot(bx - ax, bz - az) / 4.0)))
            for k in range(n_chk + 1):
                u = k / float(n_chk)
                ec, hit = edge_idx.min_clearance(ax + (bx - ax) * u, az + (bz - az) * u)
                if ec < 1.8:
                    raise AssertionError(f"Fence '{kind}' too close to edge '{hit}': clearance={ec:.2f}m (< 1.8m)")
        entry: dict = {"kind": kind, "points_xz": pts_r, "height_m": r2(height_m), "collidable": True}
        if y_ovr is not None:
            entry["y_override"] = r2(y_ovr)
        fences.append(entry)

    gs = meta["gate_sample"]
    gate_l = (gs["x"] - gs["rx"] * 10.8, gs["z"] - gs["rz"] * 10.8)
    gate_r = (gs["x"] + gs["rx"] * 10.8, gs["z"] + gs["rz"] * 10.8)
    add_fence("bxmd_fence", [
        gate_l, cor.xz(156.0, ap_lat - 18.0), cor.xz(108.0, ap_lat - 18.0), cor.xz(40.0, ap_lat - 18.0),
        cor.xz(40.0, ap_lat + 38.0), cor.xz(108.0, ap_lat + 38.0), cor.xz(174.0, ap_lat + 38.0), gate_r,
    ], height_m=2.25, y_ovr=ay)

    hosp_pts = []
    for d_h in (78.0, 102.0, 126.0, 150.0, 174.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_h)
        hosp_pts.append((smp["x"] + smp["rx"] * 12.2, smp["z"] + smp["rz"] * 12.2))
    add_fence("hospital_blue", hosp_pts, height_m=2.40)

    add_fence("metro_green", [cor.xz(s_f, 24.2) for s_f in (436.0, 463.0, 490.0, 517.0, 544.0)], height_m=2.20)

    for s0_y, s1_y, lat_y in (
        (842.0, 858.0, 24.4), (878.0, 940.0, 24.4), (964.0, 990.0, 24.4),
        (846.0, 868.0, -24.4), (888.0, 950.0, -24.4), (974.0, 995.0, -24.4),
    ):
        add_fence("yard_zinc", [cor.xz(s0_y, lat_y), cor.xz(0.5 * (s0_y + s1_y), lat_y), cor.xz(s1_y, lat_y)], height_m=2.40)

    add_fence("picket_green", [cor.xz(s_f, 25.0) for s_f in (1280.0, 1296.0, 1312.0)], height_m=2.15)
    add_fence("picket_green", [cor.xz(s_f, 25.0) for s_f in (1322.0, 1336.0, 1350.0)], height_m=2.15)
    add_fence("blue_grille", [cor.xz(s_f, 25.2) for s_f in (1675.0, 1695.0, 1714.0)], height_m=2.40)
    add_fence("blue_grille", [cor.xz(s_f, 25.2) for s_f in (1728.0, 1746.0, 1765.0)], height_m=2.40)
    add_fence("chevron_hoarding", [cor.xz(s_f, -25.8) for s_f in (1785.0, 1798.0, 1812.0)], height_m=2.60)
    add_fence("chevron_hoarding", [cor.xz(s_f, -25.8) for s_f in (1838.0, 1854.0, 1870.0)], height_m=2.60)
    add_fence("white_precast", [cor.xz(s_f, -25.8) for s_f in (1900.0, 1924.0, 1948.0, 1972.0, 1995.0)], height_m=2.50)

    add_fence("accordion_white", [cor.xz(s_f, 25.4) for s_f in (2112.0, 2130.0, 2148.0)], height_m=2.15)
    add_fence("accordion_white", [cor.xz(s_f, 25.4) for s_f in (2194.0, 2218.0, 2242.0)], height_m=2.15)
    add_fence("accordion_white", [cor.xz(s_f, -25.6) for s_f in (2114.0, 2134.0, 2152.0)], height_m=2.15)
    add_fence("iron_pillar", [cor.xz(s_f, -25.8) for s_f in (2422.0, 2444.0, 2466.0)], height_m=2.30)
    add_fence("iron_pillar", [cor.xz(s_f, -25.8) for s_f in (2534.0, 2560.0, 2586.0, 2616.0)], height_m=2.30)

    # Stage 4 West-Bank Approach & Container Port perimeter walls (Stop 27-31 SE & NW — eliminates bare soil verge!)
    add_fence("yard_zinc", [cor.xz(s_f, 22.6) for s_f in (3255.0, 3268.0, 3278.0)], height_m=2.25)
    add_fence("blue_grille", [cor.xz(s_f, 23.0) for s_f in (3308.0, 3322.0, 3334.0)], height_m=2.30)
    add_fence("iron_pillar", [cor.xz(s_f, 22.8) for s_f in (3366.0, 3380.0, 3392.0)], height_m=2.25)
    add_fence("white_precast", [cor.xz(s_f, 20.5) for s_f in (3485.0, 3530.0, 3575.0)], height_m=2.40)
    add_fence("yard_zinc", [cor.xz(s_f, -22.6) for s_f in (3262.0, 3276.0, 3286.0)], height_m=2.25)
    add_fence("blue_grille", [cor.xz(s_f, -22.8) for s_f in (3318.0, 3330.0, 3342.0)], height_m=2.30)
    add_fence("iron_pillar", [cor.xz(s_f, -20.5) for s_f in (3435.0, 3480.0, 3525.0)], height_m=2.30)

    # Stage 5 East-Bank Bien Hoa & KCN Bien Hoa Perimeter Fences (Stop 37-38 SE/NW verge + Stop 46 NW KCN wall!)
    add_fence("picket_green", [cor.xz(s_f, 20.4) for s_f in (4228.0, 4260.0, 4294.0)], height_m=2.10)
    add_fence("iron_pillar", [cor.xz(s_f, -20.8) for s_f in (4232.0, 4262.0, 4292.0)], height_m=2.20)
    add_fence("picket_green", [cor.xz(s_f, 22.8) for s_f in (4308.0, 4340.0, 4372.0)], height_m=2.15)
    add_fence("white_precast", [cor.xz(s_f, -24.5) for s_f in (5025.0, 5055.0, 5085.0)], height_m=2.35)
    add_fence("iron_pillar", [cor.xz(s_f, -32.5) for s_f in (5145.0, 5175.0, 5205.0)], height_m=2.30)

    # 9. Precast MSE Concrete Retaining Walls (Stg1 Ham Chui + Stg3 Cau Vuot Tan Van + Stg5 Cau Vuot Nga Tu Vung Tau Ramps!)
    retaining_walls: list[dict] = []
    for side_rw, rw_id in ((1, "ham_chui_mse_se"), (-1, "ham_chui_mse_nw")):
        lat_rw = side_rw * 12.10
        rw_pts4, rw_xz = [], []
        for k in range(15):
            sk = 415.0 + 140.0 * (k / 14.0)
            taper = min(smoothstep((sk - 415.0) / 18.0), smoothstep((555.0 - sk) / 18.0))
            hk = 0.85 + 1.50 * taper
            f = cor.sample(sk, lat_rw)
            rw_pts4.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), r2(hk)])
            rw_xz.append([r2(f["x"]), r2(f["z"])])
        retaining_walls.append({
            "id": rw_id, "kind": "mse_concrete", "s_start_m": 415.0, "s_end_m": 555.0, "side": side_rw,
            "height_m": 2.35, "thickness_m": 0.50, "has_railing": True, "y_anchor": "base",
            "collidable": True, "pts": rw_pts4, "points_xz": rw_xz,
        })

    for side_rw, rw_id in ((1, "cau_vuot_tan_van_mse_se"), (-1, "cau_vuot_tan_van_mse_nw")):
        lat_rw = side_rw * 12.10
        rw_pts4, rw_xz = [], []
        n_rw = 24
        for k in range(n_rw + 1):
            sk = 2600.0 + 340.0 * (k / float(n_rw))
            f = cor.sample(sk, lat_rw)
            top_y = f["y"] + 0.16
            low_y = min(f["y"] - 0.85, max(2.75, dem.sample(f["x"], f["z"]) - 0.35))
            hk = clamp(top_y - low_y, 0.90, 6.80)
            rw_pts4.append([r2(f["x"]), r2(top_y), r2(f["z"]), r2(hk)])
            rw_xz.append([r2(f["x"]), r2(f["z"])])
        retaining_walls.append({
            "id": rw_id, "kind": "mse_concrete", "s_start_m": 2600.0, "s_end_m": 2940.0, "side": side_rw,
            "height_m": 5.20, "thickness_m": 0.50, "has_railing": True, "y_anchor": "top",
            "collidable": True, "pts": rw_pts4, "points_xz": rw_xz,
        })

    # Stage 5 Top-Anchored Precast MSE Retaining Walls along SW Flyover Ramp (4,528..4,642 m) & NE Descent Ramp (4,938..4,978 m)!
    for rw_prefix, s_rw0, s_rw1, n_rw in (
        ("vungtau_sw_ramp_mse", 4528.0, 4642.0, 12),
        ("vungtau_ne_ramp_mse", 4938.0, 4978.0, 6),
    ):
        for side_rw, s_lbl in ((1, "se"), (-1, "nw")):
            lat_rw = side_rw * 11.90
            rw_pts4, rw_xz = [], []
            for k in range(n_rw + 1):
                sk = s_rw0 + (s_rw1 - s_rw0) * (k / float(n_rw))
                f = cor.sample(sk, lat_rw)
                top_y = f["y"] + 0.14
                hk = clamp(top_y - (VUNG_TAU_GROUND_Y - 0.35), 1.10, 6.20)
                rw_pts4.append([r2(f["x"]), r2(top_y), r2(f["z"]), r2(hk)])
                rw_xz.append([r2(f["x"]), r2(f["z"])])
            retaining_walls.append({
                "id": f"{rw_prefix}_{s_lbl}", "kind": "mse_concrete", "s_start_m": s_rw0, "s_end_m": s_rw1,
                "side": side_rw, "height_m": 5.40, "thickness_m": 0.50, "has_railing": True, "y_anchor": "top",
                "collidable": True, "pts": rw_pts4, "points_xz": rw_xz,
            })

    # 10. Road Details (lane_arrows, stop_lines, box_junctions, bay_markings, storm_grates)
    lane_arrows: list[dict] = []
    arrow_specs = [
        (308.0, 2.55, 0.0, "straight"), (308.0, 6.05, 0.0, "straight"),
        (308.0, 9.55, 0.0, "straight_right"), (308.0, 16.60, 0.0, "straight_right"),
        (382.0, -2.55, math.pi, "left"), (382.0, -6.05, math.pi, "straight"), (382.0, -9.55, math.pi, "straight"),
        (742.0, 2.55, 0.0, "left"), (742.0, 6.05, 0.0, "straight"),
        (742.0, 9.55, 0.0, "straight"), (742.0, 16.60, 0.0, "straight"),
        (818.0, -2.55, math.pi, "straight"), (818.0, -6.05, math.pi, "straight"),
        (818.0, -9.55, math.pi, "straight_right"), (818.0, -16.60, math.pi, "straight_right"),
        (1354.0, 2.55, 0.0, "left"), (1354.0, 6.05, 0.0, "straight"), (1354.0, 9.55, 0.0, "straight"),
        (1416.0, -2.55, math.pi, "straight"), (1416.0, -6.05, math.pi, "straight"), (1416.0, -9.55, math.pi, "straight_right"),
        (1574.0, 2.55, 0.0, "left"), (1574.0, 6.05, 0.0, "straight"), (1574.0, 9.55, 0.0, "straight"),
        (1636.0, -2.55, math.pi, "straight"), (1636.0, -6.05, math.pi, "straight"), (1636.0, -9.55, math.pi, "straight_right"),
        (2326.0, 2.55, 0.0, "left"), (2326.0, 6.05, 0.0, "straight"), (2326.0, 9.55, 0.0, "straight"),
        (2394.0, -2.55, math.pi, "straight"), (2394.0, -6.05, math.pi, "straight"), (2394.0, -9.55, math.pi, "straight_right"),
        (2928.0, 2.55, 0.0, "straight"), (2928.0, 6.05, 0.0, "straight"), (2928.0, 9.55, 0.0, "straight_right"),
        (2992.0, -2.55, math.pi, "left"), (2992.0, -6.05, math.pi, "straight"), (2992.0, -9.55, math.pi, "straight"),
        # Stage 4 Bridge Approach Straight Lane Arrows (s = 3,665 m)
        (3665.0, 2.55, 0.0, "straight"), (3665.0, 6.05, 0.0, "straight"), (3665.0, 9.55, 0.0, "straight"),
        # Stage 5 Flyover Approach & QL.1A Straight Lane Arrows (s = 4,580 m & s = 5,110 m)
        (4580.0, 2.55, 0.0, "straight"), (4580.0, 6.05, 0.0, "straight"), (4580.0, 9.55, 0.0, "straight"),
        (5110.0, 2.55, 0.0, "straight"), (5110.0, 6.05, 0.0, "straight"), (5110.0, 9.55, 0.0, "straight_right"),
    ]
    for sa, la, dyaw, ka in arrow_specs:
        fa = cor.sample(sa, la)
        lane_arrows.append({"pos": [r2(fa["x"]), r2(fa["y"]), r2(fa["z"])], "yaw_rad": r4(wrap_pi(fa["yaw"] + dyaw)), "kind": ka})

    # Stage 5 Ground-Level Nga Tu Vung Tau Approach Arrows (Y = 6.20 m)
    for sa, la, dyaw, ka in (
        (4756.0, 16.8, 0.0, "straight"), (4756.0, 20.2, 0.0, "straight_right"),
        (4824.0, -16.8, math.pi, "straight"), (4824.0, -20.2, math.pi, "straight_right"),
    ):
        fa = cor.sample(sa, la, y_override=VUNG_TAU_GROUND_Y)
        lane_arrows.append({"pos": [r2(fa["x"]), r2(VUNG_TAU_GROUND_Y), r2(fa["z"])], "yaw_rad": r4(wrap_pi(fa["yaw"] + dyaw)), "kind": ka})

    stop_lines: list[dict] = []
    for ssl, lsl, wsl, dyaw, y_sl in (
        (326.0, 5.90, 10.2, 0.0, None), (364.0, -5.90, 10.2, math.pi, None),
        (761.0, 5.90, 10.2, 0.0, None), (761.0, 16.60, 6.8, 0.0, None),
        (799.0, -5.90, 10.2, math.pi, None), (799.0, -16.60, 6.8, math.pi, None),
        (1370.0, 5.90, 10.2, 0.0, None), (1400.0, -5.90, 10.2, math.pi, None),
        (1590.0, 5.90, 10.2, 0.0, None), (1620.0, -5.90, 10.2, math.pi, None),
        (2343.0, 5.90, 10.2, 0.0, None), (2377.0, -5.90, 10.2, math.pi, None),
        (2945.0, 5.90, 10.2, 0.0, None), (2975.0, -5.90, 10.2, math.pi, None),
        (4773.0, 18.50, 7.2, 0.0, VUNG_TAU_GROUND_Y), (4807.0, -18.50, 7.2, math.pi, VUNG_TAU_GROUND_Y),
    ):
        fsl = cor.sample(ssl, lsl, y_override=y_sl)
        stop_lines.append({"pos": [r2(fsl["x"]), r2(fsl["y"]), r2(fsl["z"])], "yaw_rad": r4(wrap_pi(fsl["yaw"] + dyaw)), "w": r2(wsl), "s_m": r2(ssl)})

    box_junctions: list[dict] = []
    for s_bj in (JCT_1_S, JCT_2_S, JCT_3_S, JCT_4_S, JCT_5_S, JCT_6_S):
        fbj = cor.sample(s_bj, 0.0)
        box_junctions.append({"pos": [r2(fbj["x"]), r2(fbj["y"]), r2(fbj["z"])], "yaw_rad": r4(fbj["yaw"]), "w": 21.4, "l": 16.0})
    for lat_bj in (-18.5, 18.5):
        fbj = cor.sample(JCT_7_VUNG_TAU_S, lat_bj, y_override=VUNG_TAU_GROUND_Y)
        box_junctions.append({"pos": [r2(fbj["x"]), r2(VUNG_TAU_GROUND_Y), r2(fbj["z"])], "yaw_rad": r4(flyover_yaw), "w": 7.6, "l": 12.0})

    ap_bay_yaw = yaw_from_tangent(ML_RIGHT_X, ML_RIGHT_Z)
    tb_x, tb_z = cor.xz(108.0, ap_lat + 7.2)
    hb_x, hb_z = cor.xz(108.0, ap_lat - 7.2)
    gp = meta["gara_pit"]
    hp = meta["hp_pad"]
    nd = meta["nd_pad"]
    bhf = meta["bh_fuel_pad"]
    bhr = meta["bh_rest_pad"]
    bay_markings = [
        {"pos": [r2(tb_x), r2(ay), r2(tb_z)], "yaw_rad": r4(ap_bay_yaw), "w": 84.0, "l": 7.6},
        {"pos": [r2(hb_x), r2(ay), r2(hb_z)], "yaw_rad": r4(wrap_pi(ap_bay_yaw + math.pi)), "w": 84.0, "l": 7.6},
        {"pos": [r2(gp["x"]), r2(gp["y"]), r2(gp["z"])], "yaw_rad": r4(cor.yaw_ml), "w": 5.4, "l": 18.0},
        {"pos": [r2(hp["x"]), r2(hp["y"]), r2(hp["z"])], "yaw_rad": r4(cor.yaw_ml), "w": 5.6, "l": 18.0},
        {"pos": [r2(nd["x"]), r2(nd["y"]), r2(nd["z"])], "yaw_rad": r4(nd["yaw"]), "w": 5.6, "l": 18.0},
        {"pos": [r2(bhf["x"]), r2(bhf["y"]), r2(bhf["z"])], "yaw_rad": r4(bhf["yaw"]), "w": 5.6, "l": 18.0},
        {"pos": [r2(bhr["x"]), r2(bhr["y"]), r2(bhr["z"])], "yaw_rad": r4(bhr["yaw"]), "w": 5.8, "l": 20.0},
    ]

    storm_grates: list[dict] = []
    for s_g in range(45, 3120, 64):
        sf = float(s_g)
        if any(abs(sf - js) < 25.0 for js in (JCT_1_S, JCT_2_S, JCT_3_S, JCT_4_S, JCT_5_S, JCT_6_S)):
            continue
        for lg in (-19.9, -10.9, 10.9, 19.9):
            fg = cor.sample(sf, lg)
            storm_grates.append({"pos": [r2(fg["x"]), r2(fg["y"]), r2(fg["z"])], "yaw_rad": r4(fg["yaw"])})
    for s_g in list(range(3230, 3680, 64)) + list(range(4220, 4620, 64)) + list(range(4980, 5175, 64)):
        sf = float(s_g)
        for lg in (-10.9, 10.9):
            fg = cor.sample(sf, lg)
            storm_grates.append({"pos": [r2(fg["x"]), r2(fg["y"]), r2(fg["z"])], "yaw_rad": r4(fg["yaw"])})

    road_details = {
        "lane_arrows": lane_arrows,
        "stop_lines": stop_lines,
        "box_junctions": box_junctions,
        "bay_markings": bay_markings,
        "storm_grates": storm_grates,
    }
    return props, crosswalks, median_breaks, overhead_wires, fences, {"retaining_walls": retaining_walls, "road_details": road_details}


def build_foliage(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    building_obbs: list[tuple[float, float, float, float, float]],
    props: list[dict],
    meta: dict,
    rng: random.Random,
    rng_km03: random.Random,
    rng_km04: random.Random,
    rng_km05: random.Random,
) -> list[dict]:
    """Place ALL 11 lush 3D tropical foliage GLBs across 5.20 km (incl. Stage 5 tree_vn_terminalia_canopy!)."""
    foliage: list[dict] = []
    first_path_emitted: set[str] = set()

    def try_add(
        x: float,
        z: float,
        y_ref: float,
        asset: str,
        s_m: float,
        min_road_clear: float = 2.6,
        min_tree_sp: float = 5.5,
        sc_lo: float = 0.88,
        sc_hi: float = 1.22,
        ignore_building_pad: float = 0.8,
        y_exact: float | None = None,
        yaw_override: float | None = None,
        r_src: random.Random | None = None,
    ) -> bool:
        rr = r_src if r_src is not None else rng
        ec, _ = edge_idx.min_clearance(x, z)
        if ec < min_road_clear:
            return False
        box_sz = (
            10.0 if asset == "kit_vn_riverbank_treeline_grove"
            else (9.0 if asset == "forest_vn_hill_grove" else (1.3 if asset.startswith("shrub_") else 2.2))
        )
        for bx, bz, bw, bd, byaw in building_obbs:
            if obb_overlap_sat((x, z, box_sz, box_sz, 0.0), (bx, bz, bw, bd, byaw), pad=ignore_building_pad):
                return False
        for p in props:
            if p["asset"] in (
                "prop_vn_traffic_light", "prop_vn_utility_pole", "prop_vn_lamp_single_curved",
                "prop_vn_bus_stop_shelter", "prop_vn_billboard_truss",
                "prop_vn_billboard_frame_bare", "prop_vn_billboard_safety_mono",
                "prop_vn_sign_urban_zone", "prop_vn_reach_stacker_port", "prop_vn_parked_container_tractor",
                "prop_vn_twin_billboard_eastbank", "prop_vn_bridge_camera_arm", "prop_vn_parked_chassis_flatbed",
            ):
                if math.hypot(x - p["pos"][0], z - p["pos"][2]) < 3.4:
                    return False
        for prev in foliage:
            if math.hypot(x - prev["pos"][0], z - prev["pos"][2]) < min_tree_sp:
                return False

        if y_exact is not None:
            yg = y_exact
        else:
            y_dem = dem.sample(x, z)
            if s_m > STAGE2_END_S:
                t_sh = smoothstep(clamp((ec - 3.0) / 18.0, 0.0, 1.0))
                yg = y_ref * (1.0 - t_sh) + y_dem * t_sh
                yg = max(WATER_Y_M + 0.35, yg)
            else:
                yg = y_ref if ec < 10.0 else (y_ref * 0.45 + y_dem * 0.55)
                yg = max(WATER_Y_M + 0.35, yg)
        sc = round(rr.uniform(sc_lo, sc_hi), 2)
        sy = round(sc * rr.uniform(0.92, 1.12), 2)
        yw = wrap_pi(yaw_override) if yaw_override is not None else wrap_pi(rr.uniform(-math.pi, math.pi))
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(x), r2(yg), r2(z)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [sc, sy, sc],
            "s_m": r2(s_m),
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        foliage.append(item)
        return True

    # =========================================================================
    # STAGE 1 + STAGE 2 FOLIAGE (Km 0.00 - Km 2.10 — Preserved 100%)
    # =========================================================================
    ay = meta["apron_y"]
    ap_lat = meta["apron_lat"]
    conical_placed = 0
    for i in range(16):
        s_sh = 60.0 + i * 6.0
        x, z = cor.xz(s_sh, ap_lat - 14.8)
        if try_add(x, z, ay, "shrub_vn_conical_bxmd", s_sh, min_road_clear=2.0, min_tree_sp=3.2, sc_lo=0.92, sc_hi=1.08, y_exact=ay):
            conical_placed += 1
    assert conical_placed == 16, f"Expected 16 shrub_vn_conical_bxmd, got {conical_placed}"

    for sc_s, lc_s in (
        (43.0, ap_lat - 12.0), (43.0, ap_lat + 2.0), (43.0, ap_lat + 16.0), (54.0, ap_lat + 28.0),
        (162.0, ap_lat + 28.0), (170.0, ap_lat + 18.0), (76.0, ap_lat - 23.0), (134.0, ap_lat - 23.0),
    ):
        x, z = cor.xz(sc_s, lc_s)
        try_add(x, z, ay, "tree_vn_oil_shade", sc_s, min_road_clear=2.6, min_tree_sp=5.5, y_exact=ay)

    for sc_p, lc_p in (
        (60.0, ap_lat + 20.0), (156.0, ap_lat + 20.0), (62.0, ap_lat - 22.0),
        (106.0, ap_lat - 22.0), (150.0, ap_lat - 22.0), (198.0, ap_lat + 15.0),
    ):
        x, z = cor.xz(sc_p, lc_p)
        try_add(x, z, ay, "tree_vn_royal_palm", sc_p, min_road_clear=2.6, min_tree_sp=5.0, y_exact=ay)

    for d_t in (46.0, 74.0, 104.0, 134.0, 162.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_t)
        try_add(smp["x"] - smp["rx"] * 12.0, smp["z"] - smp["rz"] * 12.0, smp["y"], "tree_vn_oil_shade" if int(d_t) % 2 == 0 else "tree_vn_royal_palm", 156.0 + d_t, min_road_clear=3.0)
        try_add(smp["x"] + smp["rx"] * 16.5, smp["z"] + smp["rz"] * 16.5, smp["y"], "tree_vn_oil_shade", 156.0 + d_t, min_road_clear=3.0)
        try_add(smp["x"] - smp["rx"] * 10.6, smp["z"] - smp["rz"] * 10.6, smp["y"], "shrub_vn_bougainvillea", 156.0 + d_t, min_road_clear=2.2, min_tree_sp=3.5)

    for s_t in range(42, 832, 24):
        sf = float(s_t)
        if abs(sf - JCT_2_S) < 22.0:
            continue
        f_nw = cor.sample(sf, -23.4)
        if (s_t // 24) % 3 == 0:
            try_add(f_nw["x"], f_nw["z"], f_nw["y"], "shrub_vn_bougainvillea", sf, min_road_clear=2.1, min_tree_sp=3.4, ignore_building_pad=0.2)
        else:
            ft = "tree_vn_oil_shade" if rng.random() < 0.70 else "tree_vn_royal_palm"
            try_add(f_nw["x"], f_nw["z"], f_nw["y"], ft, sf, min_road_clear=2.6, min_tree_sp=6.2, ignore_building_pad=0.3)

    for s_bg in range(44, 2040, 38):
        if any(abs(s_bg - js) < 26.0 for js in (JCT_2_S, JCT_3_S, JCT_4_S)):
            continue
        for lat_try in (-23.0, -35.8, -39.5, 23.2, 26.5):
            f = cor.sample(float(s_bg), lat_try)
            if try_add(f["x"], f["z"], f["y"], "shrub_vn_bougainvillea", float(s_bg), min_road_clear=2.1, min_tree_sp=3.6, sc_lo=0.90, sc_hi=1.18, ignore_building_pad=0.2):
                break

    for s_mv in range(255, 405, 18):
        for lat_mv in (38.0, 52.0):
            f = cor.sample(float(s_mv), lat_mv + rng.uniform(-3.0, 4.0))
            ft = "tree_vn_oil_shade" if rng.random() < 0.70 else "tree_vn_royal_palm"
            try_add(f["x"], f["z"], f["y"], ft, float(s_mv), min_road_clear=4.2, min_tree_sp=7.2, sc_lo=1.02, sc_hi=1.35, ignore_building_pad=1.2)

    for s_lo, s_hi in ((44, 285), (568, 1040)):
        for s_t in range(s_lo, s_hi, 26):
            sf = float(s_t)
            if abs(sf - JCT_2_S) < 24.0:
                continue
            f_se = cor.sample(sf, 23.6 if sf < 680.0 else 25.5)
            ft = "tree_vn_oil_shade" if rng.random() < 0.65 else "tree_vn_royal_palm"
            try_add(f_se["x"], f_se["z"], f_se["y"], ft, sf, min_road_clear=2.6, min_tree_sp=6.2, ignore_building_pad=0.4)

    for side_tn in (-1, 1):
        for d_t in (32.0, 62.0, 94.0):
            smp = sample_polyline_at_s(meta["tn_cps"], d_t)
            try_add(smp["x"] + smp["rx"] * (side_tn * 10.2), smp["z"] + smp["rz"] * (side_tn * 10.2), smp["y"], "tree_vn_oil_shade", JCT_2_S, min_road_clear=2.8, min_tree_sp=6.0)

    for sc_d, lc_d, asset_d in (
        (1172.0, 36.0, "tree_vn_royal_palm"), (1198.0, 36.0, "tree_vn_royal_palm"),
        (1206.0, 44.0, "shrub_vn_bougainvillea"), (1206.0, 52.0, "tree_vn_royal_palm"),
        (1206.0, 60.0, "shrub_vn_bougainvillea"), (1206.0, 68.0, "tree_vn_royal_palm"),
        (1170.0, 56.0, "tree_vn_banyan_dense"), (1240.0, 56.0, "tree_vn_banyan_dense"),
    ):
        x, z = cor.xz(sc_d, lc_d)
        try_add(x, z, meta["dh_y"], asset_d, sc_d, min_road_clear=2.5, min_tree_sp=4.5, y_exact=meta["dh_y"])

    for s_f in range(1055, 1480, 26):
        for lat_f in (62.0, 92.0, 122.0, 150.0):
            sf = float(s_f) + rng.uniform(-5.0, 5.0)
            lf = lat_f + rng.uniform(-6.0, 6.0)
            f = cor.sample(sf, lf)
            try_add(f["x"], f["z"], f["y"], "forest_vn_hill_grove", sf, min_road_clear=7.0, min_tree_sp=18.5, sc_lo=0.95, sc_hi=1.28, ignore_building_pad=1.5)
        fb = cor.sample(float(s_f) + 12.0, 52.0 + rng.uniform(-3.0, 6.0))
        try_add(fb["x"], fb["z"], fb["y"], "tree_vn_banyan_dense", float(s_f), min_road_clear=4.5, min_tree_sp=9.5, sc_lo=0.95, sc_hi=1.22)

    for s_cp, lat_cp in (
        (1345.0, -34.0), (1418.0, -39.0), (1438.0, -40.0), (1462.0, -38.0),
        (1504.0, -35.0), (1536.0, -35.0), (1564.0, -39.0), (1622.0, -38.0),
        (1662.0, -36.0), (1778.0, -34.0), (1890.0, -34.0), (1990.0, -34.0),
    ):
        f = cor.sample(s_cp, lat_cp)
        try_add(f["x"], f["z"], f["y"], "tree_vn_coconut_palm", s_cp, min_road_clear=2.8, min_tree_sp=6.5, sc_lo=0.92, sc_hi=1.18)

    for s_cp in (2024.0, 2038.0, 2052.0, 2066.0, 2080.0, 2094.0):
        f = cor.sample(s_cp, -25.5)
        try_add(f["x"], f["z"], f["y"], "tree_vn_coconut_palm", s_cp, min_road_clear=2.8, min_tree_sp=7.5, sc_lo=0.95, sc_hi=1.18)

    for s_bn in range(1500, 1940, 26):
        sf = float(s_bn)
        f1 = cor.sample(sf, 26.5 if (1775 <= s_bn <= 1875) else 52.0)
        try_add(f1["x"], f1["z"], f1["y"], "tree_vn_banyan_dense", sf, min_road_clear=3.5, min_tree_sp=9.0, sc_lo=0.95, sc_hi=1.24)
        if s_bn % 52 == 0:
            f2 = cor.sample(sf + 10.0, 96.0 + rng.uniform(-6.0, 8.0))
            try_add(f2["x"], f2["z"], f2["y"], "forest_vn_hill_grove", sf, min_road_clear=7.0, min_tree_sp=19.0, sc_lo=0.95, sc_hi=1.26)

    for s_st in range(1065, 2025, 32):
        sf = float(s_st)
        if any(abs(sf - js) < 24.0 for js in (JCT_3_S, JCT_4_S)):
            continue
        for side_st in (-1, 1):
            if side_st > 0 and (1152.0 <= sf <= 1258.0 or 1892.0 <= sf <= 2026.0):
                continue
            fs = cor.sample(sf, side_st * 24.5)
            ft = "tree_vn_banyan_dense" if (s_st % 64 == 0) else ("tree_vn_coconut_palm" if (s_st % 96 == 0) else ("tree_vn_royal_palm" if (s_st % 160 == 0) else "tree_vn_oil_shade"))
            try_add(fs["x"], fs["z"], fs["y"], ft, sf, min_road_clear=2.8, min_tree_sp=7.8, sc_lo=0.90, sc_hi=1.18, ignore_building_pad=0.4)

    for side_bk in (-1, 1):
        for s_bk in range(25, 1055, 28):
            sf = float(s_bk)
            for tier_lat, asset_bk, sp_bk in (
                (54.0, "tree_vn_oil_shade" if (s_bk % 56 == 0) else "tree_vn_banyan_dense", 9.5),
                (76.0, "tree_vn_coconut_palm" if (s_bk % 56 == 0) else "tree_vn_royal_palm", 10.5),
                (96.0, "forest_vn_hill_grove", 20.0),
                (136.0, "forest_vn_hill_grove", 22.0),
            ):
                f = cor.sample(sf + rng.uniform(-5.0, 5.0), side_bk * (tier_lat + rng.uniform(-5.0, 7.0)))
                try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.32, ignore_building_pad=1.5)

    for s_bk in range(1075, 2090, 36):
        sf = float(s_bk)
        for lat_bk, asset_bk, sp_bk in (
            (-60.0, "tree_vn_banyan_dense" if (s_bk % 72 == 0) else "tree_vn_coconut_palm", 10.0),
            (-94.0, "forest_vn_hill_grove", 20.0),
            (-144.0, "forest_vn_hill_grove", 22.0),
        ):
            f = cor.sample(sf + rng.uniform(-5.0, 5.0), lat_bk + rng.uniform(-5.0, 5.0))
            try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.30, ignore_building_pad=1.5)
        if s_bk >= 1490:
            for lat_bk, asset_bk, sp_bk in (
                (60.0, "tree_vn_banyan_dense" if (s_bk % 72 == 0) else "tree_vn_oil_shade", 10.0),
                (104.0, "forest_vn_hill_grove", 20.0),
                (146.0, "forest_vn_hill_grove", 22.0),
            ):
                f = cor.sample(sf + rng.uniform(-5.0, 5.0), lat_bk + rng.uniform(-5.0, 5.0))
                try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.30, ignore_building_pad=1.5)

    # =========================================================================
    # STAGE 3 FOLIAGE (Km 2.10 - Km 3.20 — Preserved 100%, temp Km 3.20 end screen removed!)
    # =========================================================================
    for s_rp in (2118.0, 2134.0, 2150.0, 2166.0, 2182.0, 2198.0):
        f = cor.sample(s_rp, -24.0)
        try_add(f["x"], f["z"], f["y"], "tree_vn_royal_palm", s_rp, min_road_clear=2.6, min_tree_sp=6.5, sc_lo=0.95, sc_hi=1.18, r_src=rng_km03)

    hedge_specs = [
        (2418.0, -23.0), (2434.0, -23.0), (2454.0, -23.0), (2476.0, -23.0), (2496.0, -23.0),
        (2538.0, -23.2), (2564.0, -23.2), (2592.0, -23.2), (2622.0, -23.2),
        (2718.0, 24.0), (2738.0, 24.0), (2758.0, 24.0), (2778.0, 24.0), (2798.0, 24.0), (2818.0, 24.0),
        (2866.0, -23.5), (2894.0, -23.5), (2994.0, -23.5), (3026.0, -23.5),
    ]
    for s_hg, lat_hg in hedge_specs:
        fh = cor.sample(s_hg, lat_hg)
        yh = cor.nw_face_yaw(s_hg) if lat_hg < 0 else cor.se_face_yaw(s_hg)
        try_add(
            fh["x"], fh["z"], fh["y"], "shrub_vn_highway_hedge", s_hg,
            min_road_clear=2.2, min_tree_sp=4.5, sc_lo=0.94, sc_hi=1.08,
            ignore_building_pad=0.3, yaw_override=yh, r_src=rng_km03,
        )

    tamarind_spots = [
        (2426.0, -25.0), (2460.0, -25.2), (2502.0, -25.0), (2544.0, -25.2), (2582.0, -25.2), (2614.0, -25.2),
        (2656.0, -25.5), (2716.0, -25.5), (2760.0, -25.5), (2828.0, -25.5), (2876.0, -25.5), (2916.0, -25.5),
        (2992.0, -25.5), (3024.0, -25.5), (3060.0, -25.5), (3098.0, -25.5), (3134.0, -25.5), (3168.0, -25.5),
        (2988.0, 25.0), (3014.0, 25.0), (3042.0, 25.2), (3074.0, 25.2), (3104.0, 25.2), (3136.0, 25.2), (3166.0, 25.5),
    ]
    for s_tm, lat_tm in tamarind_spots:
        ftm = cor.sample(s_tm, lat_tm)
        try_add(
            ftm["x"], ftm["z"], ftm["y"], "tree_vn_tamarind_overhang", s_tm,
            min_road_clear=2.8, min_tree_sp=8.2, sc_lo=0.92, sc_hi=1.16,
            ignore_building_pad=0.4, r_src=rng_km03,
        )

    for side_d in (-1, 1):
        for d_t in (34.0, 68.0, 96.0):
            smp = sample_polyline_at_s(meta["dt743_cps"], d_t)
            try_add(
                smp["x"] + smp["rx"] * (side_d * 10.4), smp["z"] + smp["rz"] * (side_d * 10.4), smp["y"],
                "tree_vn_tamarind_overhang" if int(d_t) % 2 == 0 else "tree_vn_oil_shade",
                JCT_5_S, min_road_clear=2.8, min_tree_sp=7.5, r_src=rng_km03,
            )

    for s_bk in range(2115, 3195, 34):
        sf = float(s_bk)
        for lat_bk, asset_bk, sp_bk in (
            (-54.0, "tree_vn_banyan_dense" if (s_bk % 68 == 0) else "tree_vn_tamarind_overhang", 10.5),
            (-92.0, "forest_vn_hill_grove", 20.0),
            (-148.0, "forest_vn_hill_grove", 22.0),
        ):
            f = cor.sample(sf + rng_km03.uniform(-5.0, 5.0), lat_bk + rng_km03.uniform(-5.0, 5.0))
            try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.28, ignore_building_pad=1.5, r_src=rng_km03)

        if s_bk < 2520 or s_bk > 2940:
            for lat_bk, asset_bk, sp_bk in (
                (56.0, "tree_vn_banyan_dense" if (s_bk % 68 == 0) else "tree_vn_coconut_palm", 10.5),
                (102.0, "forest_vn_hill_grove", 20.0),
                (148.0, "forest_vn_hill_grove", 22.0),
            ):
                f = cor.sample(sf + rng_km03.uniform(-5.0, 5.0), lat_bk + rng_km03.uniform(-5.0, 5.0))
                try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.28, ignore_building_pad=1.5, r_src=rng_km03)
        else:
            if s_bk in (2760, 2796, 2834, 2868):
                f = cor.sample(sf, 102.0)
                try_add(f["x"], f["z"], port_ground_y(sf), "tree_vn_royal_palm", sf, min_road_clear=5.0, min_tree_sp=8.0, sc_lo=0.95, sc_hi=1.20, y_exact=port_ground_y(sf), r_src=rng_km03)

    # =========================================================================
    # STAGE 4 FOLIAGE (Km 3.20 - Km 4.20: West Approach shade trees + Lush Riverbank Treeline Groves
    #                  lining BOTH Upstream NW & Downstream SE banks of Song Dong Nai + East-Bank Horizon!)
    # =========================================================================
    # (a) West Approach roadside shade trees & highway hedges (stop hedges at s=3,540 before steep bridge embankment!)
    for s_h4 in range(3218, 3542, 22):
        sf_h = float(s_h4)
        for side_h in (-1.0, 1.0):
            fh4 = cor.sample(sf_h, side_h * 16.4)
            yh4 = cor.nw_face_yaw(sf_h) if side_h < 0 else cor.se_face_yaw(sf_h)
            ash = "shrub_vn_bougainvillea" if (s_h4 % 44 == 0) else "shrub_vn_highway_hedge"
            y_h4 = max(WATER_Y_M + 0.45, min(fh4["y"], dem.sample(fh4["x"], fh4["z"])) - 0.12)
            try_add(
                fh4["x"], fh4["z"], y_h4, ash, sf_h,
                min_road_clear=2.2, min_tree_sp=4.2, sc_lo=0.92, sc_hi=1.14,
                ignore_building_pad=0.3, y_exact=y_h4, yaw_override=yh4, r_src=rng_km04,
            )

    for s_w4 in range(3210, 3670, 26):
        sf = float(s_w4)
        for side_w in (-1.0, 1.0):
            lat_t = side_w * 18.2
            ft = cor.sample(sf, lat_t)
            asset_t = "tree_vn_tamarind_overhang" if (s_w4 % 52 == 0) else ("tree_vn_royal_palm" if (s_w4 % 78 == 0) else "tree_vn_oil_shade")
            y_w4 = max(WATER_Y_M + 0.45, min(ft["y"], dem.sample(ft["x"], ft["z"])) - 0.25) if sf >= 3520.0 else None
            try_add(
                ft["x"], ft["z"], ft["y"] if y_w4 is None else y_w4, asset_t, sf,
                min_road_clear=3.0, min_tree_sp=7.8, sc_lo=0.92, sc_hi=1.20,
                ignore_building_pad=0.5, y_exact=y_w4, r_src=rng_km04,
            )
        # Belt 2-3 West Approach green backdrop
        for lat_bk, asset_bk, sp_bk in (
            (-52.0, "tree_vn_banyan_dense", 11.0),
            (-104.0, "forest_vn_hill_grove", 22.0),
            (50.0, "tree_vn_coconut_palm", 11.0),
            (108.0, "forest_vn_hill_grove", 22.0),
        ):
            if lat_bk > 0 and sf >= 3520.0:
                continue  # Keep SE West-Bank container port open for RTG cranes!
            if lat_bk < -80.0 and 3455.0 <= sf <= 3555.0:
                continue  # Keep NW vista clean for hero_westbank_twin_towers!
            fbk = cor.sample(sf + rng_km04.uniform(-4.0, 4.0), lat_bk + rng_km04.uniform(-4.0, 4.0))
            try_add(
                fbk["x"], fbk["z"], fbk["y"], asset_bk, sf,
                min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.26,
                ignore_building_pad=1.5, r_src=rng_km04,
            )

    # (b) Lush Layered Tropical Riverbank Treeline Groves (organic varied scale/depth, ZERO beaded line!)
    riverbank_groves_placed = 0
    bridge_yaw = cor.yaw_ene
    for bank_s, back_s, yw_bank, lat_ranges in (
        # West Bank (upstream NW -118..-340 m; downstream SE +160..+340 m; seated dry behind seawall!)
        (3666.0, 3638.0, wrap_pi(bridge_yaw + math.pi * 0.5), list(range(-340, -110, 22)) + list(range(160, 345, 22))),
        # East Bank (upstream NW -118..-340 m; downstream SE +160..+340 m)
        (4188.0, 4218.0, wrap_pi(bridge_yaw - math.pi * 0.5), list(range(-340, -110, 22)) + list(range(160, 345, 22))),
    ):
        for idx_rg, lat_rg in enumerate(lat_ranges):
            s_jit = bank_s + rng_km04.uniform(-6.0, 6.0)
            frg = cor.sample(s_jit, float(lat_rg) + rng_km04.uniform(-4.0, 4.0))
            y_rg = max(2.15, dem.sample(frg["x"], frg["z"]) - 0.25)
            if try_add(
                frg["x"], frg["z"], y_rg, "kit_vn_riverbank_treeline_grove", bank_s,
                min_road_clear=8.0, min_tree_sp=15.0, sc_lo=0.92, sc_hi=1.42,
                ignore_building_pad=1.0, y_exact=y_rg,
                yaw_override=yw_bank + math.radians(rng_km04.uniform(-22.0, 22.0)),
                r_src=rng_km04,
            ):
                riverbank_groves_placed += 1
            # Deep secondary tropical backdrop behind riverbank groves for rich lush silhouette!
            if idx_rg % 2 == 0:
                fb2 = cor.sample(back_s + rng_km04.uniform(-8.0, 8.0), float(lat_rg) + rng_km04.uniform(-6.0, 6.0))
                y_b2 = max(3.55, dem.sample(fb2["x"], fb2["z"]))
                try_add(
                    fb2["x"], fb2["z"], y_b2,
                    "forest_vn_hill_grove" if (idx_rg % 4 == 0) else "tree_vn_banyan_dense",
                    back_s, min_road_clear=10.0, min_tree_sp=14.0, sc_lo=1.05, sc_hi=1.45,
                    ignore_building_pad=1.2, y_exact=y_b2, r_src=rng_km04,
                )
    assert riverbank_groves_placed >= 16, f"Expected >= 16 riverbank treeline groves, got {riverbank_groves_placed}"

    # (c) East-Bank TP. Bien Hoa roadside broadleaf saplings (temporary Stage 4 s=4,246..4,272 horizon tree screen removed!)
    for s_eb, lat_eb, atype_eb in (
        (4174.0, -22.5, "tree_vn_oil_shade"), (4174.0, 23.0, "tree_vn_royal_palm"),
        (4216.0, -28.0, "tree_vn_tamarind_overhang"), (4218.0, 31.0, "tree_vn_banyan_dense"),
        (4238.0, -25.0, "tree_vn_royal_palm"), (4238.0, 26.0, "tree_vn_oil_shade"),
    ):
        feb = cor.sample(s_eb, lat_eb)
        try_add(feb["x"], feb["z"], max(3.75, dem.sample(feb["x"], feb["z"])), atype_eb, s_eb, min_road_clear=3.0, min_tree_sp=6.5, r_src=rng_km04)

    # =========================================================================
    # STAGE 5 FOLIAGE (Km 4.20 - Km 5.20: East-Bank Boulevard + Nga Tu Vung Tau Greenery
    #                  + Iconic Stop 45-46 NW Terminalia Rain-Tree Lawn + Lush Km 5.20 Backdrop!)
    # =========================================================================
    terminalia_placed = 0

    # (a) Stop 45-46 NW Manicured Emerald KCN Lawn lined with broad-crown tree_vn_terminalia_canopy!
    for s_tm5 in range(4952, 5192, 24):
        sf = float(s_tm5)
        ftm = cor.sample(sf, -20.5)
        if try_add(
            ftm["x"], ftm["z"], ftm["y"], "tree_vn_terminalia_canopy", sf,
            min_road_clear=3.5, min_tree_sp=11.5, sc_lo=0.94, sc_hi=1.18,
            ignore_building_pad=0.5, r_src=rng_km05,
        ):
            terminalia_placed += 1

    # (b) East-Bank Boulevard (s = 4,224..4,510 m) roadside shade avenue & lush Belt-1 hedges
    for s_eb5 in range(4224, 4510, 26):
        sf = float(s_eb5)
        if s_eb5 >= 4276:
            for side_e in (-1.0, 1.0):
                lat_e = side_e * 20.8
                fe5 = cor.sample(sf, lat_e)
                asset_e = "tree_vn_terminalia_canopy" if (s_eb5 % 52 == 0) else ("tree_vn_oil_shade" if side_e < 0 else "tree_vn_royal_palm")
                if try_add(
                    fe5["x"], fe5["z"], fe5["y"], asset_e, sf,
                    min_road_clear=3.0, min_tree_sp=8.5, sc_lo=0.92, sc_hi=1.18,
                    ignore_building_pad=0.4, r_src=rng_km05,
                ):
                    if asset_e == "tree_vn_terminalia_canopy":
                        terminalia_placed += 1
        # Shrubs & bougainvillea along East-Bank boulevard verge (starting right past Cau Dong Nai landing!)
        for side_s in (-1.0, 1.0):
            fsh = cor.sample(sf + 10.0, side_s * 16.5)
            ysh = cor.nw_face_yaw(sf + 10.0) if side_s < 0 else cor.se_face_yaw(sf + 10.0)
            try_add(
                fsh["x"], fsh["z"], fsh["y"],
                "shrub_vn_bougainvillea" if (s_eb5 % 52 == 0) else "shrub_vn_highway_hedge",
                sf + 10.0, min_road_clear=2.2, min_tree_sp=4.0, sc_lo=0.92, sc_hi=1.14,
                ignore_building_pad=0.2, yaw_override=ysh, r_src=rng_km05,
            )

    # (c) Stop 41-44 Nga Tu Vung Tau ground bypass shade trees & roundabout perimeter foliage (Y = 6.20 m!)
    for s_vt in range(4548, 4950, 34):
        sf = float(s_vt)
        if abs(sf - JCT_7_VUNG_TAU_S) < 28.0:
            continue
        for side_v in (-1.0, 1.0):
            if side_v > 0 and 4815.0 <= sf <= 4880.0:
                continue  # Keep open vista into hero_vungtau_roundabout_park!
            fvt = cor.sample(sf, side_v * 26.8, y_override=VUNG_TAU_GROUND_Y)
            asset_v = "tree_vn_terminalia_canopy" if (s_vt % 68 == 0) else ("tree_vn_tamarind_overhang" if side_v > 0 else "tree_vn_oil_shade")
            if try_add(
                fvt["x"], fvt["z"], VUNG_TAU_GROUND_Y, asset_v, sf,
                min_road_clear=3.0, min_tree_sp=8.5, sc_lo=0.92, sc_hi=1.18,
                ignore_building_pad=0.5, y_exact=VUNG_TAU_GROUND_Y, r_src=rng_km05,
            ):
                if asset_v == "tree_vn_terminalia_canopy":
                    terminalia_placed += 1

    # (d) Lush shade trees flanking Bien Hoa Fuel & Rest Stop Complex (SE Stop 45-46)
    for s_fr, lat_fr, atype_fr in (
        (5008.0, 35.0, "tree_vn_terminalia_canopy"),
        (5034.0, 44.0, "tree_vn_royal_palm"),
        (5092.0, 46.0, "tree_vn_terminalia_canopy"),
        (5158.0, 44.0, "tree_vn_banyan_dense"),
        (5182.0, 38.0, "tree_vn_terminalia_canopy"),
    ):
        ffr = cor.sample(s_fr, lat_fr)
        if try_add(ffr["x"], ffr["z"], ffr["y"], atype_fr, s_fr, min_road_clear=3.5, min_tree_sp=8.0, r_src=rng_km05):
            if atype_fr == "tree_vn_terminalia_canopy":
                terminalia_placed += 1

    # (e) Belt 2-3 Stage 5 Tropical Woodland & Lush Emerald Horizon Backdrop behind Km 5.20 Turnaround!
    #     CRITICAL (BUG-V021-P1-01): Across Nga Tu Vung Tau basin (4,490..4,980 m), ground is Y=6.20 m (NOT 13.40 m flyover!),
    #     so seat EVERY Belt 2-3 tree/grove strictly onto ground/DEM elevation (zero mid-air floating trees behind underpass!).
    for s_bk in range(4320, 5220, 38):
        sf = float(s_bk)
        for lat_bk, asset_bk, sp_bk in (
            (-60.0, "tree_vn_terminalia_canopy" if (s_bk % 76 == 0) else "tree_vn_banyan_dense", 12.0),
            (-110.0, "forest_vn_hill_grove", 22.0),
            (60.0, "tree_vn_terminalia_canopy" if (s_bk % 76 == 0) else "tree_vn_oil_shade", 12.0),
            (110.0, "forest_vn_hill_grove", 22.0),
        ):
            fbk = cor.sample(sf + rng_km05.uniform(-4.0, 4.0), lat_bk + rng_km05.uniform(-4.0, 4.0))
            y_dem_bk = dem.sample(fbk["x"], fbk["z"])
            if 4490.0 <= sf <= 4980.0:
                y_bk_seat = max(WATER_Y_M + 0.50, min(VUNG_TAU_GROUND_Y, y_dem_bk) - 0.15)
            else:
                y_bk_seat = max(WATER_Y_M + 0.50, min(fbk["y"], y_dem_bk) - 0.15)
            if try_add(
                fbk["x"], fbk["z"], y_bk_seat, asset_bk, sf,
                min_road_clear=6.0, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.28,
                ignore_building_pad=1.5, y_exact=y_bk_seat, r_src=rng_km05,
            ):
                if asset_bk == "tree_vn_terminalia_canopy":
                    terminalia_placed += 1

    # Lush green horizon frame behind Km 5.20 turnaround loop (s = 5,250..5,288 m)
    for row_s, asset_end, step_l, sp_e in (
        (5250.0, "tree_vn_terminalia_canopy", 18, 11.0),
        (5274.0, "forest_vn_hill_grove", 24, 18.0),
    ):
        for lat_end in range(-120, 124, step_l):
            f = cor.sample(row_s + rng_km05.uniform(-3.0, 5.0), float(lat_end) + rng_km05.uniform(-3.0, 3.0))
            if try_add(f["x"], f["z"], max(6.0, dem.sample(f["x"], f["z"])), asset_end, TOTAL_LENGTH_M, min_road_clear=7.0, min_tree_sp=sp_e, sc_lo=1.00, sc_hi=1.30, r_src=rng_km05):
                if asset_end == "tree_vn_terminalia_canopy":
                    terminalia_placed += 1

    assert terminalia_placed >= 10, f"Expected >= 10 tree_vn_terminalia_canopy, got {terminalia_placed}"

    return foliage


def build_landuse_zones(cor: RealCorridorSampler) -> list[dict]:
    """Authentic urban paved, industrial, Doi Den Hung forest, ICD Port, West-Bank Port & East-Bank Bien Hoa zones."""
    def corridor_poly(s0: float, s1: float, lat0: float, lat1: float, steps: int = 8) -> list[list[float]]:
        pts: list[list[float]] = []
        for k in range(steps + 1):
            sk = s0 + (s1 - s0) * (k / float(steps))
            x, z = cor.xz(sk, lat0)
            pts.append([r2(x), r2(z)])
        for k in range(steps, -1, -1):
            sk = s0 + (s1 - s0) * (k / float(steps))
            x, z = cor.xz(sk, lat1)
            pts.append([r2(x), r2(z)])
        return pts

    return [
        {"kind": "urban", "group": "urban", "name": "BXMD Moi Compound", "polygon_xz": corridor_poly(25.0, 210.0, 62.0, 155.0, 2)},
        {"kind": "urban", "group": "urban", "name": "Dong Hoa Residential NW", "polygon_xz": corridor_poly(-20.0, 835.0, -165.0, -18.0, 2)},
        {"kind": "urban", "group": "urban", "name": "Ga Metro Suoi Tien & Thu Duc SE", "polygon_xz": corridor_poly(-20.0, 680.0, 18.0, 95.0, 2)},
        {"kind": "industrial", "group": "industrial", "name": "KCN Binh An & Gara Loop NW", "polygon_xz": corridor_poly(835.0, 2100.0, -155.0, -18.0, 2)},
        {"kind": "industrial", "group": "industrial", "name": "Binh An Yards SE", "polygon_xz": corridor_poly(680.0, 1055.0, 18.0, 85.0, 2)},
        {"kind": "green", "group": "green", "name": "Doi Rung Den Hung SE", "polygon_xz": corridor_poly(1055.0, 1480.0, 48.0, 175.0, 2)},
        {"kind": "industrial", "group": "industrial", "name": "Binh Thang - Hiep Phu SE", "polygon_xz": corridor_poly(1480.0, 2100.0, 18.0, 130.0, 2)},
        {"kind": "industrial", "group": "industrial", "name": "Tan Van - ICD Container Port SE", "polygon_xz": corridor_poly(2100.0, 2970.0, 18.0, 132.0, 10)},
        {"kind": "urban", "group": "urban", "name": "Nga Ba Tan Van & Cau Vuot NW", "polygon_xz": corridor_poly(2100.0, 3200.0, -160.0, -18.0, 10)},
        {"kind": "urban", "group": "urban", "name": "Cau Dong Nai Approach Ridge SE", "polygon_xz": corridor_poly(2970.0, 3200.0, 18.0, 125.0, 4)},
        # Stage 4 West-Bank Approach, Container Port & East-Bank TP. Bien Hoa Gateway!
        {"kind": "industrial", "group": "industrial", "name": "Cang Container Bo Tay SE", "polygon_xz": corridor_poly(3200.0, 3702.0, 14.0, 155.0, 4)},
        {"kind": "urban", "group": "urban", "name": "Duong Dan Cau Dong Nai NW", "polygon_xz": corridor_poly(3200.0, 3702.0, -165.0, -14.0, 4)},
        {"kind": "industrial", "group": "industrial", "name": "Cang Hang Hoa Bo Dong SE", "polygon_xz": corridor_poly(4162.0, 4460.0, 14.0, 165.0, 6)},
        {"kind": "urban", "group": "urban", "name": "Cua Ngo TP Bien Hoa NW", "polygon_xz": corridor_poly(4162.0, 4460.0, -165.0, -14.0, 6)},
        # Stage 5 Multi-Level Nga Tu Vung Tau Interchange, Bien Hoa Plaza & KCN Bien Hoa!
        {"kind": "urban", "group": "urban", "name": "Nga Tu Vung Tau & TTTM Dong Nai SE", "polygon_xz": corridor_poly(4460.0, 5020.0, 14.0, 170.0, 8)},
        {"kind": "urban", "group": "urban", "name": "Nga Tu Vung Tau & Le Van Duyet NW", "polygon_xz": corridor_poly(4460.0, 4960.0, -170.0, -14.0, 8)},
        {"kind": "green", "group": "green", "name": "Tham Co Xanh KCN Bien Hoa NW", "polygon_xz": corridor_poly(4940.0, 5220.0, -34.0, -12.0, 6)},
        {"kind": "industrial", "group": "industrial", "name": "Khu Cong Nghiep Bien Hoa NW", "polygon_xz": corridor_poly(4960.0, 5360.0, -180.0, -34.0, 6)},
        {"kind": "urban", "group": "urban", "name": "Tram Xang & Tram Dung Bien Hoa SE", "polygon_xz": corridor_poly(5020.0, 5360.0, 14.0, 175.0, 6)},
    ]


def build_river_polygons(cor: RealCorridorSampler) -> list[dict]:
    """Alluvial Dong Nai riverfront channel along Stage 3 ICD wharf + FULL Stage 4 Song Dong Nai main crossing
    (s = 3,708..4,156 m extending +-420 m upstream NW & downstream SE at water_y_m = 1.80 m!)."""
    pts_icd: list[list[float]] = []
    for k in range(9):
        sk = 2520.0 + (2940.0 - 2520.0) * (k / 8.0)
        x, z = cor.xz(sk, 135.0)
        pts_icd.append([r2(x), r2(z)])
    for k in range(8, -1, -1):
        sk = 2520.0 + (2940.0 - 2520.0) * (k / 8.0)
        x, z = cor.xz(sk, 255.0)
        pts_icd.append([r2(x), r2(z)])

    # Wide Song Dong Nai main channel beneath full 453 m Cau Song Dong Nai (+-420 m upstream & downstream!)
    pts_main: list[list[float]] = []
    n_lat = 10
    for k in range(n_lat + 1):
        lk = -420.0 + 840.0 * (k / float(n_lat))
        x, z = cor.xz(3708.0, lk)
        pts_main.append([r2(x), r2(z)])
    for k in range(n_lat, -1, -1):
        lk = -420.0 + 840.0 * (k / float(n_lat))
        x, z = cor.xz(4156.0, lk)
        pts_main.append([r2(x), r2(z)])

    return [
        {
            "id": "river_dong_nai_icd_wharf",
            "name": "Song Dong Nai — Ben Cang Tan Van",
            "water_y_m": WATER_Y_M,
            "tint": "alluvial",
            "points_xz": pts_icd,
        },
        {
            "id": "river_dong_nai_main_channel",
            "name": "Song Dong Nai — Cau Song Dong Nai",
            "water_y_m": WATER_Y_M,
            "tint": "alluvial",
            "points_xz": pts_main,
        },
    ]


def build_bridge_spans() -> list[dict]:
    """Emit BOTH real elevated bridge/flyover structures for RiverBridgeBuilder:
      1. `cau_song_dong_nai` (453 m river bridge): procedural concrete deck + exact 1:1 deck/rail collision.
      2. `cau_vuot_vung_tau` (300 m multi-level interchange flyover): exact 1:1 deck/rail collision while
         bespoke Blender 5.3 `hero_vungtau_flyover_xbrace` renders the visible box-girder soffit, sloped
         cantilever wing fascias & steel X-bracing diaphragms with 5.72 m clearance over the underpass!"""
    return [
        {
            "id": "cau_song_dong_nai",
            "name": "Cau Song Dong Nai",
            "edge_id": "ml_cau_dong_nai",
            "s_start_m": BRIDGE_START_S,
            "s_end_m": BRIDGE_END_S,
            "deck_width_m": 22.6,
            "water_y_m": WATER_Y_M,
            "span_count": 6,
            "glb_path": "",
            "emit_procedural_deck": True,
            "emit_procedural_piers": False,
            "emit_procedural_rails": False,
        },
        {
            "id": "cau_vuot_vung_tau",
            "name": "Cau Vuot Nga Tu Vung Tau",
            "edge_id": "ml_cau_vuot_vung_tau",
            "s_start_m": FLYOVER_START_S,
            "s_end_m": FLYOVER_END_S,
            "deck_width_m": 22.6,
            "water_y_m": VUNG_TAU_GROUND_Y,
            "span_count": 10,
            "glb_path": "",
            "emit_procedural_deck": False,
            "emit_procedural_piers": False,
            "emit_procedural_rails": False,
        },
    ]


def build_interact_zones(cor: RealCorridorSampler, meta: dict) -> list[dict]:
    """Build 7 Live Interact Zones: 4 preserved Stages 1-3 POIs + Stage 5 FuelPad, RestBay (+6h) & Turnaround Km 5.2."""
    rest_f = meta["apron_rest"]
    gp = meta["gara_pit"]
    hp = meta["hp_pad"]
    nd = meta["nd_pad"]
    bhf = meta["bh_fuel_pad"]
    bhr = meta["bh_rest_pad"]
    ta_f = cor.sample(TURNAROUND_KM05_S, 0.0)
    return [
        {
            "id": "rest_bxmd_moi",
            "trigger_id": "rest_bxmd_moi",
            "kind": "rest",
            "is_terminal": True,
            "edge_id": "bxmd_moi_apron",
            "s_m": 54.0,
            "pos": [r2(rest_f["x"]), r2(meta["apron_y"]), r2(rest_f["z"])],
            "yaw_rad": r4(rest_f["yaw"]),
            "yaw_deg": r2(math.degrees(rest_f["yaw"])),
            "half_extents": [5.5, 10.0],
            "radius_m": 12.0,
            "rest_hours": 6.0,
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "action_vi": "Điểm Danh & Nghỉ (+6h)",
            "action_en": "Check-In & Rest (+6h)",
        },
        {
            "id": "repair_gara_binh_an",
            "trigger_id": "repair_gara_binh_an",
            "kind": "repair",
            "edge_id": "sr_gara_binh_an_loop",
            "s_m": GARA_S,
            "pos": [r2(gp["x"]), r2(gp["y"]), r2(gp["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "yaw_deg": r2(math.degrees(cor.yaw_ml)),
            "half_extents": [3.8, 9.8],
            "radius_m": 12.0,
            "label_vi": "Gara Ô Tô Bình An",
            "label_en": "Binh An Coach Repair Garage",
            "action_vi": "Sửa Xe 100%",
            "action_en": "Repair Coach 100%",
        },
        {
            "id": "fuel_tram_xang_hiep_phu",
            "trigger_id": "fuel_tram_xang_hiep_phu",
            "kind": "fuel",
            "edge_id": "apron_hiep_phu_fuel_e",
            "s_m": HIEP_PHU_S,
            "pos": [r2(hp["x"]), r2(hp["y"]), r2(hp["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "yaw_deg": r2(math.degrees(cor.yaw_ml)),
            "half_extents": [4.0, 10.5],
            "radius_m": 12.0,
            "label_vi": "Trạm Xăng Dầu Hiệp Phú 2",
            "label_en": "Hiep Phu 2 Fuel Station",
            "action_vi": "Đổ Đầy Dầu Diesel",
            "action_en": "Refuel Diesel 100%",
        },
        {
            "id": "fuel_tram_xang_nam_dong",
            "trigger_id": "fuel_tram_xang_nam_dong",
            "kind": "fuel",
            "edge_id": "apron_nam_dong_fuel_e",
            "s_m": NAM_DONG_S,
            "pos": [r2(nd["x"]), r2(nd["y"]), r2(nd["z"])],
            "yaw_rad": r4(nd["yaw"]),
            "yaw_deg": r2(math.degrees(nd["yaw"])),
            "half_extents": [4.0, 10.5],
            "radius_m": 12.0,
            "label_vi": "Trạm Xăng Dầu Nam Đông",
            "label_en": "Nam Dong Fuel Station",
            "action_vi": "Đổ Đầy Dầu Diesel",
            "action_en": "Refuel Diesel 100%",
        },
        {
            "id": "fuel_tram_xang_bien_hoa",
            "trigger_id": "fuel_tram_xang_bien_hoa",
            "kind": "fuel",
            "edge_id": "apron_bienhoa_fuel_e",
            "s_m": BIEN_HOA_FUEL_S,
            "pos": [r2(bhf["x"]), r2(bhf["y"]), r2(bhf["z"])],
            "yaw_rad": r4(bhf["yaw"]),
            "yaw_deg": r2(math.degrees(bhf["yaw"])),
            "half_extents": [4.0, 10.5],
            "radius_m": 12.0,
            "label_vi": "Trạm Xăng Dầu Đồng Nai Đông",
            "label_en": "Dong Nai East Fuel Station",
            "action_vi": "Đổ Đầy Dầu Diesel",
            "action_en": "Refuel Diesel 100%",
        },
        {
            "id": "rest_tram_dung_bien_hoa",
            "trigger_id": "rest_tram_dung_bien_hoa",
            "kind": "rest",
            "is_terminal": False,
            "edge_id": "apron_bienhoa_rest_e",
            "s_m": BIEN_HOA_REST_S,
            "pos": [r2(bhr["x"]), r2(bhr["y"]), r2(bhr["z"])],
            "yaw_rad": r4(bhr["yaw"]),
            "yaw_deg": r2(math.degrees(bhr["yaw"])),
            "half_extents": [4.5, 11.0],
            "radius_m": 12.5,
            "rest_hours": 6.0,
            "label_vi": "Trạm Dừng Nghỉ Xe Khách Biên Hòa",
            "label_en": "Bien Hoa Coach Rest Stop",
            "action_vi": "Nghỉ Ngơi & Đổi Tài (+6h)",
            "action_en": "Rest & Change Driver (+6h)",
        },
        {
            "id": "turnaround_km05",
            "trigger_id": "turnaround_km05",
            "kind": "turnaround",
            "edge_id": "ml_ql1a_kcn_bienhoa",
            "s_m": TURNAROUND_KM05_S,
            "pos": [r2(ta_f["x"]), r2(ta_f["y"]), r2(ta_f["z"])],
            "yaw_rad": r4(ta_f["yaw"]),
            "yaw_deg": r2(math.degrees(ta_f["yaw"])),
            "radius_m": 22.0,
            "label_vi": "QL.1A / KCN Biên Hòa — Quay Đầu Km 5.2",
            "label_en": "QL.1A / Bien Hoa IP — Km 5.2 Turnaround",
            "action_vi": "Quay Đầu Qua Cầu Vượt Vũng Tàu Về BX Miền Đông Mới",
            "action_en": "Loop Back via Vung Tau Flyover to Mien Dong Terminal",
            "hint_vi": "Cuối Chặng seg_01 (Km 5.20 QL.1A / KCN Biên Hòa) — Ghé trạm xăng/nghỉ hoặc quay đầu về TP.HCM",
            "hint_en": "End of seg_01 (Km 5.20 QL.1A / Bien Hoa IP) — Refuel/Rest ahead or loop back to HCMC",
        },
    ]


def build_route_manifest(cor: RealCorridorSampler, meta: dict, geo: dict) -> dict:
    """Build Complete seg_01 route_manifest.json (total_length_m=5200.0, 17 zones [4 selectable], 15 POIs)."""
    sp = meta["apron_spawn"]
    gara_sp = cor.sample(1476.0, GARA_LAT, y_override=meta["gara_y"])
    hp_sp = cor.sample(1894.0, 16.6)
    nd_sp = cor.sample(2376.0, 16.6)
    icd_sp = sample_polyline_at_s(meta["icd_port_cps"], 118.0)
    bh_fuel_sp = sample_polyline_at_s(meta["bh_fuel_cps"], 22.0)
    bh_rest_sp = sample_polyline_at_s(meta["bh_rest_cps"], 16.0)

    f_metro = cor.sample(490.0, 20.0)
    f_dh = cor.sample(DEN_HUNG_S, 46.0)
    f_tn = cor.sample(JCT_3_S, 0.0)
    f_gara = meta["gara_pit"]
    f_hp = meta["hp_pad"]
    f_j5 = cor.sample(JCT_5_S, 0.0)
    f_nd = meta["nd_pad"]
    f_port = cor.sample(2620.0, 60.0)
    f_west_app = cor.sample(3200.0, 0.0)
    f_br_mid = cor.sample(3932.0, 0.0)
    f_vt_mid = cor.sample(FLYOVER_CREST_S, 0.0)
    f_bh_fuel = meta["bh_fuel_pad"]
    f_bh_rest = meta["bh_rest_pad"]
    f_ta5 = cor.sample(TURNAROUND_KM05_S, 0.0)

    cp_count = 261  # Exact 20.0 m spacing across 5,200.0 m
    manifest_cps = []
    for i in range(cp_count):
        si = TOTAL_LENGTH_M * (i / float(cp_count - 1))
        f = cor.sample(si, 0.0)
        manifest_cps.append({
            "x": r2(f["x"]),
            "y": r2(f["y"]),
            "z": r2(f["z"]),
            "width_m": 22.6,
            "bank_deg": 0.0,
            "zone": f["zone"],
        })

    # 17 total zones covering full 5.20 km, with EXACTLY 4 evenly spaced selectable FreeDrive quick-spawn zones:
    # bxmd_moi (0 m), kcn_binh_an (1,150 m), cau_song_dong_nai (3,750 m), cau_vuot_vung_tau (4,670 m)!
    zones = {
        "bxmd_moi": {
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "s_m": 0.0,
            "s_start": 0.0,
            "s_end": 345.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 20,
            "selectable": True,
            "spawn_edge_id": "bxmd_moi_apron",
            "edge_id": "bxmd_moi_apron",
            "spawn_s_m": 26.0,
            "edge_s_m": 26.0,
            "spawn_pos": [r2(sp["x"]), r2(meta["apron_y"]), r2(sp["z"])],
            "spawn_forward": [r4(sp["tx"]), 0.0, r4(sp["tz"])],
        },
        "ga_suoi_tien": {
            "label_vi": "Ga Metro Suối Tiên",
            "label_en": "Suoi Tien Metro Station",
            "s_m": 490.0,
            "s_start": 345.0,
            "s_end": GANTRY_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "xa_lo_ha_noi": {
            "label_vi": "Xa Lộ Hà Nội - Thống Nhất",
            "label_en": "Hanoi Hwy - Thong Nhat",
            "s_m": 720.0,
            "s_start": GANTRY_S,
            "s_end": 1060.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 80,
            "selectable": False,
        },
        "kcn_binh_an": {
            "label_vi": "KCN Bình An - Đền Hùng",
            "label_en": "Binh An IP - Den Hung",
            "s_m": 1150.0,
            "s_start": 1060.0,
            "s_end": 1460.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 80,
            "selectable": True,
        },
        "gara_binh_an": {
            "label_vi": "Gara Ô Tô Bình An",
            "label_en": "Binh An Repair Garage",
            "s_m": GARA_S,
            "s_start": 1460.0,
            "s_end": 1860.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 80,
            "selectable": False,
            "spawn_edge_id": "sr_gara_binh_an_loop",
            "edge_id": "sr_gara_binh_an_loop",
            "spawn_s_m": 71.0,
            "edge_s_m": 71.0,
            "spawn_pos": [r2(gara_sp["x"]), r2(gara_sp["y"]), r2(gara_sp["z"])],
            "spawn_forward": [r4(ML_FWD_X), 0.0, r4(ML_FWD_Z)],
        },
        "tram_xang_hiep_phu": {
            "label_vi": "Trạm Xăng Hiệp Phú 2",
            "label_en": "Hiep Phu 2 Fuel Station",
            "s_m": HIEP_PHU_S,
            "s_start": 1860.0,
            "s_end": 2150.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 80,
            "selectable": False,
            "spawn_edge_id": "song_hanh_right_e_ind",
            "edge_id": "song_hanh_right_e_ind",
            "spawn_s_m": 1214.0,
            "edge_s_m": 1214.0,
            "spawn_pos": [r2(hp_sp["x"]), r2(hp_sp["y"]), r2(hp_sp["z"])],
            "spawn_forward": [r4(ML_FWD_X), 0.0, r4(ML_FWD_Z)],
        },
        "nga_ba_tan_van": {
            "label_vi": "Ngã Ba Tân Vạn (ĐT.743)",
            "label_en": "Tan Van Junction (DT.743)",
            "s_m": 2280.0,
            "s_start": 2150.0,
            "s_end": 2415.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "tram_xang_nam_dong": {
            "label_vi": "Trạm Xăng Dầu Nam Đông",
            "label_en": "Nam Dong Fuel Station",
            "s_m": NAM_DONG_S,
            "s_start": 2415.0,
            "s_end": 2525.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 60,
            "selectable": False,
            "spawn_edge_id": "song_hanh_right_e_ind",
            "edge_id": "song_hanh_right_e_ind",
            "spawn_s_m": 1696.0,
            "edge_s_m": 1696.0,
            "spawn_pos": [r2(nd_sp["x"]), r2(nd_sp["y"]), r2(nd_sp["z"])],
            "spawn_forward": [r4(nd_sp["tx"]), 0.0, r4(nd_sp["tz"])],
        },
        "icd_tan_van": {
            "label_vi": "Cảng Hàng Hóa Bến Sông",
            "label_en": "Ben Song Cargo Port",
            "s_m": 2600.0,
            "s_start": 2525.0,
            "s_end": 2720.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 60,
            "selectable": False,
            "spawn_edge_id": "sr_icd_port_loop_e",
            "edge_id": "sr_icd_port_loop_e",
            "spawn_s_m": 118.0,
            "edge_s_m": 118.0,
            "spawn_pos": [r2(icd_sp["x"]), r2(icd_sp["y"]), r2(icd_sp["z"])],
            "spawn_forward": [r4(icd_sp["tx"]), 0.0, r4(icd_sp["tz"])],
        },
        "cau_vuot_tan_van": {
            "label_vi": "Cầu Vượt Tân Vạn",
            "label_en": "Tan Van Overpass",
            "s_m": 2780.0,
            "s_start": 2720.0,
            "s_end": STAGE3_END_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "cau_dong_nai_west": {
            "label_vi": "Đường Dẫn Cầu Đồng Nai",
            "label_en": "Dong Nai Bridge Approach",
            "s_m": 3450.0,
            "s_start": STAGE3_END_S,
            "s_end": BRIDGE_START_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "cau_song_dong_nai": {
            "label_vi": "Cầu Sông Đồng Nai",
            "label_en": "Dong Nai River Bridge",
            "s_m": 3750.0,
            "s_start": BRIDGE_START_S,
            "s_end": BRIDGE_END_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": True,
        },
        "bien_hoa_eastbank": {
            "label_vi": "Bờ Đông TP. Biên Hòa",
            "label_en": "Bien Hoa East Bank",
            "s_m": 4360.0,
            "s_start": BRIDGE_END_S,
            "s_end": FLYOVER_START_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "cau_vuot_vung_tau": {
            "label_vi": "Cầu Vượt Ngã Tư Vũng Tàu",
            "label_en": "Vung Tau Flyover",
            "s_m": 4670.0,
            "s_start": FLYOVER_START_S,
            "s_end": FLYOVER_END_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": True,
        },
        "tram_xang_bien_hoa": {
            "label_vi": "Trạm Xăng Dầu Đồng Nai Đông",
            "label_en": "Dong Nai East Fuel Station",
            "s_m": BIEN_HOA_FUEL_S,
            "s_start": FLYOVER_END_S,
            "s_end": 5090.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 30,
            "selectable": False,
            "spawn_edge_id": "apron_bienhoa_fuel_e",
            "edge_id": "apron_bienhoa_fuel_e",
            "spawn_s_m": 22.0,
            "edge_s_m": 22.0,
            "spawn_pos": [r2(bh_fuel_sp["x"]), r2(bh_fuel_sp["y"]), r2(bh_fuel_sp["z"])],
            "spawn_forward": [r4(bh_fuel_sp["tx"]), 0.0, r4(bh_fuel_sp["tz"])],
        },
        "kcn_bien_hoa": {
            "label_vi": "QL.1A - KCN Biên Hòa",
            "label_en": "QL.1A - Bien Hoa IP",
            "s_m": 5095.0,
            "s_start": 5090.0,
            "s_end": 5155.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "tram_dung_bien_hoa": {
            "label_vi": "Trạm Dừng Nghỉ Biên Hòa",
            "label_en": "Bien Hoa Coach Rest Stop",
            "s_m": BIEN_HOA_REST_S,
            "s_start": 5155.0,
            "s_end": TOTAL_LENGTH_M,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 20,
            "selectable": False,
            "spawn_edge_id": "apron_bienhoa_rest_e",
            "edge_id": "apron_bienhoa_rest_e",
            "spawn_s_m": 16.0,
            "edge_s_m": 16.0,
            "spawn_pos": [r2(bh_rest_sp["x"]), r2(bh_rest_sp["y"]), r2(bh_rest_sp["z"])],
            "spawn_forward": [r4(bh_rest_sp["tx"]), 0.0, r4(bh_rest_sp["tz"])],
        },
    }

    pois = [
        {
            "id": "poi_bxmd_moi",
            "kind": "terminal",
            "label_vi": "Bến Xe Miền Đông Mới",
            "label_en": "New Mien Dong Terminal",
            "s_m": 26.0,
            "x": r2(sp["x"]),
            "z": r2(sp["z"]),
            "zone_id": "bxmd_moi",
        },
        {
            "id": "poi_ga_suoi_tien",
            "kind": "pass",
            "label_vi": "Ga Metro Bến Xe Suối Tiên",
            "label_en": "Suoi Tien Metro Station",
            "s_m": 490.0,
            "x": r2(f_metro["x"]),
            "z": r2(f_metro["z"]),
            "zone_id": "ga_suoi_tien",
        },
        {
            "id": "poi_den_hung",
            "kind": "pass",
            "label_vi": "Cổng & Đồi Rừng Đền Hùng",
            "label_en": "Hung Kings Memorial Gate",
            "s_m": DEN_HUNG_S,
            "x": r2(f_dh["x"]),
            "z": r2(f_dh["z"]),
            "zone_id": "kcn_binh_an",
        },
        {
            "id": "poi_thong_nhat",
            "kind": "hazard",
            "label_vi": "Ngã Ba Đường Thống Nhất (KCN Bình An)",
            "label_en": "Thong Nhat Junction (Binh An IP)",
            "s_m": JCT_3_S,
            "x": r2(f_tn["x"]),
            "z": r2(f_tn["z"]),
            "zone_id": "kcn_binh_an",
        },
        {
            "id": "poi_gara_binh_an",
            "kind": "fuel",
            "label_vi": "Gara Ô Tô Bình An (Sửa Xe)",
            "label_en": "Binh An Coach Repair Garage",
            "s_m": GARA_S,
            "x": r2(f_gara["x"]),
            "z": r2(f_gara["z"]),
            "zone_id": "gara_binh_an",
        },
        {
            "id": "poi_tram_xang_hiep_phu",
            "kind": "fuel",
            "label_vi": "Trạm Xăng Dầu Hiệp Phú 2",
            "label_en": "Hiep Phu 2 Fuel Station",
            "s_m": HIEP_PHU_S,
            "x": r2(f_hp["x"]),
            "z": r2(f_hp["z"]),
            "zone_id": "tram_xang_hiep_phu",
        },
        {
            "id": "poi_nga_ba_tan_van",
            "kind": "hazard",
            "label_vi": "Ngã Ba Tân Vạn (ĐT.743)",
            "label_en": "Tan Van Junction (DT.743)",
            "s_m": JCT_5_S,
            "x": r2(f_j5["x"]),
            "z": r2(f_j5["z"]),
            "zone_id": "nga_ba_tan_van",
        },
        {
            "id": "poi_tram_xang_nam_dong",
            "kind": "fuel",
            "label_vi": "Trạm Xăng Dầu Nam Đông",
            "label_en": "Nam Dong Fuel Station",
            "s_m": NAM_DONG_S,
            "x": r2(f_nd["x"]),
            "z": r2(f_nd["z"]),
            "zone_id": "tram_xang_nam_dong",
        },
        {
            "id": "poi_cang_ben_song",
            "kind": "pass",
            "label_vi": "Cảng Hàng Hóa Bến Sông (ICD Tân Vạn)",
            "label_en": "Ben Song Cargo Port (ICD Tan Van)",
            "s_m": 2620.0,
            "x": r2(f_port["x"]),
            "z": r2(f_port["z"]),
            "zone_id": "icd_tan_van",
        },
        {
            "id": "poi_cau_dong_nai_km3",
            "kind": "pass",
            "label_vi": "Cầu Vượt Tân Vạn - Đường Dẫn Cầu Đồng Nai",
            "label_en": "Tan Van Overpass - Dong Nai Approach",
            "s_m": STAGE3_END_S,
            "x": r2(f_west_app["x"]),
            "z": r2(f_west_app["z"]),
            "zone_id": "cau_dong_nai_west",
        },
        {
            "id": "poi_cau_song_dong_nai",
            "kind": "pass",
            "label_vi": "Cầu Sông Đồng Nai (453m)",
            "label_en": "Dong Nai River Bridge (453m)",
            "s_m": 3932.0,
            "x": r2(f_br_mid["x"]),
            "z": r2(f_br_mid["z"]),
            "zone_id": "cau_song_dong_nai",
        },
        {
            "id": "poi_cau_vuot_vung_tau",
            "kind": "pass",
            "label_vi": "Cầu Vượt Ngã Tư Vũng Tàu",
            "label_en": "Vung Tau Junction Flyover",
            "s_m": FLYOVER_CREST_S,
            "x": r2(f_vt_mid["x"]),
            "z": r2(f_vt_mid["z"]),
            "zone_id": "cau_vuot_vung_tau",
        },
        {
            "id": "poi_tram_xang_bien_hoa",
            "kind": "fuel",
            "label_vi": "Trạm Xăng Dầu Đồng Nai Đông",
            "label_en": "Dong Nai East Fuel Station",
            "s_m": BIEN_HOA_FUEL_S,
            "x": r2(f_bh_fuel["x"]),
            "z": r2(f_bh_fuel["z"]),
            "zone_id": "tram_xang_bien_hoa",
        },
        {
            "id": "poi_tram_dung_bien_hoa",
            "kind": "terminal",
            "label_vi": "Trạm Dừng Nghỉ Xe Khách Biên Hòa",
            "label_en": "Bien Hoa Coach Rest Stop",
            "s_m": BIEN_HOA_REST_S,
            "x": r2(f_bh_rest["x"]),
            "z": r2(f_bh_rest["z"]),
            "zone_id": "tram_dung_bien_hoa",
        },
        {
            "id": "poi_kcn_bien_hoa_km5",
            "kind": "terminal",
            "label_vi": "QL.1A / KCN Biên Hòa (Quay Đầu Km 5.2)",
            "label_en": "QL.1A / Bien Hoa IP (Km 5.2 Turnaround)",
            "s_m": TURNAROUND_KM05_S,
            "x": r2(f_ta5["x"]),
            "z": r2(f_ta5["z"]),
            "zone_id": "kcn_bien_hoa",
        },
    ]

    return {
        "id": "rt01_saigon_dalat",
        "format_version": 2,
        "display_name": "TP.HCM (BX Miền Đông Mới) - Cầu Sông Đồng Nai - Ngã Tư Vũng Tàu - KCN Biên Hòa 5.2 km",
        "is_closed_loop": False,
        "total_length_m": TOTAL_LENGTH_M,
        "default_spawn_zone": "bxmd_moi",
        "origin_gps": geo["origin_gps"],
        "zones": zones,
        "pois": pois,
        "control_points": manifest_cps,
        "sectors": [
            {
                "id": "seg_01_tphcm_bxmd",
                "index": 0,
                "s_start_m": 0.0,
                "s_end_m": TOTAL_LENGTH_M,
                "data_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json",
                "json_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json",
                "baked_path": "res://assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn",
                "connector_out": meta["connector_out"],
            }
        ],
    }


def build_survey_evidence(dg4: dict, dg5: dict) -> dict:
    """Build real-world Stage A survey_evidence for km01..km05 with 50 verified SHA-256 digests (ADR-0008 Rev 5.2)."""
    dem_src_14 = {
        "provider": "AWS Terrarium 30m DEM",
        "file": "_staging/geo/seg_01_tphcm_bxmd_real_geo.json",
        "elev_min_m": r2(dg4["elev_min_m"]),
        "elev_max_m": r2(dg4["elev_max_m"]),
    }
    dem_src_5 = {
        "provider": "AWS Terrarium 30m DEM",
        "file": "_staging/geo/seg_01_km05_real_geo.json",
        "elev_min_m": r2(dg5["elev_min_m"]),
        "elev_max_m": r2(dg5["elev_max_m"]),
    }

    specs = {
        "km01": {
            "blueprint_path": "docs/studio/blueprints/seg_01_km01_streetview_blueprint.md",
            "streetview_dir": "_staging/geo/streetview_km01",
            "streetview_stops": 19,
            "streetview_captures": 42,
            "dual_flank_verified": True,
            "flank_left_captures": 14,
            "flank_right_captures": 14,
            "opposite_dir_captures": 6,
            "satellite_refs": ["seg_01_esri_z17_z1_bxmd_metro.jpg"],
            "staging_archived": False,
            "samples": [
                ("step_21_shot_1_stop1_entrance_full.png", "fwd"),
                ("step_27_shot_1_stop1_facade_180.png", "opp"),
                ("step_47_shot_2_stop2_view2_panR.png", "right"),
                ("step_53_shot_2_stop2_9556_v2.png", "left"),
                ("step_67_shot_2_stop4_xlhn_v2.png", "right"),
                ("step_74_shot_2_stop4_express_left.png", "left"),
                ("step_74_shot_3_stop4_express_right.png", "right"),
                ("step_94_shot_3_stop5_v3_sw.png", "opp"),
                ("step_112_shot_1_stop6_1_left_nw.png", "left"),
                ("step_112_shot_3_stop6_3_right_se.png", "right"),
            ],
        },
        "km02": {
            "blueprint_path": "docs/studio/blueprints/seg_01_km02_streetview_blueprint.md",
            "streetview_dir": "_staging/geo/streetview_km02",
            "streetview_stops": 10,
            "streetview_captures": 50,
            "dual_flank_verified": True,
            "flank_left_captures": 13,
            "flank_right_captures": 13,
            "opposite_dir_captures": 11,
            "satellite_refs": [
                "seg_01_esri_z17_z2_xalohanoi_binhan.jpg",
                "seg_01_esri_z17_z3_tanvan_icd.jpg",
            ],
            "staging_archived": False,
            "samples": [
                ("step_209_shot_1_stop8_360_1_v0.png", "fwd"),
                ("step_209_shot_2_stop8_360_2_v90.png", "right"),
                ("step_209_shot_3_stop8_360_3_v180.png", "opp"),
                ("step_209_shot_4_stop8_360_4_v270.png", "left"),
                ("step_224_shot_2_stop10_2_v90.png", "right"),
                ("step_240_shot_4_stop12_4_v270.png", "left"),
                ("step_246_shot_2_stop13_2_v90.png", "right"),
                ("step_255_shot_3_stop14_3_v180.png", "opp"),
                ("step_273_shot_2_stop15_2024_2_v90.png", "right"),
                ("step_267_shot_4_stop16_4_v270.png", "left"),
            ],
        },
        "km03": {
            "blueprint_path": "docs/studio/blueprints/seg_01_km03_streetview_blueprint.md",
            "streetview_dir": "_staging/geo/streetview_km03",
            "streetview_stops": 10,
            "streetview_captures": 40,
            "dual_flank_verified": True,
            "flank_left_captures": 10,
            "flank_right_captures": 10,
            "opposite_dir_captures": 10,
            "satellite_refs": [
                "seg_01_esri_z17_z3_tanvan_icd.jpg",
                "seg_01_esri_z17_z4_caudongnai_bienhoa.jpg",
            ],
            "staging_archived": False,
            "samples": [
                ("step_305_shot_1_stop17_1_v0.png", "fwd"),
                ("step_305_shot_4_stop17_4_v270.png", "left"),
                ("step_317_shot_2_stop19_2_v90.png", "right"),
                ("step_317_shot_3_stop19_3_v180.png", "opp"),
                ("step_326_shot_2_stop20_2_v90.png", "right"),
                ("step_332_shot_4_stop21_4_v270.png", "left"),
                ("step_338_shot_2_stop22_2_v90.png", "right"),
                ("step_344_shot_3_stop23_3_v180.png", "opp"),
                ("step_359_shot_2_stop25_2_v90.png", "right"),
                ("step_365_shot_4_stop26_4_v270.png", "left"),
            ],
        },
        "km04": {
            "blueprint_path": "docs/studio/blueprints/seg_01_km04_streetview_blueprint.md",
            "streetview_dir": "_staging/geo/streetview_km04",
            "streetview_stops": 10,
            "streetview_captures": 48,
            "dual_flank_verified": True,
            "flank_left_captures": 12,
            "flank_right_captures": 12,
            "opposite_dir_captures": 12,
            "satellite_refs": [
                "seg_01_esri_z17_z4_caudongnai_bienhoa.jpg",
            ],
            "staging_archived": False,
            "samples": [
                ("step_404_shot_1_stop27_1_v0.png", "fwd"),
                ("step_404_shot_2_stop27_2_v90.png", "right"),
                ("step_410_shot_4_stop28_4_v270.png", "left"),
                ("step_425_shot_3_stop30_3_v180.png", "opp"),
                ("step_433_shot_2_stop31_2_v90.png", "right"),
                ("step_439_shot_4_stop32_4_v270.png", "left"),
                ("step_448_shot_2_stop33_2_v90.png", "right"),
                ("step_475_shot_1_stop33_wb_1_v0.png", "opp"),
                ("step_460_shot_4_stop35_4_v270.png", "left"),
                ("step_466_shot_3_stop36_3_v180.png", "opp"),
            ],
        },
        "km05": {
            "blueprint_path": "docs/studio/blueprints/seg_01_km05_streetview_blueprint.md",
            "streetview_dir": "_staging/geo/streetview_km05",
            "streetview_stops": 10,
            "streetview_captures": 40,
            "dual_flank_verified": True,
            "flank_left_captures": 10,
            "flank_right_captures": 10,
            "opposite_dir_captures": 10,
            "satellite_refs": [
                "seg_01_esri_z17_z5_ngatuvungtau_ql1a.jpg",
            ],
            "staging_archived": False,
            "samples": [
                ("step_489_shot_1_stop37_1_v0.png", "fwd"),
                ("step_507_shot_2_stop38_2_v90.png", "right"),
                ("step_515_shot_4_stop39_4_v270.png", "left"),
                ("step_521_shot_1_stop40_1_v0.png", "fwd"),
                ("step_527_shot_2_stop41_2_v90.png", "right"),
                ("step_536_shot_4_stop42_4_v270.png", "left"),
                ("step_544_shot_2_stop43_ground_2_v90.png", "right"),
                ("step_550_shot_3_stop44_3_v180.png", "opp"),
                ("step_556_shot_4_stop45_4_v270.png", "left"),
                ("step_565_shot_3_stop46_3_v180.png", "opp"),
            ],
        },
    }

    out = {}
    for skey, cfg in specs.items():
        sv_abs = os.path.join(REPO_ROOT, cfg["streetview_dir"])
        sample_list = []
        for fname, flank in cfg["samples"]:
            fp = os.path.join(sv_abs, fname)
            if not os.path.isfile(fp):
                raise FileNotFoundError(f"Missing required Street View sample for {skey}: {fp}")
            digest = hashlib.sha256(open(fp, "rb").read()).hexdigest()
            sample_list.append({"file": fname, "sha256": digest, "flank": flank})
        out[skey] = {
            "blueprint_path": cfg["blueprint_path"],
            "streetview_dir": cfg["streetview_dir"],
            "streetview_stops": cfg["streetview_stops"],
            "streetview_captures": cfg["streetview_captures"],
            "dual_flank_verified": cfg["dual_flank_verified"],
            "flank_left_captures": cfg["flank_left_captures"],
            "flank_right_captures": cfg["flank_right_captures"],
            "opposite_dir_captures": cfg["opposite_dir_captures"],
            "streetview_sha256_samples": sample_list,
            "satellite_refs": cfg["satellite_refs"],
            "dem_source": dem_src_5 if skey == "km05" else dem_src_14,
            "staging_archived": cfg["staging_archived"],
        }
    return out


def run_validation_gates(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    manifest: dict,
    sector: dict,
    manifest_text: str,
    sector_text: str,
) -> dict:
    """Strict ADR-0008 Rev 5.2 mechanical self-audit before writing outputs."""
    # 1. 0-Emoji Gate & Zero Real Brands Gate
    for name, txt in (("route_manifest.json", manifest_text), ("seg_01_tphcm_bxmd.json", sector_text)):
        hits = EMOJI_RE.findall(txt)
        if hits:
            raise AssertionError(f"0-Emoji Gate failed in {name}: {hits[:4]}")
        bhits = FORBIDDEN_BRAND_RE.findall(txt)
        if bhits:
            raise AssertionError(f"Commercial IP Brand Neutrality failed in {name}: {bhits[:4]}")

    # 2. ZERO retro city_blocks & ZERO treeline_curtains Gate
    if len(sector.get("city_blocks", [])) != 0:
        raise AssertionError(f"city_blocks MUST be empty ([]), found {len(sector['city_blocks'])}")
    if len(sector.get("treeline_curtains", [])) != 0:
        raise AssertionError(f"treeline_curtains MUST be empty ([]), found {len(sector['treeline_curtains'])}")

    # 3. Curvature (>= 750 m on mainline) & Max Grade (<= 3.0% across Stage 3 & Stage 4) Gate
    max_grade_pct = 0.0
    for s_i in range(int(STAGE2_END_S), int(TOTAL_LENGTH_M), 5):
        dy = abs(cor.sample_y(float(s_i + 5)) - cor.sample_y(float(s_i)))
        grade_pct = (dy / 5.0) * 100.0
        if grade_pct > max_grade_pct:
            max_grade_pct = grade_pct
    if max_grade_pct > 3.0:
        raise AssertionError(f"Stage 3-4 mainline grade {max_grade_pct:.2f}% exceeds 3.0% cap!")

    # 4. Road Graph seams (0.000 m) & min turning radius (>= 18.0 m; >= 20.5 m turnaround) Gate
    edges = sector["road_graph"]["edges"]
    edges_by_id = {e["id"]: e for e in edges}
    seams = [
        ("ml_xalo_km04_west", "ml_cau_dong_nai"),
        ("ml_cau_dong_nai", "ml_xalo_km05_east"),
        ("ml_xalo_km05_east", "ml_cau_vuot_vung_tau"),
        ("ml_cau_vuot_vung_tau", "ml_ql1a_kcn_bienhoa"),
        ("apron_bienhoa_fuel_e", "apron_bienhoa_rest_e"),
        ("bxmd_moi_apron", "duong_so_13_exit"),
        ("song_hanh_right_e", "song_hanh_right_e_ind"),
        ("song_hanh_left_w", "song_hanh_left_w_ind"),
        ("sr_duong_thong_nhat_w", "sr_gara_binh_an_loop"),
        ("sr_gara_binh_an_loop", "sr_duong_so_4_w"),
    ]
    for ea, eb in seams:
        pa = edges_by_id[ea]["control_points"][-1][:3]
        pb = edges_by_id[eb]["control_points"][0][:3]
        d = math.sqrt(sum((pa[k] - pb[k]) ** 2 for k in range(3)))
        if d > 1e-4:
            raise AssertionError(f"Edge seam gap {d:.4f}m between {ea} and {eb}")

    sh_r_pts = sample_edge_catmull_xz(edges_by_id["song_hanh_right_e_ind"]["control_points"], substeps=12)
    for branch_id in ("apron_nam_dong_fuel_e", "sr_icd_port_loop_e"):
        cps = edges_by_id[branch_id]["control_points"]
        for end_lbl, pt in (("start", cps[0]), ("end", cps[-1])):
            d_min = min(
                dist_point_to_segment_xz(pt[0], pt[2], sh_r_pts[i][0], sh_r_pts[i][1], sh_r_pts[i + 1][0], sh_r_pts[i + 1][1])
                for i in range(len(sh_r_pts) - 1)
            )
            if d_min > 0.08:
                raise AssertionError(f"Stage 3 branch '{branch_id}' {end_lbl} gap {d_min:.3f}m from song_hanh_right_e_ind")

    min_r_report: dict[str, float] = {}
    for e in edges:
        mr = compute_min_turn_radius_xz(e["control_points"])
        min_r_report[e["id"]] = mr
        if len(e["control_points"]) >= 3 and mr < 18.0:
            raise AssertionError(f"Edge '{e['id']}' tight turn radius {mr:.2f}m (< 18.0m)")
    if min_r_report["km05_turnaround_loop"] < 20.5:
        raise AssertionError(f"km05_turnaround_loop min_R={min_r_report['km05_turnaround_loop']:.2f}m (< 20.5m)")
    if min_r_report["ml_xalo_km04_west"] < 750.0:
        raise AssertionError(f"ml_xalo_km04_west min_R={min_r_report['ml_xalo_km04_west']:.2f}m (< 750.0m)")
    if min_r_report["ml_xalo_km05_east"] < 750.0:
        raise AssertionError(f"ml_xalo_km05_east min_R={min_r_report['ml_xalo_km05_east']:.2f}m (< 750.0m)")

    # Verify BOTH bridge/flyover lengths (Cau Song Dong Nai == 453.0 m, Cau Vuot Vung Tau == 300.0 m)
    br_len = sample_polyline_at_s(edges_by_id["ml_cau_dong_nai"]["control_points"], 0.0)["total_length_m"]
    if abs(br_len - 453.0) > 0.35:
        raise AssertionError(f"ml_cau_dong_nai length {br_len:.2f}m != 453.0 m")
    fo_len = sample_polyline_at_s(edges_by_id["ml_cau_vuot_vung_tau"]["control_points"], 0.0)["total_length_m"]
    if abs(fo_len - 300.0) > 0.35:
        raise AssertionError(f"ml_cau_vuot_vung_tau length {fo_len:.2f}m != 300.0 m")

    # Verify river channel DEM cleanly carved below water_y = 1.80 m across open channel s = 3,740..4,130 m!
    max_river_dem = -1e9
    for s_chk in range(3740, 4135, 20):
        for l_chk in range(-360, 361, 60):
            rx_c, rz_c = cor.xz(float(s_chk), float(l_chk))
            dh = dem.sample(rx_c, rz_c)
            if dh > max_river_dem:
                max_river_dem = dh
    if max_river_dem >= WATER_Y_M - 0.5:
        raise AssertionError(f"River DEM not cleanly carved below water_y={WATER_Y_M}m: max={max_river_dem:.2f}m")

    # 5. ALL 133 Blender 5.3 GLBs present in sector & exist on disk
    used_assets: set[str] = set()
    for arr_key in ("hero_placements", "buildings", "foliage", "props"):
        for item in sector.get(arr_key, []):
            used_assets.add(str(item["asset"]))
    missing_133 = sorted(set(ASSET_PATHS.keys()) - used_assets)
    if missing_133:
        raise AssertionError(f"Missing required GLB asset(s) in sector JSON ({len(missing_133)}): {missing_133}")
    for key, rpath in ASSET_PATHS.items():
        abs_p = os.path.join(REPO_ROOT, *rpath.replace("res://", "").split("/"))
        if not os.path.isfile(abs_p):
            raise AssertionError(f"GLB asset missing on disk: {rpath}")

    # 6. ALL 16 QCVN Traffic Lights BEFORE Intersection + Gantries + Bridge/Flyover Parapets, XBraces, Piers & Lamps!
    tl_report: list[dict] = []
    gantry_report: list[dict] = []
    parapet_cnt = 0
    pier_cnt = 0
    fo_pier_cnt = 0
    fo_xbrace_cnt = 0
    abut_cnt = 0
    bridge_lamp_cnt = 0
    for p in sector["props"]:
        pa = p["asset"]
        if pa == "prop_vn_traffic_light":
            s_p = float(p["s_m"])
            j_s = float(p["junction_s_m"])
            lat_p = float(p["lat_m"])
            dir_p = str(p["approach_dir"])
            yw = float(p["yaw_rad"])
            f_loc = cor.sample(s_p, 0.0)
            tx, tz = f_loc["tx"], f_loc["tz"]
            rx, rz = f_loc["rx"], f_loc["rz"]
            arm_x, arm_z = -math.cos(yw), math.sin(yw)
            led_x, led_z = math.sin(yw), math.cos(yw)
            if dir_p == "nb":
                assert lat_p > 0.0 and s_p <= j_s - 15.0, f"NB traffic light s={s_p} NOT BEFORE jct s={j_s}!"
                arm_dot = arm_x * (-rx) + arm_z * (-rz)
                led_dot = led_x * (-tx) + led_z * (-tz)
            else:
                assert lat_p < 0.0 and s_p >= j_s + 15.0, f"SB traffic light s={s_p} NOT BEFORE jct s={j_s}!"
                arm_dot = arm_x * rx + arm_z * rz
                led_dot = led_x * tx + led_z * tz
            ec, hit_e = edge_idx.min_clearance(p["pos"][0], p["pos"][2])
            assert arm_dot >= 0.999 and led_dot >= 0.999 and ec >= 0.25, f"TL failed at s={s_p}: arm={arm_dot:.4f} led={led_dot:.4f} ec={ec:.2f} ({hit_e})"
            tl_report.append({
                "s_m": s_p, "lat_m": lat_p, "dir": dir_p, "jct_s": j_s,
                "pos": p["pos"], "yaw_rad": yw, "yaw_deg": p["yaw_deg"],
                "arm_dot": round(arm_dot, 4), "led_dot": round(led_dot, 4), "edge_clear_m": round(ec, 2),
            })
        elif pa in ("prop_vn_gantry_lane_blue", "prop_vn_gantry_ql1_ql51_sign"):
            f_loc = cor.sample(float(p["s_m"]), 0.0)
            yw = float(p["yaw_rad"])
            arm_x, arm_z = -math.cos(yw), math.sin(yw)
            face_x, face_z = math.sin(yw), math.cos(yw)
            arm_dot = arm_x * (-f_loc["rx"]) + arm_z * (-f_loc["rz"])
            face_dot = face_x * (-f_loc["tx"]) + face_z * (-f_loc["tz"])
            ec, hit_g = edge_idx.min_clearance(p["pos"][0], p["pos"][2])
            assert arm_dot >= 0.999 and face_dot >= 0.999 and ec >= 0.25, f"{pa} failed: arm={arm_dot:.4f} face={face_dot:.4f} ec={ec:.2f} ({hit_g})"
            gantry_report.append({"id": pa, "s_m": p["s_m"], "pos": p["pos"], "arm_dot": round(arm_dot, 4), "face_dot": round(face_dot, 4)})
        elif pa == "hero_bridge_dongnai_parapet_span":
            parapet_cnt += 1
            f_loc = cor.sample(float(p["s_m"]), 0.0)
            yw = float(p["yaw_rad"])
            px_x, px_z = math.cos(yw), -math.sin(yw)
            side_sign = 1.0 if p.get("bridge_side") == "se" else -1.0
            out_dot = px_x * (side_sign * f_loc["rx"]) + px_z * (side_sign * f_loc["rz"])
            assert out_dot >= 0.999, f"Bridge parapet outward dot={out_dot:.4f} < 0.999 at s={p['s_m']}"
        elif pa == "hero_dong_nai_bridge_pier":
            pier_cnt += 1
            f_loc = cor.sample(float(p["s_m"]), 0.0)
            pier_top = float(p["pos"][1]) + 13.50
            assert pier_top < f_loc["y"] - 0.40, f"Bridge pier pokes near deck at s={p['s_m']}: top={pier_top:.2f} vs deck={f_loc['y']:.2f}"
            assert float(p["pos"][1]) < WATER_Y_M - 1.5, f"Bridge pier base above waterline at s={p['s_m']}"
        elif pa == "hero_vungtau_flyover_pier":
            fo_pier_cnt += 1
            s_pp = float(p["s_m"])
            assert abs(s_pp - JCT_7_VUNG_TAU_S) >= 25.0, f"Flyover pier at s={s_pp} too close to underpass s={JCT_7_VUNG_TAU_S}!"
            f_loc = cor.sample(s_pp, 0.0)
            assert float(p["pos"][1]) + 7.60 < f_loc["y"] - 0.50, f"Flyover pier pokes into deck at s={s_pp}!"
            assert float(p["pos"][1]) < VUNG_TAU_GROUND_Y - 0.50, f"Flyover pier floating above ground at s={s_pp}!"
        elif pa == "hero_vungtau_flyover_xbrace":
            fo_xbrace_cnt += 1
            s_xb = float(p["s_m"])
            sc_z = float(p.get("scale", [1.0, 1.0, 1.0])[2])
            hl = 15.0 * sc_z
            y_lo_deck = min(cor.sample_y(s_xb - hl), cor.sample_y(s_xb + hl))
            assert float(p["pos"][1]) + 1.45 <= y_lo_deck - 0.02, f"Flyover xbrace pokes above asphalt at s={s_xb}!"
            if abs(s_xb - JCT_7_VUNG_TAU_S) <= 30.0:
                assert float(p["pos"][1]) - VUNG_TAU_GROUND_Y >= 5.0, f"Insufficient underpass clearance at s={s_xb}!"
        elif pa == "hero_bridge_abutment_wing":
            abut_cnt += 1
        elif pa == "prop_vn_bridge_lamp_single":
            bridge_lamp_cnt += 1
            f_loc = cor.sample(float(p["s_m"]), 0.0)
            yw = float(p["yaw_rad"])
            arm_x, arm_z = -math.cos(yw), math.sin(yw)
            side_sign = 1.0 if p.get("bridge_side") == "se" else -1.0
            in_dot = arm_x * (-side_sign * f_loc["rx"]) + arm_z * (-side_sign * f_loc["rz"])
            assert in_dot >= 0.999, f"Bridge lamp arm_dot={in_dot:.4f} < 0.999 at s={p['s_m']}"

    assert len(tl_report) == 16, f"Expected 16 BEFORE-intersection traffic lights, got {len(tl_report)}"
    assert parapet_cnt == 50, f"Expected 50 parapet spans (30 river + 20 flyover), got {parapet_cnt}"
    assert pier_cnt == 7, f"Expected 7 river bridge piers, got {pier_cnt}"
    assert fo_pier_cnt == 7, f"Expected 7 flyover piers, got {fo_pier_cnt}"
    assert fo_xbrace_cnt == 18, f"Expected 18 flyover xbrace modules, got {fo_xbrace_cnt}"
    assert abut_cnt == 4, f"Expected 4 bridge abutment wings, got {abut_cnt}"
    assert bridge_lamp_cnt >= 34, f"Expected >= 34 bridge+flyover lamps, got {bridge_lamp_cnt}"

    # Verify ALL Stage 3, Stage 4 & Stage 5 overhead gantries face oncoming NB drivers squarely (face_dot >= 0.999)!
    for req_gantry in ("hero_tan_van_overpass_gantry", "hero_bridge_entry_gantry", "hero_vungtau_qcvn_gantry"):
        found_g = False
        for h in sector["hero_placements"]:
            if h["asset"] == req_gantry:
                f_loc = cor.sample(float(h["s_m"]), 0.0)
                yw = float(h["yaw_rad"])
                face_x, face_z = math.sin(yw), math.cos(yw)
                face_dot = face_x * (-f_loc["tx"]) + face_z * (-f_loc["tz"])
                assert face_dot >= 0.999, f"{req_gantry} face_dot={face_dot:.4f} < 0.999"
                gantry_report.append({"id": req_gantry, "s_m": h["s_m"], "pos": h["pos"], "arm_dot": 1.0, "face_dot": round(face_dot, 4)})
                found_g = True
        assert found_g, f"Missing required gantry {req_gantry}"

    # 7. Exact 2D SAT Zero-Overlap Gate (All Buildings, Landmark Heroes & Large Port/Truck Equipment) + Road Clearance!
    drive_through_heroes = {
        "hero_gantry_qcvn_km01", "hero_tan_van_overpass_gantry", "hero_bridge_entry_gantry", "hero_vungtau_qcvn_gantry",
        "hero_bxmd_gate", "hero_metro_viaduct_span",
        "hero_den_hung_gate", "hero_gara_binh_an", "hero_tram_xang_hiep_phu",
        "hero_tram_xang_nam_dong", "hero_port_gate_tan_phuc",
        "hero_tram_xang_bienhoa_dong", "hero_tram_dung_bienhoa",
    }
    ground_hero_obbs: list[tuple[float, float, float, float, float, str]] = []
    for h in sector["hero_placements"]:
        ha = h["asset"]
        if ha in ("hero_gantry_qcvn_km01", "hero_tan_van_overpass_gantry", "hero_bridge_entry_gantry", "hero_vungtau_qcvn_gantry", "hero_metro_viaduct_span"):
            continue
        hobb = hero_world_obb(h, extra_pad=0.0)
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(hobb, prev_h[:5], pad=0.0):
                raise AssertionError(f"Hero overlap between {h['id']} and {prev_h[5]}!")
        if ha not in drive_through_heroes and ha != "hero_bxmd_moi_terminal":
            for px, pz in obb_corners_xz(*hobb):
                ec, hit_e = edge_idx.min_clearance(px, pz)
                if ec < 1.5:
                    raise AssertionError(f"Hero '{h['id']}' encroaches edge '{hit_e}': clear={ec:.2f}m")
        ground_hero_obbs.append((hobb[0], hobb[1], hobb[2], hobb[3], hobb[4], h["id"]))

    b_obbs: list[tuple[float, float, float, float, float, str]] = []
    belt_counts = Counter()
    for idx_b, b in enumerate(sector["buildings"]):
        belt_counts[int(b.get("belt", 1))] += 1
        bw, bd = FOOTPRINTS_XZ[b["asset"]]
        sc_xz = float(b["scale"][0])
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = float(b["yaw_rad"])
        bx, _, bz = b["pos"]
        cur = (bx, bz, ew, ed, yw)
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(cur, prev_h[:5], pad=0.0):
                raise AssertionError(f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) overlaps hero {prev_h[5]}!")
        for j, prev in enumerate(b_obbs):
            if obb_overlap_sat(cur, prev[:5], pad=0.0):
                raise AssertionError(f"Building overlap between #{idx_b} ({b['asset']}) and #{j} ({prev[5]})")
        b_obbs.append((bx, bz, ew, ed, yw, b["asset"]))

        for px, pz in obb_corners_xz(*cur):
            c_pt, hit_pt = edge_idx.min_clearance(px, pz)
            if c_pt < 2.2:
                raise AssertionError(f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) encroaches '{hit_pt}': {c_pt:.2f}m")

    port_prop_obbs: list[tuple[float, float, float, float, float, str]] = []
    for p in sector["props"]:
        pa = p["asset"]
        if pa not in ("prop_vn_reach_stacker_port", "prop_vn_parked_container_tractor", "prop_vn_parked_chassis_flatbed"):
            continue
        pw, pd = FOOTPRINTS_XZ[pa]
        pobb = (float(p["pos"][0]), float(p["pos"][2]), pw, pd, float(p["yaw_rad"]))
        for px, pz in obb_corners_xz(*pobb):
            ec, hit_e = edge_idx.min_clearance(px, pz)
            if ec < 1.5:
                raise AssertionError(f"Equipment prop '{pa}' @ s={p['s_m']} encroaches '{hit_e}': clear={ec:.2f}m")
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(pobb, prev_h[:5], pad=0.0):
                raise AssertionError(f"Equipment prop '{pa}' @ s={p['s_m']} overlaps hero {prev_h[5]}!")
        for prev_b in b_obbs:
            if obb_overlap_sat(pobb, prev_b[:5], pad=0.0):
                raise AssertionError(f"Equipment prop '{pa}' @ s={p['s_m']} overlaps building {prev_b[5]}!")
        for prev_p in port_prop_obbs:
            if obb_overlap_sat(pobb, prev_p[:5], pad=0.0):
                raise AssertionError(f"Equipment prop '{pa}' @ s={p['s_m']} overlaps {prev_p[5]}!")
        port_prop_obbs.append((pobb[0], pobb[1], pobb[2], pobb[3], pobb[4], pa))

    # 8. Stage 2 + Stage 3 + Stage 4 Belt 1 Strict Adjacency Anti-Repetition Gate (ZERO adjacent duplicates!)
    for flank_sign, flank_lbl in ((-1, "NW"), (1, "SE")):
        b1_flank = []
        for b in sector["buildings"]:
            if int(b.get("belt", 1)) != 1 or float(b["s_m"]) < 1050.0:
                continue
            sb, lb = cor.to_slat(b["pos"][0], b["pos"][2])
            if abs(lb) > 48.0:
                continue
            if (lb < 0 and flank_sign < 0) or (lb > 0 and flank_sign > 0):
                b1_flank.append((sb, b["asset"]))
        b1_flank.sort(key=lambda t: t[0])
        for i in range(len(b1_flank) - 1):
            if b1_flank[i][1] == b1_flank[i + 1][1] and abs(b1_flank[i + 1][0] - b1_flank[i][0]) < 45.0:
                raise AssertionError(
                    f"Belt 1 {flank_lbl} adjacent duplicate '{b1_flank[i][1]}' at s={b1_flank[i][0]:.1f} & {b1_flank[i + 1][0]:.1f}"
                )

    # 9. Manifest, Zones (17 total / 4 selectable), POIs (15), Bridge Spans (2), Rivers (2), Interact Zones (7) & Survey Evidence (50 hashes) Gate
    sel_zones = [zid for zid, z in manifest["zones"].items() if z.get("selectable")]
    assert len(manifest["zones"]) == 17, f"Expected 17 zones, got {len(manifest['zones'])}"
    assert sel_zones == ["bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau"], f"Selectable zones mismatch: {sel_zones}"
    assert len(manifest["pois"]) == 15, f"Expected 15 POIs, got {len(manifest['pois'])}"
    iz_ids = {z["id"] for z in sector["interact_zones"]}
    req_iz = {
        "rest_bxmd_moi", "repair_gara_binh_an", "fuel_tram_xang_hiep_phu", "fuel_tram_xang_nam_dong",
        "fuel_tram_xang_bien_hoa", "rest_tram_dung_bien_hoa", "turnaround_km05",
    }
    assert iz_ids == req_iz, f"Interact zones mismatch: got {sorted(iz_ids)}, expected {sorted(req_iz)}"
    assert len(sector["bridge_spans"]) == 2
    assert {b["edge_id"] for b in sector["bridge_spans"]} == {"ml_cau_dong_nai", "ml_cau_vuot_vung_tau"}
    assert len(sector["river_polygons"]) == 2
    assert set(sector["survey_evidence"].keys()) == {"km01", "km02", "km03", "km04", "km05"}
    total_hashes = sum(len(v["streetview_sha256_samples"]) for v in sector["survey_evidence"].values())
    assert total_hashes == 50, f"Expected 50 SHA-256 samples across km01..km05, got {total_hashes}"
    assert abs(float(sector["connector_out"]["s_m"]) - TOTAL_LENGTH_M) < 1e-4
    assert sector["connector_out"]["node_id"] == "n_ml_5200"

    return {
        "min_r_report": min_r_report,
        "max_grade_pct": round(max_grade_pct, 2),
        "max_river_dem": round(max_river_dem, 2),
        "bridge_len_m": round(br_len, 2),
        "flyover_len_m": round(fo_len, 2),
        "tl_report": tl_report,
        "gantry_report": gantry_report,
        "belt_counts": dict(sorted(belt_counts.items())),
        "unique_assets": len(used_assets),
        "total_hashes": total_hashes,
        "bridge_modules": {
            "parapets": parapet_cnt, "river_piers": pier_cnt, "flyover_piers": fo_pier_cnt,
            "flyover_xbraces": fo_xbrace_cnt, "abutments": abut_cnt, "lamps": bridge_lamp_cnt,
        },
    }


def main() -> int:
    if not os.path.isfile(REAL_GEO_PATH):
        print(f"[ERROR] Missing real geo dataset: {REAL_GEO_PATH}", file=sys.stderr)
        return 1
    if not os.path.isfile(REAL_GEO_KM05_PATH):
        print(f"[ERROR] Missing Stage 5 real geo dataset: {REAL_GEO_KM05_PATH}", file=sys.stderr)
        return 1

    with open(REAL_GEO_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)
    with open(REAL_GEO_KM05_PATH, "r", encoding="utf-8") as f:
        geo5 = json.load(f)

    rng = random.Random(20260221)
    rng_km03 = random.Random(20260321)
    rng_km04 = random.Random(20260421)
    rng_km05 = random.Random(20260521)
    cor = RealCorridorSampler(geo["mainline"])
    bm = geo5["bbox_metric_xz"]
    bbox_xz = {
        "x_min": r2(bm["x_min"]),
        "x_max": r2(bm["x_max"]),
        "z_min": r2(bm["z_min"]),
        "z_max": r2(bm["z_max"]),
    }
    dg4 = geo["dem_grid"]
    dg = geo5["dem_grid"]
    reclaimed_rows = build_reclaimed_dem_rows(cor, bm, dg)
    dg_reclaimed = dict(dg)
    dg_reclaimed["rows_s_to_n"] = reclaimed_rows
    dem = DemSampler(bm, dg_reclaimed)

    # 1. Road Graph
    road_graph, meta = build_road_graph(cor, dem)
    edge_idx = EdgeClearanceIndex(road_graph["edges"])

    # 2. Heroes, Buildings, Street Props/Flyover Modules/Wires/Fences/RetainingWalls, Foliage, Landuse, Rivers, Bridge Spans, Interact Zones
    heroes = build_hero_placements(cor, dem, meta)
    buildings, bldg_obbs = build_buildings(cor, dem, edge_idx, heroes, meta, rng, rng_km03, rng_km04, rng_km05)
    props, crosswalks, median_breaks, overhead_wires, fences, extra_street = build_traffic_and_street_props(
        cor, dem, edge_idx, heroes, bldg_obbs, meta
    )
    foliage = build_foliage(cor, dem, edge_idx, bldg_obbs, props, meta, rng, rng_km03, rng_km04, rng_km05)
    landuse_zones = build_landuse_zones(cor)
    river_polygons = build_river_polygons(cor)
    bridge_spans = build_bridge_spans()
    interact_zones = build_interact_zones(cor, meta)
    survey_evidence = build_survey_evidence(dg4, dg)

    dem_heightfield = {
        "bbox_xz": bbox_xz,
        "x_min": bbox_xz["x_min"],
        "x_max": bbox_xz["x_max"],
        "z_min": bbox_xz["z_min"],
        "z_max": bbox_xz["z_max"],
        "nx": int(dg["nx"]),
        "nz": int(dg["nz"]),
        "elev_min_m": r2(dg["elev_min_m"]),
        "elev_max_m": r2(dg["elev_max_m"]),
        "water_y_m": WATER_Y_M,
        "rows_s_to_n": reclaimed_rows,
    }

    sector_payload = {
        "sector_id": "seg_01_tphcm_bxmd",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "stage": "stage_5_km05",
        "index": 0,
        "s_start_m": 0.0,
        "s_end_m": TOTAL_LENGTH_M,
        "total_length_m": TOTAL_LENGTH_M,
        "water_y_m": WATER_Y_M,
        "origin_gps": geo["origin_gps"],
        "bbox_metric_xz": bbox_xz,
        "connector_out": meta["connector_out"],
        "survey_evidence": survey_evidence,
        "road_graph": road_graph,
        "dem_heightfield": dem_heightfield,
        "river_polygons": river_polygons,
        "bridge_spans": bridge_spans,
        "hero_placements": heroes,
        "hero_pois": heroes,
        "buildings": buildings,
        "foliage": foliage,
        "props": props,
        "interact_zones": interact_zones,
        "median_planters": False,
        "median_breaks": median_breaks,
        "crosswalks": crosswalks,
        "overhead_wires": overhead_wires,
        "fences": fences,
        "retaining_walls": extra_street["retaining_walls"],
        "road_details": extra_street["road_details"],
        "city_blocks": [],
        "treeline_curtains": [],
        "landuse_zones": landuse_zones,
    }

    manifest_payload = build_route_manifest(cor, meta, geo)

    manifest_text = json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n"
    sector_text = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"

    report = run_validation_gates(cor, dem, edge_idx, manifest_payload, sector_payload, manifest_text, sector_text)

    os.makedirs(os.path.dirname(MANIFEST_OUT_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(SECTOR_OUT_PATH), exist_ok=True)
    with open(MANIFEST_OUT_PATH, "w", encoding="utf-8", newline="\n") as mf:
        mf.write(manifest_text)
    with open(SECTOR_OUT_PATH, "w", encoding="utf-8", newline="\n") as sf:
        sf.write(sector_text)

    m_kb = len(manifest_text.encode("utf-8")) / 1024.0
    s_kb = len(sector_text.encode("utf-8")) / 1024.0
    stg5_bldgs = sum(1 for b in buildings if float(b["s_m"]) >= 4200.0)
    stg5_fol = sum(1 for f in foliage if float(f["s_m"]) >= 4200.0)
    stg5_props = sum(1 for p in props if float(p["s_m"]) >= 4200.0)
    print(f"[OK] Wrote {MANIFEST_OUT_PATH} ({m_kb:.1f} KB, {len(manifest_payload['zones'])} zones [4 selectable], {len(manifest_payload['pois'])} POIs)")
    print(
        f"[OK] Wrote {SECTOR_OUT_PATH} ({s_kb:.1f} KB, city_blocks=0, treeline_curtains=0, "
        f"unique_GLBs={report['unique_assets']}/133, hashes={report['total_hashes']}, "
        f"bridge_len={report['bridge_len_m']:.1f}m, flyover_len={report['flyover_len_m']:.1f}m, "
        f"max_grade={report['max_grade_pct']:.2f}%, max_river_dem={report['max_river_dem']:.2f}m)"
    )
    print(
        f"[COUNTS] edges={len(road_graph['edges'])} | nodes={len(road_graph['nodes'])} | "
        f"heroes={len(heroes)} | buildings={len(buildings)} (stg5=+{stg5_bldgs}, belts={report['belt_counts']}) | "
        f"foliage={len(foliage)} (stg5=+{stg5_fol}) | props={len(props)} (stg5=+{stg5_props}) | "
        f"bridge_modules={report['bridge_modules']} | traffic_lights={len(report['tl_report'])} | "
        f"wires={len(overhead_wires)} | fences={len(fences)} ({len({f['kind'] for f in fences})} styles) | "
        f"retaining_walls={len(sector_payload['retaining_walls'])} | rivers={len(river_polygons)} | "
        f"bridge_spans={len(bridge_spans)} | interact_zones={len(interact_zones)}"
    )
    print(f"[STAGE5_HEROES] {[(h['id'], h['pos'], h['yaw_deg']) for h in heroes if float(h.get('s_m', 0.0)) >= 4200.0]}")
    print(f"[INTERACT_ZONES] {[(z['id'], z['kind'], z['pos']) for z in interact_zones]}")
    print(f"[CONNECTOR_OUT] {meta['connector_out']}")
    print("[GANTRIES]")
    for gb in report["gantry_report"]:
        print(f"  {gb['id']:30s} s={gb['s_m']:6.1f}m pos={gb['pos']} arm_dot={gb['arm_dot']:.4f} face_dot={gb['face_dot']:.4f}")
    print("[MAINLINE_AND_STAGE5_EDGES]")
    for eid in (
        "ml_xalo_km04_west", "ml_cau_dong_nai", "ml_xalo_km05_east", "ml_cau_vuot_vung_tau", "ml_ql1a_kcn_bienhoa",
        "sr_vungtau_ground_se", "sr_vungtau_ground_nw", "sr_ql51_levanduyet_underpass",
        "apron_bienhoa_fuel_e", "apron_bienhoa_rest_e", "km05_turnaround_loop",
    ):
        e = meta["edges_by_id"][eid]
        info = sample_polyline_at_s(e["control_points"], 0.0)
        mr = report["min_r_report"][eid]
        r_txt = f"min_R={mr:.1f}m" if mr < 1e7 else "straight"
        print(
            f"  {eid:30s} profile={e['profile']:15s} w={e['width_m']:4.1f}m "
            f"len={info['total_length_m']:6.1f}m pts={len(e['control_points']):3d} bridge={e['bridge']} {r_txt}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
