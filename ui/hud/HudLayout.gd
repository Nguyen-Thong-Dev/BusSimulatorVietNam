extends RefCounted

# Responsive BUSSID HUD Layout Geometry, Safe-Area Guard & 2-Layer Dirty Tracker (v0.1.17)
# - BUG-V0116-P1-01: Vertically stacked top-left Pause/Eye/Clock -> 0.00% MirrorSurface_L overlap (16:9 & 19.5:9)
# - SCEN-v0.1.16-P1-01: Compacted 16:9 Right-Hand steering strictly clear of all 8 1P 3D Btn_* switches (0/8 overlap)
# - SCEN-v0.1.6-P2-01: DisplayServer.get_display_safe_area() guarded to non-headless mobile
# - BUG-V010-P2-A: Tracks quantized Static (Layer 0) vs Dynamic (Layer 1) dirty state for 0 Hz static idle redraws

const DIRTY_STATIC: int = 1
const DIRTY_DYNAMIC: int = 2

const BRAKE_TEMP_WARN_C: float = 280.0

var safe_margins: Vector4 = Vector4.ZERO
var steer_side_left: bool = true
var drawn_hide_aux: bool = false

# Top cluster & mini-map rects
var rect_pause: Rect2 = Rect2()
var rect_eye_clean: Rect2 = Rect2()
var rect_clock: Rect2 = Rect2()
var rect_cluster_pill: Rect2 = Rect2()
var rect_minimap: Rect2 = Rect2()
var rect_minimap_hdr: Rect2 = Rect2()
var rect_minimap_view: Rect2 = Rect2()
var rect_minimap_zoom_in: Rect2 = Rect2()
var rect_minimap_zoom_out: Rect2 = Rect2()
var rect_top_bar: Rect2 = Rect2()
var top_btn_rects: Dictionary = {}
var rect_banner: Rect2 = Rect2()

# Steering & turn signal rects
var rect_steer_box: Rect2 = Rect2()
var rect_btn_steer_l: Rect2 = Rect2()
var rect_btn_steer_r: Rect2 = Rect2()
var rect_gyro_bar: Rect2 = Rect2()
var rect_gyro_cal: Rect2 = Rect2()
var rect_turn_l: Rect2 = Rect2()
var rect_turn_r: Rect2 = Rect2()

# Left vertical circular stack rects
var rect_rescue: Rect2 = Rect2()
var rect_mirror: Rect2 = Rect2()
var rect_lights: Rect2 = Rect2()
var rect_hazard: Rect2 = Rect2()
var rect_horn_btns: Array[Rect2] = [Rect2(), Rect2(), Rect2()]
var rect_horn: Rect2 = Rect2()
var rect_horn_toggle: Rect2 = Rect2()
var rect_clean_drawer_left: Rect2 = Rect2()

# Right upper circular stack rects (Y <= 238 -> 200+ px above 1P 3D Btn_* switches)
var rect_camera: Rect2 = Rect2()
var rect_parking: Rect2 = Rect2()
var rect_wiper: Rect2 = Rect2()
var rect_retarder: Rect2 = Rect2()
var rect_door_front: Rect2 = Rect2()
var rect_luggage: Rect2 = Rect2()
var rect_kneel: Rect2 = Rect2()
var rect_quick_look: Rect2 = Rect2()
var rect_telemetry: Rect2 = Rect2()
var rect_right_drawer_toggle: Rect2 = Rect2()
var rect_clean_drawer_right: Rect2 = Rect2()

# Bottom pedals, gearbox shifter & Right PiP mirror rects
var rect_gas: Rect2 = Rect2()
var rect_brake: Rect2 = Rect2()
var rect_am_toggle: Rect2 = Rect2()
var rect_auto_gears: Array[Rect2] = []
var rect_manual_up: Rect2 = Rect2()
var rect_manual_disp: Rect2 = Rect2()
var rect_manual_down: Rect2 = Rect2()
var rect_pip_mirror: Rect2 = Rect2()

