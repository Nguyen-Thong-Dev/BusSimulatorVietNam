extends RefCounted

# Realistic Banana-3 Steering Wheel Drag, Left/Right Sculpted Pads, Orientation-Aware Tilt Gyro
# & Frosted Glass Turn Signal Tiles with HD Icon Atlas (v0.1.18)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")

const WHEEL_MAX_VISUAL_DEG: float = 450.0
const WHEEL_HORN_HUB_RADIUS_RATIO: float = 0.165

var tex_steering_wheel: Texture2D = null

var touch_steer: float = 0.0
var touch_steer_active: bool = false
var touch_btn_left: bool = false
var touch_btn_right: bool = false
var gyro_zero_offset: float = 0.0
var gyro_steer: float = 0.0
var key_steer: float = 0.0
var final_steer: float = 0.0


func load_texture() -> void:
	if ResourceLoader.exists(GameTheme.TEX_STEERING_WHEEL_PATH):
		tex_steering_wheel = ResourceLoader.load(GameTheme.TEX_STEERING_WHEEL_PATH) as Texture2D


func cleanup() -> void:
	tex_steering_wheel = null
	clear_inputs()


func clear_inputs() -> void:
	touch_steer_active = false
	touch_btn_left = false
	touch_btn_right = false
	touch_steer = 0.0
	gyro_steer = 0.0
	key_steer = 0.0
	final_steer = 0.0


func get_steer_sensitivity_mult() -> float:
	var sens: float = ProfileState.steer_sensitivity if ProfileState != null else 0.50
	sens = clampf(sens, 0.10, 1.00)
	if sens <= 0.50:
		return lerpf(0.55, 1.00, (sens - 0.10) / 0.40)
	return lerpf(1.00, 1.55, (sens - 0.50) / 0.50)


func sample_gyro_raw_tilt() -> float:
	var g: Vector3 = Input.get_gravity()
	if g.length_squared() < 0.01:
		g = Input.get_accelerometer()
	if g.length_squared() < 0.01:
		return 0.0
	var orient: int = DisplayServer.screen_get_orientation() if DisplayServer.get_name() != "headless" else DisplayServer.SCREEN_LANDSCAPE
	var sign_dir: float = -1.0 if orient == DisplayServer.SCREEN_REVERSE_LANDSCAPE else 1.0
	return (g.y * sign_dir) / 6.2


func calibrate_gyro_zero() -> void:
	gyro_zero_offset = clampf(sample_gyro_raw_tilt(), -0.80, 0.80)
	gyro_steer = 0.0
	if ProfileState != null:
		ProfileState.gyro_zero_offset = gyro_zero_offset
		ProfileState.save_profile()


func toggle_turn_signal(dir: int, bus: Node, current_turn_dir: int) -> void:
	if bus == null or not is_instance_valid(bus):
		return
	if dir < 0 and bus.has_method("toggle_turn_left"):
		bus.call("toggle_turn_left")
	elif dir > 0 and bus.has_method("toggle_turn_right"):
		bus.call("toggle_turn_right")
	elif bus.has_method("toggle_turn_signal"):
		bus.call("toggle_turn_signal", dir)
	elif bus.has_method("set_turn_signal"):
		bus.call("set_turn_signal", 0 if current_turn_dir == dir else dir)


func is_point_in_wheel_horn_hub(pos: Vector2, rect_steer_box: Rect2) -> bool:
	if rect_steer_box.size.x <= 1.0 or rect_steer_box.size.y <= 1.0:
		return false
	return pos.distance_to(rect_steer_box.get_center()) <= rect_steer_box.size.x * WHEEL_HORN_HUB_RADIUS_RATIO


