class_name BusController
extends Node3D

# Flagship Coach Thin Facade Orchestrator (v0.1.21 — vn_bluesky_45 BlueSky 45 Touring)
# Delegates PBR/lights to BusMaterialCalibrator, livery to BusLiveryLoader, cabin MultiMesh/sockets
# to BusCabinOptimizer, 3D Ray-OBB to CockpitRayInteract, and doors/lights/wipers/blinker to
# BusSystemsController while keeping < 400 lines and 100% public API parity.

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _CockpitAnimatorScript := preload("res://gameplay/CockpitAnimator.gd")
const _CameraRigScript := preload("res://gameplay/CameraRig.gd")
const _MaterialCalibratorScript := preload("res://gameplay/vehicle/BusMaterialCalibrator.gd")
const _LiveryLoaderScript := preload("res://gameplay/vehicle/BusLiveryLoader.gd")
const _CabinOptimizerScript := preload("res://gameplay/vehicle/BusCabinOptimizer.gd")
const _RayInteractScript := preload("res://gameplay/vehicle/CockpitRayInteract.gd")
const _SystemsScript := preload("res://gameplay/vehicle/BusSystemsController.gd")

const TURN_BLINK_INTERVAL_SEC: float = _SystemsScript.TURN_BLINK_INTERVAL_SEC
const DOOR_SPEED_LOCK_KMH: float = _SystemsScript.DOOR_SPEED_LOCK_KMH
const LUGGAGE_MODE_IDS: PackedStringArray = _SystemsScript.LUGGAGE_MODE_IDS
const MAX_CUSTOM_LIVERY_BYTES: int = _LiveryLoaderScript.MAX_CUSTOM_LIVERY_BYTES
const MAX_CUSTOM_LIVERY_DIM: int = _LiveryLoaderScript.MAX_CUSTOM_LIVERY_DIM

var _bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
var _bus_data: Dictionary = {}
var _last_profile_pax: int = -1
var _last_profile_luggage: float = -1.0
var _last_profile_fuel_ratio: float = -1.0
var _last_profile_integrity_ratio: float = -1.0
var _signals_connected: bool = false
var _last_rev_cam_active: bool = false
var _photo_mode_active: bool = false
var _windshield_wetness: float = 0.0
var _windshield_night_factor: float = 0.0
var _wiper_clear_mask: float = 0.0
var _prev_wiper_angle_deg: float = 0.0

var _physics: _VehiclePhysicsScript = null
var _bus_visual: Node3D = null
var _cockpit_animator: _CockpitAnimatorScript = null
var _camera_rig: _CameraRigScript = null
var _calibrator: _MaterialCalibratorScript = _MaterialCalibratorScript.new()
var _livery_loader: _LiveryLoaderScript = _LiveryLoaderScript.new()
var _cabin_optimizer: _CabinOptimizerScript = _CabinOptimizerScript.new()
var _ray_interact: _RayInteractScript = _RayInteractScript.new()
var _sys: _SystemsScript = _SystemsScript.new()

func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE

func _ready() -> void:
	_set_signals_connected(true)

func _exit_tree() -> void:
	_set_signals_connected(false)
	for sub: RefCounted in [_calibrator, _livery_loader, _cabin_optimizer, _ray_interact, _sys]:
		if sub != null: sub.call("cleanup")
	_calibrator = null; _livery_loader = null; _cabin_optimizer = null; _ray_interact = null; _sys = null
	_bus_visual = null; _cockpit_animator = null; _camera_rig = null; _physics = null

