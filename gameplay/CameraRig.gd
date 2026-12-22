class_name CameraRig
extends Node3D

# 5-Mode Sleeper Bus Camera Rig + Dual 30Hz Alternating Real 3D Rear-View Mirrors
# Calibrated 1P Cockpit & Mirror Anchors (v0.1.8 Hero Mobihome 20-VIP):
# - Driver 1P Eye Base: (-0.68, 2.28, -4.24), Pitch -8.0 deg, FOV 62.0, near 0.06
# - Mirror L Cam Mount: (-1.42, 2.32, -5.54), Yaw +171.2 deg, Pitch -5.5 deg, FOV 44.0
# - Mirror R Cam Mount: ( 1.38, 2.33, -6.32), Yaw -170.5 deg, Pitch -5.5 deg, FOV 44.0
# - Reverse Cam Mount:  ( 0.00, 3.12,  6.22)

const COCKPIT_EYE_BASE: Vector3 = Vector3(-0.68, 2.28, -4.24)
const COCKPIT_BASE_PITCH_DEG: float = -8.0
const MIRROR_L_POS: Vector3 = Vector3(-1.42, 2.32, -5.54)
const MIRROR_R_POS: Vector3 = Vector3(1.38, 2.33, -6.32)
const MIRROR_L_YAW_DEG: float = 171.2
const MIRROR_R_YAW_DEG: float = -170.5
const MIRROR_PITCH_DEG: float = -5.5
const REVERSE_CAM_POS: Vector3 = Vector3(0.0, 3.12, 6.22)

const COCKPIT_FOV: float = 62.0
const CHASE_3P_FOV: float = 62.0
const CHASE_FAR_FOV: float = 60.0
const ORBIT_FOV: float = 54.0
const REVERSE_FOV: float = 85.0
const MIRROR_FOV: float = 44.0

const CHASE_3P_DIST: float = 14.5
const CHASE_3P_HEIGHT: float = 5.2
const CHASE_FAR_DIST: float = 21.0
const CHASE_FAR_HEIGHT: float = 7.5
const ORBIT_DIST: float = 15.5
const LOOK_SENSITIVITY_RAD_PER_PX: float = 0.0042

const VehiclePhysicsScript = preload("res://gameplay/VehiclePhysics.gd")

const CAMERA_MODE_IDS: Array = [
	"COCKPIT_1P",
	"CHASE_3P",
	"CHASE_FAR",
	"ORBIT_CINEMATIC",
	"REVERSE_CAM",
]

var camera_mode: int = GameConstants.CameraMode.COCKPIT_1P

var _bus: VehiclePhysicsScript = null
var _main_camera: Camera3D = null

# --- Per-Bus Calibrated Camera Anchors & Optics (v0.1.6) ---
var _cockpit_eye_local: Vector3 = COCKPIT_EYE_BASE
var _cockpit_base_pitch_deg: float = COCKPIT_BASE_PITCH_DEG
var _cockpit_fov: float = COCKPIT_FOV
var _mirror_l_pos: Vector3 = MIRROR_L_POS
var _mirror_r_pos: Vector3 = MIRROR_R_POS
var _reverse_cam_pos: Vector3 = REVERSE_CAM_POS

# --- Dual Mirror SubViewports (256x384, alternating 30Hz, Layer 1 ONLY) ---
var _mirror_vp_l: SubViewport = null
var _mirror_vp_r: SubViewport = null
var _mirror_cam_l: Camera3D = null
var _mirror_cam_r: Camera3D = null
var _mirror_surface_l: MeshInstance3D = null
var _mirror_surface_r: MeshInstance3D = null
var _mirror_mat_l: StandardMaterial3D = null
var _mirror_mat_r: StandardMaterial3D = null
var _mirror_disabled_mat: StandardMaterial3D = null
var _mirror_frame_toggle: bool = false
var _mirror_warmup_frames: int = 2
var _last_mirror_step_frame: int = -1
var _mirrors_bound_enabled: bool = true
var _mirror_l_basis: Basis = Basis.IDENTITY
var _mirror_r_basis: Basis = Basis.IDENTITY
var _camera_spring_query: PhysicsRayQueryParameters3D = null
var _camera_exclude_rids: Array[RID] = []

