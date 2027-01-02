# Contract 1 — Core Autoloads, Layers, EventBus, ProfileState & Content Registry

> **Active Version:** `0.2.9` | **Owner:** `eng-platform-devops`

---

## 1. Frozen Autoloads (`project.godot`)
1. `EventBus` -> `res://core/EventBus.gd`
2. `GameConstants` -> `res://core/GameConstants.gd`
3. `DataCatalog` -> `res://core/DataCatalog.gd`
4. `ProfileState` -> `res://core/ProfileState.gd`
5. `DLCManager` -> `res://core/DLCManager.gd`
6. `Localization` -> `res://core/Localization.gd`
7. `UISfx` -> `res://core/UISfx.gd`
8. `MenuBgm` -> `res://core/MenuBgm.gd` (`v0.1.26` Menu/Garage 3-track electronic BGM player; silent on `BootSplash` & `Main`)

*(Scene-level managers in `Main.tscn` / `MainMenu.tscn` communicate strictly via `EventBus` and frozen domain contract APIs.)*

---

## 2. Frozen 3D Physics & Visual Render Layers (`core/GameConstants.gd`)

### 2.1 Physics Layers (3D)
| Bit | Constant | Name | Purpose |
| :---: | :--- | :--- | :--- |
| `1 << 0` | `LAYER_ROAD_TERRAIN` | `ROAD_TERRAIN` | Highway mesh, bridges, terminal tarmac, curbs, bumps/potholes, terrain |
| `1 << 1` | `LAYER_STATIC_PROPS` | `STATIC_PROPS` | Buildings, guardrails, signs, trees, toll booths, slalom cones |
| `1 << 2` | `LAYER_PLAYER_BUS` | `PLAYER_BUS` | Player coach chassis & wheels |
| `1 << 3` | `LAYER_TRAFFIC_VEHICLE` | `TRAFFIC_VEHICLE` | AI cars, trucks, rival buses (`v0.2.0+`) |
| `1 << 4` | `LAYER_MOTORBIKE_AI` | `MOTORBIKE_AI` | AI Vietnamese motorbikes (`xe may`, `v0.2.0+`) |
| `1 << 5` | `LAYER_PEDESTRIAN` | `PEDESTRIAN` | Terminal passengers & sidewalk pedestrians (`v0.2.0+`) |
| `1 << 6` | `LAYER_INTERACT_TRIGGER` | `INTERACT_TRIGGER` | Terminal bay, fuel pump, rest-stop trigger zones (`v0.2.0+`) |
| `1 << 7` | `LAYER_TOLL_AND_GATE` | `TOLL_AND_GATE` | BOT toll barrier gates & detection zones (`v0.2.0+`) |
| `1 << 8` | `LAYER_CAMERA_OCCLUDER` | `CAMERA_OCCLUDER` | Overpasses/tunnels blocking chase camera |
| `1 << 9` | `LAYER_COCKPIT_INTERACT` | `COCKPIT_INTERACT` | Reserved layer for 3D cockpit interaction (ray-OBB analytical hit in runtime) |

- `MASK_BUS_COLLISION = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS | LAYER_TRAFFIC_VEHICLE | LAYER_MOTORBIKE_AI | LAYER_TOLL_AND_GATE`
- `MASK_WHEEL_RAY = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS`
- `MASK_CAMERA_SPRING = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS`

### 2.2 Visual Render Layers (`VisualInstance3D.layers` & `Camera3D.cull_mask`)
- `VISUAL_LAYER_WORLD = 1 << 0` (`1`): Road, terrain, props, exterior bus chassis/wheels, cabin `MultiMesh`.
- `VISUAL_LAYER_COCKPIT = 1 << 1` (`2`): 1P cockpit interior trims, dashboard, steering wheel.
- `VISUAL_LAYER_MIRROR_SURFACE = 1 << 2` (`4`): Mirror glass quads (`MirrorSurface_L/R`) AND `SunMoonLight.layers` (isolating directional shadow cascades out of mirror `SubViewport`s).
- **Main Camera `cull_mask`:** `VISUAL_LAYER_WORLD | VISUAL_LAYER_COCKPIT | VISUAL_LAYER_MIRROR_SURFACE` (`7`).
- **Mirror `SubViewport` Camera `cull_mask`:** `VISUAL_LAYER_WORLD` (`1`) ONLY.

---