func try_pointer_down(
	finger_id: int,
	pos: Vector2,
	lay: _LayoutScript,
	active_fingers: Dictionary,
	hud: Control,
	bus: Node,
	current_turn_dir: int,
	is_en: bool
) -> bool:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	if steer_mode == GameConstants.SteeringMode.WHEEL and lay.rect_steer_box.grow(10.0).has_point(pos):
		if is_point_in_wheel_horn_hub(pos, lay.rect_steer_box):
			return false
		active_fingers[finger_id] = create_wheel_finger_state(pos, lay.rect_steer_box)
		return true
	elif steer_mode == GameConstants.SteeringMode.BUTTONS:
		if lay.rect_btn_steer_l.grow(6.0).has_point(pos):
			active_fingers[finger_id] = {"role": "steer_l"}
			touch_btn_left = true
			return true
		if lay.rect_btn_steer_r.grow(6.0).has_point(pos):
			active_fingers[finger_id] = {"role": "steer_r"}
			touch_btn_right = true
			return true
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		if lay.rect_gyro_cal.has_point(pos):
			calibrate_gyro_zero()
			hud.call("show_toast", "Gyro calibrated to 0" if is_en else "Đã cân bằng nghiêng Gyro về 0", 1.6)
			active_fingers[finger_id] = {"role": "consumed"}
			return true

	if lay.rect_turn_l.grow(4.0).has_point(pos):
		toggle_turn_signal(-1, bus, current_turn_dir)
		active_fingers[finger_id] = {"role": "consumed"}
		return true
	if lay.rect_turn_r.grow(4.0).has_point(pos):
		toggle_turn_signal(1, bus, current_turn_dir)
		active_fingers[finger_id] = {"role": "consumed"}
		return true
	return false


func create_wheel_finger_state(pos: Vector2, rect_steer_box: Rect2) -> Dictionary:
	var wc: Vector2 = rect_steer_box.get_center()
	var off: Vector2 = pos - wc
	touch_steer_active = true
	return {
		"role": "wheel",
		"start_pos": pos,
		"last_pos": pos,
		"start_steer": touch_steer,
		"prev_angle": atan2(off.y, off.x),
		"use_angle": off.length() >= 22.0,
	}


func update_wheel_from_pos(state: Dictionary, pos: Vector2, rect_steer_box: Rect2) -> void:
	var wc: Vector2 = rect_steer_box.get_center()
	var off: Vector2 = pos - wc
	var last_pos: Vector2 = state.get("last_pos", pos) as Vector2
	var dx_step: float = pos.x - last_pos.x
	state["last_pos"] = pos
	var sens_mult: float = get_steer_sensitivity_mult()

	if bool(state.get("use_angle", false)):
		if off.length() >= 18.0:
			var cur_ang: float = atan2(off.y, off.x)
			var prev_ang: float = float(state.get("prev_angle", cur_ang))
			var delta_ang: float = wrapf(cur_ang - prev_ang, -PI, PI)
			state["prev_angle"] = cur_ang
			var max_rad: float = deg_to_rad(WHEEL_MAX_VISUAL_DEG * 0.85)
			touch_steer = clampf(touch_steer + (delta_ang / maxf(max_rad, 0.5)) * sens_mult, -1.0, 1.0)
	else:
		var full_lock_px: float = maxf(120.0, rect_steer_box.size.x * 0.68)
		touch_steer = clampf(touch_steer + (dx_step / full_lock_px) * sens_mult, -1.0, 1.0)


