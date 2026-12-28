# Stage A Street-View & Fishbone Reconnaissance Blueprint — `seg_02b_tamhiep_daugiay` Km 03 (`s = 8,000 m - 9,650 m`: Ngã Tư Bồn Nước -> Bến Xe Đồng Nai -> Hầm Chui & Vòng Xoay Tam Hiệp -> Cầu Suối Linh)

> **Standard:** `ADR-0008 Rev 6.2` (Full OSM `±180 m` Side-Roads + Overture/OSM Footprints + Esri `z18`/`z19` Metric Orthophoto + Fishbone Multi-Axis Street View + Vertical Profile Lock + Rev 6.1 Bevel/Baked AO/Recessed Glass + Roadside Verge Scatter + Rev 6.2 Belt 2-3 Depth & Horizon Blending + TOE3 70-80% Reuse + 100% Political & Commercial IP Neutrality)
> **Sector Split & Continuation Seam (`connector_in` from `seg_02_bienhoa_daugay` Km 02):** Opens new sector `seg_02b_tamhiep_daugiay` (`index: 2`, allowing `SectorStreamer` to unload `seg_01` `5.20 km` immediately on entering Tam Hiệp so 3-sector VRAM stays well below `230 MB`), stitched flush to `node_id: "n_ml_8000"`, `edge_id: "ml_ql1a_bh_km02"`, `s_m = 8,000.0 m`, `pos = [5611.784, 16.200, -5244.295]`, `tangent = [0.2102, 0.0, -0.9777]`, `yaw_rad = -0.2117` (`-12.13 deg` NNE), `express_6lane` (`22.6 m`). Retires temporary `km02_seg02_turnaround_loop` at `s = 8,000 m` inside `seg_02_bienhoa_daugay.json`.
> **Target Endpoint (`seg_02b` Km 03 Closure `connector_out`):** `node_id: "n_ml_9650"`, `s_m = 9,650.0 m` (north of **Cầu Suối Linh** heading straight N/NNE along QL.1A toward **Ngã Tư Amata** in Km 04), paired with a temporary `km03_seg02b_turnaround_loop` (`min_R >= 22.0 m`) + end-of-sector barriers + LIVE `TurnaroundZone`.

---

## 1. Real-World Geospatial & Fishbone Survey Sources Verified (Strictly `_staging/geo/` — `0 B` in `assets/`)

- **Fishbone Street View Archive:** `_staging/geo/streetview_seg_02b_km03/` — **`64` crisp daytime Mapillary 360-deg panoramas (`1280x720 >= 800x500 px`)** across **`16` stops** (`10` QL.1A mainline stops `s01..s10` + **`6` Fishbone side-road & roundabout stops** `fb_vhp_1`, `fb_th_ring_e`, `fb_th_ring_w`, `fb_pvt_1`, `fb_bvh_1`, `fb_hvl_1`), validated & SHA-256 hashed (`16` balanced unique digests) by `archive_streetview.py`:
  - Mainline QL.1A: `10` stops (`40` orthogonal captures: `>= 10` Forward, `>= 10` Left/West, `>= 10` Right/East, `>= 10` Opposite).
  - Fishbone Side-Road & Roundabout Captures: **`24` side-road captures** incl. **`12` Belt-2 axis captures** (`Đường Vũ Hồng Phô / Bến xe Đồng Nai` W, `Vòng xoay Tam Hiệp` E & W rings, `Đường Phạm Văn Thuận` W `-90 m`, `Đường Bùi Văn Hòa` SE `+95 m`, `Đường Hồ Văn Leo` E `+80 m`).
- **Esri Satellite `z18` + Targeted `z19` + Metric Orthophoto:**
  - `_staging/geo/satellite/seg_02b_tamhiep_daugiay_km03_esri_z18.jpg` (`854x3640`, `0.586 m/px`, `64/64` tiles).
  - `_staging/geo/satellite/metric_seg_02b_tamhiep_daugiay_km03.png` (`1153x5102`, `50 m` station ticks, `±20/40/95/150 m` corridor bands, `177` OSM side roads, `411` building footprints).
  - `_staging/geo/satellite/surface_seg_02b_tamhiep_daugiay_km03.png` & `_staging/geo/seg_02b_tamhiep_daugiay_km03_surface_proposals.json` (`132` `paved_lots`: `67` concrete, `8` brick, `57` asphalt, `15` flat_terrace; `58` `terrain_zones`: `37` orchard, `16` grass, `5` red_soil).
  - Seven targeted `z19` close-ups (`887x887`, `0.293 m/px`): `vong_xoay_tam_hiep`, `tam_hiep_south_portal`, `tam_hiep_north_portal`, `mid_ql1a_vu_hong_pho`, `junc_s8835`, `junc_s9271`, `bridge_01`.
