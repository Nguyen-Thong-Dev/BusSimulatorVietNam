extends RefCounted

# ProfileState Dictionary Serialization, Deserialization & Type-Safe Sanitizers (v0.1.26 — ADR-0007)
# Keeps core/ProfileState.gd comfortably below the 800-line ceiling while preserving 100%
# SAVE_VERSION = 3 roundtrip & legacy v1/v2 backward-compatibility parity.


static func to_dictionary(ps: Node) -> Dictionary:
	var buses_export: Array = []
	for bus_id: String in ps.owned_buses:
		buses_export.append(bus_id)
	var hints_export: Dictionary = {}
	if ps.onboarding_hints_done is Dictionary:
		for hk: Variant in (ps.onboarding_hints_done as Dictionary).keys():
			var h_id: String = str(hk).strip_edges()
			if not h_id.is_empty() and bool((ps.onboarding_hints_done as Dictionary)[hk]):
				hints_export[h_id] = true
	return {
		"save_version": ps.SAVE_VERSION,
		"player_name": ps.player_name,
		"language": ps.language,
		"steer_position": ps.steer_position,
		"steer_sensitivity": ps.steer_sensitivity,
		"engine_volume": ps.engine_volume,
		"sfx_volume": ps.sfx_volume,
		"music_volume": ps.music_volume,
		"music_track_mode": ps.music_track_mode,
		"ui_sfx_enabled": ps.ui_sfx_enabled,
		"hud_clean_mode": ps.hud_clean_mode,
		"hud_scale": ps.hud_scale,
		"minimap_zoom": ps.minimap_zoom,
		"selected_horn_idx": ps.selected_horn_idx,
		"departure_time_preset": ps.departure_time_preset,
		"departure_weather_wet": ps.departure_weather_wet,
		"departure_zone_id": ps.departure_zone_id,
		"seat_offset_x_m": ps.seat_offset_x_m,
		"seat_offset_y_m": ps.seat_offset_y_m,
		"seat_offset_z_m": ps.seat_offset_z_m,
		"seat_pitch_offset_deg": ps.seat_pitch_offset_deg,
		"seat_fov_deg": ps.seat_fov_deg,
		"mirror_l_yaw_offset_deg": ps.mirror_l_yaw_offset_deg,
		"mirror_l_pitch_offset_deg": ps.mirror_l_pitch_offset_deg,
		"mirror_r_yaw_offset_deg": ps.mirror_r_yaw_offset_deg,
		"mirror_r_pitch_offset_deg": ps.mirror_r_pitch_offset_deg,
		"balance_vnd": ps.balance_vnd,
		"owned_buses": buses_export,
		"active_bus_id": ps.active_bus_id,
		"active_livery_path": ps.active_livery_path,
		"steering_mode": ps.steering_mode,
		"gearbox_mode": ps.gearbox_mode,
		"mirrors_enabled": ps.mirrors_enabled,
		"right_pip_mirror_enabled": ps.right_pip_mirror_enabled,
		"cockpit_seat_suspension": ps.cockpit_seat_suspension,
		"hide_aux_hud_in_cockpit": ps.hide_aux_hud_in_cockpit,
		"telemetry_overlay_enabled": ps.telemetry_overlay_enabled,
		"abs_enabled": ps.abs_enabled,
		"tcs_enabled": ps.tcs_enabled,
		"esc_enabled": ps.esc_enabled,
		"hill_assist_enabled": ps.hill_assist_enabled,
		"auto_kneel_on_door": ps.auto_kneel_on_door,
		"passenger_count": ps.passenger_count,
		"luggage_mass_kg": ps.luggage_mass_kg,
		"fuel_fill_ratio": ps.fuel_fill_ratio,
		"bus_states": (ps.bus_states as Dictionary).duplicate(true),
		"onboarding_hints_done": hints_export,
		"auto_cancel_blinker": ps.auto_cancel_blinker,
		"simulation_realism": ps.simulation_realism,
		"realism_fuel_burn": ps.realism_fuel_burn,
		"realism_air_brake_overheat": ps.realism_air_brake_overheat,
		"realism_traffic_fines": ps.realism_traffic_fines,
		"steer_auto_center_speed": ps.steer_auto_center_speed,
		"pedal_sensitivity": ps.pedal_sensitivity,
		"gyro_invert": ps.gyro_invert,
		"gyro_zero_offset": ps.gyro_zero_offset,
		"speed_unit": ps.speed_unit,
		"hud_opacity": ps.hud_opacity,
		"traffic_density": ps.traffic_density,
		"shadow_quality": ps.shadow_quality,
		"draw_distance_mode": ps.draw_distance_mode,
		"resolution_scale": ps.resolution_scale,
		"resolution_scale_custom": ps.resolution_scale_custom,
		"show_fps_counter": ps.show_fps_counter,
		"dynamic_day_night_cycle": ps.dynamic_day_night_cycle,
		"master_volume": ps.master_volume,
		"graphics_quality": ps.graphics_quality,
		"anti_aliasing_mode": ps.anti_aliasing_mode,
		"target_fps": ps.target_fps,
	}


