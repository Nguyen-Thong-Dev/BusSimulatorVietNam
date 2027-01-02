# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 9 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session (`ADR-0007` + `ADR-0008 Rev 6.6`). Historical logs live in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md` & `ARCHIVE/CHANGELOG_v0.2.md`. Verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.27` (Build `53` — **DONE — 3/3 QA PASS (`PASS_WITH_P2` / `PASS_WITH_P2` / `PASS_WITH_P2`), ready for Founder commit/tag/release** — `BSVN-046` SA_01..03 Engine Universal Ground-Snap, Zero-Float/Zero-Clip Solver & 3-Layer Landscape Depth Overhaul across `seg_01`, `seg_02`, `seg_02b`, `seg_03`; prior published baseline: `v0.2.26` Build `52` Android DLC hotfix & `v0.2.25` Build `51` `.ipa 71.46 MB` + `.apk 105.02 MB`).
- **Latest Completed Milestone (`BSVN-046`, `v0.2.27` Build `53` — DONE 3/3 QA PASS):** Solved root-cause floating/clipping & 265m depth-cliff across `seg_01..seg_03` (`Km 0.00 - 17.52`, preserving locked `n_ml_5200..n_ml_17520`): upgraded `SectorAssetSanitizer.gd` (`491 L`: Universal Ground-Snap on signs/billboards/clutter/barriers/curbs/pylons/fences/grass/Belt-2-3/reeds trusting `lot_grid` `-3.5 m` + `paved_lots` + DEM, tightened `ELEVATED_DECK_PAD_M = 1.2` + deck height guard, `0.95` 4-corner + 4-midpoint slope snap without hard `6.5 m` cap) & `RoadsideVergeScatter.gd` (`499 L`: rendered-mesh `lot_grid` snap + `half_w + 8 m` bridge abutment guard); built `corridor_kit/spatial_solver.py` + CI Gate `[REV67_ZERO_FLOAT_CLIP]` (`0` billboard/wire/prop/fence-vs-bldg/bldg/foliage clips across all 4 sectors, river-carved `_sample_carved_dem_y()` + bridge cliff guard -> `0` deep/cliff reeds, `19/19` `seg_03` rooftops synced, Pass 8A non-hero building grounding fixing `s=12521`, tighter `14 m` Suối Linh channel & split landuse + level shoulder barrier, flush `seg_01` Metro Span 8->9 `0.000 m` step, `3` rural `seg_03` 15F towers replaced, Hồ Trị An twin caisson piers lifted `+2.6 m` + `2` old La Ngà bridge piers, `342+` concrete/urban planter curbs incl. 100% royal/coconut palms, `18` organized parked lot vehicles); created `+4` Stage-22 ultra-light Belt 2-3 depth strips (`1,316` tris, `0.12 MB`, `+0` PBRs -> `248` World VN GLBs, `33/33` foliage `COLOR_0` AO, `361/361` inward-facing `+Z` strips, `VIS 580-660 m`, `SHADOW_OFF`), raised `VIS_RANGE_BUILDINGS_M 265 -> 340 m` & `urban/ql20_shophouse_row 265 -> 335 m` (`330 m` alley/TOE3, `300 m` fence, `85 m` micro-prop) + Day depth fog (`0.00046`, `aerial 0.56`), redrew soft organic `vn_horizon_25d_albedo.png` + tapered open `HorizonMidRibbon` ends (`480 L`, `2` DCs) + `43,355` middle-corridor outer DEM peripheral berm cells (`|lat| >= 125 m`, `0` connector/road creep), sealed urban streetwalls (`140`) & 4-layer KCN corridors (`seg_02` `135L/158R` + `seg_02b` gapless `15.6 m` fences), and verified `42/42` Headless CI + Live Vulkan (`267-272 DC <= 305 / 330.3k <= 335k Prims / fresh 252.1-252.6 MB <= 260 MB`, `2.40 km` no-cheat drive + `21,141` static box sweeps `0` hits, `0` orphans) + `108/108` Studio Guards + `47/47` Corridor Kit.
- **Shipped Baseline (`v0.1.0 - v0.2.24` Build `50` — DONE 3/3 QA):** Playable Base (`vn_bluesky_45` `60.8k` tris, Cockpit v2, 17 t ECAS/ESC, 32-stream audio, 3 Menu BGM tracks, BUSSID x TOE3 UI, `rt00_test_corridor` `4.54 km`) + `rt01_saigon_dalat` `seg_01..seg_04` (`22.92 km`, `14` zones, `57` POIs, locked `n_ml_22920`, `MountainPassMesher.gd`, `1024` photo terrain, `2048` micro-leaf foliage `32/32` AO, `85/85` shaders, `v0.2.23` Rev 6.6 6-Pillar Graphics Overhaul). Full logs: `ARCHIVE/CHANGELOG_v0.1.md` & `ARCHIVE/CHANGELOG_v0.2.md`.
- **Engine, Renderer & Budgets (`GameConstants.gd` / `ADR-0008 Rev 6.6`):** Godot `4.7.2` Forward Mobile (`metal` iOS, `vulkan` Android, `MSAA 2x`, `AgX`, Aniso `8x`, `SSAO/SSIL/SDFGI/VolFog=false`); live Vulkan `medium <= 305 DC / <= 335k Prims (360k hard) / <= 260 MB soft (300 MB hard)` (`high <= 400 DC / <= 360k / 2048 sh`).
- **Distribution & Governance:** Stage A Market Test (SideStore `.ipa` + Android `.apk` + Mobile-Only `.pck`); Stage B App Store / Google Play (`StoreService`) deferred to `v1.0.0+` (`ADR-0006`). `ADR-0001..0008 Rev 6.6` active (9 plugin agents, 5 SOP skills, up to 12 parallel shards, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Base Package (`v0.2.27` Build `53` DONE 3/3 QA PASS; prior published `v0.2.26` B52 / `v0.2.25` B51):** iOS `.ipa` **`71.46 MB`** (`GREEN`) | Android `.apk` **`105.02 MB`** (`< 150 MB`) | Exported Base `assets/` = **`47.22 MB` GREEN** (`100%` offline playable Base: `vn_bluesky_45`, `rt00_test_corridor`, `3` `2K` `.exr` skies, `3` `1024` terrain PBRs, `7` LOD0 Base Traffic GLBs `2.67 MB` + `1024` Auto Atlas).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.27`, `min_base_version: "0.2.27"`, `depends_on: []`) — **`79.33 MB`** (`83,185,748` B, SHA-256 `c64a52bd...`), `661` runtime-only files (`76` `.etc2.ctex`, `248` imported `.scn`, `5` baked `.scn`, `324` `.import`, `8` JSON; `0` `.s3tc`/raw `.glb`/raw textures/code; `< 1.8 GiB` cap).
- **Thresholds & Hygiene:** `GREEN < 100 MB` | `AMBER 100-124 MB` | `RED 125-149 MB` | `HARD FAIL >= 150 MB`. `0.00 MB` staging bloat in `assets/` (use `tools/studio/cleanup_staging.py` for `_staging/`).

---

## 3. Active Autoloads (`project.godot`)
1. `EventBus` (`core/EventBus.gd`)
2. `GameConstants` (`core/GameConstants.gd` — `MAP_STANDARD_REV = "6.6"`)
3. `DataCatalog` (`core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`core/Localization.gd`, `449` VI/EN keys + `8` tips)
7. `UISfx` (`core/UISfx.gd`)
8. `MenuBgm` (`core/MenuBgm.gd`)