- **Full OSM + Overture Footprints + AWS Terrarium 30m DEM:**
  - `_staging/geo/seg_02b_tamhiep_daugiay_km03_real_geo.json` (`schema_version = 2`, traced `1,665.0 m` from `(10.928407, 106.868183)` through `(10.93987, 106.86804)` to `(10.943360, 106.868463)`, `min_R = 507.2 m`, `177` side roads, `29` snapped joins `max_join_dy_m = 0.000 m`, `411` Belt 1/2 real footprints [`48` OSM + `363` Overture], `1` bridge `Cầu Suối Linh`, `2` fuel POIs, `1` bus terminal `Bến xe Đồng Nai`).

---

## 2. Exact 10-Stop QL.1A Mainline Street View Field Survey (`Stop 01 - Stop 10`)

| Stop | Station (`s_m`) | Real GPS (`lat, lon`) | Mapillary `pKey` | Left Flank (Bên Trái / West — P. An Bình & Bến Xe Đồng Nai) | Right Flank (Bên Phải / East — KCN BH2, Công Viên Tam Hiệp & Suối Linh) | Roadway, Median & Grade Details |
| :---: | :---: | :---: | :---: | :--- | :--- | :--- |
| **Stop 01** | `8,060 m` | `10.92900, 106.86820` | `1643727236231926` | 2-3F An Bình shophouses, utility poles, `Đường Song Hành` service verge | KCN Biên Hòa 2 perimeter fence, shade trees & industrial hall backdrop | Flat straight 6-lane divided QL.1A (`22.6 m`), red-white Jersey median |
| **Stop 02** | `8,240 m` | `10.93060, 106.86825` | `574298345016256` | `Đường Vũ Hồng Phô` W branch junction, local commercial townhouses & awnings | `Đường 13A` E branch into KCN BH2, mature tropical treeline & industrial warehouses | Flat straight divided highway, red-white striped median + iron fence |
| **Stop 03** | `8,450 m` | `10.93245, 106.86827` | `884305793639954` | Dense An Bình residential/auto-service shophouses along `Đường Song Hành` & `Hẻm 1018` | Industrial logistics warehouses & wide tree-lined grassy shoulder (`Đường 19A`) | Flat straight arterial, weathered dark asphalt & soft gravel/grass verge |
| **Stop 04** | `8,680 m` | `10.93450, 106.86831` | `560377846663785` | Commercial yards, roadside shade trees & approach toward `Bến xe Đồng Nai` | Tall tropical park trees rising on East hillside buffer (`Đường 2A` behind) | Very gentle flat plain rise (`~0.10%`), zero hill spike |
| **Stop 05** | `8,860 m` | `10.93610, 106.86834` | `1701330620716907` | **Bến xe Đồng Nai** entrance apron (`s = 8,814 m`), terminal monument sign (neutralized), royal palms & parked intercity coaches | Lush green wooded parkland (`Công viên Tam Hiệp` south slope) & utility poles | Split point where West & East surface frontage roads diverge beside tunnel ramp |
| **Stop 06** | `9,080 m` | `10.93810, 106.86837` | `492589383762885` | Surface frontage road separated from descending tunnel by concrete parapet + 2-rail steel guardrail w/ yellow-banded posts; West warehouses | Towering mature shade trees of **Công viên Tam Hiệp** & stone park paths (neutralized, 0 political elements) | **Hầm chui Tam Hiệp South Open Trench Entry (`s = 9,050 m`):** Mainline begins smooth `-4.4%` descent |
| **Stop 07** | `9,220 m` | `10.93935, 106.86839` | `2282232765460843` | Tall cast-in-place beige concrete U-trough retaining wall (`~5.5 m` high) w/ vertical joint seams & top tubular guardrail | Matching cast-in-place East retaining wall + low red-curbed central median + Y-arm lamps descending into covered box tunnel | **Hầm chui Tam Hiệp South Portal (`s = 9,225 m`):** 4-lane sunken concrete underpass (`clearance >= 5.0 m`, QCVN `4.75 m` height sign) |
| **Stop 08** | `9,340 m` | `10.94045, 106.86841` | `388522477653811` | West surface frontage flanking North open tunnel ramp w/ parapet railings + dense 2-3F commercial shophouses | East surface frontage + red-white curbed island + high-mast floodlight pole rising over Vòng xoay Tam Hiệp behind | **Hầm chui Tam Hiệp North Portal Exit (`s = 9,315..9,470 m`):** Smooth `+4.2%` climb back to surface grade |
| **Stop 09** | `9,500 m` | `10.94190, 106.86844` | `3929928707229736` | Dense commercial auto-interior & parts shophouses (neutralized), overhead wires, steel-truss billboards | **Trạm xăng dầu Suối Linh (`s = 9,415 m`, LIVE FuelPadTrigger)** red-white canopy & pylon (0 brands!), commercial shopfronts | Surface QL.1A reunited (`22.6 m`), red-white median barrier approaching **Cầu Suối Linh** |
| **Stop 10** | `9,640 m` | `10.94315, 106.86846` | `1043690620581308` | Urban shophouses & `Đường Lê Nguyên Đạt` / `Hẻm 753` alleys | `Đường Hồ Văn Leo` commercial street & urban Belt 2-3 rooftops north of `Cầu Suối Linh` (`s = 9,532..9,564 m`) | Flat urban arterial heading N/NNE toward `Ngã Tư Amata` (`Km 04`) |

