class_name VehiclePhysics
extends RigidBody3D

# Heavy 15.2-Ton Vietnamese Sleeper Bus Physics Engine (Sim-Realism)
# 4-Corner Multi-Ray Air Suspension, Ackermann Hydraulic Steering,
# 380 HP 6-Speed Diesel Drivetrain (AUTO/MANUAL), 10-Bar Air Brakes & 3-Level Retarder.

const WHEEL_COUNT: int = 4
const WHEEL_FL: int = 0
const WHEEL_FR: int = 1
const WHEEL_RL: int = 2
const WHEEL_RR: int = 3

const GRAVITY_ACCEL: float = 9.81
const RAY_LONG_OFFSETS: Array = [0.0, -0.24, 0.24]
const AIR_PRESSURE_START_BAR: float = 8.5
const AIR_PRESSURE_MIN_FADE_BAR: float = 1.0
const AIR_FADE_MIN_RATIO: float = 0.25

# --- Bus Specification (loaded from DataCatalog / buses.json) ---
@export var bus_id: String = "vn_sleeper_40"

var wheelbase_m: float = 6.20
var front_z: float = -3.35
var rear_z: float = 2.85
var front_half_track: float = 1.06
var rear_half_track: float = 1.00
var wheel_radius: float = 0.51
var max_steer_deg: float = 44.0
var min_steer_deg_highway: float = 14.0
var suspension_rest_m: float = 0.42
var suspension_travel_m: float = 0.26
var center_of_mass_y: float = 1.30
var center_of_mass_z: float = -0.15
var max_speed_kmh: float = 110.0

var gear_ratios: PackedFloat32Array = PackedFloat32Array([5.80, 3.55, 2.25, 1.48, 1.00, 0.74])
var reverse_ratio: float = 5.10
var final_drive: float = 4.33
var max_torque_nm: float = 1650.0
var idle_rpm: float = 650.0
var redline_rpm: float = 2400.0
var max_fuel_liters: float = 400.0
var fuel_liters: float = 400.0
var surface_grip_scale: float = 1.0

# --- Control Inputs ---
var throttle_input: float = 0.0
var brake_input: float = 0.0
var steer_input: float = 0.0

# --- Drivetrain, Air Brake & Retarder State ---
var gearbox_mode: int = GameConstants.GearboxMode.AUTO
var auto_gear: int = GameConstants.AutoGear.DRIVE
var current_gear: int = 1
var retarder_level: int = 0
var parking_brake: bool = false
var air_pressure_bar: float = AIR_PRESSURE_START_BAR
var low_air_warning: bool = false

# --- Public Telemetry ---
var speed_kmh: float = 0.0
var forward_speed_mps: float = 0.0
var rpm: float = 650.0
var gear_label: String = "D1"
var roll_deg: float = 0.0
var pitch_deg: float = 0.0
var is_tipped: bool = false
var front_steer_rad: float = 0.0
var smoothed_steer_input: float = 0.0
var wheel_steer_rad: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var wheel_compressions: PackedFloat32Array = PackedFloat32Array([0.21, 0.21, 0.21, 0.21])
var wheel_grounded: Array[bool] = [false, false, false, false]
var wheel_visual_offsets: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var wheel_spin_angles: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var wheel_comp_velocities: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var wheel_normal_loads: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var chassis_vertical_accel: float = 0.0

# --- Internal Physics State ---
var _bus_spec: Dictionary = {}
var _event_bus: Node = null
var _hull_collider: CollisionShape3D = null
var _wheel_mounts: Array[Vector3] = []
var _static_wheel_loads: PackedFloat32Array = PackedFloat32Array([36075.0, 36075.0, 38480.0, 38480.0])
var _prev_compressions: PackedFloat32Array = PackedFloat32Array([0.21, 0.21, 0.21, 0.21])
var _bump_cooldowns: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _static_sag_m: float = 0.21

var _shift_cooldown: float = 0.0
var _shift_cut_timer: float = 0.0
var _retarder_smooth: float = 0.0
var _brake_was_applied: bool = false
var _peak_brake_press: float = 0.0
var _prev_local_up_vel: float = 0.0
var _fuel_emit_accum: float = 0.0
var _last_emitted_fuel: float = 400.0
var _tipped_timer: float = 0.0
var _wheel_ray_query: PhysicsRayQueryParameters3D = null
var _exclude_self_rids: Array[RID] = []
var _hit_grounded: Array[bool] = [false, false, false, false]
var _hit_normals: Array[Vector3] = [Vector3.UP, Vector3.UP, Vector3.UP, Vector3.UP]
var _contact_points: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _raw_spring_forces: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _arb_forces: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	_event_bus = get_node_or_null("/root/EventBus")
	_load_bus_spec()
	_configure_rigid_body()
	_ensure_collision_hull()
	_rebuild_suspension_geometry()
	_init_wheel_ray_query()
	_update_gear_label()


func _exit_tree() -> void:
	_wheel_ray_query = null
	_exclude_self_rids.clear()
	_event_bus = null
	_hull_collider = null


