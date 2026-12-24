# Contract 4 — Forward Mobile Graphics, Lighting, Audio, Scene Flow & BUSSID UI/UX

> **Active Version:** `0.1.19` | **Owners:** `eng-ux-av`, `eng-platform-devops`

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

## 3. Leak-Free Audio (`world/AudioManager.gd`)
- `12` synthesized WAV streams bound once to dedicated `AudioStreamPlayer`s (`0` runtime `.stream` hot-swaps per `BUG-V0112-WASAPI-LEAK`, `0` ObjectDB/Resource leaks on Dummy & Live WASAPI): diesel RPM/load, turbo, air-brake release, retarder, door/luggage, suspension bumps, and **3 distinct VN Horn modes** (`horn_1`, `horn_2`, `horn_3`).
- Separate `master_volume`, `engine_volume`, and `sfx_volume` mix; `_on_settings_changed()` syncs `selected_horn_idx` whenever idle (`AUDIT-V0116-P2-03`).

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
