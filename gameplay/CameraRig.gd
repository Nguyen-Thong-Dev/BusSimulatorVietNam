class_name CameraRig
extends Node3D

# Heavy-Coach 5-Mode Camera Rig, 1P Air-Ride Seat Suspension, Smart Dual Mirrors
# & Anti-Clip Spring Raycast Controller (v0.1.15 — vn_bluesky_45 BlueSky 45 Touring)

const MIRROR_VP_SIZE: Vector2i = Vector2i(256, 384)
const MIRROR_VP_SIZE_MOBILE_OPT: Vector2i = Vector2i(192, 384)
const MIRROR_FAR_M: float = 210.0
const MIRROR_NEAR_M: float = 0.25

const COCKPIT_NEAR_M: float = 0.06
const EXTERIOR_NEAR_M: float = 0.15
const MAIN_FAR_M: float = 1800.0

const CHASE_3P_DIST_M: float = 14.5
const CHASE_3P_HEIGHT_M: float = 4.6
const CHASE_FAR_DIST_M: float = 20.5
const CHASE_FAR_HEIGHT_M: float = 6.2
const ORBIT_DEFAULT_DIST_M: float = 15.2
const ORBIT_MIN_DIST_M: float = 8.5
const ORBIT_MAX_DIST_M: float = 26.0
const SPRING_MARGIN_M: float = 0.45

const QUICK_LOOK_RIGHT_YAW_DEG: float = -42.0
const QUICK_LOOK_LEFT_YAW_DEG: float = 36.0
const LOOK_DRAG_SENS_DEG_PER_PX: float = 0.18
const ORBIT_DRAG_SENS_RAD_PER_PX: float = 0.0055

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")

const CAMERA_MODE_IDS: Array[String] = [
	"COCKPIT_1P",
	"CHASE_3P",
	"CHASE_FAR",
	"ORBIT_CINEMATIC",
	"REVERSE_CAM",
]

var _physics: _VehiclePhysicsScript = null
var _main_camera: Camera3D = null
var _cam_ray_query: PhysicsRayQueryParameters3D = null

# --- Configured Optics (Read dynamically from Anchor_CockpitEye extras + data/buses.json) ---
var _cockpit_eye_local: Vector3 = Vector3(-0.64, 2.14, -4.18)
var _cockpit_fov_deg: float = 52.0
var _base_pitch_deg: float = -14.0
var _base_yaw_deg: float = -2.0

var _mirror_l_local_pos: Vector3 = Vector3(-1.42, 2.32, -5.54)
var _mirror_l_yaw_deg: float = 171.2
var _mirror_r_local_pos: Vector3 = Vector3(1.385, 2.34, -6.00)
var _mirror_r_yaw_deg: float = -170.5
var _mirror_pitch_deg: float = -5.5
var _mirror_fov_deg: float = 44.0
var _reverse_cam_local: Vector3 = Vector3(0.0, 3.12, 6.26)

# --- Camera Mode & Interactive Look State ---
var _camera_mode: int = GameConstants.CameraMode.COCKPIT_1P
var _quick_look_dir: int = 0
var _look_yaw_deg: float = 0.0
var _look_pitch_deg: float = 0.0
var _target_look_yaw_deg: float = 0.0
var _target_look_pitch_deg: float = 0.0

# 1P Air-Ride Driver Seat Spring-Damper
var _seat_heave_m: float = 0.0
var _seat_heave_vel: float = 0.0
var _seat_roll_deg: float = 0.0
var _seat_pitch_deg: float = 0.0

# 3P Chase & Orbit State (Default orbit: Hero Front-Right 3/4 showcasing nose, Door_Front & R1..R3)
var _chase_yaw_rad: float = 0.0
var _chase_pivot_y: float = 2.35
var _chase_dist_offset_m: float = 0.0
var _chase_initialized: bool = false
var _orbit_yaw_rad: float = deg_to_rad(138.0)
var _orbit_pitch_rad: float = deg_to_rad(12.0)
var _orbit_dist_m: float = ORBIT_DEFAULT_DIST_M

