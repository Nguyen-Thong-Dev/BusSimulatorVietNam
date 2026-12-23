# Technical Contracts — Bus Simulator Viet Nam

> **Version:** `v0.1.16` (Commercial BUSSID-Grade UI/UX Overhaul, 2.5D Garage Main Menu Hub, Banana-3 Key-Art Loading Slideshow, Bilingual Vietnamese/English Localization, Tactile UI SFX, 5-Tab Settings, Dedicated Pause Menu & 2D Mini-Map Driving HUD — Frozen)
> **Rule:** Freeze and update this file BEFORE dispatching any parallel engineering Wave that touches signals, physics layers, bus/livery/route schemas, DLC, or Store services.

---

## 1. Frozen Autoloads (`project.godot`)
1. `EventBus` -> `res://core/EventBus.gd`
2. `GameConstants` -> `res://core/GameConstants.gd`
3. `DataCatalog` -> `res://core/DataCatalog.gd`
4. `ProfileState` -> `res://core/ProfileState.gd`
5. `DLCManager` -> `res://core/DLCManager.gd`
6. `Localization` -> `res://core/Localization.gd`
7. `UISfx` -> `res://core/UISfx.gd`

*(Scene-level managers in `scenes/Main.tscn` such as `AudioManager`, `EnvironmentLighting`, `RoadBuilder`, `BusController`, `DrivingHUD` communicate strictly via `EventBus` and frozen method contracts below.)*

---

## 2. Frozen 3D Physics Layers, Masks & Visual Render Layers (`core/GameConstants.gd`)

### 2.1 Physics Layers (3D)
| Bit | Constant | Name | Purpose |
| :---: | :--- | :--- | :--- |
| `1 << 0` | `LAYER_ROAD_TERRAIN` | `ROAD_TERRAIN` | Highway mesh, bridges, terminal tarmac, bumps/potholes, terrain |
| `1 << 1` | `LAYER_STATIC_PROPS` | `STATIC_PROPS` | Buildings, guardrails, signs, trees, toll booths, slalom cones |
| `1 << 2` | `LAYER_PLAYER_BUS` | `PLAYER_BUS` | Player sleeper bus chassis & wheels |
| `1 << 3` | `LAYER_TRAFFIC_VEHICLE` | `TRAFFIC_VEHICLE` | AI cars, trucks, rival buses |
| `1 << 4` | `LAYER_MOTORBIKE_AI` | `MOTORBIKE_AI` | AI Vietnamese motorbikes (`xe may`) |
| `1 << 5` | `LAYER_PEDESTRIAN` | `PEDESTRIAN` | Terminal passengers & sidewalk pedestrians |
| `1 << 6` | `LAYER_INTERACT_TRIGGER` | `INTERACT_TRIGGER` | Terminal bay, fuel pump, rest-stop trigger zones |
| `1 << 7` | `LAYER_TOLL_AND_GATE` | `TOLL_AND_GATE` | BOT toll barrier gates & detection zones |
| `1 << 8` | `LAYER_CAMERA_OCCLUDER` | `CAMERA_OCCLUDER` | Overpasses/tunnels blocking chase camera |
| `1 << 9` | `LAYER_COCKPIT_INTERACT` | `COCKPIT_INTERACT` | 3D clickable cockpit dashboard buttons (raycast only, zero physics collision) |

- `MASK_BUS_COLLISION = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS | LAYER_TRAFFIC_VEHICLE | LAYER_MOTORBIKE_AI | LAYER_TOLL_AND_GATE`
- `MASK_WHEEL_RAY = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS`
- `MASK_CAMERA_SPRING = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS`

### 2.2 Visual Render Layers (`VisualInstance3D.layers` & `Camera3D.cull_mask`)
- `VISUAL_LAYER_WORLD = 1 << 0` (Bit 0): Road, terrain, props, QCVN signs, exterior bus chassis/wheels.
- `VISUAL_LAYER_COCKPIT = 1 << 1` (Bit 1): 1P cockpit interior trims, dashboard, steering wheel, frosted rear partition.
- `VISUAL_LAYER_MIRROR_SURFACE = 1 << 2` (Bit 2): Left/right mirror glass quads (`MirrorSurface_L/R`) receiving live `SubViewport` textures.
- **Main Camera `cull_mask`:** `VISUAL_LAYER_WORLD | VISUAL_LAYER_COCKPIT | VISUAL_LAYER_MIRROR_SURFACE` (`7`).
- **Mirror SubViewport Camera `cull_mask`:** `VISUAL_LAYER_WORLD` (`1`) ONLY — prevents mirror feedback loops and avoids re-rendering cockpit interior geometry on mobile GPU.

---

## 3. Frozen Enums & Budgets (`core/GameConstants.gd`)
- `TARGET_ENGINE_VERSION = "4.7.2"`
- `MAX_DRAW_CALLS_MOBILE = 350` (target `160-280`)
- `BASE_PACKAGE_TARGET_MB = 150` (both iOS `.ipa` and Android `.apk` / `.aab`)
- `DLC_MAX_PACK_BYTES = 1932735283` (`1.8 GiB`, Asset-Only `.pck`)
- `RETARDER_MAX_LEVEL = 3`
- `AIR_PRESSURE_MAX_BAR = 10.0`
- `AIR_PRESSURE_LOW_BAR = 4.5`
- `SteeringMode`: `WHEEL = 0`, `BUTTONS = 1`, `TILT_GYRO = 2`
- `CameraMode`: `COCKPIT_1P = 0`, `CHASE_3P = 1`, `CHASE_FAR = 2`, `ORBIT_CINEMATIC = 3`, `REVERSE_CAM = 4`
- `WeatherType`: `DRY_SUNNY = 0`, `OVERCAST_HUMID = 1`, `MONSOON_RAIN = 2`, `HIGHLAND_FOG = 3`
- `GearboxMode`: `AUTO = 0`, `MANUAL = 1`
- `AutoGear`: `PARK = 0`, `REVERSE = 1`, `NEUTRAL = 2`, `DRIVE = 3`
- `TimePreset`: `DAY = 0`, `SUNSET = 1`, `NIGHT = 2`

---

## 4. Frozen Bus GLB Node, Coordinate & Custom Livery Contract (`vn_sleeper_40` — Hero Mobihome 20-VIP Base)
Every playable sleeper bus GLB (`assets/models/buses/<bus_id>.glb`) MUST conform strictly to:
- **Real-world Metric Scale & Orientation:** Forward `-Z`, Right `+X`, Up `+Y`, tires flush on `Y = 0.0`.
- **Dimensions (`vn_sleeper_40` — v0.1.8 Hero Mobihome 20-VIP):** Length `12.22m` (`Z: -6.04m` nose to `+6.18m` tail), Width `2.51m` (`X: -1.25m` to `+1.25m`), Height `3.60m` (`Y: 0.0m` to `3.60m`).
- **Wheelbase & Axle Pivot Coordinates:**
  - `Wheel_FL`: `Vector3(-1.06, 0.51, -3.35)` (radius `0.51m`)
  - `Wheel_FR`: `Vector3(1.06, 0.51, -3.35)` (radius `0.51m`)
  - `Wheel_RL`: `Vector3(-1.00, 0.51, 2.85)` (dual wheel, radius `0.51m`)
  - `Wheel_RR`: `Vector3(1.00, 0.51, 2.85)` (dual wheel, radius `0.51m`)
- **Required Named Sub-Nodes (`55` total in `v0.1.8`, backward-compatible superset of `v0.1.6` `53` nodes, discovered via recursive `find_child`):**
  - Core structural & animated (`38` nodes): `Body_Chassis`, `Cockpit_Interior`, `Wheel_FL`, `Wheel_FR`, `Wheel_RL`, `Wheel_RR`, `SteeringWheel`, `Wiper_L`, `Wiper_R`, `Door_Front`, `Door_Mid`, `Mirror_L`, `Mirror_R`, `MirrorSurface_L`, `MirrorSurface_R`, `Needle_Speed`, `Needle_RPM`, `GearLever`, `Dash_LCD_Surface`, `Light_Head_L`, `Light_Head_R`, `Light_Brake_L`, `Light_Brake_R`, `Light_Turn_FL`, `Light_Turn_FR`, `Light_Turn_RL`, `Light_Turn_RR`, `Light_Reverse_L`, `Light_Reverse_R`, `Dash_Backlight`, and `8` interactive 3D dashboard switches (`Btn_Headlights`, `Btn_HighBeam`, `Btn_Hazard`, `Btn_Wiper`, `Btn_DoorFront`, `Btn_DoorMid`, `Btn_ParkingBrake`, `Btn_Retarder`) clicked in 1P via raycast on `LAYER_COCKPIT_INTERACT`.
  - High-Craft 1P Cockpit Animated Details (`6` nodes — `5` from `v0.1.5` + `1` new in `v0.1.8`): `Stalk_Left` (turn signal + high beam), `Stalk_Right` (wiper + retarder), `Pedal_Gas`, `Pedal_Brake`, `Dash_Trim_Inlay` (material slot `mat_dash_trim`, swappable via per-bus `dash_trim_wood_path` / `dash_trim_carbon_path` in `data/buses.json`, defaulting to `res://assets/textures/interior/mobihome_dash_trim_wood.jpg` and `mobihome_dash_trim_carbon.jpg` with fallback to `dash_trim_wood.jpg` / `dash_trim_carbon.jpg`), and **`ParkingBrakeLever`** (`v0.1.8`, 3D pneumatic handbrake valve lever on `VISUAL_LAYER_COCKPIT`, animated cleanly between released `0 deg` and engaged `+28 deg` along `parking_brake`).
  - Articulated Exterior Door Hardware (`1` new node in `v0.1.8`): **`Door_Front_Arm`** (pneumatic pantograph swing-plug hinge arm on `VISUAL_LAYER_WORLD`, rotating synchronously inside the front stepwell to carry `Door_Front` throughout opening/closing with zero floating door gap).
  - Hero 1P Commanding Camera Anchor (`v0.1.6`, `1` node): `Anchor_CockpitEye` (`Node3D` marker at `Vector3(-0.68, 2.28, -4.24)` read automatically by `CameraRig` when present).
  - Frozen Modular Attachment Sockets (`9` Node3D/Empty markers):
    * `Socket_Grille`: loads `res://assets/models/buses/modules/mod_grille_chrome.glb` (`"chrome"`) or `mod_grille_sport.glb` (`"sport"`), sculpted flush to the Mobihome lower bumper intake contour.
    * `Socket_SunVisor`: loads `res://assets/models/buses/modules/mod_sun_visor.glb` when `bus_sun_visor_enabled == true`, contoured to the Mobihome windshield brow with zero 1P sightline obstruction.
    * `Socket_LedBoard`: loads `res://assets/models/buses/modules/mod_led_board.glb` (`"TP.HCM - DA LAT"` glowing route LED matrix) when `bus_led_board_enabled == true`.
    * `Socket_CabinInterior` (at `(0, 0, 0)`, auto-mounted on boot as `_ModCabin` on `VISUAL_LAYER_WORLD`): loads per-bus `cabin_module_glb` from `data/buses.json` (default `res://assets/models/buses/modules/mod_cabin_20vip.glb` — 5 instanced `VIP_Bay_0..4` nodes sharing 1 mesh = 20 enclosed walnut VIP rooms + chrome ladders + rear WC door).
    * `Socket_PlateFront`, `Socket_PlateRear`: VN yellow commercial license plate mounts (`51B-12040`).
    * `Socket_Mirrors`, `Socket_Wheels`, `Socket_RoofAC`: standardized forward-compatible mounts for future coach generations & cabin variants.
    * Modular Wheel Rim GLBs mounted directly onto `Wheel_FL`/`Wheel_FR` and `Wheel_RL`/`Wheel_RR`: `mod_rim_alcoa_front.glb`, `mod_rim_alcoa_rear.glb` (`"alcoa"`), `mod_rim_standard_front.glb`, `mod_rim_standard_rear.glb` (`"standard"`).
  - Frozen `BusController` Modular Customization API (`v0.1.5+`):
    * `apply_modular_config(config: Dictionary) -> void`
    * `get_modular_config() -> Dictionary`
    * `get_cabin_module_node() -> Node3D` (`v0.1.6` — returns active `_ModCabin` under `Socket_CabinInterior`)
