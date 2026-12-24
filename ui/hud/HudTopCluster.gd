extends RefCounted

# Top-Left Pause/Eye/Clock Stack, Center-Top 40px 7-Segment LCD Borderless Telemetry Strip,
# Larger Toast & Warning Banners, 4-Mode Camera Labels, Right PiP Mirror & Vehicle State (v0.1.19)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")

const BRAKE_TEMP_SHOW_C: float = 220.0
const BRAKE_TEMP_WARN_C: float = 280.0
const BRAKE_TEMP_CRIT_C: float = 360.0

# Live vehicle telemetry state
var speed_kmh: float = 0.0
var rpm: float = 620.0
var gear_label: String = "P"
var gearbox_mode: int = GameConstants.GearboxMode.AUTO
var auto_gear: int = GameConstants.AutoGear.PARK
var current_gear: int = 0
var retarder_level: int = 0
var parking_brake: bool = true
var air_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var fuel_liters: float = 323.0
var max_fuel_liters: float = 380.0
var brake_temp_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var is_tipped: bool = false

var headlights_on: bool = false
var high_beam_on: bool = false
var turn_dir: int = 0
var hazard_on: bool = false
var wiper_level: int = 0
var door_front_open: bool = false
var luggage_mode_id: String = "CLOSED"
var luggage_any_open: bool = false
var is_kneeling: bool = false
var camera_mode_id: String = "COCKPIT_1P"
var is_cockpit_1p: bool = true
var is_chase_3p: bool = false
var is_wheel_front: bool = false
var is_cinematic: bool = false

# In-game clock & toast/warning banner state
var game_hour_24: float = 10.20
var clock_accum_sec: float = 0.0
var toast_text: String = ""
var toast_timer: float = 0.0

var banner_kind: int = 0
var banner_pulse: bool = false
var banner_alpha_q: int = 0
var banner_msg: String = ""
var banner_alpha: float = 1.0
var banner_txt_col: Color = _BatcherScript.COL_WHITE

# Optional Right PiP Mirror Panel (COCKPIT_1P only when enabled)
var _pip_panel: PanelContainer = null
var _pip_tex_rect: TextureRect = null
var _pip_sb: StyleBox = null
var _cb_static_dirty: Callable = Callable()
var _cb_dynamic_dirty: Callable = Callable()


func connect_bus_signals(cb_static_dirty: Callable, cb_dynamic_dirty: Callable) -> void:
	_cb_static_dirty = cb_static_dirty
	_cb_dynamic_dirty = cb_dynamic_dirty
	_wire_bus_signals(true)

func disconnect_bus_signals() -> void:
	_wire_bus_signals(false)
	_cb_static_dirty = Callable()
	_cb_dynamic_dirty = Callable()

func _wire_bus_signals(do_connect: bool) -> void:
	if EventBus == null:
		return
	var pairs: Array[Array] = [
		["bus_speed_changed", _on_speed],
		["bus_drivetrain_changed", _on_drivetrain],
		["bus_fuel_changed", _on_fuel],
		["bus_lights_changed", _on_lights],
		["bus_wipers_changed", _on_wipers],
		["bus_doors_state_changed", _on_doors],
		["bus_luggage_doors_changed", _on_luggage],
		["bus_kneeling_changed", _on_kneel],
		["time_of_day_changed", _on_time],
		["player_profile_updated", _on_profile_updated],
	]
	for pair: Array in pairs:
		var sig: String = str(pair[0])
		var cb: Callable = pair[1] as Callable
		if not EventBus.has_signal(sig):
			continue
		if do_connect and not EventBus.is_connected(sig, cb):
			EventBus.connect(sig, cb)
		elif (not do_connect) and EventBus.is_connected(sig, cb):
			EventBus.disconnect(sig, cb)

func _emit_static_dirty() -> void:
	if _cb_static_dirty.is_valid():
		_cb_static_dirty.call()

