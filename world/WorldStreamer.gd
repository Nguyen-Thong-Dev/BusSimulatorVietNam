class_name WorldStreamer
extends Node3D

# Streaming Route, 16-Subchunk Spatial Culling & Zone Visibility Manager.
# Owns child RoadBuilder, forwards frozen route/spawn/progress APIs, manages 16-subchunk LOD visibility
# and pooled street lighting to hold Live Forward Mobile Draw Calls & rendered primitives well under budget.

const FOCUS_UPDATE_MIN_DIST_SQ: float = 64.0
const SUBCHUNK_VISIBLE_DISTANCE_M: float = GameConstants.DRAW_DIST_MEDIUM_M
const ZONE_VISIBLE_DISTANCE_M: float = 950.0
const ZONE_RING_ORDER: Array = ["yard", "bumps", "mountain", "highway"]

var _road_builder: RoadBuilder = null
var _active_route_id: String = ""
var _last_focus_pos: Vector3 = Vector3(INF, INF, INF)
var _current_zone_id: String = "yard"
var _current_subchunk_idx: int = 0
var _draw_distance_mode: String = "medium"
var _subchunk_visible_distance_m: float = GameConstants.DRAW_DIST_MEDIUM_M
var _zone_aabbs: Dictionary = {}
var _subchunk_aabbs: Array[AABB] = []
var _signals_connected: bool = false


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _ready() -> void:
	_ensure_road_builder()
	_connect_event_bus()


func _exit_tree() -> void:
	_disconnect_event_bus()
	_zone_aabbs.clear()
	_subchunk_aabbs.clear()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_subchunk_idx = 0


func initialize_route(route_id: String = "rt00_test_corridor", force_procedural: bool = false) -> bool:
	_ensure_road_builder()
	_connect_event_bus()
	var ok: bool = _road_builder.build_route(route_id, force_procedural)
	if not ok:
		_active_route_id = ""
		_zone_aabbs.clear()
		_subchunk_aabbs.clear()
		return false

	_active_route_id = route_id
	_zone_aabbs = _road_builder.get_zone_aabbs()
	_subchunk_aabbs = _road_builder.get_subchunk_aabbs()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_zone_id = "yard"
	_current_subchunk_idx = 0
	_apply_profile_graphics_quality(true)

	# Ensure all 16 sub-chunks and 4 zones start visible until focus updates refine culling
	for c_idx: int in range(GameConstants.ROUTE_TOTAL_SUBCHUNKS):
		_road_builder.set_subchunk_visibility(c_idx, true)
	for z_key: String in ZONE_RING_ORDER:
		_road_builder.set_zone_visibility(z_key, true)

	return true


func clear_world() -> void:
	if _road_builder != null and is_instance_valid(_road_builder):
		_road_builder.clear_route()
	_active_route_id = ""
	_zone_aabbs.clear()
	_subchunk_aabbs.clear()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_zone_id = "yard"
	_current_subchunk_idx = 0


func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	_ensure_road_builder()
	return _road_builder.get_zone_spawn_transform(zone_id)


func get_zones_info() -> Dictionary:
	_ensure_road_builder()
	return _road_builder.get_zones_info()


func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	_ensure_road_builder()
	return _road_builder.get_nearest_route_progress(world_pos)


func get_route_total_length() -> float:
	_ensure_road_builder()
	return _road_builder.get_route_total_length()


func get_spline_sample_at_s(s_m: float) -> Dictionary:
	_ensure_road_builder()
	return _road_builder.get_spline_sample_at_s(s_m)


func get_road_builder() -> RoadBuilder:
	_ensure_road_builder()
	return _road_builder


func set_graphics_quality(quality: String) -> void:
	_ensure_road_builder()
	_road_builder.set_graphics_quality(quality)


static func resolve_draw_distance_m(mode: String) -> float:
	match mode.strip_edges().to_lower():
		"near":
			return GameConstants.DRAW_DIST_NEAR_M
		"far":
			return GameConstants.DRAW_DIST_FAR_M
		_:
			return GameConstants.DRAW_DIST_MEDIUM_M