- **Standard Anchor Coordinates (`vn_sleeper_40` v0.1.8 local space; optional overrides in `data/buses.json`):**
  - Driver 1P Eye Base (`Anchor_CockpitEye`): `Vector3(-0.68, 2.28, -4.24)` (resting pitch `-8.0 deg`, `FOV = 62.0 deg`, `near = 0.06m`)
  - Mirror Left Camera Mount: `Vector3(-1.42, 2.32, -5.54)` (aimed yaw `+171.2 deg`, pitch `-5.5 deg`, `MIRROR_FOV = 44.0 deg` so inner ~15% frames own coach flank)
  - Mirror Right Camera Mount: `Vector3(1.38, 2.33, -6.32)` (aimed yaw `-170.5 deg`, pitch `-5.5 deg`, `MIRROR_FOV = 44.0 deg` so inner ~15% frames own coach flank)
  - Reverse Camera Mount: `Vector3(0.0, 3.12, 6.22)` (cleanly clear behind `+6.10m` tail panel and under rear spoiler)
  - Headlight SpotLight L/R: `Vector3(-0.91, 0.94, -6.08)` / `Vector3(0.91, 0.94, -6.08)`
- **Custom Livery Material Slot & Livery-Independent Body AO/Normal (`v0.1.8`):** Outer painted body panels bound to material named `livery_body` mapped cleanly to a non-overlapping `2048x2048` BUSSID-standard template PNG (`assets/textures/liveries/vn_sleeper_40_template.png`) with default original colorway (`assets/textures/liveries/vn_sleeper_40_default.png`), paired with baked `bus_body_ao.png` (`ao_texture`, `ao_light_affect = 0.72`) and `bus_body_seams_normal.png` (`normal_texture`) on `TEXCOORD_0` preserved across every `apply_custom_livery()` swap.
- **Dual-UV Cockpit PBR & Vulcanized Tire Contract (`v0.1.8`):**
  - Cockpit hero surfaces (`Cockpit_Interior` `mat_interior_dash`, `Dash_Trim_Inlay` `mat_dash_trim`, `SteeringWheel` `mat_swheel_leather`) export `TEXCOORD_0` (high-density seamless detail tiling) + `TEXCOORD_1` (`cockpit_ao_uv2.png`, `ao_enabled = true`, `ao_on_uv2 = true`, `ao_light_affect >= 0.78`), preserved across runtime Wood/Carbon swaps.
  - Coach tires (`Wheel_FL..RR`) bind dedicated `mat_tire_rubber` (`tire_coach_albedo.jpg` + `tire_coach_normal.png`, `roughness >= 0.82`, `metallic = 0.0`).
  - `DashLCDViewport` renders at `240x336` (`1:1.4` portrait aspect, `10Hz` cadence).
- **Staging Reference Archive Policy (`v0.1.6`):** `assets/models/buses/staging/` is preserved in workspace/repo as Founder reference archive and MUST be listed in `export_presets.cfg` `exclude_filter` (`assets/models/buses/staging/*`) so mobile `.ipa`/`.apk` exports carry zero duplicate assets.
- **Mirror SubViewport Budget (`v0.1.0+`):** Two `SubViewport` nodes (`256x384`), alternating 30Hz updates (`UPDATE_ONCE` on odd/even frames), `cull_mask = VISUAL_LAYER_WORLD`, automatically paused (`UPDATE_DISABLED`) whenever camera is not `COCKPIT_1P` or `ProfileState.mirrors_enabled == false`.
- **Safe User Livery Import (`user://liveries/*.png`):** Runtime loader validates PNG magic header, enforces max resolution `2048x2048`, and frees previous `ImageTexture` cleanly.

---

## 5. Frozen Route Data Contract (`data/routes/rt00_test_corridor.json`)
`RoadBuilder.gd` reads `res://data/routes/rt00_test_corridor.json` with keys:
- `id`: `"rt00_test_corridor"`
- `is_closed_loop`: `true`
- `total_length_m`: approx `4500.0`
- `control_points`: Array of `{ "x": float, "y": float, "z": float, "width_m": float, "bank_deg": float, "zone": String }` forming a smooth closed Catmull-Rom spline without self-intersection.
- `surface_features`: Array of road surface perturbation definitions (`"speed_bump"`, `"washboard"`, `"asymmetric_pothole"`) with `s_start`, `s_end`, `amplitude_m`, `wavelength_m`, `side` (`"both" | "left" | "right" | "alternating"`), applied directly to road mesh vertices & matching `ConcavePolygonShape3D` collision so visual & physical surfaces match 1:1.
- `zones`: Dictionary keyed by `"yard"`, `"bumps"`, `"mountain"`, `"highway"`, each specifying `{ "label_vi": String, "s_m": float, "lateral_offset_m": float }` for Sandbox Teleport and route progress display.
- `props`: Array of roadside QCVN sign, guardrail, chevron, convex mirror, slalom cone, lamp post, and foliage placements.

---

## 6. Frozen `EventBus` Signals (`core/EventBus.gd`)
- Driving Core:
  - Frozen `BusController.set_control_inputs(throttle: float, brake: float, steer: float)` (`throttle/brake` in `[0.0..1.0]`, `steer` in `[-1.0=LEFT..+1.0=RIGHT]`)
  - `bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String)`
  - `bus_drivetrain_changed(gearbox_mode: int, auto_gear: int, current_gear: int, retarder_level: int, parking_brake: bool, air_pressure_bar: float)`
  - `bus_fuel_changed(fuel_liters: float, max_fuel_liters: float)`
  - `bus_damage_changed(integrity_ratio: float, impact_pos: Vector3)`
  - `bus_lights_changed(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool)`
  - `bus_wipers_changed(wiper_level: int)`
  - `bus_doors_changed(is_open: bool)`
  - `bus_doors_state_changed(front_open: bool, mid_open: bool)`
  - `bus_luggage_doors_changed(mode_id: String, door_states: Array)`
  - `bus_kneeling_changed(is_kneeling: bool, kneel_offset_m: float)`
  - `bus_load_changed(passengers: int, luggage_kg: float, fuel_liters: float, total_mass_kg: float)`
  - `bus_livery_changed(livery_path: String)`
  - `bus_specs_updated(specs: Dictionary)`
  - `bus_horn_triggered(horn_id: String, active: bool)`
  - `bus_camera_mode_changed(mode_id: String)`
  - `bus_telemetry_updated(telemetry: Dictionary)`
  - `bus_suspension_bump(wheel_index: int, impact_intensity: float)`
  - `bus_air_brake_release(is_parking: bool, intensity: float)`
- Sandbox & Cockpit Controls:
  - `cockpit_button_pressed(action_id: String)`
  - `bus_customization_changed(config: Dictionary)`
  - `sandbox_teleport_requested(zone_id: String)`
  - `sandbox_rescue_requested()`
  - `sandbox_time_preset_requested(preset: int)`
  - `settings_changed()`
- Route/Economy (Stage A v0.2+):
  - `route_started`, `terminal_arrived`, `passengers_boarded`, `toll_paid`, `traffic_violation`, `route_completed`
- World/UI/DLC/Store:
  - `weather_changed`, `time_of_day_changed`, `request_pause_toggle`, `request_return_to_garage`, `dlc_pack_status_changed`, `store_entitlement_updated`

---

## 7. Profile Persistence Contract (`core/ProfileState.gd`)
Persists to `user://bsvn_profile_save.json` (`SAVE_VERSION = 2`) with fields:
- `balance_vnd: int`, `owned_buses: Array[String]` (default `["vn_bluesky_45"]`), `active_bus_id: String` (default `"vn_bluesky_45"`, auto-migrates legacy `"vn_sleeper_40"`), `active_livery_path: String` (default `"res://assets/textures/liveries/vn_bluesky_45_default.png"`)
- `steering_mode: int` (`0=WHEEL, 1=BUTTONS, 2=TILT_GYRO`)
- `gearbox_mode: int` (`0=AUTO, 1=MANUAL`)
- `mirrors_enabled: bool` (default `true`)
- `right_pip_mirror_enabled: bool` (default `false`)
- `cockpit_seat_suspension: bool` (default `true`)
- `hide_aux_hud_in_cockpit: bool` (default `false`)
- `telemetry_overlay_enabled: bool` (default `false`)
- `abs_enabled: bool` (default `true`), `tcs_enabled: bool` (default `true`), `hill_assist_enabled: bool` (default `true`), `auto_kneel_on_door: bool` (default `true`)
- `passenger_count: int` (`0..45`, default `28`), `luggage_mass_kg: float` (`0.0..900.0`, default `420.0`), `fuel_fill_ratio: float` (`0.05..1.0`, default `0.85`)
- `master_volume: float` (default `0.85`)
- `graphics_quality: String` (default `"medium"` on mobile / `"high"` on desktop), `target_fps: int` (default `60`)

---

## 8. Pause, Input & Store Safety Invariants
- Driving world container uses `PROCESS_MODE_PAUSABLE`; pause/settings modals use `PROCESS_MODE_ALWAYS`.
- Suppress `InputEvent.DEVICE_ID_EMULATION` in mouse button/motion handlers while preserving simultaneous multi-touch steering + analog vertical-swipe throttle/brake + horn/indicators on iOS & Android.
- All HUD controls respect `DisplayServer.get_display_safe_area()` for `19.5:9` notched iPhones & Android devices.
- Zero emoji glyphs anywhere; all HUD icons drawn via `ui/VectorIconDrawer.gd`.
- `export_presets.cfg` keeps empty `application/app_store_team_id=""` (1 occurrence) for iOS CI and empty Android keystore fields (1 occurrence each) for Android CI.

---

## 9. Frozen `v0.1.7` Graphics Overhaul Pillars 1 & 2 Contract
### 9.1 Photographic Skybox, World PBR & Contact AO Asset Paths
- **Skyboxes (`2048x1024`, ICC-free baseline JPEG q88):**
  - `res://assets/textures/sky/sky_vn_day.jpg`
  - `res://assets/textures/sky/sky_vn_sunset.jpg`
  - `res://assets/textures/sky/sky_vn_night.jpg`