# 2-Layer Dirty-Check Cache (0 Hz static idle / quantized dynamic redraws, zero heap allocations)
var static_dirty: bool = true
var dynamic_dirty: bool = true
var _d_stat_bits: int = -1
var _d_cam_id: String = ""
var _d_pressed_id: String = ""
var _d_gear_label: String = ""
var _d_luggage_mode: String = ""

var _d_dyn_bits: int = -1
var _d_dyn_v4: Vector4i = Vector4i(-1, -1, -1, -1)
var _d_dyn_v3: Vector3i = Vector3i(-1, -1, -1)
var _d_map_pose: Vector4i = Vector4i(-999999, -999999, -999, -1)
var _d_zone_label: String = ""
var _d_banner_msg: String = ""
var _d_steer: float = -99.0
var _d_throttle: float = -99.0
var _d_brake: float = -99.0


func cleanup() -> void:
	top_btn_rects.clear()
	rect_auto_gears.clear()
	rect_horn_btns.clear()


func compute_safe_margins(vp: Vector2) -> Vector4:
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


func hit_circle(rect: Rect2, pos: Vector2, pad: float = 3.0) -> bool:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return false
	return rect.grow(pad).has_point(pos)


func update_layout(
	vp: Vector2,
	is_cockpit_1p: bool,
	hud_clean_mode: bool,
	clean_expand_left: bool,
	horn_row_expanded: bool,
	right_drawer_expanded: bool,
	selected_horn_idx: int
) -> void:
	if vp.x <= 1.0 or vp.y <= 1.0:
		return
	safe_margins = compute_safe_margins(vp)

	var pad_l: float = maxf(14.0, safe_margins.x + 10.0)
	var pad_top: float = maxf(10.0, safe_margins.y + 8.0)
	var pad_r: float = maxf(14.0, safe_margins.z + 10.0)
	var pad_b: float = maxf(12.0, safe_margins.w + 10.0)
	var compact_aspect: bool = (vp.x / maxf(vp.y, 1.0)) < 1.90
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and is_cockpit_1p)
	steer_side_left = (ProfileState == null or ProfileState.steer_position != "right")

	# 1. Top-Left Control Cluster stacked vertically (end.x <= 68px -> 0.00% MirrorSurface_L overlap)
	var top_btn_sz: float = 40.0
	rect_pause = Rect2(pad_l, pad_top, top_btn_sz, top_btn_sz)
	rect_eye_clean = Rect2(pad_l, pad_top + top_btn_sz + 6.0, top_btn_sz, top_btn_sz)
	rect_clock = Rect2(pad_l, pad_top + (top_btn_sz + 6.0) * 2.0, 54.0, 20.0)

	# 2. Top-Right Live 2D Route Mini-Map (188x94) + right-rim Zoom +/- buttons
	var map_w: float = 188.0
	var map_h: float = 94.0
	var map_x: float = vp.x - pad_r - map_w
	rect_minimap = Rect2(map_x, pad_top, map_w, map_h)
	rect_minimap_hdr = Rect2(map_x, pad_top, map_w, 20.0)
	rect_minimap_view = Rect2(map_x, pad_top + 20.0, map_w, map_h - 20.0)
	var zoom_sz: float = 24.0
	rect_minimap_zoom_in = Rect2(rect_minimap.end.x - zoom_sz - 4.0, rect_minimap_view.position.y + 6.0, zoom_sz, zoom_sz)
	rect_minimap_zoom_out = Rect2(rect_minimap.end.x - zoom_sz - 4.0, rect_minimap_view.end.y - zoom_sz - 6.0, zoom_sz, zoom_sz)

	# 3. Top-Center-Right Telemetry Strip (strictly RIGHT of MirrorSurface_L and LEFT of Mini-Map)
	var strip_w: float = 344.0
	var strip_h: float = 62.0
	var mirror_clear_x: float = maxf(pad_l + 98.0, 240.0 if compact_aspect else 380.0)
	var strip_x: float = maxf(mirror_clear_x, rect_minimap.position.x - 10.0 - strip_w)
	strip_w = minf(strip_w, maxf(240.0, rect_minimap.position.x - 10.0 - strip_x))
	rect_cluster_pill = Rect2(strip_x, pad_top, strip_w, strip_h)

	# 4. Center-Top Alert / Toast Banner (clear of MirrorSurface_L, TelemetryOverlay & Telemetry Strip)
	var banner_left: float = mirror_clear_x + 8.0
	var banner_avail_w: float = maxf(210.0, rect_cluster_pill.position.x - 12.0 - banner_left)
	var banner_w: float = minf(420.0, banner_avail_w)
	var banner_x: float = banner_left + (banner_avail_w - banner_w) * 0.5
	rect_banner = Rect2(banner_x, pad_top + 12.0, banner_w, 34.0)

	# 5. Optional Right PiP Mirror Panel (116x172 docked left of Mini-Map below Telemetry Strip)
	rect_pip_mirror = Rect2(rect_minimap.position.x - 116.0 - 8.0, rect_cluster_pill.end.y + 8.0, 116.0, 172.0)

	# 6. Steering + Turn Arrows (SCEN-v0.1.16-P1-01: 16:9 Right-Hand compacted strictly clear of 8 3D switches)
	var compact_right_steer: bool = compact_aspect and (not steer_side_left)
	var steer_size: float = 136.0 if compact_right_steer else clampf(vp.y * 0.258, 166.0, 192.0)
	var steer_y: float = vp.y - pad_b - steer_size
	var steer_x: float = (pad_l + 4.0) if steer_side_left else (vp.x - pad_r - steer_size - (0.0 if compact_right_steer else 4.0))
	rect_steer_box = Rect2(steer_x, steer_y, steer_size, steer_size)

	var btn_pad_gap: float = 8.0 if compact_right_steer else 10.0
	var btn_pad_w: float = (steer_size - btn_pad_gap) * 0.5
	var btn_pad_h: float = 92.0 if compact_right_steer else 100.0
	var btn_pad_y: float = rect_steer_box.end.y - btn_pad_h
	rect_btn_steer_l = Rect2(steer_x, btn_pad_y, btn_pad_w, btn_pad_h)
	rect_btn_steer_r = Rect2(steer_x + btn_pad_w + btn_pad_gap, btn_pad_y, btn_pad_w, btn_pad_h)

	var gyro_bar_h: float = 66.0 if compact_right_steer else 74.0
	var gyro_cal_h: float = 34.0 if compact_right_steer else 38.0
	rect_gyro_bar = Rect2(steer_x, rect_steer_box.end.y - gyro_bar_h, steer_size, gyro_bar_h)
	rect_gyro_cal = Rect2(steer_x, rect_gyro_bar.position.y - gyro_cal_h - 8.0, steer_size, gyro_cal_h)

	var turn_w: float = 56.0 if compact_right_steer else 52.0
	var turn_h: float = 32.0 if compact_right_steer else 34.0
	var turn_y: float = (steer_y - turn_h - 12.0) if compact_right_steer else (steer_y - turn_h - 6.0)
	var turn_inset: float = 0.0 if compact_right_steer else 8.0
	rect_turn_l = Rect2(steer_x + turn_inset, turn_y, turn_w, turn_h)
	rect_turn_r = Rect2(steer_x + steer_size - turn_inset - turn_w, turn_y, turn_w, turn_h)

	# Bottom Pedals & Shifter (strictly Y >= 580 on 1280x720 -> 0/8 1P 3D Btn_* switch overlap)
	var gas_w: float = 66.0 if compact_aspect else 72.0
	var gas_h: float = 124.0 if compact_aspect else 132.0
	var brake_w: float = 84.0 if compact_aspect else 90.0
	var brake_h: float = 98.0 if compact_aspect else 104.0
	var pedal_gap: float = 12.0 if compact_aspect else 14.0
	var gear_w: float = 50.0 if compact_aspect else 56.0
	var gear_gap: float = 10.0 if compact_aspect else 12.0
	var shifter_h: float = gas_h
	var shifter_top: float = vp.y - pad_b - shifter_h

	var gas_x: float = 0.0
	var brake_x: float = 0.0
	var gear_x: float = 0.0
	var am_x: float = 0.0
	var am_w: float = 66.0
	if steer_side_left:
		gas_x = vp.x - pad_r - gas_w
		brake_x = gas_x - pedal_gap - brake_w
		gear_x = brake_x - gear_gap - gear_w
		am_x = brake_x + brake_w - am_w
	else:
		brake_x = pad_l
		gas_x = brake_x + brake_w + pedal_gap
		gear_x = gas_x + gas_w + gear_gap
		am_x = brake_x

	rect_gas = Rect2(gas_x, vp.y - pad_b - gas_h, gas_w, gas_h)
	rect_brake = Rect2(brake_x, vp.y - pad_b - brake_h, brake_w, brake_h)
	rect_am_toggle = Rect2(am_x, rect_brake.position.y - 30.0, am_w, 24.0)

	rect_auto_gears.clear()
	var slot_gap: float = 4.0
	var slot_h: float = (shifter_h - slot_gap * 3.0) / 4.0
	for i: int in range(4):
		rect_auto_gears.append(Rect2(gear_x, shifter_top + float(i) * (slot_h + slot_gap), gear_w, slot_h))

	var man_disp_h: float = 28.0 if compact_aspect else 32.0
	var man_btn_h: float = (shifter_h - man_disp_h - 8.0) * 0.5
	rect_manual_up = Rect2(gear_x, shifter_top, gear_w, man_btn_h)
	rect_manual_disp = Rect2(gear_x, shifter_top + man_btn_h + 4.0, gear_w, man_disp_h)
	rect_manual_down = Rect2(gear_x, shifter_top + man_btn_h + man_disp_h + 8.0, gear_w, man_btn_h)

	# 7. Left Vertical Tactile Circular Action Stack
	var circ: float = 38.0
	var cgap: float = 6.0
	var left_anchor_y: float = (turn_y if steer_side_left else rect_am_toggle.position.y) - 8.0
	var row3_y: float = left_anchor_y - circ
	var row2_y: float = row3_y - circ - cgap
	var row1_y: float = row2_y - circ - cgap

	rect_clean_drawer_left = Rect2(pad_l, row3_y - 1.0, 40.0, 40.0)
	rect_rescue = Rect2(pad_l, row1_y, circ, circ)
	rect_mirror = Rect2(pad_l + circ + cgap, row1_y, circ, circ)
	rect_lights = Rect2() if hide_aux else Rect2(pad_l, row2_y, circ, circ)
	rect_hazard = Rect2(pad_l + (0.0 if hide_aux else (circ + cgap)), row2_y, circ, circ)

	if rect_horn_btns.size() != 3:
		rect_horn_btns = [Rect2(), Rect2(), Rect2()]
	var horn_base_x: float = pad_l + (46.0 if (hud_clean_mode and clean_expand_left) else 0.0)
	if horn_row_expanded:
		for hi: int in range(3):
			rect_horn_btns[hi] = Rect2(horn_base_x + float(hi) * (circ + cgap), row3_y, circ, circ)
		rect_horn_toggle = Rect2(horn_base_x + 3.0 * (circ + cgap), row3_y + 5.0, 28.0, 28.0)
		rect_horn = rect_horn_btns[clampi(selected_horn_idx, 0, 2)]
	else:
		rect_horn_btns[0] = Rect2(horn_base_x, row3_y, circ, circ)
		rect_horn_btns[1] = Rect2()
		rect_horn_btns[2] = Rect2()
		rect_horn_toggle = Rect2(horn_base_x + circ + cgap, row3_y + 5.0, 28.0, 28.0)
		rect_horn = rect_horn_btns[0]

	# 8. Right Upper Tactile Circular Action Stack (Y = 112..238 -> 207+ px above 3D switches)
	var r_y1: float = rect_minimap.end.y + 8.0
	var r_y2: float = r_y1 + circ + cgap
	var r_y3: float = r_y2 + circ + cgap
	var r_col_w: float = 4.0 * circ + 3.0 * cgap
	var r_x0: float = vp.x - pad_r - r_col_w

	rect_clean_drawer_right = Rect2(vp.x - pad_r - 40.0, r_y1, 40.0, 40.0)
	rect_camera = Rect2(r_x0, r_y1, circ, circ)
	rect_parking = Rect2(r_x0 + (circ + cgap), r_y1, circ, circ)
	rect_wiper = Rect2(r_x0 + (circ + cgap) * 2.0, r_y1, circ, circ)
	rect_retarder = Rect2(r_x0 + (circ + cgap) * 3.0, r_y1, circ, circ)

	var show_row2: bool = right_drawer_expanded and (not hide_aux)
	if show_row2:
		rect_door_front = Rect2(r_x0, r_y2, circ, circ)
		rect_luggage = Rect2(r_x0 + (circ + cgap), r_y2, circ, circ)
		rect_kneel = Rect2(r_x0 + (circ + cgap) * 2.0, r_y2, circ, circ)
		rect_quick_look = Rect2(r_x0 + (circ + cgap) * 3.0, r_y2, circ, circ)
	else:
		rect_door_front = Rect2()
		rect_luggage = Rect2()
		rect_kneel = Rect2()
		rect_quick_look = Rect2(r_x0 + (circ + cgap) * 1.0, r_y2, circ, circ) if hide_aux else Rect2()

	var util_y: float = r_y3 if show_row2 else r_y2
	rect_telemetry = Rect2(r_x0 + (circ + cgap) * 2.0, util_y, circ, circ)
	rect_right_drawer_toggle = Rect2(r_x0 + (circ + cgap) * 3.0, util_y, circ, circ)

	rect_top_bar = Rect2(r_x0, r_y1, r_col_w, (util_y + circ) - r_y1)
	top_btn_rects = {
		"door_front": rect_door_front,
		"luggage": rect_luggage,
		"kneel": rect_kneel,
		"camera": rect_camera,
		"rescue": rect_rescue,
		"telemetry": rect_telemetry,
		"settings": rect_pause,
	}
	drawn_hide_aux = hide_aux


