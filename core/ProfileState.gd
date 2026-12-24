extends Node

# Player Career, Fleet, Livery, Driving & Dynamic Load Persistence (Autoload: ProfileState)
# Single Source of Truth: docs/studio/TECH_CONTRACTS.md (Section 7, Section 12, Section 14 & Section 15)

const SAVE_VERSION: int = 3
const SHADER_CACHE_DIR_PATH: String = "user://shader_cache"
const SHADER_CACHE_VERSION_FILE: String = "user://shader_cache_version.txt"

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

var player_name: String = DEFAULT_PLAYER_NAME
var language: String = DEFAULT_LANGUAGE
var steer_position: String = DEFAULT_STEER_POSITION
var steer_sensitivity: float = DEFAULT_STEER_SENSITIVITY
var engine_volume: float = DEFAULT_ENGINE_VOLUME
var sfx_volume: float = DEFAULT_SFX_VOLUME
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
var fuel_fill_ratio: float = DEFAULT_FUEL_FILL_RATIO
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


static func sanitize_anti_aliasing_mode(mode: String, fallback_quality: String = "") -> String:
	var clean: String = mode.strip_edges().to_lower()
	if clean in [AA_MODE_OFF, AA_MODE_FXAA, AA_MODE_MSAA_2X, AA_MODE_MSAA_2X_FXAA]:
		return clean
	var fb_q: String = fallback_quality.strip_edges().to_lower()
	if fb_q.is_empty():
		fb_q = get_platform_default_graphics_quality()
	return get_recommended_aa_for_quality(fb_q)


func _ready() -> void:
	var pre_existing_cache_files: int = count_persisted_shader_cache_files()
	var purged: bool = ensure_shader_cache_version_currency()
	_shader_cache_cold_this_boot = purged or (pre_existing_cache_files < 30)
	load_profile()


func was_shader_cache_cold_on_boot() -> bool:
	return _shader_cache_cold_this_boot


func count_persisted_shader_cache_files(cache_dir_override: String = "") -> int:
	var raw_cache_dir: String = cache_dir_override.strip_edges()
	var cache_dir: String = (raw_cache_dir if not raw_cache_dir.is_empty() else SHADER_CACHE_DIR_PATH).replace("\\", "/")
	if not cache_dir.begins_with("user://") or cache_dir.contains(".."):
		return 0
	var abs_cache_dir: String = ProjectSettings.globalize_path(cache_dir)
	if abs_cache_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_cache_dir):
		return 0
	return _count_cache_files_recursive(abs_cache_dir)


func _count_cache_files_recursive(abs_dir: String) -> int:
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return 0
	da.include_navigational = false
	da.include_hidden = true
	var count: int = 0
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					count += _count_cache_files_recursive(child_abs)
				elif entry.to_lower().ends_with(".cache"):
					count += 1
			entry = da.get_next()
		da.list_dir_end()
	return count


