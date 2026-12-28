# Stage A Street View & Geospatial Blueprint — `seg_02b_tamhiep_daugiay` Km 05 (`Trảng Bom -> BOT Trảng Bom -> Ngã Tư Dầu Giây -> QL.20`, `v0.2.13` Build `39`)

> **Standard:** `ADR-0008 Rev 6.2` (Stage A OSM + AWS Terrarium DEM + Overture/OSM Footprints + Esri `z18` Orthophoto + `36` Real Mapillary `1280x720` Captures + Vertical Profile Lock `dy = 0.000 m` + 100% Political & Commercial Brand Neutrality).
> **Stitch Anchor (`connector_in`):** Flush join onto `seg_02b` Km 04 `n_ml_11250` (`edge_id: "ml_ql1a_km04_north"`, `s_m: 11250.0`, `pos: [6801.66, 27.0, -8142.425]`, `tangent: [0.7636, 0.0, -0.6456]`, `yaw_rad: -0.8689`, `profile: "express_6lane"`, `width_m: 22.6`).
> **Selective Compression Scope (`Nhánh 2`):** Compresses ~29 km of repetitive rural QL.1A between Hố Nai and Dầu Giây into **`~1.75 km` (`s = 11,250.0 -> 13,000.0 m`, total `rt01 = 13.00 km`)** preserving 1:1 architectural fidelity on **Trạm Thu Phí BOT Trảng Bom (`10.945379, 107.057453`)**, **Nút Giao 2 tầng Ngã Tư Dầu Giây (`10.941446, 107.139795`)**, and the **QL.20 North Đà Lạt Gateway + Trạm Dừng Nghỉ Dầu Giây** (`connector_out n_ml_13000` on `QL.20` North for `seg_03 Cầu La Ngà / Đá Ba Chồng`).

---

## 1. Stage A Geospatial, Satellite & Street View Archive Summary
- **Real Geo JSON:** `_staging/geo/seg_02b_tamhiep_daugiay_km05_real_geo.json` (`schema_version: 2`, `1,656.7 m` traced across Ngã Tư Dầu Giây -> QL.20 North, `109` side roads with `35` snapped joins `max_join_dy_m = 0.0000 m`, `620` fused Belt 1/2 footprints `B1=176, B2=444`, `OSM=44, Overture=576`, `19` landuse zones).
- **Esri Satellite & Metric Orthophoto (`_staging/geo/satellite/`):**
  - `seg_02b_tamhiep_daugiay_km05_esri_z18.jpg` (`2260x2164`, `0.586 m/px`, `90/90` tiles — Ngã Tư Dầu Giây + QL.20 North)
  - `seg_02b_tamhiep_daugiay_km05_esri_z18_bot_trang_bom.jpg` (`1007x836` — exact OSM `way 1093353487` BOT Trảng Bom toll plaza `10.945379, 107.057453`)
  - `metric_seg_02b_tamhiep_daugiay_km05.png` (`2200x2295`, `side_roads=109, footprints=620`)
  - `seg_02b_tamhiep_daugiay_km05_surface_proposals.json` (`194` `paved_lots`, `48` `terrain_zones` incl. `38` rubber/orchard & `10` terracotta `red_soil` laterite).
- **Archived Mapillary Street View (`_staging/geo/streetview_seg_02b_km05/` & `_staging/geo/seg_02b_km05_sv_evidence.json`):**
  - **`36` crisp `1280x720` real-world photos** across **`15` stops** (`11` mainline + `4` Fishbone side-road stops): `11` Left, `13` Right, `7` Opp, `10` Side-Road Fishbone, `16/16` unique SHA-256 digests.
  - **Fishbone / Side-Road Survey Note:** `QL.1A` East (direction Phan Thiết) & `Ngã Tư Dầu Giây` ground-level slip ramp were directly captured on Mapillary (`10` frames across `fb_ql1e_1/2` & `fb_slip_1/2`). `ĐT.769` South (Long Thành) and Dầu Giây Belt-2 residential collectors have zero Mapillary coverage and were surveyed via Esri `z18` orthophoto + `620` Overture/OSM footprints.