# --- Look & Orbit Offsets ---
var _cockpit_look_yaw: float = 0.0
var _cockpit_look_pitch: float = 0.0
var _chase_look_yaw: float = 0.0
var _chase_look_pitch: float = 0.0
var _orbit_yaw: float = deg_to_rad(36.0)
var _orbit_pitch: float = deg_to_rad(14.0)

# --- Chase Spring Smoothing State ---
var _chase_heading_yaw: float = 0.0
var _chase_current_dist: float = CHASE_3P_DIST
var _chase_initialized: bool = false

# --- 1P Air-Ride Driver Seat Suspension Oscillator ---
var _seat_y: float = 0.0
var _seat_y_vel: float = 0.0
var _seat_roll_rad: float = 0.0
var _seat_roll_vel: float = 0.0
var _seat_pitch_rad: float = 0.0
var _seat_pitch_vel: float = 0.0
var _prev_fl_comp: float = 0.21
var _prev_fr_comp: float = 0.21
var _prev_fwd_speed: float = 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	_mirror_l_basis = Basis(Vector3.UP, deg_to_rad(MIRROR_L_YAW_DEG)) * Basis(Vector3.RIGHT, deg_to_rad(MIRROR_PITCH_DEG))
	_mirror_r_basis = Basis(Vector3.UP, deg_to_rad(MIRROR_R_YAW_DEG)) * Basis(Vector3.RIGHT, deg_to_rad(MIRROR_PITCH_DEG))
	_build_main_camera()
	_build_mirror_subviewports()


func _exit_tree() -> void:
	_camera_spring_query = null
	_camera_exclude_rids.clear()
	_mirror_surface_l = null
	_mirror_surface_r = null
	_mirror_mat_l = null
	_mirror_mat_r = null
	_mirror_disabled_mat = null
	_mirror_vp_l = null
	_mirror_vp_r = null
	_mirror_cam_l = null
	_mirror_cam_r = null
	_main_camera = null
	_bus = null


func setup(bus: VehiclePhysicsScript, bus_visual: Node3D) -> void:
	_bus = bus
	_init_camera_spring_query()
	_apply_bus_spec_optics()
	bind_mirror_surfaces(bus_visual)
	snap_to_bus()


func _init_camera_spring_query() -> void:
	_camera_exclude_rids.clear()
	if _bus != null and is_instance_valid(_bus):
		var bus_rid: RID = _bus.get_rid()
		if bus_rid.is_valid():
			_camera_exclude_rids.append(bus_rid)
	if _camera_spring_query == null:
		_camera_spring_query = PhysicsRayQueryParameters3D.new()
	_camera_spring_query.hit_from_inside = false
	_camera_spring_query.collide_with_bodies = true
	_camera_spring_query.collide_with_areas = false
	_camera_spring_query.collision_mask = GameConstants.MASK_CAMERA_SPRING
	_camera_spring_query.exclude = _camera_exclude_rids


func bind_mirror_surfaces(bus_visual: Node3D) -> void:
	_mirror_surface_l = null
	_mirror_surface_r = null
	_cockpit_eye_local = COCKPIT_EYE_BASE
	if bus_visual == null:
		return

	var eye_anchor: Node3D = bus_visual.find_child("Anchor_CockpitEye", true, false) as Node3D
	if eye_anchor != null:
		var local_pos: Vector3 = _compute_local_pos_in_root(eye_anchor, bus_visual)
		if local_pos.is_finite():
			_cockpit_eye_local = local_pos

	_mirror_surface_l = _find_mesh_by_name(bus_visual, "MirrorSurface_L")
	_mirror_surface_r = _find_mesh_by_name(bus_visual, "MirrorSurface_R")

	if _mirror_surface_l != null:
		_mirror_surface_l.layers = GameConstants.VISUAL_LAYER_MIRROR_SURFACE
		_mirror_surface_l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _mirror_surface_r != null:
		_mirror_surface_r.layers = GameConstants.VISUAL_LAYER_MIRROR_SURFACE
		_mirror_surface_r.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	_mirrors_bound_enabled = not _is_mirrors_enabled()
	_refresh_mirror_surface_materials()
	_mirror_warmup_frames = 2
	_last_mirror_step_frame = -1


