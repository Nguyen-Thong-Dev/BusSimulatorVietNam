# Contract 4 — Forward Mobile Graphics, Lighting, Audio, Scene Flow & BUSSID UI/UX

> **Active Version:** `0.2.23` | **Owners:** `eng-ux-av`, `eng-platform-devops`, `art-blender-lead`, `eng-world-traffic`, `eng-vehicle-physics`

---

## 1. Renderer, Drivers, Anti-Aliasing & Boot Safety (`project.godot`, `export_presets.cfg`)
- **Renderer:** Forward Mobile (`renderer/rendering_method = "mobile"`, `.mobile = "mobile"`).
- **Platform Drivers:** `rendering_device/driver.ios = "metal"`, `rendering_device/driver.android = "vulkan"`.
- **Boot & Memory Locks (enforced by `static_audit.py`):**
  - `run/main_scene = "res://scenes/BootSplash.tscn"`
  - `threading/worker_pool/max_threads = 32` (prevents `#125817` iOS 6-core pipeline deadlock)
  - `anti_aliasing/quality/msaa_3d = 1` (`Viewport.MSAA_2X` boot parity)
  - `reflections/reflection_atlas/reflection_size = 256`, `reflection_count = 4` (`~3 MB` VRAM)
  - `lights_and_shadows/positional_shadow/atlas_size = 0` & `.mobile = 0`; `directional_shadow/size.mobile = 1024`
  - `textures/vram_compression/import_etc2_astc = true`
  - Heavy mobile post-FX strictly OFF everywhere: `ssao_enabled`, `ssil_enabled`, `sdfgi_enabled`, `volumetric_fog_enabled = false`.
- **Square-Only Mobile VRAM Invariant:** Every `compress/mode=2` (`.etc2.ctex`) texture MUST be square PoT (`512x512`, `1024x1024`, `2048x2048`); all non-square 2D/UI/loading/cockpit textures use `compress/mode=0` lossless.

---

## 2. AgX Lighting, Neutral Sky Irradiance & Live 4-Mode AA (`world/EnvironmentLighting.gd`)
- **Skyboxes (`2048x1024` JPEG):** `assets/textures/sky/sky_vn_{day,sunset,night}.jpg` via `shaders/vn_tropical_sky.gdshader`.
  - Separates visible camera sky (`!AT_CUBEMAP_PASS`) from IBL/reflection (`AT_CUBEMAP_PASS`) using `cubemap_ground_color` & `cubemap_blue_balance` (strictly ascending `smoothstep` edges for Apple Metal), slashing canopy blue cast by `-92.6%` while keeping outdoor sky vivid blue.
- **Tonemap, Fog, Glow & Sun:**
  - `TONE_MAPPER_AGX` (`tonemap_white = 6.0`), `adjustment_contrast = 1.08`, `adjustment_saturation = 1.06-1.08`.
  - Balanced `AMBIENT_SOURCE_SKY` + warm neutral fill (`Day: sky_contrib 0.55, energy 0.44 dry / 0.46 wet`; `Sunset: 0.56, 0.75 dry / 0.94 wet`; `Night: 0.70, 0.35`) synced into `_mirror_env`.
  - Distance fog (`fog_aerial_perspective = 0.65-0.70` Day/Sunset, `0.55` Night), `Screen Glow` (`intensity 0.35, bloom 0.05, threshold 1.0`) ON for `medium` & `high`.
  - `SunMoonLight`: raking `-40 deg` warm `#FFF4E2` (`energy 1.60`, `PSSM 2 Splits`, `max_distance 70m`, `bias 0.05`, `normal_bias 1.5`, `layers = VISUAL_LAYER_MIRROR_SURFACE` excluding mirrors).
- **Frozen `EnvironmentLighting` APIs:** `apply_graphics_quality(quality)`, `get_graphics_quality()`, `apply_anti_aliasing_mode(mode)`, `get_anti_aliasing_mode()`, `get_mirror_environment()`, `register_bus_reflection_probe(probe)`, `request_reflection_probe_update(pos)`, `get_reflection_probe()`, `is_wet_weather_active()`, `set_custom_hdri_panorama(tex)`, `compute_target_3d_scale(quality, is_mobile)`.

---

