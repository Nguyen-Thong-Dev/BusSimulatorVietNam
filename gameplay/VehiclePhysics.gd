class_name VehiclePhysics
extends RigidBody3D

# Heavy 12.18m Commercial Coach Physics Thin Facade (v0.1.21 -- ADR-0007 Modular Split).
# Delegates to 6 RefCounted domain submodules under gameplay/vehicle/ with zero-allocation
# physics stepping and full cold-start ignition, cruise control & damage durability parity.

const _DrivetrainScript := preload("res://gameplay/vehicle/VehicleDrivetrain.gd")
const _SuspensionScript := preload("res://gameplay/vehicle/EcasAirSuspension.gd")
const _SteeringScript := preload("res://gameplay/vehicle/SteeringAndEsc.gd")
const _BrakesScript := preload("res://gameplay/vehicle/AirBrakeThermal.gd")
const _RoadProfileScript := preload("res://gameplay/vehicle/RoadMicroProfile.gd")
const _CruiseDamageScript := preload("res://gameplay/vehicle/CruiseAndDamage.gd")

const GRAVITY_MPS2: float = 9.81
const WHEEL_COUNT: int = 4
const SHIFT_DURATION_SEC: float = 0.55
const TELEMETRY_EMIT_INTERVAL_SEC: float = 0.05
const FUEL_EMIT_INTERVAL_SEC: float = 0.25
const ROLLOVER_UP_Y_THRESHOLD: float = 0.55

var _drv: _DrivetrainScript = null
var _sus: _SuspensionScript = null
var _steer: _SteeringScript = null
var _brk: _BrakesScript = null
var _road: _RoadProfileScript = null
var _cd: _CruiseDamageScript = null

var _bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
var _bus_name: String = "BlueSky 45 Touring (BS-120S)"
var _bus_class_vi: String = "Xe Khach 45 Cho Duong Dai"
var _telemetry_snapshot: Dictionary = {}

var _input_throttle: float = 0.0
var _input_brake: float = 0.0
var _input_steer: float = 0.0
var _esc_active: bool = false

var _speed_mps: float = 0.0
var _speed_kmh: float = 0.0
var _slope_percent: float = 0.0
var _body_roll_deg: float = 0.0
var _body_pitch_deg: float = 0.0
var _prev_lin_vel: Vector3 = Vector3.ZERO
var _prev_vel_y: float = 0.0
var _vertical_accel_mps2: float = 0.0
var _g_lat: float = 0.0
var _g_lon: float = 0.0
var _sim_time: float = 0.0
var _pending_pose_reset: bool = false
var _pending_pose_xf: Transform3D = Transform3D.IDENTITY
var _pending_pose_ticks: int = 0
var _telemetry_emit_accum: float = 0.0
var _fuel_emit_accum: float = 0.0
var _drivetrain_dirty: bool = true

func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	collision_layer = GameConstants.LAYER_PLAYER_BUS
	collision_mask = GameConstants.MASK_BUS_COLLISION
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	can_sleep = false
	continuous_cd = false
	linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	linear_damp = 0.0
	angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	angular_damp = 0.08
	contact_monitor = true
	max_contacts_reported = 4
	_drv = _DrivetrainScript.new()
	_sus = _SuspensionScript.new()
	_steer = _SteeringScript.new()
	_brk = _BrakesScript.new()
	_road = _RoadProfileScript.new()
	_cd = _CruiseDamageScript.new()
	_sus.init_preallocated_wheel_states()
	_telemetry_snapshot["wheels"] = _sus.wheel_states
	_refresh_telemetry_dict()

func _ready() -> void:
	_sus.ensure_chassis_collider(self)
	if physics_material_override == null:
		var pm := PhysicsMaterial.new()
		pm.friction = 0.08
		pm.bounce = 0.0
		physics_material_override = pm
	_sus.init_ray_query(get_rid())
	_sus.recompute_arc_lifts()
	_sus.recompute_mass_and_cog(self, _drv.fuel_liters, false)
	_sus.prime_ecas_trim()
	_refresh_all_state()

func _exit_tree() -> void:
	if _sus != null: _sus.clear_resources()
	_telemetry_snapshot.clear()

