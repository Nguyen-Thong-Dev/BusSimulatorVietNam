class_name TelemetryOverlay
extends Control

# Upgraded 4-Wheel Heavy-Coach Live Physics Telemetry HUD (v0.1.16 BUSSID Charcoal-Amber)
# - PROCESS_MODE_PAUSABLE, toggled via ProfileState.telemetry_overlay_enabled or F3
# - Positioned cleanly below top-left controls & center-top DrivingHUD toast banner (SCEN-v0.1.15-P2-01)
# - Left column: FPS, Draw Calls (/ 350), Rendered Primitives, Speed/RPM/Gear,
#   Live Engine Output (HP / Nm / Turbo bar), Dynamic Weight breakdown + CoG Y,
#   Air Pressure, Brake Temp & Fade %, Road Wetness / Grip mu, G-Force & Assist Flags
# - Right diagram: 4-Corner Independent Bus Chassis & Wheel Schematic (FL, FR, RL, RR)
#   showing ground contact dot, vertical air-bellows compression (mm), bellows pressure (bar),
#   normal load (kN), front Ackermann steer angles (deg), and rear RWD torque/slip (%)

const PANEL_WIDTH: float = 508.0
const PANEL_HEIGHT: float = 286.0
const TOP_OFFSET_BELOW_CLUSTER: float = 116.0

var _bus_ref: Node = null
var _panel_rect: Rect2 = Rect2(234.0, 126.0, PANEL_WIDTH, PANEL_HEIGHT)
var _bg_sb: StyleBoxFlat = null
var _font_hdr: Font = null
var _font_body: Font = null
var _refresh_accum: float = 0.0
var _hidden_for_modal: bool = false

# Render metrics
var _fps: int = 60
var _draw_calls: int = 0
var _primitives: int = 0

# Drivetrain, Engine & Dynamic Mass state
var _speed_kmh: float = 0.0
var _rpm: float = 620.0
var _gear_label: String = "P"
var _engine_hp: float = 0.0
var _engine_nm: float = 0.0
var _turbo_bar: float = 0.0

var _curb_mass_kg: float = 12800.0
var _passengers: int = 28
var _passenger_mass_kg: float = 1820.0
var _luggage_kg: float = 420.0
var _fuel_liters: float = 323.0
var _fuel_mass_kg: float = 271.3
var _total_mass_kg: float = 15311.3
var _cog_y: float = 1.18

var _air_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _brake_temp_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var _brake_fade_pct: float = 0.0
var _wetness: float = 0.0
var _grip_mu: float = 0.92
var _g_lat: float = 0.0
var _g_lon: float = 0.0
var _roll_deg: float = 0.0
var _pitch_deg: float = 0.0

# Active flags
var _abs_active: bool = false
var _tcs_active: bool = false
var _esc_active: bool = false
var _retarder_level: int = 0
var _is_kneeling: bool = false
var _hill_assist_active: bool = false

# 4-Corner Wheel Telemetry (FL=0, FR=1, RL=2, RR=3)
var _w_grounded: Array[bool] = [true, true, true, true]
var _w_comp_ratio: Array[float] = [0.42, 0.42, 0.42, 0.42]
var _w_comp_mm: Array[float] = [84.0, 84.0, 84.0, 84.0]
var _w_bellows_bar: Array[float] = [6.2, 6.2, 6.8, 6.8]
var _w_load_kn: Array[float] = [28.0, 28.0, 46.0, 46.0]
var _w_steer_deg: Array[float] = [0.0, 0.0, 0.0, 0.0]
var _w_slip_pct: Array[float] = [0.0, 0.0, 0.0, 0.0]
var _w_torque_nm: Array[float] = [0.0, 0.0, 0.0, 0.0]


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE

	_bg_sb = StyleBoxFlat.new()
	_bg_sb.bg_color = Color(0.11, 0.12, 0.14, 0.88)
	_bg_sb.border_color = Color(0.90, 0.49, 0.04, 0.85)
	_bg_sb.set_border_width_all(2)
	_bg_sb.set_corner_radius_all(8)
	_font_hdr = GameTheme.get_font_display_semibold()
	_font_body = GameTheme.get_font_body_semibold()

	_connect_signals()
	resized.connect(_update_layout)
	_sync_from_profile()
	_update_layout()


func _exit_tree() -> void:
	_disconnect_signals()
	if resized.is_connected(_update_layout):
		resized.disconnect(_update_layout)
	_bg_sb = null
	_font_hdr = null
	_font_body = null
	_bus_ref = null


func bind_bus(bus_ctrl: Node) -> void:
	_bus_ref = bus_ctrl
	_poll_bus_snapshot()
	if visible:
		queue_redraw()


func set_overlay_enabled(enabled: bool) -> void:
	visible = enabled and not _hidden_for_modal
	_refresh_accum = 0.0
	if visible:
		_update_layout()
		_poll_bus_snapshot()
		queue_redraw()


func set_hud_visible_for_modal(is_visible: bool) -> void:
	_hidden_for_modal = not is_visible
	if _hidden_for_modal:
		visible = false
	else:
		_sync_from_profile()


