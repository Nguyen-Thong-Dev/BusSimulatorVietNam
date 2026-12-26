# Archive Changelog — `v0.0.0` through `v0.1.27` (Bus Simulator Viet Nam)

> **Historical Archive (`ADR-0007`):** Preserves detailed milestone completion logs retired from `docs/studio/SPRINT_BOARD.md` to keep active Tier-1/Tier-2 studio docs strictly under `40 KB`. For current state see `docs/studio/PROJECT_STATE.md` and `docs/studio/SPRINT_BOARD.md`.

---

## Completed Milestones (`v0.0.0` -> `v0.1.27`)

- **`BSVN-0127` (`v0.1.27`, Build `24` — 2026-12-25) — Cockpit & HUD Ergonomics, 2D+3D Wheel Horn, DrivingTab Horn Selector w/ Live Preview, `LED / L1 / L2` Cabin Lights + 3D Ceiling LED, `~1.29 m` Crossed-X Wipers & No-Haptic Collision:**
  - Swapped `CC <-> R0`, added 2D/3D steering hub horn, moved Horn selector to `DrivingTab` (`UISfx` 3 fixed preview players), upgraded `LED/L1/L2` + real 3D ceiling LED strips, rebuilt Crossed-X `~1.29 m` pantograph wipers (`60,848` tris, `9.64 MB`), removed collision haptic (`18/18` CI `259/259`, unanimous 3-Pillar QA `PASS_WITH_P2`/`PASS`/`PASS`, `0` leaks).

- **`BSVN-0126` (`v0.1.26`, Build `23` — 2026-12-25) — Original Electronic Menu BGM Trio, `MenuBgm` 8th Autoload & `SettingsTabSound` Music Controls:**
  - Added 3 original zero-guitar Python+NumPy DSP electronic tracks (`bgm_menu_{empire,pulse,terminal}.ogg`, `3.02 MB`), 8th Autoload `core/MenuBgm.gd` (`3` fixed players, Menu/Garage only, `0` leak), `SettingsTabSound` Music Volume & selector (`17/17` CI `250/250`, unanimous R2 QA `PASS`/`PASS`/`PASS`).

- **`BSVN-0125` (`v0.1.25`, Build `22` — 2026-12-25) — UI/UX Streamline: 4-Tab Settings w/ Locked Realistic Defaults, Streamlined Garage, TopBar Cobalt DLC, Symmetric Left HUD, Shifter Cruise `<>`, Silent Driving HUD SFX & Clear Full-Bleed Loading Screen:**
  - Retired `SpecsLoadTab`, locked Realistic defaults, moved cobalt `DLC` button to `MenuTopBar` (`MainMenu 70 DC`), unified Left/Right HUD button diameter (`192/192` configs `0.00%` overlap), anchored Cruise `<>` above `D/R`, silenced live HUD `ui_sfx`, made `BootSplash` full-bleed transparent (`16/16` CI `241/241`, unanimous QA `PASS_WITH_P2` x3).

- **`BSVN-0124` (`v0.1.24`, Build `21` — 2026-12-25) — Real-Sample Heavy Coach Audio Overhaul (`32` Streams, Multi-RPM Engine v4, 3 Real Horns, Denoised Wipers, 1P/3P Rain, `AudioBusRig` DSP & `UISfx` Master Sync):**
  - Mastered `23` real-sample OGGs (`739.6 KB`), Engine v4 (`<= 4` simultaneous decoders across `600..2250 RPM`), ultra-soft airflow turbo (`<= 0.14`), 3 real horns, Wiener-denoised wipers, 1P/3P rain, `AudioBusRig` DSP & global `UISfx` Master sync (`15/15` CI `232/232`, unanimous R2 QA `PASS`/`PASS`/`PASS`).

