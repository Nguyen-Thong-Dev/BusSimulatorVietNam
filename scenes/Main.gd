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
const _TripTrackerScript := preload("res://ui/pause/TripSessionTracker.gd")
const _PhotoModeScript := preload("res://ui/pause/PhotoModeController.gd")
const _FullRouteMapScript := preload("res://ui/hud/HudFullRouteMap.gd")
const _RescueHelperScript := preload("res://scenes/main/MainRescueAndTrip.gd")
const _FieldInteractScript := preload("res://world/interact/FieldInteractController.gd")

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const DEFAULT_SPAWN_ZONE: String = "yard"
const MAIN_MENU_SCENE_PATH: String = "res://scenes/MainMenu.tscn"
const VALID_ZONES: Array[String] = ["yard", "bumps", "mountain", "highway"]
const ROUTE_PROGRESS_INTERVAL_SEC: float = 0.10
const REFLECTION_PROBE_UPDATE_DIST_M: float = 75.0
const REFLECTION_PROBE_UPDATE_DIST_SQ: float = REFLECTION_PROBE_UPDATE_DIST_M * REFLECTION_PROBE_UPDATE_DIST_M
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
var _photo_mode: _PhotoModeScript = null
var _full_route_map: _FullRouteMapScript = null
var _field_interact: _FieldInteractScript = null
var _loaded_interact_sectors: PackedStringArray = PackedStringArray()
var _route_progress_accum: float = 0.0
var _state_save_accum: float = 0.0
var _last_probe_update_pos: Vector3 = Vector3.ZERO
var _has_probe_update_pos: bool = false
var _last_road_zone_id: String = ""; var _returning_to_garage: bool = false
var _pending_tp_xf: Transform3D = Transform3D.IDENTITY; var _has_pending_tp: bool = false


func _ready() -> void:
	if MenuBgm != null:
		MenuBgm.stop_immediate()
	if UISfx != null and UISfx.has_method("stop_horn_preview"):
		UISfx.stop_horn_preview()
	_ensure_v0123_overlays()
	_enforce_pause_modes()
	_connect_signals()
	_initialize_world()