func get_panel_rect() -> Rect2:
	return _panel_rect


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.connect(_on_bus_telemetry_updated)
	if not EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.connect(_on_bus_speed_changed)
	if not EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.connect(_on_bus_drivetrain_changed)
	if not EventBus.bus_kneeling_changed.is_connected(_on_bus_kneeling_changed):
		EventBus.bus_kneeling_changed.connect(_on_bus_kneeling_changed)
	if not EventBus.bus_load_changed.is_connected(_on_bus_load_changed):
		EventBus.bus_load_changed.connect(_on_bus_load_changed)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)
	if not EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.connect(_on_language_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.disconnect(_on_bus_telemetry_updated)
	if EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.disconnect(_on_bus_speed_changed)
	if EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.disconnect(_on_bus_drivetrain_changed)
	if EventBus.bus_kneeling_changed.is_connected(_on_bus_kneeling_changed):
		EventBus.bus_kneeling_changed.disconnect(_on_bus_kneeling_changed)
	if EventBus.bus_load_changed.is_connected(_on_bus_load_changed):
		EventBus.bus_load_changed.disconnect(_on_bus_load_changed)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)
	if EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.disconnect(_on_language_changed)


func _sync_from_profile() -> void:
	var tree_paused: bool = is_inside_tree() and get_tree() != null and get_tree().paused
	if ProfileState != null:
		visible = ProfileState.telemetry_overlay_enabled and not _hidden_for_modal and not tree_paused
		_passengers = ProfileState.passenger_count
		_passenger_mass_kg = float(_passengers) * GameConstants.PASSENGER_AVG_MASS_KG
		_luggage_kg = ProfileState.luggage_mass_kg
		_fuel_liters = ProfileState.fuel_fill_ratio * 380.0
		_fuel_mass_kg = _fuel_liters * GameConstants.DIESEL_DENSITY_KG_PER_L
		_total_mass_kg = _curb_mass_kg + _passenger_mass_kg + _luggage_kg + _fuel_mass_kg
	else:
		visible = false
	if visible:
		queue_redraw()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED:
		_update_layout()


func _compute_safe_margins(vp: Vector2) -> Vector4:
	if not OS.has_feature("mobile"):
		return Vector4.ZERO
	var win_size: Vector2i = DisplayServer.window_get_size()
	if win_size.x <= 0 or win_size.y <= 0:
		return Vector4.ZERO
	var safe: Rect2i = DisplayServer.get_display_safe_area()
	if safe.size.x <= 0 or safe.size.y <= 0:
		return Vector4.ZERO
	var sx: float = vp.x / float(win_size.x)
	var sy: float = vp.y / float(win_size.y)
	var left: float = clampf(float(safe.position.x) * sx, 0.0, vp.x * 0.12)
	var top: float = clampf(float(safe.position.y) * sy, 0.0, vp.y * 0.10)
	var right: float = clampf(float(win_size.x - safe.end.x) * sx, 0.0, vp.x * 0.12)
	var bottom: float = clampf(float(win_size.y - safe.end.y) * sy, 0.0, vp.y * 0.10)
	return Vector4(left, top, right, bottom)


func _update_layout() -> void:
	var vp: Vector2 = get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0:
		return
	var safe_m: Vector4 = _compute_safe_margins(vp)
	var pad_l: float = maxf(14.0, safe_m.x + 10.0)
	var pad_top: float = maxf(10.0, safe_m.y + 8.0)
	# Place cleanly right of MirrorSurface_L and below top-left controls + center-top toast banner (SCEN-v0.1.15-P2-01)
	var panel_x: float = maxf(pad_l, 374.0) if (vp.x / maxf(vp.y, 1.0)) >= 1.90 else maxf(pad_l, 234.0)
	var max_w: float = minf(PANEL_WIDTH, vp.x - panel_x - 24.0)
	var max_h: float = minf(PANEL_HEIGHT, vp.y - pad_top - TOP_OFFSET_BELOW_CLUSTER - 210.0)
	_panel_rect = Rect2(panel_x, pad_top + TOP_OFFSET_BELOW_CLUSTER, maxf(340.0, max_w), maxf(236.0, max_h))
	queue_redraw()


func _process(delta: float) -> void:
	if not visible:
		return
	_refresh_accum += delta
	if _refresh_accum < 0.05:
		return
	_refresh_accum = 0.0

	_fps = int(Engine.get_frames_per_second())
	_draw_calls = int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	_primitives = int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))

	_poll_bus_snapshot()
	queue_redraw()


