# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.6` (Build `32` — **DONE — RELEASED**, Unanimous 3-Pillar Read-Only QA `PASS_WITH_P2` / `PASS_WITH_P2` / `PASS_WITH_P2`, `0` P0, `0` P1; `BSVN-026-PIPELINE-TOE3-DLC` — `ADR-0008 Rev 6.0` Infrastructure, Stage A Fishbone/`z18`/`z19`/Footprints Geo Pipeline, TOE3 Modular Kit & Spherical-Normal Foliage Standard, and Mobile-Only Asset-Only DLC `.pck` Optimization):
  - **Part I — Stage A Geo Scouting Pipeline (`tools/map_pipeline/` + `scouting_v6/`):** Segment-agnostic `fetch_real_geo.py` (`schema_version: 2`, full OSM `±180 m` side-roads & barriers, `vertical_profile_lock` `max_join_dy_m = 0.000 m`), pure-Python Overture Maps PMTiles v3 + MVT Protobuf + Microsoft ML + OSM multi-source Belt 1/2 building footprint fusion (`building_footprints.py`), Esri `z18` full corridor + targeted `z19` junction close-ups + `metric_<seg>_<km>.png` Orthophoto Metric Overlay (`orthophoto_metric.py`), `v0.2.4`-schema Ground Surface Classifier (`ground_surface_classifier.py`), live end-to-end **`seg_02_km01` pilot** (`190` side roads, `194` B1/B2 footprints, `76` `paved_lots`, `87` `terrain_zones`), `seg_02+` Fishbone/`z18`/Metric/Footprints/Vertical-Lock gates in `pre_tool_guard.py` + `static_audit.py` + `test_studio_guards.py` (`52/52 PASS`), and Living Context archive trim (`PROJECT_STATE < 15 KB`, `BUG_LEDGER < 20 KB`, `ui_av < 28 KB`).
  - **Part II — TOE3 3D/Texture Standard & Mobile-Only DLC `.pck`:** Upgraded `build_rt01_dlc_pck.gd` & `build_dlc_packs.py` (`--mode mobile|desktop-qa`, `--verify-mobile-only`), stripping PC `.s3tc.ctex`, raw `.jpg/.png`, and raw `.glb` sources to slash **`pack_rt01_saigon_dalat.pck` from `61.66 MB -> 27.64 MB` (`-55.2%`)** while keeping native ETC2 (`compress/mode=2, high_quality=false`, `4.82 bpp`, `0 ms` CPU transcode; empirically proven superior to Godot `4.7.2` ASTC 4x4 `+64.8%` size/VRAM across all `55` World VN textures); built `toe3_kit_utils.py` + `vn_detail_micro_normal.png` (`256x256`) + `5` TOE3 Sample GLBs (`4` modular `kit_toe3_*` + `tree_vn_toe3_spherical_canopy.glb` with `100%` Spherical/Radial Normals `mean_dot = 0.980`, `85.1 KB`, `+0` new albedo/foliage atlases -> `152` GLBs + `56` PBRs); enabled `0 B` MultiMesh `tint_rgb` for foliage & shared detail normal hook in `SectorAssetBatcher.gd` (`496` L) + `test_v026_toe3_dlc_pipeline.gd` (`426` L), keeping `seg_01` 100% untouched.
