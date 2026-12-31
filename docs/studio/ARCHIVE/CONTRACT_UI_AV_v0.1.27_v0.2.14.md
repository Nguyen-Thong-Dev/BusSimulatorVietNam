# Archived UI/AV Historical Contracts (`v0.1.27` - `v0.2.14`)

> **Archive Reference (`ADR-0007` + `ADR-0008 Rev 6.6`):** Archived verbatim from `docs/studio/contracts/ui_av.md` (Sections 6-10) during `v0.2.24` Studio Spring Cleaning so active contract files stay strictly `< 16 KB`. Prior `v0.1.18 - v0.1.26` contracts live in `docs/studio/ARCHIVE/CONTRACT_ui_av_v0.1.18_v0.1.26.md`. All runtime invariants below remain active unless explicitly superseded by `ADR-0008 Rev 6.6` (`v0.2.23 - v0.2.24`) in `docs/studio/contracts/ui_av.md`.

---

## 6. Frozen `v0.1.27` Cockpit/HUD Ergonomics, Steering Wheel Horn, DrivingTab Horn Selector w/ Preview, `LED` Cabin Lights, Crossed-X Wipers & No-Haptic Collision Contract
- **Version & Build Bump:** `application/config/version = "0.1.27"`, iOS `short_version = "0.1.27"` / `version = "24"`, Android `version/name = "0.1.27"` / `version/code = 24` / `export_path = "dist/BusSimulatorVietNam-0.1.27-arm64.apk"`, `dlc_manifest.json` `base_version = "0.1.27"`, `Localization` `app_subtitle_v0127`.
- **Swap `CC` <-> `R0` on `DrivingHUD` (`ui/hud/{HudLayout,HudActionClusters,HudActionInput}.gd`):**
  - **Right Primary Stack Row 2, Col 0** holds **`rect_cruise_btn`** (`CC` disc, always visible on primary HUD, exact `r_circ`, amber active glow, pops `[ < | CC XX | > ]` speed pill above gear shifter when engaged).
  - **`More (...)` Drawer Row 1, Col 1** holds **`rect_retarder`** (`R0`..`R3` disc, amber active glow when `retarder_level > 0`, never hidden by `hide_aux`).
  - Zero overlap (`0.00%` Left Mirror, `0/8` 3D switch overlap preserved across `1280x720` & `1560x720`, `hud_scale 0.80..1.30`, Left/Right steer).
- **Press Steering Wheel Center Hub to Honk (2D HUD + 3D 1P Cockpit) (`ui/hud/{HudSteeringControls,HudActionInput}.gd`, `gameplay/vehicle/CockpitRayInteract.gd`, `gameplay/BusController.gd`):**
  - **2D HUD Steering Wheel (`WHEEL` mode):** Touching/holding the inner center horn pad (`dist <= rect_steer_box.size.x * 0.165`, ~33% wheel diameter) immediately triggers continuous horn using `ProfileState.selected_horn_idx` without spinning/jerking steering; outer spokes/rim drag-steer normally; subtle Layer 1 amber hub pulse ring while active (`+0` DC).
  - **3D 1P Cockpit `SteeringWheel`:** Touching/holding the center hub (`radius = 0.088m` around `SteeringWheel` pivot via `BusController.try_hit_cockpit_horn()`) immediately triggers continuous horn using `ProfileState.selected_horn_idx` without panning 1P camera (works across Wheel, Buttons & Tilt Gyro modes).
  - **Left HUD Horn (`rect_horn` + `>` `1/2/3`):** Preserved intact and synced 2-way with `ProfileState.selected_horn_idx`.
- **Move Horn Style Setting from SoundTab -> DrivingTab + Live `~0.45s` Preview (`ui/settings/{SettingsTabSound,SettingsTabSteer}.gd`, `ui/SettingsModal.gd`, `core/UISfx.gd`):**
  - Moves `set_default_horn` (`HornStyleBtn_0..2`: `1 - Còi Hơi` / `2 - Còi Ngân` / `3 - Còi Phố`) out of `SettingsTabSound` (`6` rows) into `SettingsTabSteer` (`DrivingTab`).
  - `core/UISfx.gd` hosts `3` fixed `PROCESS_MODE_ALWAYS` preview players (`Player_horn_preview_0..2`, bound ONCE to `horn_{air,ngan,city}.ogg`, `0` runtime `.stream` swaps, `0` leaks) exposing `preview_horn(idx: int, duration_sec: float = 0.45)` & `stop_horn_preview()`, cleanly fading out over `60ms` and stopping immediately on modal close or driving entry.
