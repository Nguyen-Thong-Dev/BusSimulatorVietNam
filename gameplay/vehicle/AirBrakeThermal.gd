extends RefCounted

# Pneumatic 10-Bar Air-Brake Reservoir, ~0.15s Valve Slew & Progressive Pedal Curve,
# ABS Modulation, Thermal Heating/Cooling & Fade (>320 C), <3.5 Bar Spring-Brake Lock,
# 3-Level Zero-Heat Rear Propshaft Retarder, Hill-Start Assist & Parking Brake.
# Strictly zero per-frame allocations during fixed physics stepping.

const GRAVITY_MPS2: float = 9.81
const WHEEL_COUNT: int = 4
const SERVICE_BRAKE_DUAL_CIRCUIT_MULT: float = 1.05
const PARKING_HOLD_TORQUE_NM: float = 38000.0
const HILL_ASSIST_SLOPE_PCT: float = 3.0

# --- Configured Braking Specs ---
var air_max_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var air_low_bar: float = GameConstants.AIR_PRESSURE_LOW_BAR
var air_spring_lock_bar: float = GameConstants.AIR_PRESSURE_SPRING_LOCK_BAR
var max_service_torque_nm: float = 38000.0
var front_brake_bias: float = 0.44
var brake_valve_rise_rate: float = 6.5
var brake_valve_fall_rate: float = 7.5
var brake_pedal_exponent: float = 1.35
var retarder_max_nm: float = 2800.0
var retarder_levels: PackedFloat32Array = PackedFloat32Array([0.0, 0.35, 0.70, 1.0])
var brake_ambient_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var brake_fade_start_c: float = GameConstants.BRAKE_TEMP_FADE_START_C
var brake_max_c: float = GameConstants.BRAKE_TEMP_MAX_C

# --- Live Air, Thermal, Retarder, ABS & Hill-Assist State ---
var effective_brake: float = 0.0
var retarder_level: int = 0
var retarder_torque_nm: float = 0.0
var parking_brake: bool = true
var spring_brake_locked: bool = false
var air_pressure_bar: float = 9.2
var prev_brake_input: float = 0.0
var brake_air_charge: float = 0.0
var brake_temp_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var brake_fade_factor: float = 1.0

var abs_enabled: bool = true
var hill_assist_enabled: bool = true
var abs_any_active: bool = false
var hill_assist_active: bool = false
var abs_pulse_phase: float = 0.0
var w_abs_active: Array[bool] = [false, false, false, false]

# --- Per-Step Scratch Values (Zero Allocations) ---
var _step_air_brake_scale: float = 1.0
var _step_retarder_axle_force_n: float = 0.0
var _step_park_engaged: bool = true
var _step_pedal_brake: float = 0.0
var _step_service_brake_n: float = 0.0
var _dirty: bool = false


func configure(bus_data: Dictionary) -> void:
	var brk: Dictionary = bus_data.get("braking") as Dictionary if bus_data.get("braking") is Dictionary else {}
	if not brk.is_empty():
		air_max_bar = maxf(float(brk.get("air_max_bar", air_max_bar)), 6.0)
		air_low_bar = clampf(float(brk.get("air_low_bar", air_low_bar)), 2.5, air_max_bar - 1.0)
		air_spring_lock_bar = clampf(float(brk.get("air_spring_lock_bar", air_spring_lock_bar)), 1.5, air_low_bar)
		max_service_torque_nm = maxf(float(brk.get("max_service_torque_nm", max_service_torque_nm)), 10000.0)
		front_brake_bias = clampf(float(brk.get("front_brake_bias", front_brake_bias)), 0.25, 0.65)
		brake_valve_rise_rate = clampf(float(brk.get("brake_valve_rise_rate", brake_valve_rise_rate)), 2.0, 20.0)
		brake_valve_fall_rate = clampf(float(brk.get("brake_valve_fall_rate", brake_valve_fall_rate)), 2.0, 20.0)
		brake_pedal_exponent = clampf(float(brk.get("brake_pedal_exponent", brake_pedal_exponent)), 1.0, 2.0)
		retarder_max_nm = maxf(float(brk.get("retarder_max_nm", retarder_max_nm)), 500.0)
		var raw_rl: Variant = brk.get("retarder_levels", null)
		if raw_rl is Array and (raw_rl as Array).size() >= 2:
			var rlv := PackedFloat32Array()
			for v: Variant in (raw_rl as Array):
				rlv.append(clampf(float(v), 0.0, 1.0))
			retarder_levels = rlv
		brake_ambient_c = float(brk.get("brake_ambient_c", brake_ambient_c))
		brake_fade_start_c = float(brk.get("brake_fade_start_c", brake_fade_start_c))
		brake_max_c = float(brk.get("brake_max_c", brake_max_c))

	brake_temp_c = brake_ambient_c
	brake_fade_factor = 1.0
	air_pressure_bar = minf(9.2, air_max_bar)