func _on_speed(spd: float, r: float, g_lbl: String) -> void:
	speed_kmh = spd
	rpm = r
	gear_label = g_lbl

func _on_drivetrain(gm: int, ag: int, cg: int, rl: int, pb: bool, air: float) -> void:
	gearbox_mode = gm
	auto_gear = ag
	current_gear = cg
	retarder_level = clampi(rl, 0, GameConstants.RETARDER_MAX_LEVEL)
	parking_brake = pb
	air_bar = clampf(air, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)
	_emit_static_dirty()

func _on_fuel(f_l: float, max_l: float) -> void:
	fuel_liters = maxf(f_l, 0.0)
	max_fuel_liters = maxf(max_l, 50.0)

func _on_lights(hl: bool, hb: bool, td: int, hz: bool) -> void:
	headlights_on = hl
	high_beam_on = hb
	turn_dir = td
	hazard_on = hz
	_emit_static_dirty()

func _on_wipers(wl: int) -> void:
	wiper_level = wl
	_emit_static_dirty()

func _on_doors(f_open: bool, _m_open: bool) -> void:
	door_front_open = f_open
	_emit_static_dirty()

func _on_luggage(mode_id: String, states: Array) -> void:
	apply_luggage_doors(mode_id, states)
	_emit_static_dirty()

func _on_kneel(kneeling: bool, _offset_m: float) -> void:
	is_kneeling = kneeling
	_emit_static_dirty()

func _on_time(hour_24: float) -> void:
	set_time_of_day(hour_24)
	_on_profile_updated()

func _on_profile_updated() -> void:
	if _cb_dynamic_dirty.is_valid():
		_cb_dynamic_dirty.call()


func build_pip_mirror_panel(parent_ctrl: Control) -> void:
	_pip_sb = GameTheme.make_skin_panel("glass_card", 4.0, 4.0)

	_pip_panel = PanelContainer.new()
	_pip_panel.name = "RightPipMirrorPanel"
	_pip_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pip_panel.visible = false
	_pip_panel.add_theme_stylebox_override("panel", _pip_sb)
	parent_ctrl.add_child(_pip_panel)

	_pip_tex_rect = TextureRect.new()
	_pip_tex_rect.name = "RightPipMirrorTex"
	_pip_tex_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pip_tex_rect.custom_minimum_size = Vector2(108.0, 164.0)
	_pip_tex_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_pip_tex_rect.stretch_mode = TextureRect.STRETCH_SCALE
	_pip_tex_rect.flip_h = true
	_pip_panel.add_child(_pip_tex_rect)


func sync_pip_rect(rect_pip: Rect2) -> void:
	if _pip_panel != null and is_instance_valid(_pip_panel):
		_pip_panel.position = rect_pip.position
		_pip_panel.size = rect_pip.size


func refresh_pip_mirror(hud_visible: bool, hidden_for_modal: bool, cam_rig: Node) -> void:
	if _pip_panel == null or not is_instance_valid(_pip_panel) or _pip_tex_rect == null:
		return
	var mirrors_pref: bool = ProfileState.mirrors_enabled if ProfileState != null else true
	var pip_pref: bool = ProfileState.right_pip_mirror_enabled if ProfileState != null else false
	var show_pip: bool = hud_visible and not hidden_for_modal and is_cockpit_1p and mirrors_pref and pip_pref
	if cam_rig != null and cam_rig.has_method("set_right_pip_enabled"):
		cam_rig.call("set_right_pip_enabled", pip_pref and mirrors_pref)
	if show_pip and cam_rig != null and cam_rig.has_method("is_right_mirror_rendering"):
		if not bool(cam_rig.call("is_right_mirror_rendering")):
			show_pip = false
	if show_pip and cam_rig != null and cam_rig.has_method("get_right_mirror_texture"):
		var tex_var: Variant = cam_rig.call("get_right_mirror_texture")
		if tex_var is Texture2D:
			_pip_tex_rect.texture = tex_var as Texture2D
			_pip_panel.visible = true
			return
	_pip_panel.visible = false
	if not show_pip:
		_pip_tex_rect.texture = null


