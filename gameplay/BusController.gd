class_name BusController
extends Node3D

# Flagship Coach Thin Facade Orchestrator (v0.1.17 — vn_bluesky_45 BlueSky 45 Touring)
# Delegates PBR calibration/attachments to BusMaterialCalibrator, livery swapping to
# BusLiveryLoader, cabin MultiMesh/sockets to BusCabinOptimizer, and 3D Ray-OBB
# interaction to CockpitRayInteract while preserving 100% public API parity.

const TURN_BLINK_INTERVAL_SEC: float = 0.42
const DOOR_SPEED_LOCK_KMH: float = 5.0
const LUGGAGE_MODE_IDS: PackedStringArray = ["CLOSED", "RIGHT_ONLY", "LEFT_ONLY", "ALL_OPEN"]

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _CockpitAnimatorScript := preload("res://gameplay/CockpitAnimator.gd")
const _CameraRigScript := preload("res://gameplay/CameraRig.gd")
const _MaterialCalibratorScript := preload("res://gameplay/vehicle/BusMaterialCalibrator.gd")
const _LiveryLoaderScript := preload("res://gameplay/vehicle/BusLiveryLoader.gd")
const _CabinOptimizerScript := preload("res://gameplay/vehicle/BusCabinOptimizer.gd")
const _RayInteractScript := preload("res://gameplay/vehicle/CockpitRayInteract.gd")

const MAX_CUSTOM_LIVERY_BYTES: int = _LiveryLoaderScript.MAX_CUSTOM_LIVERY_BYTES
const MAX_CUSTOM_LIVERY_DIM: int = _LiveryLoaderScript.MAX_CUSTOM_LIVERY_DIM

var _bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
var _bus_data: Dictionary = {}
var _last_profile_pax: int = -1
var _last_profile_luggage: float = -1.0
var _last_profile_fuel_ratio: float = -1.0

var _physics: _VehiclePhysicsScript = null
var _bus_visual: Node3D = null
var _cockpit_animator: _CockpitAnimatorScript = null
var _camera_rig: _CameraRigScript = null
var _calibrator: _MaterialCalibratorScript = _MaterialCalibratorScript.new()
var _livery_loader: _LiveryLoaderScript = _LiveryLoaderScript.new()
var _cabin_optimizer: _CabinOptimizerScript = _CabinOptimizerScript.new()
var _ray_interact: _RayInteractScript = _RayInteractScript.new()

var _front_door_open: bool = false
var _luggage_mode: int = GameConstants.LuggageDoorMode.CLOSED
var _luggage_door_states: Array[bool] = [false, false, false, false, false, false]
var _auto_kneel_active: bool = false
var _last_reported_kneeling: bool = false
var _headlights_on: bool = false
var _high_beam_on: bool = false
var _turn_dir: int = 0
var _hazard_on: bool = false
var _blink_timer: float = 0.0
var _blink_on: bool = false
var _wiper_level: int = 0
var _horn_active: bool = false
var _signals_connected: bool = false

func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE

func _ready() -> void:
	_set_signals_connected(true)

func _exit_tree() -> void:
	_set_signals_connected(false)
	for sub: RefCounted in [_calibrator, _livery_loader, _cabin_optimizer, _ray_interact]:
		if sub != null: sub.call("cleanup")
	_calibrator = null
	_livery_loader = null
	_cabin_optimizer = null
	_ray_interact = null
	_bus_visual = null
	_cockpit_animator = null
	_camera_rig = null
	_physics = null

func _set_signals_connected(enable: bool) -> void:
	if _signals_connected == enable or EventBus == null: return
	for pair: Array in [[EventBus.settings_changed, _on_settings_changed], [EventBus.weather_changed, _on_weather_changed], [EventBus.bus_camera_mode_changed, _on_bus_camera_mode_changed]]:
		var sig: Signal = pair[0] as Signal
		var cb: Callable = pair[1] as Callable
		if enable and not sig.is_connected(cb): sig.connect(cb)
		elif not enable and sig.is_connected(cb): sig.disconnect(cb)
	_signals_connected = enable