func _exit_tree() -> void:
	_persist_bus_state(false)
	_disconnect_signals()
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
	_photo_mode = null; _full_route_map = null; _field_interact = null; _loaded_interact_sectors = PackedStringArray()
	_last_road_zone_id = ""; _has_pending_tp = false
	if is_inside_tree() and get_tree() != null: get_tree().paused = false


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_on_app_lifecycle_background()
	elif what == NOTIFICATION_WM_GO_BACK_REQUEST:
		_on_android_back_pressed()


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
	# Consume optional Free Mode departure launch config from MainMenu (empty => preserve exact default Yard/Day/Dry)
	var req_zone: String = DEFAULT_SPAWN_ZONE
	var req_route_id: String = DEFAULT_ROUTE_ID
	var has_launch_cfg: bool = false
	var launch_time_preset: int = -1
	var launch_has_wet: bool = false
	var launch_wet: bool = false
	if ProfileState != null and not ProfileState.pending_launch_config.is_empty():
		var cfg: Dictionary = ProfileState.pending_launch_config.duplicate()
		ProfileState.pending_launch_config.clear()
		has_launch_cfg = true
		var cand_route: String = str(cfg.get("route_id", "")).strip_edges()
		if not cand_route.is_empty():
			if DataCatalog != null and DataCatalog.has_method("get_route_by_id"):
				var rmeta: Dictionary = DataCatalog.call("get_route_by_id", cand_route) as Dictionary
				if not rmeta.is_empty():
					req_route_id = cand_route
		req_zone = str(cfg.get("zone_id", DEFAULT_SPAWN_ZONE)).strip_edges().to_lower()
		if cfg.has("time_preset"):
			launch_time_preset = clampi(int(cfg["time_preset"]), GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
		if cfg.has("wet"):
			launch_has_wet = true
			launch_wet = bool(cfg["wet"])
	_active_route_id = req_route_id

	if _world_streamer != null:
		_world_streamer.initialize_route(_active_route_id)
		if _pause_menu != null:
			_pause_menu.set_route_zones(_active_route_id, _world_streamer.get_zones_info())
	var spawn_zone: String = _resolve_spawn_zone(req_zone)
	_initial_spawn_zone = spawn_zone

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

	var init_spawn_xf: Transform3D = Transform3D.IDENTITY; var has_init_xf: bool = false
	if _bus_controller != null:
		_bus_controller.initialize_bus(bus_id)
		if _env_lighting != null:
			if _env_lighting.has_method("register_bus_reflection_probe") and _bus_controller.has_method("get_reflection_probe"):
				var bus_probe: ReflectionProbe = _bus_controller.call("get_reflection_probe") as ReflectionProbe
				if bus_probe != null: _env_lighting.call("register_bus_reflection_probe", bus_probe)
			if _env_lighting.has_method("get_mirror_environment"):
				var cam_rig: Node3D = _bus_controller.get_camera_rig()
				if cam_rig != null and cam_rig.has_method("set_mirror_environment"):
					var mirror_env: Environment = _env_lighting.call("get_mirror_environment") as Environment
					if mirror_env != null: cam_rig.call("set_mirror_environment", mirror_env)
		if _world_streamer != null:
			init_spawn_xf = _world_streamer.get_zone_spawn_transform(spawn_zone); has_init_xf = true
			_bus_controller.teleport_to_transform(init_spawn_xf)
			_bus_controller.set_wetness(_world_streamer.get_wetness())
			_sync_bus_road_zone(spawn_zone)

	if _driving_hud != null: _driving_hud.bind_context(_bus_controller, _world_streamer, _env_lighting, _active_route_id)
	if _telemetry_overlay != null: _telemetry_overlay.bind_bus(_bus_controller)
	if _settings_modal != null: _settings_modal.set_in_game_mode(true); _settings_modal.bind_bus(_bus_controller)
	if _photo_mode != null: _photo_mode.bind_context(_bus_controller, _env_lighting, _world_streamer)
	if _full_route_map != null: _full_route_map.bind_context(_bus_controller, _active_route_id)
	_init_field_interact_controller()

	var bus_pos: Vector3 = _get_bus_world_position()
	_reset_trip_tracker(bus_pos)
	if _world_streamer != null:
		_world_streamer.update_focus_position(bus_pos)
		if has_init_xf: _arm_deferred_tp(init_spawn_xf)
		var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
		_sync_bus_road_zone(str(progress.get("zone_id", spawn_zone)))
		if _driving_hud != null: _driving_hud.update_route_progress(progress)
	_update_reflection_probe(bus_pos, true)


func _connect_signals() -> void:
	_wire_signals(true)


func _disconnect_signals() -> void:
	_wire_signals(false)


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
		var sig: String = str(item[1]); var cb: Callable = item[2] as Callable
		if obj == null or not is_instance_valid(obj) or not obj.has_signal(sig): continue
		if do_connect and not obj.is_connected(sig, cb): obj.connect(sig, cb)
		elif (not do_connect) and obj.is_connected(sig, cb): obj.disconnect(sig, cb)
	if EventBus == null: return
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
		var sig: String = str(pair[0]); var cb: Callable = pair[1] as Callable
		if not EventBus.has_signal(sig): continue
		if do_connect and not EventBus.is_connected(sig, cb): EventBus.connect(sig, cb)
		elif (not do_connect) and EventBus.is_connected(sig, cb): EventBus.disconnect(sig, cb)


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

	var dt: float = clampf(delta, 0.0, 0.1)
	var bus_pos: Vector3 = phys.global_position
	if _trip_tracker != null:
		var snap: Dictionary = phys.get_telemetry_snapshot()
		_trip_tracker.step(dt, bus_pos, float(snap.get("fuel_liters", -1.0)), phys.get_integrity_ratio(), phys.is_engine_running())
		if _driving_hud != null and is_instance_valid(_driving_hud):
			_driving_hud.set_trip_distance_m(_trip_tracker.trip_distance_m)
	var offroad_dist_m: float = 0.0
	if _world_streamer != null and is_instance_valid(_world_streamer):
		_world_streamer.update_focus_position(bus_pos)
		var rebase_delta: Vector3 = _world_streamer.check_and_rebase_origin(bus_pos)
		if rebase_delta.length_squared() > 1e-8:
			_apply_live_origin_rebase(rebase_delta)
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
			offroad_dist_m = _compute_offroad_dist_m(bus_pos, progress)
			_sync_bus_road_zone(str(progress.get("zone_id", _initial_spawn_zone)))
			if _driving_hud != null and is_instance_valid(_driving_hud):
				_driving_hud.update_route_progress(progress)
			_update_smart_stuck_detector(phys, offroad_dist_m, ROUTE_PROGRESS_INTERVAL_SEC)

	_state_save_accum += dt
	if _state_save_accum >= STATE_SAVE_INTERVAL_SEC:
		_state_save_accum = 0.0
		_persist_bus_state(false)

	_update_reflection_probe(bus_pos, false)


func _apply_live_origin_rebase(delta: Vector3) -> void:
	if not delta.is_finite() or delta.length_squared() <= 1e-8:
		return
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.apply_origin_shift(delta)
		var cam_rig: Node = _bus_controller.get_camera_rig()
		if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("apply_origin_shift"):
			cam_rig.call("apply_origin_shift", delta)
	if _trip_tracker != null and _trip_tracker.has_method("shift_origin"):
		_trip_tracker.call("shift_origin", delta)
	if _has_probe_update_pos: _last_probe_update_pos += delta
	if _has_pending_tp: _pending_tp_xf.origin += delta
	var total_off: Vector3 = _world_streamer.get_route_world_offset() if (_world_streamer != null and is_instance_valid(_world_streamer)) else Vector3.ZERO
	if _field_interact != null and is_instance_valid(_field_interact):
		_field_interact.set_world_origin_offset(total_off)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.set_world_origin_offset(total_off)
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.has_method("set_world_origin_offset"):
		_full_route_map.call("set_world_origin_offset", total_off)
	if EventBus != null and EventBus.has_signal("world_origin_rebased"):
		EventBus.world_origin_rebased.emit(delta, total_off)


func _reset_world_origin_if_needed() -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer): return
	var reset_delta: Vector3 = _world_streamer.reset_world_origin()
	if reset_delta.length_squared() <= 1e-8: return
	if _field_interact != null and is_instance_valid(_field_interact): _field_interact.set_world_origin_offset(Vector3.ZERO)
	if _driving_hud != null and is_instance_valid(_driving_hud): _driving_hud.set_world_origin_offset(Vector3.ZERO)
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.has_method("set_world_origin_offset"): _full_route_map.call("set_world_origin_offset", Vector3.ZERO)
	if EventBus != null and EventBus.has_signal("world_origin_rebased"): EventBus.world_origin_rebased.emit(reset_delta, Vector3.ZERO)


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
		clean_zone = _initial_spawn_zone
	if clean_zone == _last_road_zone_id:
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	_last_road_zone_id = clean_zone
	if _bus_controller.has_method("set_road_zone_id"):
		_bus_controller.call("set_road_zone_id", clean_zone)


