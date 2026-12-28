class_name WorldStreamer
extends Node3D

# Dual-Mode Streaming Route Thin Facade (< 400 L, ADR-0007 / ADR-0008).
# Routes format_version == 1 (rt00_test_corridor) through RoadBuilder 16-subchunk culling,
# and format_version >= 2 (rt01_saigon_dalat+) seamlessly through child SectorStreamer.

const _SectorStreamerScript := preload("res://world/map/SectorStreamer.gd")

const FOCUS_UPDATE_MIN_DIST_SQ: float = 64.0
const SUBCHUNK_VISIBLE_DISTANCE_M: float = GameConstants.DRAW_DIST_MEDIUM_M
const ZONE_VISIBLE_DISTANCE_M: float = 950.0
const ZONE_RING_ORDER: Array = ["yard", "bumps", "mountain", "highway"]

var _road_builder: RoadBuilder = null
var _sector_streamer: _SectorStreamerScript = null
var _sector_mode: bool = false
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
	_zone_aabbs.clear(); _subchunk_aabbs.clear()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_subchunk_idx = 0; _sector_mode = false

func initialize_route(route_id: String = "rt00_test_corridor", force_procedural: bool = false) -> bool:
	_connect_event_bus()
	var route_dict: Dictionary = _resolve_route_meta(route_id)
	var raw_sec: Variant = route_dict.get("sectors", [])
	var is_sector: bool = int(route_dict.get("format_version", GameConstants.MAP_FORMAT_LEGACY_LOOP)) >= GameConstants.MAP_FORMAT_SECTOR_GRAPH or (raw_sec is Array and not (raw_sec as Array).is_empty())

	if is_sector:
		if _road_builder != null and is_instance_valid(_road_builder):
			_road_builder.clear_route()
		_ensure_sector_streamer()
		_sector_mode = true
		if not _sector_streamer.initialize_route(route_id, route_dict, force_procedural):
			_active_route_id = ""; _sector_mode = false
			return false
		_active_route_id = route_id
		_zone_aabbs.clear(); _subchunk_aabbs.clear()
		_last_focus_pos = Vector3(INF, INF, INF)
		_current_zone_id = str(_sector_streamer.get_world_stats().get("active_zone_id", ""))
		_current_subchunk_idx = 0
		_apply_profile_graphics_quality(true)
		return true

	if _sector_streamer != null and is_instance_valid(_sector_streamer):
		_sector_streamer.clear_world()
	_sector_mode = false
	_ensure_road_builder()
	if not _road_builder.build_route(route_id, force_procedural):
		_active_route_id = ""; _zone_aabbs.clear(); _subchunk_aabbs.clear()
		return false

	_active_route_id = route_id
	_zone_aabbs = _road_builder.get_zone_aabbs()
	_subchunk_aabbs = _road_builder.get_subchunk_aabbs()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_zone_id = "yard"; _current_subchunk_idx = 0
	_apply_profile_graphics_quality(true)
	for c_idx: int in range(GameConstants.ROUTE_TOTAL_SUBCHUNKS):
		_road_builder.set_subchunk_visibility(c_idx, true)
	for z_key: String in ZONE_RING_ORDER:
		_road_builder.set_zone_visibility(z_key, true)
	return true

func clear_world() -> void:
	if _road_builder != null and is_instance_valid(_road_builder):
		_road_builder.clear_route()
	if _sector_streamer != null and is_instance_valid(_sector_streamer):
		_sector_streamer.clear_world()
	_sector_mode = false; _active_route_id = ""
	_zone_aabbs.clear(); _subchunk_aabbs.clear()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_zone_id = "yard"; _current_subchunk_idx = 0

func is_sector_mode() -> bool: return _is_active_sector()
func get_sector_streamer() -> Node3D: return _sector_streamer if (_sector_streamer != null and is_instance_valid(_sector_streamer)) else null
func get_active_interact_zones() -> Array: return _sector_streamer.get_active_interact_zones() if _is_active_sector() else []
func get_loaded_sector_ids() -> PackedStringArray: return _sector_streamer.get_loaded_sector_ids() if _is_active_sector() else PackedStringArray()

func check_and_rebase_origin(focus_pos: Vector3) -> Vector3:
	if not _is_active_sector():
		return Vector3.ZERO
	var delta: Vector3 = _sector_streamer.check_and_rebase_origin(focus_pos)
	if delta != Vector3.ZERO and _last_focus_pos.is_finite(): _last_focus_pos += delta
	return delta