func set_assists(abs_on: bool, hill_assist_on: bool) -> void:
	abs_enabled = abs_on
	hill_assist_enabled = hill_assist_on


func set_retarder_level(level: int) -> bool:
	var max_lvl: int = mini(GameConstants.RETARDER_MAX_LEVEL, maxi(retarder_levels.size() - 1, 0))
	var clamped: int = clampi(level, 0, max_lvl)
	if retarder_level == clamped:
		return false
	retarder_level = clamped
	return true


func set_parking_brake(enabled: bool) -> bool:
	if parking_brake == enabled:
		return false
	parking_brake = enabled
	consume_air(0.25)
	if EventBus != null:
		EventBus.bus_air_brake_release.emit(true, 0.90 if not enabled else 0.65)
	return true


func consume_air(bar_amount: float) -> bool:
	if bar_amount <= 0.0:
		return false
	if ProfileState != null and not ProfileState.realism_air_brake_overheat:
		air_pressure_bar = maxf(air_pressure_bar, minf(9.0, air_max_bar))
		return false
	air_pressure_bar = clampf(air_pressure_bar - bar_amount, 0.0, air_max_bar)
	if air_pressure_bar < air_spring_lock_bar:
		spring_brake_locked = true
		_dirty = true
		return true
	return false


func is_parking_brake_engaged() -> bool:
	return parking_brake or spring_brake_locked


func consume_dirty() -> bool:
	if _dirty:
		_dirty = false
		return true
	return false


func reset_on_teleport() -> void:
	effective_brake = 0.0
	for i: int in range(WHEEL_COUNT):
		w_abs_active[i] = false


func reset_on_rescue() -> void:
	effective_brake = 0.0
	spring_brake_locked = false
	brake_temp_c = brake_ambient_c
	brake_fade_factor = 1.0
	air_pressure_bar = maxf(air_pressure_bar, 8.5)


func step_air_and_brakes(
	input_brake: float,
	engine_running: bool,
	has_fuel: bool,
	engine_rpm: float,
	idle_rpm: float,
	redline_rpm: float,
	speed_mps: float,
	wetness: float,
	dt: float
) -> void:
	var air_thermal_realism: bool = ProfileState.realism_air_brake_overheat if ProfileState != null else true

	# Pneumatic brake valve pressure build-up (~0.15s rise) & smooth release
	var brk_rate: float = brake_valve_rise_rate if input_brake > effective_brake else brake_valve_fall_rate
	effective_brake = move_toward(effective_brake, input_brake, brk_rate * dt)

	# Compressor recharges reservoir ONLY when engine is RUNNING and has fuel
	if engine_running and has_fuel and air_pressure_bar < air_max_bar:
		var rpm_norm: float = clampf((engine_rpm - idle_rpm) / maxf(redline_rpm - idle_rpm, 100.0), 0.0, 1.0)
		var charge_rate: float = 0.085 + 0.165 * rpm_norm
		air_pressure_bar = minf(air_pressure_bar + charge_rate * dt, air_max_bar)

	# Service brake application consumes reservoir air; release emits pneumatic hiss
	var brake_delta: float = input_brake - prev_brake_input
	if brake_delta > 0.015:
		if air_thermal_realism:
			var air_use: float = brake_delta * 0.24
			air_pressure_bar = maxf(air_pressure_bar - air_use, 0.0)
		brake_air_charge = minf(brake_air_charge + brake_delta, 1.0)
	elif input_brake > 0.15:
		if air_thermal_realism:
			air_pressure_bar = maxf(air_pressure_bar - 0.025 * input_brake * dt, 0.0)
		brake_air_charge = maxf(brake_air_charge, input_brake)

	if prev_brake_input > 0.18 and input_brake <= 0.05 and brake_air_charge >= 0.20:
		if EventBus != null:
			EventBus.bus_air_brake_release.emit(false, clampf(brake_air_charge, 0.25, 1.0))
		brake_air_charge = 0.0
	prev_brake_input = input_brake

	if not air_thermal_realism:
		air_pressure_bar = maxf(air_pressure_bar, minf(9.0, air_max_bar))
		if spring_brake_locked:
			spring_brake_locked = false
			_dirty = true
		brake_temp_c = brake_ambient_c
		brake_fade_factor = 1.0
		return

	# Spring-brake emergency lock below 3.5 bar; releases once compressor rebuilds >= 4.8 bar
	if air_pressure_bar < air_spring_lock_bar:
		if not spring_brake_locked:
			spring_brake_locked = true
			_dirty = true
	elif spring_brake_locked and air_pressure_bar >= 4.8:
		spring_brake_locked = false
		_dirty = true

	# Cooling airflow on brake drums/discs (independent of retarder)
	var airflow_cool: float = (0.0045 + 0.00063 * speed_mps) * (1.0 + 0.25 * wetness)
	brake_temp_c = maxf(brake_temp_c - (brake_temp_c - brake_ambient_c) * airflow_cool * dt, brake_ambient_c)

	# Thermal brake fade above 320 C down to 0.42 effectiveness at 650 C
	if brake_temp_c <= brake_fade_start_c:
		brake_fade_factor = 1.0
	else:
		var fade_t: float = clampf((brake_temp_c - brake_fade_start_c) / maxf(brake_max_c - brake_fade_start_c, 1.0), 0.0, 1.0)
		brake_fade_factor = lerpf(1.0, 0.42, fade_t)