---

## 2. Street View Stop Table (`15` Stops, Real GPS & Dual-Flank Observations)

| Stop | Axis | Real GPS (`lat, lon`) | Archived Views | Left (North / West) Flank Observations | Right (South / East) Flank Observations |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **Stop 01** (`s01`) | `mainline` | `10.94554, 107.05703` | `s01_v0..v2` (`opp/left/right`) | Suburban Trảng Bom roadside auto workshops, tiled 1F-2F shophouses, utility poles, orchard trees behind Belt 1 | Multi-lane approach flare widening toward concrete toll apron, neutral service shopfronts & lush foliage |
| **Stop 02** (`s02`) | `mainline` | `10.94546, 107.05753` | `s02_v0..v2` (`opp/left/right`) | Concrete bullnose toll islands with dense red-white cylindrical bollards, aerodynamic toll booths | Wide paved BOT apron, red-white barrier guardrails separating mixed lanes, overhead twin streetlights |
| **Stop 03** (`s03`) | `mainline` | `10.94538, 107.05745` | `s03_v0..v2` (`fwd/left/right`) | Exact **Trạm Thu Phí BOT Trảng Bom** canopy: vaulted steel-truss roof, blue fascia (`TRẠM THU PHÍ QL.1A - TRẢNG BOM`), steel ETC gantry with red `"LÀN THU PHÍ ETC"` & green down-arrow LEDs | Multi-lane concrete deck, terracotta-roofed glass toll kiosks on narrow islands, clear `5.5 m` coach headroom, lush tropical trees flanking plaza |
| **Stop 04** (`s04`) | `mainline` | `10.94537, 107.05797` | `s04_v0..v1` (`opp/right`) | Toll operations 2F office & wide canopy exit tapering smoothly back into 6-lane QL.1A | Dense Dong Nai orchards, rubber groves & terracotta red-soil clearings flanking suburban roadside shops |
| **Stop 05** (`s05`) | `mainline` | `10.94248, 107.13560` | `s05_v0..v2` (`opp/left/right`) | Thị trấn Dầu Giây 2F-3F Vietnamese tube houses, corrugated awnings, roadside trees & overhead cables | Dense commercial storefronts, concrete aprons, utility poles approaching `Cầu Vượt Dầu Giây` West ramp |
| **Stop 06** (`s06`) | `mainline` | `10.94250, 107.13944` | `s06_v0..v1` (`opp/left`) | `Cầu Vượt Dầu Giây` concrete MSE ramp rising smoothly beside ground-level slip road into `Vòng Xoay Dầu Giây` | Multi-story pastel town buildings, streetlamp poles & curved concrete curbs separating flyover from surface lanes |
| **Stop 07** (`s07`) | `mainline` | `10.94250, 107.14038` | `s07_v0..v1` (`fwd/right`) | Central `Cầu Vượt Dầu Giây` deck directly over `Vòng Xoay Dầu Giây`: concrete Jersey barrier + tubular rail + twin curved lamps | 4F-5F white town commercial hotel silhouette (`0` real brands), tiled roofs & expansive Thống Nhất skyline |
| **Stop 08** (`s08`) | `mainline` | `10.94249, 107.14132` | `s08_v0..v1` (`left/right`) | East span of `Cầu Vượt Dầu Giây` overlooking the broad ground-level interchange and QL.20 North boulevard | Town rooftops, telecom lattice tower & orchard treeline framing the eastern horizon |
| **Stop 09** (`s09`) | `mainline` | `10.94289, 107.14076` | `s09_v0..v1` (`fwd/left`) | Sweeping Northbound turn off `Vòng Xoay Dầu Giây` onto **`QL.20` (Hướng Đà Lạt)**; wide concrete curbs & construction-material storefronts West | Open green highway median & wide paved entrance to Dầu Giây town market / rest complex East |
| **Stop 10** (`s10`) | `mainline` | `10.94661, 107.14023` | `s10_v0..v1` (`fwd/right`) | Dense emerald **Dong Nai rubber plantation** rising along terracotta red-basalt soil shoulder on the West flank | Broad concrete forecourt & 3F commercial / rest-stop buildings on the East flank (LIVE `Trạm Dừng Nghỉ Dầu Giây`) |
| **Stop 11** (`s11`) | `mainline` | `10.95162, 107.14023` | `s11_v0..v1` (`left/right`) | Continuous dark-green rubber & orchard groves with red-soil verges heading North toward La Ngà / Định Quán | Semi-rural QL.20 frontage, open lots with corrugated fences, HV pylons & gentle forested highland backdrop |
| **Stop 12** (`fb_ql1e_1`) | `side_road` | `10.94246, 107.14356` | `s12_v0..v2` (`opp/left/right`) | Fishbone `QL.1A` East (direction Phan Thiết) split between elevated flyover ramp and ground-level slip road | 2F-3F commercial shophouses, corrugated green yard fences, trees & QCVN lane-prohibition signs |
| **Stop 13** (`fb_ql1e_2`) | `side_road` | `10.94220, 107.14450` | `s13_v0..v1` (`left/right`) | `QL.1A` East suburban corridor 250 m past interchange: shophouses, roadside stalls & utility lines | Open red-soil roadside lots, orchard treelines & continuous Belt 2 residential blocks |
| **Stop 14** (`fb_slip_1`) | `side_road` | `10.94271, 107.14166` | `s14_v0..v2` (`fwd/left/right`) | Ground-level `QL.1A <-> QL.20` curved slip ramp with white painted directional lane arrows & red-white jersey blocks | Terracotta laterite shoulder, gravel construction apron & hillside residential blocks beyond Belt 1 |
| **Stop 15** (`fb_slip_2`) | `side_road` | `10.94250, 107.14538` | `s15_v0..v1` (`opp/right`) | Wide `QL.1A` East outbound approach showing gentle rolling grade and distant orchard hills | Mixed shophouses, workshops, utility poles & tropical shade trees |

