extends RefCounted

# Coach Auxiliary Body Systems Submodule (v0.1.21 — ADR-0007)
# Owns front pantograph door, 6 luggage bay hatches, ECAS auto-kneeling trigger,
# exterior headlights/high-beam/flash-passing, 3-step interior cabin lights,
# turn signals/hazard flasher timer, auto-cancel blinker coordination, wipers & horn.

const TURN_BLINK_INTERVAL_SEC: float = 0.42
const DOOR_SPEED_LOCK_KMH: float = 5.0
const LUGGAGE_MODE_IDS: PackedStringArray = ["CLOSED", "RIGHT_ONLY", "LEFT_ONLY", "ALL_OPEN"]

var front_door_open: bool = false
var luggage_mode: int = GameConstants.LuggageDoorMode.CLOSED
var luggage_door_states: Array[bool] = [false, false, false, false, false, false]
var auto_kneel_active: bool = false
var last_reported_kneeling: bool = false
var headlights_on: bool = false
var high_beam_on: bool = false
var flash_high_beam: bool = false
var cabin_light_mode: int = GameConstants.CabinLightMode.OFF
var turn_dir: int = 0
var hazard_on: bool = false
var blink_timer: float = 0.0
var blink_on: bool = false
var wiper_level: int = 0
var horn_active: bool = false
var active_horn_id: String = "horn_1"


func cleanup() -> void:
	flash_high_beam = false
	horn_active = false
	active_horn_id = "horn_1"


func is_any_luggage_door_open() -> bool:
	return luggage_door_states.has(true)


func luggage_mode_to_id(mode: int) -> String:
	return LUGGAGE_MODE_IDS[mode] if (mode >= 0 and mode < LUGGAGE_MODE_IDS.size()) else "CLOSED"


func emit_initial_states(calibrator: RefCounted, animator: Node, physics: Node) -> void:
	if calibrator != null:
		calibrator.call("sync_headlights", headlights_on, high_beam_on, flash_high_beam)
		calibrator.call("sync_cabin_lights", cabin_light_mode)
	sync_animator_buttons(animator, physics)
	if EventBus == null:
		return
	EventBus.bus_lights_changed.emit(headlights_on, high_beam_on, turn_dir, hazard_on)
	EventBus.bus_cabin_lights_changed.emit(cabin_light_mode)
	EventBus.bus_wipers_changed.emit(wiper_level)
	EventBus.bus_doors_changed.emit(front_door_open)
	EventBus.bus_doors_state_changed.emit(front_door_open, is_any_luggage_door_open())
	EventBus.bus_luggage_doors_changed.emit(luggage_mode_to_id(luggage_mode), luggage_door_states.duplicate())
	EventBus.bus_kneeling_changed.emit(false, 0.0)


func set_front_door_open(open: bool, physics: Node, animator: Node) -> bool:
	if physics != null and float(physics.call("get_speed_kmh")) > DOOR_SPEED_LOCK_KMH:
		return false
	if front_door_open == open:
		return true
	front_door_open = open
	if physics != null:
		physics.call("consume_air", 0.15)
	if animator != null:
		animator.call("set_front_door_target", front_door_open)
	var auto_kneel: bool = ProfileState.auto_kneel_on_door if ProfileState != null else true
	if front_door_open and auto_kneel and physics != null and float(physics.call("get_speed_kmh")) < DOOR_SPEED_LOCK_KMH and not bool(physics.call("is_kneeling")):
		auto_kneel_active = true
		set_kneeling(true, physics)
	elif not front_door_open and auto_kneel_active:
		auto_kneel_active = false
		set_kneeling(false, physics)
	sync_animator_buttons(animator, physics)
	if EventBus != null:
		EventBus.bus_doors_changed.emit(front_door_open or is_any_luggage_door_open())
		EventBus.bus_doors_state_changed.emit(front_door_open, is_any_luggage_door_open())
	return true


