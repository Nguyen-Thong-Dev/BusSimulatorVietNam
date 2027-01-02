# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 9 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` + `docs/studio/MAP_PRODUCTION_STANDARD.md` first at the start of every session (`ADR-0007` + `ADR-0008 Rev 6.6`). Historical logs live in `docs/studio/ARCHIVE/PROJECT_STATE_v0.1_v0.2.4.md` & `ARCHIVE/CHANGELOG_v0.2.md`. Verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.2.28` (Build `54` — **DONE — 4/4 QA PASS (`BSVN-047` `seg_05_deo_baoloc` Km 01 + Studio v2 Anti-Bloat + 100% Mobile-Only Runtime Unification & 4-Pillar QA Gate)**; prior shipped baseline: `v0.2.27` Build `53` `BSVN-046` DONE 3/3 QA PASS, `v0.2.26` Build `52`, `v0.2.25` Build `51` `.ipa 71.46 MB` + `.apk 105.02 MB`).
- **Latest Completed (`BSVN-047` + Studio v2 + 100% Mobile-Only & 4-Pillar QA Upgrade, `v0.2.28` Build `54` — DONE — 4/4 Unanimous QA PASS [`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2` / `PASS_WITH_P2`], `0` P0, `0` P1):**
  - **Map (`seg_05_deo_baoloc` Km 01):** Opened Sector 6 (`s = 22,920 -> 24,580 m`, `+1.66 km`, `rt01 = 24.58 km`, `6` sectors, `15` selectable zones incl. Zone #15 `deo_baoloc_foot`, `62` POIs, locked `connector_out n_ml_24580` `[13127.139, 254.0, -18085.568]`, `yaw_rad: -1.409`, `pass_2lane 10.6 m`), retiring `seg_04`'s temporary frontier turnaround cleanly (`dy = 0.000 m`): Stage A `44` Google Street View `1024x576` (`16/16` SHA-256) + Esri `z18` + `350` footprints; Engine Foundation closing `AUDIT-V0227-P2-03b` (`get_water_y_at(x, z)`, adaptive `20 m` ridge `DemFarVistaSkirt`, 4-corner steep slope/pylon/shrub/verge snap), `AUDIT-V0225-P2-01` (`corridor_kit/asset_bounds.py`), 2-tier Highland Mist (`260-620 m`), abyss-proof `HorizonFarRing360` + `vn_valley_mist.gdshader` (`ShaderPrewarmer 86/86`), `+5` Stage-23A PBRs (`81/81` = `47.25 <= 64.00 MB` VRAM pool expanded from `seg_05+` with Per-Sector VRAM Guard `<= 44/50 MB` single, `<= 48/54 MB` pair -> `seg_05` `25.08 MB` static / `27.92 MB` baked) + `+6` GLBs (`254` World VN GLBs), LIVE `fuel_damri_ql20` & `rest_chan_deo_baoloc +6h`, `Cầu Đạ M'Rê` (`42 m`) over `Suối Đạ M'Rê` (`218 m`, `28/28` reeds), `251` carpets, `unc=0`, Mobile-Only `.pck 81.75 MB` (`85,717,064` B, `685` files, `266bb090...`).
  - **100% Mobile-Only Runtime, 4-Pillar QA Gate & Studio v2:** Unified all runtime graphics/input strictly to Mobile profile (`medium` default, `0.60/0.70/0.80` scales, `1024` shadow, `160x320 /3` mirrors, `GameConstants.allow_dev_desktop_input()`, `0` PC hints in VI/EN, Dave Hoskins `vn_horizon_25d`), added `core/MobileSafeArea.gd` (`119 L`) & `ui/hud/HudFullMapLabelPlacer.gd` (`177 L`) permanently closing **`AUDIT-V0125-P2-02`**, **`SCEN-v0.1.25-P2-01`**, and **`UI-FULLMAP-LABELS-P2`** (`32/32` 4-aspect UI matrix `0` overlaps); upgraded QA to **4 Independent Read-Only Pillars (`ADR-0004 Rev 3` + `ADR-0005 Rev 2`)** adding **`qa-visual-world-inspector`** (Pillar 4), reusable `tools/qa/*` harnesses (`0 B` in APK/IPA), stdlib `[AUDIO_DSP]` & `[SHADER_PORTABILITY]`/`[MOBILE_ONLY_GUARD]` CI guards, Studio v2 Python Thin Facades + `Localization.gd` JSON (`155 L`), `44/44` CI (`132/132` Guards, `54/54` Kit); verified Live Vulkan 5-state (`190-244 DC / 202-299k / 231.6-236.8 MB`), 3x VRAM Soak (`268.2 MB <= 300 MB`), GLES3 Android smoke (`0` shader errs), Audio/DSP (`40` refs PASS), S1..S7 + **S5b Cold-Start DLC HTTP Hot-Mount (`81.75 MB`, `0` restart)**, and `1,808`-object 3D rendered-mesh raycast sweep (**`0` P1**, `max_float=0.217 m <= 0.25 m`, `0` orphans, `36/36` Live PNGs dual-inspected by QA + Producer).
- **Shipped Baseline (`v0.1.0 - v0.2.27` Build `53` — DONE 3/3 QA):** Playable Base (`vn_bluesky_45` `60.8k` tris, Cockpit v2, 17 t ECAS/ESC, 32-stream audio, 3 Menu BGM tracks, BUSSID x TOE3 UI, `rt00_test_corridor` `4.54 km`) + `rt01_saigon_dalat` `seg_01..seg_04` (`22.92 km`, `v0.2.27` B53 SA_01..03 Engine Ground-Snap, `spatial_solver.py`, `[REV67_ZERO_FLOAT_CLIP]` & 3-Layer Depth Overhaul, `MountainPassMesher.gd`, `1024` photo terrain, `2048` micro-leaf foliage, `v0.2.23` Rev 6.6 6-Pillar Graphics Overhaul). Full logs: `ARCHIVE/CHANGELOG_v0.1.md` & `ARCHIVE/CHANGELOG_v0.2.md`.
- **Engine, Renderer & Budgets (`GameConstants.gd` / `ADR-0008 Rev 6.6`):** Godot `4.7.2` **100% Mobile-Only Runtime** (`metal` iOS, `vulkan`/`opengl3` Android, `MSAA 2x`, `AgX`, Aniso `8x`, `SSAO/SSIL/SDFGI/VolFog=false`, `1024` shadow); live Vulkan `medium (0.70) <= 305 DC / <= 335k Prims (360k hard) / <= 260 MB soft (300 MB hard)` (`high (0.80) <= 400 DC / <= 360k`).
- **Distribution & Governance:** Stage A Market Test (SideStore `.ipa` + Android `.apk` + Mobile-Only `.pck`); Stage B App Store / Google Play (`StoreService`) deferred to `v1.0.0+` (`ADR-0006`). `ADR-0001..0008 Rev 6.6` active (**`10` plugin agents**: `6` production + **`4`-Pillar Read-Only QA** veto, `5` SOP skills, up to `12` parallel shards, Single Blender MCP lock).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Base Package (`v0.2.28` Build `54` DONE 4/4 QA; prior published `v0.2.27` B53 / `v0.2.26` B52 / `v0.2.25` B51):** iOS `.ipa` **`71.46 MB`** (`GREEN`) | Android `.apk` **`105.02 MB`** (`< 150 MB`) | Exported Base `assets/` = **`47.22 MB` GREEN** (`100%` offline playable Base: `vn_bluesky_45`, `rt00_test_corridor`, `3` `2K` `.exr` skies, `3` `1024` terrain PBRs, `7` LOD0 Base Traffic GLBs `2.67 MB` + `1024` Auto Atlas).
- **Asset-Only Mobile-Only Route DLC (`dlc_manifest.json`):** **`pack_rt01_saigon_dalat.pck`** (`v0.2.28`, `min_base_version: "0.2.28"`, `depends_on: []`) — **`81.75 MB`** (`85,717,064` B, SHA-256 `266bb090...`), `685` runtime-only files (`81` `.etc2.ctex`, `254` imported `.scn`, `6` baked `.scn`, `335` `.import`, `9` JSON; `0` `.s3tc`/raw `.glb`/raw textures/code; `< 1.8 GiB` cap).
- **Thresholds & Hygiene:** `GREEN < 100 MB` | `AMBER 100-124 MB` | `RED 125-149 MB` | `HARD FAIL >= 150 MB`. `0.00 MB` staging bloat in `assets/` (use `tools/studio/cleanup_staging.py` for `_staging/`).

---

## 3. Active Autoloads (`project.godot`)
1. `EventBus` (`core/EventBus.gd`)
2. `GameConstants` (`core/GameConstants.gd` — `MAP_STANDARD_REV = "6.6"`)
3. `DataCatalog` (`core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`core/Localization.gd` `155 L` -> `data/locales/{vi,en}.json`, `450` VI/EN keys + `8` tips)
7. `UISfx` (`core/UISfx.gd`)
8. `MenuBgm` (`core/MenuBgm.gd`)

---

## 4. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `13` Actionable P2s; closed `AUDIT-V0125-P2-02`, `SCEN-v0.1.25-P2-01`, `UI-FULLMAP-LABELS-P2`, `AUDIT-V0227-P2-03b` & `AUDIT-V0225-P2-01` in `v0.2.28`)
*Full details in `docs/studio/BUG_LEDGER.md`; prior triage audit trail in `docs/studio/ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`.*
1. `VIS-QAV4-P2-01` — Subtle far-right ridge-crest step above mid-slope carpets on `seg_05 s=24485` valley vista (`vis_360_valley_vista.png`).
2. `VIS-QAV4-P2-03` — Minor concrete slab texture transition seam under parked pickup at `seg_05 s=23373`.
3. `QA-QAV4-P2-02` — Constant `7` Vulkan Texture RIDs logged at `--script` shutdown (pre-existing, non-scaling across 3x cycles, `orphan_delta = 0`).
4. `SCEN-v0.2.28-P2-01` — `seg_05` Km 01 upper basalt cliff crest (`SB s=24470`) faint foliage card tip & temporary frontier turnaround square dirt shoulder corners (auto-retires in `v0.2.29` `BSVN-047b`).
5. `QA-V0227-P2-01` — `seg_01 s=1296` `kit_vn_excavator_yard_orange` flat tan pad overhangs ~30 cm on sloped lot right edge.
6. `QA-V0227-P2-03` — High-altitude oblique `s=10350` far-right `HorizonMidRibbon` edge & under-bridge `s=9540` ~200 m off-road canal end-wedge (invisible at driver eye level).
7. `AUDIT-V0226-P2-01` (`SCEN-v0.2.26-P2-01`) — Programmatic duplicate `DLCManager.download_pack()` while downloading should return `ERR_ALREADY_IN_USE` without overwriting `DOWNLOADING` state.
8. `AUDIT-V0226-P2-02` — Align `make_dir_recursive_absolute()` in `DlcVerifier`/`DlcPackMounter`/`DlcManifestLoader` to tolerate `ERR_ALREADY_EXISTS`.
9. `SCEN-v0.2.25-P2-02` (`QA-V0227-P2-02` / `SCEN-v0.2.27-P2-02`) — Dual-sector / 3x restart VRAM reaches `268.2 - 296.4 MB` (`303.2 MB` non-sequential back-jump) vs `260 MB` soft target (fresh-boot `217.5 - 236.8 MB < 260 MB`, sequential hard cap `<= 300 MB` PASS, `0` orphans).
10. `AUDIT-V0223-P2-04` — Three `2K` `.exr` skies `compress/mode=0` Base size watch (Base `GREEN 47.22 MB`).
11. `BUG-V0112-P2-01` — Resting 1P `SteeringWheel` rim occludes `40-80 km/h` gauge.
12. `BUG-V0120-P2-01` — Cockpit gauge ridge & `Seat_Driver` lower cushion macro bevel polish.
13. `BUG-V0125-P2-01` — `BootSplash` `33 DC` label outline batching (`33 << 350`, `0` leaks).

---

## 5. Next Priority Milestones (`ROADMAP.md` & `ADR-0008 Rev 6.6`)
1. **NEXT (`v0.2.29` — `BSVN-047b`, `seg_05_deo_baoloc` Km 02):** Hạ Đèo Bảo Lộc & Thác Đá Bàn / Chuỗi Cua Tay Áo 1 (`s = 24,580 -> 26,180 m`, `+1.60 km`) stitched flush (`dy=0.000 m`) onto locked `n_ml_24580` (`[13127.139, 254.0, -18085.568]`, `yaw_rad: -1.409`, `pass_2lane 10.6 m`), followed sequentially by `km03` (`v0.2.30`) & `km04` (`v0.2.31` Đỉnh Đèo `850 m`).
2. **UPCOMING (`v0.3.0` -> `v0.4.0`):** Mixed Traffic AI (`world/traffic/`) & Passenger Boarding / VND Economy (`world/economy/`); 3D Garage & Fleet (`vn_limousine_24`), PNG Livery Manager, Dynamic Weather & Public Market Test.
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT, modular Vietnam `.pck` expansions (`rt02..rt04`).

---

## 6. Quick Pointer Index
- Map Standard & `connector_out` -> `docs/studio/MAP_PRODUCTION_STANDARD.md` & `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md`
- Folder & Submodule Map -> `docs/studio/ARCHITECTURE_MAP.md` | Tooling Index -> `tools/README.md`
- Sharded Contracts -> `docs/studio/TECH_CONTRACTS.md` | Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