---

## 4. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `14` Actionable P2s; `v0.2.27` B53 3/3 QA PASS)
*Full details in `docs/studio/BUG_LEDGER.md`; prior triage audit trail in `docs/studio/ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`.*
1. `AUDIT-V0227-P2-03b` — Add nearest-river `DemTerrainMesher.get_water_y_at(x, z)` before `seg_05+` multi-elevation river sectors (`SectorAssetSanitizer.gd:239`).
2. `QA-V0227-P2-01` — `seg_01 s=1296` `kit_vn_excavator_yard_orange` flat tan pad overhangs ~30 cm on sloped lot right edge.
3. `QA-V0227-P2-03` — High-altitude oblique `s=10350` far-right `HorizonMidRibbon` edge & under-bridge `s=9540` ~200 m off-road canal end-wedge (invisible at driver eye level).
4. `AUDIT-V0226-P2-01` (`SCEN-v0.2.26-P2-01`) — Programmatic duplicate `DLCManager.download_pack()` while downloading should return `ERR_ALREADY_IN_USE` without overwriting `DOWNLOADING` state.
5. `AUDIT-V0226-P2-02` — Align `make_dir_recursive_absolute()` in `DlcVerifier`/`DlcPackMounter`/`DlcManifestLoader` to tolerate `ERR_ALREADY_EXISTS`.
6. `AUDIT-V0225-P2-01` — `v0225_seg01_02_rev66_overhaul.py` imports helpers from historical `v0215_rev64_overhaul.py` (extract to `corridor_kit/` before `seg_05`).
7. `SCEN-v0.2.25-P2-02` (`QA-V0227-P2-02` / `SCEN-v0.2.27-P2-02`) — Dual-sector / 3x restart VRAM reaches `270.6 - 296.4 MB` (`303.2 MB` non-sequential back-jump) vs `260 MB` soft target (fresh-boot `252.1-252.6 MB < 260 MB`, sequential hard cap `<= 300 MB` PASS, `0` orphans).
8. `AUDIT-V0223-P2-04` — Three `2K` `.exr` skies `compress/mode=0` Base size watch (Base `GREEN 47.22 MB`).
9. `UI-FULLMAP-LABELS-P2` — Consolidated `HudFullRouteMap` POI label collision at overview/zoomed views.
10. `BUG-V0112-P2-01` — Resting 1P `SteeringWheel` rim occludes `40-80 km/h` gauge.
11. `BUG-V0120-P2-01` — Cockpit gauge ridge & `Seat_Driver` lower cushion macro bevel polish.
12. `AUDIT-V0125-P2-02` — `1560x720` right-hand steer `hud_scale=1.30` `3 px` safe-area graze.
13. `SCEN-v0.1.25-P2-01` — `1560x720` left-hand steer `hud_scale=1.30` brake slop vs `Btn_Retarder`.
14. `BUG-V0125-P2-01` — `BootSplash` `33 DC` label outline batching (`33 << 350`, `0` leaks).

---

## 5. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.6`)
1. **NEXT (`v0.2.28` — `BSVN-047`, `seg_05_deo_baoloc`):** TT. Đạ M'ri -> Đèo Bảo Lộc stitched flush (`dy=0.000 m`) onto locked `n_ml_22920` (`[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`, `ql20_2lane 13.0 m`), reusing `MountainPassMesher.gd`, Highland Mist & Stage-20 Kit.
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Mixed Traffic AI (`world/traffic/`) & Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet (`vn_limousine_24`), PNG Livery Manager, Dynamic Weather & Public Market Test.
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 6. Quick Pointer Index
- Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Tooling Index -> `tools/README.md`
- Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md` | Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