func _poll_bus_snapshot() -> void:
	if _bus_ref == null or not is_instance_valid(_bus_ref):
		return
	var phys_obj: Object = null
	if _bus_ref.has_method("get_physics"):
		var pv: Variant = _bus_ref.call("get_physics")
		if pv != null and is_instance_valid(pv) and pv is Object:
			phys_obj = pv as Object

	if _bus_ref.has_method("get_telemetry_snapshot"):
		var snap: Variant = _bus_ref.call("get_telemetry_snapshot")
		if snap is Dictionary:
			_apply_telemetry_dict(snap as Dictionary)
	elif phys_obj != null and phys_obj.has_method("get_telemetry_snapshot"):
		var psnap: Variant = phys_obj.call("get_telemetry_snapshot")
		if psnap is Dictionary:
			_apply_telemetry_dict(psnap as Dictionary)

	if phys_obj != null and phys_obj.has_method("get_wheel_states"):
		var ws: Variant = phys_obj.call("get_wheel_states")
		if ws is Array:
			_apply_wheel_array(ws as Array)


func _apply_telemetry_dict(d: Dictionary) -> void:
	if d.has("speed_kmh"):
		_speed_kmh = float(d["speed_kmh"])
	if d.has("engine_rpm"):
		_rpm = float(d["engine_rpm"])
	elif d.has("rpm"):
		_rpm = float(d["rpm"])
	if d.has("gear_label"):
		_gear_label = str(d["gear_label"])
	if d.has("engine_torque_nm"):
		_engine_nm = float(d["engine_torque_nm"])
	elif d.has("torque_nm"):
		_engine_nm = float(d["torque_nm"])
	elif d.has("live_torque_nm"):
		_engine_nm = float(d["live_torque_nm"])
	if d.has("engine_hp"):
		_engine_hp = float(d["engine_hp"])
	elif d.has("power_hp"):
		_engine_hp = float(d["power_hp"])
	elif d.has("live_hp"):
		_engine_hp = float(d["live_hp"])
	else:
		# Compute live mechanical output HP = Torque(Nm) * RPM / 7127.0
		_engine_hp = maxf(0.0, (_engine_nm * _rpm) / 7127.0)
	if d.has("turbo_bar"):
		_turbo_bar = float(d["turbo_bar"])
	elif d.has("turbo_boost_bar"):
		_turbo_bar = float(d["turbo_boost_bar"])
	elif d.has("boost_bar"):
		_turbo_bar = float(d["boost_bar"])

	if d.has("curb_mass_kg"):
		_curb_mass_kg = float(d["curb_mass_kg"])
	if d.has("passengers"):
		_passengers = int(d["passengers"])
		_passenger_mass_kg = float(_passengers) * GameConstants.PASSENGER_AVG_MASS_KG
	elif d.has("passenger_count"):
		_passengers = int(d["passenger_count"])
		_passenger_mass_kg = float(_passengers) * GameConstants.PASSENGER_AVG_MASS_KG
	if d.has("passenger_mass_kg"):
		_passenger_mass_kg = float(d["passenger_mass_kg"])
	if d.has("luggage_kg"):
		_luggage_kg = float(d["luggage_kg"])
	elif d.has("luggage_mass_kg"):
		_luggage_kg = float(d["luggage_mass_kg"])
	if d.has("fuel_liters"):
		_fuel_liters = float(d["fuel_liters"])
		_fuel_mass_kg = _fuel_liters * GameConstants.DIESEL_DENSITY_KG_PER_L
	if d.has("fuel_mass_kg"):
		_fuel_mass_kg = float(d["fuel_mass_kg"])
	if d.has("total_mass_kg"):
		_total_mass_kg = float(d["total_mass_kg"])
	elif d.has("mass_kg"):
		_total_mass_kg = float(d["mass_kg"])
	else:
		_total_mass_kg = _curb_mass_kg + _passenger_mass_kg + _luggage_kg + _fuel_mass_kg
	if d.has("cog_y"):
		_cog_y = float(d["cog_y"])
	elif d.has("cog_local") and d["cog_local"] is Vector3:
		_cog_y = (d["cog_local"] as Vector3).y
	elif d.has("cog_height_m"):
		_cog_y = float(d["cog_height_m"])
	elif d.has("center_of_mass_y"):
		_cog_y = float(d["center_of_mass_y"])

	if d.has("air_pressure_bar"):
		_air_bar = float(d["air_pressure_bar"])
	elif d.has("air_bar"):
		_air_bar = float(d["air_bar"])
	if d.has("brake_temp_c"):
		_brake_temp_c = float(d["brake_temp_c"])
	elif d.has("brake_temp"):
		_brake_temp_c = float(d["brake_temp"])
	if d.has("brake_fade_pct"):
		_brake_fade_pct = float(d["brake_fade_pct"])
	elif d.has("brake_fade_factor"):
		_brake_fade_pct = clampf((1.0 - float(d["brake_fade_factor"])) * 100.0, 0.0, 100.0)
	elif d.has("brake_fade_ratio"):
		_brake_fade_pct = float(d["brake_fade_ratio"]) * 100.0
	elif d.has("brake_fade"):
		var bf: float = float(d["brake_fade"])
		_brake_fade_pct = bf * 100.0 if bf <= 1.0 else bf

	if d.has("wetness"):
		_wetness = clampf(float(d["wetness"]), 0.0, 1.0)
	elif d.has("road_wetness"):
		_wetness = clampf(float(d["road_wetness"]), 0.0, 1.0)
	if d.has("effective_mu"):
		_grip_mu = float(d["effective_mu"])
	elif d.has("road_grip_mu"):
		_grip_mu = float(d["road_grip_mu"])
	elif d.has("grip_mu"):
		_grip_mu = float(d["grip_mu"])
	elif d.has("surface_mu"):
		_grip_mu = float(d["surface_mu"])
	else:
		_grip_mu = lerpf(0.96, 0.64, _wetness)

	if d.has("g_lat"):
		_g_lat = float(d["g_lat"])
	elif d.has("lat_g"):
		_g_lat = float(d["lat_g"])
	elif d.has("g_force_lat"):
		_g_lat = float(d["g_force_lat"])
	if d.has("g_lon"):
		_g_lon = float(d["g_lon"])
	elif d.has("lon_g"):
		_g_lon = float(d["lon_g"])
	elif d.has("g_force_lon"):
		_g_lon = float(d["g_force_lon"])

	if d.has("body_roll_deg"):
		_roll_deg = float(d["body_roll_deg"])
	elif d.has("roll_deg"):
		_roll_deg = float(d["roll_deg"])
	if d.has("body_pitch_deg"):
		_pitch_deg = float(d["body_pitch_deg"])
	elif d.has("pitch_deg"):
		_pitch_deg = float(d["pitch_deg"])

	if d.has("abs_active"):
		_abs_active = bool(d["abs_active"])
	if d.has("tcs_active"):
		_tcs_active = bool(d["tcs_active"])
	elif d.has("asr_active"):
		_tcs_active = bool(d["asr_active"])
	if d.has("esc_active"):
		_esc_active = bool(d["esc_active"])
	if d.has("retarder_level"):
		_retarder_level = int(d["retarder_level"])
	if d.has("kneeling_enabled"):
		_is_kneeling = bool(d["kneeling_enabled"])
	elif d.has("is_kneeling"):
		_is_kneeling = bool(d["is_kneeling"])
	elif d.has("kneeling"):
		_is_kneeling = bool(d["kneeling"])
	if d.has("hill_assist_active"):
		_hill_assist_active = bool(d["hill_assist_active"])
	elif d.has("hill_hold_active"):
		_hill_assist_active = bool(d["hill_hold_active"])

	var wheels_var: Variant = d.get("wheels", null)
	if wheels_var is Array:
		_apply_wheel_array(wheels_var as Array)
	elif d.has("susp_fl"):
		_w_comp_ratio[0] = clampf(float(d.get("susp_fl", 0.0)), 0.0, 1.0)
		_w_comp_ratio[1] = clampf(float(d.get("susp_fr", 0.0)), 0.0, 1.0)
		_w_comp_ratio[2] = clampf(float(d.get("susp_rl", 0.0)), 0.0, 1.0)
		_w_comp_ratio[3] = clampf(float(d.get("susp_rr", 0.0)), 0.0, 1.0)
		for i: int in range(4):
			_w_comp_mm[i] = _w_comp_ratio[i] * 200.0


