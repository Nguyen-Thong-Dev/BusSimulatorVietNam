# Technical Contracts — Bus Simulator Viet Nam

> **Version:** `v0.1.11` (Mobile Loading Speed, Pre-Baked 16-Chunk Route Streaming, ReflectionAtlas VRAM Fix, Mirror Shadow Isolation & Zero-Hitch Frame-Pacing Overhaul — Frozen for Wave 7)
> **Rule:** Freeze and update this file BEFORE dispatching any parallel engineering Wave that touches signals, physics layers, bus/livery/route schemas, DLC, or Store services.

---

## 1. Frozen Autoloads (`project.godot`)
1. `EventBus` -> `res://core/EventBus.gd`
2. `GameConstants` -> `res://core/GameConstants.gd`
3. `DataCatalog` -> `res://core/DataCatalog.gd`
4. `ProfileState` -> `res://core/ProfileState.gd`
5. `DLCManager` -> `res://core/DLCManager.gd`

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
Persists to `user://bsvn_profile_save.json` (`SAVE_VERSION = 1`) with fields:
- `balance_vnd: int`, `owned_buses: Array[String]`, `active_bus_id: String`, `active_livery_path: String`
- `steering_mode: int` (`0=WHEEL, 1=BUTTONS, 2=TILT_GYRO`)
- `gearbox_mode: int` (`0=AUTO, 1=MANUAL`)
- `mirrors_enabled: bool` (default `true`)
- `cockpit_seat_suspension: bool` (default `true`)
- `hide_aux_hud_in_cockpit: bool` (default `false`)
- `telemetry_overlay_enabled: bool` (default `false`)
- `master_volume: float` (default `0.85`)
- `bus_grille_style: String` (`"chrome"` | `"sport"`, default `"chrome"`)
- `bus_sun_visor_enabled: bool` (default `true`)
- `bus_led_board_enabled: bool` (default `true`)
- `bus_wheel_rim_style: String` (`"alcoa"` | `"standard"`, default `"alcoa"`)
- `bus_dash_trim_style: String` (`"wood"` | `"carbon"`, default `"wood"`)
- `graphics_quality: String` (default `"high"`), `target_fps: int` (default `60`)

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
