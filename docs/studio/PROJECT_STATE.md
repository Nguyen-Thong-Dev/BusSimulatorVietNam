# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.18` (Build `44` — **DONE — RELEASED**, `BSVN-038`: **Engine-Enforced Realism, `vn_foliage_mobile.gdshader`, Dong Nai Rubber Forest & Understory Overhaul, `seg_01..seg_03` Synchronized Pole-Wire Standardization & `ADR-0008 Rev 6.5` Light CI**; unanimous 3-Pillar Read-Only QA **`PASS` / `PASS_WITH_P2` `A/A/A/A/A/A` / `PASS`**, `0` P0, `0` P1; `rt01 = 15.90 km` 4-sector rebaked, `204` World VN + `7` Base Traffic + `68` PBRs, `25.25 <= 38.00 MB` disk, `33.92 <= 36.00 MB` VRAM, `0/0/0/0/0/0/0` pole/wire audit across `434` poles + `356` `pole_span` wires, closes `QA-V0217-P2-01` via forest-only `HorizonFarRing360`; Live Vulkan `seg_03` rubber `303.8k-313.6k <= 335k` Prims / `191-251 DC` / `198.6-220.5 MB` VRAM, `0` leaks; Mobile-Only `.pck 54.71 MB`, Base `assets/ 32.91 MB GREEN`, `34/34` CI).
  - **Previous Shipped (`0.2.17` Build `43` — DONE — RELEASED):** `seg_03_ql20_langa` Km 02 (`Cầu La Ngà 310m + Cầu Cũ 276m + Làng Bè Hồ Trị An`, `15.90 km`, LIVE `rest_cau_la_nga` `+6h`, Zone #10, `8/8` `v0.2.16` P2s closed, unanimous 3/3 QA `A/A/A/A/A-/A`, `.pck 54.60 MB`).
  - **Previous Shipped (`0.2.16` Build `42` — DONE — RELEASED):** `seg_03_ql20_langa` Km 01 (`QL.20` Rừng Cao Su -> Phố Chợ Kiệm Tân, `14.38 km`, LIVE `Trạm Xăng Dầu Kiệm Tân`, Zone #9, `+0 DC` Base vehicle AO quad, unanimous 3/3 QA `A-/A/A-/A/A/A`, `.pck 52.60 MB`).
  - **Previous Shipped (`0.2.15` Build `41` — DONE — RELEASED):** `ADR-0008 Rev 6.4` Anti-Crumpled PBR Normals, `7` Base Hybrid 3D Traffic GLBs + `13` Machinery/Barges, `Main.gd <= 400 L` Thin Facade & SSOT Archive (`A/A/A/A/A/A`, unanimous 3/3 QA, `.pck 49.96 MB`).
  - **Previous Shipped (`0.2.14` Build `40` — DONE — RELEASED):** Visual Realism Overhaul & `ADR-0008 Rev 6.3` (`13.00 km` 3-sector `rt01`, Belt-1 shadows on `medium` + `100 m` PSSM, crisp VN sun/sunset, 3-layer riverbanks, 5-18F verticality, 4-frame Vulkan GPU retire window, unanimous 3/3 QA `A/A/A/A/A`).
  - **Previous Checkpoints (`0.2.11 - v0.2.13` Builds `37 - 39`):** `seg_02b` Km 03-05 (`Hầm Chui Tam Hiệp` -> `Cầu Vượt Amata` + `Gara Hố Nai` -> `BOT Trảng Bom ETC` + `Ngã Tư Dầu Giây -> QL.20` + `Trạm Dừng Dầu Giây`; detailed history in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md`).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — 4 Scaling Bottlenecks + `corridor_kit/`), `0.2.8` (`Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Rev 6.1 + `seg_02` Km 01), `0.2.6` (Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.5` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.17` Build `43`):** `~48.0 MB` (`v0.2.18` Base `assets/` = **`32.91 MB` GREEN** incl. `+1.18 MB` 7 shared Base Traffic GLBs w/ baked `+0 DC` AO quad!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`32.91 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor` + `7` shared `v0.3.0`-ready Traffic GLBs).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.18` `seg_01 + seg_02 + seg_02b + seg_03` `15.90 km` Rev 6.5 + `204` World VN GLBs + `68` PBRs):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.18`, `min_base_version: "0.2.18"`, `depends_on: []`) — **`57,367,100` B (`54.71 MB`)**, `555` runtime-only files (`68` `.etc2.ctex` `21.09 MB`, `204` `.godot/imported/*.scn` `4.57 MB`, `4` baked `.scn` `23.17 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `e12d766ee4b62a75fa5b2c9b996b54ea7b1d725302d39bf486df4006fcd39fb8`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `435` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `35` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- `v0.2.18` (`2`): `QA-V0218-P2-01` (`seg_02 s=5650` Sunset `337,984` prims vs `335k` soft target, `< 360k` hard cap), `QA-V0218-P2-02` (legacy `v0.2.13` `shrub_vn_bougainvillea` on Dầu Giây concrete apron).
- `v0.2.17` (`3`): `AUDIT-V0217-P2-01` (`langa_viewpoint_rest_pavilion` night lamp `Y=4.2` sits `+1.6 cm` above eaves -> `Y=3.1, Z=4.3`), `QA-V0217-P2-02` / `SCEN-v0.2.17-P2-01` (Lake Trị An water-pier lattice pylon lacks concrete caisson & grazes raft cluster), `QA-V0217-P2-03` (water-level under-bridge portal footing & old-bridge terminal headwall polish). *(`QA-V0217-P2-01` forest-only `HorizonFarRing360` fixed in `v0.2.18`!)*
- `v0.2.15` (`2`): `QA-V0215-P2-02` (`kit_vn_warehouse_rusty_crane` diagonal boom grazes rear roof), `QA-V0215-P2-04` (`1/210` distant port trailer `(1581.29, -1983.87)` `dy=+0.114 m`; `209/210` flush `<= 7 cm`).
- `v0.2.14` (`4`): `QA-V0214-P2-02` (legacy `v0.2.10` `kit_vn_belt2_neighborhood_block` rooftop tank struts thin at ~40 m), `QA-V0214-P2-03` (headless Windows Server VM WASAPI virtual endpoint note), `SCEN-v0.2.14-P2-01` (Smart Stuck Detector ignores drivable `flat_terrace` `paved_lots` >20 m off mainline), `SCEN-v0.2.14-P2-02` (minor `v0.2.12` Amata inner-curb edge DEM touch + `1` legacy `v0.2.11` decorative verge weed + oblique plaster gable polish).
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.5`)
1. **NEXT (`v0.2.19` — `seg_03_ql20_langa` Km 03):** Extend flush from `n_ml_15900` (`[8181.071, 54.0, -11799.301]`, `yaw_rad: -0.22`) to **`v0.2.19` Đá Ba Chồng & TT. Định Quán**, locking `seg_03` `connector_out` for `seg_04` (Tân Phú -> Madagui -> Đèo Chuối).
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
