extends RefCounted

# Heavy-Coach 9.5L I6 Turbo Diesel Engine, Cold-Start Ignition, 6-Speed AUTO/MANUAL Gearbox,
# VGT Spool, Reflected Driveline Inertia, Grade-Adaptive Low-Gear ECU Protection & Fuel Burn.
# Strictly zero per-frame allocations during fixed physics stepping.

const GRAVITY_MPS2: float = 9.81
const AIR_DENSITY_KG_M3: float = 1.20
const SHIFT_DURATION_SEC: float = 0.55
const CRANK_RPM: float = 240.0
const FUEL_START_MIN_L: float = 0.05
const FUEL_STALL_MIN_L: float = 0.01
const INTEGRITY_START_MIN: float = 0.01
const INTEGRITY_STALL_MIN: float = 0.005

# --- Engine Specs ---
var engine_model: String = "BS-D950 9.5L I6 Turbo Intercooler"
var displacement_l: float = 9.5
var max_power_hp: float = 375.0
var max_power_kw: float = 276.0
var max_power_rpm: float = 1900.0
var max_torque_nm: float = 1800.0
var peak_torque_rpm_range: Array = [1000, 1400]
var idle_rpm: float = 620.0
var redline_rpm: float = 2250.0
var max_turbo_bar: float = 2.1
var turbo_spool_rate: float = 1.45
var off_boost_torque_floor: float = 0.52
var throttle_rise_rate: float = 2.4
var throttle_fall_rate: float = 4.2
var engine_brake_nm: float = 420.0
var torque_curve_rpms: PackedFloat32Array = PackedFloat32Array([600.0, 800.0, 1000.0, 1200.0, 1400.0, 1600.0, 1900.0, 2100.0, 2250.0])
var torque_curve_nms: PackedFloat32Array = PackedFloat32Array([920.0, 1280.0, 1740.0, 1800.0, 1800.0, 1680.0, 1390.0, 1120.0, 760.0])

# --- Gearbox & Drivetrain Specs ---
var drivetrain_layout: String = "RWD"
var drive_layout: String:
	get: return drivetrain_layout
	set(v): drivetrain_layout = v
var gearbox_model: String = "BS-6MT 6-Cap"
var gear_ratios: PackedFloat32Array = PackedFloat32Array([6.39, 3.97, 2.40, 1.48, 1.00, 0.73])
var reverse_ratio: float = 6.13
var final_drive: float = 3.909
var drivetrain_efficiency: float = 0.89
var max_speed_kmh: float = 110.0
var auto_upshift_rpm: float = 1920.0
var auto_downshift_rpm: float = 1080.0
var shift_duration_sec: float = SHIFT_DURATION_SEC
var driveline_inertia_kg_m2: float = 1.35
var low_gear_torque_limits: PackedFloat32Array = PackedFloat32Array([0.60, 0.84, 0.96, 1.00, 1.00, 1.00])

# --- Fuel & Live Engine / Gearbox State ---
var fuel_capacity_l: float = 380.0
var fuel_liters: float = 323.0
var fuel_rate_lph: float = 0.0
var engine_state: int = GameConstants.EngineState.OFF
var crank_timer: float = 0.0
var gearbox_mode: int = GameConstants.GearboxMode.AUTO
var auto_gear: int = GameConstants.AutoGear.NEUTRAL
var current_gear: int = 1
var manual_gear: int = 0  # -1=R, 0=N, 1..6=M1..M6
var shift_timer: float = 0.0
var auto_shift_cooldown: float = 0.0
var shift_entry_boost_bar: float = 0.0
var effective_throttle: float = 0.0
var engine_rpm: float = 0.0
var engine_load: float = 0.0
var engine_torque_nm: float = 0.0
var turbo_boost_bar: float = 0.0
var _dirty: bool = false

