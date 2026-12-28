# Stage A Street-View & Fishbone Reconnaissance Blueprint — `seg_02_bienhoa_daugay` Km 02 (`s = 6,200 m - 8,000 m`: QL.1A KCN Biên Hòa 1 & 2 -> Đường 1A -> Khúc Cua Bắc -> Ngã Tư Bồn Nước)

> **Standard:** `ADR-0008 Rev 6.1` (Full OSM `±180 m` Side-Roads + Overture/OSM Footprints + Esri `z18`/`z19` Metric Orthophoto + Fishbone Multi-Axis Street View + Vertical Profile Lock + Rev 6.1 Bevel/Baked AO/Recessed Glass + Roadside Verge Scatter + Dual-Mode Edge Weathering + TOE3 70-80% Reuse + 100% Political & Commercial IP Neutrality)
> **Continuation Seam (`connector_in` from `seg_02` Km 01):** `node_id: "n_ml_6200"`, `edge_id: "ml_ql1a_bh_km01"`, `s_m = 6,200.0 m`, `pos = [4488.34, 12.60, -3877.91]`, `tangent = [0.7254, 0.0, -0.6884]`, `yaw_rad = -0.8116` (`-46.5 deg` NE), `express_6lane` (`22.6 m`). Retires temporary `km01_seg02_turnaround_loop` at `s = 6,200 m` and extends `seg_02_bienhoa_daugay.json` seamlessly to `s = 8,000.0 m` (`2.80 km` sector; total `rt01_saigon_dalat = 8.00 km`).
> **Target Endpoint (`seg_02` Km 02 Closure `connector_out`):** `node_id: "n_ml_8000"`, `s_m = 8,000.0 m` (immediately North of **Ngã Tư Bồn Nước** `QL.1A x Đường Hàn Thuyên x Đường 17A`, heading nearly due North toward `Đường Vũ Hồng Phô` & `Hầm Chui / Vòng Xoay Tam Hiệp` in Km 03), paired with a temporary `km02_seg02_turnaround_loop` (`min_R >= 22.0 m`) + end-of-sector barriers + LIVE `TurnaroundZone`.

---

## 1. Real-World Geospatial & Fishbone Survey Sources Verified (Strictly `_staging/geo/` — `0 B` in `assets/`)

- **Fishbone Street View Archive:** `_staging/geo/streetview_seg_02_km02/` — **`80` crisp daytime Aug-Sep 2024 Mapillary 360-deg panoramas (`1024x576 >= 800x500 px`)** across **`20` stops** (`11` QL.1A mainline stops `s01..s11` + **`9` Fishbone side-road stops across ALL 4 Belt-2 axes** `fb_2a_1..3`, `fb_1a_1`, `fb_17a_1..2`, `fb_ht_1..2`, `fb_d1_1`):
  - Mainline QL.1A: `11` stops (`44` orthogonal captures: `>= 11` Forward NE/N, `>= 11` Left NW, `>= 11` Right SE, `>= 11` Opposite SW/S).
  - Fishbone Side-Road Captures: **`36` side-road & Belt-2 captures** (`12` on Axis 1 `Đường 2A` SE, `4` on Axis 2 `Đường 1A` SE `+80 m`, `8` on Axis 3 `Đường 17A` E `+60..+140 m`, `12` on Axis 4 `Đường Hàn Thuyên` W `+50..+110 m` & `Đường số 1` NW).
