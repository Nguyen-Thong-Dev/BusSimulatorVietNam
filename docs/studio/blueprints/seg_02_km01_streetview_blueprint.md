# Stage A Street-View & Fishbone Reconnaissance Blueprint — `seg_02_bienhoa_daugay` Km 01 (`s = 5,200 m - 6,200 m`: QL.1A Hành Lang KCN Biên Hòa 1 & 2, Đường 3A, Đường 2A & Đường Số 1/9)

> **Standard:** `ADR-0008 Rev 6.0` (Full OSM `±180 m` Side-Roads + Overture/OSM Footprints + Esri `z18`/`z19` Metric Orthophoto + Fishbone Multi-Axis Street View + Vertical Profile Lock + TOE3 70–80% Kit Reuse + 100% Political & Commercial IP Neutrality)
> **Continuation Seam (`connector_in` from `seg_01_tphcm_bxmd`):** `node_id: "n_ml_5200"`, `edge_id: "ml_ql1a_kcn_bienhoa"`, `s_m = 5,200.0 m`, `pos = [3762.94, 9.20, -3189.51]`, `tangent = [0.7254, 0.0, -0.6884]`, `yaw_rad = -0.8116` (`-46.5 deg` NE), `express_6lane` (`22.6 m`).
> **Target Endpoint (`seg_02` Km 01 Closure `connector_out`):** `node_id: "n_ml_6200"`, `s_m = 6,200.0 m`, `pos = [4488.34, 12.60, -3877.91]`, `yaw_rad = -0.8116` (`-46.5 deg` NE along straight QL.1A toward `Ngã Tư Bồn Nước` / `seg_02` Km 02), `express_6lane` (`22.6 m`), paired with a temporary `km01_turnaround_loop` (`min_R >= 22.0 m`) + end-of-sector barriers at `s = 6,204.5 m`.
> **Multi-Sector Architecture:** First live second sector (`seg_02_bienhoa_daugay.scn`) streamed dynamically alongside `seg_01_tphcm_bxmd.scn` (`0.00 -> 6.20 km` total) via `SectorStreamer`. Removes the 5 end-of-road barriers at `s = 5,204.5 m` in `seg_01` and adds selectable spawn zone `kcn_bien_hoa_seg02` (`KCN Biên Hòa 1 & 2 (Chặng 2)`).

---

## 1. Real-World Geospatial & Fishbone Survey Sources Verified (Strictly `_staging/geo/` — `0 B` in `assets/`)

- **Fishbone Street View Archive:** `_staging/geo/streetview_seg_02_km01/` — **`76` crisp daytime Aug–Sep 2024 Mapillary `360°` panoramas (`1024x576 >= 800x500 px`)** across **`19` stops** (`10` QL.1A mainline stops `s01..s10` + **`9` Fishbone side-road stops across ALL 3 Belt-2 axes** `fb1_1..fb1_3`, `fb2_1..fb2_3`, `fb3_1..fb3_3`):
  - Mainline QL.1A: `10` stops (`40` orthogonal captures: `>= 10` Forward NE, `>= 10` Left NW, `>= 10` Right SE, `>= 10` Opposite SW).
  - Fishbone Side-Road Captures: **`36` side-road & Belt-2 captures** (`12` on Axis 1 `Đường 3A` SE `+78..+163 m`, `12` on Axis 2 `Đường 2A` SE `+48..+52 m`, `12` on Axis 3 `Đường số 1 & Đường số 9` NW `-66..-158 m`).
- **Esri Satellite `z18` + Targeted `z19` + Metric Orthophoto:**
  - `_staging/geo/satellite/seg_02_km01_esri_z18.jpg` (`2041x2055`, `0.586 m/px`, `81/81` tiles covering `10.9055..10.9200, 106.8485..106.8630`).
  - `_staging/geo/satellite/metric_seg_02_km01.png` (`2200x2403`, `0.549 m/px`, `50 m` station ticks, `±20/40/95/150 m` corridor bands, `68` OSM side roads, `103` footprints).
  - `_staging/geo/satellite/surface_seg_02_km01.png` & `_staging/geo/seg_02_km01_surface_proposals.json` (`75` `paved_lots`: `29` concrete, `17` brick, `29` asphalt; `86` `terrain_zones`: `46` orchard, `28` red_soil, `11` grass, `1` water).
  - Targeted `z19` close-ups (`887x887`, `0.293 m/px`): `seg_02_km01_esri_z19_roundabout_11.jpg`, `seg_02_km01_esri_z19_junc_s5323.jpg`, `seg_02_km01_esri_z19_junc_s5626.jpg`.
