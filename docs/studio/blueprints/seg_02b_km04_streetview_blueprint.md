# Stage A Street-View & Real-Geo Blueprint — `seg_02b_tamhiep_daugiay` Km 04 (`Ngã Tư Amata & Cổng KCN Amata -> Cửa ngõ Hố Nai`)

> **Milestone:** `v0.2.12` (Build `38`) | **Standard:** `ADR-0008 Rev 6.2` | **Route:** `rt01_saigon_dalat` (`s = 9,650.0 -> 11,250.0 m`, `+1.60 km` true 1:1 -> `11.25 km` total)
> **Strict Political & Commercial IP Neutrality (`ADR-0006` + `ADR-0008 Rev 6.2`):** ZERO political/government/party/military/religious elements, flags, flagpoles, or stars (explicitly omitting any religious steeples, star-topped municipal arches, flagpole arrays, or military fuel tags seen on raw OSM/Street View). ZERO copyrighted real brands — natural original Vietnamese names & QCVN 41:2019 highway signage only.

---

## 1. Real-World GPS Anchor & Geo Pipeline Summary
- **Connector In (Flush from `seg_02b` Km 03 `n_ml_9650`):**
  - `node_id`: `"n_ml_9650"` | `edge_id`: `"ml_ql1a_km03_north"` | `s_m`: `9650.0`
  - `pos`: `[5892.731, 14.6, -6870.078]` | `tangent`: `[0.1502, 0.0, -0.9887]` | `yaw_rad`: `-0.1507` (`-8.63 deg`)
  - Real GPS Start: `10.943360, 106.868463` (North exit of `Cầu Suối Linh`, QL.1A, Biên Hòa, Đồng Nai)
- **Real GPS End (`Cửa ngõ Hố Nai`):** `10.955693, 106.875562` (`s = 11,250.0 m` target, `+1.60 km` continuous 1:1 real QL.1A geometry)
- **Real Geo Artifacts (`_staging/geo/`, `0 B` in `assets/`):**
  - `_staging/geo/seg_02b_tamhiep_daugiay_km04_real_geo.json` (`schema_version: 2`, `129` mainline pts, `1,614.9 m`, `142` side roads `±180 m`, `40` snapped joins, **`max_join_dy_m = 0.0000 m`**, `561` OSM+Overture B1/B2 footprints `B1=136, B2=425`).
  - `_staging/geo/satellite/seg_02b_tamhiep_daugiay_km04_esri_z18.jpg` (`2125x3143`, `0.586 m/px`, `117/117` tiles) + `3x z19` close-ups (`junc_s10175`, `junc_s10609` Ngã Tư Amata, `junc_s11085` Ngã Tư Hố Nai).
  - `_staging/geo/satellite/metric_seg_02b_tamhiep_daugiay_km04.png` (`2200x3442`) + `seg_02b_tamhiep_daugiay_km04_surface_proposals.json` (`197` paved lots, `67` terrain zones).

---

## 2. Stage A Mapillary 360-deg Fishbone Street View Stop Table (`16` Stops = `62` Crisp `1280x720` PNGs)
Archived in `_staging/geo/streetview_seg_02b_km04/` (`_staging/geo/seg_02b_km04_sv_evidence.json`, `16` distinct `pKey`s `dateFrom=2023-01-01`, `16` unique SHA-256 samples, `24` side-road/Fishbone captures, `12` Belt-2 captures):

