extends Node

# Entry Scene Controller Thin Facade -- Bus Simulator Viet Nam (v0.2.15 -- ADR-0007 + ADR-0008 Rev 6.4)
# Delegates world session / >8 km floating-origin rebase / deferred cross-sector teleport / FieldInteract
# to scenes/main/MainWorldSession.gd, modal / pause / photo / map / lifecycle orchestration to
# scenes/main/MainModalCoordinator.gd, and rescue / emergency service / anti-stuck / bus reset to
# scenes/main/MainRescueAndTrip.gd with strict pause safety and 0 orphan leaks.

const _BusControllerScript := preload("res://gameplay/BusController.gd")
const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _AudioManagerScript := preload("res://world/AudioManager.gd")
const _DrivingHUDScript := preload("res://ui/DrivingHUD.gd")
const _TelemetryOverlayScript := preload("res://ui/TelemetryOverlay.gd")
const _PauseMenuScript := preload("res://ui/PauseMenu.gd")
const _TripTrackerScript := preload("res://ui/pause/TripSessionTracker.gd")
const _PhotoModeScript := preload("res://ui/pause/PhotoModeController.gd")
const _FullRouteMapScript := preload("res://ui/hud/HudFullRouteMap.gd")
const _FieldInteractScript := preload("res://world/interact/FieldInteractController.gd")
const _RescueHelperScript := preload("res://scenes/main/MainRescueAndTrip.gd")
const _WorldSessionScript := preload("res://scenes/main/MainWorldSession.gd")
const _ModalCoordScript := preload("res://scenes/main/MainModalCoordinator.gd")

const DEFAULT_ROUTE_ID: String = _WorldSessionScript.DEFAULT_ROUTE_ID
const DEFAULT_SPAWN_ZONE: String = _WorldSessionScript.DEFAULT_SPAWN_ZONE
const MAIN_MENU_SCENE_PATH: String = _ModalCoordScript.MAIN_MENU_SCENE_PATH
const VALID_ZONES: Array[String] = ["yard", "bumps", "mountain", "highway"]
const ROUTE_PROGRESS_INTERVAL_SEC: float = 0.10
const STATE_SAVE_INTERVAL_SEC: float = 5.0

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

var _active_route_id: String = DEFAULT_ROUTE_ID
var _initial_spawn_zone: String = DEFAULT_SPAWN_ZONE
var _trip_tracker: _TripTrackerScript = _TripTrackerScript.new()
var _rescue_helper: _RescueHelperScript = _RescueHelperScript.new()
var _world_session: _WorldSessionScript = _WorldSessionScript.new()
var _modal_coord: _ModalCoordScript = _ModalCoordScript.new()
var _photo_mode: _PhotoModeScript = null
var _full_route_map: _FullRouteMapScript = null
var _field_interact: _FieldInteractScript = null
var _route_progress_accum: float = 0.0
var _state_save_accum: float = 0.0


func _ready() -> void:
	if MenuBgm != null:
		MenuBgm.stop_immediate()
	if UISfx != null and UISfx.has_method("stop_horn_preview"):
		UISfx.stop_horn_preview()
	_ensure_v0123_overlays()
	_enforce_pause_modes()
	_world_session.bind_context(
		_world_container, _env_lighting, _world_streamer, _bus_controller,
		_driving_hud, _telemetry_overlay, _settings_modal, _pause_menu,
		_photo_mode, _full_route_map, _trip_tracker
	)
	_modal_coord.bind_context(
		self, _bus_controller, _driving_hud, _telemetry_overlay,
		_settings_modal, _pause_menu, _photo_mode, _full_route_map
	)
	_wire_signals(true)
	_initialize_world()