- **Full OSM + Overture Footprints + AWS Terrarium 30m DEM:**
  - `_staging/geo/seg_02_bienhoa_daugay_km01_real_geo.json` (`schema_version = 2`, traced `1,033.7 m` from `(10.908552, 106.851515)` to `(10.915156, 106.858163)`, `0` bridge overlap with `Cầu vượt Ngã tư Vũng Tàu`, `68` full side-roads within `±180 m`, `103` Belt 1/2 real footprints [`33` OSM + `70` Overture (`54` Google + `15` MS + `1` OSM)], `max_join_dy_m = 0.000 m`).

---

## 2. Exact 10-Stop QL.1A Mainline Street View Field Survey (`Stop 01 – Stop 10`)

| Stop | Station (`s_m`) | Real GPS (`lat, lon`) | Left Flank (NW — KCN Biên Hòa 1) | Right Flank (SE — KCN Biên Hòa 2) | Roadway, Median & Verge Details |
| :---: | :---: | :---: | :--- | :--- | :--- |
| **Stop 01** | `5,250 m` | `10.908875, 106.851834` | Wide green tropical grass verge (`35-50 m`), overhead utility power lines, set-back KCN BH1 plant roofs behind treeline | KCN Biên Hòa 2 `Đường 3A` gateway boulevard branching SE, landscaped shrub island, mid-rise glass commercial block behind trees | Wide divided asphalt QL.1A (`22.6 m`), red-and-white diagonal Jersey median + dark steel anti-glare mesh fence, curved single-arm lamps |
| **Stop 02** | `5,350 m` | `10.909517, 106.852474` | Terracotta-tiled KCN BH1 office hall set back behind `Đường số 1`, mature broad-crown shade trees, red-brown laterite verge strip | Parallel frontage road `Đường 2A` (`+48 m` SE) separated by `25 m` lush grass/tree buffer, corporate fence & sports court campus | Dashed white lane markings, solid edge line, `70 km/h` QCVN speed limit sign, wide paved/gravel shoulder |
| **Stop 03** | `5,450 m` | `10.910157, 106.853115` | Cleared reddish-brown laterite KCN BH1 redevelopment verge + weathered industrial warehouses behind `Đường số 1` | Green manicured lawn strip, royal palms, low-branching frangipani trees shielding white industrial complex along `Đường 2A` | Continuous diagonal red-white Jersey median w/ steel pipe fence, galvanized street light poles on outer verges |
| **Stop 04** | `5,550 m` | `10.910795, 106.853759` | Raised grassy earth berm (`1.5-2.0 m` mound), tall tropical grass, overhead multi-wire power lines, KCN BH1 halls behind | Iconic **massive white solar-roof industrial mega-factory + cluster of white cylindrical storage silos** rising behind `Đường 2A` | Straight NE QL.1A corridor, flat visual grade, rich emerald verge grass contrasting warm laterite shoulder edge |
| **Stop 05** | `5,650 m` | `10.911433, 106.854403` | Laterite gravel shoulder edge, lush green grass buffer, white industrial tanks/silos & factory bays across `Đường số 1` | Continuation of solar-roof mega-factory & silos, white-and-blue masonry factory perimeter wall + security gatehouse along `Đường 2A` | Clean 6-lane divided arterial, overhead utility line crossing verge, ZERO roadside gas stations or retail kiosks |
| **Stop 06** | `5,750 m` | `10.912071, 106.855047` | Dense dark-green broad-crown trees & tall grass separating QL.1A from `Đường số 1` (`-64 m` NW) | Dense row of low-branching frangipani/plumeria shade trees along grassy verge, pitched-roof KCN BH2 logistics warehouses behind `Đường 2A` | Gently graded flat plain, weathered asphalt outer shoulder with scattered laterite soil |
| **Stop 07** | `5,850 m` | `10.912709, 106.855691` | Mid-block KCN BH1 industrial yards, corrugated steel sheds & shade tree clusters behind `Đường số 1` | Blue-roof & silver-roof factory halls along `Đường 2A`, neat concrete factory forecourts & perimeter hedges | Straight QL.1A arterial, continuous Jersey median + anti-glare fence, tall single-arm galvanized lamps |
| **Stop 08** | `5,950 m` | `10.913347, 106.856336` | Steel-frame industrial factory halls, tall galvanized **high-voltage lattice transmission pylons** (`KCN BH1` NW), omit real billboard | Frangipani & broad-crown shade trees lining grassy buffer, neutral industrial roofs along `Đường 2A` | **Slope Check (NE):** Highway is visually FLAT/gently rising (`< 1%`), disproving raw 30m DEM `23 m` factory-roof spike! |
| **Stop 09** | `6,050 m` | `10.913985, 106.856980` | Approaching `Đường số 1 / Đường số 9` NW T-junction behind green belt, industrial silos & lattice pylons | **Galvanized W-beam highway guardrail** along outer grass verge, frangipani tree canopy, beige & silver KCN BH2 factory halls | W-beam outer guardrail runs cleanly along SE shoulder; red-white striped median continues uninterrupted |
| **Stop 10** | `6,150 m` | `10.914623, 106.857624` | Large cream/white industrial factory complex & lattice transmission pylons on NW (`KCN BH1`) | W-beam guardrail + wide manicured grass verge + low frangipani trees + corrugated factory complexes along `Đường 2A` | **Slope Check (NE/SW):** Flat straight plain continuing toward `s = 6,200 m` (`connector_out n_ml_6200` + temporary turnaround loop) |

