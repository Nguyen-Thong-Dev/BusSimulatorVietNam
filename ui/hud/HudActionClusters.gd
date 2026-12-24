extends RefCounted

# Decluttered Left (3-Disc) & Right (2x3 6-Disc + More Utility Drawer) Borderless Glass
# BUSSID Action Clusters, Multi-Touch Routing (DEVICE_ID_EMULATION Guarded), Keyboard
# Shortcuts, 3P Pinch/Wheel Zoom, Seat/Mirror Adjuster & 1P/3P/Cinematic World-Tap (v0.1.19)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")
const _MiniMapScript := preload("res://ui/hud/HudMiniMap2D.gd")
const _SteeringScript := preload("res://ui/hud/HudSteeringControls.gd")
const _PedalsScript := preload("res://ui/hud/HudPedalsGearbox.gd")

const MOUSE_FINGER_ID: int = -100
const TAP_MAX_DIST_PX: float = 10.0
const TAP_MAX_TIME_SEC: float = 0.28
const HORN_IDS: Array[String] = ["horn_1", "horn_2", "horn_3"]

# Bound sibling submodule refs (all nulled in cleanup() on _exit_tree -> zero ref cycles)
var _hud: Control = null
var _lay: _LayoutScript = null
var _top: _TopClusterScript = null
var _minimap: _MiniMapScript = null
var _steering: _SteeringScript = null
var _pedals: _PedalsScript = null

# Decluttered Drawer & Horn Selection State (both secondary drawers closed by default!)
var clean_expand_left: bool = false
var clean_expand_right: bool = false
var horn_row_expanded: bool = false
var right_drawer_expanded: bool = false
var selected_horn_idx: int = 0
var active_horn_id: String = "horn_1"

# Multi-touch, 2-Finger Pinch Zoom & Horn State
var active_fingers: Dictionary = {}
var pressed_btn_id: String = ""
var touch_horn_active: bool = false
var key_horn_active: bool = false
var sent_horn_active: bool = false
var sent_horn_id: String = "horn_1"
var _prev_pinch_dist: float = -1.0


func setup(hud: Control, lay: _LayoutScript, top: _TopClusterScript, minimap: _MiniMapScript, steering: _SteeringScript, pedals: _PedalsScript) -> void:
	_hud = hud; _lay = lay; _top = top; _minimap = minimap; _steering = steering; _pedals = pedals

func cleanup() -> void:
	active_fingers.clear(); pressed_btn_id = ""
	touch_horn_active = false; key_horn_active = false; sent_horn_active = false
	_prev_pinch_dist = -1.0
	_hud = null; _lay = null; _top = null; _minimap = null; _steering = null; _pedals = null

func sync_from_profile() -> void:
	if ProfileState != null:
		selected_horn_idx = clampi(ProfileState.selected_horn_idx, 0, 2)
		active_horn_id = HORN_IDS[selected_horn_idx]

func is_seat_panel_open() -> bool:
	return _hud != null and is_instance_valid(_hud) and _hud.has_method("is_seat_mirror_panel_open") and bool(_hud.call("is_seat_mirror_panel_open"))

func clear_touches(bus: Node, _cam_rig: Node) -> void:
	active_fingers.clear(); pressed_btn_id = ""
	touch_horn_active = false; key_horn_active = false; _prev_pinch_dist = -1.0
	if sent_horn_active:
		emit_horn_state(false, sent_horn_id, bus)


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


func update_horn_and_look(bus: Node, _cam_rig: Node) -> void:
	var prev_key_horn: bool = key_horn_active
	key_horn_active = Input.is_key_pressed(KEY_H)
	if key_horn_active and not prev_key_horn:
		active_horn_id = HORN_IDS[clampi(selected_horn_idx, 0, 2)]

	var desired_horn: bool = touch_horn_active or key_horn_active
	if desired_horn != sent_horn_active or (desired_horn and active_horn_id != sent_horn_id):
		emit_horn_state(desired_horn, active_horn_id, bus)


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
		if mev.pressed and _top.is_chase_3p and (mev.button_index == MOUSE_BUTTON_WHEEL_UP or mev.button_index == MOUSE_BUTTON_WHEEL_DOWN):
			if not _is_point_in_seat_panel(mev.position):
				if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("apply_orbit_zoom"):
					var z_delta: float = -0.85 if mev.button_index == MOUSE_BUTTON_WHEEL_UP else 0.85
					cam_rig.call("apply_orbit_zoom", z_delta)
				vp.set_input_as_handled()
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