- **`BSVN-0123` (`v0.1.23` — 2026-12-25) — Wave 3: Contextual Onboarding Hints, `PauseMenu` Pro & Photo Mode, Interactive Full-Screen Route Map & QCVN Speed Sign + Odometer:**
  - Shipped 5-hint progressive onboarding, `PauseMenu` Pro (`552x536`, 4-metric Trip Summary, full-reset `Restart Trip`, Photo Mode `+0` SubViewports), Interactive `HudFullRouteMap` (5 POIs + DLC fallback + tap-to-pin), QCVN P.127 speed sign & odometer (`14/14` CI `223/223`, unanimous R2 QA `PASS`/`PASS`/`PASS`).

- **`BSVN-0122` (`v0.1.22` — 2026-12-25) — Wave 2: Scrollable 5-Tab `SettingsModal`, 4 Sub-Modals, Dynamic Day/Night Cycle, Granular Graphics & `MainMenu` DLC Pack Manager UI:**
  - Scrollable settings + `SettingsSubModals` (`AboutPrivacy 79 DC`), `24h = 24m` Dynamic Day/Night, Shadows/Draw-Distance/Resolution-Scale/FPS counter, `km/h <-> mph`, `DlcManagerDialog` (`13/13` CI `209/209`, unanimous R2 QA `PASS`/`PASS`/`PASS_WITH_P2`).

- **`BSVN-0121` (`v0.1.21` — 2026-12-25) — Wave 1: Tech Debt Cleanup, Modular AV/HUD Thin Facades, Mobile OS Lifecycle & Core Driving Realism:**
  - Closed 5 legacy debt items, split `EnvironmentLighting`/`AudioManager`/`BusController`/`HudActionClusters`, added Mobile Auto-Pause, Android Back, per-bus `fuel_ratio`/`integrity_ratio`, Cold-Start Ignition, Cruise Control, 3-step Cabin Lights, filtered RigidBody3D collision damage, Auto-Cancel Blinker, Hold-to-Flash High Beam & Auto Reverse Cam PiP (`12/12` CI `196/196`, unanimous R2 QA `PASS_WITH_P2`/`PASS`/`PASS`).

- **`BSVN-0120` (`v0.1.20` — 2026-12-25) — Cockpit v2 "Realism" Upgrade: Stitched Leather Steering Wheel, Two-Tone Grained OEM Dash with 2.5mm Shut-Lines & Baked AO, A-Pillar Trim, Black Quilted Leather Seat & `mat_cpv2_*` Calibrator Pass-Through:**
  - Upgraded `vn_bluesky_45.glb` (`60.6k` tris, `19` mats, `17` square PoT VRAM textures, `9.63 MB`), added `mat_cpv2_*` pass-through in `BusMaterialCalibrator.gd` & calibrated Sunset ambient (`BUG-V0120-P1-01` CLOSED `1.39-3.95% << 5%` crushed, `0.00%` clipped), locked in `test_v0120_cockpit_realism.gd` (`11/11` CI = `180/180 PASS`, unanimous 3-Pillar QA `PASS` / `PASS_WITH_P2` / `PASS`, `0` leaks).

- **`BSVN-0119` (`v0.1.19` — 2026-12-24) — 4-Mode Camera Rig, Live 1P Seat & Dual Mirror Adjuster, Thumb-Sized Controls & Toast, +6cm Clearance, Expressive ECAS, >=40 km/h Steering & Bi-LED Headlights:**
  - Extracted `CameraRig.gd` Thin Facade (`304` L) + `gameplay/camera/*` (4 modes + seat-pitch-compensated mirror glances), added `HudSeatMirrorPanel.gd`, enlarged controls & fixed mobile emulated-mouse modal press-through (`SCEN-v0.1.19-P0-01`), raised clearance `+6cm`, tuned ECAS (`1.34 Hz`) & Bi-LED (`85m/185m`), locked in `test_v0119_camera_physics_ui.gd` (`10/10` CI = `173/173 PASS`, unanimous R2 `PASS`/`PASS`/`PASS`, `0` leaks).