func set_camera_mode(mode: int) -> void:
	var clamped: int = clampi(mode, GameConstants.CameraMode.COCKPIT_1P, GameConstants.CameraMode.REVERSE_CAM)
	if clamped == camera_mode and _chase_initialized:
		return
	camera_mode = clamped
	reset_camera_look()
	if camera_mode == GameConstants.CameraMode.COCKPIT_1P:
		_mirror_warmup_frames = 2
		_last_mirror_step_frame = -1
	elif camera_mode == GameConstants.CameraMode.CHASE_3P:
		_chase_current_dist = CHASE_3P_DIST
	elif camera_mode == GameConstants.CameraMode.CHASE_FAR:
		_chase_current_dist = CHASE_FAR_DIST
	snap_to_bus()


func get_camera_mode() -> int:
	return camera_mode


func get_camera_mode_id() -> String:
	var idx: int = clampi(camera_mode, 0, CAMERA_MODE_IDS.size() - 1)
	return CAMERA_MODE_IDS[idx]


func get_main_camera() -> Camera3D:
	return _main_camera


func get_cockpit_eye_local() -> Vector3:
	return _cockpit_eye_local


func get_cockpit_fov() -> float:
	return _cockpit_fov


func get_cockpit_base_pitch_deg() -> float:
	return _cockpit_base_pitch_deg


func get_reverse_cam_pos() -> Vector3:
	return _reverse_cam_pos


func get_mirror_l_pos() -> Vector3:
	return _mirror_l_pos


func get_mirror_r_pos() -> Vector3:
	return _mirror_r_pos


func get_mirror_viewports() -> Array[SubViewport]:
	var list: Array[SubViewport] = []
	if _mirror_vp_l != null:
		list.append(_mirror_vp_l)
	if _mirror_vp_r != null:
		list.append(_mirror_vp_r)
	return list


func add_look_delta(delta_px: Vector2) -> void:
	var dyaw: float = -delta_px.x * LOOK_SENSITIVITY_RAD_PER_PX
	var dpitch: float = -delta_px.y * LOOK_SENSITIVITY_RAD_PER_PX

	match camera_mode:
		GameConstants.CameraMode.COCKPIT_1P:
			_cockpit_look_yaw = clampf(_cockpit_look_yaw + dyaw, deg_to_rad(-75.0), deg_to_rad(75.0))
			_cockpit_look_pitch = clampf(_cockpit_look_pitch + dpitch, deg_to_rad(-25.0), deg_to_rad(20.0))
		GameConstants.CameraMode.CHASE_3P, GameConstants.CameraMode.CHASE_FAR:
			_chase_look_yaw = wrapf(_chase_look_yaw + dyaw, -PI, PI)
			_chase_look_pitch = clampf(_chase_look_pitch + dpitch, deg_to_rad(-18.0), deg_to_rad(32.0))
		GameConstants.CameraMode.ORBIT_CINEMATIC:
			_orbit_yaw = wrapf(_orbit_yaw + dyaw, -PI, PI)
			_orbit_pitch = clampf(_orbit_pitch - dpitch, deg_to_rad(4.0), deg_to_rad(65.0))
		_:
			pass


func reset_camera_look() -> void:
	_cockpit_look_yaw = 0.0
	_cockpit_look_pitch = 0.0
	_chase_look_yaw = 0.0
	_chase_look_pitch = 0.0
	_orbit_yaw = deg_to_rad(36.0)
	_orbit_pitch = deg_to_rad(14.0)


func snap_to_bus() -> void:
	if _bus == null or not is_instance_valid(_bus):
		return
	var fwd: Vector3 = -_bus.global_basis.z
	_chase_heading_yaw = atan2(-fwd.x, -fwd.z)
	_chase_current_dist = CHASE_FAR_DIST if camera_mode == GameConstants.CameraMode.CHASE_FAR else CHASE_3P_DIST
	_chase_initialized = true
	_seat_y = 0.0
	_seat_y_vel = 0.0
	_seat_roll_rad = 0.0
	_seat_roll_vel = 0.0
	_seat_pitch_rad = 0.0
	_seat_pitch_vel = 0.0
	_prev_fl_comp = _bus.wheel_compressions[VehiclePhysicsScript.WHEEL_FL]
	_prev_fr_comp = _bus.wheel_compressions[VehiclePhysicsScript.WHEEL_FR]
	_prev_fwd_speed = _bus.forward_speed_mps
	update_rig(0.016)