func configure(bus_data: Dictionary) -> void:
	var eng: Dictionary = bus_data.get("engine") as Dictionary if bus_data.get("engine") is Dictionary else {}
	if not eng.is_empty():
		engine_model = str(eng.get("model", engine_model))
		displacement_l = float(eng.get("displacement_l", displacement_l))
		max_power_hp = float(eng.get("max_power_hp", max_power_hp))
		max_power_kw = float(eng.get("max_power_kw", max_power_kw))
		max_power_rpm = float(eng.get("max_power_rpm", max_power_rpm))
		max_torque_nm = float(eng.get("max_torque_nm", max_torque_nm))
		var peak_rng: Variant = eng.get("peak_torque_rpm_range", peak_torque_rpm_range)
		if peak_rng is Array: peak_torque_rpm_range = (peak_rng as Array).duplicate()
		idle_rpm = float(eng.get("idle_rpm", idle_rpm))
		redline_rpm = float(eng.get("redline_rpm", redline_rpm))
		max_turbo_bar = float(eng.get("max_turbo_bar", max_turbo_bar))
		turbo_spool_rate = float(eng.get("turbo_spool_rate", turbo_spool_rate))
		off_boost_torque_floor = clampf(float(eng.get("off_boost_torque_floor", off_boost_torque_floor)), 0.30, 0.90)
		throttle_rise_rate = maxf(float(eng.get("throttle_rise_rate", throttle_rise_rate)), 0.8)
		throttle_fall_rate = maxf(float(eng.get("throttle_fall_rate", throttle_fall_rate)), 1.0)
		engine_brake_nm = float(eng.get("engine_brake_nm", engine_brake_nm))
		var raw_curve: Variant = eng.get("torque_curve", null)
		if raw_curve is Array and (raw_curve as Array).size() >= 2:
			var rpms := PackedFloat32Array()
			var nms := PackedFloat32Array()
			for pt: Variant in (raw_curve as Array):
				if pt is Array and (pt as Array).size() >= 2:
					rpms.append(float((pt as Array)[0]))
					nms.append(float((pt as Array)[1]))
			if rpms.size() >= 2:
				torque_curve_rpms = rpms
				torque_curve_nms = nms

	var drv: Dictionary = bus_data.get("drivetrain") as Dictionary if bus_data.get("drivetrain") is Dictionary else {}
	if not drv.is_empty():
		var raw_layout: String = str(drv.get("layout", "")).strip_edges()
		if not raw_layout.is_empty():
			drivetrain_layout = raw_layout
		var raw_gbx: String = str(drv.get("gearbox_model", "")).strip_edges()
		if not raw_gbx.is_empty():
			gearbox_model = raw_gbx
		var raw_gears: Variant = drv.get("gear_ratios", null)
		if raw_gears is Array and (raw_gears as Array).size() >= 1:
			var gr := PackedFloat32Array()
			for g_val: Variant in (raw_gears as Array): gr.append(maxf(float(g_val), 0.2))
			gear_ratios = gr
		reverse_ratio = maxf(float(drv.get("reverse_ratio", reverse_ratio)), 0.5)
		final_drive = maxf(float(drv.get("final_drive", final_drive)), 0.5)
		drivetrain_efficiency = clampf(float(drv.get("efficiency", drivetrain_efficiency)), 0.5, 0.99)
		max_speed_kmh = maxf(float(drv.get("max_speed_kmh", max_speed_kmh)), 40.0)
		auto_upshift_rpm = float(drv.get("auto_upshift_rpm", auto_upshift_rpm))
		auto_downshift_rpm = float(drv.get("auto_downshift_rpm", auto_downshift_rpm))
		shift_duration_sec = clampf(float(drv.get("shift_duration_sec", shift_duration_sec)), 0.15, 1.2)
		driveline_inertia_kg_m2 = clampf(float(drv.get("driveline_inertia_kg_m2", driveline_inertia_kg_m2)), 0.0, 5.0)
		var raw_lim: Variant = drv.get("low_gear_torque_limits", null)
		if raw_lim is Array and (raw_lim as Array).size() >= 1:
			var lims := PackedFloat32Array()
			for lv: Variant in (raw_lim as Array): lims.append(clampf(float(lv), 0.35, 1.0))
			low_gear_torque_limits = lims

	var ml: Dictionary = bus_data.get("mass_and_load") as Dictionary if bus_data.get("mass_and_load") is Dictionary else {}
	if not ml.is_empty(): fuel_capacity_l = maxf(float(ml.get("fuel_capacity_l", fuel_capacity_l)), 50.0)
	if engine_state == GameConstants.EngineState.RUNNING: engine_rpm = maxf(engine_rpm, idle_rpm)
	elif engine_state == GameConstants.EngineState.CRANKING: engine_rpm = CRANK_RPM
	else: engine_rpm = 0.0

func set_fuel_ratio(fuel_ratio: float) -> float:
	fuel_liters = clampf(fuel_ratio, 0.0, 1.0) * fuel_capacity_l
	return fuel_liters

