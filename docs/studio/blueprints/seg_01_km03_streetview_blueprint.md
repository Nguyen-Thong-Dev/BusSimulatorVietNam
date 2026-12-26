# Stage 3 Master Street-View Blueprint: `seg_01_km03` (`Km 2.10` — `Km 3.20`: Nga Ba Tan Van -> ICD Tan Van -> Cau Dong Nai Approach, `v0.2.1`)

- **Authority:** Founder-Locked `ADR-0008 Rev 5.1` (3-Belt `150 m` Deep Corridor, `+28` Bespoke Street-View 3D GLBs per Km, Live POIs, `1P Prims <= 330k`, `Direct VRAM <= 230 MB`, `DC < 350`, **STRICT Political & Commercial IP Neutrality from Stage 3 Onward**)
- **Corridor:** Seamless G1-smooth continuation from Stage 2 `connector_out` (`s = 2,100.0 m`, `pos = [1128.06, 3.15, -1666.5]`, `yaw = -35.76 deg`) sweeping RIGHT along real Xa Lo Ha Noi curvature (`-35.76 deg -> -69.0 deg` ENE across `s = 2,150..2,750 m`) and climbing authentically along the **Cau Vuot Tan Van** elevated grade (`Y = 3.15 m -> 10.68 m`) to Stage 3 endpoint `s = 3,200.0 m` (primed for Stage 4 `Cau Song Dong Nai 453 m -> Bien Hoa`).
- **Primary Field Evidence (Gitignored `_staging/geo/` — `0 B` in `assets/`):**
  - `40` real 2024 Mapillary `360`-degree `1280x800` captures across `10` stops (`Stop 17..26`, `~100 m` intervals) in `_staging/geo/streetview_km03/`
  - High-res Esri z17 satellite mosaics (`seg_01_esri_z17_z3_tanvan_icd.jpg`, `seg_01_esri_z17_z4_caudongnai_bienhoa.jpg`)
  - Real GPS alignment + AWS Terrarium 30m DEM (`seg_01_tphcm_bxmd_real_geo.json`)

---

## 1. Strict Stage 3+ Political & Commercial IP Neutrality Rules (Founder-Locked)
1. **ZERO Political / State / Military / Religious Signage or Symbols:** No political flags, party emblems, propaganda banners, government/police/military compounds, or religious text/spires anywhere in Stage 3+ meshes, textures, signs, or props. Any real-world spot containing such elements is replaced with neutral everyday Vietnamese architecture, residential towers, telecom towers, or tropical parkland.
2. **ZERO Real-World Copyrighted Brands or Real Storefront Names:** Never use real petrol brands (Petrolimex, PVOIL, Saigon Petro, Comeco), real shipping/logistics logos (MSC, Maersk, Gemadept, Tan Cang, J&T, HS Global), real vehicle/tire brands (Thaco, Hyundai, UD, FAW, Maxxis, Elig), or real roadside store names.
3. **100% Natural Original Everyday Vietnamese Naming:**
   - Petrol Station (Stop 20, LIVE `FuelPadTrigger`): **`TRAM XANG DAU NAM DONG`** (amber-gold & deep-teal canopy)
   - Container Depot Entrance (Stop 19 SE): **`BAI CONTAINER TAN PHUC`**
   - Container Port & Freight Warehouse (Stops 21-23 SE): **`CANG HANG HOA BEN SONG`**
   - Machinery Yards (Stops 17-18): **`CO GIOI THANH DAT`** / **`MAY CONG TRINH AN PHU`**
   - Tire/Rim Repair & Roadside Eatery (Stop 25 SE): **`MAM VO XE TAI HOA BINH`** & **`COM BINH DAN DONG QUE`**
   - Roadside Mechanical Garage (Stop 24 SE): **`GARA CO KHI MINH TAM`**
   - QCVN Highway Signs (pure neutral geography): **`TP. BIEN HOA - QL.1A - DA LAT`**, **`DT.743 - DI AN`**, **`CANG BEN SONG`**, **`CAU DONG NAI 500m`**
   - Highway Safety Billboards: **`AN TOAN GIAO THONG - HANH PHUC MOI NHA`** & bare steel lattice frame

