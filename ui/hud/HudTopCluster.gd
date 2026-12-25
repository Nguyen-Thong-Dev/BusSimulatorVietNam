extends RefCounted

# Top-Left Pause/Eye/Clock Stack, Center-Top 40px 7-Segment LCD Borderless Telemetry Strip,
# Priority Alert/Toast Banners, 4-Mode Camera Labels, Right PiP Mirror & Vehicle State (v0.1.21)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")

const BRAKE_TEMP_SHOW_C: float = 220.0
const BRAKE_TEMP_WARN_C: float = 280.0
const BRAKE_TEMP_CRIT_C: float = 360.0

# Live vehicle telemetry state
var speed_kmh: float = 0.0
var rpm: float = 0.0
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
var is_stuck: bool = false
var stuck_reason_id: String = ""
var is_out_of_fuel: bool = false
var is_destroyed: bool = false
var integrity_ratio: float = 1.0
var speed_limit_kmh: float = 30.0
var is_overspeed: bool = false
var trip_distance_m: float = 0.0
var _last_blink_fast: bool = false
var engine_state: int = GameConstants.EngineState.OFF
var engine_running: bool = false
var cruise_active: bool = false
var cruise_target_kmh: float = 0.0
var cabin_light_mode: int = GameConstants.CabinLightMode.OFF
var flash_high_beam: bool = false
var engine_off_gas_prompt_timer: float = 0.0
var engine_off_toast_cooldown: float = 0.0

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
		["bus_speed_changed", _on_speed], ["bus_drivetrain_changed", _on_drivetrain],
		["bus_fuel_changed", _on_fuel], ["bus_damage_changed", _on_damage],
		["bus_engine_state_changed", _on_engine_state], ["bus_cruise_control_changed", _on_cruise_control],
		["bus_cabin_lights_changed", _on_cabin_lights], ["bus_flash_high_beam_changed", _on_flash_high_beam],
		["bus_stuck_state_changed", _on_stuck_state], ["bus_lights_changed", _on_lights],
		["bus_wipers_changed", _on_wipers], ["bus_doors_state_changed", _on_doors],
		["bus_luggage_doors_changed", _on_luggage], ["bus_kneeling_changed", _on_kneel],
		["time_of_day_changed", _on_time], ["player_profile_updated", _on_profile_updated],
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
	if _cb_static_dirty.is_valid(): _cb_static_dirty.call()

func _on_speed(spd: float, r: float, g_lbl: String) -> void:
	speed_kmh = spd; rpm = r; gear_label = g_lbl

func _on_drivetrain(gm: int, ag: int, cg: int, rl: int, pb: bool, air: float) -> void:
	gearbox_mode = gm; auto_gear = ag; current_gear = cg
	if gearbox_mode == GameConstants.GearboxMode.MANUAL:
		gear_label = "R" if current_gear < 0 else ("N" if current_gear == 0 else ("M%d" % current_gear))
	else:
		match auto_gear:
			GameConstants.AutoGear.PARK: gear_label = "P"
			GameConstants.AutoGear.REVERSE: gear_label = "R"
			GameConstants.AutoGear.NEUTRAL: gear_label = "N"
			_: gear_label = "D%d" % maxi(current_gear, 1)
	retarder_level = clampi(rl, 0, GameConstants.RETARDER_MAX_LEVEL)
	parking_brake = pb; air_bar = clampf(air, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)
	_emit_static_dirty()

func _on_fuel(f_l: float, max_l: float) -> void:
	var was_low: bool = is_low_fuel_warning()
	fuel_liters = maxf(f_l, 0.0); max_fuel_liters = maxf(max_l, 50.0)
	var next_empty: bool = (fuel_liters <= 0.05)
	if next_empty != is_out_of_fuel or is_low_fuel_warning() != was_low:
		is_out_of_fuel = next_empty; _emit_static_dirty()

func _on_damage(ratio: float, _impact_pos: Vector3) -> void:
	integrity_ratio = clampf(ratio, 0.0, 1.0)
	var next_dest: bool = (integrity_ratio <= 0.01)
	if next_dest != is_destroyed:
		is_destroyed = next_dest; _emit_static_dirty()
	_on_profile_updated()