func reset_world_origin() -> Vector3:
	if not _is_active_sector(): return Vector3.ZERO
	var delta: Vector3 = _sector_streamer.reset_world_origin()
	if delta != Vector3.ZERO and _last_focus_pos.is_finite(): _last_focus_pos += delta
	return delta
func get_route_world_offset() -> Vector3: return _sector_streamer.get_route_world_offset() if _is_active_sector() else Vector3.ZERO

func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	if _is_active_sector():
		return _sector_streamer.get_zone_spawn_transform(zone_id)
	_ensure_road_builder()
	return _road_builder.get_zone_spawn_transform(zone_id)

func get_clear_lane_transform(s_m: float, lateral_m: float = 0.0) -> Transform3D:
	if _is_active_sector():
		return _sector_streamer.get_clear_lane_transform(s_m, lateral_m)
	_ensure_road_builder()
	return _road_builder.get_clear_lane_transform(s_m, lateral_m)

func get_zones_info() -> Dictionary:
	if _is_active_sector():
		return _sector_streamer.get_zones_info()
	_ensure_road_builder()
	return _road_builder.get_zones_info()

func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	if _is_active_sector():
		return _sector_streamer.get_nearest_route_progress(world_pos)
	_ensure_road_builder()
	return _road_builder.get_nearest_route_progress(world_pos)

func get_route_total_length() -> float:
	if _is_active_sector():
		return _sector_streamer.get_route_total_length()
	_ensure_road_builder()
	return _road_builder.get_route_total_length()

func get_spline_sample_at_s(s_m: float) -> Dictionary:
	if _is_active_sector():
		return _sector_streamer.get_spline_sample_at_s(s_m)
	_ensure_road_builder()
	return _road_builder.get_spline_sample_at_s(s_m)

func get_road_builder() -> RoadBuilder:
	_ensure_road_builder()
	return _road_builder

func set_graphics_quality(quality: String) -> void:
	if _is_active_sector():
		_sector_streamer.set_graphics_quality(quality)
		return
	_ensure_road_builder()
	_road_builder.set_graphics_quality(quality)

func set_shadow_quality(mode: String) -> void:
	if _is_active_sector():
		_sector_streamer.set_shadow_quality(mode)
		return
	_ensure_road_builder()
	_road_builder.set_shadow_quality(mode)

static func resolve_draw_distance_m(mode: String) -> float:
	match mode.strip_edges().to_lower():
		"near": return GameConstants.DRAW_DIST_NEAR_M
		"far": return GameConstants.DRAW_DIST_FAR_M
		_: return GameConstants.DRAW_DIST_MEDIUM_M

func set_draw_distance_mode(mode: String) -> void:
	var clean: String = mode.strip_edges().to_lower()
	if clean != "near" and clean != "far":
		clean = "medium"
	_draw_distance_mode = clean
	_subchunk_visible_distance_m = resolve_draw_distance_m(clean)
	if _is_active_sector():
		_sector_streamer.set_draw_distance_mode(clean)
	else:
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
	if _is_active_sector():
		return _sector_streamer.get_wetness()
	return _road_builder.get_wetness() if (_road_builder != null and is_instance_valid(_road_builder)) else 0.0

func get_subchunk_aabbs() -> Array[AABB]:
	if _is_active_sector():
		return []
	_ensure_road_builder()
	return _road_builder.get_subchunk_aabbs()

func get_visible_subchunk_count() -> int:
	if _is_active_sector():
		return maxi(1, _sector_streamer.get_loaded_sector_ids().size())
	return _road_builder.get_visible_subchunk_count() if (_road_builder != null and is_instance_valid(_road_builder)) else 0

func get_world_stats() -> Dictionary:
	if _is_active_sector():
		var sec_stats: Dictionary = _sector_streamer.get_world_stats()
		sec_stats["draw_distance_mode"] = _draw_distance_mode
		sec_stats["subchunk_visible_distance_m"] = _subchunk_visible_distance_m
		sec_stats["total_subchunks"] = maxi(1, int(sec_stats.get("total_sectors", 1)))
		sec_stats["visible_subchunks"] = get_visible_subchunk_count()
		return sec_stats
	if _road_builder == null or not is_instance_valid(_road_builder):
		return {}
	var stats: Dictionary = _road_builder.get_build_stats()
	stats["active_zone_id"] = _current_zone_id; stats["active_subchunk_idx"] = _current_subchunk_idx
	stats["active_route_id"] = _active_route_id; stats["draw_distance_mode"] = _draw_distance_mode
	stats["subchunk_visible_distance_m"] = _subchunk_visible_distance_m
	stats["total_subchunks"] = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	stats["visible_subchunks"] = _road_builder.get_visible_subchunk_count()
	return stats

