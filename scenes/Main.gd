extends Node

# Entry Scene Controller — Bus Simulator Viet Nam (v0.1.16 Core Driving Sandbox)
# Wires WorldStreamer, EnvironmentLighting (AgX + stripped mirror env + BusReflectionProbe),
# BusController, AudioManager, DrivingHUD, TelemetryOverlay, dedicated PauseMenu, and shared
# 5-tab SettingsModal with strict pause safety, ProfileState launch-config handover,
# clear-lane highway rescue (BUG-V010-009), modal HUD hiding (BUG-V010-001),
# pre-pause input zeroing (BUG-V010-010), Return-to-Garage transition, and 0 orphan leaks.

const _BusControllerScript := preload("res://gameplay/BusController.gd")
const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _AudioManagerScript := preload("res://world/AudioManager.gd")
const _DrivingHUDScript := preload("res://ui/DrivingHUD.gd")
const _TelemetryOverlayScript := preload("res://ui/TelemetryOverlay.gd")
const _PauseMenuScript := preload("res://ui/PauseMenu.gd")

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const DEFAULT_SPAWN_ZONE: String = "yard"
const MAIN_MENU_SCENE_PATH: String = "res://scenes/MainMenu.tscn"
const VALID_ZONES: Array[String] = ["yard", "bumps", "mountain", "highway"]
const ROUTE_PROGRESS_INTERVAL_SEC: float = 0.10
const HIGHWAY_RESCUE_LANE_OFFSET_M: float = 3.2
const RESCUE_CLEARANCE_Y_M: float = 0.25
const REFLECTION_PROBE_UPDATE_DIST_M: float = 75.0
const REFLECTION_PROBE_UPDATE_DIST_SQ: float = REFLECTION_PROBE_UPDATE_DIST_M * REFLECTION_PROBE_UPDATE_DIST_M

@onready var _world_container: Node3D = $WorldContainer
@onready var _env_lighting: EnvironmentLighting = $WorldContainer/EnvironmentLighting
@onready var _world_streamer: WorldStreamer = $WorldContainer/WorldStreamer
@onready var _bus_controller: _BusControllerScript = $WorldContainer/BusController
@onready var _audio_manager: _AudioManagerScript = $WorldContainer/AudioManager
@onready var _ui_layer: CanvasLayer = $UILayer
@onready var _driving_hud: _DrivingHUDScript = $UILayer/DrivingHUD
@onready var _telemetry_overlay: _TelemetryOverlayScript = $UILayer/TelemetryOverlay
@onready var _settings_modal: SettingsModal = $UILayer/SettingsModal
@onready var _pause_menu: _PauseMenuScript = $UILayer/PauseMenu

var _route_progress_accum: float = 0.0
var _last_probe_update_pos: Vector3 = Vector3.ZERO
var _has_probe_update_pos: bool = false
var _last_road_zone_id: String = ""
var _returning_to_garage: bool = false


func _ready() -> void:
	_enforce_pause_modes()
	_connect_signals()
	_initialize_world()


func _exit_tree() -> void:
	_disconnect_signals()
	_last_road_zone_id = ""
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false


func get_bus_controller() -> _BusControllerScript:
	return _bus_controller


func get_world_streamer() -> WorldStreamer:
	return _world_streamer


func get_env_lighting() -> EnvironmentLighting:
	return _env_lighting


func get_driving_hud() -> _DrivingHUDScript:
	return _driving_hud


func get_telemetry_overlay() -> _TelemetryOverlayScript:
	return _telemetry_overlay


func get_settings_modal() -> SettingsModal:
	return _settings_modal


func get_pause_menu() -> _PauseMenuScript:
	return _pause_menu


func _enforce_pause_modes() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	if _world_container != null:
		_world_container.process_mode = Node.PROCESS_MODE_PAUSABLE
	if _ui_layer != null:
		_ui_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	if _driving_hud != null:
		_driving_hud.process_mode = Node.PROCESS_MODE_PAUSABLE
	if _telemetry_overlay != null:
		_telemetry_overlay.process_mode = Node.PROCESS_MODE_PAUSABLE
	if _settings_modal != null:
		_settings_modal.process_mode = Node.PROCESS_MODE_ALWAYS
	if _pause_menu != null:
		_pause_menu.process_mode = Node.PROCESS_MODE_ALWAYS