func get_fuel_ratio() -> float: return clampf(fuel_liters / maxf(fuel_capacity_l, 1.0), 0.0, 1.0)
func is_engine_running() -> bool: return engine_state == GameConstants.EngineState.RUNNING
func get_engine_state() -> int: return engine_state
func is_out_of_fuel() -> bool: return fuel_liters <= FUEL_START_MIN_L
func is_forward_gear() -> bool: return (manual_gear > 0) if gearbox_mode == GameConstants.GearboxMode.MANUAL else (auto_gear == GameConstants.AutoGear.DRIVE)
func get_current_gear() -> int: return manual_gear if gearbox_mode == GameConstants.GearboxMode.MANUAL else current_gear
func is_auto_park() -> bool: return gearbox_mode == GameConstants.GearboxMode.AUTO and auto_gear == GameConstants.AutoGear.PARK

func start_engine(integrity_ratio: float = 1.0) -> bool:
	if fuel_liters <= FUEL_START_MIN_L or integrity_ratio <= INTEGRITY_START_MIN: return false
	if engine_state == GameConstants.EngineState.RUNNING or engine_state == GameConstants.EngineState.CRANKING: return true
	engine_state = GameConstants.EngineState.CRANKING
	crank_timer = GameConstants.ENGINE_CRANK_DURATION_SEC
	engine_rpm = CRANK_RPM
	_emit_engine_state()
	return true

func stop_engine() -> void:
	var prev_state: int = engine_state
	engine_state = GameConstants.EngineState.OFF
	crank_timer = 0.0
	_zero_engine_outputs(true)
	if prev_state != GameConstants.EngineState.OFF: _emit_engine_state()

func toggle_engine(integrity_ratio: float = 1.0) -> bool:
	if engine_state != GameConstants.EngineState.OFF:
		stop_engine()
		return false
	return start_engine(integrity_ratio)

func set_engine_running(running: bool) -> void:
	crank_timer = 0.0
	if running:
		engine_state = GameConstants.EngineState.RUNNING
		engine_rpm = idle_rpm
	else:
		engine_state = GameConstants.EngineState.OFF
		_zero_engine_outputs(true)
	_emit_engine_state()

func _zero_engine_outputs(clear_boost: bool) -> void:
	effective_throttle = 0.0
	engine_torque_nm = 0.0
	engine_load = 0.0
	fuel_rate_lph = 0.0
	engine_rpm = 0.0
	if clear_boost: turbo_boost_bar = 0.0

func _emit_engine_state() -> void:
	if EventBus != null:
		EventBus.bus_engine_state_changed.emit(engine_state, engine_state == GameConstants.EngineState.RUNNING)