func ensure_shader_cache_version_currency(
	target_version: String = "",
	cache_dir_override: String = "",
	stamp_file_override: String = ""
) -> bool:
	var ver: String = target_version.strip_edges()
	if ver.is_empty():
		ver = str(ProjectSettings.get_setting("application/config/version", "0.1.20")).strip_edges()
	if ver.is_empty():
		ver = "0.1.20"

	var raw_cache_dir: String = cache_dir_override.strip_edges()
	var cache_dir: String = (raw_cache_dir if not raw_cache_dir.is_empty() else SHADER_CACHE_DIR_PATH).replace("\\", "/")
	if not cache_dir.begins_with("user://") or cache_dir.contains(".."):
		push_warning("[ProfileState] Rejected unsafe shader_cache path: %s" % cache_dir)
		return false
	var cache_rel: String = cache_dir.trim_prefix("user://").trim_suffix("/").strip_edges()
	if cache_rel.is_empty():
		push_warning("[ProfileState] Rejected root user:// as shader_cache path")
		return false

	var raw_stamp_file: String = stamp_file_override.strip_edges()
	var stamp_file: String = (raw_stamp_file if not raw_stamp_file.is_empty() else SHADER_CACHE_VERSION_FILE).replace("\\", "/")
	if not stamp_file.begins_with("user://") or stamp_file.contains(".."):
		push_warning("[ProfileState] Rejected unsafe shader_cache stamp file: %s" % stamp_file)
		return false
	var stamp_rel: String = stamp_file.trim_prefix("user://").trim_suffix("/").strip_edges()
	if stamp_rel.is_empty():
		push_warning("[ProfileState] Rejected empty shader_cache stamp filename")
		return false

	if FileAccess.file_exists(stamp_file):
		var f_read: FileAccess = FileAccess.open(stamp_file, FileAccess.READ)
		if f_read != null:
			var current_ver: String = f_read.get_as_text().strip_edges()
			f_read.close()
			if current_ver == ver:
				return false

	var abs_cache_dir: String = ProjectSettings.globalize_path(cache_dir)
	if not abs_cache_dir.is_empty() and DirAccess.dir_exists_absolute(abs_cache_dir):
		_remove_dir_contents_recursive(abs_cache_dir)

	var stamp_base_dir: String = stamp_file.get_base_dir()
	if not stamp_base_dir.is_empty():
		var abs_stamp_dir: String = ProjectSettings.globalize_path(stamp_base_dir)
		if not abs_stamp_dir.is_empty():
			DirAccess.make_dir_recursive_absolute(abs_stamp_dir)

	var f_write: FileAccess = FileAccess.open(stamp_file, FileAccess.WRITE)
	if f_write == null:
		return false
	f_write.store_string(ver)
	f_write.close()
	return true