---

## 3. Vertical Profile Lock (`dy = 0.000 m`) & Selective-Compression Alignment
- **Seamless Entry (`n_ml_11250`):** Starts flush at `pos = [6801.66, 27.0, -8142.425]`, `yaw_rad = -0.8689`, `s_m = 11,250.0 m` (`dy = 0.000 m`).
- **Gentle Highland Ramp (`27.0 m -> 41.0 m` over `1,750 m`, avg `+0.80%` grade, max `<= 2.2%`):**
  - `s = 11,250..11,650 m` (`Trảng Bom` approach): smooth curve aligning East-Northeast (`27.0 -> 30.0 m`).
  - `s = 11,650..12,000 m` (**LIVE `Trạm Thu Phí BOT Trảng Bom`**): flat `180 m` concrete toll apron locked at `Y = 31.0 m` (`0.0%` grade across toll plaza so `BotLaneTrigger` barriers & `hero_bot_trangbom_plaza` seat with `0.000 m` step!).
  - `s = 12,000..12,320 m` (`Trảng Bom -> Dầu Giây` rubber/orchard highway): gentle climb `31.0 -> 35.0 m` past `hero_daugiay_qcvn_gantry`.
  - `s = 12,320..12,680 m` (**2-Level `Nút Giao Ngã Tư Dầu Giây`**):
    - Ground-level **360° drivable `Vòng Xoay Dầu Giây`** (`R = 26 m`, `30 km/h`) locked flat at **`Y = 36.0 m`** (`dy = 0.000 m` at all 4 leg joins: `QL.1A` West, `QL.1A` East, `ĐT.769` South, `QL.20` North!).
    - Overhead **2-level `Cầu Vượt QL.1A`** (`~270 m` 5-span viaduct carrying East-West QL.1A straight over the roundabout) rises cleanly from `Y = 35.5 m` -> **`Y = 42.3 m` deck** (`+6.3 m` deck-to-ground -> **`>= 5.15 m` clear headroom** underneath, piers strictly outside the roundabout ring!).
  - `s = 12,680..13,000 m` (**`QL.20` North Gateway + LIVE `Trạm Dừng Nghỉ Dầu Giây`**): mainline curves smoothly LEFT/North off `Vòng Xoay Dầu Giây` onto **`QL.20` North**, climbing gently `36.0 -> 39.0 m` past the flat `Y = 38.0 m` East pull-in rest bay (`RestBayTrigger` `+6h` + `hero_tram_dung_dau_giay`) to exact **`connector_out n_ml_13000`** on `QL.20` North (+ temporary Km 05 turnaround loop!).

