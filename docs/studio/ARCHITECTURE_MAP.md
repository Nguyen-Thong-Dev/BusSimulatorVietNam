# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Authoritative map of every directory, Thin Facade boundary, and all `89` shipped domain submodules (`v0.2.4` Seamless Unified Terrain, Zero-Overlap Junctions, Sealed Bridges & Building Plinths atop `v0.2.3` TOE3 Graphics + `pack_rt01_saigon_dalat.pck` `v0.2.4`, `ADR-0007` + `ADR-0008 Rev 5.2`).
> **Rule:** Never add large new features directly into a Thin Facade (`< 400` L). Create focused `150 - 500` line modules in the matching domain subfolder (`<= 800` hard CI cap in `static_audit.py`; `0` grandfathered monoliths remain).

---

## 1. Shipped Domain-Modular Repository Tree (`v0.2.4`)

```text
C:\BusSimulatorVietNam\
|-- AGENTS.md / ROADMAP.md             # Studio rules & living master roadmap
|-- project.godot / export_presets.cfg # Godot 4.7.2 Forward Mobile (iOS Metal / Android Vulkan; excludes rt01 DLC into .pck)
|-- apps.json / dlc_manifest.json      # SideStore feed & Asset-Only .pck DLC manifest (pack_rt01_saigon_dalat.pck v0.2.4 61.72 MB)
|-- _staging/                          # Gitignored + .gdignore local Blender/StreetView/QA archive
|
|-- core/                              # Autoloads & platform services (eng-platform-devops)
|   |-- EventBus.gd                    # Frozen global signal bus
|   |-- GameConstants.gd (226 L)       # Frozen layers, enums, budgets (Map v2 360k Prims / 230 MB VRAM, High 400 DC, 106 m shadow range, DLC URL & Stage 1-5 zones)
|   |-- DataCatalog.gd (100 L)         # Thin Facade -> core/registry/* (auto-reloads on MOUNTED / mounted UPDATE_AVAILABLE)
|   |-- ProfileState.gd (533 L)        # Persistent user save (SAVE_VERSION = 3, per-bus fuel/hp, locked realistic defaults, controls, graphics, day/night, seat/mirror, music BGM & onboarding hints)
|   |-- ProfileSerializer.gd (291 L)   # [v0.2.0] Extracted ProfileState dictionary serializer, locked-realistic, BGM & dynamic rt01 zone sanitizers
|   |-- ProfileShaderCache.gd (124 L)  # [v0.1.22] Extracted OTA shader-cache invalidation helper
|   |-- DLCManager.gd (282 L)          # Thin Facade -> core/dlc/* (_auto_mount_installed_packs on boot)
|   |-- Localization.gd (625 L)        # Bilingual VI/EN lookup (421 keys + 8 tips, 100% parity)
|   |-- UISfx.gd (245 L)               # Global tactile UI audio (5 WAVs) + 3-horn live preview (0.45s) + Master bus sync (8 dedicated players, 0 leaks)
|   |-- MenuBgm.gd (345 L)             # [v0.1.26] Global Menu/Garage 3-track electronic BGM autoload (no-repeat shuffle, 1.5s crossfade, 0.8s fade-out, silent BootSplash/Main, 0 leaks)
|   |-- registry/                      # [v0.2.2] BusRegistry (239), RouteRegistry (250, ResourceLoader.list_directory PCK discovery), ContentRegistry (169)
|   |-- dlc/                           # [v0.2.2] DlcManifestLoader (337, semver guard), DlcVerifier (255),
|   |                                  #          DlcPackMounter (313), DlcDownloader (291, 600s timeout, MAX_REDIRECTS=5)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (362 L)       # Thin Facade -> gameplay/vehicle/Bus*, BusSystemsController & CockpitRayInteract (+ 1P Windshield FX, 3D Wheel Horn & Photo Mode hooks)
|   |-- VehiclePhysics.gd (391 L)      # Thin Facade -> gameplay/vehicle/Vehicle*/Ecas*/Steering*/AirBrake*/RoadMicro*/CruiseAndDamage
|   |-- CockpitAnimator.gd (494 L)     # Delegates DashLCDViewport -> CockpitLcdRenderer (73-deg Crossed-X wipers + wiper_level getter)
|   |-- CameraRig.gd (342 L)           # [v0.1.27] Thin Facade -> gameplay/camera/* (4 modes + 1P seat + dual mirrors + Reverse Cam PiP, No-Haptic collision shake)
|   |-- camera/                        # [v0.1.21 — 4 submodules]:
|   |                                  #   CameraCockpit1P (238), CameraExteriorModes (522), CameraMirrorRig (321),
|   |                                  #   CameraReverseRig (151)
|   `-- vehicle/                       # [v0.1.27 — 12 submodules]:
|                                      #   VehicleDrivetrain (486), EcasAirSuspension (497), SteeringAndEsc (413),
|                                      #   AirBrakeThermal (354), RoadMicroProfile (63), CruiseAndDamage (313),
|                                      #   BusMaterialCalibrator (686), BusLiveryLoader (137), BusCabinOptimizer (279),
|                                      #   BusSystemsController (257), CockpitRayInteract (241), CockpitLcdRenderer (270)
|
|-- world/                             # Streaming world, roads, traffic, audio, env
|   |-- RoadBuilder.gd (367 L)         # Thin Facade -> world/road/* (+ 2-tier selective roadside shadows) [eng-world-traffic]
|   |-- WorldStreamer.gd (390 L)       # Dual-mode Thin Facade: legacy rt00 16-subchunk + v0.2.0 Async 3-Sector SectorStreamer (+ shadow_quality sync) [eng-world-traffic]
|   |-- EnvironmentLighting.gd (383 L) # [v0.1.23] Thin Facade -> world/env/* (Dynamic Day/Night 24h=24m, shadows, res scale, Photo Mode sky flush) [eng-ux-av]
|   |-- AudioManager.gd (346 L)        # [v0.1.24] Thin Facade -> world/audio/* (32 streams: 23 OGG + 9 WAV, 1P/3P DSP, 0 leaks) [eng-ux-av]
|   |-- env/                           # [v0.1.28 — 2 submodules]: EnvSkyPresets (477), EnvQualityAA (270)
|   |-- audio/                         # [v0.1.24 — 3 submodules]: AudioBusRig (171), AudioEngineLayer (489), AudioSfxLayer (468)
|   |-- road/                          # [v0.1.28 — 7 submodules]:
|   |                                  #   RoadSplineMath (672), RoadMaterialsFactory (491), RoadSurfaceMesher (665),
|   |                                  #   RoadCurbsTerrain (611), RoadGuardrailsSigns (545), RoadPropsMultiMesh (454),
|   |                                  #   RouteCacheRebinder (211)
|   |-- map/                           # [v0.2.4 ADR-0008 Rev 5.2 — 13 submodules, ALL <= 500 L]:
|   |                                  #   RoadGraph (487), DemTerrainMesher (500, 8m/16m Unified Surface Field, apron pads, 0 holes, waterfront priority),
|   |                                  #   RoadJunctionMesher (360, 480m curved junction_aprons + 1:1 collision + MSE retaining walls/1.30m deck containment),
|   |                                  #   RiverBridgeBuilder (491, smooth box-girder endcaps + 8.5m metric-UV abutments + 10.5m wings + 1.30m containment),
|   |                                  #   UrbanGroundLotMesher (437, default slope-conforming <=12m lots + flat_terrace w/ 1:1 collision & seawalls),
|   |                                  #   BuildingPlinthMesher (168, 480m batched concrete foundation plinths -1.20m embed, +0 VRAM, 0 physics),
|   |                                  #   Horizon25DBackdrop (346, 2-DC MidRibbon + 1350m FarRing360),
|   |                                  #   CityBlockMesher (497, 0 boxes), StreetDetailMesher (488, 10 fence styles),
|   |                                  #   SectorAssetCatalog (355, 147 GLBs / 48 aliases / 29 pads / collider+VIS rules),
|   |                                  #   SectorAssetBatcher (498, 147 GLBs / 100m chunks / 2-tier selective shadows + plinth pass + mirror split),
|   |                                  #   SectorBuilder (492, apron-aware outer-stripe/curb suppression), SectorStreamer (478)
|   |-- interact/                      # [SHIPPED v0.2.0 Rev 3 — 6 submodules, ADR-0008 Rev 3]:
|   |                                  #   FieldInteractController (382), FuelPadTrigger (320), RepairBayTrigger (307),
|   |                                  #   RestBayTrigger (339), BotLaneTrigger (377), TurnaroundZone (230)
|   |-- traffic/                       # [v0.3.0 NEXT] TrafficManager, MotorbikeAI, VehicleAI, TrafficLights
|   `-- economy/                       # [v0.3.0 NEXT] TerminalBoarding, EconomyManager
|
|-- ui/                                # Commercial BUSSID x ToE3 Sculpted Mobile UI/UX (eng-ux-av)
|   |-- GameTheme.gd (382 L)           # 26 9-slice satin-metal skins, 40-icon HD atlas & batched OFL fonts
|   |-- ToggleSwitch.gd (136 L)        # Smooth animated mobile toggle switch (Button subclass)
|   |-- VectorIconDrawer.gd (693 L)    # Procedural vector icons (0-Emoji Gate + cabin_led)
|   |-- DrivingHUD.gd (390 L)          # Thin Facade -> ui/hud/* (15 submodules incl. HudFieldInteractPill)
|   |-- SettingsModal.gd (388 L)       # Thin Facade -> ui/settings/* (scrollable 4 tabs + horn preview cleanup + sculpted sub-modals)
|   |-- PauseMenu.gd (393 L)           # [v0.2.0] Thin Facade -> ui/pause/* (552x536, dynamic route teleports, Trip Summary, Photo Mode)
|   |-- TelemetryOverlay.gd (495 L)    # Delegates 4-wheel/G-force drawing -> ui/hud/TelemetryChartDrawer
|   |-- hud/                           # [v0.2.0 — 15 submodules]:
|   |                                  #   HudSdfBatcher (586), HudLayout (681), HudMiniMap2D (388),
|   |                                  #   HudSteeringControls (363), HudPedalsGearbox (325), HudActionClusters (480),
|   |                                  #   HudActionInput (516), HudTopCluster (707), HudSeatMirrorPanel (417),
|   |                                  #   HudReverseCamOverlay (205), HudOnboardingHints (314), HudFullRouteMap (500),
|   |                                  #   HudSpeedSignOdometer (265), TelemetryChartDrawer (431), HudFieldInteractPill (298)
|   |-- pause/                         # [v0.1.23 — 3 submodules]:
|   |                                  #   TripSessionTracker (124), PauseTripSummary (326), PhotoModeController (494)
|   |-- settings/                      # [v0.2.0 — 5 submodules]:
|   |                                  #   SettingsTabSteer (514), SettingsTabVisual (415), SettingsTabSound (251),
|   |                                  #   SettingsTabOther (422), SettingsSubModals (426)
|   `-- menu/                          # [v0.1.28 — 7 submodules]:
|                                      #   MenuTopBar (630), MenuSidebar (427), Garage3DTurntable (731, Studio Hangar Sky IBL),
|                                      #   GarageCustomizeDrawer (554), FreeDrivePickerDialog (498, live DLC reload),
|                                      #   DlcManagerDialog (447, remote Refresh + flush-left cards), MenuSoonDialogs (319)
|
|-- scenes/                            # Entry scenes & thin coordinators (eng-ux-av)
|   |-- BootSplash.tscn / .gd (369 L)  # Thin Facade -> scenes/boot/* (v0.1.28)
|   |-- MainMenu.tscn / .gd (362 L)    # Thin Facade -> ui/menu/* (TopBar DLC Manager, Studio Hangar IBL Garage, MenuBgm lifecycle & Android Back)
|   |-- Main.tscn / .gd (754 L)        # Driving world coordinator (dual-mode rt00/rt01, FieldInteractController + RepairBay, Auto-Pause, Photo Mode, Full Map, Trip)
|   |-- main/                          # [v0.2.0 — 1 submodule]: MainRescueAndTrip (145)
|   `-- boot/                          # [v0.1.28 — 3 submodules]:
|                                      #   ShaderPrewarmer (289, 73 warmed shaders incl. vn_road_markings & vn_windshield_fx), ThreadedAssetQueue (402), LoadingSlideshowUI (496)
|
|-- shaders/ | data/ | assets/         # Shaders (+vn_road_markings, +vn_windshield_fx), Base routes.json (rt00) + DLC route_manifests/rt01_saigon_dalat.json, Base assets 31.72 MB GREEN + 61.72 MB pack_rt01_saigon_dalat.pck v0.2.4 (147 GLBs + 55 calibrated PBRs)
|-- tests/
|   |-- smoke/                         # [SHIPPED v0.1.17] test_core_smoke.gd (354 L, ~270 ms)
|   |-- domains/                       # test_dlc_registry.gd (452 L), test_architecture_facades.gd (89 submodules),
|   |                                  # test_ui_v0118_mobile_redesign.gd, test_v0119_camera_physics_ui.gd,
|   |                                  # test_v0120_cockpit_realism.gd, test_v0121_core_driving_lifecycle.gd,
|   |                                  # test_v0122_settings_daynight_dlc.gd, test_v0123_onboarding_photo_map.gd,
|   |                                  # test_v0124_audio_overhaul.gd, test_v0125_ui_streamline.gd,
|   |                                  # test_v0126_menu_bgm.gd, test_v0127_cockpit_hud_ergonomics.gd,
|   |                                  # test_v0128_toe3_graphics_pbr.gd (474 L), test_v020_real_map_seg01.gd (569 L),
|   |                                  # test_v024_seamless_terrain_junctions.gd (415 L)
|   `-- audit/                         # Historical Wave 0-4 regression gates (preserved 100% passing)
|-- tools/                             # CI (static_audit + [MAP_SEAM], run_godot_guarded), pipeline (build_rt01_dlc_pck.gd, build_dlc_packs, verify_bus_asset,
|                                      # bake_route_cache, generate_ui_skins_and_icons), map_pipeline (v024_seg01_seamless/*, build_seg01_km05_v024, v022_seg01_upgrade/*),
|                                      # blender/{bluesky_45,cockpit_v2,world_vn}, audio, studio workflows
`-- docs/studio/                       # 2-Tier Living Context + MAP_PRODUCTION_STANDARD.md + blueprints/ (ADR-0008 Rev 5.2)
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
- **Domain Test Tiering:** New features add tests to `tests/smoke/` (`< 60s` fast gate) or `tests/domains/` (`<= 800` L per domain: `test_dlc_registry.gd`, `test_architecture_facades.gd`, `test_ui_v0118_mobile_redesign.gd`, `test_v020_real_map_seg01.gd`, and upcoming `test_traffic_economy.gd` in `v0.3.0`).