| Stop | Role | Real GPS (`lat, lon`) | Mapillary `pKey` | Left Flank (West / NW) Notes | Right Flank (East / SE) Notes |
| :---: | :---: | :---: | :---: | :--- | :--- |
| **Stop 01** (`s01`) | Mainline (`s~9680`) | `10.94360, 106.86850` | `460725603655789` | North exit of Cầu Suối Linh, 2-3F Biên Hòa shophouses, corrugated awnings | Light industrial workshops, palm & shade trees, concrete apron |
| **Stop 02** (`s02`) | Mainline (`s~9860`) | `10.94520, 106.86865` | `959425389349411` | `Đường Hồ Văn Leo` residential shophouses, concrete curb & brick sidewalk | Long Bình commercial warehouses, gated lot walls, tropical trees |
| **Stop 03** (`s03`) | Mainline (`s~10040`) | `10.94680, 106.86910` | `1495101804390931` | 2-3F townhomes, hardware & parts shops, overhead utility wires | Large white-roofed commercial showroom/plaza setback (`junc_s10175`) |
| **Stop 04** (`s04`) | Mainline (`s~10200`) | `10.94810, 106.86980` | `3320073951460478` | Iconic 6-lane steel-truss QCVN overhead gantry (`TP. BIÊN HÒA <- / KCN AMATA ->`), shophouses (omit religious steeple!) | Wide commercial plaza apron, green tree hedge, start of Amata overpass approach |
| **Stop 05** (`s05`) | Mainline (`s~10390`) | `10.94955, 106.87075` | `1228036988241525` | Auto parts & repair shophouses (`PHỤ TÙNG Ô TÔ`), red-white Jersey barrier | South MSE ramp wall of Cầu Vượt Ngã Tư Amata + lush green `Công Viên Amata` |
| **Stop 06** (`s06`) | Mainline (`s~10582`) | `10.95085, 106.87165` | `500987012654042` | Directly beneath 2-level concrete box-girder `Cầu Vượt Ngã Tư Amata` on chamfered concrete piers & red-white chevron islands; mouth of `Đường Đồng Khởi` NW (omit star arch!) | Entrance plaza to `KCN Amata` SE, `Công Viên Amata` green parkland, modern glass office tower |
| **Stop 07** (`s07`) | Mainline (`s~10720`) | `10.95190, 106.87240` | `370039579502418` | North MSE wall of Cầu Vượt Amata lined with dense green base shrubs + West frontage lane & shophouses | `Tòa Nhà Điều Hành KCN Amata` glass office complex, landscaped green hedge & East frontage |
| **Stop 08** (`s08`) | Mainline (`s~10880`) | `10.95310, 106.87325` | `518610997531951` | Overpass merges back to 6-lane QL.1A; 2-3F mixed retail/service shophouses | `Đường Song Hành QL.1` service strip, industrial warehouses & green trees |
| **Stop 09** (`s09`) | Mainline (`s~11060`) | `10.95445, 106.87435` | `492310606923510` | `Ngã Tư Hố Nai` (`Đường Yết Kiêu` / medical-commercial courtyard with lush shade trees) | `Đường 518` & Hố Nai automotive repair / truck service strip (neutral **LIVE `Gara Sửa Xe Hố Nai`** `RepairBayTrigger`!) |
| **Stop 10** (`s10`) | Mainline (`s~11240`) | `10.95565, 106.87555` | `1093302469072440` | `Cửa ngõ Hố Nai` commercial shophouses, dense tropical street trees | Suburban workshops, warehouse bays, transition toward Trảng Bom (Km 05 `connector_out`) |
| **Stop 11** (`fb_dk_1`) | Fishbone Side Road (`Đường Đồng Khởi` NW ~90m) | `10.95195, 106.87095` | `515284507813568` | Wide divided boulevard with red-white painted curbed planter median, spherical trimmed shrubs & tall shade trees | Dense 1-3F Biên Hòa retail & service shops, neutral signage, overhead power lines |
| **Stop 12** (`fb_dk_2`) | Fishbone Belt-2 (`Đường Đồng Khởi` NW ~175m) | `10.95265, 106.87020` | `396321463497141` | Continuous urban boulevard shophouses & Belt-2 apartment/midrise backdrop | Shaded residential & commercial blocks screening distant horizon |
| **Stop 13** (`fb_am_1`) | Fishbone Side Road (`Cổng KCN Amata` SE ~80m) | `10.95055, 106.87255` | `921194626628491` | Lush green `Công Viên Amata` tree grove + concrete multi-lane entrance boulevard (replace flagpole median with lush tropical hedge & streetlamps!) | Sweeping curved modern concrete/steel wing-canopy **KCN Amata Gatehouse** (`hero_amata_kcn_gatehouse`) + movable barriers |
| **Stop 14** (`fb_am_2`) | Fishbone Belt-2 (`Đường Amata` SE ~160m) | `10.94995, 106.87325` | `380563395110707` | Wide 4-lane concrete industrial park boulevard, manicured green tree belt | Clean modern KCN Amata factory/office compounds & landscaped hedges |
| **Stop 15** (`fb_518_1`) | Fishbone Side Road (`Đường 518` W ~85m) | `10.94875, 106.86905` | `896743605630858` | Biên Hòa neighborhood side street, 2F shophouses, utility poles | Mixed workshops, parked trucks, Belt-2 residential cluster |
| **Stop 16** (`fb_hn_1`) | Fishbone Belt-2 (`Hố Nai` ~75m fallback mouth `10.95465,106.87415`) | `10.95465, 106.87415` | `1916550932189981` | Hố Nai urban-suburban transition shophouses & tree-lined collector mouth | Service yards, neutral auto repair bays & Belt-2 neighborhoods |

---