func _is_point_in_seat_panel(pos: Vector2) -> bool:
	if _hud == null or not is_instance_valid(_hud):
		return false
	if _hud.has_method("is_point_in_seat_mirror_panel"):
		return bool(_hud.call("is_point_in_seat_mirror_panel", pos))
	if _hud.has_method("get_seat_mirror_panel_rect"):
		var r: Variant = _hud.call("get_seat_mirror_panel_rect")
		if r is Rect2 and (r as Rect2).size.x > 1.0:
			return (r as Rect2).has_point(pos)
	return false


func _on_pointer_down(finger_id: int, pos: Vector2, vp: Viewport, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> void:
	# 0. Floating Live 1P Seat & Mirror Adjuster Panel -> pass through to Control GUI buttons
	if _is_point_in_seat_panel(pos):
		return

	# 1. Top-Left Pause, Eye-Slash & Safety Auto-Surface Tipped Rescue
	if _lay.hit_circle(_lay.rect_pause, pos, 5.0):
		_press_ui_btn(finger_id, "pause", "ui_click")
		# Defer modal open past current input flush (guards mobile DEVICE_ID_EMULATION press-through, SCEN-v0.1.19-P0-01)
		if EventBus != null: EventBus.call_deferred("emit_signal", "request_pause_toggle")
		vp.set_input_as_handled(); return
	if _lay.hit_circle(_lay.rect_eye_clean, pos, 5.0):
		_press_ui_btn(finger_id, "eye_clean")
		_hud.call("_on_btn_toggle_clean_hud")
		vp.set_input_as_handled(); return
	if _top.is_tipped and _lay.hit_circle(_lay.rect_rescue_auto, pos, 5.0):
		_press_ui_btn(finger_id, "rescue", "ui_click")
		on_btn_rescue()
		vp.set_input_as_handled(); return

	# 2. Top-Right Mini-Map Zoom +/- & Mini-Map/Strip/Clock tap absorb
	var map_hit: String = _minimap.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud)
	if not map_hit.is_empty():
		if map_hit != "consumed": pressed_btn_id = map_hit
		vp.set_input_as_handled(); return

	# 3. Clean Mode Left & Right Drawer Expand/Collapse Buttons
	if hud_clean_mode and _lay.hit_circle(_lay.rect_clean_drawer_left, pos, 5.0):
		clean_expand_left = not clean_expand_left; GameTheme.emit_ui_sfx("ui_click")
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout")
		vp.set_input_as_handled(); return
	if hud_clean_mode and (not clean_expand_right) and _lay.hit_circle(_lay.rect_clean_drawer_right, pos, 5.0):
		clean_expand_right = true; GameTheme.emit_ui_sfx("ui_click")
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout")
		vp.set_input_as_handled(); return

	# 4-9. Steering, Turn Signals, Left 3-Disc Stack, Right 6-Disc + More Drawer, Pedals & Shifter
	if _steering.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud, bus, _top.turn_dir, _is_en()):
		vp.set_input_as_handled(); return
	if ((not hud_clean_mode) or clean_expand_left) and _try_hit_left_stack(finger_id, pos, bus):
		vp.set_input_as_handled(); return
	if ((not hud_clean_mode) or clean_expand_right) and _try_hit_right_stack(finger_id, pos, bus, bus_phys, cam_rig, hud_clean_mode):
		vp.set_input_as_handled(); return
	if _pedals.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud, bus, bus_phys, _top, _is_en()):
		vp.set_input_as_handled(); return

	# 10. Non-HUD Viewport Area -> Camera Drag (>10px), 2-Finger 3P Pinch Zoom, or 1P/3P/Cinematic Tap
	active_fingers[finger_id] = {"role": "camera_look", "start_pos": pos, "pos": pos, "start_time_ms": Time.get_ticks_msec(), "drag_dist": 0.0, "dragging": false, "pinched": false}
	var look_ids: Array = _get_camera_look_finger_ids()
	if look_ids.size() >= 2:
		var s0: Dictionary = active_fingers[look_ids[0]] as Dictionary
		var s1: Dictionary = active_fingers[look_ids[1]] as Dictionary
		_prev_pinch_dist = (s0["pos"] as Vector2).distance_to(s1["pos"] as Vector2)
		s0["pinched"] = true; s0["dragging"] = true; s1["pinched"] = true; s1["dragging"] = true