# --- Dual Mirror SubViewports, Stripped Mirror Environment & Smart Right-Mirror Gating ---
var _mirrors_enabled: bool = true
var _right_pip_enabled: bool = false
var _mirror_vp_size: Vector2i = MIRROR_VP_SIZE
var _mirror_env: Environment = null
var _mirror_vp_l: SubViewport = null
var _mirror_vp_r: SubViewport = null
var _mirror_cam_l: Camera3D = null
var _mirror_cam_r: Camera3D = null
var _mirror_surf_l: MeshInstance3D = null
var _mirror_surf_r: MeshInstance3D = null
var _mirror_mat_l: StandardMaterial3D = null
var _mirror_mat_r: StandardMaterial3D = null
var _mirror_frame_parity: int = 0
var _right_mirror_was_active: bool = false
var _left_mirror_was_active: bool = false
var _right_mirror_rendering: bool = false


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _ready() -> void:
	_ensure_main_camera()
	_ensure_mirror_viewports()
	_init_cam_ray_query()


func _exit_tree() -> void:
	if _mirror_surf_l != null and is_instance_valid(_mirror_surf_l):
		_mirror_surf_l.set_surface_override_material(0, null)
	if _mirror_surf_r != null and is_instance_valid(_mirror_surf_r):
		_mirror_surf_r.set_surface_override_material(0, null)
	if _mirror_mat_l != null:
		_mirror_mat_l.albedo_texture = null
	if _mirror_mat_r != null:
		_mirror_mat_r.albedo_texture = null
	if _mirror_vp_l != null and is_instance_valid(_mirror_vp_l):
		_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if _mirror_vp_r != null and is_instance_valid(_mirror_vp_r):
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		_mirror_cam_l.environment = null
	if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
		_mirror_cam_r.environment = null
	_mirror_env = null
	_mirror_mat_l = null
	_mirror_mat_r = null
	_mirror_surf_l = null
	_mirror_surf_r = null
	_mirror_cam_l = null
	_mirror_cam_r = null
	_mirror_vp_l = null
	_mirror_vp_r = null
	_cam_ray_query = null
	_physics = null
	_main_camera = null


func _ensure_main_camera() -> void:
	_main_camera = get_node_or_null("MainCamera") as Camera3D
	if _main_camera == null:
		_main_camera = Camera3D.new()
		_main_camera.name = "MainCamera"
		add_child(_main_camera)
	_main_camera.cull_mask = GameConstants.VISUAL_MASK_MAIN_CAM
	_main_camera.far = MAIN_FAR_M
	_main_camera.fov = _cockpit_fov_deg
	_main_camera.near = COCKPIT_NEAR_M
	_main_camera.current = true


func _ensure_mirror_viewports() -> void:
	if _mirror_vp_l == null:
		_mirror_vp_l = _create_mirror_viewport("MirrorViewport_L", "MirrorCam_L")
		_mirror_cam_l = _mirror_vp_l.get_node("MirrorCam_L") as Camera3D
	if _mirror_vp_r == null:
		_mirror_vp_r = _create_mirror_viewport("MirrorViewport_R", "MirrorCam_R")
		_mirror_cam_r = _mirror_vp_r.get_node("MirrorCam_R") as Camera3D
	if _mirror_env != null:
		if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
			_mirror_cam_l.environment = _mirror_env
		if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
			_mirror_cam_r.environment = _mirror_env


func _create_mirror_viewport(vp_name: String, cam_name: String) -> SubViewport:
	var vp := SubViewport.new()
	vp.name = vp_name
	vp.size = _mirror_vp_size
	vp.positional_shadow_atlas_size = 0
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.use_hdr_2d = false
	vp.transparent_bg = false
	vp.handle_input_locally = false
	vp.gui_disable_input = true
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(vp)

	var cam := Camera3D.new()
	cam.name = cam_name
	cam.cull_mask = GameConstants.VISUAL_MASK_MIRROR_CAM
	cam.fov = _mirror_fov_deg
	cam.near = MIRROR_NEAR_M
	cam.far = MIRROR_FAR_M
	cam.current = true
	vp.add_child(cam)
	return vp


func _init_cam_ray_query() -> void:
	_cam_ray_query = PhysicsRayQueryParameters3D.new()
	_cam_ray_query.collision_mask = GameConstants.MASK_CAMERA_SPRING
	_cam_ray_query.collide_with_areas = false
	_cam_ray_query.collide_with_bodies = true
	if _physics != null:
		_cam_ray_query.exclude = [_physics.get_rid()]