- **`LED` (`LED / L1 / L2`) Interior Cabin Lights Upgrade (`tools/pipeline/generate_ui_skins_and_icons.py`, `ui/GameTheme.gd`, `ui/VectorIconDrawer.gd`, `ui/hud/HudActionClusters.gd`, `gameplay/vehicle/BusMaterialCalibrator.gd`):**
  - Keeps button in `More (...)` Row 1 Col 2; replaces retired slot `17` in `hud_icons_atlas.png` (`1024x640`, `1` DC, `+0 B` VRAM) with dedicated crisp glowing dome/bulb icon `"cabin_led"` (preserving `"quick_look"`/`"look_right"` aliases); updates sub-label to **`LED` (OFF) / `L1` (Driver Dome) / `L2` (Full Cabin)**.
  - Upgrades `BusMaterialCalibrator`: brighter shadowless `CabinLight_Driver` (`energy 1.55`, `range 4.4m`, warm `Color(1.0, 0.93, 0.80)`) & `CabinLight_Passenger` (`energy 2.20`, `range 9.5m`), plus dedicated shared surface-override `_cabin_led_emissive_mat` strictly on `Cabin_Ceiling_LED` (surf `1`) & `Cabin_Overhead_Racks` (surf `2`) switching genuinely OFF (`0.0`) on `OFF`/`L1` and luminous ON (`2.6`) on `L2` (`+0` shadow DC, `0` leaks).
- **No-Haptic Collision Vibration (`gameplay/CameraRig.gd`):** Removes `Input.vibrate_handheld(...)` completely from `CameraRig.trigger_collision_shake()`, while preserving subtle 1P & 3P visual camera shake, collision SFX, and bus durability damage.

---

## 7. Frozen `v0.1.28` TOE3-Grade Graphics, Lighting, Road Surface, Selective Shadows, World PBR & 1P Windshield FX Contract
- **Historical Context:** Introduced TOE3 sunlit lighting, two-tier mobile DC budget (`medium < 350`, `high <= 400`), dark compacted basalt `asphalt_albedo.jpg` + `vn_road_markings.gdshader`, selective roadside shadows (`medium`/`high`), calibrated `world_vn/*_orm.png`, glossy Fresnel `vn_river_water.gdshader`, `WindshieldFxOverlay` (`shaders/vn_windshield_fx.gdshader`, `VISUAL_LAYER_COCKPIT` only, Crossed-X wiper rain clearing), `CockpitDayFillLight`, Studio Hangar Sky reflection in `Garage3DTurntable`, and `ShaderPrewarmer` (`73` shaders -> expanded to `85` in `v0.2.24`). Note: `230 MB` legacy VRAM budget and `JPEG` skies were superseded by `ADR-0008 Rev 6.6` (`v0.2.23`, `260/300 MB` VRAM + `2K` `.exr` HDRIs).

---

## 8. Frozen `v0.2.5` Mobile FPS, Night Lighting, Mirror Light Isolation & `seg_01` Batching Contract
- **Clean 5-Layer Visual Mask Separation (`core/GameConstants.gd` — ACTIVE):**
  - `VISUAL_LAYER_WORLD = 1 << 0` (main geometry visible in MainCamera + Mirrors), `VISUAL_LAYER_COCKPIT = 1 << 1` (pure 1P cockpit + driver dome light), `VISUAL_LAYER_MIRROR_SURFACE = 1 << 2` (mirror panes + SunMoonLight), `VISUAL_LAYER_WORLD_DETAIL = 1 << 3` (mirror-culled world details, Belt-2/alley/forest/pole/lamp clutter, Bi-LED headlight + beam cones, pooled streetlamps + road glow pools), `VISUAL_LAYER_CABIN = 1 << 4` (passenger cabin interior + `CabinLight_Passenger`).
  - `VISUAL_MASK_MAIN_CAM = 31` (all 5 layers); `VISUAL_MASK_MIRROR_CAM = VISUAL_LAYER_WORLD` (`1` — **strictly 0 dynamic lights in `MirrorCam_L/R` at night**).
- **4-Pillar Night Lighting & Forward Mobile Fragment Optimization (ACTIVE):**
  1. **Night Directional Shadow Off (`world/env/{EnvQualityAA,EnvSkyPresets}.gd`, `world/EnvironmentLighting.gd`):** Fade `SunMoonLight.shadow_opacity -> 0.0` across `night_factor 0.55..0.85` and disable `sun_light.shadow_enabled = false` when `night_factor >= 0.85` (keeping `ContactShadowAO` intact); auto-restore smoothly on Sunset/Day unless `shadow_quality == "off"`.
  2. **Single Central Bi-LED Headlight + Twin Beam Mesh (`gameplay/vehicle/BusMaterialCalibrator.gd`, `shaders/vn_headlight_beam.gdshader`):** 1 central `HeadlightSpot_Center` (`Cos: 72 m / 44 deg / energy 12.5`, `Pha: 125 m / 48 deg / energy 21.0`, `light_projector = null` on Forward Mobile, `layers = VISUAL_LAYER_WORLD_DETAIL`, `light_cull_mask = VISUAL_LAYER_WORLD | VISUAL_LAYER_WORLD_DETAIL`) + lightweight volumetric Fresnel-faded unlit-additive `HeadlightBeamsMesh` (`+1` DC only when headlights ON in 3P/Photo Mode, `0` DC in 1P/OFF).
  3. **Tiered Streetlamps + Unlit Road Glow Pools (`world/map/SectorLampPoolBuilder.gd`, `world/map/SectorAssetBatcher.gd`, `world/road/{RoadGuardrailsSigns,RoadMaterialsFactory,RouteCacheRebinder}.gd`):** Cap active pooled `OmniLight3D`s (`Low: 1 @ 20 m`, `Medium: 2 @ 22 m`, `High: 3 @ 24 m`, `layers = VISUAL_LAYER_WORLD_DETAIL`) paired with batched slope-conforming unlit-additive warm road glow pools (`lamp_road_glow.png`, `0` dynamic lights, `0` DC by day).
  4. **Cockpit & Cabin Light Isolation (`BusMaterialCalibrator.gd`, `BusCabinOptimizer.gd`):** `CockpitDayFillLight` strictly `visible = false`, `light_energy = 0.0` at night (`night_factor >= 0.85`); `CabinLight_Driver` scoped strictly to `VISUAL_LAYER_COCKPIT`; `CabinLight_Passenger` scoped strictly to `VISUAL_LAYER_CABIN`.