# --- Frozen Public Configuration & Control APIs (contracts/vehicle_physics.md) ---
func configure_from_bus_data(bus_data: Dictionary) -> void:
	if bus_data.is_empty(): return
	_bus_id = str(bus_data.get("id", _bus_id))
	_bus_name = str(bus_data.get("name", _bus_name))
	_bus_class_vi = str(bus_data.get("class_vi", _bus_class_vi))
	_sus.configure(bus_data)
	_drv.configure(bus_data)
	_steer.configure(bus_data)
	_brk.configure(bus_data)
	_sus.ensure_chassis_collider(self)
	_sus.recompute_mass_and_cog(self, _drv.fuel_liters, true)
	_sus.prime_ecas_trim()
	_drivetrain_dirty = true
	_refresh_telemetry_dict()

func set_control_inputs(throttle: float, brake: float, steer: float) -> void:
	_input_throttle = clampf(throttle, 0.0, 1.0)
	_input_brake = clampf(brake, 0.0, 1.0)
	_input_steer = clampf(steer, -1.0, 1.0)
	if _input_brake > _CruiseDamageScript.CRUISE_BRAKE_DISENGAGE_THRESH: _cd.disengage_cruise()

func set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float) -> void:
	_sus.set_load(passengers, luggage_kg)
	var new_fuel_l: float = _drv.set_fuel_ratio(fuel_ratio)
	_sus.recompute_mass_and_cog(self, new_fuel_l, true)
	_sus.prime_ecas_trim()
	if _drv.is_engine_running() and _drv.fuel_liters <= _DrivetrainScript.FUEL_STALL_MIN_L: stop_engine()
	else: _refresh_telemetry_dict()

func set_driver_assists(abs_on: bool, tcs_on: bool, hill_assist_on: bool, esc_on: bool = true) -> void:
	_brk.set_assists(abs_on, hill_assist_on)
	_steer.set_assists(tcs_on, esc_on)
	_esc_active = _steer.esc_active
	_refresh_telemetry_dict()

func set_kneeling(enabled: bool) -> void:
	if _sus.set_kneeling(enabled, _speed_kmh): consume_air(0.18)
func set_gearbox_mode(mode: int) -> void:
	if _drv.set_gearbox_mode(mode):
		if not _drv.is_forward_gear(): _cd.disengage_cruise()
		_mark_drivetrain_dirty_and_emit()
func set_auto_gear(gear: int) -> void:
	if not _drv.set_auto_gear(gear, _speed_kmh): return
	if _drv.auto_gear == GameConstants.AutoGear.PARK: _brk.parking_brake = true
	if not _drv.is_forward_gear(): _cd.disengage_cruise()
	_mark_drivetrain_dirty_and_emit()
func shift_manual_gear(delta: int) -> void:
	if _drv.shift_manual_gear(delta, _speed_kmh):
		if not _drv.is_forward_gear(): _cd.disengage_cruise()
		_mark_drivetrain_dirty_and_emit()
func set_retarder_level(level: int) -> void:
	if _brk.set_retarder_level(level):
		if _brk.retarder_level > 0: _cd.disengage_cruise()
		_mark_drivetrain_dirty_and_emit()
func set_parking_brake(enabled: bool) -> void:
	if _brk.set_parking_brake(enabled):
		if _brk.is_parking_brake_engaged(): _cd.disengage_cruise()
		_mark_drivetrain_dirty_and_emit()

func set_wetness(wetness: float) -> void: _steer.set_wetness(wetness)
func set_road_zone_id(zone_id: String) -> void: _road.set_zone_id(zone_id)
func consume_air(bar_amount: float) -> void:
	if _brk.consume_air(bar_amount): _drivetrain_dirty = true

# --- v0.1.21 Cold-Start Ignition, Cruise Control & Durability APIs ---
func start_engine() -> bool:
	var ok: bool = _drv.start_engine(_cd.integrity_ratio)
	_refresh_telemetry_dict()
	return ok
func stop_engine() -> void:
	_drv.stop_engine()
	_cd.disengage_cruise()
	_refresh_telemetry_dict()
func toggle_engine() -> bool:
	if _drv.engine_state != GameConstants.EngineState.OFF:
		stop_engine()
		return false
	return start_engine()
func set_engine_running(running: bool) -> void:
	_drv.set_engine_running(running)
	if not running: _cd.disengage_cruise()
	_refresh_telemetry_dict()
func is_engine_running() -> bool: return _drv.is_engine_running()
func get_engine_state() -> int: return _drv.get_engine_state()

func toggle_cruise_control() -> bool: return set_cruise_control(not _cd.is_cruise_active())
func set_cruise_control(enabled: bool) -> bool:
	var active: bool = _cd.set_cruise_control(enabled, _drv.is_engine_running(), _drv.is_forward_gear(), _brk.is_parking_brake_engaged(), _speed_kmh, _input_brake, _brk.retarder_level)
	_refresh_telemetry_dict()
	return active
