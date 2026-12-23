class_name VehiclePhysics
extends RigidBody3D

# Heavy 12.18m Commercial Coach Physics Engine (v0.1.15 — vn_bluesky_45 BlueSky 45 Touring)
# True 4-wheel multi-ray polytropic ECAS 6-bellows pneumatic air suspension (1.05-1.15 Hz),
# high-speed multi-zone road micro-profile, dynamic mass/CoG, RWD 9.5L I6 Turbo Diesel drivetrain
# with fuel-rack slew, reflected flywheel inertia, ECU low-gear torque limiting & 6-speed gearbox,
# speed-sensitive Front Ackermann steering, neutral-understeer Brush/Pacejka tires, ESC,
# 10-bar pneumatic air brakes + thermal fade, 3-level propshaft Retarder, ABS, ASR/TCS & Hill-Start Assist.
# Strictly zero per-frame allocations in _physics_process().

const GRAVITY_MPS2: float = 9.81
const AIR_DENSITY_KG_M3: float = 1.20
const WHEEL_COUNT: int = 4
const ARC_RAY_OFFSET_Z: float = 0.26
const MAX_VISUAL_BUMP_M: float = 0.105
const MAX_VISUAL_DROOP_M: float = 0.115
const SHIFT_DURATION_SEC: float = 0.55
const TELEMETRY_EMIT_INTERVAL_SEC: float = 0.05
const FUEL_EMIT_INTERVAL_SEC: float = 0.25
const SERVICE_BRAKE_DUAL_CIRCUIT_MULT: float = 1.05
const PARKING_HOLD_TORQUE_NM: float = 38000.0
const HILL_ASSIST_SLOPE_PCT: float = 3.0
const ROLLOVER_UP_Y_THRESHOLD: float = 0.55
const BUMP_SOUND_COOLDOWN_SEC: float = 0.18

# --- Configured Vehicle Spec Parameters (loaded from data/buses.json) ---
var _bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
var _bus_name: String = "BlueSky 45 Touring (BS-120S)"
var _bus_class_vi: String = "Xe Khach 45 Cho Duong Dai"

var _length_m: float = 12.18
var _width_m: float = 2.50
var _height_m: float = 3.56
var _wheelbase_m: float = 6.20
var _front_track_m: float = 2.12
var _rear_track_m: float = 2.00
var _wheel_radius_m: float = 0.51
var _tire_spec: String = "295/80R22.5"
var _turning_radius_m: float = 11.5

var _engine_model: String = "BS-D950 9.5L I6 Turbo Intercooler"
var _displacement_l: float = 9.5
var _max_power_hp: float = 375.0
var _max_power_kw: float = 276.0
var _max_power_rpm: float = 1900.0
var _max_torque_nm: float = 1800.0
var _peak_torque_rpm_range: Array = [1000, 1400]
var _idle_rpm: float = 620.0
var _redline_rpm: float = 2250.0
var _max_turbo_bar: float = 2.1
var _turbo_spool_rate: float = 1.45
var _off_boost_torque_floor: float = 0.52
var _throttle_rise_rate: float = 2.4
var _throttle_fall_rate: float = 4.2
var _engine_brake_nm: float = 420.0
var _torque_curve_rpms: PackedFloat32Array = PackedFloat32Array([600.0, 800.0, 1000.0, 1200.0, 1400.0, 1600.0, 1900.0, 2100.0, 2250.0])
var _torque_curve_nms: PackedFloat32Array = PackedFloat32Array([920.0, 1280.0, 1740.0, 1800.0, 1800.0, 1680.0, 1390.0, 1120.0, 760.0])

var _drivetrain_layout: String = "RWD"
var _gearbox_model: String = "BS-6MT 6-Cap"
var _gear_ratios: PackedFloat32Array = PackedFloat32Array([6.39, 3.97, 2.40, 1.48, 1.00, 0.73])
var _reverse_ratio: float = 6.13
var _final_drive: float = 3.909
var _drivetrain_efficiency: float = 0.89
var _max_speed_kmh: float = 110.0
var _auto_upshift_rpm: float = 1920.0
var _auto_downshift_rpm: float = 1080.0
var _shift_duration_sec: float = SHIFT_DURATION_SEC
var _driveline_inertia_kg_m2: float = 1.35
var _low_gear_torque_limits: PackedFloat32Array = PackedFloat32Array([0.60, 0.84, 0.96, 1.00, 1.00, 1.00])

var _curb_mass_kg: float = 12800.0
var _max_gvw_kg: float = 17200.0
var _front_weight_bias: float = 0.38
var _max_passengers: int = 45
var _passenger_mass_kg: float = GameConstants.PASSENGER_AVG_MASS_KG
var _max_luggage_kg: float = 900.0
var _fuel_capacity_l: float = 380.0
var _fuel_density_kg_l: float = GameConstants.DIESEL_DENSITY_KG_PER_L
var _base_cog_local: Vector3 = Vector3(0.0, 1.18, 0.35)
var _passenger_cog_local: Vector3 = Vector3(0.0, 1.92, 0.65)
var _luggage_cog_local: Vector3 = Vector3(0.0, 0.86, -0.24)
var _fuel_cog_local: Vector3 = Vector3(0.0, 0.62, -0.80)

var _suspension_system_name: String = "Bau Hoi Khi Nen ECAS 6 Bong (2 Truoc + 4 Sau)"
var _rest_length_m: float = 0.42
var _max_travel_m: float = 0.26
var _front_stiffness_n_m: float = 155000.0
var _rear_stiffness_n_m: float = 235000.0
var _polytropic_gamma: float = 1.32
var _front_air_height_m: float = 0.385
var _rear_air_height_m: float = 0.340
var _air_atm_ratio: float = 0.16
var _bump_damping: float = 16500.0
var _rebound_damping: float = 23500.0
var _bump_damping_ratio: float = 0.28
var _rebound_damping_ratio: float = 0.62
var _damper_blowoff_vel_mps: float = 0.28
var _damper_blowoff_slope: float = 0.38
var _front_arb_n_m: float = 108000.0
var _rear_arb_n_m: float = 88000.0
var _auto_level_rate: float = 0.40
var _kneel_offset_m: float = GameConstants.KNEEL_OFFSET_M

var _max_inner_deg: float = 45.0
var _ackermann_ratio: float = 1.0
var _steering_wheel_lock_deg: float = 540.0
var _speed_assist_min_scale: float = 0.145
var _caster_return_rate: float = 1.85

var _dry_peak_mu: float = 0.85
var _wet_peak_mu: float = 0.42
var _rear_dual_capacity_mult: float = 1.55
var _cornering_stiffness_front: float = 96000.0
var _cornering_stiffness_rear: float = 235000.0
var _rolling_resistance_crr: float = 0.0068
var _aero_cd: float = 0.58
var _frontal_area_m2: float = 8.4

var _air_max_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _air_low_bar: float = GameConstants.AIR_PRESSURE_LOW_BAR
var _air_spring_lock_bar: float = GameConstants.AIR_PRESSURE_SPRING_LOCK_BAR
var _max_service_torque_nm: float = 38000.0
var _front_brake_bias: float = 0.44
var _brake_valve_rise_rate: float = 6.5
var _brake_valve_fall_rate: float = 7.5
var _brake_pedal_exponent: float = 1.35
var _retarder_max_nm: float = 2800.0
var _retarder_levels: PackedFloat32Array = PackedFloat32Array([0.0, 0.35, 0.70, 1.0])
var _brake_ambient_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var _brake_fade_start_c: float = GameConstants.BRAKE_TEMP_FADE_START_C
var _brake_max_c: float = GameConstants.BRAKE_TEMP_MAX_C

# --- Preallocated Wheel Geometry & State Arrays (Zero Per-Frame Allocations) ---
var _wheel_names: PackedStringArray = PackedStringArray(["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"])
var _wheel_pivots: Array[Vector3] = [
	Vector3(-1.06, 0.51, -3.35),
	Vector3(1.06, 0.51, -3.35),
	Vector3(-1.00, 0.51, 2.85),
	Vector3(1.00, 0.51, 2.85),
]
var _wheel_steered: Array[bool] = [true, true, false, false]
var _wheel_driven: Array[bool] = [false, false, true, true]
var _wheel_dual: Array[bool] = [false, false, true, true]

var _w_grounded: Array[bool] = [false, false, false, false]
var _w_comp: PackedFloat32Array = PackedFloat32Array([0.13, 0.13, 0.13, 0.13])
var _w_prev_comp: PackedFloat32Array = PackedFloat32Array([0.13, 0.13, 0.13, 0.13])
var _w_comp_vel: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_normal_n: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_bellows_bar: PackedFloat32Array = PackedFloat32Array([5.0, 5.0, 5.2, 5.2])
var _w_steer_rad: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_spin_rad: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_lon_slip: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_lat_slip_deg: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_vis_offset_y: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_bump_sound_cd: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _w_contact_pt: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _w_contact_nrm: Array[Vector3] = [Vector3.UP, Vector3.UP, Vector3.UP, Vector3.UP]
var _w_abs_active: Array[bool] = [false, false, false, false]
var _w_tcs_active: Array[bool] = [false, false, false, false]

var _arc_ray_dz: PackedFloat32Array = PackedFloat32Array([0.0, -ARC_RAY_OFFSET_Z, ARC_RAY_OFFSET_Z])
var _arc_ray_lift: PackedFloat32Array = PackedFloat32Array([0.0, 0.0713, 0.0713])

var _wheel_states: Array = []
var _telemetry_snapshot: Dictionary = {}
var _ray_query: PhysicsRayQueryParameters3D = null
var _chassis_collider: CollisionShape3D = null

# --- Live Control Inputs & Driver Assists ---
var _input_throttle: float = 0.0
var _input_brake: float = 0.0
var _input_steer: float = 0.0
var _effective_throttle: float = 0.0
var _effective_brake: float = 0.0
var _smooth_steer: float = 0.0
var _inner_wheel_deg: float = 0.0
var _outer_wheel_deg: float = 0.0

var _abs_enabled: bool = true
var _tcs_enabled: bool = true
var _hill_assist_enabled: bool = true
var _esc_enabled: bool = true
var _abs_any_active: bool = false
var _tcs_any_active: bool = false
var _hill_assist_active: bool = false
var _esc_active: bool = false
var _esc_drive_scale: float = 1.0

# --- Dynamic Load & ECAS State ---
var _passenger_count: int = 28
var _luggage_kg: float = 420.0
var _fuel_liters: float = 323.0
var _total_mass_kg: float = 15311.0
var _current_cog_local: Vector3 = Vector3(0.0, 1.26, 0.35)
var _eq_corner_front_n: float = 30280.0
var _eq_corner_rear_n: float = 44820.0
var _ecas_front_trim_n: float = 0.0
var _ecas_rear_trim_n: float = 0.0
var _kneeling_enabled: bool = false
var _kneel_progress: float = 0.0

# --- Drivetrain, Engine, Air Brakes & Thermal State ---
var _gearbox_mode: int = GameConstants.GearboxMode.AUTO
var _auto_gear: int = GameConstants.AutoGear.NEUTRAL
var _current_gear: int = 1
var _manual_gear: int = 0  # -1=R, 0=N, 1..6=M1..M6
var _shift_timer: float = 0.0
var _auto_shift_cooldown: float = 0.0
var _shift_entry_boost_bar: float = 0.0

var _engine_rpm: float = 620.0
var _engine_load: float = 0.0
var _engine_torque_nm: float = 0.0
var _turbo_boost_bar: float = 0.0
var _fuel_rate_lph: float = 3.2

var _retarder_level: int = 0
var _retarder_torque_nm: float = 0.0
var _parking_brake: bool = true
var _spring_brake_locked: bool = false
var _air_pressure_bar: float = 9.2
var _prev_brake_input: float = 0.0
var _brake_air_charge: float = 0.0
var _brake_temp_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var _brake_fade_factor: float = 1.0
var _abs_pulse_phase: float = 0.0

# --- Road / Environment / Telemetry State ---
var _wetness: float = 0.0
var _effective_mu: float = 0.85
var _road_zone_id: String = "yard"
var _road_odometer_m: float = 0.0
var _speed_mps: float = 0.0
var _speed_kmh: float = 0.0
var _slope_percent: float = 0.0
var _grounded_wheels: int = 0
var _body_roll_deg: float = 0.0
var _body_pitch_deg: float = 0.0
var _prev_lin_vel: Vector3 = Vector3.ZERO
var _prev_vel_y: float = 0.0
var _vertical_accel_mps2: float = 0.0
var _g_lat: float = 0.0
var _g_lon: float = 0.0
var _integrity_ratio: float = 1.0
var _last_impact_time: float = -10.0
var _sim_time: float = 0.0

# --- PhysicsServer3D Atomic Pose Reset Latch (SCEN-v0.1.12-P0-01) ---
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
	_init_preallocated_structures()