- **Mobile `Medium` Balance & `SectorStaticMerger`:** Smart `Glow` HDR (OFF on `low`, night-only on `medium` `>= 0.45`, ON on `high`); mobile `medium` default `Resolution Scale = 0.70` preserving `MSAA 2x`; `CameraMirrorRig.gd` mobile `low`/`medium` `160x320`, `100 m`, `20 Hz` (`high`/desktop `256x384`, `130 m`, `30 Hz`); `SectorStaticMerger.gd` static mesh merging & adaptive VIS-matched MultiMesh tiles (`120/200/320 m`, `0` self-culling on Near).

---

## 9. Frozen `v0.2.10` Global Look-Dev, Natural Color Grading & Shared 3D LUT Contract (`ADR-0008 Rev 6.2`)
- **Shared Procedural 3D LUT (`world/env/EnvColorLut.gd` — ACTIVE):**
  - Per-owner factory `create_filmic_toe3_lut_3d() -> ImageTexture3D` (`16x16x16` RGB8, `~12 KB`, `+0` DC, `use_mipmaps = false`) + deterministic `evaluate_filmic_toe3_color(rgb: Color) -> Color`; owned and released in `EnvSkyPresets.cleanup()` and `Garage3DTurntable.cleanup()`.
  - C1-continuous filmic highlight shoulder above `0.78`, warm sunlit highlights (`luma > 0.65`), cool soft sky-tinted shadows (`G = 0.000` preventing 1P cockpit green cast), attached to `Environment.adjustment_color_correction` in BOTH Driving World and 3D Garage (`null` on `_mirror_env`).
- **Locked Guardrails (`GameConstants.gd` — ACTIVE):** Day Dry `adjustment_contrast` in `[1.02, 1.08]` (`1.05`), `adjustment_saturation` in `[0.94, 1.03]` (`0.98`), `shadow_blur >= 0.85` (`0.95` default per `v0.2.14`), zero pure-white (`> 0.92`) unweathered markings or neon golf-course grass.

---

## 10. Frozen `v0.2.14` Visual Realism, Crisp Tropical Sunlight, Belt-1 Shadows & Water/Horizon Contract (`ADR-0008 Rev 6.3`)
- **Crisp Sunlit Depth Without SSAO (ACTIVE):** `SSAO/SSIL/SDFGI/Volumetric Fog = false`; Day `sun_energy = 2.30 * w_sun`, `shadow_opacity = 0.94 * w_sh`, `ambient_light_sky_contribution = 0.48`, `ambient_light_energy = lerpf(0.26, 0.34, wet)`, `cubemap_ground_col = Color(0.17, 0.16, 0.15)`; Sunset `sun_energy = 2.25 * w_sun`, `shadow_opacity = 0.90 * w_sh`, `ambient_light_sky_contribution = 0.45`; `medium` PSSM `100.0 m` (`REV63_PSSM_MEDIUM_MAX_DIST_M`), `high` `106.0 m`, `shadow_blur = 0.95`; `CockpitDayFillLight` daytime energy `+15%` (`0.0` at night).
- **Weathered `paved_lots`, Bank-Reflected Water & Soft Horizon Shaders (ACTIVE):** `vn_road_asphalt.gdshader` (`is_concrete_yard >= 0.5`) concrete joints/grime/cracks/edge moss via `COLOR.a`; `vn_river_water.gdshader` wave-rippled riverbank treeline reflection via `COLOR.a` (`0` SubViewports); `vn_horizon_25d.gdshader` soft top silhouette haze feather & bottom foot melt (`haze >= 0.65`, `>= 650 m` auto-clamped per `Rev 6.5`, strictly monotonic `smoothstep` edges for iOS Metal).
