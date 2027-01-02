extends RefCounted

# DrivingHUD Multi-Touch, Mouse (DEVICE_ID_EMULATION Guarded), Keyboard Shortcuts,
# 2D/3D Steering Wheel Center-Hub Horn, 2-Finger 3P Pinch Zoom, Hold-to-Flash High Beam
# & 1P/3P/Cinematic World-Tap Router (v0.1.27)

const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")
const _MiniMapScript := preload("res://ui/hud/HudMiniMap2D.gd")
const _SteeringScript := preload("res://ui/hud/HudSteeringControls.gd")
const _PedalsScript := preload("res://ui/hud/HudPedalsGearbox.gd")

const MOUSE_FINGER_ID: int = -100
const TAP_MAX_DIST_PX: float = 10.0
const TAP_MAX_TIME_SEC: float = 0.28
const HORN_IDS: Array[String] = ["horn_1", "horn_2", "horn_3"]

# Bound sibling submodule refs (_actions_ref is a WeakRef -> zero ref cycles even without cleanup())
var _actions_ref: WeakRef = null
var _hud: Control = null
var _lay: _LayoutScript = null
var _top: _TopClusterScript = null
var _minimap: _MiniMapScript = null
var _steering: _SteeringScript = null
var _pedals: _PedalsScript = null

# Active multi-touch, 2-finger pinch, horn & hold-to-flash tracking
var active_fingers: Dictionary = {}
var touch_horn_active: bool = false
var key_horn_active: bool = false
var touch_flash_active: bool = false
var key_flash_active: bool = false
var _event_key_j_active: bool = false
var _prev_pinch_dist: float = -1.0


func _get_actions() -> RefCounted:
	if _actions_ref == null:
		return null
	var obj: Object = _actions_ref.get_ref()
	return obj as RefCounted if obj is RefCounted else null


func setup(actions_ref: RefCounted, hud: Control, lay: _LayoutScript, top: _TopClusterScript, minimap: _MiniMapScript, steering: _SteeringScript, pedals: _PedalsScript) -> void:
	_actions_ref = weakref(actions_ref) if actions_ref != null else null
	_hud = hud; _lay = lay; _top = top
	_minimap = minimap; _steering = steering; _pedals = pedals

func cleanup() -> void:
	active_fingers.clear()
	touch_horn_active = false; key_horn_active = false
	touch_flash_active = false; key_flash_active = false; _event_key_j_active = false; _prev_pinch_dist = -1.0
	_actions_ref = null; _hud = null; _lay = null; _top = null; _minimap = null; _steering = null; _pedals = null

func clear_touches(bus: Node) -> void:
	active_fingers.clear()
	touch_horn_active = false; key_horn_active = false
	touch_flash_active = false; key_flash_active = false; _event_key_j_active = false; _prev_pinch_dist = -1.0
	var act: RefCounted = _get_actions()
	if act != null:
		act.set("pressed_btn_id", "")
		if bool(act.get("sent_horn_active")): act.call("emit_horn_state", false, str(act.get("sent_horn_id")), bus)
		if bool(act.get("sent_flash_active")): act.call("emit_flash_beam_state", false, bus)

func update_continuous_inputs(bus: Node, _cam_rig: Node) -> void:
	var act: RefCounted = _get_actions()
	if act == null: return
	var dev_kb: bool = GameConstants.allow_dev_desktop_input()
	var prev_key_horn: bool = key_horn_active
	key_horn_active = dev_kb and Input.is_key_pressed(KEY_H)
	if key_horn_active and not prev_key_horn:
		var k_idx: int = _resolve_active_horn_idx(act)
		act.set("selected_horn_idx", k_idx)
		act.set("active_horn_id", HORN_IDS[k_idx])
	var desired_horn: bool = touch_horn_active or key_horn_active
	var cur_horn_id: String = str(act.get("active_horn_id"))
	if desired_horn != bool(act.get("sent_horn_active")) or (desired_horn and cur_horn_id != str(act.get("sent_horn_id"))):
		act.call("emit_horn_state", desired_horn, cur_horn_id, bus)

	key_flash_active = dev_kb and (_event_key_j_active or Input.is_key_pressed(KEY_J))
	var desired_flash: bool = touch_flash_active or key_flash_active
	if desired_flash != bool(act.get("sent_flash_active")):
		act.call("emit_flash_beam_state", desired_flash, bus)
		if _hud != null and is_instance_valid(_hud) and _hud.has_method("_mark_static_dirty"): _hud.call("_mark_static_dirty")

	if _top != null and _pedals != null:
		var pressing_gas: bool = (_pedals.final_throttle > 0.05) or (_pedals.touch_throttle > 0.05) or (dev_kb and (Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)))
		if pressing_gas:
			if _top.engine_state == GameConstants.EngineState.OFF:
				_top.trigger_engine_off_gas_prompt(_hud)
			elif _top.engine_running and (_top.parking_brake or _top.gear_label == "P" or _top.gear_label == "N"):
				if _hud != null and is_instance_valid(_hud) and _hud.has_method("notify_gas_while_immobile"):
					_hud.call("notify_gas_while_immobile")