- **`BSVN-0118` (`v0.1.18` — 2026-12-24) — Commercial Sculpted Mobile UI/UX Pro Redesign, 26 9-Slice Skins, Banana-3 Brushed-Aluminum Pedals, 40-Icon HD Atlas, `ToggleSwitch` & `hud_scale` Ergonomics:**
  - Replaced flat boxes with 26 4x-supersampled 9-slice satin-metal skins (`assets/textures/ui/skins/*.png`), 40-slot solid-fill Retina Icon Atlas (`hud_icons_atlas.png`), Banana-3 brushed-aluminum Brake & Gas pedals, animated `ui/ToggleSwitch.gd`, persistent `ProfileState.hud_scale` (`0.80..1.30`), full-height `MainMenu` sidebar (`69` DC), roomy zero-scroll `SettingsModal` & `PauseMenu`, and thumb-ergonomic `DrivingHUD` (`0.00%` Left Mirror & `0/8` 1P switch overlap across `0.80..1.30`). Unanimous Round 2 3-Pillar QA sign-off (`PASS` / `PASS` / `PASS_WITH_P2`, `9/9` CI = `155/155 PASS`, `0` leaks).

- **`BSVN-0117` (`v0.1.17` — 2026-12-24) — Domain-Modular Thin Facade Refactor, 100% Data-Driven Content Registry, Real Asset-Only `.pck` `DLCManager` + Builder, Asset Staging Hygiene & Domain-Tiered Regression Suites (`ADR-0007`):**
  - Refactored all 9 oversized monoliths into Thin Facades `< 400` L + `47` focused submodules (`0` grandfathered monoliths left), launched `core/registry/` (`DataCatalog`) & `core/dlc/` (`DLCManager` + `build_dlc_packs.py` real PCK v2 mount), relocated `71.94 MB` staging bloat to gitignored `_staging/`, and tiered tests (`tests/smoke/` + `tests/domains/`, `8/8` CI = `141/141 PASS`). Unanimous Round 1 3-Pillar QA sign-off (`PASS_WITH_P2` / `PASS` / `PASS_WITH_P2`, `0` leaks).

- **`BSVN-0116` (`v0.1.16` — 2026-12-24) — Commercial BUSSID UI/UX Overhaul, 2.5D Garage Main Menu Hub, Banana-3 Key-Art Loading Slideshow, Bilingual VI/EN Localization, Tactile UI SFX & BUSSID DrivingHUD with 2D Mini-Map:**
  - Industrial Charcoal + Warm Amber (`#F08200`) game chrome (`ui/GameTheme.gd`), SIL OFL Vietnamese fonts (`ChakraPetch` + `BeVietnamPro`), bilingual VI/EN `Localization`, 5 leak-free `UISfx` WAVs, 6 Banana-3 art assets, `BootSplash` 3-slide Ken Burns loader (`18` DC), `MainMenu` 2.5D Hybrid Garage (`75` DC), shared 5-tab `SettingsModal`, `PauseMenu`, and BUSSID `DrivingHUD` + 2D Mini-Map + Eye-Slash mode. Unanimous 3-Pillar QA `PASS` (`39.38 MB` SideStore `.ipa`).

