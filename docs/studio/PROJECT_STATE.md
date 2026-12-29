# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.20` (Build `46` — **DONE — RELEASED**, `BSVN-040`: **`seg_03_ql20_langa` Km 03 Đá Ba Chồng Geological, Triplanar Rock & Cổng Khe Đá Overhaul (`17.52 km`)**; unanimous 3-Pillar Read-Only QA **`PASS_WITH_P2` / `PASS_WITH_P2` (`A/A/A/A/A/A`) / `PASS`**, `0` P0, `0` P1; dedicated `shaders/vn_granite_triplanar.gdshader` (`117 L`, metric local-space triplanar `12.7 km` Floating-Origin Rebase `MAD=0.0055` + auto-bound in `SectorAssetSanitizer.gd` + `77/77` `ShaderPrewarmer.gd`), `1024x1024` seamless macro granite albedo + `256x256` bilateral normal (`mean_slope=0.0419`), full Blender 5.3 geological remodel of `hero_dabachong_three_boulders` (`34x23x31 m` zero-gap exfoliation massif), `kit_vn_granite_boulder_cluster`, `prop_vn_granite_roadside_boulder` (pure West chain) + NEW `hero_dabachong_chevron_cliff` (`9.9 m` East QCVN cliff -> `212` World VN + `7` Base Traffic + `70` PBRs `27.07 <= 38.00 MB` disk / `35.33 <= 36.00 MB` VRAM), relocated South `sr_dbc_park_pullin` (`s=16,330..16,426 m`), real localized `+2..+12 m` DEM granite foothill mounds (`0/520` pokes), `25` interlocking clusters + `43` rock-crevice trees/shrubs + white-pillared park fence, `0/0/0/0/0/0/0` pole/wire audit (`462` poles, `380` spans), closing `QA-V0219-P2-01`, Live Vulkan `seg_03 266 DC / 263.7k Prims / 199.1 MB` VRAM, `seg_02 s=5650 315.0k / 225.5 MB`, `51.0-61.0 FPS`, `0` leaks, Base `32.91 MB GREEN`, `36/36` CI).
  - **Previous Shipped (`0.2.19` Build `45` — DONE — RELEASED):** `seg_03_ql20_langa` Km 03 (`Đá Ba Chồng & TT. Định Quán`, `17.52 km`, Stage-17 kit, LIVE `Gara Sửa Xe Định Quán`, Zone #11 `da_ba_chong`, `5/5` recent P2s closed, unanimous 3/3 QA `A-/A/A/A/A/A`, `.pck 56.83 MB`, `.ipa 48.04 MB`, `.apk 66.73 MB`).
  - **Previous Shipped (`0.2.18` Build `44` — DONE — RELEASED):** `ADR-0008 Rev 6.5` Engine-Enforced Realism, `vn_foliage_mobile.gdshader`, Dong Nai Rubber Forest & Understory Overhaul, `seg_01..seg_03` Pole-Wire Sync & Light CI (`A/A/A/A/A/A`, unanimous 3/3 QA, `.pck 54.71 MB`).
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
- **Last Shipped Base `.ipa` (`v0.2.19` Build `45`):** `48.04 MB` (`v0.2.20` Base `assets/` = **`32.91 MB` GREEN** incl. `+1.18 MB` 7 shared Base Traffic GLBs w/ baked `+0 DC` AO quad!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`32.91 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor` + `7` shared `v0.3.0`-ready Traffic GLBs).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.20` `seg_01 + seg_02 + seg_02b + seg_03` `17.52 km` Rev 6.5 + `212` World VN GLBs + `70` PBRs):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.20`, `min_base_version: "0.2.20"`, `depends_on: []`) — **`60,320,824` B (`57.53 MB`)**, `575` runtime-only files (`70` `.etc2.ctex` `21.84 MB`, `212` `.godot/imported/*.scn` `5.08 MB`, `4` baked `.scn` `24.34 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `cc6c6ab69dcb00ab51b8d280f70e0a32617930f6342e23eec5380d75a0e62f0b`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `437` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `33` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- `v0.2.20` (`2`): `AUDIT-V0220-P2-01` (unused `tint_rgb` on `kit_vn_granite_boulder_cluster` MultiMeshes in `SectorAssetBatcher.gd`), `QA-V0220-P2-01` (Suite 36 `snap_eye` test camera parked bus at `s_ref` in `02` shot; verified unobstructed in `ex03`). *(`AUDIT-V0220-P2-02` & `QA-V0219-P2-01` CLOSED!)*
- `v0.2.19` (`1`): `QA-V0219-P2-02`/`SCEN-v0.2.19-P2-02` (small town-shoulder verge grass tufts on concrete apron edge; `0` carriageway/collision impact).
- `v0.2.15` (`2`): `QA-V0215-P2-02` (`kit_vn_warehouse_rusty_crane` diagonal boom grazes rear roof), `QA-V0215-P2-04` (`1/210` distant port trailer `(1581.29, -1983.87)` `dy=+0.114 m`; `209/210` flush `<= 7 cm`).
- `v0.2.14` (`4`): `QA-V0214-P2-02` (legacy `v0.2.10` `kit_vn_belt2_neighborhood_block` rooftop tank struts thin at ~40 m), `QA-V0214-P2-03` (headless Windows Server VM WASAPI virtual endpoint note), `SCEN-v0.2.14-P2-01` (Smart Stuck Detector ignores drivable `flat_terrace` `paved_lots` >20 m off mainline), `SCEN-v0.2.14-P2-02` (minor `v0.2.12` Amata inner-curb edge DEM touch + `1` legacy `v0.2.11` decorative verge weed + oblique plaster gable polish).
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.5`)
1. **NEXT (`v0.2.21` — `seg_04_tanphu_madagui` Km 01):** Open Sector 5 (`index: 4`) flush from `n_ml_17520` (`[8800.391, 63.8, -13290.694]`, `yaw_rad: -0.46`) -> **Tân Phú -> Madagui -> Đèo Chuối** (reusing `vn_granite_triplanar.gdshader` + `1024` Granite PBR & boulders!).
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
