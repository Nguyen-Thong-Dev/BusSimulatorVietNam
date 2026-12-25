extends Node

# Player Career, Fleet, Livery, Driving & Dynamic Load Persistence (Autoload: ProfileState)
# Single Source of Truth: docs/studio/TECH_CONTRACTS.md (Section 7, Section 12, Section 14 & Section 15)

const _ShaderCacheScript := preload("res://core/ProfileShaderCache.gd")
const _SerializerScript := preload("res://core/ProfileSerializer.gd")

const SAVE_VERSION: int = 3
const SHADER_CACHE_DIR_PATH: String = _ShaderCacheScript.SHADER_CACHE_DIR_PATH
const SHADER_CACHE_VERSION_FILE: String = _ShaderCacheScript.SHADER_CACHE_VERSION_FILE

const AA_MODE_OFF: String = "off"
const AA_MODE_FXAA: String = "fxaa"
const AA_MODE_MSAA_2X: String = "msaa_2x"
const AA_MODE_MSAA_2X_FXAA: String = "msaa_2x_fxaa"

const DEFAULT_PLAYER_NAME: String = "Tài Xế Việt"
const DEFAULT_LANGUAGE: String = "vi"
const DEFAULT_STEER_POSITION: String = "left"
const DEFAULT_STEER_SENSITIVITY: float = 0.50
const DEFAULT_ENGINE_VOLUME: float = 0.85
const DEFAULT_SFX_VOLUME: float = 0.85
const DEFAULT_MUSIC_VOLUME: float = 0.55
const DEFAULT_MUSIC_TRACK_MODE: String = "shuffle"
const VALID_MUSIC_TRACK_MODES: Array[String] = ["shuffle", "track_1", "track_2", "track_3"]
const DEFAULT_UI_SFX_ENABLED: bool = true
const DEFAULT_HUD_CLEAN_MODE: bool = false
const DEFAULT_HUD_SCALE: float = 1.00
const DEFAULT_MINIMAP_ZOOM: float = 1.0
const DEFAULT_SELECTED_HORN_IDX: int = 0
const DEFAULT_DEPARTURE_TIME_PRESET: int = GameConstants.TimePreset.DAY
const DEFAULT_DEPARTURE_WEATHER_WET: bool = false
const DEFAULT_DEPARTURE_ZONE_ID: String = "yard"
const DEFAULT_SEAT_OFFSET_X_M: float = 0.0
const DEFAULT_SEAT_OFFSET_Y_M: float = 0.0
const DEFAULT_SEAT_OFFSET_Z_M: float = 0.0
const DEFAULT_SEAT_PITCH_OFFSET_DEG: float = 0.0
const DEFAULT_SEAT_FOV_DEG: float = GameConstants.SEAT_FOV_DEFAULT_DEG
const DEFAULT_MIRROR_YAW_OFFSET_DEG: float = 0.0
const DEFAULT_MIRROR_PITCH_OFFSET_DEG: float = 0.0

const DEFAULT_BALANCE_VND: int = 25000000
const DEFAULT_ACTIVE_BUS_ID: String = "vn_bluesky_45"
const DEFAULT_ACTIVE_LIVERY_PATH: String = "res://assets/textures/liveries/vn_bluesky_45_default.png"
const DEFAULT_MASTER_VOLUME: float = 0.85
const DEFAULT_GRAPHICS_QUALITY: String = "high"
const DEFAULT_TARGET_FPS: int = 60
const DEFAULT_STEERING_MODE: int = GameConstants.SteeringMode.WHEEL
const DEFAULT_GEARBOX_MODE: int = GameConstants.GearboxMode.AUTO
const DEFAULT_MIRRORS_ENABLED: bool = true
const DEFAULT_RIGHT_PIP_MIRROR_ENABLED: bool = false
const DEFAULT_COCKPIT_SEAT_SUSPENSION: bool = true
const DEFAULT_HIDE_AUX_HUD_IN_COCKPIT: bool = false
const DEFAULT_TELEMETRY_OVERLAY_ENABLED: bool = false
const DEFAULT_ABS_ENABLED: bool = true
const DEFAULT_TCS_ENABLED: bool = true
const DEFAULT_ESC_ENABLED: bool = true
const DEFAULT_HILL_ASSIST_ENABLED: bool = true
const DEFAULT_AUTO_KNEEL_ON_DOOR: bool = true
const DEFAULT_PASSENGER_COUNT: int = 28
const DEFAULT_LUGGAGE_MASS_KG: float = 420.0
const DEFAULT_FUEL_FILL_RATIO: float = 0.85
const DEFAULT_INTEGRITY_RATIO: float = 1.00
const DEFAULT_AUTO_CANCEL_BLINKER: bool = true
const DEFAULT_SIMULATION_REALISM: String = "realistic"
const DEFAULT_REALISM_FUEL_BURN: bool = true
const DEFAULT_REALISM_AIR_BRAKE_OVERHEAT: bool = true
const DEFAULT_REALISM_TRAFFIC_FINES: bool = true
const DEFAULT_STEER_AUTO_CENTER_SPEED: float = 1.00
const DEFAULT_PEDAL_SENSITIVITY: float = 1.00
const DEFAULT_GYRO_INVERT: bool = false
const DEFAULT_GYRO_ZERO_OFFSET: float = 0.0
const DEFAULT_SPEED_UNIT: String = "kmh"
const DEFAULT_HUD_OPACITY: float = 1.00
const DEFAULT_TRAFFIC_DENSITY: String = "medium"
const DEFAULT_SHADOW_QUALITY: String = "high"
const DEFAULT_DRAW_DISTANCE_MODE: String = "medium"
const DEFAULT_SHOW_FPS_COUNTER: bool = false
const DEFAULT_DYNAMIC_DAY_NIGHT_CYCLE: bool = true