## 3. Frozen Enums & Budgets (`core/GameConstants.gd`)
- `TARGET_ENGINE_VERSION = "4.7.2"`
- `MAX_DRAW_CALLS_MOBILE = 350` (target `160-280`)
- `MAX_PRIMITIVES_1P_MOBILE = 280000`
- `MAX_VRAM_720P_MB = 210.0`
- `BASE_PACKAGE_TARGET_MB = 150` (Traffic light: `< 100` Green, `100-124` Amber, `>= 125` Red offload)
- `DLC_MAX_PACK_BYTES = 1932735283` (`1.8 GiB`, Asset-Only `.pck`)
- `RETARDER_MAX_LEVEL = 3`, `AIR_PRESSURE_MAX_BAR = 10.0`, `AIR_PRESSURE_LOW_BAR = 4.5`
- `SteeringMode`: `WHEEL = 0`, `BUTTONS = 1`, `TILT_GYRO = 2`
- `CameraMode`: `COCKPIT_1P = 0`, `CHASE_3P = 1`, `WHEEL_FRONT = 2`, `CINEMATIC = 3` (4-mode cycle in `v0.1.19`)
- 1P Seat & Dual Mirror Safe Limits: `SEAT_OFFSET_X_MAX_M = 0.10`, `SEAT_OFFSET_Y_MAX_M = 0.12`, `SEAT_OFFSET_Z_MAX_M = 0.18`, `SEAT_PITCH_OFFSET_MAX_DEG = 10.0`, `SEAT_FOV_MIN/MAX/DEFAULT_DEG = 46/66/52`, `MIRROR_YAW_OFFSET_MAX_DEG = 12.0`, `MIRROR_PITCH_OFFSET_MAX_DEG = 10.0`
- `WeatherType`: `DRY_SUNNY = 0`, `OVERCAST_HUMID = 1`, `MONSOON_RAIN = 2`, `HIGHLAND_FOG = 3`
- `GearboxMode`: `AUTO = 0`, `MANUAL = 1`
- `AutoGear`: `PARK = 0`, `REVERSE = 1`, `NEUTRAL = 2`, `DRIVE = 3`
- `TimePreset`: `DAY = 0`, `SUNSET = 1`, `NIGHT = 2`
- `EngineState` (`v0.1.21`): `OFF = 0`, `CRANKING = 1`, `RUNNING = 2` (`ENGINE_CRANK_DURATION_SEC = 1.0`)
- `CabinLightMode` (`v0.1.21`): `OFF = 0`, `DRIVER_DOME = 1`, `FULL_CABIN = 2`
- Cruise, Damage & Smart Rescue (`v0.1.21`): `CRUISE_MIN_SPEED_KMH = 25.0`, `CRUISE_MAX_SPEED_KMH = 100.0`, `CRUISE_DISENGAGE_SPEED_KMH = 20.0`, `CRUISE_STEP_KMH = 5.0`, `DAMAGE_POWER_LOSS_THRESHOLD = 0.40`, `DAMAGE_MAX_POWER_PENALTY = 0.30`, `STUCK_OFFROAD_DIST_M = 16.0`, `STUCK_THROTTLE_HOLD_SEC = 4.0`, `STUCK_MAX_SPEED_KMH = 1.5`, `EMERGENCY_REFUEL_FEE_VND = 180000`, `EMERGENCY_REPAIR_FEE_VND = 350000`
- QCVN Speed Limits, Warnings, Onboarding & Photo Mode (`v0.1.23` + `v0.2.0` `rt01`): `ZONE_SPEED_LIMITS_KMH = {"yard": 30, "bumps": 50, "mountain": 50, "highway": 80, "bxmd_moi": 30, "xa_lo_ha_noi": 60, "binh_an_fuel": 30, "tan_van": 60, "cau_dong_nai": 60, "dong_nai_east": 50}`, `OVERSPEED_GRACE_KMH = 5.0`, `OVERSPEED_INFRACTION_HOLD_SEC = 3.0`, `OVERSPEED_INFRACTION_COOLDOWN_SEC = 12.0`, `LOW_FUEL_WARN_RATIO = 0.15`, `HEAVY_DAMAGE_WARN_RATIO = 0.40`, `KM_TO_MILES = 0.621371`, `SCREENSHOTS_USER_DIR = "user://screenshots"`, `ONBOARDING_HINT_IDS = ["engine_start", "release_park_shift_d", "cockpit_3d_switches", "recenter_tap", "mountain_retarder"]`
- Real-World Map Engine v2 & Field Interactivity (`v0.2.0` — `ADR-0008`): `MAP_FORMAT_LEGACY_LOOP = 1`, `MAP_FORMAT_SECTOR_GRAPH = 2`, `SECTOR_MAX_LOADED_WINDOW = 3`, `ORIGIN_REBASE_THRESHOLD_M = 8000.0`, `FIELD_INTERACT_MAX_SPEED_KMH = 2.5`, `FIELD_BOT_TRIGGER_SPEED_KMH = 35.0`
- Dynamic Traffic AI & Economy Pooling / Spatial Streaming Budgets (`v0.2.9` Lock for `v0.3.0+`): `TRAFFIC_MAX_POOLED_VEHICLES = 18`, `TRAFFIC_MAX_POOLED_MOTORBIKES = 28`, `TRAFFIC_SPAWN_RADIUS_M = 240.0`, `TRAFFIC_DESPAWN_RADIUS_M = 300.0`, `TRAFFIC_MAX_DRAW_CALLS = 24`, `TRAFFIC_AI_TICK_HZ = 20.0`, `PASSENGER_MAX_POOLED_ACTORS = 24`

