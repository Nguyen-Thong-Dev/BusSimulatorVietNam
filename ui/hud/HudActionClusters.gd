extends RefCounted

# Left & Right Sculpted Borderless Glass BUSSID Action Clusters, Flash High Beam,
# Cold-Start Engine Auto-Disc, Cruise Control Pill, 2-Row 9-Disc More (...) Drawer
# & 2-Layer Texture-Sorted HUD Renderer (v0.1.21)
# Delegates multi-touch, mouse, pinch-zoom & keyboard routing cleanly to HudActionInput.gd.

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")
const _MiniMapScript := preload("res://ui/hud/HudMiniMap2D.gd")
const _SteeringScript := preload("res://ui/hud/HudSteeringControls.gd")
const _PedalsScript := preload("res://ui/hud/HudPedalsGearbox.gd")
const _InputScript := preload("res://ui/hud/HudActionInput.gd")

const HORN_IDS: Array[String] = ["horn_1", "horn_2", "horn_3"]

# Bound sibling submodule refs (all nulled in cleanup() -> zero ref cycles)
var _hud: Control = null
var _lay: _LayoutScript = null
var _top: _TopClusterScript = null
var _minimap: _MiniMapScript = null
var _steering: _SteeringScript = null
var _pedals: _PedalsScript = null
var _speed_sign: RefCounted = null
var _input: _InputScript = _InputScript.new()

# Decluttered Drawer, Horn & Hold-to-Flash State (secondary drawers closed by default)
var clean_expand_left: bool = false
var clean_expand_right: bool = false
var horn_row_expanded: bool = false
var right_drawer_expanded: bool = false
var selected_horn_idx: int = 0
var active_horn_id: String = "horn_1"

var pressed_btn_id: String = ""
var sent_horn_active: bool = false
var sent_horn_id: String = "horn_1"
var sent_flash_active: bool = false


func setup(hud: Control, lay: _LayoutScript, top: _TopClusterScript, minimap: _MiniMapScript, steering: _SteeringScript, pedals: _PedalsScript, speed_sign: RefCounted = null) -> void:
	_hud = hud; _lay = lay; _top = top; _minimap = minimap; _steering = steering; _pedals = pedals; _speed_sign = speed_sign
	_input.setup(self, hud, lay, top, minimap, steering, pedals)

func cleanup() -> void:
	if _input != null: _input.cleanup(); _input = null
	pressed_btn_id = ""; sent_horn_active = false; sent_flash_active = false
	_hud = null; _lay = null; _top = null; _minimap = null; _steering = null; _pedals = null; _speed_sign = null

func sync_from_profile() -> void:
	if ProfileState != null:
		selected_horn_idx = clampi(ProfileState.selected_horn_idx, 0, 2)
		active_horn_id = HORN_IDS[selected_horn_idx]

func is_seat_panel_open() -> bool:
	return _hud != null and is_instance_valid(_hud) and _hud.has_method("is_seat_mirror_panel_open") and bool(_hud.call("is_seat_mirror_panel_open"))

func is_wheel_horn_pressed() -> bool:
	return _input != null and _input.is_wheel_horn_pressed()

func clear_touches(bus: Node, _cam_rig: Node) -> void:
	if _input != null: _input.clear_touches(bus)
	pressed_btn_id = ""

func update_horn_and_look(bus: Node, cam_rig: Node) -> void:
	if _input != null: _input.update_continuous_inputs(bus, cam_rig)