func _on_engine_state(state: int, running: bool) -> void:
	engine_state = state; engine_running = running
	if state != GameConstants.EngineState.OFF: engine_off_gas_prompt_timer = 0.0
	_emit_static_dirty(); _on_profile_updated()

func _on_cruise_control(enabled: bool, target_kmh: float) -> void:
	cruise_active = enabled; cruise_target_kmh = target_kmh; _emit_static_dirty()

func _on_cabin_lights(mode: int) -> void:
	cabin_light_mode = clampi(mode, 0, 2); _emit_static_dirty()

func _on_flash_high_beam(active: bool) -> void:
	flash_high_beam = active; _emit_static_dirty()

func _on_stuck_state(stuck: bool, reason_id: String) -> void:
	is_stuck = stuck; stuck_reason_id = reason_id; _emit_static_dirty(); _on_profile_updated()

func _on_lights(hl: bool, hb: bool, td: int, hz: bool) -> void:
	headlights_on = hl; high_beam_on = hb; turn_dir = td; hazard_on = hz; _emit_static_dirty()

func _on_wipers(wl: int) -> void:
	wiper_level = wl; _emit_static_dirty()

func _on_doors(f_open: bool, _m_open: bool) -> void:
	door_front_open = f_open; _emit_static_dirty()

func _on_luggage(mode_id: String, states: Array) -> void:
	apply_luggage_doors(mode_id, states); _emit_static_dirty()

func _on_kneel(kneeling: bool, _offset_m: float) -> void:
	is_kneeling = kneeling; _emit_static_dirty()

func _on_time(hour_24: float) -> void:
	set_time_of_day(hour_24); _on_profile_updated()

func _on_profile_updated() -> void:
	if _cb_dynamic_dirty.is_valid(): _cb_dynamic_dirty.call()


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


func refresh_pip_mirror(hud_visible: bool, hidden_for_modal: bool, cam_rig: Node, is_reverse_gear: bool = false) -> void:
	if _pip_panel == null or not is_instance_valid(_pip_panel) or _pip_tex_rect == null:
		return
	var mirrors_pref: bool = ProfileState.mirrors_enabled if ProfileState != null else true
	var pip_pref: bool = ProfileState.right_pip_mirror_enabled if ProfileState != null else false
	var show_pip: bool = hud_visible and not hidden_for_modal and is_cockpit_1p and mirrors_pref and pip_pref and (not is_reverse_gear)
	if cam_rig != null and cam_rig.has_method("set_right_pip_enabled"):
		cam_rig.call("set_right_pip_enabled", pip_pref and mirrors_pref and (not is_reverse_gear))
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
	if _pip_tex_rect != null and is_instance_valid(_pip_tex_rect): _pip_tex_rect.texture = null
	if _pip_panel != null and is_instance_valid(_pip_panel): _pip_panel.remove_theme_stylebox_override("panel")
	_pip_tex_rect = null; _pip_panel = null; _pip_sb = null


func sync_clock_from_environment(env_lighting: Node) -> void:
	if env_lighting != null and is_instance_valid(env_lighting) and env_lighting.has_method("get_current_hour_24"):
		game_hour_24 = fposmod(float(env_lighting.call("get_current_hour_24")), 24.0)
		clock_accum_sec = 0.0
		return
	var preset: int = GameConstants.TimePreset.DAY
	if env_lighting != null and is_instance_valid(env_lighting) and env_lighting.has_method("get_time_preset"):
		preset = int(env_lighting.call("get_time_preset"))
	elif ProfileState != null:
		preset = ProfileState.departure_time_preset
	match preset:
		GameConstants.TimePreset.SUNSET: game_hour_24 = 17.33
		GameConstants.TimePreset.NIGHT: game_hour_24 = 21.50
		_: game_hour_24 = 9.75
	clock_accum_sec = 0.0

func set_time_of_day(hour_24: float) -> void:
	game_hour_24 = fposmod(hour_24, 24.0); clock_accum_sec = 0.0