---

## 4. Stage B & C Asset Plan (`+4` Stage-13 Hero GLBs, `+0` New PBR Textures — `+0.00 MB` VRAM!)
- **100% PBR Reuse (`59/59` existing Square PoT PBRs, `29.92 <= 30.00 MB` VRAM):** Zero new texture files needed! Reuse `vn_architecture_atlas`, `vn_industrial_atlas`, `vn_signs_vn_atlas`, `vn_concrete_raw`, `vn_road_markings`, `vn_detail_micro_normal`, and existing `180` GLB kit (`70-80%` TOE3 reuse).
- **Stage 13 Km 05 Hero GLBs (`+4` -> `184` GLBs total; all `ADR-0008 Rev 6.1/6.2`: Baked Vertex AO + Dirt, 1-seg Bevel + Weighted Normals, 3D Recessed Reflective Glass `roughness <= 0.12`, 100% neutral — ZERO real brands/political flags/stars):**
  1. `assets/world_vn/heroes/hero_bot_trangbom_plaza.glb`: Authentic 4-lane drive-through steel-truss arched BOT toll plaza (`total_W = 28.0 m`, `clear_H = 5.60 m`, `4` open lanes `>= 4.4 m` wide separated by thin bullnose islands + terracotta-roof glass booths + neutral blue fascia + front ETC truss gantry; drive-through island-only `custom_box_colliders` so `BotLaneTrigger` lanes stay 100% unobstructed!).
  2. `assets/world_vn/heroes/hero_daugiay_roundabout_island.glb`: Iconic `R = 16.5 m` landscaped circular central island for `Vòng Xoay Dầu Giây` (stepped stone curb, sculpted concentric flowerbeds, neutral modern concrete-arch landmark sculpture at center — `0` flags/stars, skipped by `BuildingPlinthMesher` `"roundabout_island"`!).
  3. `assets/world_vn/heroes/hero_daugiay_qcvn_gantry.glb`: Full 6-lane galvanized steel QCVN 41:2019 highway directional gantry (`clear_W >= 24.4 m`, `clear_H = 6.50 m`) ahead of `Ngã Tư Dầu Giây` (neutral directional boards for `QL.20 Đà Lạt` / `QL.1A Phan Thiết` / `ĐT.769 Long Thành`).
  4. `assets/world_vn/heroes/hero_tram_dung_dau_giay.glb`: Neutral Vietnamese intercity coach rest stop building + wide drive-through shaded coach canopy (`clear_H = 5.45 m`, `bay_W = 10.5 m`, 2F recessed teal glass cafe/lounge finished on all 4 sides, `0` real brands; skipped by `BuildingPlinthMesher` `"tram_dung"`!) paired with LIVE `RestBayTrigger` (`+6h`).
- **Neutrality & Rev 6.2 Quality Locks:** Strictly ZERO real brand names, ZERO political/military/religious emblems or flags, `b3_close(<108 m) == 0`, attenuated outer DEM berm around `Ngã Tư Dầu Giây` legs (`>= 210 m`), elevation-matched `horizon_25d_ribbons` (`y_base = 34.0 m` for Km 05 plateau), lush Dong Nai rubber/bamboo groves & `laterite_dirt` micro-landuse along `QL.20` North!
