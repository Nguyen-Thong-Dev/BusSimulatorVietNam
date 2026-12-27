extends RefCounted

# Dual Side-Mirror SubViewport Rig, Smart Right-Mirror Gating, Adaptive 20Hz/30Hz
# Update Parity & Custom Left/Right Mirror Angle Offsets (v0.2.5)

const MIRROR_VP_SIZE: Vector2i = Vector2i(256, 384)
const MIRROR_VP_SIZE_MOBILE_OPT: Vector2i = Vector2i(160, 320)
const MIRROR_FAR_M: float = 130.0
const MIRROR_FAR_MOBILE_OPT_M: float = 100.0
const MIRROR_NEAR_M: float = 0.25

var _mirror_l_local_pos: Vector3 = Vector3(-1.42, 2.32, -5.54)
var _mirror_l_yaw_deg: float = 171.2
var _mirror_r_local_pos: Vector3 = Vector3(1.385, 2.34, -6.00)
var _mirror_r_yaw_deg: float = -170.5
var _mirror_pitch_deg: float = -5.5
var _mirror_fov_deg: float = 44.0

var _l_yaw_offset_deg: float = 0.0
var _l_pitch_offset_deg: float = 0.0
var _r_yaw_offset_deg: float = 0.0
var _r_pitch_offset_deg: float = 0.0

var _mirrors_enabled: bool = true
var _right_pip_enabled: bool = false
var _force_right_preview: bool = false
var _mirror_vp_size: Vector2i = MIRROR_VP_SIZE
var _mirror_cadence_divisor: int = 2
var _mirror_far_m: float = MIRROR_FAR_M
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


func ensure_viewports(owner_node: Node) -> void:
	if owner_node == null:
		return
	if _mirror_vp_l == null or not is_instance_valid(_mirror_vp_l):
		var existing_l: SubViewport = owner_node.get_node_or_null("MirrorViewport_L") as SubViewport
		_mirror_vp_l = existing_l if existing_l != null else _create_mirror_viewport(owner_node, "MirrorViewport_L", "MirrorCam_L")
		_mirror_cam_l = _mirror_vp_l.get_node_or_null("MirrorCam_L") as Camera3D
	if _mirror_vp_r == null or not is_instance_valid(_mirror_vp_r):
		var existing_r: SubViewport = owner_node.get_node_or_null("MirrorViewport_R") as SubViewport
		_mirror_vp_r = existing_r if existing_r != null else _create_mirror_viewport(owner_node, "MirrorViewport_R", "MirrorCam_R")
		_mirror_cam_r = _mirror_vp_r.get_node_or_null("MirrorCam_R") as Camera3D
	if _mirror_env != null:
		if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
			_mirror_cam_l.environment = _mirror_env
		if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
			_mirror_cam_r.environment = _mirror_env


func configure_from_optics(opt: Dictionary, bus_visual: Node3D) -> void:
	if not opt.is_empty():
		_mirror_l_local_pos = _as_vec3(opt.get("mirror_l_pos"), _mirror_l_local_pos)
		_mirror_l_yaw_deg = float(opt.get("mirror_l_yaw", _mirror_l_yaw_deg))
		_mirror_r_local_pos = _as_vec3(opt.get("mirror_r_pos"), _mirror_r_local_pos)
		_mirror_r_yaw_deg = float(opt.get("mirror_r_yaw", _mirror_r_yaw_deg))
		_mirror_pitch_deg = float(opt.get("mirror_pitch", _mirror_pitch_deg))
		_mirror_fov_deg = float(opt.get("mirror_fov", _mirror_fov_deg))

	if bus_visual != null:
		bind_mirror_surfaces(bus_visual)

	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		_mirror_cam_l.fov = _mirror_fov_deg
	if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
		_mirror_cam_r.fov = _mirror_fov_deg

	_left_mirror_was_active = false
	_right_mirror_was_active = false
	sync_from_profile()


func bind_mirror_surfaces(bus_visual: Node3D) -> void:
	_clear_surface_overrides()
	_mirror_surf_l = bus_visual.find_child("MirrorSurface_L", true, false) as MeshInstance3D
	_mirror_surf_r = bus_visual.find_child("MirrorSurface_R", true, false) as MeshInstance3D

	if _mirror_surf_l != null and _mirror_vp_l != null:
		_mirror_mat_l = _create_mirror_surface_material(_mirror_vp_l.get_texture())
		_mirror_surf_l.set_surface_override_material(0, _mirror_mat_l)
	if _mirror_surf_r != null and _mirror_vp_r != null:
		_mirror_mat_r = _create_mirror_surface_material(_mirror_vp_r.get_texture())
		_mirror_surf_r.set_surface_override_material(0, _mirror_mat_r)


