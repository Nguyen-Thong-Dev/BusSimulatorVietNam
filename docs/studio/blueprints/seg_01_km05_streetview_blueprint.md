# Stage 5 Street-View Reconnaissance Blueprint — `seg01-km05` (`Km 4.20 – Km 5.20`: Bờ Đông TP. Biên Hòa -> Cầu Vượt & Vòng Xoay Ngã Tư Vũng Tàu -> QL.1A / KCN Biên Hòa)

> **Standard:** `ADR-0008 Rev 5.2` (Dual-Flank / Dual-Direction Field Survey + 100% Political & Commercial IP Neutrality)
> **Continuation Seam (`connector_out` from `km04`):** `node_id: "n_ml_4200"`, `edge_id: "ml_xalo_km04_east"`, `s_m = 4,200.0 m`, `pos = [2986.17, 9.20, -2574.84]`, `yaw_rad = -1.2043` (`-69.0 deg` ENE), `express_6lane` (`22.6 m`).
> **Target Endpoint (`seg_01` Final Closure `connector_out`):** `node_id: "n_ml_5200"`, `s_m = 5,200.0 m`, `express_6lane` (`22.6 m`, NE `-46.5 deg` heading along real QL.1A toward `seg_02_ct01_daugay`), `100%` continuous `5.20 km` segment with **LIVE East-Bank Fuel Station (`FuelPadTrigger`)** + **LIVE Bien Hoa Coach Rest Stop (`RestBayTrigger` +6h)** + Final Turnaround Loop (`min_R >= 21.0 m`).

---

## 1. Real-World Geospatial Sources Verified
- **Street View Archive:** `_staging/geo/streetview_km05/` — **40 daytime 2024 Mapillary `360°` captures (`1024x640 >= 800x500 px`)** across **10 stops (`Stop 37..46`)**, covering **Left (NW) = 10**, **Right (SE) = 10**, **Forward (NE) = 10**, **Opposite Direction (SW) = 10**, including **ground-level underpass & roundabout captures (`Stop 43`)** and **opposite westbound carriageway captures (`Stop 45..46`)**.
- **Satellite z17 Reference:** `_staging/geo/satellite/seg_01_esri_z17_z5_ngatuvungtau_ql1a.jpg` (`1792x1280`, `35` Esri World Imagery z17 tiles covering East Bank Cầu Đồng Nai -> Ngã Tư Vũng Tàu -> QL.1A / KCN Biên Hòa).
- **OSM & 30m DEM Data:** `_staging/geo/seg_01_km05_real_geo.json` (`140` real OSM ways incl. `294020649/294020650` `Cầu vượt Ngã tư Vũng Tàu`, `QL.51`, `Đường Lê Văn Duyệt`, `QL.1A`, plus expanded AWS Terrarium 30m DEM grid `-22.88..44.01 m`, local ground elevation rising smoothly `5.9 m -> 6.5 m -> 11.8 m -> 13.7 m` past Ngã Tư Vũng Tàu).

---

## 2. Exact 10-Stop Street View Field Survey Table (`Stop 37 – Stop 46`)

