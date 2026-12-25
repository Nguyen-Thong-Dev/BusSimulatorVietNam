extends RefCounted

# Auto Reverse Camera PiP SubViewport Rig (v0.1.21)
# Mounts a wide-angle rear overhang camera (320x180, MSAA OFF, 0 shadow atlas)
# strictly gated to SubViewport.UPDATE_DISABLED whenever not in reverse (0 extra DC
# during forward driving), updating at 30Hz (every 2nd frame) or immediately on activation.

const REVERSE_VP_SIZE: Vector2i = Vector2i(320, 180)
const REVERSE_FOV_DEG: float = 96.0
const REVERSE_NEAR_M: float = 0.25
const REVERSE_FAR_M: float = 95.0
const DEFAULT_LOCAL_POS: Vector3 = Vector3(0.0, 3.18, 6.08)
const DEFAULT_YAW_DEG: float = 180.0
const DEFAULT_PITCH_DEG: float = -24.0

var _local_pos: Vector3 = DEFAULT_LOCAL_POS
var _yaw_deg: float = DEFAULT_YAW_DEG
var _pitch_deg: float = DEFAULT_PITCH_DEG
var _fov_deg: float = REVERSE_FOV_DEG
var _local_basis: Basis = Basis(Vector3.UP, deg_to_rad(DEFAULT_YAW_DEG)) * Basis(Vector3.RIGHT, deg_to_rad(DEFAULT_PITCH_DEG))

var _active: bool = false
var _was_active: bool = false
var _frame_parity: int = 0
var _env: Environment = null
var _vp: SubViewport = null
var _cam: Camera3D = null


func ensure_viewport(owner_node: Node) -> void:
	if owner_node == null:
		return
	if _vp == null or not is_instance_valid(_vp):
		var existing: SubViewport = owner_node.get_node_or_null("ReverseViewport") as SubViewport
		_vp = existing if existing != null else _create_reverse_viewport(owner_node)
		_cam = _vp.get_node_or_null("ReverseCam") as Camera3D
		if _cam == null:
			_cam = _create_reverse_camera(_vp)
	if _env != null and _cam != null and is_instance_valid(_cam):
		_cam.environment = _env


func configure_from_optics(opt: Dictionary) -> void:
	_local_pos = DEFAULT_LOCAL_POS
	_yaw_deg = DEFAULT_YAW_DEG
	_pitch_deg = DEFAULT_PITCH_DEG
	_fov_deg = REVERSE_FOV_DEG
	if not opt.is_empty():
		_local_pos = _as_vec3(opt.get("reverse_pip_pos"), _local_pos)
		_yaw_deg = float(opt.get("reverse_pip_yaw", _yaw_deg))
		_pitch_deg = float(opt.get("reverse_pip_pitch", _pitch_deg))
		_fov_deg = float(opt.get("reverse_pip_fov", _fov_deg))
	_local_basis = Basis(Vector3.UP, deg_to_rad(_yaw_deg)) * Basis(Vector3.RIGHT, deg_to_rad(_pitch_deg))
	if _cam != null and is_instance_valid(_cam):
		_cam.fov = _fov_deg
	_was_active = false


func set_environment(env: Environment) -> void:
	_env = env
	if _cam != null and is_instance_valid(_cam):
		_cam.environment = _env


func set_active(active: bool) -> void:
	_active = active
	if not _active:
		if _vp != null and is_instance_valid(_vp):
			_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_was_active = false


func is_active() -> bool:
	return _active


func is_rendering() -> bool:
	return _active and _vp != null and is_instance_valid(_vp)


func get_texture() -> Texture2D:
	return _vp.get_texture() if (_vp != null and is_instance_valid(_vp)) else null


func get_viewport_size() -> Vector2i:
	return _vp.size if (_vp != null and is_instance_valid(_vp)) else REVERSE_VP_SIZE


func update_reverse(bus_xf: Transform3D, force_immediate: bool) -> void:
	if _vp == null or _cam == null or not is_instance_valid(_vp) or not is_instance_valid(_cam):
		return
	if not _active:
		if _was_active or _vp.render_target_update_mode != SubViewport.UPDATE_DISABLED:
			_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
			_was_active = false
		return

	_cam.global_position = bus_xf * _local_pos
	_cam.global_basis = bus_xf.basis * _local_basis
	_frame_parity = (_frame_parity + 1) & 1
	if force_immediate or not _was_active or _frame_parity == 0:
		_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	_was_active = true


func cleanup() -> void:
	if _vp != null and is_instance_valid(_vp):
		_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if _cam != null and is_instance_valid(_cam):
		_cam.environment = null
	_env = null
	_cam = null
	_vp = null
	_active = false
	_was_active = false
	_frame_parity = 0


func _create_reverse_viewport(owner_node: Node) -> SubViewport:
	var vp := SubViewport.new()
	vp.name = "ReverseViewport"
	vp.size = REVERSE_VP_SIZE
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.positional_shadow_atlas_size = 0
	vp.use_hdr_2d = false
	vp.transparent_bg = false
	vp.handle_input_locally = false
	vp.gui_disable_input = true
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	owner_node.add_child(vp)
	_create_reverse_camera(vp)
	return vp


func _create_reverse_camera(vp: SubViewport) -> Camera3D:
	var cam := Camera3D.new()
	cam.name = "ReverseCam"
	cam.cull_mask = GameConstants.VISUAL_MASK_MIRROR_CAM
	cam.fov = _fov_deg
	cam.near = REVERSE_NEAR_M
	cam.far = REVERSE_FAR_M
	cam.current = true
	vp.add_child(cam)
	return cam


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
