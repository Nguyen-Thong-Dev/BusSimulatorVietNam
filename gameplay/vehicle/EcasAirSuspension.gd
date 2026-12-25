extends RefCounted

# Dynamic Mass/CoG/Inertia (12.8t-17.2t), 4-Corner 3-Ray Suspension Probe,
# Polytropic ECAS 6-Bellows Air-Spring (1.00-1.21 Hz), Load-Scaled Asymmetric
# Digressive Damping + Blow-Off Knee, Front/Rear ARBs, Auto-Leveling Trim & Kneeling (-6 cm).
# Strictly zero per-frame allocations during fixed physics stepping.

const _RoadProfileScript := preload("res://gameplay/vehicle/RoadMicroProfile.gd")

const GRAVITY_MPS2: float = 9.81
const WHEEL_COUNT: int = 4
const ARC_RAY_OFFSET_Z: float = 0.26
const MAX_VISUAL_BUMP_M: float = 0.14
const MAX_VISUAL_DROOP_M: float = 0.18
const BUMP_SOUND_COOLDOWN_SEC: float = 0.18

# --- Vehicle Dimensions & Wheel Geometry ---
var length_m: float = 12.18
var width_m: float = 2.50
var height_m: float = 3.56
var wheelbase_m: float = 6.20
var front_track_m: float = 2.12
var rear_track_m: float = 2.00
var wheel_radius_m: float = 0.51
var tire_spec: String = "295/80R22.5"
var turning_radius_m: float = 11.5

# --- Mass & Load Specs ---
var curb_mass_kg: float = 12800.0
var max_gvw_kg: float = 17200.0
var front_weight_bias: float = 0.38
var max_passengers: int = 45
var passenger_mass_kg: float = GameConstants.PASSENGER_AVG_MASS_KG
var max_luggage_kg: float = 900.0
var fuel_density_kg_l: float = GameConstants.DIESEL_DENSITY_KG_PER_L
var base_cog_local: Vector3 = Vector3(0.0, 1.18, 0.35)
var passenger_cog_local: Vector3 = Vector3(0.0, 1.92, 0.65)
var luggage_cog_local: Vector3 = Vector3(0.0, 0.86, -0.24)
var fuel_cog_local: Vector3 = Vector3(0.0, 0.62, -0.80)

# --- Polytropic ECAS 6-Bellows Air Suspension Specs ---
var suspension_system_name: String = "Bau Hoi Khi Nen ECAS 6 Bong (2 Truoc + 4 Sau)"
var suspension_name: String:
	get: return suspension_system_name
	set(v): suspension_system_name = v
var rest_length_m: float = 0.48
var max_travel_m: float = 0.32
var ride_height_lift_m: float = 0.06
var front_stiffness_n_m: float = 155000.0
var rear_stiffness_n_m: float = 235000.0
var polytropic_gamma: float = 1.48
var front_air_height_m: float = 0.320
var rear_air_height_m: float = 0.300
var air_atm_ratio: float = 0.16
var bump_damping: float = 16500.0
var rebound_damping: float = 23500.0
var bump_damping_ratio: float = 0.44
var rebound_damping_ratio: float = 0.30
var damper_blowoff_vel_mps: float = 0.62
var damper_blowoff_slope: float = 0.62
var front_arb_n_m: float = 108000.0
var rear_arb_n_m: float = 88000.0
var auto_level_rate: float = 0.40
var kneel_offset_m: float = GameConstants.KNEEL_OFFSET_M

# --- Dynamic Load & ECAS Runtime State ---
var passenger_count: int = 28
var luggage_kg: float = 420.0
var total_mass_kg: float = 15311.0
var current_cog_local: Vector3 = Vector3(0.0, 1.26, 0.35)
var eq_corner_front_n: float = 30280.0
var eq_corner_rear_n: float = 44820.0
var ecas_front_trim_n: float = 0.0
var ecas_rear_trim_n: float = 0.0
var kneeling_enabled: bool = false
var kneel_progress: float = 0.0
var grounded_wheels: int = 0