func _set_signals_connected(enable: bool) -> void:
	if _signals_connected == enable or EventBus == null: return
	for pair: Array in [
		[EventBus.settings_changed, _on_settings_changed],
		[EventBus.weather_changed, _on_weather_changed],
		[EventBus.bus_camera_mode_changed, _on_bus_camera_mode_changed],
		[EventBus.bus_collision_impact, _on_bus_collision_impact],
		[EventBus.time_of_day_changed, _on_time_of_day_changed],
		[EventBus.sandbox_time_preset_requested, _on_time_preset_requested],
	]:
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
	if ProfileState != null: _calibrator.set_graphics_quality(ProfileState.graphics_quality)
	_calibrator.setup_cabin_lights(_physics)
	_calibrator.setup_windshield_fx(_physics, _bus_visual)
	var env_l: Node = get_parent().get_node_or_null("EnvironmentLighting") if get_parent() != null else null
	if env_l != null and env_l.has_method("get_current_hour_24"):
		_windshield_night_factor = _compute_night_factor(float(env_l.call("get_current_hour_24")))
	_calibrator.sync_cockpit_day_fill(_windshield_night_factor)
	_cockpit_animator.bind_bus_nodes(_bus_visual, _physics, _bus_data)
	_camera_rig.setup(_physics, _bus_visual, _bus_data)
	_last_profile_fuel_ratio = -1.0
	_last_profile_integrity_ratio = -1.0
	_wiper_clear_mask = 0.0
	_prev_wiper_angle_deg = 0.0
	apply_profile_settings()
	_livery_loader.apply_initial_livery(_calibrator.get_shared_livery_material(), _calibrator.get_default_livery_texture(), _bus_data)
	_update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())
	_calibrator.update_windshield_fx(_windshield_wetness, 0.0, get_wiper_level(), _wiper_clear_mask, _windshield_night_factor)
	_sys.emit_initial_states(_calibrator, _cockpit_animator, _physics)
	if EventBus != null:
		EventBus.bus_specs_updated.emit(get_specs_summary())
		EventBus.bus_engine_state_changed.emit(_physics.get_engine_state(), _physics.is_engine_running())
	return _bus_visual != null

func _ensure_subsystems() -> void:
	if _calibrator == null: _calibrator = _MaterialCalibratorScript.new()
	if _livery_loader == null: _livery_loader = _LiveryLoaderScript.new()
	if _cabin_optimizer == null: _cabin_optimizer = _CabinOptimizerScript.new()
	if _ray_interact == null: _ray_interact = _RayInteractScript.new()
	if _sys == null: _sys = _SystemsScript.new()
	_physics = _ensure_child("VehiclePhysics", _VehiclePhysicsScript) as _VehiclePhysicsScript
	_cockpit_animator = _ensure_child("CockpitAnimator", _CockpitAnimatorScript) as _CockpitAnimatorScript
	_camera_rig = _ensure_child("CameraRig", _CameraRigScript) as _CameraRigScript

func _ensure_child(node_name: String, script_res: Script) -> Node:
	var existing: Node = get_node_or_null(node_name)
	if existing != null: return existing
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
func get_cabin_led_emissive_material() -> StandardMaterial3D: return _calibrator.get_cabin_led_emissive_material() if _calibrator != null else null
func get_reflection_probe() -> ReflectionProbe: return _calibrator.get_reflection_probe() if _calibrator != null else null
func get_windshield_fx_node() -> MeshInstance3D: return _calibrator.get_windshield_fx_node() if _calibrator != null else null
func get_cockpit_day_fill_light() -> OmniLight3D: return _calibrator.get_cockpit_day_fill_light() if _calibrator != null else null
func get_headlight_center() -> SpotLight3D: return _calibrator.get_headlight_center() if _calibrator != null else null
func get_headlight_beams_mesh() -> MeshInstance3D: return _calibrator.get_headlight_beams_mesh() if _calibrator != null else null
func get_specs_summary() -> Dictionary: return _physics.get_specs_summary() if _physics != null else {}
func get_passenger_seat_anchors() -> Array[Transform3D]: return _cabin_optimizer.get_passenger_seat_anchors() if _cabin_optimizer != null else []
func get_cabin_multimesh_stats() -> Dictionary: return _cabin_optimizer.get_cabin_multimesh_stats() if _cabin_optimizer != null else {}
func get_socket_node(socket_name: String) -> Node3D: return _cabin_optimizer.get_socket_node(socket_name) if _cabin_optimizer != null else null
func get_all_socket_names() -> PackedStringArray: return _cabin_optimizer.get_all_socket_names() if _cabin_optimizer != null else PackedStringArray()

# Physics, Engine, Cruise, Durability, Load & Pose Forwarders
func set_control_inputs(throttle: float, brake: float, steer: float) -> void:
	if _physics != null: _physics.set_control_inputs(throttle, brake, steer)
