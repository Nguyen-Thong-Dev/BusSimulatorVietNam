extends RefCounted

# Cruise Control PI Governor, RigidBody3D Collision Impact & Durability Power Loss,
# and Auto-Cancel Turn Signal Helper (v0.1.21 -- ADR-0007 Domain Submodule).
# Strictly zero per-frame allocations during fixed physics stepping.

const IMPACT_COOLDOWN_SEC: float = 0.45
const IMPACT_OBSTACLE_MIN_SPEED_MPS: float = 3.2
const IMPACT_OBSTACLE_MIN_SHOCK_MPS: float = 1.4
const IMPACT_ROAD_CLIFF_MIN_MPS: float = 3.2
const IMPACT_VERTICAL_SLAM_MIN_MPS: float = 5.5
const IMPACT_ROAD_NORMAL_DOT_MAX: float = 0.65
const STALL_INTEGRITY_THRESHOLD: float = 0.005
const START_INTEGRITY_MIN: float = 0.01
const CRUISE_BRAKE_DISENGAGE_THRESH: float = 0.05
const BLINKER_ARM_STEER: float = 0.35
const BLINKER_CANCEL_STEER: float = 0.10

# --- Cruise Control State ---
var cruise_active: bool = false
var cruise_target_kmh: float = 0.0
var _cruise_integral: float = 0.0
var _cruise_throttle: float = 0.0

# --- Durability & Collision Impact State ---
var integrity_ratio: float = 1.0
var last_impact_time: float = -10.0
var _prev_integrate_vel: Vector3 = Vector3.ZERO
var _has_prev_integrate_vel: bool = false
var _pending_impact_mps: float = 0.0
var _pending_impact_pos: Vector3 = Vector3.ZERO

# --- Auto-Cancel Turn Signal State ---
var _blinker_armed_dir: int = 0


func is_cruise_active() -> bool:
	return cruise_active


func get_cruise_target_kmh() -> float:
	return cruise_target_kmh


func get_cruise_throttle() -> float:
	return _cruise_throttle if cruise_active else 0.0


func toggle_cruise_control(
	engine_running: bool,
	is_forward_gear: bool,
	parking_brake: bool,
	speed_kmh: float,
	input_brake: float = 0.0,
	retarder_level: int = 0
) -> bool:
	return set_cruise_control(
		not cruise_active,
		engine_running,
		is_forward_gear,
		parking_brake,
		speed_kmh,
		input_brake,
		retarder_level
	)


func set_cruise_control(
	enabled: bool,
	engine_running: bool,
	is_forward_gear: bool,
	parking_brake: bool,
	speed_kmh: float,
	input_brake: float = 0.0,
	retarder_level: int = 0
) -> bool:
	if not enabled:
		disengage_cruise()
		return false

	if (
		not engine_running
		or not is_forward_gear
		or parking_brake
		or speed_kmh < GameConstants.CRUISE_MIN_SPEED_KMH
		or input_brake > CRUISE_BRAKE_DISENGAGE_THRESH
		or retarder_level > 0
	):
		disengage_cruise()
		return false

	if cruise_active:
		return true

	cruise_target_kmh = clampf(
		float(round(speed_kmh)),
		GameConstants.CRUISE_MIN_SPEED_KMH,
		GameConstants.CRUISE_MAX_SPEED_KMH
	)
	cruise_active = true
	_cruise_integral = clampf(0.18 + (cruise_target_kmh / 100.0) * 0.22, 0.15, 0.45)
	_cruise_throttle = _cruise_integral
	_emit_cruise_changed()
	return true


func adjust_cruise_speed(delta_kmh: float) -> float:
	if not cruise_active:
		return cruise_target_kmh
	var next_target: float = clampf(
		float(round(cruise_target_kmh + delta_kmh)),
		GameConstants.CRUISE_MIN_SPEED_KMH,
		GameConstants.CRUISE_MAX_SPEED_KMH
	)
	if not is_equal_approx(next_target, cruise_target_kmh):
		cruise_target_kmh = next_target
		_emit_cruise_changed()
	return cruise_target_kmh


func disengage_cruise() -> void:
	if not cruise_active:
		_cruise_integral = 0.0
		_cruise_throttle = 0.0
		return
	cruise_active = false
	_cruise_integral = 0.0
	_cruise_throttle = 0.0
	_emit_cruise_changed()