---

## 3. Mandatory Fishbone ("Xương Cá") Multi-Axis Side-Road Survey (`9` Stops, `36` Captures, `50 – 163 m` Deep)

| Fishbone Axis | Flank & Penetration | Real GPS Stops (`pKey`) | Verified Street-View Architecture, Paving & Vegetation | Drivable Plan (`seg_02` Km 01) |
| :--- | :--- | :--- | :--- | :--- |
| **Axis 1: `Đường 3A` (KCN Biên Hòa 2 Gateway Boulevard)** | SE (`+78 m`, `+120 m`, `+163 m`) | `fb1_1` (`10.907851, 106.851817`), `fb1_2` (`10.907880, 106.852388`), `fb1_3` (`10.907909, 106.852959`) | Iconic **tubular silver-clad overhead gateway arch + angular beige stone-clad triangular pylon tower + central fluted pier w/ black-yellow striped bullnose** (`fb1_1_v3.png`); wide concrete-slab roadway w/ yellow lane lines, low planted shrub median, royal palms, red-brick sidewalk, landscaped green berm & white boundary wall (`fb1_2..3`) | **DRIVABLE ENTRY LOOP:** Branch right off QL.1A at `s = 5,235 m` RIGHT UNDER `hero_kcn_bienhoa2_arch_gate.glb` (`6.0 m` vertical clearance!), turning NE onto `Đường 2A`! |
| **Axis 2: `Đường 2A` (KCN Biên Hòa 2 Parallel Frontage)** | SE (`+48..+52 m` along full `1.0 km`) | `fb2_1` (`10.909450, 106.853043`), `fb2_2` (`10.912003, 106.855648`), `fb2_3` (`10.913973, 106.857585`) | Smooth 2-lane asphalt frontage road, **red-terracotta interlocking brick sidewalk w/ yellow tactile strip**, manicured green lawns, conical Ashoka/Polyalthia ornamental trees, **white-and-blue masonry factory perimeter walls & neutral green-roofed gatehouses** (`fb2_2_v3.png`), solar-roof mega-factory & logistics halls | **FULL 1.0 KM DRIVABLE PARALLEL LOOP (`sr_kcn_bh2_duong2a`):** Connects smoothly from `Đường 3A` gateway (`s = 5,235 m`) all the way NE along `lat = +50 m` SE and merges cleanly back onto QL.1A at `s = 6,115 m` (with intermediate U-turn/turnout access)! |
| **Axis 3: `Đường số 1` & `Đường số 9` (KCN Biên Hòa 1 Collectors)** | NW (`-66 m` & `-115..-158 m`) | `fb3_1` (`10.911074, 106.853191`), `fb3_2` (`10.914488, 106.856628`), `fb3_3` (`10.914891, 106.856411`) | Wide 2-way asphalt collector w/ faded yellow dashed centerline (`fb3_1_v0.png`), **red-and-white painted curbs**, trimmed hedges, dense broad-crown shade trees, yellow-tiled & green-tin KCN BH1 workshops/gatehouses, corrugated blue/green industrial fences, T-junction into deep tree-lined `Đường số 9` (`fb3_2..3`) | **DRIVABLE NW SERVICE COLLECTOR (`sr_kcn_bh1_duong1`) + SCENIC `Đường số 9`:** Connects off QL.1A NW frontage (`lat = -62 m` NW) with scenic T-junction branch `Đường số 9` extending `155 m` deep NW (authentic Belt-2 depth!). |