func _zone_label_localized(zone_id: String) -> String:
	var zid: String = zone_id.strip_edges().to_lower()
	if _active_route_id != "rt00_test_corridor" and _world_streamer != null and is_instance_valid(_world_streamer):
		var zones: Dictionary = _world_streamer.get_zones_info()
		var zm_v: Variant = zones.get(zid, zones.get(zone_id, null))
		if not (zm_v is Dictionary):
			for zv: Variant in zones.values():
				if zv is Dictionary and str((zv as Dictionary).get("id", "")).strip_edges().to_lower() == zid: zm_v = zv; break
		if zm_v is Dictionary:
			var zm: Dictionary = zm_v as Dictionary
			var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
			var lbl: String = str(zm.get("label_en" if is_en else "label_vi", "")).strip_edges()
			if lbl.is_empty(): lbl = str(zm.get("label_vi" if is_en else "label_en", zm.get("label", ""))).strip_edges()
			if not lbl.is_empty(): return lbl
	if Localization != null: return Localization.get_zone_label(zone_id)
	return {"bumps": "Đường Lồi Lõm", "mountain": "Dốc Đèo 10%", "highway": "Quốc Lộ 4 Làn"}.get(zid, "Sân Bến Xe")

func _on_sandbox_teleport_requested(zone_id: String) -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer): return
	if _bus_controller == null or not is_instance_valid(_bus_controller): return
	_reset_world_origin_if_needed()
	var spawn_xf: Transform3D = _world_streamer.get_zone_spawn_transform(zone_id)
	_bus_controller.teleport_to_transform(spawn_xf)
	_sync_bus_wetness()
	_sync_bus_road_zone(zone_id)

	var bus_pos: Vector3 = _get_bus_world_position()
	if _trip_tracker != null: _trip_tracker.notify_teleport(bus_pos)
	_world_streamer.update_focus_position(bus_pos, true); _arm_deferred_tp(spawn_xf)
	_update_reflection_probe(bus_pos, true)
	var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
	_sync_bus_road_zone(str(progress.get("zone_id", zone_id)))
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.update_route_progress(progress)
		var prefix: String = "Teleport: " if (Localization != null and Localization.get_language() == Localization.LANG_EN) else "Dịch chuyển: "
		_driving_hud.show_toast(prefix + _zone_label_localized(zone_id), 1.8)