func cleanup() -> void:
	disconnect_bus_signals()
	if _pip_tex_rect != null and is_instance_valid(_pip_tex_rect):
		_pip_tex_rect.texture = null
	if _pip_panel != null and is_instance_valid(_pip_panel):
		_pip_panel.remove_theme_stylebox_override("panel")
	_pip_tex_rect = null
	_pip_panel = null
	_pip_sb = null


func sync_clock_from_environment(env_lighting: Node) -> void:
	var preset: int = GameConstants.TimePreset.DAY
	if env_lighting != null and is_instance_valid(env_lighting) and env_lighting.has_method("get_time_preset"):
		preset = int(env_lighting.call("get_time_preset"))
	elif ProfileState != null:
		preset = ProfileState.departure_time_preset
	match preset:
		GameConstants.TimePreset.SUNSET:
			game_hour_24 = 17.75
		GameConstants.TimePreset.NIGHT:
			game_hour_24 = 21.50
		_:
			game_hour_24 = 10.20
	clock_accum_sec = 0.0


func set_time_of_day(hour_24: float) -> void:
	game_hour_24 = fposmod(hour_24, 24.0)
	clock_accum_sec = 0.0

func tick(dt: float) -> void:
	clock_accum_sec += dt
	if toast_timer > 0.0:
		toast_timer = maxf(0.0, toast_timer - dt)

func get_clock_total_minutes() -> int:
	var total_m: int = int(floor(game_hour_24 * 60.0)) + int(floor(clock_accum_sec / 20.0))
	return posmod(total_m, 1440)

func get_clock_text() -> String:
	var tm: int = get_clock_total_minutes()
	@warning_ignore("integer_division")
	var hh: int = tm / 60
	var mm: int = tm % 60
	return "%02d:%02d" % [hh, mm]

func show_toast(msg: String, duration: float = 1.8) -> void:
	toast_text = msg
	toast_timer = duration

func get_camera_index_label(mode_id: String) -> String:
	var u: String = mode_id.to_upper()
	if u.contains("COCKPIT") or u.contains("1P"): return "1/4"
	if u.contains("WHEEL"): return "3/4"
	if u.contains("CINEMATIC") or u.contains("ORBIT"): return "4/4"
	return "2/4"


func get_camera_toast_label(mode_id: String) -> String:
	var u: String = mode_id.to_upper()
	if u.contains("COCKPIT") or u.contains("1P"):
		return "%s (1/4)" % _t("hud_cam_1p", "Buồng Lái 1P")
	if u.contains("WHEEL"):
		return "%s (3/4)" % _t("hud_cam_wheel", "Góc Bánh Trước")
	if u.contains("CINEMATIC") or u.contains("ORBIT"):
		return "%s (4/4)" % _t("hud_cam_cinematic", "Góc Điện Ảnh")
	return "%s (2/4)" % _t("hud_cam_3p", "Góc Nhìn 3P (360°)")


func apply_camera_mode(mode_id: String) -> bool:
	camera_mode_id = mode_id
	var u: String = mode_id.to_upper()
	var next_1p: bool = (u.contains("COCKPIT") or u == "1P" or u == "0")
	is_wheel_front = u.contains("WHEEL") or u == "2"
	is_cinematic = u.contains("CINEMATIC") or u.contains("ORBIT") or u == "3"
	is_chase_3p = (not next_1p) and (not is_wheel_front) and (not is_cinematic)
	if next_1p != is_cockpit_1p:
		is_cockpit_1p = next_1p
		return true
	return false


func apply_luggage_doors(mode_id: String, door_states: Array) -> void:
	luggage_mode_id = mode_id
	var any_open: bool = false
	for st: Variant in door_states:
		if bool(st):
			any_open = true
			break
	luggage_any_open = any_open or (mode_id.to_upper() != "CLOSED" and not mode_id.is_empty())