func _initialize_world() -> void:
	# Consume optional Free Mode departure launch config from MainMenu (empty => preserve exact default Yard/Day/Dry)
	var spawn_zone: String = DEFAULT_SPAWN_ZONE
	var has_launch_cfg: bool = false
	var launch_time_preset: int = -1
	var launch_has_wet: bool = false
	var launch_wet: bool = false
	if ProfileState != null and not ProfileState.pending_launch_config.is_empty():
		var cfg: Dictionary = ProfileState.pending_launch_config.duplicate()
		ProfileState.pending_launch_config.clear()
		has_launch_cfg = true
		var req_zone: String = str(cfg.get("zone_id", DEFAULT_SPAWN_ZONE)).strip_edges().to_lower()
		if req_zone in VALID_ZONES:
			spawn_zone = req_zone
		if cfg.has("time_preset"):
			launch_time_preset = clampi(int(cfg["time_preset"]), GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
		if cfg.has("wet"):
			launch_has_wet = true
			launch_wet = bool(cfg["wet"])

	if _world_streamer != null:
		_world_streamer.initialize_route(DEFAULT_ROUTE_ID)

	if _env_lighting != null:
		if has_launch_cfg and launch_time_preset >= 0:
			_env_lighting.set_time_preset(launch_time_preset)
		else:
			_env_lighting.set_time_preset(_env_lighting.get_time_preset())

	if has_launch_cfg and launch_has_wet and EventBus != null:
		if launch_wet:
			EventBus.weather_changed.emit("wet_after_rain", 0.85)
		else:
			EventBus.weather_changed.emit("dry_sunny", 0.0)

	var bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
	if ProfileState != null:
		var prof_bus: String = ProfileState.active_bus_id.strip_edges()
		if not prof_bus.is_empty():
			bus_id = prof_bus

	if _bus_controller != null:
		_bus_controller.initialize_bus(bus_id)
		if _env_lighting != null:
			if _env_lighting.has_method("register_bus_reflection_probe") and _bus_controller.has_method("get_reflection_probe"):
				var bus_probe: ReflectionProbe = _bus_controller.call("get_reflection_probe") as ReflectionProbe
				if bus_probe != null:
					_env_lighting.call("register_bus_reflection_probe", bus_probe)
			if _env_lighting.has_method("get_mirror_environment"):
				var cam_rig: Node3D = _bus_controller.get_camera_rig()
				if cam_rig != null and cam_rig.has_method("set_mirror_environment"):
					var mirror_env: Environment = _env_lighting.call("get_mirror_environment") as Environment
					if mirror_env != null:
						cam_rig.call("set_mirror_environment", mirror_env)
		if _world_streamer != null:
			var spawn_xf: Transform3D = _world_streamer.get_zone_spawn_transform(spawn_zone)
			_bus_controller.teleport_to_transform(spawn_xf)
			_bus_controller.set_wetness(_world_streamer.get_wetness())
			_sync_bus_road_zone(spawn_zone)

	if _driving_hud != null:
		_driving_hud.bind_context(_bus_controller, _world_streamer, _env_lighting)
	if _telemetry_overlay != null:
		_telemetry_overlay.bind_bus(_bus_controller)
	if _settings_modal != null:
		_settings_modal.set_in_game_mode(true)
		_settings_modal.bind_bus(_bus_controller)

	var bus_pos: Vector3 = _get_bus_world_position()
	if _world_streamer != null:
		_world_streamer.update_focus_position(bus_pos)
		var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
		_sync_bus_road_zone(str(progress.get("zone_id", spawn_zone)))
		if _driving_hud != null:
			_driving_hud.update_route_progress(progress)
	_update_reflection_probe(bus_pos, true)


func _connect_signals() -> void:
	if _settings_modal != null and not _settings_modal.modal_visibility_changed.is_connected(_on_settings_modal_visibility_changed):
		_settings_modal.modal_visibility_changed.connect(_on_settings_modal_visibility_changed)
	if _pause_menu != null:
		if not _pause_menu.pause_visibility_changed.is_connected(_on_pause_visibility_changed):
			_pause_menu.pause_visibility_changed.connect(_on_pause_visibility_changed)
		if not _pause_menu.open_settings_requested.is_connected(_on_pause_open_settings):
			_pause_menu.open_settings_requested.connect(_on_pause_open_settings)
		if not _pause_menu.return_to_garage_requested.is_connected(_on_return_to_garage):
			_pause_menu.return_to_garage_requested.connect(_on_return_to_garage)
	if EventBus == null:
		return
	if not EventBus.sandbox_teleport_requested.is_connected(_on_sandbox_teleport_requested):
		EventBus.sandbox_teleport_requested.connect(_on_sandbox_teleport_requested)
	if not EventBus.sandbox_rescue_requested.is_connected(_on_sandbox_rescue_requested):
		EventBus.sandbox_rescue_requested.connect(_on_sandbox_rescue_requested)
	if not EventBus.weather_changed.is_connected(_on_weather_changed):
		EventBus.weather_changed.connect(_on_weather_changed)
	if not EventBus.request_pause_toggle.is_connected(_on_request_pause_toggle):
		EventBus.request_pause_toggle.connect(_on_request_pause_toggle)
	if not EventBus.request_return_to_garage.is_connected(_on_return_to_garage):
		EventBus.request_return_to_garage.connect(_on_return_to_garage)


func _disconnect_signals() -> void:
	if _settings_modal != null and is_instance_valid(_settings_modal):
		if _settings_modal.modal_visibility_changed.is_connected(_on_settings_modal_visibility_changed):
			_settings_modal.modal_visibility_changed.disconnect(_on_settings_modal_visibility_changed)
	if _pause_menu != null and is_instance_valid(_pause_menu):
		if _pause_menu.pause_visibility_changed.is_connected(_on_pause_visibility_changed):
			_pause_menu.pause_visibility_changed.disconnect(_on_pause_visibility_changed)
		if _pause_menu.open_settings_requested.is_connected(_on_pause_open_settings):
			_pause_menu.open_settings_requested.disconnect(_on_pause_open_settings)
		if _pause_menu.return_to_garage_requested.is_connected(_on_return_to_garage):
			_pause_menu.return_to_garage_requested.disconnect(_on_return_to_garage)
	if EventBus == null:
		return
	if EventBus.sandbox_teleport_requested.is_connected(_on_sandbox_teleport_requested):
		EventBus.sandbox_teleport_requested.disconnect(_on_sandbox_teleport_requested)
	if EventBus.sandbox_rescue_requested.is_connected(_on_sandbox_rescue_requested):
		EventBus.sandbox_rescue_requested.disconnect(_on_sandbox_rescue_requested)
	if EventBus.weather_changed.is_connected(_on_weather_changed):
		EventBus.weather_changed.disconnect(_on_weather_changed)
	if EventBus.request_pause_toggle.is_connected(_on_request_pause_toggle):
		EventBus.request_pause_toggle.disconnect(_on_request_pause_toggle)
	if EventBus.request_return_to_garage.is_connected(_on_return_to_garage):
		EventBus.request_return_to_garage.disconnect(_on_return_to_garage)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var key_ev: InputEventKey = event as InputEventKey
		if key_ev.pressed and not key_ev.echo and (key_ev.keycode == KEY_ESCAPE or key_ev.keycode == KEY_M):
			_on_request_pause_toggle()
			get_viewport().set_input_as_handled()


func _process(delta: float) -> void:
	if get_tree().paused:
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	var phys: _VehiclePhysicsScript = _bus_controller.get_physics()
	if phys == null or not is_instance_valid(phys):
		return

	var bus_pos: Vector3 = phys.global_position
	if _world_streamer != null and is_instance_valid(_world_streamer):
		_world_streamer.update_focus_position(bus_pos)

		_route_progress_accum += clampf(delta, 0.0, 0.1)
		if _route_progress_accum >= ROUTE_PROGRESS_INTERVAL_SEC:
			_route_progress_accum = 0.0
			var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
			_sync_bus_road_zone(str(progress.get("zone_id", DEFAULT_SPAWN_ZONE)))
			if _driving_hud != null and is_instance_valid(_driving_hud):
				_driving_hud.update_route_progress(progress)

	_update_reflection_probe(bus_pos, false)


func _get_bus_world_position() -> Vector3:
	if _bus_controller != null and is_instance_valid(_bus_controller):
		var phys: _VehiclePhysicsScript = _bus_controller.get_physics()
		if phys != null and is_instance_valid(phys):
			return phys.global_position
		return _bus_controller.global_position
	return Vector3.ZERO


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


func _sync_bus_wetness() -> void:
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	_bus_controller.set_wetness(_world_streamer.get_wetness())


func _sync_bus_road_zone(zone_id: String) -> void:
	var clean_zone: String = zone_id.strip_edges().to_lower()
	if clean_zone.is_empty():
		clean_zone = DEFAULT_SPAWN_ZONE
	if clean_zone == _last_road_zone_id:
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	_last_road_zone_id = clean_zone
	if _bus_controller.has_method("set_road_zone_id"):
		_bus_controller.call("set_road_zone_id", clean_zone)


func _zone_label_localized(zone_id: String) -> String:
	if Localization != null:
		return Localization.get_zone_label(zone_id)
	match zone_id.strip_edges().to_lower():
		"bumps":
			return "Đường Lồi Lõm"
		"mountain":
			return "Dốc Đèo 10%"
		"highway":
			return "Quốc Lộ 4 Làn"
		_:
			return "Sân Bến Xe"


func _on_sandbox_teleport_requested(zone_id: String) -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	var spawn_xf: Transform3D = _world_streamer.get_zone_spawn_transform(zone_id)
	_bus_controller.teleport_to_transform(spawn_xf)
	_sync_bus_wetness()
	_sync_bus_road_zone(zone_id)

	var bus_pos: Vector3 = _get_bus_world_position()
	_world_streamer.update_focus_position(bus_pos)
	_update_reflection_probe(bus_pos, true)
	var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
	_sync_bus_road_zone(str(progress.get("zone_id", zone_id)))
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.update_route_progress(progress)
		var prefix: String = "Teleport: " if (Localization != null and Localization.get_language() == Localization.LANG_EN) else "Dịch chuyển: "
		_driving_hud.show_toast(prefix + _zone_label_localized(zone_id), 1.8)


func _on_sandbox_rescue_requested() -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return

	var bus_pos: Vector3 = _get_bus_world_position()
	var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
	var s_m: float = float(progress.get("s_m", 0.0))
	var zone_id: String = str(progress.get("zone_id", DEFAULT_SPAWN_ZONE)).strip_edges().to_lower()
	var sample: Dictionary = _world_streamer.get_spline_sample_at_s(s_m)

	var pos: Vector3 = sample.get("pos", Vector3.ZERO) as Vector3
	var forward: Vector3 = (sample.get("forward", Vector3.FORWARD) as Vector3)
	var right: Vector3 = (sample.get("right", Vector3.RIGHT) as Vector3)
	var up: Vector3 = (sample.get("up", Vector3.UP) as Vector3)
	if forward.length_squared() < 0.0001:
		forward = Vector3.FORWARD
	if right.length_squared() < 0.0001:
		right = Vector3.RIGHT
	if up.length_squared() < 0.0001:
		up = Vector3.UP
	forward = forward.normalized()
	right = right.normalized()
	up = up.normalized()

	# Clear concrete highway median on divided 4-lane highway (BUG-V010-009)
	var lane_offset_m: float = HIGHWAY_RESCUE_LANE_OFFSET_M if zone_id == "highway" else 0.0
	var safe_pos: Vector3 = pos + right * lane_offset_m + up * RESCUE_CLEARANCE_Y_M
	var safe_basis: Basis = Basis(right, up, -forward).orthonormalized()
	var safe_xf: Transform3D = Transform3D(safe_basis, safe_pos)

	_bus_controller.rescue_upright(safe_xf)
	_sync_bus_road_zone(zone_id)
	_world_streamer.update_focus_position(safe_pos)
	_update_reflection_probe(safe_pos, false)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		var rescue_msg: String = Localization.t("hud_rescue_done") if Localization != null else "Đã cứu hộ xe về làn an toàn"
		_driving_hud.show_toast(rescue_msg, 1.8)


func _on_weather_changed(_weather_id: String, _rain_intensity: float) -> void:
	call_deferred("_sync_bus_wetness")


func _sync_hud_visibility_for_modals() -> void:
	var settings_open: bool = _settings_modal != null and is_instance_valid(_settings_modal) and _settings_modal.is_open()
	var pause_open: bool = _pause_menu != null and is_instance_valid(_pause_menu) and _pause_menu.is_open()
	var any_modal_open: bool = settings_open or pause_open
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.set_hud_visible_for_modal(not any_modal_open)
	if _telemetry_overlay != null and is_instance_valid(_telemetry_overlay):
		_telemetry_overlay.set_hud_visible_for_modal(not any_modal_open)


func _on_request_pause_toggle() -> void:
	if _settings_modal != null and is_instance_valid(_settings_modal) and _settings_modal.is_open():
		_settings_modal.close_modal()
		return
	if _pause_menu != null and is_instance_valid(_pause_menu):
		if not _pause_menu.is_open() and _bus_controller != null and is_instance_valid(_bus_controller):
			_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
		_pause_menu.toggle_pause()
		return
	if _settings_modal != null and is_instance_valid(_settings_modal):
		if not _settings_modal.is_open() and _bus_controller != null and is_instance_valid(_bus_controller):
			_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
		_settings_modal.toggle_modal()


func _on_pause_visibility_changed(is_open: bool) -> void:
	if is_open and _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_sync_hud_visibility_for_modals()


func _on_pause_open_settings() -> void:
	if _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.visible = false
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.set_in_game_mode(true)
		_settings_modal.open_modal()


func _on_settings_modal_visibility_changed(is_open: bool) -> void:
	if is_open and _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_sync_hud_visibility_for_modals()


func _on_return_to_garage() -> void:
	if _returning_to_garage:
		return
	_returning_to_garage = true
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	if _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.visible = false
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.visible = false
	var tree: SceneTree = get_tree()
	if tree == null:
		_returning_to_garage = false
		return
	tree.paused = false
	BootSplash.launch_scene_transition(tree, MAIN_MENU_SCENE_PATH, "boot_return_garage")
