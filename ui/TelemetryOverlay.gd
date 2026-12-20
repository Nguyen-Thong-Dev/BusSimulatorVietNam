class_name TelemetryOverlay
extends Control

# Compact Live Technical Telemetry HUD Overlay (v0.1.0)
# Toggled via T key or HUD button, persisted in ProfileState.telemetry_overlay_enabled.
# Displays live FPS, Draw Calls, Speed, RPM, Gear, Roll/Pitch, Air Bar, Retarder,
# and 4 real-time FL / FR / RL / RR air-suspension compression meters.

const PANEL_WIDTH: float = 252.0
const PANEL_HEIGHT: float = 204.0
const TOP_OFFSET_BELOW_CLUSTER: float = 74.0

var _bus_ref: Node = null
var _panel_rect: Rect2 = Rect2(14.0, 84.0, PANEL_WIDTH, PANEL_HEIGHT)
var _bg_sb: StyleBoxFlat = null

var _fps: int = 60
var _draw_calls: int = 0
var _speed_kmh: float = 0.0
var _rpm: float = 650.0
var _gear_label: String = "N"
var _roll_deg: float = 0.0
var _pitch_deg: float = 0.0
var _air_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _retarder_level: int = 0
var _susp: Array[float] = [0.42, 0.42, 0.42, 0.42]

var _refresh_accum: float = 0.0


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bg_sb = StyleBoxFlat.new()
	_bg_sb.bg_color = Color(0.05, 0.08, 0.12, 0.80)
	_bg_sb.border_color = Color(0.32, 0.50, 0.68, 0.72)
	_bg_sb.set_border_width_all(1)
	_bg_sb.set_corner_radius_all(8)
	_connect_signals()
	resized.connect(_update_layout)
	_sync_visibility_from_profile()
	_update_layout()


func _exit_tree() -> void:
	_disconnect_signals()
	_bus_ref = null


func bind_bus(bus: Node) -> void:
	_bus_ref = bus


func set_overlay_enabled(enabled: bool) -> void:
	visible = enabled
	if visible:
		_update_layout()
		queue_redraw()


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.connect(_on_bus_telemetry_updated)
	if not EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.connect(_on_bus_speed_changed)
	if not EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.connect(_on_bus_drivetrain_changed)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.disconnect(_on_bus_telemetry_updated)
	if EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.disconnect(_on_bus_speed_changed)
	if EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.disconnect(_on_bus_drivetrain_changed)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)


func _sync_visibility_from_profile() -> void:
	visible = ProfileState.telemetry_overlay_enabled if ProfileState != null else false
	if visible:
		queue_redraw()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED:
		_update_layout()


func _update_layout() -> void:
	var vp: Vector2 = get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0:
		return
	var safe_margins: Vector4 = _compute_safe_margins(vp)
	var pad_l: float = maxf(14.0, safe_margins.x + 10.0)
	var pad_top: float = maxf(10.0, safe_margins.y + 8.0)
	_panel_rect = Rect2(pad_l, pad_top + TOP_OFFSET_BELOW_CLUSTER, PANEL_WIDTH, PANEL_HEIGHT)
	queue_redraw()


func _compute_safe_margins(vp: Vector2) -> Vector4:
	# Returns Vector4(left, top, right, bottom) in logical viewport coordinates.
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


func _process(delta: float) -> void:
	if not visible:
		return
	_refresh_accum += delta
	if _refresh_accum < 0.05:
		return
	_refresh_accum = 0.0

	_fps = int(Engine.get_frames_per_second())
	_draw_calls = int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))

	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("get_telemetry_snapshot"):
		var snap: Variant = _bus_ref.call("get_telemetry_snapshot")
		if snap is Dictionary:
			_apply_telemetry_dict(snap as Dictionary)

	queue_redraw()