func handle_input_event(event: InputEvent, vp: Viewport, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> void:
	if event is InputEventScreenTouch:
		var tev: InputEventScreenTouch = event as InputEventScreenTouch
		if tev.pressed: _on_pointer_down(tev.index, tev.position, vp, bus, bus_phys, cam_rig, hud_clean_mode)
		else: _on_pointer_up(tev.index, tev.position, vp, bus, cam_rig)
		return
	if event is InputEventScreenDrag:
		var dev: InputEventScreenDrag = event as InputEventScreenDrag
		_on_pointer_move(dev.index, dev.position, dev.relative, bus, cam_rig); return
	if not GameConstants.allow_dev_desktop_input(): return
	if event is InputEventKey:
		var kev: InputEventKey = event as InputEventKey
		if kev.keycode == KEY_J and not kev.echo:
			_event_key_j_active = kev.pressed
			key_flash_active = _event_key_j_active or Input.is_key_pressed(KEY_J)
			var act: RefCounted = _get_actions()
			if act != null: act.call("emit_flash_beam_state", touch_flash_active or key_flash_active, bus)
			if _hud != null and is_instance_valid(_hud) and _hud.has_method("_mark_static_dirty"): _hud.call("_mark_static_dirty")
			if vp != null: vp.set_input_as_handled()
		return
	# Guarded dev-desktop Mouse handling -- STRICTLY reject iOS/Android emulated mouse events!
	if event is InputEventMouseButton:
		var mev: InputEventMouseButton = event as InputEventMouseButton
		if mev.device == InputEvent.DEVICE_ID_EMULATION: return
		if mev.pressed and _top.is_chase_3p and (mev.button_index == MOUSE_BUTTON_WHEEL_UP or mev.button_index == MOUSE_BUTTON_WHEEL_DOWN):
			if not _is_point_in_seat_panel(mev.position):
				if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("apply_orbit_zoom"):
					cam_rig.call("apply_orbit_zoom", -0.85 if mev.button_index == MOUSE_BUTTON_WHEEL_UP else 0.85)
				vp.set_input_as_handled()
			return
		if mev.button_index == MOUSE_BUTTON_LEFT:
			if mev.pressed: _on_pointer_down(MOUSE_FINGER_ID, mev.position, vp, bus, bus_phys, cam_rig, hud_clean_mode)
			else: _on_pointer_up(MOUSE_FINGER_ID, mev.position, vp, bus, cam_rig)
		return
	if event is InputEventMouseMotion:
		var mmev: InputEventMouseMotion = event as InputEventMouseMotion
		if mmev.device != InputEvent.DEVICE_ID_EMULATION and active_fingers.has(MOUSE_FINGER_ID):
			_on_pointer_move(MOUSE_FINGER_ID, mmev.position, mmev.relative, bus, cam_rig)


func handle_unhandled_key(event: InputEvent, bus: Node, bus_phys: Node3D, cam_rig: Node) -> void:
	if not GameConstants.allow_dev_desktop_input(): return
	var act: RefCounted = _get_actions()
	if not (event is InputEventKey) or act == null:
		return
	var kev: InputEventKey = event as InputEventKey
	if not kev.pressed or kev.echo:
		return
	match kev.keycode:
		KEY_SPACE: act.call("call_bus", bus, "toggle_parking_brake")
		KEY_C: act.call("cycle_camera_mode", bus, cam_rig)
		KEY_O: act.call("on_btn_door_front", bus)
		KEY_U: act.call("call_bus", bus, "cycle_luggage_doors")
		KEY_N: act.call("call_bus", bus, "toggle_kneeling")
		KEY_R: _pedals.step_retarder(1, bus, bus_phys, _top)
		KEY_F: _pedals.step_retarder(-1, bus, bus_phys, _top)
		KEY_B: _pedals.cycle_retarder(bus, bus_phys, _top)
		KEY_T: _pedals.shift_gear_step(1, bus, bus_phys, _top)
		KEY_G: _pedals.shift_gear_step(-1, bus, bus_phys, _top)
		KEY_P: act.call("call_bus", bus, "set_auto_gear", [GameConstants.AutoGear.PARK])
		KEY_1: _hud.call("show_toast", _pedals.toggle_gearbox_mode_and_save(bus, _top, _is_en()), 1.5)
		KEY_L: act.call("call_bus", bus, "toggle_headlights")
		KEY_K: act.call("call_bus", bus, "toggle_high_beam")
		KEY_Q: _steering.toggle_turn_signal(-1, bus, _top.turn_dir)
		KEY_E: _steering.toggle_turn_signal(1, bus, _top.turn_dir)
		KEY_X: act.call("call_bus", bus, "toggle_hazard")
		KEY_V: act.call("call_bus", bus, "cycle_wipers")
		KEY_Z: _hud.call("_on_btn_toggle_clean_hud")
		KEY_I: act.call("on_btn_engine_toggle", bus)
		KEY_Y: act.call("on_btn_cruise_toggle", bus)
		KEY_EQUAL, KEY_KP_ADD: act.call("on_btn_cruise_step", GameConstants.CRUISE_STEP_KMH, bus)
		KEY_MINUS, KEY_KP_SUBTRACT: act.call("on_btn_cruise_step", -GameConstants.CRUISE_STEP_KMH, bus)
		KEY_F3: act.call("on_btn_telemetry")
		KEY_F4: act.call("on_btn_cabin_lights", bus)
		KEY_BACKSPACE: act.call("on_btn_rescue")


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
	var act: RefCounted = _get_actions()
	if act == null:
		return
	# 0. Floating Live 1P Seat & Mirror Adjuster / Onboarding Hint -> pass through to Control GUI buttons
	if _is_point_in_seat_panel(pos):
		return
	if _hud != null and is_instance_valid(_hud) and _hud.has_method("is_point_in_onboarding_hint") and bool(_hud.call("is_point_in_onboarding_hint", pos)):
		return

	# 1. Top-Left Pause, Eye-Slash & Safety Auto-Surface Rescue (tipped / stuck / out of fuel / destroyed)
	if _lay.hit_circle(_lay.rect_pause, pos, 5.0):
		_press_ui_btn(finger_id, "pause")
		# Defer modal open past current input flush (guards mobile DEVICE_ID_EMULATION press-through, SCEN-v0.1.19-P0-01)
		if EventBus != null: EventBus.call_deferred("emit_signal", "request_pause_toggle")
		vp.set_input_as_handled(); return
	if _lay.hit_circle(_lay.rect_eye_clean, pos, 5.0):
		_press_ui_btn(finger_id, "eye_clean")
		_hud.call("_on_btn_toggle_clean_hud")
		vp.set_input_as_handled(); return
	if _top.needs_emergency_rescue() and _lay.hit_circle(_lay.rect_rescue_auto, pos, 5.0):
		_press_ui_btn(finger_id, "rescue")
		act.call("on_btn_rescue")
		vp.set_input_as_handled(); return

	# 2. Auto-Surfacing Cold-Start Engine Disc & Floating Cruise Control Pill
	if _top.engine_state != GameConstants.EngineState.RUNNING and _lay.hit_circle(_lay.rect_engine_auto, pos, 5.0):
		_press_ui_btn(finger_id, "engine_auto")
		act.call("on_btn_engine_toggle", bus)
		vp.set_input_as_handled(); return
	if _top.cruise_active and _lay.rect_cruise_pill.size.x > 1.0:
		if _lay.rect_cruise_minus.grow(3.0).has_point(pos):
			_press_ui_btn(finger_id, "cruise_minus")
			act.call("on_btn_cruise_step", -GameConstants.CRUISE_STEP_KMH, bus)
			vp.set_input_as_handled(); return
		if _lay.rect_cruise_plus.grow(3.0).has_point(pos):
			_press_ui_btn(finger_id, "cruise_plus")
			act.call("on_btn_cruise_step", GameConstants.CRUISE_STEP_KMH, bus)
			vp.set_input_as_handled(); return
		if _lay.rect_cruise_pill.has_point(pos):
			_press_ui_btn(finger_id, "cruise_pill")
			act.call("on_btn_cruise_toggle", bus)
			vp.set_input_as_handled(); return

	# 3. Top-Right Mini-Map Zoom +/-, Tap Mini-Map -> Full Route Map & Strip/Clock tap absorb
	var map_hit: String = _minimap.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud)
	if not map_hit.is_empty():
		if map_hit == "open_full_map":
			_press_ui_btn(finger_id, "minimap")
			if EventBus != null and EventBus.has_signal("full_route_map_toggled"):
				EventBus.call_deferred("emit_signal", "full_route_map_toggled", true)
		elif map_hit != "consumed":
			act.set("pressed_btn_id", map_hit)
		vp.set_input_as_handled(); return

	# 4. Clean Mode Left & Right Drawer Expand/Collapse Buttons
	var exp_l: bool = bool(act.get("clean_expand_left"))
	var exp_r: bool = bool(act.get("clean_expand_right"))
	if hud_clean_mode and _lay.hit_circle(_lay.rect_clean_drawer_left, pos, 5.0):
		act.set("clean_expand_left", not exp_l)
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout")
		vp.set_input_as_handled(); return
	if hud_clean_mode and (not exp_r) and _lay.hit_circle(_lay.rect_clean_drawer_right, pos, 5.0):
		act.set("clean_expand_right", true)
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout")
		vp.set_input_as_handled(); return

	# 5a. 2D HUD Steering Wheel Center Hub -> Press-and-Hold Horn (never steals rim steering)
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	if steer_mode == GameConstants.SteeringMode.WHEEL and _steering.is_point_in_wheel_horn_hub(pos, _lay.rect_steer_box):
		_select_and_press_horn(finger_id, _resolve_active_horn_idx(act), bus, true, false)
		if vp != null: vp.set_input_as_handled()
		return

	# 5b-9. Steering, Turn Signals, Left Stack, Right Stack + More Drawer, Pedals & Shifter
	if _steering.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud, bus, _top.turn_dir, _is_en()):
		vp.set_input_as_handled(); return
	if ((not hud_clean_mode) or exp_l) and _try_hit_left_stack(finger_id, pos, bus):
		vp.set_input_as_handled(); return
	if ((not hud_clean_mode) or exp_r) and _try_hit_right_stack(finger_id, pos, bus, bus_phys, cam_rig, hud_clean_mode):
		vp.set_input_as_handled(); return
	if _pedals.try_pointer_down(finger_id, pos, _lay, active_fingers, _hud, bus, bus_phys, _top, _is_en()):
		if active_fingers.has(finger_id) and str((active_fingers[finger_id] as Dictionary).get("role", "")) == "gas":
			if _top.engine_state == GameConstants.EngineState.OFF:
				_top.trigger_engine_off_gas_prompt(_hud)
			elif _top.engine_running and (_top.parking_brake or _top.gear_label == "P" or _top.gear_label == "N"):
				if _hud != null and is_instance_valid(_hud) and _hud.has_method("notify_gas_while_immobile"):
					_hud.call("notify_gas_while_immobile")
		vp.set_input_as_handled(); return

	# 10a. 3D 1P Cockpit SteeringWheel Center Hub -> Press-and-Hold Horn (works in Wheel/Buttons/Gyro)
	if _top.is_cockpit_1p and bus != null and is_instance_valid(bus) and bus.has_method("try_hit_cockpit_horn"):
		var look_off: bool = cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("is_look_off_center") and bool(cam_rig.call("is_look_off_center"))
		if not look_off:
			var cam3d: Camera3D = _resolve_active_camera(vp, cam_rig)
			if cam3d != null and bool(bus.call("try_hit_cockpit_horn", pos, cam3d)):
				_select_and_press_horn(finger_id, _resolve_active_horn_idx(act), bus, false, false)
				if vp != null: vp.set_input_as_handled()
				return

	# 10b. Non-HUD Viewport Area -> Camera Drag (>10px), 2-Finger 3P Pinch Zoom, or 1P/3P/Cinematic Tap
	active_fingers[finger_id] = {"role": "camera_look", "start_pos": pos, "pos": pos, "start_time_ms": Time.get_ticks_msec(), "drag_dist": 0.0, "dragging": false, "pinched": false}
	var look_ids: Array = _get_camera_look_finger_ids()
	if look_ids.size() >= 2:
		var s0: Dictionary = active_fingers[look_ids[0]] as Dictionary
		var s1: Dictionary = active_fingers[look_ids[1]] as Dictionary
		_prev_pinch_dist = (s0["pos"] as Vector2).distance_to(s1["pos"] as Vector2)
		s0["pinched"] = true; s0["dragging"] = true; s1["pinched"] = true; s1["dragging"] = true


