# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Authoritative map of every directory, Thin Facade boundary, and all `95` shipped domain submodules (`v0.2.14` Build `40` — Visual Realism Overhaul & `ADR-0008 Rev 6.3`, `13.00 km` 3-sector `rt01`, `196` GLBs + `64` PBRs, `45.71 MB` Mobile-Only `.pck`, `30` CI suites).
> **Rule:** Never add large new features directly into a Thin Facade (`< 400` L). Create focused `150 - 500` line modules in the matching domain subfolder (`<= 800` hard CI cap in `static_audit.py`; `0` grandfathered monoliths remain).

---

## 1. Shipped Domain-Modular Repository Tree (`v0.2.14`)

```text
C:\BusSimulatorVietNam\
|-- AGENTS.md / ROADMAP.md             # Studio rules & living master roadmap
|-- project.godot / export_presets.cfg # Godot 4.7.2 Forward Mobile (excludes rt01 DLC & data/world_catalogs/rt*.json into .pck)
|-- apps.json / dlc_manifest.json      # SideStore feed & Asset-Only Mobile-Only .pck DLC manifest (pack_rt01 45.71 MB 13.00 km 3-sector, depends_on)
|-- _staging/                          # Gitignored + .gdignore local Blender/StreetView/QA archive
|
|-- core/                              # Autoloads & platform services (eng-platform-devops)
|   |-- EventBus.gd                    # Frozen global signal bus (+ world_origin_rebased)
|   |-- GameConstants.gd (254 L)       # Frozen layers, budgets (seg_01 med 305 DC/325k Prims, Look-Dev & Rev 6.3 invariants, v0.3.0+ Traffic/Economy pool caps)
|   |-- DataCatalog.gd (113 L)         # Thin Facade -> core/registry/* + SectorAssetCatalog reload_catalogs on MOUNTED
|   |-- ProfileState.gd (494 L)        # Persistent user save (SAVE_VERSION = 3, per-bus fuel/hp, mobile med 0.70, controls, graphics, BGM)
|   |-- ProfileSerializer.gd (291 L)   # Extracted ProfileState serializer, locked-realistic, BGM & dynamic rt01 zone sanitizers
|   |-- ProfileShaderCache.gd (124 L)  # Extracted OTA shader-cache invalidation helper
|   |-- DLCManager.gd (282 L)          # Thin Facade -> core/dlc/* (_auto_mount_installed_packs on boot)
|   |-- Localization.gd (635 L)        # Bilingual VI/EN lookup (431 keys + 8 tips, 100% parity)
|   |-- UISfx.gd (245 L)               # Global tactile UI audio (5 WAVs) + 3-horn live preview + Master bus sync (0 leaks)
|   |-- MenuBgm.gd (345 L)             # Global Menu/Garage 3-track electronic BGM autoload (shuffle, crossfade, 0 leaks)
|   |-- registry/                      # BusRegistry (239), RouteRegistry (250, PCK list_directory), ContentRegistry (169)
|   |-- dlc/                           # DlcManifestLoader (362, semver + depends_on), DlcVerifier (255), DlcPackMounter (313), DlcDownloader (291)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (374 L)       # Thin Facade -> gameplay/vehicle/Bus*, BusSystemsController & CockpitRayInteract (+ 1P Windshield FX, Bi-LED quality/1P beams, 3D Horn)
|   |-- VehiclePhysics.gd (394 L)      # Thin Facade -> gameplay/vehicle/Vehicle*/Ecas*/Steering*/AirBrake*/RoadMicro*/CruiseAndDamage
|   |-- CockpitAnimator.gd (494 L)     # Delegates DashLCDViewport -> CockpitLcdRenderer (73-deg Crossed-X wipers + wiper_level getter)
|   |-- CameraRig.gd (361 L)           # [v0.1.27] Thin Facade -> gameplay/camera/* (4 modes + 1P seat + dual mirrors + Reverse Cam PiP, No-Haptic collision shake)
|   |-- camera/                        # [v0.2.5 — 4 submodules]:
|   |                                  #   CameraCockpit1P (238), CameraExteriorModes (538), CameraMirrorRig (342, mobile 160x320/100m/20Hz),
|   |                                  #   CameraReverseRig (151)
|   `-- vehicle/                       # [v0.2.5 — 12 submodules]:
|                                      #   VehicleDrivetrain (486), EcasAirSuspension (497), SteeringAndEsc (413),
|                                      #   AirBrakeThermal (354), RoadMicroProfile (63), CruiseAndDamage (320),
|                                      #   BusMaterialCalibrator (746, 1 central Bi-LED + Fresnel twin beams + cabin/cockpit light isolation), BusLiveryLoader (137), BusCabinOptimizer (279),
|                                      #   BusSystemsController (257), CockpitRayInteract (241), CockpitLcdRenderer (270)
|
|-- world/                             # Streaming world, roads, traffic, audio, env
|   |-- RoadBuilder.gd (376 L)         # Thin Facade -> world/road/* (+ 2-tier selective roadside shadows & tiered lamps + glow pools) [eng-world-traffic]
|   |-- WorldStreamer.gd (398 L)       # Dual-mode Thin Facade: legacy rt00 + v0.2.0 SectorStreamer (+ check_and_rebase_origin / reset_world_origin) [eng-world-traffic]
|   |-- EnvironmentLighting.gd (390 L) # [v0.2.5] Thin Facade -> world/env/* (Dynamic Day/Night, night shadow auto-off, Smart Glow, res scale, Photo Mode sky flush) [eng-ux-av]
|   |-- AudioManager.gd (346 L)        # [v0.1.24] Thin Facade -> world/audio/* (32 streams: 23 OGG + 9 WAV, 1P/3P DSP, 0 leaks) [eng-ux-av]
|   |-- env/                           # [v0.2.14 — 3 submodules]: EnvColorLut (81, shared 16x16x16 3D LUT), EnvSkyPresets (486, Crisp VN Sun/Sunset + Smart Glow), EnvQualityAA (288, med 100m PSSM, shadow_blur 0.95)
|   |-- audio/                         # [v0.1.24 — 3 submodules]: AudioBusRig (171), AudioEngineLayer (489), AudioSfxLayer (468)
|   |-- road/                          # [v0.2.5 — 7 submodules]:
|   |                                  #   RoadSplineMath (672), RoadMaterialsFactory (498, +mat_lamp_road_glow + world_origin_offset), RoadSurfaceMesher (665),
|   |                                  #   RoadCurbsTerrain (611), RoadGuardrailsSigns (564, tiered 1/2/3 lamps), RoadPropsMultiMesh (460),
|   |                                  #   RouteCacheRebinder (216)
|   |-- map/                           # [v0.2.14 — 18 submodules, ALL <= 500 L]:
|   |                                  #   RoadGraph (496 L), DemTerrainMesher (498 L, +underpass carve & micro-landuse), RoadJunctionMesher, RiverBridgeBuilder (492 L),
|   |                                  #   RiverbankRevetmentBuilder (211 L, procedural arc-length mossy stone rip-rap skirts +1 DC), UnderpassBuilder (410 L, 2-level concrete U-trough + roof deck + ceiling LEDs + 0 dynamic lights),
|   |                                  #   UrbanGroundLotMesher (459 L, COLOR.a perimeter grime), BuildingPlinthMesher (275 L, deepened Contact AO & terminal collars), Horizon25DBackdrop (382 L, >=650m/haze 0.72 + 360 ridge),
|   |                                  #   CityBlockMesher, StreetDetailMesher, SectorAssetCatalog (247 L, JSON loader res://data/world_catalogs/*.json),
|   |                                  #   SectorAssetBatcher (500 L, Belt-1 shadows on medium + Belt-2+ mirror/shadow cull), RoadsideVergeScatter (483 L), SectorStaticMerger,
|   |                                  #   SectorLampPoolBuilder, SectorBuilder (499 L), SectorStreamer (496 L, distance-aware neighbor streaming + 4-frame cross-sector Vulkan retire + bsvn_belt_tier + XZ >8 km rebase)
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
|   |-- DrivingHUD.gd (379 L)          # Thin Facade -> ui/hud/* (15 submodules incl. HudFieldInteractPill, live side-road speed & origin rebase)
|   |-- SettingsModal.gd (388 L)       # Thin Facade -> ui/settings/* (scrollable 4 tabs + horn preview cleanup + sculpted sub-modals)
|   |-- PauseMenu.gd (394 L)           # [v0.2.11] Thin Facade -> ui/pause/* (552x536, scrollable 16-zone rt01 teleports, Trip Summary, Photo Mode)
|   |-- TelemetryOverlay.gd (495 L)    # Delegates 4-wheel/G-force drawing -> ui/hud/TelemetryChartDrawer
|   |-- hud/                           # [v0.2.0 + seg_02 — 15 submodules]:
|   |                                  #   HudSdfBatcher (586), HudLayout (681), HudMiniMap2D (413, data-driven bilingual route_manifest zones + rebase),
|   |                                  #   HudSteeringControls (363), HudPedalsGearbox (325), HudActionClusters (480),
|   |                                  #   HudActionInput (516), HudTopCluster (707), HudSeatMirrorPanel (417),
|   |                                  #   HudReverseCamOverlay (205), HudOnboardingHints (314), HudFullRouteMap (498),
|   |                                  #   HudSpeedSignOdometer (281), TelemetryChartDrawer (431), HudFieldInteractPill (298)
|   |-- pause/                         # [v0.1.23 — 3 submodules]:
|   |                                  #   TripSessionTracker (129), PauseTripSummary (326), PhotoModeController (494)
|   |-- settings/                      # [v0.2.0 — 5 submodules]:
|   |                                  #   SettingsTabSteer (514), SettingsTabVisual (415), SettingsTabSound (251),
|   |                                  #   SettingsTabOther (422), SettingsSubModals (426)
|   `-- menu/                          # [v0.2.11 — 7 submodules]:
|                                      #   MenuTopBar (630), MenuSidebar (427), Garage3DTurntable (737, Studio Hangar Sky IBL + shared 3D LUT),
|                                      #   GarageCustomizeDrawer (554), FreeDrivePickerDialog (477, scrollable 16-zone rt01 + live DLC reload),
|                                      #   DlcManagerDialog (447, remote Refresh + flush-left cards), MenuSoonDialogs (319)
|
|-- scenes/                            # Entry scenes & thin coordinators (eng-ux-av)
|   |-- BootSplash.tscn / .gd (369 L)  # Thin Facade -> scenes/boot/* (v0.1.28)
|   |-- MainMenu.tscn / .gd (362 L)    # Thin Facade -> ui/menu/* (TopBar DLC Manager, Studio Hangar IBL Garage, MenuBgm lifecycle & Android Back)
|   |-- Main.tscn / .gd (799 L)        # Driving world coordinator (dual-mode rt00/rt01, live >8 km origin rebase + restart reset + deferred cross-sector tp freeze/snap, FieldInteract, Photo/FullMap)
|   |-- main/                          # [v0.2.0 — 1 submodule]: MainRescueAndTrip (145)
|   `-- boot/                          # [v0.2.5 — 3 submodules]:
|                                      #   ShaderPrewarmer (293, 75 warmed shaders incl. vn_headlight_beam + lamp glow), ThreadedAssetQueue (402), LoadingSlideshowUI (496)
|
|-- shaders/ | data/ | assets/         # Shaders (v0.2.14 weathered concrete paved_lots, bank canopy water reflection, soft top/foot horizon + v0.2.10 markings/terrain), Base data/world_catalogs/base_props.json + DLC rt01_world_vn.json & route_manifests/rt01_saigon_dalat.json (13.00 km 3-sector), Base assets 31.73 MB GREEN + 45.71 MB Mobile-Only pack_rt01.pck (196 GLBs + 64 PBRs)
|-- tests/
|   |-- smoke/                         # test_core_smoke.gd (354 L, ~2s)
|   |-- domains/                       # 24 domain suites incl. test_v0214_visual_realism_rev63.gd (30th CI suite)
|   `-- audit/                         # Wave 0-4 regression gates (100% passing)
|-- tools/                             # CI (static_audit, run_tests.py --tier smoke|changed|domains|all, run_godot_guarded), pipeline (build_rt01_dlc_pck.gd, build_dlc_packs.py),
|                                      # map_pipeline (fetch_real_geo, fetch_city_satellite_osm, scouting_v6/* + archive_streetview.py, v0214_rev63_overhaul.py,
|                                      # corridor_kit/{geometry,clearance,scenery,packaging}.py Rev 6.3 for thin build_<seg>_<km>.py, seg_02_bienhoa/*, seg_02b_tamhiep/*),
|                                      # blender/world_vn/* (incl. build_v0214_rev63_kit.py), studio/{test_studio_guards.py,test_corridor_kit.py,workflows/*}
`-- docs/studio/                       # 2-Tier Living Context + MAP_PRODUCTION_STANDARD.md + blueprints/ (ADR-0008 Rev 6.3)
```

---

## 2. Completed `v0.1.17` Monolith Refactor Scorecard (`0` Monoliths Left)
All 10 legacy monoliths (`801 - 4,016` L) were split into Thin Facades (`< 400` L) + `47` domain submodules (`<= 689` L): `RoadBuilder` (`4,016->331` L, 7), `DrivingHUD` (`3,603->356` L, 7), `MainMenu` (`2,950->359` L, 6), `VehiclePhysics` (`1,958->386` L, 5), `SettingsModal` (`1,914->392` L, 6), `BusController` (`1,682->392` L, 4), `BootSplash` (`1,507->369` L, 3), `CockpitAnimator` (`928->491` L, 1), `TelemetryOverlay` (`801->497` L, 1), `DataCatalog`+`DLCManager` (7 in `core/{registry,dlc}/`). Zero grandfathered monoliths remain (`static_audit.py` enforces `<= 800` L hard / `<= 500` L soft).

---

## 3. Data-Driven Content Registry, Staging Hygiene & Domain Test Tiering (Active)
- **Content Registry (`core/registry/*` & `data/world_catalogs/*`):** Buses, routes, world 3D catalogs (`base_props.json` + per-route DLC `rtXX_world_vn.json`), economy, and traffic auto-refresh on `DLC_MOUNTED`.
- **Modular Map Pipeline (`tools/map_pipeline/corridor_kit/` + `scouting_v6/archive_streetview.py`):** From `seg_02` Km 03+, use thin `build_<seg>_<km>.py` (+ `build_<seg>_<km>_*.py` matching `pre_tool_guard.py` `MAP_STAGE_SCRIPT_RE`) calling `corridor_kit/{geometry,clearance,scenery,packaging}.py` (`<= 520` L each); unit-tested in `tools/studio/test_corridor_kit.py`.
- **Domain Test Tiering (`tools/ci/run_tests.py`):** Fast Core Smoke (`tests/smoke/`, `< 60s`) + impact-mapped Domain Suites on PRs / full `30` suites on `main` & `v*` tags.
