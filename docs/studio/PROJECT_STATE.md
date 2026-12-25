# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` first at the start of every session to understand the entire project in seconds without context loss. Updated at the end of every milestone and mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.1.23` (iOS Build `20` / Android `versionCode 20` — **DONE**: Wave 3 Contextual Onboarding Hints, PauseMenu Pro & Photo Mode, Interactive Full-Screen Route Map & QCVN Speed Limit HUD + Odometer; Unanimous Round 2 3-Pillar Read-Only QA Sign-Off **`PASS` / `PASS` / `PASS`**)
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` default `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF)
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0007` active (9 permanent plugin agents, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.1.20` in `apps.json`):** `43.40 MB` (`45,512,354` bytes)
- **Exported Mobile `assets/` Payload (excluding `packs/`):** `27.96 MB` (`est_base ~ 52.96 MB`)
- **Current DLC Traffic Light Status:** **GREEN (`< 100 MB`)**
  - `GREEN`: `< 100 MB` | `AMBER`: `100 - 124 MB` | `RED`: `125 - 149 MB` (mandatory `.pck` offload) | `HARD FAIL`: `>= 150 MB`
- **DLC Infrastructure Status (SHIPPED in `v0.1.17`):** Real Asset-Only `.pck` `DLCManager` (`core/dlc/*`: `64 KiB` streaming download, `1 MiB` chunked `SHA-256`, `<= 1.8 GiB` cap, `1.25x` free-space check, rollback-safe atomic install, `load_resource_pack(..., false)`) + `tools/pipeline/build_dlc_packs.py` (deterministic PCK v2 packer & Asset-Only gate). Verified live on Vulkan mounting a real `.pck` that dynamically adds a new bus into `MainMenu` 3D Garage.
- **Asset Staging Hygiene (CLEAN in `v0.1.17`):** `0.00 MB` staging bloat inside `assets/models/buses/staging/` (only `.gdignore` sentinel remains; `71.94 MB` / `94` files preserved locally in gitignored `_staging/bluesky_45/` with `.gdignore` + `export_presets.cfg` exclusion).

---

## 3. Active Production Features (Shipped & QA-Verified through `v0.1.23`)
- **Wave 3 — Contextual Onboarding Hints, `PauseMenu` Pro & Photo Mode, Interactive Full-Screen Route Map & QCVN Speed Limit HUD + Odometer (`v0.1.23` — `BSVN-0123`):**
  - **Contextual Onboarding Hints (`ui/hud/HudOnboardingHints.gd` `316` L, `core/ProfileSerializer.gd` `276` L, `core/ProfileState.gd` `530` L):** 5-hint progressive first-run flow (`engine_start`, `release_park_shift_d`, `cockpit_3d_switches`, `recenter_tap`, `mountain_retarder`) persisted in `ProfileState.onboarding_hints_done` (survives `reset_settings_only()`, cleared by `wipe_save_and_reset()`) + reactive immobile-gas reminder toast; `4` DC visible / `0` DC hidden, `0.0 px²` overlap on `1280x720` & `1560x720`.
  - **`PauseMenu` Pro & Full Photo Mode (`ui/PauseMenu.gd` `353` L, `ui/pause/{TripSessionTracker,PauseTripSummary,PhotoModeController}.gd`, `scenes/main/MainRescueAndTrip.gd` `139` L, `scenes/Main.gd` `716` L):** Exact `552x536` `PauseCard` with 4-metric live **Trip Summary** (`Trip km/mi`, `Fuel Used L`, `Coach Health %`, `Infractions`), **`Chạy Lại Từ Đầu` (Restart Trip)** resetting pose, engine/gear/brake/doors/lights/wipers/odometer/violations cleanly, direct-viewport-centered **`ConfirmGarageDialog`**, and full **Photo Mode** (`+0` extra `SubViewport`s, 35-frame verified `0.000000m` physics freeze, 360-deg anti-clip orbit/height/zoom/FOV, continuous Time + post-draw `EnvironmentLighting.flush_pending_sky_refresh()`, Dry/Wet, Lights/Cabin/Door toggles w/ `BusController.step_photo_mode_animation()`, Hide UI, real UI-free PNG saved to `user://screenshots/`).
  - **Interactive Full-Screen Route Map (`ui/hud/HudFullRouteMap.gd` `478` L, `ui/hud/HudMiniMap2D.gd` `365` L, `data/routes/rt00_test_corridor.json`):** Tap Mini-Map to open paused interactive full-route overlay (pan/pinch/zoom `0.6x..4.5x`, zone-colored spline, QCVN speed limit badges, `5` bilingual POIs + graceful DLC fallback synthesis for routes without `pois`, live bus arrow, tap-to-pin waypoint without teleport mirrored live onto `HudMiniMap2D` diamond).
  - **QCVN Speed Limit Sign, Overspeed Alert, Low-Fuel/Damage Warnings & Trip Odometer (`ui/hud/HudSpeedSignOdometer.gd` `265` L, `ui/hud/HudTopCluster.gd` `708` L, `ui/hud/HudLayout.gd` `664` L, `core/Localization.gd` `503` L `351` VI/EN keys):** Circular QCVN P.127 sign (`30/50/50/80` & live `mph`) + compact `Trip X.X km/mi` badge docked left of `rect_cluster_pill` (`DrivingHUD 27-31 <= 32` DC), overspeed alert (`> limit + 5 km/h` + infraction logged when `realism_traffic_fines == true`), `< 15%` Low-Fuel & `< 40%` Heavy-Damage visual warnings, and auto-shrinking/2-line-wrapping `rect_banner` (`0` clipping even on 68-char stress toasts).
  - **Verification & Measured Live Vulkan Performance (`v0.1.23`):** `14/14` CI suites = **`223/223 PASS`** (`test_v0123_onboarding_photo_map.gd` `12/12` Headless & Live Vulkan, `test_architecture_facades.gd` `27/27`, all core Thin Facades `< 400` L, `71/71` submodules), `static_audit.py` `0` errors (`207` files, `106` GDScripts, `351` VI/EN keys, `27.96 MB GREEN`), `test_studio_guards.py` `17/17`, `verify_bus_asset.py` `27/27`, `Main` Peak `177 << 350` DC (`HUD 27-31 <= 32` DC, `ConfirmGarage 68-74` DC, `FullMap 86-90` DC, `PhotoMode 148-152` DC `+0` SubViewports), `133k-196k <= 280k` Prims, Direct 720p VRAM `185.0-191.0 <= 210 MB`, `3x MainMenu<->Main` plateau `188.23 MB` (`0.00 MB` drift), `0` ObjectDB/Resource/Orphan leaks (`49/49` R1+R2 Live Vulkan PNGs inspected via `read_file` by QA + Producer).