func update_steering(dt: float, steer_mode: int) -> float:
	var sens_mult: float = get_steer_sensitivity_mult()
	var auto_center_mult: float = clampf(ProfileState.steer_auto_center_speed if ProfileState != null else 1.00, 0.30, 2.00)
	if ProfileState != null:
		gyro_zero_offset = clampf(ProfileState.gyro_zero_offset, -0.80, 0.80)

	var kb_steer_target: float = 0.0
	if GameConstants.allow_dev_desktop_input():
		if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
			kb_steer_target -= 1.0
		if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
			kb_steer_target += 1.0
	var kb_steer_rate: float = 5.5 if absf(kb_steer_target) > 0.01 else (6.0 * auto_center_mult)
	key_steer = move_toward(key_steer, kb_steer_target, kb_steer_rate * dt)

	var mobile_steer: float = 0.0
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		if not touch_steer_active:
			touch_steer = move_toward(touch_steer, 0.0, 2.6 * auto_center_mult * dt)
		mobile_steer = touch_steer
	elif steer_mode == GameConstants.SteeringMode.BUTTONS:
		var btn_target: float = 0.0
		if touch_btn_left:
			btn_target -= 1.0
		if touch_btn_right:
			btn_target += 1.0
		var rate: float = (3.2 * sens_mult) if absf(btn_target) > 0.01 else ((4.2 * clampf(sens_mult, 0.85, 1.25)) * auto_center_mult)
		touch_steer = move_toward(touch_steer, btn_target, rate * dt)
		mobile_steer = touch_steer
	else:
		var g: Vector3 = Input.get_gravity()
		if g.length_squared() < 0.01:
			g = Input.get_accelerometer()
		if g.length_squared() > 0.01:
			var gyro_inv: bool = ProfileState != null and ProfileState.gyro_invert
			var inv_sign: float = -1.0 if gyro_inv else 1.0
			var raw_tilt: float = clampf((sample_gyro_raw_tilt() - gyro_zero_offset) * inv_sign * sens_mult, -1.0, 1.0)
			if absf(raw_tilt) < 0.04:
				raw_tilt = 0.0
			gyro_steer = lerpf(gyro_steer, raw_tilt, clampf(dt * 10.0, 0.0, 1.0))
		else:
			gyro_steer = move_toward(gyro_steer, 0.0, 4.0 * dt)
		mobile_steer = gyro_steer

	if absf(kb_steer_target) > 0.01 or absf(key_steer) > 0.02:
		final_steer = clampf(mobile_steer + key_steer, -1.0, 1.0)
	else:
		final_steer = clampf(mobile_steer, -1.0, 1.0)
	return final_steer


# --- Static Layer 0 Draw Passes ---

func queue_static_skins(
	b: _BatcherScript,
	lay: _LayoutScript,
	steer_mode: int,
	ga: float,
	turn_dir: int,
	hazard_on: bool,
	blink_turn: bool
) -> void:
	var c_ga: Color = Color(1.0, 1.0, 1.0, ga)
	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		var l_active: bool = touch_btn_left or final_steer < -0.15
		var r_active: bool = touch_btn_right or final_steer > 0.15
		if l_active:
			b.queue_amber_tile(lay.rect_btn_steer_l, c_ga)
		else:
			b.queue_glass_card(lay.rect_btn_steer_l, c_ga)
		if r_active:
			b.queue_amber_tile(lay.rect_btn_steer_r, c_ga)
		else:
			b.queue_glass_card(lay.rect_btn_steer_r, c_ga)
		var ic_s: float = minf(lay.rect_btn_steer_l.size.x * 0.56, lay.rect_btn_steer_l.size.y * 0.52)
		b.queue_atlas_icon(Rect2(lay.rect_btn_steer_l.position.x + (lay.rect_btn_steer_l.size.x - ic_s) * 0.5, lay.rect_btn_steer_l.position.y + 14.0, ic_s, ic_s), "turn_left", b.mod_a(_BatcherScript.COL_WHITE, ga))
		b.queue_atlas_icon(Rect2(lay.rect_btn_steer_r.position.x + (lay.rect_btn_steer_r.size.x - ic_s) * 0.5, lay.rect_btn_steer_r.position.y + 14.0, ic_s, ic_s), "turn_right", b.mod_a(_BatcherScript.COL_WHITE, ga))
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		b.queue_glass_card(lay.rect_gyro_cal, c_ga)
		b.queue_glass_card(lay.rect_gyro_bar, c_ga)
		var gy_ic_sz: float = minf(26.0, lay.rect_gyro_cal.size.y - 10.0)
		b.queue_atlas_icon(Rect2(lay.rect_gyro_cal.position + Vector2(10.0, (lay.rect_gyro_cal.size.y - gy_ic_sz) * 0.5), Vector2(gy_ic_sz, gy_ic_sz)), "gyro", b.mod_a(_BatcherScript.COL_AMBER_HI, ga))

	# Soft frosted rounded Turn Signal tiles above Steering Wheel with bold solid HD arrows
	var tl_active: bool = (turn_dir < 0 or hazard_on)
	var tl_lit: bool = tl_active and blink_turn
	if tl_lit:
		b.queue_amber_tile(lay.rect_turn_l, c_ga)
	else:
		b.queue_glass_card(lay.rect_turn_l, Color(1.0, 0.90, 0.76, ga) if tl_active else c_ga)

	var tr_active: bool = (turn_dir > 0 or hazard_on)
	var tr_lit: bool = tr_active and blink_turn
	if tr_lit:
		b.queue_amber_tile(lay.rect_turn_r, c_ga)
	else:
		b.queue_glass_card(lay.rect_turn_r, Color(1.0, 0.90, 0.76, ga) if tr_active else c_ga)

	var tl_sz: float = minf(lay.rect_turn_l.size.x, lay.rect_turn_l.size.y) * 0.72
	b.queue_atlas_icon(
		Rect2(lay.rect_turn_l.position.x + (lay.rect_turn_l.size.x - tl_sz) * 0.5, lay.rect_turn_l.position.y + (lay.rect_turn_l.size.y - tl_sz) * 0.5, tl_sz, tl_sz),
		"turn_left",
		b.mod_a(_BatcherScript.COL_WHITE if tl_lit else (_BatcherScript.COL_AMBER_HI if tl_active else Color(0.92, 0.94, 0.97, 0.94)), ga)
	)
	b.queue_atlas_icon(
		Rect2(lay.rect_turn_r.position.x + (lay.rect_turn_r.size.x - tl_sz) * 0.5, lay.rect_turn_r.position.y + (lay.rect_turn_r.size.y - tl_sz) * 0.5, tl_sz, tl_sz),
		"turn_right",
		b.mod_a(_BatcherScript.COL_WHITE if tr_lit else (_BatcherScript.COL_AMBER_HI if tr_active else Color(0.92, 0.94, 0.97, 0.94)), ga)
	)