func _ready() -> void:
	_ensure_chassis_collider()
	_ensure_physics_material()
	_init_ray_query()
	_recompute_arc_lifts()
	_recompute_mass_and_cog(false)
	_prime_ecas_trim()
	_refresh_wheel_state_dicts()
	_refresh_telemetry_dict()


func _exit_tree() -> void:
	_ray_query = null
	_chassis_collider = null
	_wheel_states.clear()
	_telemetry_snapshot.clear()


func _init_preallocated_structures() -> void:
	_wheel_states.clear()
	for i: int in range(WHEEL_COUNT):
		_wheel_states.append({
			"name": _wheel_names[i],
			"grounded": false,
			"compression_m": 0.11,
			"compression_ratio": 0.5,
			"compression_vel": 0.0,
			"normal_force_n": 0.0,
			"bellows_bar": 5.0,
			"steer_rad": 0.0,
			"steer_deg": 0.0,
			"spin_rad": 0.0,
			"longitudinal_slip": 0.0,
			"lateral_slip_deg": 0.0,
			"contact_point": Vector3.ZERO,
			"contact_normal": Vector3.UP,
			"abs_active": false,
			"tcs_active": false,
			"visual_offset_y": 0.0,
			"steered": _wheel_steered[i],
			"driven": _wheel_driven[i],
			"dual": _wheel_dual[i],
		})

	_telemetry_snapshot = {
		"speed_kmh": 0.0,
		"speed_mps": 0.0,
		"engine_rpm": _idle_rpm,
		"idle_rpm": _idle_rpm,
		"redline_rpm": _redline_rpm,
		"engine_load": 0.0,
		"engine_torque_nm": 0.0,
		"turbo_boost_bar": 0.0,
		"max_turbo_bar": _max_turbo_bar,
		"gearbox_mode": _gearbox_mode,
		"auto_gear": _auto_gear,
		"current_gear": _current_gear,
		"gear_label": "N",
		"is_shifting": false,
		"throttle": 0.0,
		"brake": 0.0,
		"steer": 0.0,
		"steer_angle_deg": 0.0,
		"inner_wheel_deg": 0.0,
		"outer_wheel_deg": 0.0,
		"retarder_level": 0,
		"retarder_torque_nm": 0.0,
		"parking_brake": true,
		"spring_brake_locked": false,
		"air_pressure_bar": _air_pressure_bar,
		"air_max_bar": _air_max_bar,
		"air_low_warning": false,
		"brake_temp_c": _brake_ambient_c,
		"brake_fade_factor": 1.0,
		"fuel_liters": _fuel_liters,
		"max_fuel_liters": _fuel_capacity_l,
		"fuel_ratio": 0.85,
		"fuel_rate_lph": 3.2,
		"passenger_count": _passenger_count,
		"luggage_kg": _luggage_kg,
		"total_mass_kg": _total_mass_kg,
		"curb_mass_kg": _curb_mass_kg,
		"max_gvw_kg": _max_gvw_kg,
		"cog_local": _current_cog_local,
		"kneeling_enabled": false,
		"kneel_progress": 0.0,
		"kneel_offset_m": 0.0,
		"abs_enabled": true,
		"abs_active": false,
		"tcs_enabled": true,
		"tcs_active": false,
		"hill_assist_enabled": true,
		"hill_assist_active": false,
		"esc_enabled": true,
		"esc_active": false,
		"wetness": 0.0,
		"effective_mu": _dry_peak_mu,
		"slope_percent": 0.0,
		"grounded_wheels": 0,
		"is_rolled_over": false,
		"body_roll_deg": 0.0,
		"body_pitch_deg": 0.0,
		"vertical_accel_mps2": 0.0,
		"g_lat": 0.0,
		"g_lon": 0.0,
		"integrity_ratio": 1.0,
		"wheels": _wheel_states,
	}


func _ensure_chassis_collider() -> void:
	_chassis_collider = get_node_or_null("ChassisCollider") as CollisionShape3D
	if _chassis_collider == null:
		_chassis_collider = CollisionShape3D.new()
		_chassis_collider.name = "ChassisCollider"
		add_child(_chassis_collider)
	var box := BoxShape3D.new()
	# 12.18m x 2.46m x 3.22m spanning Y = 0.34..3.56m (clears 0.30m skirt & 13cm beveled curbs)
	box.size = Vector3(maxf(_width_m - 0.04, 2.2), maxf(_height_m - 0.34, 2.8), _length_m)
	_chassis_collider.shape = box
	_chassis_collider.position = Vector3(0.0, 0.34 + box.size.y * 0.5, 0.05)


func _ensure_physics_material() -> void:
	if physics_material_override == null:
		var pm := PhysicsMaterial.new()
		pm.friction = 0.08
		pm.bounce = 0.0
		physics_material_override = pm


func _init_ray_query() -> void:
	_ray_query = PhysicsRayQueryParameters3D.new()
	_ray_query.collision_mask = GameConstants.MASK_WHEEL_RAY
	_ray_query.collide_with_areas = false
	_ray_query.collide_with_bodies = true
	_ray_query.hit_back_faces = false
	_ray_query.exclude = [get_rid()]


func _recompute_arc_lifts() -> void:
	var r: float = maxf(_wheel_radius_m, 0.35)
	var dz: float = minf(ARC_RAY_OFFSET_Z, r * 0.65)
	var lift: float = r - sqrt(maxf(r * r - dz * dz, 0.0001))
	_arc_ray_dz[0] = 0.0
	_arc_ray_dz[1] = -dz
	_arc_ray_dz[2] = dz
	_arc_ray_lift[0] = 0.0
	_arc_ray_lift[1] = lift
	_arc_ray_lift[2] = lift


# ---------------------------------------------------------------------------
# Frozen Public Configuration & Control APIs (TECH_CONTRACTS.md Section 12.3)
# ---------------------------------------------------------------------------
func configure_from_bus_data(bus_data: Dictionary) -> void:
	if bus_data.is_empty():
		return

	_bus_id = str(bus_data.get("id", _bus_id))
	_bus_name = str(bus_data.get("name", _bus_name))
	_bus_class_vi = str(bus_data.get("class_vi", _bus_class_vi))

	var dims: Dictionary = _as_dict(bus_data.get("dimensions"))
	if not dims.is_empty():
		_length_m = float(dims.get("length", _length_m))
		_width_m = float(dims.get("width", _width_m))
		_height_m = float(dims.get("height", _height_m))
		_wheelbase_m = maxf(float(dims.get("wheelbase", _wheelbase_m)), 1.0)
		_front_track_m = float(dims.get("front_track", _front_track_m))
		_rear_track_m = float(dims.get("rear_track", _rear_track_m))
		_wheel_radius_m = maxf(float(dims.get("wheel_radius", _wheel_radius_m)), 0.30)
		_tire_spec = str(dims.get("tire_spec", _tire_spec))
		_turning_radius_m = float(dims.get("turning_radius_m", _turning_radius_m))

	var eng: Dictionary = _as_dict(bus_data.get("engine"))
	if not eng.is_empty():
		_engine_model = str(eng.get("model", _engine_model))
		_displacement_l = float(eng.get("displacement_l", _displacement_l))
		_max_power_hp = float(eng.get("max_power_hp", _max_power_hp))
		_max_power_kw = float(eng.get("max_power_kw", _max_power_kw))
		_max_power_rpm = float(eng.get("max_power_rpm", _max_power_rpm))
		_max_torque_nm = float(eng.get("max_torque_nm", _max_torque_nm))
		var peak_rng: Variant = eng.get("peak_torque_rpm_range", _peak_torque_rpm_range)
		if peak_rng is Array:
			_peak_torque_rpm_range = (peak_rng as Array).duplicate()
		_idle_rpm = float(eng.get("idle_rpm", _idle_rpm))
		_redline_rpm = float(eng.get("redline_rpm", _redline_rpm))
		_max_turbo_bar = float(eng.get("max_turbo_bar", _max_turbo_bar))
		_turbo_spool_rate = float(eng.get("turbo_spool_rate", _turbo_spool_rate))
		_off_boost_torque_floor = clampf(float(eng.get("off_boost_torque_floor", _off_boost_torque_floor)), 0.30, 0.90)
		_throttle_rise_rate = maxf(float(eng.get("throttle_rise_rate", _throttle_rise_rate)), 0.8)
		_throttle_fall_rate = maxf(float(eng.get("throttle_fall_rate", _throttle_fall_rate)), 1.0)
		_engine_brake_nm = float(eng.get("engine_brake_nm", _engine_brake_nm))
		var raw_curve: Variant = eng.get("torque_curve", null)
		if raw_curve is Array and (raw_curve as Array).size() >= 2:
			var c_arr: Array = raw_curve as Array
			var rpms := PackedFloat32Array()
			var nms := PackedFloat32Array()
			for pt: Variant in c_arr:
				if pt is Array and (pt as Array).size() >= 2:
					rpms.append(float((pt as Array)[0]))
					nms.append(float((pt as Array)[1]))
			if rpms.size() >= 2:
				_torque_curve_rpms = rpms
				_torque_curve_nms = nms

	var drv: Dictionary = _as_dict(bus_data.get("drivetrain"))
	if not drv.is_empty():
		_drivetrain_layout = str(drv.get("layout", _drivetrain_layout))
		_gearbox_model = str(drv.get("gearbox_model", _gearbox_model))
		var raw_gears: Variant = drv.get("gear_ratios", null)
		if raw_gears is Array and (raw_gears as Array).size() >= 1:
			var gr := PackedFloat32Array()
			for g_val: Variant in (raw_gears as Array):
				gr.append(maxf(float(g_val), 0.2))
			_gear_ratios = gr
		_reverse_ratio = maxf(float(drv.get("reverse_ratio", _reverse_ratio)), 0.5)
		_final_drive = maxf(float(drv.get("final_drive", _final_drive)), 0.5)
		_drivetrain_efficiency = clampf(float(drv.get("efficiency", _drivetrain_efficiency)), 0.5, 0.99)
		_max_speed_kmh = maxf(float(drv.get("max_speed_kmh", _max_speed_kmh)), 40.0)
		_auto_upshift_rpm = float(drv.get("auto_upshift_rpm", _auto_upshift_rpm))
		_auto_downshift_rpm = float(drv.get("auto_downshift_rpm", _auto_downshift_rpm))
		_shift_duration_sec = clampf(float(drv.get("shift_duration_sec", _shift_duration_sec)), 0.15, 1.2)
		_driveline_inertia_kg_m2 = clampf(float(drv.get("driveline_inertia_kg_m2", _driveline_inertia_kg_m2)), 0.0, 5.0)
		var raw_lim: Variant = drv.get("low_gear_torque_limits", null)
		if raw_lim is Array and (raw_lim as Array).size() >= 1:
			var lims := PackedFloat32Array()
			for lv: Variant in (raw_lim as Array):
				lims.append(clampf(float(lv), 0.35, 1.0))
			_low_gear_torque_limits = lims

	var ml: Dictionary = _as_dict(bus_data.get("mass_and_load"))
	if not ml.is_empty():
		_curb_mass_kg = maxf(float(ml.get("curb_mass_kg", _curb_mass_kg)), 4000.0)
		_max_gvw_kg = maxf(float(ml.get("max_gvw_kg", _max_gvw_kg)), _curb_mass_kg)
		_front_weight_bias = clampf(float(ml.get("front_weight_bias", _front_weight_bias)), 0.25, 0.55)
		_max_passengers = maxi(int(ml.get("max_passengers", _max_passengers)), 1)
		_passenger_mass_kg = maxf(float(ml.get("passenger_mass_kg", _passenger_mass_kg)), 30.0)
		_max_luggage_kg = maxf(float(ml.get("max_luggage_kg", _max_luggage_kg)), 0.0)
		_fuel_capacity_l = maxf(float(ml.get("fuel_capacity_l", _fuel_capacity_l)), 50.0)
		_fuel_density_kg_l = maxf(float(ml.get("fuel_density_kg_l", _fuel_density_kg_l)), 0.5)
		_base_cog_local = _as_vec3(ml.get("base_cog_local"), _base_cog_local)
		_passenger_cog_local = _as_vec3(ml.get("passenger_cog_local"), _passenger_cog_local)
		_luggage_cog_local = _as_vec3(ml.get("luggage_cog_local"), _luggage_cog_local)
		_fuel_cog_local = _as_vec3(ml.get("fuel_cog_local"), _fuel_cog_local)

	var sus: Dictionary = _as_dict(bus_data.get("suspension"))
	if not sus.is_empty():
		_suspension_system_name = str(sus.get("system_name", _suspension_system_name))
		_rest_length_m = maxf(float(sus.get("rest_length_m", _rest_length_m)), 0.20)
		_max_travel_m = maxf(float(sus.get("max_travel_m", _max_travel_m)), 0.12)
		_front_stiffness_n_m = maxf(float(sus.get("front_stiffness_n_m", _front_stiffness_n_m)), 30000.0)
		_rear_stiffness_n_m = maxf(float(sus.get("rear_stiffness_n_m", _rear_stiffness_n_m)), 40000.0)
		_polytropic_gamma = clampf(float(sus.get("polytropic_gamma", _polytropic_gamma)), 1.0, 2.0)
		_front_air_height_m = clampf(float(sus.get("front_air_height_m", _front_air_height_m)), 0.15, 0.65)
		_rear_air_height_m = clampf(float(sus.get("rear_air_height_m", _rear_air_height_m)), 0.15, 0.65)
		_air_atm_ratio = clampf(float(sus.get("air_atm_ratio", _air_atm_ratio)), 0.05, 0.45)
		_bump_damping = maxf(float(sus.get("bump_damping", _bump_damping)), 2000.0)
		_rebound_damping = maxf(float(sus.get("rebound_damping", _rebound_damping)), 2000.0)
		_bump_damping_ratio = clampf(float(sus.get("bump_damping_ratio", _bump_damping_ratio)), 0.12, 1.2)
		_rebound_damping_ratio = clampf(float(sus.get("rebound_damping_ratio", _rebound_damping_ratio)), 0.20, 1.5)
		_damper_blowoff_vel_mps = clampf(float(sus.get("damper_blowoff_vel_mps", _damper_blowoff_vel_mps)), 0.10, 1.5)
		_damper_blowoff_slope = clampf(float(sus.get("damper_blowoff_slope", _damper_blowoff_slope)), 0.15, 1.0)
		_front_arb_n_m = maxf(float(sus.get("front_arb_n_m", _front_arb_n_m)), 0.0)
		_rear_arb_n_m = maxf(float(sus.get("rear_arb_n_m", _rear_arb_n_m)), 0.0)
		_auto_level_rate = clampf(float(sus.get("auto_level_rate", _auto_level_rate)), 0.0, 4.0)
		_kneel_offset_m = clampf(float(sus.get("kneel_offset_m", _kneel_offset_m)), 0.02, 0.12)

	var st: Dictionary = _as_dict(bus_data.get("steering"))
	if not st.is_empty():
		_max_inner_deg = clampf(float(st.get("max_inner_deg", _max_inner_deg)), 20.0, 55.0)
		_ackermann_ratio = clampf(float(st.get("ackermann_ratio", _ackermann_ratio)), 0.0, 1.2)
		_steering_wheel_lock_deg = clampf(float(st.get("steering_wheel_lock_deg", _steering_wheel_lock_deg)), 270.0, 900.0)
		_speed_assist_min_scale = clampf(float(st.get("speed_assist_min_scale", _speed_assist_min_scale)), 0.10, 1.0)
		_caster_return_rate = clampf(float(st.get("caster_return_rate", _caster_return_rate)), 0.5, 10.0)

	var tr: Dictionary = _as_dict(bus_data.get("tires"))
	if not tr.is_empty():
		_dry_peak_mu = clampf(float(tr.get("dry_peak_mu", _dry_peak_mu)), 0.4, 1.4)
		_wet_peak_mu = clampf(float(tr.get("wet_peak_mu", _wet_peak_mu)), 0.25, 1.2)
		_rear_dual_capacity_mult = clampf(float(tr.get("rear_dual_capacity_mult", _rear_dual_capacity_mult)), 1.0, 2.0)
		_cornering_stiffness_front = maxf(float(tr.get("cornering_stiffness_front", _cornering_stiffness_front)), 25000.0)
		_cornering_stiffness_rear = maxf(float(tr.get("cornering_stiffness_rear", _cornering_stiffness_rear)), 30000.0)
		_rolling_resistance_crr = clampf(float(tr.get("rolling_resistance_crr", _rolling_resistance_crr)), 0.002, 0.03)
		_aero_cd = clampf(float(tr.get("aero_cd", _aero_cd)), 0.25, 1.2)
		_frontal_area_m2 = clampf(float(tr.get("frontal_area_m2", _frontal_area_m2)), 3.0, 14.0)

	var brk: Dictionary = _as_dict(bus_data.get("braking"))
	if not brk.is_empty():
		_air_max_bar = maxf(float(brk.get("air_max_bar", _air_max_bar)), 6.0)
		_air_low_bar = clampf(float(brk.get("air_low_bar", _air_low_bar)), 2.5, _air_max_bar - 1.0)
		_air_spring_lock_bar = clampf(float(brk.get("air_spring_lock_bar", _air_spring_lock_bar)), 1.5, _air_low_bar)
		_max_service_torque_nm = maxf(float(brk.get("max_service_torque_nm", _max_service_torque_nm)), 10000.0)
		_front_brake_bias = clampf(float(brk.get("front_brake_bias", _front_brake_bias)), 0.25, 0.65)
		_brake_valve_rise_rate = clampf(float(brk.get("brake_valve_rise_rate", _brake_valve_rise_rate)), 2.0, 20.0)
		_brake_valve_fall_rate = clampf(float(brk.get("brake_valve_fall_rate", _brake_valve_fall_rate)), 2.0, 20.0)
		_brake_pedal_exponent = clampf(float(brk.get("brake_pedal_exponent", _brake_pedal_exponent)), 1.0, 2.0)
		_retarder_max_nm = maxf(float(brk.get("retarder_max_nm", _retarder_max_nm)), 500.0)
		var raw_rl: Variant = brk.get("retarder_levels", null)
		if raw_rl is Array and (raw_rl as Array).size() >= 2:
			var rlv := PackedFloat32Array()
			for v: Variant in (raw_rl as Array):
				rlv.append(clampf(float(v), 0.0, 1.0))
			_retarder_levels = rlv
		_brake_ambient_c = float(brk.get("brake_ambient_c", _brake_ambient_c))
		_brake_fade_start_c = float(brk.get("brake_fade_start_c", _brake_fade_start_c))
		_brake_max_c = float(brk.get("brake_max_c", _brake_max_c))

	var raw_wheels: Variant = bus_data.get("wheels", null)
	if raw_wheels is Array and (raw_wheels as Array).size() == WHEEL_COUNT:
		var w_arr: Array = raw_wheels as Array
		for i: int in range(WHEEL_COUNT):
			if w_arr[i] is Dictionary:
				var wd: Dictionary = w_arr[i] as Dictionary
				_wheel_names[i] = str(wd.get("name", _wheel_names[i]))
				_wheel_pivots[i] = _as_vec3(wd.get("pivot"), _wheel_pivots[i])
				_wheel_steered[i] = bool(wd.get("steered", _wheel_steered[i]))
				_wheel_driven[i] = bool(wd.get("driven", _wheel_driven[i]))
				_wheel_dual[i] = bool(wd.get("dual", _wheel_dual[i]))
				if i < _wheel_states.size():
					var ws: Dictionary = _wheel_states[i] as Dictionary
					ws["name"] = _wheel_names[i]
					ws["steered"] = _wheel_steered[i]
					ws["driven"] = _wheel_driven[i]
					ws["dual"] = _wheel_dual[i]

	_engine_rpm = _idle_rpm
	_brake_temp_c = _brake_ambient_c
	_brake_fade_factor = 1.0
	_air_pressure_bar = minf(9.2, _air_max_bar)
	_effective_mu = lerpf(_dry_peak_mu, _wet_peak_mu, _wetness)
	_ensure_chassis_collider()
	_recompute_arc_lifts()
	_recompute_mass_and_cog(true)
	_prime_ecas_trim()
	_drivetrain_dirty = true
	_refresh_telemetry_dict()


