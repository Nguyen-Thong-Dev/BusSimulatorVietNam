# Segment Blueprint #01 — `seg_01_tphcm_bxmd` (`v0.2.0`, `rt01_saigon_dalat`)

> **Governance:** `ADR-0008` (**Founder Gate 1 APPROVED** -> Wave A/B & Round 1 Remediation complete; in Round 2 3-Pillar Read-Only QA).
> **Data Provenance:** Live OpenStreetMap Overpass API (`20,210` nodes, `2,268` ways) + AWS Mapzen/Copernicus Terrarium 30m DEM (`30` zoom-14 tiles) + Public Real-World Architectural Survey.
> **Raw Metric Geo Cache (gitignored):** `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` (`266` densified mainline stations).

---

## 1. Real-World Corridor Summary (1:1 True Metric Scale)
- **Corridor:** `Ben xe Mien Dong Moi` (`501 Hoang Huu Nam, P. Long Binh, TP. Thu Duc, TP.HCM`) -> `Xa Lo Ha Noi` (`QL1A`) -> `Khu Binh An` (Roadside Fuel) -> `Nga ba Tan Van` -> `Cau Song Dong Nai` -> `Bo Dong Song Dong Nai` (Bien Hoa / Dong Nai Gateway).
- **Origin Anchor `(0, Y0, 0)`:** `10.8794 N, 106.8143 E` (`Y_0 = 19.32 m` Thu Duc upland terrace).
- **Scale:** **1:1 True Real-World Scale** (zero length compression required — exact `4,550.4 m` / `4.55 km` mainline + `~680 m` terminal/fuel/turnaround off-mainline ramps = `~5.23 km` drivable network, `~5-6` real driving minutes).
- **Real Engineering Metrics (from OSM + Conditioned 30m DEM):**
  - **Mainline Length:** `4,550.4 m` (`266` stations at `<= 22 m` step).
  - **Elevation Range:** `3.00 m` (Binh An / Tan Van lowland) to `19.32 m` (Ben xe Mien Dong Moi terrace); Bridge Deck Crown `13.60 m` over `1.80 m` Song Dong Nai water datum (`>= 9.0 m` below 2.8m girder, exceeding official `7.0 m` navigational clearance).
  - **Max Longitudinal Grade (50m baseline):** `2.91%` (smooth Thu Duc terrace descent & bridge approaches).
  - **Minimum Horizontal Curve Radius:** `42.0 m` (sweeping arterial bend at Nga ba Tan Van; zero sharp pinch for `12.18 m` coach).
  - **Signature Bridge:** `Cau Dong Nai` (`s = 3,705.7 m .. 4,158.7 m`, real OSM length **`453.0 m`**, official 6-span prestressed concrete girder, `20.0 m` deck width).

---

## 2. Hybrid Road Graph & Sub-Zone Layout (`world/map/RoadGraph.gd`)