---

## 2. Meter-by-Meter Real-World Plan (`Stop 17..26`, `Km 2.10 – Km 3.20`)

| Station & Stop | Street-View Ref | Left (NW) Flank (`Belt 1 -> 2 -> 3`) | Right (SE) Flank (`Belt 1 -> 2 -> 3`) |
| :--- | :--- | :--- | :--- |
| **Stop 17 (`Km 2.16`, `s=2,110–2,220 m`)** | `step_305_shot_1..4` | Machinery yard + royal palm row + `prop_vn_billboard_safety_mono` + Belt 2 warehouses + Belt 3 high-rise skyline | **`kit_vn_machinery_yard_accordion`** (white folding accordion steel picket fence + teal/orange excavators) + Belt 2/3 woodland & yards |
| **Stop 18 (`Km 2.26`, `s=2,220–2,315 m`)** | `step_311_shot_1..4` | `kit_vn_machinery_yard_accordion` + `kit_vn_tanvan_shophouse_3f_glass` + **`hero_tan_van_overpass_gantry`** (`s=2,310 m`, neutral QCVN directional portal!) | Heavy machinery yard + `"accordion_white"` fence + container depot perimeter + Belt 3 container port horizon |
| **Stop 19 (`Km 2.35`, `s=2,315–2,415 m`)** | `step_317_shot_1..4` | **Nga Ba Tan Van (`s=2,360 m`, branching NW `sr_dt743_tan_van_w` w/ BEFORE-intersection countdown lights at `s=2,342 m / 2,378 m`, open crosswalk & box junction):** `kit_vn_tanvan_townhouse_2f_balcony`, `kit_vn_shophouse_1f_tin`, utility poles | **`hero_port_gate_tan_phuc`** (wide drive-through steel container depot portal on connected SE `sr_icd_port_loop_e`!) + **`kit_vn_container_stack_4h_a`** + **`kit_vn_container_stack_4h_b`** + `prop_vn_parked_container_tractor` |
| **Stop 20 (`Km 2.45`, `s=2,415–2,520 m`)** | `step_326_shot_1..4` | **`prop_vn_sign_urban_zone`** (QCVN blue city-silhouette sign) + **`tree_vn_tamarind_overhang`** + **`kit_vn_aggregate_yard_fence`** (concrete-pillar iron fence + aggregate yard) + **`shrub_vn_highway_hedge`** grassy separator + Belt 2/3 urban clusters | **LIVE `hero_tram_xang_nam_dong`** (`apron_nam_dong_fuel_e` branching off SE frontage with live `FuelPadTrigger` under amber-teal canopy!) + container yard stacks behind |
| **Stop 21 (`Km 2.55`, `s=2,520–2,625 m`)** | `step_332_shot_1..4` | `kit_vn_container_stack_3h_lshape` behind concrete-pillar iron fence + `tree_vn_tamarind_overhang` + red/white overpass ramp divider | Connected **`sr_icd_port_loop_e`** winding past **`hero_port_warehouse_dock`** (`CANG HANG HOA BEN SONG`), **`prop_vn_reach_stacker_port`**, **`kit_vn_container_stack_4h_a/b`** + **`prop_vn_billboard_frame_bare`** |
| **Stop 22 (`Km 2.65`, `s=2,625–2,735 m`)** | `step_338_shot_1..4` | Climbing **Cau Vuot Tan Van** grade (`Y=3.2->5.5 m`): `kit_vn_tanvan_townhouse_2f_balcony`, `kit_vn_tanvan_shophouse_3f_glass`, `forest_vn_hill_grove`, `kit_vn_highrise_bienhoa_grey` in Belt 3 | Panoramic view over **ICD Port**: **`prop_vn_billboard_frame_bare`**, **`hero_port_jib_crane_pair`** (2 cranes), **`kit_vn_container_stack_4h_a/b`**, **`kit_vn_belt3_port_horizon`**, **`hero_river_barge_cargo`** at SE Belt 3 waterfront |
| **Stop 23 (`Km 2.78`, `s=2,735–2,865 m`)** | `step_344_shot_1..4` | Cresting **Cau Vuot Tan Van** (`Y=5.5->7.5 m`, flanked by MSE precast concrete retaining walls): dense broadleaf canopy + Belt 2 Tan Van homes + `kit_vn_highrise_bienhoa_grey` skyline (neutral — NO religious/political spires!) | Iconic **`hero_tan_van_terracotta_villa`** (3-story orange-tiled multi-gable hall) + **`hero_port_admin_hiproof`** (white hip-roof office) + **`hero_port_jib_crane_pair`** (2 more cranes = 4 total!) + container stacks + river barge! |
| **Stop 24 (`Km 2.91`, `s=2,865–2,985 m`)** | `step_353_shot_1..4` | Climbing/rolling ridge (`Y=7.5->8.6 m`) w/ MSE retaining wall flanks, `prop_vn_billboard_safety_mono`, dense `tree_vn_tamarind_overhang` & `kit_vn_belt3_cluster_urban` | Lower SE frontage **`kit_vn_blue_tin_garage_shop`** (`GARA CO KHI MINH TAM`), `prop_vn_parked_container_tractor`, `sr_icd_port_loop_e` rejoining SE frontage (`s=2,960 m` w/ BEFORE lights at `s=2,944 / 2,976 m`), Belt 3 `kit_vn_highrise_bienhoa_grey` |
| **Stop 25 (`Km 3.05`, `s=2,985–3,105 m`)** | `step_359_shot_1..4` | Dense mature `tree_vn_tamarind_overhang` + `forest_vn_hill_grove` + `kit_vn_tanvan_townhouse_2f_balcony` + Belt 3 Bien Hoa high-rise towers | Authentic attached SE frontage row under dense shade trees: **`kit_vn_tire_rim_shop_tanvan`** (`MAM VO XE TAI HOA BINH`) + **`kit_vn_eatery_com_binh_dan`** (`COM BINH DAN DONG QUE`) + `prop_vn_billboard_frame_bare` |
| **Stop 26 (`Km 3.20`, `s=3,105–3,200 m`)** | `step_365_shot_1..4` | Wide multi-lane ridge (`Y=9.5->10.7 m`): dense dark-green tree line (`tree_vn_banyan_dense`, `forest_vn_hill_grove`) + `kit_vn_tanvan_shophouse_3f_glass` + `kit_vn_highrise_bienhoa_grey` | **`prop_vn_telecom_tower_lattice`** (tall galvanized lattice tower) + `kit_vn_blue_tin_garage_shop` + lush trees + **Stage 3 Turnaround Loop (`s=3,182 m`, `min_R>=20 m`) + 5 Roadwork Barriers (`s=3,196 m`)** + exact `connector_out` at `s=3,200.0 m`! |