func apply_telemetry_dict(telemetry: Dictionary) -> bool:
	var cockpit_changed: bool = false
	if telemetry.has("speed_kmh"): speed_kmh = float(telemetry["speed_kmh"])
	if telemetry.has("engine_rpm"): rpm = float(telemetry["engine_rpm"])
	elif telemetry.has("rpm"): rpm = float(telemetry["rpm"])
	if telemetry.has("gear_label"): gear_label = str(telemetry["gear_label"])
	if telemetry.has("gearbox_mode"): gearbox_mode = int(telemetry["gearbox_mode"])
	if telemetry.has("auto_gear"): auto_gear = int(telemetry["auto_gear"])
	if telemetry.has("current_gear"): current_gear = int(telemetry["current_gear"])
	if telemetry.has("air_pressure_bar"): air_bar = float(telemetry["air_pressure_bar"])
	elif telemetry.has("air_bar"): air_bar = float(telemetry["air_bar"])
	if telemetry.has("fuel_liters"): fuel_liters = maxf(float(telemetry["fuel_liters"]), 0.0)
	if telemetry.has("max_fuel_liters"): max_fuel_liters = maxf(float(telemetry["max_fuel_liters"]), 50.0)
	if telemetry.has("brake_temp_c"): brake_temp_c = float(telemetry["brake_temp_c"])
	elif telemetry.has("brake_temp"): brake_temp_c = float(telemetry["brake_temp"])
	if telemetry.has("retarder_level"): retarder_level = int(telemetry["retarder_level"])
	if telemetry.has("parking_brake"): parking_brake = bool(telemetry["parking_brake"])
	if telemetry.has("is_rolled_over"): is_tipped = bool(telemetry["is_rolled_over"])
	elif telemetry.has("is_tipped"): is_tipped = bool(telemetry["is_tipped"])
	if telemetry.has("kneeling_enabled"): is_kneeling = bool(telemetry["kneeling_enabled"])
	elif telemetry.has("is_kneeling"): is_kneeling = bool(telemetry["is_kneeling"])
	elif telemetry.has("kneeling"): is_kneeling = bool(telemetry["kneeling"])
	if telemetry.has("headlights_on"): headlights_on = bool(telemetry["headlights_on"])
	if telemetry.has("high_beam_on"): high_beam_on = bool(telemetry["high_beam_on"])
	if telemetry.has("turn_signal_dir"): turn_dir = int(telemetry["turn_signal_dir"])
	if telemetry.has("hazard_on"): hazard_on = bool(telemetry["hazard_on"])
	if telemetry.has("wiper_level"): wiper_level = int(telemetry["wiper_level"])
	if telemetry.has("door_front_open"): door_front_open = bool(telemetry["door_front_open"])
	if telemetry.has("camera_mode_id"):
		var cid: String = str(telemetry["camera_mode_id"])
		if cid != camera_mode_id:
			cockpit_changed = apply_camera_mode(cid)
	elif telemetry.has("camera_mode"):
		var cm: int = int(telemetry["camera_mode"])
		var cm_names: Array[String] = ["COCKPIT_1P", "CHASE_3P", "WHEEL_FRONT", "CINEMATIC"]
		if cm >= 0 and cm < cm_names.size() and cm_names[cm] != camera_mode_id:
			cockpit_changed = apply_camera_mode(cm_names[cm])
	return cockpit_changed


func _t(key: String, fallback: String) -> String:
	if Localization != null:
		var out: String = Localization.t(key)
		if out != key:
			return out
	return fallback