func _press_ui_btn(finger_id: int, btn_id: String) -> void:
	var act: RefCounted = _get_actions()
	if act != null: act.set("pressed_btn_id", btn_id)
	active_fingers[finger_id] = {"role": "ui_btn"}


func _try_hit_left_stack(finger_id: int, pos: Vector2, bus: Node) -> bool:
	var act: RefCounted = _get_actions()
	if act == null: return false
	if _lay.hit_circle(_lay.rect_lights, pos):
		_press_ui_btn(finger_id, "lights"); act.call("on_btn_lights", bus); return true
	if _lay.hit_circle(_lay.rect_flash_beam, pos):
		active_fingers[finger_id] = {"role": "flash_beam"}
		touch_flash_active = true
		act.call("emit_flash_beam_state", true, bus)
		if _hud != null and is_instance_valid(_hud) and _hud.has_method("_mark_static_dirty"): _hud.call("_mark_static_dirty")
		return true
	if _lay.hit_circle(_lay.rect_hazard, pos):
		_press_ui_btn(finger_id, "hazard"); act.call("call_bus", bus, "toggle_hazard"); return true
	if _lay.hit_circle(_lay.rect_horn_toggle, pos, 5.0):
		act.set("horn_row_expanded", not bool(act.get("horn_row_expanded")))
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout"); return true
	if bool(act.get("horn_row_expanded")):
		for hi: int in range(3):
			if _lay.hit_circle(_lay.rect_horn_btns[hi], pos):
				_select_and_press_horn(finger_id, hi, bus, false, true); return true
	elif _lay.hit_circle(_lay.rect_horn, pos, 5.0):
		_select_and_press_horn(finger_id, _resolve_active_horn_idx(act), bus, false, false); return true
	return false