- **Wave 2 — Scrollable 5-Tab `SettingsModal` Overhaul, Dynamic Day/Night Cycle, Granular Graphics & `MainMenu` DLC Pack Manager UI (`v0.1.22` — `BSVN-0122`, full details in `SPRINT_BOARD.md`):**
  - Converted all 5 settings tabs to smooth vertical `ScrollContainer`s (`ui/SettingsModal.gd` `398` L) + 4 sculpted sub-modals (`SettingsSubModals.gd` `426` L: Controls Guide, Credits/Privacy, Reset Settings, 2-Step Reset Save; `AboutPrivacy 79 DC`), Auto-Center Speed, Pedal Sensitivity, Gyro Invert/Calibrate `0°`, `Realistic/Basic/Custom` rule toggles, `km/h <-> mph` (synced to HUD, Cruise & 3D LCD), 100% dynamic non-45-seat bus specs/load presets, `HUD Opacity`, `Traffic Density`, live `Shadows` (`off/low/high`), `Draw Distance` (`260/420/620 m`), `Resolution Scale` (`70-100%`, `-16.3 MB` VRAM @ `70%`), `0`-extra-DC corner `FPS` counter, continuous Dynamic Day/Night (`24h = 24m`, 1-frame throttled sky swap), closed `AUDIT-V0121-P2-05` (`24/24` `0 px²` overlap), and added `MainMenu` `DlcManagerDialog.gd` (`447` L, live `PCKPacker` mount/delete, `MainMenu 69 < 80` DC).
- **Wave 1 — Tech Debt Cleanup, Modular AV/HUD Splits, Mobile OS Lifecycle & Core Driving Realism (`v0.1.21` — `BSVN-0121`, full details in `SPRINT_BOARD.md`):**
  - Closed 5 legacy debt items (`template_livery_path` VRAM `-16 MB` VMA, dynamic `route_id` via `DataCatalog.load_route_detail()`, rescue gear `D1`, `build_dlc_packs.py --use-godot`, night cabin lighting `+2.95x` shadowless `+0` DC); split `EnvironmentLighting` (`383` L), `AudioManager` (`377` L, `14` WAVs), `BusController` (`309` L), `HudActionClusters` (`478` L) + `HudActionInput` (`488` L `WeakRef`); shipped Mobile Auto-Pause + Android Back, per-`bus_id` persistent `fuel_ratio` & `integrity_ratio` (`SAVE_VERSION = 3`) + Garage Refuel/Repair & Emergency Service, smart anti-stuck rescue, Cold-Start Ignition (`OFF->CRANKING->RUNNING`), Cruise Control PI (`>= 25 km/h`), layer/normal-filtered collision SFX/shake/damage (`0` phantom washboard hits), Auto-Cancel Turn Signal, Hold-to-Flash High Beam (`NHÁY`), and Auto Reverse Cam PiP (`CAMERA LÙI`, `0` DC forward).