## 3. Leak-Free Real-Sample Audio (`world/AudioManager.gd` — `v0.1.24`)
- `32` audio streams (`23` mastered OGG Vorbis `~740 KB` + `9` preserved WAVs) via `world/AudioManager.gd` (`< 400` L Thin Facade) -> `world/audio/{AudioBusRig,AudioEngineLayer,AudioSfxLayer}.gd`, all bound ONCE to dedicated fixed `AudioStreamPlayer`s (`0` runtime `.stream` hot-swaps per `BUG-V0112-WASAPI-LEAK`, `0` ObjectDB/Resource/AudioServer bus leaks on Dummy & Live WASAPI).
- **Real-Time 1P/3P DSP (`AudioBusRig.gd`):** Dynamic `BSVN_Exterior` (`LPF 1580 Hz` + `EQ6` cabin floor warmth + tight `0.11` wet early reflections + `-2.0 dB` in `COCKPIT_1P`; transparent bypassed DSP in `3P`) and `BSVN_Cockpit` (`0 dB` in `1P`, `-14 dB` in `3P`), smoothly interpolated over `~165 ms` on `EventBus.bus_camera_mode_changed`.
- **Engine v4 (`AudioEngineLayer.gd`, `17` players):** `6` unloaded RPM bands (`602..2200 RPM`) + `5` heavy-load/exhaust bark bands (`602..2050 RPM`, responsive to both uphill load and stationary `N`/`P` free-revving, `<= 4` active decoders at any instant), off-throttle `engine_brake_decel`, Founder-approved ultra-soft airflow `turbo_spool` (`<= 0.14` gain) + soft lift-off `turbo_flutter`, 3-level `retarder_whine`, real adapted `engine_start.ogg` (`3.20s` seamless catch/flare handoff), and real compression `engine_stop.ogg` (`2.20s` strictly on `RUNNING -> OFF`).
- **Real 3 Horns, Synchronized Wipers & 1P/3P Rain (`AudioSfxLayer.gd`, `15` players):** `3` dedicated distinct horn players (`horn_1` `horn_air.ogg` Còi Hơi, `horn_2` `horn_ngan.ogg` Còi Ngân VN, `horn_3` `horn_city.ogg` Còi Phố), Wiener-denoised `wiper_up`/`wiper_down` phase-locked to `CockpitAnimator` (`0.45/1.05/1.65 Hz`), stereo thunder-free `rain_exterior_3p`/`rain_interior_1p` crossfading live with camera mode & `EventBus.weather_changed`, plus `8` preserved pneumatic/cabin/collision one-shots. Separate `master_volume`, `engine_volume`, and `sfx_volume` mix; `_on_settings_changed()` syncs `selected_horn_idx` whenever idle (`AUDIT-V0116-P2-03`).

---

## 4. Commercial BUSSID Theme, Banana-3 Art & Scene Flow (`BootSplash` -> `MainMenu` <-> `Main`)
- **Theme & Fonts (`ui/GameTheme.gd`, `assets/fonts/`):** Industrial dark charcoal/gunmetal (`#1E2127` / `#242830`) + warm amber (`#F08200` / `#FF9A1F`), beveled 3D game buttons, red close `X` (`#B81D24`), zero AI navy-cyan glassmorphism. Commercial-safe SIL OFL 1.1 Vietnamese fonts (`ChakraPetch`, `BeVietnamPro`).
- **Banana-3 Art Assets (`compress/mode=0` lossless):** `assets/textures/loading/loading_01_da_lat.jpg`, `loading_02_mien_tay_sunset.jpg`, `loading_03_highway_night.jpg`; `assets/textures/ui/garage_25d_backdrop.jpg`, `bsvn_emblem_logo.png`, `hud_steering_wheel.png`.
- **`BootSplash` (`scenes/BootSplash.tscn/.gd`, Thin Facade -> `scenes/boot/*` in `v0.1.17`):**
  - Strictly pure-2D (`0 Node3D`, `0 SubViewport`, `0` emojis, `18` DC), Frame 1 `< 50 ms`, warms `57/57` Forward Mobile shaders (`0` cold misses vs `Main.tscn`), 6-lane concurrent asset queue, 3-slide crossfade Ken Burns slideshow + tips.
  - Reusable transition API `BootSplash.launch_scene_transition(tree, target_scene_path, status_key)` for `MainMenu <-> Main` (`0.00 MB` VRAM drift, `tree.current_scene` guarded by `parent_node == tree.root` per `BUG-V019-P2-01`).
  - Inspection APIs: `get_boot_stage()`, `get_load_progress()`, `get_warmed_shader_count()`, `get_preloaded_asset_count()`.
- **`MainMenu` (`scenes/MainMenu.tscn/.gd`, Thin Facade -> `ui/menu/*` in `v0.1.17`):**
  - 2.5D Hybrid Garage (`< 80` DC, measured `75` DC): full-bleed TopBar (`0..vp.x`, safe-area padding on inner margin only), 360-deg drag turntable with live `vn_bluesky_45`, `Lái Tự Do` launch picker, `Gara Xe` customization drawer (livery/doors/luggage/lights/load), and badged `"SẮP RA MẮT"` roadmap modes.
- **`SettingsModal` (`ui/SettingsModal.gd`, Thin Facade -> `ui/settings/*` in `v0.1.17`):**
  - Shared 5-tab zero-scroll modal (`<= 700 x 510`, `16:9` & `19.5:9`): `TAB_DRIVING = 0`, `TAB_SPECS_LOAD = 1` (`_btn_esc`), `TAB_GRAPHICS = 2` (`_quality_btns`, `_aa_btns`), `TAB_SOUND = 3`, `TAB_OTHER = 4`. Pre-decode PNG livery validator works both in `MainMenu` and `Main` (`AUDIT-V0116-P2-02`).
- **`PauseMenu` (`ui/PauseMenu.gd`), `DrivingHUD` (`ui/DrivingHUD.gd` -> `ui/hud/*` in `v0.1.17`), `TelemetryOverlay` (`ui/TelemetryOverlay.gd`):**
  - `DrivingHUD`: batched 2-layer HUD (`<= 30` HUD DC, total 1P `106-109` DC), Banana-3 `hud_steering_wheel.png` (or Arrows/Tilt Gyro, Left/Right `steer_position` & `steer_sensitivity`), 7-segment LCD `km/h`, live heading-up 2D route Mini-Map with `+/-` zoom, Eye-Slash Clean/Ghost HUD toggle, 3 Horn buttons, progressive analog swipe pedals (`0.18->1.00`), **`0.00%` Left Mirror overlap** & **`0/8` 1P 3D switch overlap** across all 12 L/R x 3-mode x `16:9`/`19.5:9` configs.
  - `TelemetryOverlay`: cached fonts in `_ready()` (zero lazy disk load in `_draw()`, `AUDIT-V0116-P1-01`), positioned at `TOP_OFFSET_BELOW_CLUSTER = 116.0` (`+70px` clear below HUD toast banner, `SCEN-v0.1.15-P2-01`).

