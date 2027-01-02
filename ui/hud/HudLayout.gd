extends RefCounted

# Responsive Commercial Mobile BUSSID x ToE3 HUD Layout Geometry, Live hud_scale (0.80..1.30),
# Safe-Area Guard & 2-Layer Dirty Tracker (v0.1.27)
# - Symmetric 2-Row Left & Right Primary Discs (100% unified r_circ; CC on Right Primary Row 2 Col 0,
#   Retarder R0..R3 inside More Drawer Row 1 Col 1), Shifter-Anchored Cruise [ < | CC XX | > ],
#   Engine Auto, 2-Row 9-Disc More (...) Drawer & Auto Reverse Camera PiP
# - 16:9 & 19.5:9 1P Cockpit Clearance: 0.00% MirrorSurface_L overlap & 0/8 3D Btn_* overlap
# - Guarded DisplayServer.get_display_safe_area() on non-headless mobile (SCEN-v0.1.6-P2-01)

const _MobileSafeAreaScript := preload("res://core/MobileSafeArea.gd")

const DIRTY_STATIC: int = 1
const DIRTY_DYNAMIC: int = 2
const BRAKE_TEMP_WARN_C: float = 280.0

var safe_margins: Vector4 = Vector4.ZERO
var steer_side_left: bool = true
var is_compact_aspect: bool = false
var drawn_hide_aux: bool = false
var drawn_hud_scale: float = 1.0
var drawn_is_tipped: bool = false
var drawn_needs_rescue: bool = false
var drawn_show_engine_auto: bool = false
var drawn_cruise_active: bool = false
var drawn_pip_active: bool = false

# Top cluster & mini-map rects
var rect_pause: Rect2 = Rect2()
var rect_eye_clean: Rect2 = Rect2()
var rect_clock: Rect2 = Rect2()
var rect_fps_badge: Rect2 = Rect2()
var rect_cluster_pill: Rect2 = Rect2()
var rect_speed_sign: Rect2 = Rect2()
var rect_odometer: Rect2 = Rect2()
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

# Left primary circular stack rects (Lights + Flash Beam, Hazard, Horn + expandable 1/2/3 + auto Rescue)
var rect_lights: Rect2 = Rect2()
var rect_flash_beam: Rect2 = Rect2()
var rect_hazard: Rect2 = Rect2()
var rect_horn_btns: Array[Rect2] = [Rect2(), Rect2(), Rect2()]
var rect_horn: Rect2 = Rect2()
var rect_horn_toggle: Rect2 = Rect2()
var rect_rescue_auto: Rect2 = Rect2()
var rect_clean_drawer_left: Rect2 = Rect2()

# Right primary circular stack (2x3 = 6 discs) + Engine Auto + Cruise Pill + 2-row 9-disc More (...) drawer
var rect_camera: Rect2 = Rect2()
var rect_engine_auto: Rect2 = Rect2()
var rect_parking: Rect2 = Rect2()
var rect_wiper: Rect2 = Rect2()
var rect_retarder: Rect2 = Rect2()
var rect_door_front: Rect2 = Rect2()
var rect_more_drawer: Rect2 = Rect2()
var rect_right_drawer_toggle: Rect2 = Rect2()
var rect_more_drawer_bar: Rect2 = Rect2()
var rect_engine_btn: Rect2 = Rect2()
var rect_cruise_btn: Rect2 = Rect2()
var rect_cabin_lights: Rect2 = Rect2()
var rect_luggage: Rect2 = Rect2()
var rect_kneel: Rect2 = Rect2()
var rect_mirror: Rect2 = Rect2()
var rect_seat_adjust: Rect2 = Rect2()
var rect_rescue: Rect2 = Rect2()
var rect_telemetry: Rect2 = Rect2()
var rect_clean_drawer_right: Rect2 = Rect2()
var rect_cruise_pill: Rect2 = Rect2()
var rect_cruise_minus: Rect2 = Rect2()
var rect_cruise_plus: Rect2 = Rect2()
var rect_reverse_cam: Rect2 = Rect2()

# Cached geometric slots for dynamic-visibility overlays (synced by update_layout & evaluate_dirty_layers)
var _slot_rescue_auto: Rect2 = Rect2()
var _slot_engine_auto: Rect2 = Rect2()
var _slot_cruise_pill: Rect2 = Rect2()
var _slot_cruise_minus: Rect2 = Rect2()
var _slot_cruise_plus: Rect2 = Rect2()

# Bottom pedals, horizontal shifter directly above pedals & Right PiP mirror rects
var rect_gas: Rect2 = Rect2()
var rect_brake: Rect2 = Rect2()
var rect_am_toggle: Rect2 = Rect2()
var rect_auto_d: Rect2 = Rect2()
var rect_auto_r: Rect2 = Rect2()
var rect_auto_gears: Array[Rect2] = []
var rect_manual_up: Rect2 = Rect2()
var rect_manual_disp: Rect2 = Rect2()
var rect_manual_down: Rect2 = Rect2()
var rect_pip_mirror: Rect2 = Rect2()

# 2-Layer Dirty-Check Cache (0 Hz static idle / quantized dynamic redraws, zero heap allocations)
var static_dirty: bool = true
var dynamic_dirty: bool = true
var _d_stat_bits: int = -1
var _d_stat_bits2: int = -1
var _d_cam_id: String = ""
var _d_pressed_id: String = ""
var _d_gear_label: String = ""
var _d_luggage_mode: String = ""

var _d_dyn_bits: int = -1
var _d_dyn_v4: Vector4i = Vector4i(-1, -1, -1, -1)
var _d_dyn_v3: Vector3i = Vector3i(-1, -1, -1)
var _d_dyn_extra: Vector4i = Vector4i(-1, -1, -1, -1)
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
	return _MobileSafeAreaScript.get_margins(vp, 0.12, 0.10)


func hit_circle(rect: Rect2, pos: Vector2, pad: float = 4.0) -> bool:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return false
	return rect.grow(pad).has_point(pos)