func _press_ui_btn(finger_id: int, btn_id: String, sfx_id: String = "") -> void:
	pressed_btn_id = btn_id
	active_fingers[finger_id] = {"role": "ui_btn"}
	if not sfx_id.is_empty():
		GameTheme.emit_ui_sfx(sfx_id)


func _try_hit_left_stack(finger_id: int, pos: Vector2, bus: Node) -> bool:
	if _lay.hit_circle(_lay.rect_lights, pos):
		_press_ui_btn(finger_id, "lights", "ui_click"); on_btn_lights(bus); return true
	if _lay.hit_circle(_lay.rect_hazard, pos):
		_press_ui_btn(finger_id, "hazard", "ui_click"); call_bus(bus, "toggle_hazard"); return true
	if _lay.hit_circle(_lay.rect_horn_toggle, pos, 5.0):
		horn_row_expanded = not horn_row_expanded; GameTheme.emit_ui_sfx("ui_click")
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout"); return true
	if horn_row_expanded:
		for hi: int in range(3):
			if _lay.hit_circle(_lay.rect_horn_btns[hi], pos):
				_select_and_press_horn(finger_id, hi, bus); return true
	elif _lay.hit_circle(_lay.rect_horn, pos, 5.0):
		_select_and_press_horn(finger_id, selected_horn_idx, bus); return true
	return false