func _init_wheel_ray_query() -> void:
	_exclude_self_rids.clear()
	var self_rid: RID = get_rid()
	if self_rid.is_valid():
		_exclude_self_rids.append(self_rid)
	if _wheel_ray_query == null:
		_wheel_ray_query = PhysicsRayQueryParameters3D.new()
	_wheel_ray_query.hit_from_inside = false
	_wheel_ray_query.collide_with_bodies = true
	_wheel_ray_query.collide_with_areas = false
	_wheel_ray_query.collision_mask = GameConstants.MASK_WHEEL_RAY
	_wheel_ray_query.exclude = _exclude_self_rids


func _load_bus_spec() -> void:
	if Engine.is_editor_hint():
		return
	var catalog: Node = get_node_or_null("/root/DataCatalog")
	if catalog != null and catalog.has_method("get_bus_by_id"):
		var spec_v: Variant = catalog.call("get_bus_by_id", bus_id)
		if spec_v is Dictionary and not (spec_v as Dictionary).is_empty():
			_bus_spec = (spec_v as Dictionary).duplicate(true)

	mass = float(_bus_spec.get("mass_kg", 15200.0))
	wheelbase_m = float(_bus_spec.get("wheelbase_m", 6.20))
	front_z = float(_bus_spec.get("front_z", -3.35))
	rear_z = float(_bus_spec.get("rear_z", 2.85))
	front_half_track = float(_bus_spec.get("front_half_track", 1.06))
	rear_half_track = float(_bus_spec.get("rear_half_track", 1.00))
	wheel_radius = float(_bus_spec.get("wheel_radius", 0.51))
	max_steer_deg = float(_bus_spec.get("max_steer_deg", 44.0))
	suspension_rest_m = float(_bus_spec.get("suspension_rest_m", 0.42))
	suspension_travel_m = float(_bus_spec.get("suspension_travel_m", 0.26))
	center_of_mass_y = float(_bus_spec.get("center_of_mass_y", 1.30))
	max_speed_kmh = float(_bus_spec.get("max_speed_kmh", 110.0))
	reverse_ratio = float(_bus_spec.get("reverse_ratio", 5.10))
	final_drive = float(_bus_spec.get("final_drive", 4.33))
	max_torque_nm = float(_bus_spec.get("max_torque_nm", 1650.0))
	idle_rpm = float(_bus_spec.get("idle_rpm", 650.0))
	redline_rpm = float(_bus_spec.get("redline_rpm", 2400.0))
	max_fuel_liters = float(_bus_spec.get("fuel_capacity_l", 400.0))
	fuel_liters = max_fuel_liters
	_last_emitted_fuel = fuel_liters

	var raw_ratios: Variant = _bus_spec.get("gear_ratios", null)
	if raw_ratios is Array and (raw_ratios as Array).size() >= 4:
		var parsed := PackedFloat32Array()
		for item: Variant in raw_ratios:
			parsed.append(float(item))
		gear_ratios = parsed


func get_bus_spec() -> Dictionary:
	return _bus_spec


func _configure_rigid_body() -> void:
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0.0, center_of_mass_y, center_of_mass_z)
	collision_layer = GameConstants.LAYER_PLAYER_BUS
	collision_mask = GameConstants.MASK_BUS_COLLISION
	continuous_cd = true
	can_sleep = false
	linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	linear_damp = 0.0
	angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	angular_damp = 0.25


func _ensure_collision_hull() -> void:
	_hull_collider = get_node_or_null("ChassisHullCollider") as CollisionShape3D
	if _hull_collider == null:
		_hull_collider = CollisionShape3D.new()
		_hull_collider.name = "ChassisHullCollider"
		var box := BoxShape3D.new()
		box.size = Vector3(2.44, 2.88, 11.95)
		_hull_collider.shape = box
		_hull_collider.position = Vector3(0.0, 2.02, 0.0)
		add_child(_hull_collider)


func _rebuild_suspension_geometry() -> void:
	# Mount Y = wheel_radius + 0.5 * suspension_rest_m = 0.51 + 0.21 = 0.72m
	# At static equilibrium (comp = 0.21m), tire bottom sits flush at Y = 0.0m
	# and wheel hub sits at Y = 0.51m with equal 0.21m droop and 0.21m bump travel.
	_static_sag_m = clampf(suspension_rest_m * 0.5, 0.14, suspension_rest_m * 0.65)
	var mount_y: float = wheel_radius + (suspension_rest_m - _static_sag_m)
	_wheel_mounts = [
		Vector3(-front_half_track, mount_y, front_z),
		Vector3(front_half_track, mount_y, front_z),
		Vector3(-rear_half_track, mount_y, rear_z),
		Vector3(rear_half_track, mount_y, rear_z),
	]

	var total_weight: float = mass * GRAVITY_ACCEL
	var dist_front: float = maxf(absf(front_z - center_of_mass_z), 0.5)
	var dist_rear: float = maxf(absf(rear_z - center_of_mass_z), 0.5)
	var span: float = maxf(dist_front + dist_rear, 1.0)
	var front_axle_weight: float = total_weight * (dist_rear / span)
	var rear_axle_weight: float = total_weight * (dist_front / span)

	_static_wheel_loads[WHEEL_FL] = front_axle_weight * 0.5
	_static_wheel_loads[WHEEL_FR] = front_axle_weight * 0.5
	_static_wheel_loads[WHEEL_RL] = rear_axle_weight * 0.5
	_static_wheel_loads[WHEEL_RR] = rear_axle_weight * 0.5

	for i: int in range(WHEEL_COUNT):
		wheel_compressions[i] = _static_sag_m
		_prev_compressions[i] = _static_sag_m
		wheel_visual_offsets[i] = 0.0
		wheel_comp_velocities[i] = 0.0
		wheel_normal_loads[i] = _static_wheel_loads[i]


