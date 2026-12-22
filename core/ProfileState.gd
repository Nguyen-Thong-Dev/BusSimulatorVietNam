extends Node

# Player Career, Fleet, Livery & Settings Persistence (Autoload: ProfileState)
# Single Source of Truth: docs/studio/TECH_CONTRACTS.md (Section 7)

const SAVE_VERSION: int = 1
const SHADER_CACHE_DIR_PATH: String = "user://shader_cache"
const SHADER_CACHE_VERSION_FILE: String = "user://shader_cache_version.txt"

const DEFAULT_BALANCE_VND: int = 25000000
const DEFAULT_ACTIVE_BUS_ID: String = "vn_sleeper_40"
const DEFAULT_ACTIVE_LIVERY_PATH: String = ""
const DEFAULT_STEERING_MODE: int = 0
const DEFAULT_GEARBOX_MODE: int = 0
const DEFAULT_MIRRORS_ENABLED: bool = true
const DEFAULT_COCKPIT_SEAT_SUSPENSION: bool = true
const DEFAULT_HIDE_AUX_HUD_IN_COCKPIT: bool = false
const DEFAULT_TELEMETRY_OVERLAY_ENABLED: bool = false
const DEFAULT_MASTER_VOLUME: float = 0.85
const DEFAULT_BUS_GRILLE_STYLE: String = "chrome"
const DEFAULT_BUS_SUN_VISOR_ENABLED: bool = true
const DEFAULT_BUS_LED_BOARD_ENABLED: bool = true
const DEFAULT_BUS_WHEEL_RIM_STYLE: String = "alcoa"
const DEFAULT_BUS_DASH_TRIM_STYLE: String = "wood"
const DEFAULT_GRAPHICS_QUALITY: String = "high"
const DEFAULT_TARGET_FPS: int = 60

const ALLOWED_GRILLE_STYLES: PackedStringArray = ["chrome", "sport"]
const ALLOWED_WHEEL_RIM_STYLES: PackedStringArray = ["alcoa", "standard"]
const ALLOWED_DASH_TRIM_STYLES: PackedStringArray = ["wood", "carbon"]

var balance_vnd: int = DEFAULT_BALANCE_VND
var owned_buses: Array[String] = [DEFAULT_ACTIVE_BUS_ID]
var active_bus_id: String = DEFAULT_ACTIVE_BUS_ID
var active_livery_path: String = DEFAULT_ACTIVE_LIVERY_PATH
var steering_mode: int = DEFAULT_STEERING_MODE
var gearbox_mode: int = DEFAULT_GEARBOX_MODE
var mirrors_enabled: bool = DEFAULT_MIRRORS_ENABLED
var cockpit_seat_suspension: bool = DEFAULT_COCKPIT_SEAT_SUSPENSION
var hide_aux_hud_in_cockpit: bool = DEFAULT_HIDE_AUX_HUD_IN_COCKPIT
var telemetry_overlay_enabled: bool = DEFAULT_TELEMETRY_OVERLAY_ENABLED
var master_volume: float = DEFAULT_MASTER_VOLUME
var bus_grille_style: String = DEFAULT_BUS_GRILLE_STYLE
var bus_sun_visor_enabled: bool = DEFAULT_BUS_SUN_VISOR_ENABLED
var bus_led_board_enabled: bool = DEFAULT_BUS_LED_BOARD_ENABLED
var bus_wheel_rim_style: String = DEFAULT_BUS_WHEEL_RIM_STYLE
var bus_dash_trim_style: String = DEFAULT_BUS_DASH_TRIM_STYLE
var graphics_quality: String = get_platform_default_graphics_quality()
var target_fps: int = DEFAULT_TARGET_FPS

var _shader_cache_cold_this_boot: bool = true


static func get_platform_default_graphics_quality() -> String:
	return "medium" if OS.has_feature("mobile") else DEFAULT_GRAPHICS_QUALITY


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
		ver = str(ProjectSettings.get_setting("application/config/version", "0.1.11")).strip_edges()
	if ver.is_empty():
		ver = "0.1.11"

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
	# Preserve subdirectories created at engine boot by ShaderRD (Main::setup2)
	# so ShaderRD::_save_to_cache() writes all newly pre-warmed .cache files cleanly.
	for sub_abs: String in child_dirs:
		_remove_dir_contents_recursive(sub_abs)
	for file_abs: String in child_files:
		DirAccess.remove_absolute(file_abs)


func reset_to_defaults() -> void:
	balance_vnd = DEFAULT_BALANCE_VND
	owned_buses = [DEFAULT_ACTIVE_BUS_ID]
	active_bus_id = DEFAULT_ACTIVE_BUS_ID
	active_livery_path = DEFAULT_ACTIVE_LIVERY_PATH
	steering_mode = DEFAULT_STEERING_MODE
	gearbox_mode = DEFAULT_GEARBOX_MODE
	mirrors_enabled = DEFAULT_MIRRORS_ENABLED
	cockpit_seat_suspension = DEFAULT_COCKPIT_SEAT_SUSPENSION
	hide_aux_hud_in_cockpit = DEFAULT_HIDE_AUX_HUD_IN_COCKPIT
	telemetry_overlay_enabled = DEFAULT_TELEMETRY_OVERLAY_ENABLED
	master_volume = DEFAULT_MASTER_VOLUME
	bus_grille_style = DEFAULT_BUS_GRILLE_STYLE
	bus_sun_visor_enabled = DEFAULT_BUS_SUN_VISOR_ENABLED
	bus_led_board_enabled = DEFAULT_BUS_LED_BOARD_ENABLED
	bus_wheel_rim_style = DEFAULT_BUS_WHEEL_RIM_STYLE
	bus_dash_trim_style = DEFAULT_BUS_DASH_TRIM_STYLE
	graphics_quality = get_platform_default_graphics_quality()
	target_fps = DEFAULT_TARGET_FPS


