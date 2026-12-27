# Contract 4 — Forward Mobile Graphics, Lighting, Audio, Scene Flow & BUSSID UI/UX

> **Active Version:** `0.1.28` | **Owners:** `eng-ux-av`, `eng-platform-devops`, `art-blender-lead`, `eng-world-traffic`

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

## 5. Frozen `v0.1.18` Commercial Mobile UI/UX Pro Redesign, 9-Slice Sculpted Skins, Banana-3 Pedals & Thumb Ergonomics Contract
- **Version & Build Bump:** `application/config/version = "0.1.18"`, iOS `short_version = "0.1.18"` / `version = "15"`, Android `version/name = "0.1.18"` / `version/code = 15` / `export_path = "dist/BusSimulatorVietNam-0.1.18-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.18"`.
- **New Persistent `ProfileState.hud_scale`:** `float` in `[0.80..1.30]`, default `1.00`, saved in `bsvn_profile_save.json` (`SAVE_VERSION = 3`, backward-compatible default `1.00` for older saves).
- **Sculpted 9-Slice Skin System & 40-Icon HD Atlas (`ui/GameTheme.gd`, `ui/ToggleSwitch.gd`, `assets/textures/ui/`):**
  - `assets/textures/ui/skins/*.png` (26 4x-supersampled 9-slice satin-metal panels, buttons, tabs, soft borderless HUD glass discs, frosted pedal pads & toggle switch track/knob, all `compress/mode=0`).
  - `assets/textures/ui/hud_icons_atlas.png` (`1024x640`, 40 solid-fill HD Retina icons in `8x5` grid, `1` Draw Call).
  - Banana-3 brushed-aluminum coach pedals: `assets/textures/ui/hud_pedal_brake.png` & `assets/textures/ui/hud_pedal_gas.png` (`256x256` RGBA, zero crude `"PHANH"`/`"GA"` text clutter).
- **Mobile-First Ergonomics (`19.5:9` iPhone/Android + `16:9` Responsive):**
  - **Main Menu (`ui/menu/*`):** `64px` sculpted TopBar, full-height `~84%` viewport height left sidebar (`264px` wide, `52px` tall buttons with HD left icons + right-aligned `"SẮP RA MẮT"` pill, zero harsh orange border), larger `300px` bottom-right Vehicle Status Card with condition bar, centered 3D coach showcase framing.
  - **Modals (`ui/SettingsModal.gd` + `ui/settings/*`, `ui/PauseMenu.gd`, `ui/menu/FreeDrivePickerDialog.gd`):** Roomy responsive mobile sizing (`860x596` on `19.5:9`, `792x576` on `16:9` `1280x720`, `44-50px` tall touch rows, `15-17px` crisp fonts, sculpted `ToggleSwitch` toggles & sliders, zero `ScrollContainer` inside `SpecsLoadTab`, `SettingsCard` cleanly inside viewport).
  - **DrivingHUD (`ui/hud/*`):** Mobile thumb scale multiplied by `ProfileState.hud_scale` (`0.80..1.30`): Steering wheel `~224-248px` on `19.5:9` (`~192-210px` on `16:9`), Banana-3 brushed-aluminum Brake & Gas pedals on frosted translucent pads (`~124x148` & `~118x168` on `19.5:9`), horizontal `D / R` (or `M+ / M-` in Manual) `58x48px` tiles directly above Gas pedal, large borderless translucent circular HUD discs with solid HD icons from `hud_icons_atlas.png`, primary 6 driving buttons always visible + `"More (...)"` utility drawer, enlarged `~248x124px` 2D Mini-Map & bold `40px` 7-segment LCD `km/h`. Strictly preserves `0.00%` Left Mirror overlap & `0/8` 1P 3D switch overlap on BOTH `1280x720` and `1560x720` (`ADR-0004` + `ADR-0007` `<= 800` L/file).

---