| Stop | Station (`s_m`) | Real GPS (`lat, lon`) | Left Flank (NW) Visual Survey (Neutralized `Rev 5.2`) | Right Flank (SE) Visual Survey (Neutralized `Rev 5.2`) | Roadway, Flyover & Infrastructure |
| :---: | :---: | :---: | :--- | :--- | :--- |
| **Stop 37** | `4,280 m` | `10.90270, 106.84235` | Biên Hòa 2-3F commercial shophouses, utility poles w/ sagging wires, broadleaf street trees | Grass/shrub divider w/ red-white curbs, 2-lane SE frontage loop, neutral dual truss billboard, container depot sheds | Wide East-Bank 6-lane boulevard w/ yellow rumble strips & solar-top median lamps |
| **Stop 38** | `4,380 m` | `10.90306, 106.84340` | Neutral port logistics offices, stacked unbranded containers, Biên Hòa shophouse terrace | Neutral dark-grey highway checkpoint/toll canopy w/ red-white bullnose islands, concrete-tile median w/ shade trees, green chain-link fence & corrugated depot sheds | Wide plaza flare + SE parallel frontage (`song_hanh_km05_se`) w/ crosswalk |
| **Stop 39** | `4,480 m` | `10.90342, 106.84450` | Cream 3F commercial blocks, neutral roadside steel billboard, container yard behind | Concrete-tile sidewalk shaded by tall broadleaf trees, Vietnamese iced-tea sidewalk stalls w/ parasols, grey plastered warehouse w/ striped awning, 2F cream shopfronts | Smooth G2 left curve (`-69.0 deg -> -46.5 deg`, `R >= 820 m`) entering pre-flyover split |
| **Stop 40** | `4,580 m` | `10.90392, 106.84580` | NW ground frontage lanes diverging alongside flyover ramp, commercial shophouses & trees | Overhead QCVN blue/white directional portal gantry (`QL.1A / QL.51 / TP. BIÊN HÒA`), dense SE shade trees, 4F cream showroom block | Mainline begins rising gently (`grade <= 2.6%`) onto SW ramp of `Cầu Vượt Ngã Tư Vũng Tàu` |
| **Stop 41** | `4,680 m` | `10.90458, 106.84685` | NW ground service lanes, green-and-red neutral fuel canopy ahead, 2F shophouses, utility poles | Rising precast MSE concrete retaining wall beside SE ground service road, sidewalk stalls, 4F cream commercial dealership building | Elevated flyover parapet (2-rail concrete/steel) + curved double/single flyover lamps |
| **Stop 42** | `4,780 m` | `10.90528, 106.84795` | Green-and-red neutral fuel station canopy (`Trạm Xăng Bắc Vũng Tàu`), 2-3F Biên Hòa shophouses, utility poles, `Đường Lê Văn Duyệt` NW cross-axis | Prestressed concrete box-girder viaduct crossing high above intersection (`Y = 13.4 m`), wide view of SE commercial mall & `QL.51` cross-axis | Crest of `Cầu Vượt Ngã Tư Vũng Tàu` (`360 m` span, `7.0 m` clearance above ground junction!) |
| **Stop 43** | `4,800 m` (Ground) | `10.90555, 106.84855` | Ground-level `Đường Lê Văn Duyệt` junction w/ 5F vertical-fin beige & green-glass commercial tower (`Cao Ốc Văn Phòng Vũng Tàu`), BEFORE-intersection countdown traffic lights | Underside of concrete box-girder flyover w/ steel X-bracing diaphragms & heavy square piers, orange-white safety barriers, lush leafy green roundabout park island (`Vòng Xoay Công Viên Xanh`) | Drivable ground-level bypass/roundabout loop + cross-street junction underneath flyover |
| **Stop 44** | `4,920 m` | `10.90615, 106.84905` | Descending MSE precast retaining wall, industrial shophouses, overhead utility wires, KCN Biên Hòa west edge | Lush green roundabout park w/ manicured shade trees & stone civic fountain (ZERO political flags/monuments!), BEFORE-intersection countdown signal gantry & blue pedestrian sign | Flyover descends smoothly NE (`Y = 13.4 -> 8.8 m`) rejoining QL.1A ground grade |
| **Stop 45** | `5,040 m` | `10.90735, 106.85028` | Wide manicured emerald grass lawn, broad-crown Terminalia rain trees along red-white curb, modern white-and-blue neutral truck showroom (`Showroom Cơ Khí Biên Hòa`) | Iconic **6F wave-roofed curved blue-glass commercial tower** (`Trung Tâm Thương Mại Đồng Nai`) + long **2F white/grey mall wing** (`Siêu Thị Đồng Nai`) + **LIVE `Trạm Xăng Dầu Đồng Nai Đông`** (orange-white canopy, `FuelPadTrigger`!) | Wide QL.1A 6-lane boulevard w/ red-white diagonal-striped Jersey median & steel mesh |
| **Stop 46** | `5,180 m` (Dual WB) | `10.90860, 106.85150` | Tall tropical grass verge, neutral steel roadside billboard, tall white multi-story industrial factory (`Nhà Máy Thiết Bị Điện Biên Hòa`) & solar-roof factory hall w/ silos | Angled white-concrete **KCN Biên Hòa Gateway** (`Khu Công Nghiệp Biên Hòa`), **LIVE `Trạm Dừng Nghỉ & Bãi Đỗ Xe Khách Biên Hòa`** (`RestBayTrigger` +6h) & final `seg_01` turnaround loop (`s = 5,200 m`) | QL.1A straight NE w/ yellow transverse rumble strips, QCVN `Đà Lạt / Dầu Giây` overhead gantry & final `connector_out` |

---