func update_layout(
	vp: Vector2,
	is_cockpit_1p: bool,
	hud_clean_mode: bool,
	clean_expand_left: bool,
	horn_row_expanded: bool,
	more_drawer_expanded: bool,
	selected_horn_idx: int,
	is_tipped: bool = false,
	needs_rescue_auto: bool = false,
	show_engine_auto: bool = false,
	cruise_active: bool = false,
	is_reverse_gear: bool = false
) -> void:
	if vp.x <= 1.0 or vp.y <= 1.0:
		return
	safe_margins = compute_safe_margins(vp)

	var hs: float = clampf(ProfileState.hud_scale if ProfileState != null else 1.00, 0.80, 1.30)
	var pad_l: float = maxf(14.0, safe_margins.x + 10.0)
	var pad_top: float = maxf(10.0, safe_margins.y + 8.0)
	var pad_r: float = maxf(14.0, safe_margins.z + 10.0)
	var pad_b: float = maxf(12.0, safe_margins.w + 10.0)
	var compact_aspect: bool = (vp.x / maxf(vp.y, 1.0)) < 1.90
	is_compact_aspect = compact_aspect
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and is_cockpit_1p)
	steer_side_left = (ProfileState == null or ProfileState.steer_position != "right")
	drawn_hud_scale = hs
	drawn_is_tipped = is_tipped

	# 1. Top-Left Pause / Eye / Clock stacked vertically (16:9 end.x <= 68px < 68.99px MirrorSurface_L across hud_scale 0.80..1.30!)
	var tl_x: float = maxf(6.0 if compact_aspect else 14.0, safe_margins.x + (6.0 if compact_aspect else 10.0))
	var top_btn_sz: float = clampf(54.0 * hs, 44.0, 60.0)
	var top_btn_gap: float = 6.0
	rect_pause = Rect2(tl_x, pad_top, top_btn_sz, top_btn_sz)
	rect_eye_clean = Rect2(tl_x, pad_top + top_btn_sz + top_btn_gap, top_btn_sz, top_btn_sz)
	var clock_w: float = clampf(54.0 * hs, 46.0, 62.0) if compact_aspect else clampf(70.0 * hs, 56.0, 82.0)
	var clock_h: float = clampf(22.0 * hs, 18.0, 26.0) if compact_aspect else clampf(26.0 * hs, 22.0, 32.0)
	rect_clock = Rect2(tl_x, rect_eye_clean.end.y + top_btn_gap, clock_w, clock_h)
	rect_fps_badge = Rect2(tl_x, rect_clock.end.y + 4.0, clock_w, 20.0) if compact_aspect else Rect2(rect_clock.end.x + 8.0, rect_clock.position.y + (clock_h - 20.0) * 0.5, clock_w, 20.0)

	# 2. Top-Right Enlarged 2D Route Mini-Map (252x134 on 19.5:9, 216x116 on 16:9) + thumb-sized Zoom +/- discs
	var map_w: float = clampf(216.0 * hs, 174.0, 258.0) if compact_aspect else clampf(252.0 * hs, 200.0, 306.0)
	var map_h: float = clampf(116.0 * hs, 96.0, 138.0) if compact_aspect else clampf(134.0 * hs, 110.0, 160.0)
	var map_hdr_h: float = clampf(22.0 * hs, 18.0, 26.0) if compact_aspect else clampf(24.0 * hs, 20.0, 28.0)
	var map_x: float = vp.x - pad_r - map_w
	rect_minimap = Rect2(map_x, pad_top, map_w, map_h)
	rect_minimap_hdr = Rect2(map_x, pad_top, map_w, map_hdr_h)
	rect_minimap_view = Rect2(map_x, pad_top + map_hdr_h, map_w, map_h - map_hdr_h)
	var zoom_sz: float = clampf((38.0 if compact_aspect else 42.0) * hs, 32.0, 48.0)
	zoom_sz = minf(zoom_sz, maxf(24.0, (rect_minimap_view.size.y - 12.0) * 0.5))
	var z_pad: float = clampf((rect_minimap_view.size.y - zoom_sz * 2.0) * 0.30, 3.0, 6.0)
	rect_minimap_zoom_in = Rect2(rect_minimap.end.x - zoom_sz - 6.0, rect_minimap_view.position.y + z_pad, zoom_sz, zoom_sz)
	rect_minimap_zoom_out = Rect2(rect_minimap.end.x - zoom_sz - 6.0, rect_minimap_view.end.y - zoom_sz - z_pad, zoom_sz, zoom_sz)

	# 3. Top-Center-Right Enlarged Borderless Telemetry Strip + QCVN Speed Limit Sign & Odometer (clear of MirrorSurface_L & Mini-Map)
	var sign_sz: float = clampf((46.0 if compact_aspect else 52.0) * hs, 40.0, 56.0)
	var odo_w: float = maxf(sign_sz + 14.0, 62.0 if compact_aspect else 70.0)
	var odo_h: float = 18.0 if compact_aspect else 20.0
	var strip_w: float = clampf(360.0 * hs, 306.0, 416.0) if compact_aspect else clampf(398.0 * hs, 336.0, 468.0)
	var strip_h: float = clampf(70.0 * hs, 60.0, 84.0) if compact_aspect else clampf(76.0 * hs, 64.0, 90.0)
	var mirror_clear_x: float = maxf(pad_l + 96.0, 232.0 if compact_aspect else 380.0)
	var strip_min_x: float = mirror_clear_x + 4.0 + odo_w + 8.0
	var strip_x: float = maxf(strip_min_x, rect_minimap.position.x - 12.0 - strip_w)
	strip_w = minf(strip_w, maxf(180.0, rect_minimap.position.x - 10.0 - strip_x))
	rect_cluster_pill = Rect2(strip_x, pad_top, strip_w, strip_h)

	var sign_col_x: float = maxf(mirror_clear_x + 4.0, rect_cluster_pill.position.x - 8.0 - odo_w)
	rect_speed_sign = Rect2(sign_col_x + (odo_w - sign_sz) * 0.5, pad_top, sign_sz, sign_sz)
	rect_odometer = Rect2(sign_col_x, rect_speed_sign.end.y + 2.0, odo_w, odo_h)

	# 4. Center-Top Larger Alert / Toast Banner (50px tall, end.y <= 74px -> strictly above TelemetryOverlay Y=126px)
	var banner_left: float = mirror_clear_x + 8.0
	var banner_raw_avail: float = (rect_odometer.position.x - 10.0) - banner_left
	if banner_raw_avail >= 140.0:
		var banner_w: float = minf(520.0, banner_raw_avail)
		var banner_x: float = banner_left + (banner_raw_avail - banner_w) * 0.5
		rect_banner = Rect2(banner_x, pad_top + 8.0, banner_w, 50.0)
	else:
		# Narrow 4:3 iPad fallback at high hud_scale: drop below top cluster so speed_sign/odometer/cluster stay 100% clear
		var sub_right: float = maxf(banner_left + 140.0, rect_minimap.position.x - 10.0)
		var sub_w: float = minf(380.0, sub_right - banner_left)
		rect_banner = Rect2(banner_left + (sub_right - banner_left - sub_w) * 0.5, maxf(rect_cluster_pill.end.y, rect_odometer.end.y) + 6.0, sub_w, 50.0)

	# 5. Steering Wheel, Buttons, Tilt Gyro & Turn Signal Tiles
	var compact_right_steer: bool = compact_aspect and (not steer_side_left)
	var steer_size: float = 0.0
	if compact_right_steer:
		# 16:9 Right-Hand Steer strictly X >= 1114 (RIGHT of Btn_Retarder 1106,544 -> 0/8 overlap!)
		steer_size = clampf(136.0 * hs, 118.0, 152.0)
	elif compact_aspect:
		steer_size = clampf(200.0 * hs, 162.0, minf(244.0, vp.y * 0.35))
	else:
		steer_size = clampf(244.0 * hs, 196.0, minf(288.0, vp.y * 0.40))

	var steer_y: float = vp.y - pad_b - steer_size
	var steer_x: float = (pad_l + 4.0) if steer_side_left else (vp.x - pad_r - steer_size)
	rect_steer_box = Rect2(steer_x, steer_y, steer_size, steer_size)

	var btn_pad_gap: float = 8.0 if compact_right_steer else 12.0
	var btn_pad_w: float = (steer_size - btn_pad_gap) * 0.5
	var btn_pad_h: float = 92.0 if compact_right_steer else (clampf(108.0 * hs, 88.0, 134.0) if compact_aspect else clampf(124.0 * hs, 98.0, 150.0))
	var btn_pad_y: float = rect_steer_box.end.y - btn_pad_h
	rect_btn_steer_l = Rect2(steer_x, btn_pad_y, btn_pad_w, btn_pad_h)
	rect_btn_steer_r = Rect2(steer_x + btn_pad_w + btn_pad_gap, btn_pad_y, btn_pad_w, btn_pad_h)

	var gyro_bar_h: float = 66.0 if compact_right_steer else clampf(82.0 * hs, 66.0, 98.0)
	var gyro_cal_h: float = 34.0 if compact_right_steer else clampf(44.0 * hs, 36.0, 52.0)
	rect_gyro_bar = Rect2(steer_x, rect_steer_box.end.y - gyro_bar_h, steer_size, gyro_bar_h)
	rect_gyro_cal = Rect2(steer_x, rect_gyro_bar.position.y - gyro_cal_h - 8.0, steer_size, gyro_cal_h)

	var turn_w: float = minf(clampf(64.0 * hs, 54.0, 72.0), (steer_size - 6.0) * 0.5) if compact_right_steer else (clampf(72.0 * hs, 58.0, 86.0) if compact_aspect else clampf(82.0 * hs, 64.0, 100.0))
	var turn_h: float = clampf(40.0 * hs, 34.0, 46.0) if compact_right_steer else (clampf(46.0 * hs, 36.0, 54.0) if compact_aspect else clampf(52.0 * hs, 42.0, 62.0))
	var turn_y: float = (steer_y - turn_h - 12.0) if compact_right_steer else (steer_y - turn_h - (8.0 if compact_aspect else 10.0))
	var turn_inset: float = 0.0 if compact_right_steer else (8.0 if compact_aspect else 10.0)
	if turn_inset * 2.0 + turn_w * 2.0 + 10.0 > steer_size:
		turn_inset = maxf(0.0, (steer_size - turn_w * 2.0 - 10.0) * 0.5)
	rect_turn_l = Rect2(steer_x + turn_inset, turn_y, turn_w, turn_h)
	rect_turn_r = Rect2(steer_x + steer_size - turn_inset - turn_w, turn_y, turn_w, turn_h)

	# 6. Banana-3 Pedals & Horizontal Sculpted Shifter Directly ABOVE Pedals
	# 16:9 Left-Hand: Brake (1054..1154, 590..708), Gas (1170..1266, 574..708), Shifter X>=1118 Y=526..566 -> 0/8 3D switch overlap!
	# 19.5:9 hs=1.00 identical (124x148 Brake, 118x168 Gas); hs=1.30 upper clamps clear Btn_Retarder (1246,543)!
	var brake_w: float = clampf(100.0 * hs, 84.0, 122.0) if compact_aspect else clampf(124.0 * hs, 100.0, 142.0)
	# Wide-aspect brake_h <= 154 guarantees rect_brake.position.y >= 554 at hs=1.30 (SCEN-v0.1.25-P2-01) while hs=1.00 stays 148!
	# Under iOS/Android bottom safe-area insets (pad_b > 12), clamp brake_h so rect_brake top stays >= 554 (clear of 3D Btn_Retarder).
	var brake_h: float = clampf(118.0 * hs, 98.0, 144.0) if compact_aspect else clampf(148.0 * hs, 118.0, 154.0)
	if (not compact_aspect) and steer_side_left and vp.y <= 760.0:
		brake_h = minf(brake_h, maxf(108.0, vp.y - pad_b - 554.0))
	var gas_w: float = clampf(96.0 * hs, 80.0, 118.0) if compact_aspect else clampf(118.0 * hs, 96.0, 138.0)
	var gas_h: float = clampf(134.0 * hs, 112.0, 162.0) if compact_aspect else clampf(168.0 * hs, 134.0, 200.0)
	var pedal_gap: float = clampf(16.0 * hs, 12.0, 20.0 if compact_aspect else 16.0)

	var gas_x: float = 0.0
	var brake_x: float = 0.0
	if steer_side_left:
		gas_x = vp.x - pad_r - gas_w
		brake_x = gas_x - pedal_gap - brake_w
	else:
		brake_x = pad_l
		gas_x = brake_x + brake_w + pedal_gap

	rect_gas = Rect2(gas_x, vp.y - pad_b - gas_h, gas_w, gas_h)
	rect_brake = Rect2(brake_x, vp.y - pad_b - brake_h, brake_w, brake_h)

	var shift_h: float = clampf(40.0 * hs, 34.0, 48.0) if compact_aspect else clampf(48.0 * hs, 38.0, 56.0)
	var shift_y: float = rect_gas.position.y - shift_h - (8.0 if compact_aspect else 10.0)
	var am_w: float = clampf(46.0 * hs, 38.0, 54.0) if compact_aspect else clampf(54.0 * hs, 44.0, 64.0)
	var auto_w: float = clampf(48.0 * hs, 40.0, 56.0) if compact_aspect else clampf(58.0 * hs, 46.0, 68.0)
	var shift_gap: float = 3.0 if compact_aspect else clampf(8.0 * hs, 6.0, 10.0)
	var man_w: float = clampf(31.0 * hs, 26.0, 38.0) if compact_aspect else clampf(54.0 * hs, 44.0, 64.0)
	var man_gap: float = 3.0 if compact_aspect else clampf(7.0 * hs, 5.0, 9.0)

	if steer_side_left:
		var rx_edge: float = rect_gas.end.x
		rect_am_toggle = Rect2(rx_edge - am_w, shift_y, am_w, shift_h)
		rect_auto_r = Rect2(rect_am_toggle.position.x - shift_gap - auto_w, shift_y, auto_w, shift_h)
		rect_auto_d = Rect2(rect_auto_r.position.x - shift_gap - auto_w, shift_y, auto_w, shift_h)
		rect_manual_up = Rect2(rect_am_toggle.position.x - man_gap - man_w, shift_y, man_w, shift_h)
		rect_manual_disp = Rect2(rect_manual_up.position.x - man_gap - man_w, shift_y, man_w, shift_h)
		rect_manual_down = Rect2(rect_manual_disp.position.x - man_gap - man_w, shift_y, man_w, shift_h)
	else:
		var lx_edge: float = rect_brake.position.x
		rect_am_toggle = Rect2(lx_edge, shift_y, am_w, shift_h)
		rect_auto_d = Rect2(rect_am_toggle.end.x + shift_gap, shift_y, auto_w, shift_h)
		rect_auto_r = Rect2(rect_auto_d.end.x + shift_gap, shift_y, auto_w, shift_h)
		rect_manual_down = Rect2(rect_am_toggle.end.x + man_gap, shift_y, man_w, shift_h)
		rect_manual_disp = Rect2(rect_manual_down.end.x + man_gap, shift_y, man_w, shift_h)
		rect_manual_up = Rect2(rect_manual_disp.end.x + man_gap, shift_y, man_w, shift_h)

	rect_auto_gears.clear()
	rect_auto_gears.append(rect_auto_d)
	rect_auto_gears.append(rect_auto_r)

	# 6b. Cruise Control Speed Pill [ < | CC XX | > ] Directly ABOVE Gear Shifter
	var cc_w: float = 0.0
	var cc_x: float = 0.0
	if steer_side_left:
		var shifter_right_x: float = rect_gas.end.x
		var shifter_left_x: float = minf(rect_auto_d.position.x, rect_manual_down.position.x)
		cc_w = maxf(shifter_right_x - shifter_left_x, clampf(148.0 * hs, 138.0, 196.0))
		cc_x = shifter_right_x - cc_w
	else:
		var shifter_left_x: float = rect_brake.position.x
		var shifter_right_x: float = maxf(rect_auto_r.end.x, rect_manual_up.end.x)
		cc_w = maxf(shifter_right_x - shifter_left_x, clampf(148.0 * hs, 138.0, 196.0))
		cc_x = shifter_left_x
	var cc_h: float = clampf(38.0 * hs, 34.0, 44.0)
	var cc_y: float = shift_y - cc_h - 6.0
	var cc_btn_w: float = clampf(cc_h, 34.0, 44.0)
	_slot_cruise_pill = Rect2(cc_x, cc_y, cc_w, cc_h)
	_slot_cruise_minus = Rect2(cc_x + 3.0, cc_y + 2.0, cc_btn_w, cc_h - 4.0)
	_slot_cruise_plus = Rect2(cc_x + cc_w - cc_btn_w - 3.0, cc_y + 2.0, cc_btn_w, cc_h - 4.0)

	# 7. Unified Symmetric 2-Row Left & Right Primary Action Clusters (100% exact diameter r_circ shared!)
	# Enforces >= 8px clearance above turn_y / cc_y / shift_y even with iOS bottom safe-area >= 21px (AUDIT-V0125-P2-02)
	var r_circ: float = clampf(54.0 * hs, 44.0, 62.0) if compact_aspect else clampf(62.0 * hs, 48.0, 70.0)
	var r_gap: float = clampf((8.0 if compact_aspect else 10.0) * hs, 6.0, 12.0)
	var r_top_gap: float = 6.0 if compact_aspect else 10.0
	var left_anchor_y: float = (turn_y - 10.0) if steer_side_left else ((cc_y - 8.0) if cruise_active else (shift_y - 10.0))
	var fps_on: bool = (ProfileState != null and ProfileState.show_fps_counter)
	var left_min_top: float = maxf((rect_fps_badge.end.y + 4.0) if (compact_aspect and fps_on) else (rect_clock.end.y + 8.0), 188.0)
	var right_max_bottom: float = (turn_y - 8.0) if (not steer_side_left) else ((cc_y - 8.0) if cruise_active else (shift_y - 8.0))
	var r_y1: float = rect_minimap.end.y + r_top_gap
	if r_y1 + r_circ * 2.0 + r_gap > right_max_bottom:
		r_top_gap = minf(r_top_gap, 6.0)
		r_y1 = rect_minimap.end.y + r_top_gap
	var avail_left_h: float = maxf(92.0, left_anchor_y - left_min_top)
	var avail_right_h: float = maxf(84.0, right_max_bottom - r_y1)
	var avail_stack_h: float = minf(avail_left_h, avail_right_h)
	if r_circ * 2.0 + r_gap > avail_stack_h:
		r_gap = clampf(avail_stack_h - r_circ * 2.0, 4.0, r_gap)
		if r_circ * 2.0 + r_gap > avail_stack_h:
			r_gap = 4.0
			r_circ = clampf((avail_stack_h - r_gap) * 0.5, 36.0, r_circ)
	var left_circ: float = r_circ
	var left_gap: float = r_gap
	var row2_y: float = left_anchor_y - left_circ
	var row1_y: float = row2_y - left_circ - left_gap

	# Row 1: Lights, Flash High Beam (100% full r_circ), Hazard
	if hide_aux:
		rect_lights = Rect2()
		rect_flash_beam = Rect2()
		rect_hazard = Rect2(pad_l, row1_y, left_circ, left_circ)
	else:
		rect_lights = Rect2(pad_l, row1_y, left_circ, left_circ)
		rect_flash_beam = Rect2(pad_l + (left_circ + left_gap), row1_y, left_circ, left_circ)
		rect_hazard = Rect2(pad_l + (left_circ + left_gap) * 2.0, row1_y, left_circ, left_circ)

	# Row 2: Clean drawer toggle, Horn(s), compact >/< toggle & Safety Auto-Surface Rescue
	rect_clean_drawer_left = Rect2(pad_l, row2_y, left_circ, left_circ)
	if rect_horn_btns.size() != 3:
		rect_horn_btns = [Rect2(), Rect2(), Rect2()]
	var horn_base_x: float = pad_l + ((left_circ + left_gap) if (hud_clean_mode and clean_expand_left) else 0.0)
	var toggle_sz: float = clampf((38.0 if compact_aspect else 42.0) * hs, 32.0, 48.0)
	var toggle_y: float = row2_y + (left_circ - toggle_sz) * 0.5
	if horn_row_expanded:
		var h_gap: float = 8.0
		for hi: int in range(3):
			rect_horn_btns[hi] = Rect2(horn_base_x + float(hi) * (left_circ + h_gap), row2_y, left_circ, left_circ)
		rect_horn_toggle = Rect2(horn_base_x + 3.0 * (left_circ + h_gap), toggle_y, toggle_sz, toggle_sz)
		rect_horn = rect_horn_btns[clampi(selected_horn_idx, 0, 2)]
	else:
		rect_horn_btns[0] = Rect2(horn_base_x, row2_y, left_circ, left_circ)
		rect_horn_btns[1] = Rect2()
		rect_horn_btns[2] = Rect2()
		rect_horn_toggle = Rect2(horn_base_x + left_circ + 8.0, toggle_y, toggle_sz, toggle_sz)
		rect_horn = rect_horn_btns[0]

	# Safety Auto-Surface: pulsing crimson Rescue cleanly right of horn_toggle (zero overlap vs Hazard/Horns)
	_slot_rescue_auto = Rect2(rect_horn_toggle.end.x + left_gap, row2_y, left_circ, left_circ)

	# 8. Right Primary Stack (2 rows of 3 thumb-sized discs below Mini-Map = 6 primary circles, exact r_circ)
	var r_y2: float = r_y1 + r_circ + r_gap
	var r_row_w: float = 3.0 * r_circ + 2.0 * r_gap
	var r_x0: float = vp.x - pad_r - r_row_w

	# Optional Right PiP Mirror Panel (116x172 docked cleanly left of Mini-Map & Right Stack)
	var pip_right_x: float = minf(rect_minimap.position.x, r_x0) - 8.0
	rect_pip_mirror = Rect2(pip_right_x - 116.0, rect_cluster_pill.end.y + 8.0, 116.0, 172.0)
	var pip_active: bool = is_cockpit_1p and (not is_reverse_gear) and ProfileState != null and ProfileState.mirrors_enabled and ProfileState.right_pip_mirror_enabled
	drawn_pip_active = pip_active

	rect_clean_drawer_right = Rect2(vp.x - pad_r - r_circ, r_y1, r_circ, r_circ)
	rect_camera = Rect2(r_x0, r_y1, r_circ, r_circ)
	var eng_anchor_right: float = (rect_pip_mirror.position.x - 8.0) if pip_active else (r_x0 - 10.0)
	_slot_engine_auto = Rect2(maxf(pad_l, eng_anchor_right - r_circ), r_y1, r_circ, r_circ)
	rect_parking = Rect2(r_x0 + (r_circ + r_gap), r_y1, r_circ, r_circ)
	rect_wiper = Rect2(r_x0 + (r_circ + r_gap) * 2.0, r_y1, r_circ, r_circ)

	rect_cruise_btn = Rect2(r_x0, r_y2, r_circ, r_circ)
	rect_door_front = Rect2() if hide_aux else Rect2(r_x0 + (r_circ + r_gap), r_y2, r_circ, r_circ)
	rect_more_drawer = Rect2(r_x0 + (r_circ + r_gap) * 2.0, r_y2, r_circ, r_circ)
	rect_right_drawer_toggle = rect_more_drawer

	# Auto Reverse Camera PiP (docked below rect_cluster_pill, clear of Mini-Map)
	var rev_w: float = clampf(248.0 * hs, 210.0, 268.0) if compact_aspect else clampf(276.0 * hs, 234.0, 304.0)
	var rev_h: float = clampf(146.0 * hs, 124.0, 158.0) if compact_aspect else clampf(162.0 * hs, 138.0, 178.0)
	var rev_x: float = clampf(rect_cluster_pill.position.x + (rect_cluster_pill.size.x - rev_w) * 0.5, mirror_clear_x + 8.0, rect_minimap.position.x - 10.0 - rev_w)
	rect_reverse_cam = Rect2(rev_x, rect_cluster_pill.end.y + 8.0, rev_w, rev_h)
	if banner_raw_avail < 140.0:
		var sub_right: float = (rect_pip_mirror.position.x - 10.0) if pip_active else (rect_minimap.position.x - 10.0)
		var sub_w: float = minf(360.0, maxf(140.0, sub_right - banner_left))
		var sub_y: float = (rect_reverse_cam.end.y + 8.0) if is_reverse_gear else (maxf(rect_cluster_pill.end.y, rect_odometer.end.y) + 6.0)
		rect_banner = Rect2(banner_left + maxf(0.0, (sub_right - banner_left - sub_w) * 0.5), sub_y, sub_w, 50.0)

	# More (...) 2-Row 5+4 Utility Drawer (strictly clear of turn_l/turn_r, cruise_pill, reverse_cam & all 8 3D switches!)
	var want_u: float = clampf(50.0 * hs, 42.0, 56.0) if compact_aspect else clampf(54.0 * hs, 44.0, 58.0)
	var u_gap: float = clampf((6.0 if compact_aspect else 7.0) * hs, 5.0, 7.0)
	var u_px: float = 7.0
	var u_py: float = 5.0
	var util_y: float = r_y2 + r_circ + 7.0
	var util_circ: float = want_u
	if more_drawer_expanded:
		if pip_active: util_y = maxf(util_y, rect_pip_mirror.end.y + 4.0 + u_py)
		var more_max_bottom: float = minf(410.0, turn_y - 8.0) if (not steer_side_left) else minf(410.0, (cc_y - 6.0) if cruise_active else (shift_y - 8.0))
		var avail_h: float = more_max_bottom - u_py - util_y
		var dock_left: bool = (avail_h < 2.0 * 42.0 + u_gap)
		var u_x0: float = 0.0
		if dock_left:
			util_y = maxf(r_y2, rect_reverse_cam.end.y + 4.0 + u_py)
			if pip_active: util_y = maxf(util_y, rect_pip_mirror.end.y + 4.0 + u_py)
			util_circ = clampf(minf(want_u, (410.0 - u_py - util_y - u_gap) * 0.5), 42.0 if safe_margins.y <= 0.1 else 34.0, 52.0)
			var u_row_w_l: float = 5.0 * util_circ + 4.0 * u_gap
			var right_lim: float = minf(r_x0 - 12.0, minf(rect_turn_l.position.x, rect_steer_box.position.x) - 10.0) if (not steer_side_left) else (minf(r_x0 - 12.0, cc_x - 10.0) if cruise_active else (r_x0 - 12.0))
			u_x0 = maxf(pad_l + 8.0, right_lim - u_row_w_l - u_px)
		else:
			util_circ = clampf(minf(want_u, (avail_h - u_gap) * 0.5), 42.0, 56.0)
			var u_row_w_r: float = 5.0 * util_circ + 4.0 * u_gap
			u_x0 = vp.x - pad_r - u_row_w_r
		var u_step: float = util_circ + u_gap
		var u_row_w: float = 5.0 * util_circ + 4.0 * u_gap
		var u_y2: float = util_y + u_step
		rect_more_drawer_bar = Rect2(u_x0 - u_px, util_y - u_py, u_row_w + u_px * 2.0, util_circ * 2.0 + u_gap + u_py * 2.0)
		rect_engine_btn = Rect2(u_x0, util_y, util_circ, util_circ)
		rect_retarder = Rect2(u_x0 + u_step, util_y, util_circ, util_circ)
		rect_cabin_lights = Rect2(u_x0 + u_step * 2.0, util_y, util_circ, util_circ)
		rect_luggage = Rect2() if hide_aux else Rect2(u_x0 + u_step * 3.0, util_y, util_circ, util_circ)
		rect_kneel = Rect2() if hide_aux else Rect2(u_x0 + u_step * 4.0, util_y, util_circ, util_circ)
		rect_mirror = Rect2(u_x0 + u_step, u_y2, util_circ, util_circ)
		rect_seat_adjust = Rect2(u_x0 + u_step * 2.0, u_y2, util_circ, util_circ)
		rect_rescue = Rect2(u_x0 + u_step * 3.0, u_y2, util_circ, util_circ)
		rect_telemetry = Rect2(u_x0 + u_step * 4.0, u_y2, util_circ, util_circ)
	else:
		rect_more_drawer_bar = Rect2(); rect_engine_btn = Rect2(); rect_retarder = Rect2()
		rect_cabin_lights = Rect2(); rect_luggage = Rect2(); rect_kneel = Rect2()
		rect_mirror = Rect2(); rect_seat_adjust = Rect2(); rect_telemetry = Rect2()

	sync_dynamic_rects(is_tipped or needs_rescue_auto, show_engine_auto, cruise_active, more_drawer_expanded)

	var top_end_y: float = rect_more_drawer_bar.end.y if more_drawer_expanded else (r_y2 + r_circ)
	rect_top_bar = Rect2(r_x0, r_y1, r_row_w, maxf(r_circ, top_end_y - r_y1))
	top_btn_rects = {
		"door_front": rect_door_front, "luggage": rect_luggage, "kneel": rect_kneel,
		"camera": rect_camera, "rescue": rect_rescue, "telemetry": rect_telemetry, "settings": rect_pause,
	}
	drawn_hide_aux = hide_aux


