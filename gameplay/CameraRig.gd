class_name CameraRig
extends Node3D

# Heavy-Coach 4-Mode Camera Rig Thin Facade (v0.1.21).
# Delegates 1P seat optics & air-seat spring-damper to CameraCockpit1P,
# exterior modes (CHASE_3P / WHEEL_FRONT / CINEMATIC) to CameraExteriorModes,
# dual 30Hz side mirrors to CameraMirrorRig, and auto reverse PiP to CameraReverseRig.

const MAIN_FAR_M: float = 1800.0
const QUICK_LOOK_RIGHT_YAW_DEG: float = -42.0
const QUICK_LOOK_LEFT_YAW_DEG: float = 36.0
const MIRROR_PREVIEW_RIGHT_YAW_DEG: float = -46.0
const MIRROR_PREVIEW_RIGHT_PITCH_DEG: float = 14.0
const MIRROR_PREVIEW_LEFT_YAW_DEG: float = 12.0
const MIRROR_PREVIEW_LEFT_PITCH_DEG: float = 15.5
const LOOK_DRAG_SENS_DEG_PER_PX: float = 0.18
const LOOK_OFF_CENTER_DEG: float = 2.0

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _Cockpit1PScript := preload("res://gameplay/camera/CameraCockpit1P.gd")
const _ExteriorModesScript := preload("res://gameplay/camera/CameraExteriorModes.gd")
const _MirrorRigScript := preload("res://gameplay/camera/CameraMirrorRig.gd")
const _ReverseRigScript := preload("res://gameplay/camera/CameraReverseRig.gd")

const CAMERA_MODE_IDS: Array[String] = ["COCKPIT_1P", "CHASE_3P", "WHEEL_FRONT", "CINEMATIC"]

var _physics: _VehiclePhysicsScript = null
var _main_camera: Camera3D = null
var _cockpit_1p: _Cockpit1PScript = _Cockpit1PScript.new()
var _exterior: _ExteriorModesScript = _ExteriorModesScript.new()
var _mirrors: _MirrorRigScript = _MirrorRigScript.new()
var _reverse: _ReverseRigScript = _ReverseRigScript.new()

# Active mode & 1P interactive look state
var _camera_mode: int = GameConstants.CameraMode.COCKPIT_1P
var _quick_look_dir: int = 0
var _look_yaw_deg: float = 0.0
var _look_pitch_deg: float = 0.0
var _target_look_yaw_deg: float = 0.0
var _target_look_pitch_deg: float = 0.0
var _mirror_adjust_preview: String = ""

func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE

func _ready() -> void:
	_ensure_submodules()
	_ensure_main_camera()
	_mirrors.ensure_viewports(self)
	_reverse.ensure_viewport(self)

func _exit_tree() -> void:
	if _reverse != null:
		_reverse.cleanup()
		_reverse = null
	if _mirrors != null:
		_mirrors.cleanup()
		_mirrors = null
	if _exterior != null:
		_exterior.cleanup()
		_exterior = null
	if _cockpit_1p != null:
		_cockpit_1p.cleanup()
		_cockpit_1p = null
	_physics = null
	_main_camera = null

func _ensure_submodules() -> void:
	if _cockpit_1p == null:
		_cockpit_1p = _Cockpit1PScript.new()
	if _exterior == null:
		_exterior = _ExteriorModesScript.new()
	if _mirrors == null:
		_mirrors = _MirrorRigScript.new()
	if _reverse == null:
		_reverse = _ReverseRigScript.new()

func _ensure_main_camera() -> void:
	_main_camera = get_node_or_null("MainCamera") as Camera3D
	if _main_camera == null:
		_main_camera = Camera3D.new()
		_main_camera.name = "MainCamera"
		add_child(_main_camera)
	_main_camera.cull_mask = GameConstants.VISUAL_MASK_MAIN_CAM
	_main_camera.far = MAIN_FAR_M
	_main_camera.fov = _cockpit_1p.get_base_fov_deg() if _cockpit_1p != null else 52.0
	_main_camera.near = _Cockpit1PScript.COCKPIT_NEAR_M
	_main_camera.current = true

