extends Node

# Entry Scene Controller — Bus Simulator Viet Nam (v0.1.0 Core Driving Sandbox)
# Wires WorldStreamer, EnvironmentLighting, PlayerBus, AudioManager, DrivingHUD,
# TelemetryOverlay, and SettingsModal with strict pause safety and zero orphan leaks.

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const DEFAULT_SPAWN_ZONE: String = "yard"
const ROUTE_PROGRESS_POLL_SEC: float = 0.15
const REFLECTION_PROBE_UPDATE_DIST_M: float = 75.0
const REFLECTION_PROBE_UPDATE_DIST_SQ: float = REFLECTION_PROBE_UPDATE_DIST_M * REFLECTION_PROBE_UPDATE_DIST_M

@onready var _world_container: Node3D = $WorldContainer
@onready var _env_lighting: EnvironmentLighting = $WorldContainer/EnvironmentLighting
@onready var _world_streamer: Node3D = $WorldContainer/WorldStreamer
@onready var _player_bus: RigidBody3D = $WorldContainer/PlayerBus
@onready var _audio_manager: AudioManager = $AudioManager
@onready var _ui_layer: CanvasLayer = $UILayer
@onready var _driving_hud: DrivingHUD = $UILayer/DrivingHUD
@onready var _telemetry_overlay: TelemetryOverlay = $UILayer/TelemetryOverlay
@onready var _settings_modal: SettingsModal = $UILayer/SettingsModal

var _route_poll_accum: float = 0.0
var _last_probe_update_pos: Vector3 = Vector3.ZERO
var _has_probe_update_pos: bool = false


func _ready() -> void:
	_enforce_pause_modes()
	_connect_signals()
	_initialize_sandbox()


func _exit_tree() -> void:
	_disconnect_signals()
	if _player_bus != null and is_instance_valid(_player_bus) and _player_bus.has_method("set_rescue_transform_provider"):
		_player_bus.call("set_rescue_transform_provider", Callable())
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false


func _enforce_pause_modes() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	if _world_container != null:
		_world_container.process_mode = Node.PROCESS_MODE_PAUSABLE
	if _audio_manager != null:
		_audio_manager.process_mode = Node.PROCESS_MODE_ALWAYS
	if _ui_layer != null:
		_ui_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	if _settings_modal != null:
		_settings_modal.process_mode = Node.PROCESS_MODE_ALWAYS


func _initialize_sandbox() -> void:
	if _world_streamer != null and _world_streamer.has_method("initialize_route"):
		_world_streamer.call("initialize_route", DEFAULT_ROUTE_ID)

	if _env_lighting != null:
		_env_lighting.set_time_preset(_env_lighting.get_time_preset())

	if _player_bus != null and _player_bus.has_method("set_rescue_transform_provider"):
		_player_bus.call("set_rescue_transform_provider", Callable(self, "_compute_safe_rescue_transform"))

	_teleport_bus_to_zone(DEFAULT_SPAWN_ZONE)
	if not _has_probe_update_pos and _player_bus != null and is_instance_valid(_player_bus):
		_update_reflection_probe(_player_bus.global_position, true)

	if _driving_hud != null:
		_driving_hud.bind_context(_player_bus, _world_streamer, _env_lighting)
	if _telemetry_overlay != null:
		_telemetry_overlay.bind_bus(_player_bus)

	# Sync initial route progress label on frame 0
	_push_route_progress()


func _connect_signals() -> void:
	if _settings_modal != null and not _settings_modal.modal_visibility_changed.is_connected(_on_settings_modal_visibility_changed):
		_settings_modal.modal_visibility_changed.connect(_on_settings_modal_visibility_changed)
	if EventBus == null:
		return
	if not EventBus.sandbox_teleport_requested.is_connected(_on_sandbox_teleport_requested):
		EventBus.sandbox_teleport_requested.connect(_on_sandbox_teleport_requested)
	if not EventBus.request_pause_toggle.is_connected(_on_request_pause_toggle):
		EventBus.request_pause_toggle.connect(_on_request_pause_toggle)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)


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
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)


func _process(delta: float) -> void:
	if get_tree().paused:
		return
	if _player_bus == null or not is_instance_valid(_player_bus):
		return
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return

	if _world_streamer.has_method("update_focus_position"):
		_world_streamer.call("update_focus_position", _player_bus.global_position)
	_update_reflection_probe(_player_bus.global_position, false)

	_route_poll_accum += delta
	if _route_poll_accum >= ROUTE_PROGRESS_POLL_SEC:
		_route_poll_accum = 0.0
		_push_route_progress()


