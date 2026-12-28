extends RefCounted

# Exterior Camera Modes Controller: Low-Centered 360-Deg Anti-Clip Chase (CHASE_3P),
# Front-Left Wheel Flank Cam (WHEEL_FRONT), Dynamic 5-Shot Cinematic Director (CINEMATIC)
# & World Anti-Clip Spring Raycast Solver (v0.1.19)

const EXTERIOR_NEAR_M: float = 0.15
const SPRING_MARGIN_M: float = 0.45

# CHASE_3P: Low-Centered Heavy Coach Framing + Dynamic Ellipsoidal Anti-Clip Shell
const CHASE_PIVOT_LOCAL: Vector3 = Vector3(0.0, 1.50, 0.20)
const CHASE_LOOK_Y_OFFSET_M: float = 0.40
const CHASE_DEFAULT_DIST_M: float = 12.8
const CHASE_MAX_DIST_M: float = 22.0
const CHASE_FOV_DEG: float = 52.0
const CHASE_DEFAULT_PITCH_RAD: float = deg_to_rad(7.0)
const CHASE_MIN_PITCH_RAD: float = deg_to_rad(2.5)
const CHASE_MAX_PITCH_RAD: float = deg_to_rad(46.0)
const CHASE_DRAG_SENS_RAD_PER_PX: float = 0.0055
const CHASE_OFF_CENTER_RAD: float = deg_to_rad(3.0)
const CHASE_GROUND_CLEARANCE_M: float = 0.55

# Ellipsoid semi-axes around 12.18m x 2.50m x 3.56m coach + safety shell:
# Side zoom reaches ~5.1m cleanly; front/rear stay >= ~8.2m outside bumpers.
const CHASE_ELLIPSOID_AX: float = 5.15
const CHASE_ELLIPSOID_AY: float = 3.45
const CHASE_ELLIPSOID_AZ: float = 8.55

# WHEEL_FRONT: Driver-side flank behind & outside Wheel_FL (-1.06, 0.51, -3.35)
const WHEEL_CAM_LOCAL_POS: Vector3 = Vector3(-1.58, 0.76, -1.75)
const WHEEL_CAM_TARGET_LOCAL: Vector3 = Vector3(-0.72, 0.44, -6.20)
const WHEEL_CAM_SPRING_ORIGIN_LOCAL: Vector3 = Vector3(-1.12, 0.76, -1.75)
const WHEEL_CAM_FOV_DEG: float = 56.0
const WHEEL_CAM_NEAR_M: float = 0.08
const WHEEL_CAM_SPRING_MARGIN_M: float = 0.15

# CINEMATIC: 5-Shot Auto-Cycling Director
const CINEMATIC_SHOT_COUNT: int = 5
const CINEMATIC_GROUND_CLEARANCE_M: float = 0.75
const CINEMATIC_FLYBY_AHEAD_M: float = 24.0
const CINEMATIC_FLYBY_SHOULDER_M: float = 6.5
const CINEMATIC_FLYBY_HEIGHT_M: float = 1.8
const CINEMATIC_FLYBY_PASS_CUT_M: float = 18.0
const CINEMATIC_STOPPED_KMH: float = 2.0

# Damped exterior collision jolt bounds (max ~13.9cm <= 14cm, ~0.35s decay)
const SHAKE_DURATION_SEC: float = 0.36
const SHAKE_DECAY_TAU_SEC: float = 0.125
const SHAKE_MAX_X_M: float = 0.090
const SHAKE_MAX_Y_M: float = 0.075
const SHAKE_MAX_Z_M: float = 0.075

var _cam_ray_query: PhysicsRayQueryParameters3D = null

# CHASE_3P state
var _chase_heading_yaw_rad: float = 0.0
var _chase_pivot_y: float = 1.50
var _chase_dist_offset_m: float = 0.0
var _chase_initialized: bool = false
var _chase_orbit_yaw_rad: float = 0.0
var _chase_orbit_pitch_rad: float = CHASE_DEFAULT_PITCH_RAD
var _chase_zoom_dist_m: float = CHASE_DEFAULT_DIST_M
var _chase_recentering: bool = false