func get_layout_rects_dict() -> Dictionary:
	return {
		"pause": rect_pause,
		"eye_clean": rect_eye_clean,
		"clock": rect_clock,
		"cluster_pill": rect_cluster_pill,
		"minimap": rect_minimap,
		"minimap_zoom_in": rect_minimap_zoom_in,
		"minimap_zoom_out": rect_minimap_zoom_out,
		"banner": rect_banner,
		"steer_box": rect_steer_box,
		"steer_left": rect_btn_steer_l,
		"steer_right": rect_btn_steer_r,
		"gyro_bar": rect_gyro_bar,
		"gyro_cal": rect_gyro_cal,
		"turn_l": rect_turn_l,
		"hazard": rect_hazard,
		"turn_r": rect_turn_r,
		"quick_look": rect_quick_look,
		"lights": rect_lights,
		"wiper": rect_wiper,
		"mirror": rect_mirror,
		"horn": rect_horn,
		"horn_1": rect_horn_btns[0] if rect_horn_btns.size() > 0 else Rect2(),
		"horn_2": rect_horn_btns[1] if rect_horn_btns.size() > 1 else Rect2(),
		"horn_3": rect_horn_btns[2] if rect_horn_btns.size() > 2 else Rect2(),
		"horn_toggle": rect_horn_toggle,
		"clean_drawer_left": rect_clean_drawer_left,
		"clean_drawer_right": rect_clean_drawer_right,
		"right_drawer_toggle": rect_right_drawer_toggle,
		"gas": rect_gas,
		"brake": rect_brake,
		"retarder": rect_retarder,
		"parking": rect_parking,
		"am_toggle": rect_am_toggle,
		"auto_gears": rect_auto_gears.duplicate(),
		"auto_P": rect_auto_gears[0] if rect_auto_gears.size() > 0 else Rect2(),
		"auto_R": rect_auto_gears[1] if rect_auto_gears.size() > 1 else Rect2(),
		"auto_N": rect_auto_gears[2] if rect_auto_gears.size() > 2 else Rect2(),
		"auto_D": rect_auto_gears[3] if rect_auto_gears.size() > 3 else Rect2(),
		"manual_up": rect_manual_up,
		"manual_disp": rect_manual_disp,
		"manual_down": rect_manual_down,
		"top_bar": rect_top_bar,
		"pip_mirror": rect_pip_mirror,
		"top_buttons": top_btn_rects.duplicate(),
		"btn_door_front": rect_door_front,
		"btn_luggage": rect_luggage,
		"btn_kneel": rect_kneel,
		"btn_camera": rect_camera,
		"btn_rescue": rect_rescue,
		"btn_telemetry": rect_telemetry,
		"btn_settings": rect_pause,
	}