---

## 5. Archived UI/UX, Audio & Feature Contracts (`v0.1.18` - `v0.1.26`)
- Historical frozen contracts for `v0.1.18` (9-slice skins, HD icon atlas, Banana-3 pedals), `v0.1.19` (4-mode camera, 1P seat & mirror adjuster), `v0.1.21` (modular AV/HUD splits, Engine/Passing/Cruise/LED/Rescue/Reverse PiP), `v0.1.22` (Dynamic Day/Night cycle, DLC Manager UI), `v0.1.23` (Onboarding Hints, PauseMenu Pro & Photo Mode, Full-Screen Route Map, QCVN Speed Sign), `v0.1.25` (4-tab Settings, symmetric HUD, TopBar DLC, silent driving SFX, full-bleed loading), and `v0.1.26` (original electronic Menu BGM trio) are archived verbatim in `docs/studio/ARCHIVE/CONTRACT_ui_av_v0.1.18_v0.1.26.md`. All runtime invariants remain active unless superseded by Sections 6-8 below.

---

## 6. Frozen `v0.1.27` Cockpit/HUD Ergonomics, Steering Wheel Horn, DrivingTab Horn Selector w/ Preview, `LED` Cabin Lights, Crossed-X Wipers & No-Haptic Collision Contract
- **Version & Build Bump:** `application/config/version = "0.1.27"`, iOS `short_version = "0.1.27"` / `version = "24"`, Android `version/name = "0.1.27"` / `version/code = 24` / `export_path = "dist/BusSimulatorVietNam-0.1.27-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.27"`, `Localization` `app_subtitle_v0127`.
- **Swap `CC` <-> `R0` on `DrivingHUD` (`ui/hud/{HudLayout,HudActionClusters,HudActionInput}.gd`):**
  - **Right Primary Stack Row 2, Col 0** now holds **`rect_cruise_btn`** (`CC` disc, always visible on primary HUD, exact `r_circ`, amber active glow, pops `[ < | CC XX | > ]` speed pill above gear shifter when engaged).
  - **`More (...)` Drawer Row 1, Col 1** now holds **`rect_retarder`** (`R0`..`R3` disc, amber active glow when `retarder_level > 0`, never hidden by `hide_aux`).
  - Zero overlap (`0.00%` Left Mirror, `0/8` 3D switch overlap preserved across `1280x720` & `1560x720`, `hud_scale 0.80..1.30`, Left/Right steer).
- **Press Steering Wheel Center Hub to Honk (2D HUD + 3D 1P Cockpit) (`ui/hud/{HudSteeringControls,HudActionInput}.gd`, `gameplay/vehicle/CockpitRayInteract.gd`, `gameplay/BusController.gd`):**
  - **2D HUD Steering Wheel (`WHEEL` mode):** Touching/holding the inner center horn pad (`dist <= rect_steer_box.size.x * 0.165`, ~33% wheel diameter) immediately triggers continuous horn using `ProfileState.selected_horn_idx` without spinning/jerking steering; outer spokes/rim drag-steer normally; subtle Layer 1 amber hub pulse ring while active (`+0` DC).
  - **3D 1P Cockpit `SteeringWheel`:** Touching/holding the center hub (`radius = 0.088m` around `SteeringWheel` pivot via `BusController.try_hit_cockpit_horn()`) immediately triggers continuous horn using `ProfileState.selected_horn_idx` without panning 1P camera (works across Wheel, Buttons & Tilt Gyro modes!).
  - **Left HUD Horn (`rect_horn` + `>` `1/2/3`):** Preserved intact and synced 2-way with `ProfileState.selected_horn_idx`.
- **Move Horn Style Setting from SoundTab -> DrivingTab + Live `~0.45s` Preview (`ui/settings/{SettingsTabSound,SettingsTabSteer}.gd`, `ui/SettingsModal.gd`, `core/UISfx.gd`):**
  - Moves `set_default_horn` (`HornStyleBtn_0..2`: `1 - Còi Hơi` / `2 - Còi Ngân` / `3 - Còi Phố`) out of `SettingsTabSound` (`6` rows) into `SettingsTabSteer` (`DrivingTab`).
  - `core/UISfx.gd` hosts `3` fixed `PROCESS_MODE_ALWAYS` preview players (`Player_horn_preview_0..2`, bound ONCE to `horn_{air,ngan,city}.ogg`, `0` runtime `.stream` swaps, `0` leaks) exposing `preview_horn(idx: int, duration_sec: float = 0.45)` & `stop_horn_preview()`, cleanly fading out over `60ms` and stopping immediately on modal close or driving entry. Works in both `MainMenu` and in-game `Pause -> Settings`.