# --- Preallocated Wheel Geometry, Probe & Suspension State Arrays (Zero Per-Frame Allocs) ---
var wheel_names: PackedStringArray = PackedStringArray(["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"])
var wheel_pivots: Array[Vector3] = [Vector3(-1.06, 0.51, -3.35), Vector3(1.06, 0.51, -3.35), Vector3(-1.00, 0.51, 2.85), Vector3(1.00, 0.51, 2.85)]
var wheel_steered: Array[bool] = [true, true, false, false]
var wheel_driven: Array[bool] = [false, false, true, true]
var wheel_dual: Array[bool] = [false, false, true, true]

var w_grounded: Array[bool] = [false, false, false, false]
var w_comp: PackedFloat32Array = PackedFloat32Array([0.16, 0.16, 0.16, 0.16])
var w_prev_comp: PackedFloat32Array = PackedFloat32Array([0.16, 0.16, 0.16, 0.16])
var w_comp_vel: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_normal_n: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_bellows_bar: PackedFloat32Array = PackedFloat32Array([5.0, 5.0, 5.2, 5.2])
var w_vis_offset_y: PackedFloat32Array = PackedFloat32Array([-0.06, -0.06, -0.06, -0.06])
var w_bump_sound_cd: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var w_contact_pt: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var w_contact_nrm: Array[Vector3] = [Vector3.UP, Vector3.UP, Vector3.UP, Vector3.UP]

var arc_ray_dz: PackedFloat32Array = PackedFloat32Array([0.0, -ARC_RAY_OFFSET_Z, ARC_RAY_OFFSET_Z])
var arc_ray_lift: PackedFloat32Array = PackedFloat32Array([0.0, 0.0713, 0.0713])
var wheel_states: Array = []
var ray_query: PhysicsRayQueryParameters3D = null
var chassis_collider: CollisionShape3D = null

func init_preallocated_wheel_states() -> void:
	wheel_states.clear()
	for i: int in range(WHEEL_COUNT):
		wheel_states.append({
			"name": wheel_names[i],
			"grounded": false,
			"compression_m": 0.16,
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
			"visual_offset_y": -ride_height_lift_m,
			"steered": wheel_steered[i],
			"driven": wheel_driven[i],
			"dual": wheel_dual[i],
		})

func init_ray_query(body_rid: RID) -> void:
	ray_query = PhysicsRayQueryParameters3D.new()
	ray_query.collision_mask = GameConstants.MASK_WHEEL_RAY
	ray_query.collide_with_areas = false
	ray_query.collide_with_bodies = true
	ray_query.hit_back_faces = false
	ray_query.exclude = [body_rid]

func clear_resources() -> void:
	ray_query = null
	chassis_collider = null
	wheel_states.clear()

func ensure_chassis_collider(body: RigidBody3D) -> void:
	chassis_collider = body.get_node_or_null("ChassisCollider") as CollisionShape3D
	if chassis_collider == null:
		chassis_collider = CollisionShape3D.new()
		chassis_collider.name = "ChassisCollider"
		body.add_child(chassis_collider)
	var box := BoxShape3D.new()
	# 12.02m x 2.46m x 3.12m spanning Y = 0.44..3.56m (+6cm lift -> 0.50m world clearance over washboard & potholes)
	box.size = Vector3(maxf(width_m - 0.04, 2.2), maxf(height_m - 0.44, 2.7), length_m - 0.16)
	chassis_collider.shape = box
	chassis_collider.position = Vector3(0.0, 0.44 + box.size.y * 0.5, 0.05)

