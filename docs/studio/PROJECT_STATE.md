# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` first at the start of every session to understand the entire project in seconds without context loss. Updated at the end of every milestone and mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.1.24` (iOS Build `21` / Android `versionCode 21` — **DONE**: Real-Sample Heavy Coach Audio Overhaul — Engine v4 16-file multi-RPM + Founder-locked Ultra-Soft Airflow Turbo `<= 0.14`, 3 Distinct Real Horns, Denoised Synchronized Wipers, 1P/3P Monsoon Rain, Real-Time `AudioBusRig` 1P/3P DSP & Global `UISfx` Master Bus Sync; Unanimous Round 2 3-Pillar QA Sign-Off **`PASS` / `PASS` / `PASS`**)
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` default `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF)
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0007` active (9 permanent plugin agents, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.1.23` in `apps.json`, build `20`):** `43.68 MB` (`45,803,594` bytes)
- **Exported Mobile `assets/` Payload (excluding `packs/`):** `28.41 MB` (`est_base ~ 53.41 MB`)
- **Current DLC Traffic Light Status:** **GREEN (`< 100 MB`)**
  - `GREEN`: `< 100 MB` | `AMBER`: `100 - 124 MB` | `RED`: `125 - 149 MB` (mandatory `.pck` offload) | `HARD FAIL`: `>= 150 MB`
- **DLC Infrastructure Status (SHIPPED in `v0.1.17`):** Real Asset-Only `.pck` `DLCManager` (`core/dlc/*`: `64 KiB` streaming download, `1 MiB` chunked `SHA-256`, `<= 1.8 GiB` cap, `1.25x` free-space check, rollback-safe atomic install, `load_resource_pack(..., false)`) + `tools/pipeline/build_dlc_packs.py` (deterministic PCK v2 packer & Asset-Only gate). Verified live on Vulkan mounting a real `.pck` that dynamically adds a new bus into `MainMenu` 3D Garage.
- **Asset Staging Hygiene (CLEAN in `v0.1.17`):** `0.00 MB` staging bloat inside `assets/models/buses/staging/` (only `.gdignore` sentinel remains; `71.94 MB` / `94` files preserved locally in gitignored `_staging/bluesky_45/` with `.gdignore` + `export_presets.cfg` exclusion).

---

## 3. Active Production Features (Shipped & QA-Verified through `v0.1.24`)
- **Real-Sample Heavy Coach Audio Overhaul (`v0.1.24` — `BSVN-0124`):**
  - **23 Mastered Real-Sample OGGs (`739.6 KB` / `+0.45 MB` total mobile payload) + 9 Preserved Coach WAVs + 5 UI WAVs (`32` active vehicle streams, `0` `.stream` swaps):** Engine v4 (`6` unloaded RPM bands `602..2200` + `5` heavy-load/exhaust bands `602..2050` w/ raised-cosine crossfade capped strictly `<= 4` simultaneous OGG decoders across every RPM `600..2250`, stationary `N/P` free-rev heavy exhaust load, off-throttle `engine_brake_decel`, Founder-locked ultra-soft airflow `turbo_spool` `<= 0.14` + lift-off `turbo_flutter`, real adapted `engine_start.ogg` seamless crank->catch->flare handoff & `engine_stop.ogg` compression shutdown), `3` distinct real horns (`horn_air` Còi Hơi / `horn_ngan` Còi Ngân / `horn_city` Còi Phố on dedicated players), Wiener-denoised `wiper_up`/`wiper_down` phase-locked `0.45/1.05/1.65 Hz` to `CockpitAnimator`, and thunder-free stereo `rain_interior_1p` / `rain_exterior_3p` crossfaded smoothly on camera & weather changes.
  - **Real-Time 1P/3P Cabin DSP & Global Master Sync (`world/AudioManager.gd` `346` L, `world/audio/{AudioBusRig,AudioEngineLayer,AudioSfxLayer}.gd`, `core/UISfx.gd` `166` L, `gameplay/vehicle/BusSystemsController.gd` `257` L):** `AudioBusRig` smoothly transitions `BSVN_Exterior` (`LPF 1580 Hz` + cabin `EQ6` + tight `Reverb` wet `0.11` + `-2.0 dB` in 1P vs bypassed `19500 Hz` `0 dB` in 3P) and `BSVN_Cockpit` (`0 dB` 1P <-> `-14 dB` 3P) with idempotent `_teardown_audio()` on both `NOTIFICATION_WM_CLOSE_REQUEST` & `_exit_tree()`; `UISfx` owns global `AudioServer` Master bus volume/mute sync across `MainMenu` & `Main` (zero `master_vol^2` double attenuation).
  - **Verification & Measured Live Vulkan Performance (`v0.1.24`):** `15/15` CI suites = **`232/232 PASS`** (`test_v0124_audio_overhaul.gd` `9/9` Headless & Live Vulkan, `test_architecture_facades.gd` `27/27`, `72/72` submodules, all core Thin Facades `< 400` L), `static_audit.py` `0` errors (`209` files, `108` GDScripts, `352` VI/EN keys, `28.41 MB GREEN`), `test_studio_guards.py` `17/17`, `verify_bus_asset.py` `27/27`, Peak `135-186 << 350` DC (`MainMenu 69 < 80` DC), `135.6k-152.6k <= 280k` 1P Prims, Direct 720p VRAM `179.10-191.73 <= 210 MB`, `3x MainMenu<->Main` `0.00 MB` drift, `0` AudioServer bus / ObjectDB / Resource / Orphan leaks (`11/11` Live Vulkan PNGs inspected via `read_file` by QA + Producer).