func update_rig(delta: float) -> void:
	if _bus == null or not is_instance_valid(_bus) or _main_camera == null:
		return
	var dt: float = clampf(delta, 0.001, 0.05)

	_update_seat_suspension(dt)

	match camera_mode:
		GameConstants.CameraMode.COCKPIT_1P:
			_update_cockpit_camera()
		GameConstants.CameraMode.CHASE_3P:
			_update_chase_camera(dt, CHASE_3P_DIST, CHASE_3P_HEIGHT, CHASE_3P_FOV)
		GameConstants.CameraMode.CHASE_FAR:
			_update_chase_camera(dt, CHASE_FAR_DIST, CHASE_FAR_HEIGHT, CHASE_FAR_FOV)
		GameConstants.CameraMode.ORBIT_CINEMATIC:
			_update_orbit_camera(dt)
		GameConstants.CameraMode.REVERSE_CAM:
			_update_reverse_camera()

	_update_mirrors()


func _build_main_camera() -> void:
	_main_camera = Camera3D.new()
	_main_camera.name = "MainCamera"
	_main_camera.top_level = true
	_main_camera.cull_mask = GameConstants.VISUAL_MASK_MAIN_CAM
	_main_camera.fov = _cockpit_fov
	_main_camera.near = 0.06
	_main_camera.far = 1800.0
	_main_camera.current = true
	add_child(_main_camera)


func _build_mirror_subviewports() -> void:
	_mirror_vp_l = _create_mirror_viewport("MirrorViewport_L")
	_mirror_cam_l = _create_mirror_camera("MirrorCam_L")
	_mirror_vp_l.add_child(_mirror_cam_l)
	add_child(_mirror_vp_l)

	_mirror_vp_r = _create_mirror_viewport("MirrorViewport_R")
	_mirror_cam_r = _create_mirror_camera("MirrorCam_R")
	_mirror_vp_r.add_child(_mirror_cam_r)
	add_child(_mirror_vp_r)

	_mirror_mat_l = _create_mirror_surface_material(_mirror_vp_l)
	_mirror_mat_r = _create_mirror_surface_material(_mirror_vp_r)

	_mirror_disabled_mat = StandardMaterial3D.new()
	_mirror_disabled_mat.albedo_color = Color(0.10, 0.12, 0.15, 1.0)
	_mirror_disabled_mat.metallic = 0.85
	_mirror_disabled_mat.roughness = 0.12
	_mirror_disabled_mat.cull_mode = BaseMaterial3D.CULL_DISABLED


func _create_mirror_viewport(vp_name: String) -> SubViewport:
	var vp := SubViewport.new()
	vp.name = vp_name
	vp.size = Vector2i(256, 384)
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.positional_shadow_atlas_size = 0
	vp.use_occlusion_culling = false
	vp.scaling_3d_scale = 1.0
	vp.own_world_3d = false
	vp.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	return vp


func _create_mirror_camera(cam_name: String) -> Camera3D:
	var cam := Camera3D.new()
	cam.name = cam_name
	cam.cull_mask = GameConstants.VISUAL_MASK_MIRROR_CAM
	cam.fov = MIRROR_FOV
	cam.near = 0.25
	cam.far = 210.0
	cam.current = true
	return cam


func _create_mirror_surface_material(vp: SubViewport) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_texture = vp.get_texture()
	# Horizontal mirror reflection flip (u' = 1.0 - u)
	mat.uv1_scale = Vector3(-1.0, 1.0, 1.0)
	mat.uv1_offset = Vector3(1.0, 0.0, 0.0)
	mat.roughness = 0.05
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	return mat