func _on_sandbox_rescue_requested() -> void:
	if _rescue_helper != null: _rescue_helper.perform_rescue(self, _world_streamer, _bus_controller, _driving_hud, _trip_tracker, _initial_spawn_zone)

func _on_emergency_service_requested(service_kind: String) -> void:
	if _rescue_helper != null: _rescue_helper.perform_emergency_service(service_kind, self, _world_streamer, _bus_controller, _driving_hud, _trip_tracker, _initial_spawn_zone)

func _update_smart_stuck_detector(phys: _VehiclePhysicsScript, offroad_dist_m: float, step_dt: float) -> void:
	if _rescue_helper != null: _rescue_helper.update_smart_stuck_detector(phys, offroad_dist_m, step_dt)

func _reset_stuck_state() -> void:
	if _rescue_helper != null: _rescue_helper.reset_stuck_state()


func _persist_bus_state(save_to_disk: bool = false) -> void:
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.sync_state_to_profile(save_to_disk)


func _on_app_lifecycle_background() -> void:
	if _returning_to_garage:
		return
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_persist_bus_state(true)
	var settings_open: bool = _settings_modal != null and is_instance_valid(_settings_modal) and _settings_modal.is_open()
	var pause_open: bool = _pause_menu != null and is_instance_valid(_pause_menu) and _pause_menu.is_open()
	var photo_open: bool = _photo_mode != null and is_instance_valid(_photo_mode) and _photo_mode.is_open()
	var map_open: bool = _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.is_open()
	if not settings_open and not pause_open and not photo_open and not map_open and _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.set_trip_summary(get_trip_summary())
		_pause_menu.open_pause()


func _on_android_back_pressed() -> void:
	if _photo_mode != null and is_instance_valid(_photo_mode) and _photo_mode.is_open():
		if _photo_mode.is_ui_hidden(): _photo_mode.set_ui_hidden(false)
		else: _photo_mode.close_photo_mode(true)
		return
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.is_open():
		_full_route_map.close_map()
		return
	if _driving_hud != null and is_instance_valid(_driving_hud) and _driving_hud.is_seat_mirror_panel_open():
		_driving_hud.close_seat_mirror_panel()
		return
	_on_request_pause_toggle()


func _on_weather_changed(_weather_id: String, _rain_intensity: float) -> void:
	call_deferred("_sync_bus_wetness")


func _sync_hud_visibility_for_modals() -> void:
	var settings_open: bool = _settings_modal != null and is_instance_valid(_settings_modal) and _settings_modal.is_open()
	var pause_open: bool = _pause_menu != null and is_instance_valid(_pause_menu) and _pause_menu.is_open()
	var photo_open: bool = _photo_mode != null and is_instance_valid(_photo_mode) and _photo_mode.is_open()
	var map_open: bool = _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.is_open()
	var any_modal_open: bool = settings_open or pause_open or photo_open or map_open
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.set_hud_visible_for_modal(not any_modal_open)
	if _telemetry_overlay != null and is_instance_valid(_telemetry_overlay):
		_telemetry_overlay.set_hud_visible_for_modal(not any_modal_open)


func _on_request_pause_toggle() -> void:
	if _photo_mode != null and is_instance_valid(_photo_mode) and _photo_mode.is_open():
		if _photo_mode.is_ui_hidden(): _photo_mode.set_ui_hidden(false)
		else: _photo_mode.close_photo_mode(true)
		return
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.is_open():
		_full_route_map.close_map()
		return
	if _settings_modal != null and is_instance_valid(_settings_modal) and _settings_modal.is_open():
		if _settings_modal.is_submodal_open():
			_settings_modal.close_top_submodal()
		else:
			_settings_modal.close_modal()
		return
	if _pause_menu != null and is_instance_valid(_pause_menu):
		if not _pause_menu.is_open():
			if _bus_controller != null and is_instance_valid(_bus_controller):
				_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
			_pause_menu.set_trip_summary(get_trip_summary())
		_pause_menu.toggle_pause()
		return
	if _settings_modal != null and is_instance_valid(_settings_modal):
		if not _settings_modal.is_open() and _bus_controller != null and is_instance_valid(_bus_controller):
			_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
		_settings_modal.toggle_modal()