func refresh_banner_scalars(blink_time: float) -> void:
	banner_msg = ""
	banner_txt_col = _BatcherScript.COL_WHITE
	banner_kind = 0
	banner_pulse = false
	banner_alpha_q = 0
	banner_alpha = 1.0

	if is_tipped:
		banner_kind = 1
		banner_pulse = fmod(blink_time, 0.76) < 0.42
		banner_msg = _t("hud_tipped", "XE BỊ NGHIÊNG LẬT! BẤM NÚT CỨU HỘ BÊN TRÁI")
		banner_alpha = 0.96 if banner_pulse else 0.78
		banner_txt_col = Color(1.0, 0.96, 0.90, 1.0)
	elif air_bar < 3.5:
		banner_kind = 5
		banner_pulse = fmod(blink_time, 0.76) < 0.42
		banner_msg = _t("hud_low_air_lock", "KHÓA PHANH HƠI! (<3.5 BAR) ĐẠP GA NẠP HƠI")
		banner_alpha = 0.96 if banner_pulse else 0.78
		banner_txt_col = Color(1.0, 0.96, 0.88, 1.0)
	elif air_bar < GameConstants.AIR_PRESSURE_LOW_BAR:
		banner_kind = 2
		banner_pulse = fmod(blink_time, 0.76) < 0.42
		banner_msg = _t("hud_low_air_warn", "ÁP SUẤT HƠI THẤP (<4.5 BAR)")
		banner_alpha = 0.94 if banner_pulse else 0.76
		banner_txt_col = Color(1.0, 0.95, 0.84, 1.0)
	elif brake_temp_c >= BRAKE_TEMP_CRIT_C:
		banner_kind = 4
		banner_pulse = fmod(blink_time, 0.76) < 0.42
		if Localization != null:
			banner_msg = Localization.tf("hud_brake_hot", [int(round(brake_temp_c))])
		else:
			banner_msg = "PHANH QUÁ NHIỆT (%d C) - BẬT RETARDER!" % int(round(brake_temp_c))
		banner_alpha = 0.96 if banner_pulse else 0.78
		banner_txt_col = Color(1.0, 0.95, 0.88, 1.0)
	elif toast_timer > 0.0 and not toast_text.is_empty():
		banner_kind = 3
		banner_alpha = clampf(toast_timer / 0.35, 0.0, 1.0)
		banner_alpha_q = int(round(banner_alpha * 50.0))
		banner_msg = toast_text
		banner_txt_col.a = banner_alpha


func _strip_layout(r: Rect2) -> Dictionary:
	var digit_h: float = clampf(r.size.y * 0.525, 32.0, 46.0)
	var digit_w: float = digit_h * 0.59
	var digit_gap: float = digit_h * 0.20
	var spd_w: float = digit_w * 3.0 + digit_gap * 2.0
	var spd_x: float = r.position.x + 12.0
	var gear_sz: float = clampf(r.size.y * 0.58, 38.0, 52.0)
	var gear_rect: Rect2 = Rect2(spd_x + spd_w + 10.0, r.position.y + 8.0, gear_sz, gear_sz)
	var rpm_w: float = gear_rect.end.x - spd_x
	var col_x: float = gear_rect.end.x + 12.0
	var ic_sz: float = clampf(r.size.y * 0.24, 15.0, 20.0)
	var bar_x: float = col_x + ic_sz + 6.0
	var val_w: float = 52.0
	var bar_w: float = maxf(32.0, r.end.x - bar_x - val_w - 8.0)
	return {
		"digit_h": digit_h, "digit_w": digit_w, "digit_gap": digit_gap, "spd_w": spd_w, "spd_x": spd_x,
		"gear_rect": gear_rect, "rpm_w": rpm_w, "col_x": col_x, "ic_sz": ic_sz,
		"bar_x": bar_x, "bar_w": bar_w, "val_w": val_w,
		"row1_y": r.position.y + r.size.y * 0.13,
		"row2_y": r.position.y + r.size.y * 0.43,
	}


# --- Static Layer 0 Draw Passes ---