func configure(bus_data: Dictionary) -> void:
	var dims: Dictionary = _as_dict(bus_data.get("dimensions"))
	if not dims.is_empty():
		length_m = maxf(float(dims.get("length", length_m)), 3.0)
		width_m = maxf(float(dims.get("width", width_m)), 1.5)
		height_m = maxf(float(dims.get("height", height_m)), 1.8)
		wheelbase_m = maxf(float(dims.get("wheelbase", wheelbase_m)), 1.0)
		front_track_m = float(dims.get("front_track", front_track_m))
		rear_track_m = float(dims.get("rear_track", rear_track_m))
		wheel_radius_m = maxf(float(dims.get("wheel_radius", wheel_radius_m)), 0.30)
		var raw_tire: String = str(dims.get("tire_spec", "")).strip_edges()
		if not raw_tire.is_empty():
			tire_spec = raw_tire
		turning_radius_m = float(dims.get("turning_radius_m", turning_radius_m))

	var ml: Dictionary = _as_dict(bus_data.get("mass_and_load"))
	if not ml.is_empty():
		curb_mass_kg = maxf(float(ml.get("curb_mass_kg", curb_mass_kg)), 4000.0)
		max_gvw_kg = maxf(float(ml.get("max_gvw_kg", max_gvw_kg)), curb_mass_kg)
		front_weight_bias = clampf(float(ml.get("front_weight_bias", front_weight_bias)), 0.25, 0.55)
		max_passengers = maxi(int(ml.get("max_passengers", max_passengers)), 1)
		passenger_mass_kg = maxf(float(ml.get("passenger_mass_kg", passenger_mass_kg)), 30.0)
		max_luggage_kg = maxf(float(ml.get("max_luggage_kg", max_luggage_kg)), 0.0)
		fuel_density_kg_l = maxf(float(ml.get("fuel_density_kg_l", fuel_density_kg_l)), 0.5)
		base_cog_local = _as_vec3(ml.get("base_cog_local"), base_cog_local)
		passenger_cog_local = _as_vec3(ml.get("passenger_cog_local"), passenger_cog_local)
		luggage_cog_local = _as_vec3(ml.get("luggage_cog_local"), luggage_cog_local)
		fuel_cog_local = _as_vec3(ml.get("fuel_cog_local"), fuel_cog_local)
	passenger_count = clampi(passenger_count, 0, max_passengers)
	luggage_kg = clampf(luggage_kg, 0.0, max_luggage_kg)

	var sus: Dictionary = _as_dict(bus_data.get("suspension"))
	if not sus.is_empty():
		var raw_sus_name: String = str(sus.get("system_name", "")).strip_edges()
		if not raw_sus_name.is_empty():
			suspension_system_name = raw_sus_name
		rest_length_m = maxf(float(sus.get("rest_length_m", rest_length_m)), 0.20)
		max_travel_m = maxf(float(sus.get("max_travel_m", max_travel_m)), 0.12)
		ride_height_lift_m = clampf(float(sus.get("ride_height_lift_m", ride_height_lift_m)), 0.0, 0.14)
		front_stiffness_n_m = maxf(float(sus.get("front_stiffness_n_m", front_stiffness_n_m)), 30000.0)
		rear_stiffness_n_m = maxf(float(sus.get("rear_stiffness_n_m", rear_stiffness_n_m)), 40000.0)
		polytropic_gamma = clampf(float(sus.get("polytropic_gamma", polytropic_gamma)), 1.0, 2.0)
		front_air_height_m = clampf(float(sus.get("front_air_height_m", front_air_height_m)), 0.15, 0.65)
		rear_air_height_m = clampf(float(sus.get("rear_air_height_m", rear_air_height_m)), 0.15, 0.65)
		air_atm_ratio = clampf(float(sus.get("air_atm_ratio", air_atm_ratio)), 0.05, 0.45)
		bump_damping = maxf(float(sus.get("bump_damping", bump_damping)), 2000.0)
		rebound_damping = maxf(float(sus.get("rebound_damping", rebound_damping)), 2000.0)
		bump_damping_ratio = clampf(float(sus.get("bump_damping_ratio", bump_damping_ratio)), 0.12, 1.2)
		rebound_damping_ratio = clampf(float(sus.get("rebound_damping_ratio", rebound_damping_ratio)), 0.20, 1.5)
		damper_blowoff_vel_mps = clampf(float(sus.get("damper_blowoff_vel_mps", damper_blowoff_vel_mps)), 0.10, 1.5)
		damper_blowoff_slope = clampf(float(sus.get("damper_blowoff_slope", damper_blowoff_slope)), 0.15, 1.0)
		front_arb_n_m = maxf(float(sus.get("front_arb_n_m", front_arb_n_m)), 0.0)
		rear_arb_n_m = maxf(float(sus.get("rear_arb_n_m", rear_arb_n_m)), 0.0)
		auto_level_rate = clampf(float(sus.get("auto_level_rate", auto_level_rate)), 0.0, 4.0)
		kneel_offset_m = clampf(float(sus.get("kneel_offset_m", kneel_offset_m)), 0.02, 0.12)

	var raw_wheels: Variant = bus_data.get("wheels", null)
	if raw_wheels is Array and (raw_wheels as Array).size() == WHEEL_COUNT:
		var w_arr: Array = raw_wheels as Array
		for i: int in range(WHEEL_COUNT):
			if w_arr[i] is Dictionary:
				var wd: Dictionary = w_arr[i] as Dictionary
				wheel_names[i] = str(wd.get("name", wheel_names[i]))
				wheel_pivots[i] = _as_vec3(wd.get("pivot"), wheel_pivots[i])
				wheel_steered[i] = bool(wd.get("steered", wheel_steered[i]))
				wheel_driven[i] = bool(wd.get("driven", wheel_driven[i]))
				wheel_dual[i] = bool(wd.get("dual", wheel_dual[i]))
				if i < wheel_states.size():
					var ws: Dictionary = wheel_states[i] as Dictionary
					ws["name"] = wheel_names[i]
					ws["steered"] = wheel_steered[i]
					ws["driven"] = wheel_driven[i]
					ws["dual"] = wheel_dual[i]
	recompute_arc_lifts()