- **World PBR Surfaces (`res://assets/textures/world/`):**
  - Highway/Pass Asphalt: `asphalt_albedo.jpg` (`1024x1024`), `asphalt_normal.png` (`1024x1024` lossless RGB), `asphalt_rough_puddle.png` (`512x512` lossless RGB: R=roughness, G=puddle_mask, B=macro_wear) — plus legacy `asphalt_roughness.png` preserved for backward compatibility.
  - Terminal Concrete Apron (`yard`): `yard_concrete_albedo.jpg` (`1024x1024`), `yard_concrete_normal.png` (`512x512`).
  - Sidewalk & Curbs: `sidewalk_terrazzo_albedo.jpg` (`512x512`), `sidewalk_terrazzo_normal.png` (`512x512`), `curb_concrete_albedo.jpg` (`512x512` weathered black-white painted concrete curb).
  - 3-Layer Terrain & Cliffs: `grass_tropical_albedo.jpg` (`1024x1024` desaturated tropical olive), `dirt_laterite_albedo.jpg` (`512x512` VN red laterite + crushed gravel), `rock_cliff_albedo.jpg` (`1024x1024` natural highland granite/laterite cut face), `rock_cliff_normal.png` (`512x512`), `terrain_detail_normal.png` (`512x512`).
- **Under-Bus Contact AO (`res://assets/textures/vehicles/`):**
  - `res://assets/textures/vehicles/bus_contact_ao.png` (`256x512` lossless RGBA8 soft oval AO footprint).

### 9.2 Frozen Forward Mobile Shaders (`res://shaders/`)
- `res://shaders/vn_tropical_sky.gdshader` (`shader_type sky`): 2K equirectangular cloud panorama, slow cloud yaw drift, crisp sun/moon disc, smooth horizon haze tint, mobile-safe (`+0` extra DC).
- `res://shaders/vn_road_asphalt.gdshader` (`shader_type spatial`): dual-scale anti-tiling macro/micro blend, tire-track wear, Normal Map, dynamic wetness & reflective puddle mask (`wetness` in `[0.0..1.0]`, `quality_tier` `0=low, 1=medium, 2=high`).
- `res://shaders/vn_terrain_splat.gdshader` (`shader_type spatial`): GPU 3-layer vertex-color splatting (`R` = red laterite/gravel verge, `G` = desaturated tropical olive grass, `B` = granite/laterite rock cliff) with distance anti-tiling and Normal Maps.

### 9.3 Frozen Runtime APIs & 4-Zone Curb/Sidewalk Geometry (`v0.1.7`)
- **`EnvironmentLighting` (`world/EnvironmentLighting.gd`):**
  - `apply_graphics_quality(quality: String) -> void` (`"low" | "medium" | "high"`)
  - `get_graphics_quality() -> String`
  - `request_reflection_probe_update(focus_pos: Vector3) -> void` (owns a single `ReflectionProbe` with `enable_shadows = false`, `cull_mask = VISUAL_LAYER_WORLD`, `update_mode = UPDATE_ONCE`)
  - `get_reflection_probe() -> ReflectionProbe`
  - `is_wet_weather_active() -> bool`
- **`RoadBuilder` & `WorldStreamer` (`world/RoadBuilder.gd`, `world/WorldStreamer.gd`):**
  - `set_graphics_quality(quality: String) -> void`
  - `get_wetness() -> float`
  - **4-Zone Edge Geometry (`LAYER_ROAD_TERRAIN`, 13cm 45-deg beveled mountable curbs — zero wheel snag):**
    - `yard`: weathered concrete apron + `13cm` beveled black-white curb + `2.4m` Terrazzo sidewalk clear of lamps (`+-13.8m`) and terminal pillars.
    - `highway`: anti-tiled asphalt + weathered textured Jersey median with reflective base stripe + `13cm` beveled black-white outer curb & shoulder verge.
    - `bumps`: provincial asphalt + packed red-laterite/gravel shoulder blending smoothly into tropical olive grass.
    - `mountain`: asphalt + uphill concrete drainage gutter/curb on rock-cut side + red-laterite shoulder + 3-layer slope-blended granite/laterite rock cliff.
- **`BusController` (`gameplay/BusController.gd`):**
  - Mounts child `ContactShadowAO` (`MeshInstance3D` on `VISUAL_LAYER_WORLD`, `cast_shadow = OFF`, `Y = +0.028m` ground-hugging plane under chassis) + tunes exterior `livery_body` clearcoat/roughness & glazing reflection response.
- **`SettingsModal` (`ui/SettingsModal.gd`):**
  - Preserves `TAB_DRIVING = 0` and `TAB_MODULAR = 1`; adds `TAB_GRAPHICS = 2` (`"DO HOA & MOI TRUONG"`) with compact zero-scroll controls for `Do hoa (Thap / Vua / Cao)`, `Mat duong (Kho / Uot Sau Mua)`, and `Thoi diem (Ngay / Chieu / Dem)`.

---

## 10. Frozen `v0.1.10` iOS Boot Splash, `#125817` Deadlock-Elimination, Rendering Driver & Material-Attribute Safety Contract
- **Engine Boot, Worker Pool & Driver Configuration (`project.godot`):**
  - `application/config/version = "0.1.10"`
  - `application/run/main_scene = "res://scenes/BootSplash.tscn"` (`res://scenes/Main.tscn` remains the full 3D driving sandbox scene handed over by `BootSplash.tscn` and directly loadable by headless/visual QA suites).
  - `threading/worker_pool/max_threads = 32` (prevents 6-core iOS `WorkerThreadPool` exhaustion in exported `template_release` builds where `SceneShaderForwardMobile::singleton_mutex` can deadlock against queued `PipelineCompilation` tasks during cold-cache shader compilation, `godotengine/godot#125817`).
  - `rendering/rendering_device/driver.ios = "vulkan"` (runs Forward Mobile over statically linked `MoltenVK` + `RenderingDeviceDriverVulkan` on `GDTMetalLayer`, bypassing Godot `4.7.2` native `drivers/metal/` regressions `#124186`, `#115893`, and `#119436`).
  - `rendering/anti_aliasing/quality/msaa_3d = 0` (`MSAA_DISABLED` on engine boot swapchain; `EnvironmentLighting` keeps `Viewport.MSAA_DISABLED` when `OS.get_name() == "iOS"` and enables `Viewport.MSAA_2X` on non-iOS `medium`/`high`).
- **Version-Stamped Shader Cache Currency (`core/ProfileState.gd`):**
  - `ensure_shader_cache_version_currency(target_version: String = "", cache_dir_override: String = "", stamp_file_override: String = "") -> bool` runs automatically in `ProfileState._ready()` (before 3D shaders load), checking `user://shader_cache_version.txt` against `application/config/version` and recursively purging stale compiled files inside `user://shader_cache` on every app version upgrade (`SideStore` / `APK` / `App Store` / `Google Play`).
- **4-Phase Zero-Miss Shader Pre-Warmer & Threaded 3D Boot Loader (`scenes/BootSplash.tscn`, `scenes/BootSplash.gd`):**
  - Pure 2D `Control` (`0` 3D nodes, `0` `SubViewport`s, `0` emojis at all times) that presents Frame 1 immediately (`< 50 ms`) to dismiss the native Godot boot splash screen and yield to the iOS `CADisplayLink` run loop (`#105921`).
  - **Phase A (Single-Surface Sequential Shader Pre-Warmer, `6% -> 52%`):** Compiles & validates all `40` `SceneForwardMobileShaderRD` shader permutations (`2` custom spatial `.gdshader`s + `38` `StandardMaterial3D` `MaterialKey` permutations covering all raw GLB, calibrated PBR, Dual-UV AO, clearcoat, glass, and world materials) **one shader per 2-frame cycle** (`Frame A`: `BaseMaterial3D::flush_changes()`; `Frame B`: 1-triangle `SurfaceTool` `ArrayMesh` commit triggering `mesh_generate_pipelines` with `0` competing pipeline tasks), writing compiled entries to `user://shader_cache` and retaining `_warm_materials` in RAM until after `Main._ready()` so `Main.tscn` incurs `0` cold shader compilations at transition time.
  - **Phase B (Sequential Threaded 3D Asset Queue, `54% -> 94%`):** Streams all coach/cabin/modular `.glb`s, world prop `.glb`s, PBR textures, and `res://scenes/Main.tscn` **one-by-one** via `ResourceLoader.load_threaded_request` across yielded frames (where `using_server_thread == false` drains `wait_for_pipeline` per mesh without flooding `WorkerThreadPool`), retaining loaded references in `_preloaded_resources`.
  - **Phase C (Warm In-Memory `Main.tscn` Handover & `BUG-V019-P2-01` Guard, `97% -> 100%`):** Instantiates `Main.tscn` (displaying visible on-screen diagnostic text on failure instead of freezing), attaches `main_node` to `parent_node` while `_warm_materials` and `_preloaded_resources` remain warm in RAM, sets `tree.current_scene = main_node` strictly guarded by `if tree != null and parent_node == tree.root:`, then clears all temporary preload arrays and frees `BootSplash` with `0` orphan nodes.
  - **Public Inspection APIs:** `get_boot_stage() -> int`, `get_load_progress() -> float`, `get_warmed_shader_count() -> int`, `get_preloaded_asset_count() -> int`.
- **Square-Only Mobile VRAM `.etc2.ctex` Invariant (`assets/models/buses/**`, `assets/textures/**`):**
  - All VRAM-compressed (`compress/mode=2`, `.etc2.ctex`) textures in the mobile package are strictly square power-of-two (`512x512`, `1024x1024`, `2048x2048`); non-square cockpit typography/LED/palette/mirror textures (`64x16` `mobihome_vn_led_palette.png`, `256x128` `cabin_rearview_reflection.jpg`, `512x128` `led_route_dalat.png`, `512x256` `cockpit_switches.png`, `1024x512` `mobihome_dash_gauges.png`) use lossless `compress/mode=0` (`.ctex`) to preserve razor-sharp cockpit legends and avoid non-square sub-4x4 (`2x1`) ETC2 mip levels on mobile GPUs.
- **Mesh Vertex-Format vs `StandardMaterial3D` Attribute Parity (`gameplay/BusController.gd`):**
  - After calibrating exterior, cockpit Dual-UV, modular socket, and dash-trim materials, `BusController` sanitizes every `MeshInstance3D` surface so no surface ever enables `vertex_color_use_as_albedo` without `Mesh.ARRAY_FORMAT_COLOR`, `ao_on_uv2` without `Mesh.ARRAY_FORMAT_TEX_UV2`, or `normal_enabled` / `clearcoat_enabled` without `Mesh.ARRAY_FORMAT_TANGENT`.

---