func get_bus_modular_config() -> Dictionary:
	return {
		"grille_style": bus_grille_style,
		"sun_visor_enabled": bus_sun_visor_enabled,
		"led_board_enabled": bus_led_board_enabled,
		"wheel_rim_style": bus_wheel_rim_style,
		"dash_trim_style": bus_dash_trim_style,
	}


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
		"balance_vnd": balance_vnd,
		"owned_buses": buses_export,
		"active_bus_id": active_bus_id,
		"active_livery_path": active_livery_path,
		"steering_mode": steering_mode,
		"gearbox_mode": gearbox_mode,
		"mirrors_enabled": mirrors_enabled,
		"cockpit_seat_suspension": cockpit_seat_suspension,
		"hide_aux_hud_in_cockpit": hide_aux_hud_in_cockpit,
		"telemetry_overlay_enabled": telemetry_overlay_enabled,
		"master_volume": master_volume,
		"bus_grille_style": bus_grille_style,
		"bus_sun_visor_enabled": bus_sun_visor_enabled,
		"bus_led_board_enabled": bus_led_board_enabled,
		"bus_wheel_rim_style": bus_wheel_rim_style,
		"bus_dash_trim_style": bus_dash_trim_style,
		"graphics_quality": graphics_quality,
		"target_fps": target_fps,
	}


func apply_from_dictionary(d: Dictionary) -> void:
	balance_vnd = _safe_int(d, "balance_vnd", DEFAULT_BALANCE_VND)

	var loaded_buses: Array[String] = []
	var raw_buses: Variant = d.get("owned_buses", null)
	if raw_buses is Array:
		for item: Variant in raw_buses:
			if typeof(item) == TYPE_STRING:
				var bus_id: String = (item as String).strip_edges()
				if not bus_id.is_empty() and not loaded_buses.has(bus_id):
					loaded_buses.append(bus_id)
	if loaded_buses.is_empty():
		loaded_buses.append(DEFAULT_ACTIVE_BUS_ID)
	owned_buses = loaded_buses

	var loaded_active_bus: String = _safe_string(d, "active_bus_id", DEFAULT_ACTIVE_BUS_ID).strip_edges()
	active_bus_id = loaded_active_bus if not loaded_active_bus.is_empty() else DEFAULT_ACTIVE_BUS_ID
	active_livery_path = _safe_string(d, "active_livery_path", DEFAULT_ACTIVE_LIVERY_PATH)
	steering_mode = clampi(
		_safe_int(d, "steering_mode", DEFAULT_STEERING_MODE),
		GameConstants.SteeringMode.WHEEL,
		GameConstants.SteeringMode.TILT_GYRO
	)
	gearbox_mode = clampi(
		_safe_int(d, "gearbox_mode", DEFAULT_GEARBOX_MODE),
		GameConstants.GearboxMode.AUTO,
		GameConstants.GearboxMode.MANUAL
	)
	mirrors_enabled = _safe_bool(d, "mirrors_enabled", DEFAULT_MIRRORS_ENABLED)
	cockpit_seat_suspension = _safe_bool(d, "cockpit_seat_suspension", DEFAULT_COCKPIT_SEAT_SUSPENSION)
	hide_aux_hud_in_cockpit = _safe_bool(d, "hide_aux_hud_in_cockpit", DEFAULT_HIDE_AUX_HUD_IN_COCKPIT)
	telemetry_overlay_enabled = _safe_bool(d, "telemetry_overlay_enabled", DEFAULT_TELEMETRY_OVERLAY_ENABLED)
	master_volume = clampf(_safe_float(d, "master_volume", DEFAULT_MASTER_VOLUME), 0.0, 1.0)

	var loaded_grille: String = _safe_string(d, "bus_grille_style", DEFAULT_BUS_GRILLE_STYLE).strip_edges().to_lower()
	bus_grille_style = loaded_grille if ALLOWED_GRILLE_STYLES.has(loaded_grille) else DEFAULT_BUS_GRILLE_STYLE
	bus_sun_visor_enabled = _safe_bool(d, "bus_sun_visor_enabled", DEFAULT_BUS_SUN_VISOR_ENABLED)
	bus_led_board_enabled = _safe_bool(d, "bus_led_board_enabled", DEFAULT_BUS_LED_BOARD_ENABLED)
	var loaded_rim: String = _safe_string(d, "bus_wheel_rim_style", DEFAULT_BUS_WHEEL_RIM_STYLE).strip_edges().to_lower()
	bus_wheel_rim_style = loaded_rim if ALLOWED_WHEEL_RIM_STYLES.has(loaded_rim) else DEFAULT_BUS_WHEEL_RIM_STYLE
	var loaded_dash_trim: String = _safe_string(d, "bus_dash_trim_style", DEFAULT_BUS_DASH_TRIM_STYLE).strip_edges().to_lower()
	bus_dash_trim_style = loaded_dash_trim if ALLOWED_DASH_TRIM_STYLES.has(loaded_dash_trim) else DEFAULT_BUS_DASH_TRIM_STYLE

	var loaded_quality: String = _safe_string(d, "graphics_quality", get_platform_default_graphics_quality()).strip_edges().to_lower()
	graphics_quality = loaded_quality if loaded_quality in ["low", "medium", "high"] else get_platform_default_graphics_quality()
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