func set_wetness(wetness: float) -> void:
	_windshield_wetness = clampf(wetness, 0.0, 1.0)
	if _physics != null: _physics.set_wetness(_windshield_wetness)
	if _calibrator != null and _cockpit_animator != null:
		_calibrator.update_windshield_fx(_windshield_wetness, _cockpit_animator.get_wiper_angle_deg(), _cockpit_animator.get_wiper_level(), _wiper_clear_mask, _windshield_night_factor)
func set_road_zone_id(zone_id: String) -> void:
	if _physics != null: _physics.set_road_zone_id(zone_id)
func set_gearbox_mode(mode: int) -> void:
	if _physics != null: _physics.set_gearbox_mode(mode)
func set_auto_gear(gear: int) -> void:
	if _physics != null: _physics.set_auto_gear(gear)
func shift_manual_gear(delta: int) -> void:
	if _physics != null: _physics.shift_manual_gear(delta)
func start_engine() -> bool: return _physics.start_engine() if _physics != null else false
func stop_engine() -> void:
	if _physics != null: _physics.stop_engine()
func toggle_engine() -> bool: return _physics.toggle_engine() if _physics != null else false
func set_engine_running(running: bool) -> void:
	if _physics != null: _physics.set_engine_running(running)
func is_engine_running() -> bool: return _physics.is_engine_running() if _physics != null else false
func get_engine_state() -> int: return _physics.get_engine_state() if _physics != null else GameConstants.EngineState.OFF
func toggle_cruise_control() -> bool: return _physics.toggle_cruise_control() if _physics != null else false
func set_cruise_control(enabled: bool) -> bool: return _physics.set_cruise_control(enabled) if _physics != null else false
func adjust_cruise_speed(delta_kmh: float) -> float: return _physics.adjust_cruise_speed(delta_kmh) if _physics != null else 0.0
func is_cruise_active() -> bool: return _physics.is_cruise_active() if _physics != null else false
func get_cruise_target_kmh() -> float: return _physics.get_cruise_target_kmh() if _physics != null else 0.0
func get_integrity_ratio() -> float: return _physics.get_integrity_ratio() if _physics != null else 1.0
func set_integrity_ratio(ratio: float) -> void:
	if _physics != null: _physics.set_integrity_ratio(ratio)
func apply_emergency_service(fuel_ratio: float, integrity_ratio: float) -> void:
	if _physics != null: _physics.apply_emergency_service(fuel_ratio, integrity_ratio)
	sync_state_to_profile(true)
func sync_state_to_profile(save_now: bool = false) -> void:
	if ProfileState == null or _physics == null: return
	ProfileState.set_bus_fuel_ratio(_physics.get_fuel_ratio(), _bus_id)
	ProfileState.set_bus_integrity_ratio(_physics.get_integrity_ratio(), _bus_id)
	_last_profile_fuel_ratio = ProfileState.get_bus_fuel_ratio(_bus_id)
	_last_profile_integrity_ratio = ProfileState.get_bus_integrity_ratio(_bus_id)
	if save_now: ProfileState.save_profile()
func set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float) -> void:
	if _physics == null: return
	_physics.set_dynamic_load(passengers, luggage_kg, fuel_ratio)
	if EventBus != null: EventBus.bus_specs_updated.emit(get_specs_summary())
func teleport_to_transform(xf: Transform3D) -> void:
	if _physics != null: _physics.teleport_pose(xf)
	if _camera_rig != null: _camera_rig.sync_immediate()
	if _calibrator != null and _sys != null and (_sys.headlights_on or _sys.flash_high_beam): _calibrator.sync_headlight_shader_globals()
func rescue_upright(safe_xf: Transform3D) -> void:
	if _physics != null: _physics.rescue_upright(safe_xf)
	if _camera_rig != null: _camera_rig.sync_immediate()
	if _calibrator != null and _sys != null and (_sys.headlights_on or _sys.flash_high_beam): _calibrator.sync_headlight_shader_globals()
func apply_origin_shift(delta: Vector3) -> void:
	if _physics != null and is_instance_valid(_physics):
		_physics.apply_origin_shift(delta)
	if _calibrator != null and _sys != null and (_sys.headlights_on or _sys.flash_high_beam): _calibrator.sync_headlight_shader_globals()