func initialize_bus(bus_id: String = "") -> bool:
	_set_signals_connected(true)
	_ensure_subsystems()
	_bus_data = _cabin_optimizer.resolve_bus_data(bus_id)
	_bus_id = str(_bus_data.get("id", GameConstants.DEFAULT_PRIMARY_BUS_ID))

	_physics.configure_from_bus_data(_bus_data)
	_calibrator.clear_livery_bindings()
	_bus_visual = _cabin_optimizer.instantiate_bus_visual(_physics, _bus_data, _bus_visual)
	_cabin_optimizer.optimize_cabin(_bus_visual)
	_calibrator.calibrate_bus_visual(_bus_visual)
	_cabin_optimizer.register_sockets(_bus_visual)
	_ray_interact.cache_targets(_bus_visual)
	_calibrator.setup_reflection_probe(_physics)
	_calibrator.setup_contact_shadow_ao(_physics, _bus_data)
	_calibrator.setup_headlight_spotlights(_physics, _bus_data)
	_cockpit_animator.bind_bus_nodes(_bus_visual, _physics, _bus_data)
	_camera_rig.setup(_physics, _bus_visual, _bus_data)
	apply_profile_settings()
	_livery_loader.apply_initial_livery(_calibrator.get_shared_livery_material(), _calibrator.get_default_livery_texture(), _bus_data)
	_update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())
	_calibrator.sync_headlights(_headlights_on, _high_beam_on)
	_sync_animator_button_states()
	if EventBus != null:
		EventBus.bus_specs_updated.emit(get_specs_summary())
		EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)
		EventBus.bus_wipers_changed.emit(_wiper_level)
		EventBus.bus_doors_changed.emit(_front_door_open)
		EventBus.bus_doors_state_changed.emit(_front_door_open, is_any_luggage_door_open())
		EventBus.bus_luggage_doors_changed.emit(_luggage_mode_to_id(_luggage_mode), _luggage_door_states.duplicate())
		EventBus.bus_kneeling_changed.emit(false, 0.0)
	return _bus_visual != null

func _ensure_subsystems() -> void:
	if _calibrator == null: _calibrator = _MaterialCalibratorScript.new()
	if _livery_loader == null: _livery_loader = _LiveryLoaderScript.new()
	if _cabin_optimizer == null: _cabin_optimizer = _CabinOptimizerScript.new()
	if _ray_interact == null: _ray_interact = _RayInteractScript.new()
	_physics = _ensure_child("VehiclePhysics", _VehiclePhysicsScript) as _VehiclePhysicsScript
	_cockpit_animator = _ensure_child("CockpitAnimator", _CockpitAnimatorScript) as _CockpitAnimatorScript
	_camera_rig = _ensure_child("CameraRig", _CameraRigScript) as _CameraRigScript

func _ensure_child(node_name: String, script_res: Script) -> Node:
	var existing: Node = get_node_or_null(node_name)
	if existing != null:
		return existing
	var created: Node = script_res.new() as Node
	created.name = node_name
	add_child(created)
	return created

# Delegated Getters & Submodule Facade API
func apply_custom_livery(livery_path: String) -> bool:
	return _livery_loader.apply_custom_livery(livery_path, _calibrator.get_shared_livery_material(), _calibrator.get_default_livery_texture(), _bus_data) if (_livery_loader != null and _calibrator != null) else false

