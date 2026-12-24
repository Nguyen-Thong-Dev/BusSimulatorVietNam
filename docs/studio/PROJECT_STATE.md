# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` first at the start of every session to understand the entire project in seconds without context loss. Updated at the end of every milestone and mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.1.17` (iOS Build `14` / Android `versionCode 14` — **DONE**, Unanimous 3-Pillar Read-Only QA Sign-Off: `PASS_WITH_P2` / `PASS` / `PASS_WITH_P2`)
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` default `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF)
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0007` active (9 permanent plugin agents, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.1.16` in `apps.json`):** `39.38 MB` (`41,297,230` bytes; `v0.1.17` code-only modular refactor stays virtually identical)
- **Exported Mobile `assets/` Payload (excluding `packs/`):** `17.85 MB` (`est_base ~ 42.85 MB`)
- **Current DLC Traffic Light Status:** **GREEN (`< 100 MB`)**
  - `GREEN`: `< 100 MB` | `AMBER`: `100 - 124 MB` | `RED`: `125 - 149 MB` (mandatory `.pck` offload) | `HARD FAIL`: `>= 150 MB`
- **DLC Infrastructure Status (SHIPPED in `v0.1.17`):** Real Asset-Only `.pck` `DLCManager` (`core/dlc/*`: `64 KiB` streaming download, `1 MiB` chunked `SHA-256`, `<= 1.8 GiB` cap, `1.25x` free-space check, rollback-safe atomic install, `load_resource_pack(..., false)`) + `tools/pipeline/build_dlc_packs.py` (deterministic PCK v2 packer & Asset-Only gate). Verified live on Vulkan mounting a real `.pck` that dynamically adds a new bus into `MainMenu` 3D Garage.
- **Asset Staging Hygiene (CLEAN in `v0.1.17`):** `0.00 MB` staging bloat inside `assets/models/buses/staging/` (only `.gdignore` sentinel remains; `71.94 MB` / `94` files preserved locally in gitignored `_staging/bluesky_45/` with `.gdignore` + `export_presets.cfg` exclusion).

---

## 3. Active Production Features (Shipped & QA-Verified through `v0.1.17`)
- **Domain-Modular Architecture & Content Registry (`v0.1.17`):**
  - **0 grandfathered monoliths remain (`GRANDFATHERED_LINE_CAPS = {}`):** All 9 legacy monoliths refactored into Thin Facades (`< 400` L for primary orchestrators, `<= 497` L for bonus facades) + `47` focused domain submodules (`<= 689` L max, `0` circular preloads, `0` leaks).
  - **100% Data-Driven `DataCatalog` (`core/registry/*`):** Dynamic bus/route/economy/traffic registry + automatic `EventBus.dlc_pack_status_changed` overlay refresh. `BootSplash`, `MainMenu`, and `RoadBuilder` discover buses/routes dynamically.
  - **Domain-Tiered Automated Tests:** `tests/smoke/test_core_smoke.gd` (`230 ms`), `tests/domains/test_dlc_registry.gd`, `tests/domains/test_architecture_facades.gd` wired alongside historical `tests/audit/test_wave0..4*.gd` (`8/8` suites = `141/141 PASS` in CI).
- **Playable Fleet & Route:**
  - `vn_bluesky_45` (**BlueSky 45 Touring**, `49.7k` tris, `16` mats, `MultiMesh` seats/curtains `134 -> 5` DC, `45` seat anchors, 2K BUSSID PNG livery, pantograph front door, 6 luggage hatches, ECAS kneeling).
  - `rt00_test_corridor` (`4.54 km` closed 4-zone loop, pre-baked 16-subchunk `.scn` cache `2.32 MB`, mounts in `175 ms`).
- **Physics, Graphics & Commercial BUSSID UI/UX (`v0.1.13 - v0.1.16`, 100% Parity Verified in `v0.1.17`):**
  - `12.8t - 17.2t` heavy coach physics, polytropic ECAS (`1.00-1.21 Hz`), speed-sensitive Ackermann + `ESC`, 10-bar air brakes + 3-level zero-heat Retarder, `0`-DC road micro-profile; `AgX` neutral cabin lighting (`-92.6%` blue cast), 4-mode live AA; Banana-3 `BootSplash` (`18` DC, `57/57` shaders `0` cold misses), `MainMenu` 2.5D Garage (`75` DC), 5-tab `SettingsModal`, `PauseMenu`, BUSSID `DrivingHUD` + 2D Mini-Map + Eye-Slash mode, VI/EN `Localization` (`147` keys + `8` tips), `UISfx` + `AudioManager` (`0` leaks).
- **Measured Live Forward Mobile Vulkan Performance (`v0.1.17`):**
  - `BootSplash`: `18` DC | `MainMenu`: `75` DC (`< 80`) | `Main` 1P Driving: `76-102` DC / Peak `125-139 << 350` DC | 1P Prims: `176k-199k <= 280k` | 720p VRAM: `175-207.9 MB <= 210 MB` | `0` ObjectDB/Resource/Orphan leaks.

---

## 4. Active Autoloads (`project.godot`)
1. `EventBus` (`res://core/EventBus.gd`)
2. `GameConstants` (`res://core/GameConstants.gd`)
3. `DataCatalog` (`res://core/DataCatalog.gd` -> `core/registry/*`)
4. `ProfileState` (`res://core/ProfileState.gd`, `SAVE_VERSION = 3`)
5. `DLCManager` (`res://core/DLCManager.gd` -> `core/dlc/*`)
6. `Localization` (`res://core/Localization.gd`)
7. `UISfx` (`res://core/UISfx.gd`)

---

## 5. Open Non-Blocking `P2` Backlog (`0` P0, `0` P1)
- Pre-existing (`BUG_LEDGER.md`): `BUG-V017-P2-01` (Godot 4.7.2 Vulkan 7 Texture RID exit warning, `0` leaks), `BUG-V0112-P2-01`, `BUG-V0113-P2-01`, `SCEN-v0.1.13-P2-01`.
- Logged in `v0.1.17` QA (easy polish in `v0.2.0`): `AUDIT-V0117-P2-01` (`build_dlc_packs.py --use-godot` PS5.1 array arg), `AUDIT-V0117-P2-03` (`Main.gd`/`HudMiniMap2D.gd` consume dynamic `route_id`), `SCEN-v0.1.17-P2-01` (reset `current_gear=1` on rescue), `SCEN-v0.1.17-P2-02` (remove unused `template_livery_path` from `BusRegistry` preload to reclaim ~5 MB VRAM).

---

## 6. Next Priority Milestones (`ROADMAP.md`)
1. **NEXT — `v0.2.0` (`BSVN-020`):** Vietnamese Mixed Traffic AI (`world/traffic/`: motorbikes, cars, trucks, traffic lights), BOT Toll Gates, Terminal Boarding using `45` seat anchors & VND Economy (`world/economy/`).
2. **UPCOMING — `v0.3.0` (`BSVN-030`):** Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Multi-Tone VN Air Horns & Dynamic Rain/Fog Weather (split `EnvironmentLighting.gd` before expanding weather).
3. **UPCOMING — `v0.4.0` (`BSVN-040`):** Signature Route `rt01_saigon_dalat` (QL20 Bao Loc Pass - Da Lat) via Asset-Only `.pck` DLC + Public Stage A Market Test (`SideStore .ipa` + `Android .apk`).

---

## 7. Quick Pointer Index
- Exact folder & 47-submodule map -> `docs/studio/ARCHITECTURE_MAP.md`
- Sharded contracts -> `docs/studio/TECH_CONTRACTS.md` & `docs/studio/contracts/*.md`
- Active Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
