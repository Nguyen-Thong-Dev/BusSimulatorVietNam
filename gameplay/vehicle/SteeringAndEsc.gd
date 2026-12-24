extends RefCounted

# Speed-Sensitive Front Ackermann Steering (45 -> 6.5 deg), Rack Rate & Non-Linear Center Shaping,
# Pacejka-Lite Wet/Dry Friction Circle, Cornering Stiffness (96k F / 235k R), Yaw Stability Damping,
# Rear Open-Diff / ASR-TCS Split, Aerodynamic Drag & Ackermann Bicycle-Model ESC (>18 km/h).
# Strictly zero per-frame allocations during fixed physics stepping.

const _SuspensionScript := preload("res://gameplay/vehicle/EcasAirSuspension.gd")
const _DrivetrainScript := preload("res://gameplay/vehicle/VehicleDrivetrain.gd")
const _BrakesScript := preload("res://gameplay/vehicle/AirBrakeThermal.gd")

const GRAVITY_MPS2: float = 9.81
const AIR_DENSITY_KG_M3: float = 1.20
const WHEEL_COUNT: int = 4

# --- Steering Specs ---
var max_inner_deg: float = 45.0
var ackermann_ratio: float = 1.0
var steering_wheel_lock_deg: float = 540.0
var speed_assist_min_scale: float = 0.145
var caster_return_rate: float = 1.85

# --- Tire & Aero Specs ---
var dry_peak_mu: float = 0.85
var wet_peak_mu: float = 0.42
var rear_dual_capacity_mult: float = 1.55
var cornering_stiffness_front: float = 96000.0
var cornering_stiffness_rear: float = 235000.0
var rolling_resistance_crr: float = 0.0068
var aero_cd: float = 0.58
var frontal_area_m2: float = 8.4

# --- Live Steering, Grip, TCS & ESC State ---
var smooth_steer: float = 0.0
var inner_wheel_deg: float = 0.0
var outer_wheel_deg: float = 0.0
var wetness: float = 0.0
var effective_mu: float = 0.85

var tcs_enabled: bool = true
var esc_enabled: bool = true
var tcs_any_active: bool = false
var esc_active: bool = false
var esc_drive_scale: float = 1.0

# --- Preallocated Per-Wheel Steering, Spin & Slip Arrays ---
var w_steer_rad: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_spin_rad: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_lon_slip: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_lat_slip_deg: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_tcs_active: Array[bool] = [false, false, false, false]


func configure(bus_data: Dictionary) -> void:
	var st: Dictionary = bus_data.get("steering") as Dictionary if bus_data.get("steering") is Dictionary else {}
	if not st.is_empty():
		max_inner_deg = clampf(float(st.get("max_inner_deg", max_inner_deg)), 20.0, 55.0)
		ackermann_ratio = clampf(float(st.get("ackermann_ratio", ackermann_ratio)), 0.0, 1.2)
		steering_wheel_lock_deg = clampf(float(st.get("steering_wheel_lock_deg", steering_wheel_lock_deg)), 270.0, 900.0)
		speed_assist_min_scale = clampf(float(st.get("speed_assist_min_scale", speed_assist_min_scale)), 0.10, 1.0)
		caster_return_rate = clampf(float(st.get("caster_return_rate", caster_return_rate)), 0.5, 10.0)

	var tr: Dictionary = bus_data.get("tires") as Dictionary if bus_data.get("tires") is Dictionary else {}
	if not tr.is_empty():
		dry_peak_mu = clampf(float(tr.get("dry_peak_mu", dry_peak_mu)), 0.4, 1.4)
		wet_peak_mu = clampf(float(tr.get("wet_peak_mu", wet_peak_mu)), 0.25, 1.2)
		rear_dual_capacity_mult = clampf(float(tr.get("rear_dual_capacity_mult", rear_dual_capacity_mult)), 1.0, 2.0)
		cornering_stiffness_front = maxf(float(tr.get("cornering_stiffness_front", cornering_stiffness_front)), 25000.0)
		cornering_stiffness_rear = maxf(float(tr.get("cornering_stiffness_rear", cornering_stiffness_rear)), 30000.0)
		rolling_resistance_crr = clampf(float(tr.get("rolling_resistance_crr", rolling_resistance_crr)), 0.002, 0.03)
		aero_cd = clampf(float(tr.get("aero_cd", aero_cd)), 0.25, 1.2)
		frontal_area_m2 = clampf(float(tr.get("frontal_area_m2", frontal_area_m2)), 3.0, 14.0)

	effective_mu = lerpf(dry_peak_mu, wet_peak_mu, wetness)