func get_active_livery_path() -> String: return _livery_loader.get_active_livery_path() if _livery_loader != null else GameConstants.DEFAULT_LIVERY_PATH
func count_material_attribute_mismatches() -> int: return _calibrator.count_material_attribute_mismatches(_bus_visual) if _calibrator != null else 0
func get_physics() -> _VehiclePhysicsScript: return _physics
func get_camera_rig() -> _CameraRigScript: return _camera_rig
func get_cockpit_animator() -> _CockpitAnimatorScript: return _cockpit_animator
func get_bus_visual() -> Node3D: return _bus_visual
func get_bus_id() -> String: return _bus_id
func get_bus_data() -> Dictionary: return _bus_data
func get_shared_livery_material() -> StandardMaterial3D: return _calibrator.get_shared_livery_material() if _calibrator != null else null
func get_reflection_probe() -> ReflectionProbe: return _calibrator.get_reflection_probe() if _calibrator != null else null
func get_specs_summary() -> Dictionary: return _physics.get_specs_summary() if _physics != null else {}
func get_passenger_seat_anchors() -> Array[Transform3D]: return _cabin_optimizer.get_passenger_seat_anchors() if _cabin_optimizer != null else []
func get_cabin_multimesh_stats() -> Dictionary: return _cabin_optimizer.get_cabin_multimesh_stats() if _cabin_optimizer != null else {}
func get_socket_node(socket_name: String) -> Node3D: return _cabin_optimizer.get_socket_node(socket_name) if _cabin_optimizer != null else null
func get_all_socket_names() -> PackedStringArray: return _cabin_optimizer.get_all_socket_names() if _cabin_optimizer != null else PackedStringArray()

# Physics, Load, Gearbox & Pose Forwarders
func set_control_inputs(throttle: float, brake: float, steer: float) -> void:
	if _physics != null: _physics.set_control_inputs(throttle, brake, steer)
func set_wetness(wetness: float) -> void:
	if _physics != null: _physics.set_wetness(wetness)
func set_road_zone_id(zone_id: String) -> void:
	if _physics != null: _physics.set_road_zone_id(zone_id)
func set_gearbox_mode(mode: int) -> void:
	if _physics != null: _physics.set_gearbox_mode(mode)
func set_auto_gear(gear: int) -> void:
	if _physics != null: _physics.set_auto_gear(gear)
func shift_manual_gear(delta: int) -> void:
	if _physics != null: _physics.shift_manual_gear(delta)
func set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float) -> void:
	if _physics == null: return
	_physics.set_dynamic_load(passengers, luggage_kg, fuel_ratio)
	if EventBus != null: EventBus.bus_specs_updated.emit(get_specs_summary())
func teleport_to_transform(xf: Transform3D) -> void:
	if _physics != null: _physics.teleport_pose(xf)
	if _camera_rig != null: _camera_rig.sync_immediate()
func rescue_upright(safe_xf: Transform3D) -> void:
	if _physics != null: _physics.rescue_upright(safe_xf)
	if _camera_rig != null: _camera_rig.sync_immediate()

# Doors, Luggage & Kneeling
func toggle_front_door() -> bool: return set_front_door_open(not _front_door_open)
func is_front_door_open() -> bool: return _front_door_open
func get_luggage_doors_mode() -> int: return _luggage_mode
func get_luggage_door_states() -> Array[bool]: return _luggage_door_states.duplicate()
func is_kneeling() -> bool: return _physics.is_kneeling() if _physics != null else false
func is_any_luggage_door_open() -> bool: return _luggage_door_states.has(true)
func toggle_all_luggage_doors() -> bool: return set_luggage_doors_mode(GameConstants.LuggageDoorMode.CLOSED if is_any_luggage_door_open() else GameConstants.LuggageDoorMode.ALL_OPEN)