func update_focus_position(world_pos: Vector3, force: bool = false) -> void:
	if _active_route_id.is_empty():
		return
	if _is_active_sector():
		_last_focus_pos = world_pos
		_sector_streamer.update_focus_position(world_pos, force)
		_current_zone_id = str(_sector_streamer.get_world_stats().get("active_zone_id", _current_zone_id))
		return
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	if (not force) and _last_focus_pos.is_finite() and _last_focus_pos.distance_squared_to(world_pos) < FOCUS_UPDATE_MIN_DIST_SQ:
		return
	_last_focus_pos = world_pos

	var progress: Dictionary = _road_builder.get_nearest_route_progress(world_pos)
	_current_zone_id = str(progress.get("zone_id", "yard"))
	var total_chunks: int = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var cur_chunk: int = _road_builder.get_subchunk_index_at_s(float(progress.get("s_m", 0.0)), _current_zone_id)
	_current_subchunk_idx = cur_chunk
	if _subchunk_aabbs.size() != total_chunks:
		_subchunk_aabbs = _road_builder.get_subchunk_aabbs()

	var prev_chunk: int = posmod(cur_chunk - 1, total_chunks)
	var next_chunk: int = posmod(cur_chunk + 1, total_chunks)
	var max_dist_sq: float = _subchunk_visible_distance_m * _subchunk_visible_distance_m
	for z_idx: int in range(ZONE_RING_ORDER.size()):
		var any_sub_visible: bool = false
		for sub: int in range(subs_per_zone):
			var idx: int = z_idx * subs_per_zone + sub
			var show_sub: bool = (idx == cur_chunk) or (idx == prev_chunk) or (idx == next_chunk)
			if not show_sub and idx < _subchunk_aabbs.size():
				var box: AABB = _subchunk_aabbs[idx]
				if box.size.length_squared() > 0.0:
					var cp: Vector3 = Vector3(
						clampf(world_pos.x, box.position.x, box.position.x + box.size.x),
						clampf(world_pos.y, box.position.y, box.position.y + box.size.y),
						clampf(world_pos.z, box.position.z, box.position.z + box.size.z)
					)
					show_sub = world_pos.distance_squared_to(cp) <= max_dist_sq
			_road_builder.set_subchunk_visibility(idx, show_sub)
			any_sub_visible = any_sub_visible or show_sub
		_road_builder.set_zone_visibility(str(ZONE_RING_ORDER[z_idx]), any_sub_visible)
	_road_builder.update_pooled_lights_for_focus(world_pos)

func _is_active_sector() -> bool:
	return _sector_mode and _sector_streamer != null and is_instance_valid(_sector_streamer)

func _resolve_route_meta(route_id: String) -> Dictionary:
	var dc: Node = get_node_or_null("/root/DataCatalog")
	if dc != null:
		for m: String in ["load_route_detail", "get_route_by_id"]:
			if dc.has_method(m):
				var res: Variant = dc.call(m, route_id)
				if res is Dictionary and not (res as Dictionary).is_empty():
					return res as Dictionary
	var cid: String = route_id.strip_edges()
	if cid.is_empty() or cid.contains("..") or cid.contains("/") or cid.contains("\\"):
		return {}
	var mp: String = "res://data/routes/%s/route_manifest.json" % cid
	if FileAccess.file_exists(mp):
		var f: FileAccess = FileAccess.open(mp, FileAccess.READ)
		if f != null:
			var parsed: Variant = JSON.parse_string(f.get_as_text())
			f.close()
			if parsed is Dictionary:
				return parsed as Dictionary
	return {}

func _ensure_road_builder() -> void:
	if _road_builder != null and is_instance_valid(_road_builder):
		return
	var existing: Node = get_node_or_null("RoadBuilder")
	if existing is RoadBuilder:
		_road_builder = existing as RoadBuilder
		return
	_road_builder = RoadBuilder.new(); _road_builder.name = "RoadBuilder"
	_road_builder.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_road_builder)

