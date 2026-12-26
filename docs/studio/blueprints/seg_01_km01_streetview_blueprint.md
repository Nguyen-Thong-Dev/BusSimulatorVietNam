# Stage 1 Master Street-View Blueprint: `seg_01_km01` (`Km 0.00` — `Km 1.05`, `v0.2.1` Clean-Slate Rebuild)

- **Authority:** `ADR-0008 Rev 4` (Founder-Locked Clean-Slate Per-Km Photorealistic Street-View Reconstruction)
- **Corridor:** `rt01_saigon_dalat` / `seg_01_tphcm_bxmd` — Stage 1 (`Km 0.00` -> `Km 1.05`: `Ben xe Mien Dong Moi` -> `Duong So 13` -> `Nut Giao Xa Lo Ha Noi & Ga Metro Ben Xe Suoi Tien` -> `Xa Lo Ha Noi (Express + Song Hanh)` -> `Cua Ngo Binh An / Di An Turnaround`)
- **Primary Field Evidence (Gitignored `_staging/geo/` — `0 B` in `assets/`):**
  - `42` real 2024–2026 Mapillary / Street-View road-level captures in `_staging/geo/streetview_km01/` (`step_21..step_112`)
  - High-res Esri z17 satellite tile mosaic (`_staging/geo/satellite/seg_01_esri_z17_z1_bxmd_metro.jpg`)
  - Full OSM urban vector dump (`_staging/geo/seg_01_osm_urban_raw.json`, `27,376` elements) + AWS Terrarium 30m DEM (`Y = 19.32 m` at BXMD Moi descending naturally to `Y = 3.03 m` at `Km 1.05`)

---

## 1. Non-Negotiable Visual & Structural Rules (`ADR-0008 Rev 4`)
1. **ZERO Retro Boxes:** `city_blocks` array is **STRICTLY EMPTY (`[]`)** — `CityBlockMesher` emits ZERO stretched 6-face procedural cubes! Every visible building is a genuine Blender 5.3 3D architectural mesh with recessed windows/balconies/awnings/roofs/AC units mapped onto **Nano Banana photorealistic PBR textures** (`Albedo + Normal + ORM + Emissive`, compressed `ETC2/ASTC/BPTC`).
2. **ZERO Pillow Cartoon Facades:** All architectural, concrete, asphalt, pink interlocking-brick sidewalk, corrugated metal, roof tile, and tropical foliage substrates are generated from photorealistic PBR imagery — Python/Pillow is restricted solely to PBR map derivation (`Normal/ORM`), alpha edge-dilation, and authentic Vietnamese QCVN/landmark lettering blended onto photorealistic metal substrates.
3. **QCVN 41:2019 Traffic Lights STRICTLY BEFORE (`TRUOC`) Intersections:** Every signalized intersection mounts its animated 7-segment LED countdown traffic-light pole (`GREEN 25s -> YELLOW 3s -> RED 22s`, `vn_traffic_countdown.gdshader`) **strictly BEFORE the approaching white stop line (`vach dung`)** on the near side (`s_signal = s_intersection - 16.0 m` for `+s` northbound approach, `s_intersection + 16.0 m` for `-s` southbound approach) — NEVER behind the intersection!
4. **Authentic Multi-Lane Highway + Parallel Frontage Roads (`Duong Song Hanh`):**
   - `Xa Lo Ha Noi` express mainline: **`22.6 m`** wide (`3 x 3.50 m = 10.50 m` NE-bound + `1.60 m` central precast concrete Jersey median topped with steel anti-glare mesh fence + `10.50 m` SW-bound).
   - **Parallel Frontage Roads (`Duong Song Hanh Trai & Phai`):** Two real drivable **`7.4 m`** (`2 x 3.5 m + edge`) asphalt carriageways running parallel to the expressway at lateral offsets **`lat = -16.6 m`** (West/Left) and **`lat = +16.6 m`** (East/Right), separated from express lanes by **`1.6 m`** weathered precast concrete Jersey barriers with yellow reflective markers (`dinh phan quang`)!
   - **Sidewalks & Shoulders:** **`3.2 m`** pink/terracotta interlocking hex-brick sidewalks (`gach con sau do hong`) through the urban/BXMD/Metro zone (`s = 0..680 m`), transitioning smoothly to weathered concrete/gravel shoulder + precast concrete gutter slabs in the `Binh An` machinery yard zone (`s = 680..1,050 m`).

---

## 2. Meter-by-Meter Real-World Zone Plan (`Km 0.00` — `Km 1.05`)

