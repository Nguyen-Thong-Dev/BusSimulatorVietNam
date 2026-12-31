# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 9 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session (`ADR-0007` + `ADR-0008 Rev 6.6`). Historical logs live in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md` & `ARCHIVE/CHANGELOG_v0.2.md`. Verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.24` (Build `50` — **DONE — RELEASED 3/3 QA** `v0.2.24` SideStore `.ipa 71.46 MB` + Android `.apk 105.02 MB` + Mobile-Only `.pck 74.50 MB` + `chore(studio)` Spring Cleaning & Governance Sync).
- **Latest Milestone (`BSVN-044`, `v0.2.24` Build `50`):** Closed Sector 5 `seg_04_tanphu_madagui` Km 03 Đèo Chuối (`20.76 -> 22.92 km`, `seg_04 = 5.40 km`, `14` selectable zones, `57` POIs, locked `connector_out n_ml_22920`) + Terrain/Foliage/Shader/Macro-Jungle Overhaul: `MountainPassMesher.gd` (`304 L`), bank/pass-aware `DemTerrainMesher.gd`, alt-tracking `HorizonFarRing360`, steep-slope `SectorAssetSanitizer.gd`, photo-real `1024` terrain PBRs (`0` polka-dots) + `2048` micro-leaf foliage atlas (`32/32` foliage `COLOR_0` AO), `240` World VN + `7` Base LOD0 Traffic GLBs + `76` PBRs (`44.08 <= 48.00 MB` VRAM, `34.92 <= 48.00 MB` disk), `+161.5 m` (`10.13%`), `Cầu Cạn` (`52 m`), flush Escape Ramp, LIVE `rest_deochuoi_summit +6h`, Highland Mist (`Y>130 m`), `85/85` prewarmed shaders, `0/0/0/0/0/0/0/0` 5-sector poles/wires/lamps (`523` poles), `40/40` CI, `93/93` Guards, `41/41` Kit, Unanimous 3/3 QA (`226 DC / 328.1k <= 335k Prims / 248.3 MB < 260 MB` VRAM, `6x A`, `0` orphans).
- **Shipped History (`v0.1.0 - v0.2.23`):** Playable Base (`vn_bluesky_45` `60.8k` tris, Cockpit v2, 17 t ECAS/ESC, 32-stream audio, 3 Menu BGM tracks, BUSSID x TOE3 UI, `rt00_test_corridor` `4.54 km`) + `rt01_saigon_dalat` `seg_01..seg_04` Km 01-02 (`20.76 km`) + `v0.2.23` 6-Pillar Graphics Overhaul (`ADR-0008 Rev 6.6`: `3` CC0 `2K` `.exr` HDRIs, Aniso `8x`, `1024/2048` shadows, `vn_arch_weathered_mobile`, `vn_parallax_interior`, `7` LOD0 Traffic GLBs, Height-Splat, Bi-LED cutoff). Full logs: `ARCHIVE/CHANGELOG_v0.1.md` & `ARCHIVE/CHANGELOG_v0.2.md`.
- **Engine, Renderer & Budgets (`GameConstants.gd` / `ADR-0008 Rev 6.6`):** Godot `4.7.2` Forward Mobile (`metal` iOS, `vulkan` Android, `MSAA 2x`, `AgX`, Aniso `8x`, `SSAO/SSIL/SDFGI/VolFog=false`); live Vulkan `medium <= 305 DC / <= 335k Prims (360k hard) / <= 260 MB soft (300 MB hard)` (`high <= 400 DC / <= 360k / 2048 sh`).
- **Distribution & Governance:** Stage A Market Test (SideStore `.ipa` + Android `.apk` + Mobile-Only `.pck`); Stage B App Store / Google Play (`StoreService`) deferred to `v1.0.0+` (`ADR-0006`). `ADR-0001..0008 Rev 6.6` active (9 plugin agents, 5 SOP skills, up to 12 parallel shards, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base (`v0.2.24` Build `50`):** iOS `.ipa` **`71.46 MB`** (`GREEN`) | Android `.apk` **`105.02 MB`** (`< 150 MB`) | Exported Base `assets/` = **`47.22 MB` GREEN** (`100%` offline playable Base: `vn_bluesky_45`, `rt00_test_corridor`, `3` `2K` `.exr` skies, `3` `1024` terrain PBRs, `7` LOD0 Base Traffic GLBs `2.67 MB` + `1024` Auto Atlas).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.24`, `min_base_version: "0.2.24"`, `depends_on: []`) — **`74.50 MB`** (`78,121,344` B), `645` runtime-only files (`76` `.etc2.ctex`, `240` imported `.scn`, `5` baked `.scn`, `0` `.s3tc`/raw `.glb`/raw textures/code; SHA-256 `8da59c0b...`; `< 1.8 GiB` cap).
- **Thresholds & Hygiene:** `GREEN < 100 MB` | `AMBER 100-124 MB` | `RED 125-149 MB` | `HARD FAIL >= 150 MB`. `0.00 MB` staging bloat in `assets/` (use `tools/studio/cleanup_staging.py` for `_staging/`).

---

## 3. Active Autoloads (`project.godot`)
1. `EventBus` (`core/EventBus.gd`)
2. `GameConstants` (`core/GameConstants.gd` — `MAP_STANDARD_REV = "6.6"`)
3. `DataCatalog` (`core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`core/Localization.gd`, `442` VI/EN keys + `8` tips)
7. `UISfx` (`core/UISfx.gd`)
8. `MenuBgm` (`core/MenuBgm.gd`)