---

## 4. Vertical Profile Lock (`dy = 0.000 m` Across Mainline, Seam & All Side-Road Joins)

- **Seam Lock (`n_ml_5200`):** Locked strictly at **`y = 9.200 m`**, `pos = [3762.94, 9.20, -3189.51]`, `yaw_rad = -0.8116` (`dy = 0.000 m`, `d_yaw = 0.000 rad` against `seg_01_tphcm_bxmd.json`).
- **2-Way Street-View Slope Override of Raw 30m DEM Artifact:**
  - Raw AWS Terrarium 30m DEM showed a synthetic `23.05 m` bump (`5.53%` grade) around `s = 6,050 m` caused by SRTM radar reflection off tall `12–15 m` industrial mega-factory roofs & silos lining both flanks.
  - Direct visual inspection of `s08_v0.png`, `s09_v2.png`, and `s10_v0.png` proves QL.1A across `s = 5,200..6,200 m` is a **visually flat, gently rising industrial plain (`< 0.4%` grade)**.
  - **Locked Vertical Profile (`seg_02` Km 01):** Smooth gentle rise **`y = 9.20 m (s = 5,200 m) -> 10.40 m (s = 5,550 m) -> 11.60 m (s = 5,900 m) -> 12.60 m (s = 6,200 m)`** (`max_grade = 0.35%`, zero artificial hump, zero DEM spikes).
  - **Side-Road & Footprint Elevation Alignment:** Every branch (`Đường 3A`, `Đường 2A`, `Đường số 1`, `km01_turnaround_loop`) snaps strictly to exact mainline elevation at its join node (**`max_join_dy_m = 0.000 m`**), and the sector DEM heightfield is smoothly conditioned to match the verified plain (`9.20..12.80 m`) with subtle `+1.5 m` grassy earth berms strictly outside road edges (`s04_deg0.png`).
- **WGS84 Scouting Coordinate Translation:** `vertical_profile_lock.connector_in_geo_offset_xz = [305.402, -55.724]` rigidly translates all `103` real Overture/OSM footprints, `68` OSM side roads, and `75` curated `paved_lots` directly into `seg_01` world space so every Belt 1–2 building matches its exact real-world setback and `yaw_rad` relative to QL.1A.

---

## 5. Political & Commercial IP Neutrality Audit (`ADR-0008 Rev 6.0` — `0` Flags, `0` Real Brands)

- **ZERO Political / Government / Military / Religious Elements or Flags:** Strictly omit all company/national flagpole clusters spotted on `Đường 2A` (`fb2_2_v3.png`) and any red/political banners.
- **ZERO Real Copyrighted Commercial Brands:** Strictly neutralize/omit all real company names observed in OSM & Street View (`CADIVI`, `KEM VINGAL`, `C.P. VIETNAM`, `C.P. GROUP`, `TRAGO`, `Nippon Paint`, `Cargill`, `Syngenta`, `Fusheng`, `Kobelco`, `Tung Kuang`, `Sitto`, `Happy Cook`, `SeAH`, `Dielac`, `PINACO`, `BlueScope`, etc.).
- **100% Original Everyday Vietnamese Industrial Naming:**
  - `Khu Công Nghiệp Biên Hòa 1` / `Khu Công Nghiệp Biên Hòa 2`
  - `Nhà Máy Cơ Khí Đồng Nai` / `Nhà Máy Thực Phẩm Nam Bộ` / `Kho Vận Công Nghiệp Biên Hòa` / `Xưởng Vật Liệu Xây Dựng Đông Nam`
  - Neutral QCVN 41:2019 signage (`QL.1A - TRẢNG BOM - DẦU GIÂY - ĐÀ LẠT`, `KCN BIÊN HÒA 2 - ĐƯỜNG 3A`, `70 KM/H`, `KHU CÔNG NGHIỆP - GIẢM TỐC ĐỘ`).
