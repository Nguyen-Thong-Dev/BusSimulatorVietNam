# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Authoritative map of every directory, Thin Facade boundary, and all `51` shipped domain submodules (`v0.1.20`, `ADR-0007`).
> **Rule:** Never add large new features directly into a Thin Facade (`< 400` L). Create focused `150 - 500` line modules in the matching domain subfolder (`<= 800` hard CI cap in `static_audit.py`; `0` grandfathered monoliths remain).

---

## 1. Shipped Domain-Modular Repository Tree (`v0.1.20`)

```text
C:\BusSimulatorVietNam\
|-- AGENTS.md / ROADMAP.md             # Studio rules & living master roadmap
|-- project.godot / export_presets.cfg # Godot 4.7.2 Forward Mobile (iOS Metal / Android Vulkan)
|-- apps.json / dlc_manifest.json      # SideStore feed & Asset-Only .pck DLC manifest
|-- _staging/                          # Gitignored + .gdignore local Blender/QA archive (71.94 MB)
|
|-- core/                              # Autoloads & platform services (eng-platform-devops)
|   |-- EventBus.gd                    # Frozen global signal bus
|   |-- GameConstants.gd               # Frozen layers, enums, budgets & DlcPackStatus
|   |-- DataCatalog.gd (98 L)          # Thin Facade -> core/registry/*
|   |-- ProfileState.gd (540 L)        # Persistent user save (SAVE_VERSION = 3, hud_scale + 9 seat/mirror keys)
|   |-- DLCManager.gd (256 L)          # Thin Facade -> core/dlc/*
|   |-- Localization.gd (321 L)        # Bilingual VI/EN lookup (173 keys + 8 tips, 100% parity)
|   |-- UISfx.gd (145 L)               # Global tactile UI audio (5 dedicated players, 0 leaks)
|   |-- registry/                      # [SHIPPED v0.1.17] BusRegistry (223), RouteRegistry (233), ContentRegistry (169)
|   |-- dlc/                           # [SHIPPED v0.1.17] DlcManifestLoader (333), DlcVerifier (255),
|   |                                  #                   DlcPackMounter (313), DlcDownloader (291)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (393 L)       # Thin Facade -> gameplay/vehicle/Bus* & CockpitRayInteract
|   |-- VehiclePhysics.gd (386 L)      # Thin Facade -> gameplay/vehicle/Vehicle*/Ecas*/Steering*/AirBrake*/RoadMicro*
|   |-- CockpitAnimator.gd (491 L)     # Delegates DashLCDViewport -> CockpitLcdRenderer
|   |-- CameraRig.gd (304 L)           # [v0.1.19] Thin Facade -> gameplay/camera/* (4 modes + 1P seat + dual mirrors)
|   |-- camera/                        # [SHIPPED v0.1.19 — 3 submodules]:
|   |                                  #   CameraCockpit1P (173), CameraExteriorModes (451), CameraMirrorRig (321)
|   `-- vehicle/                       # [SHIPPED v0.1.17 — 10 submodules]:
|                                      #   VehicleDrivetrain (492), EcasAirSuspension (482), SteeringAndEsc (412),
|                                      #   AirBrakeThermal (332), RoadMicroProfile (63), BusMaterialCalibrator (500),
|                                      #   BusLiveryLoader (137), BusCabinOptimizer (279), CockpitRayInteract (198),
|                                      #   CockpitLcdRenderer (254)
|
|-- world/                             # Streaming world, roads, traffic, audio, env
|   |-- RoadBuilder.gd (331 L)         # Thin Facade -> world/road/* [eng-world-traffic]
|   |-- WorldStreamer.gd (292 L)       # 16-subchunk streaming, zone & wetness tracking [eng-world-traffic]
|   |-- EnvironmentLighting.gd (793 L) # AgX lighting, sky, AA, ReflectionProbe [eng-ux-av — split before v0.3.0]
|   |-- AudioManager.gd (725 L)        # 12 coach WAVs (engine/brake/3 horns, 0 leaks) [eng-ux-av]
|   |-- road/                          # [SHIPPED v0.1.17 — 7 submodules]:
|   |                                  #   RoadSplineMath (672), RoadMaterialsFactory (433), RoadSurfaceMesher (665),
|   |                                  #   RoadCurbsTerrain (611), RoadGuardrailsSigns (545), RoadPropsMultiMesh (454),
|   |                                  #   RouteCacheRebinder (160)
|   |-- traffic/                       # [v0.2.0 NEXT] TrafficManager, MotorbikeAI, VehicleAI, TrafficLights
|   `-- economy/                       # [v0.2.0 NEXT] BotTollGate, TerminalBoarding, EconomyManager
|
|-- ui/                                # Commercial BUSSID x ToE3 Sculpted Mobile UI/UX (eng-ux-av)
|   |-- GameTheme.gd (378 L)           # 26 9-slice satin-metal skins, 40-icon HD atlas & OFL fonts
|   |-- ToggleSwitch.gd (136 L)        # Smooth animated mobile toggle switch (Button subclass)
|   |-- VectorIconDrawer.gd (677 L)    # Procedural vector icons (0-Emoji Gate)
|   |-- DrivingHUD.gd (396 L)          # Thin Facade -> ui/hud/*
|   |-- SettingsModal.gd (388 L)       # Thin Facade -> ui/settings/*
|   |-- PauseMenu.gd (384 L)           # Dedicated in-game pause modal (552x536 + 1P Seat/Mirrors shortcut)
|   |-- TelemetryOverlay.gd (495 L)    # Delegates 4-wheel/G-force drawing -> ui/hud/TelemetryChartDrawer
|   |-- hud/                           # [v0.1.19 — 9 submodules]:
|   |                                  #   HudSdfBatcher (586), HudLayout (553), HudMiniMap2D (282),
|   |                                  #   HudSteeringControls (346), HudPedalsGearbox (324), HudActionClusters (706),
|   |                                  #   HudTopCluster (574), HudSeatMirrorPanel (418), TelemetryChartDrawer (431)
|   |-- settings/                      # [v0.1.19 — 6 submodules]:
|   |                                  #   LiveryPngValidator (88), SettingsTabSteer (175), SettingsTabVehicle (476),
|   |                                  #   SettingsTabVisual (308), SettingsTabSound (172), SettingsTabOther (257)
|   `-- menu/                          # [v0.1.19 — 6 submodules]:
|                                      #   MenuTopBar (641), MenuSidebar (372), Garage3DTurntable (685),
|                                      #   GarageCustomizeDrawer (551), FreeDrivePickerDialog (437), MenuSoonDialogs (319)
|
|-- scenes/                            # Entry scenes & thin coordinators (eng-ux-av)
|   |-- BootSplash.tscn / .gd (369 L)  # Thin Facade -> scenes/boot/*
|   |-- MainMenu.tscn / .gd (374 L)    # Thin Facade -> ui/menu/*
|   |-- Main.tscn / .gd (443 L)        # Driving world coordinator
|   `-- boot/                          # [v0.1.18 — 3 submodules]:
|                                      #   ShaderPrewarmer (261), ThreadedAssetQueue (379), LoadingSlideshowUI (511)
|
|-- shaders/ | data/ | assets/         # Shaders, JSON manifests, exported mobile assets (27.88 MB, 0 B staging)
|-- tests/
|   |-- smoke/                         # [SHIPPED v0.1.17] test_core_smoke.gd (303 L, ~230 ms)
|   |-- domains/                       # test_dlc_registry.gd, test_architecture_facades.gd,
|   |                                  # test_ui_v0118_mobile_redesign.gd, test_v0119_camera_physics_ui.gd,
|   |                                  # test_v0120_cockpit_realism.gd
|   `-- audit/                         # Historical Wave 0-4 regression gates (preserved 100% passing)
|-- tools/                             # CI (static_audit, run_godot_guarded), pipeline (build_dlc_packs, verify_bus_asset,
|                                      # bake_route_cache, generate_ui_skins_and_icons), blender/{bluesky_45,cockpit_v2}, audio, studio workflows
`-- docs/studio/                       # 2-Tier Living Context (all active SSOT docs < 40 KB)
```