---

## 3. Real GPS Survey Coordinates & Dual-Flank Coverage (`_staging/geo/streetview_km03/`)

- **DEM Source:** AWS Terrarium 30m DEM (`_staging/geo/seg_01_tphcm_bxmd_real_geo.json`, corridor `elev_min = -21.02 m`, `elev_max = 41.15 m`, Stage 3 road grade `3.02 m -> 10.68 m`)
- **Satellite References:** `seg_01_esri_z17_z3_tanvan_icd.jpg`, `seg_01_esri_z17_z4_caudongnai_bienhoa.jpg`
- **Street View Coverage:** `40` real 2024 Mapillary 360-degree `1024x640` captures across `10` stops (`Stop 17..26`, full `v0/v90/v180/v270` quads covering Left NW, Right SE & opposite direction)

| Stop | Station (`s_m`) | GPS Latitude | GPS Longitude | Road Elev (`Y`) | Flanks Verified |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **Stop 17** | `2160 m` | `10.89481` | `106.82494` | `3.14 m` | Left (NW), Right (SE) & Opposite (`Cua Ngo Tan Van`) |
| **Stop 18** | `2260 m` | `10.89551` | `106.82551` | `3.11 m` | Left (NW), Right (SE) & Opposite (`Khuc Cua & Gia Long Mon 26 m`) |
| **Stop 19** | `2360 m` | `10.89615` | `106.82615` | `3.06 m` | Left (NW), Right (SE) & Opposite (`Nga Ba Tan Van DT.743`) |
| **Stop 20** | `2445 m` | `10.89663` | `106.82675` | `3.02 m` | Left (NW), Right (SE) & Opposite (`Tram Xang Dau Nam Dong`) |
| **Stop 21** | `2550 m` | `10.89714` | `106.82756` | `3.09 m` | Left (NW), Right (SE) & Opposite (`Cong Bai Container Tan Phuc / ICD`) |
| **Stop 22** | `2660 m` | `10.89757` | `106.82847` | `5.19 m` | Left (NW), Right (SE) & Opposite (`Leo Cau Vuot Tan Van / 4 Can Truc`) |
| **Stop 23** | `2780 m` | `10.89796` | `106.82949` | `7.96 m` | Left (NW), Right (SE) & Opposite (`Dinh Cau Vuot / Biet Thu Ngoi Cam`) |
| **Stop 24** | `2910 m` | `10.89838` | `106.83060` | `8.53 m` | Left (NW), Right (SE) & Opposite (`Tuong Chan MSE & Den s=2944`) |
| **Stop 25** | `3050 m` | `10.89883` | `106.83180` | `9.84 m` | Left (NW), Right (SE) & Opposite (`Mam Vo Hoa Binh & Com Binh Dan`) |
| **Stop 26** | `3182 m` | `10.89925` | `106.83292` | `10.66 m` | Left (NW), Right (SE) & Opposite (`Thap Vien Thong & Dau Cau Dong Nai`) |