- **`LED` (`LED / L1 / L2`) Interior Cabin Lights Upgrade (`tools/pipeline/generate_ui_skins_and_icons.py`, `ui/GameTheme.gd`, `ui/VectorIconDrawer.gd`, `ui/hud/HudActionClusters.gd`, `gameplay/vehicle/BusMaterialCalibrator.gd`):**
  - Keeps button in `More (...)` Row 1 Col 2; replaces retired slot `17` in `hud_icons_atlas.png` (`1024x640`, `1` DC, `+0 B` VRAM) with dedicated crisp glowing dome/bulb icon `"cabin_led"` (preserving `"quick_look"`/`"look_right"` aliases); updates sub-label to **`LED` (OFF) / `L1` (Driver Dome) / `L2` (Full Cabin)** and updates `guide_body_core` / `guide_body_cockpit`.
  - Upgrades `BusMaterialCalibrator`: brighter shadowless `CabinLight_Driver` (`energy 1.55`, `range 4.4m`, warm `Color(1.0, 0.93, 0.80)`) & `CabinLight_Passenger` (`energy 2.20`, `range 9.5m`), plus dedicated shared surface-override `_cabin_led_emissive_mat` strictly on `Cabin_Ceiling_LED` (surf `1`) & `Cabin_Overhead_Racks` (surf `2`) so real 3D ceiling LED spine & reading strips switch genuinely OFF (`0.0`) on `OFF`/`L1` and luminous ON (`2.6`) on `L2` (`+0` shadow DC, `0` leaks, zero effect on `Btn_*`/`Dash_Backlight`).
- **No-Haptic Collision Vibration (`gameplay/CameraRig.gd`):** Removes `Input.vibrate_handheld(...)` completely from `CameraRig.trigger_collision_shake()`, while preserving subtle 1P & 3P visual camera shake (`_cockpit_1p.trigger_shake`, `_exterior.trigger_shake`), collision SFX, and bus durability damage.

---

## 7. Frozen `v0.1.28` TOE3-Grade Graphics, Lighting, Road Surface, Selective Shadows, World PBR & 1P Windshield FX Contract
- **Version & Build Bump:** `application/config/version = "0.1.28"` on top of full `v0.2.2` `5.20 km` real-world map & DLC codebase; iOS `short_version = "0.1.28"` / `version = "28"`, Android `version/name = "0.1.28"` / `version/code = 28` / `export_path = "dist/BusSimulatorVietNam-0.1.28-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.28"` with `pack_rt01_saigon_dalat` repacked (`version = "0.2.3"`, `min_base_version = "0.1.28"` so semver non-downgrade upgrades cleanly from `0.2.2`), `Localization` `app_subtitle_v0128`.
- **Two-Tier Mobile Draw Call Budget (`core/GameConstants.gd`):**
  - `medium` (mobile default): strictly `< 350` DC (`MAX_DRAW_CALLS_MOBILE`), `<= 230 MB` VRAM, `<= 360k` 1P prims, `Base < 100 MB GREEN`.
  - `high` (Ultra-Mobile): strictly `<= 400` DC (`MAX_DRAW_CALLS_HIGH_MOBILE`), `<= 230 MB` VRAM, `<= 360k` 1P prims, enabling rich selective roadside shadows (roadside trees + Belt-1 shophouses/canopies/gantries/containers + bridges + bus).
- **Crisp Sunlit TOE3 Sky & 3-Time-of-Day Lighting (`assets/textures/sky/sky_vn_{day,sunset,night}.jpg`, `shaders/vn_tropical_sky.gdshader`, `world/env/{EnvSkyPresets,EnvQualityAA}.gd`):**
  - Regenerated seamless `2048x1024` skies: crisp deep azure Day sky with ~30% sparse bright sunlit cumulus clouds (zero grey cloud soup near horizon), dramatic warm golden-hour Sunset with backlit clouds, and deep realistic urban Night (tiny natural stars, dark sky/road so Bi-LED headlights & city windows pop).
  - High Key-to-Fill sunlit ratio (`Day sun_energy ~ 2.15`, crisp lower ambient `0.28`, `cubemap_ground_color` dark neutral, low near-range fog `fog_density ~ 0.00026`, `fog_aerial_perspective ~ 0.42`, `AgX` contrast `1.14`, saturation `1.13`), PSSM 2-splits extended to `106 m` (`SHADOW_CASTER_NEAR_RANGE_M = 106.0`, `split_1 = 0.24`, `shadow_bias = 0.035`).
- **TOE3 Road Surface, Weathered Markings & Rain Wetness (`+0 DC`, `assets/textures/world/*`, `shaders/vn_road_asphalt.gdshader`, `shaders/vn_road_markings.gdshader`):**
  - Dark compacted basalt bitumen `asphalt_albedo.jpg` (`luma ~ 0.22-0.27`), crisp multi-scale aggregate `asphalt_normal.png`, grazing-glare-free physical specular (`dry_spec ~ 0.26`), procedural lane **wheel-track rutting & roughness sheen**, near-camera micro-aggregate normal (`< 28 m`), dark high-contrast wet asphalt (`* 0.44-0.56`) with crisp mirror puddles.
  - Dedicated `shaders/vn_road_markings.gdshader` blending aggregate grit/wear & wet sheen into QCVN markings (`0` extra textures).
- **Selective Roadside Shadows (`world/map/{SectorAssetBatcher,SectorStreamer}.gd`, `world/WorldStreamer.gd`, `world/road/RouteCacheRebinder.gd`):**
  - Live graphics/shadow quality rebinding on both `rt00` and `rt01`: `high` casts shadows from roadside trees/palms, Belt-1 shophouses/shops/canopies/gantries/containers, bridges, Hero POIs & bus (keeping Live Vulkan 1P Prims strictly `<= 360k` and DC `<= 400`); `medium` casts shadows from roadside trees/palms, bridges, Hero POIs & bus (`< 350` DC); `low`/`off` scales down cleanly.