func recompute_arc_lifts() -> void:
	var r: float = maxf(wheel_radius_m, 0.35)
	var dz: float = minf(ARC_RAY_OFFSET_Z, r * 0.65)
	var lift: float = r - sqrt(maxf(r * r - dz * dz, 0.0001))
	arc_ray_dz[0] = 0.0
	arc_ray_dz[1] = -dz
	arc_ray_dz[2] = dz
	arc_ray_lift[0] = 0.0
	arc_ray_lift[1] = lift
	arc_ray_lift[2] = lift

func set_load(passengers: int, new_luggage_kg: float) -> void:
	passenger_count = clampi(passengers, 0, max_passengers)
	luggage_kg = clampf(new_luggage_kg, 0.0, max_luggage_kg)

func recompute_mass_and_cog(body: RigidBody3D, fuel_liters: float, emit_signal_now: bool) -> void:
	var pax_mass: float = float(passenger_count) * passenger_mass_kg
	var lug_mass: float = luggage_kg
	var fuel_mass: float = fuel_liters * fuel_density_kg_l
	var raw_total: float = curb_mass_kg + pax_mass + lug_mass + fuel_mass
	total_mass_kg = clampf(raw_total, curb_mass_kg, max_gvw_kg)
	current_cog_local = (base_cog_local * curb_mass_kg + passenger_cog_local * pax_mass + luggage_cog_local * lug_mass + fuel_cog_local * fuel_mass) / maxf(raw_total, 1.0)
	body.mass = total_mass_kg
	body.center_of_mass = current_cog_local

	var f_z: float = wheel_pivots[0].z
	var r_z: float = wheel_pivots[2].z
	var wb: float = maxf(r_z - f_z, 1.0)
	var front_share: float = clampf((r_z - current_cog_local.z) / wb, 0.25, 0.55)
	var total_weight: float = total_mass_kg * GRAVITY_MPS2
	eq_corner_front_n = total_weight * front_share * 0.5
	eq_corner_rear_n = total_weight * (1.0 - front_share) * 0.5

	if emit_signal_now and EventBus != null:
		EventBus.bus_load_changed.emit(passenger_count, luggage_kg, fuel_liters, total_mass_kg)

func prime_ecas_trim() -> void:
	# Polytropic air-spring equilibrium F_air(sag_nom) == F_eq analytically across all loads;
	# reset slow ECAS trim cleanly to zero whenever static load or configuration changes.
	ecas_front_trim_n = 0.0
	ecas_rear_trim_n = 0.0

func set_kneeling(enabled: bool, speed_kmh: float) -> bool:
	if enabled and speed_kmh >= 5.0:
		return false
	if kneeling_enabled == enabled:
		return false
	kneeling_enabled = enabled
	return enabled

func step_kneeling(speed_kmh: float, dt: float) -> void:
	if kneeling_enabled and speed_kmh > 10.0:
		kneeling_enabled = false
	var kneel_target: float = 1.0 if kneeling_enabled else 0.0
	kneel_progress = move_toward(kneel_progress, kneel_target, dt * 0.85)