func setup(physics: _VehiclePhysicsScript, bus_visual: Node3D, bus_data: Dictionary) -> void:
	_physics = physics
	_ensure_main_camera()
	_ensure_mirror_viewports()
	_init_cam_ray_query()

	# Read fallback optics from data/buses.json
	var optics: Variant = bus_data.get("optics", null)
	if optics is Dictionary:
		var opt: Dictionary = optics as Dictionary
		_cockpit_eye_local = _as_vec3(opt.get("cockpit_eye"), _cockpit_eye_local)
		_cockpit_fov_deg = float(opt.get("fov_deg", _cockpit_fov_deg))
		_base_pitch_deg = float(opt.get("pitch_deg", _base_pitch_deg))
		_base_yaw_deg = float(opt.get("yaw_deg", _base_yaw_deg))
		_mirror_l_local_pos = _as_vec3(opt.get("mirror_l_pos"), _mirror_l_local_pos)
		_mirror_l_yaw_deg = float(opt.get("mirror_l_yaw", _mirror_l_yaw_deg))
		_mirror_r_local_pos = _as_vec3(opt.get("mirror_r_pos"), _mirror_r_local_pos)
		_mirror_r_yaw_deg = float(opt.get("mirror_r_yaw", _mirror_r_yaw_deg))
		_mirror_pitch_deg = float(opt.get("mirror_pitch", _mirror_pitch_deg))
		_mirror_fov_deg = float(opt.get("mirror_fov", _mirror_fov_deg))
		_reverse_cam_local = _as_vec3(opt.get("reverse_cam"), _reverse_cam_local)

	# Automatically override eye position & FOV/Pitch/Yaw from Anchor_CockpitEye node + GLB extras
	if bus_visual != null:
		var anchor: Node3D = bus_visual.find_child("Anchor_CockpitEye", true, false) as Node3D
		if anchor != null:
			_cockpit_eye_local = _compute_local_pos_in_root(anchor, bus_visual)
			_cockpit_fov_deg = _read_node_extra_float(anchor, "fov_deg", _cockpit_fov_deg)
			_base_pitch_deg = _read_node_extra_float(anchor, "pitch_deg", _base_pitch_deg)
			_base_yaw_deg = _read_node_extra_float(anchor, "yaw_deg", _base_yaw_deg)

		_bind_mirror_surfaces(bus_visual)

	if _mirror_cam_l != null:
		_mirror_cam_l.fov = _mirror_fov_deg
	if _mirror_cam_r != null:
		_mirror_cam_r.fov = _mirror_fov_deg

	if ProfileState != null:
		_mirrors_enabled = ProfileState.mirrors_enabled
		_right_pip_enabled = ProfileState.right_pip_mirror_enabled
		apply_graphics_quality(ProfileState.graphics_quality)
	else:
		apply_graphics_quality("high")

	_chase_initialized = false
	_left_mirror_was_active = false
	_right_mirror_was_active = false
	sync_immediate()


func _bind_mirror_surfaces(bus_visual: Node3D) -> void:
	_mirror_surf_l = bus_visual.find_child("MirrorSurface_L", true, false) as MeshInstance3D
	_mirror_surf_r = bus_visual.find_child("MirrorSurface_R", true, false) as MeshInstance3D

	if _mirror_surf_l != null and _mirror_vp_l != null:
		_mirror_mat_l = _create_mirror_surface_material(_mirror_vp_l.get_texture())
		_mirror_surf_l.set_surface_override_material(0, _mirror_mat_l)
	if _mirror_surf_r != null and _mirror_vp_r != null:
		_mirror_mat_r = _create_mirror_surface_material(_mirror_vp_r.get_texture())
		_mirror_surf_r.set_surface_override_material(0, _mirror_mat_r)


func _create_mirror_surface_material(vp_tex: ViewportTexture) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	mat.albedo_texture = vp_tex
	# Horizontally flip mirror UVs so reflections match a real side-view mirror
	mat.uv1_scale = Vector3(-1.0, 1.0, 1.0)
	mat.uv1_offset = Vector3(1.0, 0.0, 0.0)
	return mat