# CINEMATIC director state
var _cin_shot_idx: int = 0
var _cin_shot_elapsed: float = 0.0
var _cin_shot_duration: float = 5.8
var _cin_flyby_anchor_world: Vector3 = Vector3.ZERO
var _cin_flyby_fwd_dir: Vector3 = Vector3.FORWARD
var _cin_flyby_active_static: bool = false
var _cin_flyby_initialized: bool = false
var _cin_focus_world: Vector3 = Vector3.ZERO
var _cin_focus_initialized: bool = false

# Damped exterior collision shake state
var _shake_amp: float = 0.0
var _shake_time: float = 0.0
var _shake_sign: float = 1.0
var _shake_local_offset: Vector3 = Vector3.ZERO


func init_ray_query(exclude_rid: RID) -> void:
	_cam_ray_query = PhysicsRayQueryParameters3D.new()
	_cam_ray_query.collision_mask = GameConstants.MASK_CAMERA_SPRING
	_cam_ray_query.collide_with_areas = false
	_cam_ray_query.collide_with_bodies = true
	if exclude_rid.is_valid():
		_cam_ray_query.exclude = [exclude_rid]


func reset_all() -> void:
	_chase_initialized = false
	_chase_orbit_yaw_rad = 0.0
	_chase_orbit_pitch_rad = CHASE_DEFAULT_PITCH_RAD
	_chase_zoom_dist_m = CHASE_DEFAULT_DIST_M
	_chase_dist_offset_m = 0.0
	_chase_recentering = false
	reset_shake()
	reset_cinematic()


func on_enter_chase() -> void:
	_chase_initialized = false
	_chase_orbit_yaw_rad = 0.0
	_chase_orbit_pitch_rad = CHASE_DEFAULT_PITCH_RAD
	_chase_dist_offset_m = 0.0
	_chase_recentering = false


func mark_chase_dirty() -> void:
	_chase_initialized = false


func apply_origin_shift(delta: Vector3, active_cam: Camera3D = null) -> void:
	if not delta.is_finite() or delta.length_squared() <= 1e-8:
		return
	if _chase_initialized:
		_chase_pivot_y += delta.y
	if _cin_flyby_initialized or _cin_flyby_anchor_world != Vector3.ZERO:
		_cin_flyby_anchor_world += delta
	if _cin_focus_initialized or _cin_focus_world != Vector3.ZERO:
		_cin_focus_world += delta
	if active_cam != null and is_instance_valid(active_cam):
		if active_cam.is_inside_tree():
			active_cam.global_position += delta
		else:
			active_cam.position += delta


func reset_cinematic() -> void:
	_cin_shot_idx = 0
	_cin_shot_elapsed = 0.0
	_cin_shot_duration = _get_shot_duration(0)
	_cin_flyby_initialized = false
	_cin_flyby_active_static = false
	_cin_focus_initialized = false


func next_cinematic_shot() -> void:
	_cin_shot_idx = (_cin_shot_idx + 1) % CINEMATIC_SHOT_COUNT
	_cin_shot_elapsed = 0.0
	_cin_shot_duration = _get_shot_duration(_cin_shot_idx)
	_cin_flyby_initialized = false
	_cin_flyby_active_static = false
	_cin_focus_initialized = false


func get_cinematic_shot_index() -> int:
	return _cin_shot_idx


func apply_chase_drag(delta_px: Vector2) -> void:
	_chase_recentering = false
	_chase_orbit_yaw_rad = wrapf(_chase_orbit_yaw_rad - delta_px.x * CHASE_DRAG_SENS_RAD_PER_PX, -PI, PI)
	_chase_orbit_pitch_rad = clampf(
		_chase_orbit_pitch_rad + delta_px.y * CHASE_DRAG_SENS_RAD_PER_PX,
		CHASE_MIN_PITCH_RAD,
		CHASE_MAX_PITCH_RAD
	)