- **World VN PBR Calibration, Reflective River, Terrain & 2.5D Horizon (`assets/world_vn/textures/*`, `shaders/vn_{river_water,terrain_splat,terrain_splat_4l,horizon_25d}.gdshader`):**
  - All `10` `world_vn/*_orm.png` calibrated: `Metallic = 0.0` on walls/plaster/concrete/brick (metal/glass only where physically authentic), wall `Roughness` `0.78-0.94`, glossy glass windows `0.08-0.18`, deepened crevice `AO(R)`; facade & foliage albedos contrast-enriched; exact `55/55` Square PoT dims & `147/147` GLBs preserved (`verify_world_vn_assets.py` 100% PASS).
  - Glossy Fresnel-reflective `vn_river_water.gdshader` (`ROUGHNESS 0.06-0.14`), crisp sunlit terrain/grass (`dry SPECULAR ~ 0.18`), and blue-sky-matched `vn_horizon_25d.gdshader`.
- **Vehicle PBR, 1P Windshield FX, Cockpit Anti-Crush Fill & Studio Garage IBL (`shaders/vn_windshield_fx.gdshader`, `gameplay/vehicle/BusMaterialCalibrator.gd`, `gameplay/CockpitAnimator.gd`, `gameplay/BusController.gd`, `ui/menu/Garage3DTurntable.gd`, `scenes/boot/ShaderPrewarmer.gd`):**
  - Gleaming clearcoat `livery_body` & `BusReflectionProbe` (`intensity 1.10` Day), untouched `mat_cpv2_*` + shadowless `CockpitDayFillLight` (`VISUAL_LAYER_COCKPIT` only) preventing 1P dark crush, 1P-only curved `WindshieldFxOverlay` (`VISUAL_LAYER_COCKPIT`, `shaders/vn_windshield_fx.gdshader`, subtle dry Fresnel + rain droplets/trails wiped by Crossed-X wipers, `0` DC in 3P/Mirrors), procedural Studio Hangar Sky reflection in `Garage3DTurntable` (`< 80 DC`), and `ShaderPrewarmer` expanded to `73` shaders (`0` cold misses).

---

## 8. Frozen `v0.2.5` Mobile FPS, Night Lighting, Mirror Light Isolation & `seg_01` Batching Contract
- **Version & Build Bump:** `application/config/version = "0.2.5"`, iOS `short_version = "0.2.5"` / `version = "31"`, Android `version/name = "0.2.5"` / `version/code = 31` / `export_path = "dist/BusSimulatorVietNam-0.2.5-arm64.apk"`, `dlc_manifest.json` `base_version = "0.2.5"` with `pack_rt01_saigon_dalat` repacked (`version = "0.2.5"`, `min_base_version = "0.2.5"`), `Localization` `app_subtitle_v025`.
- **Clean 5-Layer Visual Mask Separation (`core/GameConstants.gd`):**
  - `VISUAL_LAYER_WORLD = 1 << 0` (main geometry visible in MainCamera + Mirrors), `VISUAL_LAYER_COCKPIT = 1 << 1` (pure 1P cockpit + driver dome light), `VISUAL_LAYER_MIRROR_SURFACE = 1 << 2` (mirror panes + SunMoonLight), `VISUAL_LAYER_WORLD_DETAIL = 1 << 3` (mirror-culled world details, Belt-2/alley/forest/pole/lamp clutter, Bi-LED headlight + beam cones, pooled streetlamps + road glow pools), `VISUAL_LAYER_CABIN = 1 << 4` (passenger cabin interior + `CabinLight_Passenger`).
  - `VISUAL_MASK_MAIN_CAM = 31` (all 5 layers); `VISUAL_MASK_MIRROR_CAM = VISUAL_LAYER_WORLD` (`1` — **strictly 0 dynamic lights in `MirrorCam_L/R` at night**).
- **4-Pillar Night Lighting & Forward Mobile Fragment Optimization:**
  1. **Night Directional Shadow Off (`world/env/{EnvQualityAA,EnvSkyPresets}.gd`, `world/EnvironmentLighting.gd`):** Fade `SunMoonLight.shadow_opacity -> 0.0` across `night_factor 0.55..0.85` and disable `sun_light.shadow_enabled = false` when `night_factor >= 0.85` (keeping `ContactShadowAO` intact); auto-restore smoothly on Sunset/Day unless `shadow_quality == "off"`.
  2. **Single Central Bi-LED Headlight + Twin Beam Mesh (`gameplay/vehicle/BusMaterialCalibrator.gd`, `shaders/vn_headlight_beam.gdshader`):** Replace dual overlapping `SpotLight3D`s with 1 central `HeadlightSpot_Center` (`Cos: 72 m / 44 deg / energy 12.5`, `Pha: 125 m / 48 deg / energy 21.0`, `light_projector = null` on Forward Mobile, `layers = VISUAL_LAYER_WORLD_DETAIL`, `light_cull_mask = VISUAL_LAYER_WORLD | VISUAL_LAYER_WORLD_DETAIL`) + lightweight volumetric Fresnel-faded unlit-additive `HeadlightBeamsMesh` (`+1` DC only when headlights ON in 3P/Photo Mode, `0` DC in 1P/OFF, twin non-overlapping cones from `headlight_l`/`headlight_r`, `75/75` warmed shaders).
  3. **Tiered Streetlamps + Unlit Road Glow Pools (`world/map/SectorAssetBatcher.gd`, `world/road/{RoadGuardrailsSigns,RoadMaterialsFactory,RouteCacheRebinder}.gd`, `world/RoadBuilder.gd`):** Cap active `PooledSectorLamp` / `PooledLampLight` `OmniLight3D`s by quality (`Low: 1 @ 20 m`, `Medium: 2 @ 22 m`, `High: 3 @ 24 m`, `layers = VISUAL_LAYER_WORLD_DETAIL`, `light_cull_mask = VISUAL_LAYER_WORLD | VISUAL_LAYER_WORLD_DETAIL`), paired with batched slope-conforming unlit-additive warm road glow pools (`assets/textures/world/lamp_road_glow.png`, `0` dynamic lights, `0` DC by day, `~1-2` DC at night).
  4. **Cockpit & Cabin Light Isolation (`BusMaterialCalibrator.gd`, `BusCabinOptimizer.gd`):** `CockpitDayFillLight` strictly `visible = false`, `light_energy = 0.0` at night (`night_factor >= 0.85`); `CabinLight_Driver` scoped strictly to `VISUAL_LAYER_COCKPIT`; `CabinLight_Passenger` scoped strictly to `VISUAL_LAYER_CABIN` (`0` outdoor road/mirror spill).