var player_name: String = DEFAULT_PLAYER_NAME
var language: String = DEFAULT_LANGUAGE
var steer_position: String = DEFAULT_STEER_POSITION
var steer_sensitivity: float = DEFAULT_STEER_SENSITIVITY
var engine_volume: float = DEFAULT_ENGINE_VOLUME
var sfx_volume: float = DEFAULT_SFX_VOLUME
var music_volume: float = DEFAULT_MUSIC_VOLUME
var music_track_mode: String = DEFAULT_MUSIC_TRACK_MODE
var ui_sfx_enabled: bool = DEFAULT_UI_SFX_ENABLED
var hud_clean_mode: bool = DEFAULT_HUD_CLEAN_MODE
var hud_scale: float = DEFAULT_HUD_SCALE
var minimap_zoom: float = DEFAULT_MINIMAP_ZOOM
var selected_horn_idx: int = DEFAULT_SELECTED_HORN_IDX
var departure_time_preset: int = DEFAULT_DEPARTURE_TIME_PRESET
var departure_weather_wet: bool = DEFAULT_DEPARTURE_WEATHER_WET
var departure_zone_id: String = DEFAULT_DEPARTURE_ZONE_ID
var seat_offset_x_m: float = DEFAULT_SEAT_OFFSET_X_M
var seat_offset_y_m: float = DEFAULT_SEAT_OFFSET_Y_M
var seat_offset_z_m: float = DEFAULT_SEAT_OFFSET_Z_M
var seat_pitch_offset_deg: float = DEFAULT_SEAT_PITCH_OFFSET_DEG
var seat_fov_deg: float = DEFAULT_SEAT_FOV_DEG
var mirror_l_yaw_offset_deg: float = DEFAULT_MIRROR_YAW_OFFSET_DEG
var mirror_l_pitch_offset_deg: float = DEFAULT_MIRROR_PITCH_OFFSET_DEG
var mirror_r_yaw_offset_deg: float = DEFAULT_MIRROR_YAW_OFFSET_DEG
var mirror_r_pitch_offset_deg: float = DEFAULT_MIRROR_PITCH_OFFSET_DEG

var pending_launch_config: Dictionary = {}