func apply_orbit_zoom(delta_dist: float) -> void:
	var r_min: float = compute_chase_min_dist(_chase_orbit_yaw_rad, _chase_orbit_pitch_rad)
	var base_d: float = maxf(_chase_zoom_dist_m, r_min)
	_chase_zoom_dist_m = clampf(base_d + delta_dist, r_min, CHASE_MAX_DIST_M)


func compute_chase_min_dist(orbit_yaw_rad: float, orbit_pitch_rad: float) -> float:
	var cos_p: float = cos(orbit_pitch_rad)
	var dx: float = cos_p * sin(orbit_yaw_rad)
	var dy: float = sin(orbit_pitch_rad)
	var dz: float = cos_p * cos(orbit_yaw_rad)
	var inv_r2: float = (
		(dx / CHASE_ELLIPSOID_AX) * (dx / CHASE_ELLIPSOID_AX)
		+ (dy / CHASE_ELLIPSOID_AY) * (dy / CHASE_ELLIPSOID_AY)
		+ (dz / CHASE_ELLIPSOID_AZ) * (dz / CHASE_ELLIPSOID_AZ)
	)
	if inv_r2 <= 0.000001:
		return CHASE_ELLIPSOID_AZ
	return 1.0 / sqrt(inv_r2)


func is_chase_orbit_off_center() -> bool:
	return (
		absf(wrapf(_chase_orbit_yaw_rad, -PI, PI)) > CHASE_OFF_CENTER_RAD
		or absf(_chase_orbit_pitch_rad - CHASE_DEFAULT_PITCH_RAD) > CHASE_OFF_CENTER_RAD
	)


func recenter_chase_orbit() -> void:
	_chase_recentering = true


func trigger_shake(intensity: float) -> void:
	var clamped: float = clampf(intensity, 0.0, 1.0)
	if clamped <= 0.01:
		return
	_shake_amp = maxf(_shake_amp, clamped)
	_shake_time = 0.0
	_shake_sign = -_shake_sign
	_eval_shake()


func step_shake(dt: float) -> void:
	if _shake_amp <= 0.001:
		return
	_shake_time += dt
	_eval_shake()


func reset_shake() -> void:
	_shake_amp = 0.0
	_shake_time = 0.0
	_shake_local_offset = Vector3.ZERO


func is_shake_active() -> bool:
	return _shake_amp > 0.001


func _eval_shake() -> void:
	if _shake_amp <= 0.001 or _shake_time >= SHAKE_DURATION_SEC:
		reset_shake()
		return
	var u: float = clampf(_shake_time / SHAKE_DURATION_SEC, 0.0, 1.0)
	var env: float = _shake_amp * exp(-_shake_time / SHAKE_DECAY_TAU_SEC) * (1.0 - u)
	var t: float = _shake_time
	_shake_local_offset = Vector3(
		cos(t * 32.0) * _shake_sign * SHAKE_MAX_X_M,
		sin(t * 44.0 + 0.45) * SHAKE_MAX_Y_M,
		cos(t * 24.0 + 0.20) * SHAKE_MAX_Z_M
	) * env