func _on_pause_visibility_changed(is_open: bool) -> void:
	if is_open:
		if _bus_controller != null and is_instance_valid(_bus_controller):
			_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
		if _pause_menu != null and is_instance_valid(_pause_menu):
			_pause_menu.set_trip_summary(get_trip_summary())
		_persist_bus_state(true)
	_sync_hud_visibility_for_modals()


func open_photo_mode() -> void:
	if _photo_mode == null or not is_instance_valid(_photo_mode):
		return
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	if _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.visible = false
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.is_open():
		_full_route_map.close_map()
	_photo_mode.open_photo_mode()
	_sync_hud_visibility_for_modals()


func _on_photo_mode_closed(return_to_pause: bool) -> void:
	if return_to_pause and _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.set_trip_summary(get_trip_summary())
		_pause_menu.open_pause()
	else:
		_sync_hud_visibility_for_modals()


func open_full_route_map(emit_bus: bool = true) -> void:
	if _full_route_map == null or not is_instance_valid(_full_route_map) or _full_route_map.is_open():
		return
	if _photo_mode != null and is_instance_valid(_photo_mode) and _photo_mode.is_open():
		return
	if _pause_menu != null and is_instance_valid(_pause_menu) and _pause_menu.is_open():
		return
	if _settings_modal != null and is_instance_valid(_settings_modal) and _settings_modal.is_open():
		return
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_full_route_map.open_map(emit_bus)
	_sync_hud_visibility_for_modals()


func _on_event_full_route_map_toggled(should_open: bool) -> void:
	if should_open:
		if _full_route_map != null and is_instance_valid(_full_route_map) and not _full_route_map.is_open():
			open_full_route_map(false)
	elif _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.is_open():
		_full_route_map.close_map(false)


func _on_full_map_visibility_changed(is_open: bool) -> void:
	if is_open and _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_sync_hud_visibility_for_modals()


func _on_traffic_violation(code: String, _fine_vnd: int, _label_vi: String) -> void:
	if _trip_tracker != null:
		_trip_tracker.record_violation(code)


func _reset_trip_tracker(start_pos: Vector3) -> void:
	if _trip_tracker == null:
		return
	var cur_fuel: float = -1.0
	var cur_hp: float = 1.0
	if _bus_controller != null and is_instance_valid(_bus_controller):
		var phys: _VehiclePhysicsScript = _bus_controller.get_physics()
		if phys != null and is_instance_valid(phys):
			cur_fuel = float(phys.get_telemetry_snapshot().get("fuel_liters", -1.0))
			cur_hp = phys.get_integrity_ratio()
	_trip_tracker.reset_trip(_initial_spawn_zone, start_pos, cur_fuel, cur_hp)


func restart_trip() -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	if _photo_mode != null and is_instance_valid(_photo_mode) and _photo_mode.is_open():
		_photo_mode.close_photo_mode(false)
	if _full_route_map != null and is_instance_valid(_full_route_map):
		if _full_route_map.is_open(): _full_route_map.close_map()
		_full_route_map.clear_waypoint()
	if _pause_menu != null and is_instance_valid(_pause_menu) and _pause_menu.is_open():
		_pause_menu.close_pause()
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	_reset_world_origin_if_needed()
	var spawn_xf: Transform3D = _world_streamer.get_zone_spawn_transform(_initial_spawn_zone)
	_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_bus_controller.teleport_to_transform(spawn_xf)
	_bus_controller.stop_engine()
	_bus_controller.set_auto_gear(GameConstants.AutoGear.PARK)
	_bus_controller.set_parking_brake(true)
	_bus_controller.set_retarder_level(0)
	_bus_controller.set_front_door_open(false)
	_bus_controller.set_luggage_doors_mode(GameConstants.LuggageDoorMode.CLOSED)
	_bus_controller.set_kneeling(false)
	_bus_controller.set_headlights(false)
	_bus_controller.set_high_beam(false)
	_bus_controller.set_flash_high_beam(false)
	_bus_controller.set_cabin_light_mode(0)
	_bus_controller.set_turn_signal(0)
	if _bus_controller.is_hazard_on():
		_bus_controller.toggle_hazard()
	_bus_controller.set_wiper_level(0)
	_reset_stuck_state()
	_sync_bus_wetness()
	_sync_bus_road_zone(_initial_spawn_zone)
	var bus_pos: Vector3 = _get_bus_world_position()
	_world_streamer.update_focus_position(bus_pos, true); _arm_deferred_tp(spawn_xf)
	_update_reflection_probe(bus_pos, true)
	_reset_trip_tracker(bus_pos)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.reset_trip_hud()
		var progress: Dictionary = _world_streamer.get_nearest_route_progress(bus_pos)
		_driving_hud.update_route_progress(progress)
		var msg: String = Localization.t("pause_restart_done") if Localization != null else "Đã đặt lại chuyến đi từ đầu"
		_driving_hud.show_toast(msg, 2.0)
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