## 3. Political & Commercial IP Neutrality Audit (`ADR-0008 Rev 5.1 / 5.2`)
- **ZERO Political / Military / Government / Flag Elements:** Strictly omit any real-world monument/flagpole/propaganda arch near Ngã Tư Vũng Tàu; replace the central roundabout island with a lush **100% neutral civic park & stone water fountain (`hero_vungtau_roundabout_park`)**.
- **ZERO Real Copyrighted Brands:** Replace ALL observed real-world logos (mall, cinema, fuel brands, vehicle dealerships, industrial cable/factory brands, real-estate billboards) with natural everyday Vietnamese original names:
  - `Trạm Xăng Dầu Đồng Nai Đông` (LIVE `FuelPadTrigger`, `s = 5,045 m` SE)
  - `Trạm Dừng Nghỉ & Bãi Đỗ Xe Khách Biên Hòa` (LIVE `RestBayTrigger` +6h, `s = 5,155 m` SE)
  - `Trung Tâm Thương Mại Đồng Nai` & `Siêu Thị Đồng Nai`
  - `Cao Ốc Văn Phòng Vũng Tàu` & `Showroom Cơ Khí Biên Hòa`
  - `Khu Công Nghiệp Biên Hòa` & `Nhà Máy Thiết Bị Biên Hòa`
  - Neutral QCVN 41:2019 signs (`QL.1A - DẦU GIÂY - ĐÀ LẠT`, `QL.51 - VŨNG TÀU`, `TP. BIÊN HÒA`, `CẦU VƯỢT NGÃ TƯ VŨNG TÀU 60 KM/H`).

---

## 4. Stage 5 Asset Plan (`+26` New Bespoke Blender 5.3 GLBs + `6` Lean PoT PBR Maps)
- **VRAM Budget Discipline:** `1` Nano Banana 2x2 architectural/flyover/mall sheet + `1` crisp signage/metal sheet -> **`6` Square PoT PBR maps** (`~3.25 MB` VRAM -> total kit `54` PBRs `~27.5 MB <= 28.0 MB`, keeping Live Vulkan `1560x720` VRAM strictly `<= 222 MB <= 230 MB`!).
- **10 New Stage 5 Hero GLBs (`assets/world_vn/heroes/`):**
  1. `hero_vungtau_flyover_pier.glb` — Heavy square-column concrete flyover pier + flared cap beam (`H = 7.4 m`, ground-to-girder)
  2. `hero_vungtau_flyover_xbrace.glb` — Steel X-bracing & concrete box-girder underside span module (`30 m` modular bay)
  3. `hero_vungtau_qcvn_gantry.glb` — `26.6 m` drive-through QCVN overhead portal gantry (`CẦU VƯỢT NGÃ TƯ VŨNG TÀU` | `QL.1A ĐÀ LẠT / QL.51 VŨNG TÀU`)
  4. `hero_bienhoa_wave_glass_tower.glb` — Iconic 6-story curved blue-glass commercial tower w/ wave roofline (`Stop 45` SE)
  5. `hero_bienhoa_plaza_wing.glb` — Long 2-story white/grey commercial shopping center wing w/ green-yellow fascia (`Stop 45` SE)
  6. `hero_tram_xang_bienhoa_dong.glb` — **LIVE `FuelPadTrigger`**, orange-white modern cantilevered petrol canopy + 4 pump islands + cashier office (`Stop 45` SE, overhead-open drive-through!)
  7. `hero_tram_dung_bienhoa.glb` — **LIVE `RestBayTrigger` (+6h)**, Biên Hòa coach rest-stop pavilion w/ tiled pitched roof, shaded coach canopy, refreshment kiosk & passenger benches (`Stop 46` SE, overhead-open drive-through!)
  8. `hero_vungtau_roundabout_park.glb` — Circular manicured green roundabout island w/ terraced stone civic fountain & low ornamental shrubs (`Stop 43-44` SE, ZERO flags/politics)
  9. `hero_vungtau_office_tower_nw.glb` — 5-story cream & vertical-fin green-glass office tower (`Stop 43` NW Lê Văn Duyệt)
  10. `hero_kcn_bienhoa_gateway.glb` — Angled white-concrete KCN Biên Hòa gateway arch/pylon & guardhouse (`Stop 46` SE/NW)
