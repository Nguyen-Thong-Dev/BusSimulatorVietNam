# Stage 2 Master Street-View Blueprint: `seg_01_km02` (`Km 1.05` — `Km 2.10` + Stage 1 Belt 2-3 Backfill, `v0.2.1`)

- **Authority:** Founder-Locked `ADR-0008 Rev 5` (3-Belt `150 m` Deep Corridor, `+28` Bespoke Street-View 3D GLBs per Km, Live Fuel/Repair POIs, `1P Prims <= 330k`, `Direct VRAM <= 230 MB`, `DC < 350`)
- **Corridor:** Continuous `rt01_saigon_dalat` / `seg_01_tphcm_bxmd` (`Km 0.00` -> `Km 2.10`: `Ben xe Mien Dong Moi` -> `Duong So 13 & BV Ung Buou CS2` -> `Cau Can Metro & Ga Metro Suoi Tien` -> `Xa Lo Ha Noi & Nga Ba Thong Nhat` -> `Cong & Doi Rung Den Hung` -> `KCN Binh An & Nga Ba Duong Thong Nhat` -> `CHXD Binh An & Gara O To Binh An (Live Repair Loop)` -> `Tong Kho Dai An` -> `Tram Xang Dau Hiep Phu 2 (Live Fuel Pad) & Nha May NGK Sai Gon` -> `Co Gioi Vinh Hung & Cua Ngo Tan Van Turnaround`)
- **Primary Field Evidence (Gitignored `_staging/geo/` — `0 B` in `assets/`):**
  - `46` real 2024–2025 Mapillary `360`-degree road-level captures across `10` stops (`Stop 7..16`, `~100 m` intervals) in `_staging/geo/streetview_km02/`
  - High-res Esri z17 satellite mosaics (`seg_01_esri_z17_z1_bxmd_metro.jpg`, `seg_01_esri_z17_z2_xalohanoi_binhan.jpg`, `seg_01_esri_z17_z3_tanvan_icd.jpg`)
  - Real GPS alignment + AWS Terrarium 30m DEM (`seg_01_tphcm_bxmd_real_geo.json`, `Y = 3.03 m` at `Km 1.05` to `Y = 3.15 m` at `Km 2.10`)

---

## 1. Locked Technical & Visual Standards (`ADR-0008 Rev 5`)
1. **3-Belt Deep Corridor (`~150 m` each flank, applied to ALL `Km 0.00 – Km 2.10`):**
   - **Belt 1 (`0 – 40 m` from road edge):** Ultra-detail bespoke Street-View 3D landmarks, shopfronts, petrol stations, repair bays, dealerships, machinery yards, fences, bus stops, billboards, utility poles & sagging wires.
   - **Belt 2 (`40 – 95 m`):** Full 3D secondary residential rows, KCN industrial factories/warehouses, side streets (`Duong Thong Nhat`, `Duong So 4`, `Quang Truong Den Hung`, `Gara Binh An Loop`), and lush multi-tier tropical tree groves.
   - **Belt 3 (`95 – 160 m`):** Sculpted low-poly urban rooftop clusters (`kit_vn_belt3_cluster_urban.glb`), dense multi-tree tropical woodland groves (`forest_vn_hill_grove.glb` for Doi Den Hung & urban green belts), high-rise residential towers & construction tower cranes.
2. **Cinema-Grade Anti-Repetition (`+28` Brand-New Bespoke 3D GLBs -> `52` Total World VN GLBs):**
   - Zero `city_blocks` (`[]`), zero flat `treeline_curtains` (`[]`), zero Pillow-drawn cartoon facades.
   - Strict adjacency anti-repetition rule: never place two identical building GLBs side-by-side in Belt 1; diversify silhouettes, heights, setbacks, signage, and sunlit tint `[0.90..1.06]`.
   - Commercial-safe naming (`ADR-0006`): 100% authentic Vietnamese silhouettes, color palettes, and road atmosphere using legally original business/plant names (`Dai Ly Xe Tai Xuong Loi`, `Nha May Nuoc Giai Khat Sai Gon`, `Dai Ly Xe Tai Dong Nam`, `Tong Kho Dai An`, `Lop Xe Tai Viet Nam`).