func adjust_cruise_speed(delta_kmh: float) -> float:
	var target: float = _cd.adjust_cruise_speed(delta_kmh)
	_refresh_telemetry_dict()
	return target
func is_cruise_active() -> bool: return _cd.is_cruise_active()
func get_cruise_target_kmh() -> float: return _cd.get_cruise_target_kmh()
func get_integrity_ratio() -> float: return _cd.get_integrity_ratio()
func get_power_scale() -> float: return _cd.get_power_scale()
func get_smooth_steer() -> float: return _steer.smooth_steer
func step_blinker_auto_cancel(turn_dir: int, enabled: bool = true) -> bool: return _cd.update_blinker_auto_cancel(turn_dir, _steer.smooth_steer, enabled)

func set_integrity_ratio(ratio: float) -> void:
	_cd.set_integrity_ratio(ratio, global_position if is_inside_tree() else Vector3.ZERO)
	if _drv.is_engine_running() and _cd.is_destroyed(): stop_engine()
	else: _refresh_telemetry_dict()

func apply_emergency_service(fuel_ratio: float, integrity_ratio: float) -> void:
	if fuel_ratio >= 0.0:
		var new_fuel_l: float = _drv.set_fuel_ratio(fuel_ratio)
		_sus.recompute_mass_and_cog(self, new_fuel_l, true)
		_sus.prime_ecas_trim()
		if EventBus != null: EventBus.bus_fuel_changed.emit(_drv.fuel_liters, _drv.fuel_capacity_l)
	if integrity_ratio >= 0.0: _cd.set_integrity_ratio(integrity_ratio, global_position if is_inside_tree() else Vector3.ZERO)
	_refresh_telemetry_dict()

func get_specs_summary() -> Dictionary:
	var out: Dictionary = {"bus_id": _bus_id, "bus_name": _bus_name, "class_vi": _bus_class_vi}
	_sus.write_specs_summary(out)
	_drv.write_specs_summary(out)
	_brk.write_specs_summary(out)
	return out

func _zero_kinematic_state() -> void:
	_prev_lin_vel = Vector3.ZERO; _prev_vel_y = 0.0; _vertical_accel_mps2 = 0.0
	_g_lat = 0.0; _g_lon = 0.0; _speed_mps = 0.0; _speed_kmh = 0.0

func teleport_pose(target_xf: Transform3D) -> void:
	global_transform = target_xf
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	sleeping = false
	if is_inside_tree():
		var body_rid: RID = get_rid()
		if body_rid.is_valid():
			PhysicsServer3D.body_set_state(body_rid, PhysicsServer3D.BODY_STATE_TRANSFORM, target_xf)
			PhysicsServer3D.body_set_state(body_rid, PhysicsServer3D.BODY_STATE_LINEAR_VELOCITY, Vector3.ZERO)
			PhysicsServer3D.body_set_state(body_rid, PhysicsServer3D.BODY_STATE_ANGULAR_VELOCITY, Vector3.ZERO)
	_pending_pose_reset = true; _pending_pose_xf = target_xf; _pending_pose_ticks = 2
	_zero_kinematic_state()
	_drv.reset_on_teleport(); _brk.reset_on_teleport(); _steer.reset_on_teleport()
	_sus.reset_on_teleport(); _cd.reset_on_teleport(); _road.reset_odometer()
	_esc_active = false
	_refresh_all_state()

func rescue_upright(safe_xf: Transform3D) -> void:
	_input_throttle = 0.0; _input_brake = 0.0; _input_steer = 0.0
	_drv.reset_on_rescue(); _brk.reset_on_rescue(); _sus.reset_on_rescue()
	_steer.reset_on_rescue(); _cd.reset_on_rescue()
	teleport_pose(safe_xf)
	_mark_drivetrain_dirty_and_emit()

func apply_origin_shift(delta: Vector3) -> void:
	if not delta.is_finite() or delta.length_squared() <= 1e-8: return
	if is_inside_tree():
		var next_xf: Transform3D = global_transform
		next_xf.origin += delta
		global_transform = next_xf
		var body_rid: RID = get_rid()
		if body_rid.is_valid():
			PhysicsServer3D.body_set_state(body_rid, PhysicsServer3D.BODY_STATE_TRANSFORM, next_xf)
	else:
		transform.origin += delta
	if _pending_pose_reset: _pending_pose_xf.origin += delta
	if _cd != null: _cd.shift_origin(delta)
	if _sus != null:
		for i: int in range(WHEEL_COUNT):
			if _sus.w_grounded[i]:
				_sus.w_contact_pt[i] += delta
				if i < _sus.wheel_states.size(): (_sus.wheel_states[i] as Dictionary)["contact_point"] = _sus.w_contact_pt[i]