func begin_tire_brake_step(
	signed_gear_ratio: float,
	input_throttle: float,
	speed_kmh: float,
	slope_percent: float,
	wheel_radius_m: float,
	final_drive: float,
	is_auto_park: bool,
	dt: float
) -> void:
	abs_pulse_phase += dt * 42.0
	abs_any_active = false
	hill_assist_active = false
	_step_service_brake_n = 0.0

	# Air-pressure brake effectiveness scaling below 4.5 bar
	_step_air_brake_scale = 1.0
	if air_pressure_bar < air_low_bar:
		var air_t: float = clampf((air_pressure_bar - air_spring_lock_bar) / maxf(air_low_bar - air_spring_lock_bar, 0.2), 0.0, 1.0)
		_step_air_brake_scale = lerpf(0.35, 1.0, air_t)

	# 3-Level Propshaft Retarder (Rear Axle ONLY, ZERO brake heat)
	var ret_frac: float = retarder_levels[retarder_level] if retarder_level < retarder_levels.size() else 0.0
	var ret_speed_ramp: float = clampf((speed_kmh - 4.0) / 14.0, 0.0, 1.0)
	retarder_torque_nm = retarder_max_nm * ret_frac * ret_speed_ramp
	_step_retarder_axle_force_n = (retarder_torque_nm * final_drive) / maxf(wheel_radius_m, 0.3)

	# Hill-Start Assist check: in Drive/Manual/Reverse on slope >= 3% while nearly stopped with no throttle
	var in_drive_or_rev: bool = absf(signed_gear_ratio) > 0.0
	if hill_assist_enabled and in_drive_or_rev and not is_parking_brake_engaged() and input_throttle < 0.04 and speed_kmh < 1.8 and absf(slope_percent) >= HILL_ASSIST_SLOPE_PCT:
		hill_assist_active = true

	_step_park_engaged = is_parking_brake_engaged() or is_auto_park
	_step_pedal_brake = pow(effective_brake, brake_pedal_exponent) if effective_brake > 0.0001 else 0.0


func clear_wheel_abs(wheel_idx: int) -> void:
	w_abs_active[wheel_idx] = false