func _try_hit_right_stack(finger_id: int, pos: Vector2, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> bool:
	if _lay.hit_circle(_lay.rect_camera, pos):
		_press_ui_btn(finger_id, "camera", "ui_click"); cycle_camera_mode(bus, cam_rig); return true
	if _lay.hit_circle(_lay.rect_parking, pos):
		_press_ui_btn(finger_id, "parking", "ui_toggle"); call_bus(bus, "toggle_parking_brake"); return true
	if _lay.hit_circle(_lay.rect_wiper, pos):
		_press_ui_btn(finger_id, "wiper", "ui_click"); call_bus(bus, "cycle_wipers"); return true
	if _lay.hit_circle(_lay.rect_retarder, pos):
		_press_ui_btn(finger_id, "retarder", "ui_click"); _pedals.cycle_retarder(bus, bus_phys, _top); return true
	if _lay.hit_circle(_lay.rect_door_front, pos):
		_press_ui_btn(finger_id, "door_front", "ui_click"); on_btn_door_front(bus); return true
	if _lay.hit_circle(_lay.rect_more_drawer, pos):
		GameTheme.emit_ui_sfx("ui_click")
		if hud_clean_mode and clean_expand_right:
			if not right_drawer_expanded: right_drawer_expanded = true
			else: right_drawer_expanded = false; clean_expand_right = false
		else:
			right_drawer_expanded = not right_drawer_expanded
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout"); return true

	if right_drawer_expanded:
		if _lay.hit_circle(_lay.rect_luggage, pos):
			_press_ui_btn(finger_id, "luggage", "ui_click"); call_bus(bus, "cycle_luggage_doors"); return true
		if _lay.hit_circle(_lay.rect_kneel, pos):
			_press_ui_btn(finger_id, "kneel", "ui_click"); call_bus(bus, "toggle_kneeling"); return true
		if _lay.hit_circle(_lay.rect_mirror, pos):
			_press_ui_btn(finger_id, "mirror"); on_btn_mirrors(); return true
		if _lay.hit_circle(_lay.rect_seat_adjust, pos):
			_press_ui_btn(finger_id, "seat_adjust", "ui_click")
			right_drawer_expanded = false
			if _hud != null and _hud.has_method("toggle_seat_mirror_panel"):
				_hud.call_deferred("toggle_seat_mirror_panel")
			elif EventBus != null and EventBus.has_signal("request_seat_mirror_adjuster"):
				EventBus.call_deferred("emit_signal", "request_seat_mirror_adjuster")
			_hud.call("_update_layout"); return true
		if _lay.hit_circle(_lay.rect_rescue, pos):
			_press_ui_btn(finger_id, "rescue", "ui_click"); on_btn_rescue(); return true
		if _lay.hit_circle(_lay.rect_telemetry, pos):
			_press_ui_btn(finger_id, "telemetry", "ui_toggle"); on_btn_telemetry(); return true
		if _lay.rect_more_drawer_bar.has_point(pos):
			active_fingers[finger_id] = {"role": "consumed"}; return true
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
			state["pos"] = pos
			var look_ids: Array = _get_camera_look_finger_ids()
			if look_ids.size() >= 2:
				var s0: Dictionary = active_fingers[look_ids[0]] as Dictionary
				var s1: Dictionary = active_fingers[look_ids[1]] as Dictionary
				s0["pinched"] = true
				s0["dragging"] = true
				s1["pinched"] = true
				s1["dragging"] = true
				var cur_dist: float = (s0["pos"] as Vector2).distance_to(s1["pos"] as Vector2)
				if _prev_pinch_dist > 0.0 and _top.is_chase_3p:
					var delta_px: float = _prev_pinch_dist - cur_dist
					if absf(delta_px) > 0.01 and cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("apply_orbit_zoom"):
						cam_rig.call("apply_orbit_zoom", delta_px * 0.025)
				_prev_pinch_dist = cur_dist
				return
			_prev_pinch_dist = -1.0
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
		"gas":
			if not _has_any_finger_role("gas"):
				_pedals.touch_throttle = 0.0
		"brake":
			if not _has_any_finger_role("brake"):
				_pedals.touch_brake = 0.0
		"camera_look":
			if _get_camera_look_finger_ids().size() < 2:
				_prev_pinch_dist = -1.0
			if not bool(state.get("pinched", false)):
				var drag_dist: float = float(state.get("drag_dist", 0.0))
				var elapsed_sec: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
				if drag_dist <= TAP_MAX_DIST_PX and elapsed_sec < TAP_MAX_TIME_SEC:
					_dispatch_world_tap(pos, vp, bus, cam_rig)


func _dispatch_world_tap(screen_pos: Vector2, vp: Viewport, bus: Node, cam_rig: Node) -> void:
	var rig_ok: bool = (cam_rig != null and is_instance_valid(cam_rig))
	var bus_ok: bool = (bus != null and is_instance_valid(bus))
	var cam: Camera3D = null
	if rig_ok and cam_rig.has_method("get_active_camera"):
		var cam_var: Variant = cam_rig.call("get_active_camera")
		if cam_var is Camera3D:
			cam = cam_var as Camera3D
	if cam == null and vp != null:
		cam = vp.get_camera_3d()

	if _top.is_cockpit_1p:
		if rig_ok and cam_rig.has_method("is_look_off_center") and bool(cam_rig.call("is_look_off_center")):
			if cam_rig.has_method("recenter_look"):
				cam_rig.call("recenter_look")
			return
		if bus_ok and bus.has_method("try_interact_cockpit_screen_pos"):
			bus.call("try_interact_cockpit_screen_pos", screen_pos, cam)
		return
	if _top.is_chase_3p:
		if rig_ok and cam_rig.has_method("is_chase_orbit_off_center") and bool(cam_rig.call("is_chase_orbit_off_center")):
			if cam_rig.has_method("recenter_chase_orbit"):
				cam_rig.call("recenter_chase_orbit")
			return
		if bus_ok and bus.has_method("try_interact_exterior_screen_pos"):
			bus.call("try_interact_exterior_screen_pos", screen_pos, cam)
		return
	if _top.is_cinematic:
		if rig_ok and cam_rig.has_method("next_cinematic_shot"):
			cam_rig.call("next_cinematic_shot")


func _get_camera_look_finger_ids() -> Array:
	var out: Array = []
	for k: Variant in active_fingers.keys():
		if str((active_fingers[k] as Dictionary).get("role", "")) == "camera_look":
			out.append(k)
	return out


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
	elif cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("cycle_camera_mode"):
		cam_rig.call("cycle_camera_mode")
	var mode_id: String = _top.camera_mode_id
	if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("get_camera_mode_id"):
		mode_id = str(cam_rig.call("get_camera_mode_id"))
		_top.apply_camera_mode(mode_id)
	if _hud != null and is_instance_valid(_hud) and _hud.has_method("show_toast"):
		_hud.call("show_toast", _top.get_camera_toast_label(mode_id), 1.6)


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


# --- 2-Layer Texture-Sorted Render Orchestration ---

func render_static_layer(canvas: CanvasItem, b: _BatcherScript, f_disp: Font, f_body: Font, blink_time: float, hud_clean_mode: bool) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var ga: float = 0.50 if hud_clean_mode else 1.0
	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(blink_time, 0.84) < 0.42
	var low_air: bool = _top.air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var left_vis: bool = (not hud_clean_mode) or clean_expand_left
	var right_vis: bool = (not hud_clean_mode) or clean_expand_right
	var en: bool = _is_en()

	# Pass 1: Texture-Sorted Sculpted Skins & Borderless Discs
	b.begin_skins()
	_top.queue_static_skins(b, _lay, pressed_btn_id, hud_clean_mode, ga, low_air, blink_fast)
	_minimap.queue_static_skins(b, _lay, ga)
	_steering.queue_static_skins(b, _lay, steer_mode, ga, _top.turn_dir, _top.hazard_on, blink_turn)
	_queue_action_skins(b, hud_clean_mode, left_vis, right_vis, blink_turn, blink_fast)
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
	_draw_action_text_disp(canvas, f_disp, left_vis, right_vis, en)
	_pedals.draw_static_text_disp(canvas, f_disp, b, _lay, ga, _top.gearbox_mode, _top.auto_gear, _top.gear_label)
	_top.draw_static_text_body(canvas, f_body, b, _lay, ga)
	_steering.draw_static_text_body(canvas, f_body, b, _lay, steer_mode, ga, en)


func render_dynamic_layer(dyn_canvas: CanvasItem, b: _BatcherScript, f_disp: Font, f_body: Font, blink_time: float, hud_clean_mode: bool, bus_phys: Node3D) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var ga: float = 0.50 if hud_clean_mode else 1.0
	var blink_fast: bool = fmod(blink_time, 0.70) < 0.35
	var low_air: bool = _top.air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	_top.refresh_banner_scalars(blink_time)

	# Pass 1: Dynamic Telemetry Bars & Pedal Analog Glow Fills (ui_atlas_tex 1 DC)
	_top.draw_dynamic_bars(dyn_canvas, b, _lay, ga, low_air, blink_fast)
	_pedals.draw_dynamic_bars(dyn_canvas, b, _lay, ga)

	# Pass 2: Toast / Warning Banner Glass Card (0 DC when no banner) + Pressed Banana-3 Pedals
	b.begin_skins()
	_top.queue_dynamic_skins(b, _lay)
	b.flush_skinned_bases(dyn_canvas)
	_pedals.draw_dynamic_pedal_sprites(dyn_canvas, _lay, ga)

	# Pass 3: Banana-3 Steering Wheel (1 DC)
	_steering.draw_dynamic_wheel_texture(dyn_canvas, _lay, steer_mode, hud_clean_mode)

	# Pass 4: Dynamic Triangle Array (7-Seg LCD, Mini-Map Spline & Bus Arrow, Wheel Arc -> 1 DC)
	b.begin_dynamic()
	_top.push_dynamic_vectors(b, _lay, ga)
	_minimap.push_dynamic_vectors(b, _lay, bus_phys, ga)
	_steering.push_dynamic_vectors(b, _lay, steer_mode, ga)
	b.flush_dynamic(dyn_canvas.get_canvas_item())

	# Pass 5: Mini-Map Floating Zoom +/- Discs & HD Icons ABOVE Road Spline
	b.begin_skins()
	_minimap.queue_dynamic_zoom_skins(b, _lay, pressed_btn_id, ga)
	b.flush_skinned_bases(dyn_canvas)
	b.flush_atlas_icons(dyn_canvas)

	# Pass 6: Consecutive Font-Grouped Dynamic Text (Display Bold -> Body SemiBold)
	_top.draw_dynamic_text_disp(dyn_canvas, f_disp, b, _lay, ga, low_air, blink_fast)
	_pedals.draw_dynamic_text_disp(dyn_canvas, f_disp, b, _lay, ga)
	_minimap.draw_dynamic_text_body(dyn_canvas, f_body, b, _lay, ga)
	_top.draw_dynamic_text_body(dyn_canvas, f_body, _lay)


func _queue_action_skins(b: _BatcherScript, hud_clean_mode: bool, left_vis: bool, right_vis: bool, blink_turn: bool, blink_fast: bool) -> void:
	if hud_clean_mode:
		b.queue_disc(_lay.rect_clean_drawer_left, _BatcherScript.DISC_ACTIVE if clean_expand_left else _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, 0.86 if not clean_expand_left else 1.0))
		b.queue_disc_icon(_lay.rect_clean_drawer_left, "grid_drawer", _BatcherScript.COL_WHITE, false, 0.52)
		if not clean_expand_right:
			b.queue_disc(_lay.rect_clean_drawer_right, _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, 0.86))
			b.queue_disc_icon(_lay.rect_clean_drawer_right, "more_dots", _BatcherScript.COL_WHITE, false, 0.56)

	# Safety Auto-Surface: Pulsing Crimson Rescue disc on left edge whenever bus is tipped
	if _top.is_tipped and _lay.rect_rescue_auto.size.x > 1.0:
		var pulse_c: Color = Color(1.0, 1.0, 1.0, 1.0 if blink_fast else 0.78)
		b.queue_disc(_lay.rect_rescue_auto, _BatcherScript.DISC_DANGER, pulse_c)
		b.queue_disc_icon(_lay.rect_rescue_auto, "rescue", _BatcherScript.COL_WHITE, false, 0.60)

	if left_vis:
		if _lay.rect_lights.size.x > 1.0:
			var l_on: bool = _top.headlights_on or _top.high_beam_on
			b.queue_disc(_lay.rect_lights, _BatcherScript.DISC_ACTIVE if l_on else _BatcherScript.DISC_IDLE)
			b.queue_disc_icon(_lay.rect_lights, "high_beam" if _top.high_beam_on else "headlight", _BatcherScript.COL_WHITE, l_on)

		var hz_var: int = _BatcherScript.DISC_DANGER if (_top.hazard_on and blink_turn) else (_BatcherScript.DISC_ACTIVE if _top.hazard_on else _BatcherScript.DISC_IDLE)
		b.queue_disc(_lay.rect_hazard, hz_var, Color(1.0, 0.86, 0.84, 0.94) if (_top.hazard_on and not blink_turn) else Color.WHITE)
		b.queue_disc_icon(_lay.rect_hazard, "hazard", _BatcherScript.COL_WHITE if _top.hazard_on else Color(1.0, 0.76, 0.72, 0.96), false, 0.56)

		if horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _lay.rect_horn_btns[hi]
				var h_act: bool = sent_horn_active and (selected_horn_idx == hi)
				var h_sel: bool = (selected_horn_idx == hi)
				b.queue_disc(hr, _BatcherScript.DISC_ACTIVE if h_act else _BatcherScript.DISC_IDLE, Color(1.0, 0.86, 0.64, 1.0) if (h_sel and not h_act) else Color.WHITE)
				b.queue_disc_icon(hr, "horn", _BatcherScript.COL_GOLD if (h_sel and not h_act) else _BatcherScript.COL_WHITE, true)
			b.queue_disc(_lay.rect_horn_toggle, _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, 0.84))
			b.queue_disc_icon(_lay.rect_horn_toggle, "turn_left", _BatcherScript.COL_MUTED, false, 0.56)
		else:
			b.queue_disc(_lay.rect_horn, _BatcherScript.DISC_ACTIVE if sent_horn_active else _BatcherScript.DISC_IDLE)
			b.queue_disc_icon(_lay.rect_horn, "horn", _BatcherScript.COL_WHITE, true)
			b.queue_disc(_lay.rect_horn_toggle, _BatcherScript.DISC_IDLE, Color(1.0, 1.0, 1.0, 0.84))
			b.queue_disc_icon(_lay.rect_horn_toggle, "turn_right", _BatcherScript.COL_MUTED, false, 0.56)

	if right_vis:
		# Row 1: Camera, Handbrake (!), Wiper
		b.queue_disc(_lay.rect_camera, _BatcherScript.DISC_ACTIVE if pressed_btn_id == "camera" else _BatcherScript.DISC_IDLE)
		b.queue_disc_icon(_lay.rect_camera, "camera", _BatcherScript.COL_WHITE, true)

		b.queue_disc(_lay.rect_parking, _BatcherScript.DISC_DANGER if _top.parking_brake else _BatcherScript.DISC_IDLE)
		b.queue_disc_icon(_lay.rect_parking, "parking_brake", _BatcherScript.COL_WHITE, false, 0.60)

		var wp_on: bool = _top.wiper_level > 0
		b.queue_disc(_lay.rect_wiper, _BatcherScript.DISC_ACTIVE if wp_on else _BatcherScript.DISC_IDLE)
		b.queue_disc_icon(_lay.rect_wiper, "wiper", _BatcherScript.COL_WHITE, wp_on)

		# Row 2: Retarder, Front Door, More (...)
		b.queue_disc(_lay.rect_retarder, _BatcherScript.DISC_ACTIVE if _top.retarder_level > 0 else _BatcherScript.DISC_IDLE)
		b.queue_disc_icon(_lay.rect_retarder, "retarder", _BatcherScript.COL_WHITE, true)

		if _lay.rect_door_front.size.x > 1.0:
			b.queue_disc(_lay.rect_door_front, _BatcherScript.DISC_ACTIVE if _top.door_front_open else _BatcherScript.DISC_IDLE)
			b.queue_disc_icon(_lay.rect_door_front, "door_front", _BatcherScript.COL_WHITE, false, 0.56)

		b.queue_disc(_lay.rect_more_drawer, _BatcherScript.DISC_ACTIVE if right_drawer_expanded else _BatcherScript.DISC_IDLE)
		b.queue_disc_icon(_lay.rect_more_drawer, "more_dots", _BatcherScript.COL_WHITE, false, 0.58)

		# Horizontal More (...) Utility Drawer (Luggage, Kneel, Mirror, Seat/Mirror, Rescue, Telemetry)
		if right_drawer_expanded and _lay.rect_more_drawer_bar.size.x > 1.0:
			b.queue_glass_card(_lay.rect_more_drawer_bar, Color.WHITE)
			if _lay.rect_luggage.size.x > 1.0:
				b.queue_disc(_lay.rect_luggage, _BatcherScript.DISC_ACTIVE if _top.luggage_any_open else _BatcherScript.DISC_IDLE)
				b.queue_disc_icon(_lay.rect_luggage, "luggage", _BatcherScript.COL_WHITE, false, 0.56)
			if _lay.rect_kneel.size.x > 1.0:
				b.queue_disc(_lay.rect_kneel, _BatcherScript.DISC_ACTIVE if _top.is_kneeling else _BatcherScript.DISC_IDLE)
				b.queue_disc_icon(_lay.rect_kneel, "kneel", _BatcherScript.COL_WHITE, false, 0.58)
			var mir_on: bool = (ProfileState != null and ProfileState.right_pip_mirror_enabled) if _top.is_cockpit_1p else (ProfileState != null and ProfileState.mirrors_enabled)
			b.queue_disc(_lay.rect_mirror, _BatcherScript.DISC_ACTIVE if mir_on else _BatcherScript.DISC_IDLE)
			b.queue_disc_icon(_lay.rect_mirror, "mirror", _BatcherScript.COL_WHITE, false, 0.56)
			var seat_on: bool = is_seat_panel_open() or pressed_btn_id == "seat_adjust"
			b.queue_disc(_lay.rect_seat_adjust, _BatcherScript.DISC_ACTIVE if seat_on else _BatcherScript.DISC_IDLE)
			b.queue_disc_icon(_lay.rect_seat_adjust, "settings", _BatcherScript.COL_WHITE, true)
			var r_var: int = _BatcherScript.DISC_DANGER if _top.is_tipped else (_BatcherScript.DISC_ACTIVE if pressed_btn_id == "rescue" else _BatcherScript.DISC_IDLE)
			b.queue_disc(_lay.rect_rescue, r_var)
			b.queue_disc_icon(_lay.rect_rescue, "rescue", _BatcherScript.COL_WHITE, false, 0.58)
			var tlm_on: bool = ProfileState != null and ProfileState.telemetry_overlay_enabled
			b.queue_disc(_lay.rect_telemetry, _BatcherScript.DISC_ACTIVE if tlm_on else _BatcherScript.DISC_IDLE)
			b.queue_disc_icon(_lay.rect_telemetry, "telemetry", _BatcherScript.COL_WHITE, false, 0.56)


