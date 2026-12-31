# Architecture & Module Map — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Authoritative map of every directory, Thin Facade boundary, and all `100` shipped domain submodules (`v0.2.23` Build `49` — `BSVN-043` 6-Pillar Graphics Overhaul `ADR-0008 Rev 6.6` DONE 3/3 QA, `20.76 km` 5-sector `rt01`, `229` World VN + `7` smooth LOD0 Base Traffic GLBs + `73` World VN + `3` Auto Atlas PBRs, `82` prewarmed shaders, `39` CI suites).
> **Rule:** Never add large new features directly into a Thin Facade (`< 400` L). Create focused `150 - 500` line modules in the matching domain subfolder (`<= 800` hard CI cap in `static_audit.py`; `0` grandfathered monoliths remain).

---

## 1. Shipped Domain-Modular Repository Tree (`v0.2.23`)

```text
C:\BusSimulatorVietNam\
|-- AGENTS.md / ROADMAP.md             # Studio rules & living master roadmap
|-- project.godot / export_presets.cfg # Godot 4.7.2 Forward Mobile (excludes rt01 DLC & data/world_catalogs/rt*.json into .pck)
|-- apps.json / dlc_manifest.json      # SideStore feed & Asset-Only Mobile-Only .pck DLC manifest (pack_rt01 70.34 MB 20.76 km 5-sector, depends_on)
|-- _staging/                          # Gitignored + .gdignore local Blender/StreetView/QA archive
|
|-- core/                              # Autoloads & platform services (eng-platform-devops)
|   |-- EventBus.gd                    # Frozen global signal bus (+ world_origin_rebased)
|   |-- GameConstants.gd (279 L)       # Frozen layers, budgets (seg_01 med 305 DC/335k Prims, 260/300 MB VRAM, Rev 6.3-6.6 invariants, Main <=400L, v0.3.0+ Traffic/Economy caps)
|   |-- DataCatalog.gd (113 L)         # Thin Facade -> core/registry/* + SectorAssetCatalog reload_catalogs on MOUNTED
|   |-- ProfileState.gd (494 L)        # Persistent user save (SAVE_VERSION = 3, per-bus fuel/hp, mobile med 0.70, controls, graphics, BGM)
|   |-- ProfileSerializer.gd (291 L)   # Extracted ProfileState serializer, locked-realistic, BGM & dynamic rt01 zone sanitizers
|   |-- ProfileShaderCache.gd (124 L)  # Extracted OTA shader-cache invalidation helper
|   |-- DLCManager.gd (282 L)          # Thin Facade -> core/dlc/* (_auto_mount_installed_packs on boot)
|   |-- Localization.gd (644 L)        # Bilingual VI/EN lookup (440 keys + 8 tips, 100% parity)
|   |-- UISfx.gd (245 L)               # Global tactile UI audio (5 WAVs) + 3-horn live preview + Master bus sync (0 leaks)
|   |-- MenuBgm.gd (345 L)             # Global Menu/Garage 3-track electronic BGM autoload (shuffle, crossfade, 0 leaks)
|   |-- registry/                      # BusRegistry (239), RouteRegistry (250, PCK list_directory), ContentRegistry (169)
|   |-- dlc/                           # DlcManifestLoader (362, semver + depends_on), DlcVerifier (255), DlcPackMounter (313), DlcDownloader (291)
|   `-- store/                         # [Stage B v1.0+] StoreService (StoreKit 2 / Play Billing)
|
|-- gameplay/                          # Player coach simulation & rig (eng-vehicle-physics)
|   |-- BusController.gd (380 L)       # Thin Facade -> gameplay/vehicle/Bus*, BusSystemsController & CockpitRayInteract (+ 1P Windshield FX, Bi-LED globals, 3D Horn)
|   |-- VehiclePhysics.gd (394 L)      # Thin Facade -> gameplay/vehicle/Vehicle*/Ecas*/Steering*/AirBrake*/RoadMicro*/CruiseAndDamage
|   |-- CockpitAnimator.gd (494 L)     # Delegates DashLCDViewport -> CockpitLcdRenderer (73-deg Crossed-X wipers + wiper_level getter)
|   |-- CameraRig.gd (361 L)           # [v0.1.27] Thin Facade -> gameplay/camera/* (4 modes + 1P seat + dual mirrors + Reverse Cam PiP, No-Haptic collision shake)
|   |-- camera/                        # [v0.2.5 — 4 submodules]:
|   |                                  #   CameraCockpit1P (238), CameraExteriorModes (538), CameraMirrorRig (342, mobile 160x320/100m/20Hz),
|   |                                  #   CameraReverseRig (151)
|   `-- vehicle/                       # [v0.2.23 — 13 submodules]:
|                                      #   VehicleDrivetrain (486), EcasAirSuspension (497), SteeringAndEsc (413),
|                                      #   AirBrakeThermal (354), RoadMicroProfile (63), CruiseAndDamage (321),
|                                      #   BusMaterialCalibrator (724, 1 central Bi-LED + global shader cutoff + cabin/cockpit light isolation), BusCockpitLookDev (266, mat_cpv2_* grain/acrylic), BusLiveryLoader (137), BusCabinOptimizer (279),
|                                      #   BusSystemsController (257), CockpitRayInteract (241), CockpitLcdRenderer (270)
|
|-- world/                             # Streaming world, roads, traffic, audio, env
|   |-- RoadBuilder.gd (376 L)         # Thin Facade -> world/road/* (+ 2-tier selective roadside shadows & tiered lamps + glow pools) [eng-world-traffic]
|   |-- WorldStreamer.gd (398 L)       # Dual-mode Thin Facade: legacy rt00 + v0.2.0 SectorStreamer (+ check_and_rebase_origin / reset_world_origin) [eng-world-traffic]
|   |-- EnvironmentLighting.gd (396 L) # [v0.2.23] Thin Facade -> world/env/* (Dynamic Day/Night, night shadow auto-off, Smart Glow, probe rebake, res scale, globals) [eng-ux-av]
|   |-- AudioManager.gd (346 L)        # [v0.1.24] Thin Facade -> world/audio/* (32 streams: 23 OGG + 9 WAV, 1P/3P DSP, 0 leaks) [eng-ux-av]
|   |-- env/                           # [v0.2.23 — 3 submodules]: EnvColorLut (81, shared 16x16x16 3D LUT), EnvSkyPresets (496, 2048x1024 HDRI .exr + Smart Glow), EnvQualityAA (394, dynamic 1024/2048 shadows, MetalFX/Bilinear, probe rebake)
|   |-- audio/                         # [v0.1.24 — 3 submodules]: AudioBusRig (171), AudioEngineLayer (489), AudioSfxLayer (468)
|   |-- road/                          # [v0.2.5 — 7 submodules]:
|   |                                  #   RoadSplineMath (672), RoadMaterialsFactory (498, +mat_lamp_road_glow + world_origin_offset), RoadSurfaceMesher (665),
|   |                                  #   RoadCurbsTerrain (611), RoadGuardrailsSigns (564, tiered 1/2/3 lamps), RoadPropsMultiMesh (460),
|   |                                  #   RouteCacheRebinder (216)
|   |-- map/                           # [v0.2.23 — 20 submodules, ALL <= 500 L]:
|   |                                  #   RoadGraph (496 L), DemTerrainMesher (498 L), RoadJunctionMesher, RiverBridgeBuilder (492 L), RiverbankRevetmentBuilder (211 L),
|   |                                  #   UnderpassBuilder (410 L), UrbanGroundLotMesher (459 L), BuildingPlinthMesher (280 L, bus_station/madagui/boulder/granite skip), Horizon25DBackdrop (433 L, >=650m/haze + forest FarRing360),
|   |                                  #   CityBlockMesher, StreetDetailMesher (493 L, auto-snapped pole_span), SectorAssetCatalog (247 L, JSON catalogs),
|   |                                  #   SectorAssetSanitizer (380 L, auto ground/terrace/elev-deck/4-corner snap, normal<=0.45, skip-mat vcol=false, vn_foliage_mobile & vn_granite_triplanar), SectorShaderBinder (260 L, vn_arch_weathered_mobile & vn_parallax_interior shared cache),
|   |                                  #   SectorAssetBatcher (499 L, Belt-1 shadows, UV2 detail, rock tint, parked veh lod_bias=0.42, ImporterMesh LODs), RoadsideVergeScatter (493 L, 1.65 m urban pad), SectorStaticMerger,
|   |                                  #   SectorLampPoolBuilder, SectorBuilder (499 L), SectorStreamer (498 L, neighbor stream + 4-frame retire + foliage wind + >8km rebase global)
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
|   |                                  #   HudReverseCamOverlay (205), HudOnboardingHints (314), HudFullRouteMap (500, active _zones bilingual waypoint labels),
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
|   |-- Main.tscn / .gd (355 L)        # [v0.2.15] Thin Facade (<400 L) -> scenes/main/* (world session, modals, rescue/trip)
|   |-- main/                          # [v0.2.15 — 3 submodules]: MainRescueAndTrip (167), MainWorldSession (433, origin rebase/deferred tp/field interact), MainModalCoordinator (240)
|   `-- boot/                          # [v0.2.23 — 3 submodules]:
|                                      #   ShaderPrewarmer (319, 82 warmed shaders incl. vn_arch_weathered_mobile + vn_parallax_interior + vn_granite_triplanar + vn_foliage_mobile), ThreadedAssetQueue (405, .exr sky), LoadingSlideshowUI (496)
|
|-- shaders/ | data/ | assets/         # Shaders (vn_arch_weathered_mobile + vn_parallax_interior + Height-Splat + Bi-LED + Aniso 8x + vn_granite_triplanar + vn_foliage_mobile), Base 3 HDRI .exr + 7 smooth LOD0 Traffic GLBs & 1024 Auto Atlas (Base 47.21 MB GREEN) + 70.34 MB Mobile-Only pack_rt01.pck (229 World VN GLBs + 73 PBRs)
|-- tests/
|   |-- smoke/                         # test_core_smoke.gd (354 L, ~2s)
|   |-- domains/                       # 33 domain suites incl. test_v0223_graphics_overhaul_rev66.gd (39th CI suite)
|   `-- audit/                         # Wave 0-4 regression gates (100% passing)
|-- tools/                             # CI (static_audit Rev 6.5 Light CI, run_tests.py --tier smoke|changed|domains|all, run_godot_guarded), pipeline (build_rt01_dlc_pck.gd, build_dlc_packs.py),
|                                      # map_pipeline (fetch_real_geo, scouting_v6/*, v0214/v0215/v0218_pole_wire_overhaul.py, corridor_kit/* Rev 6.5, seg_03_ql20/*, seg_04_tanphu/build_seg04_km01..02*.py),
|                                      # blender/{traffic/build_v0215_base_traffic_vehicles.py, world_vn/{fix_v0215_rev64_pbr_normals.py, build_v0215_rev64_machinery_barges.py, build_seg03_km01..03_*_kit.py, build_seg04_km01..02_*_kit.py, verify_world_vn_assets.py}}, studio/{test_studio_guards.py,test_corridor_kit.py,workflows/*}
`-- docs/studio/                       # 2-Tier Living Context + ARCHIVE/ + MAP_PRODUCTION_STANDARD.md + blueprints/ (ADR-0008 Rev 6.5)
```

---

## 2. Completed Monolith Refactor Scorecard (`0` Monoliths Left)
All 10 legacy monoliths (`801 - 4,016` L) + `Main.gd` (`799 -> 355` L in `v0.2.15`) are split into Thin Facades (`< 400` L) + `100` domain submodules (`<= 800` L hard / `<= 500` L soft in `static_audit.py`). Zero grandfathered monoliths remain.

---

## 3. Data-Driven Content Registry, Map Pipeline & Test Tiering
- **Content Registry (`core/registry/*` & `data/world_catalogs/*`):** Buses, routes, world 3D catalogs (`base_props.json` + DLC `rtXX_world_vn.json`), economy, and traffic auto-refresh on `DLC_MOUNTED`.
- **Map Pipeline (`tools/map_pipeline/corridor_kit/`):** Thin `build_<seg>_<km>.py` scripts call `corridor_kit/{geometry,clearance,scenery,packaging}.py` (`test_corridor_kit.py` `41/41`).
- **Test Tiering (`tools/ci/run_tests.py`):** Fast Core Smoke (`tests/smoke/`, `< 60s`) + impact-mapped Domain Suites on PRs / full `39` suites on `main` & `v*` tags.