func _compute_offroad_dist_m(bus_pos: Vector3, progress: Dictionary) -> float:
	var dist_m: float = absf(float(progress.get("lateral_m", progress.get("dist_m", 0.0))))
	if dist_m <= GameConstants.STUCK_OFFROAD_DIST_M or _world_streamer == null or not is_instance_valid(_world_streamer):
		return dist_m
	if not _world_streamer.has_method("get_sector_streamer"):
		return dist_m
	var ss: Node = _world_streamer.call("get_sector_streamer") as Node
	if ss == null or not is_instance_valid(ss) or not ss.has_method("get_road_graph"):
		return dist_m
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted
	var roff: Vector3 = ss.call("get_route_world_offset") as Vector3 if ss.has_method("get_route_world_offset") else Vector3.ZERO
	if rg != null and rg.has_method("query_nearest_drivable_surface"):
		var ns: Dictionary = rg.call("query_nearest_drivable_surface", Vector2(bus_pos.x + roff.x, bus_pos.z + roff.z)) as Dictionary
		if bool(ns.get("found", false)):
			return maxf(0.0, float(ns.get("dist_m", dist_m)) - float(ns.get("half_w", 0.0)))
	return dist_m


func _resolve_spawn_zone(req_zone: String) -> String:
	var clean: String = req_zone.strip_edges().to_lower()
	var zinfo: Dictionary = _world_streamer.get_zones_info() if (_world_streamer != null and is_instance_valid(_world_streamer)) else {}
	if not zinfo.is_empty():
		if not clean.is_empty() and zinfo.has(clean): return clean
		var detail: Dictionary = DataCatalog.load_route_detail(_active_route_id) if (DataCatalog != null and DataCatalog.has_method("load_route_detail")) else {}
		var def_z: String = str(detail.get("default_spawn_zone", "")).strip_edges().to_lower()
		if not def_z.is_empty() and zinfo.has(def_z): return def_z
		return str(zinfo.keys()[0]).strip_edges().to_lower()
	return clean if (clean in VALID_ZONES) else DEFAULT_SPAWN_ZONE


func _init_field_interact_controller() -> void:
	if _world_container == null or not is_instance_valid(_world_container): return
	if _field_interact == null or not is_instance_valid(_field_interact):
		_field_interact = _FieldInteractScript.new()
		_field_interact.name = "FieldInteractController"
		_field_interact.process_mode = Node.PROCESS_MODE_PAUSABLE
		_world_container.add_child(_field_interact)
	_field_interact.bind_context(_bus_controller, _env_lighting)
	_field_interact.clear_all_triggers()
	_loaded_interact_sectors = PackedStringArray()
	_sync_field_interact_zones("")