| Chainage (`s_m`) | Sub-Zone / Landmark | Road Cross-Section Profile | Speed Limit (QCVN) | Key Features & Field Interactivity |
| :---: | :--- | :--- | :---: | :--- |
| `Off-Mainline` (`-280..0 m`) | **`Ben xe Mien Dong Moi`** (TP. Thu Duc) | `plaza_apron` + `ramp_1lane` (Herringbone coach bays, `>= 28 m` turning radius, `5.5 m` canopy clearance) | `30 km/h` | **Spawn Bay #01** + `RestBayTrigger` (check-in / time advance); modern 4-story glass-and-steel terminal hall + Metro Line 1 elevated overpass backdrop; real exit gate merging onto Xa Lo Ha Noi |
| `0 .. 1,450 m` | **Xa Lo Ha Noi (Thu Duc Descent)** | `urban_4lane` (`22 m` divided arterial: 2 inner coach/car lanes + concrete median + outer motorbike lane + `2.4 m` Terrazzo sidewalks) | `60 km/h` | Smooth `2.91%` descent from `19.3 m` -> `3.0 m`; dense VN shophouses (`nha ong` 2-4 floors), street lamps, concrete utility poles, tropical shade trees & coconuts, QCVN overhead lane gantries (`TP.HCM / BIEN HOA / DA LAT - QL1A`) |
| `1,450 .. 1,620 m` | **Tram Xang Dau Binh An (`VN-Oil Binh An`)** | `ramp_1lane` slip-in/slip-out pull-off apron (`+14 m` right offset, `65 m` bay length, `5.0 m` canopy clearance) | `30 km/h` | Placed at real OSM fuel site (`s = 1,505.6 m`, `dist = 21.6 m`); **`FuelPadTrigger`** for live in-world diesel refueling synced to `ProfileState` + pump SFX; wide exit lane merging back to Xa Lo Ha Noi |
| `1,620 .. 2,750 m` | **Binh An -> Nga ba Tan Van Curve** | `urban_4lane` + `junction` (`T`-intersection with closed industrial/Vanh Dai 3 side arm gated by authentic VN road barriers & signage) | `60 km/h` | Sweeping `R = 42-120 m` curve around Nga ba Tan Van; roadside commercial shophouses, cafes, repair shops (100% original `ADR-0006` names), secondary fuel landmark vista at `2,445 m` |
| `2,750 .. 3,705 m` | **Duong Dan Tay Cau Dong Nai** | `highway_4lane` elevated embankment (`3.0 m` -> `12.2 m`) with W-beam outer guardrails + concrete median | `60 km/h` | Panoramic vista opening across the wide Song Dong Nai river basin & Cu Lao Pho island; QCVN bridge approach warning & speed signs (`60 km/h`) |
| `3,705 .. 4,159 m` | **`Cau Song Dong Nai` (`453.0 m`, 6 Spans)** | `bridge_4lane` (`20.0 m` deck, prestressed concrete box/I-girder, 5 concrete river piers, galvanized steel VN railings, 6 ECAS expansion joints) | `60 km/h` | Sweeping parabolic arch (`13.6 m` crown) over wide alluvial **Song Dong Nai** (`vn_river_water.gdshader`, `0` reflection SubViewports); distant Dong Nai riverside industrial/green skyline vista |
| `4,159 .. 4,550 m` | **Bo Dong Dong Nai (`seg_01 -> seg_02` Connector)** | `highway_4lane` embankment descent (`10.2 m` -> `4.5 m`) + `TurnaroundZone` (`R = 18 m` coach loop) | `50 km/h` | Authentic **Welcome to Dong Nai** overhead gantry (`CHAO MUNG DEN TINH DONG NAI`) + roadwork barrier & smooth turnaround loop allowing return drive to Ben xe Mien Dong Moi; exact `sector_connector` saved for `0.000 mm` stitch to `v0.2.1` `seg_02` |

---

## 3. Five-Layer Landscape & Blender 5.3 Asset Pack Scope (`v0.2.0`)
All new reusable Vietnam assets live cleanly in `assets/world_vn/` (square PoT VRAM-compressed `ETC2/ASTC` atlases, zero unlicensed logos per `ADR-0006`, zero `alphaMode=BLEND` foliage):

1. **Hero Landmark Pack (`assets/world_vn/landmarks/`, `art-blender-lead`):**
   - `hero_bxmd_moi_terminal.glb` (`<= 14k` tris): Modern 4-story glass-and-steel Ben xe Mien Dong Moi terminal facade, roof truss overhang, ticket canopy, departure bay signage (`BEN XE MIEN DONG MOI`), night emissive interior glow.
   - `hero_vn_gas_station.glb` (`<= 4.5k` tris): Iconic red-and-amber Vietnamese fuel canopy (`VN-OIL / XANG DAU VIET NAM`, `5.0 m` clearance), 2 double-sided diesel pump islands, price totem, office kiosk, night canopy downlights.
   - `hero_bridge_dong_nai_module.glb` (`<= 5k` tris tiled across 6 spans): Prestressed concrete girder deck + flared concrete river piers + VN steel pedestrian/vehicle railings + bridge lamp posts.
   - `hero_gantry_qcvn.glb` (`<= 1.8k` tris): Vietnamese overhead blue/green steel highway portal gantries (`XA LO HA NOI`, `CAU DONG NAI`, `DONG NAI -> DA LAT`).
2. **Foundational Shared-Atlas VN Building Kit (`assets/world_vn/buildings/`):**
   - `kit_vn_shophouse_a/b/c/d.glb` (`2-4` floor Vietnamese `nha ong` narrow shophouses, corrugated blue/red roofs, iron balconies, awnings, roller shutters, original VN signage: *Pho Bo*, *Com Tam*, *Ca Phe*, *Tap Hoa*, *Sua Xe*) + `kit_vn_warehouse_suburban.glb`, all sharing **1 square PoT PBR Texture Atlas** (`1024` albedo JPEG + `512` normal/ORM/emissive PNG) for static sector batching / `MultiMesh` (`<= 15` DC across entire corridor).
3. **Lowland Biome Foliage & Street Props (`assets/world_vn/foliage/`, `assets/world_vn/props/`):**
   - Urban shade tree (`cay sao den / bang lang`), coconut palm (reusing verified `prop_palm_tree` `alphaMode=MASK` standard), banana cluster, roadside tropical scrub (`alphaMode=MASK`, 2-level LOD).
   - Concrete VN utility pole (`cot dien`), Jersey concrete median, black-white beveled curb, temporary roadwork turnaround barrier + reflective cones, QCVN speed/direction signs.