func _update_seat_suspension(dt: float) -> void:
	var seat_enabled: bool = _is_seat_suspension_enabled()
	if not seat_enabled or camera_mode != GameConstants.CameraMode.COCKPIT_1P:
		var decay: float = 1.0 - exp(-10.0 * dt)
		_seat_y = lerpf(_seat_y, 0.0, decay)
		_seat_y_vel = 0.0
		_seat_roll_rad = lerpf(_seat_roll_rad, 0.0, decay)
		_seat_roll_vel = 0.0
		_seat_pitch_rad = lerpf(_seat_pitch_rad, 0.0, decay)
		_seat_pitch_vel = 0.0
		_prev_fl_comp = _bus.wheel_compressions[VehiclePhysicsScript.WHEEL_FL]
		_prev_fr_comp = _bus.wheel_compressions[VehiclePhysicsScript.WHEEL_FR]
		_prev_fwd_speed = _bus.forward_speed_mps
		return

	var fl_comp: float = _bus.wheel_compressions[VehiclePhysicsScript.WHEEL_FL]
	var fr_comp: float = _bus.wheel_compressions[VehiclePhysicsScript.WHEEL_FR]
	var fl_vel: float = (fl_comp - _prev_fl_comp) / dt
	var fr_vel: float = (fr_comp - _prev_fr_comp) / dt
	_prev_fl_comp = fl_comp
	_prev_fr_comp = fr_comp

	var long_accel: float = (_bus.forward_speed_mps - _prev_fwd_speed) / dt
	_prev_fwd_speed = _bus.forward_speed_mps

	# Second-order damped pneumatic seat oscillator (f ~ 2.2 Hz, zeta ~ 0.36)
	var omega: float = TAU * 2.2
	var zeta: float = 0.36

	# Vertical heave driven by chassis vertical acceleration + front-left road bump velocity
	var vert_impulse: float = -clampf(_bus.chassis_vertical_accel * 0.022 + fl_vel * 0.65, -4.5, 4.5)
	var y_acc: float = vert_impulse - (omega * omega) * _seat_y - (2.0 * zeta * omega) * _seat_y_vel
	_seat_y_vel += y_acc * dt
	_seat_y = clampf(_seat_y + _seat_y_vel * dt, -0.085, 0.085)

	# Roll sway driven by left/right front suspension asymmetry + cornering roll
	var roll_drive: float = clampf((fl_vel - fr_vel) * 0.14 - deg_to_rad(_bus.roll_deg) * 0.25, -0.6, 0.6)
	var roll_acc: float = roll_drive * 8.0 - (omega * omega) * _seat_roll_rad - (2.2 * zeta * omega) * _seat_roll_vel
	_seat_roll_vel += roll_acc * dt
	_seat_roll_rad = clampf(_seat_roll_rad + _seat_roll_vel * dt, deg_to_rad(-3.2), deg_to_rad(3.2))

	# Subtle pitch nod under heavy braking or bump cresting
	var pitch_drive: float = clampf(long_accel * 0.0045 - (fl_vel + fr_vel) * 0.03, -0.25, 0.25)
	var pitch_acc: float = pitch_drive * 9.0 - (omega * omega) * _seat_pitch_rad - (2.2 * zeta * omega) * _seat_pitch_vel
	_seat_pitch_vel += pitch_acc * dt
	_seat_pitch_rad = clampf(_seat_pitch_rad + _seat_pitch_vel * dt, deg_to_rad(-2.2), deg_to_rad(2.2))


func _update_cockpit_camera() -> void:
	var local_eye: Vector3 = _cockpit_eye_local + Vector3(0.0, _seat_y, 0.0)
	var base_pitch_rad: float = deg_to_rad(_cockpit_base_pitch_deg)
	var look_basis: Basis = (
		Basis(Vector3.UP, _cockpit_look_yaw)
		* Basis(Vector3.RIGHT, base_pitch_rad + _cockpit_look_pitch + _seat_pitch_rad)
		* Basis(Vector3.BACK, _seat_roll_rad)
	)
	_main_camera.fov = _cockpit_fov
	_main_camera.global_transform = _bus.global_transform * Transform3D(look_basis, local_eye)


func _update_chase_camera(dt: float, target_dist: float, target_height: float, target_fov: float) -> void:
	var bus_fwd: Vector3 = -_bus.global_basis.z
	var flat_fwd := Vector3(bus_fwd.x, 0.0, bus_fwd.z)
	if flat_fwd.length_squared() > 0.001:
		var target_yaw: float = atan2(-flat_fwd.x, -flat_fwd.z)
		var follow_speed: float = 3.8 + clampf(_bus.speed_kmh / 35.0, 0.0, 3.2)
		_chase_heading_yaw = lerp_angle(_chase_heading_yaw, target_yaw, 1.0 - exp(-follow_speed * dt))

	var pivot: Vector3 = _bus.global_position + Vector3(0.0, 2.55, 0.0)
	var combined_yaw: float = _chase_heading_yaw + _chase_look_yaw
	var back_dir: Vector3 = Vector3(sin(combined_yaw), 0.0, cos(combined_yaw)).normalized()
	var height_offset: float = (target_height - 2.55) + sin(_chase_look_pitch) * target_dist * 0.45
	var desired_vec: Vector3 = back_dir * target_dist + Vector3(0.0, height_offset, 0.0)
	var desired_dist: float = desired_vec.length()
	var ray_dir: Vector3 = desired_vec / maxf(desired_dist, 0.01)

	var safe_dist: float = _cast_camera_spring(pivot, ray_dir, desired_dist, 3.2)
	var dist_rate: float = 24.0 if safe_dist < _chase_current_dist else 6.0
	_chase_current_dist = lerpf(_chase_current_dist, safe_dist, 1.0 - exp(-dist_rate * dt))

	var cam_pos: Vector3 = pivot + ray_dir * _chase_current_dist
	var look_target: Vector3 = _bus.global_position + Vector3(0.0, 2.25, 0.0) - back_dir * 3.5

	_main_camera.fov = target_fov
	_main_camera.global_position = cam_pos
	_main_camera.look_at(look_target, Vector3.UP)