func update_chase_3p(
	cam: Camera3D,
	world_3d: World3D,
	bus_xf: Transform3D,
	g_lon: float,
	dt: float,
	immediate: bool
) -> void:
	var bus_pos: Vector3 = bus_xf.origin
	var bus_basis: Basis = bus_xf.basis
	var flat_fwd: Vector3 = _extract_flat_forward(bus_basis)
	var target_heading_yaw: float = atan2(-flat_fwd.x, -flat_fwd.z)
	var target_pivot_y: float = bus_pos.y + CHASE_PIVOT_LOCAL.y

	if not _chase_initialized or immediate:
		_chase_heading_yaw_rad = target_heading_yaw
		_chase_pivot_y = target_pivot_y
		_chase_dist_offset_m = 0.0
		_chase_initialized = true
	else:
		_chase_heading_yaw_rad = lerp_angle(_chase_heading_yaw_rad, target_heading_yaw, clampf(dt * 4.5, 0.0, 1.0))
		_chase_pivot_y = lerpf(_chase_pivot_y, target_pivot_y, clampf(dt * 7.5, 0.0, 1.0))
		_chase_pivot_y = clampf(_chase_pivot_y, target_pivot_y - 0.55, target_pivot_y + 0.55)
		var target_dist_off: float = clampf(g_lon * 1.15, -0.50, 0.65)
		_chase_dist_offset_m = lerpf(_chase_dist_offset_m, target_dist_off, clampf(dt * 4.5, 0.0, 1.0))

	if _chase_recentering:
		if immediate:
			_chase_orbit_yaw_rad = 0.0
			_chase_orbit_pitch_rad = CHASE_DEFAULT_PITCH_RAD
			_chase_recentering = false
		else:
			var rk: float = clampf(dt * 8.0, 0.0, 1.0)
			_chase_orbit_yaw_rad = lerp_angle(_chase_orbit_yaw_rad, 0.0, rk)
			_chase_orbit_pitch_rad = lerpf(_chase_orbit_pitch_rad, CHASE_DEFAULT_PITCH_RAD, rk)
			if absf(wrapf(_chase_orbit_yaw_rad, -PI, PI)) < 0.008 and absf(_chase_orbit_pitch_rad - CHASE_DEFAULT_PITCH_RAD) < 0.008:
				_chase_orbit_yaw_rad = 0.0
				_chase_orbit_pitch_rad = CHASE_DEFAULT_PITCH_RAD
				_chase_recentering = false

	var back_dir := Vector3(sin(_chase_heading_yaw_rad), 0.0, cos(_chase_heading_yaw_rad))
	var pivot_world := Vector3(
		bus_pos.x + back_dir.x * CHASE_PIVOT_LOCAL.z,
		_chase_pivot_y,
		bus_pos.z + back_dir.z * CHASE_PIVOT_LOCAL.z
	)

	var r_min: float = compute_chase_min_dist(_chase_orbit_yaw_rad, _chase_orbit_pitch_rad)
	var eff_dist: float = clampf(maxf(_chase_zoom_dist_m + _chase_dist_offset_m, r_min), r_min, CHASE_MAX_DIST_M)

	var total_yaw: float = _chase_heading_yaw_rad + _chase_orbit_yaw_rad
	var cos_p: float = cos(_chase_orbit_pitch_rad)
	var offset := Vector3(
		sin(total_yaw) * cos_p * eff_dist,
		sin(_chase_orbit_pitch_rad) * eff_dist,
		cos(total_yaw) * cos_p * eff_dist
	)
	var desired_pos: Vector3 = pivot_world + offset
	desired_pos.y = maxf(desired_pos.y, bus_pos.y + CHASE_GROUND_CLEARANCE_M)

	var safe_pos: Vector3 = _solve_camera_spring(world_3d, pivot_world, desired_pos, SPRING_MARGIN_M)
	safe_pos = _guard_outside_bus_hull(safe_pos, bus_xf, bus_pos.y + CHASE_GROUND_CLEARANCE_M)

	cam.fov = CHASE_FOV_DEG
	cam.near = EXTERIOR_NEAR_M
	var look_target: Vector3 = pivot_world + Vector3(0.0, CHASE_LOOK_Y_OFFSET_M, 0.0)
	if _shake_amp > 0.001:
		var shake_w: Vector3 = bus_basis * _shake_local_offset
		safe_pos = _guard_outside_bus_hull(safe_pos + shake_w, bus_xf, bus_pos.y + CHASE_GROUND_CLEARANCE_M)
		look_target += shake_w * 0.40
	_safe_look_at(cam, safe_pos, look_target, Vector3.UP)


func update_wheel_front(cam: Camera3D, world_3d: World3D, bus_xf: Transform3D) -> void:
	var bus_pos: Vector3 = bus_xf.origin
	var bus_basis: Basis = bus_xf.basis
	var spring_origin: Vector3 = bus_xf * WHEEL_CAM_SPRING_ORIGIN_LOCAL
	var desired_pos: Vector3 = bus_xf * WHEEL_CAM_LOCAL_POS
	var safe_pos: Vector3 = _solve_camera_spring(world_3d, spring_origin, desired_pos, WHEEL_CAM_SPRING_MARGIN_M)
	safe_pos.y = maxf(safe_pos.y, bus_pos.y + 0.32)

	var target_world: Vector3 = bus_xf * WHEEL_CAM_TARGET_LOCAL
	if _shake_amp > 0.001:
		var shake_w: Vector3 = bus_basis * (_shake_local_offset * 0.55)
		safe_pos += shake_w
		safe_pos.y = maxf(safe_pos.y, bus_pos.y + 0.32)
		target_world += shake_w * 0.35
	var cam_up: Vector3 = bus_basis.y if bus_basis.y.y >= 0.25 else Vector3.UP

	cam.fov = WHEEL_CAM_FOV_DEG
	cam.near = WHEEL_CAM_NEAR_M
	_safe_look_at(cam, safe_pos, target_world, cam_up)


func update_cinematic(
	cam: Camera3D,
	world_3d: World3D,
	bus_xf: Transform3D,
	speed_kmh: float,
	dt: float,
	immediate: bool
) -> void:
	if not immediate:
		_cin_shot_elapsed += dt
		if _cin_shot_elapsed >= _cin_shot_duration:
			next_cinematic_shot()

	var bus_pos: Vector3 = bus_xf.origin
	var bus_basis: Basis = bus_xf.basis
	var flat_fwd: Vector3 = _extract_flat_forward(bus_basis)
	var flat_right := Vector3(-flat_fwd.z, 0.0, flat_fwd.x)

	var lead_m: float = clampf(speed_kmh / 35.0, 0.0, 1.8)
	var bus_center: Vector3 = bus_pos + Vector3(0.0, 1.80, 0.0)
	var target_focus: Vector3 = bus_center + flat_fwd * lead_m
	if not _cin_focus_initialized or immediate:
		_cin_focus_world = target_focus
		_cin_focus_initialized = true
	else:
		_cin_focus_world = _cin_focus_world.lerp(target_focus, clampf(dt * 8.0, 0.0, 1.0))

	var u: float = clampf(_cin_shot_elapsed / maxf(_cin_shot_duration, 0.1), 0.0, 1.0)
	var s: float = _smoothstep01(u)
	var desired_pos: Vector3 = bus_pos
	var shot_fov: float = 48.0

	match _cin_shot_idx:
		0:
			# Shot 0: Far-to-Near Low Hero Approach (ahead-right 26m -> 10.5m)
			var ang0: float = deg_to_rad(lerpf(24.0, 32.0, s))
			var dist0: float = lerpf(26.0, 10.5, s)
			var h0: float = lerpf(3.2, 1.65, s)
			desired_pos = bus_pos + flat_fwd * (cos(ang0) * dist0) + flat_right * (sin(ang0) * dist0) + Vector3(0.0, h0, 0.0)
			shot_fov = lerpf(42.0, 50.0, s)
		1:
			# Shot 1: Sweeping Side Dolly Zoom-In (rear-left 22m FOV 52 -> forward-left 11.5m FOV 42)
			var ang1: float = deg_to_rad(lerpf(132.0, 48.0, s))
			var dist1: float = lerpf(22.0, 11.5, s)
			var h1: float = lerpf(3.4, 1.85, s)
			desired_pos = bus_pos + flat_fwd * (cos(ang1) * dist1) - flat_right * (sin(ang1) * dist1) + Vector3(0.0, h1, 0.0)
			shot_fov = lerpf(52.0, 42.0, s)
		2:
			# Shot 2: Roadside Flyby Pan (static roadside 24m ahead when moving, orbital dolly if stopped)
			if not _cin_flyby_initialized:
				_cin_flyby_initialized = true
				if speed_kmh >= CINEMATIC_STOPPED_KMH:
					_cin_flyby_active_static = true
					_cin_flyby_fwd_dir = flat_fwd
					var raw_anchor: Vector3 = (
						bus_pos
						+ flat_fwd * CINEMATIC_FLYBY_AHEAD_M
						+ flat_right * CINEMATIC_FLYBY_SHOULDER_M
						+ Vector3(0.0, CINEMATIC_FLYBY_HEIGHT_M, 0.0)
					)
					_cin_flyby_anchor_world = _clamp_above_ground(
						world_3d,
						raw_anchor,
						bus_pos.y + CINEMATIC_GROUND_CLEARANCE_M,
						CINEMATIC_FLYBY_HEIGHT_M
					)
				else:
					_cin_flyby_active_static = false

			if _cin_flyby_active_static:
				desired_pos = _cin_flyby_anchor_world
				var passed_m: float = (bus_pos - _cin_flyby_anchor_world).dot(_cin_flyby_fwd_dir)
				var pan_t: float = clampf((passed_m + CINEMATIC_FLYBY_AHEAD_M) / (CINEMATIC_FLYBY_AHEAD_M + CINEMATIC_FLYBY_PASS_CUT_M), 0.0, 1.0)
				shot_fov = lerpf(56.0, 38.0, pan_t)
				if not immediate and (passed_m >= CINEMATIC_FLYBY_PASS_CUT_M or desired_pos.distance_to(bus_pos) > 55.0):
					next_cinematic_shot()
					update_cinematic(cam, world_3d, bus_xf, speed_kmh, 0.0, true)
					return
			else:
				var ang2: float = deg_to_rad(lerpf(35.0, -35.0, s))
				var dist2: float = lerpf(21.0, 12.5, s)
				var h2: float = lerpf(3.2, 2.0, s)
				desired_pos = bus_pos + flat_fwd * (cos(ang2) * dist2) + flat_right * (sin(ang2) * dist2) + Vector3(0.0, h2, 0.0)
				shot_fov = lerpf(52.0, 44.0, s)
		3:
			# Shot 3: High-to-Low Rear Crane Drop (rear-right 24m Y+9m -> 11.5m Y+2.2m)
			var ang3: float = deg_to_rad(lerpf(28.0, 42.0, s))
			var dist3: float = lerpf(24.0, 11.5, s)
			var h3: float = lerpf(9.0, 2.2, s)
			desired_pos = bus_pos - flat_fwd * (cos(ang3) * dist3) + flat_right * (sin(ang3) * dist3) + Vector3(0.0, h3, 0.0)
			shot_fov = lerpf(46.0, 52.0, s)
		_:
			# Shot 4: Low Front-Left Wheel-to-Roof Reveal (10m low -> 19m 3/4 wide)
			var ang4: float = deg_to_rad(lerpf(62.0, 34.0, s))
			var dist4: float = lerpf(10.0, 19.0, s)
			var h4: float = lerpf(1.05, 4.4, s)
			desired_pos = bus_pos + flat_fwd * (cos(ang4) * dist4) - flat_right * (sin(ang4) * dist4) + Vector3(0.0, h4, 0.0)
			shot_fov = lerpf(54.0, 45.0, s)

	desired_pos = _clamp_above_ground(world_3d, desired_pos, bus_pos.y + CINEMATIC_GROUND_CLEARANCE_M, CINEMATIC_GROUND_CLEARANCE_M)
	var safe_pos: Vector3 = _solve_camera_spring(world_3d, bus_center, desired_pos, SPRING_MARGIN_M)
	safe_pos = _clamp_above_ground(world_3d, safe_pos, bus_pos.y + CINEMATIC_GROUND_CLEARANCE_M, CINEMATIC_GROUND_CLEARANCE_M)
	safe_pos = _guard_outside_bus_hull(safe_pos, bus_xf, bus_pos.y + CINEMATIC_GROUND_CLEARANCE_M)

	var cin_focus: Vector3 = _cin_focus_world
	if _shake_amp > 0.001:
		var shake_w: Vector3 = bus_basis * (_shake_local_offset * 0.65)
		safe_pos = _guard_outside_bus_hull(safe_pos + shake_w, bus_xf, bus_pos.y + CINEMATIC_GROUND_CLEARANCE_M)
		cin_focus += shake_w * 0.35

	cam.fov = shot_fov
	cam.near = EXTERIOR_NEAR_M
	_safe_look_at(cam, safe_pos, cin_focus, Vector3.UP)