func setup(physics: _VehiclePhysicsScript, bus_visual: Node3D, bus_data: Dictionary) -> void:
	_physics = physics
	_ensure_submodules()
	_ensure_main_camera()
	_mirrors.ensure_viewports(self)
	_reverse.ensure_viewport(self)
	_exterior.init_ray_query(_physics.get_rid() if _physics != null else RID())
	var raw_optics: Variant = bus_data.get("optics", null)
	var opt: Dictionary = (raw_optics as Dictionary) if raw_optics is Dictionary else {}
	_cockpit_1p.configure(bus_visual, opt)
	_mirrors.configure_from_optics(opt, bus_visual)
	_reverse.configure_from_optics(opt)
	_exterior.reset_all()
	sync_immediate()

# ---------------------------------------------------------------------------
# Public Camera & Mirror Facade APIs (Contract 2 / v0.1.19)
# ---------------------------------------------------------------------------
func set_camera_mode(mode: int) -> void:
	var clamped: int = clampi(mode, GameConstants.CameraMode.COCKPIT_1P, GameConstants.CameraMode.CINEMATIC)
	_camera_mode = clamped
	_quick_look_dir = 0
	_mirror_adjust_preview = ""
	_target_look_yaw_deg = 0.0
	_target_look_pitch_deg = 0.0
	_look_yaw_deg = 0.0
	_look_pitch_deg = 0.0
	if _mirrors != null:
		_mirrors.set_force_right_preview(false)
	if _exterior != null:
		if clamped == GameConstants.CameraMode.CHASE_3P:
			_exterior.on_enter_chase()
		elif clamped == GameConstants.CameraMode.CINEMATIC:
			_exterior.reset_cinematic()
	if _main_camera != null:
		_main_camera.current = true
	sync_immediate()
	if EventBus != null:
		EventBus.bus_camera_mode_changed.emit(get_camera_mode_id())

func cycle_camera_mode() -> void:
	set_camera_mode((_camera_mode + 1) % CAMERA_MODE_IDS.size())

func get_camera_mode() -> int: return _camera_mode
func get_camera_mode_id() -> String: return CAMERA_MODE_IDS[clampi(_camera_mode, 0, CAMERA_MODE_IDS.size() - 1)]
func get_active_camera() -> Camera3D: return _main_camera
func get_cockpit_eye_local() -> Vector3: return _cockpit_1p.get_base_eye_local() if _cockpit_1p != null else Vector3(-0.64, 2.14, -4.18)
func get_effective_cockpit_eye_local() -> Vector3: return _cockpit_1p.get_effective_eye_local() if _cockpit_1p != null else Vector3(-0.64, 2.14, -4.18)
func get_cockpit_fov() -> float: return _cockpit_1p.get_effective_fov_deg() if _cockpit_1p != null else 52.0
func is_chase_orbit_off_center() -> bool: return _exterior.is_chase_orbit_off_center() if _exterior != null else false
func get_cinematic_shot_index() -> int: return _exterior.get_cinematic_shot_index() if _exterior != null else 0
func get_mirror_viewport_size() -> Vector2i: return _mirrors.get_mirror_viewport_size() if _mirrors != null else _MirrorRigScript.MIRROR_VP_SIZE
func get_right_mirror_texture() -> Texture2D: return _mirrors.get_right_mirror_texture() if _mirrors != null else null
func is_right_mirror_rendering() -> bool: return _mirrors.is_right_mirror_rendering() if _mirrors != null else false
func get_reverse_cam_texture() -> Texture2D: return _reverse.get_texture() if _reverse != null else null
func is_reverse_cam_rendering() -> bool: return _reverse.is_rendering() if _reverse != null else false

func set_reverse_cam_active(active: bool) -> void:
	if _reverse == null:
		return
	_reverse.set_active(active)
	if active and _physics != null:
		_reverse.update_reverse(_physics.global_transform, true)

func trigger_collision_shake(intensity: float) -> void:
	var clamped: float = clampf(intensity, 0.0, 1.0)
	if clamped <= 0.01:
		return
	if _cockpit_1p != null:
		_cockpit_1p.trigger_shake(clamped)
	if _exterior != null:
		_exterior.trigger_shake(clamped)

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
	elif _camera_mode == GameConstants.CameraMode.CHASE_3P and _exterior != null:
		_exterior.apply_chase_drag(delta_px)