static func apply_from_dictionary(ps: Node, d: Dictionary) -> void:
	var loaded_name: String = safe_string(d, "player_name", ps.DEFAULT_PLAYER_NAME).strip_edges()
	if loaded_name.is_empty():
		loaded_name = ps.DEFAULT_PLAYER_NAME
	elif loaded_name.length() > 24:
		loaded_name = loaded_name.substr(0, 24)
	ps.player_name = loaded_name

	var loaded_lang: String = safe_string(d, "language", ps.DEFAULT_LANGUAGE).strip_edges().to_lower()
	ps.language = loaded_lang if loaded_lang in ["vi", "en"] else ps.DEFAULT_LANGUAGE

	var loaded_pos: String = safe_string(d, "steer_position", ps.DEFAULT_STEER_POSITION).strip_edges().to_lower()
	ps.steer_position = loaded_pos if loaded_pos in ["left", "right"] else ps.DEFAULT_STEER_POSITION

	ps.steer_sensitivity = clampf(safe_float(d, "steer_sensitivity", ps.DEFAULT_STEER_SENSITIVITY), 0.10, 1.00)
	ps.engine_volume = clampf(safe_float(d, "engine_volume", ps.DEFAULT_ENGINE_VOLUME), 0.0, 1.0)
	ps.sfx_volume = clampf(safe_float(d, "sfx_volume", ps.DEFAULT_SFX_VOLUME), 0.0, 1.0)
	ps.music_volume = clampf(safe_float(d, "music_volume", ps.DEFAULT_MUSIC_VOLUME), 0.0, 1.0)
	var loaded_bgm: String = safe_string(d, "music_track_mode", ps.DEFAULT_MUSIC_TRACK_MODE).strip_edges().to_lower()
	ps.music_track_mode = loaded_bgm if loaded_bgm in ["shuffle", "track_1", "track_2", "track_3"] else ps.DEFAULT_MUSIC_TRACK_MODE
	ps.ui_sfx_enabled = safe_bool(d, "ui_sfx_enabled", ps.DEFAULT_UI_SFX_ENABLED)
	ps.hud_clean_mode = safe_bool(d, "hud_clean_mode", ps.DEFAULT_HUD_CLEAN_MODE)
	ps.hud_scale = clampf(safe_float(d, "hud_scale", ps.DEFAULT_HUD_SCALE), 0.80, 1.30)
	ps.minimap_zoom = clampf(safe_float(d, "minimap_zoom", ps.DEFAULT_MINIMAP_ZOOM), 0.60, 1.80)
	ps.selected_horn_idx = clampi(safe_int(d, "selected_horn_idx", ps.DEFAULT_SELECTED_HORN_IDX), 0, 2)
	ps.departure_time_preset = clampi(safe_int(d, "departure_time_preset", ps.DEFAULT_DEPARTURE_TIME_PRESET), GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	ps.departure_weather_wet = safe_bool(d, "departure_weather_wet", ps.DEFAULT_DEPARTURE_WEATHER_WET)
	var loaded_zone: String = safe_string(d, "departure_zone_id", ps.DEFAULT_DEPARTURE_ZONE_ID).strip_edges().to_lower()
	ps.departure_zone_id = loaded_zone if _is_valid_zone_id(loaded_zone) else ps.DEFAULT_DEPARTURE_ZONE_ID
	ps.seat_offset_x_m = clampf(safe_float(d, "seat_offset_x_m", ps.DEFAULT_SEAT_OFFSET_X_M), -GameConstants.SEAT_OFFSET_X_MAX_M, GameConstants.SEAT_OFFSET_X_MAX_M)
	ps.seat_offset_y_m = clampf(safe_float(d, "seat_offset_y_m", ps.DEFAULT_SEAT_OFFSET_Y_M), -GameConstants.SEAT_OFFSET_Y_MAX_M, GameConstants.SEAT_OFFSET_Y_MAX_M)
	ps.seat_offset_z_m = clampf(safe_float(d, "seat_offset_z_m", ps.DEFAULT_SEAT_OFFSET_Z_M), -GameConstants.SEAT_OFFSET_Z_MAX_M, GameConstants.SEAT_OFFSET_Z_MAX_M)
	ps.seat_pitch_offset_deg = clampf(safe_float(d, "seat_pitch_offset_deg", ps.DEFAULT_SEAT_PITCH_OFFSET_DEG), -GameConstants.SEAT_PITCH_OFFSET_MAX_DEG, GameConstants.SEAT_PITCH_OFFSET_MAX_DEG)
	ps.seat_fov_deg = clampf(safe_float(d, "seat_fov_deg", ps.DEFAULT_SEAT_FOV_DEG), GameConstants.SEAT_FOV_MIN_DEG, GameConstants.SEAT_FOV_MAX_DEG)
	ps.mirror_l_yaw_offset_deg = clampf(safe_float(d, "mirror_l_yaw_offset_deg", ps.DEFAULT_MIRROR_YAW_OFFSET_DEG), -GameConstants.MIRROR_YAW_OFFSET_MAX_DEG, GameConstants.MIRROR_YAW_OFFSET_MAX_DEG)
	ps.mirror_l_pitch_offset_deg = clampf(safe_float(d, "mirror_l_pitch_offset_deg", ps.DEFAULT_MIRROR_PITCH_OFFSET_DEG), -GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG, GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG)
	ps.mirror_r_yaw_offset_deg = clampf(safe_float(d, "mirror_r_yaw_offset_deg", ps.DEFAULT_MIRROR_YAW_OFFSET_DEG), -GameConstants.MIRROR_YAW_OFFSET_MAX_DEG, GameConstants.MIRROR_YAW_OFFSET_MAX_DEG)
	ps.mirror_r_pitch_offset_deg = clampf(safe_float(d, "mirror_r_pitch_offset_deg", ps.DEFAULT_MIRROR_PITCH_OFFSET_DEG), -GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG, GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG)

	ps.balance_vnd = maxi(safe_int(d, "balance_vnd", ps.DEFAULT_BALANCE_VND), 0)

	var loaded_buses: Array[String] = []
	var raw_buses: Variant = d.get("owned_buses", null)
	if raw_buses is Array:
		for item: Variant in raw_buses:
			if typeof(item) == TYPE_STRING:
				var bus_id: String = (item as String).strip_edges()
				if not bus_id.is_empty() and not loaded_buses.has(bus_id):
					loaded_buses.append(bus_id)
	if not loaded_buses.has(ps.DEFAULT_ACTIVE_BUS_ID):
		loaded_buses.insert(0, ps.DEFAULT_ACTIVE_BUS_ID)
	ps.owned_buses = loaded_buses

	var loaded_active_bus: String = safe_string(d, "active_bus_id", ps.DEFAULT_ACTIVE_BUS_ID).strip_edges()
	if loaded_active_bus.is_empty() or loaded_active_bus == "vn_sleeper_40":
		ps.active_bus_id = ps.DEFAULT_ACTIVE_BUS_ID
	else:
		ps.active_bus_id = loaded_active_bus

	var loaded_livery: String = safe_string(d, "active_livery_path", ps.DEFAULT_ACTIVE_LIVERY_PATH).strip_edges()
	if loaded_livery.is_empty() or loaded_livery.contains("vn_sleeper_40"):
		ps.active_livery_path = ps.DEFAULT_ACTIVE_LIVERY_PATH
	else:
		ps.active_livery_path = loaded_livery

	ps.steering_mode = clampi(safe_int(d, "steering_mode", ps.DEFAULT_STEERING_MODE), GameConstants.SteeringMode.WHEEL, GameConstants.SteeringMode.TILT_GYRO)
	ps.gearbox_mode = clampi(safe_int(d, "gearbox_mode", ps.DEFAULT_GEARBOX_MODE), GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	ps.mirrors_enabled = safe_bool(d, "mirrors_enabled", ps.DEFAULT_MIRRORS_ENABLED)
	ps.right_pip_mirror_enabled = safe_bool(d, "right_pip_mirror_enabled", ps.DEFAULT_RIGHT_PIP_MIRROR_ENABLED)
	ps.cockpit_seat_suspension = safe_bool(d, "cockpit_seat_suspension", ps.DEFAULT_COCKPIT_SEAT_SUSPENSION)
	ps.hide_aux_hud_in_cockpit = safe_bool(d, "hide_aux_hud_in_cockpit", ps.DEFAULT_HIDE_AUX_HUD_IN_COCKPIT)
	ps.telemetry_overlay_enabled = safe_bool(d, "telemetry_overlay_enabled", ps.DEFAULT_TELEMETRY_OVERLAY_ENABLED)
	ps.abs_enabled = safe_bool(d, "abs_enabled", ps.DEFAULT_ABS_ENABLED)
	ps.tcs_enabled = safe_bool(d, "tcs_enabled", ps.DEFAULT_TCS_ENABLED)
	ps.esc_enabled = safe_bool(d, "esc_enabled", ps.DEFAULT_ESC_ENABLED)
	ps.hill_assist_enabled = safe_bool(d, "hill_assist_enabled", ps.DEFAULT_HILL_ASSIST_ENABLED)
	ps.auto_kneel_on_door = safe_bool(d, "auto_kneel_on_door", ps.DEFAULT_AUTO_KNEEL_ON_DOOR)
	ps.passenger_count = clampi(safe_int(d, "passenger_count", ps.DEFAULT_PASSENGER_COUNT), 0, 45)
	ps.luggage_mass_kg = clampf(safe_float(d, "luggage_mass_kg", ps.DEFAULT_LUGGAGE_MASS_KG), 0.0, 900.0)
	ps._fuel_fill_ratio_backing = clampf(safe_float(d, "fuel_fill_ratio", ps.DEFAULT_FUEL_FILL_RATIO), 0.0, 1.0)
	(ps.bus_states as Dictionary).clear()
	var raw_bs: Variant = d.get("bus_states", null)
	if raw_bs is Dictionary:
		for bk: Variant in (raw_bs as Dictionary).keys():
			var bid: String = str(bk).strip_edges()
			var bv: Variant = (raw_bs as Dictionary)[bk]
			if not bid.is_empty() and bv is Dictionary:
				var bd: Dictionary = bv as Dictionary
				ps.bus_states[bid] = {
					"fuel_ratio": clampf(safe_float(bd, "fuel_ratio", ps.DEFAULT_FUEL_FILL_RATIO), 0.0, 1.0),
					"integrity_ratio": clampf(safe_float(bd, "integrity_ratio", ps.DEFAULT_INTEGRITY_RATIO), 0.0, 1.0),
				}
	var active_entry: Dictionary = ps.call("_ensure_bus_state_entry", ps.active_bus_id) as Dictionary
	if not (raw_bs is Dictionary) or not (raw_bs as Dictionary).has(ps.active_bus_id):
		active_entry["fuel_ratio"] = ps._fuel_fill_ratio_backing
		ps.bus_states[ps.active_bus_id] = active_entry
	else:
		ps._fuel_fill_ratio_backing = float(active_entry["fuel_ratio"])

	var loaded_hints: Dictionary = {}
	var raw_hints: Variant = d.get("onboarding_hints_done", null)
	if raw_hints is Dictionary:
		for hk: Variant in (raw_hints as Dictionary).keys():
			var h_id: String = str(hk).strip_edges()
			if not h_id.is_empty() and bool((raw_hints as Dictionary)[hk]):
				loaded_hints[h_id] = true
	ps.onboarding_hints_done = loaded_hints

	ps.auto_cancel_blinker = safe_bool(d, "auto_cancel_blinker", ps.DEFAULT_AUTO_CANCEL_BLINKER)
	ps.simulation_realism = ps.DEFAULT_SIMULATION_REALISM
	ps.realism_fuel_burn = true
	ps.realism_air_brake_overheat = true
	ps.realism_traffic_fines = true
	ps.steer_auto_center_speed = clampf(safe_float(d, "steer_auto_center_speed", ps.DEFAULT_STEER_AUTO_CENTER_SPEED), 0.30, 2.00)
	ps.pedal_sensitivity = clampf(safe_float(d, "pedal_sensitivity", ps.DEFAULT_PEDAL_SENSITIVITY), 0.40, 1.60)
	ps.gyro_invert = safe_bool(d, "gyro_invert", ps.DEFAULT_GYRO_INVERT)
	ps.gyro_zero_offset = clampf(safe_float(d, "gyro_zero_offset", ps.DEFAULT_GYRO_ZERO_OFFSET), -0.80, 0.80)
	var loaded_unit: String = safe_string(d, "speed_unit", ps.DEFAULT_SPEED_UNIT).strip_edges().to_lower()
	ps.speed_unit = loaded_unit if loaded_unit in ["kmh", "mph"] else ps.DEFAULT_SPEED_UNIT
	ps.hud_opacity = clampf(safe_float(d, "hud_opacity", ps.DEFAULT_HUD_OPACITY), 0.35, 1.00)
	var loaded_td: String = safe_string(d, "traffic_density", ps.DEFAULT_TRAFFIC_DENSITY).strip_edges().to_lower()
	ps.traffic_density = loaded_td if loaded_td in ["off", "low", "medium", "high"] else ps.DEFAULT_TRAFFIC_DENSITY
	ps.master_volume = clampf(safe_float(d, "master_volume", ps.DEFAULT_MASTER_VOLUME), 0.0, 1.0)

	var def_q: String = str(ps.call("get_platform_default_graphics_quality"))
	var loaded_quality: String = safe_string(d, "graphics_quality", def_q).strip_edges().to_lower()
	ps.graphics_quality = loaded_quality if loaded_quality in ["low", "medium", "high"] else def_q
	ps.anti_aliasing_mode = str(ps.call("sanitize_anti_aliasing_mode", safe_string(d, "anti_aliasing_mode", ""), ps.graphics_quality))
	var rec_sh: String = str(ps.call("get_recommended_shadow_for_quality", ps.graphics_quality))
	var loaded_sh: String = safe_string(d, "shadow_quality", rec_sh).strip_edges().to_lower()
	ps.shadow_quality = loaded_sh if loaded_sh in ["off", "low", "high"] else rec_sh
	var loaded_dd: String = safe_string(d, "draw_distance_mode", ps.DEFAULT_DRAW_DISTANCE_MODE).strip_edges().to_lower()
	ps.draw_distance_mode = loaded_dd if loaded_dd in ["near", "medium", "far"] else ps.DEFAULT_DRAW_DISTANCE_MODE
	ps.resolution_scale_custom = safe_bool(d, "resolution_scale_custom", false)
	var def_res: float = float(ps.call("get_recommended_resolution_scale_for_quality", ps.graphics_quality))
	ps.resolution_scale = clampf(safe_float(d, "resolution_scale", def_res), GameConstants.MOBILE_RES_SCALE_MIN, GameConstants.MOBILE_RES_SCALE_MAX)
	ps.show_fps_counter = safe_bool(d, "show_fps_counter", ps.DEFAULT_SHOW_FPS_COUNTER)
	ps.dynamic_day_night_cycle = safe_bool(d, "dynamic_day_night_cycle", ps.DEFAULT_DYNAMIC_DAY_NIGHT_CYCLE)
	ps.target_fps = clampi(safe_int(d, "target_fps", ps.DEFAULT_TARGET_FPS), 30, 120)


static func safe_int(d: Dictionary, key: String, default_val: int) -> int:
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


static func safe_float(d: Dictionary, key: String, default_val: float) -> float:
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


static func safe_bool(d: Dictionary, key: String, default_val: bool) -> bool:
	if not d.has(key):
		return default_val
	var v: Variant = d[key]
	return bool(v) if typeof(v) == TYPE_BOOL else default_val


static func safe_string(d: Dictionary, key: String, default_val: String) -> String:
	if not d.has(key):
		return default_val
	var v: Variant = d[key]
	return (v as String) if typeof(v) == TYPE_STRING else default_val


static func _is_valid_zone_id(zid: String) -> bool:
	var n: int = zid.length()
	if n == 0 or n > 32:
		return false
	for i: int in range(n):
		var c: int = zid.unicode_at(i)
		if not ((c >= 97 and c <= 122) or (c >= 48 and c <= 57) or c == 95):
			return false
	return true