func _ensure_sector_streamer() -> void:
	if _sector_streamer != null and is_instance_valid(_sector_streamer):
		return
	var existing: Node = get_node_or_null("SectorStreamer")
	if existing is _SectorStreamerScript:
		_sector_streamer = existing
		return
	_sector_streamer = _SectorStreamerScript.new(); _sector_streamer.name = "SectorStreamer"
	_sector_streamer.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_sector_streamer)

func _event_bus_pairs() -> Array:
	return [
		["weather_changed", _on_weather_changed], ["time_of_day_changed", _on_time_of_day_changed],
		["sandbox_time_preset_requested", _on_time_preset_requested], ["settings_changed", _on_settings_changed],
	]

func _connect_event_bus() -> void:
	if _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb == null:
		return
	for pair: Array in _event_bus_pairs():
		if eb.has_signal(str(pair[0])) and not eb.is_connected(str(pair[0]), pair[1] as Callable):
			eb.connect(str(pair[0]), pair[1] as Callable)
	_signals_connected = true

func _disconnect_event_bus() -> void:
	if not _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb != null:
		for pair: Array in _event_bus_pairs():
			if eb.is_connected(str(pair[0]), pair[1] as Callable):
				eb.disconnect(str(pair[0]), pair[1] as Callable)
	_signals_connected = false

func _on_settings_changed() -> void:
	_apply_profile_graphics_quality(false)

func _apply_profile_graphics_quality(force_draw_dist: bool = false) -> void:
	if not _is_active_sector() and (_road_builder == null or not is_instance_valid(_road_builder)):
		return
	var target_q: String = "high"; var target_dd: String = "medium"; var target_sh: String = ""
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		var q_var: Variant = ps.get("graphics_quality")
		if typeof(q_var) == TYPE_STRING and not (q_var as String).strip_edges().is_empty():
			target_q = q_var as String
		var sh_var: Variant = ps.get("shadow_quality")
		if typeof(sh_var) == TYPE_STRING and not (sh_var as String).strip_edges().is_empty():
			target_sh = (sh_var as String).strip_edges().to_lower()
		var dd_var: Variant = ps.get("draw_distance_mode")
		if typeof(dd_var) == TYPE_STRING and not (dd_var as String).strip_edges().is_empty():
			target_dd = (dd_var as String).strip_edges().to_lower()
	if target_sh != "off" and target_sh != "low" and target_sh != "high" and target_sh != "medium":
		target_sh = "low" if target_q.strip_edges().to_lower() == "low" else "high"
	set_graphics_quality(target_q)
	set_shadow_quality(target_sh)
	var clean_dd: String = target_dd if (target_dd == "near" or target_dd == "far") else "medium"
	if force_draw_dist or clean_dd != _draw_distance_mode:
		set_draw_distance_mode(clean_dd)

func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var cid: String = weather_id.strip_edges().to_lower()
	var wet: float = clampf(rain_intensity, 0.0, 1.0)
	if (cid == "wet_after_rain" or cid == "monsoon_rain" or cid == "rain") and wet <= 0.0:
		wet = 0.85
	elif (cid == "dry_sunny" or cid == "dry") and rain_intensity <= 0.0:
		wet = 0.0
	if _is_active_sector():
		_sector_streamer.set_wetness(wet)
	elif _road_builder != null and is_instance_valid(_road_builder):
		_road_builder.set_wetness(wet)

func _on_time_of_day_changed(hour_24: float) -> void:
	var h: float = fposmod(hour_24, 24.0)
	var nf: float = 1.0 if (h < 5.5 or h >= 19.0) else (clampf((7.0 - h) / 1.5, 0.0, 1.0) if h < 7.0 else (clampf((h - 17.0) / 2.0, 0.0, 1.0) if h >= 17.0 else 0.0))
	_apply_time_lighting(nf)

func _on_time_preset_requested(preset: int) -> void:
	var preset_hour: float = 17.33 if preset == GameConstants.TimePreset.SUNSET else (21.50 if preset == GameConstants.TimePreset.NIGHT else 9.75)
	_on_time_of_day_changed(preset_hour)

func _apply_time_lighting(night_factor: float) -> void:
	if _is_active_sector():
		_sector_streamer.set_time_lighting_factor(night_factor)
	elif _road_builder != null and is_instance_valid(_road_builder):
		_road_builder.set_time_lighting_factor(night_factor)
		if _last_focus_pos.is_finite():
			_road_builder.update_pooled_lights_for_focus(_last_focus_pos)
