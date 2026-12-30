# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session. Detailed `v0.1.12 - v0.2.4` feature history lives in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md`. Mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.22` (Build `48` — **DONE — RELEASED (Unanimous 3/3 Overhaul R3 Sign-Off: Pillar 1 `PASS` after closing `AUDIT-V0222-R3-P2-01`, Pillar 2 `PASS A/A/A/A/A/A`, Pillar 3 `PASS 6/6`; `0` P0, `0` P1, `0` new P2 + Founder Before/After Sign-Off)**; `BSVN-042`: **`seg_04_tanphu_madagui` Km 01-02 (`TT. Tân Phú & Ranh Giới Lâm Đồng / Madagui`, `20.76 km` 5-sector `rt01`, `13` zones, `53` POIs)**; flush stitch `n_ml_19100` `dy=0.000 m`, locked `connector_out n_ml_20760`; fixed ALL `187/187` inverted curved lamps across `seg_01..seg_04` + Hard CI Gate `[LAMP_ARM_ORIENTATION]` `dot > 0.70` (`516` poles / `424` wires `0/0/0/0/0/0/0/0`); `+1` `1024x1024` VN Signboard PBR (`71` PBRs `11.19 MB`, `36.67 <= 38.00 MB` VRAM) + `+6` Stage-19 & `+5` Stage-19B GLBs -> `229` World VN `18.38 MB` + `7` Base Traffic `1.18 MB` (`29.57 <= 38.00 MB` disk); overhauled BOTH TT. Tân Phú & TT. Mađaguôi (`64-71%` open-front colorful shophouses, `38/54` shade trees, `35` signboards, `29` B40 fences, `93` banana clumps, green orchards & elevated rainforest horizons); LIVE `fuel_madagui_ql20` + `rest_madagui_ql20` (`+6h`), Zone #13 `madagui`, baked 5/5 `.scn` (`seg_04.scn 2.80 MB`, `839/839` MMs, `0` orphans), Mobile-Only `.pck 62.58 MB` (`613` files), Base `32.91 MB GREEN`, `38/38` CI, `91/91` Guards, Live Vulkan `207-262 DC / 197.6k-294.1k Prims / 194.1-209.2 MB VRAM / 0` orphans).
  - **Previous Shipped (`0.2.21` Build `47` — DONE — QA PASSED 3/3):** `BSVN-041` `seg_04_tanphu_madagui` Km 01 (`Vườn Trái Cây Tân Phú -> Bến Xe & Chợ TT. Tân Phú -> Ngã Ba Tà Lài / VQG Cát Tiên`, `19.10 km`, `218` GLBs, Zone #12 `tt_tan_phu`, unanimous 3/3 QA `A/A/A/A/A/A`, `246 DC / 271.6k / 206.7 MB`, `.pck 59.83 MB`).
  - **Previous Shipped (`0.2.20` Build `46` — DONE — RELEASED):** `BSVN-040` Đá Ba Chồng Geological, `vn_granite_triplanar.gdshader` (`77/77` prewarmed) & Cổng Khe Đá Overhaul (`17.52 km`, `212` GLBs, unanimous 3/3 QA `A/A/A/A/A/A`, `.pck 57.53 MB`).
  - **Previous Shipped (`0.2.19` Build `45` — DONE — RELEASED):** `seg_03_ql20_langa` Km 03 (`Đá Ba Chồng & TT. Định Quán`, `17.52 km`, Stage-17 kit, LIVE `Gara Sửa Xe Định Quán`, Zone #11 `da_ba_chong`, unanimous 3/3 QA, `.pck 56.83 MB`, `.ipa 48.04 MB`, `.apk 66.73 MB`).
  - **Previous Shipped (`0.2.18` Build `44` — DONE — RELEASED):** `ADR-0008 Rev 6.5` Engine-Enforced Realism, `vn_foliage_mobile.gdshader`, Dong Nai Rubber Forest Overhaul & Light CI (`A/A/A/A/A/A`, unanimous 3/3 QA, `.pck 54.71 MB`).
  - **Previous Shipped (`0.2.16 - v0.2.17` Builds `42 - 43`):** `seg_03` Km 01-02 (`QL.20` Kiệm Tân + LIVE Fuel -> Cầu La Ngà 310m + Làng Bè + LIVE Rest, `15.90 km`, unanimous 3/3 QA).
  - **Previous Checkpoints (`0.2.11 - v0.2.15` Builds `37 - 41`):** `seg_02b` Km 03-05 (`13.00 km`), Rev 6.3 Visual Realism, Rev 6.4 Anti-Crumpled Normals + `7` Base Hybrid 3D Traffic GLBs + `Main.gd <= 400 L` (archived in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md`).
- **Previous Verified Baselines:** `0.2.9` (Build `35` — 4 Scaling Bottlenecks + `corridor_kit/`), `0.2.8` (`Nga Tu Bon Nuoc` `8.00 km`), `0.2.7` (Rev 6.1 + `seg_02` Km 01), `0.2.6` (Rev 6.0 Geo + Mobile-Only `.pck`), `0.2.5` (Mobile FPS & Night Lighting).
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF).
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` + Asset-Only Mobile-Only `.pck` DLC on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0008 Rev 6.5` active (9 permanent plugin agents, 5 SOP skills incl. `vietnam-map-production`, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.2.19` Build `45`):** `48.04 MB` (`v0.2.22` Base `assets/` = **`32.91 MB` GREEN** incl. `+1.18 MB` 7 shared Base Traffic GLBs w/ baked `+0 DC` AO quad!)
- **Exported Base Mobile `assets/` Payload (excluding DLC packs):** **`32.91 MB` GREEN** (`100%` offline playable Base with `vn_bluesky_45` + `rt00_test_corridor` + `7` shared `v0.3.0`-ready Traffic GLBs).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json` — `v0.2.22` `seg_01..seg_04` `20.76 km` 5-sector Rev 6.5 + `229` World VN GLBs + `71` PBRs):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.22`, `min_base_version: "0.2.22"`, `depends_on: []`) — **`65,615,520` B (`62.58 MB`)**, `613` runtime-only files (`71` `.etc2.ctex` `22.50 MB`, `229` `.godot/imported/*.scn` `5.78 MB`, `5` baked `.scn` `27.07 MB`, `0` `.s3tc.ctex`, `0` raw `.glb`, `0` raw textures, `0` code/shaders/binaries; SHA-256 `672acb5abb6212b64ad308986f51e412cdf57ebe8e2927e9c349858083f49220`). Organic `.pck` growth permitted for richer scenery realism (`< 1.8 GiB` hard cap; Base forever `< 100 MB GREEN`).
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
6. `Localization` (`res://core/Localization.gd`, `439` VI/EN keys + `8` tips)
7. `UISfx` (`res://core/UISfx.gd`)
8. `MenuBgm` (`res://core/MenuBgm.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `30` Non-Blocking P2s, Full Table in `BUG_LEDGER.md`)
- *Closed in `v0.2.21` (`3/3` recent P2s):* `QA-V0219-P2-02`/`SCEN-v0.2.19-P2-02`, `AUDIT-V0220-P2-01`, `QA-V0220-P2-01`.
- `v0.2.15` (`2`): `QA-V0215-P2-02` (`kit_vn_warehouse_rusty_crane` diagonal boom grazes rear roof), `QA-V0215-P2-04` (`1/210` distant port trailer `(1581.29, -1983.87)` `dy=+0.114 m`; `209/210` flush `<= 7 cm`).
- `v0.2.14` (`4`): `QA-V0214-P2-02` (legacy `v0.2.10` `kit_vn_belt2_neighborhood_block` rooftop tank struts thin at ~40 m), `QA-V0214-P2-03` (headless Windows Server VM WASAPI virtual endpoint note), `SCEN-v0.2.14-P2-01` (Smart Stuck Detector ignores drivable `flat_terrace` `paved_lots` >20 m off mainline), `SCEN-v0.2.14-P2-02` (minor `v0.2.12` Amata inner-curb edge DEM touch + `1` legacy `v0.2.11` decorative verge weed + oblique plaster gable polish).
- `v0.2.12` (`2`): `QA-V0212-P2-01` (minor rooftop AC/tank silhouette behind `hero_honai_garage_bay`), `SCEN-v0.2.12-P2-02` (`10-20 mm` outer-shoulder bridge abutment tangent sliver).
- `v0.2.8` (`1`): `SCEN-v0.2.8-P2-03` (`HudFullRouteMap` overview POI label overlap).
- `v0.2.5` (`3`): `BUG-V025-P2-01`, `SCEN-v0.2.5-P2-02`, `AUDIT-V025-P2-01`.
- `v0.2.0 - v0.2.4` (`8`): `BUG-V024-P2-01`, `BUG-V022-P2-02`, `BUG-V021-P2-02`, `SCEN-v0.2.1-P2-02`, `AUDIT-V020-R3-P2-05`, `BUG-V020-GC-P2-01`, `BUG-V020-R2-P2-03/04`.
- `v0.1.x` (`10`): `BUG-V0125-P2-01`, `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01/03`, `BUG-V017-P2-01`, `BUG-V0112-P2-01`, `SCEN-v0.1.13-P2-01`, `SCEN-v0.1.18-P2-03`, `BUG-V0120-P2-01`, `SCEN-v0.1.22-P2-02`.

---

## 6. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.5`)
1. **NEXT (`v0.2.23` — `BSVN-043`, `seg_04_tanphu_madagui` Km 03):** Đèo Chuối (stitch flush `dy=0.000 m` to locked `n_ml_20760` `[10932.836, 78.5, -15672.803]`, `yaw_rad: -1.025`, closing Sector 5 `seg_04` before Đèo Bảo Lộc `seg_05`).
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Vietnamese Mixed Traffic AI (`world/traffic/`) & Full Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet Expansion (`vn_limousine_24`), Community PNG Livery Manager, Dynamic Weather & Public Market Test (`SideStore .ipa` + Android `.apk`).
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Real-World Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md`
- Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