func _try_hit_right_stack(finger_id: int, pos: Vector2, bus: Node, bus_phys: Node3D, cam_rig: Node, hud_clean_mode: bool) -> bool:
	var act: RefCounted = _get_actions()
	if act == null: return false
	if _lay.hit_circle(_lay.rect_camera, pos):
		_press_ui_btn(finger_id, "camera"); act.call("cycle_camera_mode", bus, cam_rig); return true
	if _lay.hit_circle(_lay.rect_parking, pos):
		_press_ui_btn(finger_id, "parking"); act.call("call_bus", bus, "toggle_parking_brake"); return true
	if _lay.hit_circle(_lay.rect_wiper, pos):
		_press_ui_btn(finger_id, "wiper"); act.call("call_bus", bus, "cycle_wipers"); return true
	if _lay.hit_circle(_lay.rect_cruise_btn, pos):
		_press_ui_btn(finger_id, "cruise_btn"); act.call("on_btn_cruise_toggle", bus); return true
	if _lay.hit_circle(_lay.rect_door_front, pos):
		_press_ui_btn(finger_id, "door_front"); act.call("on_btn_door_front", bus); return true
	if _lay.hit_circle(_lay.rect_more_drawer, pos):
		var r_exp: bool = bool(act.get("right_drawer_expanded"))
		if hud_clean_mode and bool(act.get("clean_expand_right")):
			if not r_exp: act.set("right_drawer_expanded", true)
			else: act.set("right_drawer_expanded", false); act.set("clean_expand_right", false)
		else:
			act.set("right_drawer_expanded", not r_exp)
		active_fingers[finger_id] = {"role": "consumed"}; _hud.call("_update_layout"); return true

	if bool(act.get("right_drawer_expanded")):
		if _lay.hit_circle(_lay.rect_engine_btn, pos):
			_press_ui_btn(finger_id, "engine_btn"); act.call("on_btn_engine_toggle", bus); return true
		if _lay.hit_circle(_lay.rect_retarder, pos):
			_press_ui_btn(finger_id, "retarder"); _pedals.cycle_retarder(bus, bus_phys, _top); return true
		if _lay.hit_circle(_lay.rect_cabin_lights, pos):
			_press_ui_btn(finger_id, "cabin_lights"); act.call("on_btn_cabin_lights", bus); return true
		if _lay.hit_circle(_lay.rect_luggage, pos):
			_press_ui_btn(finger_id, "luggage"); act.call("call_bus", bus, "cycle_luggage_doors"); return true
		if _lay.hit_circle(_lay.rect_kneel, pos):
			_press_ui_btn(finger_id, "kneel"); act.call("call_bus", bus, "toggle_kneeling"); return true
		if _lay.hit_circle(_lay.rect_mirror, pos):
			_press_ui_btn(finger_id, "mirror"); act.call("on_btn_mirrors"); return true
		if _lay.hit_circle(_lay.rect_seat_adjust, pos):
			_press_ui_btn(finger_id, "seat_adjust")
			act.set("right_drawer_expanded", false)
			if _hud != null and _hud.has_method("toggle_seat_mirror_panel"):
				_hud.call_deferred("toggle_seat_mirror_panel")
			elif EventBus != null and EventBus.has_signal("request_seat_mirror_adjuster"):
				EventBus.call_deferred("emit_signal", "request_seat_mirror_adjuster")
			_hud.call("_update_layout"); return true
		if _lay.hit_circle(_lay.rect_rescue, pos):
			_press_ui_btn(finger_id, "rescue"); act.call("on_btn_rescue"); return true
		if _lay.hit_circle(_lay.rect_telemetry, pos):
			_press_ui_btn(finger_id, "telemetry"); act.call("on_btn_telemetry"); return true
		if _lay.rect_more_drawer_bar.has_point(pos):
			active_fingers[finger_id] = {"role": "consumed"}; return true
	return false


