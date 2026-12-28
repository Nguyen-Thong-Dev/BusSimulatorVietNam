# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.9` (Build `35` — **DONE — RELEASED**, unanimous Round 2 3-Pillar Independent Read-Only QA **`PASS` / `PASS` / `PASS`**, `0` P0, `0` P1, `0` new P2; Mobile-Only `.pck` `32.70 MB`, Base `assets/` `31.73 MB GREEN`).
  - **Scaling Architecture Hardening (4 Bottlenecks) + Modular Stage A/D Map Pipeline (`BSVN-029-SCALING-PIPELINE`):**
    - **Live Floating-Origin Rebase (`> 8,000 m`) + Restart/Teleport Origin Reset:** Wired non-destructive live rebase loop in `Main.gd` (`799` L) -> `WorldStreamer` (`398` L) -> `SectorStreamer` (`498` L, `focus_pos.is_finite()` + horizontal XZ check + `reset_world_origin()` on `restart_trip()` & zone teleport) + `BusController`/`VehiclePhysics` (`PhysicsServer3D.body_set_state`, `vel_d=0.00`, preserving RPM/ECAS) + `CameraRig`/`CameraExteriorModes` (`cam_d=0.000-0.005 m`) + `TripSessionTracker.shift_origin()` (`0.00 m` jump) + `FieldInteractController` + `DrivingHUD`/`HudMiniMap2D`/`HudFullRouteMap` (`0.000 m` error) + `EventBus.world_origin_rebased` + `vn_terrain_splat.gdshader` `world_origin_offset`.
    - **Data-Driven `SectorAssetCatalog.gd` (`404 -> 247` L):** Extracted all `169` GLBs, colliders, VIS, pads, and lamps into `res://data/world_catalogs/{base_props,rt01_world_vn}.json` (`base_props.json` in Base; `rt*.json` excluded via `export_presets.cfg` and packed inside each route `.pck`), PCK-safe `ResourceLoader.list_directory()` auto-discovery + `DataCatalog.reload_all()` (`reload_catalogs()`) sync (`rt02..rt04` DLC packs require `0` Base GDScript edits).
    - **1-Route-1-Pack `.pck` & `v0.3.0+` Perf Discipline / Tiered CI:** Generalized `build_rt01_dlc_pck.gd` & `build_dlc_packs.py` for route-scoped catalogs/assets + `depends_on` validation (`DlcManifestLoader.gd`, `static_audit.py`); locked `v0.3.0+` Traffic AI & Economy pooling/streaming budgets in `GameConstants.gd`; added `tools/ci/run_tests.py` (`smoke|changed|domains|all`) & 2-tier `.github/workflows/qa-headless.yml` + 26th CI suite `tests/domains/test_v029_scaling_architecture.gd` (`5/5 PASS` Headless & Live Vulkan).
    - **Stage A Mapillary 360° Fast-Capture Playbook & `corridor_kit`:** Standardized Mapillary 360° batch workflow in `vietnam-map-production/SKILL.md` (`13.69 KB`, `0` emoji), added `tools/map_pipeline/scouting_v6/archive_streetview.py`, extracted `tools/map_pipeline/corridor_kit/{geometry,clearance,scenery,packaging}.py` (`<= 446` L each, NFKD neutrality, signed 1-sided/2-sided sidewalk OBB clearance, `merge_km_slices` + `load_sector_prefix_and_strip_frontier`), and added `tools/studio/test_corridor_kit.py` (`27/27 PASS`).
    - **Unanimous Round 2 3-Pillar Read-Only QA (`ADR-0004` + `ADR-0005`):** Pillar 1 `PASS` (`0` P0/P1/P2, `DRIFT_COUNT=0`), Pillar 2 `PASS` (`17/17` Live Vulkan + R2 `5/5`, `A/A/A/A`, `seg_01 234 DC / 214.8 MB`, `seg_02 236 DC / 217.7 MB`, post-rebase `9,202.2 m` pixel-identical `MeanLuma 0.3574->0.3569`, `mirror_lights=0`, `17` PNGs dual-inspected), Pillar 3 `PASS` (`6/6` no-cheat suites, `SCEN-v0.2.9-P1-01` closed `spawn_err=0.000-0.010 m`, `3x` loop `214.29 MB` `+0.00 MB` drift, `30/30` adversarial guards/kit, `orphan_delta=0`).
- **Previous Verified Baselines:** `0.2.8` (Build `34` — **DONE — RELEASED**, `seg_02` Km 02 `Nga Tu Bon Nuoc` `8.00 km`, `+8` GLBs / `+2` PBRs -> `169` GLBs + `59` PBRs, `BUG-SEG02-P2-02` closed, unanimous 3/3 `PASS` `A/A/A/A`), `0.2.7` (Build `33` — Rev 6.1 Realism + `seg_02` Km 01), `0.2.6` (Build `32` — Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Build `31` — Mobile FPS & 4-Pillar Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.1` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.8` Build `34`):** `47.47 MB` (`49,779,996` B; Base `assets/` = `31.73 MB` **GREEN**!; `v0.2.9` Build `35` Base `assets/` remains `31.73 MB GREEN`!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`31.73 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor`).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.9` `seg_01 + seg_02` Km 01-02 `8.00 km` + `rt01_world_vn.json`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.9`, `min_base_version: "0.2.9"`, `depends_on: []`) — **`34,290,172` B (`32.70 MB`)**, `463` runtime-only files (`59` `.etc2.ctex`, `169` `.godot/imported/*.scn`, `2` baked `.scn` `7.50 + 3.36 = 10.86 MB`, `228` `.import`, `5` `.json` incl. `data/world_catalogs/rt01_world_vn.json`; `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `04bcf018bc22eb9cb174b5a65d60fd13967af1be065b3816d30f4f8407073d14`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`72,591,296` B / `69.23 MB`, SHA-256 `16acd1c4...`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `426` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `23` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` Km 8.0 overview POI label overlap). *(`BUG-V028-P1-01`, `BUG-V028-P2-01/02`, `SCEN-v0.2.8-P2-01/02`, `AUDIT-V028-P2-01/02` CLOSED & verified by unanimous 3/3 QA Round 2!)*
- `seg_02` Km 01 (`1`): `SCEN-v0.2.7-P2-03` (`PauseMenu` 5-zone ellipsis polish, `0` overlap). *(`BUG-SEG02-P2-02` CLOSED in `v0.2.8` Build `34`!)*
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.1`)
1. **NEXT (`seg_02` Km 03..05 -> `v0.2.10+`):** Continue `seg_02_bienhoa_daugay` Km 03 (`s = 8,000 -> 9,200 m`, QL.1A -> `Ham Chui & Vong Xoay Tam Hiep`) from exact `connector_out n_ml_8000` (`[5611.784, 16.2, -5244.295]`, `yaw_rad: -0.2117`) using `corridor_kit` + `archive_streetview.py` + Mapillary 360° fast-capture playbook under locked **`ADR-0008 Rev 6.1`**.
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