func _remove_dir_contents_recursive(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var child_dirs: Array[String] = []
	var child_files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					child_dirs.append(child_abs)
				else:
					child_files.append(child_abs)
			entry = da.get_next()
		da.list_dir_end()
	for sub_abs: String in child_dirs:
		_remove_dir_contents_recursive(sub_abs)
	for file_abs: String in child_files:
		DirAccess.remove_absolute(file_abs)


func reset_to_defaults() -> void:
	player_name = DEFAULT_PLAYER_NAME
	language = DEFAULT_LANGUAGE
	steer_position = DEFAULT_STEER_POSITION
	steer_sensitivity = DEFAULT_STEER_SENSITIVITY
	engine_volume = DEFAULT_ENGINE_VOLUME
	sfx_volume = DEFAULT_SFX_VOLUME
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
	master_volume = DEFAULT_MASTER_VOLUME
	graphics_quality = get_platform_default_graphics_quality()
	anti_aliasing_mode = get_platform_default_anti_aliasing_mode()
	target_fps = DEFAULT_TARGET_FPS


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
	var buses_export: Array = []
	for bus_id: String in owned_buses:
		buses_export.append(bus_id)
	return {
		"save_version": SAVE_VERSION,
		"player_name": player_name,
		"language": language,
		"steer_position": steer_position,
		"steer_sensitivity": steer_sensitivity,
		"engine_volume": engine_volume,
		"sfx_volume": sfx_volume,
		"ui_sfx_enabled": ui_sfx_enabled,
		"hud_clean_mode": hud_clean_mode,
		"hud_scale": hud_scale,
		"minimap_zoom": minimap_zoom,
		"selected_horn_idx": selected_horn_idx,
		"departure_time_preset": departure_time_preset,
		"departure_weather_wet": departure_weather_wet,
		"departure_zone_id": departure_zone_id,
		"seat_offset_x_m": seat_offset_x_m,
		"seat_offset_y_m": seat_offset_y_m,
		"seat_offset_z_m": seat_offset_z_m,
		"seat_pitch_offset_deg": seat_pitch_offset_deg,
		"seat_fov_deg": seat_fov_deg,
		"mirror_l_yaw_offset_deg": mirror_l_yaw_offset_deg,
		"mirror_l_pitch_offset_deg": mirror_l_pitch_offset_deg,
		"mirror_r_yaw_offset_deg": mirror_r_yaw_offset_deg,
		"mirror_r_pitch_offset_deg": mirror_r_pitch_offset_deg,
		"balance_vnd": balance_vnd,
		"owned_buses": buses_export,
		"active_bus_id": active_bus_id,
		"active_livery_path": active_livery_path,
		"steering_mode": steering_mode,
		"gearbox_mode": gearbox_mode,
		"mirrors_enabled": mirrors_enabled,
		"right_pip_mirror_enabled": right_pip_mirror_enabled,
		"cockpit_seat_suspension": cockpit_seat_suspension,
		"hide_aux_hud_in_cockpit": hide_aux_hud_in_cockpit,
		"telemetry_overlay_enabled": telemetry_overlay_enabled,
		"abs_enabled": abs_enabled,
		"tcs_enabled": tcs_enabled,
		"esc_enabled": esc_enabled,
		"hill_assist_enabled": hill_assist_enabled,
		"auto_kneel_on_door": auto_kneel_on_door,
		"passenger_count": passenger_count,
		"luggage_mass_kg": luggage_mass_kg,
		"fuel_fill_ratio": fuel_fill_ratio,
		"master_volume": master_volume,
		"graphics_quality": graphics_quality,
		"anti_aliasing_mode": anti_aliasing_mode,
		"target_fps": target_fps,
	}


func apply_from_dictionary(d: Dictionary) -> void:
	var loaded_name: String = _safe_string(d, "player_name", DEFAULT_PLAYER_NAME).strip_edges()
	if loaded_name.is_empty():
		loaded_name = DEFAULT_PLAYER_NAME
	elif loaded_name.length() > 24:
		loaded_name = loaded_name.substr(0, 24)
	player_name = loaded_name

	var loaded_lang: String = _safe_string(d, "language", DEFAULT_LANGUAGE).strip_edges().to_lower()
	language = loaded_lang if loaded_lang in ["vi", "en"] else DEFAULT_LANGUAGE

	var loaded_pos: String = _safe_string(d, "steer_position", DEFAULT_STEER_POSITION).strip_edges().to_lower()
	steer_position = loaded_pos if loaded_pos in ["left", "right"] else DEFAULT_STEER_POSITION

	steer_sensitivity = clampf(_safe_float(d, "steer_sensitivity", DEFAULT_STEER_SENSITIVITY), 0.10, 1.00)
	engine_volume = clampf(_safe_float(d, "engine_volume", DEFAULT_ENGINE_VOLUME), 0.0, 1.0)
	sfx_volume = clampf(_safe_float(d, "sfx_volume", DEFAULT_SFX_VOLUME), 0.0, 1.0)
	ui_sfx_enabled = _safe_bool(d, "ui_sfx_enabled", DEFAULT_UI_SFX_ENABLED)
	hud_clean_mode = _safe_bool(d, "hud_clean_mode", DEFAULT_HUD_CLEAN_MODE)
	hud_scale = clampf(_safe_float(d, "hud_scale", DEFAULT_HUD_SCALE), 0.80, 1.30)
	minimap_zoom = clampf(_safe_float(d, "minimap_zoom", DEFAULT_MINIMAP_ZOOM), 0.60, 1.80)
	selected_horn_idx = clampi(_safe_int(d, "selected_horn_idx", DEFAULT_SELECTED_HORN_IDX), 0, 2)
	departure_time_preset = clampi(_safe_int(d, "departure_time_preset", DEFAULT_DEPARTURE_TIME_PRESET), GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	departure_weather_wet = _safe_bool(d, "departure_weather_wet", DEFAULT_DEPARTURE_WEATHER_WET)
	var loaded_zone: String = _safe_string(d, "departure_zone_id", DEFAULT_DEPARTURE_ZONE_ID).strip_edges().to_lower()
	departure_zone_id = loaded_zone if loaded_zone in ["yard", "bumps", "mountain", "highway"] else DEFAULT_DEPARTURE_ZONE_ID
	seat_offset_x_m = clampf(_safe_float(d, "seat_offset_x_m", DEFAULT_SEAT_OFFSET_X_M), -GameConstants.SEAT_OFFSET_X_MAX_M, GameConstants.SEAT_OFFSET_X_MAX_M)
	seat_offset_y_m = clampf(_safe_float(d, "seat_offset_y_m", DEFAULT_SEAT_OFFSET_Y_M), -GameConstants.SEAT_OFFSET_Y_MAX_M, GameConstants.SEAT_OFFSET_Y_MAX_M)
	seat_offset_z_m = clampf(_safe_float(d, "seat_offset_z_m", DEFAULT_SEAT_OFFSET_Z_M), -GameConstants.SEAT_OFFSET_Z_MAX_M, GameConstants.SEAT_OFFSET_Z_MAX_M)
	seat_pitch_offset_deg = clampf(_safe_float(d, "seat_pitch_offset_deg", DEFAULT_SEAT_PITCH_OFFSET_DEG), -GameConstants.SEAT_PITCH_OFFSET_MAX_DEG, GameConstants.SEAT_PITCH_OFFSET_MAX_DEG)
	seat_fov_deg = clampf(_safe_float(d, "seat_fov_deg", DEFAULT_SEAT_FOV_DEG), GameConstants.SEAT_FOV_MIN_DEG, GameConstants.SEAT_FOV_MAX_DEG)
	mirror_l_yaw_offset_deg = clampf(_safe_float(d, "mirror_l_yaw_offset_deg", DEFAULT_MIRROR_YAW_OFFSET_DEG), -GameConstants.MIRROR_YAW_OFFSET_MAX_DEG, GameConstants.MIRROR_YAW_OFFSET_MAX_DEG)
	mirror_l_pitch_offset_deg = clampf(_safe_float(d, "mirror_l_pitch_offset_deg", DEFAULT_MIRROR_PITCH_OFFSET_DEG), -GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG, GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG)
	mirror_r_yaw_offset_deg = clampf(_safe_float(d, "mirror_r_yaw_offset_deg", DEFAULT_MIRROR_YAW_OFFSET_DEG), -GameConstants.MIRROR_YAW_OFFSET_MAX_DEG, GameConstants.MIRROR_YAW_OFFSET_MAX_DEG)
	mirror_r_pitch_offset_deg = clampf(_safe_float(d, "mirror_r_pitch_offset_deg", DEFAULT_MIRROR_PITCH_OFFSET_DEG), -GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG, GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG)

	balance_vnd = maxi(_safe_int(d, "balance_vnd", DEFAULT_BALANCE_VND), 0)

	var loaded_buses: Array[String] = []
	var raw_buses: Variant = d.get("owned_buses", null)
	if raw_buses is Array:
		for item: Variant in raw_buses:
			if typeof(item) == TYPE_STRING:
				var bus_id: String = (item as String).strip_edges()
				if not bus_id.is_empty() and not loaded_buses.has(bus_id):
					loaded_buses.append(bus_id)
	if not loaded_buses.has(DEFAULT_ACTIVE_BUS_ID):
		loaded_buses.insert(0, DEFAULT_ACTIVE_BUS_ID)
	owned_buses = loaded_buses

	var loaded_active_bus: String = _safe_string(d, "active_bus_id", DEFAULT_ACTIVE_BUS_ID).strip_edges()
	# Migrate legacy/removed bus IDs cleanly onto the official primary bus (vn_bluesky_45)
	if loaded_active_bus.is_empty() or loaded_active_bus == "vn_sleeper_40":
		active_bus_id = DEFAULT_ACTIVE_BUS_ID
	else:
		active_bus_id = loaded_active_bus

	var loaded_livery: String = _safe_string(d, "active_livery_path", DEFAULT_ACTIVE_LIVERY_PATH).strip_edges()
	if loaded_livery.is_empty() or loaded_livery.contains("vn_sleeper_40"):
		active_livery_path = DEFAULT_ACTIVE_LIVERY_PATH
	else:
		active_livery_path = loaded_livery

	steering_mode = clampi(_safe_int(d, "steering_mode", DEFAULT_STEERING_MODE), GameConstants.SteeringMode.WHEEL, GameConstants.SteeringMode.TILT_GYRO)
	gearbox_mode = clampi(_safe_int(d, "gearbox_mode", DEFAULT_GEARBOX_MODE), GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	mirrors_enabled = _safe_bool(d, "mirrors_enabled", DEFAULT_MIRRORS_ENABLED)
	right_pip_mirror_enabled = _safe_bool(d, "right_pip_mirror_enabled", DEFAULT_RIGHT_PIP_MIRROR_ENABLED)
	cockpit_seat_suspension = _safe_bool(d, "cockpit_seat_suspension", DEFAULT_COCKPIT_SEAT_SUSPENSION)
	hide_aux_hud_in_cockpit = _safe_bool(d, "hide_aux_hud_in_cockpit", DEFAULT_HIDE_AUX_HUD_IN_COCKPIT)
	telemetry_overlay_enabled = _safe_bool(d, "telemetry_overlay_enabled", DEFAULT_TELEMETRY_OVERLAY_ENABLED)
	abs_enabled = _safe_bool(d, "abs_enabled", DEFAULT_ABS_ENABLED)
	tcs_enabled = _safe_bool(d, "tcs_enabled", DEFAULT_TCS_ENABLED)
	esc_enabled = _safe_bool(d, "esc_enabled", DEFAULT_ESC_ENABLED)
	hill_assist_enabled = _safe_bool(d, "hill_assist_enabled", DEFAULT_HILL_ASSIST_ENABLED)
	auto_kneel_on_door = _safe_bool(d, "auto_kneel_on_door", DEFAULT_AUTO_KNEEL_ON_DOOR)
	passenger_count = clampi(_safe_int(d, "passenger_count", DEFAULT_PASSENGER_COUNT), 0, 45)
	luggage_mass_kg = clampf(_safe_float(d, "luggage_mass_kg", DEFAULT_LUGGAGE_MASS_KG), 0.0, 900.0)
	fuel_fill_ratio = clampf(_safe_float(d, "fuel_fill_ratio", DEFAULT_FUEL_FILL_RATIO), 0.05, 1.0)
	master_volume = clampf(_safe_float(d, "master_volume", DEFAULT_MASTER_VOLUME), 0.0, 1.0)

	var loaded_quality: String = _safe_string(d, "graphics_quality", get_platform_default_graphics_quality()).strip_edges().to_lower()
	graphics_quality = loaded_quality if loaded_quality in ["low", "medium", "high"] else get_platform_default_graphics_quality()
	anti_aliasing_mode = sanitize_anti_aliasing_mode(_safe_string(d, "anti_aliasing_mode", ""), graphics_quality)
	target_fps = clampi(_safe_int(d, "target_fps", DEFAULT_TARGET_FPS), 30, 120)


func _safe_int(d: Dictionary, key: String, default_val: int) -> int:
	if not d.has(key):
		return default_val
	var v: Variant = d[key]
	match typeof(v):
		TYPE_INT:
			return int(v)
		TYPE_FLOAT:
			var fv: float = float(v)
			return int(round(fv)) if is_finite(fv) else default_val
		TYPE_STRING:
			var sv: String = (v as String).strip_edges()
			return sv.to_int() if sv.is_valid_int() else default_val
		_:
			return default_val


func _safe_float(d: Dictionary, key: String, default_val: float) -> float:
	if not d.has(key):
		return default_val
	var v: Variant = d[key]
	match typeof(v):
		TYPE_FLOAT:
			var fv: float = float(v)
			return fv if is_finite(fv) else default_val
		TYPE_INT:
			return float(v)
		TYPE_STRING:
			var sv: String = (v as String).strip_edges()
			if sv.is_valid_float():
				var parsed_f: float = sv.to_float()
				return parsed_f if is_finite(parsed_f) else default_val
			return default_val
		_:
			return default_val


func _safe_bool(d: Dictionary, key: String, default_val: bool) -> bool:
	if not d.has(key):
		return default_val
	var v: Variant = d[key]
	if typeof(v) == TYPE_BOOL:
		return bool(v)
	return default_val


func _safe_string(d: Dictionary, key: String, default_val: String) -> String:
	if not d.has(key):
		return default_val
	var v: Variant = d[key]
	if typeof(v) == TYPE_STRING:
		return v as String
	return default_val