---

## 4. v0.2.2 Living River Port & Urban Depth Blueprint

- **Scope (`Km 2.10 - Km 3.20`, `s = 2,100..3,200 m`):** Upgrades Km 03 from sparse riverfront yards and abrupt side-road closures into a dense, Esri z17 satellite-verified (`seg_01_esri_z17_z3_tanvan_icd.jpg`, `seg_01_esri_z17_z4_caudongnai_bienhoa.jpg`) river port and urban boulevard corridor powered by `UrbanGroundLotMesher.gd` (`180 m` 2D tiles, `0` colliders, `SHADOW_CASTING_SETTING_OFF`), `Horizon25DBackdrop.gd` (`2` DC total), and `6` new v0.2.2 Living Port & Under-Bridge GLBs (`SectorAssetCatalog.gd`, `147` total assets). Strictly `0` real brands, `0` political symbols, `DC < 350`, `1P Prims <= 360,000`, and `Direct VRAM <= 230 MB`.

### 4.1 Full Living ICD Tan Van River Port (`s = 2,480..3,080 m` SE Waterfront)
- **Continuous Concrete Quay Deck (`paved_lots`, `kind = "port_quay"`, `marking = "container_lanes"`, `VIS = 420 m`):** Continuous reinforced concrete deck with a `skirt_m = 3.6 m` seawall fascia and yellow container-lane markings sitting flush against the Dong Nai River waterfront, replacing bare riverbank terrain across the entire SE terminal footprint.
- **Quay Wall Edge & Container Canyons:** Riverside edge lined with zero-collider `prop_vn_port_quay_bollard_fender` (`VIS = 340 m`); `10-14` dense 5-high `kit_vn_port_container_canyon_5h` blocks (`VIS = 480 m`, solid building colliders) forming authentic Esri z17 container canyons alongside `kit_vn_container_stack_4h_a/b` and `kit_vn_container_stack_3h_lshape`.
- **Active Crane-Over-Barge Operations:** Quay jib cranes (`hero_port_jib_crane_pair`, `hero_port_jib_crane_yellow`) and orange RTG gantry cranes (`hero_rtg_gantry_crane_orange`) positioned directly over `4-5` moored river cargo and container barges (`hero_river_barge_cargo`, `hero_river_crane_barge`, `hero_river_tug_barge`) along the quay fascia.
- **Living Port Yard Operations:** Drive-over `kit_vn_port_weighbridge_booth` (`VIS = 300 m`, `0` collider) at the `BAI CONTAINER TAN PHUC` port gate (`hero_port_gate_tan_phuc`), `prop_vn_port_cargo_stack` (`VIS = 240 m`, `0` collider) staged outside `hero_port_warehouse_dock` (`CANG HANG HOA BEN SONG`), `prop_vn_port_trailer_convoy` (`VIS = 320 m`, `0` collider) queued in marked container yard lanes, and `prop_vn_highmast_floodlight` towers illuminating the quay apron at night.

