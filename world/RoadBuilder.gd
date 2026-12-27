class_name RoadBuilder
extends Node3D

# Thin Facade for Procedural Spline Road, Surface Perturbation, Terrain Skirt, Guardrail,
# MultiMesh Prop Batching & Pre-Baked Route Cache Fast-Mount (ADR-0007).
# Strictly preserves 1:1 visual + physics surface parity, < 350 Mobile Draw Calls, and 0 orphan leaks.

const _SplineMathScript := preload("res://world/road/RoadSplineMath.gd")
const _MaterialsFactoryScript := preload("res://world/road/RoadMaterialsFactory.gd")
const _SurfaceMesherScript := preload("res://world/road/RoadSurfaceMesher.gd")
const _CurbsTerrainScript := preload("res://world/road/RoadCurbsTerrain.gd")
const _GuardrailsSignsScript := preload("res://world/road/RoadGuardrailsSigns.gd")
const _PropsMultiMeshScript := preload("res://world/road/RoadPropsMultiMesh.gd")
const _CacheRebinderScript := preload("res://world/road/RouteCacheRebinder.gd")
const _LampPoolsScript := preload("res://world/map/SectorLampPoolBuilder.gd")

const ROAD_LATERAL_FRACS: Array = _SurfaceMesherScript.ROAD_LATERAL_FRACS
const TERRAIN_RING_DISTS: Array = _CurbsTerrainScript.TERRAIN_RING_DISTS
const ZONE_ORDER: Array = _SplineMathScript.ZONE_ORDER
const VALLEY_FLOOR_Y: float = _CurbsTerrainScript.VALLEY_FLOOR_Y

var _route_id: String = ""
var _guardrail_spans: Array[Dictionary] = []
var _props_data: Array[Dictionary] = []

var _world_root: Node3D = null
var _zone_visual_roots: Dictionary = {}
var _zone_aabbs: Dictionary = {}
var _subchunk_roots: Array[Node3D] = []
var _subchunk_aabbs: Array[AABB] = []
var _subchunk_has_aabb: Array[bool] = []
var _build_stats: Dictionary = {}
var _shadow_mode: String = "high"
var _shadow_tier: String = "high"
var _last_focus_pos: Vector3 = Vector3(INF, INF, INF)

var _spline: _SplineMathScript = _SplineMathScript.new()
var _materials: _MaterialsFactoryScript = _MaterialsFactoryScript.new()
var _surface_mesher: _SurfaceMesherScript = _SurfaceMesherScript.new()
var _curbs_terrain: _CurbsTerrainScript = _CurbsTerrainScript.new()
var _guardrails_signs: _GuardrailsSignsScript = _GuardrailsSignsScript.new()
var _props_mm: _PropsMultiMeshScript = _PropsMultiMeshScript.new()
var _cache_rebinder: _CacheRebinderScript = _CacheRebinderScript.new()


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _exit_tree() -> void:
	_clear_internal_state(false)


