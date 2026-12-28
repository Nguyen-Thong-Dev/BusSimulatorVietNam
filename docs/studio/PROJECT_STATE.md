# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.10` (Build `36` — **DONE — RELEASED**, unanimous 3/3 Independent Read-Only QA **`PASS` / `PASS_WITH_P2` (`A/A/A/A/A`) / `PASS_WITH_P2` (`6/6`)**, `0` P0, `0` P1; Mobile-Only `.pck` `34.22 MB`, Base `assets/` `31.73 MB GREEN`).
  - **Global Look-Dev, Natural Color Grading & `ADR-0008 Rev 6.2` Belt 2-3 Depth / Horizon Blending (`BSVN-030-LOOKDEV-REV62`):**
    - **Global 3D LUT (`world/env/EnvColorLut.gd`, `81` L) & Natural Daylight (`EnvSkyPresets.gd`, `EnvQualityAA.gd`, `Garage3DTurntable.gd`):** Shared `16x16x16` RGB8 `ImageTexture3D` (`~12 KB`, `+0 DC`, `0` leaks, warm sunlit highlights / cool sky-tinted shadows `G=0.000` / neutral midtones) synced across Driving & Garage 3D; Day tuned to natural TOE3/ETS2 (`contrast 1.05`, `sat 0.98`, `sun 1.92`, `shadow_opacity 0.83`, `sky_contrib 0.68`, `ambient 0.36`, `shadow_blur 1.40`, `fog_ap 0.48`), preserving Sunset & Night (`CabGreen = -0.0002..+0.0016`, Day `Clip 1.41% -> 0.08%`).
    - **Weathered Shaders, Clustered Verge Grass & Soft Horizon 2.5D (`shaders/vn_{road_markings,terrain_splat_4l,terrain_splat,road_asphalt,horizon_25d}.gdshader`, `Horizon25DBackdrop.gd`, `RoadsideVergeScatter.gd`, `DemTerrainMesher.gd`):** Dusty ivory weathered markings (`paint_coverage 0.72..0.94`), olive-sage + 6-20 m parched-straw/laterite DEM patches (`+0` med taps), softer open-shoulder road feathering, low wide linear sunlit-matched verge clumps (`0` intrusions), `HorizonMidRibbon >= 460 m` (`haze 0.58-0.64`) / `Far 0.82` + live `sky_fog_color` sync + foot melt, and `laterite_dirt`/`dry_meadow`/`gravel_yard` DEM micro-landuse (`+0 DC`).
    - **2 New Ultra-Light Rev 6.2 GLBs (`171` GLBs + `59` PBRs, `+0 MB` textures) & 8.00 km Belt 2-3 Overhaul:** Built `forest_vn_bamboo_grove.glb` (`234` tris, `100%` spherical normals) & `kit_vn_corrugated_lot_fence.glb` (`180` tris, beveled + baked AO) registered in `data/world_catalogs/rt01_world_vn.json`; extended `corridor_kit` (`make_natural_horizon_berm_fn`, `fill_belt23_sightlines`, `build_open_lot_horizon_breakers`, `test_corridor_kit.py 32/32`); overhauled `seg_01` (`586` Belt 2-3, `34` landuse, `232 <= 270 DC`, `287.9k <= 290k` Prims) & `seg_02` (`351` Belt 2-3 `125.4/km`, `38` landuse, `250 <= 290 DC`, `257.6k <= 310k` Prims, `223.9 MB` VRAM); locked permanent studio visual standard (`ART_BIBLE`, `MAP_PRODUCTION_STANDARD`, `ui_av`, 5-criteria `A/A/A/A/A` QA rubric, `static_audit.py` `[REV62_HORIZON]`/`[REV62_BELT23]`/`[LOOKDEV_INVARIANT]`, `test_studio_guards.py 79/79`).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — **DONE — RELEASED**, 4 Scaling Bottlenecks + Mapillary Fast-Capture Playbook + `corridor_kit/`, unanimous 3/3 `PASS`), `0.2.8` (Build `34` — `seg_02` Km 02 `Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Build `33` — Rev 6.1 + `seg_02` Km 01), `0.2.6` (Build `32` — Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Build `31` — Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.2` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.9` Build `35`):** `47.48 MB` (`49,783,837` B; Base `assets/` = `31.73 MB` **GREEN**!; `v0.2.10` Build `36` Base `assets/` remains `31.73 MB GREEN`!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`31.73 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor`).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.10` `seg_01 + seg_02` Km 01-02 `8.00 km` + `171` GLBs + Rev 6.2 Belt 2-3):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.10`, `min_base_version: "0.2.10"`, `depends_on: []`) — **`35,880,156` B (`34.22 MB`)**, `467` runtime-only files (`59` `.etc2.ctex`, `171` `.godot/imported/*.scn`, `2` baked `.scn` `7.52 + 3.42 = 10.94 MB`, `230` `.import`, `5` `.json`; `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `01b7340d8f9adbd40295b5724f9176969d4ab8403d10b6f4c0f11b91c9c8afe5`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`74,215,296` B / `70.78 MB`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
- **Traffic Light Thresholds:** `GREEN < 100 MB` | `AMBER 100-124 MB` | `RED 125-149 MB` (mandatory `.pck` offload) | `HARD FAIL >= 150 MB`.
- **Asset Staging Hygiene:** `0.00 MB` staging bloat in `assets/`; local `_staging/geo/` & `_staging/world_vn_qa/` gitignored.

---

## 3. Core Shipped Feature Stack (Through `v0.2.8` DONE — Full History in `ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`)
- **Playable Base Fleet & Route (`v0.1.12 - v0.1.27`):** `vn_bluesky_45` (**BlueSky 45 Touring**, `60.8k` tris, Cockpit v2 stitched leather wheel/dash/seat, 2K BUSSID PNG livery, `~1.29 m` Crossed-X wipers, `LED/L1/L2` cabin strips, `12.8-17.2 t` heavy coach & polytropic ECAS physics, 4-mode `CameraRig` + 1P Seat/Mirrors, 32-stream real-sample audio + 1P/3P cabin DSP, 3 electronic Menu BGM tracks, BUSSID x TOE3 4-tab mobile UI & clear loading screen) + `rt00_test_corridor` (`4.54 km`, `2.32 MB` offline `.scn`).
- **Real-World Map Engine v2 & `rt01` `8.00 km` (`v0.2.0 - v0.2.8`):** `16` modular `world/map/*` scripts (`<= 500` L), `8.00 km` 2-sector Street-View `rt01_saigon_dalat` (`seg_01` `5.20 km` + `seg_02` Km 01-02 `2.80 km` to `Nga Tu Bon Nuoc`, `7` live POIs, `169` GLBs + `59` PBRs), TOE3 Graphics (`v0.2.3`), Seamless Terrain & Junctions (`v0.2.4` `[MAP_SEAM]`), Deep Mobile FPS & 4-Pillar Night Lighting (`v0.2.5`, `ShaderPrewarmer 75/75`), Stage A Fishbone + Mobile-Only `.pck` (`v0.2.6`), Rev 6.1 Architectural Realism + Verge Grass (`v0.2.7`), and `Nga Tu Bon Nuoc` + live side-road HUD speed sign + `-6..12 MB` sky VRAM optimization (`v0.2.8`, unanimous 3/3 `PASS`, `seg_01 208.8 MB` / `seg_02 213.7-223.7 MB` VRAM, `0` leaks).

---

## 4. Active Autoloads (`project.godot`)
1. `EventBus` (`res://core/EventBus.gd`)
2. `GameConstants` (`res://core/GameConstants.gd`)
3. `DataCatalog` (`res://core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`res://core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`res://core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`res://core/Localization.gd`, `427` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `24` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- `v0.2.10` (`1`): `QA-V0210-P2-02` (cosmetic close-up bump-normal polish on warehouse side wall east of `hero_bon_nuoc_showroom_se`). *(`AUDIT-V0210-P1-01`, `AUDIT-V0210-P2-01..03`, `QA-V0210-P2-01`, `SCEN-v0.2.10-P2-01` CLOSED!)*
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` Km 8.0 overview POI label overlap). *(`BUG-V028-P1-01`, `BUG-V028-P2-01/02`, `SCEN-v0.2.8-P2-01/02`, `AUDIT-V028-P2-01/02` CLOSED & verified by unanimous 3/3 QA Round 2!)*
- `seg_02` Km 01 (`1`): `SCEN-v0.2.7-P2-03` (`PauseMenu` 5-zone ellipsis polish, `0` overlap). *(`BUG-SEG02-P2-02` CLOSED in `v0.2.8` Build `34`!)*
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.2`)
1. **NEXT (`seg_02` Km 03..05 -> `v0.2.11+`):** Continue `seg_02_bienhoa_daugay` Km 03 (`s = 8,000 -> 9,200 m`, QL.1A -> `Ham Chui & Vong Xoay Tam Hiep`) from exact `connector_out n_ml_8000` (`[5611.784, 16.2, -5244.295]`, `yaw_rad: -0.2117`) using `corridor_kit` + `archive_streetview.py` + Mapillary 360° fast-capture playbook under locked **`ADR-0008 Rev 6.2`**.
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
