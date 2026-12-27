# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.7` (Build `33` — **DONE — QA VERIFIED, READY TO PUBLISH**, Unanimous Round 2 3-Pillar Independent Read-Only QA Sign-Off: **`PASS` / `PASS` / `PASS`**, `0` P0, `0` P1, `0` new P2; previous shipped on GitHub/SideStore: `0.2.6` Build `32`, `.ipa` `47.88 MB`, `.apk` `66.56 MB`).
  - **`ADR-0008 Rev 6.1` Comprehensive 3D Architecture, Roadside Scenery & Road-Edge Softening Upgrade (`vn_bluesky_45` & `147` Legacy `seg_01` GLBs 100% Untouched) + `seg_02_bienhoa_daugay` Km 01 (`s = 5.20 -> 6.20 km`, Total `rt01_saigon_dalat = 6.20 km`):**
    - **Blender 5.3 Foundation Kit (`toe3_kit_utils.py`, `build_v026_toe3_sample_kit.py`, `seg_02/build_seg02_km01_toe3_kit.py`, `seg_02/build_v027_verge_grass_kit.py`):** Mandatory Baked Vertex AO + `0.0-0.8 m` Ground Dirt (`COLOR_0`), 1-segment Bevel + native Weighted Normals, 3D Recessed Windows (`12-18 cm`) + un-tinted sky-reflective glass (`roughness = 0.09 <= 0.12`), metric Trim-Sheet UVs, and unlocked **Hybrid Organic Pipeline** (`search_assets` CC0 / `generate_3d` -> Decimate/Retopo/Bake) in `blender-asset-pipeline/SKILL.md`. Upgraded ALL `10` `stage >= 8` GLBs (`4` modular `kit_toe3_*` + `6` `seg_02` Km 01 GLBs) + built **`3` NEW TOE3 Verge Grass/Weed Tuft GLBs** (`grass_vn_toe3_verge_tuft_a/b`, `shrub_vn_toe3_verge_weed_c`, `100%` Spherical Normals `mean=0.989-0.990`, `meshes/generate_lods=false`) + **`1` dedicated `512x512` Nano Banana `vn_verge_grass_atlas_rgba.png`** (`271.4 KB` PNG / `0.33 MB` VRAM, `0` magenta bleed) -> **`161` GLBs + `57` PBRs (`17.41 MB`, `~29.25 <= 30.00 MB` VRAM)**.
    - **Roadside Scenery, Dual-Mode Road-Edge Weathering & Ground Contact Depth (`world/map/RoadsideVergeScatter.gd` `431` L, `shaders/vn_road_asphalt.gdshader` `255` L, `BuildingPlinthMesher.gd` `257` L, `SectorBuilder.gd` `496` L, `SectorAssetBatcher.gd` `497` L):** Automatic seeded roadside grass/weed scatter (`<= 2-4 DC`, `0` shadow, `0` collider, `VISUAL_LAYER_WORLD_DETAIL`, exact signed-lateral `both`/`left`/`right` brick-sidewalk + `0.80 m` radius clearance -> `0` intrusions across all `1,220` tufts on BOTH `seg_01` & `seg_02`); inverted vertex `COLOR.a` road-edge weathering (`1.00` clean interior/bridges/plazas/legacy `rt00`, `0.55` curbed urban gutter grime, `0.05` open shoulder laterite/gravel, active on BOTH `Medium` & `High`, `+0` DC); Ground Contact AO Collars on flat/sloped Belt-1 buildings + W-beam guardrail contact strips (`+0` extra DC); organic 3-tier vegetation (`scale 0.85..1.18`, `tilt 1-4 deg`, random yaw, `tint_rgb`); un-tinted glass skip on tinted batches.
    - **True 2-Sector `rt01` Streaming (`6.20 km`, `seg_01` + `seg_02` Km 01), 5th Selectable Zone & CI Hard-Lock (`ADR-0008 Rev 6.1`):** Half-plane cross-sector DEM clip (`0/1,115` pokes), single active `Horizon25DBackdrop`, `FieldInteractController` `>8 km` origin rebase, `5th` bilingual zone `KCN Bien Hoa 1 & 2`; `verify_world_vn_assets.py` (`57/57` PBR + `161/161` GLB + Baked AO `span>=0.08`/`min<=0.82` + glass `<=0.16` + `generate_lods=false`), `static_audit.py` (`0` errors, mandatory `verge_clutter` on `seg_02+`), `test_studio_guards.py` (`66/66`), **`24/24` Godot CI suites PASS**.
    - **Unanimous Round 2 3-Pillar Independent Read-Only QA (`PASS` / `PASS` / `PASS`, `0` P0, `0` P1, `0` new P2):** Live Forward Mobile Vulkan **`seg_02 med 259 DC (<= 290)` / `273,987` 1P Prims (`<= 310k`) / `225.6 MB` VRAM (`<= 230 MB`) / `60.0 FPS` 5-state Day/Sunset/Night**; **`seg_01 med 234 DC (<= 270)` / `288,075` 1P Prims (`<= 290k`) / `216.2 MB` VRAM**; `mirror_lights == 0`; `4/4` Rev 6.1 visual rubric **`A / A / A / A`**; `0` sidewalk/asphalt/river grass intrusions (`min_brick_margin +0.20 m` `seg_01` / `+0.11 m` `seg_02`); `rt00` `18,683/18,683` `COLOR.a == 1.000`; `0` orphans. Exact `connector_out`: `n_ml_6200` (`[4488.34, 12.6, -3877.91]`, `yaw_rad: -0.8116`).