func tick(dt: float) -> void:
	clock_accum_sec += dt
	if toast_timer > 0.0: toast_timer = maxf(0.0, toast_timer - dt)
	if engine_off_gas_prompt_timer > 0.0: engine_off_gas_prompt_timer = maxf(0.0, engine_off_gas_prompt_timer - dt)
	if engine_off_toast_cooldown > 0.0: engine_off_toast_cooldown = maxf(0.0, engine_off_toast_cooldown - dt)

func is_mph() -> bool:
	return ProfileState != null and ProfileState.speed_unit == "mph"

func display_speed(kmh: float) -> int:
	return int(round(absf(kmh) * (GameConstants.KMH_TO_MPH if is_mph() else 1.0)))

func needs_emergency_rescue() -> bool:
	return is_tipped or is_stuck or is_out_of_fuel or is_destroyed

func is_low_fuel_warning() -> bool:
	return (fuel_liters / maxf(max_fuel_liters, 1.0)) < GameConstants.LOW_FUEL_WARN_RATIO and not is_out_of_fuel

func trigger_engine_off_gas_prompt(hud: Control = null) -> void:
	engine_off_gas_prompt_timer = 2.5
	if engine_off_toast_cooldown > 0.0:
		return
	engine_off_toast_cooldown = 2.0
	var key: String = "hud_engine_off_hint"
	var fb: String = "Động cơ đang tắt! Hãy bấm nút Đề Máy để khởi động"
	if is_out_of_fuel or fuel_liters <= 0.05:
		key = "hud_engine_cannot_start_fuel"
		fb = "Hết dầu diesel! Bấm Cứu Hộ Khẩn Cấp để tiếp dầu"
	elif is_destroyed or integrity_ratio <= 0.01:
		key = "hud_engine_cannot_start_dmg"
		fb = "Xe hư hỏng nặng (0%)! Bấm Cứu Hộ để sửa khẩn cấp"
	var msg: String = _t(key, fb)
	if hud != null and is_instance_valid(hud) and hud.has_method("show_toast"):
		hud.call("show_toast", msg, 2.0)
	else:
		show_toast(msg, 2.0)
		_on_profile_updated()
	GameTheme.emit_ui_sfx("ui_toggle")

func get_clock_total_minutes() -> int:
	var dyn_on: bool = (ProfileState == null or ProfileState.dynamic_day_night_cycle)
	var extra_m: int = 0 if not dyn_on else int(floor(clock_accum_sec / 60.0))
	var total_m: int = int(floor(game_hour_24 * 60.0)) + extra_m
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
	if telemetry.has("fuel_liters"):
		fuel_liters = maxf(float(telemetry["fuel_liters"]), 0.0)
		is_out_of_fuel = (fuel_liters <= 0.05)
	if telemetry.has("max_fuel_liters"): max_fuel_liters = maxf(float(telemetry["max_fuel_liters"]), 50.0)
	if telemetry.has("integrity_ratio"):
		integrity_ratio = clampf(float(telemetry["integrity_ratio"]), 0.0, 1.0)
		is_destroyed = (integrity_ratio <= 0.01)
	if telemetry.has("speed_limit_kmh"): speed_limit_kmh = maxf(float(telemetry["speed_limit_kmh"]), 10.0)
	if telemetry.has("is_overspeed"): is_overspeed = bool(telemetry["is_overspeed"])
	if telemetry.has("trip_distance_m"): trip_distance_m = maxf(float(telemetry["trip_distance_m"]), 0.0)
	if telemetry.has("engine_state"):
		engine_state = int(telemetry["engine_state"])
		engine_running = (engine_state == GameConstants.EngineState.RUNNING)
		if engine_state != GameConstants.EngineState.OFF:
			engine_off_gas_prompt_timer = 0.0
	elif telemetry.has("engine_running"):
		engine_running = bool(telemetry["engine_running"])
		engine_state = GameConstants.EngineState.RUNNING if engine_running else GameConstants.EngineState.OFF
	if telemetry.has("cruise_active"): cruise_active = bool(telemetry["cruise_active"])
	elif telemetry.has("cruise_enabled"): cruise_active = bool(telemetry["cruise_enabled"])
	if telemetry.has("cruise_target_kmh"): cruise_target_kmh = float(telemetry["cruise_target_kmh"])
	if telemetry.has("cabin_light_mode"): cabin_light_mode = clampi(int(telemetry["cabin_light_mode"]), 0, 2)
	if telemetry.has("flash_high_beam"): flash_high_beam = bool(telemetry["flash_high_beam"])
	if telemetry.has("is_stuck"): is_stuck = bool(telemetry["is_stuck"])
	if telemetry.has("stuck_reason_id"): stuck_reason_id = str(telemetry["stuck_reason_id"])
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