---

## 4. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `10` Actionable P2s, Triaged `33 -> 10`)
*Full details in `docs/studio/BUG_LEDGER.md`; triage audit trail (`10` `SUPERSEDED/WONTFIX`, `1` `FIXED` `AUDIT-V025-P2-01`, `3 -> 1` UI merge, `11 -> 1` map consolidation) in `docs/studio/ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`.*
1. `AUDIT-V0224-R4-P2-01` — Terrain `hash21` float32 precision beyond `60-100 km` (fix before `seg_05..08`).
2. `AUDIT-V0223-P2-04` — Three `2K` `.exr` skies `compress/mode=0` Base size watch (Base `GREEN 47.22 MB`).
3. `QA-V0224-R4-P2-01` — Optional wild banana underside AO lift (`0.22 -> 0.34`) & Hairpin-1 saddle polish.
4. `MAP-SEG01-02-OVERHAUL-P2` — Consolidated `11` minor cosmetic `seg_01..seg_02b` items queued for `BSVN-045`.
5. `UI-FULLMAP-LABELS-P2` — Consolidated `HudFullRouteMap` POI label collision at overview/zoomed views.
6. `BUG-V0112-P2-01` — Resting 1P `SteeringWheel` rim occludes `40-80 km/h` gauge.
7. `BUG-V0120-P2-01` — Cockpit gauge ridge & `Seat_Driver` lower cushion macro bevel polish.
8. `AUDIT-V0125-P2-02` — `1560x720` right-hand steer `hud_scale=1.30` `3 px` safe-area graze.
9. `SCEN-v0.1.25-P2-01` — `1560x720` left-hand steer `hud_scale=1.30` brake slop vs `Btn_Retarder`.
10. `BUG-V0125-P2-01` — `BootSplash` `33 DC` label outline batching (`33 << 350`, `0` leaks).

---

## 5. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.6`)
1. **NEXT (`v0.2.25` — `BSVN-045`, `seg_01 - seg_02` Rev 6.6 Overhaul):** Upgrade `seg_01_tphcm_bxmd`, `seg_02_bienhoa_daugay` & `seg_02b_tamhiep_daugiay` (`Km 0.00 - 13.00`, preserving `n_ml_5200..n_ml_13000`) to `v0.2.24` Rev 6.6 terrain, foliage, shophouse & Belt 2-3 fidelity, closing `MAP-SEG01-02-OVERHAUL-P2`.
2. **FOLLOWING (`v0.2.26` — `BSVN-046`, `seg_05_deo_baoloc`):** TT. Đạ M'ri -> Đèo Bảo Lộc stitched flush (`dy=0.000 m`) onto locked `n_ml_22920` (`[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`, `ql20_2lane 13.0 m`), reusing `MountainPassMesher.gd`, Highland Mist & Stage-20 Kit (closing `AUDIT-V0224-R4-P2-01`).
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Mixed Traffic AI (`world/traffic/`) & Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet (`vn_limousine_24`), PNG Livery Manager, Dynamic Weather & Public Market Test.
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 6. Quick Pointer Index
- Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Tooling Index -> `tools/README.md`
- Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md` | Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