- **`BSVN-0115` (`v0.1.15` — 2026-12-23) — Heavy-Coach Sim-Realism Physics, True Polytropic ECAS Air-Ride, Anti-Fishtail + ESC, High-Speed Multi-Zone Road Micro-Profile & Mobile Weighted Controls:**
  - Replaced arcade launch with diesel fuel-rack slew (`2.4/4.2 /s`), off-boost floor (`0.52`), VGT spool (`1.45 bar/s`), driveline inertia (`1.35`), grade-adaptive low-gear limits (`[0.60, 0.84, 0.96, 1, 1, 1]`), `0.55s` shift cadence (`0-60 km/h` Full `16.9t`: `15.33s`, Empty `13.1t`: `12.24s`; climbs `10%` pass at `27.8-47.2 km/h`).
  - Added speed-sensitive steering (`45 -> 6.5 deg` at `100 km/h`), neutral-understeer ARBs (`108k F / 88k R`) & dual-rear cornering stiffness (`96k F / 235k R`), Ackermann bicycle-model `ESC` (`ProfileState.esc_enabled`), polytropic ECAS (`1.00-1.21 Hz`, `0.26m` travel, digressive `0.28/0.62` damping), `0`-DC multi-zone road micro-profile (`37.93m` joints / `6.12m` wheelbase delay), `~0.15s` air-brake valve slew, 1P air-seat (`1.45 Hz`), and 3P G-elasticity.
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS_WITH_P2` x3, `0` P0/P1, Peak `184-221/350` DC, `190-203 MB` VRAM, `4,542.7m` live drive, `0` leaks).

- **`BSVN-0114` (`v0.1.14` — 2026-12-23) — Neutral Daytime Interior & Canopy Shadow Calibration, Crystal-Clear Neutral Windshield & 4-Mode Mobile Anti-Aliasing:**
  - Separated `AT_CUBEMAP_PASS` ground bounce in `vn_tropical_sky.gdshader` (Apple Metal safe) + neutral satin charcoal interior materials + clear neutral windshield (`alpha 0.14`), cutting canopy blue cast `-92.6%` (`crushed 0.00%` Day, `0.40%` Wet, `1.47%` Sunset).
  - Added persistent 4-mode live AA (`off`, `fxaa`, `msaa_2x`, `msaa_2x_fxaa`) in `ProfileState`, `EnvironmentLighting`, and `SettingsModal`.
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS` / `PASS_WITH_P2` / `PASS`, Peak `132/350` DC, `24/24` live AA swaps `0` corruption, `0` leaks).

- **`BSVN-0113` (`v0.1.13` — 2026-12-23) — Truckers of Europe 3 Graphics, AgX Filmic Lighting, PBR Materials, Bus `ReflectionProbe`, Stripped Mirrors & `vn_bluesky_45` v2 Sync:**
  - Locked Forward Mobile `metal` iOS / `vulkan` Android, `msaa_3d=1`, `reflection_size=256` (`4` count), zero `SSAO/SSIL/SDFGI/Volumetric Fog`; upgraded lighting to `AgX` + Sky ambient + Aerial Fog `0.70` + `Screen Glow` on `medium`/`high` + `-40 deg` `PSSM 2 Splits` sun casting clean `SteeringWheel` shadows.
  - Upgraded `livery_body` clearcoat, glazing, pebbled vinyl/procedural normal dash, emissive `Dash_LCD_Surface` (`1.32`), unclamped child `BusReflectionProbe` (`UPDATE_ONCE`), anti-tiling road/terrain shaders on `medium` & `high`, stripped `_mirror_env`, and `57`-shader `BootSplash` (`18/18` hits, `0` cold misses).
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`, Peak `156/350` DC, `187.01 MB` VRAM, `0` leaks).

- **`BSVN-0112` (`v0.1.12` — 2026-12-23) — Official Commercial Primary Coach `vn_bluesky_45` (BlueSky 45 Touring), Realistic Specs & Heavy-Coach Physics:**
  - Promoted commercial-clean 45-seat coach `vn_bluesky_45.glb` (`49.4k` tris, `16` mats, `9/9` square PoT VRAM textures, `MultiMesh` seats+curtains cutting `134 -> 5` DC, `45` passenger seat anchors, 10 sockets, pantograph front door `-118 deg`, 6 luggage hatches, Kneeling `-6 cm`), realistic `BS-D950` `375 HP / 1,800 Nm` + `BS-6MT` RWD + `12.8t-17.2t` dynamic load, 15-DC Safe-Area HUD, `AudioManager` dedicated players (`0` WASAPI leaks), and `47`-shader `BootSplash`.
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS` / `PASS_WITH_P2` / `PASS`, Peak `198/350` DC, `198.5 MB` VRAM, `0` leaks).