func set_draw_distance_mode(mode: String) -> void:
	var clean: String = mode.strip_edges().to_lower()
	if clean != "near" and clean != "far":
		clean = "medium"
	_draw_distance_mode = clean
	_subchunk_visible_distance_m = resolve_draw_distance_m(clean)
	_ensure_road_builder()
	if _road_builder != null and is_instance_valid(_road_builder):
		_road_builder.set_draw_distance_mode(clean)
	if _last_focus_pos.is_finite() and not _active_route_id.is_empty():
		update_focus_position(_last_focus_pos, true)


func get_draw_distance_mode() -> String:
	return _draw_distance_mode


func get_subchunk_visible_distance_m() -> float:
	return _subchunk_visible_distance_m


func get_wetness() -> float:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return 0.0
	return _road_builder.get_wetness()


func get_subchunk_aabbs() -> Array[AABB]:
	_ensure_road_builder()
	return _road_builder.get_subchunk_aabbs()


func get_visible_subchunk_count() -> int:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return 0
	return _road_builder.get_visible_subchunk_count()


func get_world_stats() -> Dictionary:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return {}
	var stats: Dictionary = _road_builder.get_build_stats()
	stats["active_zone_id"] = _current_zone_id
	stats["active_subchunk_idx"] = _current_subchunk_idx
	stats["active_route_id"] = _active_route_id
	stats["draw_distance_mode"] = _draw_distance_mode
	stats["subchunk_visible_distance_m"] = _subchunk_visible_distance_m
	stats["total_subchunks"] = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	stats["visible_subchunks"] = _road_builder.get_visible_subchunk_count()
	return stats


func update_focus_position(world_pos: Vector3, force: bool = false) -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	if _active_route_id.is_empty():
		return

	if (not force) and _last_focus_pos.is_finite() and _last_focus_pos.distance_squared_to(world_pos) < FOCUS_UPDATE_MIN_DIST_SQ:
		return
	_last_focus_pos = world_pos

	var progress: Dictionary = _road_builder.get_nearest_route_progress(world_pos)
	_current_zone_id = str(progress.get("zone_id", "yard"))
	var s_m: float = float(progress.get("s_m", 0.0))

	var total_chunks: int = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var cur_chunk: int = _road_builder.get_subchunk_index_at_s(s_m, _current_zone_id)
	_current_subchunk_idx = cur_chunk

	if _subchunk_aabbs.size() != total_chunks:
		_subchunk_aabbs = _road_builder.get_subchunk_aabbs()

	var prev_chunk: int = posmod(cur_chunk - 1, total_chunks)
	var next_chunk: int = posmod(cur_chunk + 1, total_chunks)
	var max_dist_sq: float = _subchunk_visible_distance_m * _subchunk_visible_distance_m

	var z_count: int = ZONE_RING_ORDER.size()
	for z_idx: int in range(z_count):
		var z_key: String = str(ZONE_RING_ORDER[z_idx])
		var any_sub_visible: bool = false
		for sub: int in range(subs_per_zone):
			var idx: int = z_idx * subs_per_zone + sub
			var show_sub: bool = (idx == cur_chunk) or (idx == prev_chunk) or (idx == next_chunk)
			if not show_sub and idx < _subchunk_aabbs.size():
				var box: AABB = _subchunk_aabbs[idx]
				if box.size.length_squared() > 0.0:
					var clamped_pt: Vector3 = Vector3(
						clampf(world_pos.x, box.position.x, box.position.x + box.size.x),
						clampf(world_pos.y, box.position.y, box.position.y + box.size.y),
						clampf(world_pos.z, box.position.z, box.position.z + box.size.z)
					)
					show_sub = world_pos.distance_squared_to(clamped_pt) <= max_dist_sq
			_road_builder.set_subchunk_visibility(idx, show_sub)
			if show_sub:
				any_sub_visible = true
		_road_builder.set_zone_visibility(z_key, any_sub_visible)

	_road_builder.update_pooled_lights_for_focus(world_pos)


func _ensure_road_builder() -> void:
	if _road_builder != null and is_instance_valid(_road_builder):
		return
	var existing: Node = get_node_or_null("RoadBuilder")
	if existing is RoadBuilder:
		_road_builder = existing as RoadBuilder
		return
	_road_builder = RoadBuilder.new()
	_road_builder.name = "RoadBuilder"
	_road_builder.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_road_builder)


