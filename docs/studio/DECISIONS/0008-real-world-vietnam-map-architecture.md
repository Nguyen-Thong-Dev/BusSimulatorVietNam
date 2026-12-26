# ADR-0008: Real-World Vietnam Map Architecture, 5-Layer Mobile Landscape & Modular Segment-by-Segment SOP (`v0.2.0` - `v0.2.xx`)

- **Date:** 2026-12-25
- **Status:** Accepted (Founder-Locked)
- **Supersedes / Extends:** Extends `ADR-0001`, `ADR-0002`, `ADR-0004`, `ADR-0005`, `ADR-0006`, `ADR-0007`; reprioritizes `v0.2.0`..`v0.2.8` to Real-World Vietnam Map & Environment (deferring Vietnamese Mixed Traffic AI & Full Passenger/VND Economy to `v0.3.0+`)

---

## Context
Through `v0.1.27`, the core heavy coach (`vn_bluesky_45`, `12.18 m`, `12.8-17.2 t`), ECAS/air-brake/retarder physics, 1P/3P cockpit realism, 32-stream real-sample audio, AgX Forward Mobile graphics, and mobile HUD/UX are stable and QA-verified (`47.33 MB` `.ipa`, `31.45 MB` `assets/`, `GREEN < 100 MB`).
The current proving ground (`rt00_test_corridor`, `4.54 km`) uses a single closed-loop 1D spline with 16 visibility-toggled sub-chunks inside one `.scn` file. That design cannot scale to authentic multi-tens-of-kilometers Vietnamese intercity routes with real road curvature, real DEM mountain slopes, branching city streets, off-highway terminals, gas stations, rest stops, rivers, and bridges within mobile RAM/VRAM (`<= 210 MB`) and Draw Call (`< 350`) ceilings.

---

## Decision (9 Founder-Locked Architectural Pillars)

### 1. Roadmap Pivot & Flagship Real-World Corridor (`rt01_saigon_dalat`)
- Pause the `v0.1.x` track (patch only if regressions arise).
- Dedicate **`v0.2.0` through `v0.2.8`** exclusively to the **Real-World Vietnam Map Engine v2** and modular segment-by-segment construction of **`rt01_saigon_dalat`**:
  - **Origin:** `Ben xe Mien Dong Moi` (TP. Thu Duc, Ho Chi Minh City) -> `Xa Lo Ha Noi` (QL1A) -> `Cau Song Dong Nai` -> `Cao toc TP.HCM - Long Thanh - Dau Giay` (CT01) -> `QL20` -> `Deo Bao Loc` -> `Deo Prenn` -> `Ben xe Lien Tinh Da Lat`.
- Retain `rt00_test_corridor` intact as the fast vehicle-testing proving ground.
- Defer Vietnamese Mixed Traffic AI (`world/traffic/`) and full passenger boarding / VND ticket economy (`world/economy/`) to **`v0.3.0+`**, while embedding clean lane-graph and POI-trigger metadata into every `v0.2.x` sector from day one.

### 2. Mobile-Tuned Variable Map Scale (`~25 - 35 km` In-Game, `9` Modular Sectors)
- Apply **Hybrid Variable Scale** (ETS2 / *Truckers of Europe 3* proven pattern):
  - **1:1 True Metric Scale:** Bus terminals, city streets, bridges, gas stations, rest stops, BOT toll plazas, and clearance envelopes (`>= 4.5 m` overhead clearance for `3.58 m` coaches, sweeping turning radii for `12.2 m` wheelbase).
  - **1:1 to 1:2 True DEM/OSM Curvature & Slope:** Signature mountain passes (`Deo Bao Loc`, `Deo Prenn`) preserve real GPS switchback radii and real DEM grades (`7-10%`).
  - **Smooth Corridor Compression:** Repetitive inter-town straightaways compress smoothly so the full `~300 km` real corridor plays as **`~32.8 km`** (`~25-35` real driving minutes) split into **9 modular sectors (`2.5 - 4.5 km` each)**.

### 3. Hybrid Road Graph Topology (`world/map/`)
- Upgrade `RoadBuilder` / `WorldStreamer` from single-loop 1D splines to a **Hybrid Road Graph** (`nodes`, `edges`, multi-profile cross-sections, `T/Y`/roundabout junctions, highway slip-lanes, multi-lane BOT plazas, off-highway terminal/fuel/rest-stop aprons, and 1-2 drivable iconic city boulevards per major hub).
- Unplayable side streets are cleanly closed with authentic Vietnamese road barriers/signage (zero abrupt invisible walls).
- Every drivable edge stores directional lane centerlines, speed limits (`QCVN 41:2019`), and junction connectors ready for `v0.3.0` Traffic AI.