func set_front_door_open(open: bool) -> bool:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH: return false
	if _front_door_open == open: return true
	_front_door_open = open
	if _physics != null: _physics.consume_air(0.15)
	if _cockpit_animator != null: _cockpit_animator.set_front_door_target(_front_door_open)
	var auto_kneel: bool = ProfileState.auto_kneel_on_door if ProfileState != null else true
	if _front_door_open and auto_kneel and _physics != null and _physics.get_speed_kmh() < DOOR_SPEED_LOCK_KMH and not _physics.is_kneeling():
		_auto_kneel_active = true
		set_kneeling(true)
	elif not _front_door_open and _auto_kneel_active:
		_auto_kneel_active = false
		set_kneeling(false)
	_sync_animator_button_states()
	if EventBus != null:
		EventBus.bus_doors_changed.emit(_front_door_open or is_any_luggage_door_open())
		EventBus.bus_doors_state_changed.emit(_front_door_open, is_any_luggage_door_open())
	return true

func cycle_luggage_doors() -> int:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH: return _luggage_mode
	set_luggage_doors_mode((_luggage_mode + 1) % 4)
	return _luggage_mode

func set_luggage_doors_mode(mode: int) -> bool:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH: return false
	_luggage_mode = clampi(mode, GameConstants.LuggageDoorMode.CLOSED, GameConstants.LuggageDoorMode.ALL_OPEN)
	var open_l: bool = (_luggage_mode == GameConstants.LuggageDoorMode.LEFT_ONLY or _luggage_mode == GameConstants.LuggageDoorMode.ALL_OPEN)
	var open_r: bool = (_luggage_mode == GameConstants.LuggageDoorMode.RIGHT_ONLY or _luggage_mode == GameConstants.LuggageDoorMode.ALL_OPEN)
	for i: int in range(3):
		_luggage_door_states[i] = open_l
		_luggage_door_states[i + 3] = open_r
	if _physics != null: _physics.consume_air(0.08)
	if _cockpit_animator != null: _cockpit_animator.set_luggage_targets(_luggage_door_states, true)
	_sync_animator_button_states()
	_emit_luggage_and_door_signals()
	return true

func toggle_single_luggage_door(idx: int) -> bool:
	if idx < 0 or idx >= 6 or (_physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH): return false
	_luggage_door_states[idx] = not _luggage_door_states[idx]
	_luggage_mode = _infer_luggage_mode()
	if _physics != null: _physics.consume_air(0.05)
	if _cockpit_animator != null: _cockpit_animator.set_luggage_targets(_luggage_door_states, false)
	_sync_animator_button_states()
	_emit_luggage_and_door_signals()
	return true

func toggle_kneeling() -> bool:
	_auto_kneel_active = false
	return set_kneeling(not (_physics.is_kneeling() if _physics != null else false))

func set_kneeling(enabled: bool) -> bool:
	if _physics == null or (enabled and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH): return false
	_physics.set_kneeling(enabled)
	var active_now: bool = _physics.is_kneeling()
	_last_reported_kneeling = active_now
	if EventBus != null: EventBus.bus_kneeling_changed.emit(active_now, GameConstants.KNEEL_OFFSET_M if active_now else 0.0)
	return true

# Lights, Wipers, Horn, Parking Brake & Retarder
func toggle_headlights() -> void: set_headlights(not _headlights_on)
func is_headlights_on() -> bool: return _headlights_on
func toggle_high_beam() -> void: set_high_beam(not _high_beam_on)
func is_high_beam_on() -> bool: return _high_beam_on
func toggle_turn_left() -> void: set_turn_signal(0 if _turn_dir < 0 else -1)
func toggle_turn_right() -> void: set_turn_signal(0 if _turn_dir > 0 else 1)
func is_hazard_on() -> bool: return _hazard_on
func cycle_wipers() -> void: set_wiper_level((_wiper_level + 1) % 4)
func get_wiper_level() -> int: return _wiper_level
func toggle_parking_brake() -> void:
	if _physics != null: set_parking_brake(not _physics.get_parking_brake())
func cycle_retarder() -> void:
	if _physics != null: set_retarder_level((_physics.get_retarder_level() + 1) % (GameConstants.RETARDER_MAX_LEVEL + 1))

