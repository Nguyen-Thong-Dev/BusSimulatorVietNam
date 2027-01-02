# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 9 KB`):** Authoritative map of every directory, `15` Thin Facades (`< 400 L`), and `103` domain submodules (`v0.2.28` B54 DONE 4/4 QA PASS, 100% Mobile-Only Runtime, `ADR-0008 Rev 6.6` — `24.58 km` 6-sector `rt01`, `254` World VN + `7` LOD0 Base Traffic GLBs + `81` PBRs, `86` prewarmed shaders, `44` CI suites).
> **Rule (`ADR-0007`):** Keep entry scripts `< 400 L` (`scenes/Main.gd <= 400 L` hard CI lock); place domain logic in `150-500` L submodules (`<= 800` hard cap, `0` monoliths).

---

## 1. Domain-Modular Repository Tree (`v0.2.28` B54 DONE 4/4 QA)

```text
C:\BusSimulatorVietNam\
|-- AGENTS.md / ROADMAP.md             # Studio rules & living master roadmap
|-- project.godot / export_presets.cfg # Godot 4.7.2 100% Mobile-Only (1024 shadow, Aniso 8x, 7 globals; excludes rt01 DLC)
|-- apps.json / dlc_manifest.json      # SideStore feed & Mobile-Only .pck manifest (pack_rt01 81.75 MB 24.58 km)
|-- _staging/                          # Gitignored + .gdignore local archive (tools/studio/cleanup_staging.py)
|
|-- core/                              # Autoloads & platform services (eng-platform-devops)
|   |-- EventBus.gd / GameConstants.gd # Global signals (+ world_origin_rebased); Rev 6.6 SSOT budgets, QA caps, allow_dev_desktop_input()
|   |-- MobileSafeArea.gd (119 L)      # Live OS safe-area + 4-aspect QA viewport presets (iphone_195_9/android_20_9/ipad_4_3/flat_16_9)
|   |-- DataCatalog.gd (113 L)         # Thin Facade -> core/registry/{BusRegistry,RouteRegistry,ContentRegistry}
|   |-- ProfileState.gd                # SAVE_VERSION=3 (default medium/0.70) -> ProfileSerializer, ProfileShaderCache
|   |-- DLCManager.gd (312 L)          # Thin Facade -> core/dlc/{DlcManifestLoader,DlcVerifier,DlcPackMounter,DlcDownloader}
|   |-- Localization.gd (155 L)        # Thin Loader -> data/locales/{vi,en}.json (450 keys + 8 tips, 100% parity, 0 PC hints)
|   |-- UISfx.gd / MenuBgm.gd          # Global UI/horn-preview SFX + 3-track Menu BGM (0 leaks)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (380 L)       # Thin Facade -> gameplay/vehicle/Bus*, BusSystemsController, CockpitRayInteract
|   |-- VehiclePhysics.gd (394 L)      # Thin Facade -> gameplay/vehicle/Vehicle*, Ecas*, Steering*, AirBrake*, RoadMicro*, CruiseAndDamage
|   |-- CockpitAnimator.gd             # Delegates DashLCD -> CockpitLcdRenderer (Crossed-X wipers)
|   |-- CameraRig.gd (361 L)           # Thin Facade -> gameplay/camera/{CameraCockpit1P,CameraExteriorModes,CameraMirrorRig,CameraReverseRig}
|   `-- vehicle/ (13)                  # VehicleDrivetrain, EcasAirSuspension, SteeringAndEsc, AirBrakeThermal, RoadMicroProfile,
|                                      # CruiseAndDamage, BusMaterialCalibrator, BusCockpitLookDev, BusLiveryLoader,
|                                      # BusCabinOptimizer, BusSystemsController, CockpitRayInteract, CockpitLcdRenderer
|
|-- world/                             # Streaming world, roads, traffic, audio, env
|   |-- RoadBuilder.gd (376 L)         # Thin Facade -> world/road/ (7): RoadSplineMath, RoadMaterialsFactory, RoadSurfaceMesher,
|   |                                  #   RoadCurbsTerrain, RoadGuardrailsSigns, RoadPropsMultiMesh, RouteCacheRebinder
|   |-- WorldStreamer.gd (398 L)       # Dual-mode Thin Facade: legacy rt00 + SectorStreamer (+ origin rebase)
|   |-- EnvironmentLighting.gd (385 L) # Thin Facade -> world/env/{EnvColorLut,EnvSkyPresets,EnvQualityAA}
|   |-- AudioManager.gd (346 L)        # Thin Facade -> world/audio/{AudioBusRig,AudioEngineLayer,AudioSfxLayer} (32 streams)
|   |-- map/ (21, ALL <= 500 L)        # RoadGraph, DemTerrainMesher, RoadJunctionMesher, MountainPassMesher, RiverBridgeBuilder,
|   |                                  # RiverbankRevetmentBuilder, UnderpassBuilder, UrbanGroundLotMesher, BuildingPlinthMesher,
|   |                                  # Horizon25DBackdrop, CityBlockMesher, StreetDetailMesher, SectorAssetCatalog,
|   |                                  # SectorAssetSanitizer, SectorShaderBinder, SectorAssetBatcher, RoadsideVergeScatter,
|   |                                  # SectorStaticMerger, SectorLampPoolBuilder, SectorBuilder, SectorStreamer
|   |-- interact/ (6)                  # FieldInteractController, FuelPadTrigger, RepairBayTrigger, RestBayTrigger, BotLaneTrigger, TurnaroundZone
|   `-- traffic/ | economy/            # [v0.3.0 NEXT] TrafficManager, MotorbikeAI, VehicleAI, TrafficLights, TerminalBoarding, EconomyManager
|
|-- ui/                                # Commercial BUSSID x TOE3 Mobile UI/UX (eng-ux-av)
|   |-- GameTheme.gd / ToggleSwitch.gd / VectorIconDrawer.gd / TelemetryOverlay.gd
|   |-- DrivingHUD.gd (379 L)          # Thin Facade -> ui/hud/ (16): HudSdfBatcher, HudLayout, HudMiniMap2D, HudSteeringControls,
|   |                                  #   HudPedalsGearbox, HudActionClusters, HudActionInput, HudTopCluster, HudSeatMirrorPanel,
|   |                                  #   HudReverseCamOverlay, HudOnboardingHints, HudFullRouteMap, HudFullMapLabelPlacer (177 L),
|   |                                  #   HudSpeedSignOdometer, TelemetryChartDrawer, HudFieldInteractPill
|   |-- SettingsModal.gd (388 L)       # Thin Facade -> ui/settings/ (5): SettingsTab{Steer,Visual,Sound,Other}, SettingsSubModals
|   |-- PauseMenu.gd (394 L)           # Thin Facade -> ui/pause/ (3): TripSessionTracker, PauseTripSummary, PhotoModeController
|   `-- menu/ (7)                      # MenuTopBar, MenuSidebar, Garage3DTurntable, GarageCustomizeDrawer,
|                                      # FreeDrivePickerDialog, DlcManagerDialog, MenuSoonDialogs
|
|-- scenes/                            # Entry scenes & thin coordinators (eng-ux-av)
|   |-- BootSplash.tscn/.gd (369 L)    # Thin Facade -> scenes/boot/{ShaderPrewarmer (86),ThreadedAssetQueue,LoadingSlideshowUI}
|   |-- MainMenu.tscn/.gd (362 L)      # Thin Facade -> ui/menu/* (TopBar DLC, Studio Hangar IBL Garage, MenuBgm)
|   `-- Main.tscn/.gd (358 L)          # Thin Facade (<= 400 L lock) -> scenes/main/{MainRescueAndTrip,MainWorldSession,MainModalCoordinator}
|
|-- shaders/ | data/ | assets/         # Base 47.22 MB GREEN (3 HDRI .exr, 3 terrain PBRs, 7 LOD0 Traffic GLBs) + 81.75 MB pack_rt01.pck
|-- tests/                             # smoke/ (1), domains/ (38), audit/ (5) -> 44 CI suites (incl. Suite 44 Mobile UI Matrix)
|-- tools/                             # Python Thin Facades (ci/audit/, world_vn/asset_spec.json) + tools/qa/ (4-Pillar, 0 B in build) + _archive/
`-- docs/studio/                       # 2-Tier Living Context + ARCHIVE/ + contracts/ + MAP_PRODUCTION_STANDARD.md + blueprints/
```

---

## 2. Thin Facade Scorecard, Registry & Test Tiering
- **Thin Facades (`0` Monoliths):** All `15` entry scripts `< 400 L` (`Main.gd = 358 <= 400 L`), `103` submodules `<= 500 L` soft / `<= 800 L` hard (`static_audit.py`).
- **Content Registry (`core/registry/*`, `data/world_catalogs/*`):** Data-driven buses, routes, `base_props.json` + DLC `rtXX_world_vn.json`, auto-reloaded on `DLC_MOUNTED`.
- **Tooling & Staging:** See `tools/README.md` (active reusable libs, `tools/qa/` 4-pillar harnesses, per-sector vs legacy archive) and `tools/studio/cleanup_staging.py`.
- **Test Tiering & Sharding (`tools/ci/run_tests.py`):** `--tier smoke|changed|domains|all` + `--shard <idx>/<total>` across `44` Godot suites (`132/132` Guards, `54/54` Kit).