func set_luggage_doors_mode(mode: int, physics: Node, animator: Node) -> bool:
	if physics != null and float(physics.call("get_speed_kmh")) > DOOR_SPEED_LOCK_KMH:
		return false
	luggage_mode = clampi(mode, GameConstants.LuggageDoorMode.CLOSED, GameConstants.LuggageDoorMode.ALL_OPEN)
	var open_l: bool = (luggage_mode == GameConstants.LuggageDoorMode.LEFT_ONLY or luggage_mode == GameConstants.LuggageDoorMode.ALL_OPEN)
	var open_r: bool = (luggage_mode == GameConstants.LuggageDoorMode.RIGHT_ONLY or luggage_mode == GameConstants.LuggageDoorMode.ALL_OPEN)
	for i: int in range(3):
		luggage_door_states[i] = open_l
		luggage_door_states[i + 3] = open_r
	if physics != null:
		physics.call("consume_air", 0.08)
	if animator != null:
		animator.call("set_luggage_targets", luggage_door_states, true)
	sync_animator_buttons(animator, physics)
	_emit_luggage_and_door_signals()
	return true


func toggle_single_luggage_door(idx: int, physics: Node, animator: Node) -> bool:
	if idx < 0 or idx >= 6 or (physics != null and float(physics.call("get_speed_kmh")) > DOOR_SPEED_LOCK_KMH):
		return false
	luggage_door_states[idx] = not luggage_door_states[idx]
	luggage_mode = _infer_luggage_mode()
	if physics != null:
		physics.call("consume_air", 0.05)
	if animator != null:
		animator.call("set_luggage_targets", luggage_door_states, false)
	sync_animator_buttons(animator, physics)
	_emit_luggage_and_door_signals()
	return true


func set_kneeling(enabled: bool, physics: Node) -> bool:
	if physics == null or (enabled and float(physics.call("get_speed_kmh")) > DOOR_SPEED_LOCK_KMH):
		return false
	physics.call("set_kneeling", enabled)
	var active_now: bool = bool(physics.call("is_kneeling"))
	last_reported_kneeling = active_now
	if EventBus != null:
		EventBus.bus_kneeling_changed.emit(active_now, GameConstants.KNEEL_OFFSET_M if active_now else 0.0)
	return true


func set_headlights(on: bool, calibrator: RefCounted, animator: Node, physics: Node) -> void:
	headlights_on = on
	if not headlights_on:
		high_beam_on = false
	if calibrator != null:
		calibrator.call("sync_headlights", headlights_on, high_beam_on, flash_high_beam)
	sync_animator_buttons(animator, physics)
	if EventBus != null:
		EventBus.bus_lights_changed.emit(headlights_on, high_beam_on, turn_dir, hazard_on)


func set_high_beam(on: bool, calibrator: RefCounted, animator: Node, physics: Node) -> void:
	high_beam_on = on
	if high_beam_on and not headlights_on:
		headlights_on = true
	if calibrator != null:
		calibrator.call("sync_headlights", headlights_on, high_beam_on, flash_high_beam)
	sync_animator_buttons(animator, physics)
	if EventBus != null:
		EventBus.bus_lights_changed.emit(headlights_on, high_beam_on, turn_dir, hazard_on)


func set_flash_high_beam(active: bool, calibrator: RefCounted) -> void:
	if flash_high_beam == active:
		return
	flash_high_beam = active
	if calibrator != null:
		calibrator.call("sync_headlights", headlights_on, high_beam_on, flash_high_beam)
	if EventBus != null:
		EventBus.bus_flash_high_beam_changed.emit(flash_high_beam)


func set_cabin_light_mode(mode: int, calibrator: RefCounted) -> void:
	var clamped: int = clampi(mode, GameConstants.CabinLightMode.OFF, GameConstants.CabinLightMode.FULL_CABIN)
	if cabin_light_mode == clamped:
		return
	cabin_light_mode = clamped
	if calibrator != null:
		calibrator.call("sync_cabin_lights", cabin_light_mode)
	if EventBus != null:
		EventBus.bus_cabin_lights_changed.emit(cabin_light_mode)