3. **QCVN 41:2019 Traffic Lights Strictly BEFORE Intersections & Real Road Cross-Section:**
   - Every signalized intersection (`s = 345 m`, `s = 780 m`, `s = 1,385 m` Nga Ba Duong Thong Nhat, `s = 1,605 m` Duong So 4 / Gara Loop) mounts animated 7-seg LED countdown traffic lights strictly **BEFORE** the approaching white stop lines (`arm_dot >= 0.999`, `led_dot >= 0.999`) with open-median zebra crosswalks and yellow box junctions.
   - Continuous `Xa Lo Ha Noi` (`22.6 m` expressway + central Jersey median + `2 x 7.4 m` parallel frontage roads `Duong Song Hanh` + gravel outer shoulders through Km 1–2) with `100 m` 2D spatial culling chunks (`SectorAssetBatcher.gd`).
4. **Live Functional POIs & Connected Side Roads:**
   - **Gara O To Binh An (`s ≈ 1,560 m`, NW side):** Connected paved side-road loop (`Duong Thong Nhat -> Gara Binh An -> Duong So 4 -> Xa Lo Ha Noi`) with live drivable `RepairBayTrigger` (`0.45 -> 1.00` integrity).
   - **Tram Xang Dau Hiep Phu 2 (`s ≈ 1,960 m`, SE side):** Wide paved fuel apron off SE frontage road with live drivable `FuelPadTrigger` (`0.35 -> 1.00` fuel) under the emerald-and-white canopy.
   - **Quang Truong & Cong Den Hung (`s ≈ 1,185 m`, SE side):** Wide paved ceremonial turn-in plaza leading toward the arched blue-and-concrete gate & forested Doi Den Hung.
5. **Revised Mobile Performance Budgets (`ADR-0008 Rev 5`):**
   - Live Forward Mobile Vulkan `Draw Calls < 350`, `1P Primitives <= 330,000`, `Direct VRAM <= 230 MB` (`1280x720` & `1560x720`), `0` self-culling on `Near 0.72x / Medium`, `0` ObjectDB/Resource/Orphan leaks.

---

## 2. Meter-by-Meter Real-World Plan (`Stop 7..16`, `Km 1.05 – Km 2.10` + `Km 0–1` Backfill)