func _update_orbit_camera(dt: float) -> void:
	var pivot: Vector3 = _bus.global_position + Vector3(0.0, 1.95, 0.0)
	var cos_p: float = cos(_orbit_pitch)
	var dir := Vector3(
		sin(_orbit_yaw) * cos_p,
		sin(_orbit_pitch),
		cos(_orbit_yaw) * cos_p
	).normalized()

	var safe_dist: float = _cast_camera_spring(pivot, dir, ORBIT_DIST, 4.5)
	var rate: float = 22.0 if safe_dist < _chase_current_dist else 8.0
	_chase_current_dist = lerpf(_chase_current_dist, safe_dist, 1.0 - exp(-rate * dt))

	_main_camera.fov = ORBIT_FOV
	_main_camera.global_position = pivot + dir * _chase_current_dist
	_main_camera.look_at(pivot, Vector3.UP)


func _update_reverse_camera() -> void:
	# Mounted at _reverse_cam_pos looking rear (+Z) and downward (-26 deg), wide FOV 85
	var rev_basis: Basis = Basis(Vector3.UP, PI) * Basis(Vector3.RIGHT, deg_to_rad(-26.0))
	_main_camera.fov = REVERSE_FOV
	_main_camera.global_transform = _bus.global_transform * Transform3D(rev_basis, _reverse_cam_pos)


func _cast_camera_spring(pivot: Vector3, dir: Vector3, max_dist: float, min_dist: float) -> float:
	var world: World3D = get_world_3d()
	if world == null or world.direct_space_state == null:
		return max_dist
	if _camera_spring_query == null:
		_init_camera_spring_query()
	var end_pos: Vector3 = pivot + dir * max_dist
	_camera_spring_query.from = pivot
	_camera_spring_query.to = end_pos
	var res: Dictionary = world.direct_space_state.intersect_ray(_camera_spring_query)
	if res.is_empty():
		return max_dist
	var hit_pos: Vector3 = res["position"] as Vector3
	var hit_dist: float = pivot.distance_to(hit_pos) - 0.45
	return clampf(hit_dist, min_dist, max_dist)


func _update_mirrors() -> void:
	if _mirror_vp_l == null or _mirror_vp_r == null or _mirror_cam_l == null or _mirror_cam_r == null:
		return

	var mirrors_enabled: bool = _is_mirrors_enabled()
	if mirrors_enabled != _mirrors_bound_enabled:
		_refresh_mirror_surface_materials()
		if mirrors_enabled:
			_mirror_warmup_frames = 2
			_last_mirror_step_frame = -1

	var mirrors_active: bool = (camera_mode == GameConstants.CameraMode.COCKPIT_1P) and mirrors_enabled
	if not mirrors_active:
		_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_last_mirror_step_frame = -1
		return

	# Sync mirror cameras to bus exterior twin-tier upper mirror housings (inner ~15-18% frames own coach flank)
	_mirror_cam_l.global_transform = _bus.global_transform * Transform3D(_mirror_l_basis, _mirror_l_pos)
	_mirror_cam_r.global_transform = _bus.global_transform * Transform3D(_mirror_r_basis, _mirror_r_pos)

	var cur_frame: int = Engine.get_process_frames()
	if cur_frame == _last_mirror_step_frame:
		return
	_last_mirror_step_frame = cur_frame

	# Staggered 2-frame warmup (warmup==2 -> Left only, warmup==1 -> Right only) so Frame 0/1 never render
	# both mirror viewports simultaneously alongside ReflectionProbe cubemap baking, then alternating 30Hz.
	if _mirror_warmup_frames > 0:
		if _mirror_warmup_frames == 2:
			_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_ONCE
			_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
		else:
			_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
			_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_ONCE
			_mirror_frame_toggle = false
		_mirror_warmup_frames -= 1
		return

	_mirror_frame_toggle = not _mirror_frame_toggle
	if _mirror_frame_toggle:
		_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_ONCE
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
	else:
		_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_ONCE