# ---------------------------------------------------------------------------
# Frozen Public Camera & Mirror APIs (TECH_CONTRACTS.md Section 12.3)
# ---------------------------------------------------------------------------
func set_camera_mode(mode: int) -> void:
	var clamped: int = clampi(mode, GameConstants.CameraMode.COCKPIT_1P, GameConstants.CameraMode.REVERSE_CAM)
	_camera_mode = clamped
	_quick_look_dir = 0
	_target_look_yaw_deg = 0.0
	_target_look_pitch_deg = 0.0
	_look_yaw_deg = 0.0
	_look_pitch_deg = 0.0
	_chase_initialized = false
	if _main_camera != null:
		_main_camera.current = true
	sync_immediate()
	if EventBus != null:
		EventBus.bus_camera_mode_changed.emit(get_camera_mode_id())


func cycle_camera_mode() -> void:
	var next_mode: int = (_camera_mode + 1) % CAMERA_MODE_IDS.size()
	set_camera_mode(next_mode)


func get_camera_mode() -> int:
	return _camera_mode


func get_camera_mode_id() -> String:
	return CAMERA_MODE_IDS[clampi(_camera_mode, 0, CAMERA_MODE_IDS.size() - 1)]


func get_active_camera() -> Camera3D:
	return _main_camera


func get_cockpit_eye_local() -> Vector3:
	return _cockpit_eye_local


func get_cockpit_fov() -> float:
	return _cockpit_fov_deg


func set_quick_look(dir: int) -> void:
	var clamped_dir: int = clampi(dir, -1, 1)
	_quick_look_dir = clamped_dir
	if clamped_dir > 0:
		_target_look_yaw_deg = QUICK_LOOK_RIGHT_YAW_DEG
		_target_look_pitch_deg = 1.5
	elif clamped_dir < 0:
		_target_look_yaw_deg = QUICK_LOOK_LEFT_YAW_DEG
		_target_look_pitch_deg = 1.0
	else:
		_target_look_yaw_deg = 0.0
		_target_look_pitch_deg = 0.0
	_refresh_right_mirror_state()


func apply_look_drag(delta_px: Vector2) -> void:
	if _camera_mode == GameConstants.CameraMode.COCKPIT_1P:
		_quick_look_dir = 0
		_target_look_yaw_deg = clampf(_target_look_yaw_deg - delta_px.x * LOOK_DRAG_SENS_DEG_PER_PX, -72.0, 68.0)
		_target_look_pitch_deg = clampf(_target_look_pitch_deg - delta_px.y * LOOK_DRAG_SENS_DEG_PER_PX, -24.0, 28.0)
		_look_yaw_deg = _target_look_yaw_deg
		_look_pitch_deg = _target_look_pitch_deg
		_refresh_right_mirror_state()
	elif _camera_mode == GameConstants.CameraMode.ORBIT_CINEMATIC:
		_orbit_yaw_rad = wrapf(_orbit_yaw_rad - delta_px.x * ORBIT_DRAG_SENS_RAD_PER_PX, -PI, PI)
		_orbit_pitch_rad = clampf(_orbit_pitch_rad + delta_px.y * ORBIT_DRAG_SENS_RAD_PER_PX, deg_to_rad(4.0), deg_to_rad(55.0))


func apply_orbit_zoom(delta_dist: float) -> void:
	_orbit_dist_m = clampf(_orbit_dist_m + delta_dist, ORBIT_MIN_DIST_M, ORBIT_MAX_DIST_M)


func set_mirrors_enabled(enabled: bool) -> void:
	_mirrors_enabled = enabled
	_refresh_right_mirror_state()
	if not _mirrors_enabled:
		if _mirror_vp_l != null:
			_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if _mirror_vp_r != null:
			_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_left_mirror_was_active = false
		_right_mirror_was_active = false


func set_right_pip_enabled(enabled: bool) -> void:
	_right_pip_enabled = enabled
	_refresh_right_mirror_state()


func set_mirror_environment(env: Environment) -> void:
	_mirror_env = env
	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		_mirror_cam_l.environment = _mirror_env
	if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
		_mirror_cam_r.environment = _mirror_env