## 6. Frozen `v0.1.19` 4-Mode Camera, Live 1P Seat & Dual Mirror Adjuster, Thumb-Sized Controls & Larger Toast Contract
- **Version & Build Bump:** `application/config/version = "0.1.19"`, iOS `short_version = "0.1.19"` / `version = "16"`, Android `version/name = "0.1.19"` / `version/code = 16` / `export_path = "dist/BusSimulatorVietNam-0.1.19-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.19"`.
- **Uniform Thumb-Sized Buttons Matching D/R Reference (Wheel, Pedals & D/R Shifter Unchanged):**
  - **DrivingHUD (`ui/hud/*`):** Primary circular discs `~60-62px` on `19.5:9` (`~52-56px` on `16:9`), Top-Left `Pause`/`Eye` `~58-60px` (`19.5:9`) / `~52-54px` (`16:9`, strictly `end.x <= 80px` -> `0.00%` Left Mirror overlap across `hud_scale 0.80..1.30`), `More (...)` discs `~56-58px` (`50-52px` on `16:9`), `Zoom +/-` & `Horn >` `~40-44px`, `Turn L/R` `~82x52` / `72x46`. Keeps `0.00%` Left Mirror overlap & `0/8` 1P 3D switch overlap!
  - **Removed Right-Mirror Quick-Look HUD Button (`rect_quick_look`):** Replaced in `More (...)` drawer slot 4 by **`rect_seat_adjust` (`Seat & Mirror Adjuster`)**, plus shortcut in `PauseMenu`.
  - **Live 1P Seat & Dual Mirror Floating Panel (`ui/hud/HudSeatMirrorPanel.gd`):** Translucent bottom-center cockpit overlay (`0` obstruction of windshield or mirrors) with 3 tabs (`Ghế 1P`: X/Y/Z/Pitch/FOV; `Gương Trái`: Yaw/Pitch; `Gương Phải`: auto right-mirror glance + Yaw/Pitch), Reset & Done buttons, auto-saving to `ProfileState`, `0` orphan leaks.
  - **Larger In-Game Toast (`HudTopCluster.gd` + `HudLayout.gd`):** Height `48-52px`, `16-17px` bold auto-fit font (min `12px`), `max_w = 520px`, staying strictly clear above `TelemetryOverlay` (`Y = 126px`).
  - **MainMenu, Garage, PauseMenu & SettingsModal (`ui/menu/*`, `ui/PauseMenu.gd`, `ui/SettingsModal.gd`, `ui/settings/*`):** `MenuTopBar` `72px` tall (`54-56px` buttons), `MenuSidebar` `286px` wide (`54-60px` tall buttons), `GarageCustomizeDrawer` (`46-54px` buttons/toggles), `PauseMenu` (`552x536`, `50-56px` buttons + `"Chỉnh Ghế & Gương 1P"`), `SettingsModal` (`900x640` on `19.5:9` / `840x624` on `16:9`, `50x50` close `X`, `52px` tabs, `48-52px` controls, `54px` CTA, strictly zero `ScrollContainer` inside all 5 tabs & fitting cleanly inside `1280x720` & `1560x720`).
  - **Touch Interactions:** 1P 1-tap recenter when rotated (`> 2 deg`, zero accidental 3D switch hits; centered tap still clicks 8 3D switches); 3P 360-deg drag + 2-finger pinch / mouse-wheel zoom + 1-tap recenter behind bus.

---

## 7. Frozen `v0.1.21` Modular AV/HUD Splits, New Driving Controls & Maintenance UI Contract
- **Version & Build Bump:** `application/config/version = "0.1.21"`, iOS `short_version = "0.1.21"` / `version = "18"`, Android `version/name = "0.1.21"` / `version/code = 18` / `export_path = "dist/BusSimulatorVietNam-0.1.21-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.21"`.
- **Mandatory Near-800L Modular Splits (`ADR-0007`):**
  - `world/EnvironmentLighting.gd` (`< 400` L Thin Facade) -> `world/env/{EnvSkyPresets,EnvQualityAA}.gd` (100% API & AgX Day/Wet/Sunset/Night luminance parity).
  - `world/AudioManager.gd` (`< 400` L Thin Facade) -> `world/audio/{AudioEngineLayer,AudioSfxLayer}.gd` (`14` streams incl. `engine_starter.wav` + `collision_impact.wav`, zero `.stream` hot-swaps, `0` WASAPI/Dummy leaks, silent engine when `EngineState.OFF`).
  - `ui/hud/HudActionClusters.gd` (`<= 480` L) + `ui/hud/HudActionInput.gd` (`<= 500` L, `WeakRef` back-ref) + `ui/hud/HudReverseCamOverlay.gd` (`<= 220` L).