func sync_from_profile() -> void:
	if ProfileState != null:
		set_mirrors_enabled(ProfileState.mirrors_enabled)
		_right_pip_enabled = ProfileState.right_pip_mirror_enabled
		_read_profile_offsets()
		apply_graphics_quality(ProfileState.graphics_quality)
	else:
		_l_yaw_offset_deg = 0.0
		_l_pitch_offset_deg = 0.0
		_r_yaw_offset_deg = 0.0
		_r_pitch_offset_deg = 0.0
		apply_graphics_quality("high")


func set_mirrors_enabled(enabled: bool) -> void:
	_mirrors_enabled = enabled
	if not _mirrors_enabled:
		if _mirror_vp_l != null and is_instance_valid(_mirror_vp_l):
			_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if _mirror_vp_r != null and is_instance_valid(_mirror_vp_r):
			_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_left_mirror_was_active = false
		_right_mirror_was_active = false
		_right_mirror_rendering = false


func set_right_pip_enabled(enabled: bool) -> void:
	_right_pip_enabled = enabled


func set_force_right_preview(enabled: bool) -> void:
	_force_right_preview = enabled


func set_mirror_environment(env: Environment) -> void:
	_mirror_env = env
	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		_mirror_cam_l.environment = _mirror_env
	if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
		_mirror_cam_r.environment = _mirror_env


func apply_graphics_quality(quality: String, mobile_override: int = -1) -> void:
	var clean_q: String = quality.strip_edges().to_lower()
	var is_mob: bool = OS.has_feature("mobile") if mobile_override < 0 else (mobile_override > 0)
	var use_opt: bool = is_mob and (clean_q in ["low", "medium"])
	var target_size: Vector2i = MIRROR_VP_SIZE_MOBILE_OPT if use_opt else MIRROR_VP_SIZE
	var target_far: float = MIRROR_FAR_MOBILE_OPT_M if use_opt else MIRROR_FAR_M
	_mirror_cadence_divisor = 3 if use_opt else 2
	_mirror_far_m = target_far
	_mirror_vp_size = target_size
	if _mirror_frame_parity >= _mirror_cadence_divisor:
		_mirror_frame_parity = 0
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
	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		_mirror_cam_l.far = target_far
	if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
		_mirror_cam_r.far = target_far


func get_mirror_viewport_size() -> Vector2i:
	if _mirror_vp_l != null and is_instance_valid(_mirror_vp_l):
		return _mirror_vp_l.size
	return _mirror_vp_size


func get_mirror_cadence_divisor() -> int:
	return _mirror_cadence_divisor


func get_mirror_far_m() -> float:
	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		return _mirror_cam_l.far
	return _mirror_far_m


func get_right_mirror_texture() -> Texture2D:
	return _mirror_vp_r.get_texture() if (_mirror_vp_r != null and is_instance_valid(_mirror_vp_r)) else null


func is_right_mirror_rendering() -> bool:
	return _right_mirror_rendering


func refresh_right_mirror_state(camera_mode: int, quick_look_dir: int, look_yaw_deg: float, target_look_yaw_deg: float) -> void:
	_right_mirror_rendering = _should_render_right_mirror(camera_mode, quick_look_dir, look_yaw_deg, target_look_yaw_deg)
	if not _right_mirror_rendering and _mirror_vp_r != null and is_instance_valid(_mirror_vp_r):
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_right_mirror_was_active = false


func update_mirrors(
	bus_xf: Transform3D,
	camera_mode: int,
	quick_look_dir: int,
	look_yaw_deg: float,
	target_look_yaw_deg: float,
	force_immediate: bool
) -> void:
	_read_profile_offsets()
	var left_active: bool = _mirrors_enabled and camera_mode == GameConstants.CameraMode.COCKPIT_1P
	var right_active: bool = _should_render_right_mirror(camera_mode, quick_look_dir, look_yaw_deg, target_look_yaw_deg)
	_right_mirror_rendering = right_active

	var bus_basis: Basis = bus_xf.basis
	_mirror_frame_parity = (_mirror_frame_parity + 1) % maxi(_mirror_cadence_divisor, 1)

	if _mirror_vp_l != null and _mirror_cam_l != null:
		if left_active:
			var eff_l_yaw: float = _mirror_l_yaw_deg + _l_yaw_offset_deg
			var eff_l_pitch: float = _mirror_pitch_deg + _l_pitch_offset_deg
			_mirror_cam_l.global_position = bus_xf * _mirror_l_local_pos
			_mirror_cam_l.global_basis = bus_basis * Basis(Vector3.UP, deg_to_rad(eff_l_yaw)) * Basis(Vector3.RIGHT, deg_to_rad(eff_l_pitch))
			if force_immediate or not _left_mirror_was_active or _mirror_frame_parity == 0:
				_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_ONCE
			_left_mirror_was_active = true
		elif _left_mirror_was_active:
			_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
			_left_mirror_was_active = false

	if _mirror_vp_r != null and _mirror_cam_r != null:
		if right_active:
			var eff_r_yaw: float = _mirror_r_yaw_deg + _r_yaw_offset_deg
			var eff_r_pitch: float = _mirror_pitch_deg + _r_pitch_offset_deg
			_mirror_cam_r.global_position = bus_xf * _mirror_r_local_pos
			_mirror_cam_r.global_basis = bus_basis * Basis(Vector3.UP, deg_to_rad(eff_r_yaw)) * Basis(Vector3.RIGHT, deg_to_rad(eff_r_pitch))
			if force_immediate or not _right_mirror_was_active or _mirror_frame_parity == 1:
				_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_ONCE
			_right_mirror_was_active = true
		elif _right_mirror_was_active:
			_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
			_right_mirror_was_active = false