func _exit_tree() -> void:
	_persist_bus_state(false)
	_wire_signals(false)
	if _world_session != null:
		_world_session.cleanup()
		_world_session = null
	if _modal_coord != null:
		_modal_coord.cleanup()
		_modal_coord = null
	if _trip_tracker != null:
		_trip_tracker.cleanup()
		_trip_tracker = null
	if _rescue_helper != null:
		_rescue_helper.cleanup()
		_rescue_helper = null
	if _photo_mode != null and is_instance_valid(_photo_mode):
		_photo_mode.cleanup()
	if _full_route_map != null and is_instance_valid(_full_route_map):
		_full_route_map.cleanup()
	if _field_interact != null and is_instance_valid(_field_interact):
		_field_interact.clear_all_triggers()
	_photo_mode = null
	_full_route_map = null
	_field_interact = null
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		if _modal_coord != null:
			_modal_coord.on_app_lifecycle_background()
	elif what == NOTIFICATION_WM_GO_BACK_REQUEST:
		if _modal_coord != null:
			_modal_coord.on_android_back_pressed()


func get_active_route_id() -> String: return _active_route_id
func get_bus_controller() -> _BusControllerScript: return _bus_controller
func get_world_streamer() -> WorldStreamer: return _world_streamer
func get_env_lighting() -> EnvironmentLighting: return _env_lighting
func get_driving_hud() -> _DrivingHUDScript: return _driving_hud
func get_telemetry_overlay() -> _TelemetryOverlayScript: return _telemetry_overlay
func get_settings_modal() -> SettingsModal: return _settings_modal
func get_pause_menu() -> _PauseMenuScript: return _pause_menu
func get_photo_mode() -> _PhotoModeScript: return _photo_mode
func get_full_route_map() -> _FullRouteMapScript: return _full_route_map
func get_field_interact_controller() -> _FieldInteractScript: return _field_interact
func get_trip_summary() -> Dictionary: return _trip_tracker.get_summary() if _trip_tracker != null else {}


func open_photo_mode() -> void:
	if _modal_coord != null:
		_modal_coord.open_photo_mode()


func open_full_route_map(emit_bus: bool = true) -> void:
	if _modal_coord != null:
		_modal_coord.open_full_route_map(emit_bus)


func restart_trip() -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	if _modal_coord != null:
		_modal_coord.close_all_modals_for_restart()
	if _world_session != null:
		_world_session.reset_world_origin_if_needed()
	var spawn_xf: Transform3D = _world_streamer.get_zone_spawn_transform(_initial_spawn_zone)
	if _rescue_helper != null:
		_rescue_helper.reset_bus_for_restart(_bus_controller, spawn_xf)
		_rescue_helper.reset_stuck_state()
	if _world_session != null:
		_world_session.sync_bus_wetness()
		_world_session.sync_bus_road_zone(_initial_spawn_zone)
	var bus_pos: Vector3 = _get_bus_world_position()
	_world_streamer.update_focus_position(bus_pos, true)
	if _world_session != null:
		_world_session.arm_deferred_tp(spawn_xf)
		_world_session.update_reflection_probe(bus_pos, true)
		_world_session.sync_environment_altitude(bus_pos)
		_world_session.reset_trip_tracker(bus_pos)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.reset_trip_hud()
		var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
		_driving_hud.update_route_progress(progress)
		var msg: String = Localization.t("pause_restart_done") if Localization != null else "Đã đặt lại chuyến đi từ đầu"
		_driving_hud.show_toast(msg, 2.0)
	if _modal_coord != null:
		_modal_coord.sync_hud_visibility_for_modals()


func _ensure_v0123_overlays() -> void:
	if _ui_layer == null:
		return
	if _full_route_map == null:
		_full_route_map = _FullRouteMapScript.new()
		_full_route_map.name = "HudFullRouteMap"
		_ui_layer.add_child(_full_route_map)
	if _photo_mode == null:
		_photo_mode = _PhotoModeScript.new()
		_photo_mode.name = "PhotoModeController"
		_ui_layer.add_child(_photo_mode)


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
	if _full_route_map != null:
		_full_route_map.process_mode = Node.PROCESS_MODE_ALWAYS
	if _photo_mode != null:
		_photo_mode.process_mode = Node.PROCESS_MODE_ALWAYS


func _initialize_world() -> void:
	if _world_session == null:
		return
	var init_info: Dictionary = _world_session.initialize_world()
	_active_route_id = str(init_info.get("route_id", DEFAULT_ROUTE_ID))
	_initial_spawn_zone = str(init_info.get("spawn_zone", DEFAULT_SPAWN_ZONE))
	_field_interact = init_info.get("field_interact", null) as _FieldInteractScript