func _set_alert_banner(kind: int, msg: String, blink_time: float, period: float, duty: float, hi_a: float, lo_a: float, col: Color) -> void:
	banner_kind = kind
	banner_pulse = fmod(blink_time, period) < duty
	banner_msg = msg
	banner_alpha = hi_a if banner_pulse else lo_a
	banner_txt_col = col


func refresh_banner_scalars(blink_time: float) -> void:
	_last_blink_fast = fmod(blink_time, 0.70) < 0.35
	banner_msg = ""; banner_txt_col = _BatcherScript.COL_WHITE
	banner_kind = 0; banner_pulse = false; banner_alpha_q = 0; banner_alpha = 1.0
	if is_tipped:
		_set_alert_banner(1, _t("hud_tipped", "XE BỊ NGHIÊNG LẬT! BẤM NÚT CỨU HỘ BÊN TRÁI"), blink_time, 0.76, 0.42, 0.96, 0.78, Color(1.0, 0.96, 0.90, 1.0))
	elif is_out_of_fuel:
		_set_alert_banner(6, _t("hud_out_of_fuel", "HẾT DẦU DIESEL! BẤM CỨU HỘ ĐỂ TIẾP DẦU KHẨN CẤP"), blink_time, 0.76, 0.42, 0.96, 0.78, Color(1.0, 0.96, 0.90, 1.0))
	elif is_destroyed:
		_set_alert_banner(7, _t("hud_engine_destroyed", "XE HƯ HỎNG 0%! BẤM CỨU HỘ ĐỂ SỬA XE KHẨN CẤP"), blink_time, 0.76, 0.42, 0.96, 0.78, Color(1.0, 0.96, 0.90, 1.0))
	elif air_bar < GameConstants.AIR_PRESSURE_SPRING_LOCK_BAR:
		_set_alert_banner(5, _t("hud_low_air_lock", "KHÓA PHANH HƠI! (<3.5 BAR) ĐẠP GA NẠP HƠI"), blink_time, 0.76, 0.42, 0.96, 0.78, Color(1.0, 0.96, 0.88, 1.0))
	elif brake_temp_c >= BRAKE_TEMP_CRIT_C:
		var hot_m: String = Localization.tf("hud_brake_hot", [int(round(brake_temp_c))]) if Localization != null else ("PHANH QUÁ NHIỆT (%d C) - BẬT RETARDER!" % int(round(brake_temp_c)))
		_set_alert_banner(4, hot_m, blink_time, 0.76, 0.42, 0.96, 0.78, Color(1.0, 0.95, 0.88, 1.0))
	elif air_bar < GameConstants.AIR_PRESSURE_LOW_BAR:
		_set_alert_banner(2, _t("hud_low_air_warn", "ÁP SUẤT HƠI THẤP (<4.5 BAR)"), blink_time, 0.76, 0.42, 0.94, 0.76, Color(1.0, 0.95, 0.84, 1.0))
	elif is_stuck:
		_set_alert_banner(8, _t("hud_stuck_hint", "Xe bị kẹt hoặc lệch đường! Bấm nút Cứu Hộ bên trái"), blink_time, 0.86, 0.48, 0.94, 0.78, Color(1.0, 0.96, 0.88, 1.0))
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
	var top_a: float = maxf(0.45, ga)
	var c_top: Color = Color(1.0, 1.0, 1.0, top_a)
	var p_on: bool = (pressed_btn_id == "pause")
	b.queue_disc(lay.rect_pause, _BatcherScript.DISC_ACTIVE if p_on else _BatcherScript.DISC_IDLE, c_top)
	b.queue_disc_icon(lay.rect_pause, "pause", b.mod_a(_BatcherScript.COL_WHITE, top_a), false, 0.52)

	b.queue_disc(lay.rect_eye_clean, _BatcherScript.DISC_ACTIVE if hud_clean_mode else _BatcherScript.DISC_IDLE, c_top)
	b.queue_disc_icon(lay.rect_eye_clean, "eye_slash" if hud_clean_mode else "eye_open", b.mod_a(_BatcherScript.COL_WHITE, top_a), false, 0.56)

	b.queue_glass_card(lay.rect_clock, Color(1.0, 1.0, 1.0, ga))
	if ProfileState != null and ProfileState.show_fps_counter and lay.rect_fps_badge.size.x > 1.0:
		b.queue_glass_card(lay.rect_fps_badge, Color(1.0, 1.0, 1.0, ga))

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
		var fuel_ic_col: Color = _BatcherScript.COL_CRIMSON_HI if (is_low_fuel_warning() or is_out_of_fuel) else _BatcherScript.COL_GOOD
		b.queue_atlas_icon(Rect2(col_x, float(m["row2_y"]), ic_sz, ic_sz), "fuel", b.mod_a(fuel_ic_col, ga))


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
		canvas.draw_string(f_body, Vector2(float(m["spd_x"]), r.position.y + 8.0 + float(m["digit_h"]) + 12.0), "mph" if is_mph() else "km/h", HORIZONTAL_ALIGNMENT_CENTER, float(m["spd_w"]), 11, b.mod_a(_BatcherScript.COL_MUTED, ga))