---

## 4. Frozen `EventBus` Signals (`core/EventBus.gd`)
- **Driving Core:**
  - `bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String)`
  - `bus_drivetrain_changed(gearbox_mode: int, auto_gear: int, current_gear: int, retarder_level: int, parking_brake: bool, air_pressure_bar: float)`
  - `bus_fuel_changed(fuel_liters: float, max_fuel_liters: float)`
  - `bus_damage_changed(integrity_ratio: float, impact_pos: Vector3)`
  - `bus_collision_impact(intensity: float, integrity_ratio: float, impact_pos: Vector3)` (`v0.1.21`)
  - `bus_engine_state_changed(engine_state: int, is_running: bool)` (`v0.1.21`)
  - `bus_cruise_control_changed(enabled: bool, target_kmh: float)` (`v0.1.21`)
  - `bus_cabin_lights_changed(mode: int)` (`v0.1.21`)
  - `bus_flash_high_beam_changed(active: bool)` (`v0.1.21`)
  - `bus_stuck_state_changed(is_stuck: bool, reason_id: String)` (`v0.1.21`)
  - `bus_emergency_service_requested(service_kind: String)` (`v0.1.21`)
  - `bus_lights_changed(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool)`
  - `bus_wipers_changed(wiper_level: int)`
  - `bus_doors_changed(is_open: bool)`, `bus_doors_state_changed(front_open: bool, mid_open: bool)`
  - `bus_luggage_doors_changed(mode_id: String, door_states: Array)`
  - `bus_kneeling_changed(is_kneeling: bool, kneel_offset_m: float)`
  - `bus_load_changed(passengers: int, luggage_kg: float, fuel_liters: float, total_mass_kg: float)`
  - `bus_livery_changed(livery_path: String)`, `bus_specs_updated(specs: Dictionary)`
  - `bus_horn_triggered(horn_id: String, active: bool)`, `bus_camera_mode_changed(mode_id: String)`
  - `bus_telemetry_updated(telemetry: Dictionary)`
  - `bus_suspension_bump(wheel_index: int, impact_intensity: float)`
  - `bus_air_brake_release(is_parking: bool, intensity: float)`
- **Cockpit, Sandbox & UI Flow:**
  - `cockpit_button_pressed(action_id: String)`, `bus_customization_changed(config: Dictionary)`
  - `sandbox_teleport_requested(zone_id: String)`, `sandbox_rescue_requested()`, `sandbox_time_preset_requested(preset: int)`
  - `settings_changed()`, `request_start_driving(launch_config: Dictionary)`, `ui_sfx_requested(sfx_id: String)`
  - `language_changed(lang_code: String)`, `player_profile_updated()`
- **Route / Economy / World / DLC / Registry / Store:**
  - `route_started`, `terminal_arrived`, `passengers_boarded`, `toll_paid`, `traffic_violation`, `route_completed`
  - `weather_changed`, `time_of_day_changed`, `request_pause_toggle`, `request_seat_mirror_adjuster`, `request_return_to_garage`, `request_restart_trip`, `photo_mode_changed`, `full_route_map_toggled`, `route_waypoint_changed`, `onboarding_hint_completed`, `overspeed_warning_triggered`
  - `world_sector_changed(route_id: String, sector_id: String, loaded_sectors: PackedStringArray)` (`v0.2.0`)
  - `world_origin_rebased(delta: Vector3, total_offset: Vector3)` (`v0.2.9` live >8 km floating-origin shift broadcast)
  - `field_interact_available(active: bool, info: Dictionary)`, `field_interact_requested(trigger_id: String, kind: String)`, `field_interact_completed(trigger_id: String, kind: String, summary: Dictionary)` (`v0.2.0`)
  - `dlc_pack_status_changed(pack_id: String, status: int)`, `dlc_pack_progress(pack_id: String, downloaded_bytes: int, total_bytes: int)`
  - `content_registry_reloaded()`, `store_entitlement_updated(product_id: String, owned: bool)`