func step_cruise(
	engine_running: bool,
	is_forward_gear: bool,
	parking_brake: bool,
	speed_kmh: float,
	slope_percent: float,
	player_throttle: float,
	input_brake: float,
	retarder_level: int,
	dt: float
) -> float:
	if not cruise_active:
		_cruise_throttle = 0.0
		return player_throttle

	if (
		not engine_running
		or not is_forward_gear
		or parking_brake
		or input_brake > CRUISE_BRAKE_DISENGAGE_THRESH
		or retarder_level > 0
		or speed_kmh < GameConstants.CRUISE_DISENGAGE_SPEED_KMH
	):
		disengage_cruise()
		return player_throttle

	var err_kmh: float = cruise_target_kmh - speed_kmh
	if err_kmh < -1.5:
		_cruise_integral = maxf(_cruise_integral + err_kmh * 0.12 * dt, 0.0)
	else:
		_cruise_integral = clampf(_cruise_integral + err_kmh * 0.045 * dt, 0.0, 0.90)

	var grade_ff: float = clampf(slope_percent * 0.055, 0.0, 0.45)
	_cruise_throttle = clampf(err_kmh * 0.14 + _cruise_integral + grade_ff, 0.0, 1.0)
	return maxf(player_throttle, _cruise_throttle)


func get_integrity_ratio() -> float:
	return integrity_ratio


func is_destroyed() -> bool:
	return integrity_ratio <= STALL_INTEGRITY_THRESHOLD


func can_start_engine() -> bool:
	return integrity_ratio > START_INTEGRITY_MIN


func set_integrity_ratio(ratio: float, bus_pos: Vector3 = Vector3.ZERO) -> void:
	var clamped: float = clampf(ratio, 0.0, 1.0)
	var changed: bool = not is_equal_approx(clamped, integrity_ratio)
	integrity_ratio = clamped
	if changed and EventBus != null:
		EventBus.bus_damage_changed.emit(integrity_ratio, bus_pos)


func get_power_scale() -> float:
	if integrity_ratio <= STALL_INTEGRITY_THRESHOLD:
		return 0.0
	var threshold: float = GameConstants.DAMAGE_POWER_LOSS_THRESHOLD
	if integrity_ratio >= threshold:
		return 1.0
	var min_scale: float = 1.0 - GameConstants.DAMAGE_MAX_POWER_PENALTY
	var span: float = maxf(threshold - START_INTEGRITY_MIN, 0.01)
	var t: float = clampf((integrity_ratio - START_INTEGRITY_MIN) / span, 0.0, 1.0)
	return lerpf(min_scale, 1.0, t)


func inspect_body_contacts(state: PhysicsDirectBodyState3D) -> void:
	var cur_vel: Vector3 = state.linear_velocity
	if not _has_prev_integrate_vel:
		_prev_integrate_vel = cur_vel
		_has_prev_integrate_vel = true
		return
	var n_contacts: int = state.get_contact_count()
	if n_contacts > 0:
		var bus_up: Vector3 = state.transform.basis.y.normalized()
		var dv_len: float = (cur_vel - _prev_integrate_vel).length()
		var prev_spd: float = Vector2(_prev_integrate_vel.x, _prev_integrate_vel.z).length()
		var inv_m: float = state.inverse_mass
		var rolled: bool = bus_up.y < 0.55
		for i: int in range(n_contacts):
			var n: Vector3 = state.get_contact_local_normal(i)
			var n_len_sq: float = n.length_squared()
			var n_len: float = sqrt(n_len_sq) if n_len_sq > 0.0001 else 1.0
			var up_dot: float = absf(n.dot(bus_up) / n_len) if n_len_sq > 0.0001 else 1.0
			var imp_dv: float = state.get_contact_impulse(i).length() * inv_m
			var closing_mps: float = absf(_prev_integrate_vel.dot(n) / n_len) if n_len_sq > 0.0001 else 0.0
			var shock_mps: float = maxf(imp_dv, dv_len)
			var col_obj: Object = state.get_contact_collider_object(i)
			var col_layer: int = (col_obj as CollisionObject3D).collision_layer if (col_obj is CollisionObject3D) else GameConstants.LAYER_STATIC_PROPS
			var is_road_only: bool = (col_layer == GameConstants.LAYER_ROAD_TERRAIN)
			var qual_mps: float = 0.0
			if not is_road_only:
				var obs_mps: float = maxf(closing_mps, shock_mps)
				if obs_mps >= IMPACT_OBSTACLE_MIN_SHOCK_MPS or prev_spd >= IMPACT_OBSTACLE_MIN_SPEED_MPS:
					qual_mps = maxf(obs_mps, prev_spd * 0.55)
			elif rolled and (prev_spd >= IMPACT_OBSTACLE_MIN_SPEED_MPS or shock_mps >= IMPACT_OBSTACLE_MIN_SHOCK_MPS):
				qual_mps = maxf(shock_mps, prev_spd * 0.65)
			elif up_dot < IMPACT_ROAD_NORMAL_DOT_MAX and maxf(closing_mps, shock_mps) >= IMPACT_ROAD_CLIFF_MIN_MPS:
				qual_mps = maxf(closing_mps, shock_mps)
			elif shock_mps >= IMPACT_VERTICAL_SLAM_MIN_MPS:
				qual_mps = shock_mps
			if qual_mps > _pending_impact_mps:
				_pending_impact_mps = qual_mps
				# Godot 4 get_contact_local_position() already returns world-space coordinates on this body.
				_pending_impact_pos = state.get_contact_local_position(i)
	_prev_integrate_vel = cur_vel


