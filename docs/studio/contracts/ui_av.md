# Contract 4 — Forward Mobile Graphics, Lighting, Audio, Scene Flow & BUSSID UI/UX

> **Active Version:** `0.2.28` (`ADR-0008 Rev 6.6`) | **Owners:** `eng-ux-av`, `eng-platform-devops`, `art-blender-lead`, `eng-world-traffic`, `eng-vehicle-physics`
> **Historical Sections:** `v0.1.18 - v0.1.26` archived in `docs/studio/ARCHIVE/CONTRACT_ui_av_v0.1.18_v0.1.26.md`; Sections 6-10 (`v0.1.27 - v0.2.14`) archived in `docs/studio/ARCHIVE/CONTRACT_UI_AV_v0.1.27_v0.2.14.md`.

---

## 1. Renderer, Drivers, Anti-Aliasing, Budgets & Boot Safety (`project.godot`, `core/GameConstants.gd`)
- **Renderer & Drivers:** Forward Mobile (`renderer/rendering_method = "mobile"`, `.mobile = "mobile"`), `driver.ios = "metal"`, `driver.android = "vulkan"`.
- **Boot & Memory Locks (enforced by `static_audit.py`):**
  - `run/main_scene = "res://scenes/BootSplash.tscn"`, `threading/worker_pool/max_threads = 32`
  - `anti_aliasing/quality/msaa_3d = 1` (`MSAA 2x`), `textures/default_filters/anisotropic_filtering_level = 3` (`8x`)
  - `reflections/reflection_atlas/reflection_size = 256`, `reflection_count = 4`; `positional_shadow/atlas_size = 0` (`.mobile = 0`); `directional_shadow/size.mobile = 1024` (dynamically `2048` on `High` via `RenderingServer.directional_shadow_atlas_set_size(2048, true)`)
  - `textures/vram_compression/import_etc2_astc = true`; `7` `[shader_globals]`: `bsvn_hl_pos`, `bsvn_hl_fwd`, `bsvn_hl_right`, `bsvn_hl_params`, `bsvn_night_factor`, `bsvn_graphics_tier`, `bsvn_world_origin_offset`
  - Heavy mobile post-FX strictly OFF everywhere: `ssao_enabled`, `ssil_enabled`, `sdfgi_enabled`, `volumetric_fog_enabled = false`.
- **Canonical Rev 6.6 Performance & VRAM Budgets (`GameConstants.gd`):**
  - `Medium` (mobile default): `<= 305` DC target (`< 350` hard), `<= 335k` 1P Prims (`<= 360k` hard), `<= 260 MB` soft VRAM (`<= 300 MB` hard).
  - `High`: `<= 400` DC, `<= 360k` 1P Prims, `<= 300 MB` hard VRAM, `2048` directional shadow atlas.
  - Base package `< 100 MB GREEN` (`150 MB` CI hard fail), `0` ObjectDB/Resource/Orphan leaks.
- **Square-Only Mobile VRAM Invariant:** Every `compress/mode=2` (`.etc2.ctex`) texture MUST be square PoT; all `*_normal.png.import` set `compress/high_quality=true`; non-square 2D/UI/loading/cockpit/HDRI textures use `compress/mode=0`.

---