func _apply_wheel_array(arr: Array) -> void:
	for i: int in range(mini(4, arr.size())):
		var item: Variant = arr[i]
		if not (item is Dictionary):
			continue
		var wd: Dictionary = item as Dictionary
		if wd.has("grounded"):
			_w_grounded[i] = bool(wd["grounded"])
		elif wd.has("in_contact"):
			_w_grounded[i] = bool(wd["in_contact"])
		elif wd.has("is_grounded"):
			_w_grounded[i] = bool(wd["is_grounded"])

		if wd.has("compression_ratio"):
			_w_comp_ratio[i] = clampf(float(wd["compression_ratio"]), 0.0, 1.0)
		elif wd.has("compression"):
			_w_comp_ratio[i] = clampf(float(wd["compression"]), 0.0, 1.0)

		if wd.has("compression_mm"):
			_w_comp_mm[i] = float(wd["compression_mm"])
		elif wd.has("compression_m"):
			_w_comp_mm[i] = float(wd["compression_m"]) * 1000.0
		elif wd.has("travel_mm"):
			_w_comp_mm[i] = float(wd["travel_mm"])
		else:
			_w_comp_mm[i] = _w_comp_ratio[i] * 220.0

		if wd.has("bellows_bar"):
			_w_bellows_bar[i] = float(wd["bellows_bar"])
		elif wd.has("air_bellows_bar"):
			_w_bellows_bar[i] = float(wd["air_bellows_bar"])
		elif wd.has("pressure_bar"):
			_w_bellows_bar[i] = float(wd["pressure_bar"])

		if wd.has("load_kn"):
			_w_load_kn[i] = float(wd["load_kn"])
		elif wd.has("normal_load_kn"):
			_w_load_kn[i] = float(wd["normal_load_kn"])
		elif wd.has("normal_force_n"):
			_w_load_kn[i] = float(wd["normal_force_n"]) / 1000.0

		if wd.has("steer_deg"):
			_w_steer_deg[i] = float(wd["steer_deg"])
		elif wd.has("steer_angle_deg"):
			_w_steer_deg[i] = float(wd["steer_angle_deg"])

		if wd.has("slip_pct"):
			_w_slip_pct[i] = float(wd["slip_pct"])
		elif wd.has("slip_ratio"):
			_w_slip_pct[i] = absf(float(wd["slip_ratio"])) * 100.0
		elif wd.has("longitudinal_slip"):
			_w_slip_pct[i] = absf(float(wd["longitudinal_slip"])) * 100.0

		if wd.has("drive_torque_nm"):
			_w_torque_nm[i] = float(wd["drive_torque_nm"])
		elif wd.has("torque_nm"):
			_w_torque_nm[i] = float(wd["torque_nm"])