func _physics_process(delta: float) -> void:
	if delta <= 0.0:
		return
	var dt: float = minf(delta, 0.05)

	_update_orientation_and_speed(dt)
	_update_steering(dt)
	_update_air_brake_system(dt)
	_update_drivetrain_and_rpm(dt)
	_step_suspension_and_tires(dt)
	_apply_aerodynamic_drag()
	_update_fuel_consumption(dt)


func _update_orientation_and_speed(dt: float) -> void:
	var bus_fwd: Vector3 = -global_basis.z
	var bus_right: Vector3 = global_basis.x
	var bus_up: Vector3 = global_basis.y

	forward_speed_mps = linear_velocity.dot(bus_fwd)
	speed_kmh = absf(forward_speed_mps) * 3.6

	pitch_deg = rad_to_deg(asin(clampf(bus_fwd.y, -1.0, 1.0)))
	roll_deg = rad_to_deg(atan2(-bus_right.y, bus_up.y))

	var local_up_vel: float = linear_velocity.dot(bus_up)
	chassis_vertical_accel = (local_up_vel - _prev_local_up_vel) / dt
	_prev_local_up_vel = local_up_vel

	if bus_up.y < 0.50 or absf(roll_deg) > 62.0:
		is_tipped = true
		_tipped_timer += dt
	elif absf(roll_deg) > 54.0 and speed_kmh < 5.0:
		_tipped_timer += dt
		if _tipped_timer >= 0.85:
			is_tipped = true
	else:
		_tipped_timer = 0.0
		is_tipped = false


func _update_steering(dt: float) -> void:
	var target_steer: float = clampf(steer_input, -1.0, 1.0)
	var returning: bool = absf(target_steer) < absf(smoothed_steer_input) or (target_steer * smoothed_steer_input < 0.0)
	# Heavy hydraulic bus steering rack feel: responsive enough for hairpins, never twitchy
	var speed_norm: float = clampf(speed_kmh / 100.0, 0.0, 1.0)
	var turn_rate: float = lerpf(1.75, 1.25, speed_norm)
	var return_rate: float = lerpf(2.35, 2.85, speed_norm)
	var steer_rate: float = return_rate if returning else turn_rate
	smoothed_steer_input = move_toward(smoothed_steer_input, target_steer, steer_rate * dt)

	# Speed-sensitive steering lock: 44 deg below 20 km/h -> 14 deg at 100 km/h
	var t: float = clampf((speed_kmh - 20.0) / 80.0, 0.0, 1.0)
	var smooth_t: float = t * t * (3.0 - 2.0 * t)
	var current_max_deg: float = lerpf(max_steer_deg, min_steer_deg_highway, smooth_t)
	var center_angle_rad: float = -smoothed_steer_input * deg_to_rad(current_max_deg)
	front_steer_rad = center_angle_rad

	# Ackermann steering geometry for FL (0) and FR (1)
	if absf(center_angle_rad) < 0.0005:
		wheel_steer_rad[WHEEL_FL] = 0.0
		wheel_steer_rad[WHEEL_FR] = 0.0
	else:
		var abs_delta: float = absf(center_angle_rad)
		var turn_radius: float = wheelbase_m / maxf(tan(abs_delta), 0.001)
		var inner_angle: float = atan2(wheelbase_m, maxf(turn_radius - front_half_track, 1.2))
		var outer_angle: float = atan2(wheelbase_m, turn_radius + front_half_track)
		var max_inner_rad: float = deg_to_rad(minf(max_steer_deg + 6.0, 52.0))
		inner_angle = minf(inner_angle, max_inner_rad)

		if center_angle_rad > 0.0:
			# Left turn (+Y yaw): FL is inner, FR is outer
			wheel_steer_rad[WHEEL_FL] = inner_angle
			wheel_steer_rad[WHEEL_FR] = outer_angle
		else:
			# Right turn (-Y yaw): FR is inner, FL is outer
			wheel_steer_rad[WHEEL_FL] = -outer_angle
			wheel_steer_rad[WHEEL_FR] = -inner_angle

	wheel_steer_rad[WHEEL_RL] = 0.0
	wheel_steer_rad[WHEEL_RR] = 0.0


func _update_air_brake_system(dt: float) -> void:
	var rpm_norm: float = clampf((rpm - idle_rpm) / maxf(redline_rpm - idle_rpm, 100.0), 0.0, 1.0)
	var recharge_rate: float = lerpf(0.12, 0.35, rpm_norm)
	air_pressure_bar = minf(GameConstants.AIR_PRESSURE_MAX_BAR, air_pressure_bar + recharge_rate * dt)

	var brake_now: float = clampf(brake_input, 0.0, 1.0)
	if brake_now > 0.12:
		if not _brake_was_applied:
			# Initial brake chamber stroke air pulse
			air_pressure_bar = maxf(0.0, air_pressure_bar - 0.28)
			_brake_was_applied = true
		_peak_brake_press = maxf(_peak_brake_press, brake_now)
		# Sustained air drain when riding service brakes hard
		air_pressure_bar = maxf(0.0, air_pressure_bar - 0.65 * brake_now * dt)
	elif brake_now < 0.06 and _brake_was_applied:
		_brake_was_applied = false
		if _peak_brake_press >= 0.22:
			var intensity: float = clampf(_peak_brake_press, 0.22, 1.0)
			if _event_bus != null:
				_event_bus.emit_signal("bus_air_brake_release", false, intensity)
		_peak_brake_press = 0.0

	if air_pressure_bar < GameConstants.AIR_PRESSURE_LOW_BAR:
		low_air_warning = true
	elif air_pressure_bar >= GameConstants.AIR_PRESSURE_LOW_BAR + 0.3:
		low_air_warning = false


