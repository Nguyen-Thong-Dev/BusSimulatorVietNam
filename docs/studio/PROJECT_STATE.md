# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.12` (Build `38` — **DONE — LOCAL CHECKPOINT**, `BSVN-032-SEG02B-KM04`: `seg_02b_tamhiep_daugiay` Km 04 `Ngã Tư Amata & Cổng KCN Amata -> Cửa ngõ Hố Nai` `11.25 km` 3-sector `rt01`, 2-level `Cầu Vượt Ngã Tư Amata` (`300 m`, `5.15 m` headroom), LIVE `Gara Sửa Xe Hố Nai` (`RepairBayTrigger`), distance-aware `SectorStreamer.gd` (`1150/1350 m` hysteresis -> `-26.4 MB` VRAM), `7th` selectable zone `nga_tu_amata`, `+4` stage-12 GLBs -> `180` GLBs + `59` PBRs `+0 MB` VRAM, Mobile-Only `.pck` `38.96 MB`, Base `assets/` `31.73 MB GREEN`, unanimous R2 3/3 QA **`PASS_WITH_P2`/`PASS` (`A/A/A/A/A`)/`PASS`**).
  - **Previous Checkpoint (`0.2.11` Build `37` — DONE — LOCAL CHECKPOINT `9bb7dd2`):** `seg_02b` Km 03 `Hầm Chui & Vòng Xoay Tam Hiệp` (`9.65 km`, `UnderpassBuilder.gd`, scrollable 16-zone UI, unanimous 3/3 QA `PASS`/`PASS`/`PASS` `A/A/A/A/A`).
  - **Previous Shipped (`0.2.10` Build `36` — DONE — RELEASED):** Global Look-Dev 3D LUT (`EnvColorLut.gd`), Natural Daylight (`contrast 1.05`, `sat 0.98`, `sun 1.92`, `shadow_blur 1.40`), weathered shaders, Rev 6.2 Belt 2-3 depth & horizon blending (`forest_vn_bamboo_grove`, `kit_vn_corrugated_lot_fence`, `seg_01`/`seg_02` overhaul, `A/A/A/A/A` 3/3 QA).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — **DONE — RELEASED**, 4 Scaling Bottlenecks + Mapillary Fast-Capture Playbook + `corridor_kit/`, unanimous 3/3 `PASS`), `0.2.8` (Build `34` — `seg_02` Km 02 `Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Build `33` — Rev 6.1 + `seg_02` Km 01), `0.2.6` (Build `32` — Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Build `31` — Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.2` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.10` Build `36`):** `47.49 MB` (`49,792,070` B; Base `assets/` = `31.73 MB` **GREEN**!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`31.73 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor`).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.12` `seg_01 + seg_02 + seg_02b` Km 01-04 `11.25 km` + `180` GLBs + Rev 6.2 Belt 2-3):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.12`, `min_base_version: "0.2.12"`, `depends_on: []`) — **`40,850,060` B (`38.96 MB`)**, `487` runtime-only files (`59` `.etc2.ctex`, `180` `.godot/imported/*.scn`, `3` baked `.scn` `7.52 + 3.36 + 3.87 = 14.75 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `25cb36bffd286e88726bd587d577290d6970b8d6b22330c2f2358ae1574e208d`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`80,451,480` B / `76.72 MB`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `429` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `25` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.10` (`1`): `QA-V0210-P2-02` (cosmetic close-up bump-normal polish on warehouse side wall east of `hero_bon_nuoc_showroom_se`). *(`SCEN-v0.2.7-P2-03` CLOSED in `v0.2.11` Build `37`!)*
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.2`)
1. **NEXT (`v0.2.13` Build `39` — `seg_02b` Km 05):** Extend `seg_02b_tamhiep_daugiay` Km 05 (`Trảng Bom -> LIVE Multi-Lane BOT Trảng Bom ETC -> 2-Level Nút Giao Ngã Tư Dầu Giây -> QL.20 + LIVE Trạm Dừng Nghỉ Dầu Giây`) flush from `connector_out n_ml_11250` (`[6801.66, 27.0, -8142.425]`, `yaw_rad: -0.8689`) under locked **`ADR-0008 Rev 6.2`**, setting `has_toll_bot: true` & locking `connector_out` on `QL.20` for `seg_03`.
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