---

## 3. Mandatory Fishbone ("Xương Cá") Multi-Axis Side-Road & Roundabout Survey (`6` Stops, `24` Captures)

| Fishbone Axis | Flank & Penetration | Real GPS (`pKey`) | Verified Street-View Architecture, Paving & Vegetation | Drivable vs Scenic Plan (`seg_02b` Km 03) |
| :--- | :--- | :--- | :--- | :--- |
| **Axis 1: `Đường Vũ Hồng Phô` & `Bến xe Đồng Nai` W** | West (`-65..-110 m`, `s = 8,778..8,850 m`) | `fb_vhp_1` (`10.93550, 106.86760`, `1231118424746601`) | Broad asphalt bus terminal apron, 4-story white rectangular terminal building (`Bến xe Đồng Nai`) w/ teal glass windows, parked sleeper buses, blue-red fuel canopy (neutralized), royal palms & painted curb | **DRIVABLE SIDE FRONTAGE + SCENIC TERMINAL YARD:** `Bến xe Đồng Nai` visible landmark complex on West flank + scenic `Đường Vũ Hồng Phô` collector (`150+ m` deep). |
| **Axis 2: `Vòng xoay Tam Hiệp` (East & West Surface Rings)** | Upper Level (`y = 17.0 m`, `s = 9,239..9,303 m`) | `fb_th_ring_e` (`10.93985, 106.86865`, `566418655814192`), `fb_th_ring_w` (`10.93985, 106.86775`, `897511922263093`) | Iconic circular **Vòng xoay Tam Hiệp** (`R_inner ~ 18 m`, `R_center ~ 27 m`) directly above the covered tunnel deck; red-white painted curb, lush lawn, geometric trimmed box hedges, flowering shrubs, tall **central high-mast floodlight**, concrete underpass parapets along E/W sides | **FULL 360-DEG DRIVABLE UPPER ROUNDABOUT (`sr_tamhiep_roundabout_ring`):** Fed by drivable West & East surface frontage ramps (`sr_tamhiep_frontage_w/e`) splitting at `s = 9,020 m` and rejoining QL.1A at `s = 9,490 m`! |
| **Axis 3: `Đường Phạm Văn Thuận` (West Arterial)** | West (`-90 m` from roundabout) | `fb_pvt_1` (`10.94000, 106.86690`, `529033183185464`) | Wide 4-lane urban avenue curving W/NW out of Vòng xoay Tam Hiệp under a white curved **Biên Hòa Welcome Arch** (strictly neutral text!), flanked by dense 2-4F shophouses & green splitter island | **DRIVABLE SHORT TURN-IN (`~55 m`) + `170 m` SCENIC CONTINUATION** under neutral welcome arch! |
| **Axis 4: `Đường Bùi Văn Hòa` (SE Arterial)** | SE (`+95 m` from roundabout) | `fb_bvh_1` (`10.93910, 106.86920`, `548657437534421`) | Wide SE arterial skirting `Công viên Tam Hiệp` into tight 1-2F commercial shopfronts (neutralized pharmacy/eatery awnings) & overhead cable bundles | **DRIVABLE SHORT TURN-IN (`~55 m`) + `170 m` SCENIC CONTINUATION** with curved `junction_aprons` (`0` overlap). |
| **Axis 5: `Đường Hồ Văn Leo` (East Urban Street)** | East (`+80 m` near `s = 9,600 m`) | `fb_hvl_1` (`10.94285, 106.86920`, `556572756739450`) | East urban alley/collector north of `Cầu Suối Linh`, corrugated yellow/blue workshop facades, brick shutter houses & parked light trucks | **SCENIC DEPTH (`150+ m`)** lined with real Overture/OSM footprints & Belt 2-3 sightline blockers. |