## 11. Frozen `v0.1.11` Mobile Loading Speed, Pre-Baked 16-Subchunk Route Streaming, VRAM Budget & Zero-Hitch Frame-Pacing Contract
- **Version & Mobile Rendering Budgets (`project.godot`, `export_presets.cfg`, `core/GameConstants.gd`):**
  - `application/config/version = "0.1.11"` (iOS `short_version = "0.1.11"`, `version = "8"`; Android `version/name = "0.1.11"`, `version/code = 8`).
  - `rendering/reflections/reflection_atlas/reflection_size = 128` and `reflection_count = 4` (replaces Godot's 64-cubemap `250.4 MB` default atlas with a `< 2 MB` mobile atlas).
  - `rendering/lights_and_shadows/positional_shadow/atlas_size = 0` and `atlas_size.mobile = 0` (all positional `SpotLight3D` / `OmniLight3D` use `shadow_enabled = false`), plus `directional_shadow/size.mobile = 1024`.
  - Live Vulkan `1280x720` VRAM ceiling: `<= 210.0 MB` (`MAX_VRAM_720P_MB`, desktop RGBA8 / `< 140 MB` mobile ASTC/ETC2); `COCKPIT_1P` (Mirrors ON, High) rendered primitives ceiling: `<= 280,000` (`MAX_PRIMITIVES_1P_MOBILE`).
- **Warm-vs-Cold Shader Cache Fast-Path & 6-Lane Concurrent `BootSplash` (`core/ProfileState.gd`, `scenes/BootSplash.gd`, `scenes/BootSplash.tscn`):**
  - `ProfileState.was_shader_cache_cold_on_boot() -> bool` & `count_persisted_shader_cache_files(cache_dir_override: String = "") -> int` detect at startup whether `user://shader_cache` was freshly purged or lacks persisted `.cache` files (`< 32`).
  - `ProfileState.get_platform_default_graphics_quality() -> String` returns `"medium"` on mobile (`OS.has_feature("mobile")`) and `"high"` on desktop QA hosts.
  - `BootSplash` stays strictly pure-2D (`0 Node3D`, `0 SubViewport`, `0` emojis), processes all `>= 38` shaders (`batch_size = 20` on Warm Cache in `<= 6` frames; safe `batch_size = 4` on Cold Cache against `32`-thread `WorkerThreadPool` + pure-resource `MultiMesh` pipeline warmup), and streams `Main.tscn` (index `0`) concurrently alongside active bus/module/prop/world/audio/baked-route resources via a **6-lane concurrent `ResourceLoader.load_threaded_request` pipeline** (`get_preloaded_asset_count() >= 18`).
- **Pre-Baked Indexed Binary Route Cache & 16-Subchunk Spatial Culling (`world/RoadBuilder.gd`, `world/WorldStreamer.gd`, `tools/pipeline/bake_route_cache.gd`):**
  - `tools/pipeline/bake_route_cache.gd` pre-bakes `rt00_test_corridor` into `res://assets/routes_baked/rt00_test_corridor.scn` (indexed `ArrayMesh` surfaces via `SurfaceTool.index()` before `generate_normals()`/`generate_tangents()`, exact 1:1 `ConcavePolygonShape3D` collision faces, and CPU-authoritative `bsvn_mm_buffer` `PackedFloat32Array` + `bsvn_mm_aabb` `AABB` metadata on every `MultiMeshInstance3D` so headless `RenderingServerDummy` bakes restore 100% of world prop transforms on Live Vulkan/Metal). `RoadBuilder.build_route()` mounts the pre-baked `.scn` cache in `<= 250 ms` when available and falls back seamlessly to procedural generation for unbaked routes.
  - Visual geometry (`RoadSurface_*`, `RoadMarkings_*`, curbs/sidewalks/gutters, `TerrainSkirt_*`, `GuardrailWBeam_*`, `GuardrailDelineators_*`, and chunk-local `MultiMeshInstance3D` props) is partitioned across **`16` spatial sub-chunks (`4` per zone)** while preserving `RoadSurface_yard`, `RoadSurface_highway`, and `Zone_<zone>` edge-mesh discovery, paired with hardware `visibility_range_end` (`180m-320m` props/guardrails/markings/curbs, `520m` road/terrain sub-chunks, `0m` infinite `TropicalValleyHorizon`) and `O(1)` local-cursor `get_nearest_route_progress()`.
- **Mirror Shadow Isolation, Cabin Visibility Gating, Zero-Allocation Physics/HUD (`world/EnvironmentLighting.gd`, `gameplay/*`, `ui/DrivingHUD.gd`):**
  - `SunMoonLight` sets `layers = VISUAL_LAYER_MIRROR_SURFACE` (`4`, included in `MainCamera.cull_mask = 7` and excluded from `MirrorCam_L/R.cull_mask = 1`, eliminating double directional shadow cascade passes in mirrors); `MirrorViewport_L/R` set `positional_shadow_atlas_size = 0`, `MirrorCam.far = 210.0`, and stagger initial warmup `1` mirror per frame.
  - `EnvironmentLighting` loads only the single active `sky_vn_*.jpg` texture on demand and applies Adaptive Mobile Retina `Viewport.scaling_3d_scale` (`compute_target_3d_scale(quality, is_mobile)` -> `0.55 / 0.68 / 0.80` on mobile; `0.75 / 1.0 / 1.0` on desktop `<= 1600px`).
  - `BusController` performs single-pass `BusVisual` calibration, disables `cast_shadow` on all interior `VISUAL_LAYER_COCKPIT` & `_ModCabin` meshes, keeps `_ModCabin` on `VISUAL_LAYER_WORLD` (`1`) while toggling `_ModCabin.visible = (camera_mode != CameraMode.COCKPIT_1P)`, replaces the 8 child `StaticBody3D` cockpit button colliders with zero-node 3D Ray-OBB intersection in `try_interact_cockpit_screen_pos()`, reuses a single `PhysicsRayQueryParameters3D` in `VehiclePhysics`, eliminates per-frame `Dictionary`/array allocations between `BusController` and `CockpitAnimator`, and splits `DrivingHUD` into dirty-checked Static Backdrop and Dynamic Telemetry CanvasItems.

---

## 12. Frozen `v0.1.12` Primary Flagship Coach (`vn_bluesky_45`), Realistic Bus Specs & Full Heavy-Coach Physics Contract

### 12.1 Official Primary Bus Asset (`vn_bluesky_45` — BlueSky 45 Touring)
- **Production Paths (Staging Excluded From Mobile Exports):**
  - GLB: `res://assets/models/buses/vn_bluesky_45.glb` (`<= 49,800` tris, `16` materials, `CULL_BACK` 16/16, `9/9` square PoT textures, `100%` TANGENT, `0` COLOR_*, Godot Y-up, forward `-Z`, tire bottom `Y = 0.0`).
  - 2K BUSSID Livery: `res://assets/textures/liveries/vn_bluesky_45_default.png` & `res://assets/textures/liveries/vn_bluesky_45_template.png` (`2048x2048` square).
  - Contact Shadow AO: `res://assets/textures/vehicles/bus_contact_ao.png` (`512x512` square RGBA8).
  - Staging Archive: `assets/models/buses/staging/` preserved with `.gdignore` + excluded in `export_presets.cfg` (`assets/models/buses/staging/*`).
- **Locked Coordinates & Pivots (Godot local space, `-Z` forward, `+X` right, `+Y` up):**
  - Envelope: `12.18m` L (`Z: -6.04..+6.14`), `2.50m` W (`X: -1.25..+1.25`), `3.56m` H (`Y: 0.0..3.56`), wheelbase `6.20m`.
  - 4 Independent Wheels (`R = 0.51m`): `Wheel_FL (-1.06, 0.51, -3.35)`, `Wheel_FR (1.06, 0.51, -3.35)`, `Wheel_RL (-1.00, 0.51, 2.85)` (dual), `Wheel_RR (1.00, 0.51, 2.85)` (dual).
  - 1P Driver Camera Anchor: `Anchor_CockpitEye` at `(-0.64, 2.14, -4.18)` with GLB extras/meta `fov_deg = 52.0`, `pitch_deg = -14.0`, `yaw_deg = -2.0` (read dynamically by `CameraRig`).
  - Rearward Swing-Plug Front Door: `Door_Front` at `(1.21, 1.50, -4.64)` + `Door_Front_Arm` at `(1.06, 0.72, -4.74)` (meta `open_angle_deg = -118.0`, arm attaches at `(1.185, 0.90, -5.19)`; pantograph motion swings `Door_Front_Arm` by `-118 deg` around `+Y` while translating `Door_Front` along exact arm-tip arc `(dx = +0.214m, dz = +0.772m)` parallel to B-pillar).
  - 6 Upward-Lift Luggage Doors: `LuggageDoor_L1..L3` (`X = -1.215, Y = 1.34`, open `-62 deg` around `+Z`) & `LuggageDoor_R1..R3` (`X = +1.215, Y = 1.34`, open `+62 deg` around `+Z`), reading `open_angle_deg` meta (`62.0`) with `0.08s` bay stagger.
  - Cockpit & Exterior Animated Parts: `SteeringWheel` at `(-0.64, 1.62, -4.84)` tilted `47 deg` (`axis = Vector3(0, sin(47), cos(47))`, `+-540 deg`), `Needle_Speed` & `Needle_RPM` tilted `43 deg` (`axis = Vector3(0, sin(43), cos(43))`, `0..140 km/h` & `0..3000 RPM` over `270 deg` dial), `Dash_LCD_Surface` (`224x240` `DashLCDViewport` on surface 0 `mat_lens_clear`), `GearLever`, `ParkingBrakeLever`, `Pedal_Gas`, `Pedal_Brake`, `Stalk_Left`, `Stalk_Right`, 8 `Btn_*` switches (3D Ray-OBB click), `Wiper_L/R`, 11 `Light_*` (`Light_Head_L/R`, `Light_Brake_L/R`, `Light_Brake_High`, `Light_Turn_FL/FR/RL/RR`, `Light_Reverse_L/R`), `MirrorSurface_L/R` (material `mat_mirror_glass`, UV `[0..1]`, horizontally mirrored for rear-view `SubViewport`).
  - 10 Standardized Attachment Sockets: `Socket_Emblem_Front` (`Emblem_Default_Front`), `Socket_Emblem_Rear` (`Emblem_Default_Rear`), `Socket_CabinInterior`, `Socket_Grille`, `Socket_SunVisor`, `Socket_LedBoard`, `Socket_PlateFront`, `Socket_PlateRear`, `Socket_Mirrors`, `Socket_RoofAC`.
- **Mandatory MultiMeshInstance3D Cabin Optimization:**
  - At bus boot, `BusController` extracts and caches all `45` passenger seat transforms (`40` from `Seat_L01..R10` + `5` from `Seat_RearBench_5`, exposed via `get_passenger_seat_anchors() -> Array[Transform3D]`), then converts the `40` instanced seats (`Proto_Seat_Bluesky`, `3` surfaces) and `14` curtains (`Proto_Curtain_L` x7 + `Proto_Curtain_R` x7) under `Socket_CabinInterior` into `3` `MultiMeshInstance3D` nodes (`CabinSeatsMultiMesh`, `CabinCurtainsLMultiMesh`, `CabinCurtainsRMultiMesh`), cutting `134` draw calls down to **`5`** (`cast_shadow = OFF`, `layers = VISUAL_LAYER_WORLD`).
- **Livery-Preserving PBR Contract (`apply_custom_livery(path)`):**
  - Strictly replaces ONLY `albedo_texture` on `livery_body` while preserving `ao_texture` (`vn_bluesky_45_body_ao`), `normal_texture` (`vn_bluesky_45_seams_normal`), `clearcoat`, `metallic`, and `roughness`. Pre-decode PNG magic + IHDR `<= 2048x2048` validation enforced for `user://liveries/` files; `.pck`-safe `ResourceLoader.load` for `res://` skins.

### 12.2 Realistic Bus Specification & Dynamic Load Schema (`data/buses.json`)
Every entry in `data/buses.json` defines structured real-world specs consumed by `VehiclePhysics`, `BusController`, `SettingsModal`, and `TelemetryOverlay`:
- `vn_bluesky_45` (`BlueSky 45 Touring (BS-120S)`):
  - **Engine:** `BS-D950 9.5L I6 Turbo Intercooler`, `375 HP` (`276 kW`) @ `1,900 RPM`, `1,800 Nm` @ `1,000-1,400 RPM`, 9-point `torque_curve`, idle `620 RPM`, redline `2,250 RPM`, turbo max boost `2.1 bar` with spool lag.
  - **Drivetrain:** `RWD` (rear dual-wheel drive only), 6-speed `BS-6MT 6-Cap` ratios `[6.39, 3.97, 2.40, 1.48, 1.00, 0.73]`, reverse `6.13`, final drive `3.909`, governed top speed `110 km/h`.
  - **Dynamic Mass & CoG:** Curb `12,800 kg` (38% F / 62% R), GVW cap `17,200 kg`, live load = `curb + passengers * 65 kg (0..45) + luggage_kg (0..900) + fuel_L * 0.84 (0..380 L)`, updating `RigidBody3D.mass`, `center_of_mass`, and inertia dynamically.
  - **Pneumatic Air Suspension (ECAS 6 Bellows):** 2 front + 4 rear progressive polytropic air springs, asymmetric bump/rebound damping, front/rear Anti-Roll Bars, auto-leveling ride height compensation, and Kneeling `-0.06m` at stops (`< 5 km/h`).
  - **Steering, Tires & Braking:** Front-only Ackermann geometry (`45 deg` max inner lock, `11.5m` turning radius, speed-sensitive assist, caster self-centering), Pacejka-lite/Brush longitudinal+lateral friction circle with wet-road grip reduction (`WorldStreamer.get_wetness()`), `ABS` + `ASR/TCS` + `Hill-Start Assist`, dual-circuit `10.0 bar` air brakes with thermal fade (`> 320 C`), `3.5 bar` spring-brake emergency lock, and `3`-level rear-axle Retarder (`0..2,800 Nm`, zero brake heat).

### 12.3 Frozen Public APIs Across `gameplay/*`, `ui/*`, `world/AudioManager.gd`
- **`VehiclePhysics` (`gameplay/VehiclePhysics.gd`):** `configure_from_bus_data(bus_data: Dictionary)`, `set_control_inputs(throttle, brake, steer)`, `set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float)`, `set_driver_assists(abs_on: bool, tcs_on: bool, hill_assist_on: bool)`, `set_kneeling(enabled: bool)`, `set_gearbox_mode(mode: int)`, `set_auto_gear(gear: int)`, `shift_manual_gear(delta: int)`, `set_retarder_level(level: int)`, `set_parking_brake(enabled: bool)`, `set_wetness(wetness: float)`, `consume_air(bar_amount: float)`, `get_telemetry_snapshot() -> Dictionary`, `get_wheel_states() -> Array`, `get_specs_summary() -> Dictionary`, `rescue_upright(safe_xf: Transform3D)`.
- **`BusController` (`gameplay/BusController.gd`):** `initialize_bus(bus_id: String)`, `get_physics() -> VehiclePhysics`, `get_camera_rig() -> CameraRig`, `get_cockpit_animator() -> CockpitAnimator`, `apply_custom_livery(livery_path: String) -> bool`, `get_passenger_seat_anchors() -> Array[Transform3D]`, `get_cabin_multimesh_stats() -> Dictionary`, `get_socket_node(socket_name: String) -> Node3D`, `get_all_socket_names() -> PackedStringArray`, `toggle_front_door()`, `cycle_luggage_doors()`, `set_luggage_doors_mode(mode: int)`, `toggle_single_luggage_door(idx: int)`, `toggle_kneeling()`, `set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float)`, `try_interact_cockpit_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool`, `try_interact_exterior_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool`, `count_material_attribute_mismatches() -> int`, `get_specs_summary() -> Dictionary`.
- **`CameraRig` (`gameplay/CameraRig.gd`):** `set_camera_mode(mode: int)`, `cycle_camera_mode()`, `get_camera_mode() -> int`, `get_active_camera() -> Camera3D`, `get_cockpit_eye_local() -> Vector3`, `get_cockpit_fov() -> float`, `set_quick_look(dir: int)` (`-1=LEFT, 0=CENTER, +1=RIGHT`), `apply_look_drag(delta_px: Vector2)`, `set_mirrors_enabled(enabled: bool)`, `set_right_pip_enabled(enabled: bool)`, `get_right_mirror_texture() -> Texture2D`, `is_right_mirror_rendering() -> bool`.
- **`SettingsModal` (`ui/SettingsModal.gd`):** 3 tabs (`TAB_DRIVING = 0`, `TAB_SPECS_LOAD = 1`, `TAB_GRAPHICS = 2`), zero-scroll on `1280x720` & `1560x720`.
- **`DrivingHUD` (`ui/DrivingHUD.gd`):** Batched mobile HUD (`<= 18` DC), Safe Area `19.5:9` mobile-guarded, `DEVICE_ID_EMULATION` suppressed, optional Right PiP Mirror overlay, Door/Luggage/Kneel/Quick-Look controls.
- **`AudioManager` (`world/AudioManager.gd`):** Leak-free synthesized diesel RPM/load + turbo + air-brake + retarder + door/luggage + suspension + VN air-horn audio (`0` ObjectDB/Resource leaks on Dummy & WASAPI).

---

## 13. Frozen `v0.1.13` Truckers of Europe 3 Graphics, AgX Lighting, PBR Materials, Bus `ReflectionProbe` & Mirror Environment Contract

### 13.1 Renderer, Drivers & Mobile Performance Locks (`project.godot`, `export_presets.cfg`, `tools/ci/static_audit.py`)
- **Version & Build Bump:** `application/config/version = "0.1.13"`, iOS `short_version = "0.1.13"` / `version = "10"`, Android `version/name = "0.1.13"` / `version/code = 10` (triggers `ProfileState.ensure_shader_cache_version_currency()` purge on SideStore/APK OTA upgrade).
- **Forward Mobile Drivers & AA (Founder-Authorized `v0.1.13` Update):**
  - `renderer/rendering_method = "mobile"`, `renderer/rendering_method.mobile = "mobile"`.
  - `rendering_device/driver.ios = "metal"`, `rendering_device/driver.android = "vulkan"`.
  - `anti_aliasing/quality/msaa_3d = 1` (`Viewport.MSAA_2X` active on `medium` & `high`, `MSAA_DISABLED` on `low`; Godot `4.7.2` enum `0=Disabled, 1=2x, 2=4x, 3=8x`).
  - Heavy mobile post-FX strictly disabled everywhere: `ssao_enabled = false`, `ssil_enabled = false`, `sdfgi_enabled = false`, `volumetric_fog_enabled = false`.
- **Reflection Atlas Budget:** `reflections/reflection_atlas/reflection_size = 256`, `reflection_count = 4` (`~3 MB` VRAM, sharp automotive clearcoat reflections). Keep `positional_shadow/atlas_size = 0`, `directional_shadow/size.mobile = 1024`, `worker_pool/max_threads = 32`.

### 13.2 AgX Lighting, Sky, Fog, Glow & Cabin Shadows (`world/EnvironmentLighting.gd`, `shaders/vn_tropical_sky.gdshader`)
- **Sky:** Retains 2K equirectangular panoramas (`sky_vn_{day,sunset,night}.jpg`) via `shaders/vn_tropical_sky.gdshader` calibrated for `AgX` vibrancy (clean sunlit clouds, zero grey wash, direct HDRI 2K drop-in ready via `set_custom_hdri_panorama(tex)`).
- **Tonemap & Adjustments (Day / Sunset / Night + Wet):**
  - `tonemap_mode = Environment.TONE_MAPPER_AGX`, `tonemap_white = 6.0`.
  - `adjustment_enabled = true`, `adjustment_contrast = 1.08`, `adjustment_saturation = 1.08` (gentle wet desaturation `1.02` when wet).
- **Ambient Light (ToE3 Cabin Contrast + `ADR-0004` `< 5%` Crushed Guard):**
  - `ambient_light_source = Environment.AMBIENT_SOURCE_SKY`, `ambient_light_sky_contribution = 1.0`.
  - Day `ambient_light_energy` in `[0.38..0.44]` (`~0.42` dry), Sunset `~0.40`, Night `~0.35`.
- **Fog & Glow:**
  - Exponential distance fog enabled with `fog_aerial_perspective = 0.70` (Day/Sunset) / `0.55` (Night) seamlessly blended into horizon sky tint.
  - `glow_enabled = (_graphics_quality != "low")` (active on BOTH mobile-default `medium` and `high`): `glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN`, `glow_intensity = 0.35`, `glow_bloom = 0.05`, `glow_hdr_threshold = 1.0`.
- **DirectionalLight3D (`SunMoonLight`):**
  - Day raking angle `-40 deg` pitch / `-34 deg` yaw (`35-45 deg` band casting crisp A-pillar + `SteeringWheel` shadows across dashboard), `light_energy = 1.60`, warm sun `#FFF4E2`.
  - `PSSM 2 Splits` (`SHADOW_PARALLEL_2_SPLITS`), `directional_shadow_max_distance = 70.0`, `directional_shadow_blend_splits = true`, `shadow_bias = 0.05`, `shadow_normal_bias = 1.5` (clean zero-acne cockpit shadows), `layers = VISUAL_LAYER_MIRROR_SURFACE` (excludes directional shadow pass from mirrors).
- **Frozen New `EnvironmentLighting` APIs:**
  - `get_mirror_environment() -> Environment` — returns a lightweight stripped `Environment` sharing `_sky` + `AgX` tonemap + ambient light with `glow_enabled = false`, `fog_enabled = false`, `adjustment_enabled = false`, `ssao/ssil/sdfgi/volumetric_fog = false`.
  - `register_bus_reflection_probe(probe: ReflectionProbe) -> void` — binds `BusController`'s child `BusReflectionProbe` as the sole active `ReflectionProbe` (zero duplicate world probe; controls visibility & Day/Sunset/Night intensity while locking `UPDATE_ONCE` permanently per `BUG-V017-001`).

### 13.3 Bus PBR Materials, SteeringWheel Shadows, Bus Child `ReflectionProbe`, `ContactShadowAO` & Mirror `SubViewport` (`gameplay/*`, `shaders/*`)
- **Bus Paint (`livery_body`, `BusController.gd`):** Strictly preserves `albedo_texture` (across all `apply_custom_livery()` swaps), `ao_texture`, `normal_texture`, `cull_mode = CULL_BACK`; sets `metallic = 0.18`, `roughness = 0.22`, `metallic_specular = 0.50`, `clearcoat_enabled = true`, `clearcoat = 1.0`, `clearcoat_roughness = 0.06`.
- **Glazing (`mat_glass_windshield`, `mat_glass_tinted`):** `TRANSPARENCY_ALPHA`, dark emerald-blue tint (`alpha = 0.22` windshield, `alpha = 0.35` side/rear tinted glass), `roughness = 0.04`, `metallic_specular = 0.85`, `clearcoat_enabled = true`, `clearcoat = 0.80`, `clearcoat_roughness = 0.04`.
- **Cockpit Interior & Emissive LCD (`BusController.gd`, `CockpitAnimator.gd`):**
  - `SteeringWheel` sets `cast_shadow = SHADOW_CASTING_SETTING_ON` (casts real sun shadows onto dashboard alongside `Body_Chassis` A-pillars).
  - `mat_dash_vinyl`: `normal_enabled = true` (uses embedded `bluesky_vinyl_normal.png`), `normal_scale = 0.42`, `roughness = 0.72`, `metallic = 0.0`, calibrated satin charcoal albedo (`ADR-0004` `crushed < 5%`).
  - `mat_trim_black`: shared seamless procedural `NoiseTexture2D` normal map (`as_normal_map = true`), `normal_scale = 0.38`, `roughness = 0.70`, `metallic = 0.0`, calibrated satin charcoal albedo.
  - Metal/chrome trims (`mat_rim_alloy`, `mat_exhaust_chrome`) retain `metallic >= 0.85`, `roughness = 0.13-0.25`.
  - `Dash_LCD_Surface`: switches to `SHADING_MODE_PER_PIXEL` with `emission_enabled = true`, `emission_texture = _lcd_viewport.get_texture()`, `emission_energy_multiplier = 1.32` (natural soft cabin glow under `Glow HDR Threshold = 1.0`).
- **Bus Child `ReflectionProbe` & `ContactShadowAO` (`BusController.gd`):**
  - `BusReflectionProbe` mounted as child of `VehiclePhysics` (`size = (16, 9.2, 22)`, `position = (0, 1.85, 0)`, `origin_offset = (0, 4.5, 0)` unclamped above roof to avoid self-capturing dark bus interior, `update_mode = UPDATE_ONCE`, `enable_shadows = false`, `ambient_mode = AMBIENT_DISABLED`, `cull_mask = VISUAL_LAYER_WORLD`), exposed via `BusController.get_reflection_probe() -> ReflectionProbe`.
  - `ContactShadowAO` sits at `Y = +0.03m` (`3.05 x 12.75m`, `SHADING_MODE_UNSHADED`, `TRANSPARENCY_ALPHA`, `DEPTH_DRAW_DISABLED`, `cast_shadow = OFF`, soft grounded umbra).
- **Road, Concrete Yard & Terrain Anti-Tiling Shaders (`shaders/vn_road_asphalt.gdshader`, `shaders/vn_terrain_splat.gdshader`, `world/RoadBuilder.gd`):**
  - Multi-scale macro detail anti-tiling active on BOTH `medium` (`quality_tier >= 1`) and `high` (`2`) across concrete yard slabs, highway asphalt, grass, dirt, and highland rock (`normal_strength = 0.50-0.55`, dry `roughness = 0.75-0.88`, preserving dynamic wet-puddle reflections at `+0` DC / `+0` VRAM).
- **Mirror `SubViewport` Optimization (`gameplay/CameraRig.gd`):**
  - `CameraRig.set_mirror_environment(env: Environment)` binds `EnvironmentLighting.get_mirror_environment()` to both `MirrorCam_L` & `MirrorCam_R` (zero Glow/Fog/Adjustments pass inside mirrors).
  - Adaptive mirror resolution (`CameraRig.get_mirror_viewport_size() -> Vector2i`): `192x384` on mobile `low`/`medium`, `256x384` on `high`/desktop; retains `positional_shadow_atlas_size = 0`, `msaa_3d = MSAA_DISABLED`, alternating 30 FPS `UPDATE_ONCE`, and Smart Right Mirror pause.
- **`BootSplash` Shader Pre-Warmer Parity (`scenes/BootSplash.gd`, `scenes/BootSplash.tscn`):**
  - Subtitle `"Xe Khach 45 Cho - v0.1.13"` and `_build_shader_catalog()` covers 100% of `v0.1.13` material permutations (`0` cold shader misses on iOS Metal / Android Vulkan).

---

## 14. Frozen `v0.1.14` Neutral Daytime Interior/Shadow Lighting, Clear Neutral Windshield & Configurable Mobile Anti-Aliasing Contract

### 14.1 Version Bump & Persistent Anti-Aliasing Profile Contract (`project.godot`, `export_presets.cfg`, `core/ProfileState.gd`)
- **Version & Build Bump:** `application/config/version = "0.1.14"`, iOS `short_version = "0.1.14"` / `version = "11"`, Android `version/name = "0.1.14"` / `version/code = 11` / `export_path = "dist/BusSimulatorVietNam-0.1.14-arm64.apk"` (triggers `ProfileState.ensure_shader_cache_version_currency()` OTA shader-cache purge; preserves all `7/7` empty signing placeholders).
- **Boot Renderer & AA Defaults:** Retain `renderer/rendering_method = "mobile"`, `driver.ios = "metal"`, `driver.android = "vulkan"`, `anti_aliasing/quality/msaa_3d = 1` (`Viewport.MSAA_2X`), `reflection_size = 256`, `reflection_count = 4`, `positional_shadow = 0`, `worker_pool/max_threads = 32`.
- **Frozen `ProfileState` Anti-Aliasing Constants, Fields & Static Helpers (`core/ProfileState.gd`):**
  - Canonical AA mode IDs:
    - `AA_MODE_OFF = "off"` (`MSAA_DISABLED` + `SCREEN_SPACE_AA_DISABLED`)
    - `AA_MODE_FXAA = "fxaa"` (`MSAA_DISABLED` + `SCREEN_SPACE_AA_FXAA`)
    - `AA_MODE_MSAA_2X = "msaa_2x"` (`MSAA_2X` + `SCREEN_SPACE_AA_DISABLED`)
    - `AA_MODE_MSAA_2X_FXAA = "msaa_2x_fxaa"` (`MSAA_2X` + `SCREEN_SPACE_AA_FXAA`)
  - Static helpers:
    - `ProfileState.get_recommended_aa_for_quality(quality: String) -> String` (`"low" -> "off"`, `"medium" -> "msaa_2x"`, `"high" -> "msaa_2x_fxaa"`).
    - `ProfileState.get_platform_default_anti_aliasing_mode() -> String` (returns `get_recommended_aa_for_quality(get_platform_default_graphics_quality())`: `"msaa_2x"` on mobile iOS/Android, `"msaa_2x_fxaa"` on desktop).
    - `ProfileState.sanitize_anti_aliasing_mode(mode: String, fallback_quality: String = "") -> String` (validates against the 4 canonical IDs; missing/invalid legacy save keys fall back cleanly to `get_recommended_aa_for_quality(fallback_quality)`).
  - Persistent field: `ProfileState.anti_aliasing_mode: String` saved in `to_dictionary()`, restored in `apply_from_dictionary()` (with backward-compatible migration for legacy saves lacking `"anti_aliasing_mode"`), and reset in `reset_to_defaults()`.

### 14.2 Neutral Daytime Interior & Shadow Calibration (`shaders/vn_tropical_sky.gdshader`, `world/EnvironmentLighting.gd`)
- **Physical Ground-Bounce Radiance Separation (`shaders/vn_tropical_sky.gdshader`):**
  - Add `uniform vec3 cubemap_ground_color : source_color = vec3(0.40, 0.39, 0.36);` and `uniform float cubemap_blue_balance = 0.42;`.
  - Keep visible camera sky (`!AT_CUBEMAP_PASS`) crisp sunlit Vietnamese tropical blue with clean white clouds.
  - Inside `AT_CUBEMAP_PASS` (used for Sky Ambient IBL and `BusReflectionProbe`), replace the steel-blue lower hemisphere (`dir.y < 0.0`) with smooth warm-neutral ground bounce (`cubemap_ground_color`), suppress `lower_haze` and extra blue `zenith_tint` crush, and moderate residual upper-sky blue chroma via `cubemap_blue_balance` so shadowed interiors and canopy shadows never turn cyan-blue.
- **Balanced Sky + Neutral Fill Ambient (`world/EnvironmentLighting.gd`):**
  - Keep `ambient_light_source = Environment.AMBIENT_SOURCE_SKY`, `tonemap_mode = TONE_MAPPER_AGX`, `tonemap_white = 6.0`, `adjustment_enabled = true` (`contrast = 1.08`, `saturation = 1.06` Day / `1.08` Sunset / `1.06` Night), `fog_enabled = true` (`fog_aerial_perspective = 0.65` Day / `0.70` Sunset / `0.55` Night), `Screen Glow` on `medium`/`high` (OFF on `low`), and all heavy mobile post-FX (`SSAO`/`SSIL`/`SDFGI`/`Volumetric Fog`) strictly `false`.
  - Day preset neutral shadow balance: `ambient_light_color = Color(0.88, 0.86, 0.82, 1.0)`, `ambient_light_sky_contribution = 0.55`, `ambient_light_energy = 0.44` dry (`0.46` wet), `cubemap_ground_color = Color(0.44, 0.43, 0.40, 1.0)`; Sunset: `ambient_light_color = Color(0.95, 0.85, 0.75, 1.0)`, `ambient_light_sky_contribution = 0.56`, `ambient_light_energy = 0.56` dry (`0.54` wet), `cubemap_ground_color = Color(0.50, 0.44, 0.38, 1.0)`; Night: `ambient_light_color = Color(0.36, 0.42, 0.54, 1.0)`, `ambient_light_sky_contribution = 0.70`, `ambient_light_energy = 0.35`.
  - Sync `ambient_light_color` and `ambient_light_sky_contribution` into `_mirror_env` inside `_sync_mirror_environment()`.
  - Day `BusReflectionProbe` intensity tuned to `0.85` (wet boost preserved), keeping sole probe permanently locked to `UPDATE_ONCE`.
- **Frozen `EnvironmentLighting` Anti-Aliasing APIs:**
  - `apply_anti_aliasing_mode(mode: String) -> void` and `get_anti_aliasing_mode() -> String` drive BOTH `Viewport.msaa_3d` and `Viewport.screen_space_aa` identically across iOS (`metal`), Android (`vulkan`), and desktop (`off`, `fxaa`, `msaa_2x`, `msaa_2x_fxaa`).
  - `_on_settings_changed()` reacts immediately to changes in EITHER `ProfileState.graphics_quality` OR `ProfileState.anti_aliasing_mode` with zero scene reload.

### 14.3 Neutral Cabin PBR Materials & Crystal-Clear Neutral Windshield (`gameplay/BusController.gd`)
- **`mat_glass_windshield`:** `TRANSPARENCY_ALPHA`, crystal-clear neutral smoke tint `Color(0.08, 0.09, 0.10, 0.14)` (`alpha = 0.14`), `roughness = 0.04`, `metallic = 0.04`, `metallic_specular = 0.85`, `clearcoat_enabled = true`, `clearcoat = 0.80`, `clearcoat_roughness = 0.04`, `cull_mode = CULL_BACK`.
- **`mat_glass_tinted`:** `TRANSPARENCY_ALPHA`, neutral smoked privacy tint `Color(0.06, 0.08, 0.09, 0.32)`, `roughness = 0.04`, `metallic_specular = 0.85`, `clearcoat = 0.80`.
- **`mat_dash_vinyl`:** Neutral dark automotive charcoal `Color(0.25, 0.25, 0.255, 1.0)` (`|B - R| <= 0.015`, zero blue cast, `ADR-0004` `crushed < 5%` safe across Day/Wet/Sunset), `metallic = 0.0`, `roughness = 0.74`, `metallic_specular = 0.26`, `normal_enabled = true`, `normal_scale = 0.42`.
- **`mat_trim_black`:** Neutral dark satin charcoal `Color(0.22, 0.22, 0.225, 1.0)` (`|B - R| <= 0.015`, zero black crush on shaded A-pillars), `metallic = 0.0`, `roughness = 0.72`, `metallic_specular = 0.28`, procedural seamless `NoiseTexture2D` normal map (`normal_scale = 0.38`).
- **`mat_dash_trim`:** Calibrated neutral molded titanium-grey (`Color(0.39, 0.39, 0.395, 1.0)` when untextured, preserving any `albedo_texture`), `metallic = 0.12`, `roughness = 0.44`, `metallic_specular = 0.35`, `cull_mode = CULL_BACK`.
- **`livery_body`, `SteeringWheel` shadows, `BusReflectionProbe`, `ContactShadowAO`:** Preserved 100% intact from Section 13.3 (`albedo_texture`/AO/Normal strictly preserved across every custom livery swap).

### 14.4 Settings UI Anti-Aliasing Row & `BootSplash` Version Parity (`ui/SettingsModal.gd`, `scenes/BootSplash.gd`, `scenes/BootSplash.tscn`)
- **`SettingsModal` Tab 2 (`DO HOA & MOI TRUONG`):**
  - Adds segmented `"Khu rang cua"` row (`["Tat", "FXAA", "MSAA 2x", "MSAA 2x+FXAA"]`) right under `"Chat luong do hoa"`, fitting zero-scroll inside the `680 x 460` card on both `1280x720` and `1560x720`.
  - Selecting a Graphics Quality preset (`Thap`/`Vua`/`Cao`) suggests the matching AA preset (`Tat`/`MSAA 2x`/`MSAA 2x+FXAA`) and persists both; subsequently selecting any AA button overrides ONLY `ProfileState.anti_aliasing_mode` and persists immediately across restarts.
- **`BootSplash`:** Subtitle updated to `"Xe Khach 45 Cho - v0.1.14"`, retaining pure-2D architecture and `0` cold `StandardMaterial3D` `MaterialKey` misses.

---

## 15. Frozen `v0.1.15` Heavy-Coach Physics, True ECAS Air-Ride, ESC, Road Micro-Profile & Mobile Handling Contract

### 15.1 Version Bump & Persistent ESC Assist Contract (`project.godot`, `export_presets.cfg`, `core/ProfileState.gd`, `scenes/BootSplash.*`)
- **Version & Build Bump:** `application/config/version = "0.1.15"`, iOS `short_version = "0.1.15"` / `version = "12"`, Android `version/name = "0.1.15"` / `version/code = 12` / `export_path = "dist/BusSimulatorVietNam-0.1.15-arm64.apk"` (triggers automatic OTA `user://shader_cache` purge; preserves all `7/7` empty signing placeholders and `assets/models/buses/staging/*` exclusions).
- **BootSplash Parity:** Subtitle updated to `"Xe Khach 45 Cho - v0.1.15"`, keeping pure-2D `0 Node3D` / `0 SubViewport` / `0` cold shader misses.
- **Persistent `ESC` Assist Field (`core/ProfileState.gd`):**
  - `const DEFAULT_ESC_ENABLED: bool = true`
  - `var esc_enabled: bool = DEFAULT_ESC_ENABLED`
  - Persisted in `to_dictionary()` (`"esc_enabled"`), restored in `apply_from_dictionary()` (backward-compatible default `true` for legacy saves lacking `"esc_enabled"`), and reset in `reset_to_defaults()`.

### 15.2 Authentic 12.8t-17.2t Heavy-Coach Drivetrain, Turbo Lag & Shift Cadence (`data/buses.json`, `gameplay/VehiclePhysics.gd`)
- **Engine & Spec Preservation:** Preserves `vn_bluesky_45` official commercial identity (`375 HP / 276 kW`, `1,800 Nm`, `12,800 kg` curb / `17,200 kg` max GVW, `RWD`, `BS-6MT` 6-speed `[6.39, 3.97, 2.40, 1.48, 1.00, 0.73]`, `final_drive = 3.909`, `4` independent wheels).
- **Heavy Launch & Acceleration Realism (ETS2 / ToE3 Standard):**
  - Diesel fuel-rack throttle slew (`rise ~2.4/s`, `fall ~4.2/s`) replacing instant throttle snap.
  - Off-boost naturally aspirated diesel floor `0.52` (`turbo_mult = 0.52 + 0.48 * boost_norm`) with realistic spool rate (`~1.45 bar/s`), preserving partial boost across shifts so upshifts feel heavy yet continuous.
  - Reflected flywheel/driveline rotational inertia (`driveline_inertia_kg_m2 = 1.35`) plus grade-adaptive low-gear ECU torque protection (`low_gear_torque_limits = [0.60, 0.84, 0.96, 1.00, 1.00, 1.00]` on flat ground; scaling smoothly up to `0.92-1.00` on uphill `>= 8%` grades so `17.2t` full-load climbs `10%` mountain passes cleanly).
  - Heavy commercial gearbox shift duration (`SHIFT_DURATION_SEC = 0.55s`) with brief torque interruption producing realistic nose-nod.
  - **Quantitative Targets:** Full-load (`17.2t`) launch acceleration `~1.3-1.9 m/s^2`, `0-60 km/h` in **`13.0 - 16.5 s`**; Empty (`~13.1t`) `0-60 km/h` in **`9.8 - 12.5 s`**; Medium (`15.3t`) clears `>= 25 km/h` in `6.0s` and `>= 50 km/h` within `11.5s`.

### 15.3 Weighted Speed-Sensitive Steering, Planted Neutral-Understeer Chassis & Electronic Stability Control (`ESC`) (`data/buses.json`, `gameplay/VehiclePhysics.gd`, `gameplay/BusController.gd`)
- **Speed-Sensitive Heavy Coach Steering:**
  - Full `45.0 deg` inner Ackermann lock preserved below `12 km/h` for yard docking & tight hairpins (`~24 deg` at `32 km/h` clearing `R=21m` hairpins), smoothly tapering down to **`~6.5 deg` at `100 km/h`** (`speed_assist_min_scale = 0.145`).
  - Weighted steering rack rate (`~1.22 -> 0.92 /s`, `~0.85-1.1s` center-to-lock, `~1.8-2.1s` lock-to-lock), weighted caster return, and non-linear center precision shaping (`0.48 * |s| + 0.52 * s^2`).
- **Anti-Fishtail Neutral-Understeer Balance:**
  - Front ARB stiffer than Rear ARB (`front_arb_n_m = 108000`, `rear_arb_n_m = 88000`) keeping inside rear dual tires firmly planted in corners.
  - True dual-tire rear cornering stiffness (`cornering_stiffness_front = 96000`, `cornering_stiffness_rear = 235000`) creating positive safe understeer gradient (`K_us > 0`), paired with velocity-scaled long-wheelbase yaw stability damping and lateral-slip RWD torque moderation.
- **Electronic Stability Control (`ESC`):**
  - Backward-compatible API: `VehiclePhysics.set_driver_assists(abs_on: bool, tcs_on: bool, hill_assist_on: bool, esc_on: bool = true)`.
  - Compares live chassis yaw rate & sideslip angle (`beta`) against grip-capped Ackermann bicycle model target above `18 km/h`; applies smooth selective counter-yaw braking + engine torque reduction when oversteer/fishtail develops.
  - Exposes `"esc_enabled"` and `"esc_active"` in `VehiclePhysics.get_telemetry_snapshot()`.

### 15.4 True Polytropic ECAS 6-Bellows Air-Ride (`1.05-1.15 Hz`) & High-Speed Multi-Zone Road Micro-Profile (`data/buses.json`, `gameplay/VehiclePhysics.gd`, `gameplay/BusController.gd`, `scenes/Main.gd`)
- **Thermodynamic Polytropic Air-Spring Model:**
  - Travel `max_travel_m = 0.26m` (`sag_nom = 0.13m`, visual bump `0.105m` / droop `0.115m`).
  - Uses true polytropic gas law `F_air(c) = (F_eq + F_atm) * pow(h_air / max(h_air - (c - sag_nom), 0.06), gamma) - F_atm` + progressive jounce bump-stop above `84%` compression, producing load-invariant luxury coach natural frequency **`1.00 - 1.21 Hz`** (`front_air_height_m = 0.385m`, `rear_air_height_m = 0.340m`, `polytropic_gamma = 1.32`, `air_atm_ratio = 0.16`).
  - **Asymmetric Digressive Damping (Soft Bump + Controlled Rebound + High-Speed Blow-Off):**
    - Load-scaled asymmetric damping ratios: plush compression (`bump_damping_ratio ~ 0.28`) for unmistakable multi-ton downward absorption + composed rebound (`rebound_damping_ratio ~ 0.62`) settling cleanly in `~1` cycle with zero wallow or truck harshness.
    - Digressive high-speed blow-off knee (`damper_blowoff_vel_mps ~ 0.28 m/s`, post-knee slope `0.38`) absorbs sharp highway joints smoothly without jarring the chassis.
- **High-Speed Multi-Zone Road Micro-Profile (`0` Extra Draw Calls):**
  - Frozen API: `VehiclePhysics.set_road_zone_id(zone_id: String)` & `BusController.set_road_zone_id(zone_id: String)` updated by `Main.gd` from `WorldStreamer` zone tracking.
  - Deterministic world-space micro-profile sampled at each wheel's contact patch above `1.5 m/s` (smooth fade-in `1.5..6.0 m/s`, `0.000m` at rest) so rear axle hits the exact same highway undulation & `38m` bridge expansion joint `6.20m` after front axle (`highway`: `+-9mm`/`+-4.5mm` long waves + `-8mm` expansion joints; `mountain`: `+-7mm` wave + fine ripple; `yard`: `-5mm` concrete slab joints every `8.5m`; `bumps`: `0.35x` light overlay). High-speed straight roll stays tightly controlled (`|body_roll_deg| < 2.5 deg` at `90-100 km/h`).

### 15.5 Pneumatic Air-Brake Valve Feel, Synchronized 1P/3P Camera & Mobile UI (`gameplay/VehiclePhysics.gd`, `gameplay/CameraRig.gd`, `ui/DrivingHUD.gd`, `ui/SettingsModal.gd`, `ui/TelemetryOverlay.gd`)
- **Pneumatic Brake Valve & Pitch Dynamics:** `~0.15s` air-valve pressure build-up (`rise ~6.5/s`) + progressive pedal curve (`pow(eff_brake, 1.35)`) for smooth low-speed modulation while preserving full emergency stopping power (`~26-30m` dry / `~40-46m` wet from `50 km/h`, wet ratio `>= +15%`).
- **1P Air-Ride Driver Seat & 3P Inertial Camera (`gameplay/CameraRig.gd`):**
  - 1P driver pneumatic seat (`~1.45 Hz`, `+-0.055m` vertical heave) with realistic gravity-aligned inertial pitch (subtle forward lean on heavy brake, rearward settle on launch/shift, clamped `+-2.2 deg`) and gentle lateral sway (removing counter-roll cancellation).
  - 3P chase camera adds subtle longitudinal G elasticity (`+-0.65m`) and smoothed vertical tracking (`7.5/s`) so chassis air-ride motion is visibly showcased.
- **Mobile Weighted Controls & Compact Zero-Scroll UI:**
  - `DrivingHUD.gd`: wider mobile steering wheel full-lock drag (`~382 deg` rim rotation / `120px+` hub drag), weighted button steering slew (`3.2 / 4.2`), and smooth progressive analog vertical-swipe pedals (`0.18 -> 1.00`, `pow(scaled, 1.25)`).
  - `SettingsModal.gd` Tab 1 (`TAB_SPECS_LOAD`): adds `"ESC"` toggle right beside `ABS | TCS | Ngang doc | Tu ha gam` inside the existing zero-scroll `680 x 460` card (`1280x720` & `1560x720`).
  - `TelemetryOverlay.gd`: adds live `"ESC"` flag pill alongside `ABS | TCS | RET | KNEEL | HILL`.

---

## 16. Frozen `v0.1.16` Commercial BUSSID UI/UX Overhaul, 2.5D Garage Main Menu, Banana-3 Loading Slideshow & Bilingual Localization Contract

### 16.1 Version Bump, Autoloads & `ProfileState` (`SAVE_VERSION = 3`)
- **Version & Build Bump:** `application/config/version = "0.1.16"`, iOS `short_version = "0.1.16"` / `version = "13"`, Android `version/name = "0.1.16"` / `version/code = 13` / `export_path = "dist/BusSimulatorVietNam-0.1.16-arm64.apk"`.
- **New Autoloads:**
  - `Localization` (`res://core/Localization.gd`): Full Vietnamese with clean diacritics (default `"vi"`) + English (`"en"`), `t(key)`, `tf(key, args)`, `get_zone_label(zone_id)`, `get_loading_tips()`, `format_vnd(amount)`.
  - `UISfx` (`res://core/UISfx.gd`): Global `PROCESS_MODE_ALWAYS` dedicated per-SFX player (`ui_click`, `ui_toggle`, `ui_tab`, `ui_back`, `ui_confirm`), zero stream hot-swap (`BUG-V0112-WASAPI-LEAK` compliant), headless Dummy guarded.
- **New `ProfileState` Persistent Fields (`SAVE_VERSION = 3`, backward-compatible with v1/v2 saves):**
  - `player_name: String` (`"Tai Xe Viet"` / `"Tài Xế Việt"`, max 24 chars), `language: String` (`"vi" | "en"`), `steer_position: String` (`"left" | "right"`), `steer_sensitivity: float` (`0.10..1.00`, default `0.50`), `engine_volume: float` (`0.0..1.0`), `sfx_volume: float` (`0.0..1.0`), `ui_sfx_enabled: bool` (`true`), `hud_clean_mode: bool` (`false`), `minimap_zoom: float` (`0.60..1.80`, default `1.0`), `selected_horn_idx: int` (`0..2`), `departure_time_preset: int` (`0..2`), `departure_weather_wet: bool` (`false`), `departure_zone_id: String` (`"yard" | "bumps" | "mountain" | "highway"`), plus transient `pending_launch_config: Dictionary`.
- **New `EventBus` Signals (Strictly Additive):** `request_start_driving(launch_config: Dictionary)`, `ui_sfx_requested(sfx_id: String)`, `language_changed(lang_code: String)`, `player_profile_updated()`.

### 16.2 Commercial Game Theme, Fonts & Banana-3 Art Package (`ui/GameTheme.gd`, `assets/fonts/`, `assets/textures/`)
- **Anti-AI-UI Visual System (`ui/GameTheme.gd`):** Industrial dark charcoal/gunmetal panels (`#1E2127` / `#242830`) + crisp warm amber-orange bezel & active highlights (`#F08200` / `#FF9A1F`), subtle beveled/gradient 3D tactile game buttons, red square close `X` (`#B81D24`), color-coded Play mode buttons (Green Free Mode, Blue Career, Purple Tour, Magenta Multiplayer), ZERO navy-cyan AI glassmorphism.
- **Commercial-Safe OFL Vietnamese Fonts (`assets/fonts/`):** `ChakraPetch-Bold.ttf`, `ChakraPetch-SemiBold.ttf`, `BeVietnamPro-Bold.ttf`, `BeVietnamPro-SemiBold.ttf` (with `OFL-*.txt` licenses) + crisp procedural 7-segment LCD digital speedometer/clock renderer in `DrivingHUD.gd`.
- **Banana-3 Art Assets (all non-square 2D textures imported with `compress/mode=0` lossless per Square-Only Mobile VRAM invariant):**
  - `res://assets/textures/loading/loading_01_da_lat.jpg` (`1280x720`)
  - `res://assets/textures/loading/loading_02_mien_tay_sunset.jpg` (`1280x720`)
  - `res://assets/textures/loading/loading_03_highway_night.jpg` (`1280x720`)
  - `res://assets/textures/ui/garage_25d_backdrop.jpg` (`1280x720`)
  - `res://assets/textures/ui/bsvn_emblem_logo.png` (`1024x512` RGBA transparent)
  - `res://assets/textures/ui/hud_steering_wheel.png` (`512x512` RGBA transparent centered)

### 16.3 Scene Flow: `BootSplash` -> `MainMenu` (2.5D Garage Hub) <-> `Main` (Driving World)
- **`scenes/BootSplash.tscn` & `scenes/BootSplash.gd`:** Strictly pure-2D (`0` `Node3D`, `0` `SubViewport`, `0` emojis), presents Frame 1 `< 50 ms`, warms all `57` Forward Mobile shaders (`0` cold misses vs `Main.tscn`), preloads `MainMenu.tscn` & core assets while displaying the 3 crossfading Banana-3 Key-Art slides (subtle Ken Burns zoom), `bsvn_emblem_logo.png`, VN driving tips, and an amber beveled progress bar. Also supports reusable transition loading (`BootSplash.launch_scene_transition(tree, target_scene_path, status_key)`) between `MainMenu.tscn` and `Main.tscn` with `0` orphan leaks.
- **`scenes/MainMenu.tscn` & `scenes/MainMenu.gd`:** Lightweight 2.5D Hybrid Garage Hub (`< 80` Draw Calls): `garage_25d_backdrop.jpg` + hanging `bsvn_emblem_logo.png` banner + live 3D `vn_bluesky_45` coach on an interactive 360-degree touch-drag turntable with `ContactShadowAO` grounding and warm hangar studio lighting. Includes BUSSID top bar (editable player name, VND balance, utility icons, Settings, Exit), left Play/Management sidebar (`Lái Tự Do` launch picker -> `Main.tscn`, `Gara Xe` interactive 3D inspection/livery/doors/luggage/lights/load drawer, `Sự Nghiệp`/`Tuyến Du Lịch`/`Đa Người Chơi`/`Cửa Hàng`/`Tài Xế` badged `"Sắp ra mắt"` with roadmap preview), and bottom-right vehicle status card.
- **`ui/SettingsModal.gd` (Shared 5-Tab BUSSID Modal) & `ui/PauseMenu.gd` (Dedicated In-Game Pause):**
  - `SettingsModal` preserves `TAB_DRIVING = 0` (`DrivingTab`), `TAB_SPECS_LOAD = 1` (`SpecsLoadTab`, `_btn_esc`, zero-scroll), `TAB_GRAPHICS = 2` (`GraphicsEnvTab`, `_quality_btns`, `_aa_btns`), and extends with `TAB_SOUND = 3` (`SoundTab`: Master/Engine/SFX sliders, UI Click toggle, Horn 1/2/3) and `TAB_OTHER = 4` (`OtherMapsTab`: Language VI/EN, Time, Weather, Teleport, Rescue) inside `<= 700 x 510` zero-scroll charcoal-amber card.
  - `PauseMenu` (`ui/PauseMenu.gd`) in `Main.tscn` opens on `||` / `ESC` / `M` with `Tiếp Tục Lái`, `Cài Đặt Game` (opens shared `SettingsModal`), `Cứu Hộ Dựng Xe` + 4 quick-teleport zones, and `Về Gara (Main Menu)` (transitions cleanly via `BootSplash` to `MainMenu.tscn` with `0` leaks).

### 16.4 BUSSID `DrivingHUD.gd` & `TelemetryOverlay.gd` (`SCEN-v0.1.15-P2-01` Closure)
- **BUSSID Driving HUD (`ui/DrivingHUD.gd`):** Industrial charcoal + warm amber styling, top-left Pause + **Eye-Slash Clean/Ghost HUD Toggle** + live game clock, top-right-center 7-segment LCD `km/h` + amber gear badge + Air/Fuel/VND strip, top-right **live 2D route-spline Mini-Map** (`rt00_test_corridor` polyline + oriented red bus marker + zoom `+/-`), left translucent circular action stack (Rescue, Mirrors, Headlights, Hazard, collapsible Horns `1/2/3`, Turn L/R) + realistic Banana-3 `hud_steering_wheel.png` (or Arrows/Tilt Gyro, respecting `steer_position` Left/Right & `steer_sensitivity`), right translucent circular action stack (Camera `1/5`, collapsible Handbrake `(!)`, Wiper, Retarder `R0-R3`, Front Door, 6 Luggage Hatches, Kneeling, Quick-Look, Telemetry) + bottom-right `D/N/R` (or `M+/M-`) & tactile metallic-tread Brake/Gas analog pedals. Maintains batched HUD budget (`<= 30` HUD DC, total Live Vulkan `< 240 << 350` DC), `0%` Left Mirror overlap, and `0/8` 1P 3D switch overlap on both `1280x720` and `1560x720`.
- **`TelemetryOverlay.gd`:** Re-styled in matching charcoal-amber game theme and positioned cleanly clear of the `DrivingHUD` toast banner (`SCEN-v0.1.15-P2-01` closed).
