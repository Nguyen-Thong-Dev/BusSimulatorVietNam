extends RefCounted

# Left & Right Translucent Circular BUSSID Action Stacks, Multi-Touch Pointer Routing
# (with strict DEVICE_ID_EMULATION suppression), Keyboard Shortcuts, Horn/Quick-Look
# & 1P/Orbit World-Tap Passthrough (v0.1.17)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")
const _MiniMapScript := preload("res://ui/hud/HudMiniMap2D.gd")
const _SteeringScript := preload("res://ui/hud/HudSteeringControls.gd")
const _PedalsScript := preload("res://ui/hud/HudPedalsGearbox.gd")

const MOUSE_FINGER_ID: int = -100
const TAP_MAX_DIST_PX: float = 10.0
const TAP_MAX_TIME_SEC: float = 0.28
const QUICK_LOOK_TAP_SEC: float = 0.22
const HORN_IDS: Array[String] = ["horn_1", "horn_2", "horn_3"]

# Bound sibling submodule refs (all nulled in cleanup() on _exit_tree -> zero ref cycles)
var _hud: Control = null
var _lay: _LayoutScript = null
var _top: _TopClusterScript = null
var _minimap: _MiniMapScript = null
var _steering: _SteeringScript = null
var _pedals: _PedalsScript = null

# Drawer & Horn Selection State
var clean_expand_left: bool = false
var clean_expand_right: bool = false
var horn_row_expanded: bool = true
var right_drawer_expanded: bool = true
var selected_horn_idx: int = 0
var active_horn_id: String = "horn_1"

# Multi-touch & Horn / Quick-Look State
var active_fingers: Dictionary = {}
var pressed_btn_id: String = ""
var touch_horn_active: bool = false
var key_horn_active: bool = false
var sent_horn_active: bool = false
var sent_horn_id: String = "horn_1"

var quick_look_hold_touch: bool = false
var quick_look_hold_key: bool = false
var quick_look_toggled: bool = false
var sent_quick_look_dir: int = 0


func setup(hud: Control, lay: _LayoutScript, top: _TopClusterScript, minimap: _MiniMapScript, steering: _SteeringScript, pedals: _PedalsScript) -> void:
	_hud = hud
	_lay = lay
	_top = top
	_minimap = minimap
	_steering = steering
	_pedals = pedals


func cleanup() -> void:
	active_fingers.clear()
	pressed_btn_id = ""
	touch_horn_active = false
	key_horn_active = false
	sent_horn_active = false
	quick_look_hold_touch = false
	quick_look_hold_key = false
	quick_look_toggled = false
	sent_quick_look_dir = 0
	_hud = null
	_lay = null
	_top = null
	_minimap = null
	_steering = null
	_pedals = null


func sync_from_profile() -> void:
	if ProfileState != null:
		selected_horn_idx = clampi(ProfileState.selected_horn_idx, 0, 2)
		active_horn_id = HORN_IDS[selected_horn_idx]


func clear_touches(bus: Node, cam_rig: Node) -> void:
	active_fingers.clear()
	pressed_btn_id = ""
	touch_horn_active = false
	key_horn_active = false
	quick_look_hold_touch = false
	quick_look_hold_key = false
	quick_look_toggled = false
	if sent_horn_active:
		emit_horn_state(false, sent_horn_id, bus)
	if sent_quick_look_dir != 0:
		sent_quick_look_dir = 0
		if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("set_quick_look"):
			cam_rig.call("set_quick_look", 0)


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


func update_horn_and_look(bus: Node, cam_rig: Node) -> void:
	var prev_key_horn: bool = key_horn_active
	key_horn_active = Input.is_key_pressed(KEY_H)
	if key_horn_active and not prev_key_horn:
		active_horn_id = HORN_IDS[clampi(selected_horn_idx, 0, 2)]
	quick_look_hold_key = Input.is_key_pressed(KEY_TAB)

	var desired_horn: bool = touch_horn_active or key_horn_active
	if desired_horn != sent_horn_active or (desired_horn and active_horn_id != sent_horn_id):
		emit_horn_state(desired_horn, active_horn_id, bus)

	var desired_look: int = 1 if (quick_look_hold_touch or quick_look_hold_key or quick_look_toggled) else 0
	if desired_look != sent_quick_look_dir:
		sent_quick_look_dir = desired_look
		if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("set_quick_look"):
			cam_rig.call("set_quick_look", sent_quick_look_dir)