## 2. AgX Lighting, 2K HDRI Skies, 3D LUT, Night Isolation & Highland Mist (`world/EnvironmentLighting.gd`)
- **Skyboxes (`2048x1024` CC0 Linear HDRI `.exr`):** `assets/textures/sky/sky_vn_{day,sunset,night}.exr` via `shaders/vn_tropical_sky.gdshader` (`hdr_compression=1`, 1 active sky in VRAM). Separates visible camera sky (`!AT_CUBEMAP_PASS`) from IBL/reflection (`AT_CUBEMAP_PASS` allowing HDR specular highlights up to `5.5` while keeping diffuse sky irradiance neutral and `smoothstep` edges strictly monotonic for Apple Metal).
- **Shared 3D LUT & Crisp Sunlit Balance (`world/env/{EnvColorLut,EnvSkyPresets,EnvQualityAA}.gd`):**
  - `TONE_MAPPER_AGX` + shared per-owner `16x16x16` RGB8 `EnvColorLut` 3D LUT (`~12 KB`, `+0` DC, `G=0.000` shadow lift preventing 1P cockpit green cast; attached in Driving World & 3D Garage, `null` on `_mirror_env`).
  - Guardrails (`GameConstants.gd`): Day Dry `adjustment_contrast` in `[1.02, 1.08]` (`1.05`), `adjustment_saturation` in `[0.94, 1.03]` (`0.98`), `medium` PSSM `100 m` / `high` `106 m` (`shadow_blur = 0.95 >= 0.85`), Day `sun_energy = 2.30`, `shadow_opacity = 0.94`, `sky_contrib = 0.48`.
  - **5-Layer Visual Mask & 4-Pillar Night Invariants:** `VISUAL_MASK_MIRROR_CAM = VISUAL_LAYER_WORLD` (`mirror_lights == 0` at night); `SunMoonLight.shadow_enabled == false` when `night_factor >= 0.85` (`ContactShadowAO` intact); `<= 1` central Bi-LED `SpotLight3D` (`light_projector = null`) + volumetric Fresnel `HeadlightBeamsMesh` (`0` DC in 1P/OFF); pooled streetlamps `Low 1 / Med 2 / High 3` + batched unlit road glow pools (`0` DC by day); `CockpitDayFillLight == 0.0` at night & `CabinLight_Driver`/`CabinLight_Passenger` isolated to `VISUAL_LAYER_COCKPIT`/`VISUAL_LAYER_CABIN`.
  - **2-Tier Highland Altitude Mist (`v0.2.24` + `v0.2.28`):** `set_player_altitude_m(altitude_m, force)` modulates Forward Mobile exponential fog via Tier-1 `smoothstep(130.0, 235.0, altitude_m)` (Đèo Chuối, `0.0` at `Y <= 130 m`) and Tier-2 `smoothstep(260.0, 620.0, altitude_m)` (`get_high_pass_factor()`, cool silver-blue Đèo Bảo Lộc mist leaving `<= 260 m` untouched; `0` Volumetric Fog, `0` Mirror Fog, `+0` DC/VRAM).
  - **Upscaling & Probe Rebake (`EnvQualityAA.gd`):** `METALFX_SPATIAL` on iOS Metal / safe `BILINEAR` on Forward Mobile Vulkan when `scaling_3d_scale < 0.999`; single deferred synchronous `UPDATE_ONCE` `BusReflectionProbe` rebake 1 frame after sky/wetness switches (`0` stale night cubemaps).
- **Frozen `EnvironmentLighting` APIs:** `apply_graphics_quality(quality)`, `get_graphics_quality()`, `apply_anti_aliasing_mode(mode)`, `get_anti_aliasing_mode()`, `get_mirror_environment()`, `register_bus_reflection_probe(probe)`, `request_reflection_probe_update(pos)`, `get_reflection_probe()`, `is_wet_weather_active()`, `set_custom_hdri_panorama(tex)`, `set_player_altitude_m(altitude_m, force)`, `get_highland_mist_factor()`, `get_high_pass_factor()`, `compute_target_3d_scale(quality, is_mobile)`.

---

## 3. Leak-Free Real-Sample Audio (`world/AudioManager.gd`)
- `32` audio streams (`23` mastered OGG Vorbis `~740 KB` + `9` preserved WAVs) via `world/AudioManager.gd` (`< 400 L` Thin Facade) -> `world/audio/{AudioBusRig,AudioEngineLayer,AudioSfxLayer}.gd`, all bound ONCE to dedicated fixed `AudioStreamPlayer`s (`0` runtime `.stream` hot-swaps, `0` ObjectDB/Resource/AudioServer bus leaks).
- **Real-Time 1P/3P DSP (`AudioBusRig.gd`):** Dynamic `BSVN_Exterior` (`LPF 1580 Hz` + `EQ6` cabin floor warmth + tight `0.11` wet early reflections + `-2.0 dB` in `COCKPIT_1P`; bypassed in `3P`) and `BSVN_Cockpit` (`0 dB` in `1P`, `-14 dB` in `3P`), interpolated over `~165 ms` on `EventBus.bus_camera_mode_changed`.
- **Engine v4 (`AudioEngineLayer.gd`, `17` players):** `6` unloaded + `5` heavy-load RPM bands (`<= 4` active decoders), off-throttle `engine_brake_decel`, soft `turbo_spool` (`<= 0.14`) + `turbo_flutter`, 3-level `retarder_whine`, `engine_start.ogg` (`3.20s`), and `engine_stop.ogg` (`2.20s`).
- **3 Horns, Wipers & 1P/3P Rain (`AudioSfxLayer.gd`, `15` players):** `3` dedicated horn players (`horn_air`, `horn_ngan`, `horn_city`), phase-locked `wiper_up`/`wiper_down`, stereo `rain_exterior_3p`/`rain_interior_1p`, plus `8` pneumatic/cabin/collision one-shots. Separate `master`/`engine`/`sfx` volumes; `core/UISfx.gd` provides `3` fixed `~0.45s` horn preview players and `core/MenuBgm.gd` provides `3` original electronic Menu BGM tracks.

---