func set_headlights(on: bool) -> void:
	_headlights_on = on
	if not _headlights_on: _high_beam_on = false
	if _calibrator != null: _calibrator.sync_headlights(_headlights_on, _high_beam_on)
	_sync_animator_button_states()
	if EventBus != null: EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)

func set_high_beam(on: bool) -> void:
	_high_beam_on = on
	if _high_beam_on and not _headlights_on: _headlights_on = true
	if _calibrator != null: _calibrator.sync_headlights(_headlights_on, _high_beam_on)
	_sync_animator_button_states()
	if EventBus != null: EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)

func set_turn_signal(dir: int) -> void:
	_turn_dir = clampi(dir, -1, 1)
	if _turn_dir != 0:
		_blink_timer = 0.0
		_blink_on = true
	if EventBus != null: EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)

func toggle_hazard() -> void:
	_hazard_on = not _hazard_on
	if _hazard_on:
		_blink_timer = 0.0
		_blink_on = true
	_sync_animator_button_states()
	if EventBus != null: EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)

func set_wiper_level(level: int) -> void:
	_wiper_level = clampi(level, 0, 3)
	if _cockpit_animator != null: _cockpit_animator.set_wiper_level(_wiper_level)
	_sync_animator_button_states()
	if EventBus != null: EventBus.bus_wipers_changed.emit(_wiper_level)

func set_horn_active(active: bool, horn_id: String = "air_horn") -> void:
	if _horn_active == active: return
	_horn_active = active
	if EventBus != null: EventBus.bus_horn_triggered.emit(horn_id, _horn_active)

func set_parking_brake(enabled: bool) -> void:
	if _physics == null: return
	_physics.set_parking_brake(enabled)
	_sync_animator_button_states()

func set_retarder_level(level: int) -> void:
	if _physics == null: return
	_physics.set_retarder_level(level)
	_sync_animator_button_states()

# Profile Sync, Ray-OBB Delegation & Frame Update
func apply_profile_settings() -> void:
	if ProfileState == null: return
	if _physics != null:
		_physics.set_gearbox_mode(ProfileState.gearbox_mode)
		var esc_val: Variant = ProfileState.get("esc_enabled")
		_physics.set_driver_assists(ProfileState.abs_enabled, ProfileState.tcs_enabled, ProfileState.hill_assist_enabled, bool(esc_val) if esc_val != null else true)
		if _last_profile_pax != ProfileState.passenger_count or not is_equal_approx(_last_profile_luggage, ProfileState.luggage_mass_kg) or not is_equal_approx(_last_profile_fuel_ratio, ProfileState.fuel_fill_ratio):
			_last_profile_pax = ProfileState.passenger_count
			_last_profile_luggage = ProfileState.luggage_mass_kg
			_last_profile_fuel_ratio = ProfileState.fuel_fill_ratio
			_physics.set_dynamic_load(ProfileState.passenger_count, ProfileState.luggage_mass_kg, ProfileState.fuel_fill_ratio)
	if _camera_rig != null:
		_camera_rig.set_mirrors_enabled(ProfileState.mirrors_enabled)
		_camera_rig.set_right_pip_enabled(ProfileState.right_pip_mirror_enabled)
		_camera_rig.apply_graphics_quality(ProfileState.graphics_quality)
		_camera_rig.apply_profile_camera_settings()
	var desired_livery: String = ProfileState.active_livery_path.strip_edges()
	if not desired_livery.is_empty() and desired_livery != get_active_livery_path():
		apply_custom_livery(desired_livery)

func try_interact_cockpit_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool: return _ray_interact.try_interact_cockpit(screen_pos, cam, self, _cockpit_animator) if _ray_interact != null else false
func try_interact_exterior_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool: return _ray_interact.try_interact_exterior(screen_pos, cam, _camera_rig, self) if _ray_interact != null else false