- **LIVE POI Verification:** Street View confirms **ZERO** roadside gas stations, repair garages, or rest stops along `s = 5,200..6,200 m` (players already have LIVE `Trạm Xăng Đồng Nai Đông` at `s = 5,066 m` & LIVE `Trạm Dừng Nghỉ Biên Hòa` at `s = 5,126 m` immediately prior). We include a LIVE `TurnaroundZone` at the temporary `s = 6,200 m` Km 01 frontier loop (`km01_turnaround_loop`, `min_R = 22.0 m`).

---

## 6. TOE3 70–80% Reuse Plan & `+6` Targeted New Blender 5.3 GLBs (`+0` New PBR Texture Maps)

- **Core Library Reuse (~82%):** Reuse existing `152` GLBs + `56` PBR maps (incl. `kit_toe3_{facade_wall_4m,roof_tin_gable,awning_corrugated,balcony_rail}.glb`, `tree_vn_toe3_spherical_canopy.glb`, `kit_vn_kcn_*`, `prop_vn_guardrail_wbeam`, `prop_vn_street_lamp_single/double`, `prop_vn_power_pole_vn`, `prop_vn_gantry_ql1_ql51_sign`, `0 byte` MultiMesh `tint_rgb` on buildings & foliage, and `vn_detail_micro_normal.png`).
- **`+6` Laser-Targeted New Blender 5.3 TOE3 GLBs (`tools/blender/world_vn/toe3_kit_utils.py`, `+0` new texture files, Mobile-Only `.pck` stays lean & crisp):**
  1. `assets/world_vn/heroes/hero_kcn_bienhoa2_arch_gate.glb` — Iconic KCN Biên Hòa 2 `Đường 3A` curved silver-clad tubular gateway arch + beige stone triangular pylon tower + central fluted silver pier & black-yellow bullnose (`>= 6.0 m` overhead-open drive-through clearance!).
  2. `assets/world_vn/buildings/kit_toe3_kcn_factory_wall_gate.glb` — Authentic `Đường 2A` white-and-blue painted masonry factory perimeter wall + neutral green-roofed gatehouse + sliding steel gate (`COLOR_0` tintable).
  3. `assets/world_vn/buildings/kit_toe3_kcn_silo_mega_plant.glb` — Iconic SE solar-roof industrial mega-factory hall + 4 gleaming white cylindrical storage silos + steel pipe gantry (`s = 5,450..5,720 m` SE landmark).
  4. `assets/world_vn/foliage/tree_vn_toe3_frangipani_verge.glb` — Authentic multi-branching low-canopy Vietnamese frangipani verge shade tree (`100%` Spherical/Radial Normals `dot >= 0.90`, tight octagonal cards on `vn_foliage_atlas_rgba.png`, `meshes/generate_lods=false`, `COLOR_0=(1,1,1,1)` for `0 B` MultiMesh `tint_rgb`).
  5. `assets/world_vn/foliage/tree_vn_toe3_ashoka_columnar.glb` — Manicured conical Ashoka / Polyalthia ornamental factory-lawn tree (`fb2_2_v3.png`, `100%` Spherical/Radial Normals, tight octagonal cards on `vn_foliage_atlas_rgba.png`, `meshes/generate_lods=false`, `COLOR_0=(1,1,1,1)` for `0 B` MultiMesh `tint_rgb`).
  6. `assets/world_vn/props/prop_vn_hv_lattice_pylon.glb` — Tall galvanized steel high-voltage lattice transmission tower/pylon along KCN Biên Hòa 1 NW flank (`s08–s10`, clean low-poly truss, `0` new textures).