---

## 4. Vertical Profile Lock (`Trắc Dọc` — `dy = 0.000 m` Across Seam, 2-Level Underpass & All Joins)

- **Seam Lock (`n_ml_8000`):** Locked strictly at **`y = 16.200 m`**, `pos = [5611.784, 16.200, -5244.295]`, `tangent = [0.2102, 0.0, -0.9777]`, `yaw_rad = -0.2117` (`dy = 0.000 m`, `d_yaw = 0.000 rad` against `seg_02` Km 02 `ml_ql1a_bh_km02`).
- **2-Way Street-View Override of SRTM Radar Spike:** Raw 30m DEM showed an artificial `38.4 m` bounce off factory roofs at `s = 8,140 m`. Street View `s01..s10` confirms a smooth gently rolling urban plain:
  - **Surface Ground & Frontage Profile (`y_surface`):** `16.20 m (s = 8,000) -> 16.80 m (s = 8,500) -> 17.15 m (s = 9,050) -> 17.00 m (Vòng xoay Tam Hiệp s = 9,270) -> 15.60 m (s = 9,470) -> 14.80 m (Cầu Suối Linh s = 9,548) -> 14.60 m (s = 9,650 m)` (`max_surface_grade <= 0.8%`).
  - **Hầm Chui Tam Hiệp Mainline Profile (`y_mainline`):** Tracks `y_surface` from `s = 8,000..9,050 m`, then descends smoothly (`-4.4%` max grade) into the concrete U-trough to **`y = 11.15 m`** across the `90 m` covered tunnel box (`s = 9,225..9,315 m`, **`5.85 m` total vertical separation** -> `5.00 m >= 4.75 m` clear vertical headroom under the `0.85 m` concrete roof slab carrying Vòng Xoay Tam Hiệp at `y = 17.00 m`!), then climbs smoothly (`+4.2%`) back to `y = 15.60 m` at `s = 9,470 m` before crossing `Cầu Suối Linh` (`s = 9,532..9,564 m`, `y = 14.80 m`) to `n_ml_9650` (`y = 14.60 m`).
  - **Zero-Step Joins:** Every frontage ramp split/merge, roundabout junction apron, side-road turn-in, and temporary turnaround loop locks strictly at **`max_join_dy_m = 0.000 m`**.

---

## 5. Political & Commercial IP Neutrality & Live POI Audit (`ADR-0008 Rev 6.2` — `0` Flags, `0` Real Brands)

