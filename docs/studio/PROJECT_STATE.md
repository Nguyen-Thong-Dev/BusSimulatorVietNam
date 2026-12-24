# Project State Snapshot — Bus Simulator Viet Nam

> **Tier-1 Fast-Boot Context (`< 15 KB`):** Read this file + `docs/studio/ARCHITECTURE_MAP.md` first at the start of every session to understand the entire project in seconds without context loss. Updated at the end of every milestone and mechanically verified by `tools/ci/static_audit.py`.

---

## 1. Live Release & Build Baseline
- **Active Version:** `0.1.20` (iOS Build `17` / Android `versionCode 17` — **DONE**, unanimous 3-Pillar Read-Only QA Sign-Off **`PASS` / `PASS_WITH_P2` / `PASS`**; Cockpit v2 Realism: ergonomic stitched-leather steering wheel, two-tone grained OEM dash with 2.5mm panel shut-lines & baked AO, A-pillar trim grain & joints, black quilted leather driver seat, `mat_cpv2_*` PBR calibrator pass-through, 8 VRAM-compressed square PoT textures, Sunset wet/dry ambient balance)
- **Engine & Renderer:** Godot `4.7.2` — Forward Mobile (`driver.ios="metal"`, `driver.android="vulkan"`, `msaa_3d=1` default `MSAA 2x`, `AgX` Filmic Tonemap, `SSAO/SSIL/SDFGI/Volumetric Fog` strictly OFF)
- **Distribution Phase:** Stage A — Market Test (Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` on GitHub Releases). Commercial App Store / Google Play (`StoreService`) deferred to Stage B `v1.0.0+` (`ADR-0006`).
- **Studio Governance:** `ADR-0001` through `ADR-0007` active (9 permanent plugin agents, Sharded 3-Phase Waves up to 12 workers, Single Blender MCP lock, 3-Pillar Read-Only QA veto).

---

## 2. Mobile Size Budget & 3-Tier DLC Traffic Light (`ADR-0002` + `ADR-0007`)
- **Last Shipped Base `.ipa` (`v0.1.19` in `apps.json`):** `39.73 MB` (`41,660,248` bytes)
- **Exported Mobile `assets/` Payload (excluding `packs/`):** `27.88 MB` (`est_base ~ 52.88 MB`)
- **Current DLC Traffic Light Status:** **GREEN (`< 100 MB`)**
  - `GREEN`: `< 100 MB` | `AMBER`: `100 - 124 MB` | `RED`: `125 - 149 MB` (mandatory `.pck` offload) | `HARD FAIL`: `>= 150 MB`
- **DLC Infrastructure Status (SHIPPED in `v0.1.17`):** Real Asset-Only `.pck` `DLCManager` (`core/dlc/*`: `64 KiB` streaming download, `1 MiB` chunked `SHA-256`, `<= 1.8 GiB` cap, `1.25x` free-space check, rollback-safe atomic install, `load_resource_pack(..., false)`) + `tools/pipeline/build_dlc_packs.py` (deterministic PCK v2 packer & Asset-Only gate). Verified live on Vulkan mounting a real `.pck` that dynamically adds a new bus into `MainMenu` 3D Garage.
- **Asset Staging Hygiene (CLEAN in `v0.1.17`):** `0.00 MB` staging bloat inside `assets/models/buses/staging/` (only `.gdignore` sentinel remains; `71.94 MB` / `94` files preserved locally in gitignored `_staging/bluesky_45/` with `.gdignore` + `export_presets.cfg` exclusion).

---

## 3. Active Production Features (Shipped & QA-Verified through `v0.1.20`)
- **Cockpit v2 "Realism" Upgrade (`v0.1.20` — `BSVN-0120`):**
  - **Realistic 1P Driver Cockpit (`assets/models/buses/vn_bluesky_45.glb`, `60,604` scene tris / `52,756` unique tris, `19` mats, `17` images / `18` textures, `9.63 MB` GLB):** Replaced flat uniform-grey cockpit surfaces with two-tone OEM modern coach styling: matte anti-glare black upper dash pad (`mat_cpv2_pad`), pebbled charcoal lower dash/console & A-pillar interior trim with `2.5 mm` panel grooves & shut-line seams (`mat_cpv2_grain`), ergonomic sculpted `7,872`-tri leather steering wheel with thumb scoops, finger ridges, 10h-2h wear sheen, grey stitching, satin hub & concentric brushed-metal ring, black vertically quilted leather driver seat (`Seat_Driver`, `3,152` tris) with grey bolster stitching & dark pedestal, brushed-metal cluster bezel & tinted glass cover (`mat_cpv2_glass`), baked `2K` albedo / `1K` normal / `1K` ORM atlas (`mat_cpv2_cockpit`, all 8 new extracted textures square PoT VRAM-compressed `compress/mode=2` ETC2/ASTC, calibrated against `ADR-0004` Sunset shaded crush). Preserves `127/127` node names/pivots, `8/8` clickable 3D `Btn_*` switches, live `Dash_LCD_Surface` & analog dials, and `100%` identical 1P sightlines (`-17` cockpit glTF primitives `60 -> 43`).
  - **Calibrator Preservation & Regression (`gameplay/vehicle/BusMaterialCalibrator.gd` `500` L, `tests/domains/test_v0120_cockpit_realism.gd`, `tools/pipeline/verify_bus_asset.py` `27/27`):** Added explicit `mat_cpv2_*` pass-through in `BusMaterialCalibrator` preserving authored PBR textures/UV1/normals/AO while retaining `VISUAL_LAYER_COCKPIT`, `SteeringWheel` `cast_shadow = ON`, `0` attribute mismatches, and `livery_body` custom livery swap safety (`173` VI/EN keys, `11/11` CI suites).
- **4-Mode Camera Rig, Live 1P Seat & Dual Mirror Adjuster, Thumb-Sized Controls & Physics/Bi-LED Tuning (`v0.1.19` — `BSVN-0119`):**
  - **4-Mode Camera System (`gameplay/CameraRig.gd` `304` L -> `gameplay/camera/{CameraCockpit1P,CameraExteriorModes,CameraMirrorRig}.gd`):** `COCKPIT_1P` (1P custom seat `X ±10cm, Y ±12cm, Z ±18cm, Pitch ±10 deg, FOV 46-66 deg` + 1-tap screen recenter preserving all 8 3D switches), low-centered heavy `CHASE_3P` (360-deg orbit locked to bus heading, 1-tap recenter, 2-finger pinch / wheel zoom with dynamic ellipsoidal anti-clip shell & ground floor clamp), front-left `WHEEL_FRONT`, and dynamic 5-shot far-to-near `CINEMATIC` director.
  - **Live 1P Seat & Dual Mirror Adjustment (`ui/hud/HudSeatMirrorPanel.gd` `418` L):** Translucent bottom-center floating 3-tab panel (`Ghế 1P`, `Gương Trái`, `Gương Phải` with calibrated seat-pitch-compensated unobstructed mirror previews: `0.00%` HUD/panel overlap on `1280x720` & `1560x720`) accessible from `More (...)` slot 4 (`"1P"` badge, replacing removed Quick-Look button) and `PauseMenu`, auto-saved to `ProfileState` (`172` VI/EN keys, `100%` parity).
  - **Uniform Thumb-Sized Controls & Toast (`50px`):** Enlarged all buttons across `MainMenu` (`TopBar 72px`, `Sidebar 286px`), `GarageCustomizeDrawer`, `FreeDrivePickerDialog`, `MenuSoonDialogs`, `PauseMenu` (`552x536`), `SettingsModal` (`840x624` / `900x640`, zero scroll), and `DrivingHUD` to match the `D/R` shifter while keeping Steering Wheel, Pedals, and `D/R+A/M` unchanged (`0.00%` Left Mirror & `0/8` 3D switch overlap across `hud_scale 0.80..1.30`), plus two-layer cold-start mobile touch press-through protection (`SCEN-v0.1.19-P0-01`).
  - **Ground Clearance, Expressive ECAS Air-Ride, High-Speed Steering & Bi-LED Night Headlights:** `+6cm` static lift (`ChassisCollider` bottom `0.44m`, flush `0.0002m` tires, `0` belly scrapes across speed bumps), lively ECAS air-ride pitch/heave over bumps (`1.342 Hz`, settles `<= 2.5s`), crisp `>= 40 km/h` steering (`~27.1 deg @ 40`, `~18.7 deg @ 60`, `~10.1 deg @ 100 km/h` with `ESC` stability), and powerful warm-white Bi-LED headlights (Cos `85m`, Pha `185m`, `0` shadows / `+0` DC, `1.68-1.73x` brighter road illumination).
- **Commercial Mobile UI/UX Pro Redesign & Thumb Ergonomics (`v0.1.18` — `BSVN-0118`):**
  - 26 4x-supersampled 9-slice sculpted satin-metal UI skins (`assets/textures/ui/skins/*.png`), 40-slot solid-fill HD Retina icon atlas (`hud_icons_atlas.png`), Banana-3 brushed-aluminum Brake & Gas pedals (`hud_pedal_brake.png`, `hud_pedal_gas.png`, zero `"PHANH"/"GA"` text), smooth animated `ui/ToggleSwitch.gd` (`Button` subclass), and live `ProfileState.hud_scale` (`0.80..1.30`).
  - Full-height `MainMenu` sidebar (`88.1%` H, HD icons + `"SẮP RA MẮT"` pills) & `64px` full-bleed TopBar (`69` DC), multi-bus DLC-ready `GarageCustomizeDrawer`, roomy zero-scroll `SettingsModal` (`860x596` on `19.5:9` / `792x576` on `16:9`) & `PauseMenu` (`520x476`), frosted `TelemetryOverlay`, and thumb-ergonomic `DrivingHUD` (horizontal `D / R + A/M` above pedals, `More (...)` 6-disc utility drawer, auto-surfacing crimson tipped-bus Rescue, auto-fit warning banners, `0.00%` Left Mirror & `0/8` 1P 3D switch overlap across `0.80..1.30` on `1280x720` & `1560x720`).
- **Domain-Modular Architecture & Content Registry (`v0.1.17`):**
  - **0 grandfathered monoliths remain (`GRANDFATHERED_LINE_CAPS = {}`):** All 10 primary orchestrators refactored into Thin Facades (`< 400` L, incl. `CameraRig.gd` `304` L, `PauseMenu.gd` `384` L, `SettingsModal.gd` `388` L, `DrivingHUD.gd` `396` L, `GameTheme.gd` `378` L) + `51` focused domain submodules (`<= 793` L max, `0` circular preloads, `0` leaks).
  - **100% Data-Driven `DataCatalog` (`core/registry/*`):** Dynamic bus/route/economy/traffic registry + automatic `EventBus.dlc_pack_status_changed` overlay refresh. `BootSplash`, `MainMenu`, and `RoadBuilder` discover buses/routes dynamically.
  - **Domain-Tiered Automated Tests:** `tests/smoke/test_core_smoke.gd`, `tests/domains/test_dlc_registry.gd`, `tests/domains/test_architecture_facades.gd`, `tests/domains/test_ui_v0118_mobile_redesign.gd`, `tests/domains/test_v0119_camera_physics_ui.gd`, `tests/domains/test_v0120_cockpit_realism.gd` wired alongside historical `tests/audit/test_wave0..4*.gd` (`11/11` suites = `180/180 PASS` in CI).
- **Playable Fleet & Route:**
  - `vn_bluesky_45` (**BlueSky 45 Touring**, `60.6k` tris with Cockpit v2 Realism, `19` mats, `MultiMesh` seats/curtains `134 -> 5` DC, `45` seat anchors, 2K BUSSID PNG livery, pantograph front door, 6 luggage hatches, ECAS kneeling).
  - `rt00_test_corridor` (`4.54 km` closed 4-zone loop, pre-baked 16-subchunk `.scn` cache `2.32 MB`, mounts in `175 ms`).
- **Physics, Graphics & Commercial BUSSID UI/UX (`v0.1.13 - v0.1.16`, 100% Parity Verified in `v0.1.18`):**
  - `12.8t - 17.2t` heavy coach physics, polytropic ECAS (`1.00-1.35 Hz`), speed-sensitive Ackermann + `ESC`, 10-bar air brakes + 3-level zero-heat Retarder, `0`-DC road micro-profile; `AgX` neutral cabin lighting (`-92.6%` blue cast), 4-mode live AA; Banana-3 `BootSplash` (`18` DC, `57/57` shaders `0` cold misses), `MainMenu` 2.5D Garage (`69-75` DC), 5-tab `SettingsModal`, `PauseMenu`, BUSSID `DrivingHUD` + 2D Mini-Map + Eye-Slash mode, VI/EN `Localization` (`173` keys + `8` tips), `UISfx` + `AudioManager` (`0` leaks).
- **Measured Live Forward Mobile Vulkan Performance (`v0.1.20`):**
  - `BootSplash`: `18` DC (`57/57` shaders `0` cold misses) | `MainMenu`: `69` DC Landing / `75` DC Garage (`< 80`) | `Main` 1P Driving: `84-119` avg DC (`DrivingHUD 23-26 <= 32` DC) / Peak `151 << 350` DC | 1P Prims: `108k-216k <= 280k` | 720p `1280x720` Direct `Main` VRAM: `180.88-187.20 MB <= 210 MB` (`1560x720`: `189.51-197.17 MB <= 210 MB`) | Day/Wet/Sunset Dry & Wet 1P Crushed `< 0.06`: `0.00-3.95% << 5.0%` (`0.00%` clipped) | `3x` `MainMenu<->Main` plateau: `0.00 MB` drift (`[196.56, 196.56, 196.56]` MB) | `0` ObjectDB/Resource/Orphan leaks (`70/70` Live Vulkan PNGs inspected via `read_file`).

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
- Pre-existing (`BUG_LEDGER.md`): `BUG-V017-P2-01` (Godot 4.7.2 Vulkan 7 Texture RID exit warning, `0` leaks), `BUG-V0112-P2-01`, `BUG-V0113-P2-01`, `SCEN-v0.1.13-P2-01`, `BUG-V0120-P2-01` (minor macro close-up cluster ridge & driver seat lower cushion bevel facets).
- Logged in `v0.1.17`-`v0.1.18` QA (easy polish in `v0.2.0`): `AUDIT-V0117-P2-01` (`build_dlc_packs.py --use-godot` PS5.1 array arg), `AUDIT-V0117-P2-03` (`Main.gd`/`HudMiniMap2D.gd` consume dynamic `route_id`), `SCEN-v0.1.17-P2-01` (reset `current_gear=1` on rescue), `SCEN-v0.1.17-P2-02` + `SCEN-v0.1.18-P2-03` (remove unused `template_livery_path` from `BusRegistry` preload & release menu backdrop caches to reclaim ~20 MB desktop High VMA headroom).

---

## 6. Next Priority Milestones (`ROADMAP.md`)
1. **NEXT — `v0.2.0` (`BSVN-020`):** Vietnamese Mixed Traffic AI (`world/traffic/`: motorbikes, cars, trucks, traffic lights), BOT Toll Gates, Terminal Boarding using `45` seat anchors & VND Economy (`world/economy/`).
2. **UPCOMING — `v0.3.0` (`BSVN-030`):** Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Multi-Tone VN Air Horns & Dynamic Rain/Fog Weather (split `EnvironmentLighting.gd` before expanding weather).
3. **UPCOMING — `v0.4.0` (`BSVN-040`):** Signature Route `rt01_saigon_dalat` (QL20 Bao Loc Pass - Da Lat) via Asset-Only `.pck` DLC + Public Stage A Market Test (`SideStore .ipa` + `Android .apk`).

---

## 7. Quick Pointer Index
- Exact folder & 51-submodule map -> `docs/studio/ARCHITECTURE_MAP.md`
- Sharded contracts -> `docs/studio/TECH_CONTRACTS.md` & `docs/studio/contracts/*.md`
- Active Kanban -> `docs/studio/SPRINT_BOARD.md` | Roadmap -> `ROADMAP.md` | Bugs -> `docs/studio/BUG_LEDGER.md`