func _get_air_brake_effectiveness() -> float:
	if air_pressure_bar >= GameConstants.AIR_PRESSURE_LOW_BAR:
		return 1.0
	var span: float = maxf(GameConstants.AIR_PRESSURE_LOW_BAR - AIR_PRESSURE_MIN_FADE_BAR, 0.1)
	var ratio: float = clampf((air_pressure_bar - AIR_PRESSURE_MIN_FADE_BAR) / span, 0.0, 1.0)
	return lerpf(AIR_FADE_MIN_RATIO, 1.0, ratio)


func _update_drivetrain_and_rpm(dt: float) -> void:
	_shift_cooldown = maxf(0.0, _shift_cooldown - dt)
	_shift_cut_timer = maxf(0.0, _shift_cut_timer - dt)

	var target_retarder: float = float(retarder_level) / float(GameConstants.RETARDER_MAX_LEVEL)
	_retarder_smooth = move_toward(_retarder_smooth, target_retarder, 2.6 * dt)

	# Sync effective gear with AUTO selector when in AUTO mode
	if gearbox_mode == GameConstants.GearboxMode.AUTO:
		match auto_gear:
			GameConstants.AutoGear.PARK:
				current_gear = 0
			GameConstants.AutoGear.NEUTRAL:
				current_gear = 0
			GameConstants.AutoGear.REVERSE:
				current_gear = -1
			GameConstants.AutoGear.DRIVE:
				if current_gear < 1:
					current_gear = 1
				_evaluate_auto_shift()

	# Compute target engine RPM from driveline coupling + torque converter slip
	var wheel_circ: float = TAU * wheel_radius
	var gear_ratio: float = _get_active_gear_ratio()
	var target_rpm: float = idle_rpm

	if current_gear == 0 or gear_ratio <= 0.001:
		# Park or Neutral: free-revving diesel
		target_rpm = lerpf(idle_rpm, redline_rpm * 0.92, clampf(throttle_input, 0.0, 1.0))
	else:
		var directional_speed: float = forward_speed_mps if current_gear > 0 else -forward_speed_mps
		var wheel_rpm: float = (maxf(directional_speed, 0.0) / wheel_circ) * 60.0
		var coupled_rpm: float = wheel_rpm * gear_ratio * final_drive
		# Torque converter stall slip at launch (gives authentic heavy launch revs around 1150-1450 RPM)
		var slip_rpm: float = idle_rpm + clampf(throttle_input, 0.0, 1.0) * 720.0
		if absf(forward_speed_mps) < 4.0 and throttle_input > 0.05:
			target_rpm = maxf(coupled_rpm, slip_rpm)
		else:
			target_rpm = maxf(coupled_rpm, idle_rpm)
		if _shift_cut_timer > 0.0:
			target_rpm = maxf(idle_rpm, target_rpm * 0.85)

	target_rpm = clampf(target_rpm, idle_rpm * 0.92, redline_rpm + 150.0)
	var rpm_response: float = 9.0 if target_rpm > rpm else 6.5
	rpm = lerpf(rpm, target_rpm, 1.0 - exp(-rpm_response * dt))
	_update_gear_label()


func _evaluate_auto_shift() -> void:
	if _shift_cooldown > 0.0:
		return
	var max_gear: int = gear_ratios.size()
	if forward_speed_mps < 2.2 and current_gear > 1:
		current_gear = 1
		_shift_cooldown = 0.45
		return

	var wheel_circ: float = TAU * wheel_radius
	var cur_ratio: float = _get_active_gear_ratio()
	var wheel_rpm: float = (maxf(forward_speed_mps, 0.0) / wheel_circ) * 60.0
	var shaft_rpm: float = wheel_rpm * cur_ratio * final_drive

	# Hill awareness: delay upshifts and trigger earlier downshifts on steep climbs
	var uphill_bias: float = clampf(pitch_deg - 2.0, 0.0, 8.0) * 30.0
	var upshift_rpm: float = 1760.0 + throttle_input * 260.0 + uphill_bias
	var downshift_rpm: float = 1020.0 + throttle_input * 240.0 + uphill_bias * 0.85

	if current_gear < max_gear and shaft_rpm >= upshift_rpm and throttle_input > 0.08:
		# Ensure next gear won't lug below 1080 RPM on a climb
		var next_ratio: float = gear_ratios[current_gear]
		var next_rpm: float = wheel_rpm * next_ratio * final_drive
		if next_rpm >= 1060.0 + uphill_bias * 0.5:
			current_gear += 1
			_shift_cooldown = 0.68
			_shift_cut_timer = 0.22
	elif current_gear > 1 and shaft_rpm <= downshift_rpm:
		current_gear -= 1
		_shift_cooldown = 0.55
		_shift_cut_timer = 0.14