func _apply_telemetry_dict(d: Dictionary) -> void:
	if d.has("speed_kmh"):
		_speed_kmh = float(d["speed_kmh"])
	if d.has("rpm"):
		_rpm = float(d["rpm"])
	if d.has("gear_label"):
		_gear_label = str(d["gear_label"])
	if d.has("roll_deg"):
		_roll_deg = float(d["roll_deg"])
	elif d.has("body_roll_deg"):
		_roll_deg = float(d["body_roll_deg"])
	if d.has("pitch_deg"):
		_pitch_deg = float(d["pitch_deg"])
	elif d.has("body_pitch_deg"):
		_pitch_deg = float(d["body_pitch_deg"])
	if d.has("air_pressure_bar"):
		_air_bar = float(d["air_pressure_bar"])
	elif d.has("air_bar"):
		_air_bar = float(d["air_bar"])
	if d.has("retarder_level"):
		_retarder_level = int(d["retarder_level"])

	var arr: Variant = d.get("wheel_compressions", d.get("wheel_compression", d.get("suspension_compression", null)))
	if arr is Array and (arr as Array).size() >= 4:
		var a: Array = arr as Array
		var max_comp_m: float = 0.42
		if _bus_ref != null and is_instance_valid(_bus_ref):
			var rest_v: Variant = _bus_ref.get("suspension_rest_m")
			if rest_v is float or rest_v is int:
				max_comp_m = maxf(float(rest_v), 0.15)
		for i: int in range(4):
			_susp[i] = clampf(float(a[i]) / max_comp_m, 0.0, 1.0)
	elif d.has("susp_fl"):
		_susp[0] = clampf(float(d.get("susp_fl", 0.0)), 0.0, 1.0)
		_susp[1] = clampf(float(d.get("susp_fr", 0.0)), 0.0, 1.0)
		_susp[2] = clampf(float(d.get("susp_rl", 0.0)), 0.0, 1.0)
		_susp[3] = clampf(float(d.get("susp_rr", 0.0)), 0.0, 1.0)
	elif d.has("fl_compression"):
		_susp[0] = clampf(float(d.get("fl_compression", 0.0)), 0.0, 1.0)
		_susp[1] = clampf(float(d.get("fr_compression", 0.0)), 0.0, 1.0)
		_susp[2] = clampf(float(d.get("rl_compression", 0.0)), 0.0, 1.0)
		_susp[3] = clampf(float(d.get("rr_compression", 0.0)), 0.0, 1.0)