### 4.2 Deep `250 m` Scenic `DT.743` Boulevard (`Nga Ba Tan Van`, `s = 2,360 m`)
- **Visual-Only 4-Lane Urban Boulevard (`scenic_roads`, `VIS = 440 m`, `0` collision):** Extends `250 m` NW directly behind the `sr_dt743_tan_van_w` roadwork barriers with `13 cm` curbs, `2.2 m` brick sidewalks, downward `-0.45 m` apron skirts, and QCVN lane markings so drivers view an unbroken city arterial receding toward Di An.
- **Dense Boulevard Framing:** Flanked along both sides by `kit_vn_alley_shophouse_row_a`, `kit_vn_alley_shophouse_row_b`, and zero-collider `kit_vn_belt2_neighborhood_block` (`VIS = 480 m`), accented with streetlamps, concrete utility poles, and mature shade trees.

### 4.3 Continuous Urban Forecourts, Belt-2 Grid, Micro-Props & Km 03 2.5D Horizon (`s = 2,100..3,200 m`)
- **Roadside Service & Yard Forecourts (`paved_lots`, `min_road_clear >= 0.50 m`):** Continuous paved concrete aprons with anti-float skirts under LIVE `Tram Xang Dau Nam Dong` (`FuelPadTrigger`), `Co Gioi Thanh Dat`, `Gara Co Khi Minh Tam`, `Mam Vo Hoa Binh`, and `Com Binh Dan Dong Que` (`0` floating buildings on grass).
- **NW Tan Van Residential Forecourts & Belt-2 Grid (`scenic_roads`):** Continuous paved concrete residential aprons along NW frontage linked via perpendicular `hẻm` alleys into a parallel Belt-2 internal collector street framed by `kit_vn_alley_shophouse_row_a/b` and `kit_vn_belt2_neighborhood_block`.
- **VN Sidewalk Micro-Props & Under-Bridge Clearance:** Co-located zero-collider `prop_vn_motorbike_row`, `prop_vn_sidewalk_cafe_set`, `prop_vn_tree_planter_curb`, `prop_vn_utility_cabinet`, plus `prop_vn_parking_car_sedan` in forecourt bays, and overhead-open `prop_vn_underbridge_clearance_sign` (`VIS = 260 m`, `5.0 m` clear portal with side-leg box colliders at `X = -5.5 m / +5.5 m`) for safe `4.0 m` coach passage under bridge approaches.
- **Km 03 2.5D Horizon Ribbons (`Horizon25DBackdrop.gd`):** Layered `band = "urban"` mid-ribbon closing the NW Di An / Tan Van urban skyline paired with `band = "river_forest"` SE across the Dong Nai River, merging cleanly into the 360-degree far panoramic ring.