func push_static_vectors(b: _BatcherScript, lay: _LayoutScript, steer_mode: int, ga: float) -> void:
	if steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var track_y: float = lay.rect_gyro_bar.position.y + lay.rect_gyro_bar.size.y * 0.62
		var x_l: float = lay.rect_gyro_bar.position.x + 14.0
		var x_r: float = lay.rect_gyro_bar.end.x - 14.0
		var x_mid: float = (x_l + x_r) * 0.5
		b.push_seg(Vector2(x_l, track_y), Vector2(x_r, track_y), 4.5, b.mod_a(Color(0.32, 0.35, 0.40, 0.90), ga))
		b.push_seg(Vector2(x_mid, track_y - 10.0), Vector2(x_mid, track_y + 10.0), 2.2, b.mod_a(_BatcherScript.COL_MUTED, ga))


func draw_static_text_body(
	canvas: CanvasItem,
	f_body: Font,
	b: _BatcherScript,
	lay: _LayoutScript,
	steer_mode: int,
	ga: float,
	is_en: bool
) -> void:
	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		var btn_fs: int = 12 if lay.is_compact_aspect else 14
		canvas.draw_string(f_body, Vector2(lay.rect_btn_steer_l.position.x, lay.rect_btn_steer_l.end.y - 12.0), "LEFT" if is_en else "TRÁI", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_btn_steer_l.size.x, btn_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_body, Vector2(lay.rect_btn_steer_r.position.x, lay.rect_btn_steer_r.end.y - 12.0), "RIGHT" if is_en else "PHẢI", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_btn_steer_r.size.x, btn_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var gy_fs: int = 10 if lay.rect_gyro_cal.size.x < 155.0 else 12
		canvas.draw_string(f_body, Vector2(lay.rect_gyro_cal.position.x + 34.0, lay.rect_gyro_cal.position.y + lay.rect_gyro_cal.size.y * 0.5 + 4.5), "ZERO GYRO" if is_en else "CÂN BẰNG 0", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_gyro_cal.size.x - 40.0, gy_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_body, Vector2(lay.rect_gyro_bar.position.x, lay.rect_gyro_bar.position.y + 18.0), "TILT GYRO" if is_en else "NGHIÊNG MÁY", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_gyro_bar.size.x, 11, b.mod_a(_BatcherScript.COL_MUTED, ga))


# --- Dynamic Layer 1 Draw Passes ---

func draw_dynamic_wheel_texture(dyn_canvas: CanvasItem, lay: _LayoutScript, steer_mode: int, hud_clean_mode: bool, user_op: float = -1.0) -> void:
	if steer_mode != GameConstants.SteeringMode.WHEEL or tex_steering_wheel == null:
		return
	var wc: Vector2 = lay.rect_steer_box.get_center()
	var half_sz: Vector2 = lay.rect_steer_box.size * 0.5
	var visual_rad: float = deg_to_rad(final_steer * WHEEL_MAX_VISUAL_DEG)
	var op: float = clampf(user_op if user_op >= 0.0 else (ProfileState.hud_opacity if ProfileState != null else 1.0), 0.35, 1.0)
	var alpha: float = (0.48 if hud_clean_mode else (0.98 if touch_steer_active else 0.92)) * op
	dyn_canvas.draw_set_transform(wc, visual_rad, Vector2.ONE)
	dyn_canvas.draw_texture_rect(tex_steering_wheel, Rect2(-half_sz, lay.rect_steer_box.size), false, Color(1.0, 1.0, 1.0, alpha))
	dyn_canvas.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


func push_dynamic_vectors(b: _BatcherScript, lay: _LayoutScript, steer_mode: int, ga: float, wheel_horn_active: bool = false) -> void:
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		var wc: Vector2 = lay.rect_steer_box.get_center()
		if tex_steering_wheel == null:
			_push_steering_wheel_fallback(b, lay, ga)
		elif absf(final_steer) > 0.02:
			var wr: float = lay.rect_steer_box.size.x * 0.5 + 3.0
			var a0: float = -PI * 0.5
			var a1: float = a0 + final_steer * (PI * 0.48)
			b.push_arc(wc, wr, minf(a0, a1), maxf(a0, a1), 20, 3.6, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
		if wheel_horn_active and lay.rect_steer_box.size.x > 1.0:
			b.push_arc(wc, lay.rect_steer_box.size.x * WHEEL_HORN_HUB_RADIUS_RATIO, 0.0, TAU, 24, 3.0, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var track_y: float = lay.rect_gyro_bar.position.y + lay.rect_gyro_bar.size.y * 0.62
		var x_l: float = lay.rect_gyro_bar.position.x + 14.0
		var x_r: float = lay.rect_gyro_bar.end.x - 14.0
		var x_mid: float = (x_l + x_r) * 0.5
		var dot_x: float = lerpf(x_l, x_r, (final_steer + 1.0) * 0.5)
		b.push_seg(Vector2(x_mid, track_y), Vector2(dot_x, track_y), 5.5, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
		b.push_disc(Vector2(dot_x, track_y), 9.0, 16, b.mod_a(_BatcherScript.COL_WHITE, ga))


func _push_steering_wheel_fallback(b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	var c: Vector2 = lay.rect_steer_box.get_center()
	var radius: float = lay.rect_steer_box.size.x * 0.45
	var ang: float = deg_to_rad(final_steer * WHEEL_MAX_VISUAL_DEG)
	b.push_arc(c, radius + 6.0, 0.0, TAU, 32, 1.5, b.mod_a(_BatcherScript.COL_RIM_SUBTLE, ga))
	if absf(final_steer) > 0.02:
		var a0: float = -PI * 0.5
		var a1: float = a0 + final_steer * (PI * 0.48)
		b.push_arc(c, radius + 6.0, minf(a0, a1), maxf(a0, a1), 18, 3.4, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
	var spoke_angles: Array[float] = [-0.14, PI + 0.14, PI * 0.5]
	for sa: float in spoke_angles:
		var a: float = sa + ang
		b.push_seg(c + Vector2(cos(a), sin(a)) * (radius * 0.24), c + Vector2(cos(a), sin(a)) * (radius * 0.92), 11.0, b.mod_a(Color(0.24, 0.26, 0.30, 0.94), ga))
	b.push_arc(c, radius, 0.0, TAU, 36, 13.0, b.mod_a(Color(0.14, 0.15, 0.18, 0.96), ga))
	var top_a: float = -PI * 0.5 + ang
	b.push_arc(c, radius, top_a - 0.12, top_a + 0.12, 8, 13.0, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
	b.push_disc(c, radius * 0.28, 20, b.mod_a(Color(0.12, 0.13, 0.16, 0.98), ga))
	b.push_arc(c, radius * 0.28, 0.0, TAU, 20, 2.0, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