---

## 5. `ProfileState` Persistence (`core/ProfileState.gd`, `SAVE_VERSION = 3`)
Persists to `user://bsvn_profile_save.json` using safe `JSON.new().parse()` and typed sanitizers (full backward compatibility with `v1`/`v2` saves; corrupt JSON falls back cleanly with 0 script errors):
- **Fleet & Profile:** `player_name` (`"Tài Xế Việt"`, max 24 chars), `balance_vnd`, `owned_buses` (`["vn_bluesky_45"]`), `active_bus_id` (`"vn_bluesky_45"`, auto-migrates legacy `"vn_sleeper_40"`), `active_livery_path` (`"res://assets/textures/liveries/vn_bluesky_45_default.png"`), `language` (`"vi" | "en"`).
- **Controls & Assists:** `steering_mode` (`0..2`), `steer_position` (`"left" | "right"`), `steer_sensitivity` (`0.10..1.00`), `gearbox_mode` (`0..1`), `cockpit_seat_suspension`, `abs_enabled`, `tcs_enabled`, `hill_assist_enabled`, `esc_enabled` (default `true`), `auto_kneel_on_door`.
- **Dynamic Load:** `passenger_count` (`0..45`), `luggage_mass_kg` (`0.0..900.0`), `fuel_fill_ratio` (`0.05..1.0`).
- **Graphics & HUD:** `graphics_quality` (`"medium"` unified 100% Mobile-Only default), `target_fps` (`60`), `anti_aliasing_mode` (`"off" | "fxaa" | "msaa_2x" | "msaa_2x_fxaa"`, helpers `get_recommended_aa_for_quality`, `get_platform_default_anti_aliasing_mode`, `sanitize_anti_aliasing_mode`), `mirrors_enabled`, `right_pip_mirror_enabled`, `hide_aux_hud_in_cockpit`, `telemetry_overlay_enabled`, `hud_clean_mode`, `minimap_zoom` (`0.60..1.80`).
- **Audio & Departure:** `master_volume`, `engine_volume`, `sfx_volume`, `music_volume` (`0.0..1.0`, def `0.55`, `v0.1.26`), `music_track_mode` (`"shuffle" | "track_1" | "track_2" | "track_3"`, def `"shuffle"`, `v0.1.26`), `ui_sfx_enabled`, `selected_horn_idx` (`0..2`), `departure_time_preset` (`0..2`), `departure_weather_wet`, `departure_zone_id`, transient `pending_launch_config`.
- **1P Seat & Dual Mirror Adjustment (`v0.1.19`, `SAVE_VERSION = 3` backward-compatible):** `seat_offset_x_m` (`[-0.10..0.10]`), `seat_offset_y_m` (`[-0.12..0.12]`), `seat_offset_z_m` (`[-0.18..0.18]`), `seat_pitch_offset_deg` (`[-10..10]`), `seat_fov_deg` (`[46..66]`, default `52`), `mirror_l_yaw_offset_deg` (`[-12..12]`), `mirror_l_pitch_offset_deg` (`[-10..10]`), `mirror_r_yaw_offset_deg` (`[-12..12]`), `mirror_r_pitch_offset_deg` (`[-10..10]`), helpers `reset_seat_view_defaults()`, `reset_mirror_angles_defaults(side)`.
- **Persistent Bus State & Locked Realistic Defaults (`v0.1.21` / `v0.1.25`, `SAVE_VERSION = 3` backward-compatible):** `bus_states` (`Dictionary` keyed by `bus_id` -> `{"fuel_ratio": [0..1], "integrity_ratio": [0..1]}`), helpers `get_bus_fuel_ratio(bus_id)`, `set_bus_fuel_ratio(ratio, bus_id)`, `get_bus_integrity_ratio(bus_id)`, `set_bus_integrity_ratio(ratio, bus_id)`, `auto_cancel_blinker` (default `true`), `simulation_realism` (locked `"realistic"` in `v0.1.25`; legacy `"basic"`/`"custom"` saves auto-migrate on load), `realism_fuel_burn` (`true`), `realism_air_brake_overheat` (`true`), `realism_traffic_fines` (`true`), `is_realism_economy_active()` (`true`).
- **Settings Overhaul & Dynamic Day/Night Keys (`v0.1.22`, `SAVE_VERSION = 3` backward-compatible):** `steer_auto_center_speed` (`[0.30..2.00]`, def `1.0`), `pedal_sensitivity` (`[0.40..1.60]`, def `1.0`), `gyro_invert` (def `false`), `gyro_zero_offset` (`[-0.80..0.80]`, def `0.0`), `speed_unit` (`"kmh" | "mph"`, def `"kmh"`), `hud_opacity` (`[0.35..1.00]`, def `1.0`), `traffic_density` (`"off" | "low" | "medium" | "high"`, def `"medium"`), `shadow_quality` (`"off" | "low" | "high"`, def `"high"`), `draw_distance_mode` (`"near" | "medium" | "far"`, def `"medium"`), `resolution_scale` (`[0.60..1.00]`, unified mobile defaults `0.60`/`0.70`/`0.80`), `resolution_scale_custom` (def `false`), `show_fps_counter` (def `false`), `dynamic_day_night_cycle` (def `true`), plus helpers `apply_realism_preset(preset)`, `sync_realism_preset_from_flags()`, `reset_settings_only()`, `wipe_save_and_reset()`. Shader cache helper lives in `core/ProfileShaderCache.gd`.
- **Onboarding Hints Persistence & Serialization Split (`v0.1.23`, `SAVE_VERSION = 3` backward-compatible):** `onboarding_hints_done` (`Dictionary` of completed hint IDs), helpers `is_onboarding_hint_done(hint_id)`, `mark_onboarding_hint_done(hint_id, save_now)`, `reset_onboarding_hints()`. Dictionary serialization/deserialization lives in `core/ProfileSerializer.gd` (`ProfileState.gd` stays `< 550` L).
- **Mobile Lifecycle (`v0.1.21`):** `Main.gd` auto-pauses & zeros control inputs on `NOTIFICATION_APPLICATION_PAUSED` / `NOTIFICATION_APPLICATION_FOCUS_OUT`; `Main.gd` and `MainMenu.gd` handle Android Back (`NOTIFICATION_WM_GO_BACK_REQUEST`).
- **OTA Shader Cache Currency:** `ensure_shader_cache_version_currency()` runs in `ProfileState._ready()`, comparing `user://shader_cache_version.txt` against `application/config/version` and purging stale compiled files while preserving `ShaderRD` directory structure on every version upgrade. Also exposes `was_shader_cache_cold_on_boot()` and `count_persisted_shader_cache_files()`.

