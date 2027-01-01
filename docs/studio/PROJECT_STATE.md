# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 9 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session (`ADR-0007` + `ADR-0008 Rev 6.6`). Historical logs live in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md` & `ARCHIVE/CHANGELOG_v0.2.md`. Verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.26` (Build `52` — **DONE — RELEASED 3/3 QA** — `BUG-V0226-P0-01` Android DLC `INTERNET`/`ACCESS_NETWORK_STATE` permission hotfix, `DLCManager.get_last_error` + VI/EN UI error diagnostics, binary `.pck` `accept_gzip=false` & CI `aapt2` manifest gate; prior baseline: `v0.2.25` Build `51` `.ipa 71.46 MB` + `.apk 105.02 MB` + Mobile-Only `.pck 76.53 MB`).
- **Completed Milestone (`BSVN-045`, `v0.2.25` Build `51` — DONE 3/3 QA PASS: `PASS_WITH_P2` / `PASS` `6x A` / `PASS_WITH_P2`, `0` P0, `0` P1):** Upgraded `seg_01_tphcm_bxmd`, `seg_02_bienhoa_daugay` & `seg_02b_tamhiep_daugiay` (`Km 0.00 - 13.00`, preserving locked `n_ml_5200..n_ml_13000` within `0.000 m`) to `ADR-0008 Rev 6.6` fidelity: `+4` Stage-21 Urban/KCN GLBs (`kit_vn_urban_shophouse_row_a/b`, `kit_vn_ql1a_highway_showroom`, `kit_vn_kcn_rev66_factory_complex` -> `244` World VN + `7` Base LOD0 Traffic GLBs + `76` PBRs `44.08 <= 48.00 MB` VRAM, `36.15 <= 48.00 MB` disk), upgraded `13` urban/KCN GLBs & `foliage_vn_wild_banana_slope_clump` AO lift (`0.22 -> 0.34`), dense biome foliage & `landuse_zones` (`seg_01: 582 bldgs / 116 LU / 1,508 fol / 84 S21`, `seg_02: 279 bldgs / 102 B1 / 0 wall_4m / 72 LU / 1,021 fol / 62 S21`, `seg_02b: 989 bldgs / 124 LU / 1,657 fol / 63 S21`), float32-safe `hash21` (`mod(p, 2048.0)`, `0.1031`) in both terrain splat shaders, `aerial_elev` in `vn_horizon_25d`, `RiverBridgeBuilder` soffit bounce & lowered abutment cap, `DemTerrainMesher` Amata curb fix, `SectorAssetSanitizer` banana snap, Suite 41 (`test_v0225_seg01_02_rev66_overhaul.gd` -> `41` CI suites, Live Vulkan peak `275 DC <= 305 / 328,503 Prims <= 335k / fresh 247.6 MB < 260 MB / stream 270.5 MB <= 300 MB / 0 orphans`), closing `MAP-SEG01-02-OVERHAUL-P2` (`11/11`), `AUDIT-V0224-R4-P2-01` & `QA-V0224-R4-P2-01`.
- **Shipped Baseline (`v0.1.0 - v0.2.24` Build `50` — DONE 3/3 QA):** Playable Base (`vn_bluesky_45` `60.8k` tris, Cockpit v2, 17 t ECAS/ESC, 32-stream audio, 3 Menu BGM tracks, BUSSID x TOE3 UI, `rt00_test_corridor` `4.54 km`) + `rt01_saigon_dalat` `seg_01..seg_04` (`22.92 km`, `14` zones, `57` POIs, locked `n_ml_22920`, `MountainPassMesher.gd`, `1024` photo terrain, `2048` micro-leaf foliage `32/32` AO, `85/85` shaders, `v0.2.23` Rev 6.6 6-Pillar Graphics Overhaul). Full logs: `ARCHIVE/CHANGELOG_v0.1.md` & `ARCHIVE/CHANGELOG_v0.2.md`.
- **Engine, Renderer & Budgets (`GameConstants.gd` / `ADR-0008 Rev 6.6`):** Godot `4.7.2` Forward Mobile (`metal` iOS, `vulkan` Android, `MSAA 2x`, `AgX`, Aniso `8x`, `SSAO/SSIL/SDFGI/VolFog=false`); live Vulkan `medium <= 305 DC / <= 335k Prims (360k hard) / <= 260 MB soft (300 MB hard)` (`high <= 400 DC / <= 360k / 2048 sh`).
- **Distribution & Governance:** Stage A Market Test (SideStore `.ipa` + Android `.apk` + Mobile-Only `.pck`); Stage B App Store / Google Play (`StoreService`) deferred to `v1.0.0+` (`ADR-0006`). `ADR-0001..0008 Rev 6.6` active (9 plugin agents, 5 SOP skills, up to 12 parallel shards, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Base Package (`v0.2.26` Build `52` 3/3 QA PASS; prior published `v0.2.25` B51):** iOS `.ipa` **`71.46 MB`** (`GREEN`) | Android `.apk` **`105.02 MB`** (`< 150 MB`) | Exported Base `assets/` = **`47.22 MB` GREEN** (`100%` offline playable Base: `vn_bluesky_45`, `rt00_test_corridor`, `3` `2K` `.exr` skies, `3` `1024` terrain PBRs, `7` LOD0 Base Traffic GLBs `2.67 MB` + `1024` Auto Atlas).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.25`, `min_base_version: "0.2.25"`, compatible with Base `0.2.26`, `depends_on: []`) — **`76.53 MB`** (`80,242,712` B), `653` runtime-only files (`76` `.etc2.ctex`, `244` imported `.scn`, `5` baked `.scn`, `320` `.import`, `8` JSON; `0` `.s3tc`/raw `.glb`/raw textures/code; SHA-256 `a5717319...`; `< 1.8 GiB` cap).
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

## 4. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `11` Actionable P2s; Closed `BUG-V0226-P0-01` in `v0.2.26` B52 3/3 QA PASS)
*Full details in `docs/studio/BUG_LEDGER.md`; prior triage audit trail in `docs/studio/ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`.*
1. `AUDIT-V0226-P2-01` (`SCEN-v0.2.26-P2-01`) — Programmatic duplicate `DLCManager.download_pack()` while downloading should return `ERR_ALREADY_IN_USE` without overwriting `DOWNLOADING` state (unreachable from `DlcManagerDialog` UI).
2. `AUDIT-V0226-P2-02` — Align `make_dir_recursive_absolute()` in `DlcVerifier`/`DlcPackMounter`/`DlcManifestLoader` to also tolerate `ERR_ALREADY_EXISTS` like `DlcDownloader`.
3. `AUDIT-V0225-P2-01` — `v0225_seg01_02_rev66_overhaul.py` imports helpers from historical `v0215_rev64_overhaul.py` (extract to `corridor_kit/` before `seg_05`).
4. `SCEN-v0.2.25-P2-02` — Dual-sector overlap VRAM `271.0-286.7 MB` vs `260 MB` soft target during rapid streaming (fresh-boot `244.8 MB < 260`, hard cap `<= 300 MB` PASS).
5. `AUDIT-V0223-P2-04` — Three `2K` `.exr` skies `compress/mode=0` Base size watch (Base `GREEN 47.22 MB`).
6. `UI-FULLMAP-LABELS-P2` — Consolidated `HudFullRouteMap` POI label collision at overview/zoomed views.
7. `BUG-V0112-P2-01` — Resting 1P `SteeringWheel` rim occludes `40-80 km/h` gauge.
8. `BUG-V0120-P2-01` — Cockpit gauge ridge & `Seat_Driver` lower cushion macro bevel polish.
9. `AUDIT-V0125-P2-02` — `1560x720` right-hand steer `hud_scale=1.30` `3 px` safe-area graze.
10. `SCEN-v0.1.25-P2-01` — `1560x720` left-hand steer `hud_scale=1.30` brake slop vs `Btn_Retarder`.
11. `BUG-V0125-P2-01` — `BootSplash` `33 DC` label outline batching (`33 << 350`, `0` leaks).

---

## 5. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.6`)
1. **SHIPPED (`v0.2.26` Build `52` — `BUG-V0226-P0-01`, DONE — RELEASED 3/3 QA):** Android APK DLC download hotfix (`permissions/internet=true` + `permissions/access_network_state=true`, CI `aapt2` gate, `static_audit.py` guard, `accept_gzip=false`, `DLCManager.get_last_error` & VI/EN UI diagnostics; `41/41` CI, `106/106` Guards, `29/29` Live Vulkan captures inspected).
2. **NEXT (`v0.2.27` — `BSVN-046`, `seg_05_deo_baoloc`):** TT. Đạ M'ri -> Đèo Bảo Lộc stitched flush (`dy=0.000 m`) onto locked `n_ml_22920` (`[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`, `ql20_2lane 13.0 m`), reusing `MountainPassMesher.gd`, Highland Mist & Stage-20 Kit.
3. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Mixed Traffic AI (`world/traffic/`) & Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet (`vn_limousine_24`), PNG Livery Manager, Dynamic Weather & Public Market Test.
4. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 6. Quick Pointer Index
- Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Tooling Index -> `tools/README.md`
- Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md` | Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