func set_assists(tcs_on: bool, esc_on: bool) -> void:
	tcs_enabled = tcs_on
	esc_enabled = esc_on
	if not esc_enabled:
		esc_active = false
		esc_drive_scale = 1.0


func set_wetness(new_wetness: float) -> void:
	wetness = clampf(new_wetness, 0.0, 1.0)
	effective_mu = lerpf(dry_peak_mu, wet_peak_mu, wetness)


func reset_on_teleport() -> void:
	smooth_steer = 0.0
	inner_wheel_deg = 0.0
	outer_wheel_deg = 0.0
	esc_active = false
	esc_drive_scale = 1.0
	for i: int in range(WHEEL_COUNT):
		w_steer_rad[i] = 0.0
		w_lon_slip[i] = 0.0
		w_lat_slip_deg[i] = 0.0
		w_tcs_active[i] = false


func reset_on_rescue() -> void:
	smooth_steer = 0.0
	for i: int in range(WHEEL_COUNT):
		w_steer_rad[i] = 0.0


func step_steering(
	input_steer: float,
	speed_kmh: float,
	wheelbase_m: float,
	front_track_m: float,
	dt: float
) -> void:
	# Speed-sensitive max inner lock: full 45.0 deg <= 12 km/h -> ~24.8 deg @ 32 -> ~12.4 @ 60 -> ~8.5 @ 80 -> ~6.5 @ 100 km/h
	var speed_t: float = clampf((speed_kmh - 12.0) / 88.0, 0.0, 1.0)
	var exp_end: float = 0.04735892  # exp(-3.05)
	var speed_curve: float = (exp(-3.05 * speed_t) - exp_end) / (1.0 - exp_end)
	var speed_scale: float = lerpf(speed_assist_min_scale, 1.0, clampf(speed_curve, 0.0, 1.0))
	var target_steer: float = input_steer

	if absf(target_steer) < 0.01:
		# Weighted hydraulic caster self-centering scaling smoothly with rolling speed
		var return_rate: float = caster_return_rate * (0.38 + 0.72 * clampf(speed_kmh / 45.0, 0.0, 1.15))
		smooth_steer = move_toward(smooth_steer, 0.0, return_rate * dt)
	else:
		# Weighted heavy-coach steering rack (~0.85-1.1s center-to-lock, ~1.8-2.1s lock-to-lock)
		var rack_rate: float = lerpf(1.22, 0.92, speed_t)
		if target_steer * smooth_steer < 0.0:
			rack_rate *= 1.25  # Natural caster assistance when unwinding toward center
		smooth_steer = move_toward(smooth_steer, target_steer, rack_rate * dt)

	# Non-linear center precision shaping: gentle highway micro-corrections, full terminal lock
	var abs_s: float = absf(smooth_steer)
	var shaped_mag: float = 0.48 * abs_s + 0.52 * abs_s * abs_s
	var inner_deg: float = shaped_mag * max_inner_deg * speed_scale
	var inner_rad: float = deg_to_rad(inner_deg)
	var outer_rad: float = 0.0
	if inner_rad > 0.0005:
		var tan_in: float = tan(inner_rad)
		var r_center: float = (wheelbase_m / maxf(tan_in, 0.0001)) + front_track_m * 0.5
		var ack_outer: float = atan(wheelbase_m / maxf(r_center + front_track_m * 0.5, 0.5))
		outer_rad = lerpf(inner_rad, ack_outer, ackermann_ratio)

	inner_wheel_deg = inner_deg
	outer_wheel_deg = rad_to_deg(outer_rad)

	# Godot +Y rotation: negative = front of wheel points RIGHT (+X), positive = points LEFT (-X)
	if smooth_steer > 0.0005:
		# Turning RIGHT: FR is inner (sharper), FL is outer
		w_steer_rad[0] = -outer_rad
		w_steer_rad[1] = -inner_rad
	elif smooth_steer < -0.0005:
		# Turning LEFT: FL is inner (sharper), FR is outer
		w_steer_rad[0] = inner_rad
		w_steer_rad[1] = outer_rad
	else:
		w_steer_rad[0] = 0.0
		w_steer_rad[1] = 0.0
	w_steer_rad[2] = 0.0
	w_steer_rad[3] = 0.0