var balance_vnd: int = DEFAULT_BALANCE_VND
var owned_buses: Array[String] = [DEFAULT_ACTIVE_BUS_ID]
var active_bus_id: String = DEFAULT_ACTIVE_BUS_ID
var active_livery_path: String = DEFAULT_ACTIVE_LIVERY_PATH
var steering_mode: int = DEFAULT_STEERING_MODE
var gearbox_mode: int = DEFAULT_GEARBOX_MODE
var mirrors_enabled: bool = DEFAULT_MIRRORS_ENABLED
var right_pip_mirror_enabled: bool = DEFAULT_RIGHT_PIP_MIRROR_ENABLED
var cockpit_seat_suspension: bool = DEFAULT_COCKPIT_SEAT_SUSPENSION
var hide_aux_hud_in_cockpit: bool = DEFAULT_HIDE_AUX_HUD_IN_COCKPIT
var telemetry_overlay_enabled: bool = DEFAULT_TELEMETRY_OVERLAY_ENABLED
var abs_enabled: bool = DEFAULT_ABS_ENABLED
var tcs_enabled: bool = DEFAULT_TCS_ENABLED
var esc_enabled: bool = DEFAULT_ESC_ENABLED
var hill_assist_enabled: bool = DEFAULT_HILL_ASSIST_ENABLED
var auto_kneel_on_door: bool = DEFAULT_AUTO_KNEEL_ON_DOOR
var passenger_count: int = DEFAULT_PASSENGER_COUNT
var luggage_mass_kg: float = DEFAULT_LUGGAGE_MASS_KG
var _fuel_fill_ratio_backing: float = DEFAULT_FUEL_FILL_RATIO
var fuel_fill_ratio: float:
	get:
		var bid: String = active_bus_id if not active_bus_id.is_empty() else DEFAULT_ACTIVE_BUS_ID
		if bus_states.has(bid) and bus_states[bid] is Dictionary:
			return clampf(float((bus_states[bid] as Dictionary).get("fuel_ratio", _fuel_fill_ratio_backing)), 0.0, 1.0)
		return _fuel_fill_ratio_backing
	set(v):
		var clean_r: float = clampf(v, 0.0, 1.0)
		_fuel_fill_ratio_backing = clean_r
		var bid: String = active_bus_id if not active_bus_id.is_empty() else DEFAULT_ACTIVE_BUS_ID
		if bus_states.has(bid) and bus_states[bid] is Dictionary:
			(bus_states[bid] as Dictionary)["fuel_ratio"] = clean_r
var bus_states: Dictionary = {}
var onboarding_hints_done: Dictionary = {}
var auto_cancel_blinker: bool = DEFAULT_AUTO_CANCEL_BLINKER
var simulation_realism: String = DEFAULT_SIMULATION_REALISM
var realism_fuel_burn: bool = DEFAULT_REALISM_FUEL_BURN
var realism_air_brake_overheat: bool = DEFAULT_REALISM_AIR_BRAKE_OVERHEAT
var realism_traffic_fines: bool = DEFAULT_REALISM_TRAFFIC_FINES
var steer_auto_center_speed: float = DEFAULT_STEER_AUTO_CENTER_SPEED
var pedal_sensitivity: float = DEFAULT_PEDAL_SENSITIVITY
var gyro_invert: bool = DEFAULT_GYRO_INVERT
var gyro_zero_offset: float = DEFAULT_GYRO_ZERO_OFFSET
var speed_unit: String = DEFAULT_SPEED_UNIT
var hud_opacity: float = DEFAULT_HUD_OPACITY
var traffic_density: String = DEFAULT_TRAFFIC_DENSITY
var shadow_quality: String = DEFAULT_SHADOW_QUALITY
var draw_distance_mode: String = DEFAULT_DRAW_DISTANCE_MODE
var resolution_scale: float = get_platform_default_resolution_scale()
var resolution_scale_custom: bool = false
var show_fps_counter: bool = DEFAULT_SHOW_FPS_COUNTER
var dynamic_day_night_cycle: bool = DEFAULT_DYNAMIC_DAY_NIGHT_CYCLE
var master_volume: float = DEFAULT_MASTER_VOLUME
var graphics_quality: String = get_platform_default_graphics_quality()
var anti_aliasing_mode: String = get_platform_default_anti_aliasing_mode()
var target_fps: int = DEFAULT_TARGET_FPS

var _shader_cache_cold_this_boot: bool = true


static func get_platform_default_graphics_quality() -> String:
	return "medium" if OS.has_feature("mobile") else DEFAULT_GRAPHICS_QUALITY


static func get_recommended_aa_for_quality(quality: String) -> String:
	match quality.strip_edges().to_lower():
		"low":
			return AA_MODE_OFF
		"medium":
			return AA_MODE_MSAA_2X
		_:
			return AA_MODE_MSAA_2X_FXAA


static func get_platform_default_anti_aliasing_mode() -> String:
	return get_recommended_aa_for_quality(get_platform_default_graphics_quality())


static func get_recommended_resolution_scale_for_quality(quality: String, is_mobile: bool = OS.has_feature("mobile")) -> float:
	match quality.strip_edges().to_lower():
		"low":
			return 0.70 if is_mobile else 0.75
		"medium":
			return 0.75 if is_mobile else 1.00
		_:
			return 0.85 if is_mobile else 1.00