- **HUD New Driving Controls (`0.00%` Left Mirror & `0/8` 1P 3D Switch Overlap, `<= 32` HUD DC):**
  - **Engine Start/Stop:** Auto-surfacing pulsing amber disc when `EngineState.OFF` (flashes urgently + contextual toast if gas pressed while OFF) AND permanent Engine toggle in `More (...)` drawer (keyboard `I`).
  - **Flash High Beam (Passing):** Hold-to-flash compact disc immediately right of Left `Lights` disc (keyboard `J`).
  - **Cruise Control:** Toggle inside `More (...)` drawer (keyboard `Y`, `-`/`=`); when active, expands sleek `[- | XX | +]` pill directly below `rect_cluster_pill`.
  - **Interior Cabin Lights:** 3-step (`OFF / 1 / 2`) disc inside `More (...)` drawer (keyboard `F4`).
  - **Smart Anti-Stuck Rescue:** Auto-surfaces pulsing crimson Rescue disc when tipped, off-road `> 16m`, throttle held `> 4s` stuck, or out-of-fuel / `0%` integrity (triggers Emergency Tow & Refuel/Repair).
  - **Auto Reverse Camera PiP (`HudReverseCamOverlay.gd`):** Docked top-center below `rect_cluster_pill` with procedural Green/Amber/Red reversing guidelines; visible & rendering ONLY while gear == `R` (`0` DC while driving forward).
  - **Dynamic `route_id` (`AUDIT-V0117-P2-03`):** `HudMiniMap2D.load_route_for_id(route_id)` receives active route from `Main.gd` via `DataCatalog`.
- **MainMenu Garage Maintenance & VRAM Hygiene (`ui/menu/*`):**
  - `MenuSidebar` Vehicle Info Card shows live persisted per-bus integrity `%` + color-coded condition bar + live persisted fuel liters.
  - `GarageCustomizeDrawer` adds thumb-sized **Refuel Full** and **Repair 100%** maintenance buttons (VND cost in Realism mode, free in Basic mode).
  - `Garage3DTurntable` explicitly clears 2.5D backdrop & emblem textures on cleanup (`SCEN-v0.1.18-P2-03`).

---

## 8. Frozen `v0.1.22` Scrollable 5-Tab SettingsModal, Dynamic Day/Night Cycle & DLC Manager UI Contract
- **Version & Build Bump:** `application/config/version = "0.1.22"`, iOS `short_version = "0.1.22"` / `version = "19"`, Android `version/name = "0.1.22"` / `version/code = 19` / `export_path = "dist/BusSimulatorVietNam-0.1.22-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.22"`.
- **Scrollable 5-Tab `SettingsModal` (`ui/SettingsModal.gd` `< 400` L + `ui/settings/SettingsSubModals.gd`):**
  - Each tab wraps its thumb-sized `46-50px` rows in a smooth touch-scrollable vertical `ScrollContainer` (`horizontal_scroll_mode = SCROLL_MODE_DISABLED`) cleanly fitting inside `SettingsCard` (`<= 900x640` / `840x624`).
  - **Tab 0 (`SettingsTabSteer`):** Auto-Center Speed (`30-200%`), Pedal Sensitivity (`40-160%`), Invert Gyro, Calibrate 0° Gyro, Auto-Cancel Blinker toggle, **Controls Guide sub-modal**.
  - **Tab 1 (`SettingsTabVehicle`):** `Realism / Basic / Custom` preset bidirectionally linked to Fuel Burn, Air Brake & Overheat, Traffic Fines switches; Speed Unit (`km/h` vs `mph`); 100% data-driven bus dimensions, tire spec, gearbox, seat capacity & luggage capacity (zero hardcoded `45` or `12.18m`).
  - **Tab 2 (`SettingsTabVisual`):** Keeps `HUD Scale` (`80-130%`) as first slider + adds `HUD Opacity` (`35-100%`), `Traffic Density` (`Off/Low/Med/High`), `3D Shadows` (`Off/Low/High`), `Draw Distance` (`Near/Med/Far`), `Resolution Scale` (`70-100%`), `FPS Counter` toggle.
  - **Tab 4 (`SettingsTabOther`):** `Dynamic Day/Night Cycle` toggle (ON by default), `Reset Settings` (confirmed), `2-Step Reset Save`, and **Credits & Privacy Policy bilingual sub-modal**.