func set_turn_signal(dir: int) -> void:
	turn_dir = clampi(dir, -1, 1)
	if turn_dir != 0:
		blink_timer = 0.0
		blink_on = true
	if EventBus != null:
		EventBus.bus_lights_changed.emit(headlights_on, high_beam_on, turn_dir, hazard_on)


func toggle_hazard(animator: Node, physics: Node) -> void:
	hazard_on = not hazard_on
	if hazard_on:
		blink_timer = 0.0
		blink_on = true
	sync_animator_buttons(animator, physics)
	if EventBus != null:
		EventBus.bus_lights_changed.emit(headlights_on, high_beam_on, turn_dir, hazard_on)


func set_wiper_level(level: int, animator: Node, physics: Node) -> void:
	wiper_level = clampi(level, 0, 3)
	if animator != null:
		animator.call("set_wiper_level", wiper_level)
	sync_animator_buttons(animator, physics)
	if EventBus != null:
		EventBus.bus_wipers_changed.emit(wiper_level)


func set_horn_active(active: bool, horn_id: String = "air_horn") -> void:
	if horn_active == active and (not active or active_horn_id == horn_id):
		return
	horn_active = active
	if active:
		active_horn_id = horn_id
	if EventBus != null:
		EventBus.bus_horn_triggered.emit(horn_id, horn_active)


func tick(dt: float, physics: Node) -> void:
	if hazard_on or turn_dir != 0:
		blink_timer += dt
		if blink_timer >= TURN_BLINK_INTERVAL_SEC:
			blink_timer -= TURN_BLINK_INTERVAL_SEC
			blink_on = not blink_on
	else:
		blink_timer = 0.0
		blink_on = false
	if physics == null:
		return
	var auto_cancel_on: bool = (ProfileState == null or ProfileState.auto_cancel_blinker)
	if bool(physics.call("step_blinker_auto_cancel", turn_dir, auto_cancel_on)) and turn_dir != 0:
		set_turn_signal(0)
	var cur_kneel: bool = bool(physics.call("is_kneeling"))
	if cur_kneel != last_reported_kneeling:
		last_reported_kneeling = cur_kneel
		if not cur_kneel:
			auto_kneel_active = false
		if EventBus != null:
			EventBus.bus_kneeling_changed.emit(cur_kneel, GameConstants.KNEEL_OFFSET_M if cur_kneel else 0.0)


func sync_animator_buttons(animator: Node, physics: Node) -> void:
	if animator == null:
		return
	var park_on: bool = bool(physics.call("get_parking_brake")) if physics != null else true
	var ret_on: bool = (int(physics.call("get_retarder_level")) > 0) if physics != null else false
	animator.call("set_button_active_states", headlights_on, high_beam_on, hazard_on, wiper_level > 0, front_door_open, is_any_luggage_door_open(), park_on, ret_on)


func _emit_luggage_and_door_signals() -> void:
	if EventBus == null:
		return
	var any_lugg: bool = is_any_luggage_door_open()
	EventBus.bus_luggage_doors_changed.emit(luggage_mode_to_id(luggage_mode), luggage_door_states.duplicate())
	EventBus.bus_doors_changed.emit(front_door_open or any_lugg)
	EventBus.bus_doors_state_changed.emit(front_door_open, any_lugg)


func _infer_luggage_mode() -> int:
	var any_l: bool = luggage_door_states[0] or luggage_door_states[1] or luggage_door_states[2]
	var any_r: bool = luggage_door_states[3] or luggage_door_states[4] or luggage_door_states[5]
	if any_l and any_r:
		return GameConstants.LuggageDoorMode.ALL_OPEN
	if any_r:
		return GameConstants.LuggageDoorMode.RIGHT_ONLY
	if any_l:
		return GameConstants.LuggageDoorMode.LEFT_ONLY
	return GameConstants.LuggageDoorMode.CLOSED