static func get_platform_default_resolution_scale() -> float:
	return get_recommended_resolution_scale_for_quality(get_platform_default_graphics_quality())


static func get_recommended_shadow_for_quality(quality: String) -> String:
	return "low" if quality.strip_edges().to_lower() == "low" else "high"


static func sanitize_anti_aliasing_mode(mode: String, fallback_quality: String = "") -> String:
	var clean: String = mode.strip_edges().to_lower()
	if clean in [AA_MODE_OFF, AA_MODE_FXAA, AA_MODE_MSAA_2X, AA_MODE_MSAA_2X_FXAA]:
		return clean
	var fb_q: String = fallback_quality.strip_edges().to_lower()
	if fb_q.is_empty():
		fb_q = get_platform_default_graphics_quality()
	return get_recommended_aa_for_quality(fb_q)


static func sanitize_music_track_mode(raw: String) -> String:
	var clean: String = raw.strip_edges().to_lower()
	return clean if clean in VALID_MUSIC_TRACK_MODES else DEFAULT_MUSIC_TRACK_MODE


func _ready() -> void:
	var pre_existing_cache_files: int = count_persisted_shader_cache_files()
	var purged: bool = ensure_shader_cache_version_currency()
	_shader_cache_cold_this_boot = purged or (pre_existing_cache_files < 30)
	load_profile()


func was_shader_cache_cold_on_boot() -> bool:
	return _shader_cache_cold_this_boot


func count_persisted_shader_cache_files(cache_dir_override: String = "") -> int:
	return _ShaderCacheScript.count_persisted_shader_cache_files(cache_dir_override)


func ensure_shader_cache_version_currency(
	target_version: String = "",
	cache_dir_override: String = "",
	stamp_file_override: String = ""
) -> bool:
	return _ShaderCacheScript.ensure_shader_cache_version_currency(target_version, cache_dir_override, stamp_file_override)


func reset_to_defaults() -> void:
	player_name = DEFAULT_PLAYER_NAME
	language = DEFAULT_LANGUAGE
	steer_position = DEFAULT_STEER_POSITION
	steer_sensitivity = DEFAULT_STEER_SENSITIVITY
	engine_volume = DEFAULT_ENGINE_VOLUME
	sfx_volume = DEFAULT_SFX_VOLUME
	music_volume = DEFAULT_MUSIC_VOLUME
	music_track_mode = DEFAULT_MUSIC_TRACK_MODE
	ui_sfx_enabled = DEFAULT_UI_SFX_ENABLED
	hud_clean_mode = DEFAULT_HUD_CLEAN_MODE
	hud_scale = DEFAULT_HUD_SCALE
	minimap_zoom = DEFAULT_MINIMAP_ZOOM
	selected_horn_idx = DEFAULT_SELECTED_HORN_IDX
	departure_time_preset = DEFAULT_DEPARTURE_TIME_PRESET
	departure_weather_wet = DEFAULT_DEPARTURE_WEATHER_WET
	departure_zone_id = DEFAULT_DEPARTURE_ZONE_ID
	reset_seat_view_defaults()
	reset_mirror_angles_defaults("all")
	pending_launch_config.clear()
	balance_vnd = DEFAULT_BALANCE_VND
	owned_buses = [DEFAULT_ACTIVE_BUS_ID]
	active_bus_id = DEFAULT_ACTIVE_BUS_ID
	active_livery_path = DEFAULT_ACTIVE_LIVERY_PATH
	steering_mode = DEFAULT_STEERING_MODE
	gearbox_mode = DEFAULT_GEARBOX_MODE
	mirrors_enabled = DEFAULT_MIRRORS_ENABLED
	right_pip_mirror_enabled = DEFAULT_RIGHT_PIP_MIRROR_ENABLED
	cockpit_seat_suspension = DEFAULT_COCKPIT_SEAT_SUSPENSION
	hide_aux_hud_in_cockpit = DEFAULT_HIDE_AUX_HUD_IN_COCKPIT
	telemetry_overlay_enabled = DEFAULT_TELEMETRY_OVERLAY_ENABLED
	abs_enabled = DEFAULT_ABS_ENABLED
	tcs_enabled = DEFAULT_TCS_ENABLED
	esc_enabled = DEFAULT_ESC_ENABLED
	hill_assist_enabled = DEFAULT_HILL_ASSIST_ENABLED
	auto_kneel_on_door = DEFAULT_AUTO_KNEEL_ON_DOOR
	passenger_count = DEFAULT_PASSENGER_COUNT
	luggage_mass_kg = DEFAULT_LUGGAGE_MASS_KG
	fuel_fill_ratio = DEFAULT_FUEL_FILL_RATIO
	bus_states = {DEFAULT_ACTIVE_BUS_ID: {"fuel_ratio": DEFAULT_FUEL_FILL_RATIO, "integrity_ratio": DEFAULT_INTEGRITY_RATIO}}
	onboarding_hints_done.clear()
	auto_cancel_blinker = DEFAULT_AUTO_CANCEL_BLINKER
	simulation_realism = DEFAULT_SIMULATION_REALISM
	realism_fuel_burn = DEFAULT_REALISM_FUEL_BURN
	realism_air_brake_overheat = DEFAULT_REALISM_AIR_BRAKE_OVERHEAT
	realism_traffic_fines = DEFAULT_REALISM_TRAFFIC_FINES
	steer_auto_center_speed = DEFAULT_STEER_AUTO_CENTER_SPEED
	pedal_sensitivity = DEFAULT_PEDAL_SENSITIVITY
	gyro_invert = DEFAULT_GYRO_INVERT
	gyro_zero_offset = DEFAULT_GYRO_ZERO_OFFSET
	speed_unit = DEFAULT_SPEED_UNIT
	hud_opacity = DEFAULT_HUD_OPACITY
	traffic_density = DEFAULT_TRAFFIC_DENSITY
	shadow_quality = DEFAULT_SHADOW_QUALITY
	draw_distance_mode = DEFAULT_DRAW_DISTANCE_MODE
	resolution_scale = get_platform_default_resolution_scale()
	resolution_scale_custom = false
	show_fps_counter = DEFAULT_SHOW_FPS_COUNTER
	dynamic_day_night_cycle = DEFAULT_DYNAMIC_DAY_NIGHT_CYCLE
	master_volume = DEFAULT_MASTER_VOLUME
	graphics_quality = get_platform_default_graphics_quality()
	anti_aliasing_mode = get_platform_default_anti_aliasing_mode()
	target_fps = DEFAULT_TARGET_FPS