- **ZERO Political / Government / Military / Religious Elements or Flags:** Strictly omit any monument/propaganda boards, flags, or slogans inside `Công viên Tam Hiệp` or on the `Đường Phạm Văn Thuận` welcome arch (keep parkland purely botanical with stone paths/trees and arch purely decorative/civic welcome).
- **ZERO Real Copyrighted Commercial Brands:** Strictly neutralize/omit all observed real brands (`Viglacera`, `Phúc Lâm Petro`, `Gree`, `Diễm`, `Tín Thành`, `Bến Thành`, `Phở Hòa`, etc.).
- **100% Original Neutral Vietnamese Naming:**
  - `Hầm Chui Tam Hiệp` / `Vòng Xoay Tam Hiệp` / `Công Viên Tam Hiệp`
  - `Bến Xe Đồng Nai` / `Trạm Xăng Dầu Suối Linh` (LIVE `FuelPadTrigger`, `s = 9,415 m` East flank!) / `Cầu Suối Linh`
  - Neutral QCVN 41:2019 signage (`HẦM CHUI TAM HIỆP - GIỚI HẠN CHIỀU CAO 4.75M`, `VÒNG XOAY TAM HIỆP`, `QL.1A -> AMATA - TRẢNG BOM - ĐÀ LẠT`, `ĐƯỜNG PHẠM VĂN THUẬN`, `ĐƯỜNG BÙI VĂN HÒA`, `60 KM/H`, `50 KM/H`).

---

## 6. Rev 6.1/6.2 Zero-Bloat PBR Reuse (`+0` New Textures -> `59` PBRs) & `+5` Targeted Blender 5.3 GLBs (`~85%` Core Reuse)

- **Core Library Reuse (~85% GLB / 100% PBR):** Reuse all `59` existing photorealistic PBR sheets (`29.59 <= 30.00 MB` VRAM, `+0 MB` VRAM pressure for the 3-sector `seg_01/seg_02/seg_02b` overlap!) — specifically `vn_bonnuoc_architectural_trim_albedo.jpg`, `vn_bonnuoc_qcvn_signs_albedo.jpg`, `vn_km05_vungtau_bienhoa_{albedo,normal,orm}`, `vn_transit_arch_{albedo,normal,orm}`, `vn_materials_roof_{albedo,normal,orm}`, `vn_km04_signs_props_albedo.jpg`, `vn_foliage_atlas_rgba.png`, `vn_verge_grass_atlas_rgba.png`, and `vn_detail_micro_normal.png` — alongside the existing `171` GLBs (incl. Rev 6.2 `forest_vn_bamboo_grove`, `kit_vn_corrugated_lot_fence`, `kit_vn_belt2_neighborhood_block`, `kit_vn_belt3_cluster_urban`, `kit_toe3_*`, `prop_vn_highmast_floodlight`, `prop_vn_traffic_light`, `prop_vn_parked_coach`, `grass_vn_toe3_verge_tuft_a/b`, `shrub_vn_toe3_verge_weed_c`, `0 B` `tint_rgb`).
- **`+5` New Blender 5.3 GLBs (`stage = 11`, 100% Rev 6.1/6.2 Baked Vertex AO/Dirt `COLOR_0`, 1-seg Bevel + Weighted Normals, 3D Recessed Windows + un-tinted reflective sky glass `roughness = 0.09`, physical albedo `sRGB <= 0.85`):**
  1. `assets/world_vn/heroes/hero_tamhiep_roundabout_island.glb` — Iconic circular Vòng xoay Tam Hiệp central park island (`R = 17.5 m`, red-white painted curb, geometric trimmed box hedges, tiered flowerbeds, stone center plinth for tall high-mast floodlight).
  2. `assets/world_vn/heroes/hero_tamhiep_portal_gantry.glb` — QCVN 41:2019 Hầm Chui Tam Hiệp overhead portal clearance gantry (`>= 5.30 m` clear height above tunnel deck, `4.75 m` height-limit plate, lane arrows & yellow-black chevrons, drive-through open!).
  3. `assets/world_vn/heroes/hero_tamhiep_welcome_arch.glb` — Neutral curved white-and-ochre decorative gateway arch spanning `Đường Phạm Văn Thuận` West exit (high `>= 6.5 m` clearance, 0 political/slogans).
  4. `assets/world_vn/heroes/hero_ben_xe_dong_nai_terminal.glb` — Authentic 4-story white/teal-glazed `Bến xe Đồng Nai` terminal hall + canopy entrance (3D recessed glazed windows + Baked AO + Bevels, West flank `s = 8,814 m`).
  5. `assets/world_vn/heroes/hero_tram_xang_suoi_linh.glb` — Drive-through red-white `Trạm xăng dầu Suối Linh` fuel canopy (`>= 5.0 m` clear height, 2 pump islands + office shop, 0 brands) anchoring LIVE `FuelPadTrigger` at `s = 9,415 m` East flank!