- **Mobile `Medium` Shader, Glow, Resolution Scale & Mirror Balance:**
  - `EnvSkyPresets.gd`: Smart `Glow` HDR (`low`: OFF, `high`: ON, `medium`: OFF during day/early sunset and soft ON at night `night_factor >= 0.45`).
  - `EnvQualityAA.gd` & `ProfileState.gd`: Sync mobile `medium` default `Resolution Scale = 0.70` (`EnvQualityAA` auto `low 0.55 / medium 0.70 / high 0.80`; `ProfileState` recommended slider `low 0.70 / medium 0.70 / high 0.80`), preserving `MSAA 2x`.
  - `shaders/vn_road_asphalt.gdshader` & `shaders/vn_terrain_splat_4l.gdshader`: Fast `quality_tier == 1` (`medium`) branch saving 4-5 redundant texture taps/pixel while preserving 100% TOE3 basalt/rutting/puddle & terrain fidelity; `shaders/vn_windshield_fx.gdshader` guards `atan(dl.y, dl.x)` when `rl <= 1e-4` (`AUDIT-V0128-P2-01`).
  - `gameplay/camera/CameraMirrorRig.gd`: On mobile `low`/`medium`, use `160x320` mirrors, `100 m` far plane, and `20 Hz` (every 3rd frame); keep `256x384`, `130 m`, `30 Hz` on `high`/desktop.
- **`seg_01` Draw Call (`<= 270 DC`) & 1P Prims (`<= 290k`) Reduction (`world/map/*`):**
  - Static mesh merging (`world/map/SectorStaticMerger.gd`) by `(bsvn_mat_key, layers, cast_shadow, vis_bucket)`, adaptive VIS-matched MultiMesh tile spans (`120 m / 200 m / 320 m`, `0` self-culling on Near `0.72x`), Belt-2/alley/forest/pole/lamp mirror exclusion via `VISUAL_LAYER_WORLD_DETAIL`, conservative Belt 2-3 `VIS_RANGE` trim, and re-baked `rt00_test_corridor.scn` + `seg_01_tphcm_bxmd.scn` + repacked `pack_rt01_saigon_dalat.pck` `v0.2.5`.
  - Permanent CI suite `tests/domains/test_v025_mobile_perf_lighting.gd` + mandatory 5-state × 4-hotspot Live Vulkan FPS & Night-Lighting Gate in `qa-gameplay-tester` (`ADR-0004 Rev 2`).

---

## 9. Frozen `v0.2.10` Global Look-Dev, Natural Color Grading & Shared 3D LUT Contract (`ADR-0008 Rev 6.2`)
- **Target Aesthetic:** Natural Neutral *TOE3 / ETS2* Vietnamese Tropical Daylight — eliminates harsh/plastic white highlight clipping, over-contrasted flat grey shadows, blown-out pure-white road markings, and neon golf-course grass while preserving 100% of Sunset golden-hour warmth, Night Bi-LED/streetlamp pop, and **`0` 1P cockpit green cast** (`v0.1.14` neutral dashboard/glass preserved).
- **Zero Performance Regression:** `+0` Draw Calls, `~12 KB` (`0.012 MB`) VRAM (`16x16x16` RGB8 `ImageTexture3D`, `use_mipmaps = false`), `~0 ms` GPU, iOS Metal & Android Vulkan safe, `0` ObjectDB/Resource/Orphan leaks.
- **Shared Procedural 3D LUT (`world/env/EnvColorLut.gd`):**
  - Per-owner factory `create_filmic_toe3_lut_3d() -> ImageTexture3D` + deterministic `evaluate_filmic_toe3_color(rgb: Color) -> Color` (zero static GPU resource caches; owned and released on `_lut_3d = null` in `EnvSkyPresets.cleanup()` and `Garage3DTurntable.cleanup()`).
  - Transform curve: C1-continuous filmic highlight shoulder above `0.78`, subtle warm sunlit highlights (`luma > 0.65`: `+0.018 R, +0.006 G, -0.014 B`), cool soft sky-tinted shadows (`luma < 0.28`: `-0.008 R, +0.000 G, +0.016 B` — **`G = 0.000`** strictly prevents 1P cockpit green cast; pure black `0.0` untouched), and neutral midtones (`luma 0.30..0.62`) with micro green-yellow excess taming (`0` shift on neutral grey or blue sky).
  - Mandatory attachment to `Environment.adjustment_color_correction` in BOTH Driving World (`world/env/EnvSkyPresets.gd`) and 3D Garage (`ui/menu/Garage3DTurntable.gd`); strictly `null` (`adjustment_enabled = false`) on `_mirror_env` for zero MirrorCam cost.
