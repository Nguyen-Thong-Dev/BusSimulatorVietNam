extends RefCounted

# Driving Scene World Session, >8 km Floating-Origin Rebase, Deferred Cross-Sector
# Teleport Freeze/Snap, Reflection Probe & Field-Interact Submodule for scenes/Main.gd
# (v0.2.15 -- ADR-0007 + ADR-0008 Rev 6.4)

const _FieldInteractScript := preload("res://world/interact/FieldInteractController.gd")

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const DEFAULT_SPAWN_ZONE: String = "yard"
const VALID_ZONES: Array[String] = ["yard", "bumps", "mountain", "highway"]
const REFLECTION_PROBE_UPDATE_DIST_M: float = 75.0
const REFLECTION_PROBE_UPDATE_DIST_SQ: float = REFLECTION_PROBE_UPDATE_DIST_M * REFLECTION_PROBE_UPDATE_DIST_M

var active_route_id: String = DEFAULT_ROUTE_ID
var initial_spawn_zone: String = DEFAULT_SPAWN_ZONE

var _world_container: Node3D = null
var _env_lighting: Node = null
var _world_streamer: Node = null
var _bus_controller: Node = null
var _driving_hud: Node = null
var _telemetry_overlay: Node = null
var _settings_modal: Node = null
var _pause_menu: Node = null
var _photo_mode: Node = null
var _full_route_map: Node = null
var _trip_tracker: RefCounted = null
var _field_interact: _FieldInteractScript = null

var _loaded_interact_sectors: PackedStringArray = PackedStringArray()
var _last_probe_update_pos: Vector3 = Vector3.ZERO
var _has_probe_update_pos: bool = false
var _last_road_zone_id: String = ""
var _pending_tp_xf: Transform3D = Transform3D.IDENTITY
var _has_pending_tp: bool = false


func bind_context(
	world_container: Node3D, env_lighting: Node, world_streamer: Node, bus_controller: Node,
	driving_hud: Node, telemetry_overlay: Node, settings_modal: Node, pause_menu: Node,
	photo_mode: Node, full_route_map: Node, trip_tracker: RefCounted
) -> void:
	_world_container = world_container
	_env_lighting = env_lighting
	_world_streamer = world_streamer
	_bus_controller = bus_controller
	_driving_hud = driving_hud
	_telemetry_overlay = telemetry_overlay
	_settings_modal = settings_modal
	_pause_menu = pause_menu
	_photo_mode = photo_mode
	_full_route_map = full_route_map
	_trip_tracker = trip_tracker


func cleanup() -> void:
	if _field_interact != null and is_instance_valid(_field_interact):
		_field_interact.clear_all_triggers()
	_field_interact = null
	_loaded_interact_sectors = PackedStringArray()
	_last_probe_update_pos = Vector3.ZERO
	_has_probe_update_pos = false
	_last_road_zone_id = ""
	_pending_tp_xf = Transform3D.IDENTITY
	_has_pending_tp = false
	_world_container = null; _env_lighting = null; _world_streamer = null; _bus_controller = null
	_driving_hud = null; _telemetry_overlay = null; _settings_modal = null; _pause_menu = null
	_photo_mode = null; _full_route_map = null; _trip_tracker = null