func _get_active_gear_ratio() -> float:
	if current_gear == -1:
		return reverse_ratio
	if current_gear >= 1 and current_gear <= gear_ratios.size():
		return gear_ratios[current_gear - 1]
	return 0.0


func _sample_diesel_torque_nm(engine_rpm: float) -> float:
	# 380 HP / 1650 Nm commercial diesel flat torque plateau (1100-1700 RPM)
	var factor: float = 0.62
	if engine_rpm < 1100.0:
		var t: float = clampf((engine_rpm - idle_rpm) / maxf(1100.0 - idle_rpm, 1.0), 0.0, 1.0)
		factor = lerpf(0.64, 1.00, t)
	elif engine_rpm <= 1700.0:
		factor = 1.00
	elif engine_rpm <= 2000.0:
		var t: float = (engine_rpm - 1700.0) / 300.0
		factor = lerpf(1.00, 0.85, t)
	elif engine_rpm <= 2280.0:
		var t: float = (engine_rpm - 2000.0) / 280.0
		factor = lerpf(0.85, 0.55, t)
	elif engine_rpm <= redline_rpm + 60.0:
		var t: float = (engine_rpm - 2280.0) / maxf(redline_rpm + 60.0 - 2280.0, 1.0)
		factor = lerpf(0.55, 0.05, t)
	else:
		factor = 0.0
	return max_torque_nm * factor


func _compute_drive_force_per_rear_wheel() -> float:
	if fuel_liters <= 0.01:
		return 0.0
	if parking_brake:
		return 0.0
	if gearbox_mode == GameConstants.GearboxMode.AUTO and (auto_gear == GameConstants.AutoGear.PARK or auto_gear == GameConstants.AutoGear.NEUTRAL):
		return 0.0
	if current_gear == 0:
		return 0.0
	if _shift_cut_timer > 0.0:
		return 0.0
	if throttle_input <= 0.01:
		return 0.0

	var eff_throttle: float = clampf(throttle_input, 0.0, 1.0)

	# Smooth ECU road-speed governor (106 -> 112 km/h forward, 16 -> 21 km/h reverse)
	if current_gear > 0:
		var gov_start: float = max_speed_kmh - 4.0
		var gov_end: float = max_speed_kmh + 2.0
		if forward_speed_mps * 3.6 > gov_start:
			var g_t: float = clampf((forward_speed_mps * 3.6 - gov_start) / maxf(gov_end - gov_start, 0.5), 0.0, 1.0)
			eff_throttle *= (1.0 - g_t)
	elif current_gear == -1:
		var rev_kmh: float = -forward_speed_mps * 3.6
		if rev_kmh > 16.0:
			var r_t: float = clampf((rev_kmh - 16.0) / 5.0, 0.0, 1.0)
			eff_throttle *= (1.0 - r_t)

	if eff_throttle <= 0.001:
		return 0.0

	var gear_ratio: float = _get_active_gear_ratio()
	var engine_torque: float = _sample_diesel_torque_nm(rpm) * eff_throttle
	# Torque converter launch multiplication at very low speeds in Gear 1 or Reverse
	var tc_mult: float = 1.0
	if (current_gear == 1 or current_gear == -1) and speed_kmh < 14.0:
		tc_mult = lerpf(1.32, 1.0, clampf(speed_kmh / 14.0, 0.0, 1.0))

	var drivetrain_eff: float = 0.88
	var total_wheel_torque: float = engine_torque * tc_mult * gear_ratio * final_drive * drivetrain_eff
	var total_force: float = total_wheel_torque / maxf(wheel_radius, 0.2)
	var sign_dir: float = 1.0 if current_gear > 0 else -1.0
	return (total_force * 0.5) * sign_dir


func _compute_engine_and_retarder_brake_per_rear_wheel() -> float:
	var total_brake_force: float = 0.0
	var abs_speed: float = absf(forward_speed_mps)

	# Engine compression braking when coasting off-throttle in gear
	if current_gear != 0 and throttle_input < 0.06 and abs_speed > 1.2:
		var rpm_ratio: float = clampf((rpm - idle_rpm) / maxf(redline_rpm - idle_rpm, 100.0), 0.0, 1.0)
		var engine_drag_nm: float = (62.0 + 165.0 * rpm_ratio)
		var gear_ratio: float = _get_active_gear_ratio()
		var drag_wheel_force: float = (engine_drag_nm * gear_ratio * final_drive * 0.85) / maxf(wheel_radius, 0.2)
		total_brake_force += minf(drag_wheel_force, 12000.0)

	# 3-level hydrodynamic/eddy-current retarder (zero air drain, smooth speed-proportional)
	if _retarder_smooth > 0.001 and abs_speed > 0.6:
		# Smooth low-speed taper so retarder never locks wheels or reverses the bus
		var low_taper: float = clampf((abs_speed - 0.6) / 3.0, 0.0, 1.0)
		var speed_curve: float = clampf(abs_speed / 11.11, 0.0, 1.38)
		# Calibrated so on 10% descent: Level 2 holds ~42-46 km/h, Level 3 holds ~33-38 km/h
		var max_retarder_force: float = 16200.0
		total_brake_force += max_retarder_force * _retarder_smooth * low_taper * speed_curve

	return total_brake_force * 0.5