| Station & Stop | Street-View Ref | Left (NW) Flank (`Belt 1 -> 2 -> 3`) | Right (SE) Flank (`Belt 1 -> 2 -> 3`) |
| :--- | :--- | :--- | :--- |
| **Km 0.00 – 1.05 (Stage 1 Backfill)** | `streetview_km01/` + `esri_z17_z1` | Thicken Belt 2 (`40–95 m`) & Belt 3 (`95–160 m`) across Dong Hoa / Binh Thang residential blocks using new `2f_thai_roof`, `3f_shutter`, `shophouse_1f_tin`, `belt3_cluster_urban`, `banyan_dense`, `coconut_palm`, `forest_vn_hill_grove` | Thicken Belt 2–3 behind BXMD Moi, BV Ung Buou CS2 campus, Ga Metro Suoi Tien & Bai Co Gioi 68 with lush emerald woodland groves, twin industrial warehouses & Belt 3 urban silhouettes |
| **Stop 7 (`Km 1.12`, `s=1,060–1,160 m`)** | `step_180_shot_1..3` | `kit_vn_truck_showroom_lot` (rows of green/red/white trucks + red banner) + `hero_kcn_factory_blue_white` in Belt 2 + `kit_vn_belt3_cluster_urban` | `kit_vn_machinery_yard` (yellow showroom + loader) backed by `forest_vn_hill_grove` & `tree_vn_banyan_dense` rising onto Doi Den Hung |
| **Stop 8 (`Km 1.22`, `s=1,160–1,275 m`)** | `step_209_shot_1..4` | `kit_vn_crimson_metal_hall` + `kit_vn_kcn_warehouse_twin` + Belt 2 KCN factories + Belt 3 residential skyline | **Quang Truong & `hero_den_hung_gate`** (wide paved plaza, landscaped flower island, royal palms, arched blue-and-concrete gate) backed by deep `150 m` **Doi Den Hung** emerald forest (`forest_vn_hill_grove` + `tree_vn_banyan_dense`) |
| **Stop 9 (`Km 1.32`, `s=1,275–1,355 m`)** | `step_215_shot_1..4` | Tire shop + `prop_vn_billboard_truss` (`LOP XE TAI VIET NAM`) + `hero_kcn_factory_blue_white` (Dosan industrial block) + Belt 3 urban clusters | **`kit_vn_excavator_yard_orange`** (dense golden-orange crawler excavators behind pale-green picket fence) + deep Doi Den Hung forest behind |
| **Stop 10 (`Km 1.40`, `s=1,355–1,455 m`)** | `step_224_shot_1..4`, `step_203_shot_1..4` | **Nga Ba Duong Thong Nhat** (BEFORE-intersection countdown traffic lights at `s=1,369 m / 1,401 m` + `prop_vn_gantry_lane_blue` + open crosswalk): `kit_vn_hydraulic_shop_yellow` (blue mesh fence) + `kit_vn_crimson_metal_hall` + `kit_vn_corner_house_concrete` + `kit_vn_shophouse_1f_tin` + coconut palms | Continuing `kit_vn_excavator_yard_orange` / `kit_vn_excavator_yard_teal` + Doi Den Hung forest slope (`40–160 m`) |
| **Stop 11 (`Km 1.50`, `s=1,455–1,555 m`)** | `step_230_shot_1..4` | Connected side-road loop (`Duong Thong Nhat -> Gara Loop`) flanked by `kit_vn_house_2f_thai_roof`, `kit_vn_house_3f_shutter`, `kit_vn_kcn_warehouse_twin` & Belt 3 urban clusters | **`hero_tram_xang_binh_an`** (blue/white canopy + 2-story orange-roof office + price totem) + `kit_vn_excavator_yard_teal` (road roller + mini-excavators) + `prop_vn_billboard_truss` |
| **Stop 12 (`Km 1.60`, `s=1,555–1,665 m`)** | `step_240_shot_1..4` | **LIVE `hero_gara_binh_an` (`RepairBayTrigger`)** on connected loop (`Duong So 4` junction w/ BEFORE-intersection lights at `s=1,589 m / 1,621 m`), `kit_vn_shophouse_1f_tin` (com binh dan / va vo), `prop_vn_parked_flatbed_truck` + Belt 2 KCN factories | **`kit_vn_excavator_yard_teal`** (Kho Tuyen Duong teal excavators, green umbrella, signboard) + `kit_vn_machinery_yard` + dense broadleaf woodland behind |
| **Stop 13 (`Km 1.72`, `s=1,665–1,775 m`)** | `step_246_shot_1..4` | `kit_vn_house_2f_thai_roof`, `kit_vn_warehouse_rusty_crane`, `prop_vn_parked_flatbed_truck`, Belt 2 KCN warehouses & Belt 3 high-rise towers | **`kit_vn_warehouse_rusty_crane`** (royal-blue grille perimeter fence, rental billboards, weathered zinc warehouse, lattice crane booms) + deep green belt |
| **Stop 14 (`Km 1.82`, `s=1,775–1,890 m`)** | `step_255_shot_1..4` | **`hero_tong_kho_dai_an`** (white/amber portal gate w/ VN flag, chevron curb, hoarding wall) + `prop_vn_tower_crane` + `kit_vn_highrise_tower` + Belt 2–3 warehouses & residential blocks | Dense broadleaf canopy (`tree_vn_banyan_dense`, `forest_vn_hill_grove`) + `kit_vn_kcn_warehouse_twin` + Binh Thang houses |
| **Stop 15 (`Km 1.96`, `s=1,890–2,020 m`)** | `step_273_shot_1..4` | **`hero_nha_may_ngk_saigon`** (silver corrugated modern beverage plant w/ royal-blue bands, diagonal red stripe, circular emblem & white perimeter wall) + `prop_vn_tower_crane` + Belt 2–3 industrial blocks | **LIVE `hero_tram_xang_hiep_phu` (`FuelPadTrigger`)** (white parapet, emerald canopy, 4 fuel islands, VN flag) + **`prop_vn_bus_stop_shelter`** (`DIEM DUNG XE BUYT` + `VA VO`) + **`hero_dai_ly_xe_tai_dongnam`** + `prop_vn_parked_flatbed_truck` |
| **Stop 16 (`Km 2.10`, `s=2,020–2,100 m`)** | `step_267_shot_1..4` | **`prop_vn_billboard_truss`** + row of **`tree_vn_coconut_palm`** + lush trees + `kit_vn_kcn_warehouse_twin` + Belt 3 towers | **`kit_vn_excavator_yard_teal`** (`CO GIOI VINH HUNG` massive teal/orange excavator yard + guard booth) + **Stage 2 Turnaround Loop (`s=2,085 m`) + 5 Roadwork Barriers (`s=2,102 m`)** |

