# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.15` (Build `41` — **DONE — RELEASED**, `BSVN-035-REV64-PBR-VEHICLES`: **PBR Normal Pipeline Overhaul, Hybrid 3D Vehicles/Machinery/Barges, `Main.gd` Thin Facade & `ADR-0008 Rev 6.4`** — Unanimous 3-Pillar Read-Only QA **`PASS` / `PASS_WITH_P2` (`A/A/A/A/A/A`) / `PASS_WITH_P2`**, `0` P0, `0` P1! All 10 architectural `*_normal.png` recompiled with bilateral noise suppression (`mean_slope 0.026-0.054 <= 0.08`), `vn_detail_micro_normal.png` softened (`0.034 <= 0.05`) + UV2-gated in `SectorAssetBatcher.gd` (`499 L`, + hardware `ImporterMesh` LODs on `>=600`-tri non-foliage batches dropping `seg_01` peak to `303.9k-318.5k <= 335k`), `15/15` normal `.import` `compress/high_quality=true`, `146` arch GLBs `normalTexture.scale <= 0.45`, `69` stretched walls remapped (`QA-V0210-P2-02` CLOSED); `7` new `v0.3.0`-ready Base Traffic GLBs in `assets/models/traffic/` (`1.18 MB`, `0 B` texture VRAM, `Body`+`Wheel_*`, `-Z` forward, glossy paint/dark glass/matte rubber, `LOD_OK`) + `13` rebuilt `>= 1,200` tri machinery/crane/yard/motorbike-row/Dong Nai river barge GLBs (`190` World VN + `7` Base Traffic GLBs + `64` PBRs, `23.15 <= 38.00 MB`, `32.58 <= 36.00 MB` VRAM); `121/121` parked `rt01` vehicles diversified (`40.6%` SUV/Pickup, `40.0%` Box Truck, multi-color `tint_rgb`, `0` wall overlaps, 3-container ground-tri flush alignment `209/210 <= 7 cm`) & tiered `vis_range` (`120/200/380 m`); `scenes/Main.gd` split `799 -> 355 L` Thin Facade (`MainWorldSession` `433 L` + `MainModalCoordinator` `240 L`); SSOT archived to `ARCHIVE/`; Mobile-Only `.pck 49.96 MB`, Base `assets/` `32.91 MB GREEN`, `31/31` CI).
  - **Previous Shipped (`0.2.14` Build `40` — DONE — RELEASED):** Visual Realism Overhaul & `ADR-0008 Rev 6.3` (`13.00 km` 3-sector `rt01`, Belt-1 shadows on `medium` + `100 m` PSSM, crisp VN sun/sunset, 3-layer riverbanks, 5-18F verticality, 4-frame Vulkan GPU retire window, unanimous 3/3 QA `PASS_WITH_P2`, `A/A/A/A/A`).
  - **Previous Checkpoints (`0.2.11 - 0.2.13` Builds `37 - 39`):** `seg_02b` Km 03-05 (`Hầm Chui Tam Hiệp` -> `Cầu Vượt Amata` + `Gara Hố Nai` -> `BOT Trảng Bom ETC` + `Ngã Tư Dầu Giây -> QL.20` + `Trạm Dừng Dầu Giây`; `13.00 km` complete; detailed history in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md`).
  - **Previous Shipped (`0.2.10` Build `36` — DONE — RELEASED):** Global Look-Dev 3D LUT (`EnvColorLut.gd`), Natural Daylight, weathered shaders, Rev 6.2 Belt 2-3 depth & horizon blending (`A/A/A/A/A` 3/3 QA).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — 4 Scaling Bottlenecks + `corridor_kit/`), `0.2.8` (`Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Rev 6.1 + `seg_02` Km 01), `0.2.6` (Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.4` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.14` Build `40`):** `47.49 MB` (`49,792,070` B; `v0.2.15` Base `assets/` = **`32.91 MB` GREEN** incl. `+1.18 MB` 7 shared Base Traffic GLBs!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`32.91 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor` + `7` shared `v0.3.0`-ready Traffic GLBs).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.15` `seg_01 + seg_02 + seg_02b` `13.00 km` Rev 6.4 + `190` World VN GLBs + `64` PBRs):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.15`, `min_base_version: "0.2.15"`, `depends_on: []`) — **`52,381,904` B (`49.96 MB`)**, `517` runtime-only files (`64` `.etc2.ctex` `20.09 MB`, `190` `.godot/imported/*.scn` `4.00 MB`, `3` baked `.scn` `10.88 + 3.97 + 5.80 = 20.65 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `98af915a328ffaaaf7a217d0df4d49dc3ed99e8557040e834950830a423786c7`), companion Desktop QA pack `pack_rt01_saigon_dalat_desktop_qa.pck` (`97,754,356` B / `93.23 MB`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `432` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `34` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- `v0.2.15` (`4`): `QA-V0215-P2-02` (`kit_vn_warehouse_rusty_crane` diagonal boom grazes rear roof), `QA-V0215-P2-03` (optional baked under-chassis AO quad on `SHADOW_OFF` parked vehicles), `QA-V0215-P2-04` (`1/210` distant port trailer `(1581.29, -1983.87)` `dy=+0.114 m`; `209/210` flush `<= 7 cm`), `SCEN-v0.2.15-P2-01` (`CruiseAndDamage.gd:239` `impact_pos` doubles world offset on collision telemetry; `0` gameplay impact). *(`QA-V0210-P2-02` CLOSED in `v0.2.15`!)*
- `v0.2.14` (`4`): `QA-V0214-P2-02` (legacy `v0.2.10` `kit_vn_belt2_neighborhood_block` rooftop tank struts thin at ~40 m), `QA-V0214-P2-03` (headless Windows Server VM WASAPI virtual endpoint note), `SCEN-v0.2.14-P2-01` (Smart Stuck Detector ignores drivable `flat_terrace` `paved_lots` >20 m off mainline), `SCEN-v0.2.14-P2-02` (minor `v0.2.12` Amata inner-curb edge DEM touch + `1` legacy `v0.2.11` decorative verge weed + oblique plaster gable polish).
- `v0.2.13` (`2`): `QA-V0213-P2-01` (tiny Km 13.00 turnaround road-end median-edge cosmetic sliver), `SCEN-v0.2.13-P2-01` (minor decorative non-colliding `prop_vn_power_pole_concrete` edge proximity on Km 13.00 turnaround inner apron).
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.4`)
1. **NEXT (`v0.2.16` — `seg_03_ql20_langa` Km 01):** Launch `seg_03` (`QL.20 Dầu Giây -> Cầu La Ngà / Đá Ba Chồng`) flush from `connector_out n_ml_13000` (`[7840.203, 39.0, -8986.945]`, `yaw_rad: 0.245`) under locked **`ADR-0008 Rev 6.4`**.
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