- **10 New Stage 5 Building & Commercial GLBs (`assets/world_vn/buildings/`):**
  11. `kit_vn_dongnai_toll_canopy.glb` — Neutral dark-grey highway checkpoint canopy w/ red-white bullnose islands (`Stop 38`, overhead-open!)
  12. `kit_vn_bienhoa_shophouse_4f_cream.glb` — 4-story cream commercial/dealership corner building (`Stop 41` SE)
  13. `kit_vn_vungtau_fuel_canopy_nw.glb` — Green-and-red neutral petrol canopy (`Stop 42` NW scenic flank)
  14. `kit_vn_kcn_showroom_white_blue.glb` — Modern white-and-blue industrial truck showroom w/ glass frontage (`Stop 45` NW)
  15. `kit_vn_kcn_factory_white_tall.glb` — Tall multi-story white industrial factory w/ louvers & roof vents (`Stop 46` NW)
  16. `kit_vn_kcn_solar_factory_silos.glb` — Long silver corrugated KCN factory hall w/ rooftop solar arrays & white cylindrical silos (`Stop 46` SE/Belt 2)
  17. `kit_vn_bienhoa_shop_striped_awning.glb` — 1-2F grey plastered shop/depot w/ striped tin awning (`Stop 39` SE)
  18. `kit_vn_bienhoa_terrace_3f_balcony.glb` — 3-story Biên Hòa urban tube-house pair w/ recessed balconies & AC units (`Stop 37-40` NW)
  19. `kit_vn_bienhoa_commercial_2f_corner.glb` — 2-story cream corner retail block w/ curved canopy (`Stop 39-44` SE/NW)
  20. `kit_vn_belt3_kcn_industrial_cluster.glb` — Ultra-low-poly (`<= 200` tris) Belt-3 KCN Biên Hòa factory + warehouse skyline cluster
- **1 New Stage 5 Foliage GLB (`assets/world_vn/foliage/`):**
  21. `tree_vn_terminalia_canopy.glb` — Wide broad-crown Vietnamese Terminalia / rain-tree avenue shade tree (`Stop 45` NW lawn)
- **5 New Stage 5 Street & Interchange Props (`assets/world_vn/props/`):**
  22. `prop_vn_orange_white_barrier_row.glb` — Linked orange-and-white water-filled plastic interchange barriers (`Stop 43` underpass)
  23. `prop_vn_sidewalk_drink_stall.glb` — Authentic Vietnamese roadside iced-tea stall w/ colorful parasol & low plastic stools (`Stop 39 & 41` SE)
  24. `prop_vn_sign_pedestrian_vn.glb` — QCVN blue pedestrian crossing sign on red-and-white striped steel pole (`Stop 44` SE)
  25. `prop_vn_solar_median_lamp.glb` — Tall highway median streetlamp w/ top solar panel & twin curved arms (`Stop 37-39`)
  26. `prop_vn_gantry_ql1_ql51_sign.glb` — Secondary blue QCVN `"QL.1A - DẦU GIÂY / ĐÀ LẠT"` cantilever highway sign (`Stop 46` NE)

---

## 5. v0.2.2 Grand 360-Deg Nga Tu Vung Tau Roundabout, Seamless Flyover, Deep QL.51/Le Van Duyet & Bien Hoa Urban Grid Blueprint

- **Scope (`Km 4.20 - Km 5.20`, `s = 4,200..5,200 m` — Final `seg_01` v0.2.2 Closure):** Preserves 100% of Km 01-04 v0.2.2 (`s <= 4,200 m`), LIVE `Tram Xang Dau Dong Nai Dong` (`FuelPadTrigger`), LIVE `Tram Dung Nghi Bien Hoa` (`RestBayTrigger` +6h), `km05_turnaround_loop`, and `connector_out` (`n_ml_5200`, `[3762.94, 9.20, -3189.51]`, `yaw = -0.8116`). Enforces `147/147` unique GLBs, `0` real brands/political flags, `0` emojis, `DC < 350`, `1P Prims <= 360,000`, `Direct VRAM <= 230 MB`.

### 5.1 Seamless Zero-Void `Cau Vuot Nga Tu Vung Tau` (`ml_cau_vuot_vung_tau`, `s = 4,640..4,940 m`)
- **Curved Prestressed Box-Girder & Parapets (`RiverBridgeBuilder.gd`):** Enables `smooth_curved_box_girder = true` (`girder_depth_m = 1.65 m` -> central crest `13.40 m`, soffit `11.75 m` = **`5.55 m` clear vertical headroom** over the `Y = 6.20 m` roundabout!), `emit_curved_parapets = true` (removes sloped flat parapet spans on the viaduct, keeping 2 flat ground-level embankment curb accents for `147/147` GLB continuity), `emit_center_divider = true`, and `emit_abutment_walls = true` (sealing `s = 4,640 m` & `s = 4,940 m` flush into extended `y_anchor = "top"` concrete MSE retaining walls `s = 4,500..4,642 m` & `4,938..5,048 m` -> `0%` underside voids).
- **Grand `94.0 m` Clear Central Span:** Repositions `6` twin-column `hero_vungtau_flyover_pier` cleanly outside the `59 m` roundabout outer rim (`s = 4,660, 4,712, 4,764, 4,858, 4,900, 4,928 m`, cap-locked `0.14 m` into the `1.65 m` soffit & rooted below `Y = 6.20 m`), plus `2` horizontal steel X-bracing modules (`hero_vungtau_flyover_xbrace`) flush on the flat `0%` central crest (`s = 4,775 & 4,805 m`).