func apply_graphics_quality(quality: String) -> void:
	var clean_q: String = quality.strip_edges().to_lower()
	var target_size: Vector2i = (
		MIRROR_VP_SIZE_MOBILE_OPT
		if (OS.has_feature("mobile") and clean_q in ["low", "medium"])
		else MIRROR_VP_SIZE
	)
	_mirror_vp_size = target_size
	if _mirror_vp_l != null and is_instance_valid(_mirror_vp_l):
		if _mirror_vp_l.size != target_size:
			_mirror_vp_l.size = target_size
			_left_mirror_was_active = false
		_mirror_vp_l.positional_shadow_atlas_size = 0
		_mirror_vp_l.msaa_3d = Viewport.MSAA_DISABLED
	if _mirror_vp_r != null and is_instance_valid(_mirror_vp_r):
		if _mirror_vp_r.size != target_size:
			_mirror_vp_r.size = target_size
			_right_mirror_was_active = false
		_mirror_vp_r.positional_shadow_atlas_size = 0
		_mirror_vp_r.msaa_3d = Viewport.MSAA_DISABLED


func get_mirror_viewport_size() -> Vector2i:
	if _mirror_vp_l != null and is_instance_valid(_mirror_vp_l):
		return _mirror_vp_l.size
	return _mirror_vp_size


func get_right_mirror_texture() -> Texture2D:
	return _mirror_vp_r.get_texture() if _mirror_vp_r != null else null


func is_right_mirror_rendering() -> bool:
	return _right_mirror_rendering


func sync_immediate() -> void:
	if _physics == null or _main_camera == null:
		return
	_chase_initialized = false
	_update_main_camera(0.016, true)
	_update_mirrors(true)


# ---------------------------------------------------------------------------
# Per-Frame Camera & Smart Mirror Update
# ---------------------------------------------------------------------------
func _process(delta: float) -> void:
	if _physics == null or _main_camera == null:
		return
	var dt: float = clampf(delta, 0.0001, 0.05)
	_update_main_camera(dt, false)
	_update_mirrors(false)


func _update_main_camera(dt: float, immediate: bool) -> void:
	var bus_xf: Transform3D = _physics.global_transform
	var bus_basis: Basis = bus_xf.basis
	var bus_pos: Vector3 = bus_xf.origin

	match _camera_mode:
		GameConstants.CameraMode.COCKPIT_1P:
			_update_cockpit_1p(bus_xf, bus_basis, dt, immediate)
		GameConstants.CameraMode.CHASE_3P:
			_update_chase_camera(bus_pos, bus_basis, CHASE_3P_DIST_M, CHASE_3P_HEIGHT_M, dt, immediate)
		GameConstants.CameraMode.CHASE_FAR:
			_update_chase_camera(bus_pos, bus_basis, CHASE_FAR_DIST_M, CHASE_FAR_HEIGHT_M, dt, immediate)
		GameConstants.CameraMode.ORBIT_CINEMATIC:
			_update_orbit_camera(bus_pos)
		GameConstants.CameraMode.REVERSE_CAM:
			_update_reverse_camera(bus_xf, bus_basis)


func _update_cockpit_1p(bus_xf: Transform3D, bus_basis: Basis, dt: float, immediate: bool) -> void:
	if immediate:
		_look_yaw_deg = _target_look_yaw_deg
		_look_pitch_deg = _target_look_pitch_deg
	else:
		var look_k: float = clampf(dt * 12.0, 0.0, 1.0)
		_look_yaw_deg = lerpf(_look_yaw_deg, _target_look_yaw_deg, look_k)
		_look_pitch_deg = lerpf(_look_pitch_deg, _target_look_pitch_deg, look_k)

	# 1P Air-Ride Driver Seat (~1.45 Hz pneumatic heave + gravity-aligned inertial G pitch/sway)
	var seat_on: bool = true if ProfileState == null else ProfileState.cockpit_seat_suspension
	if seat_on and not immediate:
		var tel: Dictionary = _physics.get_telemetry_snapshot()
		var vert_acc: float = float(tel.get("vertical_accel_mps2", 0.0))
		var g_lon: float = float(tel.get("g_lon", 0.0))
		var g_lat: float = float(tel.get("g_lat", 0.0))
		# Soft pneumatic driver seat oscillator (~1.45 Hz: k=83.0, c=11.5, vertical clamp +-0.055m)
		var seat_acc: float = -vert_acc * 0.14 - 83.0 * _seat_heave_m - 11.5 * _seat_heave_vel
		_seat_heave_vel += seat_acc * dt
		_seat_heave_m = clampf(_seat_heave_m + _seat_heave_vel * dt, -0.055, 0.055)
		# Subtle gravity-aligned inertial pitch (leans gently forward on brake, back on launch/shift) & lateral G sway
		var g_alpha: float = clampf(dt * 5.5, 0.0, 1.0)
		var target_pitch_deg: float = clampf(g_lon * 3.8, -2.2, 2.2)
		var target_roll_deg: float = clampf(g_lat * 3.6, -1.8, 1.8)
		_seat_pitch_deg = lerpf(_seat_pitch_deg, target_pitch_deg, g_alpha)
		_seat_roll_deg = lerpf(_seat_roll_deg, target_roll_deg, g_alpha)
	else:
		_seat_heave_m = 0.0
		_seat_heave_vel = 0.0
		_seat_roll_deg = 0.0
		_seat_pitch_deg = 0.0

	var eye_local: Vector3 = _cockpit_eye_local + Vector3(0.0, _seat_heave_m, 0.0)
	var yaw_rad: float = deg_to_rad(_base_yaw_deg + _look_yaw_deg)
	var pitch_rad: float = deg_to_rad(_base_pitch_deg + _look_pitch_deg + _seat_pitch_deg)
	var roll_rad: float = deg_to_rad(_seat_roll_deg)

	_main_camera.fov = _cockpit_fov_deg
	_main_camera.near = COCKPIT_NEAR_M
	_main_camera.global_position = bus_xf * eye_local
	_main_camera.global_basis = bus_basis * Basis(Vector3.UP, yaw_rad) * Basis(Vector3.RIGHT, pitch_rad) * Basis(Vector3.BACK, roll_rad)