func evaluate_dirty_layers(
	blink_time: float,
	hud_clean_mode: bool,
	top: Variant,
	minimap: Variant,
	steering: Variant,
	pedals: Variant,
	actions: Variant,
	bus_phys: Node3D
) -> int:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var tlm_on: bool = ProfileState.telemetry_overlay_enabled if ProfileState != null else false
	var mirrors_on: bool = ProfileState.mirrors_enabled if ProfileState != null else true
	var pip_on: bool = ProfileState.right_pip_mirror_enabled if ProfileState != null else false

	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(blink_time, 0.84) < 0.42
	var air_bar: float = top.air_bar
	var brk_temp_c: float = top.brake_temp_c
	var turn_dir: int = top.turn_dir
	var hazard_on: bool = top.hazard_on
	var low_air: bool = air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var low_air_blink: bool = low_air and blink_fast
	var brk_warn_blink: bool = (brk_temp_c > BRAKE_TEMP_WARN_C) and blink_fast
	var tl_lit: bool = (turn_dir < 0 or hazard_on) and blink_turn
	var hz_lit: bool = hazard_on and blink_turn
	var tr_lit: bool = (turn_dir > 0 or hazard_on) and blink_turn
	var final_thr: float = pedals.final_throttle
	var final_brk: float = pedals.final_brake
	var final_str: float = steering.final_steer
	var btn_l_on: bool = (steer_mode == GameConstants.SteeringMode.BUTTONS) and (steering.touch_btn_left or final_str < -0.15)
	var btn_r_on: bool = (steer_mode == GameConstants.SteeringMode.BUTTONS) and (steering.touch_btn_right or final_str > 0.15)

	var stat_bits: int = (
		(steer_mode & 3)
		| (int(hud_clean_mode) << 2) | (int(actions.clean_expand_left) << 3) | (int(actions.clean_expand_right) << 4)
		| (int(actions.horn_row_expanded) << 5) | (int(actions.right_drawer_expanded) << 6) | (int(steer_side_left) << 7)
		| (int(tlm_on) << 8) | (int(mirrors_on) << 9) | (int(pip_on) << 10)
		| ((int(top.gearbox_mode) & 1) << 11) | ((int(top.auto_gear) & 7) << 12) | ((int(top.retarder_level) & 7) << 15)
		| (int(top.parking_brake) << 18) | (int(top.headlights_on) << 19) | (int(top.high_beam_on) << 20)
		| (((turn_dir + 1) & 3) << 21) | (int(hazard_on) << 23) | ((int(top.wiper_level) & 7) << 24)
		| (int(top.door_front_open) << 27) | (int(top.luggage_any_open) << 28) | (int(top.is_kneeling) << 29)
		| (int(actions.sent_quick_look_dir != 0) << 30) | (int(low_air_blink) << 31)
		| (int(tl_lit) << 32) | (int(hz_lit) << 33) | (int(tr_lit) << 34)
		| (int(actions.sent_horn_active) << 35) | ((int(actions.selected_horn_idx) & 3) << 36)
		| (int(final_thr > 0.02) << 38) | (int(final_brk > 0.02) << 39)
		| (int(btn_l_on) << 40) | (int(btn_r_on) << 41)
	)

	var cam_id: String = top.camera_mode_id
	var pressed_id: String = actions.pressed_btn_id
	var gear_lbl: String = top.gear_label
	var lug_mode: String = top.luggage_mode_id
	var mask: int = 0

	if static_dirty or stat_bits != _d_stat_bits or cam_id != _d_cam_id or pressed_id != _d_pressed_id or gear_lbl != _d_gear_label or lug_mode != _d_luggage_mode:
		if (pressed_id != _d_pressed_id) and (pressed_id == "zoom_in" or pressed_id == "zoom_out" or _d_pressed_id == "zoom_in" or _d_pressed_id == "zoom_out"):
			dynamic_dirty = true
		static_dirty = false
		_d_stat_bits = stat_bits
		_d_cam_id = cam_id
		_d_pressed_id = pressed_id
		_d_gear_label = gear_lbl
		_d_luggage_mode = lug_mode
		mask |= DIRTY_STATIC

	top.refresh_banner_scalars(blink_time)
	var dyn_v4: Vector4i = Vector4i(
		int(round(absf(top.speed_kmh))),
		top.get_clock_total_minutes(),
		int(round(clampf((top.rpm - 500.0) / 1900.0, 0.0, 1.0) * 180.0)),
		int(round(clampf(air_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR) * 10.0))
	)
	var bal_vnd: int = ProfileState.balance_vnd if ProfileState != null else 25000000
	var dyn_v3: Vector3i = Vector3i(int(round(top.fuel_liters)), bal_vnd, int(round(brk_temp_c)))
	var map_pose: Vector4i = minimap.sample_quantized_pose(bus_phys)
	var zone_lbl: String = minimap.zone_label
	var b_msg: String = top.banner_msg
	var dyn_bits: int = (
		(steer_mode & 3) | (int(hud_clean_mode) << 2) | (int(low_air) << 3)
		| (int(low_air_blink) << 4) | (int(brk_warn_blink) << 5)
		| (int(final_thr > 0.01) << 6) | (int(final_brk > 0.01) << 7)
		| ((int(top.banner_kind) & 15) << 8) | (int(top.banner_pulse) << 12)
		| ((int(top.banner_alpha_q) & 127) << 13)
		| (int(steering.touch_steer_active and steer_mode == GameConstants.SteeringMode.WHEEL) << 20)
	)
	var steer_moved: bool = (steer_mode != GameConstants.SteeringMode.BUTTONS) and (absf(final_str - _d_steer) > 0.002)
	var pedal_moved: bool = absf(final_thr - _d_throttle) > 0.004 or absf(final_brk - _d_brake) > 0.004

	if dynamic_dirty or dyn_bits != _d_dyn_bits or dyn_v4 != _d_dyn_v4 or dyn_v3 != _d_dyn_v3 or map_pose != _d_map_pose or zone_lbl != _d_zone_label or b_msg != _d_banner_msg or steer_moved or pedal_moved:
		dynamic_dirty = false
		_d_dyn_bits = dyn_bits
		_d_dyn_v4 = dyn_v4
		_d_dyn_v3 = dyn_v3
		_d_map_pose = map_pose
		_d_zone_label = zone_lbl
		_d_banner_msg = b_msg
		_d_steer = final_str
		_d_throttle = final_thr
		_d_brake = final_brk
		mask |= DIRTY_DYNAMIC

	return mask