- **Prior Shipped Milestones (`v0.1.12 - v0.1.20`, full details in `SPRINT_BOARD.md` & `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`):**
  - **`v0.1.20` (Cockpit v2 Realism):** Stitched leather steering wheel (`7,872` tris), two-tone OEM grained dash w/ `2.5mm` shut-lines & baked AO, A-pillar trim, quilted leather `Seat_Driver`, `mat_cpv2_*` pass-through (`vn_bluesky_45.glb` `60.6k` tris, `19` mats, `17` square PoT VRAM textures, `9.63 MB`), `127/127` nodes & `8/8` 3D switches intact, Sunset crushed `1.39-3.95% << 5%`.
  - **`v0.1.19` (4-Mode Camera, 1P Seat/Mirrors, Thumb Controls & Physics/Bi-LED):** `CameraRig` 4 modes (`COCKPIT_1P`, 360-deg anti-clip `CHASE_3P`, `WHEEL_FRONT`, 5-shot `CINEMATIC`), live `HudSeatMirrorPanel` (`0.00%` overlap), `50px` thumb buttons + mobile press-through guard (`SCEN-v0.1.19-P0-01`), `+6cm` lift (`0.44m`), expressive ECAS (`1.34 Hz`), `>= 40 km/h` steering, Bi-LED Cos `85m` / Pha `185m`.
  - **`v0.1.18` (Commercial Mobile UI/UX Pro Redesign):** 26 9-slice satin-metal skins, 40-slot HD icon atlas, Banana-3 aluminum pedals, `ToggleSwitch.gd`, live `hud_scale 0.80..1.30`, horizontal `D/R + A/M`, `More (...)` 6-disc drawer, `0.00%` Left Mirror & `0/8` 3D switch overlap.
  - **`v0.1.17` (Domain-Modular Thin Facades, Content Registry & Real `.pck` DLCManager):** Refactored all legacy monoliths (`0` grandfathered remain, all core facades `< 400` L), 100% Data-Driven `DataCatalog` (`core/registry/*`), real `DLCManager` (`core/dlc/*`) + `build_dlc_packs.py`, `_staging/` hygiene (`0 B` in `assets/`), tiered `tests/smoke/` & `tests/domains/`.
  - **Playable Fleet, Route & Core Physics (`v0.1.12 - v0.1.16`):** `vn_bluesky_45` (**BlueSky 45 Touring**, `45` seat anchors, `MultiMesh` seats/curtains `134->5` DC, 2K BUSSID PNG livery, swing-plug front door, 6 luggage hatches, ECAS kneeling); `rt00_test_corridor` (`4.54 km` closed 4-zone loop, `2.32 MB` pre-baked 16-subchunk `.scn` cache mounting in `175 ms`); `12.8-17.2t` heavy coach physics, polytropic ECAS, 10-bar air brakes + 3-level zero-heat Retarder, `AgX` neutral cabin lighting (`-92.6%` blue cast), 4-mode live AA, Banana-3 `BootSplash` (`18` DC, `57/57` shaders `0` cold misses), `MainMenu` 2.5D Garage (`69` DC), `Localization` VI/EN & `UISfx`.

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
- **Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `v0.1.23` unanimously signed off Round 2 **`PASS` / `PASS` / `PASS`** with `0` open `v0.1.23` tickets):**
  - Pre-existing (`BUG_LEDGER.md`): `BUG-V017-P2-01` (Godot 4.7.2 Vulkan 7 Texture RID exit warning, `0` leaks), `BUG-V0112-P2-01` (upper rim over top gauge numerals), `SCEN-v0.1.13-P2-01` (transient 2K RGBA8 custom livery staging VRAM), `BUG-V0120-P2-01` (macro close-up bevel facets), `SCEN-v0.1.18-P2-03` & `SCEN-v0.1.22-P2-02` (direct 720p VRAM stays `185.0-191.0 <= 210 MB` and `3x MainMenu<->Main` plateaus at `188.23 MB` with `0.00 MB` drift; combining optional `RightPipMirror` + `ReverseCam` `214.6 MB` or multi-zone Far `620m` teleports `230.1 MB` transiently exceeds `210 MB`, candidate for shared secondary render-target reuse).
  - **Closed in `v0.1.23`:** ALL 6 Round 1 `v0.1.23` polish tickets (`AUDIT-V0123-P2-01..04`, `BUG-V0123-P2-01`, `SCEN-v0.1.23-P2-01`) verified CLOSED in Round 2.

---

## 6. Next Priority Milestones (`ROADMAP.md`)
1. **NEXT — `v0.2.0` (`BSVN-020`):** Vietnamese Mixed Traffic AI (`world/traffic/`: motorbikes, cars, trucks, traffic lights), BOT Toll Gates, Terminal Boarding using `45` seat anchors & VND Economy (`world/economy/`).
2. **UPCOMING — `v0.3.0` -> `v0.4.0`:** Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Dynamic Rain/Fog Weather, and Signature Route `rt01_saigon_dalat` via Asset-Only `.pck` DLC + Stage A Public Market Test.
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, and modular Vietnam `.pck` route expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Exact folder & 71-submodule map -> `docs/studio/ARCHITECTURE_MAP.md`
- Sharded contracts -> `docs/studio/TECH_CONTRACTS.md` & `docs/studio/contracts/*.md`
- Active Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