---

## 2. Completed `v0.1.17` Monolith Refactor Scorecard (`0` Monoliths Left)

| Refactored Entry Script | Before (`v0.1.16`) | After (`v0.1.17`) | Submodules Created | Status |
| :--- | :---: | :---: | :---: | :---: |
| `world/RoadBuilder.gd` | `4,016` L | **`331` L** | `7` (`world/road/*`, `160-672` L) | **DONE** |
| `ui/DrivingHUD.gd` | `3,603` L | **`356` L** | `7` (`ui/hud/Hud*`, `265-689` L) | **DONE** |
| `scenes/MainMenu.gd` | `2,950` L | **`359` L** | `6` (`ui/menu/*`, `310-685` L) | **DONE** |
| `gameplay/VehiclePhysics.gd` | `1,958` L | **`386` L** | `5` (`gameplay/vehicle/*`, `63-492` L) | **DONE** |
| `ui/SettingsModal.gd` | `1,914` L | **`392` L** | `6` (`ui/settings/*`, `88-463` L) | **DONE** |
| `gameplay/BusController.gd` | `1,682` L | **`392` L** | `4` (`gameplay/vehicle/Bus*` + `CockpitRayInteract`, `137-481` L) | **DONE** |
| `scenes/BootSplash.gd` | `1,507` L | **`369` L** | `3` (`scenes/boot/*`, `261-501` L) | **DONE** |
| `gameplay/CockpitAnimator.gd` | `928` L | **`491` L** | `1` (`gameplay/vehicle/CockpitLcdRenderer.gd`, `254` L) | **DONE** |
| `ui/TelemetryOverlay.gd` | `801` L | **`497` L** | `1` (`ui/hud/TelemetryChartDrawer.gd`, `431` L) | **DONE** |
| `core/DataCatalog.gd` + `core/DLCManager.gd` | `74` + `14` L | **`98` + `256` L** | `7` (`core/registry/*` 3 + `core/dlc/*` 4, `169-333` L) | **DONE** |

---

## 3. Data-Driven Content Registry, Staging Hygiene & Domain Test Tiering (Active)
- **Content Registry (`core/registry/*`):** Buses (`data/buses.json` + drop-in `data/buses/*.json`), routes (`data/routes.json` + `data/route_manifests/*.json`), economy, and optional `data/traffic.json` register dynamically and auto-refresh on `EventBus.dlc_pack_status_changed(MOUNTED)`. `static_audit.py` validates active manifest asset paths automatically.
- **Asset Staging Hygiene:** `_staging/` (gitignored + `.gdignore` + excluded in `export_presets.cfg`) stores local Blender/QA work; `static_audit.py` & `verify_bus_asset.py` hard-fail if any non-`.gdignore` file enters `assets/models/buses/staging/`.
- **Domain Test Tiering:** New features add tests to `tests/smoke/` (`< 60s` fast gate) or `tests/domains/` (`<= 800` L per domain: `test_dlc_registry.gd`, `test_architecture_facades.gd`, `test_ui_v0118_mobile_redesign.gd`, and upcoming `test_traffic_economy.gd` in `v0.2.0`).
