class_name TelemetryOverlay
extends Control

# Heavy-Coach 4-Wheel Live Physics Telemetry HUD Thin Facade (v0.1.17 BUSSID Charcoal-Amber)
# - PROCESS_MODE_PAUSABLE, toggled via ProfileState.telemetry_overlay_enabled or F3
# - Positioned cleanly below top-left controls & center-top DrivingHUD toast banner (SCEN-v0.1.15-P2-01)
# - Caches _font_hdr & _font_body once in _ready() (zero disk loads in _draw(), AUDIT-V0116-P1-01)
# - Delegates 4-wheel ECAS schematic, rotated wheels, G-force & metrics rendering to ui/hud/TelemetryChartDrawer.gd

const _ChartDrawerScript := preload("res://ui/hud/TelemetryChartDrawer.gd")

const PANEL_WIDTH: float = 508.0
const PANEL_HEIGHT: float = 286.0
const TOP_OFFSET_BELOW_CLUSTER: float = 116.0
const FLAG_NAMES: Array[String] = ["ABS", "TCS", "ESC", "RET", "KNEEL", "HILL"]

var _bus_ref: Node = null
var _panel_rect: Rect2 = Rect2(234.0, 126.0, PANEL_WIDTH, PANEL_HEIGHT)
var _bg_sb: StyleBoxFlat = null
var _font_hdr: Font = null
var _font_body: Font = null
var _refresh_accum: float = 0.0
var _hidden_for_modal: bool = false
var _chart_drawer: _ChartDrawerScript = _ChartDrawerScript.new()
var _draw_state: Dictionary = {}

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

# Active assist flags
var _abs_active: bool = false
var _tcs_active: bool = false
var _esc_active: bool = false
var _retarder_level: int = 0
var _is_kneeling: bool = false
var _hill_assist_active: bool = false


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
	if _chart_drawer != null:
		_chart_drawer.cleanup()
		_chart_drawer = null
	_draw_state.clear()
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
	# Guard DisplayServer.get_display_safe_area() to non-headless mobile (SCEN-v0.1.6-P2-01)
	if not (OS.has_feature("mobile") and DisplayServer.get_name() != "headless"):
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

	if phys_obj != null and phys_obj.has_method("get_wheel_states") and _chart_drawer != null:
		var ws: Variant = phys_obj.call("get_wheel_states")
		if ws is Array:
			_chart_drawer.apply_wheel_array(ws as Array)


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

	if _chart_drawer != null:
		var wheels_var: Variant = d.get("wheels", null)
		if wheels_var is Array:
			_chart_drawer.apply_wheel_array(wheels_var as Array)
		elif d.has("susp_fl"):
			_chart_drawer.apply_susp_fallback(d)


func _draw() -> void:
	if not visible or _chart_drawer == null:
		return
	var font: Font = _font_body if _font_body != null else ThemeDB.fallback_font
	var font_hdr: Font = _font_hdr if _font_hdr != null else font
	if font == null:
		return

	_draw_state["fps"] = _fps
	_draw_state["draw_calls"] = _draw_calls
	_draw_state["primitives"] = _primitives
	_draw_state["speed_kmh"] = _speed_kmh
	_draw_state["rpm"] = _rpm
	_draw_state["gear_label"] = _gear_label
	_draw_state["engine_hp"] = _engine_hp
	_draw_state["engine_nm"] = _engine_nm
	_draw_state["turbo_bar"] = _turbo_bar
	_draw_state["curb_mass_kg"] = _curb_mass_kg
	_draw_state["passengers"] = _passengers
	_draw_state["passenger_mass_kg"] = _passenger_mass_kg
	_draw_state["luggage_kg"] = _luggage_kg
	_draw_state["fuel_mass_kg"] = _fuel_mass_kg
	_draw_state["total_mass_kg"] = _total_mass_kg
	_draw_state["cog_y"] = _cog_y
	_draw_state["air_bar"] = _air_bar
	_draw_state["brake_temp_c"] = _brake_temp_c
	_draw_state["brake_fade_pct"] = _brake_fade_pct
	_draw_state["wetness"] = _wetness
	_draw_state["grip_mu"] = _grip_mu
	_draw_state["g_lat"] = _g_lat
	_draw_state["g_lon"] = _g_lon
	_draw_state["roll_deg"] = _roll_deg
	_draw_state["pitch_deg"] = _pitch_deg
	_draw_state["abs_active"] = _abs_active
	_draw_state["tcs_active"] = _tcs_active
	_draw_state["esc_active"] = _esc_active
	_draw_state["retarder_level"] = _retarder_level
	_draw_state["is_kneeling"] = _is_kneeling
	_draw_state["hill_assist_active"] = _hill_assist_active

	_chart_drawer.draw_overlay(self, _panel_rect, _bg_sb, font, font_hdr, FLAG_NAMES, _draw_state)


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