func apply_orbit_zoom(delta_dist: float) -> void:
	if _exterior != null:
		_exterior.apply_orbit_zoom(delta_dist)

func is_look_off_center() -> bool:
	return (
		absf(_look_yaw_deg) > LOOK_OFF_CENTER_DEG
		or absf(_look_pitch_deg) > LOOK_OFF_CENTER_DEG
		or absf(_target_look_yaw_deg) > LOOK_OFF_CENTER_DEG
		or absf(_target_look_pitch_deg) > LOOK_OFF_CENTER_DEG
		or _quick_look_dir != 0
	)

func recenter_look() -> void:
	_quick_look_dir = 0
	_mirror_adjust_preview = ""
	if _mirrors != null:
		_mirrors.set_force_right_preview(false)
	_target_look_yaw_deg = 0.0
	_target_look_pitch_deg = 0.0
	_refresh_right_mirror_state()

func recenter_chase_orbit() -> void:
	if _exterior != null:
		_exterior.recenter_chase_orbit()

func next_cinematic_shot() -> void:
	if _exterior == null:
		return
	_exterior.next_cinematic_shot()
	if _camera_mode == GameConstants.CameraMode.CINEMATIC and _physics != null and _main_camera != null:
		_update_main_camera(0.0, true)

func set_mirror_adjust_preview(side_mode: String) -> void:
	var clean: String = side_mode.strip_edges().to_lower()
	var seat_pitch_off: float = _cockpit_1p.get_seat_pitch_offset_deg() if _cockpit_1p != null else 0.0
	_quick_look_dir = 0
	if clean == "right":
		_mirror_adjust_preview = "right"
		_target_look_yaw_deg = MIRROR_PREVIEW_RIGHT_YAW_DEG
		_target_look_pitch_deg = clampf(MIRROR_PREVIEW_RIGHT_PITCH_DEG - seat_pitch_off, 2.0, 26.0)
		if _mirrors != null:
			_mirrors.set_force_right_preview(true)
		_refresh_right_mirror_state()
		if _physics != null and _mirrors != null:
			_mirrors.update_mirrors(_physics.global_transform, _camera_mode, _quick_look_dir, _look_yaw_deg, _target_look_yaw_deg, true)
	elif clean == "left":
		_mirror_adjust_preview = "left"
		_target_look_yaw_deg = MIRROR_PREVIEW_LEFT_YAW_DEG
		_target_look_pitch_deg = clampf(MIRROR_PREVIEW_LEFT_PITCH_DEG - seat_pitch_off, 4.0, 26.0)
		if _mirrors != null:
			_mirrors.set_force_right_preview(false)
		_refresh_right_mirror_state()
	else:
		_mirror_adjust_preview = "seat" if clean == "seat" else ""
		_target_look_yaw_deg = 0.0
		_target_look_pitch_deg = 0.0
		if _mirrors != null:
			_mirrors.set_force_right_preview(false)
		_refresh_right_mirror_state()

func apply_profile_camera_settings() -> void:
	if _cockpit_1p != null:
		_cockpit_1p.sync_profile_offsets()
	if _mirrors != null:
		_mirrors.sync_from_profile()
	_refresh_right_mirror_state()
	if _physics == null or _main_camera == null:
		return
	if _camera_mode == GameConstants.CameraMode.COCKPIT_1P:
		if _cockpit_1p != null:
			_cockpit_1p.apply_transform(_main_camera, _physics.global_transform, _look_yaw_deg, _look_pitch_deg)
		if _mirrors != null:
			_mirrors.update_mirrors(_physics.global_transform, _camera_mode, _quick_look_dir, _look_yaw_deg, _target_look_yaw_deg, true)

func set_mirrors_enabled(enabled: bool) -> void:
	if _mirrors != null:
		_mirrors.set_mirrors_enabled(enabled)
	_refresh_right_mirror_state()

func set_right_pip_enabled(enabled: bool) -> void:
	if _mirrors != null:
		_mirrors.set_right_pip_enabled(enabled)
	_refresh_right_mirror_state()

func set_mirror_environment(env: Environment) -> void:
	if _mirrors != null:
		_mirrors.set_mirror_environment(env)
	if _reverse != null:
		_reverse.set_environment(env)