- **Locked Global Look-Dev & Soft Shadow Invariants (`core/GameConstants.gd`, `world/env/{EnvSkyPresets,EnvQualityAA}.gd`, `ui/menu/Garage3DTurntable.gd`):**
  - **Contrast & Saturation Guardrails (Day Dry):** `adjustment_contrast` strictly in `[1.02, 1.08]` (`LOOKDEV_DAY_CONTRAST_MIN..MAX`, Day `1.05`, Sunset `1.08`, Night `1.08`, Garage `1.05`); `adjustment_saturation` strictly in `[0.94, 1.03]` (`LOOKDEV_DAY_SATURATION_MIN..MAX`, Day dry `0.98` / wet `0.92`, Sunset `1.06` / `0.98`, Night `1.04`, Garage `0.99`).
  - **Soft Natural Shadow Penumbra (`EnvQualityAA.gd`):** PSSM `medium`/`high` `shadow_blur = 1.40` (`>= LOOKDEV_SHADOW_BLUR_MIN = 1.25`), `low` `shadow_blur = 1.05`; preserves `80 m` (`medium`) / `106 m` (`high`) PSSM splits, `shadow_bias = 0.035`, `shadow_normal_bias = 1.25`, and `v0.2.5` night directional shadow auto-off.
  - **Natural Tropical Day Balance (`EnvSkyPresets.gd`):** `sun_energy = 1.92`, `shadow_opacity = 0.83`, `ambient_light_sky_contribution = 0.68`, `ambient_light_energy = 0.36..0.42`, `ambient_light_color = Color(0.84, 0.87, 0.92)`, `cubemap_blue_bal = 0.26`, `fog_aerial_perspective = 0.48` (Sunset `0.50`), `fog_density = 0.00029`, `tonemap_exposure = 1.02..0.96`.
  - **Unified Garage 3D Look-Dev (`Garage3DTurntable.gd`):** Shared `EnvColorLut` 3D LUT + `adjustment_contrast = 1.05`, `adjustment_saturation = 0.99`, `ambient_light_energy = 0.35`, `KeyLight = 1.42`, `RimLight = 0.72` (`< 80` DC preserved, zero white coach clipping).
  - **Surface Realism Invariant:** Zero pure-white (`> 0.92` unweathered) road markings or plastic highlights and zero oversaturated neon golf-course grass across all maps and weather presets.

---

## 10. Frozen `v0.2.14` Visual Realism, Crisp Tropical Sunlight, Belt-1 Shadows & Water/Horizon Contract (`ADR-0008 Rev 6.3`)
- **Version & Build Bump:** `application/config/version = "0.2.14"`, iOS `short_version = "0.2.14"` / `version = "40"`, Android `version/name = "0.2.14"` / `version/code = 40`, `dlc_manifest.json` `base_version = "0.2.14"`, `pack_rt01_saigon_dalat` `version = "0.2.14"`.
- **Crisp Sunlit Depth Without SSAO (`world/env/{EnvSkyPresets,EnvQualityAA}.gd`, `gameplay/vehicle/BusMaterialCalibrator.gd`):**
  - Strictly preserves `SSAO/SSIL/SDFGI/Volumetric Fog = false` on Forward Mobile, preserves `v0.2.10` `EnvColorLut.gd` neutral 3D LUT (`contrast 1.05`, `sat 0.98`) and `v0.2.5` Night invariants (`SunMoonLight.shadow_enabled == false`, `mirror_lights == 0`, streetlamp `1/2/3`).
  - **Day (`09:45`):** `sun_energy = 2.30 * w_sun`, `shadow_opacity = 0.94 * w_sh`, `ambient_light_sky_contribution = 0.48`, `ambient_light_energy = lerpf(0.26, 0.34, wet)`, `cubemap_ground_col = Color(0.17, 0.16, 0.15)`, `tonemap_exposure = lerpf(1.00, 0.95, wet)`.
  - **Sunset (`17:20`):** `sun_energy = 2.25 * w_sun`, `shadow_opacity = 0.90 * w_sh`, `ambient_light_sky_contribution = 0.45`, `ambient_light_energy = lerpf(0.36, 0.44, wet)`, `cubemap_ground_col = Color(0.22, 0.18, 0.15)`.
  - **PSSM Crispness (`EnvQualityAA.gd`):** `medium` PSSM `directional_shadow_max_distance = 100.0` (`REV63_PSSM_MEDIUM_MAX_DIST_M`, `split_1 = 0.25`), `high` stays `106.0` (`split_1 = 0.24`), `shadow_blur = 0.95` (`>= LOOKDEV_SHADOW_BLUR_MIN = 0.85`).
  - **1P Cockpit Anti-Crush:** `CockpitDayFillLight` daytime energy boosted ~`+15%` (`VISUAL_LAYER_COCKPIT` only, strictly `0.0` at night).