### 5.2 Grand Drivable 360-Deg Multi-Lane `Vong Xoay Nga Tu Vung Tau` (`59.0 m` Outer Diameter, `Y = 6.20 m`)
- **Center & Civic Island:** Centered directly under the flat flyover crest at `s = 4,813.0 m, lat = 0.0 m, Y = 6.20 m` (`pos = [3482.22, 6.20, -2923.12]`), housing relocated `hero_vungtau_roundabout_park` (`13.65 m` visual rim, `11.5 m` solid cylinder collider, `4.80 m` height = `0.75 m` below flyover soffit, ZERO flags/politics).
- **360-Deg 3-Lane Drivable Ring (`sr_vungtau_roundabout_se` & `sr_vungtau_roundabout_nw`):** `profile = "turnaround_loop"`, `width_m = 13.0 m` (`lanes_fwd = 3`, `40 km/h`, `zone_id = "vong_xoay_vung_tau"`), centerline `R = 23.0 m` (`min_R = 23.0 m` effortless for 12.2 m coaches!), inner asphalt `R = 16.5 m` (`2.85 m` clear outside park rim), outer asphalt `R = 29.5 m` -> **`59.0 m` outer diameter**; SW ring tangent `(s = 4,790.0 m, lat = 0.0 m)` aligns cleanly with the `Y = 6.20 m` underpass corridor.
- **Tangential Approaches & Radial Spokes:** `sr_vungtau_ground_se/nw` flare smoothly (`lat = +/- 18.5 -> +/- 25.5 m`) into the SE/NW ring lanes; `sr_ql51_levanduyet_underpass` (`QL.51` SE spoke) and `sr_levanduyet_nw_spoke` (`Le Van Duyet` NW spoke) upgraded to `width_m = 15.0 m` (`urban_4lane`, `lanes_fwd = 2`, `lanes_rev = 2`) terminating cleanly at `R = 23.5 m` without cutting through the central park; guarded by `4` BEFORE-intersection QCVN countdown traffic lights (`18` total across `seg_01`, `arm_dot = 1.000, led_dot = 1.000`).

### 5.3 Deep `265 m` `QL.51` & `Le Van Duyet` Boulevards, 4-Corner Bien Hoa Plazas & KCN Aprons
- **Deep `265 m` 4-Lane Urban Continuations (`scenic_roads`):** `scenic_km05_ql51_se_blvd` (`lat = +111.5 -> +376.5 m`) and `scenic_km05_levanduyet_nw_blvd` (`lat = -111.5 -> -376.5 m`, `kind = "arterial_4lane"`, `width_m = 15.0`, curbs + sidewalks + `lanes_4`), lined both flanks with tile-parity `kit_vn_alley_shophouse_row_a/b`, `kit_vn_belt2_neighborhood_block`, streetlamps, utility poles, and mature shade trees, plus `6` East-Bank/KCN `hem` alleys & `2` Belt-2 collectors.
- **Continuous Urban Plazas & LIVE POI Aprons (`paved_lots`):** All 4 commercial corners of Nga Tu Vung Tau (`hero_bienhoa_wave_glass_tower` + `hero_bienhoa_plaza_wing` parking plaza, `hero_vungtau_office_tower_nw` plaza, NW fuel canopy apron, SE cream shophouse plaza), East-Bank boulevard & `kit_vn_dongnai_toll_canopy` forecourts, and flush concrete aprons around LIVE `hero_tram_xang_bienhoa_dong` & LIVE `hero_tram_dung_bienhoa` (`parking_bays`), populated with authentic VN sidewalk life (`prop_vn_motorbike_row`, `prop_vn_sidewalk_cafe_set`, `prop_vn_parking_car_sedan`, `prop_vn_sidewalk_drink_stall`, `prop_vn_utility_cabinet`).
- **2.5D Horizons:** East-Bank NW & SE urban ribbons bow cleanly behind the `265 m` `Le Van Duyet` & `QL.51` endpoints (`lat = +/- 465 m`) and close the NE Bien Hoa horizon at `s = 5,520 m` while preserving the unobstructed Song Dong Nai river vista.