func reset_settings_only() -> void:
	steer_position = DEFAULT_STEER_POSITION
	steer_sensitivity = DEFAULT_STEER_SENSITIVITY
	steer_auto_center_speed = DEFAULT_STEER_AUTO_CENTER_SPEED
	pedal_sensitivity = DEFAULT_PEDAL_SENSITIVITY
	gyro_invert = DEFAULT_GYRO_INVERT
	gyro_zero_offset = DEFAULT_GYRO_ZERO_OFFSET
	auto_cancel_blinker = DEFAULT_AUTO_CANCEL_BLINKER
	steering_mode = DEFAULT_STEERING_MODE
	gearbox_mode = DEFAULT_GEARBOX_MODE
	cockpit_seat_suspension = DEFAULT_COCKPIT_SEAT_SUSPENSION
	abs_enabled = DEFAULT_ABS_ENABLED
	tcs_enabled = DEFAULT_TCS_ENABLED
	esc_enabled = DEFAULT_ESC_ENABLED
	hill_assist_enabled = DEFAULT_HILL_ASSIST_ENABLED
	auto_kneel_on_door = DEFAULT_AUTO_KNEEL_ON_DOOR
	simulation_realism = DEFAULT_SIMULATION_REALISM
	realism_fuel_burn = DEFAULT_REALISM_FUEL_BURN
	realism_air_brake_overheat = DEFAULT_REALISM_AIR_BRAKE_OVERHEAT
	realism_traffic_fines = DEFAULT_REALISM_TRAFFIC_FINES
	speed_unit = DEFAULT_SPEED_UNIT
	mirrors_enabled = DEFAULT_MIRRORS_ENABLED
	right_pip_mirror_enabled = DEFAULT_RIGHT_PIP_MIRROR_ENABLED
	hide_aux_hud_in_cockpit = DEFAULT_HIDE_AUX_HUD_IN_COCKPIT
	telemetry_overlay_enabled = DEFAULT_TELEMETRY_OVERLAY_ENABLED
	hud_clean_mode = DEFAULT_HUD_CLEAN_MODE
	hud_scale = DEFAULT_HUD_SCALE
	hud_opacity = DEFAULT_HUD_OPACITY
	minimap_zoom = DEFAULT_MINIMAP_ZOOM
	traffic_density = DEFAULT_TRAFFIC_DENSITY
	graphics_quality = get_platform_default_graphics_quality()
	anti_aliasing_mode = get_platform_default_anti_aliasing_mode()
	shadow_quality = get_recommended_shadow_for_quality(graphics_quality)
	draw_distance_mode = DEFAULT_DRAW_DISTANCE_MODE
	resolution_scale = get_platform_default_resolution_scale()
	resolution_scale_custom = false
	show_fps_counter = DEFAULT_SHOW_FPS_COUNTER
	target_fps = DEFAULT_TARGET_FPS
	Engine.max_fps = target_fps
	master_volume = DEFAULT_MASTER_VOLUME
	engine_volume = DEFAULT_ENGINE_VOLUME
	sfx_volume = DEFAULT_SFX_VOLUME
	music_volume = DEFAULT_MUSIC_VOLUME
	music_track_mode = DEFAULT_MUSIC_TRACK_MODE
	ui_sfx_enabled = DEFAULT_UI_SFX_ENABLED
	selected_horn_idx = DEFAULT_SELECTED_HORN_IDX
	dynamic_day_night_cycle = DEFAULT_DYNAMIC_DAY_NIGHT_CYCLE
	departure_time_preset = DEFAULT_DEPARTURE_TIME_PRESET
	departure_weather_wet = DEFAULT_DEPARTURE_WEATHER_WET
	departure_zone_id = DEFAULT_DEPARTURE_ZONE_ID
	reset_seat_view_defaults()
	reset_mirror_angles_defaults("all")