- **`BSVN-0111` (`v0.1.11` — 2026-12-22) — Mobile Loading Speed, Pre-Baked 16-Subchunk Route Cache, ReflectionAtlas VRAM Fix & Frame-Pacing Overhaul:**
  - Cut per-frame primitives `~80%` (`828k-965k -> 155k-209k`), VRAM `~58%` (`446.6 -> 177-199 MB`), Draw Calls `~35%` (`153-187 -> 96-134`), and `Main._ready()` handover `> 8x` (`2,053 -> 255-346 ms`) via `rt00_test_corridor.scn` (`2.32 MB`, `16` subchunks + CPU `bsvn_mm_buffer` metadata), `SunMoonLight` mirror shadow isolation, 6-lane concurrent `BootSplash`, Ray-OBB cockpit switches, and 2-layer `DrivingHUD`.
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`, `0` leaks).

- **`BSVN-0110` (`v0.1.10` — 2026-12-21) — iOS `BootSplash 100% -> Main.tscn` `#125817` Deadlock Hotfix & Square-Only Mobile VRAM:**
  - Set `worker_pool/max_threads=32`, built 4-phase sequential shader pre-warmer (`0` cold misses) + warm `Main.tscn` handover (`BUG-V019-P2-01` root guard), preserved `ShaderRD` cache subdirs during OTA purge, and enforced square-only `compress/mode=2` `.etc2.ctex` textures in `static_audit.py`.
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`).

- **`BSVN-019` (`v0.1.9` — 2026-12-21) — iOS SideStore Boot Splash Hang Hotfix (`BUG-V018-P0-IOS-BOOT`):**
  - Added pure-2D `BootSplash.tscn` (`< 50 ms` Frame 1), version-stamped OTA `user://shader_cache` purge in `ProfileState`, and `BusController` mesh/material vertex-attribute sanitizer (`0` mismatches).
  - Unanimous 3-Pillar Read-Only QA sign-off (`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`).

- **`BSVN-018` (`v0.1.8` — 2026-12-21) — Graphics Overhaul Pillar 3 (Legacy `vn_sleeper_40` Dual-UV Cockpit & Curved 20-VIP Cabin):**
  - Dual-UV cockpit AO, curved 20-VIP cabin (`mod_cabin_20vip.glb`), proud Roof AC, twin-tier mirrors framing `~17-19%` coach flank, vulcanized tires, livery-independent body AO/seams. (Later superseded as flagship by commercial-clean `vn_bluesky_45` in `v0.1.12`.)

- **`BSVN-017` (`v0.1.7` — 2026-12-21) — Graphics Overhaul Pillars 1 & 2 (Skyboxes, World PBR, 4-Zone Curbs & 3-Layer Splat Terrain):**
  - 3 equirectangular 2K skyboxes (`vn_tropical_sky.gdshader`), 14 VRAM-compressed world PBR maps, `vn_road_asphalt.gdshader` wet puddle reflections, `vn_terrain_splat.gdshader` 3-layer splat, 4-zone `13cm` beveled curbs/Terrazzo/drainage gutter, lush distant `prop_palm_tree.glb`, and locked static `UPDATE_ONCE` `ReflectionProbe` (`BUG-V017-001`).

- **`BSVN-016` (`v0.1.6` — 2026-12-21) — Legacy 20-VIP Sleeper Promotion & Staging Exclusion Policy:**
  - Established `assets/models/buses/staging/*` export exclusion pattern and `Anchor_CockpitEye` / `.pck`-safe `apply_custom_livery()` contracts.

- **`BSVN-015` (`v0.1.5` — 2026-12-21) — High-Craft Unibody Coach & Batched SDF `DrivingHUD`:**
  - Established Zero Box-Stacking unibody standard, 9 modular sockets, and single-atlas SDF HUD batching (`-93%` HUD Draw Calls).

- **`BSVN-010` (`v0.1.0` — 2026-12-21) — Core Driving Sandbox & `rt00_test_corridor` Proving Loop:**
  - Built `4.54 km` closed 4-zone loop (`yard`, `bumps`, `mountain` 10% pass + 3 hairpins, `highway`), heavy bus physics, interactive 1P cockpit + dual 30Hz mirrors, mobile multi-touch HUD, audio, and first SideStore `.ipa` + Android `.apk` release.

- **`BSVN-STD-001` (`v0.0.0` — 2026-12-20) — Independent Bus Simulator Viet Nam Studio Bootstrap:**
  - Created standalone Godot `4.7.2` workspace, `.agents/plugins/bsvn-studio/` (9 agents, 4 SOP skills, hooks), SSOT docs, and GitHub Actions CI pipelines.