# Doors, Luggage, Kneeling, Lights, Cabin Lights, Wipers, Horn, Parking & Retarder
func toggle_front_door() -> bool: return set_front_door_open(not _sys.front_door_open)
func is_front_door_open() -> bool: return _sys.front_door_open if _sys != null else false
func get_luggage_doors_mode() -> int: return _sys.luggage_mode if _sys != null else 0
func get_luggage_door_states() -> Array[bool]: return _sys.luggage_door_states.duplicate() if _sys != null else []
func is_kneeling() -> bool: return _physics.is_kneeling() if _physics != null else false
func is_any_luggage_door_open() -> bool: return _sys.is_any_luggage_door_open() if _sys != null else false
func toggle_all_luggage_doors() -> bool: return set_luggage_doors_mode(GameConstants.LuggageDoorMode.CLOSED if is_any_luggage_door_open() else GameConstants.LuggageDoorMode.ALL_OPEN)
func set_front_door_open(open: bool) -> bool: return _sys.set_front_door_open(open, _physics, _cockpit_animator)
func cycle_luggage_doors() -> int:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH: return _sys.luggage_mode
	set_luggage_doors_mode((_sys.luggage_mode + 1) % 4)
	return _sys.luggage_mode
func set_luggage_doors_mode(mode: int) -> bool: return _sys.set_luggage_doors_mode(mode, _physics, _cockpit_animator)
func toggle_single_luggage_door(idx: int) -> bool: return _sys.toggle_single_luggage_door(idx, _physics, _cockpit_animator)
func toggle_kneeling() -> bool:
	_sys.auto_kneel_active = false
	return set_kneeling(not is_kneeling())
func set_kneeling(enabled: bool) -> bool: return _sys.set_kneeling(enabled, _physics)
func toggle_headlights() -> void: set_headlights(not _sys.headlights_on)
func is_headlights_on() -> bool: return _sys.headlights_on if _sys != null else false
func toggle_high_beam() -> void: set_high_beam(not _sys.high_beam_on)
func is_high_beam_on() -> bool: return _sys.high_beam_on if _sys != null else false
func set_headlights(on: bool) -> void: _sys.set_headlights(on, _calibrator, _cockpit_animator, _physics)
func set_high_beam(on: bool) -> void: _sys.set_high_beam(on, _calibrator, _cockpit_animator, _physics)
func set_flash_high_beam(active: bool) -> void: _sys.set_flash_high_beam(active, _calibrator)
func cycle_cabin_lights() -> int:
	set_cabin_light_mode((_sys.cabin_light_mode + 1) % 3)
	return _sys.cabin_light_mode
func set_cabin_light_mode(mode: int) -> void: _sys.set_cabin_light_mode(mode, _calibrator)
func get_cabin_light_mode() -> int: return _sys.cabin_light_mode if _sys != null else 0
func toggle_turn_left() -> void: set_turn_signal(0 if _sys.turn_dir < 0 else -1)
func toggle_turn_right() -> void: set_turn_signal(0 if _sys.turn_dir > 0 else 1)
func set_turn_signal(dir: int) -> void: _sys.set_turn_signal(dir)
func is_hazard_on() -> bool: return _sys.hazard_on if _sys != null else false
func toggle_hazard() -> void: _sys.toggle_hazard(_cockpit_animator, _physics)
func cycle_wipers() -> void: set_wiper_level((_sys.wiper_level + 1) % 4)
func get_wiper_level() -> int: return _sys.wiper_level if _sys != null else 0
func set_wiper_level(level: int) -> void: _sys.set_wiper_level(level, _cockpit_animator, _physics)
func set_horn_active(active: bool, horn_id: String = "air_horn") -> void: _sys.set_horn_active(active, horn_id)
func toggle_parking_brake() -> void:
	if _physics != null: set_parking_brake(not _physics.get_parking_brake())
func set_parking_brake(enabled: bool) -> void:
	if _physics == null: return
	_physics.set_parking_brake(enabled)
	_sys.sync_animator_buttons(_cockpit_animator, _physics)
func cycle_retarder() -> void:
	if _physics != null: set_retarder_level((_physics.get_retarder_level() + 1) % (GameConstants.RETARDER_MAX_LEVEL + 1))
func set_retarder_level(level: int) -> void:
	if _physics == null: return
	_physics.set_retarder_level(level)
	_sys.sync_animator_buttons(_cockpit_animator, _physics)