func _refresh_mirror_surface_materials() -> void:
	var enabled: bool = _is_mirrors_enabled()
	_mirrors_bound_enabled = enabled
	if _mirror_surface_l != null:
		_mirror_surface_l.material_override = _mirror_mat_l if enabled else _mirror_disabled_mat
	if _mirror_surface_r != null:
		_mirror_surface_r.material_override = _mirror_mat_r if enabled else _mirror_disabled_mat


func _is_mirrors_enabled() -> bool:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		return bool(ps.get("mirrors_enabled"))
	return true


func _is_seat_suspension_enabled() -> bool:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		return bool(ps.get("cockpit_seat_suspension"))
	return true


func _apply_bus_spec_optics() -> void:
	_cockpit_base_pitch_deg = COCKPIT_BASE_PITCH_DEG
	_cockpit_fov = COCKPIT_FOV
	_mirror_l_pos = MIRROR_L_POS
	_mirror_r_pos = MIRROR_R_POS
	_reverse_cam_pos = REVERSE_CAM_POS
	if _bus == null or not is_instance_valid(_bus) or not _bus.has_method("get_bus_spec"):
		return
	var spec_v: Variant = _bus.call("get_bus_spec")
	if not (spec_v is Dictionary):
		return
	var spec: Dictionary = spec_v as Dictionary
	if spec.has("cockpit_fov_deg"):
		var raw_fov: Variant = spec["cockpit_fov_deg"]
		if typeof(raw_fov) == TYPE_FLOAT or typeof(raw_fov) == TYPE_INT:
			var parsed_fov: float = float(raw_fov)
			if is_finite(parsed_fov):
				_cockpit_fov = clampf(parsed_fov, 35.0, 100.0)
	if spec.has("cockpit_pitch_deg"):
		var raw_pitch: Variant = spec["cockpit_pitch_deg"]
		if typeof(raw_pitch) == TYPE_FLOAT or typeof(raw_pitch) == TYPE_INT:
			var parsed_pitch: float = float(raw_pitch)
			if is_finite(parsed_pitch):
				_cockpit_base_pitch_deg = clampf(parsed_pitch, -45.0, 45.0)
	_mirror_l_pos = _parse_vec3_spec(spec, "mirror_l_cam_pos", MIRROR_L_POS)
	_mirror_r_pos = _parse_vec3_spec(spec, "mirror_r_cam_pos", MIRROR_R_POS)
	_reverse_cam_pos = _parse_vec3_spec(spec, "reverse_cam_pos", REVERSE_CAM_POS)


func _parse_vec3_spec(spec: Dictionary, key: String, fallback: Vector3) -> Vector3:
	if not spec.has(key):
		return fallback
	var raw: Variant = spec[key]
	if raw is Vector3:
		var v3: Vector3 = raw as Vector3
		return v3 if v3.is_finite() else fallback
	if raw is Array:
		var arr: Array = raw as Array
		if arr.size() == 3:
			var valid_nums: bool = true
			for i: int in range(3):
				var t: int = typeof(arr[i])
				if t != TYPE_FLOAT and t != TYPE_INT:
					valid_nums = false
					break
			if valid_nums:
				var parsed := Vector3(float(arr[0]), float(arr[1]), float(arr[2]))
				if parsed.is_finite():
					return parsed
	return fallback


func _compute_local_pos_in_root(node: Node3D, root_node: Node3D) -> Vector3:
	if node == null or root_node == null or node == root_node:
		return Vector3.ZERO
	var xform: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != root_node:
		if cur is Node3D:
			xform = (cur as Node3D).transform * xform
		cur = cur.get_parent()
	return xform.origin


func _find_mesh_by_name(root_node: Node, target_name: String) -> MeshInstance3D:
	var found: Node = root_node.find_child(target_name, true, false)
	if found is MeshInstance3D:
		return found as MeshInstance3D
	if found != null:
		for child: Node in found.get_children():
			if child is MeshInstance3D:
				return child as MeshInstance3D
	return null