4. **Two-Tier DEM Terrain & Forward Mobile Water Shaders (`shaders/`):**
   - `shaders/vn_terrain_splat_4l.gdshader`: Near DEM terrain (`0-200 m`, `14 m` grid) stitched `0.000 mm` to road shoulders + Far DEM Vista Skirt (`+/-1,800 m`) blended smoothly into distance `Fog`.
   - `shaders/vn_river_water.gdshader`: Song Dong Nai river polygon mesh (`Y = 1.80 m`) with dual scrolling normal ripples, Fresnel sky reflection, alluvial brown-green river tint, and shoreline foam (`1-2` DC, `0` SubViewports).

---

## 4. Architecture & Performance Budget Verification (`v0.2.0`)

| Budget Dimension | Studio Hard Cap | `v0.2.0` (`seg_01`) Target | Notes |
| :--- | :---: | :---: | :--- |
| **Live Forward Mobile Draw Calls** | `< 350` DC | **`180 – 255` DC** | Bus `~95` + HUD `~28` + `seg_01` World `~65-125` (Shared Atlas + MultiMesh + LOD) |
| **720p Desktop Vulkan VRAM** | `<= 210 MB` | **`185 – 202 MB`** | True Async 3-Sector streaming (`SectorStreamer.gd`), square PoT `ETC2/ASTC` textures |
| **Base Mobile Package Size** | `< 150 MB` (`GREEN < 100`) | **`~60 – 70 MB` `.ipa` (`GREEN`)** | Current `.ipa` `47.3 MB` + `~12-18 MB` Shared VN Kit & `seg_01.scn` -> safely **GREEN** |
| **GDScript Line Ceilings** | Facade `< 400`, Sub `<= 500/800` | **100% Compliant** | New code strictly in `world/map/*` & `world/interact/*` (`<= 500` L each) |
| **3-Time + Wet Visual Readability** | `crushed < 5%`, `clipped < 1.5%` | **Day / Sunset / Night / Wet** | Pooled street lamps (`<= 6` active `OmniLight3D`) + emissive building/station windows & retro-reflective signs |
| **Clearance & Physics Safety** | `0` snags on `17.2 t` `12.18 m` coach | **100% Verified Live** | `>= 5.0 m` canopy clearance, `R >= 18 m` turnaround, `0.000 mm` bridge joint continuity |

---

## 5. `v0.2.0` Implementation Wave Plan (Post-Gate 1)
Once Founder approves **Gate 1**, execution runs in **3 clean Sharded Parallel Waves** (`ADR-0007`) followed by full **3-Pillar Read-Only QA** (`ADR-0005`) and **Founder Gate 2**:
- **Wave A (Foundation & Blender Kit):**
  - `art-blender-lead` (Single Blender MCP Lock): Build Shared-Atlas VN Shophouse Kit + Lowland Foliage + Hero POIs (`Ben xe Mien Dong Moi`, `VN-Oil Binh An` Gas Station, `Cau Dong Nai` Bridge Module, QCVN Gantries).
  - `eng-world-traffic` (Shard 1 — `world/map/`): Build `RoadGraph.gd`, `SectorStreamer.gd` (Async 3-Sector `load_threaded_request` + floating-origin guard), `DemTerrainMesher.gd`, `RiverBridgeBuilder.gd`, `SectorAssetBatcher.gd`, and shaders `vn_river_water.gdshader` + `vn_terrain_splat_4l.gdshader`.
  - `eng-world-traffic` (Shard 2 — `world/interact/`): Build `FuelPadTrigger.gd`, `RestBayTrigger.gd`, `BotLaneTrigger.gd`, `TurnaroundZone.gd` + minimal HUD prompt hook.
  - `ld-route-designer`: Author `data/routes/rt01_saigon_dalat/route_manifest.json` + `sectors/seg_01_tphcm_bxmd.json` directly from `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` (plus `data/routes.json` & `Localization.gd` bilingual strings).
- **Wave B (Assembly, Baking & Integration):**
  - Bake standalone `assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn`, integrate `WorldStreamer.gd` & `Main.gd` dual-mode (`rt00` untouched + `rt01` Sector Streaming), update `HudFullRouteMap.gd` & `HudMiniMap2D.gd` for `RoadGraph`, and add `tests/domains/test_v020_real_map_seg01.gd`.
- **Wave C (3-Pillar Read-Only QA + Founder Gate 2 Showcase):**
  - Full CI suite + Live Forward Mobile Vulkan driving audit across Day/Sunset/Night/Wet (`read_file` inspection by QA + Producer) -> showcase screenshots for Founder Gate 2 sign-off!