# Profile Sync, Ray-OBB Delegation & Frame Update
func apply_profile_settings() -> void:
	if ProfileState == null: return
	if _physics != null:
		_physics.set_gearbox_mode(ProfileState.gearbox_mode)
		var esc_val: Variant = ProfileState.get("esc_enabled")
		_physics.set_driver_assists(ProfileState.abs_enabled, ProfileState.tcs_enabled, ProfileState.hill_assist_enabled, bool(esc_val) if esc_val != null else true)
		var prof_fuel: float = ProfileState.get_bus_fuel_ratio(_bus_id)
		if _last_profile_pax != ProfileState.passenger_count or not is_equal_approx(_last_profile_luggage, ProfileState.luggage_mass_kg) or not is_equal_approx(_last_profile_fuel_ratio, prof_fuel):
			_last_profile_pax = ProfileState.passenger_count
			_last_profile_luggage = ProfileState.luggage_mass_kg
			_last_profile_fuel_ratio = prof_fuel
			_physics.set_dynamic_load(ProfileState.passenger_count, ProfileState.luggage_mass_kg, prof_fuel)
		var prof_hp: float = ProfileState.get_bus_integrity_ratio(_bus_id)
		if not is_equal_approx(_last_profile_integrity_ratio, prof_hp):
			_last_profile_integrity_ratio = prof_hp
			_physics.set_integrity_ratio(prof_hp)
	if _calibrator != null:
		_calibrator.set_graphics_quality(ProfileState.graphics_quality)
	if _camera_rig != null:
		_camera_rig.set_mirrors_enabled(ProfileState.mirrors_enabled)
		_camera_rig.set_right_pip_enabled(ProfileState.right_pip_mirror_enabled)
		_camera_rig.apply_graphics_quality(ProfileState.graphics_quality)
		_camera_rig.apply_profile_camera_settings()
	var desired_livery: String = ProfileState.active_livery_path.strip_edges()
	if not desired_livery.is_empty() and desired_livery != get_active_livery_path():
		apply_custom_livery(desired_livery)

func try_interact_cockpit_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool: return _ray_interact.try_interact_cockpit(screen_pos, cam, self, _cockpit_animator) if _ray_interact != null else false
func try_hit_cockpit_horn(screen_pos: Vector2, cam: Camera3D) -> bool: return _ray_interact.try_hit_cockpit_horn(screen_pos, cam) if _ray_interact != null else false
func try_interact_exterior_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool: return _ray_interact.try_interact_exterior(screen_pos, cam, _camera_rig, self) if _ray_interact != null else false

func _process(delta: float) -> void:
	var dt: float = clampf(delta, 0.0001, 0.05)
	if _sys != null: _sys.tick(dt, _physics)
	if _physics == null: return
	var tel: Dictionary = _physics.get_telemetry_snapshot()
	var is_rev: bool = (str(tel.get("gear_label", "N")) == "R")
	if _camera_rig != null and is_rev != _last_rev_cam_active:
		_last_rev_cam_active = is_rev
		_camera_rig.set_reverse_cam_active(is_rev)
	if _cockpit_animator != null and _sys != null:
		var brake_lit: bool = (float(tel.get("brake", 0.0)) > 0.05) or (int(tel.get("retarder_level", 0)) > 0 and float(tel.get("speed_kmh", 0.0)) > 6.0)
		_cockpit_animator.set_lights_state(_sys.headlights_on or _sys.flash_high_beam, _sys.high_beam_on or _sys.flash_high_beam, _sys.turn_dir, _sys.hazard_on, _sys.blink_on, brake_lit, is_rev)
		_cockpit_animator.update_animation(dt)
		if _calibrator != null:
			var w_ang: float = _cockpit_animator.get_wiper_angle_deg()
			var w_lvl: int = _cockpit_animator.get_wiper_level()
			var w_vel: float = absf(w_ang - _prev_wiper_angle_deg) / maxf(dt, 0.001)
			_prev_wiper_angle_deg = w_ang
			if w_lvl > 0:
				if w_vel > 8.0:
					_wiper_clear_mask = move_toward(_wiper_clear_mask, 1.0, dt * (1.25 + 0.35 * float(w_lvl)))
				else:
					_wiper_clear_mask = move_toward(_wiper_clear_mask, 0.72, dt * 0.12 * _windshield_wetness)
			else:
				var refill_rate: float = (0.16 + 0.24 * _windshield_wetness) if _windshield_wetness > 0.03 else 0.50
				_wiper_clear_mask = move_toward(_wiper_clear_mask, 0.0, dt * refill_rate)
			_calibrator.update_windshield_fx(_windshield_wetness, w_ang, w_lvl, _wiper_clear_mask, _windshield_night_factor)
			if _sys.headlights_on or _sys.flash_high_beam:
				_calibrator.sync_headlight_shader_globals()