func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
	if _pending_pose_reset and _pending_pose_ticks > 0:
		state.transform = _pending_pose_xf
		state.linear_velocity = Vector3.ZERO
		state.angular_velocity = Vector3.ZERO
		_pending_pose_ticks -= 1
		if _pending_pose_ticks <= 0: _pending_pose_reset = false
		return
	if _cd != null: _cd.inspect_body_contacts(state)

# --- Public State & Telemetry Accessors ---
func get_telemetry_snapshot() -> Dictionary: return _telemetry_snapshot
func get_wheel_states() -> Array: return _sus.wheel_states
func get_road_zone_id() -> String: return _road.get_zone_id()
func get_speed_kmh() -> float: return _speed_kmh
func get_engine_rpm() -> float: return _drv.engine_rpm
func get_gear_label() -> String: return _drv.get_gear_label()
func is_rolled_over() -> bool: return (global_basis.y.y < ROLLOVER_UP_Y_THRESHOLD) if is_inside_tree() else false
func get_parking_brake() -> bool: return _brk.is_parking_brake_engaged()
func get_retarder_level() -> int: return _brk.retarder_level
func get_gearbox_mode() -> int: return _drv.gearbox_mode
func get_auto_gear() -> int: return _drv.auto_gear
func get_current_gear() -> int: return _drv.get_current_gear()
func is_kneeling() -> bool: return _sus.kneeling_enabled
func get_air_pressure_bar() -> float: return _brk.air_pressure_bar
func get_fuel_ratio() -> float: return _drv.get_fuel_ratio()

# --- Main Fixed-Timestep Vehicle Physics Loop (Zero Allocations) ---
func _physics_process(delta: float) -> void:
	if delta <= 0.0: return
	var dt: float = minf(delta, 0.0333)
	_sim_time += dt
	if _pending_pose_reset and _pending_pose_ticks > 0:
		_zero_kinematic_state()
		_refresh_telemetry_dict()
		return
	var space_state: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state if get_world_3d() != null else null
	if space_state == null: return

	var bus_xf: Transform3D = global_transform
	var bus_basis: Basis = bus_xf.basis
	var bus_pos: Vector3 = bus_xf.origin
	var bus_fwd: Vector3 = -bus_basis.z
	var bus_right: Vector3 = bus_basis.x
	var bus_up: Vector3 = bus_basis.y
	var forward_mps: float = linear_velocity.dot(bus_fwd)
	_speed_mps = Vector2(linear_velocity.x, linear_velocity.z).length()
	_speed_kmh = _speed_mps * 3.6
	_road.advance(forward_mps, dt)
	_slope_percent = bus_fwd.y * 100.0
	_body_pitch_deg = rad_to_deg(asin(clampf(bus_fwd.y, -1.0, 1.0)))
	_body_roll_deg = rad_to_deg(asin(clampf(-bus_right.y, -1.0, 1.0)))
	var dv_g: Vector3 = (linear_velocity - _prev_lin_vel) / (dt * GRAVITY_MPS2)
	_prev_lin_vel = linear_velocity
	var g_alpha: float = clampf(dt * 10.0, 0.0, 1.0)
	_g_lat = lerpf(_g_lat, clampf(dv_g.dot(bus_right), -3.0, 3.0), g_alpha)
	_g_lon = lerpf(_g_lon, clampf(dv_g.dot(bus_fwd), -3.0, 3.0), g_alpha)
	_vertical_accel_mps2 = clampf((linear_velocity.y - _prev_vel_y) / dt, -35.0, 35.0)
	_prev_vel_y = linear_velocity.y

	_sus.step_kneeling(_speed_kmh, dt)
	_steer.step_steering(_input_steer, _speed_kmh, _sus.wheelbase_m, _sus.front_track_m, dt)
	_sus.step_wheel_rays_and_suspension(self, space_state, bus_xf, bus_pos, bus_up, _speed_mps, _body_roll_deg, _g_lon, _steer.w_steer_rad, _road, dt)

	var drive_throttle: float = _cd.step_cruise(_drv.is_engine_running(), _drv.is_forward_gear(), _brk.is_parking_brake_engaged(), _speed_kmh, _slope_percent, _input_throttle, _input_brake, _brk.retarder_level, dt)
	var active_gear_ratio: float = _drv.step_drivetrain(drive_throttle, _input_brake, _brk.is_parking_brake_engaged(), forward_mps, _speed_kmh, _slope_percent, _sus.wheel_radius_m, dt, _cd.get_power_scale(), _cd.integrity_ratio)
	if not _drv.is_engine_running(): _cd.disengage_cruise()
	_brk.step_air_and_brakes(_input_brake, _drv.is_engine_running(), _drv.fuel_liters > _DrivetrainScript.FUEL_STALL_MIN_L, _drv.engine_rpm, _drv.idle_rpm, _drv.redline_rpm, _speed_mps, _steer.wetness, dt)
	if _drv.consume_dirty() or _brk.consume_dirty(): _drivetrain_dirty = true

	_steer.step_esc_and_stability(self, bus_up, bus_fwd, bus_right, forward_mps, _speed_mps, _speed_kmh, _sus.grounded_wheels, _sus.total_mass_kg, _sus.wheelbase_m)
	_esc_active = _steer.esc_active
	_steer.apply_tire_forces(self, bus_pos, bus_basis, bus_up, bus_fwd, bus_right, forward_mps, _speed_mps, _speed_kmh, _slope_percent, drive_throttle, _input_brake, active_gear_ratio, _sus, _drv, _brk, dt)
	_steer.apply_aero_drag(self, _speed_mps)

	if angular_velocity.length_squared() > 20.25: angular_velocity = angular_velocity.normalized() * 4.5
	if linear_velocity.length_squared() > 2025.0: linear_velocity = linear_velocity.normalized() * 45.0
	if _cd.step_collision_impact(bus_pos, _sim_time) and _drv.is_engine_running() and _cd.is_destroyed():
		_drv.stop_engine()
		_cd.disengage_cruise()
	_refresh_all_state()
	_emit_periodic_signals(dt)