func eval_polytropic_air_spring(f_eq: float, h_air: float, compression: float) -> float:
	var sag_nom: float = max_travel_m * 0.5
	var c: float = clampf(compression, 0.0, max_travel_m)
	var f_atm: float = air_atm_ratio * f_eq
	var h_eff: float = maxf(h_air - (c - sag_nom), 0.06)
	var force: float = (f_eq + f_atm) * pow(h_air / h_eff, polytropic_gamma) - f_atm
	# Smooth progressive rubber jounce bump-stop above 84% travel
	var bump_thresh: float = 0.84 * max_travel_m
	if c > bump_thresh:
		var over: float = c - bump_thresh
		var span: float = maxf(max_travel_m - bump_thresh, 0.01)
		var u: float = over / span
		var k_eff: float = polytropic_gamma * (f_eq + f_atm) / maxf(h_air, 0.10)
		force += k_eff * span * 2.2 * u * u
	# Smooth hydraulic rebound top-out taper near full droop (zero force pop at liftoff)
	var droop_zone: float = 0.17 * max_travel_m
	if c < droop_zone:
		var dt_norm: float = clampf(c / maxf(droop_zone, 0.005), 0.0, 1.0)
		force *= dt_norm * dt_norm * (3.0 - 2.0 * dt_norm)
	return maxf(force, 0.0)