## 3. Vertical Profile Lock (`max_join_dy_m = 0.000 m`)
- **Flush Start at `n_ml_9650` (`s = 9,650.0 m`, `y = 14.60 m`):** Gentle authentic climb up from `Suối Linh` valley (`14.60 m`) across `s = 9,650 -> 10,300 m` (`y = 14.60 -> 26.80 m`, grade `~1.88%`) onto the `Amata` plateau (`y = 29.00 m` flat intersection terrace across `s = 10,450..10,720 m` for crisp 2-level ground crossroad geometry!).
- **2-Level `Cầu Vượt Ngã Tư Amata` (`s = 10,270 .. 10,890 m`, `620 m` total span):**
  - **Upper Mainline Flyover (`ml_ql1a_km04_amata_flyover`, `60 km/h`, `4-lane` divided):** Climbs smoothly off ground `y = 26.50 m` (`s = 10,270 m`) up MSE approach ramp (`~3.4%`) -> elevated concrete box-girder bridge span `s = 10,430 .. 10,730 m` (`300 m` bridge deck at `y = 35.20 m`, **`+6.20 m` above ground `y = 29.00 m`** -> **`>= 5.10 m` clear headroom** for 45-seat coach underneath!) -> descends North MSE ramp to ground `y = 29.20 m` (`s = 10,890 m`) -> gentle descent `29.20 -> 27.00 m` through `Cửa ngõ Hố Nai` to `connector_out n_ml_11250` (`s = 11,250.0 m`, `y = 27.00 m`).
  - **Lower Ground Frontage & Crossroad (`y = 29.00 m`, `40 km/h`):**
    - `sr_amata_frontage_w` & `sr_amata_frontage_e` split cleanly off QL.1A at `s = 10,235 m` and rejoin at `s = 10,925 m` (strictly `0` overlaps via `RoadJunctionMesher` `junction_aprons`!).
    - `sr_amata_crossroad` passes directly underneath `Cầu Vượt Amata` at `s = 10,582 m` (`y = 29.00 m`), connecting **West/NW `sr_duong_dong_khoi_nw`** (`~160 m` drivable divided boulevard with median trees!) <-> **East/SE `sr_cong_kcn_amata_se`** (`~170 m` drivable boulevard passing right through `hero_amata_kcn_gatehouse` into `KCN Amata`!).
- **LIVE Interactive POI (`s = 11,060 m`, East Service Apron):** **`Gara Sửa Xe Hố Nai`** (`RepairBayTrigger`, neutral Vietnamese service bay confirmed on Street View auto-parts/repair strip `s05`/`s09`, full 100% bus repair + flat concrete apron + drive-through canopy!).
- **Temporary Frontier Turnaround:** `km04_seg02b_turnaround_loop` at `s = 11,250 m` (`25 km/h`, cleanly stripped on Km 05 via `load_sector_prefix_and_strip_frontier`).

---

## 4. Stage B & C Asset Plan (Zero Extra Texture VRAM + 4 Targeted Rev 6.1/6.2 Heroes)
- **Stage B (Textures):** **100% Reuse of Existing `59` Square PoT PBR Sheets (`+0` textures, `+0.00 MB` VRAM)** — keeping `assets/world_vn/textures/` strictly at `29.92 <= 30.00 MB` VRAM! All new Km 04 Heroes share existing photorealistic `vn_buildings_atlas_albedo`, `vn_kcn_bienhoa_trim_albedo`, `vn_bonnuoc_architectural_trim_albedo`, `vn_bonnuoc_qcvn_signs_albedo`, `vn_concrete_raw_albedo`, and `vn_steel_galv_albedo` (`0` brands, `0` political/flags/stars!).
- **Stage C (`art-blender-lead` — Stage 12 Rev 6.1/6.2 Hero Kit, `+4` GLBs -> `180` GLBs total):**
  1. `hero_amata_kcn_gatehouse.glb` — Sweeping modern curved concrete/steel wing-canopy entrance gatehouse spanning `sr_cong_kcn_amata_se` (`clear_H >= 5.4 m`, clear width `>= 14 m`, drive-through pillars outside lanes, neutral `KHU CÔNG NGHIỆP AMATA` clean fascia, `0` flags/stars/brands, Baked Vertex AO + 1-seg bevels + recessed glass security booth).
  2. `hero_amata_admin_tower.glb` — Iconic 5-story modern curved/stepped glass & matte-cream `Tòa Nhà Điều Hành KCN Amata` office building (East corner of Ngã Tư Amata, 3D recessed sky-reflective teal curtain-wall glass `roughness 0.09`, cantilevered entrance canopy, rooftop terrace, Baked Vertex AO + bevels).
  3. `hero_amata_qcvn_gantry.glb` — Full 6-lane galvanized steel-truss highway gantry (`clear_H >= 6.4 m`, span `24.5 m`, QCVN 41:2019 blue/green highway directional boards `HÀ NỘI / TRẢNG BOM ^ | TP. BIÊN HÒA <- | KCN AMATA ->`, matching `s04` Street View!).
  4. `hero_honai_garage_bay.glb` — Neutral Vietnamese commercial truck & coach service garage (`GARA SỬA XE HỐ NAI`, twin drive-through arched steel service bay `clear_H >= 5.2 m`, corrugated roof, recessed office windows, tool racks, concrete service pit markings, `0` real brands) paired with LIVE `RepairBayTrigger`!
- **70-80% Core Kit Reuse:** All shophouses, `Công Viên Amata` park trees/topiaries, `Đường Đồng Khởi` shade boulevard, `Cửa ngõ Hố Nai` Belt 2-3 urban clusters (`kit_vn_belt2_neighborhood_block`, `kit_vn_belt3_cluster_urban`, `forest_vn_bamboo_grove`, `kit_vn_corrugated_lot_fence`, `kit_toe3_*`) reuse the existing `176`-GLB TOE3 library with `0 B` `tint_rgb` variation!