---

## 3. Real GPS Survey Coordinates & Dual-Flank Coverage (`_staging/geo/streetview_km02/`)

- **DEM Source:** AWS Terrarium 30m DEM (`_staging/geo/seg_01_tphcm_bxmd_real_geo.json`, corridor `elev_min = -21.02 m`, `elev_max = 41.15 m`, Stage 2 road grade `3.00 m -> 3.15 m`)
- **Satellite References:** `seg_01_esri_z17_z2_xalohanoi_binhan.jpg`, `seg_01_esri_z17_z3_tanvan_icd.jpg`
- **Street View Coverage:** `50` real 2024-2025 Mapillary 360-degree captures (`39` widescreen `1024x640`) across `10` stops (`Stop 7..16`, full `v0/v90/v180/v270` quads covering Left NW, Right SE & opposite direction)

| Stop | Station (`s_m`) | GPS Latitude | GPS Longitude | Road Elev (`Y`) | Flanks Verified |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **Stop 7** | `1120 m` | `10.88723` | `106.81938` | `3.01 m` | Left (NW) & Right (SE) (`Dai Ly Xe Tai Xuong Loi`) |
| **Stop 8** | `1220 m` | `10.88796` | `106.81991` | `3.00 m` | Left (NW), Right (SE) & Opposite (`Cong & Doi Rung Den Hung`) |
| **Stop 9** | `1320 m` | `10.88868` | `106.82045` | `3.01 m` | Left (NW), Right (SE) & Opposite (`Hung Auto / KCN Binh An`) |
| **Stop 10** | `1385 m` | `10.88916` | `106.82080` | `3.03 m` | Left (NW), Right (SE) & Opposite (`Nga Ba Duong Thong Nhat`) |
| **Stop 11** | `1500 m` | `10.89000` | `106.82141` | `3.13 m` | Left (NW), Right (SE) & Opposite (`CHXD Binh An`) |
| **Stop 12** | `1605 m` | `10.89076` | `106.82197` | `3.15 m` | Left (NW), Right (SE) & Opposite (`Gara O To Binh An / Duong So 4`) |
| **Stop 13** | `1720 m` | `10.89160` | `106.82259` | `3.05 m` | Left (NW), Right (SE) & Opposite (`Blue Grille / Kho Cu`) |
| **Stop 14** | `1820 m` | `10.89233` | `106.82312` | `3.01 m` | Left (NW), Right (SE) & Opposite (`Tong Kho Dai An`) |
| **Stop 15** | `1960 m` | `10.89335` | `106.82387` | `3.08 m` | Left (NW), Right (SE) & Opposite (`Tram Xang Hiep Phu 2 / NGK Sai Gon`) |
| **Stop 16** | `2085 m` | `10.89426` | `106.82454` | `3.15 m` | Left (NW), Right (SE) & Opposite (`Co Gioi Vinh Hung / Km 2.1`) |

---

## 4. v0.2.2 Realism Overhaul Blueprint (KCN Binh An Paved Yards, Scenic Street Grid, Doi Den Hung Forest & 2.5D Horizon)

- **Scope (`Km 1.05 - Km 2.10`, `s = 1,050..2,100 m`):** Upgrades Km 02 from bare-grass lots and abrupt side-road elbows into a continuous paved industrial-and-forest corridor verified against Esri z17 satellite (`seg_01_esri_z17_z2_xalohanoi_binhan.jpg`), preserving 100% of Km 01 v0.2.2 and Stages 3-5, with `0` real brands/political additions, `DC < 350`, `1P Prims <= 360,000`, and `Direct VRAM <= 230 MB`.