func _update_chase_camera(
	bus_pos: Vector3,
	bus_basis: Basis,
	dist_m: float,
	height_m: float,
	dt: float,
	immediate: bool
) -> void:
	var bus_fwd: Vector3 = -bus_basis.z
	var flat_fwd := Vector3(bus_fwd.x, 0.0, bus_fwd.z)
	if flat_fwd.length_squared() < 0.0001:
		flat_fwd = Vector3.FORWARD
	flat_fwd = flat_fwd.normalized()

	var target_yaw: float = atan2(-flat_fwd.x, -flat_fwd.z)
	var target_pivot_y: float = bus_pos.y + 2.35
	if not _chase_initialized or immediate:
		_chase_yaw_rad = target_yaw
		_chase_pivot_y = target_pivot_y
		_chase_dist_offset_m = 0.0
		_chase_initialized = true
	else:
		_chase_yaw_rad = lerp_angle(_chase_yaw_rad, target_yaw, clampf(dt * 4.5, 0.0, 1.0))
		_chase_pivot_y = lerpf(_chase_pivot_y, target_pivot_y, clampf(dt * 7.5, 0.0, 1.0))
		_chase_pivot_y = clampf(_chase_pivot_y, target_pivot_y - 0.65, target_pivot_y + 0.65)
		var tel: Dictionary = _physics.get_telemetry_snapshot()
		var g_lon: float = float(tel.get("g_lon", 0.0))
		var target_dist_off: float = clampf(g_lon * 1.45, -0.65, 0.65)
		_chase_dist_offset_m = lerpf(_chase_dist_offset_m, target_dist_off, clampf(dt * 4.5, 0.0, 1.0))

	var back_dir := Vector3(sin(_chase_yaw_rad), 0.0, cos(_chase_yaw_rad))
	var pivot_world := Vector3(bus_pos.x, _chase_pivot_y, bus_pos.z)
	var eff_dist_m: float = dist_m + _chase_dist_offset_m
	var desired_pos: Vector3 = pivot_world + back_dir * eff_dist_m + Vector3(0.0, height_m - 2.35, 0.0)
	var safe_pos: Vector3 = _solve_camera_spring(pivot_world, desired_pos)

	_main_camera.fov = 60.0
	_main_camera.near = EXTERIOR_NEAR_M
	_main_camera.global_position = safe_pos
	_main_camera.look_at(pivot_world - back_dir * 4.5, Vector3.UP)


func _update_orbit_camera(bus_pos: Vector3) -> void:
	var pivot_world: Vector3 = bus_pos + Vector3(0.0, 1.85, 0.0)
	var cos_p: float = cos(_orbit_pitch_rad)
	var offset := Vector3(
		sin(_orbit_yaw_rad) * cos_p * _orbit_dist_m,
		sin(_orbit_pitch_rad) * _orbit_dist_m,
		cos(_orbit_yaw_rad) * cos_p * _orbit_dist_m
	)
	var desired_pos: Vector3 = pivot_world + offset
	var safe_pos: Vector3 = _solve_camera_spring(pivot_world, desired_pos)

	_main_camera.fov = 54.0
	_main_camera.near = EXTERIOR_NEAR_M
	_main_camera.global_position = safe_pos
	_main_camera.look_at(pivot_world, Vector3.UP)