# --- Dynamic Layer 1 Draw Passes ---

func queue_dynamic_skins(b: _BatcherScript, lay: _LayoutScript) -> void:
	if banner_msg.is_empty():
		return
	var col: Color = Color(1.0, 1.0, 1.0, banner_alpha)
	if banner_kind == 1 or banner_kind == 4 or banner_kind == 5 or banner_kind == 6 or banner_kind == 7:
		b.queue_crimson_tile(lay.rect_banner, col)
	elif banner_kind == 2 or banner_kind == 8:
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
	var low_fuel: bool = is_low_fuel_warning()
	var fuel_col: Color = (_BatcherScript.COL_CRIMSON_HI if blink_fast else _BatcherScript.COL_CRIMSON_DEEP) if (low_fuel or is_out_of_fuel) else (_BatcherScript.COL_AMBER_HI if fuel_ratio < 0.30 else _BatcherScript.COL_GOOD)
	b.draw_solid_bar_on(dyn_canvas, Rect2(bar_x, float(m["row2_y"]) + (ic_sz - 6.5) * 0.5, maxf(2.0, bar_w * fuel_ratio), 6.5), b.mod_a(fuel_col, ga))
	if low_fuel:
		var lw_w: float = minf(34.0, bar_w)
		var lw_bg: Color = _BatcherScript.COL_CRIMSON if blink_fast else _BatcherScript.COL_CRIMSON_DEEP
		b.draw_solid_bar_on(dyn_canvas, Rect2(bar_x + bar_w - lw_w, float(m["row2_y"]) + (ic_sz - 13.0) * 0.5, lw_w, 13.0), b.mod_a(lw_bg, ga))

	var show_bt: bool = brake_temp_c >= BRAKE_TEMP_SHOW_C
	if show_bt:
		var bt_rect: Rect2 = Rect2(r.end.x - 54.0, r.end.y - 20.0, 46.0, 15.0)
		var bt_bg: Color = (_BatcherScript.COL_CRIMSON if blink_fast else _BatcherScript.COL_CRIMSON_DEEP) if brake_temp_c >= BRAKE_TEMP_CRIT_C else (_BatcherScript.COL_AMBER if brake_temp_c > BRAKE_TEMP_WARN_C else _BatcherScript.COL_AMBER_DEEP)
		b.draw_solid_bar_on(dyn_canvas, bt_rect, b.mod_a(bt_bg, ga))
	if integrity_ratio < 0.995:
		var hp_x: float = r.end.x - (104.0 if show_bt else 56.0)
		var hp_bg: Color = (_BatcherScript.COL_CRIMSON if blink_fast else _BatcherScript.COL_CRIMSON_DEEP) if integrity_ratio < GameConstants.HEAVY_DAMAGE_WARN_RATIO else (_BatcherScript.COL_AMBER_DEEP if integrity_ratio < 0.75 else Color(0.24, 0.25, 0.28, 0.88))
		b.draw_solid_bar_on(dyn_canvas, Rect2(hp_x, r.end.y - 20.0, 48.0, 15.0), b.mod_a(hp_bg, ga))


