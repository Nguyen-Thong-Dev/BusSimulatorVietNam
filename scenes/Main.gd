extends Node

# Entry Scene Controller — Bus Simulator Viet Nam (World & Environment Sandbox)
# Wires WorldStreamer, EnvironmentLighting, WorldCamera, and SettingsModal
# with pause safety, multi-zone camera preview, and zero orphan leaks.

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const DEFAULT_SPAWN_ZONE: String = "yard"
const CAMERA_HEIGHT_M: float = 4.2
const CAMERA_BACK_OFFSET_M: float = 8.0
const CAMERA_LOOK_AHEAD_M: float = 35.0
const CAMERA_MOVE_SPEED_MPS: float = 22.0
const CAMERA_LOOK_SENSITIVITY: float = 0.0045
const REFLECTION_PROBE_UPDATE_DIST_M: float = 75.0
const REFLECTION_PROBE_UPDATE_DIST_SQ: float = REFLECTION_PROBE_UPDATE_DIST_M * REFLECTION_PROBE_UPDATE_DIST_M

@onready var _world_container: Node3D = $WorldContainer
@onready var _env_lighting: EnvironmentLighting = $WorldContainer/EnvironmentLighting
@onready var _world_streamer: Node3D = $WorldContainer/WorldStreamer
@onready var _world_camera: Camera3D = $WorldContainer/WorldCamera
@onready var _ui_layer: CanvasLayer = $UILayer
@onready var _settings_modal: SettingsModal = $UILayer/SettingsModal

var _top_bar: HBoxContainer = null
var _zone_label: Label = null
var _settings_btn: Button = null
var _sb_pill: StyleBoxFlat = null
var _sb_btn: StyleBoxFlat = null

var _cam_yaw: float = 0.0
var _cam_pitch: float = deg_to_rad(-8.0)
var _dragging_look: bool = false
var _last_probe_update_pos: Vector3 = Vector3.ZERO
var _has_probe_update_pos: bool = false


func _ready() -> void:
	_enforce_pause_modes()
	_build_world_topbar()
	_connect_signals()
	_initialize_world()


func _exit_tree() -> void:
	_disconnect_signals()
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	_sb_pill = null
	_sb_btn = null
	_top_bar = null
	_zone_label = null
	_settings_btn = null


func _enforce_pause_modes() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	if _world_container != null:
		_world_container.process_mode = Node.PROCESS_MODE_PAUSABLE
	if _ui_layer != null:
		_ui_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	if _settings_modal != null:
		_settings_modal.process_mode = Node.PROCESS_MODE_ALWAYS


func _build_world_topbar() -> void:
	if _ui_layer == null:
		return
	_sb_pill = StyleBoxFlat.new()
	_sb_pill.bg_color = Color(0.06, 0.09, 0.14, 0.82)
	_sb_pill.border_color = Color(0.32, 0.52, 0.72, 0.72)
	_sb_pill.set_border_width_all(1)
	_sb_pill.set_corner_radius_all(8)
	_sb_pill.content_margin_left = 12.0
	_sb_pill.content_margin_right = 12.0
	_sb_pill.content_margin_top = 6.0
	_sb_pill.content_margin_bottom = 6.0

	_sb_btn = StyleBoxFlat.new()
	_sb_btn.bg_color = Color(0.11, 0.24, 0.38, 0.92)
	_sb_btn.border_color = Color(0.42, 0.78, 0.98, 0.90)
	_sb_btn.set_border_width_all(1)
	_sb_btn.set_corner_radius_all(8)
	_sb_btn.content_margin_left = 14.0
	_sb_btn.content_margin_right = 14.0
	_sb_btn.content_margin_top = 6.0
	_sb_btn.content_margin_bottom = 6.0

	_top_bar = HBoxContainer.new()
	_top_bar.name = "WorldTopBar"
	_top_bar.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_top_bar.offset_left = -360.0
	_top_bar.offset_top = 14.0
	_top_bar.offset_right = -16.0
	_top_bar.offset_bottom = 52.0
	_top_bar.alignment = BoxContainer.ALIGNMENT_END
	_top_bar.add_theme_constant_override("separation", 10)
	_ui_layer.add_child(_top_bar)
	if _settings_modal != null:
		_ui_layer.move_child(_top_bar, _settings_modal.get_index())

	var zone_panel := PanelContainer.new()
	zone_panel.add_theme_stylebox_override("panel", _sb_pill)
	_top_bar.add_child(zone_panel)

	_zone_label = Label.new()
	_zone_label.text = "San Ben Xe"
	_zone_label.add_theme_font_size_override("font_size", 13)
	_zone_label.add_theme_color_override("font_color", Color(0.92, 0.96, 1.0, 1.0))
	zone_panel.add_child(_zone_label)

	_settings_btn = Button.new()
	_settings_btn.name = "SettingsButton"
	_settings_btn.text = "CAI DAT"
	_settings_btn.focus_mode = Control.FOCUS_NONE
	_settings_btn.add_theme_font_size_override("font_size", 13)
	_settings_btn.add_theme_color_override("font_color", Color(0.96, 0.99, 1.0, 1.0))
	_settings_btn.add_theme_stylebox_override("normal", _sb_btn)
	_settings_btn.add_theme_stylebox_override("hover", _sb_btn)
	_settings_btn.add_theme_stylebox_override("pressed", _sb_btn)
	_settings_btn.pressed.connect(_on_request_pause_toggle)
	_top_bar.add_child(_settings_btn)