func build_route(route_id: String = "rt00_test_corridor", force_procedural: bool = false) -> bool:
	clear_route()

	var route_dict: Dictionary = _load_route_json(route_id)
	if route_dict.is_empty():
		push_error("RoadBuilder: failed to load route data for '%s'." % route_id)
		return false

	var raw_cps: Variant = route_dict.get("control_points", [])
	if not (raw_cps is Array) or (raw_cps as Array).size() < 4:
		push_error("RoadBuilder: route '%s' has fewer than 4 control points." % route_id)
		return false

	_route_id = str(route_dict.get("id", route_id))
	var is_closed_loop: bool = bool(route_dict.get("is_closed_loop", true))
	var zones_dict: Dictionary = (route_dict.get("zones", {}) as Dictionary).duplicate(true)

	var control_points: Array[Dictionary] = []
	for cp_var: Variant in (raw_cps as Array):
		if cp_var is Dictionary:
			control_points.append(cp_var as Dictionary)

	var surface_features: Array[Dictionary] = []
	var raw_feats: Variant = route_dict.get("surface_features", [])
	if raw_feats is Array:
		for f_var: Variant in (raw_feats as Array):
			if f_var is Dictionary:
				surface_features.append(f_var as Dictionary)

	_guardrail_spans.clear()
	var raw_guards: Variant = route_dict.get("guardrail_spans", [])
	if raw_guards is Array:
		for g_var: Variant in (raw_guards as Array):
			if g_var is Dictionary:
				_guardrail_spans.append(g_var as Dictionary)

	_props_data.clear()
	var raw_props: Variant = route_dict.get("props", [])
	if raw_props is Array:
		for p_var: Variant in (raw_props as Array):
			if p_var is Dictionary:
				_props_data.append(p_var as Dictionary)

	if not _spline.setup_route_data(is_closed_loop, zones_dict, control_points, surface_features):
		push_error("RoadBuilder: degenerate spline length for '%s'." % route_id)
		clear_route()
		return false

	_materials.init_shared_materials()

	var baked_path: String = _cache_rebinder.resolve_baked_route_path(self, _route_id)
	if not force_procedural and ResourceLoader.exists(baked_path):
		var mount_out: Dictionary = {}
		_shadow_tier = _CacheRebinderScript.resolve_effective_shadow_tier(_materials.graphics_quality, _shadow_mode)
		if _cache_rebinder.mount_baked_route_cache(
			self, _route_id, baked_path, _spline.total_length_m, _materials, _guardrails_signs, mount_out, _shadow_tier
		):
			_world_root = mount_out["world_root"] as Node3D
			_zone_visual_roots = mount_out["zone_visual_roots"] as Dictionary
			_zone_aabbs = mount_out["zone_aabbs"] as Dictionary
			_subchunk_roots.assign(mount_out["subchunk_roots"] as Array)
			_subchunk_aabbs.assign(mount_out["subchunk_aabbs"] as Array)
			_build_stats = mount_out["build_stats"] as Dictionary
			_materials.apply_shader_quality_uniforms()
			_materials.set_draw_distance_mode(_materials.draw_distance_mode, _world_root)
			_apply_selective_shadows()
			set_time_lighting_factor(_materials.night_factor)
			set_wetness(_materials.wetness)
			return true
		push_warning("RoadBuilder: baked cache '%s' failed to mount; falling back to procedural build." % baked_path)

	_spline.build_coarse_clearance_table()

	_world_root = Node3D.new()
	_world_root.name = "GeneratedRoute_%s" % _route_id
	_world_root.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_world_root)

	var total_chunks: int = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	_subchunk_roots.clear()
	_subchunk_roots.resize(total_chunks)
	_subchunk_aabbs.clear()
	_subchunk_aabbs.resize(total_chunks)
	_subchunk_has_aabb.clear()
	_subchunk_has_aabb.resize(total_chunks)
	for ci: int in range(total_chunks):
		_subchunk_aabbs[ci] = AABB()
		_subchunk_has_aabb[ci] = false

	_build_stats = {
		"route_id": _route_id,
		"total_length_m": _spline.total_length_m,
		"subchunk_count": total_chunks,
		"total_subchunks": total_chunks,
		"loaded_from_baked_cache": false,
		"road_stations": 0,
		"road_triangles": 0,
		"curb_sidewalk_triangles": 0,
		"terrain_triangles": 0,
		"guardrail_triangles": 0,
		"prop_instances": 0,
		"prop_multimeshes": 0,
		"estimated_world_draw_calls": 0,
	}

	var ctx: Dictionary = {
		"world_root": _world_root,
		"zone_visual_roots": _zone_visual_roots,
		"zone_aabbs": _zone_aabbs,
		"subchunk_roots": _subchunk_roots,
		"subchunk_aabbs": _subchunk_aabbs,
		"subchunk_has_aabb": _subchunk_has_aabb,
		"build_stats": _build_stats,
	}

	var stations: Array[Dictionary] = _spline.generate_adaptive_stations()
	_build_stats["road_stations"] = stations.size()

	_surface_mesher.build_zone_road_and_markings(_spline, _materials, ctx, stations)
	_surface_mesher.build_speed_bump_overlays(_spline, _materials, ctx)
	_guardrails_signs.build_highway_jersey_median(_spline, _materials, ctx)
	_curbs_terrain.build_zone_curbs_and_sidewalks(_spline, _materials, ctx, stations)
	_curbs_terrain.build_terrain_skirts_and_valley(_spline, _materials, ctx, stations)
	_guardrails_signs.build_guardrails(_spline, _materials, ctx, _guardrail_spans)
	_props_mm.build_instanced_props(_spline, _materials, _curbs_terrain, _guardrails_signs, ctx, _props_data)

	# Persist pre-computed AABBs, stats & lamp anchor positions as metadata for < 25 ms .scn fast-mount
	_world_root.set_meta("bsvn_subchunk_aabbs", _subchunk_aabbs.duplicate())
	_world_root.set_meta("bsvn_zone_aabbs", _zone_aabbs.duplicate(true))
	_world_root.set_meta("bsvn_build_stats", _build_stats.duplicate(true))
	_world_root.set_meta("bsvn_lamp_positions", _guardrails_signs.lamp_light_positions.duplicate())

	_materials.apply_shader_quality_uniforms()
	_materials.set_draw_distance_mode(_materials.draw_distance_mode, _world_root)
	_apply_selective_shadows()
	set_time_lighting_factor(_materials.night_factor)
	set_wetness(_materials.wetness)
	return true