func wipe_save_and_reset(save_path_override: String = "") -> bool:
	var target_path: String = save_path_override.strip_edges()
	if target_path.is_empty():
		target_path = GameConstants.SAVE_FILE_PATH
	if not target_path.begins_with("user://") or target_path.contains(".."):
		return false
	reset_to_defaults()
	Engine.max_fps = target_fps
	if FileAccess.file_exists(target_path):
		var abs_path: String = ProjectSettings.globalize_path(target_path)
		if not abs_path.is_empty():
			DirAccess.remove_absolute(abs_path)
	var ok: bool = save_profile_to(target_path)
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb != null:
		eb.emit_signal("player_profile_updated")
		eb.emit_signal("settings_changed")
	return ok


func apply_realism_preset(_preset: String) -> void:
	simulation_realism = "realistic"
	realism_fuel_burn = true
	realism_air_brake_overheat = true
	realism_traffic_fines = true


func sync_realism_preset_from_flags() -> String:
	simulation_realism = "realistic"
	realism_fuel_burn = true
	realism_air_brake_overheat = true
	realism_traffic_fines = true
	return "realistic"


func reset_seat_view_defaults() -> void:
	seat_offset_x_m = DEFAULT_SEAT_OFFSET_X_M
	seat_offset_y_m = DEFAULT_SEAT_OFFSET_Y_M
	seat_offset_z_m = DEFAULT_SEAT_OFFSET_Z_M
	seat_pitch_offset_deg = DEFAULT_SEAT_PITCH_OFFSET_DEG
	seat_fov_deg = DEFAULT_SEAT_FOV_DEG


func reset_mirror_angles_defaults(side: String = "all") -> void:
	var clean: String = side.strip_edges().to_lower()
	if clean == "left" or clean == "all":
		mirror_l_yaw_offset_deg = DEFAULT_MIRROR_YAW_OFFSET_DEG
		mirror_l_pitch_offset_deg = DEFAULT_MIRROR_PITCH_OFFSET_DEG
	if clean == "right" or clean == "all":
		mirror_r_yaw_offset_deg = DEFAULT_MIRROR_YAW_OFFSET_DEG
		mirror_r_pitch_offset_deg = DEFAULT_MIRROR_PITCH_OFFSET_DEG


func _ensure_bus_state_entry(bus_id: String = "") -> Dictionary:
	var bid: String = bus_id.strip_edges()
	if bid.is_empty():
		bid = active_bus_id if not active_bus_id.is_empty() else DEFAULT_ACTIVE_BUS_ID
	if not bus_states.has(bid) or not (bus_states[bid] is Dictionary):
		var init_fuel: float = clampf(_fuel_fill_ratio_backing if bid == active_bus_id else DEFAULT_FUEL_FILL_RATIO, 0.0, 1.0)
		bus_states[bid] = {"fuel_ratio": init_fuel, "integrity_ratio": DEFAULT_INTEGRITY_RATIO}
	return bus_states[bid] as Dictionary


