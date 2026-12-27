# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Authoritative map of every directory, Thin Facade boundary, and all `92` shipped domain submodules (`v0.2.7` Build `33` — `ADR-0008 Rev 6.1` + `seg_02_bienhoa_daugay` Km 01 `6.20 km` multi-sector map, `161` GLBs + `57` PBRs, `29.99 MB` Mobile-Only `pack_rt01_saigon_dalat.pck`).
> **Rule:** Never add large new features directly into a Thin Facade (`< 400` L). Create focused `150 - 500` line modules in the matching domain subfolder (`<= 800` hard CI cap in `static_audit.py`; `0` grandfathered monoliths remain).

---

## 1. Shipped Domain-Modular Repository Tree (`v0.2.7`)

```text
C:\BusSimulatorVietNam\
|-- AGENTS.md / ROADMAP.md             # Studio rules & living master roadmap
|-- project.godot / export_presets.cfg # Godot 4.7.2 Forward Mobile (iOS Metal / Android Vulkan; excludes rt01 DLC into .pck)
|-- apps.json / dlc_manifest.json      # SideStore feed & Asset-Only Mobile-Only .pck DLC manifest (pack_rt01_saigon_dalat.pck 29.99 MB 6.2 km)
|-- _staging/                          # Gitignored + .gdignore local Blender/StreetView/QA archive
|
|-- core/                              # Autoloads & platform services (eng-platform-devops)
|   |-- EventBus.gd                    # Frozen global signal bus
|   |-- GameConstants.gd (235 L)       # Frozen layers (5-layer VISUAL_LAYER_*), enums, budgets (seg_01 med 270 DC/290k Prims, night shadow & lamp caps)
|   |-- DataCatalog.gd (100 L)         # Thin Facade -> core/registry/* (auto-reloads on MOUNTED / mounted UPDATE_AVAILABLE)
|   |-- ProfileState.gd (494 L)        # Persistent user save (SAVE_VERSION = 3, per-bus fuel/hp, mobile med 0.70 res scale, controls, graphics, day/night, seat/mirror, BGM)
|   |-- ProfileSerializer.gd (291 L)   # [v0.2.0] Extracted ProfileState dictionary serializer, locked-realistic, BGM & dynamic rt01 zone sanitizers
|   |-- ProfileShaderCache.gd (124 L)  # [v0.1.22] Extracted OTA shader-cache invalidation helper
|   |-- DLCManager.gd (282 L)          # Thin Facade -> core/dlc/* (_auto_mount_installed_packs on boot)
|   |-- Localization.gd (628 L)        # Bilingual VI/EN lookup (424 keys + 8 tips, 100% parity)
|   |-- UISfx.gd (245 L)               # Global tactile UI audio (5 WAVs) + 3-horn live preview (0.45s) + Master bus sync (8 dedicated players, 0 leaks)
|   |-- MenuBgm.gd (345 L)             # [v0.1.26] Global Menu/Garage 3-track electronic BGM autoload (no-repeat shuffle, 1.5s crossfade, 0.8s fade-out, silent BootSplash/Main, 0 leaks)
|   |-- registry/                      # [v0.2.2] BusRegistry (239), RouteRegistry (250, ResourceLoader.list_directory PCK discovery), ContentRegistry (169)
|   |-- dlc/                           # [v0.2.2] DlcManifestLoader (337, semver guard), DlcVerifier (255),
|   |                                  #          DlcPackMounter (313), DlcDownloader (291, 600s timeout, MAX_REDIRECTS=5)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (371 L)       # Thin Facade -> gameplay/vehicle/Bus*, BusSystemsController & CockpitRayInteract (+ 1P Windshield FX, Bi-LED quality/1P beams, 3D Horn)
|   |-- VehiclePhysics.gd (391 L)      # Thin Facade -> gameplay/vehicle/Vehicle*/Ecas*/Steering*/AirBrake*/RoadMicro*/CruiseAndDamage
|   |-- CockpitAnimator.gd (494 L)     # Delegates DashLCDViewport -> CockpitLcdRenderer (73-deg Crossed-X wipers + wiper_level getter)
|   |-- CameraRig.gd (342 L)           # [v0.1.27] Thin Facade -> gameplay/camera/* (4 modes + 1P seat + dual mirrors + Reverse Cam PiP, No-Haptic collision shake)
|   |-- camera/                        # [v0.2.5 — 4 submodules]:
|   |                                  #   CameraCockpit1P (238), CameraExteriorModes (522), CameraMirrorRig (342, mobile 160x320/100m/20Hz),
|   |                                  #   CameraReverseRig (151)
|   `-- vehicle/                       # [v0.2.5 — 12 submodules]:
|                                      #   VehicleDrivetrain (486), EcasAirSuspension (497), SteeringAndEsc (413),
|                                      #   AirBrakeThermal (354), RoadMicroProfile (63), CruiseAndDamage (313),
|                                      #   BusMaterialCalibrator (746, 1 central Bi-LED + Fresnel twin beams + cabin/cockpit light isolation), BusLiveryLoader (137), BusCabinOptimizer (279),
|                                      #   BusSystemsController (257), CockpitRayInteract (241), CockpitLcdRenderer (270)
|
|-- world/                             # Streaming world, roads, traffic, audio, env
|   |-- RoadBuilder.gd (376 L)         # Thin Facade -> world/road/* (+ 2-tier selective roadside shadows & tiered lamps + glow pools) [eng-world-traffic]
|   |-- WorldStreamer.gd (391 L)       # Dual-mode Thin Facade: legacy rt00 16-subchunk + v0.2.0 Async 3-Sector SectorStreamer (+ shadow_quality & Sunset parity) [eng-world-traffic]
|   |-- EnvironmentLighting.gd (390 L) # [v0.2.5] Thin Facade -> world/env/* (Dynamic Day/Night, night shadow auto-off, Smart Glow, res scale, Photo Mode sky flush) [eng-ux-av]
|   |-- AudioManager.gd (346 L)        # [v0.1.24] Thin Facade -> world/audio/* (32 streams: 23 OGG + 9 WAV, 1P/3P DSP, 0 leaks) [eng-ux-av]
|   |-- env/                           # [v0.2.5 — 2 submodules]: EnvSkyPresets (493, Smart Glow + night fade), EnvQualityAA (288, night shadow off + 80m med/106m high PSSM)
|   |-- audio/                         # [v0.1.24 — 3 submodules]: AudioBusRig (171), AudioEngineLayer (489), AudioSfxLayer (468)
|   |-- road/                          # [v0.2.5 — 7 submodules]:
|   |                                  #   RoadSplineMath (672), RoadMaterialsFactory (495, +mat_lamp_road_glow), RoadSurfaceMesher (665),
|   |                                  #   RoadCurbsTerrain (611), RoadGuardrailsSigns (564, tiered 1/2/3 lamps), RoadPropsMultiMesh (460),
|   |                                  #   RouteCacheRebinder (216)
|   |-- map/                           # [v0.2.7 Rev 6.1 — 16 submodules, ALL <= 500 L]:
|   |                                  #   RoadGraph (487), DemTerrainMesher (495, multi-sector half-plane clip + all-sector road flatten + Far Skirt clip),
|   |                                  #   RoadJunctionMesher (360), RiverBridgeBuilder (491), UrbanGroundLotMesher (437),
|   |                                  #   BuildingPlinthMesher (257, Ground Contact AO Collars + W-beam guardrail contact strips),
|   |                                  #   Horizon25DBackdrop (346), CityBlockMesher (497), StreetDetailMesher (488), SectorAssetCatalog (381, 161 GLBs),
|   |                                  #   SectorAssetBatcher (497, Baked COLOR_0 AO + 0-B tint_rgb w/ glass skip, 256x256 detail normal, adaptive chunks, tiered lamps),
|   |                                  #   RoadsideVergeScatter (431, Rev 6.1 auto verge grass/weed MMs, exact signed-lateral sidewalk+0.80m pad, 0 colliders),
|   |                                  #   SectorStaticMerger (282), SectorLampPoolBuilder (280), SectorBuilder (496, inverted COLOR.a road-edge weathering),
|   |                                  #   SectorStreamer (489, single active Horizon25D)
|   |-- interact/                      # [SHIPPED v0.2.0 + seg_02 origin rebase — 6 submodules]:
|   |                                  #   FieldInteractController (397, >8 km origin_offset rebase), FuelPadTrigger (320), RepairBayTrigger (307),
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
|   |-- PauseMenu.gd (394 L)           # [v0.2.0 + seg_02] Thin Facade -> ui/pause/* (552x536, 5-zone rt01 teleports, Trip Summary, Photo Mode)
|   |-- TelemetryOverlay.gd (495 L)    # Delegates 4-wheel/G-force drawing -> ui/hud/TelemetryChartDrawer
|   |-- hud/                           # [v0.2.0 + seg_02 — 15 submodules]:
|   |                                  #   HudSdfBatcher (586), HudLayout (681), HudMiniMap2D (407, data-driven bilingual route_manifest zones),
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
|                                      #   GarageCustomizeDrawer (554), FreeDrivePickerDialog (495, 5-zone rt01 + live DLC reload),
|                                      #   DlcManagerDialog (447, remote Refresh + flush-left cards), MenuSoonDialogs (319)
|
|-- scenes/                            # Entry scenes & thin coordinators (eng-ux-av)
|   |-- BootSplash.tscn / .gd (369 L)  # Thin Facade -> scenes/boot/* (v0.1.28)
|   |-- MainMenu.tscn / .gd (362 L)    # Thin Facade -> ui/menu/* (TopBar DLC Manager, Studio Hangar IBL Garage, MenuBgm lifecycle & Android Back)
|   |-- Main.tscn / .gd (754 L)        # Driving world coordinator (dual-mode rt00/rt01, FieldInteractController + RepairBay, Auto-Pause, Photo Mode, Full Map, Trip)
|   |-- main/                          # [v0.2.0 — 1 submodule]: MainRescueAndTrip (145)
|   `-- boot/                          # [v0.2.5 — 3 submodules]:
|                                      #   ShaderPrewarmer (293, 75 warmed shaders incl. vn_headlight_beam + lamp glow), ThreadedAssetQueue (402), LoadingSlideshowUI (496)
|
|-- shaders/ | data/ | assets/         # Shaders (Rev 6.1 inverted COLOR.a road-edge weathering, quality_tier==1 fast asphalt/terrain_4l, atan-guarded windshield_fx, Fresnel vn_headlight_beam), Base routes.json (rt00) + DLC route_manifests/rt01_saigon_dalat.json (6.2 km, 2 sectors), Base assets 31.73 MB GREEN + 29.99 MB Mobile-Only pack_rt01_saigon_dalat.pck (161 GLBs + 57 PBRs)
|-- tests/
|   |-- smoke/                         # [SHIPPED v0.1.17] test_core_smoke.gd (354 L, ~270 ms)
|   |-- domains/                       # test_dlc_registry.gd (452 L), test_architecture_facades.gd (92 submodules),
|   |                                  # test_ui_v0118_mobile_redesign.gd, test_v0119_camera_physics_ui.gd,
|   |                                  # test_v0120_cockpit_realism.gd, test_v0121_core_driving_lifecycle.gd,
|   |                                  # test_v0122_settings_daynight_dlc.gd, test_v0123_onboarding_photo_map.gd,
|   |                                  # test_v0124_audio_overhaul.gd, test_v0125_ui_streamline.gd,
|   |                                  # test_v0126_menu_bgm.gd, test_v0127_cockpit_hud_ergonomics.gd,
|   |                                  # test_v0128_toe3_graphics_pbr.gd (483 L), test_v020_real_map_seg01.gd (581 L),
|   |                                  # test_v024_seamless_terrain_junctions.gd (415 L), test_v025_mobile_perf_lighting.gd (541 L),
|   |                                  # test_v026_toe3_dlc_pipeline.gd (432 L), test_seg02_km01_multisector.gd (496 L — 24th CI suite)
|   `-- audit/                         # Historical Wave 0-4 regression gates (preserved 100% passing)
|-- tools/                             # CI (static_audit + [MAP_SEAM] + seg_02+ Rev 6.1, run_godot_guarded), pipeline (build_rt01_dlc_pck.gd --mode mobile|desktop-qa,
|                                      # build_dlc_packs --verify-mobile-only, verify_bus_asset, bake_route_cache), map_pipeline (fetch_real_geo, fetch_city_satellite_osm,
|                                      # scouting_v6/*, v024_seg01_seamless/*, seg_02_bienhoa/build_seg02_km01.py),
|                                      # blender/{bluesky_45,cockpit_v2,world_vn/{toe3_kit_utils,build_v026_toe3_sample_kit,seg_02/{build_seg02_km01_toe3_kit,build_v027_verge_grass_kit},verify_world_vn_assets}}, audio, studio workflows
`-- docs/studio/                       # 2-Tier Living Context + MAP_PRODUCTION_STANDARD.md + blueprints/ (ADR-0008 Rev 6.1)
```