- **Dynamic Day/Night Cycle (`world/EnvironmentLighting.gd` `< 400` L + `world/env/*` + `world/WorldStreamer.gd`):**
  - Default ON (`24h = 24 real min`, `1 game-min = 1 real-sec`): smoothly interpolates sun angle, color/energy, ambient fill, fog & mirror env across Dawn/Day/Sunset/Dusk/Night via `EnvSkyPresets.blend_lighting_states()`.
  - Swaps 2K sky panorama textures ONLY on threshold crossing (`Day/Sunset/Night`) with a single-frame `Sky.PROCESS_MODE_REALTIME` pulse (zero per-frame sky cubemap baking); manual Day/Sunset/Night presets snap to exact calibrated luminance (`ADR-0004` parity).
  - Applies granular `shadow_quality` (`off/low/high`), `resolution_scale` (`0.70-1.00`), and `draw_distance_mode` (`260m/420m/620m` + material visibility scale).
- **HUD Live Settings Wiring & `AUDIT-V0121-P2-05` Polish (`ui/hud/*`, `CockpitLcdRenderer.gd`):**
  - Wires `steer_auto_center_speed`, `gyro_invert`, persisted `gyro_zero_offset`, `pedal_sensitivity`, `hud_opacity`, `speed_unit` (`km/h`/`mph`), and corner `FPS` counter (`0` extra DC, `0.00%` Left Mirror overlap).
  - Passes `is_reverse_gear` into `HudLayout.update_layout()` and clamps `More (...)` below active `RightPipMirrorPanel` (`0 px²` overlap across all 12 configs even when `right_pip_mirror_enabled == true`).
- **MainMenu DLC Manager UI (`ui/menu/DlcManagerDialog.gd`, `MenuSidebar.gd`, `FreeDrivePickerDialog.gd`):**
  - Dedicated `Gói Mở Rộng / DLC` button under `QUẢN LÝ` in `MenuSidebar` (`< 80` DC) + `Quản Lý DLC` shortcut in `FreeDrivePickerDialog`, wired live to `DLCManager` (`list_packs`, `fetch_manifest`, `download_pack`, `cancel_download`, `mount_pack`, `delete_pack`, progress/status signals, graceful offline empty state, `0` leaks).

---

## 9. Frozen `v0.1.23` Onboarding Hints, PauseMenu Pro (Photo Mode), Full-Screen Route Map & QCVN Speed Sign Contract
- **Version & Build Bump:** `application/config/version = "0.1.23"`, iOS `short_version = "0.1.23"` / `version = "20"`, Android `version/name = "0.1.23"` / `version/code = 20` / `export_path = "dist/BusSimulatorVietNam-0.1.23-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.23"`.
- **Contextual Onboarding Hints (`ui/hud/HudOnboardingHints.gd`):** Compact non-blocking bottom-center frosted pill (`0.00%` Left Mirror & `0/8` 1P 3D switch overlap) covering 5 progressive hints (`engine_start`, `release_park_shift_d`, `cockpit_3d_switches`, `recenter_tap`, `mountain_retarder`) auto-completed on action & persisted in `ProfileState.onboarding_hints_done`, plus reactive contextual toast whenever gas is pressed while `parking_brake` ON or gear in `P`/`N`.
- **PauseMenu Pro & Photo Mode (`ui/PauseMenu.gd` `< 400` L, `ui/pause/{TripSessionTracker,PauseTripSummary,PhotoModeController}.gd`):**
  - Preserves exact `552x536` `PauseCard`, adds live 4-metric **Trip Summary** strip (`Trip km/mi`, `Fuel Used L`, `Coach Health %`, `Infractions`), **Photo Mode**, **Restart Trip**, and direct-viewport-centered **Return-to-Garage Confirmation Dialog** (no `CenterContainer` autowrap trap, hides parent `PauseCard`, mobile press-through protected).
  - **Photo Mode (`PhotoModeController.gd`):** Pauses physics (`get_tree().paused = true`) freezing live motion/lean, reuses `MainCamera` (`+0 MB` VRAM, `0` extra `SubViewport`s) with 360-deg drag orbit + pinch/wheel/slider zoom (`5.5..28 m` anti-clip hull & ground floor clamp), Height (`0.6..6.5 m`), FOV (`24..78 deg`), continuous Time of Day (`0..24 h` w/ `EnvironmentLighting.flush_pending_sky_refresh()`), Dry/Wet, Lights, Cabin Lights, Front Door (animated while paused via `BusController.step_photo_mode_animation()`), Hide UI (tap anywhere to restore), and Save PNG to `user://screenshots/`.