func handle_input_event(event: InputEvent, vp: Viewport, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> void:
	if event is InputEventScreenTouch:
		var tev: InputEventScreenTouch = event as InputEventScreenTouch
		if tev.pressed:
			_on_pointer_down(tev.index, tev.position, vp, bus, bus_phys, cam_rig, hud_clean_mode)
		else:
			_on_pointer_up(tev.index, tev.position, vp, bus, cam_rig)
		return
	if event is InputEventScreenDrag:
		var dev: InputEventScreenDrag = event as InputEventScreenDrag
		_on_pointer_move(dev.index, dev.position, dev.relative, bus, cam_rig)
		return
	# Guarded desktop Mouse handling -- STRICTLY reject iOS/Android emulated mouse events!
	if event is InputEventMouseButton:
		var mev: InputEventMouseButton = event as InputEventMouseButton
		if mev.device == InputEvent.DEVICE_ID_EMULATION:
			return
		if mev.button_index == MOUSE_BUTTON_LEFT:
			if mev.pressed:
				_on_pointer_down(MOUSE_FINGER_ID, mev.position, vp, bus, bus_phys, cam_rig, hud_clean_mode)
			else:
				_on_pointer_up(MOUSE_FINGER_ID, mev.position, vp, bus, cam_rig)
		return
	if event is InputEventMouseMotion:
		var mmev: InputEventMouseMotion = event as InputEventMouseMotion
		if mmev.device == InputEvent.DEVICE_ID_EMULATION:
			return
		if active_fingers.has(MOUSE_FINGER_ID):
			_on_pointer_move(MOUSE_FINGER_ID, mmev.position, mmev.relative, bus, cam_rig)


func handle_unhandled_key(event: InputEvent, bus: Node, bus_phys: Node3D, cam_rig: Node) -> void:
	if not (event is InputEventKey):
		return
	var kev: InputEventKey = event as InputEventKey
	if not kev.pressed or kev.echo:
		return
	match kev.keycode:
		KEY_SPACE: call_bus(bus, "toggle_parking_brake")
		KEY_C: cycle_camera_mode(bus, cam_rig)
		KEY_O: on_btn_door_front(bus)
		KEY_U: call_bus(bus, "cycle_luggage_doors")
		KEY_N: call_bus(bus, "toggle_kneeling")
		KEY_R: _pedals.step_retarder(1, bus, bus_phys, _top)
		KEY_F: _pedals.step_retarder(-1, bus, bus_phys, _top)
		KEY_B: _pedals.cycle_retarder(bus, bus_phys, _top)
		KEY_T: _pedals.shift_gear_step(1, bus, bus_phys, _top)
		KEY_G: _pedals.shift_gear_step(-1, bus, bus_phys, _top)
		KEY_P: call_bus(bus, "set_auto_gear", [GameConstants.AutoGear.PARK])
		KEY_1: _hud.call("show_toast", _pedals.toggle_gearbox_mode_and_save(bus, _top, _is_en()), 1.5)
		KEY_L: call_bus(bus, "toggle_headlights")
		KEY_K: call_bus(bus, "toggle_high_beam")
		KEY_Q: _steering.toggle_turn_signal(-1, bus, _top.turn_dir)
		KEY_E: _steering.toggle_turn_signal(1, bus, _top.turn_dir)
		KEY_X: call_bus(bus, "toggle_hazard")
		KEY_V: call_bus(bus, "cycle_wipers")
		KEY_Z: _hud.call("_on_btn_toggle_clean_hud")
		KEY_F3: on_btn_telemetry()
		KEY_BACKSPACE: on_btn_rescue()


func _on_pointer_down(finger_id: int, pos: Vector2, vp: Viewport, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> void:
	# 1. Top-Left Pause & Eye-Slash Clean/Ghost HUD Toggle
	if _lay.hit_circle(_lay.rect_pause, pos, 4.0):
		pressed_btn_id = "pause"
		active_fingers[finger_id] = {"role": "ui_btn"}
		GameTheme.emit_ui_sfx("ui_click")
		if EventBus != null:
			EventBus.request_pause_toggle.emit()
		vp.set_input_as_handled()
		return
	if _lay.hit_circle(_lay.rect_eye_clean, pos, 4.0):
		pressed_btn_id = "eye_clean"
		active_fingers[finger_id] = {"role": "ui_btn"}
		_hud.call("_on_btn_toggle_clean_hud")
		vp.set_input_as_handled()
		return

	# 2. Top-Right Mini-Map Zoom +/- & Mini-Map/Strip/Clock tap absorb
	var map_hit: String = _minimap.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud)
	if not map_hit.is_empty():
		if map_hit != "consumed":
			pressed_btn_id = map_hit
		vp.set_input_as_handled()
		return

	# 3. Clean Mode Left & Right Drawer Expand/Collapse Buttons
	if hud_clean_mode and _lay.hit_circle(_lay.rect_clean_drawer_left, pos, 4.0):
		clean_expand_left = not clean_expand_left
		GameTheme.emit_ui_sfx("ui_click")
		active_fingers[finger_id] = {"role": "consumed"}
		_hud.call("_update_layout")
		vp.set_input_as_handled()
		return
	if hud_clean_mode and (not clean_expand_right) and _lay.hit_circle(_lay.rect_clean_drawer_right, pos, 4.0):
		clean_expand_right = true
		GameTheme.emit_ui_sfx("ui_click")
		active_fingers[finger_id] = {"role": "consumed"}
		_hud.call("_update_layout")
		vp.set_input_as_handled()
		return

	# 4 & 5. Steering Controls (Wheel/Buttons/Gyro) + Turn Signal Arrow Pills
	if _steering.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud, bus, _top.turn_dir, _is_en()):
		vp.set_input_as_handled()
		return

	# 6. Left Vertical Circular Action Stack
	if ((not hud_clean_mode) or clean_expand_left) and _try_hit_left_stack(finger_id, pos, bus):
		vp.set_input_as_handled()
		return

	# 7. Right Upper Circular Action Stack
	if ((not hud_clean_mode) or clean_expand_right) and _try_hit_right_stack(finger_id, pos, bus, bus_phys, cam_rig, hud_clean_mode):
		vp.set_input_as_handled()
		return

	# 8 & 9. Analog Swipe Pedals + Gearbox Shifter
	if _pedals.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud, bus, bus_phys, _top, _is_en()):
		vp.set_input_as_handled()
		return

	# 10. Non-HUD Viewport Area -> Camera Drag (>10px) or 1P Cockpit / Orbit Exterior Tap
	active_fingers[finger_id] = {
		"role": "camera_look",
		"start_pos": pos,
		"start_time_ms": Time.get_ticks_msec(),
		"drag_dist": 0.0,
		"dragging": false,
	}


