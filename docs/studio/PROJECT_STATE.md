# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.8` (Build `34` — **DONE — QA VERIFIED**, unanimous Round 2 3-Pillar Independent Read-Only QA `PASS` / `PASS` / `PASS`, `0` P0, `0` P1, `A/A/A/A` Rev 6.1 Visual Rubric; releasing to GitHub/SideStore + Android APK + Mobile-Only `.pck` `32.67 MB`).
  - **`seg_02_bienhoa_daugay` Km 02 (`s = 6.20 -> 8.00 km`, Total `rt01_saigon_dalat = 8.00 km`) through `Nga Tu Bon Nuoc` (`ADR-0008 Rev 6.1`) + Live Side-Road Speed Sign (`BUG-SEG02-P2-02` CLOSED):**
    - **Stage A Fishbone & Real Geo (`docs/studio/blueprints/seg_02_km02_streetview_blueprint.md`, `tools/map_pipeline/seg_02_bienhoa/build_seg02_km02.py`):** Stitched flush at `n_ml_6200` (`dy = 0.000 m`, `0.20%` flat plain grade `12.60 -> 16.20 m`); `80` Mapillary captures (`20` stops, `36` side-road Fishbone, `24` Belt-2, `17` verified SHA-256 digests), `z18` + `5x z19` + `metric` + `surface` refs; `366` buildings, `564` foliage, `284` props, `6` heroes, `75` paved lots, `16` scenic roads, `0` `city_blocks`/`treeline_curtains`, `verge_clutter.enabled = true`.
    - **Rev 6.1 Blender 5.3 Bon Nuoc Kit (`tools/blender/world_vn/seg_02/{compile_seg02_km02_pbr,build_seg02_km02_toe3_kit}.py`):** Added **`+8` GLBs + `+2` PBRs** (`hero_bon_nuoc_water_tower`, `hero_bon_nuoc_reservoir_drum`, `hero_kcn_bh2_mushroom_tower`, `hero_bon_nuoc_showroom_se`, `hero_bon_nuoc_ne_park_gateway`, `kit_toe3_bon_nuoc_shophouse_3f`, `shrub_vn_toe3_conical_topiary`, `prop_vn_gantry_bon_nuoc_qcvn` `>= 6.69 m` clearance + `vn_bonnuoc_architectural_trim_albedo.jpg`, `vn_bonnuoc_qcvn_signs_albedo.jpg`) -> **`169` GLBs + `59` PBRs** (`vn_bluesky_45` & `147` legacy `seg_01` GLBs untouched).
    - **Drivable Curved Corridor, Side-Road Speed Sign (`BUG-SEG02-P2-02` CLOSED) & 25th CI Suite:** Extended `sr_kcn_bh2_duong2a` (`2.73 km`, `40 km/h`) -> `sr_bon_nuoc_duong17a` (`40 km/h`), `sr_bon_nuoc_han_thuyen` (`40 km/h`), retired Km 01 turnaround to live `km02_seg02_turnaround_loop` (`25 km/h`) / `turnaround_seg02_km02` at `s = 7,990 m`, added `nga_tu_bon_nuoc` (`60 km/h`, `5` selectable zones preserved); wired live side-road/turnaround speed limits in `RoadGraph.gd` -> `DrivingHUD.gd` -> `HudSpeedSignOdometer.gd` (`70 -> 40 -> 60 -> 25 km/h`); added 25th CI suite `tests/domains/test_seg02_km02_bon_nuoc.gd`; exact `connector_out`: `n_ml_8000` (`[5611.784, 16.2, -5244.295]`, `yaw_rad: -0.2117`).
- **Previous Verified Baselines:** `0.2.7` (Build `33` — **DONE — QA VERIFIED**, `ADR-0008 Rev 6.1` Baked AO/Bevel/Glass/Verge Grass/Edge Weathering + `seg_02` Km 01 `6.20 km`, unanimous 3/3 `PASS` `A/A/A/A`), `0.2.6` (Build `32` — **DONE — RELEASED**, Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Build `31` — Deep Mobile FPS & 4-Pillar Night Lighting `+38.6%` night FPS).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.1` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.6` Build `32`):** `47.88 MB` (Base `assets/` = `31.73 MB` **GREEN**!; Android `.apk` = `66.56 MB`; `v0.2.8` Build `34` Base `assets/` remains `31.73 MB GREEN`!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`31.73 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor`).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.8` `seg_01 + seg_02` Km 01-02 `8.00 km`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.8`, `min_base_version: "0.2.8"`) — **`34,257,164` B (`32.67 MB`)**, `462` runtime-only files (`59` `.etc2.ctex`, `169` `.godot/imported/*.scn`, `2` baked `.scn` `7.50 + 3.36 = 10.86 MB`, `228` `.import`, `4` `.json`; `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `24ef08c449b1bf0f9ee864ba7ec258d4b40c24a8e817e67a5a02501169b64d89`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`72,558,288` B / `69.20 MB`, SHA-256 `f15b3134...`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `425` VI/EN keys + `8` tips)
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
1. **SHIPPED (`v0.2.8` Build `34` — `seg_02` Km 02 -> `Nga Tu Bon Nuoc`, `8.00 km`):** Unanimous 3-Pillar Read-Only QA `PASS` / `PASS` / `PASS` (`0` P0, `0` P1, `A/A/A/A` Rev 6.1 Visual Rubric, `25/25` CI, `67/67` Guards, Mobile-Only `.pck` `32.67 MB`, Base `31.73 MB GREEN`).
2. **NEXT (`seg_02` Km 03..05 -> `v0.2.9+`):** Continue `seg_02_bienhoa_daugay` Km 03 (`s = 8,000 -> 9,200 m`, QL.1A -> `Ham Chui & Vong Xoay Tam Hiep`) from exact `connector_out n_ml_8000` (`[5611.784, 16.2, -5244.295]`, `yaw_rad: -0.2117`) under locked **`ADR-0008 Rev 6.1`** (Bevel/AO/Recessed Glass + Hybrid Organic + `verge_clutter` + Fishbone + Mobile-Only `.pck`).
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