func _step_suspension_and_tires(dt: float) -> void:
	var space_state: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	if space_state == null:
		return

	if _wheel_ray_query == null:
		_init_wheel_ray_query()

	var bus_up: Vector3 = global_basis.y
	var bus_down: Vector3 = -bus_up
	var global_com: Vector3 = global_position + global_basis * center_of_mass
	var grav_vec: Vector3 = Vector3(0.0, -GRAVITY_ACCEL, 0.0)

	for w_idx: int in range(WHEEL_COUNT):
		_hit_grounded[w_idx] = false
		_hit_normals[w_idx] = Vector3.UP
		_contact_points[w_idx] = Vector3.ZERO
		_raw_spring_forces[w_idx] = 0.0
		_arb_forces[w_idx] = 0.0

	# Pass 1: Multi-ray ground sampling & air-spring + damper calculation
	for i: int in range(WHEEL_COUNT):
		_bump_cooldowns[i] = maxf(0.0, _bump_cooldowns[i] - dt)
		var mount_local: Vector3 = _wheel_mounts[i]
		var mount_global: Vector3 = global_transform * mount_local
		var steer_basis: Basis = global_basis * Basis(Vector3.UP, wheel_steer_rad[i])

		var best_cur_len: float = suspension_rest_m + 1.0
		var best_normal: Vector3 = bus_up
		var any_hit: bool = false

		for r_idx: int in range(RAY_LONG_OFFSETS.size()):
			var dz: float = RAY_LONG_OFFSETS[r_idx]
			var r_eff: float = sqrt(maxf(wheel_radius * wheel_radius - dz * dz, 0.01))
			var ray_origin: Vector3 = mount_global + steer_basis.z * dz
			var ray_len: float = suspension_rest_m + r_eff
			var ray_end: Vector3 = ray_origin + bus_down * ray_len

			_wheel_ray_query.from = ray_origin
			_wheel_ray_query.to = ray_end
			var res: Dictionary = space_state.intersect_ray(_wheel_ray_query)
			if not res.is_empty():
				var hit_pos: Vector3 = res["position"] as Vector3
				var hit_dist: float = (hit_pos - ray_origin).dot(bus_down)
				var cur_len: float = hit_dist - r_eff
				if cur_len < best_cur_len:
					best_cur_len = cur_len
					var n: Vector3 = (res["normal"] as Vector3).normalized()
					# Soften near-vertical snag normals so curb edges don't kick sideways
					if n.dot(bus_up) < 0.55:
						n = n.lerp(bus_up, 0.5).normalized()
					best_normal = n
					any_hit = true

		_hit_grounded[i] = any_hit
		wheel_grounded[i] = any_hit

		if any_hit:
			var clamped_len: float = clampf(best_cur_len, -0.05, suspension_rest_m)
			var comp: float = clampf(suspension_rest_m - clamped_len, 0.0, suspension_rest_m + 0.05)
			var comp_vel: float = (comp - _prev_compressions[i]) / dt
			wheel_compressions[i] = comp
			wheel_comp_velocities[i] = comp_vel
			wheel_visual_offsets[i] = clampf(comp - _static_sag_m, -_static_sag_m, suspension_travel_m * 0.85)
			_hit_normals[i] = best_normal
			_contact_points[i] = mount_global + bus_down * (clamped_len + wheel_radius)

			# Suspension bump thump event detection (rate-limited per wheel)
			if comp_vel > 0.72 and _bump_cooldowns[i] <= 0.0:
				var bump_intensity: float = clampf((comp_vel - 0.62) / 2.25, 0.15, 1.0)
				if _event_bus != null:
					_event_bus.emit_signal("bus_suspension_bump", i, bump_intensity)
				_bump_cooldowns[i] = 0.22

			# Progressive pneumatic air-bellows spring curve:
			# F(u) = F_eq * 2u * (1 + p * (u - 0.5)) -> exact equilibrium at u = 0.5,
			# 0 at droop u = 0, ~1.25 Hz front (p=0.65), ~1.33 Hz rear (p=1.00)
			var is_front: bool = (i == WHEEL_FL or i == WHEEL_FR)
			var u: float = clampf(comp / maxf(suspension_rest_m, 0.1), 0.0, 1.25)
			var prog_p: float = 0.65 if is_front else 1.00
			var f_eq: float = _static_wheel_loads[i]
			var spring_force: float = f_eq * (2.0 * u * (1.0 + prog_p * (u - 0.5)))

			# Progressive hydraulic bump stop in final 20% of travel
			if u > 0.80:
				var excess: float = u - 0.80
				spring_force += f_eq * (5.5 * excess + 18.0 * excess * excess)

			# Asymmetric air-ride damping (softer compression, firmer rebound)
			var c_comp: float = 13880.0 if is_front else 15760.0
			var c_reb: float = 24300.0 if is_front else 27580.0
			var damp_k: float = c_comp if comp_vel >= 0.0 else c_reb
			var damp_force: float = comp_vel * damp_k

			_raw_spring_forces[i] = spring_force + damp_force
			_prev_compressions[i] = comp
		else:
			# Droop smoothly toward full extension in air
			var droop_comp: float = move_toward(_prev_compressions[i], 0.0, 2.4 * dt)
			wheel_compressions[i] = droop_comp
			wheel_comp_velocities[i] = (droop_comp - _prev_compressions[i]) / dt
			wheel_visual_offsets[i] = clampf(droop_comp - _static_sag_m, -_static_sag_m, suspension_travel_m * 0.85)
			_prev_compressions[i] = droop_comp
			_raw_spring_forces[i] = 0.0

	# Pass 2: Anti-Roll Bars (left/right transfer per axle)
	var k_arb_front: float = 32000.0
	var k_arb_rear: float = 45000.0

	if _hit_grounded[WHEEL_FL] and _hit_grounded[WHEEL_FR]:
		var f_arb_f: float = k_arb_front * (wheel_compressions[WHEEL_FL] - wheel_compressions[WHEEL_FR])
		_arb_forces[WHEEL_FL] = f_arb_f
		_arb_forces[WHEEL_FR] = -f_arb_f
	if _hit_grounded[WHEEL_RL] and _hit_grounded[WHEEL_RR]:
		var f_arb_r: float = k_arb_rear * (wheel_compressions[WHEEL_RL] - wheel_compressions[WHEEL_RR])
		_arb_forces[WHEEL_RL] = f_arb_r
		_arb_forces[WHEEL_RR] = -f_arb_r

	# Pass 3: Apply suspension normal force + tire traction/braking/lateral forces
	var drive_force_rear: float = _compute_drive_force_per_rear_wheel()
	var eng_ret_brake_rear: float = _compute_engine_and_retarder_brake_per_rear_wheel()
	var air_eff: float = _get_air_brake_effectiveness()
	var is_park_locked: bool = parking_brake or (gearbox_mode == GameConstants.GearboxMode.AUTO and auto_gear == GameConstants.AutoGear.PARK)

	var service_brake_front: float = 27664.0 * clampf(brake_input, 0.0, 1.0) * air_eff
	var service_brake_rear: float = 25536.0 * clampf(brake_input, 0.0, 1.0) * air_eff

	for i: int in range(WHEEL_COUNT):
		if not _hit_grounded[i]:
			wheel_normal_loads[i] = 0.0
			# Gently spin down airborne wheels
			var air_spin_v: float = forward_speed_mps * 0.96
			wheel_spin_angles[i] = wrapf(wheel_spin_angles[i] - (air_spin_v * dt / maxf(wheel_radius, 0.2)), -TAU, TAU)
			continue

		# Tires only push UP against asphalt (never pull down) -> authentic inner-wheel lift & rollover!
		var f_normal: float = maxf(0.0, _raw_spring_forces[i] + _arb_forces[i])
		wheel_normal_loads[i] = f_normal
		if f_normal <= 1.0:
			continue

		var normal: Vector3 = _hit_normals[i]
		var contact_pt: Vector3 = _contact_points[i]
		var force_offset: Vector3 = contact_pt - global_position

		# Apply upward suspension force along road contact normal (projected gently onto bus_up)
		var up_projection: float = maxf(normal.dot(bus_up), 0.35)
		apply_force(normal * (f_normal * up_projection), force_offset)

		# Tire coordinate frame projected onto road surface plane
		var wheel_basis: Basis = global_basis * Basis(Vector3.UP, wheel_steer_rad[i])
		var w_fwd: Vector3 = -wheel_basis.z
		w_fwd = (w_fwd - normal * w_fwd.dot(normal))
		if w_fwd.length_squared() < 0.0001:
			w_fwd = -global_basis.z
		w_fwd = w_fwd.normalized()

		var w_right: Vector3 = w_fwd.cross(normal).normalized()
		if w_right.dot(wheel_basis.x) < 0.0:
			w_right = -w_right

		var v_contact: Vector3 = linear_velocity + angular_velocity.cross(contact_pt - global_com)
		var v_long: float = v_contact.dot(w_fwd)
		var v_lat: float = v_contact.dot(w_right)

		var is_front: bool = (i == WHEEL_FL or i == WHEEL_FR)
		var m_eff: float = f_normal / GRAVITY_ACCEL
		var mu_long: float = (0.88 if is_front else 0.92) * surface_grip_scale
		var mu_lat: float = (0.88 if is_front else 0.96) * surface_grip_scale

		# --- Longitudinal Force (Drive + Retarder/Engine Brake + Service/Parking Brake + Rolling Res) ---
		var f_long: float = 0.0
		if not is_front:
			f_long += drive_force_rear

		var wheel_brake_cap: float = service_brake_front if is_front else service_brake_rear
		if not is_front:
			wheel_brake_cap += eng_ret_brake_rear
		if is_park_locked:
			# Strong parking brake holds 15.2t coach dead-still even on >= 11% mountain slopes
			wheel_brake_cap += 48000.0 if not is_front else 16000.0

		# Rolling resistance + low-speed anti-creep static hold
		var g_long: float = grav_vec.dot(w_fwd)
		var holding_brake: bool = wheel_brake_cap > 200.0
		var static_stop_window: float = 0.45 if holding_brake else 0.08

		if absf(v_long) < static_stop_window and (holding_brake or absf(f_long) < 50.0):
			# Proportional static friction hold (zero creep & zero micro-jitter on 11% slopes)
			var f_cancel: float = -v_long * (m_eff / maxf(dt * 2.4, 0.02)) - m_eff * g_long - f_long
			var cap: float = wheel_brake_cap + 0.012 * f_normal
			f_long += clampf(f_cancel, -cap, cap)
		else:
			var roll_res: float = 0.008 * f_normal
			var total_oppose: float = wheel_brake_cap + roll_res
			var stop_impulse_force: float = absf(v_long) * (m_eff / maxf(dt * 1.4, 0.016))
			var applied_oppose: float = minf(total_oppose, stop_impulse_force)
			f_long -= signf(v_long) * applied_oppose

		# --- Lateral Tire Force (Pacejka Magic Curve + Low-Speed Static Blend) ---
		var abs_v_long: float = absf(v_long)
		var pacejka_b: float = 7.2 if is_front else 9.0
		var pacejka_c: float = 1.45
		var d_lat: float = mu_lat * f_normal
		var slip_angle: float = atan2(v_lat, maxf(abs_v_long, 1.5))
		var f_lat_high: float = -d_lat * sin(pacejka_c * atan(pacejka_b * slip_angle))

		var g_lat: float = grav_vec.dot(w_right)
		var f_lat_low: float = clampf(-v_lat * (m_eff / maxf(dt * 3.0, 0.024)) - m_eff * g_lat, -d_lat, d_lat)

		var blend: float = clampf((abs_v_long - 0.5) / 1.5, 0.0, 1.0)
		var smooth_blend: float = blend * blend * (3.0 - 2.0 * blend)
		var f_lat: float = lerpf(f_lat_low, f_lat_high, smooth_blend)

		# --- Combined Friction Circle (with ABS steering priority) ---
		var max_long_f: float = mu_long * f_normal
		f_long = clampf(f_long, -max_long_f, max_long_f)
		f_lat = clampf(f_lat, -d_lat, d_lat)

		var f_max_comb: float = maxf(mu_long, mu_lat) * f_normal
		var f_mag_sq: float = f_long * f_long + f_lat * f_lat
		if f_mag_sq > f_max_comb * f_max_comb and f_mag_sq > 1.0:
			var scale_c: float = f_max_comb / sqrt(f_mag_sq)
			f_long *= scale_c
			f_lat *= minf(1.0, scale_c * 1.08)

		var total_tire_force: Vector3 = w_fwd * f_long + w_right * f_lat
		apply_force(total_tire_force, force_offset)

		# Visual wheel rolling angle (negative local X rotation moves top of tire forward toward -Z)
		var wheel_roll_speed: float = 0.0 if (is_park_locked and abs_v_long < 0.2) else v_long
		wheel_spin_angles[i] = wrapf(wheel_spin_angles[i] - (wheel_roll_speed * dt / maxf(wheel_radius, 0.2)), -TAU, TAU)