---

## 2. Completed `v0.1.17` Monolith Refactor Scorecard (`0` Monoliths Left)
All 10 legacy monoliths (`801 - 4,016` L) were split into Thin Facades (`< 400` L) + `47` domain submodules (`<= 689` L): `RoadBuilder` (`4,016->331` L, 7), `DrivingHUD` (`3,603->356` L, 7), `MainMenu` (`2,950->359` L, 6), `VehiclePhysics` (`1,958->386` L, 5), `SettingsModal` (`1,914->392` L, 6), `BusController` (`1,682->392` L, 4), `BootSplash` (`1,507->369` L, 3), `CockpitAnimator` (`928->491` L, 1), `TelemetryOverlay` (`801->497` L, 1), `DataCatalog`+`DLCManager` (7 in `core/{registry,dlc}/`). Zero grandfathered monoliths remain (`static_audit.py` enforces `<= 800` L hard / `<= 500` L soft).

---

## 3. Data-Driven Content Registry, Staging Hygiene & Domain Test Tiering (Active)
- **Content Registry (`core/registry/*`):** Buses (`data/buses.json` + `data/buses/*.json`), routes (`data/routes.json` + `data/route_manifests/*.json`), economy, and `data/traffic.json` auto-refresh on `EventBus.dlc_pack_status_changed(MOUNTED)`.
- **Asset Staging Hygiene:** `_staging/` (gitignored + `.gdignore` + excluded in `export_presets.cfg`) holds local Blender/geo/QA outputs (`0 B` in `assets/`); `static_audit.py` & `verify_bus_asset.py` block staging files inside `assets/`.
- **Domain Test Tiering:** Fast Core Smoke (`tests/smoke/`, `< 60s`) + focused Domain Suites (`tests/domains/`, `<= 800` L each, currently 24 CI suites).