func _press_ui_btn(finger_id: int, btn_id: String, sfx_id: String = "") -> void:
	pressed_btn_id = btn_id
	active_fingers[finger_id] = {"role": "ui_btn"}
	if not sfx_id.is_empty():
		GameTheme.emit_ui_sfx(sfx_id)


func _try_hit_left_stack(finger_id: int, pos: Vector2, bus: Node) -> bool:
	if _lay.hit_circle(_lay.rect_rescue, pos):
		_press_ui_btn(finger_id, "rescue", "ui_click")
		on_btn_rescue()
		return true
	if _lay.hit_circle(_lay.rect_mirror, pos):
		_press_ui_btn(finger_id, "mirror")
		on_btn_mirrors()
		return true
	if _lay.hit_circle(_lay.rect_lights, pos):
		_press_ui_btn(finger_id, "lights", "ui_click")
		on_btn_lights(bus)
		return true
	if _lay.hit_circle(_lay.rect_hazard, pos):
		_press_ui_btn(finger_id, "hazard", "ui_click")
		call_bus(bus, "toggle_hazard")
		return true
	if _lay.hit_circle(_lay.rect_horn_toggle, pos, 4.0):
		horn_row_expanded = not horn_row_expanded
		GameTheme.emit_ui_sfx("ui_click")
		active_fingers[finger_id] = {"role": "consumed"}
		_hud.call("_update_layout")
		return true
	if horn_row_expanded:
		for hi: int in range(3):
			if _lay.hit_circle(_lay.rect_horn_btns[hi], pos):
				_select_and_press_horn(finger_id, hi, bus)
				return true
	elif _lay.hit_circle(_lay.rect_horn, pos, 4.0):
		_select_and_press_horn(finger_id, selected_horn_idx, bus)
		return true
	return false