func _apply_aerodynamic_drag() -> void:
	var spd_sq: float = linear_velocity.length_squared()
	if spd_sq < 0.04:
		return
	# 0.5 * rho(1.225) * Cd(0.65) * A(8.5 m^2) = 3.384 N/(m/s)^2
	var drag_mag: float = 3.384 * spd_sq
	apply_central_force(-linear_velocity.normalized() * drag_mag)


func _update_fuel_consumption(dt: float) -> void:
	# Realistic 380 HP diesel burn: ~2.5 L/h idle up to ~38 L/h full load
	var rpm_norm: float = clampf((rpm - idle_rpm) / maxf(redline_rpm - idle_rpm, 100.0), 0.0, 1.0)
	var load_factor: float = clampf(throttle_input, 0.0, 1.0) * (0.45 + 0.55 * rpm_norm)
	var burn_lps: float = 0.0007 + 0.0099 * load_factor
	fuel_liters = maxf(0.0, fuel_liters - burn_lps * dt)

	_fuel_emit_accum += dt
	if _fuel_emit_accum >= 2.0 or absf(fuel_liters - _last_emitted_fuel) >= 0.15:
		_fuel_emit_accum = 0.0
		_last_emitted_fuel = fuel_liters
		if _event_bus != null:
			_event_bus.emit_signal("bus_fuel_changed", fuel_liters, max_fuel_liters)