func _push_route_progress() -> void:
	if _driving_hud == null or _player_bus == null or _world_streamer == null:
		return
	if not _world_streamer.has_method("get_nearest_route_progress"):
		return
	var info: Variant = _world_streamer.call("get_nearest_route_progress", _player_bus.global_position)
	if info is Dictionary:
		_driving_hud.update_route_progress(info as Dictionary)


func _teleport_bus_to_zone(zone_id: String) -> void:
	if _player_bus == null or _world_streamer == null:
		return
	if not _world_streamer.has_method("get_zone_spawn_transform"):
		return
	var xf_var: Variant = _world_streamer.call("get_zone_spawn_transform", zone_id)
	if not (xf_var is Transform3D):
		return
	var spawn_xf: Transform3D = xf_var as Transform3D
	if _world_streamer.has_method("update_focus_position"):
		_world_streamer.call("update_focus_position", spawn_xf.origin)
	if _player_bus.has_method("teleport_to_transform"):
		_player_bus.call("teleport_to_transform", spawn_xf)
	else:
		_player_bus.global_transform = spawn_xf
	_update_reflection_probe(_player_bus.global_position, true)
	_push_route_progress()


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


func _compute_safe_rescue_transform(bus_pos: Vector3) -> Transform3D:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return Transform3D(Basis.IDENTITY, bus_pos + Vector3.UP * 0.6)
	if not _world_streamer.has_method("get_nearest_route_progress"):
		return Transform3D(Basis.IDENTITY, bus_pos + Vector3.UP * 0.6)

	var progress_v: Variant = _world_streamer.call("get_nearest_route_progress", bus_pos)
	if not (progress_v is Dictionary):
		return Transform3D(Basis.IDENTITY, bus_pos + Vector3.UP * 0.6)
	var progress: Dictionary = progress_v as Dictionary
	var s_m: float = float(progress.get("s_m", 0.0))
	var zone_id: String = str(progress.get("zone_id", "yard"))
	var lateral_m: float = float(progress.get("lateral_m", 0.0))

	var sample_v: Variant = null
	if _world_streamer.has_method("get_spline_sample_at_s"):
		sample_v = _world_streamer.call("get_spline_sample_at_s", s_m)
	elif _world_streamer.has_method("get_road_builder"):
		var rb: Object = _world_streamer.call("get_road_builder")
		if rb != null and rb.has_method("get_spline_sample_at_s"):
			sample_v = rb.call("get_spline_sample_at_s", s_m)
	if not (sample_v is Dictionary) or (sample_v as Dictionary).is_empty():
		return Transform3D(Basis.IDENTITY, bus_pos + Vector3.UP * 0.6)

	var sample: Dictionary = sample_v as Dictionary
	var pos: Vector3 = sample.get("pos", bus_pos) as Vector3
	var forward: Vector3 = sample.get("forward", Vector3.FORWARD) as Vector3
	var right: Vector3 = sample.get("right", Vector3.RIGHT) as Vector3

	# Highway has a 0.7m concrete center median -> rescue cleanly onto right/left clear lane (+-3.2m).
	# Yard, bumps, and mountain zones have unobstructed centerline (0.0m).
	var safe_lat: float = 0.0
	if zone_id == "highway":
		safe_lat = 3.2 if lateral_m >= 0.0 else -3.2

	var flat_fwd: Vector3 = Vector3(forward.x, 0.0, forward.z)
	if flat_fwd.length_squared() < 0.0001:
		flat_fwd = Vector3.FORWARD
	flat_fwd = flat_fwd.normalized()

	var safe_pos: Vector3 = pos + right * safe_lat + Vector3.UP * 0.45
	var upright_basis: Basis = Basis.looking_at(flat_fwd, Vector3.UP)
	return Transform3D(upright_basis, safe_pos)


func _on_sandbox_teleport_requested(zone_id: String) -> void:
	_teleport_bus_to_zone(zone_id)


func _on_request_pause_toggle() -> void:
	if _settings_modal != null:
		_settings_modal.toggle_modal()


func _on_settings_modal_visibility_changed(is_open: bool) -> void:
	# Hide HUD layers beneath SettingsModal to eliminate ~200+ redundant pause draw calls.
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.visible = not is_open
	if _telemetry_overlay != null and is_instance_valid(_telemetry_overlay):
		if is_open:
			_telemetry_overlay.visible = false
		else:
			var tlm_on: bool = ProfileState.telemetry_overlay_enabled if ProfileState != null else false
			_telemetry_overlay.set_overlay_enabled(tlm_on)


func _on_settings_changed() -> void:
	if _settings_modal != null and _settings_modal.is_open():
		if _telemetry_overlay != null and is_instance_valid(_telemetry_overlay):
			_telemetry_overlay.visible = false