- **Previous Shipped Baseline:** `0.2.6` (Build `32` — **DONE — RELEASED**, `ADR-0008 Rev 6.0` Geo Scouting + TOE3 Pilot + Mobile-Only `.pck` `27.64 MB` `-55.2%`) & `0.2.5` (Build `31` — Deep Mobile FPS & 4-Pillar Night Lighting `+38.6%` night FPS).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.1` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.6` Build `32`):** `47.88 MB` (Base `assets/` = `31.73 MB` **GREEN**!; Android `.apk` = `66.56 MB`; `v0.2.7` Build `33` Base `assets/` remains `31.73 MB GREEN`!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`31.73 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor`).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.7` `seg_01 + seg_02` Km 01 `6.20 km`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.7`, `min_base_version: "0.2.7"`) — **`31,451,156` B (`29.99 MB`)**, `442` runtime-only files (`57` `.etc2.ctex`, `161` `.godot/imported/*.scn`, `2` baked `.scn` `7.50 + 1.48 = 8.98 MB`, `218` `.import`, `4` `.json`; `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `f2ab37fd24ba9968d75454a38036fb4c831041a78e5f1634dbd1e53771f1157d`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`65.36 MB`, SHA-256 `37926e26...`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
- **Traffic Light Thresholds:** `GREEN < 100 MB` | `AMBER 100-124 MB` | `RED 125-149 MB` (mandatory `.pck` offload) | `HARD FAIL >= 150 MB`.
- **Asset Staging Hygiene:** `0.00 MB` staging bloat in `assets/`; local `_staging/geo/` & `_staging/world_vn_qa/` gitignored.

---

## 3. Core Shipped Feature Stack (Through `v0.2.7` — Full History in `ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`)
- **Playable Base Fleet & Route (`v0.1.12 - v0.1.27`):** `vn_bluesky_45` (**BlueSky 45 Touring**, `60.8k` tris, Cockpit v2 stitched leather wheel/dash/seat, 2K BUSSID PNG livery, `~1.29 m` Crossed-X wipers, `LED/L1/L2` cabin strips, `12.8-17.2 t` heavy coach & polytropic ECAS physics, 4-mode `CameraRig` + 1P Seat/Mirrors, 32-stream real-sample audio + 1P/3P cabin DSP, 3 electronic Menu BGM tracks, BUSSID x TOE3 4-tab mobile UI & clear loading screen) + `rt00_test_corridor` (`4.54 km`, `2.32 MB` offline `.scn`).
- **Real-World Map Engine v2 & `rt01` `6.20 km` (`v0.2.0 - v0.2.7`):** `16` modular `world/map/*` scripts (`<= 500` L), `6.20 km` 2-sector Street-View `rt01_saigon_dalat` (`seg_01` `5.20 km` + `seg_02` Km 01 `1.00 km`, `7` live POIs, `161` GLBs + `57` PBRs), TOE3 Graphics (`v0.2.3`), Seamless Terrain & Junctions (`v0.2.4` `[MAP_SEAM]`), Deep Mobile FPS & 4-Pillar Night Lighting (`v0.2.5`, `ShaderPrewarmer 75/75`), Stage A Fishbone + Mobile-Only `.pck` (`v0.2.6`), and Rev 6.1 Architectural Realism + Roadside Verge Grass & Dual-Mode Edge Weathering (`v0.2.7`).

---

## 4. Active Autoloads (`project.godot`)
1. `EventBus` (`res://core/EventBus.gd`)
2. `GameConstants` (`res://core/GameConstants.gd`)
3. `DataCatalog` (`res://core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`res://core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`res://core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`res://core/Localization.gd`, `424` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `23` Historical P2s, Full Table in `BUG_LEDGER.md`)
- `seg_02` Km 01 (`2`): `BUG-SEG02-P2-02` (side-road HUD speed sign mainline projection, consistent with `seg_01`), `SCEN-v0.2.7-P2-03` (`PauseMenu` 5-zone ellipsis polish, `0` overlap). *(ALL `v0.2.7` Round 1 tickets — `SCEN-v0.2.7-P1-02`, `SCEN-v0.2.7-P2-04`, `BUG-V027-P2-01`, `AUDIT-V027-P2-01..03` — CLOSED!)*
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.1`)
1. **READY TO PUBLISH (`v0.2.7` Build `33` — `ADR-0008 Rev 6.1` + `seg_02` Km 01):** Holding `git commit` / `tag v0.2.7` / GitHub SideStore `.ipa` + `.apk` + `29.99 MB` `.pck` Release strictly for Founder's 1-click go-ahead after inspecting the BEFORE vs AFTER Visual Showcase!
2. **NEXT (`seg_02` Km 02..05 -> `v0.2.8+`):** Continue `seg_02_bienhoa_daugay` Km 02 (`s = 6,200 -> 7,200 m`, QL.1A -> `Nga Tu Bon Nuoc` / `Tam Hiep`) from exact `connector_out n_ml_6200` (`[4488.34, 12.6, -3877.91]`, `yaw_rad: -0.8116`) under locked **`ADR-0008 Rev 6.1`** (Bevel/AO/Recessed Glass + Hybrid Organic + `verge_clutter` + Fishbone + Mobile-Only `.pck`).
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