- **Weathered `paved_lots`, Bank-Reflected Water & Soft Horizon Shaders (`shaders/vn_{road_asphalt,river_water,horizon_25d}.gdshader`):**
  - `vn_road_asphalt.gdshader` (`is_concrete_yard >= 0.5`): both `medium` & `high` render irregular `4.5 m` concrete expansion joints, oil/tire grime patches, micro-cracks, and edge moss/dust driven by vertex `COLOR.a` (`+0` DC, `+0` extra textures).
  - `vn_river_water.gdshader`: synthesizes wave-rippled dark-green riverbank treeline reflection along `COLOR.a` (`0` SubViewports, `+0` DC, glossy Fresnel `ROUGHNESS 0.06..0.14` preserved).
  - `vn_horizon_25d.gdshader`: soft top silhouette haze feather + stronger bottom foot melt into `sky_fog_color` (`haze >= 0.65`, `>= 600 m` clearance, `2` DC total, strictly monotonic `smoothstep` edges for iOS Metal).

---

## 11. Frozen `v0.2.23` Comprehensive 6-Pillar Graphics Overhaul Contract (`ADR-0008 Rev 6.6`)
- **Version, Budgets & 3-Tier Matrix (`Low` / `Medium` / `High`):**
  - `project.godot` version `0.2.23` (iOS Build `49`, Android `versionCode 49`), `textures/default_filters/anisotropic_filtering_level = 3` (`8x`), plus `7` `[shader_globals]`: `bsvn_hl_pos` (`vec3`), `bsvn_hl_fwd` (`vec3`), `bsvn_hl_right` (`vec3`), `bsvn_hl_params` (`vec4(intensity, high_beam, range_m, active)`), `bsvn_night_factor` (`float`), `bsvn_graphics_tier` (`int`), `bsvn_world_origin_offset` (`vec3`).
  - Hard VRAM cap raised to **`300.0 MB`** (`GameConstants.MAX_VRAM_720P_WORLD_V2_MB = 300.0`, `Medium` soft target `<= 260.0 MB`, `Medium <= 305 DC / <= 335k Prims`, `High <= 400 DC / <= 360k Prims`), Base `assets/` strictly `< 100 MB GREEN`, `0` ObjectDB/Resource/Orphan leaks.
- **Pillar 1 — True `2048x1024` HDRI `.exr` Skies, FSR 1.0 / MetalFX Spatial, Dynamic `2048` High Shadows & Anisotropic `8x`:**
  - `assets/textures/sky/sky_vn_{day,sunset,night}.exr` (`2048x1024` linear HDRI, `hdr_compression=1`, single active sky in VRAM) with unlocked HDR specular range in `shaders/vn_tropical_sky.gdshader` (`AT_CUBEMAP_PASS` allows specular highlights up to `5.5` while keeping diffuse sky ambient neutral).
  - `world/env/EnvQualityAA.gd`: enables `Viewport.SCALING_3D_MODE_METALFX_SPATIAL` on iOS Metal (`SCALING_3D_MODE_FSR` on `forward_plus` only; safe `SCALING_3D_MODE_BILINEAR` on Forward Mobile Vulkan since FSR 1.0 is Forward+ only in Godot 4.7.2) whenever `scaling_3d_scale < 0.999`, dynamically switches directional shadow atlas size via `RenderingServer.directional_shadow_atlas_set_size(2048, true)` on `High` vs `1024` on `Low`/`Medium` (preserving `project.godot` boot-safe `size.mobile=1024`), and schedules a single synchronous `UPDATE_ONCE` `BusReflectionProbe` rebake 1 frame after sky preset/wetness refreshes.
  - `world/EnvironmentLighting.gd` syncs global uniforms `bsvn_night_factor` and `bsvn_graphics_tier` (`0/1/2`).
- **Pillar 6 — Forward Mobile Bi-LED Cutoff & 1P Cockpit Polish (`+0 DC`, `0` extra lights):**
  - `gameplay/vehicle/BusMaterialCalibrator.gd` & `gameplay/BusController.gd`: preserves `SpotLight3D.light_projector = null` on Forward Mobile, and updates `bsvn_hl_pos`, `bsvn_hl_fwd`, `bsvn_hl_right`, `bsvn_hl_params` every frame when headlights are active (zeroed when OFF/cleanup) so road/markings/terrain/wall shaders render a razor-sharp asymmetric horizontal Bi-LED cutoff (ECE/VN right-side upsweep + subtle blue-violet optical fringe).
  - `shaders/vn_windshield_fx.gdshader`: upgraded grazing Fresnel lower-dash & A-pillar reflection on 1P laminated glass (100% clear center sightline).
  - `gameplay/vehicle/BusMaterialCalibrator.gd`: applies fine stitched-leather micro-grain normal (`detail_normal`) on `SteeringWheel` / dash vinyl, sharper tactile roughness contrast (matte dash `0.78`, satin wheel leather `0.46`, brushed satin trim `0.26`), and crisp HDRI acrylic glass reflection (`roughness <= 0.05`, `clearcoat 1.0`) on instrument gauge cover without modifying `vn_bluesky_45.glb`.
  - `scenes/boot/ShaderPrewarmer.gd`: prewarms `vn_arch_weathered_mobile.gdshader` and `vn_parallax_interior.gdshader` plus `v0.2.23` AF-8x & clearcoat `Dash_Backlight` MaterialKeys (`82/82` warmed shaders, `0` cold misses) and `ThreadedAssetQueue.gd` preloads `sky_vn_day.exr`.
