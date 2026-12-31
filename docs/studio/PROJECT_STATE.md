# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.24` (Build `50` — **DONE — RELEASED 3/3** `v0.2.24` SideStore `.ipa 71.46 MB` + Android `.apk 105.02 MB` + Mobile-Only `.pck 74.50 MB`; `BSVN-044`: **`seg_04_tanphu_madagui` Km 03 Đèo Chuối (`20.76 -> 22.92 km`, closing Sector 5 `seg_04 = 5.40 km`, `14` selectable zones, `57` POIs) + Pre-Release Terrain/Foliage/Shader/Macro-Jungle Overhaul** — Stitched flush (`dy=0.000 m`) onto `n_ml_20760` (`36` Google Street View 360° captures `9` stops `16/16` SHA-256 + Esri `z18` + `244` footprints); new reusable `world/map/MountainPassMesher.gd` (`304 L`, asymmetric Taluy Âm W-beam + `-5.0 m` retaining skirt vs Taluy Dương `1.00 m` concrete V-drain + `0.95 m` watertight toe wall + 6 QCVN `rumble_strips`, `+0` DC), bank/pass-aware `DemTerrainMesher.gd` (`500 L`, `0` V-drain pokes), altitude-tracking `HorizonFarRing360` (`SectorStreamer.gd 498 L`) & steep-slope forest snap (`SectorAssetSanitizer.gd 385 L`); replaced all 3 procedural terrain PBRs with photo-real `1024` maps (Tây Nguyên red basalt laterite clay w/ erosion rills & `0` polka-dots, Poly Haven CC0 mossy tropical grass + weathered highland granite + `HQ` normals), upgraded `2048` dense micro-leaf rainforest atlas (`+0 MB` VRAM, `0.00%` halo), upgraded `vn_terrain_splat_4l`/`vn_terrain_splat` (non-periodic ALU hash fBm, Medium 1-step rotated anti-tiling, slope-adaptive UV, ALU highland forest-floor & distant canopy relief, lowland `Y<42 m` untouched) + `vn_foliage_mobile` (Height AO, `hemisphere_up_blend=0.28`, `backlight=0.16`, `roughness=0.84`); `+11` Stage-20 GLBs `0.72 MB` (incl. `11R/11L` chevrons, `forest_vn_macro_jungle_carpet` `42x36 m` `252` tris, `shrub_vn_pass_verge_ferns_strip` `180` tris `1 DC`) + `32/32` (100%) foliage GLBs baked w/ `COLOR_0` AO + `+3` PBRs -> `240` World VN + `7` Base Traffic + `76` PBRs (`44.08 <= 48.00 MB` VRAM, `34.92 <= 48.00 MB` disk); blanketed Km 02 Madagui (`146` carpets, `47` ferns) & Km 03 Đèo Chuối (`616` carpets incl. `208` steep-slope `pitch_rad`, `438` ferns, all 3 Open Valley Vistas panoramic), `+161.5 m` climb (`10.13%`), `Cầu Cạn` (`52 m`), flush Escape Ramp + portal, LIVE `rest_deochuoi_summit +6h`, Highland Mist (`Y>130 m`), Zone #14 `deo_chuoi`, locked `connector_out n_ml_22920`; closed `SCEN-v0.2.14-P2-01` & `AUDIT-V0223-P2-02` (`85/85` shaders); `0/0/0/0/0/0/0/0` 5-sector poles/wires/lamps (`523` poles), `5/5` `.scn` (`seg_04.scn 5.41 MB`), Mobile-Only `.pck 74.50 MB` (`645` files), Base `47.22 MB GREEN`, `93/93` Guards, `41/41` Kit, Unanimous 3/3 QA R6/R4 **`PASS_WITH_P2` / `PASS_WITH_P2` (`A/A/A/A/A/A`) / `PASS`** (`226 DC / 328.1k <= 335k Prims / 248.3 MB` VRAM, `seg_01` lowland spotless, `0` orphans)).
  - **Previous Shipped (`0.2.23` Build `49` — DONE — RELEASED 3/3):** `BSVN-043` 6-Pillar Comprehensive Forward Mobile Graphics Overhaul (`ADR-0008 Rev 6.6`, `3` CC0 `2K` `.exr` HDRIs, Aniso `8x`, dynamic `1024/2048` shadows, `7` smooth LOD0 Traffic GLBs + `1024` Auto Atlas, `vn_arch_weathered_mobile`, `vn_parallax_interior` 4 VN rooms, `2048` twig foliage + core AO, Height-Splat + wet asphalt puddles, Bi-LED cutoff + 1P cockpit, unanimous 3/3 QA `A/A/A/A/A/A`, `.pck 70.34 MB`).
  - **Previous Shipped (`0.2.21 - v0.2.22` Builds `47 - 48` — DONE — RELEASED 3/3):** `seg_04_tanphu_madagui` Km 01-02 (`TT. Tân Phú & Madagui`, `20.76 km` 5-sector `rt01`, `13` zones, `53` POIs, Stage-18/19/19B VN Town overhaul, `187/187` lamps fixed `[LAMP_ARM_ORIENTATION]`, unanimous 3/3 QA `A/A/A/A/A/A`).
  - **Previous Shipped (`0.2.16 - v0.2.20` Builds `42 - 46` — DONE — RELEASED 3/3):** `seg_03_ql20_langa` Km 01-03 (`QL.20` Kiệm Tân -> Cầu La Ngà 310m -> Đá Ba Chồng `vn_granite_triplanar` + TT. Định Quán, `17.52 km`), `ADR-0008 Rev 6.5` Engine-Enforced Realism (`vn_foliage_mobile`), unanimous 3/3 QA.
  - **Previous Checkpoints (`0.2.11 - v0.2.15` Builds `37 - 41`):** `seg_02b` Km 03-05 (`13.00 km`), Rev 6.3 Visual Realism, Rev 6.4 Anti-Crumpled Normals + `7` Base Hybrid 3D Traffic GLBs + `Main.gd <= 400 L` (archived in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md`).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — 4 Scaling Bottlenecks + `corridor_kit/`), `0.2.8` (`Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Rev 6.1 + `seg_02` Km 01), `0.2.6` (Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.6` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` / `.apk` (`v0.2.24` Build `50`):** iOS `.ipa` **`71.46 MB`** (`74,926,479` B, `GREEN`) | Android `.apk` **`105.02 MB`** (`110,121,241` B, `< 150 MB`; Base `assets/` = **`47.22 MB` GREEN** incl. `3` `2048x1024` HDRI `.exr` skies, `3` photo-real `1024` terrain PBRs + `HQ` normals, & `7` smooth LOD0 Base Traffic GLBs `2.67 MB` + shared `1024` Auto PBR Atlas).
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`47.22 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor` + `3` HDRI `.exr` + `7` smooth LOD0 `v0.3.0`-ready Traffic GLBs).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.24` `seg_01..seg_04` `22.92 km` 5-sector + `240` World VN GLBs + `76` PBRs):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.24`, `min_base_version: "0.2.24"`, `depends_on: []`) — **`78,121,344` B (`74.50 MB`)**, `645` runtime-only files (`76` `.etc2.ctex` `28.26 MB`, `240` `.godot/imported/*.scn` `6.21 MB`, `5` baked `.scn` `31.93 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `8da59c0bc15e450e6c15d32b0915703ac6da8208a62b009d1d626ff5b6bd5b0c`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `442` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `33` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- *Closed in `v0.2.24` (`2` prior + `13` R1-R5 tickets):* `SCEN-v0.2.14-P2-01` (`flat_terrace` off-road bypass), `AUDIT-V0223-P2-02` (`ShaderPrewarmer 85/85`), plus all R1-R5 `v0.2.24` P1/P2s (`QA-V0224-P1-01..05`, `QA-V0224-R4-P1-01`, `QA-V0224-R5-P1-01`). Open `v0.2.23-24` (`4`): `AUDIT-V0224-R4-P2-01` (`hash21` float32 wrap for `60-100+ km` `v0.2.25`), `QA-V0224-R4-P2-01` (optional wild banana underside AO lift & far Hairpin-1 saddle polish), `QA-V0224-P2-03` (multi-preset `.exr` HDRI cycle `275.3 <= 300 MB`, fresh boot `247.9-248.3 MB < 260 MB`), & `AUDIT-V0223-P2-04` (`.exr` lossless `.ctex` note; Base `GREEN`).
- `v0.2.15` (`2`): `QA-V0215-P2-02` (`kit_vn_warehouse_rusty_crane` diagonal boom grazes rear roof), `QA-V0215-P2-04` (`1/210` distant port trailer `(1581.29, -1983.87)` `dy=+0.114 m`; `209/210` flush `<= 7 cm`).
- `v0.2.14` (`3`): `QA-V0214-P2-02` (legacy `v0.2.10` `kit_vn_belt2_neighborhood_block` rooftop tank struts thin at ~40 m), `QA-V0214-P2-03` (headless Windows Server VM WASAPI virtual endpoint note), `SCEN-v0.2.14-P2-02` (minor `v0.2.12` Amata inner-curb edge DEM touch + `1` legacy `v0.2.11` decorative verge weed + oblique plaster gable polish).
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.6`)
1. **NEXT (`v0.2.25` — `BSVN-045`, `seg_05_deo_baoloc`):** Đèo Bảo Lộc (reusing `MountainPassMesher.gd`, Highland Altitude Mist & Stage-20 Mountain Pass Kit; stitch flush `dy=0.000 m` to locked `n_ml_22920` `[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`, `ql20_2lane 13.0 m`).
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