func push_dynamic_vectors(b: _BatcherScript, lay: _LayoutScript, ga: float, blink_fast_opt: Variant = null) -> void:
	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var m: Dictionary = _strip_layout(r)
		var spd_abs: float = absf(speed_kmh)
		var spd: int = clampi(display_speed(spd_abs), 0, 999)
		var bf: bool = bool(blink_fast_opt) if (blink_fast_opt is bool) else _last_blink_fast
		var lit_col: Color = _BatcherScript.COL_WHITE
		if is_overspeed or spd_abs >= 105.0:
			lit_col = _BatcherScript.COL_CRIMSON_HI if bf else Color(1.0, 0.62, 0.56, 1.0)
		elif spd_abs >= 85.0:
			lit_col = _BatcherScript.COL_AMBER_HI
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
	if ProfileState != null and ProfileState.show_fps_counter and lay.rect_fps_badge.size.x > 1.0:
		var fps_val: int = int(round(Engine.get_frames_per_second()))
		var fps_col: Color = _BatcherScript.COL_GOOD if fps_val >= 50 else (_BatcherScript.COL_AMBER_HI if fps_val >= 30 else _BatcherScript.COL_CRIMSON_HI)
		var fps_fs: int = 10 if lay.is_compact_aspect else 11
		dyn_canvas.draw_string(f_disp, Vector2(lay.rect_fps_badge.position.x, lay.rect_fps_badge.position.y + lay.rect_fps_badge.size.y * 0.5 + float(fps_fs) * 0.36), "%d FPS" % fps_val, HORIZONTAL_ALIGNMENT_CENTER, lay.rect_fps_badge.size.x, fps_fs, b.mod_a(fps_col, ga))

	var r: Rect2 = lay.rect_cluster_pill
	if r.size.x > 10.0:
		var m: Dictionary = _strip_layout(r)
		var ic_sz: float = float(m["ic_sz"])
		var val_fs: int = 12 if lay.is_compact_aspect else 13
		var air_col: Color = _BatcherScript.COL_CRIMSON_HI if (low_air and blink_fast) else _BatcherScript.COL_WHITE
		dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 56.0, float(m["row1_y"]) + ic_sz * 0.5 + 4.5), "%.1fb" % air_bar, HORIZONTAL_ALIGNMENT_RIGHT, 48.0, val_fs, b.mod_a(air_col, ga))

		var low_fuel: bool = is_low_fuel_warning()
		var fuel_col: Color = _BatcherScript.COL_CRIMSON_HI if (is_out_of_fuel or (low_fuel and blink_fast)) else (_BatcherScript.COL_AMBER_HI if low_fuel else _BatcherScript.COL_WHITE)
		dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 56.0, float(m["row2_y"]) + ic_sz * 0.5 + 4.5), "%d L" % int(round(fuel_liters)), HORIZONTAL_ALIGNMENT_RIGHT, 48.0, val_fs, b.mod_a(fuel_col, ga))
		if low_fuel:
			var lw_w: float = minf(34.0, float(m["bar_w"]))
			dyn_canvas.draw_string(f_disp, Vector2(float(m["bar_x"]) + float(m["bar_w"]) - lw_w, float(m["row2_y"]) + ic_sz * 0.5 + 3.5), "LOW", HORIZONTAL_ALIGNMENT_CENTER, lw_w, 9, b.mod_a(_BatcherScript.COL_WHITE, ga))

		var show_bt: bool = brake_temp_c >= BRAKE_TEMP_SHOW_C
		var show_hp: bool = integrity_ratio < 0.995
		var bal_vnd: int = ProfileState.balance_vnd if ProfileState != null else 25000000
		var vnd_str: String = Localization.format_vnd(bal_vnd, true) if Localization != null else ("%d đ" % bal_vnd)
		var vnd_x: float = float(m["col_x"])
		var right_res: float = (108.0 if (show_bt and show_hp) else (60.0 if (show_bt or show_hp) else 8.0))
		var vnd_w: float = (r.end.x - vnd_x - right_res)
		var vnd_fs: int = 12 if (lay.is_compact_aspect and show_bt and show_hp) else (13 if lay.is_compact_aspect else 15)
		dyn_canvas.draw_string(f_disp, Vector2(vnd_x, r.end.y - 7.5), vnd_str, HORIZONTAL_ALIGNMENT_LEFT, maxf(64.0, vnd_w), vnd_fs, b.mod_a(_BatcherScript.COL_GOLD, ga))

		if show_bt:
			dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 54.0, r.end.y - 8.0), "%dC" % int(round(brake_temp_c)), HORIZONTAL_ALIGNMENT_CENTER, 46.0, 10, b.mod_a(_BatcherScript.COL_WHITE, ga))
		if show_hp:
			var hp_x: float = r.end.x - (104.0 if show_bt else 56.0)
			var hp_pct: int = clampi(int(round(integrity_ratio * 100.0)), 0, 100)
			var heavy_dmg: bool = integrity_ratio < GameConstants.HEAVY_DAMAGE_WARN_RATIO
			var hp_col: Color = (_BatcherScript.COL_WHITE if blink_fast else _BatcherScript.COL_CRIMSON_HI) if heavy_dmg else (_BatcherScript.COL_WHITE if integrity_ratio < 0.75 else _BatcherScript.COL_AMBER_HI)
			dyn_canvas.draw_string(f_disp, Vector2(hp_x, r.end.y - 8.0), "HP%d%%" % hp_pct, HORIZONTAL_ALIGNMENT_CENTER, 48.0, 10, b.mod_a(hp_col, ga))