- **Esri Satellite `z18` + Targeted `z19` + Metric Orthophoto:**
  - `_staging/geo/satellite/seg_02_km02_esri_z18.jpg` (`2669x3317`, `0.586 m/px`, `154/154` tiles).
  - `_staging/geo/satellite/metric_seg_02_km02.png` (`2200x2922`, `0.71 m/px`, `50 m` station ticks, `±20/40/95/150 m` corridor bands, `126` OSM side roads, `202` building footprints).
  - `_staging/geo/satellite/surface_seg_02_km02.png` & `_staging/geo/seg_02_km02_surface_proposals.json` (`150` `paved_lots`: `66` concrete, `9` brick, `75` asphalt, `18` flat_terrace; `97` `terrain_zones`: `50` orchard, `22` grass, `25` red_soil, `0` water).
  - Five targeted `z19` close-ups (`887x887`, `0.293 m/px`): `seg_02_km02_esri_z19_nga_tu_bon_nuoc.jpg`, `seg_02_km02_esri_z19_mid_kcn_1a.jpg`, `seg_02_km02_esri_z19_junc_s6920.jpg`, `seg_02_km02_esri_z19_junc_s7499.jpg`, `seg_02_km02_esri_z19_junc_s8003.jpg`.
- **Full OSM + Overture Footprints + AWS Terrarium 30m DEM:**
  - `_staging/geo/seg_02_bienhoa_daugay_km02_real_geo.json` (`schema_version = 2`, traced `1,879.1 m` from `(10.91516, 106.85816)` through `(10.92725, 106.86800)` to `(10.92845, 106.86807)`, `min_R = 515.5 m` smooth curve North, `126` full side-roads within `±180 m`, `13` snapped joins `max_join_dy_m = 0.000 m`, `202` Belt 1/2 real footprints [`52` OSM + `150` Overture]).

---

## 2. Exact 11-Stop QL.1A Mainline Street View Field Survey (`Stop 01 - Stop 11`)