func _initialize_world() -> void:
	if _world_camera != null:
		_world_camera.cull_mask = GameConstants.VISUAL_MASK_MAIN_CAM
		_world_camera.current = true

	if _world_streamer != null and _world_streamer.has_method("initialize_route"):
		_world_streamer.call("initialize_route", DEFAULT_ROUTE_ID)

	if _env_lighting != null:
		_env_lighting.set_time_preset(_env_lighting.get_time_preset())

	_move_camera_to_zone(DEFAULT_SPAWN_ZONE)


func _connect_signals() -> void:
	if _settings_modal != null and not _settings_modal.modal_visibility_changed.is_connected(_on_settings_modal_visibility_changed):
		_settings_modal.modal_visibility_changed.connect(_on_settings_modal_visibility_changed)
	if EventBus == null:
		return
	if not EventBus.sandbox_teleport_requested.is_connected(_on_sandbox_teleport_requested):
		EventBus.sandbox_teleport_requested.connect(_on_sandbox_teleport_requested)
	if not EventBus.request_pause_toggle.is_connected(_on_request_pause_toggle):
		EventBus.request_pause_toggle.connect(_on_request_pause_toggle)


func _disconnect_signals() -> void:
	if _settings_modal != null and is_instance_valid(_settings_modal):
		if _settings_modal.modal_visibility_changed.is_connected(_on_settings_modal_visibility_changed):
			_settings_modal.modal_visibility_changed.disconnect(_on_settings_modal_visibility_changed)
	if EventBus == null:
		return
	if EventBus.sandbox_teleport_requested.is_connected(_on_sandbox_teleport_requested):
		EventBus.sandbox_teleport_requested.disconnect(_on_sandbox_teleport_requested)
	if EventBus.request_pause_toggle.is_connected(_on_request_pause_toggle):
		EventBus.request_pause_toggle.disconnect(_on_request_pause_toggle)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var key_ev: InputEventKey = event as InputEventKey
		if key_ev.pressed and not key_ev.echo and (key_ev.keycode == KEY_ESCAPE or key_ev.keycode == KEY_M):
			_on_request_pause_toggle()
			get_viewport().set_input_as_handled()
			return
	if get_tree().paused:
		_dragging_look = false
		return
	if event is InputEventMouseButton:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT or mb.button_index == MOUSE_BUTTON_RIGHT:
			_dragging_look = mb.pressed
	elif event is InputEventMouseMotion and _dragging_look:
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		_apply_look_delta(mm.relative)
	elif event is InputEventScreenDrag:
		var sd: InputEventScreenDrag = event as InputEventScreenDrag
		_apply_look_delta(sd.relative)