---

## 6. `Localization`, `UISfx`, Pause/Input & Content Registry (`v0.1.17+`)
- **`Localization` (`core/Localization.gd`):** Full Vietnamese diacritics (`"vi"`, default) + English (`"en"`), APIs `get_language()`, `set_language()`, `t(key)`, `tf(key, args)`, `get_zone_label(zone_id)`, `get_loading_tips()`, `format_vnd(amount)`. `static_audit.py` mechanically verifies 100% `vi`/`en` key parity.
- **`UISfx` (`core/UISfx.gd`):** `PROCESS_MODE_ALWAYS`, dedicated per-SFX `AudioStreamPlayer`s (`ui_click`, `ui_toggle`, `ui_tab`, `ui_back`, `ui_confirm`), zero `.stream` hot-swaps (`BUG-V0112-WASAPI-LEAK`), headless Dummy guarded.
- **Pause, Input & Export Safety:** Driving world uses `PROCESS_MODE_PAUSABLE`; pause/settings modals use `PROCESS_MODE_ALWAYS`. Suppress `InputEvent.DEVICE_ID_EMULATION` in mouse handlers while preserving multi-touch. Guard `DisplayServer.get_display_safe_area()` with `OS.has_feature("mobile") and DisplayServer.get_name() != "headless"`. Keep `7/7` empty signing placeholders in `export_presets.cfg`.
- **Content Registry (`v0.1.17` — `core/registry/` + `core/DataCatalog.gd` Thin Facade):**
  - `DataCatalog` delegates to `BusRegistry`, `RouteRegistry`, and `ContentRegistry` loaded strictly from JSON manifests (`data/buses.json`, optional `data/buses/*.json`, `data/routes.json`, optional `data/routes/*.json`, optional `data/traffic.json`) plus mounted `.pck` overlays.
  - Preserved APIs: `reload_all()`, `get_default_bus()`, `get_bus_by_id(bus_id)`, `get_route_by_id(route_id)`, `load_route_detail(route_id)`.
  - New `v0.1.17` Registry APIs: `get_all_buses() -> Array[Dictionary]`, `get_all_routes() -> Array[Dictionary]`, `get_route_baked_path(route_id: String) -> String`, `get_preload_asset_paths() -> PackedStringArray`, `refresh_from_mounted_dlc() -> void`, `get_registry_summary() -> Dictionary`.
  - Emits `EventBus.content_registry_reloaded()` after reload.