| Stop | Station (`s_m`) | Real GPS (`lat, lon`) | Mapillary `pKey` | Left Flank (Bên Trái / NW — KCN Biên Hòa 1) | Right Flank (Bên Phải / SE — KCN Biên Hòa 2) | Roadway, Median & Verge Details |
| :---: | :---: | :---: | :---: | :--- | :--- | :--- |
| **Stop 01** | `6,250 m` | `10.915440, 106.858451` | `496022866532208` | W-beam steel guardrail on white concrete posts, lush grass buffer, broad-crown rain/frangipani trees, lattice power pylon, `Đường số 1` | Red-white Jersey median + green top mesh fence, wide grassy verge & KCN BH2 industrial plant behind `Đường 2A` | Flat straight 6-lane divided asphalt QL.1A (`22.6 m`), weathered sandy outer shoulder w/ lush verge grass |
| **Stop 02** | `6,400 m` | `10.916386, 106.859412` | `1212131449910916` | Industrial showroom & truck yard (neutralize brand!) behind `Đường số 1`, HV lattice pylons & shade trees | Wide emerald grassy verge, overhead concrete utility poles, `Đường 2A` & grey/white industrial warehouses | Flat 0% visual grade, continuous red-white Jersey median + dark green anti-glare steel fence |
| **Stop 03** | `6,560 m` | `10.917427, 106.860469` | `3863565443932959` | Cleared laterite redevelopment plots & distant industrial cranes/sheds behind `Đường số 1` treeline | Tall grass verge, mature tropical trees, utility poles, KCN BH2 factory walls along `Đường 2A` | Flat straight divided highway, weathered dark-basalt asphalt & open laterite shoulder edge |
| **Stop 04** | `6,710 m` | `10.918373, 106.861429` | `1062064875625120` | Cleared red-soil KCN BH1 parcel & warehouse roofs behind `Đường số 1`, blue QCVN roadside sign | Wide mowed grassy field, overhead multi-wire power lines, mature treeline screening `Đường 2A` | Flat straight 6-lane arterial, single-arm galvanized street lamps along outer shoulders |
| **Stop 05** | `6,920 m` | `10.919697, 106.862774` | `934593995370173` | Palm-lined industrial compound across median (`Đường số 2` / `Đường số 1` NW), multi-wire utility poles | **`Đường 1A` SE branch opening** into KCN BH2, W-beam guardrail terminal, lush verge grass & shade trees | Flat straight corridor (`H.3 1875` marker on median), clean junction opening to `Đường 1A` / `Đường 2A` |
| **Stop 06** | `7,150 m` | `10.921248, 106.864328` | `1242595833601906` | Blue-and-white industrial pharmaceutical/electronics factory halls (neutralized!) behind `Đường số 1` | Grassy buffer with conical Ashoka ornamental trees & industrial perimeter fence along `Đường 2A` | Flat straight plain, open shoulder grass/laterite edge softening (`COLOR.a = 0.05`) |
| **Stop 07** | `7,450 m` | `10.923237, 106.866161` | `909020327752611` | Royal palms & older industrial workshops of KCN BH1 behind `Đường số 1`, lattice pylons in background | **Iconic slender white Mushroom Water Tower (`Tháp Nước Hình Nấm`)** rising over KCN BH2 treeline + `Đường 2A` | **Curve Entry (Leftward CCW bend, `R ~ 515 m`):** Visually flat 0% grade, disproving 38 m DEM radar spike! |
| **Stop 08** | `7,600 m` | `10.924322, 106.866864` | `883405613672187` | Open grassy KCN BH1 buffer, overhead HV transmission pylons, red-soil redevelopment yard | Columnar Ashoka trees & dense tropical verge weeds along muddy-brown sandy road shoulder, `Đường 2A` behind | Sweeping gentle left curve turning NNE -> N, continuous Jersey median + green anti-glare fence |
| **Stop 09** | `7,750 m` | `10.925507, 106.867456` | `504796959006108` | **SW Thủy Đài / Bồn Nước** park & massive cylindrical water reservoir coming into sight ahead-left | **SE Modern Automotive Showroom Complex** (white curved wing roof + dark navy-slate glazed bays) coming into view ahead-right | Approaching **Ngã Tư Bồn Nước**, road widens to 4 lanes w/ directional painted lane arrows |
| **Stop 10** | `7,920 m` | `10.927141, 106.867975` | `900905735269978` | Wide grassy island + **SW Thủy Đài & Cylindrical Concrete Reservoir Drum (`Bồn Nước`)**; overhead cantilever traffic signal + CCTV mast | **SE Modern Automotive Showroom (`Showroom Ô Tô Biên Hòa`, 0 brands)** behind low blue-white fence & grassy verge; QCVN traffic signals strictly **BEFORE** stop line | **Ngã Tư Bồn Nước South Stop Line:** Multi-lane flat junction, painted straight/right arrows, lush grass along sandy gutter |
| **Stop 11** | `8,010 m` | `10.927796, 106.868110` | `402696409187827` | **NW Corner (`Phường An Bình`):** 3-4F urban commercial shophouses (`Nhà Hàng / Dịch Vụ`), mature overhanging shade trees, `Đường Song Hành` & `Đường Hàn Thuyên` W | **NE Corner:** Manicured green gateway lawn, black-yellow curb at `Đường 17A`, white neutral `KCN Biên Hòa 2` monument sign, bus shelter & power pylon | **Ngã Tư Bồn Nước Center & North Exit:** Broad flat 4-way urban/industrial intersection heading due North (`yaw ~ 0 deg`) toward Tam Hiệp (`Km 03`) |

---

## 3. Mandatory Fishbone ("Xương Cá") Multi-Axis Side-Road Survey (`9` Stops, `36` Captures, `50 - 150 m` Deep)