func step_wheel_rays_and_suspension(body: RigidBody3D, space_state: PhysicsDirectSpaceState3D, bus_xf: Transform3D, bus_pos: Vector3, bus_up: Vector3, speed_mps: float, body_roll_deg: float, g_lon: float, w_steer_rad: PackedFloat32Array, road_profile: _RoadProfileScript, dt: float) -> void:
	if ray_query == null:
		init_ray_query(body.get_rid())

	var sag_nom: float = max_travel_m * 0.5
	var droop_max: float = max_travel_m - sag_nom
	var ray_start_offset_y: float = rest_length_m - ride_height_lift_m
	var max_ray_len: float = rest_length_m + wheel_radius_m + droop_max
	var down_dir: Vector3 = -bus_up
	# High-speed deterministic road micro-profile fades smoothly in from 1.5..6.0 m/s (0.0 at rest)
	var micro_fade: float = road_profile.compute_micro_fade(speed_mps)

	grounded_wheels = 0
	for i: int in range(WHEEL_COUNT):
		w_prev_comp[i] = w_comp[i]
		if w_bump_sound_cd[i] > 0.0:
			w_bump_sound_cd[i] = maxf(w_bump_sound_cd[i] - dt, 0.0)
		var pivot: Vector3 = wheel_pivots[i]

		# Kneeling lowers front & right side target ride height smoothly by up to kneel_offset_m
		var kneel_drop: float = 0.0
		if kneel_progress > 0.001:
			var kneel_share: float = 1.0 if i == 1 else (0.72 if (i == 0 or i == 3) else 0.28)
			kneel_drop = kneel_offset_m * kneel_share * kneel_progress

		var steer_a: float = w_steer_rad[i]
		var sin_s: float = sin(steer_a)
		var cos_s: float = cos(steer_a)
		var best_hit: bool = false
		var best_comp: float = -1.0
		var best_pt: Vector3 = Vector3.ZERO
		var best_nrm: Vector3 = Vector3.UP

		for r_idx: int in range(3):
			var dz: float = arc_ray_dz[r_idx]
			var arc_lift: float = arc_ray_lift[r_idx]
			# Rotate fore/aft ray offset by front wheel steer angle
			var local_from := Vector3(pivot.x + dz * sin_s, pivot.y + ray_start_offset_y, pivot.z + dz * cos_s)
			var world_from: Vector3 = bus_xf * local_from
			ray_query.from = world_from
			ray_query.to = world_from + down_dir * max_ray_len
			var hit: Dictionary = space_state.intersect_ray(ray_query)
			if not hit.is_empty():
				var hit_pos: Vector3 = hit["position"] as Vector3
				var hit_nrm: Vector3 = hit["normal"] as Vector3
				var raw_comp: float = (max_ray_len - world_from.distance_to(hit_pos)) - arc_lift - kneel_drop
				if raw_comp > best_comp:
					best_hit = true
					best_comp = raw_comp
					best_pt = hit_pos
					best_nrm = hit_nrm

		if best_hit and best_comp > 0.0:
			var micro_dh: float = road_profile.sample_wheel_offset(pivot.z, i == 1 or i == 3, micro_fade)
			var clamped_comp: float = clampf(best_comp + micro_dh, 0.0, max_travel_m)
			w_grounded[i] = true
			w_comp[i] = clamped_comp
			w_comp_vel[i] = clampf((clamped_comp - w_prev_comp[i]) / dt, -4.0, 4.0)
			w_contact_pt[i] = best_pt
			w_contact_nrm[i] = best_nrm
			w_vis_offset_y[i] = clampf((clamped_comp + kneel_drop) - sag_nom - ride_height_lift_m, -MAX_VISUAL_DROOP_M - ride_height_lift_m, MAX_VISUAL_BUMP_M)
			grounded_wheels += 1
			if w_comp_vel[i] > 0.35 and w_bump_sound_cd[i] <= 0.0 and EventBus != null:
				w_bump_sound_cd[i] = BUMP_SOUND_COOLDOWN_SEC
				EventBus.bus_suspension_bump.emit(i, clampf((w_comp_vel[i] - 0.30) / 2.0, 0.15, 1.0))
		else:
			w_grounded[i] = false
			w_comp[i] = move_toward(w_comp[i], 0.0, dt * 1.6)
			w_comp_vel[i] = 0.0
			w_normal_n[i] = 0.0
			w_bellows_bar[i] = 0.8
			w_vis_offset_y[i] = clampf(w_comp[i] - sag_nom - ride_height_lift_m, -MAX_VISUAL_DROOP_M - ride_height_lift_m, MAX_VISUAL_BUMP_M)

	# Compute live tangent air-spring stiffness k_eff for load-invariant ECAS tuning & damping
	var k_eff_f: float = polytropic_gamma * eq_corner_front_n * (1.0 + air_atm_ratio) / maxf(front_air_height_m, 0.10)
	var k_eff_r: float = polytropic_gamma * eq_corner_rear_n * (1.0 + air_atm_ratio) / maxf(rear_air_height_m, 0.10)

	# ECAS Auto-Leveling slow trim integration only when level, vertically steady & near ride height
	if grounded_wheels == 4 and not kneeling_enabled and absf(body_roll_deg) < 3.5 and absf(g_lon) < 0.08 and absf(body.linear_velocity.dot(bus_up)) < 0.05:
		var front_avg_excess: float = 0.5 * (w_comp[0] + w_comp[1]) - sag_nom
		var rear_avg_excess: float = 0.5 * (w_comp[2] + w_comp[3]) - sag_nom
		if absf(front_avg_excess) < 0.045 and absf(rear_avg_excess) < 0.045:
			ecas_front_trim_n = clampf(ecas_front_trim_n + front_avg_excess * k_eff_f * auto_level_rate * dt, -12000.0, 12000.0)
			ecas_rear_trim_n = clampf(ecas_rear_trim_n + rear_avg_excess * k_eff_r * auto_level_rate * dt, -14000.0, 14000.0)

	# Front & Rear Anti-Roll Bar Forces (Front stiffer than Rear for planted neutral-understeer balance)
	var arb_f: float = front_arb_n_m * (w_comp[0] - w_comp[1])
	var arb_r: float = rear_arb_n_m * (w_comp[2] - w_comp[3])

	for i: int in range(WHEEL_COUNT):
		if not w_grounded[i]:
			continue
		var is_front: bool = (i < 2)
		var f_eq: float = eq_corner_front_n if is_front else eq_corner_rear_n
		var h_air: float = front_air_height_m if is_front else rear_air_height_m
		var k_eff: float = k_eff_f if is_front else k_eff_r
		var trim_n: float = ecas_front_trim_n if is_front else ecas_rear_trim_n
		var spring_n: float = eval_polytropic_air_spring(f_eq, h_air, w_comp[i]) + trim_n

		# Load-scaled asymmetric digressive hydraulic damping (expressive bump 0.44, buoyant rebound 0.30, blow-off 0.62 m/s)
		var m_corner: float = maxf(f_eq / GRAVITY_MPS2, 500.0)
		var c_crit: float = 2.0 * sqrt(k_eff * m_corner)
		var c_vel: float = w_comp_vel[i]
		var zeta: float = bump_damping_ratio if c_vel >= 0.0 else rebound_damping_ratio
		var abs_v: float = absf(c_vel)
		var eff_v: float = abs_v if abs_v <= damper_blowoff_vel_mps else (damper_blowoff_vel_mps + (abs_v - damper_blowoff_vel_mps) * damper_blowoff_slope)
		var damp_n: float = signf(c_vel) * eff_v * (zeta * c_crit)
		var arb_n: float = (arb_f if i == 0 else -arb_f) if is_front else (arb_r if i == 2 else -arb_r)

		var total_sus_n: float = maxf(spring_n + damp_n + arb_n, 0.0)
		var normal_align: float = clampf(w_contact_nrm[i].dot(bus_up), 0.35, 1.0)
		w_normal_n[i] = total_sus_n * normal_align

		# Bellows air pressure telemetry (2 front bellows ~0.055 m2 each; 4 rear bellows ~0.088 m2 per side)
		var bellows_area_k: float = 5500.0 if is_front else 8800.0
		w_bellows_bar[i] = clampf(w_normal_n[i] / bellows_area_k, 1.2, 9.5)
		body.apply_force(bus_up * w_normal_n[i], (bus_xf * wheel_pivots[i]) - bus_pos)