func _process(delta: float) -> void:
	var dt: float = clampf(delta, 0.0001, 0.05)
	if _hazard_on or _turn_dir != 0:
		_blink_timer += dt
		if _blink_timer >= TURN_BLINK_INTERVAL_SEC:
			_blink_timer -= TURN_BLINK_INTERVAL_SEC
			_blink_on = not _blink_on
	else:
		_blink_timer = 0.0
		_blink_on = false
	if _physics == null: return
	var cur_kneel: bool = _physics.is_kneeling()
	if cur_kneel != _last_reported_kneeling:
		_last_reported_kneeling = cur_kneel
		if not cur_kneel: _auto_kneel_active = false
		if EventBus != null: EventBus.bus_kneeling_changed.emit(cur_kneel, GameConstants.KNEEL_OFFSET_M if cur_kneel else 0.0)
	if _cockpit_animator != null:
		var tel: Dictionary = _physics.get_telemetry_snapshot()
		var brake_lit: bool = (float(tel.get("brake", 0.0)) > 0.05) or (int(tel.get("retarder_level", 0)) > 0 and float(tel.get("speed_kmh", 0.0)) > 6.0)
		_cockpit_animator.set_lights_state(_headlights_on, _high_beam_on, _turn_dir, _hazard_on, _blink_on, brake_lit, str(tel.get("gear_label", "N")) == "R")
		_cockpit_animator.update_animation(dt)

func _sync_animator_button_states() -> void:
	if _cockpit_animator == null: return
	var park_on: bool = _physics.get_parking_brake() if _physics != null else true
	var ret_on: bool = (_physics.get_retarder_level() > 0) if _physics != null else false
	_cockpit_animator.set_button_active_states(_headlights_on, _high_beam_on, _hazard_on, _wiper_level > 0, _front_door_open, is_any_luggage_door_open(), park_on, ret_on)

func _emit_luggage_and_door_signals() -> void:
	if EventBus == null: return
	var any_lugg: bool = is_any_luggage_door_open()
	EventBus.bus_luggage_doors_changed.emit(_luggage_mode_to_id(_luggage_mode), _luggage_door_states.duplicate())
	EventBus.bus_doors_changed.emit(_front_door_open or any_lugg)
	EventBus.bus_doors_state_changed.emit(_front_door_open, any_lugg)

func _infer_luggage_mode() -> int:
	var any_l: bool = _luggage_door_states[0] or _luggage_door_states[1] or _luggage_door_states[2]
	var any_r: bool = _luggage_door_states[3] or _luggage_door_states[4] or _luggage_door_states[5]
	if any_l and any_r: return GameConstants.LuggageDoorMode.ALL_OPEN
	if any_r: return GameConstants.LuggageDoorMode.RIGHT_ONLY
	if any_l: return GameConstants.LuggageDoorMode.LEFT_ONLY
	return GameConstants.LuggageDoorMode.CLOSED

func _luggage_mode_to_id(mode: int) -> String: return LUGGAGE_MODE_IDS[mode] if (mode >= 0 and mode < LUGGAGE_MODE_IDS.size()) else "CLOSED"
func _on_settings_changed() -> void: apply_profile_settings()
func _on_bus_camera_mode_changed(_mode_id: String) -> void:
	if _camera_rig != null: _update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())

func _update_cabin_visibility_for_camera(cam_mode: int) -> void:
	var is_1p: bool = (cam_mode == GameConstants.CameraMode.COCKPIT_1P)
	if _cabin_optimizer != null: _cabin_optimizer.set_cabin_visible(not is_1p)
	if _cockpit_animator != null: _cockpit_animator.set_cockpit_active(is_1p)

func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean: String = weather_id.strip_edges().to_lower()
	var wet: float = clampf(rain_intensity, 0.0, 1.0)
	if (clean == "wet_after_rain" or clean == "monsoon_rain" or clean == "rain") and wet <= 0.0: wet = 0.85
	elif (clean == "dry_sunny" or clean == "dry") and rain_intensity <= 0.0: wet = 0.0
	set_wetness(wet)