func step_collision_impact(
	bus_pos: Vector3,
	sim_time: float
) -> bool:
	var impact_mps: float = _pending_impact_mps
	var impact_pos: Vector3 = _pending_impact_pos if (_pending_impact_pos != Vector3.ZERO and _pending_impact_pos.is_finite()) else bus_pos
	_pending_impact_mps = 0.0
	_pending_impact_pos = Vector3.ZERO
	if impact_mps <= 0.0:
		return false
	if (sim_time - last_impact_time) <= IMPACT_COOLDOWN_SEC:
		return false
	last_impact_time = sim_time
	var intensity: float = clampf((impact_mps - 2.0) / 14.0, 0.15, 1.0)
	var dmg: float = clampf(intensity * 0.16, 0.01, 0.16)
	integrity_ratio = maxf(integrity_ratio - dmg, 0.0)
	if EventBus != null:
		EventBus.bus_damage_changed.emit(integrity_ratio, impact_pos)
		EventBus.bus_collision_impact.emit(intensity, integrity_ratio, impact_pos)
	return true


func reset_blinker_auto_cancel() -> void:
	_blinker_armed_dir = 0


func update_blinker_auto_cancel(turn_dir: int, smooth_steer: float, enabled: bool) -> bool:
	if not enabled or turn_dir == 0:
		_blinker_armed_dir = 0
		return false
	if _blinker_armed_dir != 0 and _blinker_armed_dir != turn_dir:
		_blinker_armed_dir = 0
	var aligned_steer: float = smooth_steer * float(turn_dir)
	if _blinker_armed_dir == 0:
		if aligned_steer >= BLINKER_ARM_STEER:
			_blinker_armed_dir = turn_dir
		return false
	if aligned_steer < BLINKER_CANCEL_STEER:
		_blinker_armed_dir = 0
		return true
	return false


func shift_origin(delta: Vector3) -> void:
	if not delta.is_finite() or delta.length_squared() <= 1e-8:
		return
	if (_pending_impact_mps > 0.0 or _pending_impact_pos != Vector3.ZERO) and _pending_impact_pos.is_finite():
		_pending_impact_pos += delta


func reset_on_teleport() -> void:
	disengage_cruise()
	_blinker_armed_dir = 0
	_prev_integrate_vel = Vector3.ZERO
	_has_prev_integrate_vel = false
	_pending_impact_mps = 0.0
	_pending_impact_pos = Vector3.ZERO


func reset_on_rescue() -> void:
	disengage_cruise()
	_blinker_armed_dir = 0
	_prev_integrate_vel = Vector3.ZERO
	_has_prev_integrate_vel = false
	_pending_impact_mps = 0.0
	_pending_impact_pos = Vector3.ZERO


func write_telemetry(snap: Dictionary) -> void:
	snap["cruise_active"] = cruise_active
	snap["cruise_target_kmh"] = cruise_target_kmh
	snap["integrity_ratio"] = integrity_ratio
	snap["power_scale"] = get_power_scale()
	snap["is_destroyed"] = is_destroyed()


func _emit_cruise_changed() -> void:
	if EventBus != null:
		EventBus.bus_cruise_control_changed.emit(cruise_active, cruise_target_kmh)