func reset_on_teleport() -> void:
	var sag_nom: float = max_travel_m * 0.5
	for i: int in range(WHEEL_COUNT):
		w_comp[i] = sag_nom
		w_prev_comp[i] = sag_nom
		w_comp_vel[i] = 0.0
		w_vis_offset_y[i] = -ride_height_lift_m
		w_bump_sound_cd[i] = 0.0
	prime_ecas_trim()

func reset_on_rescue() -> void:
	kneeling_enabled = false
	kneel_progress = 0.0

func refresh_wheel_state_dicts(w_steer_rad: PackedFloat32Array, w_spin_rad: PackedFloat32Array, w_lon_slip: PackedFloat32Array, w_lat_slip_deg: PackedFloat32Array, w_abs_active: Array[bool], w_tcs_active: Array[bool]) -> void:
	for i: int in range(WHEEL_COUNT):
		var ws: Dictionary = wheel_states[i] as Dictionary
		ws["grounded"] = w_grounded[i]
		ws["compression_m"] = w_comp[i]
		ws["compression_ratio"] = clampf(w_comp[i] / maxf(max_travel_m, 0.05), 0.0, 1.0)
		ws["compression_vel"] = w_comp_vel[i]
		ws["normal_force_n"] = w_normal_n[i]
		ws["bellows_bar"] = w_bellows_bar[i]
		ws["steer_rad"] = w_steer_rad[i]
		ws["steer_deg"] = rad_to_deg(w_steer_rad[i])
		ws["spin_rad"] = w_spin_rad[i]
		ws["longitudinal_slip"] = w_lon_slip[i]
		ws["lateral_slip_deg"] = w_lat_slip_deg[i]
		ws["contact_point"] = w_contact_pt[i]
		ws["contact_normal"] = w_contact_nrm[i]
		ws["abs_active"] = w_abs_active[i]
		ws["tcs_active"] = w_tcs_active[i]
		ws["visual_offset_y"] = w_vis_offset_y[i]

func write_telemetry(snap: Dictionary) -> void:
	snap["passenger_count"] = passenger_count
	snap["luggage_kg"] = luggage_kg
	snap["total_mass_kg"] = total_mass_kg
	snap["curb_mass_kg"] = curb_mass_kg
	snap["max_gvw_kg"] = max_gvw_kg
	snap["cog_local"] = current_cog_local
	snap["kneeling_enabled"] = kneeling_enabled
	snap["kneel_progress"] = kneel_progress
	snap["kneel_offset_m"] = kneel_offset_m * kneel_progress
	snap["grounded_wheels"] = grounded_wheels

func write_specs_summary(out: Dictionary) -> void:
	out["length_m"] = length_m
	out["width_m"] = width_m
	out["height_m"] = height_m
	out["wheelbase_m"] = wheelbase_m
	out["turning_radius_m"] = turning_radius_m
	out["tire_spec"] = tire_spec
	out["suspension_system"] = suspension_system_name
	out["suspension_name"] = suspension_system_name
	out["curb_mass_kg"] = curb_mass_kg
	out["max_gvw_kg"] = max_gvw_kg
	out["max_passengers"] = max_passengers
	out["passenger_mass_kg"] = passenger_mass_kg
	out["max_luggage_kg"] = max_luggage_kg
	out["fuel_density_kg_l"] = fuel_density_kg_l
	out["current_passengers"] = passenger_count
	out["current_luggage_kg"] = luggage_kg
	out["current_total_mass_kg"] = total_mass_kg
	out["current_cog_local"] = current_cog_local

func _as_dict(v: Variant) -> Dictionary:
	return v as Dictionary if v is Dictionary else {}

func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