func _sync_field_interact_zones(_sector_id: String = "") -> void:
	if _field_interact == null or not is_instance_valid(_field_interact): return
	if _world_streamer == null or not is_instance_valid(_world_streamer): return
	var next_sectors: PackedStringArray = _world_streamer.call("get_loaded_sector_ids") as PackedStringArray if _world_streamer.has_method("get_loaded_sector_ids") else PackedStringArray()
	for old_id: String in _loaded_interact_sectors:
		if not next_sectors.has(old_id):
			_field_interact.unload_sector_triggers(old_id)
	var ss: Node = _world_streamer.call("get_sector_streamer") as Node if _world_streamer.has_method("get_sector_streamer") else null
	_field_interact.set_world_origin_offset(ss.call("get_route_world_offset") as Vector3 if (ss != null and is_instance_valid(ss) and ss.has_method("get_route_world_offset")) else Vector3.ZERO)
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if (ss != null and is_instance_valid(ss) and ss.has_method("get_road_graph")) else null
	for new_id: String in next_sectors:
		if _loaded_interact_sectors.has(new_id): continue
		var sec_zones: Array = []
		if rg != null and rg.has_method("get_sector_interact_zones"):
			sec_zones = rg.call("get_sector_interact_zones", new_id) as Array
		elif _world_streamer.has_method("get_active_interact_zones") and next_sectors.size() == 1:
			sec_zones = _world_streamer.call("get_active_interact_zones") as Array
		_field_interact.load_sector_triggers(new_id, sec_zones)
	_loaded_interact_sectors = next_sectors.duplicate()


func _arm_deferred_tp(spawn_xf: Transform3D) -> void:
	var phys: _VehiclePhysicsScript = _bus_controller.get_physics() if (_bus_controller != null and is_instance_valid(_bus_controller)) else null
	var st: Dictionary = _world_streamer.get_world_stats() if (_world_streamer != null and is_instance_valid(_world_streamer) and _world_streamer.is_sector_mode()) else {}
	var act: String = str(st.get("active_sector_id", "")); var retiring: bool = (not act.is_empty()) and not (st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray).has(act)
	_has_pending_tp = retiring
	if retiring: _pending_tp_xf = spawn_xf
	if phys != null and is_instance_valid(phys): phys.freeze = retiring

func _on_world_sector_changed(route_id: String, sector_id: String, loaded_sectors: PackedStringArray) -> void:
	if not route_id.is_empty() and route_id != _active_route_id: return
	_sync_field_interact_zones(sector_id)
	var ready: bool = (not sector_id.is_empty()) and loaded_sectors.has(sector_id)
	if _has_pending_tp and (ready or _world_streamer == null or not is_instance_valid(_world_streamer) or int(_world_streamer.get_world_stats().get("pending_sector_loads", 0)) == 0):
		_has_pending_tp = false
		if _bus_controller != null and is_instance_valid(_bus_controller):
			var phys: _VehiclePhysicsScript = _bus_controller.get_physics()
			if phys != null and is_instance_valid(phys): phys.freeze = false
			if ready: _bus_controller.teleport_to_transform(_pending_tp_xf)


func _on_field_interact_completed(_trigger_id: String, kind: String, summary: Dictionary) -> void:
	var msg: String = ""
	var k: String = kind.strip_edges().to_lower()
	if k == "fuel":
		var liters: float = float(summary.get("liters_added", 0.0))
		var cost_vnd: int = int(summary.get("cost_vnd", 0))
		if cost_vnd > 0 and Localization != null: msg = Localization.tf("field_fuel_done", [liters, Localization.format_vnd(cost_vnd, false)])
		elif Localization != null: msg = Localization.t("field_fuel_done_free")
	elif k == "repair":
		var repaired_pct: int = int(summary.get("repaired_pct", 0))
		var cost_vnd: int = int(summary.get("cost_vnd", 0))
		if cost_vnd > 0 and Localization != null: msg = Localization.tf("field_repair_done_paid", [repaired_pct, Localization.format_vnd(cost_vnd, false)])
		elif Localization != null: msg = Localization.t("field_repair_done_free")
		if UISfx != null: UISfx.play("ui_confirm")
	elif k == "rest" and Localization != null:
		msg = Localization.tf("field_rest_done", [floor(fposmod(float(summary.get("new_hour_24", 12.0)), 24.0))])
	elif k == "bot" and Localization != null:
		var fee: int = int(summary.get("charged_vnd", summary.get("fee_vnd", 0)))
		msg = Localization.tf("field_bot_paid", [Localization.format_vnd(fee, false)])
	if not msg.is_empty() and _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.show_toast(msg, 2.4)
	if _bus_controller != null and is_instance_valid(_bus_controller): _persist_bus_state(true)
	elif ProfileState != null: ProfileState.save_profile()


func _on_return_to_garage() -> void:
	if _returning_to_garage:
		return
	_returning_to_garage = true
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.set_control_inputs(0.0, 0.0, 0.0)
	_persist_bus_state(true)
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