func _resolve_active_horn_idx(act: RefCounted) -> int:
	return clampi(ProfileState.selected_horn_idx if ProfileState != null else int(act.get("selected_horn_idx")), 0, 2)

func _select_and_press_horn(finger_id: int, horn_idx: int, bus: Node, from_wheel: bool = false, persist_selection: bool = false) -> void:
	var act: RefCounted = _get_actions()
	if act == null: return
	var idx: int = clampi(horn_idx, 0, 2)
	var changed_idx: bool = (int(act.get("selected_horn_idx")) != idx)
	act.set("selected_horn_idx", idx); act.set("active_horn_id", HORN_IDS[idx])
	if persist_selection and ProfileState != null and (changed_idx or ProfileState.selected_horn_idx != idx):
		ProfileState.selected_horn_idx = idx; ProfileState.save_profile()
	active_fingers[finger_id] = {"role": "horn", "horn_idx": idx, "from_wheel": from_wheel}
	touch_horn_active = true
	act.call("emit_horn_state", true, HORN_IDS[idx], bus)
	if _hud != null and is_instance_valid(_hud):
		_hud.call("_mark_static_dirty")
		if from_wheel: _hud.call("_mark_dynamic_dirty")


func _on_pointer_move(finger_id: int, pos: Vector2, rel: Vector2, bus: Node, cam_rig: Node) -> void:
	if not active_fingers.has(finger_id):
		return
	var state: Dictionary = active_fingers[finger_id] as Dictionary
	match str(state.get("role", "")):
		"wheel": _steering.update_wheel_from_pos(state, pos, _lay.rect_steer_box)
		"gas": _pedals.touch_throttle = _pedals.compute_analog_pedal(pos, _lay.rect_gas)
		"brake": _pedals.touch_brake = _pedals.compute_analog_pedal(pos, _lay.rect_brake)
		"camera_look":
			state["pos"] = pos
			var look_ids: Array = _get_camera_look_finger_ids()
			if look_ids.size() >= 2:
				var s0: Dictionary = active_fingers[look_ids[0]] as Dictionary
				var s1: Dictionary = active_fingers[look_ids[1]] as Dictionary
				s0["pinched"] = true; s0["dragging"] = true; s1["pinched"] = true; s1["dragging"] = true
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

	var act: RefCounted = _get_actions()
	match role:
		"ui_btn":
			if not _has_any_finger_role("ui_btn") and act != null:
				act.set("pressed_btn_id", "")
		"wheel": _steering.touch_steer_active = _has_any_finger_role("wheel")
		"steer_l": _steering.touch_btn_left = _has_any_finger_role("steer_l")
		"steer_r": _steering.touch_btn_right = _has_any_finger_role("steer_r")
		"horn":
			touch_horn_active = _has_any_finger_role("horn")
			if not touch_horn_active and not key_horn_active and act != null:
				act.call("emit_horn_state", false, str(act.get("sent_horn_id")), bus)
			if bool(state.get("from_wheel", false)) and _hud != null and is_instance_valid(_hud):
				_hud.call("_mark_dynamic_dirty")
		"flash_beam":
			touch_flash_active = _has_any_finger_role("flash_beam")
			if not touch_flash_active and not key_flash_active and act != null:
				act.call("emit_flash_beam_state", false, bus)
				if _hud != null and is_instance_valid(_hud) and _hud.has_method("_mark_static_dirty"): _hud.call("_mark_static_dirty")
		"gas":
			if not _has_any_finger_role("gas"): _pedals.touch_throttle = 0.0
		"brake":
			if not _has_any_finger_role("brake"): _pedals.touch_brake = 0.0
		"camera_look":
			if _get_camera_look_finger_ids().size() < 2: _prev_pinch_dist = -1.0
			if not bool(state.get("pinched", false)):
				var drag_dist: float = float(state.get("drag_dist", 0.0))
				var elapsed_sec: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
				if drag_dist <= TAP_MAX_DIST_PX and elapsed_sec < TAP_MAX_TIME_SEC:
					_dispatch_world_tap(pos, vp, bus, cam_rig)