### 4. Real Geospatial Data & Autonomous Survey Pipeline (`tools/map_pipeline/`)
- **Mandatory Real Data Sources:**
  - **OpenStreetMap (Overpass API):** Real GPS road centerlines, lane counts, bridge footprints, river/lake polygons, buildings, junctions, and POI locations.
  - **Real Elevation DEM (Copernicus GLO-30 / AWS Mapzen Terrarium 30m DEM tiles):** Real longitudinal road altitude (`Y` meters, `%` slope) and real 3D surrounding terrain/mountain topography.
- **Autonomous Visual Scouting:** Studio independently fetches OSM + DEM + public real-world references (Mapillary, Wikimedia Commons, open geographic photography) to author a **Segment Blueprint** for Founder Gate 1 review; only requests supplementary Street View screenshots from the Founder when a specific hero corner lacks public reference imagery.

### 5. Five-Layer Mobile Landscape Architecture (`< 350` DC, `<= 210 MB` VRAM, `60 FPS`)
1. **Road Surface, Curbs, Sidewalks & Junctions (`10-18` DC):** Multi-profile baked meshes with 1:1 `ConcavePolygonShape3D` collision, `vn_road_asphalt.gdshader` anti-tiling & wet puddles, QCVN lane markings.
2. **Two-Tier DEM Terrain & Mountains (`6-12` DC):**
   - *Near Terrain (`0 - 250 m`):* Real DEM sculpted to seamlessly stitch `0.000 mm` to road shoulders, cut-bank rock cliffs, and valleys with upgraded 4-layer GPU splat shader (`laterite / tropical grass / granite cliff / gravel-concrete`).
   - *Far Mountains (`250 m - 6 km`):* Decimated low-poly **DEM Vista Meshes** with baked biome shading blended into distance `Fog`.
3. **Rivers, Lakes & Modular Bridges (`4-10` DC):**
   - *Water:* OSM river/lake polygon mesh with lightweight Forward Mobile `vn_river_water.gdshader` (dual scrolling normal ripples, Fresnel sky reflection, vertex-color alluvial silt / highland turquoise + shoreline foam; strictly **0 reflection SubViewports**).
   - *Bridges:* Blender 5.3 modular concrete box/I-girder spans, piers, VN steel railings, and bridge expansion joints coupled to ECAS micro-profile bump timing.
4. **VN Buildings & Hero POIs (`20-45` DC):**
   - *Towns & Shophouses:* Modular Vietnamese architecture kit (`nha ong` 2-4 floors, suburban houses, Da Lat tiled roofs & greenhouses, power poles, sidewalks) sharing **1-2 square PoT VRAM-compressed PBR Texture Atlases** (`ETC2/ASTC`), statically batched / `MultiMesh` with 2-level LOD (`< 160 m` detailed 3D -> `160-420 m` simplified facade box).
   - *Hero POIs:* Bespoke Blender 5.3 assets per segment (`Ben xe Mien Dong Moi`, VN Gas Stations, Rest Stops, BOT Plazas, `Cau Dong Nai`, `Cau La Nga`, `Da Ba Chong`, `Mieu Ba Co`, `Cong chao Da Lat`, `Ben xe Da Lat`).
   - *Commercial IP Compliance (`ADR-0006`):* 100% real Vietnamese place names & QCVN 41:2019 highway guide signs; 100% original Vietnamese commercial names on gas stations, shops, and rest stops (zero unlicensed real trademarks).
5. **Three-Biome Foliage & Night Infrastructure (`15-35` DC):**
   - Lowlands (coconut palm, urban shade trees, banana, roadside scrub) -> Midlands/Pass (acacia, hillside jungle, cashew/coffee/tea terraces) -> Highlands (Da Lat 3-needle pine, wild sunflower/hydrangea).
   - Strictly `alphaMode = "MASK"` (`doubleSided = true`, zero `BLEND`) instanced via Sector `MultiMesh` with 2-level LOD (3D canopy -> cross-card billboard), plus pooled street lamps (`<= 6` active shadowless `OmniLight3D` around player) and retro-reflective night QCVN signs.