func _wire_signals(do_connect: bool) -> void:
	var node_pairs: Array = [
		[_settings_modal, "modal_visibility_changed", _on_settings_modal_visibility_changed],
		[_pause_menu, "pause_visibility_changed", _on_pause_visibility_changed],
		[_pause_menu, "open_settings_requested", _on_pause_open_settings],
		[_pause_menu, "return_to_garage_requested", _on_return_to_garage],
		[_pause_menu, "restart_trip_requested", restart_trip],
		[_pause_menu, "photo_mode_requested", open_photo_mode],
		[_photo_mode, "photo_mode_closed", _on_photo_mode_closed],
		[_full_route_map, "map_visibility_changed", _on_full_map_visibility_changed],
	]
	for item: Array in node_pairs:
		var obj: Object = item[0] as Object
		var sig: String = str(item[1])
		var cb: Callable = item[2] as Callable
		if obj == null or not is_instance_valid(obj) or not obj.has_signal(sig):
			continue
		if do_connect and not obj.is_connected(sig, cb):
			obj.connect(sig, cb)
		elif (not do_connect) and obj.is_connected(sig, cb):
			obj.disconnect(sig, cb)
	if EventBus == null:
		return
	var bus_pairs: Array = [
		["sandbox_teleport_requested", _on_sandbox_teleport_requested],
		["sandbox_rescue_requested", _on_sandbox_rescue_requested],
		["bus_emergency_service_requested", _on_emergency_service_requested],
		["weather_changed", _on_weather_changed],
		["request_pause_toggle", _on_request_pause_toggle],
		["request_return_to_garage", _on_return_to_garage],
		["request_restart_trip", restart_trip],
		["full_route_map_toggled", _on_event_full_route_map_toggled],
		["traffic_violation", _on_traffic_violation],
		["world_sector_changed", _on_world_sector_changed],
		["field_interact_completed", _on_field_interact_completed],
	]
	for pair: Array in bus_pairs:
		var sig: String = str(pair[0])
		var cb: Callable = pair[1] as Callable
		if not EventBus.has_signal(sig):
			continue
		if do_connect and not EventBus.is_connected(sig, cb):
			EventBus.connect(sig, cb)
		elif (not do_connect) and EventBus.is_connected(sig, cb):
			EventBus.disconnect(sig, cb)


func _unhandled_input(event: InputEvent) -> void:
	if not GameConstants.allow_dev_desktop_input():
		return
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

	var dt: float = clampf(delta, 0.0, 0.1)
	var bus_pos: Vector3 = phys.global_position
	if _trip_tracker != null:
		var snap: Dictionary = phys.get_telemetry_snapshot()
		_trip_tracker.step(dt, bus_pos, float(snap.get("fuel_liters", -1.0)), phys.get_integrity_ratio(), phys.is_engine_running())
		if _driving_hud != null and is_instance_valid(_driving_hud):
			_driving_hud.set_trip_distance_m(_trip_tracker.trip_distance_m)

	if _world_streamer != null and is_instance_valid(_world_streamer):
		_world_streamer.update_focus_position(bus_pos)
		var rebase_delta: Vector3 = _world_streamer.check_and_rebase_origin(bus_pos)
		if rebase_delta.length_squared() > 1e-8 and _world_session != null:
			_world_session.apply_live_origin_rebase(rebase_delta)
			bus_pos = phys.global_position
		var roff: Vector3 = _world_streamer.get_route_world_offset()
		if _field_interact != null and is_instance_valid(_field_interact):
			_field_interact.set_world_origin_offset(roff)
		if _driving_hud != null and is_instance_valid(_driving_hud):
			_driving_hud.set_world_origin_offset(roff)

		_route_progress_accum += dt
		if _route_progress_accum >= ROUTE_PROGRESS_INTERVAL_SEC:
			_route_progress_accum = 0.0
			var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
			var offroad_dist_m: float = _world_session.compute_offroad_dist_m(bus_pos, progress) if _world_session != null else 0.0
			if _world_session != null:
				_world_session.sync_bus_road_zone(str(progress.get("zone_id", _initial_spawn_zone)))
				if _world_session.has_method("sync_environment_altitude"):
					_world_session.sync_environment_altitude(bus_pos)
			if _driving_hud != null and is_instance_valid(_driving_hud):
				_driving_hud.update_route_progress(progress)
			if _rescue_helper != null:
				_rescue_helper.update_smart_stuck_detector(phys, offroad_dist_m, ROUTE_PROGRESS_INTERVAL_SEC)

	_state_save_accum += dt
	if _state_save_accum >= STATE_SAVE_INTERVAL_SEC:
		_state_save_accum = 0.0
		_persist_bus_state(false)
	_update_reflection_probe(bus_pos, false)