func _draw() -> void:
	if not visible:
		return
	var font: Font = get_theme_default_font()
	if font == null:
		return

	var r: Rect2 = _panel_rect
	# Translucent dark slate backing + crisp border
	if _bg_sb != null:
		draw_style_box(_bg_sb, r)

	var x0: float = r.position.x + 10.0
	var x_mid: float = r.position.x + r.size.x * 0.52
	var y: float = r.position.y + 18.0

	var col_header: Color = Color(0.56, 0.86, 1.0, 1.0)
	var col_label: Color = Color(0.72, 0.78, 0.86, 1.0)
	var col_val: Color = Color(0.96, 0.98, 1.0, 1.0)

	# Header
	draw_string(font, Vector2(x0, y), "THONG SO KY THUAT (TELEMETRY)", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_header)
	y += 6.0
	draw_line(Vector2(x0, y), Vector2(r.end.x - 10.0, y), Color(0.30, 0.45, 0.60, 0.50), 1.0)
	y += 16.0

	# Row 1: FPS & Draw Calls
	var fps_col: Color = Color(0.38, 0.94, 0.56) if _fps >= 50 else (Color(1.0, 0.80, 0.25) if _fps >= 30 else Color(1.0, 0.36, 0.36))
	var dc_col: Color = Color(0.38, 0.94, 0.56) if _draw_calls <= 280 else (Color(1.0, 0.80, 0.25) if _draw_calls <= GameConstants.MAX_DRAW_CALLS_MOBILE else Color(1.0, 0.36, 0.36))
	draw_string(font, Vector2(x0, y), "FPS: %d" % _fps, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, fps_col)
	draw_string(font, Vector2(x_mid, y), "DC: %d/%d" % [_draw_calls, GameConstants.MAX_DRAW_CALLS_MOBILE], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, dc_col)
	y += 18.0

	# Row 2: Speed & Gear
	draw_string(font, Vector2(x0, y), "TOC DO: %.1f km/h" % absf(_speed_kmh), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, col_val)
	draw_string(font, Vector2(x_mid + 14.0, y), "SO: %s" % _gear_label, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(1.0, 0.82, 0.28))
	y += 18.0

	# Row 3: RPM & Retarder
	draw_string(font, Vector2(x0, y), "RPM: %d" % int(round(_rpm)), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, col_val)
	var ret_col: Color = Color(1.0, 0.72, 0.20) if _retarder_level > 0 else col_label
	draw_string(font, Vector2(x_mid, y), "RETARDER: %d/3" % _retarder_level, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, ret_col)
	y += 18.0

	# Row 4: Roll & Pitch
	draw_string(font, Vector2(x0, y), "ROLL: %+.1f deg" % _roll_deg, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, col_val)
	draw_string(font, Vector2(x_mid, y), "PITCH: %+.1f deg" % _pitch_deg, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, col_val)
	y += 18.0

	# Row 5: Air Pressure
	var air_col: Color = Color(1.0, 0.34, 0.32) if _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR else Color(0.42, 0.88, 1.0)
	draw_string(font, Vector2(x0, y), "AP SUAT HOI: %.1f / %.0f bar" % [_air_bar, GameConstants.AIR_PRESSURE_MAX_BAR], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, air_col)
	y += 16.0

	# Section: 4 Air-Suspension Compression Bar Meters (FL / FR / RL / RR)
	draw_string(font, Vector2(x0, y), "GIAM XOC KHI NEN (FL / FR / RL / RR)", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col_label)
	y += 6.0

	var labels: Array[String] = ["FL", "FR", "RL", "RR"]
	var bar_area_w: float = r.size.x - 20.0
	var slot_w: float = (bar_area_w - 18.0) / 4.0
	var bar_h: float = 44.0

	for i: int in range(4):
		var bx: float = x0 + float(i) * (slot_w + 6.0)
		var bar_rect: Rect2 = Rect2(bx, y, slot_w, bar_h)
		draw_rect(bar_rect, Color(0.11, 0.16, 0.22, 0.90), true)
		draw_rect(bar_rect, Color(0.32, 0.44, 0.56, 0.65), false, 1.0)

		var c_ratio: float = clampf(_susp[i], 0.0, 1.0)
		var fill_h: float = maxf(2.0, (bar_h - 4.0) * c_ratio)
		var fill_col: Color = Color(0.28, 0.84, 0.96)
		if c_ratio > 0.82:
			fill_col = Color(1.0, 0.36, 0.30)
		elif c_ratio > 0.62:
			fill_col = Color(1.0, 0.76, 0.22)
		elif c_ratio > 0.30:
			fill_col = Color(0.34, 0.90, 0.58)
		var fill_rect: Rect2 = Rect2(bx + 2.0, y + bar_h - 2.0 - fill_h, slot_w - 4.0, fill_h)
		draw_rect(fill_rect, fill_col, true)

		var pct_str: String = "%d%%" % int(round(c_ratio * 100.0))
		draw_string(font, Vector2(bx + 4.0, y + 14.0), labels[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.95, 0.98, 1.0))
		draw_string(font, Vector2(bx + 4.0, y + bar_h - 5.0), pct_str, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.05, 0.08, 0.12) if c_ratio > 0.35 else col_label)


func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	_apply_telemetry_dict(telemetry)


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


func _on_settings_changed() -> void:
	_sync_visibility_from_profile()