- **Wave 3 — Contextual Onboarding Hints, `PauseMenu` Pro & Photo Mode, Interactive Full-Screen Route Map & QCVN Speed Limit HUD + Odometer (`v0.1.23` — `BSVN-0123`, full details in `SPRINT_BOARD.md`):**
  - 5-hint progressive first-run onboarding (`HudOnboardingHints.gd`, `ProfileSerializer.gd`), `PauseMenu` Pro (`552x536`, 4-metric Trip Summary, full-reset Restart Trip, direct-centered Confirm Garage, `+0`-SubViewport Photo Mode w/ 360 orbit & UI-free PNG export), Interactive Full-Screen Route Map (`HudFullRouteMap.gd`, 5 bilingual POIs + DLC fallback, tap-to-pin waypoint), QCVN P.127 Speed Limit Sign (`30/50/50/80` + `mph`) + Trip Odometer + auto-wrap banners (`14/14` CI `223/223`, unanimous R2 `PASS`/`PASS`/`PASS`).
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
- **Open Non-Blocking `P2` Backlog (`0` P0, `0` P1 — `v0.1.24` unanimously signed off Round 2 **`PASS` / `PASS` / `PASS`** with `0` open `v0.1.24` tickets):**
  - Pre-existing (`BUG_LEDGER.md`): `BUG-V017-P2-01` (Godot 4.7.2 Vulkan 7 Texture RID exit warning, `0` leaks), `BUG-V0112-P2-01` (upper rim over top gauge numerals), `SCEN-v0.1.13-P2-01` (transient 2K RGBA8 custom livery staging VRAM), `BUG-V0120-P2-01` (macro close-up bevel facets), `SCEN-v0.1.18-P2-03` & `SCEN-v0.1.22-P2-02` (direct 720p VRAM stays `179.1-191.7 <= 210 MB` and `3x MainMenu<->Main` plateaus at `191.73 MB` with `0.00 MB` drift; combining optional `RightPipMirror` + `ReverseCam` `214.6 MB` or multi-zone Far `620m` teleports `230.1 MB` transiently exceeds `210 MB`, candidate for shared secondary render-target reuse).
  - **Closed in `v0.1.24`:** ALL Round 1 `v0.1.24` tickets (`AUDIT-V0124-P1-01`, `SCEN-v0.1.24-P1-01/02`, `BUG-V0124-P2-01/02`, `SCEN-v0.1.24-P2-01`, `AUDIT-V0124-P2-01/02`) verified CLOSED in Round 2.

---

## 6. Next Priority Milestones (`ROADMAP.md`)
1. **NEXT — `v0.2.0` (`BSVN-020`):** Vietnamese Mixed Traffic AI (`world/traffic/`: motorbikes, cars, trucks, traffic lights), BOT Toll Gates, Terminal Boarding using `45` seat anchors & VND Economy (`world/economy/`).
2. **UPCOMING — `v0.3.0` -> `v0.4.0`:** Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Dynamic Rain/Fog Weather, and Signature Route `rt01_saigon_dalat` via Asset-Only `.pck` DLC + Stage A Public Market Test.
3. **STAGE B (`v1.0.0+`):** Commercial `StoreService` (StoreKit 2 + Play Billing), Privacy/ATT compliance, and modular Vietnam `.pck` route expansions (`rt02..rt04`).

---

## 7. Quick Pointer Index
- Exact folder & 72-submodule map -> `docs/studio/ARCHITECTURE_MAP.md`
- Sharded contracts -> `docs/studio/TECH_CONTRACTS.md` & `docs/studio/contracts/*.md`
- Active Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