| Fishbone Axis | Flank & Penetration | Real GPS Stops (`pKey`) | Verified Street-View Architecture, Paving & Vegetation | Drivable vs Scenic Plan (`seg_02` Km 02) |
| :--- | :--- | :--- | :--- | :--- |
| **Axis 1: `Đường 2A` (KCN Biên Hòa 2 Parallel Frontage)** | SE (`+50..+60 m` along `1.7 km`) | `fb_2a_1` (`10.917214, 106.861000`, `1052337909151399`), `fb_2a_2` (`10.922500, 106.866000`, `1075922597288746`), `fb_2a_3` (`10.926100, 106.868200`, `1018119230047299`) | Smooth 2-lane asphalt frontage road w/ dashed yellow centerline, wide terracotta-and-yellow interlocking brick sidewalk, blue-white metal divider fence along QL.1A buffer, factory gates, conical Ashoka trees, and **slender white Mushroom Water Tower** rising behind KCN BH2 halls (`fb_2a_2_v1.png`) | **CONNECTED DRIVABLE EXTENSION (`sr_kcn_bh2_duong2a`):** Extend seamlessly from Km 01 (`s=6,115 m`) all the way NE & N along SE flank to join **`Đường 17A`** right at Ngã Tư Bồn Nước (`40 km/h` speed limit live on HUD via `BUG-SEG02-P2-02` fix!). |
| **Axis 2: `Đường 1A` (SE KCN BH2 Cross-Street)** | SE (`+80 m` deep at `s=6,920 m`) | `fb_1a_1` (`10.919100, 106.863600`, `954905109990607`) | Flat 2-way industrial asphalt cross-road intersecting `Đường 2A` and penetrating deep into KCN BH2 factory blocks lined by shade trees & security gates | **SCENIC DEPTH (`150+ m`):** Clean visual junction crossing `Đường 2A` into Belt 2/3 industrial factories (`0` dead-end voids). |
| **Axis 3: `Đường 17A` (East of Ngã Tư Bồn Nước)** | E (`+60 m`, `+140 m` at `s=7,980 m`) | `fb_17a_1` (`10.927525, 106.868600`, `405716625897042`), `fb_17a_2` (`10.927480, 106.869400`, `990823076128731`) | Wide concrete-slab industrial avenue w/ black-yellow striped curbs; **NE corner** manicured green park w/ conical trimmed topiary shrubs, brick apron, guard booth & neutral white twin-pillar KCN BH2 gateway sign; **SE corner** iconic stepped white/navy automotive showroom complex w/ deep glazed bays & curved vaulted upper roof | **DRIVABLE SHORT TURN-IN (`~55 m`) + `170 m` SCENIC CONTINUATION:** Connects cleanly to `Đường 2A` & QL.1A via curved `junction_aprons` (`0` overlap), ending at neat roadwork barriers with `170 m` scenic depth behind! |
| **Axis 4: `Đường Hàn Thuyên` & `Đường số 1` (West/NW of Ngã Tư Bồn Nước)** | W (`+50 m`, `+110 m`) & NW (`-65 m`) | `fb_ht_1` (`10.927820, 106.867500`, `1466178327396058`), `fb_ht_2` (`10.927815, 106.867000`, `1199051341142404`), `fb_d1_1` (`10.919710, 106.861947`, `496954159623308`) | **SW corner (`fb_ht_1_v0/v2`):** Iconic **white-blue fluted Thủy Đài water tower + massive cylindrical ground-level concrete water reservoir drum (`Bồn Nước`)** inside red-white curbed grassy island; **NW side:** 2-3F Vietnamese commercial shophouses (`Cơm / Dịch Vụ`), overhead utility cables; `Đường số 1` flat tree-lined NW collector | **DRIVABLE SHORT TURN-IN (`~55 m` on `Đường Hàn Thuyên`) + `170 m` SCENIC CONTINUATION**; `Đường số 1 / số 2 / số 7 / số 8` rendered as `150+ m` deep `scenic_roads` lined by real Overture/OSM footprints. |

---

## 4. Vertical Profile Lock (`Trắc Dọc` — `dy = 0.000 m` Across Mainline, Seam & All Side-Road Joins)