- **Interactive Full-Screen Route Map (`ui/hud/HudFullRouteMap.gd`, `ui/hud/HudMiniMap2D.gd`):** Tapping HUD Mini-Map opens paused interactive map overlay with pan/pinch/zoom, zone-colored spline, QCVN speed limit badges (`30/50/50/80` or `mph`), route POIs (`terminal`, `fuel`, `hazard`, `pass`, `bot`), live bus arrow, and tap-to-pin waypoint (no teleport) mirrored onto live 2D Mini-Map.
- **QCVN Speed Limit Sign, Overspeed Alert, Low-Fuel/Heavy-Damage Warnings & Trip Odometer (`ui/hud/HudSpeedSignOdometer.gd`, `HudTopCluster.gd`, `HudLayout.gd`):** Circular QCVN P.127 sign (`30/50/50/80` or `mph`) + compact `Trip X.X km/mi` badge docked immediately left of `rect_cluster_pill` (`0` extra DC, `0.00%` Left Mirror & `0/8` 3D switch overlap); overspeed alert (`> limit + 5 km/h`, infraction logged when `realism_traffic_fines == true`), visual `< 15%` Low-Fuel & `< 40%` Heavy-Damage pulsing indicators.

---

## 10. Frozen `v0.1.25` UI/UX Streamline, 4-Tab Settings, Symmetric HUD, Shifter Cruise Pill, TopBar DLC, Silent Driving SFX & Full-Bleed Clear Loading Contract
- **Version & Build Bump:** `application/config/version = "0.1.25"`, iOS `short_version = "0.1.25"` / `version = "22"`, Android `version/name = "0.1.25"` / `version/code = 22` / `export_path = "dist/BusSimulatorVietNam-0.1.25-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.25"`, `Localization` `app_subtitle_v0125` + `menu_dlc_short`.
- **Locked Realistic Simulation Defaults (`core/ProfileState.gd`, `core/ProfileSerializer.gd`):** `simulation_realism = "realistic"`, `realism_fuel_burn = true`, `realism_air_brake_overheat = true`, `realism_traffic_fines = true` are always-on game defaults; legacy `"basic"` / `"custom"` saved profiles migrate cleanly to `"realistic"` (`true/true/true`) on load, and `apply_realism_preset()` / `sync_realism_preset_from_flags()` keep realistic rules locked active.
- **Streamlined 4-Tab `SettingsModal` (`ui/SettingsModal.gd` `< 400` L + `ui/settings/SettingsTabSteer.gd` `<= 500` L):**
  - Removes `SpecsLoadTab` (`SettingsTabVehicle.gd` & `LiveryPngValidator.gd` retired — removes coach intro card, simulation difficulty/rules, passenger/luggage/fuel quick presets, and duplicate livery selector from Settings).
  - Merges the 2 surviving vehicle rows (**Speed Unit `km/h`/`mph`** and **Driver Assists `ABS/TCS/ESC/Hill-Assist/Auto-Kneel`**, preserving `SettingsModal._btn_esc`) into Tab 0 (`DrivingTab` / `Lái Xe`).
  - Final 4 tabs: `TAB_DRIVING = 0` (`DrivingTab`), `TAB_GRAPHICS = 1` (`GraphicsEnvTab`), `TAB_SOUND = 2` (`SoundTab`), `TAB_OTHER = 3` (`OtherMapsTab`).
- **Streamlined `MainMenu` TopBar DLC & `Gara Xe` (`ui/menu/{MenuTopBar,MenuSidebar,GarageCustomizeDrawer,FreeDrivePickerDialog}.gd`, `scenes/MainMenu.gd`):**
  - Moves `DlcPacksButton` (`98x54` cobalt sculpted button with `"tour_route"` left icon + `"DLC"` text) onto `MenuTopBar` next to `LanguageToggleButton` (`0` extra DC via `SkinBatchLayer`, `MainMenu < 80` DC).
  - Removes `DlcPacksButton` from `MenuSidebar` AND removes `LaunchDlcButton` from `FreeDrivePickerDialog`.
  - Removes passenger/luggage/fuel preset button rows from `GarageCustomizeDrawer` while preserving custom PNG livery, 3D inspection toggles, live status summary, `GarageRefuelButton` (`Đổ Đầy Dầu`), `GarageRepairButton` (`Sửa Xe 100%`), and `Lái Thử Ngay`.