func set_control_inputs(throttle: float, brake: float, steer: float) -> void:
	_input_throttle = clampf(throttle, 0.0, 1.0)
	_input_brake = clampf(brake, 0.0, 1.0)
	_input_steer = clampf(steer, -1.0, 1.0)


func set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float) -> void:
	_passenger_count = clampi(passengers, 0, _max_passengers)
	_luggage_kg = clampf(luggage_kg, 0.0, _max_luggage_kg)
	_fuel_liters = clampf(fuel_ratio, 0.02, 1.0) * _fuel_capacity_l
	_recompute_mass_and_cog(true)
	_prime_ecas_trim()
	_refresh_telemetry_dict()


func set_driver_assists(abs_on: bool, tcs_on: bool, hill_assist_on: bool, esc_on: bool = true) -> void:
	_abs_enabled = abs_on
	_tcs_enabled = tcs_on
	_hill_assist_enabled = hill_assist_on
	_esc_enabled = esc_on
	if not _esc_enabled:
		_esc_active = false
		_esc_drive_scale = 1.0


func set_kneeling(enabled: bool) -> void:
	if enabled and _speed_kmh >= 5.0:
		return
	if _kneeling_enabled == enabled:
		return
	_kneeling_enabled = enabled
	if enabled:
		consume_air(0.18)