func _update_reverse_camera(bus_xf: Transform3D, bus_basis: Basis) -> void:
	_main_camera.fov = 78.0
	_main_camera.near = 0.10
	_main_camera.global_position = bus_xf * _reverse_cam_local
	_main_camera.global_basis = bus_basis * Basis(Vector3.UP, PI) * Basis(Vector3.RIGHT, deg_to_rad(-28.0))


func _solve_camera_spring(from_world: Vector3, desired_world: Vector3) -> Vector3:
	if _cam_ray_query == null or get_world_3d() == null:
		return desired_world
	var space_state: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	if space_state == null:
		return desired_world
	_cam_ray_query.from = from_world
	_cam_ray_query.to = desired_world
	var hit: Dictionary = space_state.intersect_ray(_cam_ray_query)
	if hit.is_empty():
		return desired_world
	var hit_pos: Vector3 = hit["position"] as Vector3
	var hit_nrm: Vector3 = hit["normal"] as Vector3
	var to_dir: Vector3 = (desired_world - from_world).normalized()
	return hit_pos - to_dir * SPRING_MARGIN_M + hit_nrm * 0.12


func _should_render_left_mirror() -> bool:
	return _mirrors_enabled and _camera_mode == GameConstants.CameraMode.COCKPIT_1P


func _should_render_right_mirror() -> bool:
	if not _mirrors_enabled or _camera_mode != GameConstants.CameraMode.COCKPIT_1P:
		return false
	if _right_pip_enabled:
		return true
	# Smart Right Mirror GPU Optimization:
	# Pause MirrorViewport_R at resting 1P forward look (|look_yaw_deg| < 8.0),
	# immediately waking up when glancing right or when Right PiP Mirror is enabled!
	if _quick_look_dir > 0:
		return true
	if _look_yaw_deg <= -8.0 or _target_look_yaw_deg <= -8.0:
		return true
	return false


func _refresh_right_mirror_state() -> void:
	_right_mirror_rendering = _should_render_right_mirror()
	if not _right_mirror_rendering and _mirror_vp_r != null:
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_right_mirror_was_active = false


func _update_mirrors(force_immediate: bool) -> void:
	if _physics == null:
		return

	var left_active: bool = _should_render_left_mirror()
	var right_active: bool = _should_render_right_mirror()
	_right_mirror_rendering = right_active

	var bus_xf: Transform3D = _physics.global_transform
	var bus_basis: Basis = bus_xf.basis
	_mirror_frame_parity = (_mirror_frame_parity + 1) & 1

	# Left Mirror SubViewport
	if _mirror_vp_l != null and _mirror_cam_l != null:
		if left_active:
			_mirror_cam_l.global_position = bus_xf * _mirror_l_local_pos
			_mirror_cam_l.global_basis = bus_basis * Basis(Vector3.UP, deg_to_rad(_mirror_l_yaw_deg)) * Basis(Vector3.RIGHT, deg_to_rad(_mirror_pitch_deg))
			if force_immediate or not _left_mirror_was_active or _mirror_frame_parity == 0:
				_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_ONCE
			_left_mirror_was_active = true
		else:
			if _left_mirror_was_active:
				_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
				_left_mirror_was_active = false

	# Right Mirror SubViewport (Smart pause when resting forward & Right PiP OFF)
	if _mirror_vp_r != null and _mirror_cam_r != null:
		if right_active:
			_mirror_cam_r.global_position = bus_xf * _mirror_r_local_pos
			_mirror_cam_r.global_basis = bus_basis * Basis(Vector3.UP, deg_to_rad(_mirror_r_yaw_deg)) * Basis(Vector3.RIGHT, deg_to_rad(_mirror_pitch_deg))
			if force_immediate or not _right_mirror_was_active or _mirror_frame_parity == 1:
				_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_ONCE
			_right_mirror_was_active = true
		else:
			if _right_mirror_was_active:
				_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
				_right_mirror_was_active = false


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