| Zone & Station | Street-View Ref Evidence | Exact Real Road Geometry | Real Left (NW) & Right (SE) Scenery (Zero Boxes!) |
| :--- | :--- | :--- | :--- |
| **Stop 1 (`Km 0.00`, BXMD Moi Plaza)** | `step_21`, `step_25`, `step_27` | Curved wide dark-asphalt boarding apron (`24 m` plaza) + brushed-concrete terminal sidewalk (`4.5 m`) + curbed green grass islands | **Hero `hero_bxmd_moi_terminal.glb`:** Pure-white composite Alu fascia, bold royal-blue 3D `"BEN XE MIEN DONG MOI"` roof lettering, 2-story mullioned reflective glass curtain wall, cantilevered dark-steel/glass drop-off canopy on square grey columns; straight-trunked leafy shade trees, Plumeria, continuous row of dark-green conical ornamental shrubs, angled herringbone bus bays w/ realistic parked coaches, **Hero `hero_bxmd_gate.glb`** exit portal + perimeter fence |
| **Stop 2 (`Km 0.12 - 0.28`, Duong So 13 Exit Blvd)** | `step_53_v1..v3`, `step_57_v1..v2` | Divided 4-lane asphalt boulevard (`15.0 m`) w/ narrow pink-brick central divider, pink hex-brick sidewalks, Y-arm double streetlamps | **NW:** BXMD landscaped grass perimeter & terminal apron. **SE:** Continuous blue corrugated campus perimeter fence + concrete utility poles w/ sagging black cable bundles + **Hero `hero_bv_ung_buou_cs2.glb`** (authentic multi-story white hospital building with recessed window grid set back inside campus) + 1–2 story local houses at junction |
| **Stop 3 (`Km 0.28 - 0.42`, Nut Giao Xa Lo Ha Noi & Cau Can Metro)** | `step_33`, `step_35_v1..v2` | Wide sweeping merge into Xa Lo Ha Noi SE frontage road directly beneath elevated Metro viaduct; **Signalized junction BEFORE stop line (`s = 345 m`)** | **Overhead:** **Hero `hero_metro_viaduct_span.glb`** (twin prestressed concrete box girders on chamfered hammerhead T-piers, steel railings, overhead catenary masts, green corrugated pier base fence). **SE Corner:** **Hero `hero_red_showroom_corner.glb`** (3-story red-framed glass showroom w/ rooftop billboard), 2–3 story tiled-roof Vietnamese houses, blue-painted tall Y-arm streetlamps |
| **Stop 4 (`Km 0.42 - 0.65`, Ga Metro Suoi Tien & Ham Chui Wall)** | `step_63_v3`, `step_67_v2`, `step_74_v1..v3`, `step_86_v1..v3` | Full `44 m` Xa Lo Ha Noi boulevard: `6`-lane express (`22.6 m`) + central Jersey w/ steel anti-glare mesh + `2`-lane SE & NW frontage roads (`7.4 m` each) + pink hex-brick sidewalks; curved-relief precast MSE retaining wall along approach | **SE (Right):** **Hero `hero_metro_suoi_tien.glb`** (authentic cobalt-blue Alu structural ribs, silver perforated-metal ventilation screens, curved white/grey steel space-frame roof truss, green corrugated plinth fence, covered pedestrian access canopy, navy-blue fluted streetlamps). **NW (Left):** Residential Dong Hoa / Binh Thang — authentic 3D Vietnamese townhouses (`kit_vn_townhouse_a/b/c`, `kit_vn_corner_cafe`, `kit_vn_tiled_villa` w/ real balconies, awnings, recessed windows, pitched terracotta/corrugated roofs) woven with lush multi-tier 3D tropical shade & palm trees |
| **Stop 5 (`Km 0.65 - 0.86`, Xa Lo Ha Noi — Nga Ba Thong Nhat -> Binh An)** | `step_94_v1..v2`, `step_99_v1..v2` | `6`-lane express + steel-mesh central median + `2`-lane frontage roads; **Overhead QCVN `80 / 60` lane-speed portal gantry (`s = 695 m`)**; **Signalized intersection (`s = 780 m`) with countdown traffic light poles strictly BEFORE stop lines (`s = 764 m` NB / `s = 796 m` SB)**, open `36 m` median break, zebra crosswalk & yellow box junction | **NW (Left):** Diverse 3D Vietnamese residential shophouses & corner cafés + alleys + dense mature tropical trees + **3D modern high-rise residential towers (`kit_vn_highrise_tower.glb`, real balconies/glass/roof crown)** set cleanly `160–280 m` in NE background. **SE (Right):** Local steel/material storefronts (`kit_vn_shop_steel_depot.glb`), concrete multi-wire utility poles + sagging power/telecom wires, mature roadside trees |
| **Stop 6 (`Km 0.86 - 1.05`, Cua Ngo Binh An / Di An — Khu Bai Co Gioi -> Stage 1 Turnaround)** | `step_112_1..4` | `6`-lane express + low precast Jersey dividers w/ yellow reflectors + `2`-lane frontage roads + gravel outer shoulders w/ concrete gutter slabs + single-arm curved galvanized highway lamps; **Clean QCVN Turnaround Loop (`s = 1,030 m`)** closing Stage 1 with 3-barrier roadworks wall | **Both Flanks (Suburban Heavy-Equipment / Light-Industrial Corridor):** **Hero/Kit `kit_vn_machinery_yard.glb`** (corrugated-metal open steel-truss workshop sheds, galvanized chain-link & pipe sliding gates, yard signboards `"BAI CO GIOI 68"` / `"VAT LIEU XAY DUNG"`, corrugated-zinc walls, static industrial excavator/machinery silhouettes), 1–2 story weathered rural houses, dense mature tropical tree canopy behind yards, concrete utility poles + overhead cables |