func handle_input_event(event: InputEvent, vp: Viewport, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> void:
	if _input != null: _input.handle_input_event(event, vp, bus, bus_phys, cam_rig, hud_clean_mode)

func handle_unhandled_key(event: InputEvent, bus: Node, bus_phys: Node3D, cam_rig: Node) -> void:
	if _input != null: _input.handle_unhandled_key(event, bus, bus_phys, cam_rig)


func emit_horn_state(active: bool, horn_id: String, bus: Node) -> void:
	if sent_horn_active == active and sent_horn_id == horn_id:
		return
	if sent_horn_active and active and sent_horn_id != horn_id:
		call_bus(bus, "set_horn_active", [false, sent_horn_id])
		if (bus == null or not is_instance_valid(bus)) and EventBus != null:
			EventBus.bus_horn_triggered.emit(sent_horn_id, false)
	sent_horn_active = active
	sent_horn_id = horn_id
	if bus != null and is_instance_valid(bus) and bus.has_method("set_horn_active"):
		bus.call("set_horn_active", active, horn_id)
	elif EventBus != null:
		EventBus.bus_horn_triggered.emit(horn_id, active)


func emit_flash_beam_state(active: bool, bus: Node) -> void:
	if sent_flash_active == active:
		return
	sent_flash_active = active
	if _top != null:
		_top.flash_high_beam = active
	if bus != null and is_instance_valid(bus) and bus.has_method("set_flash_high_beam"):
		bus.call("set_flash_high_beam", active)
	elif EventBus != null and EventBus.has_signal("bus_flash_high_beam_changed"):
		EventBus.bus_flash_high_beam_changed.emit(active)


func call_bus(bus: Node, method_name: String, args: Array = []) -> void:
	if bus != null and is_instance_valid(bus) and bus.has_method(method_name):
		bus.callv(method_name, args)


func cycle_camera_mode(bus: Node, cam_rig: Node) -> void:
	if bus != null and is_instance_valid(bus) and bus.has_method("cycle_camera_mode"):
		bus.call("cycle_camera_mode")
	elif cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("cycle_camera_mode"):
		cam_rig.call("cycle_camera_mode")
	var mode_id: String = _top.camera_mode_id
	if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("get_camera_mode_id"):
		mode_id = str(cam_rig.call("get_camera_mode_id"))
		_top.apply_camera_mode(mode_id)
	_show_toast(_top.get_camera_toast_label(mode_id), 1.6)


func on_btn_mirrors() -> void:
	if ProfileState == null:
		return
	var en: bool = _is_en()
	if _top.is_cockpit_1p:
		if not ProfileState.mirrors_enabled:
			ProfileState.mirrors_enabled = true
			ProfileState.right_pip_mirror_enabled = true
		else:
			ProfileState.right_pip_mirror_enabled = not ProfileState.right_pip_mirror_enabled
		ProfileState.save_profile()
		if EventBus != null: EventBus.settings_changed.emit()
		var p_on: bool = ProfileState.right_pip_mirror_enabled
		_show_toast(("Right PiP Mirror: ON" if p_on else "Right PiP Mirror: OFF") if en else ("Gương phụ PiP: Bật" if p_on else "Gương phụ PiP: Tắt"), 1.4)
	else:
		ProfileState.mirrors_enabled = not ProfileState.mirrors_enabled
		ProfileState.save_profile()
		if EventBus != null: EventBus.settings_changed.emit()
		var m_on: bool = ProfileState.mirrors_enabled
		_show_toast(("Side Mirrors: ON" if m_on else "Side Mirrors: OFF") if en else ("Gương chiếu hậu: Bật" if m_on else "Gương chiếu hậu: Tắt"), 1.4)


func on_btn_lights(bus: Node) -> void:
	if not _top.headlights_on: call_bus(bus, "toggle_headlights")
	elif not _top.high_beam_on: call_bus(bus, "toggle_high_beam")
	else: call_bus(bus, "toggle_headlights")

func on_btn_door_front(bus: Node) -> void:
	if bus != null and is_instance_valid(bus):
		if bus.has_method("toggle_front_door"): bus.call("toggle_front_door")
		elif bus.has_method("toggle_door_front"): bus.call("toggle_door_front")

func on_btn_engine_toggle(bus: Node) -> void:
	if _top == null: return
	if _top.engine_state == GameConstants.EngineState.OFF:
		if _top.is_out_of_fuel or _top.fuel_liters <= 0.05:
			_show_toast(_t("hud_engine_cannot_start_fuel", "Hết dầu diesel! Bấm Cứu Hộ Khẩn Cấp để tiếp dầu"), 2.0); return
		if _top.is_destroyed or _top.integrity_ratio <= 0.01:
			_show_toast(_t("hud_engine_cannot_start_dmg", "Xe hư hỏng nặng (0%)! Bấm Cứu Hộ để sửa khẩn cấp"), 2.0); return
		if bus != null and is_instance_valid(bus) and bus.has_method("start_engine"): bus.call("start_engine")
		else: call_bus(bus, "toggle_engine")
		_show_toast(_t("hud_engine_cranking", "Đang đề máy..."), 1.2)
	elif _top.engine_state == GameConstants.EngineState.RUNNING:
		if bus != null and is_instance_valid(bus) and bus.has_method("stop_engine"): bus.call("stop_engine")
		else: call_bus(bus, "toggle_engine")
		_show_toast(_t("hud_engine_stopped", "Đã tắt động cơ"), 1.4)
	else:
		_show_toast(_t("hud_engine_cranking", "Đang đề máy..."), 0.9)

func on_btn_cruise_toggle(bus: Node) -> void:
	if _top == null: return
	if _top.cruise_active:
		if bus != null and is_instance_valid(bus) and bus.has_method("set_cruise_control"): bus.call("set_cruise_control", false)
		else: call_bus(bus, "toggle_cruise_control")
		_show_toast(_t("hud_cruise_off", "Đã tắt Ga tự động"), 1.3); return
	var eligible: bool = _top.engine_running and _top.gear_label != "P" and _top.gear_label != "N" and _top.gear_label != "R" and absf(_top.speed_kmh) >= GameConstants.CRUISE_MIN_SPEED_KMH - 0.5
	call_bus(bus, "toggle_cruise_control")
	var now_on: bool = _top.cruise_active
	var target: float = _top.cruise_target_kmh
	if bus != null and is_instance_valid(bus):
		if bus.has_method("is_cruise_active"): now_on = bool(bus.call("is_cruise_active"))
		if bus.has_method("get_cruise_target_kmh"): target = float(bus.call("get_cruise_target_kmh"))
	if now_on:
		var disp_t: int = _top.display_speed(target)
		var msg: String = (("Cruise Control: %d mph" if _is_en() else "Ga tự động: %d mph") % disp_t) if _top.is_mph() else (Localization.tf("hud_cruise_on_fmt", [disp_t]) if Localization != null else ("Ga tự động: %d km/h" % disp_t))
		_show_toast(msg, 1.5)
	elif not eligible:
		if _top.is_mph():
			var min_m: int = _top.display_speed(GameConstants.CRUISE_MIN_SPEED_KMH)
			_show_toast(("Drive at least %d mph in forward gear for Cruise" if _is_en() else "Cần chạy tối thiểu %d mph ở số tiến để bật Ga tự động") % min_m, 1.8)
		else:
			_show_toast(_t("hud_cruise_need_speed", "Cần chạy tối thiểu 25 km/h ở số tiến để bật Ga tự động"), 1.8)

func on_btn_cruise_step(delta_kmh: float, bus: Node) -> void:
	call_bus(bus, "adjust_cruise_speed", [delta_kmh])
	if _hud != null and is_instance_valid(_hud) and _hud.has_method("_mark_static_dirty"):
		_hud.call("_mark_static_dirty")

func on_btn_cabin_lights(bus: Node) -> void:
	call_bus(bus, "cycle_cabin_lights")
	var mode: int = (_top.cabin_light_mode + 1) % 3 if _top != null else 0
	if bus != null and is_instance_valid(bus) and bus.has_method("get_cabin_light_mode"):
		mode = clampi(int(bus.call("get_cabin_light_mode")), 0, 2)
	if _top != null: _top.cabin_light_mode = mode
	var key: String = "hud_cabin_light_off"; var fb: String = "Đèn nội thất: Tắt"
	if mode == GameConstants.CabinLightMode.DRIVER_DOME: key = "hud_cabin_light_driver"; fb = "Đèn nội thất: Khoang lái"
	elif mode == GameConstants.CabinLightMode.FULL_CABIN: key = "hud_cabin_light_full"; fb = "Đèn nội thất: Toàn xe"
	_show_toast(_t(key, fb), 1.4)
	if _hud != null and is_instance_valid(_hud) and _hud.has_method("_mark_static_dirty"):
		_hud.call("_mark_static_dirty")

func on_btn_rescue() -> void:
	var need_fuel: bool = _top != null and _top.is_out_of_fuel
	var need_rep: bool = _top != null and _top.is_destroyed
	if _top != null: _top.toast_timer = 0.0
	if EventBus != null:
		if need_fuel or need_rep:
			var kind: String = "both" if (need_fuel and need_rep) else ("refuel" if need_fuel else "repair")
			EventBus.bus_emergency_service_requested.emit(kind)
		else:
			EventBus.sandbox_rescue_requested.emit()
	if _top == null or _top.toast_timer <= 0.05:
		var key: String = "hud_emergency_service_free" if (need_fuel or need_rep) else "hud_rescue_done"
		var fb: String = "Cứu hộ & tiếp dầu/vá xe khẩn cấp hoàn tất" if (need_fuel or need_rep) else "Đã cứu hộ xe về làn an toàn"
		_show_toast(_t(key, fb), 1.8)

func on_btn_telemetry() -> void:
	if ProfileState == null: return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	ProfileState.save_profile()
	if EventBus != null: EventBus.settings_changed.emit()

func _t(key: String, fallback: String) -> String:
	if Localization != null:
		var out: String = Localization.t(key)
		if out != key: return out
	return fallback

func _show_toast(msg: String, duration: float = 1.6) -> void:
	if _hud != null and is_instance_valid(_hud) and _hud.has_method("show_toast"):
		_hud.call("show_toast", msg, duration)

func _is_en() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN


# --- 2-Layer Texture-Sorted Render Orchestration ---

func render_static_layer(canvas: CanvasItem, b: _BatcherScript, f_disp: Font, f_body: Font, blink_time: float, hud_clean_mode: bool) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var user_op: float = clampf(ProfileState.hud_opacity if ProfileState != null else 1.0, 0.35, 1.0)
	var ga: float = (0.50 if hud_clean_mode else 1.0) * user_op
	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(blink_time, 0.84) < 0.42
	var low_air: bool = _top.air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var left_vis: bool = (not hud_clean_mode) or clean_expand_left
	var right_vis: bool = (not hud_clean_mode) or clean_expand_right
	var en: bool = _is_en()

	# Pass 1: Texture-Sorted Sculpted Skins & Borderless Discs
	b.begin_skins()
	_top.queue_static_skins(b, _lay, pressed_btn_id, hud_clean_mode, ga, low_air, blink_fast)
	if _speed_sign != null: _speed_sign.call("queue_static_skins", b, _lay, ga)
	_minimap.queue_static_skins(b, _lay, ga)
	_steering.queue_static_skins(b, _lay, steer_mode, ga, _top.turn_dir, _top.hazard_on, blink_turn)
	_queue_action_skins(b, hud_clean_mode, left_vis, right_vis, blink_turn, blink_fast, ga)
	_pedals.queue_static_skins(b, _lay, ga, _top.gearbox_mode, _top.auto_gear, _top.gear_label)
	b.flush_skinned_bases(canvas)

	# Pass 2: Static Bar Tracks (ui_atlas_tex 1 DC) + Banana-3 Idle Pedal Sprites (2 DC)
	_top.draw_static_bars(canvas, b, _lay, ga)
	_minimap.draw_static_bars(canvas, b, _lay, ga)
	_pedals.draw_static_pedal_sprites(canvas, _lay, ga)

	# Pass 3: ALL Static Retina HD Icons (hud_icons_atlas.png -> 1 SINGLE DRAW CALL!)
	b.flush_atlas_icons(canvas)

	# Pass 4: Optional Static Triangle Array (0 DC in Wheel/Buttons mode!)
	b.begin_static()
	_steering.push_static_vectors(b, _lay, steer_mode, ga)
	b.flush_static(canvas.get_canvas_item())

	# Pass 5: Consecutive Font-Grouped Text (Display Bold -> Body SemiBold)
	_top.draw_static_text_disp(canvas, f_disp, b, _lay, ga)
	_draw_action_text_disp(canvas, f_disp, b, left_vis, right_vis, en, ga)
	_pedals.draw_static_text_disp(canvas, f_disp, b, _lay, ga, _top.gearbox_mode, _top.auto_gear, _top.gear_label)
	_top.draw_static_text_body(canvas, f_body, b, _lay, ga)
	_steering.draw_static_text_body(canvas, f_body, b, _lay, steer_mode, ga, en)


func render_dynamic_layer(dyn_canvas: CanvasItem, b: _BatcherScript, f_disp: Font, f_body: Font, blink_time: float, hud_clean_mode: bool, bus_phys: Node3D) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var user_op: float = clampf(ProfileState.hud_opacity if ProfileState != null else 1.0, 0.35, 1.0)
	var ga: float = (0.50 if hud_clean_mode else 1.0) * user_op
	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var low_air: bool = _top.air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	_top.refresh_banner_scalars(blink_time)

	# Pass 1: Dynamic Telemetry Bars & Pedal Analog Glow Fills (ui_atlas_tex 1 DC)
	_top.draw_dynamic_bars(dyn_canvas, b, _lay, ga, low_air, blink_fast)
	_pedals.draw_dynamic_bars(dyn_canvas, b, _lay, ga)

	# Pass 2: Toast / Warning Banner Glass Card + Pressed Banana-3 Pedals
	b.begin_skins()
	_top.queue_dynamic_skins(b, _lay)
	b.flush_skinned_bases(dyn_canvas)
	_pedals.draw_dynamic_pedal_sprites(dyn_canvas, _lay, ga)

	# Pass 3: Banana-3 Steering Wheel (1 DC)
	_steering.draw_dynamic_wheel_texture(dyn_canvas, _lay, steer_mode, hud_clean_mode, user_op)

	# Pass 4: Dynamic Triangle Array (7-Seg LCD, QCVN Sign, Mini-Map Spline & Bus Arrow, Wheel Arc -> 1 DC)
	b.begin_dynamic()
	_top.push_dynamic_vectors(b, _lay, ga, blink_fast)
	if _speed_sign != null: _speed_sign.call("push_dynamic_vectors", b, _lay, ga, blink_fast)
	_minimap.push_dynamic_vectors(b, _lay, bus_phys, ga)
	_steering.push_dynamic_vectors(b, _lay, steer_mode, ga, sent_horn_active and is_wheel_horn_pressed())
	b.flush_dynamic(dyn_canvas.get_canvas_item())

	# Pass 5: Mini-Map Floating Zoom +/- Discs & HD Icons ABOVE Road Spline
	b.begin_skins()
	_minimap.queue_dynamic_zoom_skins(b, _lay, pressed_btn_id, ga)
	b.flush_skinned_bases(dyn_canvas)
	b.flush_atlas_icons(dyn_canvas)

	# Pass 6: Consecutive Font-Grouped Dynamic Text (Display Bold -> Body SemiBold)
	_top.draw_dynamic_text_disp(dyn_canvas, f_disp, b, _lay, ga, low_air, blink_fast)
	if _speed_sign != null: _speed_sign.call("draw_dynamic_text_disp", dyn_canvas, f_disp, b, _lay, ga)
	_pedals.draw_dynamic_text_disp(dyn_canvas, f_disp, b, _lay, ga)
	_minimap.draw_dynamic_text_body(dyn_canvas, f_body, b, _lay, ga)
	_top.draw_dynamic_text_body(dyn_canvas, f_body, _lay)


func _queue_action_skins(b: _BatcherScript, hud_clean_mode: bool, left_vis: bool, right_vis: bool, blink_turn: bool, blink_fast: bool, ga: float) -> void:
	var c_ga: Color = Color(1.0, 1.0, 1.0, ga)
	var ic_w: Color = b.mod_a(_BatcherScript.COL_WHITE, ga)
	if hud_clean_mode:
		var cl_a: float = maxf(0.45, ga * (1.0 if clean_expand_left else 0.86))
		b.queue_disc(_lay.rect_clean_drawer_left, _BatcherScript.DISC_ACTIVE if clean_expand_left else _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, cl_a))
		b.queue_disc_icon(_lay.rect_clean_drawer_left, "grid_drawer", b.mod_a(_BatcherScript.COL_WHITE, cl_a), false, 0.52)
		if not clean_expand_right:
			var cr_a: float = maxf(0.45, ga * 0.86)
			b.queue_disc(_lay.rect_clean_drawer_right, _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, cr_a))
			b.queue_disc_icon(_lay.rect_clean_drawer_right, "more_dots", b.mod_a(_BatcherScript.COL_WHITE, cr_a), false, 0.56)

	# Safety Auto-Surface: Pulsing Crimson Rescue disc when tipped / stuck / empty / disabled
	var need_rescue: bool = _top.needs_emergency_rescue()
	if need_rescue and _lay.rect_rescue_auto.size.x > 1.0:
		var r_a: float = maxf(0.75, ga)
		b.queue_disc(_lay.rect_rescue_auto, _BatcherScript.DISC_DANGER, Color(1.0, 1.0, 1.0, r_a * (1.0 if blink_fast else 0.78)))
		b.queue_disc_icon(_lay.rect_rescue_auto, "rescue", b.mod_a(_BatcherScript.COL_WHITE, r_a), false, 0.60)

	# Cold-Start Auto-Surface Engine Disc (when engine != RUNNING)
	if _top.engine_state != GameConstants.EngineState.RUNNING and _lay.rect_engine_auto.size.x > 1.0:
		var ea: float = maxf(0.55, ga)
		if _top.engine_state == GameConstants.EngineState.CRANKING:
			b.queue_disc(_lay.rect_engine_auto, _BatcherScript.DISC_ACTIVE, Color(0.42, 1.0, 0.58, ea * (1.0 if blink_fast else 0.84)))
			b.queue_disc_icon(_lay.rect_engine_auto, "play_drive", Color(0.86, 1.0, 0.90, ea), true)
		else:
			var urgent: bool = _top.engine_off_gas_prompt_timer > 0.0
			var eng_a: float = ea * ((1.0 if blink_fast else 0.54) if urgent else 0.95)
			b.queue_disc(_lay.rect_engine_auto, _BatcherScript.DISC_ACTIVE, Color(1.0, 0.96, 0.88, eng_a))
			b.queue_disc_icon(_lay.rect_engine_auto, "play_drive", b.mod_a(_BatcherScript.COL_WHITE, ea), true)

	# Floating Cruise Control Pill (ONLY visible when cruise_active == true)
	if _top.cruise_active and _lay.rect_cruise_pill.size.x > 1.0:
		b.queue_glass_card(_lay.rect_cruise_pill, Color(1.0, 0.95, 0.86, ga))
		if pressed_btn_id == "cruise_minus": b.queue_amber_tile(_lay.rect_cruise_minus, c_ga)
		else: b.queue_glass_card(_lay.rect_cruise_minus, c_ga)
		if pressed_btn_id == "cruise_plus": b.queue_amber_tile(_lay.rect_cruise_plus, c_ga)
		else: b.queue_glass_card(_lay.rect_cruise_plus, c_ga)

	if left_vis:
		if _lay.rect_lights.size.x > 1.0:
			var l_on: bool = _top.headlights_on or _top.high_beam_on
			b.queue_disc(_lay.rect_lights, _BatcherScript.DISC_ACTIVE if l_on else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_lights, "high_beam" if _top.high_beam_on else "headlight", ic_w, l_on)
		if _lay.rect_flash_beam.size.x > 1.0:
			var fl_on: bool = _top.flash_high_beam or sent_flash_active
			b.queue_disc(_lay.rect_flash_beam, _BatcherScript.DISC_ACTIVE if fl_on else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_flash_beam, "high_beam", ic_w if fl_on else b.mod_a(Color(0.84, 0.91, 1.0, 0.96), ga), true)

		var hz_var: int = _BatcherScript.DISC_DANGER if (_top.hazard_on and blink_turn) else (_BatcherScript.DISC_ACTIVE if _top.hazard_on else _BatcherScript.DISC_IDLE)
		b.queue_disc(_lay.rect_hazard, hz_var, Color(1.0, 0.86, 0.84, 0.94 * ga) if (_top.hazard_on and not blink_turn) else c_ga)
		b.queue_disc_icon(_lay.rect_hazard, "hazard", ic_w if _top.hazard_on else b.mod_a(Color(1.0, 0.76, 0.72, 0.96), ga), false, 0.56)

		if horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _lay.rect_horn_btns[hi]
				var h_act: bool = sent_horn_active and (selected_horn_idx == hi)
				var h_sel: bool = (selected_horn_idx == hi)
				b.queue_disc(hr, _BatcherScript.DISC_ACTIVE if h_act else _BatcherScript.DISC_IDLE, Color(1.0, 0.86, 0.64, ga) if (h_sel and not h_act) else c_ga)
				b.queue_disc_icon(hr, "horn", b.mod_a(_BatcherScript.COL_GOLD, ga) if (h_sel and not h_act) else ic_w, true)
			b.queue_disc(_lay.rect_horn_toggle, _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, 0.84 * ga))
			b.queue_disc_icon(_lay.rect_horn_toggle, "turn_left", b.mod_a(_BatcherScript.COL_MUTED, ga), false, 0.56)
		else:
			b.queue_disc(_lay.rect_horn, _BatcherScript.DISC_ACTIVE if sent_horn_active else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_horn, "horn", ic_w, true)
			b.queue_disc(_lay.rect_horn_toggle, _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, 0.84 * ga))
			b.queue_disc_icon(_lay.rect_horn_toggle, "turn_right", b.mod_a(_BatcherScript.COL_MUTED, ga), false, 0.56)

	if right_vis:
		b.queue_disc(_lay.rect_camera, _BatcherScript.DISC_ACTIVE if pressed_btn_id == "camera" else _BatcherScript.DISC_IDLE, c_ga)
		b.queue_disc_icon(_lay.rect_camera, "camera", ic_w, true)
		b.queue_disc(_lay.rect_parking, _BatcherScript.DISC_DANGER if _top.parking_brake else _BatcherScript.DISC_IDLE, c_ga)
		b.queue_disc_icon(_lay.rect_parking, "parking_brake", ic_w, false, 0.60)
		var wp_on: bool = _top.wiper_level > 0
		b.queue_disc(_lay.rect_wiper, _BatcherScript.DISC_ACTIVE if wp_on else _BatcherScript.DISC_IDLE, c_ga)
		b.queue_disc_icon(_lay.rect_wiper, "wiper", ic_w, wp_on)

		b.queue_disc(_lay.rect_cruise_btn, _BatcherScript.DISC_ACTIVE if _top.cruise_active else _BatcherScript.DISC_IDLE, c_ga)
		b.queue_disc_icon(_lay.rect_cruise_btn, "air_gauge", ic_w, true)
		if _lay.rect_door_front.size.x > 1.0:
			b.queue_disc(_lay.rect_door_front, _BatcherScript.DISC_ACTIVE if _top.door_front_open else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_door_front, "door_front", ic_w, false, 0.56)
		b.queue_disc(_lay.rect_more_drawer, _BatcherScript.DISC_ACTIVE if right_drawer_expanded else _BatcherScript.DISC_IDLE, c_ga)
		b.queue_disc_icon(_lay.rect_more_drawer, "more_dots", ic_w, false, 0.58)

		if right_drawer_expanded and _lay.rect_more_drawer_bar.size.x > 1.0:
			b.queue_glass_card(_lay.rect_more_drawer_bar, c_ga)
			var eng_v: int = _BatcherScript.DISC_DANGER if _top.is_destroyed else (_BatcherScript.DISC_ACTIVE if _top.engine_state != GameConstants.EngineState.OFF else _BatcherScript.DISC_IDLE)
			b.queue_disc(_lay.rect_engine_btn, eng_v, c_ga)
			b.queue_disc_icon(_lay.rect_engine_btn, "play_drive", ic_w, true)
			b.queue_disc(_lay.rect_retarder, _BatcherScript.DISC_ACTIVE if _top.retarder_level > 0 else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_retarder, "retarder", ic_w, true)
			b.queue_disc(_lay.rect_cabin_lights, _BatcherScript.DISC_ACTIVE if _top.cabin_light_mode > 0 else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_cabin_lights, "cabin_led", b.mod_a(_BatcherScript.COL_GOLD, ga) if _top.cabin_light_mode > 0 else ic_w, true)
			if _lay.rect_luggage.size.x > 1.0:
				b.queue_disc(_lay.rect_luggage, _BatcherScript.DISC_ACTIVE if _top.luggage_any_open else _BatcherScript.DISC_IDLE, c_ga)
				b.queue_disc_icon(_lay.rect_luggage, "luggage", ic_w, false, 0.56)
			if _lay.rect_kneel.size.x > 1.0:
				b.queue_disc(_lay.rect_kneel, _BatcherScript.DISC_ACTIVE if _top.is_kneeling else _BatcherScript.DISC_IDLE, c_ga)
				b.queue_disc_icon(_lay.rect_kneel, "kneel", ic_w, false, 0.58)
			var mir_on: bool = (ProfileState != null and ProfileState.right_pip_mirror_enabled) if _top.is_cockpit_1p else (ProfileState != null and ProfileState.mirrors_enabled)
			b.queue_disc(_lay.rect_mirror, _BatcherScript.DISC_ACTIVE if mir_on else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_mirror, "mirror", ic_w, false, 0.56)
			var seat_on: bool = is_seat_panel_open() or pressed_btn_id == "seat_adjust"
			b.queue_disc(_lay.rect_seat_adjust, _BatcherScript.DISC_ACTIVE if seat_on else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_seat_adjust, "settings", ic_w, true)
			var r_var: int = _BatcherScript.DISC_DANGER if need_rescue else (_BatcherScript.DISC_ACTIVE if pressed_btn_id == "rescue" else _BatcherScript.DISC_IDLE)
			b.queue_disc(_lay.rect_rescue, r_var, c_ga)
			b.queue_disc_icon(_lay.rect_rescue, "rescue", ic_w, false, 0.58)
			var tlm_on: bool = ProfileState != null and ProfileState.telemetry_overlay_enabled
			b.queue_disc(_lay.rect_telemetry, _BatcherScript.DISC_ACTIVE if tlm_on else _BatcherScript.DISC_IDLE, c_ga)
			b.queue_disc_icon(_lay.rect_telemetry, "telemetry", ic_w, false, 0.56)