- **Seam Lock (`n_ml_6200`):** Locked strictly at **`y = 12.600 m`**, `pos = [4488.34, 12.60, -3877.91]`, `tangent = [0.7254, 0.0, -0.6884]`, `yaw_rad = -0.8116` (`dy = 0.000 m`, `d_yaw = 0.000 rad` against Km 01 `ml_ql1a_bh_km01`).
- **2-Way Street-View Slope Override of Raw 30m DEM Artifact:**
  - Raw AWS Terrarium 30m DEM (`seg_02_bienhoa_daugay_km02_real_geo.json`) reported a synthetic `38.06 m` (`12.18%` grade) peak along `s = 6,700..7,700 m` caused by SRTM radar bounce off dense `14-18 m` industrial mega-factory roofs & tall trees flanking QL.1A.
  - Direct inspection of ALL `20` stops (`s01..s11` + `fb_2a` + `fb_1a` + `fb_17a` + `fb_ht` + `fb_d1`) proves QL.1A and all intersecting avenues are a **visually flat, gently rising industrial-urban plain (`~0.20%` grade)**.
  - **Locked Vertical Profile (`seg_02` Km 02):** Smooth gentle rise **`y = 12.60 m (s = 6,200 m) -> 14.40 m (s = 7,100 m) -> 16.00 m (s = 7,900 m) -> 16.20 m (s = 8,000 m)`** (`max_grade = 0.20%`, zero artificial hill/hump, zero DEM spikes).
  - **Side-Road & Footprint Elevation Lock:** Every drivable branch (`Đường 2A`, `Đường 17A`, `Đường Hàn Thuyên`, `km02_seg02_turnaround_loop`) and junction apron locks strictly to mainline elevation at its join node (**`max_join_dy_m = 0.000 m`**), with conditioned sector DEM matching `9.12..16.80 m` across the unified `2.80 km` sector (`0` DEM pokes).
- **WGS84 Scouting Coordinate Translation:** Rigidly translate all `202` real Overture/OSM footprints, `126` OSM side roads, and `150` surface proposals using exact `vertical_profile_lock.connector_in_geo_offset_xz` anchored to `n_ml_6200` (`[4488.34, -3877.91]`) so every Belt 1-2 building and curve matches real-world geometry 1:1.

---

## 5. Political & Commercial IP Neutrality & Live POI Audit (`ADR-0008 Rev 6.1` — `0` Flags, `0` Real Brands)

- **ZERO Political / Government / Military / Religious Elements or Flags:** Zero flags, zero political banners, zero government emblems, zero roadside shrine boxes (`s05` small shrine omitted).
- **ZERO Real Copyrighted Commercial Brands:** Strictly neutralize/omit all real brand signage observed in OSM & Street View (`TASCO`, `BMW`, `PEUGEOT`, `SONADEZI`, `FUSO`, `SASU`, `Hisamitsu`, `Salonpas`, `PINACO`, `Dielac`, `Vinacafé`, `Điện Quang`, `Kobelco`, `Syngenta`, `Nippon Paint`, `BlueScope`, `Maersk`, `Mabuchi`, `Cargill`, `Hyundai`, `Nhất Tín`).
- **100% Original Neutral Vietnamese Naming:**
  - `Ngã Tư Bồn Nước` / `Thủy Đài KCN Biên Hòa`
  - `Showroom Ô Tô Biên Hòa` / `Khu Công Nghiệp Biên Hòa 1 & 2` / `Phố Thương Mại An Bình`
  - Authentic QCVN 41:2019 signage (`NGÃ TƯ BỒN NƯỚC`, `QL.1A - TAM HIỆP - TRẢNG BOM - ĐÀ LẠT`, `ĐƯỜNG HÀN THUYÊN`, `ĐƯỜNG 17A`, `70 KM/H`, `60 KM/H`, `40 KM/H`).