func sync_dynamic_rects(needs_rescue: bool, show_engine_auto: bool, cruise_active: bool, more_drawer_expanded: bool) -> bool:
	var changed: bool = (
		needs_rescue != drawn_needs_rescue
		or show_engine_auto != drawn_show_engine_auto
		or cruise_active != drawn_cruise_active
	)
	drawn_needs_rescue = needs_rescue
	drawn_show_engine_auto = show_engine_auto
	drawn_cruise_active = cruise_active
	rect_rescue_auto = _slot_rescue_auto if needs_rescue else Rect2()
	if not more_drawer_expanded:
		rect_rescue = rect_rescue_auto
		if not top_btn_rects.is_empty():
			top_btn_rects["rescue"] = rect_rescue
	rect_engine_auto = _slot_engine_auto if show_engine_auto else Rect2()
	rect_cruise_pill = _slot_cruise_pill if cruise_active else Rect2()
	rect_cruise_minus = _slot_cruise_minus if cruise_active else Rect2()
	rect_cruise_plus = _slot_cruise_plus if cruise_active else Rect2()
	return changed


func get_layout_rects_dict() -> Dictionary:
	return {
		"pause": rect_pause, "eye_toggle": rect_eye_clean, "eye_clean": rect_eye_clean,
		"clock": rect_clock, "fps_badge": rect_fps_badge, "cluster_pill": rect_cluster_pill,
		"speed_sign": rect_speed_sign, "odometer": rect_odometer, "banner": rect_banner,
		"minimap": rect_minimap, "minimap_zoom_in": rect_minimap_zoom_in, "minimap_zoom_out": rect_minimap_zoom_out,
		"steer_box": rect_steer_box, "steer_left": rect_btn_steer_l, "steer_right": rect_btn_steer_r,
		"gyro_bar": rect_gyro_bar, "gyro_cal": rect_gyro_cal,
		"turn_l": rect_turn_l, "hazard": rect_hazard, "turn_r": rect_turn_r,
		"seat_adjust": rect_seat_adjust, "quick_look": Rect2(),
		"lights": rect_lights, "flash_beam": rect_flash_beam, "wiper": rect_wiper, "mirror": rect_mirror,
		"horn": rect_horn, "horn_toggle": rect_horn_toggle,
		"horn_1": rect_horn_btns[0] if rect_horn_btns.size() > 0 else Rect2(),
		"horn_2": rect_horn_btns[1] if rect_horn_btns.size() > 1 else Rect2(),
		"horn_3": rect_horn_btns[2] if rect_horn_btns.size() > 2 else Rect2(),
		"rescue_auto": rect_rescue_auto, "engine_auto": rect_engine_auto,
		"engine_btn": rect_engine_btn, "cruise_btn": rect_cruise_btn, "cabin_lights": rect_cabin_lights,
		"cruise_pill": rect_cruise_pill, "cruise_minus": rect_cruise_minus, "cruise_plus": rect_cruise_plus,
		"reverse_cam": rect_reverse_cam,
		"clean_drawer_left": rect_clean_drawer_left, "clean_drawer_right": rect_clean_drawer_right,
		"more_drawer": rect_more_drawer, "more_drawer_bar": rect_more_drawer_bar,
		"right_drawer_toggle": rect_right_drawer_toggle,
		"gas": rect_gas, "brake": rect_brake, "retarder": rect_retarder, "parking": rect_parking,
		"am_toggle": rect_am_toggle, "auto_gears": rect_auto_gears.duplicate(),
		"auto_P": Rect2(), "auto_R": rect_auto_r, "auto_N": Rect2(), "auto_D": rect_auto_d,
		"manual_up": rect_manual_up, "manual_disp": rect_manual_disp, "manual_down": rect_manual_down,
		"top_bar": rect_top_bar, "pip_mirror": rect_pip_mirror, "top_buttons": top_btn_rects.duplicate(),
		"camera": rect_camera, "door_front": rect_door_front, "luggage": rect_luggage,
		"kneel": rect_kneel, "rescue": rect_rescue, "telemetry": rect_telemetry,
		"btn_door_front": rect_door_front, "btn_luggage": rect_luggage, "btn_kneel": rect_kneel,
		"btn_camera": rect_camera, "btn_rescue": rect_rescue, "btn_telemetry": rect_telemetry,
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
	var tipped_blink: bool = top.is_tipped and blink_fast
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
		| (int(actions.is_seat_panel_open()) << 30) | (int(low_air_blink) << 31)
		| (int(tl_lit) << 32) | (int(hz_lit) << 33) | (int(tr_lit) << 34)
		| (int(actions.sent_horn_active) << 35) | ((int(actions.selected_horn_idx) & 3) << 36)
		| (int(final_thr > 0.01) << 38) | (int(final_brk > 0.01) << 39)
		| (int(btn_l_on) << 40) | (int(btn_r_on) << 41)
		| (int(top.is_tipped) << 42) | (int(tipped_blink) << 43)
	)

	var need_rescue: bool = top.needs_emergency_rescue()
	if sync_dynamic_rects(need_rescue, top.engine_state != GameConstants.EngineState.RUNNING, top.cruise_active, actions.right_drawer_expanded):
		static_dirty = true

	var eng_off_pulse: bool = (top.engine_state == GameConstants.EngineState.OFF) and (top.engine_off_gas_prompt_timer > 0.0) and blink_fast
	var eng_crank_pulse: bool = (top.engine_state == GameConstants.EngineState.CRANKING) and blink_fast
	var rescue_blink: bool = need_rescue and blink_fast
	var op_q: int = clampi(int(round((ProfileState.hud_opacity if ProfileState != null else 1.0) * 100.0)), 35, 100)
	var is_mph: bool = (ProfileState != null and ProfileState.speed_unit == "mph")
	var fps_on: bool = (ProfileState != null and ProfileState.show_fps_counter)
	var fps_i: int = int(round(Engine.get_frames_per_second())) if fps_on else -1
	var low_fuel_warn: bool = (top.fuel_liters / maxf(top.max_fuel_liters, 1.0)) < GameConstants.LOW_FUEL_WARN_RATIO and not top.is_out_of_fuel
	var heavy_damage_warn: bool = (top.integrity_ratio < GameConstants.HEAVY_DAMAGE_WARN_RATIO) and not top.is_destroyed
	var stat_bits2: int = (
		(int(top.engine_state) & 3) | (int(top.engine_running) << 2)
		| (int(top.cruise_active) << 3) | ((int(round(top.cruise_target_kmh)) & 127) << 4)
		| ((int(top.cabin_light_mode) & 3) << 11) | (int(top.flash_high_beam) << 13)
		| (int(actions.sent_flash_active) << 14) | (int(top.is_stuck) << 15)
		| (int(top.is_out_of_fuel) << 16) | (int(top.is_destroyed) << 17)
		| (int(need_rescue) << 18) | (int(rescue_blink) << 19)
		| (int(eng_off_pulse) << 20) | (int(eng_crank_pulse) << 21)
		| (int(top.engine_off_gas_prompt_timer > 0.0) << 22)
		| ((op_q & 127) << 23) | (int(is_mph) << 30) | (int(fps_on) << 31) | (int(low_fuel_warn) << 32)
	)

	var cam_id: String = top.camera_mode_id
	var pressed_id: String = actions.pressed_btn_id
	var gear_lbl: String = top.gear_label
	var lug_mode: String = top.luggage_mode_id
	var mask: int = 0

	if static_dirty or stat_bits != _d_stat_bits or stat_bits2 != _d_stat_bits2 or cam_id != _d_cam_id or pressed_id != _d_pressed_id or gear_lbl != _d_gear_label or lug_mode != _d_luggage_mode:
		if (pressed_id != _d_pressed_id) and (pressed_id == "zoom_in" or pressed_id == "zoom_out" or _d_pressed_id == "zoom_in" or _d_pressed_id == "zoom_out"):
			dynamic_dirty = true
		static_dirty = false
		_d_stat_bits = stat_bits
		_d_stat_bits2 = stat_bits2
		_d_cam_id = cam_id
		_d_pressed_id = pressed_id
		_d_gear_label = gear_lbl
		_d_luggage_mode = lug_mode
		mask |= DIRTY_STATIC

	top.refresh_banner_scalars(blink_time)
	var dyn_v4: Vector4i = Vector4i(
		top.display_speed(top.speed_kmh),
		top.get_clock_total_minutes(),
		int(round(clampf((top.rpm - 500.0) / 1900.0, 0.0, 1.0) * 180.0)),
		int(round(clampf(air_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR) * 10.0))
	)
	var bal_vnd: int = ProfileState.balance_vnd if ProfileState != null else 25000000
	var dyn_v3: Vector3i = Vector3i(int(round(top.fuel_liters)), bal_vnd, int(round(brk_temp_c)))
	var map_pose: Vector4i = minimap.sample_quantized_pose(bus_phys)
	var zone_lbl: String = minimap.zone_label
	var b_msg: String = top.banner_msg
	var hp_q: int = clampi(int(round(top.integrity_ratio * 100.0)), 0, 100)
	var hp_crit_blink: bool = (top.integrity_ratio < GameConstants.DAMAGE_POWER_LOSS_THRESHOLD) and blink_fast
	var wheel_horn_on: bool = actions.sent_horn_active and actions.is_wheel_horn_pressed()
	var dyn_bits: int = (
		(steer_mode & 3) | (int(hud_clean_mode) << 2) | (int(low_air) << 3)
		| (int(low_air_blink) << 4) | (int(brk_warn_blink) << 5)
		| (int(final_thr > 0.01) << 6) | (int(final_brk > 0.01) << 7)
		| ((int(top.banner_kind) & 15) << 8) | (int(top.banner_pulse) << 12)
		| ((int(top.banner_alpha_q) & 127) << 13)
		| (int(steering.touch_steer_active and steer_mode == GameConstants.SteeringMode.WHEEL) << 20)
		| ((hp_q & 127) << 21) | (int(hp_crit_blink) << 28)
		| ((op_q & 127) << 29) | (int(is_mph) << 36) | (int(fps_on) << 37) | ((clampi(fps_i + 1, 0, 1023) & 1023) << 38)
		| (int(actions.sent_horn_active) << 48) | (int(wheel_horn_on) << 49)
	)
	var dyn_extra: Vector4i = Vector4i(
		int(round(top.speed_limit_kmh)),
		int(top.is_overspeed) | (int(top.is_overspeed and blink_fast) << 1)
		| (int(low_fuel_warn) << 2) | (int(low_fuel_warn and blink_fast) << 3)
		| (int(heavy_damage_warn) << 4) | (int(heavy_damage_warn and blink_fast) << 5),
		int(floor(maxf(top.trip_distance_m, 0.0) / 50.0)),
		int(top.is_out_of_fuel) | (int(top.is_destroyed) << 1)
	)
	var steer_moved: bool = (steer_mode != GameConstants.SteeringMode.BUTTONS) and (absf(final_str - _d_steer) > 0.002)
	var pedal_moved: bool = absf(final_thr - _d_throttle) > 0.004 or absf(final_brk - _d_brake) > 0.004

	if dynamic_dirty or dyn_bits != _d_dyn_bits or dyn_v4 != _d_dyn_v4 or dyn_v3 != _d_dyn_v3 or dyn_extra != _d_dyn_extra or map_pose != _d_map_pose or zone_lbl != _d_zone_label or b_msg != _d_banner_msg or steer_moved or pedal_moved:
		dynamic_dirty = false
		_d_dyn_bits = dyn_bits
		_d_dyn_v4 = dyn_v4
		_d_dyn_v3 = dyn_v3
		_d_dyn_extra = dyn_extra
		_d_map_pose = map_pose
		_d_zone_label = zone_lbl
		_d_banner_msg = b_msg
		_d_steer = final_str
		_d_throttle = final_thr
		_d_brake = final_brk
		mask |= DIRTY_DYNAMIC

	return mask