func queue_static_skins(
	b: _BatcherScript,
	lay: _LayoutScript,
	pressed_btn_id: String,
	hud_clean_mode: bool,
	ga: float,
	low_air: bool,
	blink_fast: bool
) -> void:
	var p_on: bool = (pressed_btn_id == "pause")
	b.queue_disc(lay.rect_pause, _BatcherScript.DISC_ACTIVE if p_on else _BatcherScript.DISC_IDLE, Color.WHITE)
	b.queue_disc_icon(lay.rect_pause, "pause", _BatcherScript.COL_WHITE, false, 0.52)

	b.queue_disc(lay.rect_eye_clean, _BatcherScript.DISC_ACTIVE if hud_clean_mode else _BatcherScript.DISC_IDLE, Color.WHITE)
	b.queue_disc_icon(lay.rect_eye_clean, "eye_slash" if hud_clean_mode else "eye_open", _BatcherScript.COL_WHITE, false, 0.56)

	b.queue_glass_card(lay.rect_clock, Color(1.0, 1.0, 1.0, ga))

	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var strip_tint: Color = Color(1.0, 0.72, 0.70, ga) if (low_air and blink_fast) else Color(1.0, 1.0, 1.0, ga)
		b.queue_glass_card(r, strip_tint)
		var m: Dictionary = _strip_layout(r)
		var gear_rect: Rect2 = m["gear_rect"] as Rect2
		if gear_label == "R":
			b.queue_crimson_tile(gear_rect, Color(1.0, 1.0, 1.0, ga))
		elif gear_label == "P" or gear_label == "N":
			b.queue_amber_tile(gear_rect, Color(0.84, 0.76, 0.66, ga * 0.88))
		else:
			b.queue_amber_tile(gear_rect, Color(1.0, 1.0, 1.0, ga))

		var ic_sz: float = float(m["ic_sz"])
		var col_x: float = float(m["col_x"])
		b.queue_atlas_icon(Rect2(col_x, float(m["row1_y"]), ic_sz, ic_sz), "air_gauge", b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
		b.queue_atlas_icon(Rect2(col_x, float(m["row2_y"]), ic_sz, ic_sz), "fuel", b.mod_a(_BatcherScript.COL_GOOD, ga))


func draw_static_bars(canvas: CanvasItem, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x <= 10.0:
		return
	var m: Dictionary = _strip_layout(r)
	var track_col: Color = b.mod_a(Color(0.18, 0.21, 0.26, 0.86), ga)
	b.draw_solid_bar_on(canvas, Rect2(float(m["spd_x"]), r.end.y - 8.0, float(m["rpm_w"]), 4.0), track_col)
	var ic_sz: float = float(m["ic_sz"])
	var bar_x: float = float(m["bar_x"])
	var bar_w: float = float(m["bar_w"])
	b.draw_solid_bar_on(canvas, Rect2(bar_x, float(m["row1_y"]) + (ic_sz - 6.5) * 0.5, bar_w, 6.5), track_col)
	b.draw_solid_bar_on(canvas, Rect2(bar_x, float(m["row2_y"]) + (ic_sz - 6.5) * 0.5, bar_w, 6.5), track_col)


func draw_static_text_disp(canvas: CanvasItem, f_disp: Font, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var m: Dictionary = _strip_layout(r)
		var gear_rect: Rect2 = m["gear_rect"] as Rect2
		var g_fs: int = 21 if gear_rect.size.y >= 42.0 else 19
		canvas.draw_string(f_disp, Vector2(gear_rect.position.x, gear_rect.position.y + gear_rect.size.y * 0.5 + float(g_fs) * 0.36), gear_label, HORIZONTAL_ALIGNMENT_CENTER, gear_rect.size.x, g_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))


func draw_static_text_body(canvas: CanvasItem, f_body: Font, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var m: Dictionary = _strip_layout(r)
		canvas.draw_string(f_body, Vector2(float(m["spd_x"]), r.position.y + 8.0 + float(m["digit_h"]) + 12.0), "km/h", HORIZONTAL_ALIGNMENT_CENTER, float(m["spd_w"]), 11, b.mod_a(_BatcherScript.COL_MUTED, ga))


# --- Dynamic Layer 1 Draw Passes ---

func queue_dynamic_skins(b: _BatcherScript, lay: _LayoutScript) -> void:
	if banner_msg.is_empty():
		return
	var col: Color = Color(1.0, 1.0, 1.0, banner_alpha)
	if banner_kind == 1 or banner_kind == 4 or banner_kind == 5:
		b.queue_crimson_tile(lay.rect_banner, col)
	elif banner_kind == 2:
		b.queue_amber_tile(lay.rect_banner, col)
	else:
		b.queue_glass_card(lay.rect_banner, col)


func draw_dynamic_bars(dyn_canvas: CanvasItem, b: _BatcherScript, lay: _LayoutScript, ga: float, low_air: bool, blink_fast: bool) -> void:
	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x <= 10.0:
		return
	var m: Dictionary = _strip_layout(r)
	var rpm_ratio: float = clampf((rpm - 500.0) / 1750.0, 0.0, 1.0)
	var rpm_col: Color = _BatcherScript.COL_GOOD if rpm_ratio < 0.70 else (_BatcherScript.COL_AMBER_HI if rpm_ratio < 0.88 else _BatcherScript.COL_CRIMSON_HI)
	b.draw_solid_bar_on(dyn_canvas, Rect2(float(m["spd_x"]), r.end.y - 8.0, maxf(2.0, float(m["rpm_w"]) * rpm_ratio), 4.0), b.mod_a(rpm_col, ga))

	var ic_sz: float = float(m["ic_sz"])
	var bar_x: float = float(m["bar_x"])
	var bar_w: float = float(m["bar_w"])
	var air_ratio: float = clampf(air_bar / GameConstants.AIR_PRESSURE_MAX_BAR, 0.0, 1.0)
	var air_col: Color = _BatcherScript.COL_CRIMSON_HI if low_air else _BatcherScript.COL_AMBER_HI
	b.draw_solid_bar_on(dyn_canvas, Rect2(bar_x, float(m["row1_y"]) + (ic_sz - 6.5) * 0.5, maxf(2.0, bar_w * air_ratio), 6.5), b.mod_a(air_col, ga))

	var fuel_ratio: float = clampf(fuel_liters / maxf(max_fuel_liters, 1.0), 0.0, 1.0)
	var fuel_col: Color = _BatcherScript.COL_CRIMSON_HI if fuel_liters < 45.0 else (_BatcherScript.COL_AMBER_HI if fuel_liters < 100.0 else _BatcherScript.COL_GOOD)
	b.draw_solid_bar_on(dyn_canvas, Rect2(bar_x, float(m["row2_y"]) + (ic_sz - 6.5) * 0.5, maxf(2.0, bar_w * fuel_ratio), 6.5), b.mod_a(fuel_col, ga))

	if brake_temp_c >= BRAKE_TEMP_SHOW_C:
		var bt_rect: Rect2 = Rect2(r.end.x - 54.0, r.end.y - 20.0, 46.0, 15.0)
		var bt_bg: Color = (_BatcherScript.COL_CRIMSON if blink_fast else _BatcherScript.COL_CRIMSON_DEEP) if brake_temp_c >= BRAKE_TEMP_CRIT_C else (_BatcherScript.COL_AMBER if brake_temp_c > BRAKE_TEMP_WARN_C else _BatcherScript.COL_AMBER_DEEP)
		b.draw_solid_bar_on(dyn_canvas, bt_rect, b.mod_a(bt_bg, ga))


func push_dynamic_vectors(b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var m: Dictionary = _strip_layout(r)
		var spd: int = clampi(int(round(absf(speed_kmh))), 0, 999)
		var lit_col: Color = _BatcherScript.COL_WHITE if spd < 85 else (_BatcherScript.COL_AMBER_HI if spd < 105 else _BatcherScript.COL_CRIMSON_HI)
		b.push_7seg_speedometer(
			Vector2(float(m["spd_x"]), r.position.y + 8.0),
			float(m["digit_w"]),
			float(m["digit_h"]),
			float(m["digit_gap"]),
			spd,
			b.mod_a(lit_col, ga),
			b.mod_a(Color(0.88, 0.90, 0.94, 0.12), ga)
		)


func draw_dynamic_text_disp(dyn_canvas: CanvasItem, f_disp: Font, b: _BatcherScript, lay: _LayoutScript, ga: float, low_air: bool, blink_fast: bool) -> void:
	var clk_fs: int = 12 if lay.is_compact_aspect else 14
	dyn_canvas.draw_string(f_disp, Vector2(lay.rect_clock.position.x, lay.rect_clock.position.y + lay.rect_clock.size.y * 0.5 + float(clk_fs) * 0.36), get_clock_text(), HORIZONTAL_ALIGNMENT_CENTER, lay.rect_clock.size.x, clk_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))

	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var m: Dictionary = _strip_layout(r)
		var ic_sz: float = float(m["ic_sz"])
		var val_fs: int = 12 if lay.is_compact_aspect else 13
		var air_col: Color = _BatcherScript.COL_CRIMSON_HI if (low_air and blink_fast) else _BatcherScript.COL_WHITE
		dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 56.0, float(m["row1_y"]) + ic_sz * 0.5 + 4.5), "%.1fb" % air_bar, HORIZONTAL_ALIGNMENT_RIGHT, 48.0, val_fs, b.mod_a(air_col, ga))

		var fuel_col: Color = _BatcherScript.COL_CRIMSON_HI if fuel_liters < 45.0 else _BatcherScript.COL_WHITE
		dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 56.0, float(m["row2_y"]) + ic_sz * 0.5 + 4.5), "%d L" % int(round(fuel_liters)), HORIZONTAL_ALIGNMENT_RIGHT, 48.0, val_fs, b.mod_a(fuel_col, ga))

		var bal_vnd: int = ProfileState.balance_vnd if ProfileState != null else 25000000
		var vnd_str: String = Localization.format_vnd(bal_vnd, true) if Localization != null else ("%d đ" % bal_vnd)
		var vnd_x: float = float(m["col_x"])
		var vnd_w: float = (r.end.x - vnd_x - (60.0 if brake_temp_c >= BRAKE_TEMP_SHOW_C else 8.0))
		var vnd_fs: int = 13 if lay.is_compact_aspect else 15
		dyn_canvas.draw_string(f_disp, Vector2(vnd_x, r.end.y - 7.5), vnd_str, HORIZONTAL_ALIGNMENT_LEFT, maxf(68.0, vnd_w), vnd_fs, b.mod_a(_BatcherScript.COL_GOLD, ga))

		if brake_temp_c >= BRAKE_TEMP_SHOW_C:
			dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 54.0, r.end.y - 8.0), "%dC" % int(round(brake_temp_c)), HORIZONTAL_ALIGNMENT_CENTER, 46.0, 10, b.mod_a(_BatcherScript.COL_WHITE, ga))


func draw_dynamic_text_body(dyn_canvas: CanvasItem, f_body: Font, lay: _LayoutScript) -> void:
	if not banner_msg.is_empty():
		var avail_w: float = maxf(60.0, lay.rect_banner.size.x - 20.0)
		var fs: int = 17
		while fs > 12 and f_body.get_string_size(banner_msg, HORIZONTAL_ALIGNMENT_LEFT, -1.0, fs).x > avail_w:
			fs -= 1
		dyn_canvas.draw_string(
			f_body,
			Vector2(lay.rect_banner.position.x + 10.0, lay.rect_banner.position.y + lay.rect_banner.size.y * 0.5 + float(fs) * 0.36),
			banner_msg,
			HORIZONTAL_ALIGNMENT_CENTER,
			avail_w,
			fs,
			banner_txt_col
		)