func apply_graphics_quality(quality: String) -> void:
	if _mirrors != null:
		_mirrors.apply_graphics_quality(quality)

func sync_immediate() -> void:
	if _physics == null or _main_camera == null:
		return
	if _exterior != null:
		_exterior.mark_chase_dirty()
	_update_main_camera(0.016, true)
	if _mirrors != null:
		_mirrors.update_mirrors(_physics.global_transform, _camera_mode, _quick_look_dir, _look_yaw_deg, _target_look_yaw_deg, true)
	if _reverse != null:
		_reverse.update_reverse(_physics.global_transform, true)

func apply_origin_shift(delta: Vector3) -> void:
	if not delta.is_finite() or delta.length_squared() <= 1e-8:
		return
	if _exterior != null:
		_exterior.apply_origin_shift(delta, _main_camera)
	else:
		_shift_camera_node(_main_camera, delta)
	_shift_camera_node(get_node_or_null("MirrorViewport_L/MirrorCam_L") as Camera3D, delta)
	_shift_camera_node(get_node_or_null("MirrorViewport_R/MirrorCam_R") as Camera3D, delta)
	_shift_camera_node(get_node_or_null("ReverseViewport/ReverseCam") as Camera3D, delta)

func _shift_camera_node(cam: Camera3D, delta: Vector3) -> void:
	if cam == null or not is_instance_valid(cam):
		return
	if cam.is_inside_tree():
		cam.global_position += delta
	else:
		cam.position += delta

# ---------------------------------------------------------------------------
# Per-Frame Update (Zero Heap Allocations)
# ---------------------------------------------------------------------------
func _process(delta: float) -> void:
	if _physics == null or _main_camera == null:
		return
	var dt: float = clampf(delta, 0.0001, 0.05)
	if _cockpit_1p != null:
		_cockpit_1p.step_shake(dt)
	if _exterior != null:
		_exterior.step_shake(dt)
	_update_main_camera(dt, false)
	if _mirrors != null:
		_mirrors.update_mirrors(_physics.global_transform, _camera_mode, _quick_look_dir, _look_yaw_deg, _target_look_yaw_deg, false)
	if _reverse != null:
		_reverse.update_reverse(_physics.global_transform, false)

func _update_main_camera(dt: float, immediate: bool) -> void:
	var bus_xf: Transform3D = _physics.global_transform
	match _camera_mode:
		GameConstants.CameraMode.COCKPIT_1P:
			if immediate:
				_look_yaw_deg = _target_look_yaw_deg
				_look_pitch_deg = _target_look_pitch_deg
			else:
				var look_k: float = clampf(dt * 10.0, 0.0, 1.0)
				_look_yaw_deg = lerpf(_look_yaw_deg, _target_look_yaw_deg, look_k)
				_look_pitch_deg = lerpf(_look_pitch_deg, _target_look_pitch_deg, look_k)
				if absf(_look_yaw_deg - _target_look_yaw_deg) < 0.04:
					_look_yaw_deg = _target_look_yaw_deg
				if absf(_look_pitch_deg - _target_look_pitch_deg) < 0.04:
					_look_pitch_deg = _target_look_pitch_deg
			if _cockpit_1p != null:
				_cockpit_1p.step_and_apply(
					_main_camera, bus_xf, _physics.get_telemetry_snapshot(),
					_look_yaw_deg, _look_pitch_deg, dt, immediate
				)
		GameConstants.CameraMode.CHASE_3P:
			var tel: Dictionary = _physics.get_telemetry_snapshot()
			var g_lon: float = float(tel.get("g_lon", 0.0))
			_exterior.update_chase_3p(_main_camera, get_world_3d(), bus_xf, g_lon, dt, immediate)
		GameConstants.CameraMode.WHEEL_FRONT:
			_exterior.update_wheel_front(_main_camera, get_world_3d(), bus_xf)
		GameConstants.CameraMode.CINEMATIC:
			_exterior.update_cinematic(_main_camera, get_world_3d(), bus_xf, _physics.get_speed_kmh(), dt, immediate)

func _refresh_right_mirror_state() -> void:
	if _mirrors != null:
		_mirrors.refresh_right_mirror_state(_camera_mode, _quick_look_dir, _look_yaw_deg, _target_look_yaw_deg)