func step_esc_and_stability(
	body: RigidBody3D,
	bus_up: Vector3,
	bus_fwd: Vector3,
	bus_right: Vector3,
	forward_mps: float,
	speed_mps: float,
	speed_kmh: float,
	grounded_wheels: int,
	total_mass_kg: float,
	wheelbase_m: float
) -> void:
	# Gentle long-wheelbase yaw stability damping when rolling grounded
	if grounded_wheels >= 3 and speed_mps > 3.5:
		var yaw_rate_all: float = body.angular_velocity.dot(bus_up)
		var spd_factor: float = clampf((speed_mps - 3.5) / 16.0, 0.0, 1.35)
		var yaw_damp_nm: float = -yaw_rate_all * total_mass_kg * spd_factor * 0.55
		body.apply_torque(bus_up * yaw_damp_nm)

	esc_active = false
	esc_drive_scale = 1.0
	if not esc_enabled or grounded_wheels < 3 or speed_kmh < 18.0 or forward_mps < 4.5:
		return

	# Compare live yaw rate & sideslip beta against grip-capped Ackermann bicycle model target
	var mean_steer_rad: float = 0.5 * (w_steer_rad[0] + w_steer_rad[1])
	var k_us_rad_per_mps2: float = 0.0085
	var target_yaw_rate: float = (forward_mps * tan(mean_steer_rad)) / (wheelbase_m + k_us_rad_per_mps2 * forward_mps * forward_mps)
	var max_grip_yaw_rate: float = (0.85 * effective_mu * GRAVITY_MPS2) / maxf(forward_mps, 3.0)
	target_yaw_rate = clampf(target_yaw_rate, -max_grip_yaw_rate, max_grip_yaw_rate)

	var actual_yaw_rate: float = body.angular_velocity.dot(bus_up)
	var yaw_err: float = actual_yaw_rate - target_yaw_rate
	var v_lat_com: float = body.linear_velocity.dot(bus_right)
	var beta_rad: float = atan2(v_lat_com, maxf(absf(forward_mps), 3.0))
	var beta_deg: float = rad_to_deg(absf(beta_rad))

	var is_understeer_only: bool = (
		absf(actual_yaw_rate) < absf(target_yaw_rate)
		and (actual_yaw_rate * target_yaw_rate >= 0.0)
		and beta_deg < 3.2
	)
	var excess_yaw: float = maxf(absf(yaw_err) - 0.055, 0.0)
	var excess_beta: float = maxf(beta_deg - 3.0, 0.0)
	if not is_understeer_only and (excess_yaw > 0.0 or excess_beta > 0.0):
		var esc_intensity: float = clampf(excess_yaw * 4.5 + excess_beta * 0.16, 0.0, 1.0)
		if esc_intensity > 0.02:
			esc_active = true
			esc_drive_scale = lerpf(1.0, 0.35, esc_intensity)
			var corr_sign: float = -signf(yaw_err) if excess_yaw > 0.01 else -signf(beta_rad)
			var grip_scale: float = clampf(effective_mu / 0.85, 0.45, 1.0)
			var max_esc_torque_nm: float = total_mass_kg * 3.8 * grip_scale
			body.apply_torque(bus_up * (corr_sign * esc_intensity * max_esc_torque_nm))
			var esc_brake_drag_n: float = esc_intensity * 0.16 * effective_mu * total_mass_kg * 0.25 * GRAVITY_MPS2
			body.apply_central_force(-bus_fwd * signf(forward_mps) * esc_brake_drag_n)