func compute_wheel_brake_force(
	wheel_idx: int,
	is_front: bool,
	fz: float,
	max_grip_n: float,
	v_lon: float,
	w_fwd: Vector3,
	eng_brake_force_n: float,
	total_mass_kg: float,
	wheel_radius_m: float,
	dt: float
) -> float:
	# Service brake force (pneumatic valve + progressive pedal curve + thermal fade + air pressure scaled)
	var bias: float = (front_brake_bias * 0.5) if is_front else ((1.0 - front_brake_bias) * 0.5)
	var req_service_n: float = (max_service_torque_nm * SERVICE_BRAKE_DUAL_CIRCUIT_MULT * bias * _step_pedal_brake * brake_fade_factor * _step_air_brake_scale) / maxf(wheel_radius_m, 0.3)

	# Rear Retarder + Engine Brake (rear wheels only)
	var req_retarder_n: float = (_step_retarder_axle_force_n + eng_brake_force_n) * 0.5 if not is_front else 0.0

	# Parking / Spring Brake (rear wheels only)
	var req_park_n: float = (PARKING_HOLD_TORQUE_NM * 0.5 / maxf(wheel_radius_m, 0.3)) if (_step_park_engaged and not is_front) else 0.0

	# Hill-Start Assist gentle hold against rollback
	var req_hill_n: float = (fz * 0.45) if hill_assist_active else 0.0

	var total_resist_req: float = req_service_n + req_retarder_n + req_park_n + req_hill_n

	# ABS modulation when service braking approaches tire lockup limit
	w_abs_active[wheel_idx] = false
	if abs_enabled and effective_brake > 0.15 and absf(v_lon) > 2.2 and req_service_n > max_grip_n * 0.86:
		w_abs_active[wheel_idx] = true
		abs_any_active = true
		var pulse: float = 0.84 + 0.12 * sin(abs_pulse_phase + float(wheel_idx) * 1.4)
		req_service_n = minf(req_service_n, max_grip_n * pulse)
		total_resist_req = req_service_n + req_retarder_n + req_park_n

	# Smooth viscous stop clamping at very low speed to prevent numerical sign oscillation
	var fx_brake: float = 0.0
	if absf(v_lon) > 0.02:
		var stop_cap: float = absf(v_lon) * (total_mass_kg * 0.25) / dt
		fx_brake = -signf(v_lon) * minf(total_resist_req, stop_cap)
	elif _step_park_engaged or effective_brake > 0.05 or hill_assist_active:
		# Static slope holding force cancelling gravity component along wheel forward axis
		var grav_along_fwd: float = (-GRAVITY_MPS2 * Vector3.UP).dot(w_fwd) * (total_mass_kg * 0.25)
		var hold_cap: float = minf(total_resist_req, max_grip_n)
		fx_brake = clampf(-grav_along_fwd - v_lon * (total_mass_kg * 2.2), -hold_cap, hold_cap)

	# Track service brake thermal work (Retarder & Park do NOT heat service brakes)
	if req_service_n > 1.0 and absf(v_lon) > 0.1:
		var actual_svc: float = minf(req_service_n, absf(fx_brake))
		_step_service_brake_n += actual_svc

	return fx_brake


func finish_tire_brake_step(
	body: RigidBody3D,
	grounded_wheels: int,
	speed_mps: float,
	forward_mps: float,
	dt: float
) -> void:
	# Accumulate brake thermal heating strictly from service brake power (kW)
	var air_thermal_realism: bool = ProfileState.realism_air_brake_overheat if ProfileState != null else true
	if air_thermal_realism:
		if _step_service_brake_n > 10.0 and absf(forward_mps) > 0.2:
			var brake_power_kw: float = _step_service_brake_n * absf(forward_mps) * 0.001
			brake_temp_c = minf(brake_temp_c + brake_power_kw * 0.036 * dt, brake_max_c)
	else:
		brake_temp_c = brake_ambient_c
		brake_fade_factor = 1.0

	# Zero-creep static slope brake lock when fully stopped with parking brake on
	if _step_park_engaged and grounded_wheels >= 2 and speed_mps < 0.08:
		body.linear_velocity = body.linear_velocity.lerp(Vector3.ZERO, clampf(dt * 18.0, 0.0, 1.0))
		body.angular_velocity = body.angular_velocity.lerp(Vector3.ZERO, clampf(dt * 14.0, 0.0, 1.0))


func write_telemetry(snap: Dictionary) -> void:
	snap["retarder_level"] = retarder_level
	snap["retarder_torque_nm"] = retarder_torque_nm
	snap["parking_brake"] = is_parking_brake_engaged()
	snap["spring_brake_locked"] = spring_brake_locked
	snap["air_pressure_bar"] = air_pressure_bar
	snap["air_max_bar"] = air_max_bar
	snap["air_low_warning"] = air_pressure_bar < air_low_bar
	snap["brake_temp_c"] = brake_temp_c
	snap["brake_fade_factor"] = brake_fade_factor
	snap["abs_enabled"] = abs_enabled
	snap["abs_active"] = abs_any_active
	snap["hill_assist_enabled"] = hill_assist_enabled
	snap["hill_assist_active"] = hill_assist_active


func write_specs_summary(out: Dictionary) -> void:
	out["retarder_max_nm"] = retarder_max_nm
	out["air_max_bar"] = air_max_bar