func set_gearbox_mode(mode: int) -> void:
	var clamped: int = clampi(mode, GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	if _gearbox_mode == clamped:
		return
	_gearbox_mode = clamped
	if _gearbox_mode == GameConstants.GearboxMode.MANUAL:
		match _auto_gear:
			GameConstants.AutoGear.REVERSE:
				_manual_gear = -1
			GameConstants.AutoGear.DRIVE:
				_manual_gear = clampi(_current_gear, 1, _gear_ratios.size())
			_:
				_manual_gear = 0
	else:
		if _manual_gear < 0:
			_auto_gear = GameConstants.AutoGear.REVERSE
		elif _manual_gear > 0:
			_auto_gear = GameConstants.AutoGear.DRIVE
			_current_gear = clampi(_manual_gear, 1, _gear_ratios.size())
		else:
			_auto_gear = GameConstants.AutoGear.NEUTRAL
	_drivetrain_dirty = true
	_emit_drivetrain_signal()


func set_auto_gear(gear: int) -> void:
	var clamped: int = clampi(gear, GameConstants.AutoGear.PARK, GameConstants.AutoGear.DRIVE)
	if _auto_gear == clamped and _gearbox_mode == GameConstants.GearboxMode.AUTO:
		return
	# Prevent shifting directly into Reverse or Park at highway speed
	if (clamped == GameConstants.AutoGear.PARK or clamped == GameConstants.AutoGear.REVERSE) and _speed_kmh > 8.0:
		return
	_auto_gear = clamped
	if _auto_gear == GameConstants.AutoGear.DRIVE:
		_current_gear = clampi(_current_gear, 1, _gear_ratios.size())
		if _speed_kmh < 5.0:
			_current_gear = 1
	elif _auto_gear == GameConstants.AutoGear.PARK:
		_parking_brake = true
	_drivetrain_dirty = true
	_emit_drivetrain_signal()


func shift_manual_gear(delta: int) -> void:
	if delta == 0:
		return
	var max_g: int = _gear_ratios.size()
	var target: int = clampi(_manual_gear + delta, -1, max_g)
	if target == -1 and _speed_kmh > 6.0:
		return
	if target == _manual_gear:
		return
	_manual_gear = target
	if _manual_gear > 0:
		_current_gear = _manual_gear
	_shift_entry_boost_bar = _turbo_boost_bar
	_shift_timer = _shift_duration_sec
	_drivetrain_dirty = true
	_emit_drivetrain_signal()


func set_retarder_level(level: int) -> void:
	var max_lvl: int = mini(GameConstants.RETARDER_MAX_LEVEL, maxi(_retarder_levels.size() - 1, 0))
	var clamped: int = clampi(level, 0, max_lvl)
	if _retarder_level == clamped:
		return
	_retarder_level = clamped
	_drivetrain_dirty = true
	_emit_drivetrain_signal()


func set_parking_brake(enabled: bool) -> void:
	if _parking_brake == enabled:
		return
	_parking_brake = enabled
	consume_air(0.25)
	if EventBus != null:
		EventBus.bus_air_brake_release.emit(true, 0.90 if not enabled else 0.65)
	_drivetrain_dirty = true
	_emit_drivetrain_signal()


func set_wetness(wetness: float) -> void:
	_wetness = clampf(wetness, 0.0, 1.0)
	_effective_mu = lerpf(_dry_peak_mu, _wet_peak_mu, _wetness)


func set_road_zone_id(zone_id: String) -> void:
	var clean: String = zone_id.strip_edges().to_lower()
	_road_zone_id = clean if not clean.is_empty() else "yard"


func get_road_zone_id() -> String:
	return _road_zone_id


func consume_air(bar_amount: float) -> void:
	if bar_amount <= 0.0:
		return
	_air_pressure_bar = clampf(_air_pressure_bar - bar_amount, 0.0, _air_max_bar)
	if _air_pressure_bar < _air_spring_lock_bar:
		_spring_brake_locked = true
		_drivetrain_dirty = true


func get_telemetry_snapshot() -> Dictionary:
	return _telemetry_snapshot


func get_wheel_states() -> Array:
	return _wheel_states


func get_specs_summary() -> Dictionary:
	return {
		"bus_id": _bus_id,
		"bus_name": _bus_name,
		"class_vi": _bus_class_vi,
		"length_m": _length_m,
		"width_m": _width_m,
		"height_m": _height_m,
		"wheelbase_m": _wheelbase_m,
		"turning_radius_m": _turning_radius_m,
		"tire_spec": _tire_spec,
		"engine_model": _engine_model,
		"displacement_l": _displacement_l,
		"max_power_hp": _max_power_hp,
		"max_power_kw": _max_power_kw,
		"max_power_rpm": _max_power_rpm,
		"max_torque_nm": _max_torque_nm,
		"peak_torque_rpm_range": _peak_torque_rpm_range.duplicate(),
		"gearbox_model": _gearbox_model,
		"drivetrain_layout": _drivetrain_layout,
		"gear_ratios": Array(_gear_ratios),
		"final_drive": _final_drive,
		"max_speed_kmh": _max_speed_kmh,
		"suspension_system": _suspension_system_name,
		"curb_mass_kg": _curb_mass_kg,
		"max_gvw_kg": _max_gvw_kg,
		"max_passengers": _max_passengers,
		"max_luggage_kg": _max_luggage_kg,
		"fuel_capacity_l": _fuel_capacity_l,
		"retarder_max_nm": _retarder_max_nm,
		"air_max_bar": _air_max_bar,
		"current_passengers": _passenger_count,
		"current_luggage_kg": _luggage_kg,
		"current_fuel_liters": _fuel_liters,
		"current_total_mass_kg": _total_mass_kg,
		"current_cog_local": _current_cog_local,
	}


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
	_pending_pose_reset = true
	_pending_pose_xf = target_xf
	_pending_pose_ticks = 2
	_prev_lin_vel = Vector3.ZERO
	_prev_vel_y = 0.0
	_vertical_accel_mps2 = 0.0
	_g_lat = 0.0
	_g_lon = 0.0
	_speed_mps = 0.0
	_speed_kmh = 0.0
	_effective_throttle = 0.0
	_effective_brake = 0.0
	_smooth_steer = 0.0
	_inner_wheel_deg = 0.0
	_outer_wheel_deg = 0.0
	_shift_timer = 0.0
	_auto_shift_cooldown = 0.0
	_shift_entry_boost_bar = 0.0
	_esc_active = false
	_esc_drive_scale = 1.0
	_road_odometer_m = 0.0
	var sag_nom: float = _max_travel_m * 0.5
	for i: int in range(WHEEL_COUNT):
		_w_comp[i] = sag_nom
		_w_prev_comp[i] = sag_nom
		_w_comp_vel[i] = 0.0
		_w_steer_rad[i] = 0.0
		_w_lon_slip[i] = 0.0
		_w_lat_slip_deg[i] = 0.0
		_w_vis_offset_y[i] = 0.0
		_w_bump_sound_cd[i] = 0.0
		_w_abs_active[i] = false
		_w_tcs_active[i] = false
	_prime_ecas_trim()
	_refresh_wheel_state_dicts()
	_refresh_telemetry_dict()


func rescue_upright(safe_xf: Transform3D) -> void:
	_input_throttle = 0.0
	_input_brake = 0.0
	_input_steer = 0.0
	_effective_throttle = 0.0
	_effective_brake = 0.0
	_smooth_steer = 0.0
	_spring_brake_locked = false
	_brake_temp_c = _brake_ambient_c
	_brake_fade_factor = 1.0
	_air_pressure_bar = maxf(_air_pressure_bar, 8.5)
	_engine_rpm = _idle_rpm
	_turbo_boost_bar = 0.0
	_kneeling_enabled = false
	_kneel_progress = 0.0
	for i: int in range(WHEEL_COUNT):
		_w_steer_rad[i] = 0.0
	teleport_pose(safe_xf)
	_drivetrain_dirty = true
	_emit_drivetrain_signal()


func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
	if _pending_pose_reset and _pending_pose_ticks > 0:
		state.transform = _pending_pose_xf
		state.linear_velocity = Vector3.ZERO
		state.angular_velocity = Vector3.ZERO
		_pending_pose_ticks -= 1
		if _pending_pose_ticks <= 0:
			_pending_pose_reset = false


func get_speed_kmh() -> float:
	return _speed_kmh


func get_engine_rpm() -> float:
	return _engine_rpm


func get_gear_label() -> String:
	if _gearbox_mode == GameConstants.GearboxMode.MANUAL:
		if _manual_gear < 0:
			return "R"
		if _manual_gear == 0:
			return "N"
		return "M%d" % _manual_gear
	match _auto_gear:
		GameConstants.AutoGear.PARK:
			return "P"
		GameConstants.AutoGear.REVERSE:
			return "R"
		GameConstants.AutoGear.NEUTRAL:
			return "N"
		_:
			return "D%d" % clampi(_current_gear, 1, _gear_ratios.size())


func is_rolled_over() -> bool:
	return global_basis.y.y < ROLLOVER_UP_Y_THRESHOLD


func get_parking_brake() -> bool:
	return _parking_brake or _spring_brake_locked


func get_retarder_level() -> int:
	return _retarder_level


func get_gearbox_mode() -> int:
	return _gearbox_mode


func get_auto_gear() -> int:
	return _auto_gear


func get_current_gear() -> int:
	return _manual_gear if _gearbox_mode == GameConstants.GearboxMode.MANUAL else _current_gear


func is_kneeling() -> bool:
	return _kneeling_enabled


func get_air_pressure_bar() -> float:
	return _air_pressure_bar


func get_fuel_ratio() -> float:
	return clampf(_fuel_liters / maxf(_fuel_capacity_l, 1.0), 0.0, 1.0)


# ---------------------------------------------------------------------------
# Dynamic Mass, Center of Gravity & ECAS Auto-Leveling Initialization
# ---------------------------------------------------------------------------
func _recompute_mass_and_cog(emit_signal_now: bool) -> void:
	var pax_mass: float = float(_passenger_count) * _passenger_mass_kg
	var lug_mass: float = _luggage_kg
	var fuel_mass: float = _fuel_liters * _fuel_density_kg_l
	var raw_total: float = _curb_mass_kg + pax_mass + lug_mass + fuel_mass
	_total_mass_kg = clampf(raw_total, _curb_mass_kg, _max_gvw_kg)

	var weighted_cog: Vector3 = (
		_base_cog_local * _curb_mass_kg
		+ _passenger_cog_local * pax_mass
		+ _luggage_cog_local * lug_mass
		+ _fuel_cog_local * fuel_mass
	) / maxf(raw_total, 1.0)

	_current_cog_local = weighted_cog
	mass = _total_mass_kg
	center_of_mass = _current_cog_local

	var f_z: float = _wheel_pivots[0].z
	var r_z: float = _wheel_pivots[2].z
	var wb: float = maxf(r_z - f_z, 1.0)
	var front_share: float = clampf((r_z - _current_cog_local.z) / wb, 0.25, 0.55)
	var rear_share: float = 1.0 - front_share
	var total_weight: float = _total_mass_kg * GRAVITY_MPS2
	_eq_corner_front_n = total_weight * front_share * 0.5
	_eq_corner_rear_n = total_weight * rear_share * 0.5

	if emit_signal_now and EventBus != null:
		EventBus.bus_load_changed.emit(_passenger_count, _luggage_kg, _fuel_liters, _total_mass_kg)


func _prime_ecas_trim() -> void:
	# True polytropic air-spring equilibrium F_air(sag_nom) == F_eq analytically across all loads;
	# reset slow ECAS trim cleanly to zero whenever static load or configuration changes.
	_ecas_front_trim_n = 0.0
	_ecas_rear_trim_n = 0.0


func _eval_polytropic_air_spring(f_eq: float, h_air: float, compression: float) -> float:
	var sag_nom: float = _max_travel_m * 0.5
	var c: float = clampf(compression, 0.0, _max_travel_m)
	var f_atm: float = _air_atm_ratio * f_eq
	var h_eff: float = maxf(h_air - (c - sag_nom), 0.06)
	var force: float = (f_eq + f_atm) * pow(h_air / h_eff, _polytropic_gamma) - f_atm
	# Smooth progressive rubber jounce bump-stop above 84% travel
	var bump_thresh: float = 0.84 * _max_travel_m
	if c > bump_thresh:
		var over: float = c - bump_thresh
		var span: float = maxf(_max_travel_m - bump_thresh, 0.01)
		var u: float = over / span
		var k_eff: float = _polytropic_gamma * (f_eq + f_atm) / maxf(h_air, 0.10)
		force += k_eff * span * 2.2 * u * u
	# Smooth hydraulic rebound top-out taper near full droop (zero force pop at liftoff)
	var droop_zone: float = 0.17 * _max_travel_m
	if c < droop_zone:
		var dt_norm: float = clampf(c / maxf(droop_zone, 0.005), 0.0, 1.0)
		force *= dt_norm * dt_norm * (3.0 - 2.0 * dt_norm)
	return maxf(force, 0.0)


func _sample_road_micro_profile(s_m: float, is_right: bool) -> float:
	var dh: float = 0.0
	match _road_zone_id:
		"highway":
			var ph: float = 0.55 if is_right else 0.0
			dh += 0.009 * sin(TAU * s_m / 22.0 + ph)
			dh += 0.0045 * sin(TAU * s_m / 11.5 + ph + 1.1)
			var joint_dist: float = absf(fposmod(s_m + 19.0, 38.0) - 19.0)
			if joint_dist < 0.32:
				var u: float = joint_dist / 0.32
				dh -= 0.008 * 0.5 * (1.0 + cos(PI * u))
		"mountain":
			var ph_m: float = 0.45 if is_right else 0.0
			dh += 0.007 * sin(TAU * s_m / 14.0 + ph_m)
			dh += 0.003 * sin(TAU * s_m / 4.5 + ph_m * 2.0)
		"yard":
			var slab_dist: float = absf(fposmod(s_m + 4.25, 8.5) - 4.25)
			if slab_dist < 0.28:
				var u_y: float = slab_dist / 0.28
				dh -= 0.005 * 0.5 * (1.0 + cos(PI * u_y))
		"bumps":
			var ph_b: float = 0.55 if is_right else 0.0
			dh += 0.35 * (0.009 * sin(TAU * s_m / 22.0 + ph_b) + 0.0045 * sin(TAU * s_m / 11.5 + ph_b + 1.1))
		_:
			var ph_d: float = 0.55 if is_right else 0.0
			dh += 0.005 * sin(TAU * s_m / 20.0 + ph_d)
	return dh


# ---------------------------------------------------------------------------
# Main Fixed-Timestep Vehicle Physics Loop (Zero Allocations)
# ---------------------------------------------------------------------------
func _physics_process(delta: float) -> void:
	if delta <= 0.0:
		return
	var dt: float = minf(delta, 0.0333)
	_sim_time += dt

	# Skip applying wheel/tire impulses during atomic pose reset ticks so _integrate_forces locks cleanly
	if _pending_pose_reset and _pending_pose_ticks > 0:
		_prev_lin_vel = Vector3.ZERO
		_prev_vel_y = 0.0
		_speed_mps = 0.0
		_speed_kmh = 0.0
		_g_lat = 0.0
		_g_lon = 0.0
		_refresh_telemetry_dict()
		return

	var space_state: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state if get_world_3d() != null else null
	if space_state == null:
		return
	if _ray_query == null:
		_init_ray_query()

	var bus_xf: Transform3D = global_transform
	var bus_basis: Basis = bus_xf.basis
	var bus_pos: Vector3 = bus_xf.origin
	var bus_fwd: Vector3 = -bus_basis.z
	var bus_right: Vector3 = bus_basis.x
	var bus_up: Vector3 = bus_basis.y

	var forward_mps: float = linear_velocity.dot(bus_fwd)
	# Planar horizontal speed prevents vertical suspension settling on spawn/teleport from tripping door speed-lock
	_speed_mps = Vector2(linear_velocity.x, linear_velocity.z).length()
	_speed_kmh = _speed_mps * 3.6
	_road_odometer_m += forward_mps * dt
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

	# Kneeling auto-cancel above 10 km/h
	if _kneeling_enabled and _speed_kmh > 10.0:
		_kneeling_enabled = false
	var kneel_target: float = 1.0 if _kneeling_enabled else 0.0
	_kneel_progress = move_toward(_kneel_progress, kneel_target, dt * 0.85)

	# 1. Update Weighted Speed-Sensitive Front Ackermann Steering
	_update_steering(dt)

	# 2. Update 4 Independent Multi-Ray Wheel Contacts, Micro-Profile & ECAS 6-Bellows Air Suspension
	_update_wheel_rays_and_suspension(space_state, bus_xf, bus_pos, bus_up, dt)

	# 3. Update Engine, Turbo, Gearbox, Air Compressor & Pneumatic Brakes
	var active_gear_ratio: float = _update_drivetrain_and_engine(forward_mps, dt)
	_update_air_system_and_brakes(dt)

	# 4. Update Long-Wheelbase Yaw Damping & Electronic Stability Control (ESC)
	_update_esc_and_stability(bus_up, bus_fwd, bus_right, forward_mps)

	# 5. Compute & Apply Longitudinal + Lateral Brush/Pacejka Tire Forces (Friction Circle)
	_apply_tire_forces(bus_pos, bus_basis, bus_up, bus_fwd, bus_right, forward_mps, active_gear_ratio, dt)

	# 5. Aerodynamic Drag & Subtle Stability Safeguard
	if _speed_mps > 0.2:
		var aero_drag: float = 0.5 * AIR_DENSITY_KG_M3 * _aero_cd * _frontal_area_m2 * _speed_mps * _speed_mps
		apply_central_force(-linear_velocity.normalized() * aero_drag)

	# Clamp extreme solver spikes to prevent NaN or explosion
	if angular_velocity.length_squared() > 20.25:
		angular_velocity = angular_velocity.normalized() * 4.5
	if linear_velocity.length_squared() > 2025.0:
		linear_velocity = linear_velocity.normalized() * 45.0

	# Check chassis hard collision for BusDamage signal
	if get_contact_count() > 0 and (_sim_time - _last_impact_time) > 0.45:
		var spd_impact: float = _speed_mps
		if spd_impact > 4.2:
			_last_impact_time = _sim_time
			var dmg: float = clampf((spd_impact - 4.0) * 0.012, 0.005, 0.14)
			_integrity_ratio = maxf(_integrity_ratio - dmg, 0.0)
			if EventBus != null:
				EventBus.bus_damage_changed.emit(_integrity_ratio, bus_pos)

	# 6. Refresh Preallocated Telemetry & Throttled Signal Broadcasts
	_refresh_wheel_state_dicts()
	_refresh_telemetry_dict()
	_emit_periodic_signals(dt)


func _update_steering(dt: float) -> void:
	# Speed-sensitive max inner lock: full 45.0 deg <= 12 km/h -> ~24.8 deg @ 32 km/h -> ~12.4 deg @ 60 -> ~8.5 deg @ 80 -> ~6.5 deg @ 100 km/h
	var speed_t: float = clampf((_speed_kmh - 12.0) / 88.0, 0.0, 1.0)
	var exp_end: float = 0.04735892  # exp(-3.05)
	var speed_curve: float = (exp(-3.05 * speed_t) - exp_end) / (1.0 - exp_end)
	var speed_scale: float = lerpf(_speed_assist_min_scale, 1.0, clampf(speed_curve, 0.0, 1.0))
	var target_steer: float = _input_steer

	if absf(target_steer) < 0.01:
		# Weighted hydraulic caster self-centering scaling smoothly with rolling speed
		var return_rate: float = _caster_return_rate * (0.38 + 0.72 * clampf(_speed_kmh / 45.0, 0.0, 1.15))
		_smooth_steer = move_toward(_smooth_steer, 0.0, return_rate * dt)
	else:
		# Weighted heavy-coach steering rack (~0.85-1.1s center-to-lock, ~1.8-2.1s lock-to-lock)
		var rack_rate: float = lerpf(1.22, 0.92, speed_t)
		if target_steer * _smooth_steer < 0.0:
			rack_rate *= 1.25  # Natural caster assistance when unwinding toward center
		_smooth_steer = move_toward(_smooth_steer, target_steer, rack_rate * dt)

	# Non-linear center precision shaping: gentle highway micro-corrections, full terminal lock
	var abs_s: float = absf(_smooth_steer)
	var shaped_mag: float = 0.48 * abs_s + 0.52 * abs_s * abs_s
	var inner_deg: float = shaped_mag * _max_inner_deg * speed_scale
	var inner_rad: float = deg_to_rad(inner_deg)
	var outer_rad: float = 0.0
	if inner_rad > 0.0005:
		var tan_in: float = tan(inner_rad)
		var r_center: float = (_wheelbase_m / maxf(tan_in, 0.0001)) + _front_track_m * 0.5
		var ack_outer: float = atan(_wheelbase_m / maxf(r_center + _front_track_m * 0.5, 0.5))
		outer_rad = lerpf(inner_rad, ack_outer, _ackermann_ratio)

	_inner_wheel_deg = inner_deg
	_outer_wheel_deg = rad_to_deg(outer_rad)

	# Godot +Y rotation: negative = front of wheel points RIGHT (+X), positive = points LEFT (-X)
	if _smooth_steer > 0.0005:
		# Turning RIGHT: FR is inner (sharper), FL is outer
		_w_steer_rad[0] = -outer_rad
		_w_steer_rad[1] = -inner_rad
	elif _smooth_steer < -0.0005:
		# Turning LEFT: FL is inner (sharper), FR is outer
		_w_steer_rad[0] = inner_rad
		_w_steer_rad[1] = outer_rad
	else:
		_w_steer_rad[0] = 0.0
		_w_steer_rad[1] = 0.0
	_w_steer_rad[2] = 0.0
	_w_steer_rad[3] = 0.0


func _update_wheel_rays_and_suspension(
	space_state: PhysicsDirectSpaceState3D,
	bus_xf: Transform3D,
	bus_pos: Vector3,
	bus_up: Vector3,
	dt: float
) -> void:
	var sag_nom: float = _max_travel_m * 0.5
	var droop_max: float = _max_travel_m - sag_nom
	var ray_start_offset_y: float = _rest_length_m
	var max_ray_len: float = _rest_length_m + _wheel_radius_m + droop_max
	var down_dir: Vector3 = -bus_up
	# High-speed deterministic road micro-profile fades smoothly in from 1.5..6.0 m/s (0.0 at rest)
	var micro_fade: float = clampf((_speed_mps - 1.5) / 4.5, 0.0, 1.0)

	_grounded_wheels = 0
	for i: int in range(WHEEL_COUNT):
		_w_prev_comp[i] = _w_comp[i]
		if _w_bump_sound_cd[i] > 0.0:
			_w_bump_sound_cd[i] = maxf(_w_bump_sound_cd[i] - dt, 0.0)
		var pivot: Vector3 = _wheel_pivots[i]

		# Kneeling lowers front & right side target ride height smoothly by up to kneel_offset_m
		var kneel_drop: float = 0.0
		if _kneel_progress > 0.001:
			if i == 1:
				kneel_drop = _kneel_offset_m * _kneel_progress  # FR (boarding door corner)
			elif i == 0 or i == 3:
				kneel_drop = _kneel_offset_m * 0.72 * _kneel_progress  # FL & RR
			else:
				kneel_drop = _kneel_offset_m * 0.28 * _kneel_progress  # RL

		var steer_a: float = _w_steer_rad[i]
		var sin_s: float = sin(steer_a)
		var cos_s: float = cos(steer_a)

		var best_hit: bool = false
		var best_comp: float = -1.0
		var best_pt: Vector3 = Vector3.ZERO
		var best_nrm: Vector3 = Vector3.UP

		for r_idx: int in range(3):
			var dz: float = _arc_ray_dz[r_idx]
			var arc_lift: float = _arc_ray_lift[r_idx]
			# Rotate fore/aft ray offset by front wheel steer angle
			var off_x: float = dz * sin_s
			var off_z: float = dz * cos_s
			var local_from := Vector3(pivot.x + off_x, pivot.y + ray_start_offset_y, pivot.z + off_z)
			var world_from: Vector3 = bus_xf * local_from
			var world_to: Vector3 = world_from + down_dir * max_ray_len
			_ray_query.from = world_from
			_ray_query.to = world_to
			var hit: Dictionary = space_state.intersect_ray(_ray_query)
			if not hit.is_empty():
				var hit_pos: Vector3 = hit["position"] as Vector3
				var hit_nrm: Vector3 = hit["normal"] as Vector3
				var dist: float = world_from.distance_to(hit_pos)
				var raw_comp: float = (max_ray_len - dist) - arc_lift - kneel_drop
				if raw_comp > best_comp:
					best_hit = true
					best_comp = raw_comp
					best_pt = hit_pos
					best_nrm = hit_nrm

		if best_hit and best_comp > 0.0:
			var micro_dh: float = 0.0
			if micro_fade > 0.001:
				var s_wheel: float = _road_odometer_m - pivot.z
				var is_right_wheel: bool = (i == 1 or i == 3)
				micro_dh = _sample_road_micro_profile(s_wheel, is_right_wheel) * micro_fade
			var clamped_comp: float = clampf(best_comp + micro_dh, 0.0, _max_travel_m)
			_w_grounded[i] = true
			_w_comp[i] = clamped_comp
			_w_comp_vel[i] = clampf((clamped_comp - _w_prev_comp[i]) / dt, -4.0, 4.0)
			_w_contact_pt[i] = best_pt
			_w_contact_nrm[i] = best_nrm
			_w_vis_offset_y[i] = clampf((clamped_comp + kneel_drop) - sag_nom, -MAX_VISUAL_DROOP_M, MAX_VISUAL_BUMP_M)
			_grounded_wheels += 1

			# Emit suspension bump audio/feedback on sharp compression impacts & highway expansion joints
			if _w_comp_vel[i] > 0.42 and _w_bump_sound_cd[i] <= 0.0 and EventBus != null:
				var bump_int: float = clampf((_w_comp_vel[i] - 0.38) / 2.2, 0.12, 1.0)
				_w_bump_sound_cd[i] = BUMP_SOUND_COOLDOWN_SEC
				EventBus.bus_suspension_bump.emit(i, bump_int)
		else:
			_w_grounded[i] = false
			_w_comp[i] = move_toward(_w_comp[i], 0.0, dt * 1.6)
			_w_comp_vel[i] = 0.0
			_w_normal_n[i] = 0.0
			_w_bellows_bar[i] = 0.8
			_w_vis_offset_y[i] = clampf(_w_comp[i] - sag_nom, -MAX_VISUAL_DROOP_M, MAX_VISUAL_BUMP_M)

	# Compute live tangent air-spring stiffness k_eff for load-invariant ECAS tuning & damping
	var k_eff_f: float = _polytropic_gamma * _eq_corner_front_n * (1.0 + _air_atm_ratio) / maxf(_front_air_height_m, 0.10)
	var k_eff_r: float = _polytropic_gamma * _eq_corner_rear_n * (1.0 + _air_atm_ratio) / maxf(_rear_air_height_m, 0.10)

	# ECAS Auto-Leveling slow trim integration when level and steady (zero drift during braking/launch)
	if _grounded_wheels == 4 and not _kneeling_enabled and absf(_body_roll_deg) < 3.5 and absf(_g_lon) < 0.08:
		var front_avg_excess: float = 0.5 * (_w_comp[0] + _w_comp[1]) - sag_nom
		var rear_avg_excess: float = 0.5 * (_w_comp[2] + _w_comp[3]) - sag_nom
		_ecas_front_trim_n = clampf(_ecas_front_trim_n + front_avg_excess * k_eff_f * _auto_level_rate * dt, -12000.0, 12000.0)
		_ecas_rear_trim_n = clampf(_ecas_rear_trim_n + rear_avg_excess * k_eff_r * _auto_level_rate * dt, -14000.0, 14000.0)

	# Compute Front & Rear Anti-Roll Bar Forces (Front stiffer than Rear for planted neutral-understeer balance)
	var arb_f: float = _front_arb_n_m * (_w_comp[0] - _w_comp[1])
	var arb_r: float = _rear_arb_n_m * (_w_comp[2] - _w_comp[3])

	for i: int in range(WHEEL_COUNT):
		if not _w_grounded[i]:
			continue
		var is_front: bool = (i < 2)
		var f_eq: float = _eq_corner_front_n if is_front else _eq_corner_rear_n
		var h_air: float = _front_air_height_m if is_front else _rear_air_height_m
		var k_eff: float = k_eff_f if is_front else k_eff_r
		var trim_n: float = _ecas_front_trim_n if is_front else _ecas_rear_trim_n
		var spring_n: float = _eval_polytropic_air_spring(f_eq, h_air, _w_comp[i]) + trim_n

		# Load-scaled asymmetric digressive hydraulic damping (soft bump 0.28, controlled rebound 0.62, blow-off knee 0.28 m/s)
		var m_corner: float = maxf(f_eq / GRAVITY_MPS2, 500.0)
		var c_crit: float = 2.0 * sqrt(k_eff * m_corner)
		var c_vel: float = _w_comp_vel[i]
		var zeta: float = _bump_damping_ratio if c_vel >= 0.0 else _rebound_damping_ratio
		var abs_v: float = absf(c_vel)
		var eff_v: float = abs_v if abs_v <= _damper_blowoff_vel_mps else (_damper_blowoff_vel_mps + (abs_v - _damper_blowoff_vel_mps) * _damper_blowoff_slope)
		var damp_n: float = signf(c_vel) * eff_v * (zeta * c_crit)

		var arb_n: float = 0.0
		if i == 0:
			arb_n = arb_f
		elif i == 1:
			arb_n = -arb_f
		elif i == 2:
			arb_n = arb_r
		else:
			arb_n = -arb_r

		var total_sus_n: float = maxf(spring_n + damp_n + arb_n, 0.0)
		# Project onto contact normal dot bus_up so angled ramps stay smooth
		var normal_align: float = clampf(_w_contact_nrm[i].dot(bus_up), 0.35, 1.0)
		_w_normal_n[i] = total_sus_n * normal_align

		# Bellows air pressure telemetry (2 front bellows ~0.055 m2 each; 4 rear bellows ~0.088 m2 per side)
		var bellows_area_k: float = 5500.0 if is_front else 8800.0
		_w_bellows_bar[i] = clampf(_w_normal_n[i] / bellows_area_k, 1.2, 9.5)

		var apply_offset: Vector3 = (bus_xf * _wheel_pivots[i]) - bus_pos
		apply_force(bus_up * _w_normal_n[i], apply_offset)


func _update_drivetrain_and_engine(forward_mps: float, dt: float) -> float:
	if _shift_timer > 0.0:
		_shift_timer = maxf(_shift_timer - dt, 0.0)
	if _auto_shift_cooldown > 0.0:
		_auto_shift_cooldown = maxf(_auto_shift_cooldown - dt, 0.0)

	var num_gears: int = _gear_ratios.size()
	var active_ratio: float = 0.0
	var gear_sign: float = 0.0

	# Smooth diesel fuel-rack throttle slew (no instant throttle snap)
	var raw_throttle: float = _input_throttle if _fuel_liters > 0.05 else 0.0
	var throt_slew: float = _throttle_rise_rate if raw_throttle > _effective_throttle else _throttle_fall_rate
	_effective_throttle = move_toward(_effective_throttle, raw_throttle, throt_slew * dt)

	if _gearbox_mode == GameConstants.GearboxMode.AUTO:
		if _auto_gear == GameConstants.AutoGear.DRIVE:
			gear_sign = 1.0
			_current_gear = clampi(_current_gear, 1, num_gears)
			active_ratio = _gear_ratios[_current_gear - 1]
			# Grade-aware automatic shifting with hysteresis
			if _shift_timer <= 0.0 and _auto_shift_cooldown <= 0.0:
				var grade_bonus: float = clampf(_slope_percent * 22.0, -80.0, 220.0)
				var up_rpm: float = _auto_upshift_rpm + grade_bonus
				var down_rpm: float = _auto_downshift_rpm + maxf(grade_bonus * 0.65, 0.0)
				if _current_gear < num_gears and _engine_rpm >= up_rpm and _effective_throttle > 0.12 and forward_mps > 2.0:
					_current_gear += 1
					_shift_entry_boost_bar = _turbo_boost_bar
					_shift_timer = _shift_duration_sec
					_auto_shift_cooldown = 0.72
					_drivetrain_dirty = true
				elif _current_gear > 1 and (_engine_rpm <= down_rpm or (forward_mps < 2.2 and _current_gear > 1)):
					_current_gear -= 1
					_shift_entry_boost_bar = _turbo_boost_bar
					_shift_timer = _shift_duration_sec * 0.8
					_auto_shift_cooldown = 0.55
					_drivetrain_dirty = true
			active_ratio = _gear_ratios[_current_gear - 1]
		elif _auto_gear == GameConstants.AutoGear.REVERSE:
			gear_sign = -1.0
			active_ratio = _reverse_ratio
	else:
		if _manual_gear > 0:
			gear_sign = 1.0
			_current_gear = clampi(_manual_gear, 1, num_gears)
			active_ratio = _gear_ratios[_current_gear - 1]
		elif _manual_gear < 0:
			gear_sign = -1.0
			active_ratio = _reverse_ratio

	# Compute wheel-coupled RPM when in gear
	var coupled_rpm: float = _idle_rpm
	if active_ratio > 0.0:
		var wheel_rps: float = absf(forward_mps) / maxf(TAU * _wheel_radius_m, 0.1)
		coupled_rpm = wheel_rps * 60.0 * active_ratio * _final_drive

	var clutch_engaged: bool = (active_ratio > 0.0) and (_shift_timer <= 0.0)
	var eff_throttle: float = _effective_throttle

	# Top speed governor at max_speed_kmh (110 km/h forward, 22 km/h reverse)
	var speed_limit_kmh: float = _max_speed_kmh if gear_sign >= 0.0 else 22.0
	var gov_scale: float = 1.0
	if _speed_kmh > speed_limit_kmh - 6.0 and gear_sign != 0.0:
		gov_scale = clampf((speed_limit_kmh - _speed_kmh) / 6.0, 0.0, 1.0)
	var governed_throttle: float = eff_throttle * gov_scale

	# Engine RPM dynamics (synchronized drop during commercial gear shifts, free-rev in N/P, wheel-coupled in gear)
	var target_rpm: float = _idle_rpm
	if _shift_timer > 0.0 and active_ratio > 0.0:
		target_rpm = clampf(maxf(coupled_rpm, _idle_rpm), _idle_rpm, _redline_rpm)
		_engine_rpm = move_toward(_engine_rpm, target_rpm, 1800.0 * dt)
	elif not clutch_engaged:
		target_rpm = _idle_rpm + governed_throttle * (_redline_rpm - _idle_rpm) * 0.86
		_engine_rpm = move_toward(_engine_rpm, target_rpm, (1450.0 if target_rpm > _engine_rpm else 1100.0) * dt)
	else:
		var stall_rpm: float = _idle_rpm + governed_throttle * 420.0
		target_rpm = clampf(maxf(coupled_rpm, stall_rpm), _idle_rpm, _redline_rpm)
		_engine_rpm = lerpf(_engine_rpm, target_rpm, clampf(dt * 14.0, 0.0, 1.0))

	# Turbo boost spooling (0..2.1 bar) with realistic VGT spool lag (full boost available by ~1170 RPM peak-torque band) & ~65% boost momentum retention across brief shifts
	var rpm_spool_factor: float = clampf((_engine_rpm - 650.0) / 520.0, 0.0, 1.0)
	if _shift_timer > 0.0 and active_ratio > 0.0:
		var shift_floor: float = _shift_entry_boost_bar * 0.65
		var shift_target: float = maxf(shift_floor, governed_throttle * _max_turbo_bar * 0.65 * rpm_spool_factor)
		_turbo_boost_bar = move_toward(_turbo_boost_bar, shift_target, _turbo_spool_rate * 0.85 * dt)
	else:
		var target_boost: float = governed_throttle * _max_turbo_bar * rpm_spool_factor if clutch_engaged else governed_throttle * _max_turbo_bar * 0.35 * rpm_spool_factor
		var spool_rate: float = _turbo_spool_rate if target_boost > _turbo_boost_bar else _turbo_spool_rate * 1.45
		_turbo_boost_bar = move_toward(_turbo_boost_bar, target_boost, spool_rate * dt)

	# Sample 9-point diesel torque curve + true off-boost floor + grade-adaptive low-gear ECU torque protection
	var base_curve_nm: float = _sample_torque_curve(_engine_rpm)
	var boost_norm: float = clampf(_turbo_boost_bar / maxf(_max_turbo_bar, 0.1), 0.0, 1.0)
	var turbo_mult: float = _off_boost_torque_floor + (1.0 - _off_boost_torque_floor) * boost_norm
	if _engine_rpm > _redline_rpm - 120.0:
		turbo_mult *= clampf((_redline_rpm - _engine_rpm) / 120.0, 0.0, 1.0)

	var ecu_limit: float = 1.0
	var uphill_slope: float = _slope_percent if gear_sign >= 0.0 else -_slope_percent
	var grade_t: float = clampf((uphill_slope - 1.5) / 6.5, 0.0, 1.0)
	if gear_sign > 0.0 and _low_gear_torque_limits.size() > 0:
		var g_idx: int = clampi(_current_gear - 1, 0, _low_gear_torque_limits.size() - 1)
		var flat_lim: float = _low_gear_torque_limits[g_idx]
		var hill_lim: float = minf(1.0, maxf(flat_lim, 0.92 + 0.08 * float(g_idx > 0)))
		ecu_limit = lerpf(flat_lim, hill_lim, grade_t)
	elif gear_sign < 0.0:
		ecu_limit = lerpf(0.62, 0.94, grade_t)

	if clutch_engaged and governed_throttle > 0.01:
		_engine_torque_nm = base_curve_nm * turbo_mult * ecu_limit * governed_throttle
		_engine_load = clampf(governed_throttle * (0.45 + 0.55 * boost_norm), 0.0, 1.0)
	elif clutch_engaged and absf(forward_mps) < 2.2 and _input_brake < 0.05 and not get_parking_brake() and _fuel_liters > 0.05:
		# Subtle diesel low-speed idle creep for smooth terminal docking
		_engine_torque_nm = base_curve_nm * 0.12
		_engine_load = 0.12
	else:
		_engine_torque_nm = 0.0
		_engine_load = 0.05 if _fuel_liters > 0.05 else 0.0

	# Realistic Diesel Fuel Burn (idle ~3.0 L/h up to ~68 L/h at full 276 kW output)
	var power_kw: float = maxf(_engine_torque_nm * (_engine_rpm * TAU / 60.0) * 0.001, 0.0)
	var burn_lph: float = 3.0 + power_kw * 0.235 if _fuel_liters > 0.0 else 0.0
	_fuel_rate_lph = lerpf(_fuel_rate_lph, burn_lph, clampf(dt * 4.0, 0.0, 1.0))
	_fuel_liters = maxf(_fuel_liters - (_fuel_rate_lph / 3600.0) * dt, 0.0)

	return active_ratio * gear_sign


func _sample_torque_curve(rpm: float) -> float:
	var n: int = _torque_curve_rpms.size()
	if n == 0:
		return _max_torque_nm
	if rpm <= _torque_curve_rpms[0]:
		return _torque_curve_nms[0]
	if rpm >= _torque_curve_rpms[n - 1]:
		return _torque_curve_nms[n - 1]
	for i: int in range(n - 1):
		var r0: float = _torque_curve_rpms[i]
		var r1: float = _torque_curve_rpms[i + 1]
		if rpm >= r0 and rpm <= r1:
			var t: float = (rpm - r0) / maxf(r1 - r0, 1.0)
			return lerpf(_torque_curve_nms[i], _torque_curve_nms[i + 1], t)
	return _torque_curve_nms[n - 1]


func _update_air_system_and_brakes(dt: float) -> void:
	# Pneumatic brake valve pressure build-up (~0.15s rise) & smooth release
	var brk_rate: float = _brake_valve_rise_rate if _input_brake > _effective_brake else _brake_valve_fall_rate
	_effective_brake = move_toward(_effective_brake, _input_brake, brk_rate * dt)

	# Compressor recharges reservoir proportional to engine RPM up to 10.0 bar
	if _fuel_liters > 0.01 and _air_pressure_bar < _air_max_bar:
		var rpm_norm: float = clampf((_engine_rpm - _idle_rpm) / maxf(_redline_rpm - _idle_rpm, 100.0), 0.0, 1.0)
		var charge_rate: float = 0.085 + 0.165 * rpm_norm
		_air_pressure_bar = minf(_air_pressure_bar + charge_rate * dt, _air_max_bar)

	# Service brake application consumes reservoir air; release emits pneumatic hiss
	var brake_delta: float = _input_brake - _prev_brake_input
	if brake_delta > 0.015:
		var air_use: float = brake_delta * 0.24
		_air_pressure_bar = maxf(_air_pressure_bar - air_use, 0.0)
		_brake_air_charge = minf(_brake_air_charge + brake_delta, 1.0)
	elif _input_brake > 0.15:
		_air_pressure_bar = maxf(_air_pressure_bar - 0.025 * _input_brake * dt, 0.0)
		_brake_air_charge = maxf(_brake_air_charge, _input_brake)

	if _prev_brake_input > 0.18 and _input_brake <= 0.05 and _brake_air_charge >= 0.20:
		if EventBus != null:
			EventBus.bus_air_brake_release.emit(false, clampf(_brake_air_charge, 0.25, 1.0))
		_brake_air_charge = 0.0
	_prev_brake_input = _input_brake

	# Spring-brake emergency lock below 3.5 bar; releases once compressor rebuilds > 4.8 bar
	if _air_pressure_bar < _air_spring_lock_bar:
		if not _spring_brake_locked:
			_spring_brake_locked = true
			_drivetrain_dirty = true
	elif _spring_brake_locked and _air_pressure_bar >= 4.8:
		_spring_brake_locked = false
		_drivetrain_dirty = true

	# Cooling airflow on brake drums/discs (independent of retarder!)
	var airflow_cool: float = (0.0045 + 0.00063 * _speed_mps) * (1.0 + 0.25 * _wetness)
	_brake_temp_c = maxf(_brake_temp_c - (_brake_temp_c - _brake_ambient_c) * airflow_cool * dt, _brake_ambient_c)

	# Thermal brake fade above 320 C down to 0.42 effectiveness at 650 C
	if _brake_temp_c <= _brake_fade_start_c:
		_brake_fade_factor = 1.0
	else:
		var fade_t: float = clampf((_brake_temp_c - _brake_fade_start_c) / maxf(_brake_max_c - _brake_fade_start_c, 1.0), 0.0, 1.0)
		_brake_fade_factor = lerpf(1.0, 0.42, fade_t)


func _update_esc_and_stability(
	bus_up: Vector3,
	bus_fwd: Vector3,
	bus_right: Vector3,
	forward_mps: float
) -> void:
	# Gentle long-wheelbase yaw stability damping when rolling grounded
	if _grounded_wheels >= 3 and _speed_mps > 3.5:
		var yaw_rate_all: float = angular_velocity.dot(bus_up)
		var spd_factor: float = clampf((_speed_mps - 3.5) / 16.0, 0.0, 1.35)
		var yaw_damp_nm: float = -yaw_rate_all * _total_mass_kg * spd_factor * 0.55
		apply_torque(bus_up * yaw_damp_nm)

	_esc_active = false
	_esc_drive_scale = 1.0
	if not _esc_enabled or _grounded_wheels < 3 or _speed_kmh < 18.0 or forward_mps < 4.5:
		return

	# Compare live yaw rate & sideslip beta against grip-capped Ackermann bicycle model target
	var mean_steer_rad: float = 0.5 * (_w_steer_rad[0] + _w_steer_rad[1])
	var k_us_rad_per_mps2: float = 0.0085
	var target_yaw_rate: float = (forward_mps * tan(mean_steer_rad)) / (_wheelbase_m + k_us_rad_per_mps2 * forward_mps * forward_mps)
	var max_grip_yaw_rate: float = (0.85 * _effective_mu * GRAVITY_MPS2) / maxf(forward_mps, 3.0)
	target_yaw_rate = clampf(target_yaw_rate, -max_grip_yaw_rate, max_grip_yaw_rate)

	var actual_yaw_rate: float = angular_velocity.dot(bus_up)
	var yaw_err: float = actual_yaw_rate - target_yaw_rate
	var v_lat_com: float = linear_velocity.dot(bus_right)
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
			_esc_active = true
			_esc_drive_scale = lerpf(1.0, 0.35, esc_intensity)
			var corr_sign: float = -signf(yaw_err) if excess_yaw > 0.01 else -signf(beta_rad)
			var grip_scale: float = clampf(_effective_mu / 0.85, 0.45, 1.0)
			var max_esc_torque_nm: float = _total_mass_kg * 3.8 * grip_scale
			apply_torque(bus_up * (corr_sign * esc_intensity * max_esc_torque_nm))
			var esc_brake_drag_n: float = esc_intensity * 0.16 * _effective_mu * _total_mass_kg * 0.25 * GRAVITY_MPS2
			apply_central_force(-bus_fwd * signf(forward_mps) * esc_brake_drag_n)


func _apply_tire_forces(
	bus_pos: Vector3,
	bus_basis: Basis,
	bus_up: Vector3,
	bus_fwd: Vector3,
	bus_right: Vector3,
	forward_mps: float,
	signed_gear_ratio: float,
	dt: float
) -> void:
	_abs_pulse_phase += dt * 42.0
	_abs_any_active = false
	_tcs_any_active = false
	_hill_assist_active = false

	# Air-pressure brake effectiveness scaling below 4.5 bar
	var air_brake_scale: float = 1.0
	if _air_pressure_bar < _air_low_bar:
		var air_t: float = clampf((_air_pressure_bar - _air_spring_lock_bar) / maxf(_air_low_bar - _air_spring_lock_bar, 0.2), 0.0, 1.0)
		air_brake_scale = lerpf(0.35, 1.0, air_t)

	# 3-Level Propshaft Retarder (Rear Axle ONLY, ZERO brake heat!)
	var ret_frac: float = _retarder_levels[_retarder_level] if _retarder_level < _retarder_levels.size() else 0.0
	var ret_speed_ramp: float = clampf((_speed_kmh - 4.0) / 14.0, 0.0, 1.0)
	_retarder_torque_nm = _retarder_max_nm * ret_frac * ret_speed_ramp
	var retarder_axle_force_n: float = (_retarder_torque_nm * _final_drive) / maxf(_wheel_radius_m, 0.3)

	# Engine braking on rear axle when off throttle in gear
	var eng_brake_force_n: float = 0.0
	if absf(signed_gear_ratio) > 0.0 and _input_throttle < 0.03 and _speed_mps > 1.5:
		var rpm_eb_frac: float = clampf((_engine_rpm - _idle_rpm) / maxf(_redline_rpm - _idle_rpm, 100.0), 0.15, 1.0)
		eng_brake_force_n = (_engine_brake_nm * rpm_eb_frac * absf(signed_gear_ratio) * _final_drive * 0.45) / maxf(_wheel_radius_m, 0.3)

	# Hill-Start Assist check: in Drive/Manual/Reverse on slope > 3% while nearly stopped with no throttle
	var in_drive_or_rev: bool = absf(signed_gear_ratio) > 0.0
	if _hill_assist_enabled and in_drive_or_rev and not get_parking_brake() and _input_throttle < 0.04 and _speed_kmh < 1.8 and absf(_slope_percent) >= HILL_ASSIST_SLOPE_PCT:
		_hill_assist_active = true

	var com_world: Vector3 = bus_pos + bus_basis * center_of_mass

	# Compute total rear drive force from RWD drivetrain + ESC reduction + rear lateral-slip moderation + reflected flywheel inertia
	var total_rear_drive_n: float = 0.0
	if absf(signed_gear_ratio) > 0.0 and not get_parking_brake() and _engine_torque_nm > 0.0:
		var gear_sign: float = 1.0 if signed_gear_ratio > 0.0 else -1.0
		total_rear_drive_n = gear_sign * (_engine_torque_nm * absf(signed_gear_ratio) * _final_drive * _drivetrain_efficiency) / maxf(_wheel_radius_m, 0.3)
		total_rear_drive_n *= _esc_drive_scale

		# Lateral-slip RWD torque moderation above 4.5 deg rear slip angle to prevent power-on tail whip
		if _speed_kmh > 15.0:
			var rear_axle_world: Vector3 = bus_pos + bus_basis * Vector3(0.0, _wheel_radius_m, _wheel_pivots[2].z)
			var rear_vel: Vector3 = linear_velocity + angular_velocity.cross(rear_axle_world - com_world)
			var rear_v_lon: float = rear_vel.dot(bus_fwd)
			var rear_v_lat: float = rear_vel.dot(bus_right)
			var rear_slip_deg: float = rad_to_deg(absf(atan2(rear_v_lat, maxf(absf(rear_v_lon), 2.0))))
			if rear_slip_deg > 4.5:
				var lat_slip_t: float = clampf((rear_slip_deg - 4.5) / 7.5, 0.0, 1.0)
				total_rear_drive_n *= lerpf(1.0, 0.35, lat_slip_t)

		# Reflected flywheel/driveline rotational inertia (reduces flat-ground low-gear surge without reducing steady-state hill climbing)
		if _driveline_inertia_kg_m2 > 0.001 and absf(total_rear_drive_n) > 1.0:
			var total_ratio_over_r: float = (absf(signed_gear_ratio) * _final_drive) / maxf(_wheel_radius_m, 0.3)
			var m_eq_drv: float = _driveline_inertia_kg_m2 * total_ratio_over_r * total_ratio_over_r
			var grade_resist_n: float = _total_mass_kg * GRAVITY_MPS2 * clampf(bus_fwd.y * gear_sign, -0.35, 0.35)
			var roll_aero_n: float = _rolling_resistance_crr * _total_mass_kg * GRAVITY_MPS2 + 0.5 * AIR_DENSITY_KG_M3 * _aero_cd * _frontal_area_m2 * _speed_mps * _speed_mps
			var steady_load_n: float = maxf(grade_resist_n + roll_aero_n, 0.0)
			var accel_excess_n: float = maxf(absf(total_rear_drive_n) - steady_load_n, 0.0)
			if accel_excess_n > 0.0:
				var inertia_drag_n: float = accel_excess_n * (m_eq_drv / (_total_mass_kg + m_eq_drv))
				total_rear_drive_n = gear_sign * maxf(absf(total_rear_drive_n) - inertia_drag_n, 0.0)

	# Rear open differential load/traction split (indices 2 = RL, 3 = RR)
	# Coulomb peak grip is strictly mu * Fz (dual tires split vertical load Fz across 2 tires)
	_w_tcs_active[0] = false
	_w_tcs_active[1] = false
	_w_tcs_active[2] = false
	_w_tcs_active[3] = false
	var cap_rl: float = _effective_mu * _w_normal_n[2]
	var cap_rr: float = _effective_mu * _w_normal_n[3]
	var drive_rl: float = 0.0
	var drive_rr: float = 0.0
	if absf(total_rear_drive_n) > 0.1:
		var half_drv: float = total_rear_drive_n * 0.5
		if _tcs_enabled:
			# ASR/TCS transfers torque to grounded wheel (up to 85% traction) & clamps spin
			var max_rl: float = cap_rl * 0.88
			var max_rr: float = cap_rr * 0.88
			var want_rl: float = half_drv
			var want_rr: float = half_drv
			if absf(want_rl) > max_rl:
				var excess_l: float = absf(want_rl) - max_rl
				want_rl = signf(want_rl) * max_rl
				want_rr = signf(want_rr) * minf(absf(want_rr) + excess_l * 0.72, max_rr)
				_w_tcs_active[2] = true
				_tcs_any_active = true
			if absf(want_rr) > max_rr:
				var excess_r: float = absf(want_rr) - max_rr
				want_rr = signf(want_rr) * max_rr
				want_rl = signf(want_rl) * minf(absf(want_rl) + excess_r * 0.72, max_rl)
				_w_tcs_active[3] = true
				_tcs_any_active = true
			drive_rl = want_rl
			drive_rr = want_rr
		else:
			# Open differential limited by 2x min wheel grip (lifted wheel spins!)
			var min_cap: float = minf(cap_rl, cap_rr)
			var clamped_half: float = signf(half_drv) * minf(absf(half_drv), min_cap * 1.08)
			drive_rl = clamped_half
			drive_rr = clamped_half

	var total_service_brake_n: float = 0.0
	var park_engaged: bool = get_parking_brake() or (_gearbox_mode == GameConstants.GearboxMode.AUTO and _auto_gear == GameConstants.AutoGear.PARK)
	var pedal_brake: float = pow(_effective_brake, _brake_pedal_exponent) if _effective_brake > 0.0001 else 0.0

	for i: int in range(WHEEL_COUNT):
		if not _w_grounded[i]:
			_w_abs_active[i] = false
			if i < 2:
				_w_tcs_active[i] = false
			_w_lon_slip[i] = 0.0
			_w_lat_slip_deg[i] = 0.0
			continue

		var is_front: bool = (i < 2)
		var fz: float = _w_normal_n[i]
		# Coulomb friction circle ceiling is strictly mu * Fz (dual rear tires share Fz)
		var max_grip_n: float = _effective_mu * fz

		# Wheel local basis projected cleanly onto road contact plane
		var steer_a: float = _w_steer_rad[i]
		var c_nrm: Vector3 = _w_contact_nrm[i]
		var local_fwd := Vector3(-sin(steer_a), 0.0, -cos(steer_a))
		var local_right := Vector3(cos(steer_a), 0.0, -sin(steer_a))
		var w_fwd: Vector3 = (bus_basis * local_fwd)
		w_fwd = (w_fwd - c_nrm * w_fwd.dot(c_nrm)).normalized()
		var w_right: Vector3 = (bus_basis * local_right)
		w_right = (w_right - c_nrm * w_right.dot(c_nrm)).normalized()

		# Point velocity at contact patch relative to true world center of mass
		var r_com: Vector3 = _w_contact_pt[i] - com_world
		var pt_vel: Vector3 = linear_velocity + angular_velocity.cross(r_com)
		var v_lon: float = pt_vel.dot(w_fwd)
		var v_lat: float = pt_vel.dot(w_right)

		# Update wheel spin angle (forward -Z motion rolls wheel top forward = NEGATIVE +X rotation)
		var spin_omega: float = v_lon / maxf(_wheel_radius_m, 0.3)
		if not _w_abs_active[i] and _input_brake > 0.85 and not _abs_enabled and absf(v_lon) > 1.0:
			spin_omega *= 0.25  # Locked wheel visual cue when ABS off
		_w_spin_rad[i] = wrapf(_w_spin_rad[i] - spin_omega * dt, -TAU * 100.0, TAU * 100.0)

		# --- Longitudinal Force Components ---
		var fx_drive: float = 0.0
		if i == 2:
			fx_drive = drive_rl
		elif i == 3:
			fx_drive = drive_rr

		# Rolling resistance opposing motion
		var fx_roll: float = 0.0
		if absf(v_lon) > 0.05:
			fx_roll = -signf(v_lon) * _rolling_resistance_crr * fz

		# Service brake force (pneumatic valve + progressive pedal curve + thermal fade + air pressure scaled)
		var bias: float = (_front_brake_bias * 0.5) if is_front else ((1.0 - _front_brake_bias) * 0.5)
		var req_service_n: float = (_max_service_torque_nm * SERVICE_BRAKE_DUAL_CIRCUIT_MULT * bias * pedal_brake * _brake_fade_factor * air_brake_scale) / maxf(_wheel_radius_m, 0.3)

		# Rear Retarder + Engine Brake (rear wheels only)
		var req_retarder_n: float = (retarder_axle_force_n + eng_brake_force_n) * 0.5 if not is_front else 0.0

		# Parking / Spring Brake (rear wheels only)
		var req_park_n: float = (PARKING_HOLD_TORQUE_NM * 0.5 / maxf(_wheel_radius_m, 0.3)) if (park_engaged and not is_front) else 0.0

		# Hill-Start Assist gentle hold against rollback
		var req_hill_n: float = (fz * 0.45) if _hill_assist_active else 0.0

		var total_resist_req: float = req_service_n + req_retarder_n + req_park_n + req_hill_n

		# ABS modulation when service braking approaches tire lockup limit
		_w_abs_active[i] = false
		if _abs_enabled and _effective_brake > 0.15 and absf(v_lon) > 2.2 and req_service_n > max_grip_n * 0.86:
			_w_abs_active[i] = true
			_abs_any_active = true
			var pulse: float = 0.84 + 0.12 * sin(_abs_pulse_phase + float(i) * 1.4)
			req_service_n = minf(req_service_n, max_grip_n * pulse)
			total_resist_req = req_service_n + req_retarder_n + req_park_n

		# Smooth viscous stop clamping at very low speed to prevent numerical sign oscillation
		var fx_brake: float = 0.0
		if absf(v_lon) > 0.02:
			var stop_cap: float = absf(v_lon) * (_total_mass_kg * 0.25) / dt
			fx_brake = -signf(v_lon) * minf(total_resist_req, stop_cap)
		elif park_engaged or _effective_brake > 0.05 or _hill_assist_active:
			# Static slope holding force cancelling gravity component along wheel forward axis
			var grav_along_fwd: float = (-GRAVITY_MPS2 * Vector3.UP).dot(w_fwd) * (_total_mass_kg * 0.25)
			var hold_cap: float = minf(total_resist_req, max_grip_n)
			fx_brake = clampf(-grav_along_fwd - v_lon * (_total_mass_kg * 2.2), -hold_cap, hold_cap)

		var fx: float = fx_drive + fx_roll + fx_brake

		# Track service brake thermal work (Retarder & Park do NOT heat service brakes!)
		if req_service_n > 1.0 and absf(v_lon) > 0.1:
			var actual_svc: float = minf(req_service_n, absf(fx_brake))
			total_service_brake_n += actual_svc

		# --- Lateral Brush / Pacejka-lite Cornering Force ---
		var v_denom: float = maxf(absf(v_lon), 1.35)
		var slip_angle_rad: float = atan2(v_lat, v_denom)
		_w_lat_slip_deg[i] = rad_to_deg(slip_angle_rad)

		var c_alpha: float = _cornering_stiffness_front if is_front else (_cornering_stiffness_rear * (1.0 + 0.12 * (_rear_dual_capacity_mult - 1.0)))
		# Scale cornering stiffness gently with normal load ratio for realistic weight transfer
		var nom_fz: float = _total_mass_kg * GRAVITY_MPS2 * (0.19 if is_front else 0.31)
		var load_ratio: float = clampf(fz / maxf(nom_fz, 1000.0), 0.15, 1.85)
		var fy_linear: float = -c_alpha * load_ratio * slip_angle_rad
		var fy: float = 0.0
		if max_grip_n > 1.0:
			# Smooth saturating tanh curve (Pacejka-lite) with slight low-speed lateral damping
			fy = max_grip_n * tanh(fy_linear / max_grip_n)
		if absf(v_lon) < 0.8:
			# Low-speed lateral static hold on cambered roads / parked slopes
			var lat_stop_cap: float = minf(max_grip_n, _total_mass_kg * 0.25 * (absf(v_lat) / dt + 2.5))
			var grav_lat: float = (-GRAVITY_MPS2 * Vector3.UP).dot(w_right) * (_total_mass_kg * 0.25)
			var static_fy: float = clampf(-grav_lat - v_lat * (_total_mass_kg * 2.8), -lat_stop_cap, lat_stop_cap)
			var blend: float = clampf(absf(v_lon) / 0.8, 0.0, 1.0)
			fy = lerpf(static_fy, fy, blend)

		# --- Combined Friction Circle Constraint: sqrt(Fx^2 + Fy^2) <= mu * Fz ---
		var f_mag: float = sqrt(fx * fx + fy * fy)
		if f_mag > max_grip_n and f_mag > 0.001:
			var scale_fc: float = max_grip_n / f_mag
			fx *= scale_fc
			fy *= scale_fc
			_w_lon_slip[i] = clampf((f_mag - max_grip_n) / maxf(max_grip_n, 1.0), 0.0, 1.0)
		else:
			_w_lon_slip[i] = 0.0

		# Apply tire forces with authentic ECAS roll-center & pitch dive/nod geometry
		var lat_offset: Vector3 = (_w_contact_pt[i] + bus_up * 0.18) - bus_pos
		var lon_offset: Vector3 = (_w_contact_pt[i] + bus_up * 0.14) - bus_pos
		apply_force(w_fwd * fx, lon_offset)
		apply_force(w_right * fy, lat_offset)

	# Accumulate brake thermal heating strictly from service brake power (kW)
	if total_service_brake_n > 10.0 and absf(forward_mps) > 0.2:
		var brake_power_kw: float = total_service_brake_n * absf(forward_mps) * 0.001
		_brake_temp_c = minf(_brake_temp_c + brake_power_kw * 0.036 * dt, _brake_max_c)

	# Zero-creep static slope brake lock when fully stopped with parking brake on
	if park_engaged and _grounded_wheels >= 2 and _speed_mps < 0.08:
		linear_velocity = linear_velocity.lerp(Vector3.ZERO, clampf(dt * 18.0, 0.0, 1.0))
		angular_velocity = angular_velocity.lerp(Vector3.ZERO, clampf(dt * 14.0, 0.0, 1.0))


func _refresh_wheel_state_dicts() -> void:
	for i: int in range(WHEEL_COUNT):
		var ws: Dictionary = _wheel_states[i] as Dictionary
		ws["grounded"] = _w_grounded[i]
		ws["compression_m"] = _w_comp[i]
		ws["compression_ratio"] = clampf(_w_comp[i] / maxf(_max_travel_m, 0.05), 0.0, 1.0)
		ws["compression_vel"] = _w_comp_vel[i]
		ws["normal_force_n"] = _w_normal_n[i]
		ws["bellows_bar"] = _w_bellows_bar[i]
		ws["steer_rad"] = _w_steer_rad[i]
		ws["steer_deg"] = rad_to_deg(_w_steer_rad[i])
		ws["spin_rad"] = _w_spin_rad[i]
		ws["longitudinal_slip"] = _w_lon_slip[i]
		ws["lateral_slip_deg"] = _w_lat_slip_deg[i]
		ws["contact_point"] = _w_contact_pt[i]
		ws["contact_normal"] = _w_contact_nrm[i]
		ws["abs_active"] = _w_abs_active[i]
		ws["tcs_active"] = _w_tcs_active[i]
		ws["visual_offset_y"] = _w_vis_offset_y[i]


func _refresh_telemetry_dict() -> void:
	var gear_lbl: String = get_gear_label()
	_telemetry_snapshot["speed_kmh"] = _speed_kmh
	_telemetry_snapshot["speed_mps"] = _speed_mps
	_telemetry_snapshot["engine_rpm"] = _engine_rpm
	_telemetry_snapshot["idle_rpm"] = _idle_rpm
	_telemetry_snapshot["redline_rpm"] = _redline_rpm
	_telemetry_snapshot["engine_load"] = _engine_load
	_telemetry_snapshot["engine_torque_nm"] = _engine_torque_nm
	_telemetry_snapshot["turbo_boost_bar"] = _turbo_boost_bar
	_telemetry_snapshot["max_turbo_bar"] = _max_turbo_bar
	_telemetry_snapshot["gearbox_mode"] = _gearbox_mode
	_telemetry_snapshot["auto_gear"] = _auto_gear
	_telemetry_snapshot["current_gear"] = get_current_gear()
	_telemetry_snapshot["gear_label"] = gear_lbl
	_telemetry_snapshot["is_shifting"] = _shift_timer > 0.0
	_telemetry_snapshot["throttle"] = _input_throttle
	_telemetry_snapshot["brake"] = _input_brake
	_telemetry_snapshot["steer"] = _smooth_steer
	_telemetry_snapshot["steer_angle_deg"] = _smooth_steer * _steering_wheel_lock_deg
	_telemetry_snapshot["inner_wheel_deg"] = _inner_wheel_deg
	_telemetry_snapshot["outer_wheel_deg"] = _outer_wheel_deg
	_telemetry_snapshot["retarder_level"] = _retarder_level
	_telemetry_snapshot["retarder_torque_nm"] = _retarder_torque_nm
	_telemetry_snapshot["parking_brake"] = get_parking_brake()
	_telemetry_snapshot["spring_brake_locked"] = _spring_brake_locked
	_telemetry_snapshot["air_pressure_bar"] = _air_pressure_bar
	_telemetry_snapshot["air_max_bar"] = _air_max_bar
	_telemetry_snapshot["air_low_warning"] = _air_pressure_bar < _air_low_bar
	_telemetry_snapshot["brake_temp_c"] = _brake_temp_c
	_telemetry_snapshot["brake_fade_factor"] = _brake_fade_factor
	_telemetry_snapshot["fuel_liters"] = _fuel_liters
	_telemetry_snapshot["max_fuel_liters"] = _fuel_capacity_l
	_telemetry_snapshot["fuel_ratio"] = get_fuel_ratio()
	_telemetry_snapshot["fuel_rate_lph"] = _fuel_rate_lph
	_telemetry_snapshot["passenger_count"] = _passenger_count
	_telemetry_snapshot["luggage_kg"] = _luggage_kg
	_telemetry_snapshot["total_mass_kg"] = _total_mass_kg
	_telemetry_snapshot["curb_mass_kg"] = _curb_mass_kg
	_telemetry_snapshot["max_gvw_kg"] = _max_gvw_kg
	_telemetry_snapshot["cog_local"] = _current_cog_local
	_telemetry_snapshot["kneeling_enabled"] = _kneeling_enabled
	_telemetry_snapshot["kneel_progress"] = _kneel_progress
	_telemetry_snapshot["kneel_offset_m"] = _kneel_offset_m * _kneel_progress
	_telemetry_snapshot["abs_enabled"] = _abs_enabled
	_telemetry_snapshot["abs_active"] = _abs_any_active
	_telemetry_snapshot["tcs_enabled"] = _tcs_enabled
	_telemetry_snapshot["tcs_active"] = _tcs_any_active
	_telemetry_snapshot["hill_assist_enabled"] = _hill_assist_enabled
	_telemetry_snapshot["hill_assist_active"] = _hill_assist_active
	_telemetry_snapshot["esc_enabled"] = _esc_enabled
	_telemetry_snapshot["esc_active"] = _esc_active
	_telemetry_snapshot["wetness"] = _wetness
	_telemetry_snapshot["effective_mu"] = _effective_mu
	_telemetry_snapshot["slope_percent"] = _slope_percent
	_telemetry_snapshot["grounded_wheels"] = _grounded_wheels
	_telemetry_snapshot["is_rolled_over"] = is_rolled_over()
	_telemetry_snapshot["body_roll_deg"] = _body_roll_deg
	_telemetry_snapshot["body_pitch_deg"] = _body_pitch_deg
	_telemetry_snapshot["vertical_accel_mps2"] = _vertical_accel_mps2
	_telemetry_snapshot["g_lat"] = _g_lat
	_telemetry_snapshot["g_lon"] = _g_lon
	_telemetry_snapshot["integrity_ratio"] = _integrity_ratio


func _emit_periodic_signals(dt: float) -> void:
	if EventBus == null:
		return
	_telemetry_emit_accum += dt
	if _telemetry_emit_accum >= TELEMETRY_EMIT_INTERVAL_SEC:
		_telemetry_emit_accum = 0.0
		EventBus.bus_speed_changed.emit(_speed_kmh, _engine_rpm, get_gear_label())
		EventBus.bus_telemetry_updated.emit(_telemetry_snapshot)
		if _drivetrain_dirty:
			_emit_drivetrain_signal()
			_drivetrain_dirty = false

	_fuel_emit_accum += dt
	if _fuel_emit_accum >= FUEL_EMIT_INTERVAL_SEC:
		_fuel_emit_accum = 0.0
		EventBus.bus_fuel_changed.emit(_fuel_liters, _fuel_capacity_l)
		_emit_drivetrain_signal()


func _emit_drivetrain_signal() -> void:
	if EventBus == null:
		return
	EventBus.bus_drivetrain_changed.emit(
		_gearbox_mode,
		_auto_gear,
		get_current_gear(),
		_retarder_level,
		get_parking_brake(),
		_air_pressure_bar
	)


func _as_dict(v: Variant) -> Dictionary:
	return v as Dictionary if v is Dictionary else {}


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