- **Symmetric Left/Right `DrivingHUD`, Shifter-Anchored Cruise `<>` Pill & Silent Driving HUD SFX (`ui/DrivingHUD.gd` + `ui/hud/*`):**
  - **2-Row Symmetric Left Cluster:** Row 1 (`rect_lights`, `rect_flash_beam`, `rect_hazard`), Row 2 (`rect_horn` / `rect_horn_btns[0..2]` + compact `rect_horn_toggle` `>`/`<`, plus auto-surfacing `rect_rescue_auto` clear of horns). Every primary left disc (`Lights`, `Flash`, `Hazard`, `Horn 1/2/3`, `Rescue`) uses **100% exact diameter `r_circ`** equal to right-side primary discs (`Camera`, `Parking Brake`, `Wiper`, `Retarder`, `Door`, `More`) with zero vertical squishing across `1280x720`, `1560x720`, mobile safe-area & `hud_scale 0.80..1.30`, preserving `0.00%` Left Mirror overlap & `0/8` 3D switch overlap.
  - **Cruise Control `[ < | CC XX | > ]` Above Gear Shifter:** Docked directly above `D/R + A/M` (or `M-/M/M+ + A/M`), automatically mirroring with `steer_position` (`left`/`right`); `<` steps `-5`, `>` steps `+5`, center `CC XX` toggles Cruise OFF; `More (...)` drawer & left stack clamp cleanly clear of active Cruise pill (`0 px²` overlap).
  - **Zero UI Click SFX on Live Driving HUD:** Removes all `GameTheme.emit_ui_sfx(...)` calls from `DrivingHUD.gd` and live driving `ui/hud/*` submodules (`HudActionClusters`, `HudActionInput`, `HudPedalsGearbox`, `HudSteeringControls`, `HudMiniMap2D`, `HudTopCluster`, `HudOnboardingHints`, `HudSeatMirrorPanel`) so driving audio is 100% real coach mechanical/pneumatic SFX; keeps tactile UI SFX in `MainMenu`, `Garage`, `PauseMenu`, `SettingsModal`, `HudFullRouteMap`, and `PhotoModeController` (respecting `ProfileState.ui_sfx_enabled`).
- **Full-Bleed Clear Loading Screen (`scenes/boot/LoadingSlideshowUI.gd`, `scenes/BootSplash.tscn`):**
  - Eliminates the opaque `180px` dark `BottomStrip` slab and dark `TipPanel` box (transparent `StyleBoxEmpty` containers), replacing the heavy `BottomFade` with a single gentle bottom-edge feather gradient (`0.0 -> 0.16 -> 0.46` max alpha over bottom `196px`) and slim `12px` translucent progress bar (`BOTTOM_STRIP_HEIGHT = 128.0`).
  - Renders `LocationLabel`, `SubtitleLabel`, `TipPrefixLabel`, `TipBodyLabel`, `StatusLabel`, and `PctLabel` floating directly over the full-bleed artwork with crisp `4px` dark outline (`rgba(0.03,0.04,0.06,0.94)`) + soft drop shadow (`33 DC` pure-2D `0 Node3D`/`0 SubViewport`, `0` leaks; `BUG-V0125-P2-01` tracks future label outline batching back to `<= 18 DC`).

---

