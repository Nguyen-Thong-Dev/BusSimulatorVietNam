class_name WorldStreamer
extends Node3D

# Streaming Route & Zone Visibility Manager.
# Owns child RoadBuilder, forwards frozen route/spawn/progress APIs, manages zone LOD visibility
# and pooled street lighting to hold Live Forward Mobile Draw Calls well under 250.

const FOCUS_UPDATE_MIN_DIST_SQ: float = 64.0
const ZONE_VISIBLE_DISTANCE_M: float = 950.0
const ZONE_RING_ORDER: Array = ["yard", "bumps", "mountain", "highway"]

var _road_builder: RoadBuilder = null
var _active_route_id: String = ""
var _last_focus_pos: Vector3 = Vector3(INF, INF, INF)
var _current_zone_id: String = "yard"
var _zone_aabbs: Dictionary = {}
var _signals_connected: bool = false


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _ready() -> void:
	_ensure_road_builder()
	_connect_event_bus()


func _exit_tree() -> void:
	_disconnect_event_bus()
	_zone_aabbs.clear()
	_last_focus_pos = Vector3(INF, INF, INF)


func initialize_route(route_id: String = "rt00_test_corridor") -> bool:
	_ensure_road_builder()
	_connect_event_bus()
	var ok: bool = _road_builder.build_route(route_id)
	if not ok:
		_active_route_id = ""
		_zone_aabbs.clear()
		return false

	_active_route_id = route_id
	_zone_aabbs = _road_builder.get_zone_aabbs()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_zone_id = "yard"
	_apply_profile_graphics_quality()

	# Ensure all zones start visible until focus updates refine culling
	for z_key: String in ZONE_RING_ORDER:
		_road_builder.set_zone_visibility(z_key, true)

	return true


func clear_world() -> void:
	if _road_builder != null and is_instance_valid(_road_builder):
		_road_builder.clear_route()
	_active_route_id = ""
	_zone_aabbs.clear()
	_last_focus_pos = Vector3(INF, INF, INF)
	_current_zone_id = "yard"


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


func get_wetness() -> float:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return 0.0
	return _road_builder.get_wetness()


func get_world_stats() -> Dictionary:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return {}
	var stats: Dictionary = _road_builder.get_build_stats()
	stats["active_zone_id"] = _current_zone_id
	stats["active_route_id"] = _active_route_id
	return stats


func update_focus_position(world_pos: Vector3) -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	if _active_route_id.is_empty():
		return

	if _last_focus_pos.is_finite() and _last_focus_pos.distance_squared_to(world_pos) < FOCUS_UPDATE_MIN_DIST_SQ:
		return
	_last_focus_pos = world_pos

	var progress: Dictionary = _road_builder.get_nearest_route_progress(world_pos)
	_current_zone_id = str(progress.get("zone_id", "yard"))

	# Keep current zone, immediate neighbor zones on the loop, and any zone within horizon radius visible
	var cur_idx: int = ZONE_RING_ORDER.find(_current_zone_id)
	var z_count: int = ZONE_RING_ORDER.size()

	for i: int in range(z_count):
		var z_key: String = str(ZONE_RING_ORDER[i])
		var should_show: bool = true
		if cur_idx >= 0 and _zone_aabbs.has(z_key):
			var is_adjacent: bool = (i == cur_idx) or (i == posmod(cur_idx - 1, z_count)) or (i == posmod(cur_idx + 1, z_count))
			if not is_adjacent:
				var box: AABB = _zone_aabbs[z_key] as AABB
				var clamped_pt: Vector3 = Vector3(
					clampf(world_pos.x, box.position.x, box.position.x + box.size.x),
					clampf(world_pos.y, box.position.y, box.position.y + box.size.y),
					clampf(world_pos.z, box.position.z, box.position.z + box.size.z)
				)
				should_show = world_pos.distance_to(clamped_pt) <= ZONE_VISIBLE_DISTANCE_M
		_road_builder.set_zone_visibility(z_key, should_show)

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
	_apply_profile_graphics_quality()


func _apply_profile_graphics_quality() -> void:
	if _road_builder == null or not is_instance_valid(_road_builder):
		return
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		var q_var: Variant = ps.get("graphics_quality")
		if typeof(q_var) == TYPE_STRING and not (q_var as String).strip_edges().is_empty():
			_road_builder.set_graphics_quality(q_var as String)
			return
	_road_builder.set_graphics_quality("high")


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