func _draw_sub(canvas: CanvasItem, f_disp: Font, r: Rect2, txt: String, fs: int, col: Color = _BatcherScript.COL_WHITE, ga: float = 1.0) -> void:
	if r.size.x > 1.0:
		canvas.draw_string(f_disp, Vector2(r.position.x, r.end.y - 7.0), txt, HORIZONTAL_ALIGNMENT_CENTER, r.size.x, fs, Color(col.r, col.g, col.b, col.a * ga))

func _draw_action_text_disp(canvas: CanvasItem, f_disp: Font, b: _BatcherScript, left_vis: bool, right_vis: bool, is_en: bool, ga: float) -> void:
	var sub_fs: int = 9 if _lay.is_compact_aspect else 10
	if _top.engine_state != GameConstants.EngineState.RUNNING:
		_draw_sub(canvas, f_disp, _lay.rect_engine_auto, "..." if _top.engine_state == GameConstants.EngineState.CRANKING else ("START" if is_en else "ĐỀ"), sub_fs, _BatcherScript.COL_WHITE, maxf(0.55, ga))
	if _top.cruise_active and _lay.rect_cruise_pill.size.x > 1.0:
		var cc_fs: int = 13 if _lay.is_compact_aspect else 14
		var cy: float = _lay.rect_cruise_pill.position.y + _lay.rect_cruise_pill.size.y * 0.5 + float(cc_fs) * 0.36
		canvas.draw_string(f_disp, Vector2(_lay.rect_cruise_minus.position.x, cy), "<", HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_cruise_minus.size.x, cc_fs + 2, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_disp, Vector2(_lay.rect_cruise_plus.position.x, cy), ">", HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_cruise_plus.size.x, cc_fs + 2, b.mod_a(_BatcherScript.COL_WHITE, ga))
		var mid_x: float = _lay.rect_cruise_minus.end.x
		canvas.draw_string(f_disp, Vector2(mid_x, cy), "CC %d" % _top.display_speed(_top.cruise_target_kmh), HORIZONTAL_ALIGNMENT_CENTER, maxf(24.0, _lay.rect_cruise_plus.position.x - mid_x), cc_fs, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))
	if left_vis:
		if _top.headlights_on or _top.high_beam_on:
			_draw_sub(canvas, f_disp, _lay.rect_lights, ("HI" if is_en else "PHA") if _top.high_beam_on else ("LO" if is_en else "COS"), sub_fs, _BatcherScript.COL_WHITE, ga)
		_draw_sub(canvas, f_disp, _lay.rect_flash_beam, "PASS" if is_en else "NHÁY", sub_fs, _BatcherScript.COL_WHITE, ga)
		if horn_row_expanded:
			for hi: int in range(3):
				_draw_sub(canvas, f_disp, _lay.rect_horn_btns[hi], "%d" % (hi + 1), sub_fs + 1, _BatcherScript.COL_GOLD if selected_horn_idx == hi else _BatcherScript.COL_WHITE, ga)
		else:
			_draw_sub(canvas, f_disp, _lay.rect_horn, "%d" % (selected_horn_idx + 1), sub_fs + 1, _BatcherScript.COL_GOLD, ga)
	if right_vis:
		_draw_sub(canvas, f_disp, _lay.rect_camera, _top.get_camera_index_label(_top.camera_mode_id), sub_fs, _BatcherScript.COL_WHITE, ga)
		if _top.wiper_level > 0:
			_draw_sub(canvas, f_disp, _lay.rect_wiper, "W%d" % _top.wiper_level, sub_fs, _BatcherScript.COL_WHITE, ga)
		_draw_sub(canvas, f_disp, _lay.rect_cruise_btn, "CC", sub_fs, _BatcherScript.COL_WHITE if _top.cruise_active else Color(0.86, 0.90, 0.96, 0.96), ga)
		if right_drawer_expanded and _lay.rect_more_drawer_bar.size.x > 1.0:
			_draw_sub(canvas, f_disp, _lay.rect_engine_btn, "..." if _top.engine_state == GameConstants.EngineState.CRANKING else "ENG", sub_fs, _BatcherScript.COL_WHITE, ga)
			_draw_sub(canvas, f_disp, _lay.rect_retarder, "R%d" % _top.retarder_level, sub_fs, _BatcherScript.COL_WHITE if _top.retarder_level > 0 else _BatcherScript.COL_MUTED, ga)
			_draw_sub(canvas, f_disp, _lay.rect_cabin_lights, "L2" if _top.cabin_light_mode == 2 else ("L1" if _top.cabin_light_mode == 1 else "LED"), sub_fs, _BatcherScript.COL_WHITE, ga)
			_draw_sub(canvas, f_disp, _lay.rect_seat_adjust, "1P", sub_fs, _BatcherScript.COL_WHITE, ga)