func _update_gear_label() -> void:
	if gearbox_mode == GameConstants.GearboxMode.AUTO:
		match auto_gear:
			GameConstants.AutoGear.PARK:
				gear_label = "P"
			GameConstants.AutoGear.REVERSE:
				gear_label = "R"
			GameConstants.AutoGear.NEUTRAL:
				gear_label = "N"
			_:
				gear_label = "D%d" % clampi(current_gear, 1, gear_ratios.size())
	else:
		if current_gear == -1:
			gear_label = "R"
		elif current_gear == 0:
			gear_label = "N"
		else:
			gear_label = "M%d" % clampi(current_gear, 1, gear_ratios.size())


func reset_physics_state(target_transform: Transform3D) -> void:
	global_transform = target_transform
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	if is_inside_tree():
		PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, target_transform)
		PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_LINEAR_VELOCITY, Vector3.ZERO)
		PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_ANGULAR_VELOCITY, Vector3.ZERO)

	speed_kmh = 0.0
	forward_speed_mps = 0.0
	chassis_vertical_accel = 0.0
	_prev_local_up_vel = 0.0
	_tipped_timer = 0.0
	is_tipped = false
	_shift_cooldown = 0.0
	_shift_cut_timer = 0.0
	for i: int in range(WHEEL_COUNT):
		wheel_compressions[i] = _static_sag_m
		_prev_compressions[i] = _static_sag_m
		wheel_visual_offsets[i] = 0.0
		wheel_comp_velocities[i] = 0.0
		_bump_cooldowns[i] = 0.0