### 4.1 Continuous Paved Industrial, Garage & Fuel Forecourts (`paved_lots`, `min_road_clear >= 0.50 m`)
- **NW KCN Binh An Concrete Aprons (`s = 1,055..2,095 m`, `lat = -22.4..-74.2 m`):** Continuous concrete compound yards split cleanly around `sr_duong_thong_nhat_w` (`1,385 m`), `sr_gara_binh_an_loop` (`lat = -48.0 m`), `sr_duong_so_4_w` (`1,605 m`), and the perpendicular KCN alleys — seating `kit_vn_truck_showroom_lot`, `kit_vn_crimson_metal_hall`, `hero_kcn_factory_blue_white`, `kit_vn_hydraulic_shop_yellow`, `hero_gara_binh_an` (dedicated `parking_bays` service apron behind the live repair bay), `hero_tong_kho_dai_an`, and `hero_nha_may_ngk_saigon` flush on concrete with dynamic downward skirts.
- **SE Ceremonial Plaza, Machinery Yards & Fuel Aprons (`s = 1,055..2,095 m`, `lat = +22.4..+66.0 m`):** Wide `commercial_plaza` courtyards framing `Quang Truong & Cong Den Hung` (`s = 1,145..1,260 m`, clear of `plaza_den_hung_e`), continuous heavy-machinery concrete aprons under `kit_vn_excavator_yard_orange/teal`, `hero_tram_xang_binh_an`, `kit_vn_warehouse_rusty_crane`, LIVE `hero_tram_xang_hiep_phu` (flush concrete service & `parking_bays` pad clear of `apron_hiep_phu_fuel_e`), `hero_dai_ly_xe_tai_dongnam`, and `Co Gioi Vinh Hung`.

### 4.2 KCN Binh An Internal Street Grid & Deep `250 m` Scenic Continuations (`scenic_roads`)
- **Deep `250 m` NW KCN Continuations:** `collector_asphalt` (`width_m = 10.5 m`, curbs + sidewalks + center dash) extending `250 m` NW past the elbows of `sr_duong_thong_nhat_w` (`s = 1,385 m`) and `sr_duong_so_4_w` (`s = 1,605 m`), lined both sides with KCN warehouses, tile-parity `kit_vn_alley_shophouse_row_a/b`, `kit_vn_belt2_neighborhood_block`, streetlamps, utility poles, and shade trees.
- **Parallel NW Belt-2 KCN Spine (`lat = -82 m`, `width_m = 9.5 m`, `s = 1,060..2,080 m`):** Split cleanly around the two NW continuations and connected to Belt-1 yards by `5` perpendicular `5.5 m` concrete KCN access alleys (`s = 1,146, 1,290, 1,755, 1,825, 1,894 m`).
- **Curved `220 m` SE Doi Den Hung Park Boulevard (`width_m = 10.0 m`, `collector_asphalt`):** Sweeps SE behind `plaza_den_hung_e` & `hero_den_hung_gate` smoothly up the forested hillside into dense unbroken emerald canopy.

### 4.3 Belt 2-3 Urban/Forest Backfill, Micro-Props & 2.5D Horizon
- **NW Belt 2-3 Urban/KCN Density:** Tile-parity (`(tx+tz)%2`) `kit_vn_alley_shophouse_row_a/b`, `kit_vn_belt2_neighborhood_block`, `kit_vn_kcn_warehouse_twin`, and `kit_vn_belt3_cluster_urban` across `lat = -85..-165 m`.
- **SE Doi Den Hung Continuous Emerald Forest:** Dense `forest_vn_hill_grove` + `tree_vn_banyan_dense` across `s = 1,080..1,880 m, lat = +65..+195 m` merging seamlessly into the SE `band = "river_forest"` 2.5D horizon ribbon (`lat = +275..+325 m`), paired with the NW `band = "urban"` KCN/Di An skyline ribbon (`lat = -290..-355 m`).
- **Industrial & Sidewalk Micro-Props (`>= 1.8 m` clear of all drivable lanes):** Co-located `prop_vn_motorbike_row`, `prop_vn_sidewalk_cafe_set`, `prop_vn_parking_car_sedan`, `prop_vn_utility_cabinet`, and `prop_vn_parked_flatbed_truck` clusters around `Gara Binh An`, `Nga Ba Duong Thong Nhat`, `CHXD Binh An`, `Tram Xang Hiep Phu 2`, and truck dealerships.