- **Previous Shipped Baseline:** `0.2.5` (Build `31` — **DONE — RELEASED**, Unanimous 3-Pillar QA `PASS_WITH_P2`/`PASS_WITH_P2`/`PASS_WITH_P2`: Deep Mobile FPS & 4-Pillar Night Lighting, `seg_01 med 232-263 <= 270 DC`, `287k <= 290k` 1P Prims, `204.2 <= 230 MB` VRAM, `0` mirror dynamic lights, `+38.6%` night FPS).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.0` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.5` Build `31`):** `47.88 MB` (Base `assets/` = `31.73 MB` **GREEN**!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`31.73 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor`).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.6`, `min_base_version: "0.2.6"`) — **`28,983,076` B (`27.64 MB`, `-55.2%` vs `v0.2.5` `61.66 MB`!)**, `420` runtime-only files (`56` `.etc2.ctex`, `152` `.godot/imported/*.scn`, `1` baked `seg_01` `.scn`, `208` `.import`, `3` `.json`; `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `7d62588a0244e487d790e3991bd9dece314609ff7fccd961509b7226b5d154da`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`62.06 MB`).
- **Traffic Light Thresholds:** `GREEN < 100 MB` | `AMBER 100-124 MB` | `RED 125-149 MB` (mandatory `.pck` offload) | `HARD FAIL >= 150 MB`.
- **Asset Staging Hygiene:** `0.00 MB` staging bloat in `assets/`; local `_staging/geo/` & `_staging/world_vn_qa/` gitignored.

---

## 3. Core Shipped Feature Stack (Through `v0.2.5` — Full History in `ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`)
- **Playable Base Fleet & Route (`v0.1.12 - v0.1.27`):** `vn_bluesky_45` (**BlueSky 45 Touring**, `60.8k` tris, Cockpit v2 stitched leather wheel/dash/seat, 2K BUSSID PNG livery, `~1.29 m` Crossed-X wipers, `LED/L1/L2` cabin strips, `12.8-17.2 t` heavy coach & polytropic ECAS physics, 4-mode `CameraRig` + 1P Seat/Mirrors, 32-stream real-sample audio + 1P/3P cabin DSP, 3 electronic Menu BGM tracks, BUSSID x TOE3 4-tab mobile UI & clear loading screen) + `rt00_test_corridor` (`4.54 km`, `2.32 MB` offline `.scn`).
- **Real-World Map Engine v2 & `seg_01` (`v0.2.0 - v0.2.5`):** `15` modular `world/map/*` scripts (`<= 500` L), `5.20 km` Street-View `seg_01_tphcm_bxmd` (`Ben xe Mien Dong Moi` -> `Xa Lo Ha Noi` -> `453 m` `Cau Song Dong Nai` + Dual U-Turns -> `Cau Vuot & 59 m Vong Xoay Nga Tu Vung Tau` -> `QL.1A / KCN Bien Hoa`, `7` live POIs, `152` GLBs + `56` PBRs), TOE3 Graphics (`v0.2.3`), Seamless Unified Terrain & Zero-Overlap Junctions (`v0.2.4` `[MAP_SEAM]`), and Deep Mobile FPS & 4-Pillar Night Lighting (`v0.2.5`: `0` night sun shadows, `1` central Bi-LED + Fresnel cones, `0` mirror lights, `1/2/3` lamps + `336` unlit road glow pools, `ShaderPrewarmer 75/75`).

---

## 4. Active Autoloads (`project.godot`)
1. `EventBus` (`res://core/EventBus.gd`)
2. `GameConstants` (`res://core/GameConstants.gd`)
3. `DataCatalog` (`res://core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`res://core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`res://core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`res://core/Localization.gd`, `423` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — Full Table in `BUG_LEDGER.md`)
- `v0.2.6` (`4`): `AUDIT-V026-P2-01` / `BUG-V026-P2-01` (`SectorAssetBatcher` `uv2_scale` no-op under `DETAIL_UV_1` on textured `kit_toe3_*` glass panes; `seg_01` unaffected), `AUDIT-V026-P2-02` (`sanitize_geo_label` NFKD diacritic folding), `AUDIT-V026-P2-03` (cosmetic CI/stdout labels), `SCEN-v0.2.6-P2-01` (`pre_tool_guard` nested subfolder regex for `seg_02+`).
- `v0.2.5` (`3`): `BUG-V025-P2-01` (`bxmd_moi` apron Day/Sunset `292.8k-304.7k` vs `290k` soft / `360k` hard), `SCEN-v0.2.5-P2-02` (1-frame live Night->Day cubemap staging spike settling to `208.8 MB`), `AUDIT-V025-P2-01` (3 minor inline comments).
- `v0.2.0 - v0.2.4` (`9`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R2-P2-02` (`>8 km` origin rebase for `FieldInteractController` before `seg_02+` exceeds `8 km`), `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.0`)
1. **SHIPPED (`v0.2.6` Build `32` — `BSVN-026-PIPELINE-TOE3-DLC`):** Released to SideStore `.ipa` + Android `.apk` + Mobile-Only `pack_rt01_saigon_dalat.pck` (`27.64 MB`, `-55.2%`) with Unanimous 3-Pillar QA (`PASS_WITH_P2`/`PASS_WITH_P2`/`PASS_WITH_P2`, `0` P0/P1, `23/23` CI, `6/6` Python gates).
2. **NEXT (`v0.2.7` -> `v0.2.14`):** Extend `rt01_saigon_dalat` 1 km at a time from `connector_out n_ml_5200` (`seg_02` QL.1A/CT01/BOT/Dau Giay -> `seg_09` TP. Da Lat, `~32.8 km` total) under `ADR-0008 Rev 6.0` (Fishbone + `z18`/`z19` + Overture/OSM footprints + TOE3 70–80% reuse + Mobile-Only `.pck`), keeping Base forever `< 100 MB GREEN`.
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