func initialize_world() -> Dictionary:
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
		if not cand_route.is_empty() and DataCatalog != null and DataCatalog.has_method("get_route_by_id"):
			var rmeta: Dictionary = DataCatalog.call("get_route_by_id", cand_route) as Dictionary
			if not rmeta.is_empty():
				req_route_id = cand_route
		req_zone = str(cfg.get("zone_id", DEFAULT_SPAWN_ZONE)).strip_edges().to_lower()
		if cfg.has("time_preset"):
			launch_time_preset = clampi(int(cfg["time_preset"]), GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
		if cfg.has("wet"):
			launch_has_wet = true
			launch_wet = bool(cfg["wet"])
	active_route_id = req_route_id

	if _world_streamer != null and is_instance_valid(_world_streamer):
		_world_streamer.call("initialize_route", active_route_id)
		if _pause_menu != null and is_instance_valid(_pause_menu):
			_pause_menu.call("set_route_zones", active_route_id, _world_streamer.call("get_zones_info"))
	var spawn_zone: String = resolve_spawn_zone(req_zone)
	initial_spawn_zone = spawn_zone

	if _env_lighting != null and is_instance_valid(_env_lighting):
		var preset_id: int = launch_time_preset if (has_launch_cfg and launch_time_preset >= 0) else int(_env_lighting.call("get_time_preset"))
		_env_lighting.call("set_time_preset", preset_id)
	if has_launch_cfg and launch_has_wet and EventBus != null:
		EventBus.weather_changed.emit("wet_after_rain" if launch_wet else "dry_sunny", 0.85 if launch_wet else 0.0)

	var bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
	if ProfileState != null:
		var prof_bus: String = ProfileState.active_bus_id.strip_edges()
		if not prof_bus.is_empty():
			bus_id = prof_bus

	var init_spawn_xf: Transform3D = Transform3D.IDENTITY
	var has_init_xf: bool = false
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.call("initialize_bus", bus_id)
		if _env_lighting != null and is_instance_valid(_env_lighting):
			if _env_lighting.has_method("register_bus_reflection_probe") and _bus_controller.has_method("get_reflection_probe"):
				var bus_probe: ReflectionProbe = _bus_controller.call("get_reflection_probe") as ReflectionProbe
				if bus_probe != null:
					_env_lighting.call("register_bus_reflection_probe", bus_probe)
			if _env_lighting.has_method("get_mirror_environment"):
				var cam_rig: Node3D = _bus_controller.call("get_camera_rig") as Node3D
				if cam_rig != null and cam_rig.has_method("set_mirror_environment"):
					var mirror_env: Environment = _env_lighting.call("get_mirror_environment") as Environment
					if mirror_env != null:
						cam_rig.call("set_mirror_environment", mirror_env)
		if _world_streamer != null and is_instance_valid(_world_streamer):
			init_spawn_xf = _world_streamer.call("get_zone_spawn_transform", spawn_zone) as Transform3D
			has_init_xf = true
			_bus_controller.call("teleport_to_transform", init_spawn_xf)
			_bus_controller.call("set_wetness", float(_world_streamer.call("get_wetness")))
			sync_bus_road_zone(spawn_zone)

	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.call("bind_context", _bus_controller, _world_streamer, _env_lighting, active_route_id)
	if _telemetry_overlay != null and is_instance_valid(_telemetry_overlay):
		_telemetry_overlay.call("bind_bus", _bus_controller)
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.call("set_in_game_mode", true)
		_settings_modal.call("bind_bus", _bus_controller)
	if _photo_mode != null and is_instance_valid(_photo_mode):
		_photo_mode.call("bind_context", _bus_controller, _env_lighting, _world_streamer)
	if _full_route_map != null and is_instance_valid(_full_route_map):
		_full_route_map.call("bind_context", _bus_controller, active_route_id)
	init_field_interact_controller()

	var bus_pos: Vector3 = get_bus_world_position()
	reset_trip_tracker(bus_pos)
	if _world_streamer != null and is_instance_valid(_world_streamer):
		_world_streamer.call("update_focus_position", bus_pos)
		if has_init_xf:
			arm_deferred_tp(init_spawn_xf)
		var progress: Dictionary = _world_streamer.call("get_nearest_route_progress", bus_pos) as Dictionary
		sync_bus_road_zone(str(progress.get("zone_id", spawn_zone)))
		if _driving_hud != null and is_instance_valid(_driving_hud):
			_driving_hud.call("update_route_progress", progress)
	update_reflection_probe(bus_pos, true)
	sync_environment_altitude(bus_pos)
	return {"route_id": active_route_id, "spawn_zone": initial_spawn_zone, "field_interact": _field_interact}


func get_bus_world_position() -> Vector3:
	if _bus_controller != null and is_instance_valid(_bus_controller):
		var phys: Node3D = _bus_controller.call("get_physics") as Node3D
		if phys != null and is_instance_valid(phys):
			return phys.global_position
		if _bus_controller is Node3D:
			return (_bus_controller as Node3D).global_position
	return Vector3.ZERO


func apply_live_origin_rebase(delta: Vector3) -> void:
	if not delta.is_finite() or delta.length_squared() <= 1e-8:
		return
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.call("apply_origin_shift", delta)
		var cam_rig: Node = _bus_controller.call("get_camera_rig") as Node
		if cam_rig != null and is_instance_valid(cam_rig) and cam_rig.has_method("apply_origin_shift"):
			cam_rig.call("apply_origin_shift", delta)
	if _trip_tracker != null and _trip_tracker.has_method("shift_origin"):
		_trip_tracker.call("shift_origin", delta)
	if _has_probe_update_pos:
		_last_probe_update_pos += delta
	if _has_pending_tp:
		_pending_tp_xf.origin += delta
	var total_off: Vector3 = _world_streamer.call("get_route_world_offset") as Vector3 if (_world_streamer != null and is_instance_valid(_world_streamer)) else Vector3.ZERO
	if _field_interact != null and is_instance_valid(_field_interact):
		_field_interact.set_world_origin_offset(total_off)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.call("set_world_origin_offset", total_off)
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.has_method("set_world_origin_offset"):
		_full_route_map.call("set_world_origin_offset", total_off)
	if EventBus != null and EventBus.has_signal("world_origin_rebased"):
		EventBus.world_origin_rebased.emit(delta, total_off)


func reset_world_origin_if_needed() -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	var reset_delta: Vector3 = _world_streamer.call("reset_world_origin") as Vector3
	if reset_delta.length_squared() <= 1e-8:
		return
	if _field_interact != null and is_instance_valid(_field_interact):
		_field_interact.set_world_origin_offset(Vector3.ZERO)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.call("set_world_origin_offset", Vector3.ZERO)
	if _full_route_map != null and is_instance_valid(_full_route_map) and _full_route_map.has_method("set_world_origin_offset"):
		_full_route_map.call("set_world_origin_offset", Vector3.ZERO)
	if EventBus != null and EventBus.has_signal("world_origin_rebased"):
		EventBus.world_origin_rebased.emit(reset_delta, Vector3.ZERO)


func update_reflection_probe(focus_pos: Vector3, force: bool = false) -> void:
	if _env_lighting == null or not is_instance_valid(_env_lighting):
		return
	if not force and _has_probe_update_pos and focus_pos.distance_squared_to(_last_probe_update_pos) < REFLECTION_PROBE_UPDATE_DIST_SQ:
		return
	_last_probe_update_pos = focus_pos
	_has_probe_update_pos = true
	if _env_lighting.has_method("request_reflection_probe_update"):
		_env_lighting.call("request_reflection_probe_update", focus_pos, force)


func sync_environment_altitude(bus_pos: Vector3) -> void:
	if _env_lighting != null and is_instance_valid(_env_lighting) and _env_lighting.has_method("set_player_altitude_m"):
		_env_lighting.call("set_player_altitude_m", bus_pos.y)


func sync_bus_wetness() -> void:
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	_bus_controller.call("set_wetness", float(_world_streamer.call("get_wetness")))


func sync_bus_road_zone(zone_id: String) -> void:
	var clean_zone: String = zone_id.strip_edges().to_lower()
	if clean_zone.is_empty():
		clean_zone = initial_spawn_zone
	if clean_zone == _last_road_zone_id or _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	_last_road_zone_id = clean_zone
	if _bus_controller.has_method("set_road_zone_id"):
		_bus_controller.call("set_road_zone_id", clean_zone)


func zone_label_localized(zone_id: String) -> String:
	var zid: String = zone_id.strip_edges().to_lower()
	if active_route_id != DEFAULT_ROUTE_ID and _world_streamer != null and is_instance_valid(_world_streamer):
		var zones: Dictionary = _world_streamer.call("get_zones_info") as Dictionary
		var zm_v: Variant = zones.get(zid, zones.get(zone_id, null))
		if not (zm_v is Dictionary):
			for zv: Variant in zones.values():
				if zv is Dictionary and str((zv as Dictionary).get("id", "")).strip_edges().to_lower() == zid:
					zm_v = zv
					break
		if zm_v is Dictionary:
			var zm: Dictionary = zm_v as Dictionary
			var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
			var lbl: String = str(zm.get("label_en" if is_en else "label_vi", "")).strip_edges()
			if lbl.is_empty():
				lbl = str(zm.get("label_vi" if is_en else "label_en", zm.get("label", ""))).strip_edges()
			if not lbl.is_empty():
				return lbl
	if Localization != null:
		return Localization.get_zone_label(zone_id)
	return {"bumps": "Đường Lồi Lõm", "mountain": "Dốc Đèo 10%", "highway": "Quốc Lộ 4 Làn"}.get(zid, "Sân Bến Xe")


func handle_sandbox_teleport(zone_id: String) -> void:
	if _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	if _bus_controller == null or not is_instance_valid(_bus_controller):
		return
	reset_world_origin_if_needed()
	var spawn_xf: Transform3D = _world_streamer.call("get_zone_spawn_transform", zone_id) as Transform3D
	_bus_controller.call("teleport_to_transform", spawn_xf)
	sync_bus_wetness()
	sync_bus_road_zone(zone_id)
	var bus_pos: Vector3 = get_bus_world_position()
	if _trip_tracker != null:
		_trip_tracker.call("notify_teleport", bus_pos)
	_world_streamer.call("update_focus_position", bus_pos, true)
	arm_deferred_tp(spawn_xf)
	update_reflection_probe(bus_pos, true)
	sync_environment_altitude(bus_pos)
	var progress: Dictionary = _world_streamer.call("get_nearest_route_progress", bus_pos) as Dictionary
	sync_bus_road_zone(str(progress.get("zone_id", zone_id)))
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.call("update_route_progress", progress)
		var prefix: String = "Teleport: " if (Localization != null and Localization.get_language() == Localization.LANG_EN) else "Dịch chuyển: "
		_driving_hud.call("show_toast", prefix + zone_label_localized(zone_id), 1.8)


func reset_trip_tracker(start_pos: Vector3) -> void:
	if _trip_tracker == null:
		return
	var cur_fuel: float = -1.0
	var cur_hp: float = 1.0
	if _bus_controller != null and is_instance_valid(_bus_controller):
		var phys: Node = _bus_controller.call("get_physics") as Node
		if phys != null and is_instance_valid(phys):
			cur_fuel = float((phys.call("get_telemetry_snapshot") as Dictionary).get("fuel_liters", -1.0))
			cur_hp = float(phys.call("get_integrity_ratio"))
	_trip_tracker.call("reset_trip", initial_spawn_zone, start_pos, cur_fuel, cur_hp)


func compute_offroad_dist_m(bus_pos: Vector3, progress: Dictionary) -> float:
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
	var world_xz: Vector2 = Vector2(bus_pos.x + roff.x, bus_pos.z + roff.z)
	if rg != null and rg.has_method("is_point_on_flat_terrace") and bool(rg.call("is_point_on_flat_terrace", world_xz)):
		return 0.0
	if rg != null and rg.has_method("query_nearest_drivable_surface"):
		var ns: Dictionary = rg.call("query_nearest_drivable_surface", world_xz) as Dictionary
		if bool(ns.get("found", false)):
			return maxf(0.0, float(ns.get("dist_m", dist_m)) - float(ns.get("half_w", 0.0)))
	return dist_m


func resolve_spawn_zone(req_zone: String) -> String:
	var clean: String = req_zone.strip_edges().to_lower()
	var zinfo: Dictionary = _world_streamer.call("get_zones_info") as Dictionary if (_world_streamer != null and is_instance_valid(_world_streamer)) else {}
	if not zinfo.is_empty():
		if not clean.is_empty() and zinfo.has(clean):
			return clean
		var detail: Dictionary = DataCatalog.load_route_detail(active_route_id) if (DataCatalog != null and DataCatalog.has_method("load_route_detail")) else {}
		var def_z: String = str(detail.get("default_spawn_zone", "")).strip_edges().to_lower()
		if not def_z.is_empty() and zinfo.has(def_z):
			return def_z
		return str(zinfo.keys()[0]).strip_edges().to_lower()
	return clean if (clean in VALID_ZONES) else DEFAULT_SPAWN_ZONE


func init_field_interact_controller() -> _FieldInteractScript:
	if _world_container == null or not is_instance_valid(_world_container):
		return null
	if _field_interact == null or not is_instance_valid(_field_interact):
		_field_interact = _FieldInteractScript.new()
		_field_interact.name = "FieldInteractController"
		_field_interact.process_mode = Node.PROCESS_MODE_PAUSABLE
		_world_container.add_child(_field_interact)
	_field_interact.bind_context(_bus_controller, _env_lighting)
	_field_interact.clear_all_triggers()
	_loaded_interact_sectors = PackedStringArray()
	sync_field_interact_zones("")
	return _field_interact


func sync_field_interact_zones(_sector_id: String = "") -> void:
	if _field_interact == null or not is_instance_valid(_field_interact) or _world_streamer == null or not is_instance_valid(_world_streamer):
		return
	var next_sectors: PackedStringArray = _world_streamer.call("get_loaded_sector_ids") as PackedStringArray if _world_streamer.has_method("get_loaded_sector_ids") else PackedStringArray()
	for old_id: String in _loaded_interact_sectors:
		if not next_sectors.has(old_id):
			_field_interact.unload_sector_triggers(old_id)
	var ss: Node = _world_streamer.call("get_sector_streamer") as Node if _world_streamer.has_method("get_sector_streamer") else null
	_field_interact.set_world_origin_offset(ss.call("get_route_world_offset") as Vector3 if (ss != null and is_instance_valid(ss) and ss.has_method("get_route_world_offset")) else Vector3.ZERO)
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if (ss != null and is_instance_valid(ss) and ss.has_method("get_road_graph")) else null
	for new_id: String in next_sectors:
		if _loaded_interact_sectors.has(new_id):
			continue
		var sec_zones: Array = []
		if rg != null and rg.has_method("get_sector_interact_zones"):
			sec_zones = rg.call("get_sector_interact_zones", new_id) as Array
		elif _world_streamer.has_method("get_active_interact_zones") and next_sectors.size() == 1:
			sec_zones = _world_streamer.call("get_active_interact_zones") as Array
		_field_interact.load_sector_triggers(new_id, sec_zones)
	_loaded_interact_sectors = next_sectors.duplicate()


func has_pending_tp() -> bool:
	return _has_pending_tp


func arm_deferred_tp(spawn_xf: Transform3D) -> void:
	var phys: RigidBody3D = _bus_controller.call("get_physics") as RigidBody3D if (_bus_controller != null and is_instance_valid(_bus_controller)) else null
	var st: Dictionary = _world_streamer.call("get_world_stats") as Dictionary if (_world_streamer != null and is_instance_valid(_world_streamer) and bool(_world_streamer.call("is_sector_mode"))) else {}
	var act: String = str(st.get("active_sector_id", ""))
	var retiring: bool = (not act.is_empty()) and not (st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray).has(act)
	_has_pending_tp = retiring
	if retiring:
		_pending_tp_xf = spawn_xf
	if phys != null and is_instance_valid(phys):
		phys.freeze = retiring


func on_world_sector_changed(route_id: String, sector_id: String, loaded_sectors: PackedStringArray) -> void:
	if not route_id.is_empty() and route_id != active_route_id:
		return
	sync_field_interact_zones(sector_id)
	var ready: bool = (not sector_id.is_empty()) and loaded_sectors.has(sector_id)
	var pending_loads: int = int((_world_streamer.call("get_world_stats") as Dictionary).get("pending_sector_loads", 0)) if (_world_streamer != null and is_instance_valid(_world_streamer)) else 0
	if _has_pending_tp and (ready or pending_loads == 0):
		_has_pending_tp = false
		if _bus_controller != null and is_instance_valid(_bus_controller):
			var phys: RigidBody3D = _bus_controller.call("get_physics") as RigidBody3D
			if phys != null and is_instance_valid(phys):
				phys.freeze = false
			if ready:
				_bus_controller.call("teleport_to_transform", _pending_tp_xf)


func on_field_interact_completed(_trigger_id: String, kind: String, summary: Dictionary) -> void:
	var msg: String = ""
	var k: String = kind.strip_edges().to_lower()
	if k == "fuel":
		var cost_vnd: int = int(summary.get("cost_vnd", 0))
		if cost_vnd > 0 and Localization != null:
			msg = Localization.tf("field_fuel_done", [float(summary.get("liters_added", 0.0)), Localization.format_vnd(cost_vnd, false)])
		elif Localization != null:
			msg = Localization.t("field_fuel_done_free")
	elif k == "repair":
		var cost_vnd: int = int(summary.get("cost_vnd", 0))
		if cost_vnd > 0 and Localization != null:
			msg = Localization.tf("field_repair_done_paid", [int(summary.get("repaired_pct", 0)), Localization.format_vnd(cost_vnd, false)])
		elif Localization != null:
			msg = Localization.t("field_repair_done_free")
		if UISfx != null:
			UISfx.play("ui_confirm")
	elif k == "rest" and Localization != null:
		msg = Localization.tf("field_rest_done", [floor(fposmod(float(summary.get("new_hour_24", 12.0)), 24.0))])
	elif k == "bot" and Localization != null:
		msg = Localization.tf("field_bot_paid", [Localization.format_vnd(int(summary.get("charged_vnd", summary.get("fee_vnd", 0))), false)])
	if not msg.is_empty() and _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.call("show_toast", msg, 2.4)
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.call("sync_state_to_profile", true)
	elif ProfileState != null:
		ProfileState.save_profile()