func _apply_look_delta(rel_px: Vector2) -> void:
	if _world_camera == null:
		return
	_cam_yaw -= rel_px.x * CAMERA_LOOK_SENSITIVITY
	_cam_pitch = clampf(_cam_pitch - rel_px.y * CAMERA_LOOK_SENSITIVITY, deg_to_rad(-65.0), deg_to_rad(65.0))
	_world_camera.basis = Basis(Vector3.UP, _cam_yaw) * Basis(Vector3.RIGHT, _cam_pitch)


func _process(delta: float) -> void:
	if get_tree().paused or _world_camera == null:
		return

	var move_local := Vector3.ZERO
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		move_local.z -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		move_local.z += 1.0
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		move_local.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		move_local.x += 1.0
	if Input.is_key_pressed(KEY_E):
		move_local.y += 1.0
	if Input.is_key_pressed(KEY_Q):
		move_local.y -= 1.0

	if move_local.length_squared() > 0.001:
		var speed: float = CAMERA_MOVE_SPEED_MPS * (2.5 if Input.is_key_pressed(KEY_SHIFT) else 1.0)
		var world_dir: Vector3 = (_world_camera.global_basis * move_local).normalized()
		_world_camera.global_position += world_dir * speed * clampf(delta, 0.001, 0.05)

	if _world_streamer != null and _world_streamer.has_method("update_focus_position"):
		_world_streamer.call("update_focus_position", _world_camera.global_position)
	_update_reflection_probe(_world_camera.global_position, false)


func _move_camera_to_zone(zone_id: String) -> void:
	if _world_camera == null or _world_streamer == null:
		return
	if not _world_streamer.has_method("get_zone_spawn_transform"):
		return
	var xf_var: Variant = _world_streamer.call("get_zone_spawn_transform", zone_id)
	if not (xf_var is Transform3D):
		return
	var spawn_xf: Transform3D = xf_var as Transform3D
	var fwd: Vector3 = -spawn_xf.basis.z
	var flat_fwd := Vector3(fwd.x, 0.0, fwd.z)
	if flat_fwd.length_squared() < 0.0001:
		flat_fwd = Vector3.FORWARD
	flat_fwd = flat_fwd.normalized()

	var cam_pos: Vector3 = spawn_xf.origin - flat_fwd * CAMERA_BACK_OFFSET_M + Vector3.UP * CAMERA_HEIGHT_M
	var look_target: Vector3 = spawn_xf.origin + flat_fwd * CAMERA_LOOK_AHEAD_M + Vector3.UP * 1.5
	_world_camera.global_position = cam_pos
	_world_camera.look_at(look_target, Vector3.UP)

	var euler: Vector3 = _world_camera.basis.get_euler()
	_cam_yaw = euler.y
	_cam_pitch = euler.x

	if _world_streamer.has_method("update_focus_position"):
		_world_streamer.call("update_focus_position", cam_pos)
	_update_reflection_probe(cam_pos, true)
	_update_zone_label(zone_id)


func _update_zone_label(zone_id: String) -> void:
	if _zone_label == null:
		return
	match zone_id.strip_edges().to_lower():
		"bumps":
			_zone_label.text = "Duong Loi Lom"
		"mountain":
			_zone_label.text = "Doc Deo 10%"
		"highway":
			_zone_label.text = "Quoc Lo 4 Lan"
		_:
			_zone_label.text = "San Ben Xe"


func _update_reflection_probe(focus_pos: Vector3, force: bool = false) -> void:
	if _env_lighting == null or not is_instance_valid(_env_lighting):
		return
	if not force and _has_probe_update_pos:
		if focus_pos.distance_squared_to(_last_probe_update_pos) < REFLECTION_PROBE_UPDATE_DIST_SQ:
			return
	_last_probe_update_pos = focus_pos
	_has_probe_update_pos = true
	if _env_lighting.has_method("request_reflection_probe_update"):
		_env_lighting.request_reflection_probe_update(focus_pos, force)


func _on_sandbox_teleport_requested(zone_id: String) -> void:
	_move_camera_to_zone(zone_id)


func _on_request_pause_toggle() -> void:
	if _settings_modal != null:
		_settings_modal.toggle_modal()


func _on_settings_modal_visibility_changed(is_open: bool) -> void:
	if _top_bar != null and is_instance_valid(_top_bar):
		_top_bar.visible = not is_open