func _resolve_active_camera(vp: Viewport, cam_rig: Node) -> Camera3D:
	if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("get_active_camera"):
		var cam_var: Variant = cam_rig.call("get_active_camera")
		if cam_var is Camera3D: return cam_var as Camera3D
	return vp.get_camera_3d() if vp != null else null


func _dispatch_world_tap(screen_pos: Vector2, vp: Viewport, bus: Node, cam_rig: Node) -> void:
	var rig_ok: bool = (cam_rig != null and is_instance_valid(cam_rig))
	var bus_ok: bool = (bus != null and is_instance_valid(bus))
	var cam: Camera3D = _resolve_active_camera(vp, cam_rig)

	if _top.is_cockpit_1p:
		if rig_ok and cam_rig.has_method("is_look_off_center") and bool(cam_rig.call("is_look_off_center")):
			if cam_rig.has_method("recenter_look"): cam_rig.call("recenter_look")
			if _hud != null and is_instance_valid(_hud) and _hud.has_method("notify_view_recentered"): _hud.call("notify_view_recentered")
			return
		if bus_ok and bus.has_method("try_interact_cockpit_screen_pos"):
			bus.call("try_interact_cockpit_screen_pos", screen_pos, cam)
		return
	if _top.is_chase_3p:
		if rig_ok and cam_rig.has_method("is_chase_orbit_off_center") and bool(cam_rig.call("is_chase_orbit_off_center")):
			if cam_rig.has_method("recenter_chase_orbit"): cam_rig.call("recenter_chase_orbit")
			if _hud != null and is_instance_valid(_hud) and _hud.has_method("notify_view_recentered"): _hud.call("notify_view_recentered")
			return
		if bus_ok and bus.has_method("try_interact_exterior_screen_pos"):
			bus.call("try_interact_exterior_screen_pos", screen_pos, cam)
		return
	if _top.is_cinematic and rig_ok and cam_rig.has_method("next_cinematic_shot"):
		cam_rig.call("next_cinematic_shot")


func _get_camera_look_finger_ids() -> Array:
	var out: Array = []
	for k: Variant in active_fingers.keys():
		if str((active_fingers[k] as Dictionary).get("role", "")) == "camera_look": out.append(k)
	return out

func is_wheel_horn_pressed() -> bool:
	for k: Variant in active_fingers.keys():
		var st: Dictionary = active_fingers[k] as Dictionary
		if str(st.get("role", "")) == "horn" and bool(st.get("from_wheel", false)): return true
	return false

func _has_any_finger_role(role_name: String) -> bool:
	for k: Variant in active_fingers.keys():
		if str((active_fingers[k] as Dictionary).get("role", "")) == role_name: return true
	return false

func _is_en() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN
