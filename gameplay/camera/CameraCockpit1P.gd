extends RefCounted

# 1P Cockpit Optics, Anchor_CockpitEye Extras Parser, Custom Seat View Offsets
# & Expressive Air-Ride Driver Seat Spring-Damper (~1.42 Hz) (v0.1.19)

const COCKPIT_NEAR_M: float = 0.06
const SEAT_HEAVE_SPRING_K: float = 80.0
const SEAT_HEAVE_DAMP_C: float = 9.5
const SEAT_HEAVE_ACCEL_GAIN: float = 0.20
const SEAT_HEAVE_MAX_M: float = 0.070
const SEAT_PITCH_MAX_DEG: float = 2.6
const SEAT_ROLL_MAX_DEG: float = 2.1

# Ergonomic collision jolt bounds (max ~3.4cm / <= 2.2 deg roll/pitch, ~0.35s decay)
const SHAKE_DURATION_SEC: float = 0.36
const SHAKE_DECAY_TAU_SEC: float = 0.125
const SHAKE_MAX_X_M: float = 0.021
const SHAKE_MAX_Y_M: float = 0.017
const SHAKE_MAX_Z_M: float = 0.020
const SHAKE_MAX_PITCH_DEG: float = 1.45
const SHAKE_MAX_ROLL_DEG: float = 1.60

# Base 1P optics read from Anchor_CockpitEye extras / data/buses.json
var _cockpit_eye_local: Vector3 = Vector3(-0.64, 2.14, -4.18)
var _cockpit_fov_deg: float = 52.0
var _base_pitch_deg: float = -14.0
var _base_yaw_deg: float = -2.0

# Custom 1P seat offsets synced from ProfileState
var _seat_off_x_m: float = 0.0
var _seat_off_y_m: float = 0.0
var _seat_off_z_m: float = 0.0
var _seat_off_pitch_deg: float = 0.0
var _seat_custom_fov_deg: float = 52.0

# 1P Air-Ride Driver Seat spring-damper state
var _seat_heave_m: float = 0.0
var _seat_heave_vel: float = 0.0
var _seat_roll_deg: float = 0.0
var _seat_pitch_deg: float = 0.0

# Damped collision camera shake state
var _shake_amp: float = 0.0
var _shake_time: float = 0.0
var _shake_sign: float = 1.0
var _shake_offset: Vector3 = Vector3.ZERO
var _shake_pitch_deg: float = 0.0
var _shake_roll_deg: float = 0.0


func configure(bus_visual: Node3D, opt: Dictionary) -> void:
	if not opt.is_empty():
		_cockpit_eye_local = _as_vec3(opt.get("cockpit_eye"), _cockpit_eye_local)
		_cockpit_fov_deg = float(opt.get("fov_deg", _cockpit_fov_deg))
		_base_pitch_deg = float(opt.get("pitch_deg", _base_pitch_deg))
		_base_yaw_deg = float(opt.get("yaw_deg", _base_yaw_deg))

	if bus_visual != null:
		var anchor: Node3D = bus_visual.find_child("Anchor_CockpitEye", true, false) as Node3D
		if anchor != null:
			_cockpit_eye_local = _compute_local_pos_in_root(anchor, bus_visual)
			_cockpit_fov_deg = _read_node_extra_float(anchor, "fov_deg", _cockpit_fov_deg)
			_base_pitch_deg = _read_node_extra_float(anchor, "pitch_deg", _base_pitch_deg)
			_base_yaw_deg = _read_node_extra_float(anchor, "yaw_deg", _base_yaw_deg)

	reset_suspension()
	reset_shake()
	sync_profile_offsets()


func sync_profile_offsets() -> void:
	if ProfileState == null:
		_seat_off_x_m = 0.0
		_seat_off_y_m = 0.0
		_seat_off_z_m = 0.0
		_seat_off_pitch_deg = 0.0
		_seat_custom_fov_deg = _cockpit_fov_deg
		return
	_seat_off_x_m = clampf(ProfileState.seat_offset_x_m, -GameConstants.SEAT_OFFSET_X_MAX_M, GameConstants.SEAT_OFFSET_X_MAX_M)
	_seat_off_y_m = clampf(ProfileState.seat_offset_y_m, -GameConstants.SEAT_OFFSET_Y_MAX_M, GameConstants.SEAT_OFFSET_Y_MAX_M)
	_seat_off_z_m = clampf(ProfileState.seat_offset_z_m, -GameConstants.SEAT_OFFSET_Z_MAX_M, GameConstants.SEAT_OFFSET_Z_MAX_M)
	_seat_off_pitch_deg = clampf(ProfileState.seat_pitch_offset_deg, -GameConstants.SEAT_PITCH_OFFSET_MAX_DEG, GameConstants.SEAT_PITCH_OFFSET_MAX_DEG)
	_seat_custom_fov_deg = clampf(ProfileState.seat_fov_deg, GameConstants.SEAT_FOV_MIN_DEG, GameConstants.SEAT_FOV_MAX_DEG)


func get_base_eye_local() -> Vector3:
	return _cockpit_eye_local


func get_base_fov_deg() -> float:
	return _cockpit_fov_deg


func get_effective_eye_local() -> Vector3:
	sync_profile_offsets()
	return _cockpit_eye_local + Vector3(_seat_off_x_m, _seat_off_y_m, _seat_off_z_m)


func get_effective_fov_deg() -> float:
	sync_profile_offsets()
	return _seat_custom_fov_deg


func get_seat_pitch_offset_deg() -> float:
	sync_profile_offsets()
	return _seat_off_pitch_deg


func reset_suspension() -> void:
	_seat_heave_m = 0.0
	_seat_heave_vel = 0.0
	_seat_roll_deg = 0.0
	_seat_pitch_deg = 0.0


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
	_shake_offset = Vector3.ZERO
	_shake_pitch_deg = 0.0
	_shake_roll_deg = 0.0


func is_shake_active() -> bool:
	return _shake_amp > 0.001


func _eval_shake() -> void:
	if _shake_amp <= 0.001 or _shake_time >= SHAKE_DURATION_SEC:
		reset_shake()
		return
	var u: float = clampf(_shake_time / SHAKE_DURATION_SEC, 0.0, 1.0)
	var env: float = _shake_amp * exp(-_shake_time / SHAKE_DECAY_TAU_SEC) * (1.0 - u)
	var t: float = _shake_time
	var sgn: float = _shake_sign
	_shake_offset = Vector3(
		cos(t * 34.0) * sgn * SHAKE_MAX_X_M,
		sin(t * 46.0 + 0.45) * SHAKE_MAX_Y_M,
		cos(t * 25.0 + 0.20) * SHAKE_MAX_Z_M
	) * env
	_shake_pitch_deg = cos(t * 30.0 + 0.25) * SHAKE_MAX_PITCH_DEG * env
	_shake_roll_deg = cos(t * 38.0) * sgn * SHAKE_MAX_ROLL_DEG * env


func step_and_apply(
	cam: Camera3D,
	bus_xf: Transform3D,
	tel: Dictionary,
	look_yaw_deg: float,
	look_pitch_deg: float,
	dt: float,
	immediate: bool
) -> void:
	sync_profile_offsets()
	var seat_on: bool = true if ProfileState == null else ProfileState.cockpit_seat_suspension
	if seat_on and not immediate:
		var vert_acc: float = float(tel.get("vertical_accel_mps2", 0.0))
		var g_lon: float = float(tel.get("g_lon", 0.0))
		var g_lat: float = float(tel.get("g_lat", 0.0))
		var seat_acc: float = -vert_acc * SEAT_HEAVE_ACCEL_GAIN - SEAT_HEAVE_SPRING_K * _seat_heave_m - SEAT_HEAVE_DAMP_C * _seat_heave_vel
		_seat_heave_vel += seat_acc * dt
		_seat_heave_m = clampf(_seat_heave_m + _seat_heave_vel * dt, -SEAT_HEAVE_MAX_M, SEAT_HEAVE_MAX_M)
		var g_alpha: float = clampf(dt * 6.0, 0.0, 1.0)
		var target_pitch_deg: float = clampf(g_lon * 4.4 - _seat_heave_vel * 2.2, -SEAT_PITCH_MAX_DEG, SEAT_PITCH_MAX_DEG)
		var target_roll_deg: float = clampf(g_lat * 4.0, -SEAT_ROLL_MAX_DEG, SEAT_ROLL_MAX_DEG)
		_seat_pitch_deg = lerpf(_seat_pitch_deg, target_pitch_deg, g_alpha)
		_seat_roll_deg = lerpf(_seat_roll_deg, target_roll_deg, g_alpha)
	else:
		reset_suspension()

	apply_transform(cam, bus_xf, look_yaw_deg, look_pitch_deg)


func apply_transform(cam: Camera3D, bus_xf: Transform3D, look_yaw_deg: float, look_pitch_deg: float) -> void:
	var eye_local: Vector3 = _cockpit_eye_local + Vector3(_seat_off_x_m, _seat_off_y_m + _seat_heave_m, _seat_off_z_m) + _shake_offset
	var yaw_rad: float = deg_to_rad(_base_yaw_deg + look_yaw_deg)
	var pitch_rad: float = deg_to_rad(_base_pitch_deg + _seat_off_pitch_deg + look_pitch_deg + _seat_pitch_deg + _shake_pitch_deg)
	var roll_rad: float = deg_to_rad(_seat_roll_deg + _shake_roll_deg)

	cam.fov = _seat_custom_fov_deg
	cam.near = COCKPIT_NEAR_M
	cam.global_position = bus_xf * eye_local
	cam.global_basis = bus_xf.basis * Basis(Vector3.UP, yaw_rad) * Basis(Vector3.RIGHT, pitch_rad) * Basis(Vector3.BACK, roll_rad)


func cleanup() -> void:
	reset_suspension()
	reset_shake()


func _compute_local_pos_in_root(node: Node3D, root: Node3D) -> Vector3:
	var xf: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != root:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf.origin


func _read_node_extra_float(node: Node, key: String, fallback: float) -> float:
	if node == null:
		return fallback
	if node.has_meta(key):
		var v: Variant = node.get_meta(key)
		if typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT:
			return float(v)
	if node.has_meta("extras"):
		var ex: Variant = node.get_meta("extras")
		if ex is Dictionary and (ex as Dictionary).has(key):
			var ev: Variant = (ex as Dictionary)[key]
			if typeof(ev) == TYPE_FLOAT or typeof(ev) == TYPE_INT:
				return float(ev)
	return fallback


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