func _on_settings_changed() -> void: apply_profile_settings()
func _on_bus_collision_impact(intensity: float, _integrity_ratio: float, _impact_pos: Vector3) -> void:
	if _camera_rig != null: _camera_rig.trigger_collision_shake(intensity)
func _on_bus_camera_mode_changed(_mode_id: String) -> void:
	if _camera_rig != null and not _photo_mode_active: _update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())
func set_photo_mode_active(active: bool) -> void:
	_photo_mode_active = active
	if active:
		if _cabin_optimizer != null: _cabin_optimizer.set_cabin_visible(true)
		if _cockpit_animator != null: _cockpit_animator.set_cockpit_active(true)
		if _calibrator != null:
			_calibrator.set_windshield_fx_visible(false)
			_calibrator.set_headlight_beams_1p_mode(false)
	elif _camera_rig != null:
		_update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())
func step_photo_mode_animation(dt: float) -> void:
	if _cockpit_animator == null or _sys == null: return
	var safe_dt: float = clampf(dt, 0.0001, 0.05)
	_cockpit_animator.set_lights_state(_sys.headlights_on or _sys.flash_high_beam, _sys.high_beam_on or _sys.flash_high_beam, _sys.turn_dir, _sys.hazard_on, _sys.blink_on, false, false)
	_cockpit_animator.update_animation(safe_dt)
	if _calibrator != null and (_sys.headlights_on or _sys.flash_high_beam): _calibrator.sync_headlight_shader_globals()
func _update_cabin_visibility_for_camera(cam_mode: int) -> void:
	var is_1p: bool = (cam_mode == GameConstants.CameraMode.COCKPIT_1P)
	if _cabin_optimizer != null: _cabin_optimizer.set_cabin_visible(not is_1p)
	if _cockpit_animator != null: _cockpit_animator.set_cockpit_active(is_1p)
	if _calibrator != null:
		_calibrator.set_windshield_fx_visible(is_1p)
		_calibrator.set_headlight_beams_1p_mode(is_1p)
func _compute_night_factor(hour_24: float) -> float:
	var h: float = fposmod(hour_24, 24.0)
	if h < 5.0 or h >= 20.0: return 1.0
	if h < 7.0: return clampf(1.0 - (h - 5.0) * 0.5, 0.0, 1.0)
	if h < 17.0: return 0.0
	return clampf((h - 17.0) / 3.0, 0.0, 1.0)
func _apply_lighting_night_factor(nf: float) -> void:
	_windshield_night_factor = clampf(nf, 0.0, 1.0)
	if _calibrator != null:
		_calibrator.sync_cockpit_day_fill(_windshield_night_factor)
		if _cockpit_animator != null:
			_calibrator.update_windshield_fx(_windshield_wetness, _cockpit_animator.get_wiper_angle_deg(), _cockpit_animator.get_wiper_level(), _wiper_clear_mask, _windshield_night_factor)
func _on_time_of_day_changed(hour_24: float) -> void: _apply_lighting_night_factor(_compute_night_factor(hour_24))
func _on_time_preset_requested(preset: int) -> void:
	var p: int = posmod(preset, 3)
	_apply_lighting_night_factor(1.0 if p == GameConstants.TimePreset.NIGHT else (0.15 if p == GameConstants.TimePreset.SUNSET else 0.0))
func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean: String = weather_id.strip_edges().to_lower()
	var wet: float = clampf(rain_intensity, 0.0, 1.0)
	if (clean == "wet_after_rain" or clean == "monsoon_rain" or clean == "rain") and wet <= 0.0: wet = 0.85
	elif (clean == "dry_sunny" or clean == "dry") and rain_intensity <= 0.0: wet = 0.0
	set_wetness(wet)