- **LIVE POI Verification:** Street View confirms **ZERO** fuel stations, repair garages, or rest stops along `s = 6,200..8,000 m` (matching Founder's Branch 4 lock: 100% authentic field presence; relocate temporary `TurnaroundZone` to `s = 8,000 m`, awaiting real fuel station at `s ~ 8.68 km` near Tam Hiệp in Km 03).

---

## 6. Rev 6.1 PBR Trim-Sheets (`+2` `512x512` ETC2) & `+8` Targeted Blender 5.3 GLBs (`~80%` Core Reuse)

- **Core Library Reuse (~80%):** Reuse existing `161` GLBs + `57` PBRs (incl. `vn_detail_micro_normal.png`, `vn_verge_grass_atlas_rgba.png`, `grass_vn_toe3_verge_tuft_a/b`, `shrub_vn_toe3_verge_weed_c`, `tree_vn_toe3_{spherical_canopy,frangipani_verge,ashoka_columnar}`, `kit_toe3_*`, `prop_vn_traffic_light`, `prop_vn_guardrail_wbeam`, `prop_vn_hv_lattice_pylon`, `0 B` `tint_rgb`).
- **`+2` Regional `512x512` ETC2 Trim-Sheets (`+0.34 MB` VRAM -> `29.59 <= 30.00 MB`, Nano Banana -> `_staging/world_vn_pbr_src/` -> `assets/world_vn/textures/`):**
  1. `vn_bonnuoc_architectural_trim_albedo.jpg` (`512x512`, `compress/mode=2, high_quality=false`) — Weathered white-blue concrete water-tower bands, navy-slate metallic showroom cladding, silver-white ribbed fascia, red-white painted curbstone, and neutral commercial facade panels (0 brands!).
  2. `vn_bonnuoc_qcvn_signs_albedo.jpg` (`512x512`, `compress/mode=2, high_quality=false`) — Crisp QCVN 41:2019 green/blue highway overhead direction panels & neutral `KHU CÔNG NGHIỆP BIÊN HÒA 2` corner gateway plate (0 brands, 0 political!).
- **`+8` New Blender 5.3 GLBs (`stage >= 8`, 100% Rev 6.1 Baked Vertex AO & Dirt `COLOR_0`, 1-seg Bevel + Weighted Normals, 3D Recessed Windows `12-18 cm` + un-tinted reflective sky glass `roughness = 0.09`, Spherical Normals foliage + `meshes/generate_lods=false`):**
  1. `assets/world_vn/heroes/hero_bon_nuoc_water_tower.glb` — Iconic SW white-and-blue fluted-pedestal Thủy Đài water tower.
  2. `assets/world_vn/heroes/hero_bon_nuoc_reservoir_drum.glb` — Iconic SW cylindrical ground-level concrete water reservoir drum (`Bồn Nước`) w/ roof cupola tank (0 ads!).
  3. `assets/world_vn/heroes/hero_kcn_bh2_mushroom_tower.glb` — SE KCN Biên Hòa 2 slender white Mushroom Water Tower (`s = 7,250-7,500 m`).
  4. `assets/world_vn/heroes/hero_bon_nuoc_showroom_se.glb` — SE corner modern curved-wing-roof automotive showroom (`Showroom Ô Tô Biên Hòa`, deep 3D recessed glass bays, 0 brands!).
  5. `assets/world_vn/heroes/hero_bon_nuoc_ne_park_gateway.glb` — NE corner KCN Biên Hòa 2 twin-pillar park gateway monument + glass security booth & brick bus shelter.
  6. `assets/world_vn/buildings/kit_toe3_bon_nuoc_shophouse_3f.glb` — NW Ngã Tư Bồn Nước / An Bình 3F commercial corner shophouse (3D recessed balcony windows + reflective glass + Baked AO + `COLOR_0` tintable).
  7. `assets/world_vn/props/prop_vn_gantry_bon_nuoc_qcvn.glb` — QCVN 41:2019 Ngã Tư Bồn Nước / Tam Hiệp / Đà Lạt overhead steel direction gantry & CCTV mast.
  8. `assets/world_vn/foliage/shrub_vn_toe3_conical_topiary.glb` — NE/SE corner manicured conical topiary shrub (`100%` Spherical Normals on shared `vn_foliage_atlas_rgba.png`, tight octagonal cards, `meshes/generate_lods=false`, Baked AO concrete planter base).
