# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Authoritative map of every directory, Thin Facade boundary, and all `47` shipped domain submodules (`v0.1.17`, `ADR-0007`).
> **Rule:** Never add large new features directly into a Thin Facade (`< 400` L). Create focused `150 - 500` line modules in the matching domain subfolder (`<= 800` hard CI cap in `static_audit.py`; `0` grandfathered monoliths remain).

---

## 1. Shipped Domain-Modular Repository Tree (`v0.1.17`)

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
|   |-- ProfileState.gd (506 L)        # Persistent user save (SAVE_VERSION = 3)
|   |-- DLCManager.gd (256 L)          # Thin Facade -> core/dlc/*
|   |-- Localization.gd (291 L)        # Bilingual VI/EN lookup (147 keys + 8 tips, 100% parity)
|   |-- UISfx.gd (145 L)               # Global tactile UI audio (5 dedicated players, 0 leaks)
|   |-- registry/                      # [SHIPPED v0.1.17] BusRegistry (223), RouteRegistry (233), ContentRegistry (169)
|   |-- dlc/                           # [SHIPPED v0.1.17] DlcManifestLoader (333), DlcVerifier (255),
|   |                                  #                   DlcPackMounter (313), DlcDownloader (291)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (392 L)       # Thin Facade -> gameplay/vehicle/Bus* & CockpitRayInteract
|   |-- VehiclePhysics.gd (386 L)      # Thin Facade -> gameplay/vehicle/Vehicle*/Ecas*/Steering*/AirBrake*/RoadMicro*
|   |-- CockpitAnimator.gd (491 L)     # Delegates DashLCDViewport -> CockpitLcdRenderer
|   |-- CameraRig.gd (670 L)           # 5 cameras + 1P air-seat + dual 30Hz mirrors
|   `-- vehicle/                       # [SHIPPED v0.1.17 — 10 submodules]:
|                                      #   VehicleDrivetrain (492), EcasAirSuspension (482), SteeringAndEsc (412),
|                                      #   AirBrakeThermal (332), RoadMicroProfile (63), BusMaterialCalibrator (481),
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
|-- ui/                                # Commercial BUSSID UI/UX (eng-ux-av)
|   |-- GameTheme.gd (225 L)           # Industrial charcoal + amber theme & OFL fonts
|   |-- VectorIconDrawer.gd (677 L)    # Procedural vector icons (0-Emoji Gate)
|   |-- DrivingHUD.gd (356 L)          # Thin Facade -> ui/hud/*
|   |-- SettingsModal.gd (392 L)       # Thin Facade -> ui/settings/*
|   |-- PauseMenu.gd (364 L)           # Dedicated in-game pause modal
|   |-- TelemetryOverlay.gd (497 L)    # Delegates 4-wheel/G-force drawing -> ui/hud/TelemetryChartDrawer
|   |-- hud/                           # [SHIPPED v0.1.17 — 8 submodules]:
|   |                                  #   HudSdfBatcher (612), HudLayout (479), HudMiniMap2D (265),
|   |                                  #   HudSteeringControls (335), HudPedalsGearbox (280), HudActionClusters (689),
|   |                                  #   HudTopCluster (513), TelemetryChartDrawer (431)
|   |-- settings/                      # [SHIPPED v0.1.17 — 6 submodules]:
|   |                                  #   LiveryPngValidator (88), SettingsTabSteer (173), SettingsTabVehicle (463),
|   |                                  #   SettingsTabVisual (273), SettingsTabSound (173), SettingsTabOther (256)
|   `-- menu/                          # [SHIPPED v0.1.17 — 6 submodules]:
|                                      #   MenuTopBar (483), MenuSidebar (350), Garage3DTurntable (685),
|                                      #   GarageCustomizeDrawer (493), FreeDrivePickerDialog (414), MenuSoonDialogs (310)
|
|-- scenes/                            # Entry scenes & thin coordinators (eng-ux-av)
|   |-- BootSplash.tscn / .gd (369 L)  # Thin Facade -> scenes/boot/*
|   |-- MainMenu.tscn / .gd (359 L)    # Thin Facade -> ui/menu/*
|   |-- Main.tscn / .gd (443 L)        # Driving world coordinator
|   `-- boot/                          # [SHIPPED v0.1.17 — 3 submodules]:
|                                      #   ShaderPrewarmer (261), ThreadedAssetQueue (379), LoadingSlideshowUI (501)
|
|-- shaders/ | data/ | assets/         # Shaders, JSON manifests, exported mobile assets (17.85 MB, 0 B staging)
|-- tests/
|   |-- smoke/                         # [SHIPPED v0.1.17] test_core_smoke.gd (303 L, ~230 ms)
|   |-- domains/                       # [SHIPPED v0.1.17] test_dlc_registry.gd (324 L), test_architecture_facades.gd (326 L)
|   `-- audit/                         # Historical Wave 0-4 regression gates (preserved 100% passing)
|-- tools/                             # CI (static_audit, run_godot_guarded), pipeline (build_dlc_packs, verify_bus_asset,
|                                      # bake_route_cache), blender, audio, studio workflows (wave_dispatch, release_gate)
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
- **Domain Test Tiering:** New features add tests to `tests/smoke/` (`< 60s` fast gate) or `tests/domains/` (`<= 800` L per domain: `test_dlc_registry.gd`, `test_architecture_facades.gd`, and upcoming `test_traffic_economy.gd` in `v0.2.0`).