## 11. Frozen `v0.1.26` Original Electronic Menu BGM Trio (`MenuBgm` Autoload & SoundTab Controls) Contract
- **Version & Build Bump:** `application/config/version = "0.1.26"`, iOS `short_version = "0.1.26"` / `version = "23"`, Android `version/name = "0.1.26"` / `version/code = 23` / `export_path = "dist/BusSimulatorVietNam-0.1.26-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.26"`, `Localization` `app_subtitle_v0126`.
- **100% Original Zero-Guitar Electronic BGM Assets (`assets/audio/`, `ADR-0006` Commercial-Safe, `~3.02 MB` total OGG):**
  - `assets/audio/bgm_menu_empire.ogg` — Track 1: **Đế Chế Nhà Xe / Fleet Empire** (`120 BPM` Melodic Deep House, `81.8s`, Stereo 44.1 kHz, 112 kbps Ogg Vorbis, `0.96 MB`).
  - `assets/audio/bgm_menu_pulse.ogg` — Track 2: **Nhịp Cao Tốc / Highway Pulse** (`124 BPM` Progressive Synth, `83.0s`, Stereo 44.1 kHz, 112 kbps Ogg Vorbis, `1.05 MB`).
  - `assets/audio/bgm_menu_terminal.ogg` — Track 3: **Bến Xe Hiện Đại / Neon Terminal** (`112 BPM` Modern Future-Pop / Chill-House, `83.2s`, Stereo 44.1 kHz, 112 kbps Ogg Vorbis, `1.00 MB`).
  - Reproducible pure Python/NumPy synthesis source archived in `tools/audio/menu_bgm_synth.py` & `tools/audio/generate_menu_bgm.py` (0 external samples, 0 copyrighted melodies, 0 emojis).
- **Leak-Free `MenuBgm` Autoload (`core/MenuBgm.gd`, `< 350` L, 8th Autoload in `project.godot`):**
  - Strictly `PROCESS_MODE_ALWAYS`, `3` fixed `AudioStreamPlayer` children (`Player_bgm_0..2`, bus `"Master"`), each bound ONCE on `_ready()` (`0` runtime `.stream` swaps per `BUG-V0112-WASAPI-LEAK`).
  - **Silent on `BootSplash` cold start** (`_in_menu == false`).
  - **`MainMenu` / `Gara Xe` Scope Only:** `MainMenu._ready()` calls `MenuBgm.enter_menu()` (smooth `0.65s` fade-in); exiting `MainMenu` into `BootSplash` -> `Main.tscn` calls `MenuBgm.leave_menu(0.80)` (smooth `0.80s` fade-out across transition & full stop so `Main.tscn` driving has `0` BGM playing, plus safety guard in `Main._ready()`).
  - **No-Repeat Shuffle & Smooth Crossfade:** In `"shuffle"` mode (default), picks a random track `!= _last_track_idx` on every menu entry and crossfades smoothly (`1.5s`) to a different random track when `remaining <= 1.5s`. In locked mode (`"track_1"`, `"track_2"`, `"track_3"`), plays and cleanly repeats that exact track.
  - **Live Settings Preview & Realtime Volume:** Reacts to `EventBus.settings_changed` (`music_volume` `0.0..1.0`, default `0.55`; `0.0` cleanly silences/pauses players) and exposes `preview_track_mode(mode: String)` to crossfade (`0.45s`) immediately when toggling tracks in `SettingsTabSound` while in `MainMenu`.
  - **Mobile OS Lifecycle & Teardown:** Pauses on `NOTIFICATION_APPLICATION_PAUSED` / `FOCUS_OUT`, resumes on `RESUMED` / `FOCUS_IN` (only if `_in_menu`), and drains/clears all players & signals on `NOTIFICATION_WM_CLOSE_REQUEST` & `_exit_tree()` (`0` WASAPI/Dummy/ObjectDB/Resource/Orphan leaks).
- **Minimal Clean UI (`MainMenu` Unchanged + `SettingsTabSound` 2 New Rows):**
  - Zero new buttons added to `MainMenu` (`MainMenu < 80` DC preserved).
  - `ui/settings/SettingsTabSound.gd` adds inside its existing vertical `ScrollContainer`:
    1. Thumb-sized `48px` slider **`Âm lượng Nhạc nền / Music Volume`** (`0-100%`, step `5%`, default `55%`).
    2. Thumb-sized `52px` 4-button segmented selector **`Nhạc nền Menu / Menu Music`** (`Ngẫu nhiên / Shuffle`, `Bản 1 / Track 1`, `Bản 2 / Track 2`, `Bản 3 / Track 3`).

---

## 12. Frozen `v0.1.27` Cockpit/HUD Ergonomics, Steering Wheel Horn, DrivingTab Horn Selector w/ Preview, `LED` Cabin Lights, Crossed-X Wipers & No-Haptic Collision Contract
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

## 13. Frozen `v0.1.28` TOE3-Grade Graphics, Lighting, Road Surface, Selective Shadows, World PBR & 1P Windshield FX Contract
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