func _draw_action_text_disp(canvas: CanvasItem, f_disp: Font, left_vis: bool, right_vis: bool, is_en: bool) -> void:
	var sub_fs: int = 9 if _lay.is_compact_aspect else 10
	var b_off: float = 7.0
	if left_vis:
		if _lay.rect_lights.size.x > 1.0 and (_top.headlights_on or _top.high_beam_on):
			var l_tag: String = ("HI" if is_en else "PHA") if _top.high_beam_on else ("LO" if is_en else "COS")
			canvas.draw_string(f_disp, Vector2(_lay.rect_lights.position.x, _lay.rect_lights.end.y - b_off), l_tag, HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_lights.size.x, sub_fs, _BatcherScript.COL_WHITE)
		if horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _lay.rect_horn_btns[hi]
				canvas.draw_string(f_disp, Vector2(hr.position.x, hr.end.y - b_off), "%d" % (hi + 1), HORIZONTAL_ALIGNMENT_CENTER, hr.size.x, sub_fs + 1, _BatcherScript.COL_GOLD if selected_horn_idx == hi else _BatcherScript.COL_WHITE)
		else:
			canvas.draw_string(f_disp, Vector2(_lay.rect_horn.position.x, _lay.rect_horn.end.y - b_off), "%d" % (selected_horn_idx + 1), HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_horn.size.x, sub_fs + 1, _BatcherScript.COL_GOLD)
	if right_vis:
		canvas.draw_string(f_disp, Vector2(_lay.rect_camera.position.x, _lay.rect_camera.end.y - b_off), _top.get_camera_index_label(_top.camera_mode_id), HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_camera.size.x, sub_fs, _BatcherScript.COL_WHITE)
		if _top.wiper_level > 0:
			canvas.draw_string(f_disp, Vector2(_lay.rect_wiper.position.x, _lay.rect_wiper.end.y - b_off), "W%d" % _top.wiper_level, HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_wiper.size.x, sub_fs, _BatcherScript.COL_WHITE)
		canvas.draw_string(f_disp, Vector2(_lay.rect_retarder.position.x, _lay.rect_retarder.end.y - b_off), "R%d" % _top.retarder_level, HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_retarder.size.x, sub_fs, _BatcherScript.COL_WHITE if _top.retarder_level > 0 else _BatcherScript.COL_MUTED)
		if right_drawer_expanded and _lay.rect_seat_adjust.size.x > 1.0:
			canvas.draw_string(f_disp, Vector2(_lay.rect_seat_adjust.position.x, _lay.rect_seat_adjust.end.y - b_off), "1P", HORIZONTAL_ALIGNMENT_CENTER, _lay.rect_seat_adjust.size.x, sub_fs, _BatcherScript.COL_WHITE)