func draw_dynamic_text_body(dyn_canvas: CanvasItem, f_body: Font, lay: _LayoutScript) -> void:
	if not banner_msg.is_empty():
		var avail_w: float = maxf(60.0, lay.rect_banner.size.x - 20.0)
		var fs: int = 17
		while fs > 11 and f_body.get_string_size(banner_msg, HORIZONTAL_ALIGNMENT_LEFT, -1.0, fs).x > avail_w:
			fs -= 1
		if f_body.get_string_size(banner_msg, HORIZONTAL_ALIGNMENT_LEFT, -1.0, fs).x <= avail_w:
			dyn_canvas.draw_string(
				f_body,
				Vector2(lay.rect_banner.position.x + 10.0, lay.rect_banner.position.y + lay.rect_banner.size.y * 0.5 + float(fs) * 0.36),
				banner_msg,
				HORIZONTAL_ALIGNMENT_CENTER,
				avail_w,
				fs,
				banner_txt_col
			)
		else:
			var wrap_fs: int = mini(fs, 12)
			var msize: Vector2 = f_body.get_multiline_string_size(banner_msg, HORIZONTAL_ALIGNMENT_CENTER, avail_w, wrap_fs, 2)
			var top_y: float = lay.rect_banner.position.y + maxf(2.0, (lay.rect_banner.size.y - msize.y) * 0.5)
			dyn_canvas.draw_multiline_string(
				f_body,
				Vector2(lay.rect_banner.position.x + 10.0, top_y + f_body.get_ascent(wrap_fs)),
				banner_msg,
				HORIZONTAL_ALIGNMENT_CENTER,
				avail_w,
				wrap_fs,
				2,
				banner_txt_col
			)