func _connect_event_bus() -> void:
	if _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb == null:
		return
	if eb.has_signal("weather_changed") and not eb.is_connected("weather_changed", _on_weather_changed):
		eb.connect("weather_changed", _on_weather_changed)
	if eb.has_signal("time_of_day_changed") and not eb.is_connected("time_of_day_changed", _on_time_of_day_changed):
		eb.connect("time_of_day_changed", _on_time_of_day_changed)
	if eb.has_signal("sandbox_time_preset_requested") and not eb.is_connected("sandbox_time_preset_requested", _on_time_preset_requested):
		eb.connect("sandbox_time_preset_requested", _on_time_preset_requested)
	if eb.has_signal("settings_changed") and not eb.is_connected("settings_changed", _on_settings_changed):
		eb.connect("settings_changed", _on_settings_changed)
	_signals_connected = true


func _disconnect_event_bus() -> void:
	if not _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb != null:
		if eb.is_connected("weather_changed", _on_weather_changed):
			eb.disconnect("weather_changed", _on_weather_changed)
		if eb.is_connected("time_of_day_changed", _on_time_of_day_changed):
			eb.disconnect("time_of_day_changed", _on_time_of_day_changed)
		if eb.is_connected("sandbox_time_preset_requested", _on_time_preset_requested):
			eb.disconnect("sandbox_time_preset_requested", _on_time_preset_requested)
		if eb.is_connected("settings_changed", _on_settings_changed):
			eb.disconnect("settings_changed", _on_settings_changed)
	_signals_connected = false


func _on_settings_changed() -> void:
	_apply_profile_graphics_quality(false)


func _apply_profile_graphics_quality(force_draw_dist: bool = false) -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	var target_q: String = "high"
	var target_dd: String = "medium"
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		var q_var: Variant = ps.get("graphics_quality")
		if typeof(q_var) == TYPE_STRING and not (q_var as String).strip_edges().is_empty():
			target_q = q_var as String
		var dd_var: Variant = ps.get("draw_distance_mode")
		if typeof(dd_var) == TYPE_STRING and not (dd_var as String).strip_edges().is_empty():
			target_dd = (dd_var as String).strip_edges().to_lower()
	_road_builder.set_graphics_quality(target_q)
	var clean_dd: String = target_dd if (target_dd == "near" or target_dd == "far") else "medium"
	if force_draw_dist or clean_dd != _draw_distance_mode:
		set_draw_distance_mode(clean_dd)


func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	var clean_id: String = weather_id.strip_edges().to_lower()
	var wet: float = clampf(rain_intensity, 0.0, 1.0)
	if (clean_id == "wet_after_rain" or clean_id == "monsoon_rain" or clean_id == "rain") and wet <= 0.0:
		wet = 0.85
	elif (clean_id == "dry_sunny" or clean_id == "dry") and rain_intensity <= 0.0:
		wet = 0.0
	_road_builder.set_wetness(wet)


func _on_time_of_day_changed(hour_24: float) -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	var h: float = fposmod(hour_24, 24.0)
	var night_factor: float = 0.0
	if h < 5.5 or h >= 19.0:
		night_factor = 1.0
	elif h < 7.0:
		night_factor = clampf((7.0 - h) / 1.5, 0.0, 1.0)
	elif h >= 17.0:
		night_factor = clampf((h - 17.0) / 2.0, 0.0, 1.0)
	_road_builder.set_time_lighting_factor(night_factor)
	if _last_focus_pos.is_finite():
		_road_builder.update_pooled_lights_for_focus(_last_focus_pos)


func _on_time_preset_requested(preset: int) -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	var night_factor: float = 0.0
	if preset == GameConstants.TimePreset.SUNSET:
		night_factor = 0.55
	elif preset == GameConstants.TimePreset.NIGHT:
		night_factor = 1.0
	_road_builder.set_time_lighting_factor(night_factor)
	if _last_focus_pos.is_finite():
		_road_builder.update_pooled_lights_for_focus(_last_focus_pos)