func _refresh_all_state() -> void:
	_sus.refresh_wheel_state_dicts(_steer.w_steer_rad, _steer.w_spin_rad, _steer.w_lon_slip, _steer.w_lat_slip_deg, _brk.w_abs_active, _steer.w_tcs_active)
	_refresh_telemetry_dict()

func _refresh_telemetry_dict() -> void:
	_telemetry_snapshot["speed_kmh"] = _speed_kmh
	_telemetry_snapshot["speed_mps"] = _speed_mps
	_telemetry_snapshot["throttle"] = _input_throttle
	_telemetry_snapshot["brake"] = _input_brake
	_telemetry_snapshot["slope_percent"] = _slope_percent
	_telemetry_snapshot["is_rolled_over"] = is_rolled_over()
	_telemetry_snapshot["body_roll_deg"] = _body_roll_deg
	_telemetry_snapshot["body_pitch_deg"] = _body_pitch_deg
	_telemetry_snapshot["vertical_accel_mps2"] = _vertical_accel_mps2
	_telemetry_snapshot["g_lat"] = _g_lat
	_telemetry_snapshot["g_lon"] = _g_lon
	_drv.write_telemetry(_telemetry_snapshot)
	_steer.write_telemetry(_telemetry_snapshot)
	_brk.write_telemetry(_telemetry_snapshot)
	_sus.write_telemetry(_telemetry_snapshot)
	_cd.write_telemetry(_telemetry_snapshot)

func _emit_periodic_signals(dt: float) -> void:
	if EventBus == null: return
	_telemetry_emit_accum += dt
	if _telemetry_emit_accum >= TELEMETRY_EMIT_INTERVAL_SEC:
		_telemetry_emit_accum = 0.0
		EventBus.bus_speed_changed.emit(_speed_kmh, _drv.engine_rpm, _drv.get_gear_label())
		EventBus.bus_telemetry_updated.emit(_telemetry_snapshot)
		if _drivetrain_dirty:
			_emit_drivetrain_signal()
			_drivetrain_dirty = false
	_fuel_emit_accum += dt
	if _fuel_emit_accum >= FUEL_EMIT_INTERVAL_SEC:
		_fuel_emit_accum = 0.0
		EventBus.bus_fuel_changed.emit(_drv.fuel_liters, _drv.fuel_capacity_l)
		_emit_drivetrain_signal()

func _mark_drivetrain_dirty_and_emit() -> void:
	_drivetrain_dirty = true
	_emit_drivetrain_signal()

func _emit_drivetrain_signal() -> void:
	if EventBus != null: EventBus.bus_drivetrain_changed.emit(_drv.gearbox_mode, _drv.auto_gear, _drv.get_current_gear(), _brk.retarder_level, _brk.is_parking_brake_engaged(), _brk.air_pressure_bar)