func cleanup() -> void:
	_cam_ray_query = null
	_chase_initialized = false
	_cin_flyby_initialized = false
	_cin_focus_initialized = false
	reset_shake()


func _get_shot_duration(idx: int) -> float:
	match idx:
		0:
			return 5.8
		1:
			return 5.6
		2:
			return 6.2
		3:
			return 5.5
		_:
			return 5.4


func _extract_flat_forward(bus_basis: Basis) -> Vector3:
	var bus_fwd: Vector3 = -bus_basis.z
	var flat := Vector3(bus_fwd.x, 0.0, bus_fwd.z)
	if flat.length_squared() < 0.0001:
		return Vector3.FORWARD
	return flat.normalized()


func _smoothstep01(t: float) -> float:
	var c: float = clampf(t, 0.0, 1.0)
	return c * c * (3.0 - 2.0 * c)


func _solve_camera_spring(world_3d: World3D, from_world: Vector3, desired_world: Vector3, margin_m: float) -> Vector3:
	if _cam_ray_query == null or world_3d == null:
		return desired_world
	var space_state: PhysicsDirectSpaceState3D = world_3d.direct_space_state
	if space_state == null:
		return desired_world
	var span: Vector3 = desired_world - from_world
	if span.length_squared() < 0.0004:
		return desired_world
	_cam_ray_query.collision_mask = GameConstants.MASK_CAMERA_SPRING
	_cam_ray_query.from = from_world
	_cam_ray_query.to = desired_world
	var hit: Dictionary = space_state.intersect_ray(_cam_ray_query)
	if hit.is_empty():
		return desired_world
	var hit_pos: Vector3 = hit["position"] as Vector3
	var hit_nrm: Vector3 = hit["normal"] as Vector3
	var to_dir: Vector3 = span.normalized()
	return hit_pos - to_dir * margin_m + hit_nrm * 0.14


func _clamp_above_ground(world_3d: World3D, pos: Vector3, fallback_min_y: float, clearance_m: float) -> Vector3:
	var min_y: float = fallback_min_y
	if _cam_ray_query != null and world_3d != null:
		var space_state: PhysicsDirectSpaceState3D = world_3d.direct_space_state
		if space_state != null:
			_cam_ray_query.collision_mask = GameConstants.LAYER_ROAD_TERRAIN
			_cam_ray_query.from = Vector3(pos.x, pos.y + 4.0, pos.z)
			_cam_ray_query.to = Vector3(pos.x, pos.y - 12.0, pos.z)
			var hit: Dictionary = space_state.intersect_ray(_cam_ray_query)
			_cam_ray_query.collision_mask = GameConstants.MASK_CAMERA_SPRING
			if not hit.is_empty():
				var hit_pos: Vector3 = hit["position"] as Vector3
				min_y = hit_pos.y + clearance_m
	if pos.y < min_y:
		return Vector3(pos.x, min_y, pos.z)
	return pos


func _guard_outside_bus_hull(pos_world: Vector3, bus_xf: Transform3D, floor_min_y: float) -> Vector3:
	var out_pos: Vector3 = pos_world
	if out_pos.y < floor_min_y:
		out_pos.y = floor_min_y
	var loc: Vector3 = bus_xf.affine_inverse() * out_pos
	if absf(loc.x) < 1.50 and loc.y > -0.10 and loc.y < 3.80 and loc.z > -6.30 and loc.z < 6.40:
		out_pos.y = maxf(out_pos.y, bus_xf.origin.y + 4.05)
	return out_pos


func _safe_look_at(cam: Camera3D, pos: Vector3, target: Vector3, up_vec: Vector3) -> void:
	cam.global_position = pos
	var diff: Vector3 = target - pos
	if diff.length_squared() < 0.0001:
		return
	var dir: Vector3 = diff.normalized()
	var safe_up: Vector3 = up_vec.normalized() if up_vec.length_squared() > 0.0001 else Vector3.UP
	if absf(dir.dot(safe_up)) > 0.995:
		safe_up = Vector3.FORWARD if absf(dir.dot(Vector3.FORWARD)) < 0.95 else Vector3.RIGHT
	cam.look_at(target, safe_up)