### 6. True Async 3-Sector Streaming, Origin Precision & Base/DLC Packaging
- **`WorldStreamer v2`:** Each segment (`seg_01`..`seg_09`) bakes to an independent `.scn` sector under `assets/routes_baked/rt01_saigon_dalat/`. At runtime, `ResourceLoader.load_threaded_request` streams at most **3 adjacent sectors** (`prev + current + next`) in memory and frees distant sectors cleanly (`0.00 MB` VRAM drift, `0` leaks).
- **Floating-Origin / Precision Safety:** Implement chunk-local origin anchoring / world-rebase guard when route extents exceed `8 km` from origin to prevent 32-bit float jitter in physics and shaders on mobile GPUs.
- **Base-First While GREEN, 1-Click `.pck` Ready:** Keep `assets/world_vn/` + `rt00` + active `rt01` sectors directly inside the Base build while Base `.ipa`/`.apk` stays **GREEN (`< 100 MB`)** for instant SideStore/APK playtesting. Keep all `rt01` sector data and assets strictly segregated so offloading `rt01` into Asset-Only `pack_rt01_dalat.pck` at **AMBER/RED (`100-125 MB`)** or release requires zero GDScript changes.

### 7. Lightweight Field POI Interactivity (`world/interact/`)
- Built incrementally per segment (prior to full `v0.3.0` Traffic AI & Economy):
  - **Gas Station (`FuelPadTrigger`):** Park inside pump bay -> direct in-world **Refuel Diesel** action synced to `ProfileState.bus_states[bus_id].fuel_ratio` + pump audio.
  - **Rest Stop / Terminal (`RestBayTrigger`):** Park cleanly in bay -> check-in confirmation + optional **Rest / Advance Time of Day** & quick service.
  - **BOT Toll Gate (`BotLaneTrigger`, from `seg_02`):** Slow approach -> automated ETC barrier lift + audible beep.
  - **Active Segment Frontier (`TurnaroundZone`):** Realistic roadwork barrier + wide coach turnaround loop at the end of the latest shipped segment so drivers never hit void edges.

### 8. Golden Rules & 5-Step Segment-by-Segment SOP (2 Founder Gates)
Every version (`v0.2.0` -> `v0.2.8`) builds and finishes **one complete segment to 100% shippable quality** before opening the next:
1. **Step 1 — Real Geo Survey & Segment Blueprint:** Run `tools/map_pipeline/fetch_real_geo.py` (OSM + DEM) + public visual survey -> deliver `docs/studio/blueprints/seg_XX_*_blueprint.md` + top-down/elevation charts -> **[FOUNDER GATE 1: Blueprint Approval]**.
2. **Step 2 — Blender Asset Pack (`art-blender-lead`):** Craft segment-specific Hero POIs & biome/kit additions under single Blender MCP lock (`verify_bus_asset` / prop geometry & square PoT VRAM checks).
3. **Step 3 — Sector Assembly & Bake:** Generate road graph, `0.000 mm` stitched DEM terrain + far vista, rivers/bridges, batched buildings/props/night lamps, and POI triggers -> bake standalone `seg_XX.scn` + verify `0.000 mm` boundary stitch to `seg_(XX-1)`.
4. **Step 4 — 3-Pillar Read-Only QA (Live Forward Mobile Vulkan):** Real no-cheat drive of `17.2 t` `vn_bluesky_45` across **Day, Sunset, Night, and Wet Rain** (`< 350` DC, `<= 210 MB` VRAM, `0` leaks, `0` chassis/roof/curb snags, `ADR-0004` luminance verified via `read_file`).
5. **Step 5 — Visual Showcase & Sign-Off:** Present Day/Sunset/Night/Wet Live Vulkan screenshots -> **[FOUNDER GATE 2: Segment Sign-Off (`DONE`)]** before starting `seg_(XX+1)`.

---