func _draw() -> void:
	if not visible:
		return
	var font: Font = _font_body if _font_body != null else ThemeDB.fallback_font
	var font_hdr: Font = _font_hdr if _font_hdr != null else font
	if font == null:
		return

	var r: Rect2 = _panel_rect
	if _bg_sb != null:
		draw_style_box(_bg_sb, r)

	var col_hdr: Color = GameTheme.COL_TEXT_AMBER
	var col_lbl: Color = GameTheme.COL_TEXT_MUTED
	var col_val: Color = GameTheme.COL_TEXT_PRIMARY
	var col_div: Color = Color(0.90, 0.49, 0.04, 0.45)

	var x0: float = r.position.x + 10.0
	var split_x: float = r.position.x + 286.0
	var y: float = r.position.y + 17.0

	var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
	var hdr_left: String = "COACH PHYSICS TELEMETRY (4W ECAS)" if is_en else "THÔNG SỐ VẬT LÝ XE (4-BÁNH ECAS)"
	var hdr_right: String = "CHASSIS & ECAS" if is_en else "KHUNG & BẦU HƠI"

	# Header
	draw_string(font_hdr, Vector2(x0, y), hdr_left, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_hdr)
	draw_string(font_hdr, Vector2(split_x, y), hdr_right, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col_hdr)
	y += 5.0
	draw_line(Vector2(x0, y), Vector2(r.end.x - 10.0, y), col_div, 1.2)
	draw_line(Vector2(split_x - 8.0, y + 4.0), Vector2(split_x - 8.0, r.end.y - 8.0), col_div, 1.0)

	# --- LEFT COLUMN: Render, Drivetrain, Engine, Dynamic Weight, Brakes, Grip, G-Force & Flags ---
	var ly: float = y + 16.0
	var line_h: float = 19.0

	# 1. FPS / DC / Primitives
	var fps_col: Color = GameTheme.COL_TEXT_GOOD if _fps >= 50 else (GameTheme.COL_TEXT_WARN if _fps >= 30 else GameTheme.COL_TEXT_DANGER)
	var dc_col: Color = GameTheme.COL_TEXT_GOOD if _draw_calls <= 280 else (GameTheme.COL_TEXT_WARN if _draw_calls <= GameConstants.MAX_DRAW_CALLS_MOBILE else GameTheme.COL_TEXT_DANGER)
	draw_string(font_hdr, Vector2(x0, ly), "FPS:%d" % _fps, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, fps_col)
	draw_string(font_hdr, Vector2(x0 + 62.0, ly), "DC:%d/%d" % [_draw_calls, GameConstants.MAX_DRAW_CALLS_MOBILE], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, dc_col)
	draw_string(font, Vector2(x0 + 158.0, ly), "PRIM:%.1fk" % (float(_primitives) / 1000.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_lbl)
	ly += line_h

	# 2. Speed / RPM / Gear
	var spd_lbl: String = "SPD" if is_en else "TỐC ĐỘ"
	var gear_lbl: String = "G" if is_en else "SỐ"
	draw_string(font, Vector2(x0, ly), "%s: %.1f km/h" % [spd_lbl, absf(_speed_kmh)], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_val)
	draw_string(font, Vector2(x0 + 132.0, ly), "RPM:%d" % int(round(_rpm)), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_val)
	draw_string(font_hdr, Vector2(x0 + 216.0, ly), "%s:%s" % [gear_lbl, _gear_label], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, GameTheme.COL_AMBER_BRIGHT)
	ly += line_h

	# 3. Live Engine Output (HP / Nm / Turbo bar)
	var eng_lbl: String = "ENG" if is_en else "ĐỘNG CƠ"
	draw_string(font, Vector2(x0, ly), "%s: %d HP | %d Nm" % [eng_lbl, int(round(_engine_hp)), int(round(_engine_nm))], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, GameTheme.COL_TEXT_GOOD)
	draw_string(font_hdr, Vector2(x0 + 178.0, ly), "TURBO:%.2fb" % _turbo_bar, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, GameTheme.COL_TEXT_AMBER)
	ly += line_h

	# 4. Dynamic Mass breakdown + CoG Y
	var load_lbl: String = "LOAD" if is_en else "TẢI"
	var tot_lbl: String = "TOTAL" if is_en else "TỔNG"
	draw_string(
		font,
		Vector2(x0, ly),
		"%s: %.0f + %dP(%.0f) + %.0fL + %.0fF" % [load_lbl, _curb_mass_kg, _passengers, _passenger_mass_kg, _luggage_kg, _fuel_mass_kg],
		HORIZONTAL_ALIGNMENT_LEFT,
		-1,
		10,
		col_lbl
	)
	ly += 15.0
	draw_string(
		font,
		Vector2(x0, ly),
		"%s: %.0f kg | CoG Y: %.2f m" % [tot_lbl, _total_mass_kg, _cog_y],
		HORIZONTAL_ALIGNMENT_LEFT,
		-1,
		11,
		GameTheme.COL_TEXT_WARN
	)
	ly += line_h

	# 5. Air Pressure & Brake Temp + Fade
	var air_lbl: String = "AIR" if is_en else "HƠI"
	var brk_lbl: String = "BRK" if is_en else "PHANH"
	var air_col: Color = GameTheme.COL_TEXT_DANGER if _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR else Color(0.95, 0.80, 0.45)
	draw_string(font, Vector2(x0, ly), "%s: %.1f/%.0fb" % [air_lbl, _air_bar, GameConstants.AIR_PRESSURE_MAX_BAR], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, air_col)
	var brk_col: Color = GameTheme.COL_TEXT_DANGER if _brake_temp_c >= 360.0 else (GameTheme.COL_TEXT_WARN if _brake_temp_c > 280.0 else col_val)
	draw_string(font, Vector2(x0 + 102.0, ly), "%s: %dC (Fade %d%%)" % [brk_lbl, int(round(_brake_temp_c)), int(round(_brake_fade_pct))], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, brk_col)
	ly += line_h

	# 6. Road Wetness / Grip mu
	var road_lbl: String = "ROAD" if is_en else "ĐƯỜNG"
	var wet_str: String = (("WET %.0f%%" if is_en else "ƯỚT %.0f%%") % (_wetness * 100.0)) if _wetness > 0.08 else ("DRY" if is_en else "KHÔ")
	var wet_col: Color = Color(0.46, 0.78, 0.96) if _wetness > 0.08 else GameTheme.COL_TEXT_GOOD
	draw_string(font, Vector2(x0, ly), "%s: %s | Grip mu=%.2f" % [road_lbl, wet_str, _grip_mu], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, wet_col)
	ly += line_h

	# 7. G-Force (Lat / Lon)
	draw_string(font, Vector2(x0, ly), "G-FORCE: Lat %+.2fg | Lon %+.2fg" % [_g_lat, _g_lon], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_val)
	ly += line_h

	# 8. Roll / Pitch
	var tilt_lbl: String = "BODY" if is_en else "NGHIÊNG"
	draw_string(font, Vector2(x0, ly), "%s: Roll %+.1fd | Pitch %+.1fd" % [tilt_lbl, _roll_deg, _pitch_deg], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col_lbl)
	ly += 18.0

	# 9. Active System Flag Pills (ABS, TCS, ESC, RET, KNEEL, HILL)
	#    Total width = 40+40+40+41+47+41 + 3*5 = 264px <= 268px before split divider (split_x - 8)
	var flag_names: Array[String] = ["ABS", "TCS", "ESC", "RET", "KNEEL", "HILL"]
	var flag_widths: Array[float] = [40.0, 40.0, 40.0, 41.0, 47.0, 41.0]
	var flag_states: Array[bool] = [
		_abs_active,
		_tcs_active,
		_esc_active,
		_retarder_level > 0,
		_is_kneeling,
		_hill_assist_active,
	]
	var flag_cols: Array[Color] = [
		GameTheme.COL_AMBER_BRIGHT,
		Color(1.0, 0.48, 0.16),
		Color(0.94, 0.62, 0.14),
		GameTheme.COL_AMBER,
		Color(0.88, 0.72, 0.28),
		GameTheme.COL_TEXT_GOOD,
	]
	var pill_x: float = x0
	var pill_h: float = 20.0
	for fi: int in range(flag_names.size()):
		var pw: float = flag_widths[fi]
		var pr: Rect2 = Rect2(pill_x, ly - 4.0, pw, pill_h)
		var is_on: bool = flag_states[fi]
		var fc: Color = flag_cols[fi]
		var bg: Color = Color(fc.r * 0.42, fc.g * 0.42, fc.b * 0.42, 0.96) if is_on else Color(0.16, 0.175, 0.20, 0.88)
		var bd: Color = fc if is_on else Color(0.36, 0.39, 0.44, 0.72)
		draw_rect(pr, bg, true)
		draw_rect(pr, bd, false, 1.3 if is_on else 1.0)
		var txt: String = ("RET%d" % _retarder_level) if (fi == 3 and _retarder_level > 0) else flag_names[fi]
		draw_string(font_hdr, Vector2(pr.position.x, pr.position.y + 14.0), txt, HORIZONTAL_ALIGNMENT_CENTER, pr.size.x, 10, Color(1.0, 1.0, 1.0) if is_on else Color(0.58, 0.62, 0.68))
		pill_x += pw + 3.0

	# --- RIGHT COLUMN: 4-Corner Independent Bus Chassis & Wheel Schematic ---
	_draw_4wheel_schematic(font, Rect2(split_x, y + 6.0, r.end.x - split_x - 8.0, r.end.y - y - 12.0))


func _draw_4wheel_schematic(font: Font, area: Rect2) -> void:
	var cx: float = area.position.x + area.size.x * 0.5
	var body_w: float = 34.0
	var body_h: float = minf(158.0, area.size.y - 54.0)
	var body_top: float = area.position.y + 20.0
	var body_rect: Rect2 = Rect2(cx - body_w * 0.5, body_top, body_w, body_h)

	# Stylized top-down coach chassis body + front nose chevron (Charcoal + Warm Amber)
	draw_rect(body_rect, Color(0.16, 0.175, 0.20, 0.95), true)
	draw_rect(body_rect, GameTheme.COL_AMBER_BORDER, false, 1.4)
	# Windshield band & forward arrow
	draw_rect(Rect2(body_rect.position.x + 4.0, body_rect.position.y + 4.0, body_w - 8.0, 9.0), Color(0.32, 0.35, 0.40, 0.90), true)
	draw_polyline(PackedVector2Array([
		Vector2(cx - 7.0, body_top - 4.0),
		Vector2(cx, body_top - 11.0),
		Vector2(cx + 7.0, body_top - 4.0),
	]), GameTheme.COL_AMBER_BRIGHT, 1.8, true)

	# Front & Rear axle cross-lines
	var y_front: float = body_top + body_h * 0.24
	var y_rear: float = body_top + body_h * 0.74
	draw_line(Vector2(body_rect.position.x - 9.0, y_front), Vector2(body_rect.end.x + 9.0, y_front), Color(0.56, 0.60, 0.66, 0.88), 2.0)
	draw_line(Vector2(body_rect.position.x - 9.0, y_rear), Vector2(body_rect.end.x + 9.0, y_rear), Color(0.68, 0.71, 0.76, 0.92), 2.6)

	# Dynamic G-force CoG indicator dot inside chassis
	var cog_pt: Vector2 = Vector2(
		cx + clampf(_g_lat * 12.0, -body_w * 0.36, body_w * 0.36),
		body_top + body_h * 0.54 + clampf(_g_lon * 16.0, -22.0, 22.0)
	)
	draw_circle(Vector2(cx, body_top + body_h * 0.54), 2.6, Color(0.42, 0.45, 0.50, 0.75))
	draw_circle(cog_pt, 4.0, GameTheme.COL_AMBER_BRIGHT)

	# Draw 4 Corners: FL (0), FR (1), RL (2), RR (3)
	var wheel_centers: Array[Vector2] = [
		Vector2(body_rect.position.x - 9.0, y_front),
		Vector2(body_rect.end.x + 9.0, y_front),
		Vector2(body_rect.position.x - 10.0, y_rear),
		Vector2(body_rect.end.x + 10.0, y_rear),
	]
	var labels: Array[String] = ["FL", "FR", "RL", "RR"]

	for i: int in range(4):
		var wc: Vector2 = wheel_centers[i]
		var is_left: bool = (i == 0 or i == 2)
		var is_rear: bool = (i >= 2)
		var grounded: bool = _w_grounded[i]
		var comp_r: float = clampf(_w_comp_ratio[i], 0.0, 1.0)
		var comp_mm: float = _w_comp_mm[i]
		var b_bar: float = _w_bellows_bar[i]
		var load_kn: float = _w_load_kn[i]

		# Rotating wheel graphic (negated so Godot 3D -Y right-steer rotates 2D tire clockwise RIGHT)
		var steer_rad: float = -deg_to_rad(_w_steer_deg[i]) if not is_rear else 0.0
		var w_col: Color = GameTheme.COL_TEXT_GOOD if grounded else GameTheme.COL_TEXT_DANGER
		if is_rear:
			_draw_rotated_wheel(wc + Vector2(-2.6, 0.0), 4.0, 20.0, 0.0, w_col)
			_draw_rotated_wheel(wc + Vector2(2.6, 0.0), 4.0, 20.0, 0.0, w_col)
		else:
			_draw_rotated_wheel(wc, 6.5, 20.0, steer_rad, w_col)

		# Ground contact status dot right above wheel
		draw_circle(Vector2(wc.x, wc.y - 14.0), 3.4, GameTheme.COL_TEXT_GOOD if grounded else GameTheme.COL_TEXT_DANGER)

		# Vertical Air-Bellows Compression Bar outward of wheel
		var bar_w: float = 7.0
		var bar_h: float = 34.0
		var bar_x: float = (wc.x - 16.0) if is_left else (wc.x + 9.0)
		var bar_y: float = wc.y - bar_h * 0.5
		var bar_rect: Rect2 = Rect2(bar_x, bar_y, bar_w, bar_h)
		draw_rect(bar_rect, Color(0.15, 0.165, 0.19, 0.96), true)
		draw_rect(bar_rect, GameTheme.COL_STEEL_BORDER, false, 1.0)

		var fill_h: float = maxf(2.0, (bar_h - 2.0) * comp_r)
		var fill_col: Color = GameTheme.COL_AMBER
		if comp_r > 0.82:
			fill_col = GameTheme.COL_TEXT_DANGER
		elif comp_r > 0.62:
			fill_col = GameTheme.COL_AMBER_BRIGHT
		elif comp_r > 0.28:
			fill_col = GameTheme.COL_TEXT_GOOD
		draw_rect(Rect2(bar_x + 1.0, bar_y + bar_h - 1.0 - fill_h, bar_w - 2.0, fill_h), fill_col, true)

		# Numeric callouts outside each corner (clean >= 58px column left & right)
		var tx: float = area.position.x if is_left else (bar_x + bar_w + 3.0)
		var tw: float = maxf(48.0, (bar_x - area.position.x - 3.0) if is_left else (area.end.x - tx))
		var align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_RIGHT if is_left else HORIZONTAL_ALIGNMENT_LEFT
		draw_string(font, Vector2(tx, bar_y + 8.0), "%s %dmm" % [labels[i], int(round(comp_mm))], align, tw, 9, GameTheme.COL_TEXT_PRIMARY)
		draw_string(font, Vector2(tx, bar_y + 19.0), "%.1fb %.0fkN" % [b_bar, load_kn], align, tw, 8, GameTheme.COL_TEXT_MUTED)
		if not is_rear:
			draw_string(font, Vector2(tx, bar_y + 30.0), "%+.1fd" % _w_steer_deg[i], align, tw, 9, GameTheme.COL_AMBER_BRIGHT)
		else:
			var slip_col: Color = GameTheme.COL_TEXT_DANGER if _w_slip_pct[i] > 12.0 else GameTheme.COL_TEXT_GOOD
			draw_string(font, Vector2(tx, bar_y + 30.0), "S%d%%" % int(round(_w_slip_pct[i])), align, tw, 9, slip_col)

	# Bottom compact rear RWD torque & Ackermann readout below chassis
	var rear_trq_total: float = absf(_w_torque_nm[2]) + absf(_w_torque_nm[3])
	if rear_trq_total < 0.5 and _engine_nm > 1.0:
		rear_trq_total = _engine_nm
	var foot_y: float = area.end.y - 16.0
	draw_string(
		font,
		Vector2(area.position.x, foot_y),
		"RWD: %d Nm | Slip L:%d%% R:%d%%" % [int(round(rear_trq_total)), int(round(_w_slip_pct[2])), int(round(_w_slip_pct[3]))],
		HORIZONTAL_ALIGNMENT_CENTER,
		area.size.x,
		9,
		GameTheme.COL_TEXT_PRIMARY
	)
	draw_string(
		font,
		Vector2(area.position.x, foot_y + 12.0),
		"Ackermann FL:%+.1fd FR:%+.1fd" % [_w_steer_deg[0], _w_steer_deg[1]],
		HORIZONTAL_ALIGNMENT_CENTER,
		area.size.x,
		9,
		GameTheme.COL_TEXT_AMBER
	)


func _draw_rotated_wheel(center: Vector2, w: float, h: float, ang_rad: float, col: Color) -> void:
	var hw: float = w * 0.5
	var hh: float = h * 0.5
	var pts: PackedVector2Array = PackedVector2Array([
		center + Vector2(-hw, -hh).rotated(ang_rad),
		center + Vector2(hw, -hh).rotated(ang_rad),
		center + Vector2(hw, hh).rotated(ang_rad),
		center + Vector2(-hw, hh).rotated(ang_rad),
	])
	draw_colored_polygon(pts, Color(0.16, 0.175, 0.20, 0.96))
	pts.append(pts[0])
	draw_polyline(pts, col, 1.5, true)


func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	_apply_telemetry_dict(telemetry)
	_refresh_accum = 0.0
	if visible:
		queue_redraw()


func _on_bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String) -> void:
	_speed_kmh = speed_kmh
	_rpm = rpm
	_gear_label = gear_label


func _on_bus_drivetrain_changed(
	_gearbox_mode: int,
	_auto_gear: int,
	_current_gear: int,
	retarder_level: int,
	_parking_brake: bool,
	air_pressure_bar: float
) -> void:
	_retarder_level = retarder_level
	_air_bar = air_pressure_bar


func _on_bus_kneeling_changed(is_kneeling: bool, _kneel_offset_m: float) -> void:
	_is_kneeling = is_kneeling


func _on_bus_load_changed(passengers: int, luggage_kg: float, fuel_liters: float, total_mass_kg: float) -> void:
	_passengers = passengers
	_passenger_mass_kg = float(passengers) * GameConstants.PASSENGER_AVG_MASS_KG
	_luggage_kg = luggage_kg
	_fuel_liters = fuel_liters
	_fuel_mass_kg = fuel_liters * GameConstants.DIESEL_DENSITY_KG_PER_L
	_total_mass_kg = total_mass_kg


func _on_settings_changed() -> void:
	_sync_from_profile()


func _on_language_changed(_lang_code: String) -> void:
	if visible:
		queue_redraw()