func get_bus_fuel_ratio(bus_id: String = "") -> float:
	var entry: Dictionary = _ensure_bus_state_entry(bus_id)
	return clampf(float(entry.get("fuel_ratio", _fuel_fill_ratio_backing)), 0.0, 1.0)


func set_bus_fuel_ratio(ratio: float, bus_id: String = "") -> void:
	var clean_r: float = clampf(ratio, 0.0, 1.0)
	var bid: String = bus_id.strip_edges()
	if bid.is_empty():
		bid = active_bus_id if not active_bus_id.is_empty() else DEFAULT_ACTIVE_BUS_ID
	var entry: Dictionary = _ensure_bus_state_entry(bid)
	entry["fuel_ratio"] = clean_r
	bus_states[bid] = entry
	if bid == active_bus_id:
		_fuel_fill_ratio_backing = clean_r


func get_bus_integrity_ratio(bus_id: String = "") -> float:
	var entry: Dictionary = _ensure_bus_state_entry(bus_id)
	return clampf(float(entry.get("integrity_ratio", DEFAULT_INTEGRITY_RATIO)), 0.0, 1.0)


func set_bus_integrity_ratio(ratio: float, bus_id: String = "") -> void:
	var clean_r: float = clampf(ratio, 0.0, 1.0)
	var bid: String = bus_id.strip_edges()
	if bid.is_empty():
		bid = active_bus_id if not active_bus_id.is_empty() else DEFAULT_ACTIVE_BUS_ID
	var entry: Dictionary = _ensure_bus_state_entry(bid)
	entry["integrity_ratio"] = clean_r
	bus_states[bid] = entry


func is_realism_economy_active() -> bool:
	return true


func is_onboarding_hint_done(hint_id: String) -> bool:
	var clean: String = hint_id.strip_edges()
	return (not clean.is_empty()) and bool(onboarding_hints_done.get(clean, false))


func mark_onboarding_hint_done(hint_id: String, save_now: bool = true) -> void:
	var clean: String = hint_id.strip_edges()
	if clean.is_empty():
		return
	var already: bool = bool(onboarding_hints_done.get(clean, false))
	onboarding_hints_done[clean] = true
	if not already:
		if save_now:
			save_profile()
		var eb: Node = get_node_or_null("/root/EventBus")
		if eb != null and eb.has_signal("onboarding_hint_completed"):
			eb.emit_signal("onboarding_hint_completed", clean)


func reset_onboarding_hints() -> void:
	onboarding_hints_done.clear()


func load_profile() -> bool:
	return load_profile_from(GameConstants.SAVE_FILE_PATH)


func save_profile() -> bool:
	return save_profile_to(GameConstants.SAVE_FILE_PATH)


func load_profile_from(path: String) -> bool:
	var clean_path: String = path.strip_edges()
	if clean_path.is_empty() or not FileAccess.file_exists(clean_path):
		return false
	var f: FileAccess = FileAccess.open(clean_path, FileAccess.READ)
	if f == null:
		return false
	var raw_text: String = f.get_as_text()
	f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK:
		return false
	var parsed: Variant = parser.data
	if not (parsed is Dictionary):
		return false
	apply_from_dictionary(parsed as Dictionary)
	return true


func save_profile_to(path: String) -> bool:
	var clean_path: String = path.strip_edges()
	if clean_path.is_empty():
		return false
	var base_dir: String = clean_path.get_base_dir()
	if not base_dir.is_empty():
		var abs_dir: String = ProjectSettings.globalize_path(base_dir) if (base_dir.begins_with("user://") or base_dir.begins_with("res://")) else base_dir
		if not abs_dir.is_empty():
			DirAccess.make_dir_recursive_absolute(abs_dir)
	var f: FileAccess = FileAccess.open(clean_path, FileAccess.WRITE)
	if f == null:
		return false
	f.store_string(JSON.stringify(to_dictionary(), "\t"))
	f.close()
	return true


func to_dictionary() -> Dictionary:
	return _SerializerScript.to_dictionary(self)


func apply_from_dictionary(d: Dictionary) -> void:
	_SerializerScript.apply_from_dictionary(self, d)