## Segment Roadmap (`v0.2.0` - `v0.2.8`, `~32.8 km` Total)
- **`v0.2.0` (`seg_01`, `4.55 km` 1:1 — Gold Living City Vertical Slice):** Map Engine v2 + Satellite/OSM/DEM Pipeline + 3-Ring Living City Architecture (`CityBlockMesher` + Wall-to-Wall VN Frontages + Metro Line 1 Viaduct & Ga Suoi Tien + Pedestrian Overpasses + ICD Tan Van Containers + Skyline Towers + Riverside Treeline Curtains) for `Ben xe Mien Dong Moi` (TP. Thu Duc) -> `Xa Lo Ha Noi` & `VN-Oil Binh An` -> `Nga Ba & ICD Tan Van` -> `Cau Song Dong Nai` (`453 m`) -> `Bo Dong / KCN Bien Hoa 1`.
- **`v0.2.1` (`seg_02`, `~3.8 km`):** `Cao toc Long Thanh - Dau Giay` -> Multi-Lane BOT Toll -> `Dau Giay` Interchange & Rest Stop.
- **`v0.2.2` (`seg_03`, `~3.8 km`):** `QL20` Towns -> `Cau La Nga` -> `Da Ba Chong` (`Dinh Quan`).
- **`v0.2.3` (`seg_04`, `~3.5 km`):** `Tan Phu` -> `Madagui` -> `Deo Chuoi` -> Foot of `Deo Bao Loc` Rest Stop & Fuel.
- **`v0.2.4` (`seg_05`, `~4.5 km`, 1:1/1:2):** **`Deo Bao Loc`** (true DEM `7-10%` grades, real hairpins, rock cut-banks, deep valleys, `Mieu Ba Co` / `Tuong Duc Me`, mountain vista & highland mist).
- **`v0.2.5` (`seg_06`, `~3.5 km`):** `TP. Bao Loc` -> Tea Hills / Lake -> Highland Rest Stop.
- **`v0.2.6` (`seg_07`, `~4.0 km`):** `QL20 Di Linh` -> `Duc Trong` -> `Lien Khuong` Expressway.
- **`v0.2.7` (`seg_08`, `~3.5 km`, 1:1/1:2):** **`Deo Prenn`** (4-lane pine forest curves, viaducts, `Thac Prenn` / Da Lat Welcome Gate).
- **`v0.2.8` (`seg_09`, `~3.0 km`):** `TP. Da Lat` (`Duong 3/4`, pine hills, greenhouses, tiled villas) -> `Ben xe Lien Tinh Da Lat`.

---

## Revision 2 Addendum (2026-12-26 — Founder-Locked True Living City 3-Ring & Satellite Scouting Standard)

Following Founder visual review of the initial `v0.2.0` single-row corridor build, **7 mandatory Living City & Geo-Scouting upgrades** are locked for `v0.2.0` (`seg_01` Gold Standard Vertical Slice) and every subsequent segment (`seg_02..seg_09`):

1. **Gold Vertical Slice First:** Perfect `seg_01` into a genuinely living Vietnamese city on par with *Truckers of Europe 3* / *Bus Simulator Indonesia* before authoring `seg_02..seg_09`.
2. **Authentic Urban Road Grid & Deep Branching Streets (`80 - 150 m`):** Every urban segment integrates real OSM parallel service roads, overpasses, intersections (traffic-light gantries + zebra crosswalks), `2-3` drivable local loops (terminal/fuel/interchange), and real intersecting cross-streets extending `80 - 150 m` lined with buildings on both flanks before closing naturally with barriers/signage at sightline depth.
3. **3-Source Real-World Scouting (`_staging/` Only — Zero IP Violation `ADR-0006`):**
   - **High-Res Satellite Imagery** (e.g., Esri World Imagery tiles cached strictly in gitignored `_staging/geo/satellite/` — NEVER distributed inside `assets/`) for visual Blueprint #XX-Pro scouting boards and automated canopy/rooftop-density verification.
   - **Full OSM Urban Vector Extraction:** `building=*` footprints + heights, `landuse=*` zones, `natural=wood|scrub|water`, side-streets, pedestrian overpasses, traffic signals, bus stops, and transit rail (`railway=*`, e.g. Metro Line 1).
   - **Public Street-Level Reference Scouting** (OpenStreetView / Mapillary / public architectural documentation).
4. **3-Ring Urban Depth Architecture (`< 350` DC, `<= 280k` 1P Prims, `<= 210 MB` VRAM, Base GREEN `< 100 MB`):**
   - **Ring 1 (`0 - 30 m` — Wall-to-Wall Street Frontage):** Continuous merged shophouse rows (`4-6` contiguous units, zero bare dirt gaps), factory walls/gates, paved sidewalks, planted flower medians + twin high-mast streetlamps, bus shelters, pedestrian overpasses, overhead billboards, and static parked coaches/cars/motorbikes.
   - **Ring 2 (`30 - 160 m` — Baked OSM Urban/Industrial Depth via `CityBlockMesher.gd`):** Hundreds of real OSM `building=*` footprints extruded into chunk-merged low-poly city blocks, industrial factories, and ICD container stacks (`1` DC/chunk sharing `1` urban PBR atlas, `SHADOW_CASTING_SETTING_OFF` at mid/far distance) sitting on **urban concrete/paved landuse ground** (never bare khaki dirt inside cities).
   - **Ring 3 (`160 - 1,400 m` — Skyline & Treeline Horizon Framing):** Low-poly high-rise apartment clusters (lit emissive windows at night) + continuous `alphaMode=MASK` **Treeline Curtain** strips along riverbanks and corridor flanks so the driver never sees a bare flat horizon.