func apply_tire_forces(
	body: RigidBody3D,
	bus_pos: Vector3,
	bus_basis: Basis,
	bus_up: Vector3,
	bus_fwd: Vector3,
	bus_right: Vector3,
	forward_mps: float,
	speed_mps: float,
	speed_kmh: float,
	slope_percent: float,
	input_throttle: float,
	input_brake: float,
	signed_gear_ratio: float,
	sus: _SuspensionScript,
	drv: _DrivetrainScript,
	brk: _BrakesScript,
	dt: float
) -> void:
	tcs_any_active = false
	var wheel_radius_m: float = sus.wheel_radius_m
	var total_mass_kg: float = sus.total_mass_kg

	brk.begin_tire_brake_step(
		signed_gear_ratio, input_throttle, speed_kmh, slope_percent,
		wheel_radius_m, drv.final_drive, drv.is_auto_park(), dt
	)
	var eng_brake_force_n: float = drv.compute_engine_brake_force(
		signed_gear_ratio, input_throttle, speed_mps, wheel_radius_m
	)

	var com_world: Vector3 = bus_pos + bus_basis * body.center_of_mass
	var total_rear_drive_n: float = drv.compute_rear_drive_force(
		signed_gear_ratio, brk.is_parking_brake_engaged(), esc_drive_scale,
		speed_kmh, speed_mps, total_mass_kg, wheel_radius_m, sus.wheel_pivots[2].z,
		bus_pos, bus_basis, bus_fwd, bus_right, com_world,
		body.linear_velocity, body.angular_velocity,
		rolling_resistance_crr, aero_cd, frontal_area_m2
	)

	# Rear open differential load/traction split (indices 2 = RL, 3 = RR)
	# Coulomb peak grip is strictly mu * Fz (dual tires split vertical load Fz across 2 tires)
	w_tcs_active[0] = false
	w_tcs_active[1] = false
	w_tcs_active[2] = false
	w_tcs_active[3] = false
	var cap_rl: float = effective_mu * sus.w_normal_n[2]
	var cap_rr: float = effective_mu * sus.w_normal_n[3]
	var drive_rl: float = 0.0
	var drive_rr: float = 0.0
	if absf(total_rear_drive_n) > 0.1:
		var half_drv: float = total_rear_drive_n * 0.5
		if tcs_enabled:
			# ASR/TCS transfers torque to grounded wheel (up to 85% traction) & clamps spin
			var max_rl: float = cap_rl * 0.88
			var max_rr: float = cap_rr * 0.88
			var want_rl: float = half_drv
			var want_rr: float = half_drv
			if absf(want_rl) > max_rl:
				var excess_l: float = absf(want_rl) - max_rl
				want_rl = signf(want_rl) * max_rl
				want_rr = signf(want_rr) * minf(absf(want_rr) + excess_l * 0.72, max_rr)
				w_tcs_active[2] = true
				tcs_any_active = true
			if absf(want_rr) > max_rr:
				var excess_r: float = absf(want_rr) - max_rr
				want_rr = signf(want_rr) * max_rr
				want_rl = signf(want_rl) * minf(absf(want_rl) + excess_r * 0.72, max_rl)
				w_tcs_active[3] = true
				tcs_any_active = true
			drive_rl = want_rl
			drive_rr = want_rr
		else:
			# Open differential limited by 2x min wheel grip (lifted wheel spins)
			var min_cap: float = minf(cap_rl, cap_rr)
			var clamped_half: float = signf(half_drv) * minf(absf(half_drv), min_cap * 1.08)
			drive_rl = clamped_half
			drive_rr = clamped_half

	for i: int in range(WHEEL_COUNT):
		if not sus.w_grounded[i]:
			brk.clear_wheel_abs(i)
			if i < 2:
				w_tcs_active[i] = false
			w_lon_slip[i] = 0.0
			w_lat_slip_deg[i] = 0.0
			continue

		var is_front: bool = (i < 2)
		var fz: float = sus.w_normal_n[i]
		# Coulomb friction circle ceiling is strictly mu * Fz (dual rear tires share Fz)
		var max_grip_n: float = effective_mu * fz

		# Wheel local basis projected cleanly onto road contact plane
		var steer_a: float = w_steer_rad[i]
		var c_nrm: Vector3 = sus.w_contact_nrm[i]
		var local_fwd := Vector3(-sin(steer_a), 0.0, -cos(steer_a))
		var local_right := Vector3(cos(steer_a), 0.0, -sin(steer_a))
		var w_fwd: Vector3 = (bus_basis * local_fwd)
		w_fwd = (w_fwd - c_nrm * w_fwd.dot(c_nrm)).normalized()
		var w_right: Vector3 = (bus_basis * local_right)
		w_right = (w_right - c_nrm * w_right.dot(c_nrm)).normalized()

		# Point velocity at contact patch relative to true world center of mass
		var r_com: Vector3 = sus.w_contact_pt[i] - com_world
		var pt_vel: Vector3 = body.linear_velocity + body.angular_velocity.cross(r_com)
		var v_lon: float = pt_vel.dot(w_fwd)
		var v_lat: float = pt_vel.dot(w_right)

		# Update wheel spin angle (forward -Z motion rolls wheel top forward = NEGATIVE +X rotation)
		var spin_omega: float = v_lon / maxf(wheel_radius_m, 0.3)
		if not brk.w_abs_active[i] and input_brake > 0.85 and not brk.abs_enabled and absf(v_lon) > 1.0:
			spin_omega *= 0.25  # Locked wheel visual cue when ABS off
		w_spin_rad[i] = wrapf(w_spin_rad[i] - spin_omega * dt, -TAU * 100.0, TAU * 100.0)

		# --- Longitudinal Force Components ---
		var fx_drive: float = 0.0
		if i == 2:
			fx_drive = drive_rl
		elif i == 3:
			fx_drive = drive_rr

		# Rolling resistance opposing motion
		var fx_roll: float = 0.0
		if absf(v_lon) > 0.05:
			fx_roll = -signf(v_lon) * rolling_resistance_crr * fz

		var fx_brake: float = brk.compute_wheel_brake_force(
			i, is_front, fz, max_grip_n, v_lon, w_fwd, eng_brake_force_n,
			total_mass_kg, wheel_radius_m, dt
		)
		var fx: float = fx_drive + fx_roll + fx_brake

		# --- Lateral Brush / Pacejka-lite Cornering Force ---
		var v_denom: float = maxf(absf(v_lon), 1.35)
		var slip_angle_rad: float = atan2(v_lat, v_denom)
		w_lat_slip_deg[i] = rad_to_deg(slip_angle_rad)

		var c_alpha: float = cornering_stiffness_front if is_front else (cornering_stiffness_rear * (1.0 + 0.12 * (rear_dual_capacity_mult - 1.0)))
		# Scale cornering stiffness gently with normal load ratio for realistic weight transfer
		var nom_fz: float = total_mass_kg * GRAVITY_MPS2 * (0.19 if is_front else 0.31)
		var load_ratio: float = clampf(fz / maxf(nom_fz, 1000.0), 0.15, 1.85)
		var fy_linear: float = -c_alpha * load_ratio * slip_angle_rad
		var fy: float = 0.0
		if max_grip_n > 1.0:
			# Smooth saturating tanh curve (Pacejka-lite) with slight low-speed lateral damping
			fy = max_grip_n * tanh(fy_linear / max_grip_n)
		if absf(v_lon) < 0.8:
			# Low-speed lateral static hold on cambered roads / parked slopes
			var lat_stop_cap: float = minf(max_grip_n, total_mass_kg * 0.25 * (absf(v_lat) / dt + 2.5))
			var grav_lat: float = (-GRAVITY_MPS2 * Vector3.UP).dot(w_right) * (total_mass_kg * 0.25)
			var static_fy: float = clampf(-grav_lat - v_lat * (total_mass_kg * 2.8), -lat_stop_cap, lat_stop_cap)
			var blend: float = clampf(absf(v_lon) / 0.8, 0.0, 1.0)
			fy = lerpf(static_fy, fy, blend)

		# --- Combined Friction Circle Constraint: sqrt(Fx^2 + Fy^2) <= mu * Fz ---
		var f_mag: float = sqrt(fx * fx + fy * fy)
		if f_mag > max_grip_n and f_mag > 0.001:
			var scale_fc: float = max_grip_n / f_mag
			fx *= scale_fc
			fy *= scale_fc
			w_lon_slip[i] = clampf((f_mag - max_grip_n) / maxf(max_grip_n, 1.0), 0.0, 1.0)
		else:
			w_lon_slip[i] = 0.0

		# Apply tire forces with authentic ECAS roll-center & pitch dive/nod geometry
		var lat_offset: Vector3 = (sus.w_contact_pt[i] + bus_up * 0.18) - bus_pos
		var lon_offset: Vector3 = (sus.w_contact_pt[i] + bus_up * 0.14) - bus_pos
		body.apply_force(w_fwd * fx, lon_offset)
		body.apply_force(w_right * fy, lat_offset)

	brk.finish_tire_brake_step(body, sus.grounded_wheels, speed_mps, forward_mps, dt)


func apply_aero_drag(body: RigidBody3D, speed_mps: float) -> void:
	if speed_mps > 0.2:
		var aero_drag: float = 0.5 * AIR_DENSITY_KG_M3 * aero_cd * frontal_area_m2 * speed_mps * speed_mps
		body.apply_central_force(-body.linear_velocity.normalized() * aero_drag)


func write_telemetry(snap: Dictionary) -> void:
	snap["steer"] = smooth_steer
	snap["steer_angle_deg"] = smooth_steer * steering_wheel_lock_deg
	snap["inner_wheel_deg"] = inner_wheel_deg
	snap["outer_wheel_deg"] = outer_wheel_deg
	snap["tcs_enabled"] = tcs_enabled
	snap["tcs_active"] = tcs_any_active
	snap["esc_enabled"] = esc_enabled
	snap["esc_active"] = esc_active
	snap["wetness"] = wetness
	snap["effective_mu"] = effective_mu