func clear_route() -> void:
	_clear_internal_state(true)


func _clear_internal_state(free_nodes: bool) -> void:
	if free_nodes and _world_root != null and is_instance_valid(_world_root):
		if _world_root.get_parent() != null:
			_world_root.get_parent().remove_child(_world_root)
		_world_root.free()
	_world_root = null

	_zone_visual_roots.clear()
	_zone_aabbs.clear()
	_subchunk_roots.clear()
	_subchunk_aabbs.clear()
	_subchunk_has_aabb.clear()
	_guardrail_spans.clear()
	_props_data.clear()
	_build_stats.clear()
	_route_id = ""
	_last_focus_pos = Vector3(INF, INF, INF)

	_spline.clear()
	_materials.clear_materials()
	_guardrails_signs.clear()
	_props_mm.clear()


func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	return _spline.get_zone_spawn_transform(zone_id)


func get_clear_lane_transform(s_m: float, lateral_m: float = 0.0) -> Transform3D:
	return _spline.get_clear_lane_transform(s_m, lateral_m)


func get_zones_info() -> Dictionary:
	return _spline.get_zones_info()


func get_route_total_length() -> float:
	return _spline.get_route_total_length()


func get_build_stats() -> Dictionary:
	return _build_stats.duplicate(true)


func get_world_root() -> Node3D:
	return _world_root


func get_zone_aabbs() -> Dictionary:
	return _zone_aabbs.duplicate(true)


func get_subchunk_aabbs() -> Array[AABB]:
	return _subchunk_aabbs.duplicate()


func set_zone_visibility(zone_id: String, is_visible: bool) -> void:
	if _zone_visual_roots.has(zone_id):
		var root: Node3D = _zone_visual_roots[zone_id] as Node3D
		if root != null and is_instance_valid(root):
			root.visible = is_visible


func set_subchunk_visibility(chunk_idx: int, is_visible: bool) -> void:
	if chunk_idx < 0 or chunk_idx >= _subchunk_roots.size():
		return
	var sc_root: Node3D = _subchunk_roots[chunk_idx]
	if sc_root != null and is_instance_valid(sc_root):
		sc_root.visible = is_visible