5. **Authentic `seg_01` Signature Vietnamese Urban Landmarks:** Metro Line 1 elevated concrete viaduct & Ga Suoi Tien opposite `Ben xe Mien Dong Moi`, curved-arch pedestrian overpass over `Xa Lo Ha Noi`, contiguous shophouse blocks + OSM urban/KCN Bien Hoa 1 depth, Thu Duc / Di An / Bien Hoa high-rise skyline, ICD Tan Van container depot, full sidewalk/intersection street life, and lush Dong Nai riverside palm/treeline walls.
6. **ToE3/ETS2 Vietnamese Atmosphere & Color Grading:** Automatic concrete/paved urban ground splatting inside `residential/commercial/industrial` OSM landuse zones, lush tropical green grass on rural/riverside margins (closing `BUG-V020-R2-P2-02`), natural deep alluvial green-brown Dong Nai river water (closing `BUG-V020-R2-P2-01`), and subtle atmospheric depth haze (`400 - 1,400 m`).
7. **Mandatory Before/After Gate 2 Proof:** `v0.2.0` moves to `DONE` only after passing Blueprint #01-Pro (Gate 1B), full 3-Pillar Read-Only QA (`0` P0/P1, `< 350` DC, `<= 280k` Prims, `<= 210 MB` VRAM, `0` leaks), and Founder Gate 2 Visual Comparison sign-off.

---

## Revision 3 Amendment (2026-12-26 — Hyper-Real Street-View Living City & Connected Urban Network)

Per Founder Gate 2 feedback on `v0.2.0`, every future Vietnam map sector (`seg_01` Rev 3 merged into `v0.2.0` and `seg_02+`) MUST meet **`>= 70%` real-world visual fidelity** by fusing **Street-View / street-level real photography + Esri Satellite imagery + full OSM vectors + 30m DEM**:

1. **Real Street-Level Visual Reference Synthesis:** Scout real photographs of each sector's signature landmarks, facades, gates, fences, street widths, sidewalk life, and overhead wiring into gitignored `_staging/geo/streetview/` (`0 B` in `assets/`).
2. **Real Animated Countdown Traffic Lights (`shaders/vn_traffic_countdown.gdshader`):** Zero-SubViewport Forward Mobile shader driving authentic VN `GREEN 25s -> YELLOW 3s -> RED 22s` signal lenses + live glowing 2-digit 7-segment LED countdown timers (`25..01`) with per-intersection phase offsets (`INSTANCE_CUSTOM.r`).
3. **Open-Median Intersections & Detailed Road Surface (`SectorBuilder.gd` + `StreetDetailMesher.gd`):** Concrete Jersey medians MUST break cleanly (`+-10.0 m`, tapered yellow-black QCVN end-caps, zero collision block) at every crosswalk and signalized/branch intersection; pair with full-width zebra bars, stop lines, directional lane arrows, yellow hatched box junctions, storm drain grates, and widened `3.2 m` urban sidewalks.
4. **Connected Interlinked Side-Road Loops + Roadside Bus Repair Garage (`world/interact/RepairBayTrigger.gd`):** Replace isolated dead-end stubs with drivable interlinked collector street loops that reconnect back to the mainline (`Xa Lo Ha Noi`), hosting a bespoke drive-through heavy coach repair garage (`hero_vn_repair_garage.glb`, `RepairBayTrigger` restoring `100%` bus integrity in-world).
5. **Authentic Terminal Compounds & Continuous VN Overhead Power/Telecom Wires:** Upgrade `Ben xe Mien Dong Moi` to match real street-level white-glass airport architecture + covered passenger boarding bays + steel entry/exit portal gate (`hero_bxmd_gate.glb`) + full perimeter fence (`bxmd_fence`) + landscaped tree islands; string continuous sagging pole-to-pole medium-voltage power lines & thick black telecom cable bundles (`overhead_wires`) along the entire urban corridor.
6. **High Architectural Diversity & Layered Logical Streetside:** Expand the Shared-Atlas VN Kit to `30` GLBs + `19` Square PoT textures (`<= 10.50 MB` VRAM, `<= 5.50 MB` disk) adding `kit_vn_shophouse_row_c`, `kit_vn_corner_building`, `kit_vn_factory_compound`, `kit_vn_apartment_midrise`, `prop_vn_sidewalk_life`, rooftop stainless water tanks, per-instance MultiMesh facade tinting, and perimeter compound walls so buildings never sit bare against the asphalt.