---

## 3. Clean-Slate Photorealistic Asset & Performance Budget (`v0.2.1` Stage 1)
- **Textures (`assets/world_vn/textures/`):** `100%` Nano Banana photorealistic PBR maps (`Albedo + Normal + ORM + Emissive`, Square PoT `512`/`1024`, `compress/mode=2` ASTC/BPTC + mipmaps) — target World VN Texture VRAM **`<= 12.0 MB`** (total Direct `1280x720` / `1560x720` VRAM **`<= 210–225 MB`**).
- **3D Kit (`assets/world_vn/`):** ~`22` bespoke high-detail Blender 5.3 GLBs (`CULL_BACK`, `Y=0.0` ground-seated, real 3D architectural depth, `alphaMode=MASK` multi-tier organic 3D trees — ZERO cross-plane cardboard cards!).
- **Mobile 60 FPS Targets:** Live Forward Mobile Vulkan `Draw Calls < 350` (target `170–260`), `1P Prims <= 280,000`, `0` self-culling on `Near/Medium/Far`, `0` ObjectDB/Resource/Orphan leaks.

---

## 4. Real GPS Survey Coordinates & Dual-Flank Coverage (`_staging/geo/streetview_km01/`)

- **DEM Source:** AWS Terrarium 30m DEM (`_staging/geo/seg_01_tphcm_bxmd_real_geo.json`, corridor `elev_min = -21.02 m`, `elev_max = 41.15 m`, Stage 1 road grade `19.32 m -> 3.03 m`)
- **Satellite Reference:** `_staging/geo/satellite/seg_01_esri_z17_z1_bxmd_metro.jpg`
- **Street View Coverage:** `42` real 2024-2026 Mapillary 360-degree captures across `19` camera stations (`Stop 1..6`, Left NW + Right SE + opposite SW/back views verified)

| Stop | Station (`s_m`) | GPS Latitude | GPS Longitude | Road Elev (`Y`) | Flanks Verified |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **Stop 1** | `0 m` | `10.87906` | `106.81339` | `19.02 m` | Left (NW) & Right (SE) + 180-deg back (`BXMD Moi Plaza`) |
| **Stop 2** | `180 m` | `10.88038` | `106.81435` | `18.79 m` | Left (NW) & Right (SE) + panR (`Duong So 13 / BV Ung Buou CS2`) |
| **Stop 3** | `345 m` | `10.88158` | `106.81524` | `15.69 m` | Left (NW) & Right (SE) (`Nut Giao XLHN / Cau Can Metro`) |
| **Stop 4** | `520 m` | `10.88285` | `106.81617` | `10.94 m` | Left (NW) & Right (SE) + skybridge (`Ga Metro Suoi Tien`) |
| **Stop 5** | `780 m` | `10.88475` | `106.81756` | `4.63 m` | Left (NW) & Right (SE) + opposite SW (`Nga Ba Thong Nhat`) |
| **Stop 6** | `980 m` | `10.88621` | `106.81863` | `3.09 m` | Left (NW) & Right (SE) + opposite SW (`Bai Co Gioi 68 / Binh An`) |
