# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.23` (Build `49` — **DONE — QA PASSED 3/3 UNANIMOUS** [`PASS_WITH_P2` / `PASS` `A/A/A/A/A/A` / `PASS`, `0` P0, `0` P1]; `BSVN-043`: **6-Pillar Comprehensive Forward Mobile Graphics Overhaul (`ADR-0008 Rev 6.6`)** — (1) True `2048x1024` Poly Haven CC0 linear HDRI `.exr` skies (`Day/Sunset/Night`) + unlocked `AT_CUBEMAP_PASS` HDR specular (`5.5`), dynamic `1024` (`Low/Med`) <-> `2048` (`High`) directional shadow atlas, iOS `METALFX_SPATIAL` / safe Vulkan Bilinear, Anisotropic `8x`, auto-refreshed `BusReflectionProbe` (`UPDATE_ONCE`); (2) `300 MB` VRAM ceiling (`Medium <= 260 MB`), shared `1024` Automotive PBR Atlas (`mean_slope=0.0179`, `HQ`) + `vn_arch_weathered_mobile.gdshader` auto-bound across all `229` GLBs (`VERTEX.y < 0.85 m` damp grime, rain drips, sharp roughness contrast); (3) `vn_parallax_interior.gdshader` 4-room VN storefront atlas (`Phở/Tạp Hóa/Cà Phê/Văn Phòng`) auto-bound to `mat_toe3_reflective_glass` & `23` ground-floor bays across `6` Belt-1 shophouse rows (`bsvn_world_origin_offset` rebase-invariant `0.028%` MAD); (4) All `7` Base Traffic GLBs rebuilt to smooth curved LOD0 (`3,112-6,834` tris, `0/38,830` zero-UV tris, readable VN plates, chrome grilles, dual-projector headlights, dark `0.80` glass, 24-seg tires, 10-spoke alloys, 3D dark cabin seats, `lod_bias=0.42`, `v0.3.0` rig) + `2048x2048` real-twig foliage atlas & deep core Vertex AO (`0.35->1.05`) on `11` key trees (`73` World VN PBRs `42.33 <= 48.00 MB` VRAM); (5) Height-Based Terrain Splat + asphalt patches/tar cracks/wheel-track mirror puddles + worn QCVN markings; (6) Global-Uniform Forward Mobile Bi-LED horizontal stepped cutoff (`light_projector=null`, `7` `[shader_globals]`) + 1P Cockpit Fresnel/leather/gauge polish (`BusCockpitLookDev.gd`, `82/82` prewarmed shaders); rebaked `rt00` + 5/5 `rt01` `.scn`, Mobile-Only `.pck 70.34 MB` (`617` files), Base `47.21 MB GREEN`, `39/39` CI, `92/92` Guards, Live Vulkan `Medium 60.2 FPS / 215-246 DC / 285.2k-306.9k Prims / 231.5-259.5 MB VRAM`, `High 59.7-60.0 FPS / 216-237 DC / 287.5k-306.9k / 244.1-276.1 MB VRAM / 2048 sh`).
  - **Previous Shipped (`0.2.22` Build `48` — DONE — RELEASED 3/3):** `BSVN-042` `seg_04_tanphu_madagui` Km 01-02 (`TT. Tân Phú & Madagui`, `20.76 km` 5-sector `rt01`, `13` zones, `53` POIs, `187/187` lamps fixed, `229` GLBs, unanimous 3/3 QA `A/A/A/A/A/A`, `.pck 62.58 MB`).
  - **Previous Shipped (`0.2.21` Build `47` — DONE — QA PASSED 3/3):** `BSVN-041` `seg_04_tanphu_madagui` Km 01 (`Vườn Trái Cây Tân Phú -> Bến Xe & Chợ TT. Tân Phú -> Ngã Ba Tà Lài / VQG Cát Tiên`, `19.10 km`, `218` GLBs, Zone #12 `tt_tan_phu`, unanimous 3/3 QA `A/A/A/A/A/A`, `246 DC / 271.6k / 206.7 MB`, `.pck 59.83 MB`).
  - **Previous Shipped (`0.2.20` Build `46` — DONE — RELEASED):** `BSVN-040` Đá Ba Chồng Geological, `vn_granite_triplanar.gdshader` (`77/77` prewarmed) & Cổng Khe Đá Overhaul (`17.52 km`, `212` GLBs, unanimous 3/3 QA `A/A/A/A/A/A`, `.pck 57.53 MB`).
  - **Previous Shipped (`0.2.19` Build `45` — DONE — RELEASED):** `seg_03_ql20_langa` Km 03 (`Đá Ba Chồng & TT. Định Quán`, `17.52 km`, Stage-17 kit, LIVE `Gara Sửa Xe Định Quán`, Zone #11 `da_ba_chong`, unanimous 3/3 QA, `.pck 56.83 MB`, `.ipa 48.04 MB`, `.apk 66.73 MB`).
  - **Previous Shipped (`0.2.18` Build `44` — DONE — RELEASED):** `ADR-0008 Rev 6.5` Engine-Enforced Realism, `vn_foliage_mobile.gdshader`, Dong Nai Rubber Forest Overhaul & Light CI (`A/A/A/A/A/A`, unanimous 3/3 QA, `.pck 54.71 MB`).
  - **Previous Shipped (`0.2.16 - v0.2.17` Builds `42 - 43`):** `seg_03` Km 01-02 (`QL.20` Kiệm Tân + LIVE Fuel -> Cầu La Ngà 310m + Làng Bè + LIVE Rest, `15.90 km`, unanimous 3/3 QA).
  - **Previous Checkpoints (`0.2.11 - v0.2.15` Builds `37 - 41`):** `seg_02b` Km 03-05 (`13.00 km`), Rev 6.3 Visual Realism, Rev 6.4 Anti-Crumpled Normals + `7` Base Hybrid 3D Traffic GLBs + `Main.gd <= 400 L` (archived in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md`).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — 4 Scaling Bottlenecks + `corridor_kit/`), `0.2.8` (`Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Rev 6.1 + `seg_02` Km 01), `0.2.6` (Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.6` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.19` Build `45`):** `48.04 MB` (`v0.2.23` Base `assets/` = **`47.21 MB` GREEN** incl. `3` `2048x1024` HDRI `.exr` skies + `7` smooth LOD0 Base Traffic GLBs `2.67 MB` & shared `1024` Automotive PBR Atlas!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`47.21 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor` + `3` HDRI `.exr` + `7` smooth LOD0 `v0.3.0`-ready Traffic GLBs).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.23` `seg_01..seg_04` `20.76 km` 5-sector Rev 6.6 + `229` World VN GLBs + `73` PBRs):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.23`, `min_base_version: "0.2.23"`, `depends_on: []`) — **`73,761,120` B (`70.34 MB`)**, `617` runtime-only files (`73` `.etc2.ctex` `27.34 MB`, `229` `.godot/imported/*.scn` `5.93 MB`, `5` baked `.scn` `29.85 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `92c8024431820c43126f9e76b44f383eec152307711715a6de4493b767d0bb69`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `440` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `32` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- *Closed in `v0.2.23` (`2` P1s + `5` P2s):* `QA-V0223-P1-01`, `SCEN-v0.2.23-P1-01`, `QA-V0223-P2-01/02`, `SCEN-v0.2.23-P2-01`, `AUDIT-V0223-P2-01/03/05`. Open `v0.2.23` (`2`): `AUDIT-V0223-P2-02` (optional cockpit `detail_enabled` prewarmer), `AUDIT-V0223-P2-04` (`.exr` lossless `12 MB` `.ctex` note; Base stays `GREEN`).
- `v0.2.15` (`2`): `QA-V0215-P2-02` (`kit_vn_warehouse_rusty_crane` diagonal boom grazes rear roof), `QA-V0215-P2-04` (`1/210` distant port trailer `(1581.29, -1983.87)` `dy=+0.114 m`; `209/210` flush `<= 7 cm`).
- `v0.2.14` (`4`): `QA-V0214-P2-02` (legacy `v0.2.10` `kit_vn_belt2_neighborhood_block` rooftop tank struts thin at ~40 m), `QA-V0214-P2-03` (headless Windows Server VM WASAPI virtual endpoint note), `SCEN-v0.2.14-P2-01` (Smart Stuck Detector ignores drivable `flat_terrace` `paved_lots` >20 m off mainline), `SCEN-v0.2.14-P2-02` (minor `v0.2.12` Amata inner-curb edge DEM touch + `1` legacy `v0.2.11` decorative verge weed + oblique plaster gable polish).
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.6`)
1. **NEXT (`v0.2.24` — `BSVN-044`, `seg_04_tanphu_madagui` Km 03):** Đèo Chuối (stitch flush `dy=0.000 m` to locked `n_ml_20760` `[10932.836, 78.5, -15672.803]`, `yaw_rad: -1.025`, closing Sector 5 `seg_04` before Đèo Bảo Lộc `seg_05`).
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