func _try_hit_right_stack(finger_id: int, pos: Vector2, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> bool:
	if _lay.hit_circle(_lay.rect_camera, pos):
		_press_ui_btn(finger_id, "camera", "ui_click")
		cycle_camera_mode(bus, cam_rig)
		return true
	if _lay.hit_circle(_lay.rect_parking, pos):
		_press_ui_btn(finger_id, "parking", "ui_toggle")
		call_bus(bus, "toggle_parking_brake")
		return true
	if _lay.hit_circle(_lay.rect_wiper, pos):
		_press_ui_btn(finger_id, "wiper", "ui_click")
		call_bus(bus, "cycle_wipers")
		return true
	if _lay.hit_circle(_lay.rect_retarder, pos):
		_press_ui_btn(finger_id, "retarder", "ui_click")
		_pedals.cycle_retarder(bus, bus_phys, _top)
		return true
	if _lay.hit_circle(_lay.rect_door_front, pos):
		_press_ui_btn(finger_id, "door_front", "ui_click")
		on_btn_door_front(bus)
		return true
	if _lay.hit_circle(_lay.rect_luggage, pos):
		_press_ui_btn(finger_id, "luggage", "ui_click")
		call_bus(bus, "cycle_luggage_doors")
		return true
	if _lay.hit_circle(_lay.rect_kneel, pos):
		_press_ui_btn(finger_id, "kneel", "ui_click")
		call_bus(bus, "toggle_kneeling")
		return true
	if _lay.hit_circle(_lay.rect_quick_look, pos):
		active_fingers[finger_id] = {"role": "quick_look", "start_time_ms": Time.get_ticks_msec(), "was_toggled": quick_look_toggled}
		quick_look_hold_touch = true
		return true
	if _lay.hit_circle(_lay.rect_telemetry, pos):
		_press_ui_btn(finger_id, "telemetry", "ui_toggle")
		on_btn_telemetry()
		return true
	if _lay.hit_circle(_lay.rect_right_drawer_toggle, pos):
		GameTheme.emit_ui_sfx("ui_click")
		if hud_clean_mode and clean_expand_right:
			clean_expand_right = false
		else:
			right_drawer_expanded = not right_drawer_expanded
		active_fingers[finger_id] = {"role": "consumed"}
		_hud.call("_update_layout")
		return true
	return false


func _select_and_press_horn(finger_id: int, horn_idx: int, bus: Node) -> void:
	var idx: int = clampi(horn_idx, 0, 2)
	var changed_idx: bool = (selected_horn_idx != idx)
	selected_horn_idx = idx
	active_horn_id = HORN_IDS[idx]
	if ProfileState != null and changed_idx:
		ProfileState.selected_horn_idx = idx
		ProfileState.save_profile()
	active_fingers[finger_id] = {"role": "horn", "horn_idx": idx}
	touch_horn_active = true
	emit_horn_state(true, active_horn_id, bus)
	_hud.call("_mark_static_dirty")


func _on_pointer_move(finger_id: int, pos: Vector2, rel: Vector2, bus: Node, cam_rig: Node) -> void:
	if not active_fingers.has(finger_id):
		return
	var state: Dictionary = active_fingers[finger_id] as Dictionary
	match str(state.get("role", "")):
		"wheel":
			_steering.update_wheel_from_pos(state, pos, _lay.rect_steer_box)
		"gas":
			_pedals.touch_throttle = _pedals.compute_analog_pedal(pos, _lay.rect_gas)
		"brake":
			_pedals.touch_brake = _pedals.compute_analog_pedal(pos, _lay.rect_brake)
		"camera_look":
			var new_dist: float = float(state.get("drag_dist", 0.0)) + rel.length()
			state["drag_dist"] = new_dist
			if new_dist > TAP_MAX_DIST_PX or bool(state.get("dragging", false)):
				state["dragging"] = true
				if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("apply_look_drag"):
					cam_rig.call("apply_look_drag", rel)
				elif bus != null and is_instance_valid(bus) and bus.has_method("add_camera_look_delta"):
					bus.call("add_camera_look_delta", rel)


func _on_pointer_up(finger_id: int, pos: Vector2, vp: Viewport, bus: Node, cam_rig: Node) -> void:
	if not active_fingers.has(finger_id):
		return
	var state: Dictionary = active_fingers[finger_id] as Dictionary
	var role: String = str(state.get("role", ""))
	active_fingers.erase(finger_id)

	match role:
		"ui_btn":
			if not _has_any_finger_role("ui_btn"):
				pressed_btn_id = ""
		"wheel":
			_steering.touch_steer_active = _has_any_finger_role("wheel")
		"steer_l":
			_steering.touch_btn_left = _has_any_finger_role("steer_l")
		"steer_r":
			_steering.touch_btn_right = _has_any_finger_role("steer_r")
		"horn":
			touch_horn_active = _has_any_finger_role("horn")
			if not touch_horn_active and not key_horn_active:
				emit_horn_state(false, sent_horn_id, bus)
		"quick_look":
			quick_look_hold_touch = _has_any_finger_role("quick_look")
			var ql_elapsed: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
			quick_look_toggled = (not bool(state.get("was_toggled", false))) if ql_elapsed < QUICK_LOOK_TAP_SEC else false
		"gas":
			if not _has_any_finger_role("gas"):
				_pedals.touch_throttle = 0.0
		"brake":
			if not _has_any_finger_role("brake"):
				_pedals.touch_brake = 0.0
		"camera_look":
			var drag_dist: float = float(state.get("drag_dist", 0.0))
			var elapsed_sec: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
			if drag_dist <= TAP_MAX_DIST_PX and elapsed_sec < TAP_MAX_TIME_SEC:
				_dispatch_world_tap(pos, vp, bus, cam_rig)


func _dispatch_world_tap(screen_pos: Vector2, vp: Viewport, bus: Node, cam_rig: Node) -> void:
	if bus == null or not is_instance_valid(bus):
		return
	var cam: Camera3D = null
	if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("get_active_camera"):
		var cam_var: Variant = cam_rig.call("get_active_camera")
		if cam_var is Camera3D:
			cam = cam_var as Camera3D
	if cam == null and vp != null:
		cam = vp.get_camera_3d()
	if _top.is_cockpit_1p and bus.has_method("try_interact_cockpit_screen_pos"):
		bus.call("try_interact_cockpit_screen_pos", screen_pos, cam)
	elif _top.is_orbit_cam and bus.has_method("try_interact_exterior_screen_pos"):
		bus.call("try_interact_exterior_screen_pos", screen_pos, cam)


func _has_any_finger_role(role_name: String) -> bool:
	for k: Variant in active_fingers.keys():
		if str((active_fingers[k] as Dictionary).get("role", "")) == role_name:
			return true
	return false


func call_bus(bus: Node, method_name: String, args: Array = []) -> void:
	if bus != null and is_instance_valid(bus) and bus.has_method(method_name):
		bus.callv(method_name, args)


func cycle_camera_mode(bus: Node, cam_rig: Node) -> void:
	if bus != null and is_instance_valid(bus) and bus.has_method("cycle_camera_mode"):
		bus.call("cycle_camera_mode")
		return
	if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("cycle_camera_mode"):
		cam_rig.call("cycle_camera_mode")


func on_btn_mirrors() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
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
		if EventBus != null:
			EventBus.settings_changed.emit()
		var p_on: bool = ProfileState.right_pip_mirror_enabled
		_hud.call("show_toast", ("Right PiP Mirror: ON" if p_on else "Right PiP Mirror: OFF") if en else ("Gương phụ PiP: Bật" if p_on else "Gương phụ PiP: Tắt"), 1.4)
	else:
		ProfileState.mirrors_enabled = not ProfileState.mirrors_enabled
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.settings_changed.emit()
		var m_on: bool = ProfileState.mirrors_enabled
		_hud.call("show_toast", ("Side Mirrors: ON" if m_on else "Side Mirrors: OFF") if en else ("Gương chiếu hậu: Bật" if m_on else "Gương chiếu hậu: Tắt"), 1.4)


func on_btn_lights(bus: Node) -> void:
	if not _top.headlights_on:
		call_bus(bus, "toggle_headlights")
	elif not _top.high_beam_on:
		call_bus(bus, "toggle_high_beam")
	else:
		call_bus(bus, "toggle_headlights")


func on_btn_door_front(bus: Node) -> void:
	if bus != null and is_instance_valid(bus):
		if bus.has_method("toggle_front_door"):
			bus.call("toggle_front_door")
		elif bus.has_method("toggle_door_front"):
			bus.call("toggle_door_front")


func on_btn_rescue() -> void:
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	var msg: String = "Đã cứu hộ xe về làn an toàn"
	if Localization != null:
		var out: String = Localization.t("hud_rescue_done")
		if out != "hud_rescue_done":
			msg = out
	_hud.call("show_toast", msg, 1.5)


func on_btn_telemetry() -> void:
	if ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


func _is_en() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN


# --- 2-Layer 3-Pass Render Orchestration & Circular BUSSID Action Stacks ---

func render_static_layer(canvas: CanvasItem, b: _BatcherScript, f_disp: Font, f_body: Font, blink_time: float, hud_clean_mode: bool) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var ga: float = 0.50 if hud_clean_mode else 1.0
	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(blink_time, 0.84) < 0.42
	var low_air: bool = _top.air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var left_vis: bool = (not hud_clean_mode) or clean_expand_left
	var right_vis: bool = (not hud_clean_mode) or clean_expand_right
	var en: bool = _is_en()

	# Pass 1: Consecutive SDF Atlas Rects & Circles (1 Batched Draw Call)
	_top.draw_static_atlas(canvas, b, _lay, pressed_btn_id, hud_clean_mode, ga, low_air, blink_fast)
	_minimap.draw_static_atlas(canvas, b, _lay, ga)
	_steering.draw_static_atlas(canvas, b, _lay, steer_mode, ga, _top.turn_dir, _top.hazard_on, blink_turn)
	draw_static_atlas(canvas, b, hud_clean_mode, left_vis, right_vis, blink_turn)
	_pedals.draw_static_atlas(canvas, b, _lay, ga, _top.gearbox_mode, _top.auto_gear)

	# Pass 2: Single Triangle Array Flush (1 Batched Draw Call)
	b.begin_static()
	_top.push_static_vectors(b, _lay, hud_clean_mode, ga)
	_steering.push_static_vectors(b, _lay, steer_mode, ga, _top.turn_dir, _top.hazard_on, blink_turn)
	push_static_vectors(b, hud_clean_mode, left_vis, right_vis)
	_pedals.push_static_vectors(b, _lay, ga, _top.gearbox_mode)
	b.flush_static(canvas.get_canvas_item())

	# Pass 3: Consecutive Font-Grouped Text (Display Bold -> Body SemiBold)
	_top.draw_static_text_disp(canvas, f_disp, b, _lay, ga)
	draw_static_text_disp(canvas, f_disp, left_vis, right_vis, en)
	_pedals.draw_static_text_disp(canvas, f_disp, b, _lay, ga, en, _top.gearbox_mode, _top.auto_gear, _top.gear_label)
	_top.draw_static_text_body(canvas, f_body, b, _lay, ga)
	_steering.draw_static_text_body(canvas, f_body, b, _lay, steer_mode, ga, en)


func render_dynamic_layer(dyn_canvas: CanvasItem, b: _BatcherScript, f_disp: Font, f_body: Font, blink_time: float, hud_clean_mode: bool, bus_phys: Node3D) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var ga: float = 0.50 if hud_clean_mode else 1.0
	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var low_air: bool = _top.air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var en: bool = _is_en()
	_top.refresh_banner_scalars(blink_time)

	# Pass 1: Dynamic Atlas Bars & Banner + Pass 1b: Banana-3 Steering Wheel (1 DC)
	_top.draw_dynamic_atlas(dyn_canvas, b, _lay, ga, low_air, blink_fast)
	_pedals.draw_dynamic_atlas(dyn_canvas, b, _lay, ga)
	_steering.draw_dynamic_wheel_texture(dyn_canvas, _lay, steer_mode, hud_clean_mode)

	# Pass 2: Dynamic Single Triangle Array Flush (7-Seg LCD, Mini-Map Spline, Wheel Arc, Treads)
	b.begin_dynamic()
	_top.push_dynamic_vectors(b, _lay, ga)
	_minimap.push_dynamic_vectors(b, _lay, bus_phys, pressed_btn_id, ga)
	_steering.push_dynamic_vectors(b, _lay, steer_mode, ga)
	_pedals.push_dynamic_vectors(b, _lay, ga)
	b.flush_dynamic(dyn_canvas.get_canvas_item())

	# Pass 3: Consecutive Font-Grouped Dynamic Text (Display Bold -> Body SemiBold)
	_top.draw_dynamic_text_disp(dyn_canvas, f_disp, b, _lay, ga, low_air, blink_fast)
	_pedals.draw_dynamic_text_disp(dyn_canvas, f_disp, b, _lay, ga, en)
	_minimap.draw_dynamic_text_body(dyn_canvas, f_body, b, _lay, ga)
	_top.draw_dynamic_text_body(dyn_canvas, f_body, _lay)


func draw_static_atlas(canvas: CanvasItem, b: _BatcherScript, hud_clean_mode: bool, left_vis: bool, right_vis: bool, blink_turn: bool) -> void:
	if hud_clean_mode:
		b.draw_circle_btn_on(canvas, _lay.rect_clean_drawer_left, _BatcherScript.COL_AMBER if clean_expand_left else b.mod_a(_BatcherScript.COL_CHARCOAL_BG, 0.72), _BatcherScript.COL_AMBER_HI if clean_expand_left else b.mod_a(_BatcherScript.COL_RIM_IDLE, 0.75), clean_expand_left)
		if not clean_expand_right:
			b.draw_circle_btn_on(canvas, _lay.rect_clean_drawer_right, b.mod_a(_BatcherScript.COL_CHARCOAL_BG, 0.72), b.mod_a(_BatcherScript.COL_RIM_IDLE, 0.75), false)

	if left_vis:
		var resc_on: bool = (pressed_btn_id == "rescue") or _top.is_tipped
		b.draw_circle_btn_on(canvas, _lay.rect_rescue, _BatcherScript.COL_CRIMSON if _top.is_tipped else (_BatcherScript.COL_AMBER if resc_on else _BatcherScript.COL_CHARCOAL_BG), _BatcherScript.COL_CRIMSON_HI if _top.is_tipped else (_BatcherScript.COL_AMBER_HI if resc_on else _BatcherScript.COL_RIM_IDLE), resc_on)
		var mir_on: bool = (ProfileState != null and ProfileState.right_pip_mirror_enabled) if _top.is_cockpit_1p else (ProfileState != null and ProfileState.mirrors_enabled)
		b.draw_circle_btn_on(canvas, _lay.rect_mirror, _BatcherScript.COL_AMBER if mir_on else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if mir_on else _BatcherScript.COL_RIM_IDLE, mir_on)
		if _lay.rect_lights.size.x > 1.0:
			var l_on: bool = _top.headlights_on or _top.high_beam_on
			b.draw_circle_btn_on(canvas, _lay.rect_lights, _BatcherScript.COL_AMBER_HI if _top.high_beam_on else (_BatcherScript.COL_AMBER if _top.headlights_on else _BatcherScript.COL_CHARCOAL_BG), _BatcherScript.COL_AMBER_HI if l_on else _BatcherScript.COL_RIM_IDLE, l_on)
		b.draw_circle_btn_on(canvas, _lay.rect_hazard, _BatcherScript.COL_CRIMSON if (_top.hazard_on and blink_turn) else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_CRIMSON_HI if _top.hazard_on else _BatcherScript.COL_RIM_IDLE, _top.hazard_on)
		if horn_row_expanded:
			for hi: int in range(3):
				var h_act: bool = sent_horn_active and (selected_horn_idx == hi)
				var h_sel: bool = (selected_horn_idx == hi)
				b.draw_circle_btn_on(canvas, _lay.rect_horn_btns[hi], _BatcherScript.COL_AMBER if h_act else (Color(0.24, 0.16, 0.06, 0.84) if h_sel else _BatcherScript.COL_CHARCOAL_BG), _BatcherScript.COL_AMBER_HI if (h_act or h_sel) else _BatcherScript.COL_RIM_IDLE, h_act or h_sel)
		else:
			b.draw_circle_btn_on(canvas, _lay.rect_horn, _BatcherScript.COL_AMBER if sent_horn_active else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if sent_horn_active else _BatcherScript.COL_RIM_IDLE, sent_horn_active)
		b.draw_circle_btn_on(canvas, _lay.rect_horn_toggle, Color(0.10, 0.12, 0.15, 0.72), _BatcherScript.COL_RIM_SUBTLE, false)

	if right_vis:
		var cam_on: bool = (pressed_btn_id == "camera")
		b.draw_circle_btn_on(canvas, _lay.rect_camera, _BatcherScript.COL_AMBER if cam_on else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if cam_on else _BatcherScript.COL_RIM_IDLE, cam_on)
		b.draw_circle_btn_on(canvas, _lay.rect_parking, _BatcherScript.COL_CRIMSON if _top.parking_brake else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_CRIMSON_HI if _top.parking_brake else _BatcherScript.COL_RIM_IDLE, _top.parking_brake)
		b.draw_circle_btn_on(canvas, _lay.rect_wiper, _BatcherScript.COL_AMBER if _top.wiper_level > 0 else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if _top.wiper_level > 0 else _BatcherScript.COL_RIM_IDLE, _top.wiper_level > 0)
		b.draw_circle_btn_on(canvas, _lay.rect_retarder, _BatcherScript.COL_AMBER if _top.retarder_level > 0 else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if _top.retarder_level > 0 else _BatcherScript.COL_RIM_IDLE, _top.retarder_level > 0)
		if _lay.rect_door_front.size.x > 1.0:
			b.draw_circle_btn_on(canvas, _lay.rect_door_front, _BatcherScript.COL_AMBER if _top.door_front_open else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if _top.door_front_open else _BatcherScript.COL_RIM_IDLE, _top.door_front_open)
		if _lay.rect_luggage.size.x > 1.0:
			b.draw_circle_btn_on(canvas, _lay.rect_luggage, _BatcherScript.COL_AMBER if _top.luggage_any_open else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if _top.luggage_any_open else _BatcherScript.COL_RIM_IDLE, _top.luggage_any_open)
		if _lay.rect_kneel.size.x > 1.0:
			b.draw_circle_btn_on(canvas, _lay.rect_kneel, _BatcherScript.COL_AMBER if _top.is_kneeling else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if _top.is_kneeling else _BatcherScript.COL_RIM_IDLE, _top.is_kneeling)
		if _lay.rect_quick_look.size.x > 1.0:
			var ql_on: bool = (sent_quick_look_dir != 0)
			b.draw_circle_btn_on(canvas, _lay.rect_quick_look, _BatcherScript.COL_AMBER if ql_on else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if ql_on else _BatcherScript.COL_RIM_IDLE, ql_on)
		var tlm_on: bool = ProfileState != null and ProfileState.telemetry_overlay_enabled
		b.draw_circle_btn_on(canvas, _lay.rect_telemetry, _BatcherScript.COL_AMBER if tlm_on else _BatcherScript.COL_CHARCOAL_BG, _BatcherScript.COL_AMBER_HI if tlm_on else _BatcherScript.COL_RIM_IDLE, tlm_on)
		b.draw_circle_btn_on(canvas, _lay.rect_right_drawer_toggle, Color(0.10, 0.12, 0.15, 0.74), _BatcherScript.COL_RIM_SUBTLE, false)


func push_static_vectors(b: _BatcherScript, hud_clean_mode: bool, left_vis: bool, right_vis: bool) -> void:
	if hud_clean_mode:
		b.push_icon(_lay.rect_clean_drawer_left.grow(-9.0), "grid_drawer", _BatcherScript.COL_WHITE, 1.0)
		if not clean_expand_right:
			b.push_icon(_lay.rect_clean_drawer_right.grow(-9.0), "dots_drawer", _BatcherScript.COL_WHITE, 1.0)
	if left_vis:
		b.push_icon(_lay.rect_rescue.grow(-8.0), "rescue", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(_lay.rect_mirror.grow(-8.0), "mirror", _BatcherScript.COL_WHITE, 1.0)
		if _lay.rect_lights.size.x > 1.0:
			var l_pad: Rect2 = Rect2(_lay.rect_lights.position.x + 8.0, _lay.rect_lights.position.y + 5.0, _lay.rect_lights.size.x - 16.0, _lay.rect_lights.size.y - 16.0) if (_top.headlights_on or _top.high_beam_on) else _lay.rect_lights.grow(-8.0)
			b.push_icon(l_pad, "high_beam" if _top.high_beam_on else "headlight", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(_lay.rect_hazard.grow(-8.0), "hazard", _BatcherScript.COL_WHITE if _top.hazard_on else Color(0.98, 0.72, 0.68, 0.95), 1.0)
		if horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _lay.rect_horn_btns[hi]
				b.push_icon(Rect2(hr.position.x + 8.0, hr.position.y + 5.0, hr.size.x - 16.0, hr.size.y - 17.0), "horn", _BatcherScript.COL_WHITE, 1.0)
			b.push_icon(_lay.rect_horn_toggle.grow(-7.0), "chevron_left", _BatcherScript.COL_MUTED, 1.0)
		else:
			b.push_icon(Rect2(_lay.rect_horn.position.x + 8.0, _lay.rect_horn.position.y + 5.0, _lay.rect_horn.size.x - 16.0, _lay.rect_horn.size.y - 17.0), "horn", _BatcherScript.COL_WHITE, 1.0)
			b.push_icon(_lay.rect_horn_toggle.grow(-7.0), "chevron_right", _BatcherScript.COL_MUTED, 1.0)
	if right_vis:
		b.push_icon(Rect2(_lay.rect_camera.position.x + 8.0, _lay.rect_camera.position.y + 5.0, _lay.rect_camera.size.x - 16.0, _lay.rect_camera.size.y - 16.0), "camera", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(_lay.rect_parking.grow(-8.0), "parking_brake", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(Rect2(_lay.rect_wiper.position.x + 8.0, _lay.rect_wiper.position.y + 5.0, _lay.rect_wiper.size.x - 16.0, _lay.rect_wiper.size.y - 16.0) if _top.wiper_level > 0 else _lay.rect_wiper.grow(-8.0), "wiper", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(Rect2(_lay.rect_retarder.position.x + 8.0, _lay.rect_retarder.position.y + 5.0, _lay.rect_retarder.size.x - 16.0, _lay.rect_retarder.size.y - 16.0), "retarder", _BatcherScript.COL_WHITE, 1.0)
		if _lay.rect_door_front.size.x > 1.0:
			b.push_icon(_lay.rect_door_front.grow(-8.0), "door_front", _BatcherScript.COL_WHITE, 1.0)
		if _lay.rect_luggage.size.x > 1.0:
			b.push_icon(_lay.rect_luggage.grow(-8.0), "luggage", _BatcherScript.COL_WHITE, 1.0)
		if _lay.rect_kneel.size.x > 1.0:
			b.push_icon(_lay.rect_kneel.grow(-8.0), "kneel", _BatcherScript.COL_WHITE, 1.0)
		if _lay.rect_quick_look.size.x > 1.0:
			b.push_icon(_lay.rect_quick_look.grow(-8.0), "quick_look", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(_lay.rect_telemetry.grow(-8.0), "telemetry", _BatcherScript.COL_WHITE, 1.0)
		b.push_icon(_lay.rect_right_drawer_toggle.grow(-10.0), "chevron_right" if (right_drawer_expanded or (hud_clean_mode and clean_expand_right)) else "chevron_left", _BatcherScript.COL_MUTED, 1.0)


func draw_static_text_disp(canvas: CanvasItem, f_disp: Font, left_vis: bool, right_vis: bool, is_en: bool) -> void:
	if left_vis:
		if _lay.rect_lights.size.x > 1.0 and (_top.headlights_on or _top.high_beam_on):
			var l_tag: String = ("HI" if is_en else "PHA") if _top.high_beam_on else ("LO" if is_en else "COS")
			canvas.draw_string(f_disp, Vector2(_lay.rect_lights.position.x, _lay.rect_lights.end.y - 4.0), l_tag, HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_lights.size.x, 8, _BatcherScript.COL_WHITE)
		if horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _lay.rect_horn_btns[hi]
				canvas.draw_string(f_disp, Vector2(hr.position.x, hr.end.y - 4.0), "%d" % (hi + 1), HORIZONTAL_ALIGNMENT_CENTER, hr.size.x, 10, _BatcherScript.COL_GOLD if selected_horn_idx == hi else _BatcherScript.COL_WHITE)
		else:
			canvas.draw_string(f_disp, Vector2(_lay.rect_horn.position.x, _lay.rect_horn.end.y - 4.0), "%d" % (selected_horn_idx + 1), HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_horn.size.x, 10, _BatcherScript.COL_GOLD)
	if right_vis:
		canvas.draw_string(f_disp, Vector2(_lay.rect_camera.position.x, _lay.rect_camera.end.y - 4.0), _top.get_camera_index_label(_top.camera_mode_id), HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_camera.size.x, 9, _BatcherScript.COL_WHITE)
		if _top.wiper_level > 0:
			canvas.draw_string(f_disp, Vector2(_lay.rect_wiper.position.x, _lay.rect_wiper.end.y - 4.0), "W%d" % _top.wiper_level, HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_wiper.size.x, 8, _BatcherScript.COL_WHITE)
		canvas.draw_string(f_disp, Vector2(_lay.rect_retarder.position.x, _lay.rect_retarder.end.y - 4.0), "R%d" % _top.retarder_level, HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_retarder.size.x, 9, _BatcherScript.COL_WHITE if _top.retarder_level > 0 else _BatcherScript.COL_MUTED)