func _persist_bus_state(save_to_disk: bool = false) -> void:
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.sync_state_to_profile(save_to_disk)


# Forwarding delegates preserved for MainRescueAndTrip.gd, signal wiring & domain tests
func _get_bus_world_position() -> Vector3: return _world_session.get_bus_world_position() if _world_session != null else Vector3.ZERO
func _sync_bus_wetness() -> void:
	if _world_session != null: _world_session.sync_bus_wetness()
func _sync_bus_road_zone(zone_id: String) -> void:
	if _world_session != null: _world_session.sync_bus_road_zone(zone_id)
func _update_reflection_probe(focus_pos: Vector3, force: bool = false) -> void:
	if _world_session != null: _world_session.update_reflection_probe(focus_pos, force)
func _apply_live_origin_rebase(delta: Vector3) -> void:
	if _world_session != null: _world_session.apply_live_origin_rebase(delta)
func _on_sandbox_teleport_requested(zone_id: String) -> void:
	if _world_session != null: _world_session.handle_sandbox_teleport(zone_id)
func _on_sandbox_rescue_requested() -> void:
	if _rescue_helper != null: _rescue_helper.perform_rescue(self, _world_streamer, _bus_controller, _driving_hud, _trip_tracker, _initial_spawn_zone)
func _on_emergency_service_requested(service_kind: String) -> void:
	if _rescue_helper != null: _rescue_helper.perform_emergency_service(service_kind, self, _world_streamer, _bus_controller, _driving_hud, _trip_tracker, _initial_spawn_zone)
func _on_weather_changed(_weather_id: String, _rain_intensity: float) -> void: call_deferred("_sync_bus_wetness")
func _on_request_pause_toggle() -> void:
	if _modal_coord != null: _modal_coord.on_request_pause_toggle()
func _on_pause_visibility_changed(is_open: bool) -> void:
	if _modal_coord != null: _modal_coord.on_pause_visibility_changed(is_open)
func _on_photo_mode_closed(return_to_pause: bool) -> void:
	if _modal_coord != null: _modal_coord.on_photo_mode_closed(return_to_pause)
func _on_event_full_route_map_toggled(should_open: bool) -> void:
	if _modal_coord != null: _modal_coord.on_event_full_route_map_toggled(should_open)
func _on_full_map_visibility_changed(is_open: bool) -> void:
	if _modal_coord != null: _modal_coord.on_full_map_visibility_changed(is_open)
func _on_pause_open_settings() -> void:
	if _modal_coord != null: _modal_coord.on_pause_open_settings()
func _on_settings_modal_visibility_changed(is_open: bool) -> void:
	if _modal_coord != null: _modal_coord.on_settings_modal_visibility_changed(is_open)
func _on_traffic_violation(code: String, _fine_vnd: int, _label_vi: String) -> void:
	if _trip_tracker != null: _trip_tracker.record_violation(code)
func _on_world_sector_changed(route_id: String, sector_id: String, loaded_sectors: PackedStringArray) -> void:
	if _world_session != null: _world_session.on_world_sector_changed(route_id, sector_id, loaded_sectors)
func _on_field_interact_completed(trigger_id: String, kind: String, summary: Dictionary) -> void:
	if _world_session != null: _world_session.on_field_interact_completed(trigger_id, kind, summary)
func _on_return_to_garage() -> void:
	if _modal_coord != null: _modal_coord.on_return_to_garage()