## 4. Commercial BUSSID x TOE3 Theme, Scene Flow & HUD Ergonomics
- **Theme & Fonts (`ui/GameTheme.gd`, `assets/fonts/`):** Dark charcoal/gunmetal + warm amber, 26 9-slice satin-metal skins, 40-icon HD atlas (`hud_icons_atlas.png` incl. `"cabin_led"`), Banana-3 pedals & wheel, SIL OFL 1.1 Vietnamese fonts (`ChakraPetch`, `BeVietnamPro`).
- **`BootSplash` (`scenes/BootSplash.tscn/.gd` -> `scenes/boot/*`):** Pure-2D (`0 Node3D`, `0 SubViewport`, `0` emojis), Frame 1 `< 50 ms`, warms **`86/86`** Forward Mobile shaders (`ShaderPrewarmer.gd`, incl. `vn_foliage_mobile`, `vn_granite_triplanar`, `vn_arch_weathered_mobile`, `vn_parallax_interior`, `vn_valley_mist`, and `detail_enabled` cockpit variants; `0` cold misses), preloads `sky_vn_day.exr` via `ThreadedAssetQueue.gd`, reusable `BootSplash.launch_scene_transition(tree, target_scene_path, status_key)` (`0.00 MB` VRAM drift).
- **`MainMenu` (`scenes/MainMenu.tscn/.gd` -> `ui/menu/*`):** Studio Hangar Sky IBL + shared 3D LUT turntable (`< 80 DC`), TopBar cobalt `DLC` button (`DlcManagerDialog`), scrollable 15-zone `FreeDrivePickerDialog`, `GarageCustomizeDrawer`, and `MenuBgm`.
- **`SettingsModal` (`ui/SettingsModal.gd` -> `ui/settings/*`):** Scrollable 4-tab modal (`TAB_DRIVING` incl. horn style w/ live preview, `TAB_VISUAL`, `TAB_SOUND`, `TAB_OTHER`) + pre-decode PNG livery validator.
- **`PauseMenu` (`ui/PauseMenu.gd` -> `ui/pause/*`):** Scrollable 15-zone `rt01` teleports, Trip Summary, and Photo Mode (`+0` SubViewport).
- **`DrivingHUD` (`ui/DrivingHUD.gd` -> `ui/hud/*`, 15 submodules) & `TelemetryOverlay`:** Batched 2-layer HUD, symmetric `left_circ == r_circ`, `CC` on Right Row 2 Col 0 (`[ < | CC XX | > ]` above shifter), `R0..R3` & `LED/L1/L2` in `More (...)`, center-hub steering wheel horn (2D HUD + 3D 1P cockpit), 1P Seat & Dual Mirror Adjuster, live side-road QCVN speed sign, `HudFullRouteMap`, `HudFieldInteractPill`, No-Haptic collision shake, `0.00%` Left Mirror & `0/8` 1P 3D switch overlap.

---

## 5. Active `ADR-0008 Rev 6.6` Bi-LED Cutoff & 1P Cockpit Look-Dev Contract (`v0.2.23 - v0.2.24`)
- **Global-Uniform Forward Mobile Bi-LED Cutoff (`+0 DC`, `0` extra lights):** `BusMaterialCalibrator.gd` & `BusController.gd` keep `SpotLight3D.light_projector = null` on Forward Mobile and update `bsvn_hl_pos`, `bsvn_hl_fwd`, `bsvn_hl_right`, `bsvn_hl_params` every frame when headlights are active (zeroed when OFF/cleanup) so road/markings/terrain/wall shaders render a crisp asymmetric ECE/VN Bi-LED stepped cutoff with subtle optical fringe.
- **1P Windshield FX & Cockpit Look-Dev (`BusCockpitLookDev.gd`, `shaders/vn_windshield_fx.gdshader`):** Curved 1P-only `WindshieldFxOverlay` (`VISUAL_LAYER_COCKPIT`, grazing lower-dash & A-pillar Fresnel reflection + rain droplets cleared by `~1.29 m` Crossed-X wipers, `0` DC in 3P/Mirrors), stitched-leather `detail_normal` micro-grain on `SteeringWheel`/`mat_dash_vinyl` (`detail_enabled` prewarmed in `86/86`), tactile roughness separation (matte dash `0.78`, satin leather `0.46`, brushed trim `0.26`), and crisp HDRI acrylic gauge cover (`roughness <= 0.05`, `clearcoat 1.0`).
- **Historical Invariants Archive:** Detailed frozen specs for `v0.1.18 - v0.1.26` (`CONTRACT_ui_av_v0.1.18_v0.1.26.md`) and `v0.1.27 - v0.2.14` (`CONTRACT_UI_AV_v0.1.27_v0.2.14.md`) remain enforced except where explicitly upgraded by `ADR-0008 Rev 6.6` above.