func get_visible_subchunk_count() -> int:
	var count: int = 0
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	for idx: int in range(_subchunk_roots.size()):
		var sc: Node3D = _subchunk_roots[idx]
		if sc == null or not is_instance_valid(sc) or not sc.visible:
			continue
		var z_idx: int = int(floor(float(idx) / float(maxi(subs_per_zone, 1))))
		if z_idx >= 0 and z_idx < ZONE_ORDER.size():
			var z_key: String = str(ZONE_ORDER[z_idx])
			if _zone_visual_roots.has(z_key):
				var z_vis: Node3D = _zone_visual_roots[z_key] as Node3D
				if z_vis != null and is_instance_valid(z_vis) and not z_vis.visible:
					continue
		count += 1
	return count


func set_wetness(wet: float) -> void:
	_materials.set_wetness(wet)


func get_wetness() -> float:
	return _materials.get_wetness()


func set_graphics_quality(quality: String) -> void:
	_materials.set_graphics_quality(quality)
	_apply_selective_shadows()
	if _last_focus_pos.is_finite():
		update_pooled_lights_for_focus(_last_focus_pos)


func set_shadow_quality(mode: String) -> void:
	var clean: String = mode.strip_edges().to_lower()
	_shadow_mode = clean if (clean == "off" or clean == "low" or clean == "medium") else "high"
	_apply_selective_shadows()


func get_shadow_quality() -> String:
	return _shadow_mode


func get_shadow_tier() -> String:
	return _shadow_tier


func _apply_selective_shadows() -> void:
	_shadow_tier = _CacheRebinderScript.resolve_effective_shadow_tier(_materials.graphics_quality, _shadow_mode)
	if _world_root != null and is_instance_valid(_world_root):
		_CacheRebinderScript.apply_selective_shadows_to_tree(_world_root, _shadow_tier)


func set_draw_distance_mode(mode: String) -> void:
	_materials.set_draw_distance_mode(mode, _world_root)


func get_draw_distance_mode() -> String:
	return _materials.get_draw_distance_mode()


func set_time_lighting_factor(night_factor: float) -> void:
	_materials.set_time_lighting_factor(night_factor, _guardrails_signs.pooled_lamp_lights)
	_LampPoolsScript.set_lamp_pools_visible(_world_root, _materials.night_factor > _LampPoolsScript.LAMP_POOL_NIGHT_THRESHOLD)
	if _last_focus_pos.is_finite():
		update_pooled_lights_for_focus(_last_focus_pos)


func update_pooled_lights_for_focus(world_pos: Vector3, max_active_dist: float = 135.0) -> void:
	_last_focus_pos = world_pos
	_guardrails_signs.update_pooled_lights_for_focus(world_pos, _materials.night_factor, max_active_dist, _materials.graphics_quality)


func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	return _spline.get_nearest_route_progress(world_pos)


func get_spline_sample_at_s(s_m: float) -> Dictionary:
	return _spline.get_spline_sample_at_s(s_m)


func sample_spline_frame(s_m: float) -> Dictionary:
	return _spline.get_spline_sample_at_s(s_m)


func get_subchunk_index_at_s(s_m: float, zone_hint: String = "") -> int:
	return _spline.get_subchunk_index_at_s(s_m, zone_hint)


func _load_route_json(route_id: String) -> Dictionary:
	var dc: Node = get_node_or_null("/root/DataCatalog")
	if dc != null and dc.has_method("load_route_detail"):
		var res: Variant = dc.call("load_route_detail", route_id)
		if res is Dictionary and not (res as Dictionary).is_empty():
			return res as Dictionary

	var clean_id: String = route_id.strip_edges()
	if clean_id.is_empty() or clean_id.contains("..") or clean_id.contains("/") or clean_id.contains("\\"):
		return {}
	var res_path: String = "res://data/routes/%s.json" % clean_id
	if not FileAccess.file_exists(res_path):
		return {}
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null:
		return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	return parsed as Dictionary if parsed is Dictionary else {}