func set_gearbox_mode(mode: int) -> bool:
	var clamped: int = clampi(mode, GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	if gearbox_mode == clamped: return false
	gearbox_mode = clamped
	if gearbox_mode == GameConstants.GearboxMode.MANUAL:
		match auto_gear:
			GameConstants.AutoGear.REVERSE: manual_gear = -1
			GameConstants.AutoGear.DRIVE: manual_gear = clampi(current_gear, 1, gear_ratios.size())
			_: manual_gear = 0
	else:
		if manual_gear < 0: auto_gear = GameConstants.AutoGear.REVERSE
		elif manual_gear > 0:
			auto_gear = GameConstants.AutoGear.DRIVE
			current_gear = clampi(manual_gear, 1, gear_ratios.size())
		else: auto_gear = GameConstants.AutoGear.NEUTRAL
	return true

func set_auto_gear(gear: int, speed_kmh: float) -> bool:
	var clamped: int = clampi(gear, GameConstants.AutoGear.PARK, GameConstants.AutoGear.DRIVE)
	if auto_gear == clamped and gearbox_mode == GameConstants.GearboxMode.AUTO: return false
	if (clamped == GameConstants.AutoGear.PARK or clamped == GameConstants.AutoGear.REVERSE) and speed_kmh > 8.0: return false
	auto_gear = clamped
	if auto_gear == GameConstants.AutoGear.DRIVE:
		current_gear = clampi(current_gear, 1, gear_ratios.size())
		if speed_kmh < 5.0: current_gear = 1
	return true

func shift_manual_gear(delta: int, speed_kmh: float) -> bool:
	if delta == 0: return false
	var target: int = clampi(manual_gear + delta, -1, gear_ratios.size())
	if (target == -1 and speed_kmh > 6.0) or target == manual_gear: return false
	manual_gear = target
	if manual_gear > 0: current_gear = manual_gear
	shift_entry_boost_bar = turbo_boost_bar
	shift_timer = shift_duration_sec
	return true

func get_gear_label() -> String:
	if gearbox_mode == GameConstants.GearboxMode.MANUAL:
		if manual_gear < 0: return "R"
		if manual_gear == 0: return "N"
		return "M%d" % manual_gear
	match auto_gear:
		GameConstants.AutoGear.PARK: return "P"
		GameConstants.AutoGear.REVERSE: return "R"
		GameConstants.AutoGear.NEUTRAL: return "N"
		_: return "D%d" % clampi(current_gear, 1, gear_ratios.size())

func consume_dirty() -> bool:
	if not _dirty: return false
	_dirty = false
	return true

func reset_on_teleport() -> void:
	effective_throttle = 0.0
	current_gear = 1
	shift_timer = 0.0
	auto_shift_cooldown = 0.0
	shift_entry_boost_bar = 0.0

func reset_on_rescue() -> void:
	effective_throttle = 0.0
	engine_rpm = idle_rpm if engine_state == GameConstants.EngineState.RUNNING else (CRANK_RPM if engine_state == GameConstants.EngineState.CRANKING else 0.0)
	turbo_boost_bar = 0.0
	current_gear = 1
	if manual_gear > 1: manual_gear = 1
	shift_timer = 0.0
	auto_shift_cooldown = 0.0
	shift_entry_boost_bar = 0.0

func step_drivetrain(input_throttle: float, input_brake: float, parking_brake_engaged: bool, forward_mps: float, speed_kmh: float, slope_percent: float, wheel_radius_m: float, dt: float, power_scale: float = 1.0, integrity_ratio: float = 1.0) -> float:
	if shift_timer > 0.0: shift_timer = maxf(shift_timer - dt, 0.0)
	if auto_shift_cooldown > 0.0: auto_shift_cooldown = maxf(auto_shift_cooldown - dt, 0.0)

	if engine_state == GameConstants.EngineState.OFF:
		_zero_engine_outputs(false)
		turbo_boost_bar = move_toward(turbo_boost_bar, 0.0, turbo_spool_rate * 1.6 * dt)
		return 0.0

	if engine_state == GameConstants.EngineState.CRANKING:
		if fuel_liters <= FUEL_STALL_MIN_L or integrity_ratio <= INTEGRITY_STALL_MIN:
			stop_engine()
			return 0.0
		_zero_engine_outputs(false)
		turbo_boost_bar = move_toward(turbo_boost_bar, 0.0, turbo_spool_rate * 1.6 * dt)
		engine_rpm = CRANK_RPM
		crank_timer = maxf(crank_timer - dt, 0.0)
		if crank_timer <= 0.0:
			engine_state = GameConstants.EngineState.RUNNING
			engine_rpm = idle_rpm
			_emit_engine_state()
		return 0.0

	if fuel_liters <= FUEL_STALL_MIN_L or integrity_ratio <= INTEGRITY_STALL_MIN:
		stop_engine()
		return 0.0

	var num_gears: int = gear_ratios.size()
	var active_ratio: float = 0.0
	var gear_sign: float = 0.0

	# Smooth diesel fuel-rack throttle slew (no instant throttle snap)
	var raw_throttle: float = input_throttle if fuel_liters > FUEL_START_MIN_L else 0.0
	var throt_slew: float = throttle_rise_rate if raw_throttle > effective_throttle else throttle_fall_rate
	effective_throttle = move_toward(effective_throttle, raw_throttle, throt_slew * dt)

	if gearbox_mode == GameConstants.GearboxMode.AUTO:
		if auto_gear == GameConstants.AutoGear.DRIVE:
			gear_sign = 1.0
			current_gear = clampi(current_gear, 1, num_gears)
			if shift_timer <= 0.0 and auto_shift_cooldown <= 0.0:
				var grade_bonus: float = clampf(slope_percent * 22.0, -80.0, 220.0)
				var up_rpm: float = auto_upshift_rpm + grade_bonus
				var down_rpm: float = auto_downshift_rpm + maxf(grade_bonus * 0.65, 0.0)
				if current_gear < num_gears and engine_rpm >= up_rpm and effective_throttle > 0.12 and forward_mps > 2.0:
					current_gear += 1
					shift_entry_boost_bar = turbo_boost_bar
					shift_timer = shift_duration_sec
					auto_shift_cooldown = 0.72
					_dirty = true
				elif current_gear > 1 and (engine_rpm <= down_rpm or (forward_mps < 2.2 and current_gear > 1)):
					current_gear -= 1
					shift_entry_boost_bar = turbo_boost_bar
					shift_timer = shift_duration_sec * 0.8
					auto_shift_cooldown = 0.55
					_dirty = true
			active_ratio = gear_ratios[current_gear - 1]
		elif auto_gear == GameConstants.AutoGear.REVERSE:
			gear_sign = -1.0
			active_ratio = reverse_ratio
	else:
		if manual_gear > 0:
			gear_sign = 1.0
			current_gear = clampi(manual_gear, 1, num_gears)
			active_ratio = gear_ratios[current_gear - 1]
		elif manual_gear < 0:
			gear_sign = -1.0
			active_ratio = reverse_ratio

	# Compute wheel-coupled RPM when in gear
	var coupled_rpm: float = idle_rpm
	if active_ratio > 0.0:
		var wheel_rps: float = absf(forward_mps) / maxf(TAU * wheel_radius_m, 0.1)
		coupled_rpm = wheel_rps * 60.0 * active_ratio * final_drive

	var clutch_engaged: bool = (active_ratio > 0.0) and (shift_timer <= 0.0)
	var speed_limit_kmh: float = max_speed_kmh if gear_sign >= 0.0 else 22.0
	var gov_scale: float = clampf((speed_limit_kmh - speed_kmh) / 6.0, 0.0, 1.0) if (speed_kmh > speed_limit_kmh - 6.0 and gear_sign != 0.0) else 1.0
	var governed_throttle: float = effective_throttle * gov_scale

	# Engine RPM dynamics (synchronized drop during shifts, free-rev in N/P, wheel-coupled in gear)
	var target_rpm: float = idle_rpm
	if shift_timer > 0.0 and active_ratio > 0.0:
		target_rpm = clampf(maxf(coupled_rpm, idle_rpm), idle_rpm, redline_rpm)
		engine_rpm = move_toward(engine_rpm, target_rpm, 1800.0 * dt)
	elif not clutch_engaged:
		target_rpm = idle_rpm + governed_throttle * (redline_rpm - idle_rpm) * 0.86
		engine_rpm = move_toward(engine_rpm, target_rpm, (1450.0 if target_rpm > engine_rpm else 1100.0) * dt)
	else:
		var stall_rpm: float = idle_rpm + governed_throttle * 420.0
		target_rpm = clampf(maxf(coupled_rpm, stall_rpm), idle_rpm, redline_rpm)
		engine_rpm = lerpf(engine_rpm, target_rpm, clampf(dt * 14.0, 0.0, 1.0))

	# Turbo boost spooling (0..2.1 bar) with VGT spool lag & ~65% boost retention across brief shifts
	var rpm_spool_factor: float = clampf((engine_rpm - 650.0) / 520.0, 0.0, 1.0)
	if shift_timer > 0.0 and active_ratio > 0.0:
		var shift_target: float = maxf(shift_entry_boost_bar * 0.65, governed_throttle * max_turbo_bar * 0.65 * rpm_spool_factor)
		turbo_boost_bar = move_toward(turbo_boost_bar, shift_target, turbo_spool_rate * 0.85 * dt)
	else:
		var target_boost: float = governed_throttle * max_turbo_bar * rpm_spool_factor * (1.0 if clutch_engaged else 0.35)
		var spool_rate: float = turbo_spool_rate if target_boost > turbo_boost_bar else turbo_spool_rate * 1.45
		turbo_boost_bar = move_toward(turbo_boost_bar, target_boost, spool_rate * dt)

	# 9-point diesel torque curve + off-boost floor + grade-adaptive low-gear ECU torque protection
	var base_curve_nm: float = _sample_torque_curve(engine_rpm)
	var boost_norm: float = clampf(turbo_boost_bar / maxf(max_turbo_bar, 0.1), 0.0, 1.0)
	var turbo_mult: float = off_boost_torque_floor + (1.0 - off_boost_torque_floor) * boost_norm
	if engine_rpm > redline_rpm - 120.0:
		turbo_mult *= clampf((redline_rpm - engine_rpm) / 120.0, 0.0, 1.0)

	var ecu_limit: float = 1.0
	var uphill_slope: float = slope_percent if gear_sign >= 0.0 else -slope_percent
	var grade_t: float = clampf((uphill_slope - 1.5) / 6.5, 0.0, 1.0)
	if gear_sign > 0.0 and low_gear_torque_limits.size() > 0:
		var g_idx: int = clampi(current_gear - 1, 0, low_gear_torque_limits.size() - 1)
		var flat_lim: float = low_gear_torque_limits[g_idx]
		ecu_limit = lerpf(flat_lim, minf(1.0, maxf(flat_lim, 0.92 + 0.08 * float(g_idx > 0))), grade_t)
	elif gear_sign < 0.0:
		ecu_limit = lerpf(0.62, 0.94, grade_t)

	var p_scale: float = clampf(power_scale, 0.0, 1.0)
	if clutch_engaged and governed_throttle > 0.01:
		engine_torque_nm = base_curve_nm * turbo_mult * ecu_limit * governed_throttle * p_scale
		engine_load = clampf(governed_throttle * (0.45 + 0.55 * boost_norm), 0.0, 1.0)
	elif clutch_engaged and absf(forward_mps) < 2.2 and input_brake < 0.05 and not parking_brake_engaged and fuel_liters > FUEL_START_MIN_L:
		engine_torque_nm = base_curve_nm * 0.12 * p_scale
		engine_load = 0.12
	else:
		engine_torque_nm = 0.0
		engine_load = 0.05 if fuel_liters > FUEL_START_MIN_L else 0.0

	# Realistic Diesel Fuel Burn (respects ProfileState.realism_fuel_burn)
	var burn_enabled: bool = ProfileState.realism_fuel_burn if ProfileState != null else true
	var power_kw: float = maxf(engine_torque_nm * (engine_rpm * TAU / 60.0) * 0.001, 0.0)
	var burn_lph: float = (3.0 + power_kw * 0.235) if (fuel_liters > 0.0 and burn_enabled) else 0.0
	fuel_rate_lph = lerpf(fuel_rate_lph, burn_lph, clampf(dt * 4.0, 0.0, 1.0))
	if burn_enabled:
		fuel_liters = maxf(fuel_liters - (fuel_rate_lph / 3600.0) * dt, 0.0)
		if fuel_liters <= FUEL_STALL_MIN_L:
			stop_engine()
			return 0.0
	return active_ratio * gear_sign

func compute_engine_brake_force(signed_gear_ratio: float, input_throttle: float, speed_mps: float, wheel_radius_m: float) -> float:
	if engine_state == GameConstants.EngineState.RUNNING and absf(signed_gear_ratio) > 0.0 and input_throttle < 0.03 and speed_mps > 1.5:
		var rpm_eb_frac: float = clampf((engine_rpm - idle_rpm) / maxf(redline_rpm - idle_rpm, 100.0), 0.15, 1.0)
		return (engine_brake_nm * rpm_eb_frac * absf(signed_gear_ratio) * final_drive * 0.45) / maxf(wheel_radius_m, 0.3)
	return 0.0

func compute_rear_drive_force(signed_gear_ratio: float, parking_brake_engaged: bool, esc_drive_scale: float, speed_kmh: float, speed_mps: float, total_mass_kg: float, wheel_radius_m: float, rear_pivot_z: float, bus_pos: Vector3, bus_basis: Basis, bus_fwd: Vector3, bus_right: Vector3, com_world: Vector3, linear_velocity: Vector3, angular_velocity: Vector3, rolling_resistance_crr: float, aero_cd: float, frontal_area_m2: float) -> float:
	var total_rear_drive_n: float = 0.0
	if absf(signed_gear_ratio) > 0.0 and not parking_brake_engaged and engine_torque_nm > 0.0:
		var gear_sign: float = 1.0 if signed_gear_ratio > 0.0 else -1.0
		total_rear_drive_n = gear_sign * (engine_torque_nm * absf(signed_gear_ratio) * final_drive * drivetrain_efficiency) / maxf(wheel_radius_m, 0.3)
		total_rear_drive_n *= esc_drive_scale

		# Lateral-slip RWD torque moderation above 4.5 deg rear slip angle to prevent power-on tail whip
		if speed_kmh > 15.0:
			var rear_axle_world: Vector3 = bus_pos + bus_basis * Vector3(0.0, wheel_radius_m, rear_pivot_z)
			var rear_vel: Vector3 = linear_velocity + angular_velocity.cross(rear_axle_world - com_world)
			var rear_slip_deg: float = rad_to_deg(absf(atan2(rear_vel.dot(bus_right), maxf(absf(rear_vel.dot(bus_fwd)), 2.0))))
			if rear_slip_deg > 4.5:
				total_rear_drive_n *= lerpf(1.0, 0.35, clampf((rear_slip_deg - 4.5) / 7.5, 0.0, 1.0))

		# Reflected flywheel/driveline rotational inertia (reduces flat-ground low-gear surge)
		if driveline_inertia_kg_m2 > 0.001 and absf(total_rear_drive_n) > 1.0:
			var total_ratio_over_r: float = (absf(signed_gear_ratio) * final_drive) / maxf(wheel_radius_m, 0.3)
			var m_eq_drv: float = driveline_inertia_kg_m2 * total_ratio_over_r * total_ratio_over_r
			var grade_resist_n: float = total_mass_kg * GRAVITY_MPS2 * clampf(bus_fwd.y * gear_sign, -0.35, 0.35)
			var roll_aero_n: float = rolling_resistance_crr * total_mass_kg * GRAVITY_MPS2 + 0.5 * AIR_DENSITY_KG_M3 * aero_cd * frontal_area_m2 * speed_mps * speed_mps
			var accel_excess_n: float = maxf(absf(total_rear_drive_n) - maxf(grade_resist_n + roll_aero_n, 0.0), 0.0)
			if accel_excess_n > 0.0:
				var inertia_drag_n: float = accel_excess_n * (m_eq_drv / (total_mass_kg + m_eq_drv))
				total_rear_drive_n = gear_sign * maxf(absf(total_rear_drive_n) - inertia_drag_n, 0.0)
	return total_rear_drive_n

func write_telemetry(snap: Dictionary) -> void:
	snap["engine_state"] = engine_state
	snap["engine_running"] = (engine_state == GameConstants.EngineState.RUNNING)
	snap["engine_rpm"] = engine_rpm
	snap["idle_rpm"] = idle_rpm
	snap["redline_rpm"] = redline_rpm
	snap["engine_load"] = engine_load
	snap["engine_torque_nm"] = engine_torque_nm
	snap["turbo_boost_bar"] = turbo_boost_bar
	snap["max_turbo_bar"] = max_turbo_bar
	snap["gearbox_mode"] = gearbox_mode
	snap["auto_gear"] = auto_gear
	snap["current_gear"] = get_current_gear()
	snap["gear_label"] = get_gear_label()
	snap["is_shifting"] = shift_timer > 0.0
	snap["fuel_liters"] = fuel_liters
	snap["max_fuel_liters"] = fuel_capacity_l
	snap["fuel_ratio"] = get_fuel_ratio()
	snap["fuel_rate_lph"] = fuel_rate_lph
	snap["is_out_of_fuel"] = is_out_of_fuel()

func write_specs_summary(out: Dictionary) -> void:
	out["engine_model"] = engine_model
	out["displacement_l"] = displacement_l
	out["max_power_hp"] = max_power_hp
	out["max_power_kw"] = max_power_kw
	out["max_power_rpm"] = max_power_rpm
	out["max_torque_nm"] = max_torque_nm
	out["peak_torque_rpm_range"] = peak_torque_rpm_range.duplicate()
	out["gearbox_model"] = gearbox_model
	out["drivetrain_layout"] = drivetrain_layout
	out["drive_layout"] = drivetrain_layout
	out["gear_ratios"] = Array(gear_ratios)
	out["final_drive"] = final_drive
	out["max_speed_kmh"] = max_speed_kmh
	out["fuel_capacity_l"] = fuel_capacity_l
	out["current_fuel_liters"] = fuel_liters

func _sample_torque_curve(rpm: float) -> float:
	var n: int = torque_curve_rpms.size()
	if n == 0: return max_torque_nm
	if rpm <= torque_curve_rpms[0]: return torque_curve_nms[0]
	if rpm >= torque_curve_rpms[n - 1]: return torque_curve_nms[n - 1]
	for i: int in range(n - 1):
		var r0: float = torque_curve_rpms[i]
		var r1: float = torque_curve_rpms[i + 1]
		if rpm >= r0 and rpm <= r1:
			return lerpf(torque_curve_nms[i], torque_curve_nms[i + 1], (rpm - r0) / maxf(r1 - r0, 1.0))
	return torque_curve_nms[n - 1]