func cleanup() -> void:
	_clear_surface_overrides()
	if _mirror_vp_l != null and is_instance_valid(_mirror_vp_l):
		_mirror_vp_l.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if _mirror_vp_r != null and is_instance_valid(_mirror_vp_r):
		_mirror_vp_r.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if _mirror_cam_l != null and is_instance_valid(_mirror_cam_l):
		_mirror_cam_l.environment = null
	if _mirror_cam_r != null and is_instance_valid(_mirror_cam_r):
		_mirror_cam_r.environment = null
	_mirror_env = null
	_mirror_cam_l = null
	_mirror_cam_r = null
	_mirror_vp_l = null
	_mirror_vp_r = null
	_mirror_frame_parity = 0
	_force_right_preview = false
	_right_mirror_rendering = false
	_left_mirror_was_active = false
	_right_mirror_was_active = false


func _should_render_right_mirror(camera_mode: int, quick_look_dir: int, look_yaw_deg: float, target_look_yaw_deg: float) -> bool:
	if not _mirrors_enabled or camera_mode != GameConstants.CameraMode.COCKPIT_1P:
		return false
	if _right_pip_enabled or _force_right_preview:
		return true
	if quick_look_dir > 0:
		return true
	if look_yaw_deg <= -8.0 or target_look_yaw_deg <= -8.0:
		return true
	return false


func _read_profile_offsets() -> void:
	if ProfileState == null:
		return
	var max_y: float = GameConstants.MIRROR_YAW_OFFSET_MAX_DEG
	var max_p: float = GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG
	_l_yaw_offset_deg = clampf(ProfileState.mirror_l_yaw_offset_deg, -max_y, max_y)
	_l_pitch_offset_deg = clampf(ProfileState.mirror_l_pitch_offset_deg, -max_p, max_p)
	_r_yaw_offset_deg = clampf(ProfileState.mirror_r_yaw_offset_deg, -max_y, max_y)
	_r_pitch_offset_deg = clampf(ProfileState.mirror_r_pitch_offset_deg, -max_p, max_p)


func _clear_surface_overrides() -> void:
	if _mirror_surf_l != null and is_instance_valid(_mirror_surf_l):
		_mirror_surf_l.set_surface_override_material(0, null)
	if _mirror_surf_r != null and is_instance_valid(_mirror_surf_r):
		_mirror_surf_r.set_surface_override_material(0, null)
	if _mirror_mat_l != null:
		_mirror_mat_l.albedo_texture = null
	if _mirror_mat_r != null:
		_mirror_mat_r.albedo_texture = null
	_mirror_mat_l = null
	_mirror_mat_r = null
	_mirror_surf_l = null
	_mirror_surf_r = null


func _create_mirror_viewport(owner_node: Node, vp_name: String, cam_name: String) -> SubViewport:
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
	owner_node.add_child(vp)

	var cam := Camera3D.new()
	cam.name = cam_name
	cam.cull_mask = GameConstants.VISUAL_MASK_MIRROR_CAM
	cam.fov = _mirror_fov_deg
	cam.near = MIRROR_NEAR_M
	cam.far = _mirror_far_m
	cam.current = true
	vp.add_child(cam)
	return vp


func _create_mirror_surface_material(vp_tex: ViewportTexture) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	mat.albedo_texture = vp_tex
	mat.uv1_scale = Vector3(-1.0, 1.0, 1.0)
	mat.uv1_offset = Vector3(1.0, 0.0, 0.0)
	return mat


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
