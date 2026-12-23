class_name RoadBuilder
extends Node3D

# Procedural Spline Road, Surface Perturbation, Terrain Skirt, Guardrail & MultiMesh Prop Builder.
# Strictly enforces 1:1 visual + physics surface match, < 350 Mobile Draw Calls, and 0 orphan leaks.

const ROAD_LATERAL_FRACS: Array = [-0.50, -0.35, -0.18, 0.0, 0.18, 0.35, 0.50]
const TERRAIN_RING_DISTS: Array = [0.0, 2.2, 8.5, 20.0, 40.0, 65.0]
const ZONE_ORDER: Array = ["yard", "bumps", "mountain", "highway"]

const SHADER_ROAD_ASPHALT: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_TERRAIN_SPLAT: String = "res://shaders/vn_terrain_splat.gdshader"

const TEX_ASPHALT_ALBEDO: String = "res://assets/textures/world/asphalt_albedo.jpg"
const TEX_ASPHALT_NORMAL: String = "res://assets/textures/world/asphalt_normal.png"
const TEX_ASPHALT_ROUGH_PUDDLE: String = "res://assets/textures/world/asphalt_rough_puddle.png"
const TEX_ASPHALT_ROUGH: String = "res://assets/textures/world/asphalt_roughness.png"
const TEX_YARD_CONCRETE_ALBEDO: String = "res://assets/textures/world/yard_concrete_albedo.jpg"
const TEX_YARD_CONCRETE_NORMAL: String = "res://assets/textures/world/yard_concrete_normal.png"
const TEX_SIDEWALK_ALBEDO: String = "res://assets/textures/world/sidewalk_terrazzo_albedo.jpg"
const TEX_SIDEWALK_NORMAL: String = "res://assets/textures/world/sidewalk_terrazzo_normal.png"
const TEX_CURB_ALBEDO: String = "res://assets/textures/world/curb_concrete_albedo.jpg"
const TEX_GRASS_ALBEDO: String = "res://assets/textures/world/grass_tropical_albedo.jpg"
const TEX_DIRT_ALBEDO: String = "res://assets/textures/world/dirt_laterite_albedo.jpg"
const TEX_ROCK_ALBEDO: String = "res://assets/textures/world/rock_cliff_albedo.jpg"
const TEX_ROCK_NORMAL: String = "res://assets/textures/world/rock_cliff_normal.png"
const TEX_TERRAIN_DETAIL_NORMAL: String = "res://assets/textures/world/terrain_detail_normal.png"

const VALLEY_FLOOR_Y: float = -0.45
const ROAD_STEP_DEFAULT: float = 3.0
const ROAD_STEP_HAIRPIN: float = 2.0
const ROAD_STEP_FEATURES: float = 0.75
const ROAD_STEP_SPEEDBUMP: float = 0.35
const SPEEDBUMP_MARGIN_M: float = 1.6
const LUT_SUBSTEPS_PER_CP: int = 8

const VIS_RANGE_FINE_DETAILS_M: float = 210.0
const VIS_RANGE_EDGE_BARRIERS_M: float = 280.0
const VIS_RANGE_TALL_PROPS_M: float = 310.0
const VIS_RANGE_CANOPY_M: float = 420.0
const VIS_RANGE_ROAD_TERRAIN_M: float = 520.0
const VIS_RANGE_INFINITE_M: float = 0.0
const SUBCHUNK_AABB_GROW_M: float = 18.0
const LOCAL_CURSOR_MAX_DIST_SQ: float = 2500.0
const LOCAL_CURSOR_LUT_HALF_WINDOW: int = 28
const LOCAL_CURSOR_FALLBACK_DIST_SQ: float = 900.0

var _route_id: String = ""
var _is_closed_loop: bool = true
var _total_length_m: float = 0.0

var _control_points: Array[Dictionary] = []
var _zones: Dictionary = {}
var _surface_features: Array[Dictionary] = []
var _guardrail_spans: Array[Dictionary] = []
var _props_data: Array[Dictionary] = []

# Dense arc-length lookup table along the Catmull-Rom closed spline
var _lut_s: PackedFloat32Array = PackedFloat32Array()
var _lut_pos: PackedVector3Array = PackedVector3Array()
var _lut_forward: PackedVector3Array = PackedVector3Array()
var _lut_right: PackedVector3Array = PackedVector3Array()
var _lut_up: PackedVector3Array = PackedVector3Array()
var _lut_width: PackedFloat32Array = PackedFloat32Array()
var _lut_bank: PackedFloat32Array = PackedFloat32Array()
var _lut_zone: PackedStringArray = PackedStringArray()

# Coarse centerline spatial lookup for non-adjacent road terrain clearance
var _coarse_pos: PackedVector3Array = PackedVector3Array()
var _coarse_s: PackedFloat32Array = PackedFloat32Array()
var _coarse_half_w: PackedFloat32Array = PackedFloat32Array()
var _coarse_grid: Dictionary = {}

# Generated scene tree containers & materials
var _world_root: Node3D = null
var _zone_visual_roots: Dictionary = {}
var _zone_aabbs: Dictionary = {}
var _subchunk_roots: Array[Node3D] = []
var _subchunk_aabbs: Array[AABB] = []
var _subchunk_has_aabb: Array[bool] = []
var _shared_prop_shapes: Dictionary = {}
var _pooled_lamp_lights: Array[OmniLight3D] = []
var _lamp_light_positions: PackedVector3Array = PackedVector3Array()

# O(1) local-cursor cache for get_nearest_route_progress()
var _last_nearest_lut_idx: int = -1
var _last_nearest_query_pos: Vector3 = Vector3(INF, INF, INF)

var _mat_asphalt: Material = null
var _mat_yard_concrete: Material = null
var _mat_markings: StandardMaterial3D = null
var _mat_speed_bump: StandardMaterial3D = null
var _mat_median: StandardMaterial3D = null
var _mat_terrain: Material = null
var _mat_curb: StandardMaterial3D = null
var _mat_sidewalk: StandardMaterial3D = null
var _mat_gutter: StandardMaterial3D = null
var _mat_guardrail: StandardMaterial3D = null
var _mat_delineator: StandardMaterial3D = null
var _mat_lamp_emissive: StandardMaterial3D = null

var _night_factor: float = 0.0
var _wetness: float = 0.0
var _graphics_quality: String = "high"
var _quality_tier: int = 2
var _build_stats: Dictionary = {}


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
	_is_closed_loop = bool(route_dict.get("is_closed_loop", true))
	_zones = (route_dict.get("zones", {}) as Dictionary).duplicate(true)

	_control_points.clear()
	for cp_var: Variant in (raw_cps as Array):
		if cp_var is Dictionary:
			_control_points.append(cp_var as Dictionary)

	_surface_features.clear()
	var raw_feats: Variant = route_dict.get("surface_features", [])
	if raw_feats is Array:
		for f_var: Variant in (raw_feats as Array):
			if f_var is Dictionary:
				_surface_features.append(f_var as Dictionary)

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

	_build_spline_lut()
	if _total_length_m <= 1.0:
		push_error("RoadBuilder: degenerate spline length for '%s'." % route_id)
		clear_route()
		return false

	_init_shared_materials()

	var baked_path: String = "%s/%s.scn" % [GameConstants.BAKED_ROUTE_CACHE_DIR, _route_id]
	if not force_procedural and ResourceLoader.exists(baked_path):
		if _mount_baked_route_cache(baked_path):
			_apply_shader_quality_uniforms()
			set_time_lighting_factor(_night_factor)
			set_wetness(_wetness)
			return true
		push_warning("RoadBuilder: baked cache '%s' failed to mount; falling back to procedural build." % baked_path)

	_build_coarse_clearance_table()

	_world_root = Node3D.new()
	_world_root.name = "GeneratedRoute_%s" % _route_id
	_world_root.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_world_root)

	_subchunk_roots.clear()
	_subchunk_roots.resize(GameConstants.ROUTE_TOTAL_SUBCHUNKS)
	_subchunk_aabbs.clear()
	_subchunk_aabbs.resize(GameConstants.ROUTE_TOTAL_SUBCHUNKS)
	_subchunk_has_aabb.clear()
	_subchunk_has_aabb.resize(GameConstants.ROUTE_TOTAL_SUBCHUNKS)
	for ci: int in range(GameConstants.ROUTE_TOTAL_SUBCHUNKS):
		_subchunk_aabbs[ci] = AABB()
		_subchunk_has_aabb[ci] = false

	_build_stats = {
		"route_id": _route_id,
		"total_length_m": _total_length_m,
		"subchunk_count": GameConstants.ROUTE_TOTAL_SUBCHUNKS,
		"total_subchunks": GameConstants.ROUTE_TOTAL_SUBCHUNKS,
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

	var stations: Array[Dictionary] = _generate_adaptive_stations()
	_build_stats["road_stations"] = stations.size()

	_build_zone_road_and_markings(stations)
	_build_speed_bump_overlays()
	_build_highway_jersey_median()
	_build_zone_curbs_and_sidewalks(stations)
	_build_terrain_skirts_and_valley(stations)
	_build_guardrails()
	_build_instanced_props()

	# Persist pre-computed AABBs, stats & lamp anchor positions as metadata for < 25 ms .scn fast-mount
	_world_root.set_meta("bsvn_subchunk_aabbs", _subchunk_aabbs.duplicate())
	_world_root.set_meta("bsvn_zone_aabbs", _zone_aabbs.duplicate(true))
	_world_root.set_meta("bsvn_build_stats", _build_stats.duplicate(true))
	_world_root.set_meta("bsvn_lamp_positions", _lamp_light_positions.duplicate())

	_apply_shader_quality_uniforms()
	set_time_lighting_factor(_night_factor)
	set_wetness(_wetness)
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
	_shared_prop_shapes.clear()
	_pooled_lamp_lights.clear()
	_lamp_light_positions = PackedVector3Array()
	_last_nearest_lut_idx = -1
	_last_nearest_query_pos = Vector3(INF, INF, INF)

	_control_points.clear()
	_zones.clear()
	_surface_features.clear()
	_guardrail_spans.clear()
	_props_data.clear()

	_lut_s = PackedFloat32Array()
	_lut_pos = PackedVector3Array()
	_lut_forward = PackedVector3Array()
	_lut_right = PackedVector3Array()
	_lut_up = PackedVector3Array()
	_lut_width = PackedFloat32Array()
	_lut_bank = PackedFloat32Array()
	_lut_zone = PackedStringArray()

	_coarse_pos = PackedVector3Array()
	_coarse_s = PackedFloat32Array()
	_coarse_half_w = PackedFloat32Array()
	_coarse_grid.clear()

	_mat_asphalt = null
	_mat_yard_concrete = null
	_mat_markings = null
	_mat_speed_bump = null
	_mat_median = null
	_mat_terrain = null
	_mat_curb = null
	_mat_sidewalk = null
	_mat_gutter = null
	_mat_guardrail = null
	_mat_delineator = null
	_mat_lamp_emissive = null

	_total_length_m = 0.0
	_route_id = ""
	_build_stats.clear()


func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	if _lut_s.is_empty():
		return Transform3D(Basis.IDENTITY, Vector3(0.0, 0.35, 0.0))

	var zone_key: String = zone_id.strip_edges()
	if not _zones.has(zone_key):
		zone_key = "yard" if _zones.has("yard") else (str(_zones.keys()[0]) if not _zones.is_empty() else "")

	var s_m: float = 55.0
	var lateral_m: float = 0.0
	if not zone_key.is_empty() and _zones.has(zone_key):
		var zinfo: Dictionary = _zones[zone_key] as Dictionary
		s_m = float(zinfo.get("s_m", 0.0))
		lateral_m = float(zinfo.get("lateral_offset_m", 0.0))

	var sample: Dictionary = get_spline_sample_at_s(s_m)
	var pos: Vector3 = sample["pos"]
	var forward: Vector3 = sample["forward"]
	var right: Vector3 = sample["right"]
	var up: Vector3 = sample["up"]
	var width_m: float = float(sample["width_m"])

	var pert: float = _eval_surface_perturbation(s_m, lateral_m, width_m)
	var surface_pos: Vector3 = pos + right * lateral_m + up * pert
	var spawn_pos: Vector3 = surface_pos + up * 0.35
	var basis: Basis = Basis(right, up, -forward).orthonormalized()
	return Transform3D(basis, spawn_pos)


func get_zones_info() -> Dictionary:
	return _zones.duplicate(true)


func get_route_total_length() -> float:
	return _total_length_m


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
	_wetness = clampf(wet, 0.0, 1.0)
	if _mat_asphalt is ShaderMaterial:
		(_mat_asphalt as ShaderMaterial).set_shader_parameter("wetness", _wetness)
	elif _mat_asphalt is StandardMaterial3D:
		var m_a: StandardMaterial3D = _mat_asphalt as StandardMaterial3D
		m_a.roughness = lerpf(0.84, 0.30, _wetness)
		m_a.metallic = lerpf(0.0, 0.08, _wetness)
	if _mat_yard_concrete is ShaderMaterial:
		(_mat_yard_concrete as ShaderMaterial).set_shader_parameter("wetness", _wetness)
	elif _mat_yard_concrete is StandardMaterial3D:
		var m_y: StandardMaterial3D = _mat_yard_concrete as StandardMaterial3D
		m_y.roughness = lerpf(0.82, 0.32, _wetness)
	if _mat_terrain is ShaderMaterial:
		(_mat_terrain as ShaderMaterial).set_shader_parameter("wetness", _wetness)
	elif _mat_terrain is StandardMaterial3D:
		(_mat_terrain as StandardMaterial3D).roughness = lerpf(0.85, 0.50, _wetness)
	if _mat_markings != null:
		_mat_markings.roughness = lerpf(0.72, 0.36, _wetness)
	if _mat_curb != null:
		_mat_curb.roughness = lerpf(0.82, 0.42, _wetness)
	if _mat_sidewalk != null:
		_mat_sidewalk.roughness = lerpf(0.79, 0.34, _wetness)
	if _mat_gutter != null:
		_mat_gutter.roughness = lerpf(0.84, 0.38, _wetness)
	if _mat_median != null:
		_mat_median.roughness = lerpf(0.84, 0.52, _wetness)


func get_wetness() -> float:
	return _wetness


func set_graphics_quality(quality: String) -> void:
	var q: String = quality.strip_edges().to_lower()
	match q:
		"low":
			_graphics_quality = "low"
			_quality_tier = 0
		"medium":
			_graphics_quality = "medium"
			_quality_tier = 1
		_:
			_graphics_quality = "high"
			_quality_tier = 2
	_apply_shader_quality_uniforms()


func _apply_shader_quality_uniforms() -> void:
	var use_normals: bool = _quality_tier >= 1
	if _mat_asphalt is ShaderMaterial:
		(_mat_asphalt as ShaderMaterial).set_shader_parameter("quality_tier", _quality_tier)
	elif _mat_asphalt is StandardMaterial3D:
		var fb_a: StandardMaterial3D = _mat_asphalt as StandardMaterial3D
		fb_a.normal_enabled = use_normals and (fb_a.normal_texture != null)
		fb_a.detail_enabled = use_normals and (fb_a.detail_albedo != null)
	if _mat_yard_concrete is ShaderMaterial:
		(_mat_yard_concrete as ShaderMaterial).set_shader_parameter("quality_tier", _quality_tier)
	elif _mat_yard_concrete is StandardMaterial3D:
		var fb_y: StandardMaterial3D = _mat_yard_concrete as StandardMaterial3D
		fb_y.normal_enabled = use_normals and (fb_y.normal_texture != null)
		fb_y.detail_enabled = use_normals and (fb_y.detail_albedo != null)
	if _mat_terrain is ShaderMaterial:
		(_mat_terrain as ShaderMaterial).set_shader_parameter("quality_tier", _quality_tier)
	elif _mat_terrain is StandardMaterial3D:
		var fb_t: StandardMaterial3D = _mat_terrain as StandardMaterial3D
		fb_t.normal_enabled = use_normals and (fb_t.normal_texture != null)
		fb_t.detail_enabled = use_normals and (fb_t.detail_albedo != null)
	if _mat_curb != null:
		_mat_curb.normal_enabled = use_normals and (_mat_curb.normal_texture != null)
	if _mat_sidewalk != null:
		_mat_sidewalk.normal_enabled = use_normals and (_mat_sidewalk.normal_texture != null)
	if _mat_gutter != null:
		_mat_gutter.normal_enabled = use_normals and (_mat_gutter.normal_texture != null)
	if _mat_median != null:
		_mat_median.normal_enabled = use_normals and (_mat_median.normal_texture != null)


func set_time_lighting_factor(night_factor: float) -> void:
	_night_factor = clampf(night_factor, 0.0, 1.0)
	if _mat_lamp_emissive != null:
		_mat_lamp_emissive.emission_energy_multiplier = lerpf(0.35, 3.2, _night_factor)
	if _mat_delineator != null:
		_mat_delineator.emission_energy_multiplier = lerpf(0.05, 0.95, _night_factor)
	if _mat_markings != null:
		_mat_markings.emission_energy_multiplier = lerpf(0.0, 0.14, _night_factor)
	for lamp: OmniLight3D in _pooled_lamp_lights:
		if is_instance_valid(lamp):
			lamp.visible = _night_factor > 0.18
			lamp.light_energy = lerpf(0.0, 2.2, _night_factor)


func update_pooled_lights_for_focus(world_pos: Vector3, max_active_dist: float = 220.0) -> void:
	if _pooled_lamp_lights.is_empty():
		return
	var max_dist_sq: float = max_active_dist * max_active_dist
	var allow_lights: bool = _night_factor > 0.18
	for i: int in range(_pooled_lamp_lights.size()):
		var lamp: OmniLight3D = _pooled_lamp_lights[i]
		if not is_instance_valid(lamp):
			continue
		if not allow_lights:
			lamp.visible = false
			continue
		var d_sq: float = world_pos.distance_squared_to(_lamp_light_positions[i])
		lamp.visible = d_sq <= max_dist_sq
		if lamp.visible:
			lamp.light_energy = lerpf(0.0, 2.2, _night_factor)


func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	var n: int = _lut_pos.size()
	if n < 2 or _total_length_m <= 0.0:
		return {
			"s_m": 0.0,
			"zone_id": "yard",
			"zone_label_vi": "",
			"total_length_m": _total_length_m,
			"lateral_m": 0.0,
		}

	var best_idx: int = 0
	var best_dist_sq: float = INF
	var used_local_cursor: bool = false

	# O(1) local-cursor window scan when query moved <= 50m from previous frame
	if (
		_last_nearest_lut_idx >= 0
		and _last_nearest_lut_idx < n
		and _last_nearest_query_pos.is_finite()
		and world_pos.distance_squared_to(_last_nearest_query_pos) <= LOCAL_CURSOR_MAX_DIST_SQ
	):
		for offset: int in range(-LOCAL_CURSOR_LUT_HALF_WINDOW, LOCAL_CURSOR_LUT_HALF_WINDOW + 1):
			var idx: int = _last_nearest_lut_idx + offset
			if _is_closed_loop:
				idx = posmod(idx, n - 1)
			else:
				idx = clampi(idx, 0, n - 1)
			var d_sq: float = world_pos.distance_squared_to(_lut_pos[idx])
			if d_sq < best_dist_sq:
				best_dist_sq = d_sq
				best_idx = idx
		if best_dist_sq <= LOCAL_CURSOR_FALLBACK_DIST_SQ:
			used_local_cursor = true

	if not used_local_cursor:
		var stride: int = 8
		var best_coarse_idx: int = 0
		best_dist_sq = INF
		var i: int = 0
		while i < n:
			var d_sq: float = world_pos.distance_squared_to(_lut_pos[i])
			if d_sq < best_dist_sq:
				best_dist_sq = d_sq
				best_coarse_idx = i
			i += stride

		best_idx = best_coarse_idx
		best_dist_sq = INF
		for offset: int in range(-stride, stride + 1):
			var idx: int = best_coarse_idx + offset
			if _is_closed_loop:
				idx = posmod(idx, n - 1)
			else:
				idx = clampi(idx, 0, n - 1)
			var d_sq: float = world_pos.distance_squared_to(_lut_pos[idx])
			if d_sq < best_dist_sq:
				best_dist_sq = d_sq
				best_idx = idx

	_last_nearest_lut_idx = best_idx
	_last_nearest_query_pos = world_pos

	# Refine continuously onto the adjacent LUT segments
	var best_s: float = _lut_s[best_idx]
	var best_proj: Vector3 = _lut_pos[best_idx]
	var min_seg_dist_sq: float = best_dist_sq

	for seg_off: int in range(-1, 1):
		var idx_a: int = best_idx + seg_off
		var idx_b: int = idx_a + 1
		if _is_closed_loop:
			idx_a = posmod(idx_a, n - 1)
			idx_b = idx_a + 1
		else:
			if idx_a < 0 or idx_b >= n:
				continue
		var pa: Vector3 = _lut_pos[idx_a]
		var pb: Vector3 = _lut_pos[idx_b]
		var ab: Vector3 = pb - pa
		var ab_len_sq: float = ab.length_squared()
		if ab_len_sq < 1e-8:
			continue
		var t: float = clampf((world_pos - pa).dot(ab) / ab_len_sq, 0.0, 1.0)
		var proj: Vector3 = pa + ab * t
		var d_sq: float = world_pos.distance_squared_to(proj)
		if d_sq < min_seg_dist_sq:
			min_seg_dist_sq = d_sq
			best_proj = proj
			best_s = lerpf(_lut_s[idx_a], _lut_s[idx_b], t)

	if _is_closed_loop:
		best_s = fposmod(best_s, _total_length_m)
	else:
		best_s = clampf(best_s, 0.0, _total_length_m)

	var sample: Dictionary = get_spline_sample_at_s(best_s)
	var right_vec: Vector3 = sample["right"]
	var lateral_m: float = (world_pos - best_proj).dot(right_vec)
	var zone_id: String = _resolve_zone_id_at_s(best_s, str(sample["zone"]))
	var zone_label_vi: String = ""
	if _zones.has(zone_id):
		zone_label_vi = str((_zones[zone_id] as Dictionary).get("label_vi", zone_id))

	return {
		"s_m": best_s,
		"zone_id": zone_id,
		"zone_label_vi": zone_label_vi,
		"total_length_m": _total_length_m,
		"lateral_m": lateral_m,
	}


func get_spline_sample_at_s(s_m: float) -> Dictionary:
	var n: int = _lut_s.size()
	if n < 2 or _total_length_m <= 0.0:
		return {
			"pos": Vector3.ZERO,
			"forward": Vector3(0.0, 0.0, -1.0),
			"right": Vector3(1.0, 0.0, 0.0),
			"up": Vector3(0.0, 1.0, 0.0),
			"width_m": 12.0,
			"bank_deg": 0.0,
			"zone": "yard",
		}

	var s_q: float = fposmod(s_m, _total_length_m) if _is_closed_loop else clampf(s_m, 0.0, _total_length_m)

	# Binary search on monotonic _lut_s
	var lo: int = 0
	var hi: int = n - 2
	while lo < hi:
		var mid: int = (lo + hi + 1) >> 1
		if _lut_s[mid] <= s_q:
			lo = mid
		else:
			hi = mid - 1

	var s0: float = _lut_s[lo]
	var s1: float = _lut_s[lo + 1]
	var denom: float = maxf(s1 - s0, 1e-6)
	var t: float = clampf((s_q - s0) / denom, 0.0, 1.0)

	var pos: Vector3 = _lut_pos[lo].lerp(_lut_pos[lo + 1], t)
	var forward: Vector3 = _lut_forward[lo].lerp(_lut_forward[lo + 1], t).normalized()
	if forward.length_squared() < 0.01:
		forward = Vector3(0.0, 0.0, -1.0)
	var width_m: float = lerpf(_lut_width[lo], _lut_width[lo + 1], t)
	var bank_deg: float = lerpf(_lut_bank[lo], _lut_bank[lo + 1], t)
	var frame: Array[Vector3] = _compute_banked_frame(forward, bank_deg)
	var zone_id: String = _resolve_zone_id_at_s(s_q, _lut_zone[lo])

	return {
		"pos": pos,
		"forward": frame[0],
		"right": frame[1],
		"up": frame[2],
		"width_m": width_m,
		"bank_deg": bank_deg,
		"zone": zone_id,
	}


# ==============================================================================
# Route JSON Loading & Catmull-Rom Spline LUT
# ==============================================================================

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


func _build_spline_lut() -> void:
	var cp_count: int = _control_points.size()
	var seg_count: int = cp_count if _is_closed_loop else (cp_count - 1)
	var total_samples: int = seg_count * LUT_SUBSTEPS_PER_CP + 1

	_lut_s.resize(total_samples)
	_lut_pos.resize(total_samples)
	_lut_forward.resize(total_samples)
	_lut_right.resize(total_samples)
	_lut_up.resize(total_samples)
	_lut_width.resize(total_samples)
	_lut_bank.resize(total_samples)
	_lut_zone.resize(total_samples)

	var cp_pos: PackedVector3Array = PackedVector3Array()
	var cp_w: PackedFloat32Array = PackedFloat32Array()
	var cp_b: PackedFloat32Array = PackedFloat32Array()
	var cp_z: PackedStringArray = PackedStringArray()
	cp_pos.resize(cp_count)
	cp_w.resize(cp_count)
	cp_b.resize(cp_count)
	cp_z.resize(cp_count)

	for i: int in range(cp_count):
		var d: Dictionary = _control_points[i]
		cp_pos[i] = Vector3(float(d.get("x", 0.0)), float(d.get("y", 0.0)), float(d.get("z", 0.0)))
		cp_w[i] = maxf(float(d.get("width_m", 10.0)), 4.0)
		cp_b[i] = float(d.get("bank_deg", 0.0))
		cp_z[i] = str(d.get("zone", "yard"))

	var idx: int = 0
	var accum_s: float = 0.0
	var prev_p: Vector3 = Vector3.ZERO

	for seg: int in range(seg_count):
		var i0: int = posmod(seg - 1, cp_count) if _is_closed_loop else maxi(seg - 1, 0)
		var i1: int = seg
		var i2: int = posmod(seg + 1, cp_count) if _is_closed_loop else mini(seg + 1, cp_count - 1)
		var i3: int = posmod(seg + 2, cp_count) if _is_closed_loop else mini(seg + 2, cp_count - 1)

		var p0: Vector3 = cp_pos[i0]
		var p1: Vector3 = cp_pos[i1]
		var p2: Vector3 = cp_pos[i2]
		var p3: Vector3 = cp_pos[i3]

		var sub_end: int = LUT_SUBSTEPS_PER_CP if seg < seg_count - 1 else (LUT_SUBSTEPS_PER_CP + 1)
		for sub: int in range(sub_end):
			var t: float = float(sub) / float(LUT_SUBSTEPS_PER_CP)
			var pt: Vector3 = _catmull_rom_vec3(p0, p1, p2, p3, t)
			var tan_vec: Vector3 = _catmull_rom_tangent(p0, p1, p2, p3, t)
			if tan_vec.length_squared() < 1e-6:
				tan_vec = (p2 - p1)
			var fwd: Vector3 = tan_vec.normalized()
			var w: float = lerpf(cp_w[i1], cp_w[i2], t)
			var b: float = lerpf(cp_b[i1], cp_b[i2], t)
			var frame: Array[Vector3] = _compute_banked_frame(fwd, b)

			if idx > 0:
				accum_s += prev_p.distance_to(pt)
			prev_p = pt

			_lut_s[idx] = accum_s
			_lut_pos[idx] = pt
			_lut_forward[idx] = frame[0]
			_lut_right[idx] = frame[1]
			_lut_up[idx] = frame[2]
			_lut_width[idx] = w
			_lut_bank[idx] = b
			_lut_zone[idx] = cp_z[i1] if t < 0.5 else cp_z[i2]
			idx += 1

	_total_length_m = accum_s


func _catmull_rom_vec3(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	var t2: float = t * t
	var t3: float = t2 * t
	return 0.5 * (
		(2.0 * p1)
		+ (-p0 + p2) * t
		+ (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
		+ (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
	)


func _catmull_rom_tangent(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	var t2: float = t * t
	return 0.5 * (
		(-p0 + p2)
		+ (4.0 * p0 - 10.0 * p1 + 8.0 * p2 - 2.0 * p3) * t
		+ (-3.0 * p0 + 9.0 * p1 - 9.0 * p2 + 3.0 * p3) * t2
	)


func _compute_banked_frame(forward: Vector3, bank_deg: float) -> Array[Vector3]:
	var fwd: Vector3 = forward.normalized()
	var flat_right: Vector3 = fwd.cross(Vector3.UP)
	if flat_right.length_squared() < 1e-6:
		flat_right = Vector3(1.0, 0.0, 0.0)
	else:
		flat_right = flat_right.normalized()

	var right_vec: Vector3 = flat_right
	if absf(bank_deg) > 0.001:
		right_vec = flat_right.rotated(fwd, deg_to_rad(bank_deg)).normalized()
	var up_vec: Vector3 = right_vec.cross(fwd).normalized()
	return [fwd, right_vec, up_vec]


func _resolve_zone_id_at_s(s_m: float, fallback_zone: String) -> String:
	for z_key: String in ZONE_ORDER:
		if not _zones.has(z_key):
			continue
		var zd: Dictionary = _zones[z_key] as Dictionary
		var zs: float = float(zd.get("s_start", -1.0))
		var ze: float = float(zd.get("s_end", -1.0))
		if zs >= 0.0 and ze > zs:
			if s_m >= zs and (s_m < ze or (z_key == "highway" and s_m <= maxf(ze, _total_length_m) + 1.0)):
				return z_key
	if not fallback_zone.is_empty():
		return fallback_zone
	return "yard"


func _get_zone_s_range(zone_id: String) -> Vector2:
	var z_idx: int = maxi(0, ZONE_ORDER.find(zone_id))
	var z_count: int = maxi(1, ZONE_ORDER.size())
	var default_span: float = maxf(_total_length_m, 1.0) / float(z_count)
	var zs: float = float(z_idx) * default_span
	var ze: float = float(z_idx + 1) * default_span
	if _zones.has(zone_id):
		var zd: Dictionary = _zones[zone_id] as Dictionary
		var raw_s: float = float(zd.get("s_start", -1.0))
		var raw_e: float = float(zd.get("s_end", -1.0))
		if raw_s >= 0.0 and raw_e > raw_s:
			zs = raw_s
			ze = raw_e
			if z_idx == z_count - 1 and _total_length_m > ze:
				ze = _total_length_m
	return Vector2(zs, maxf(ze, zs + 1.0))


func _get_local_sub_at_s(zone_id: String, s_m: float) -> int:
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var z_range: Vector2 = _get_zone_s_range(zone_id)
	var span: float = maxf(z_range.y - z_range.x, 1.0)
	var rel: float = (s_m - z_range.x) / span
	return clampi(int(floor(rel * float(subs_per_zone))), 0, subs_per_zone - 1)


func get_subchunk_index_at_s(s_m: float, zone_hint: String = "") -> int:
	var s_q: float = s_m
	if _total_length_m > 0.0:
		s_q = fposmod(s_m, _total_length_m) if _is_closed_loop else clampf(s_m, 0.0, _total_length_m)
	var z_key: String = zone_hint if ZONE_ORDER.has(zone_hint) else _resolve_zone_id_at_s(s_q, "yard")
	var z_idx: int = maxi(0, ZONE_ORDER.find(z_key))
	var sub: int = _get_local_sub_at_s(z_key, s_q)
	return z_idx * GameConstants.ROUTE_SUBCHUNKS_PER_ZONE + sub


func _collect_all_subchunk_boundaries() -> Array[float]:
	var bounds: Array[float] = []
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	for z_key: String in ZONE_ORDER:
		var z_range: Vector2 = _get_zone_s_range(z_key)
		var span: float = z_range.y - z_range.x
		for sub: int in range(subs_per_zone):
			var b_s: float = z_range.x + span * (float(sub) / float(subs_per_zone))
			if b_s > 0.05 and b_s < _total_length_m - 0.05:
				bounds.append(b_s)
	bounds.sort()
	return bounds


func _insert_subchunk_boundaries_into_span(base_pts: Array[float], s_start: float, s_end: float) -> Array[float]:
	var merged: Array[float] = base_pts.duplicate()
	for b_s: float in _collect_all_subchunk_boundaries():
		if b_s > s_start + 0.10 and b_s < s_end - 0.10:
			merged.append(b_s)
	merged.sort()
	var clean: Array[float] = []
	for v: float in merged:
		if clean.is_empty() or absf(v - clean[clean.size() - 1]) > 0.05:
			clean.append(v)
	if not clean.is_empty():
		clean[clean.size() - 1] = s_end
	return clean


func _expand_subchunk_aabb(chunk_idx: int, pt: Vector3) -> void:
	if chunk_idx < 0 or chunk_idx >= _subchunk_aabbs.size():
		return
	if not _subchunk_has_aabb[chunk_idx]:
		_subchunk_aabbs[chunk_idx] = AABB(pt, Vector3.ZERO)
		_subchunk_has_aabb[chunk_idx] = true
	else:
		_subchunk_aabbs[chunk_idx] = _subchunk_aabbs[chunk_idx].expand(pt)


func _build_coarse_clearance_table() -> void:
	var step_m: float = 16.0
	var count: int = maxi(4, int(ceil(_total_length_m / step_m)))
	_coarse_pos.resize(count)
	_coarse_s.resize(count)
	_coarse_half_w.resize(count)
	_coarse_grid.clear()
	for i: int in range(count):
		var s: float = (float(i) / float(count)) * _total_length_m
		var smp: Dictionary = get_spline_sample_at_s(s)
		var cp: Vector3 = smp["pos"]
		_coarse_s[i] = s
		_coarse_pos[i] = cp
		_coarse_half_w[i] = float(smp["width_m"]) * 0.5
		var cell: Vector2i = Vector2i(int(floor(cp.x / 64.0)), int(floor(cp.z / 64.0)))
		if not _coarse_grid.has(cell):
			_coarse_grid[cell] = PackedInt32Array()
		var bucket: PackedInt32Array = _coarse_grid[cell]
		bucket.append(i)
		_coarse_grid[cell] = bucket


func _arc_distance_closed(sa: float, sb: float) -> float:
	var diff: float = absf(sa - sb)
	if _is_closed_loop:
		return minf(diff, _total_length_m - diff)
	return diff


# ==============================================================================
# Adaptive Station Sampling & Surface Perturbations (1:1 Visual & Collision)
# ==============================================================================

func _generate_adaptive_stations() -> Array[Dictionary]:
	var stations: Array[Dictionary] = []

	# Collect exact mandatory boundary s values (all 16 sub-chunks + zones + feature starts/ends)
	var mandatory_s: Array[float] = [0.0]
	for b_s: float in _collect_all_subchunk_boundaries():
		mandatory_s.append(b_s)

	for feat: Dictionary in _surface_features:
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if fs > 0.0 and fs < _total_length_m:
			mandatory_s.append(fs)
		if fe > 0.0 and fe < _total_length_m:
			mandatory_s.append(fe)

	mandatory_s.sort()
	var dedup_mandatory: Array[float] = []
	for m_val: float in mandatory_s:
		if dedup_mandatory.is_empty() or absf(m_val - dedup_mandatory[dedup_mandatory.size() - 1]) > 0.05:
			dedup_mandatory.append(m_val)

	var s_vals: Array[float] = []
	var s_curr: float = 0.0
	while s_curr < _total_length_m - 0.05:
		s_vals.append(s_curr)
		var step: float = _desired_step_at_s(s_curr)
		var next_s: float = s_curr + step
		# Snap cleanly onto any mandatory boundary inside (s_curr, next_s]
		for m_s: float in dedup_mandatory:
			if m_s > s_curr + 0.02 and m_s <= next_s + 0.02:
				next_s = m_s
				break
		s_curr = next_s

	if _is_closed_loop:
		s_vals.append(_total_length_m)
	else:
		if s_vals.is_empty() or absf(s_vals[s_vals.size() - 1] - _total_length_m) > 0.05:
			s_vals.append(_total_length_m)

	# Build station records with local signed curvature for hairpin terrain clamping
	var st_count: int = s_vals.size()
	stations.resize(st_count)
	for i: int in range(st_count):
		var s: float = s_vals[i]
		var is_wrap_end: bool = _is_closed_loop and i == st_count - 1
		var s_query: float = 0.0 if is_wrap_end else s
		var smp: Dictionary = get_spline_sample_at_s(s_query)
		var s_prev: float = s_query - 4.0
		var s_next: float = s_query + 4.0
		var f_prev: Vector3 = (get_spline_sample_at_s(s_prev)["forward"] as Vector3)
		var f_next: Vector3 = (get_spline_sample_at_s(s_next)["forward"] as Vector3)
		var flat_p: Vector2 = Vector2(f_prev.x, f_prev.z).normalized()
		var flat_n: Vector2 = Vector2(f_next.x, f_next.z).normalized()
		var cross_2d: float = flat_p.x * flat_n.y - flat_p.y * flat_n.x
		var dot_2d: float = clampf(flat_p.dot(flat_n), -1.0, 1.0)
		var turn_rad: float = atan2(cross_2d, dot_2d)
		# Positive kappa = turning RIGHT (+right), Negative kappa = turning LEFT (-right)
		var signed_kappa: float = turn_rad / 8.0

		var zone_id: String = _resolve_zone_id_at_s(s_query if not is_wrap_end else (_total_length_m - 0.01), str(smp["zone"]))
		stations[i] = {
			"s_m": s,
			"s_query": s_query,
			"pos": smp["pos"],
			"forward": smp["forward"],
			"right": smp["right"],
			"up": smp["up"],
			"width_m": float(smp["width_m"]),
			"bank_deg": float(smp["bank_deg"]),
			"zone": zone_id,
			"kappa": signed_kappa,
		}

	return stations


func _desired_step_at_s(s_m: float) -> float:
	# Highest density across individual 1.8m speed bumps so peak height & ramp are smooth
	for feat: Dictionary in _surface_features:
		var f_type: String = str(feat.get("type", ""))
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if f_type == "speed_bump" and s_m >= fs - SPEEDBUMP_MARGIN_M and s_m <= fe + SPEEDBUMP_MARGIN_M:
			var wl: float = maxf(float(feat.get("wavelength_m", 32.0)), 4.0)
			var bw: float = maxf(float(feat.get("bump_width_m", 1.8)), 0.5)
			var loc: float = fposmod(s_m - fs, wl)
			if loc <= bw + 0.6 or loc >= wl - 0.6:
				return ROAD_STEP_SPEEDBUMP

	# High resolution across the entire surface features corridor (s = 600..1600m)
	if s_m >= 595.0 and s_m <= 1605.0:
		return ROAD_STEP_FEATURES
	for feat: Dictionary in _surface_features:
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if s_m >= fs - 10.0 and s_m <= fe + 10.0:
			return ROAD_STEP_FEATURES

	# Smoother chord step on tight mountain hairpins
	if s_m >= 2580.0 and s_m <= 3140.0:
		return ROAD_STEP_HAIRPIN

	return ROAD_STEP_DEFAULT


func _eval_surface_perturbation(s_m: float, lateral_m: float, width_m: float) -> float:
	if _surface_features.is_empty():
		return 0.0
	var lat_frac: float = clampf(lateral_m / maxf(width_m, 1.0), -0.5, 0.5)
	var h: float = 0.0

	for feat: Dictionary in _surface_features:
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if s_m < fs or s_m > fe:
			continue
		var f_type: String = str(feat.get("type", ""))
		var amp: float = float(feat.get("amplitude_m", 0.1))
		var wl: float = maxf(float(feat.get("wavelength_m", 16.0)), 1.0)
		var side: String = str(feat.get("side", "both"))

		if f_type == "speed_bump":
			var bw: float = maxf(float(feat.get("bump_width_m", 1.8)), 0.4)
			var loc: float = fposmod(s_m - fs, wl)
			if loc <= bw:
				var edge_taper: float = clampf((0.50 - absf(lat_frac)) / 0.04, 0.0, 1.0)
				h += amp * sin(PI * loc / bw) * edge_taper
		elif f_type == "washboard":
			var fade_in: float = clampf((s_m - fs) / 15.0, 0.0, 1.0)
			var fade_out: float = clampf((fe - s_m) / 15.0, 0.0, 1.0)
			var env: float = 0.5 * (1.0 - cos(PI * minf(fade_in, fade_out)))
			h += env * amp * sin(TAU * (s_m - fs) / wl)
		elif f_type == "asymmetric_pothole":
			var fade_in: float = clampf((s_m - fs) / 15.0, 0.0, 1.0)
			var fade_out: float = clampf((fe - s_m) / 15.0, 0.0, 1.0)
			var env: float = 0.5 * (1.0 - cos(PI * minf(fade_in, fade_out)))
			var edge_fade: float = clampf((0.50 - absf(lat_frac)) / 0.14, 0.0, 1.0)
			var phase: float = TAU * (s_m - fs) / wl
			if side == "alternating":
				var track_w: float = clampf(absf(lat_frac) / 0.16, 0.0, 1.0) * edge_fade
				var side_phase: float = phase if lat_frac < 0.0 else (phase + PI)
				var wave: float = sin(side_phase) - 0.30 * maxf(0.0, sin(side_phase * 2.0))
				h += env * amp * track_w * wave
			elif side == "left":
				var track_w: float = clampf(-lat_frac / 0.16, 0.0, 1.0) * edge_fade
				h += env * amp * track_w * sin(phase)
			elif side == "right":
				var track_w: float = clampf(lat_frac / 0.16, 0.0, 1.0) * edge_fade
				h += env * amp * track_w * sin(phase)
			else:
				h += env * amp * edge_fade * sin(phase)

	return h


func _eval_road_vertex_color(s_m: float, lat_frac: float, pert_h: float, zone_id: String) -> Color:
	var base_v: float = 0.98
	# Subtle wheel-track wear darkening for authentic Vietnam highway look
	if absf(lat_frac) > 0.14 and absf(lat_frac) < 0.36:
		base_v -= 0.04
	# Visible darker weathered broken asphalt inside asymmetric potholes & washboard troughs
	if zone_id == "bumps":
		if pert_h < -0.02:
			var dip_t: float = clampf(-pert_h / 0.16, 0.0, 1.0)
			return Color(
				lerpf(base_v, 0.54, dip_t),
				lerpf(base_v, 0.50, dip_t),
				lerpf(base_v, 0.45, dip_t),
				1.0
			)
		elif pert_h > 0.04:
			var crest_t: float = clampf((pert_h - 0.04) / 0.16, 0.0, 1.0)
			return Color(
				lerpf(base_v, 1.0, crest_t),
				lerpf(base_v, 0.98, crest_t),
				lerpf(base_v, 0.94, crest_t),
				1.0
			)
	return Color(base_v, base_v, base_v, 1.0)


# ==============================================================================
# Shared PBR Materials (Defensive Asset Loading)
# ==============================================================================

func _load_texture_safe(res_path: String) -> Texture2D:
	if not ResourceLoader.exists(res_path):
		return null
	var loaded: Resource = ResourceLoader.load(res_path)
	if loaded is Texture2D:
		return loaded as Texture2D
	return null


func _load_shader_safe(res_path: String) -> Shader:
	if not ResourceLoader.exists(res_path):
		return null
	var loaded: Resource = ResourceLoader.load(res_path)
	if loaded is Shader:
		return loaded as Shader
	return null


func _init_shared_materials() -> void:
	var road_shader: Shader = _load_shader_safe(SHADER_ROAD_ASPHALT)
	var terrain_shader: Shader = _load_shader_safe(SHADER_TERRAIN_SPLAT)

	var asphalt_alb: Texture2D = _load_texture_safe(TEX_ASPHALT_ALBEDO)
	var asphalt_nrm: Texture2D = _load_texture_safe(TEX_ASPHALT_NORMAL)
	var asphalt_rp: Texture2D = _load_texture_safe(TEX_ASPHALT_ROUGH_PUDDLE)
	var asphalt_rough: Texture2D = _load_texture_safe(TEX_ASPHALT_ROUGH)
	var yard_alb: Texture2D = _load_texture_safe(TEX_YARD_CONCRETE_ALBEDO)
	var yard_nrm: Texture2D = _load_texture_safe(TEX_YARD_CONCRETE_NORMAL)
	var sidewalk_alb: Texture2D = _load_texture_safe(TEX_SIDEWALK_ALBEDO)
	var sidewalk_nrm: Texture2D = _load_texture_safe(TEX_SIDEWALK_NORMAL)
	var curb_alb: Texture2D = _load_texture_safe(TEX_CURB_ALBEDO)
	var grass_alb: Texture2D = _load_texture_safe(TEX_GRASS_ALBEDO)
	var dirt_alb: Texture2D = _load_texture_safe(TEX_DIRT_ALBEDO)
	var rock_alb: Texture2D = _load_texture_safe(TEX_ROCK_ALBEDO)
	var rock_nrm: Texture2D = _load_texture_safe(TEX_ROCK_NORMAL)
	var detail_nrm: Texture2D = _load_texture_safe(TEX_TERRAIN_DETAIL_NORMAL)

	if road_shader != null and asphalt_alb != null and asphalt_rp != null:
		var sm_asphalt: ShaderMaterial = ShaderMaterial.new()
		sm_asphalt.shader = road_shader
		sm_asphalt.set_shader_parameter("albedo_tex", asphalt_alb)
		if asphalt_nrm != null:
			sm_asphalt.set_shader_parameter("normal_tex", asphalt_nrm)
		sm_asphalt.set_shader_parameter("rough_puddle_tex", asphalt_rp)
		sm_asphalt.set_shader_parameter("is_concrete_yard", 0.0)
		sm_asphalt.set_shader_parameter("wetness", _wetness)
		sm_asphalt.set_shader_parameter("quality_tier", _quality_tier)
		sm_asphalt.set_shader_parameter("normal_strength", 0.55)
		sm_asphalt.set_shader_parameter("macro_scale", 0.17)
		_mat_asphalt = sm_asphalt
	else:
		var fb_asphalt: StandardMaterial3D = StandardMaterial3D.new()
		fb_asphalt.vertex_color_use_as_albedo = true
		fb_asphalt.metallic = 0.0
		fb_asphalt.roughness = 0.84
		if asphalt_alb != null:
			fb_asphalt.albedo_texture = asphalt_alb
			fb_asphalt.albedo_color = Color(1.0, 1.0, 1.0, 1.0)
			fb_asphalt.detail_enabled = _quality_tier >= 1
			fb_asphalt.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
			fb_asphalt.uv2_triplanar = true
			fb_asphalt.uv2_world_triplanar = true
			fb_asphalt.uv2_scale = Vector3(0.06, 0.06, 0.06)
			fb_asphalt.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
			fb_asphalt.detail_albedo = asphalt_rough if asphalt_rough != null else asphalt_alb
		else:
			fb_asphalt.albedo_color = Color(0.28, 0.29, 0.31, 1.0)
		if asphalt_rough != null:
			fb_asphalt.roughness_texture = asphalt_rough
		if asphalt_nrm != null:
			fb_asphalt.normal_texture = asphalt_nrm
			fb_asphalt.normal_scale = 0.55
			fb_asphalt.normal_enabled = _quality_tier >= 1
		_mat_asphalt = fb_asphalt

	if road_shader != null and yard_alb != null and asphalt_rp != null:
		var sm_yard: ShaderMaterial = ShaderMaterial.new()
		sm_yard.shader = road_shader
		sm_yard.set_shader_parameter("albedo_tex", yard_alb)
		if yard_nrm != null:
			sm_yard.set_shader_parameter("normal_tex", yard_nrm)
		sm_yard.set_shader_parameter("rough_puddle_tex", asphalt_rp)
		sm_yard.set_shader_parameter("is_concrete_yard", 1.0)
		sm_yard.set_shader_parameter("wetness", _wetness)
		sm_yard.set_shader_parameter("quality_tier", _quality_tier)
		sm_yard.set_shader_parameter("normal_strength", 0.50)
		sm_yard.set_shader_parameter("macro_scale", 0.17)
		_mat_yard_concrete = sm_yard
	else:
		var fb_yard: StandardMaterial3D = StandardMaterial3D.new()
		fb_yard.vertex_color_use_as_albedo = true
		fb_yard.metallic = 0.0
		fb_yard.roughness = 0.82
		if yard_alb != null:
			fb_yard.albedo_texture = yard_alb
			fb_yard.albedo_color = Color(1.0, 1.0, 0.98, 1.0)
			fb_yard.detail_enabled = _quality_tier >= 1
			fb_yard.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
			fb_yard.uv2_triplanar = true
			fb_yard.uv2_world_triplanar = true
			fb_yard.uv2_scale = Vector3(0.045, 0.045, 0.045)
			fb_yard.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
			fb_yard.detail_albedo = asphalt_rough if asphalt_rough != null else yard_alb
		else:
			fb_yard.albedo_color = Color(0.54, 0.53, 0.50, 1.0)
		if yard_nrm != null:
			fb_yard.normal_texture = yard_nrm
			fb_yard.normal_scale = 0.50
			fb_yard.normal_enabled = _quality_tier >= 1
		_mat_yard_concrete = fb_yard

	if terrain_shader != null and dirt_alb != null and grass_alb != null and rock_alb != null:
		var sm_terrain: ShaderMaterial = ShaderMaterial.new()
		sm_terrain.shader = terrain_shader
		sm_terrain.set_shader_parameter("dirt_albedo", dirt_alb)
		sm_terrain.set_shader_parameter("grass_albedo", grass_alb)
		sm_terrain.set_shader_parameter("rock_albedo", rock_alb)
		if detail_nrm != null:
			sm_terrain.set_shader_parameter("detail_normal", detail_nrm)
		if rock_nrm != null:
			sm_terrain.set_shader_parameter("rock_normal", rock_nrm)
		sm_terrain.set_shader_parameter("wetness", _wetness)
		sm_terrain.set_shader_parameter("quality_tier", _quality_tier)
		sm_terrain.set_shader_parameter("rock_uv_scale", 0.14)
		sm_terrain.set_shader_parameter("ground_uv_scale", 0.09)
		_mat_terrain = sm_terrain
	else:
		var fb_terrain: StandardMaterial3D = StandardMaterial3D.new()
		fb_terrain.vertex_color_use_as_albedo = true
		fb_terrain.metallic = 0.0
		fb_terrain.roughness = 0.85
		if grass_alb != null:
			fb_terrain.albedo_texture = grass_alb
			fb_terrain.albedo_color = Color(0.98, 1.0, 0.94, 1.0)
			fb_terrain.detail_enabled = _quality_tier >= 1
			fb_terrain.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
			fb_terrain.uv2_triplanar = true
			fb_terrain.uv2_world_triplanar = true
			fb_terrain.uv2_scale = Vector3(0.028, 0.028, 0.028)
			fb_terrain.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
			fb_terrain.detail_albedo = asphalt_rough if asphalt_rough != null else grass_alb
		else:
			fb_terrain.albedo_color = Color(0.28, 0.38, 0.20, 1.0)
		if detail_nrm != null:
			fb_terrain.normal_texture = detail_nrm
			fb_terrain.normal_scale = 0.50
			fb_terrain.normal_enabled = _quality_tier >= 1
		_mat_terrain = fb_terrain

	_mat_curb = StandardMaterial3D.new()
	_mat_curb.vertex_color_use_as_albedo = true
	_mat_curb.metallic = 0.0
	_mat_curb.roughness = 0.82
	if curb_alb != null:
		_mat_curb.albedo_texture = curb_alb
		_mat_curb.albedo_color = Color(0.98, 0.98, 0.96, 1.0)
	else:
		_mat_curb.albedo_color = Color(0.76, 0.75, 0.72, 1.0)
	if yard_nrm != null:
		_mat_curb.normal_texture = yard_nrm
		_mat_curb.normal_scale = 0.48
		_mat_curb.normal_enabled = _quality_tier >= 1

	_mat_sidewalk = StandardMaterial3D.new()
	_mat_sidewalk.vertex_color_use_as_albedo = true
	_mat_sidewalk.metallic = 0.0
	_mat_sidewalk.roughness = 0.79
	if sidewalk_alb != null:
		_mat_sidewalk.albedo_texture = sidewalk_alb
		_mat_sidewalk.albedo_color = Color(0.98, 0.98, 0.96, 1.0)
	else:
		_mat_sidewalk.albedo_color = Color(0.62, 0.60, 0.56, 1.0)
	if sidewalk_nrm != null:
		_mat_sidewalk.normal_texture = sidewalk_nrm
		_mat_sidewalk.normal_scale = 0.52
		_mat_sidewalk.normal_enabled = _quality_tier >= 1

	_mat_gutter = StandardMaterial3D.new()
	_mat_gutter.vertex_color_use_as_albedo = true
	_mat_gutter.metallic = 0.0
	_mat_gutter.roughness = 0.84
	if yard_alb != null:
		_mat_gutter.albedo_texture = yard_alb
		_mat_gutter.albedo_color = Color(0.84, 0.81, 0.75, 1.0)
	else:
		_mat_gutter.albedo_color = Color(0.46, 0.44, 0.40, 1.0)
	if yard_nrm != null:
		_mat_gutter.normal_texture = yard_nrm
		_mat_gutter.normal_scale = 0.52
		_mat_gutter.normal_enabled = _quality_tier >= 1

	_mat_markings = StandardMaterial3D.new()
	_mat_markings.vertex_color_use_as_albedo = true
	_mat_markings.albedo_color = Color(1.0, 1.0, 1.0, 1.0)
	_mat_markings.metallic = 0.0
	_mat_markings.roughness = 0.72
	_mat_markings.emission_enabled = true
	_mat_markings.emission = Color(0.84, 0.82, 0.74, 1.0)
	_mat_markings.emission_energy_multiplier = 0.0

	_mat_speed_bump = StandardMaterial3D.new()
	_mat_speed_bump.vertex_color_use_as_albedo = true
	_mat_speed_bump.albedo_color = Color(1.0, 1.0, 1.0, 1.0)
	_mat_speed_bump.metallic = 0.04
	_mat_speed_bump.roughness = 0.54
	_mat_speed_bump.emission_enabled = true
	_mat_speed_bump.emission = Color(0.42, 0.34, 0.04, 1.0)
	_mat_speed_bump.emission_energy_multiplier = 0.14

	_mat_median = StandardMaterial3D.new()
	_mat_median.vertex_color_use_as_albedo = true
	_mat_median.metallic = 0.0
	_mat_median.roughness = 0.84
	if yard_alb != null:
		_mat_median.albedo_texture = yard_alb
		_mat_median.albedo_color = Color(0.98, 0.96, 0.93, 1.0)
	else:
		_mat_median.albedo_color = Color(0.86, 0.84, 0.80, 1.0)
	if yard_nrm != null:
		_mat_median.normal_texture = yard_nrm
		_mat_median.normal_scale = 0.50
		_mat_median.normal_enabled = _quality_tier >= 1

	_mat_guardrail = StandardMaterial3D.new()
	_mat_guardrail.vertex_color_use_as_albedo = true
	_mat_guardrail.albedo_color = Color(0.78, 0.80, 0.82, 1.0)
	_mat_guardrail.metallic = 0.70
	_mat_guardrail.roughness = 0.36

	_mat_delineator = StandardMaterial3D.new()
	_mat_delineator.vertex_color_use_as_albedo = true
	_mat_delineator.albedo_color = Color(1.0, 1.0, 1.0, 1.0)
	_mat_delineator.metallic = 0.05
	_mat_delineator.roughness = 0.25
	_mat_delineator.emission_enabled = true
	_mat_delineator.emission = Color(0.95, 0.30, 0.18, 1.0)
	_mat_delineator.emission_energy_multiplier = 0.10

	_mat_lamp_emissive = StandardMaterial3D.new()
	_mat_lamp_emissive.albedo_color = Color(1.0, 0.94, 0.78, 1.0)
	_mat_lamp_emissive.roughness = 0.20
	_mat_lamp_emissive.emission_enabled = true
	_mat_lamp_emissive.emission = Color(1.0, 0.86, 0.56, 1.0)
	_mat_lamp_emissive.emission_energy_multiplier = 1.2


func _get_material_by_key(mat_key: String) -> Material:
	match mat_key:
		"asphalt":
			return _mat_asphalt
		"yard_concrete":
			return _mat_yard_concrete
		"markings":
			return _mat_markings
		"speed_bump":
			return _mat_speed_bump
		"median":
			return _mat_median
		"terrain":
			return _mat_terrain
		"curb":
			return _mat_curb
		"sidewalk":
			return _mat_sidewalk
		"gutter":
			return _mat_gutter
		"guardrail":
			return _mat_guardrail
		"delineator":
			return _mat_delineator
		_:
			return null


func _configure_geometry_lod(
	gi: GeometryInstance3D,
	range_end: float,
	shadow_mode: GeometryInstance3D.ShadowCastingSetting
) -> void:
	gi.layers = GameConstants.VISUAL_LAYER_WORLD
	gi.cast_shadow = shadow_mode
	gi.visibility_range_begin = 0.0
	gi.visibility_range_begin_margin = 0.0
	gi.visibility_range_end = range_end
	gi.visibility_range_end_margin = 0.0
	gi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED


func _bind_lamp_emissive_to_prop_mesh(mesh: Mesh) -> void:
	if mesh == null or _mat_lamp_emissive == null:
		return
	for si: int in range(mesh.get_surface_count()):
		var smat: Material = mesh.surface_get_material(si)
		if smat == _mat_lamp_emissive:
			continue
		if smat is StandardMaterial3D:
			var std_m: StandardMaterial3D = smat as StandardMaterial3D
			if std_m.emission_enabled and std_m.albedo_texture == null:
				mesh.surface_set_material(si, _mat_lamp_emissive)


func _mount_baked_route_cache(baked_path: String) -> bool:
	var loaded: Resource = ResourceLoader.load(baked_path, "PackedScene")
	if not (loaded is PackedScene):
		return false
	var inst: Node = (loaded as PackedScene).instantiate()
	if not (inst is Node3D):
		if inst != null:
			inst.free()
		return false

	_world_root = inst as Node3D
	_world_root.name = "GeneratedRoute_%s" % _route_id
	_world_root.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_world_root)

	var total_chunks: int = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	_zone_visual_roots.clear()
	_subchunk_roots.clear()
	_subchunk_roots.resize(total_chunks)

	for z_idx: int in range(ZONE_ORDER.size()):
		var z_key: String = str(ZONE_ORDER[z_idx])
		var z_vis: Node3D = _world_root.get_node_or_null("Zone_%s/Visuals" % z_key) as Node3D
		if z_vis == null:
			clear_route()
			return false
		_zone_visual_roots[z_key] = z_vis
		for sub: int in range(subs_per_zone):
			var sc_node: Node3D = z_vis.get_node_or_null("SubChunk_%d" % sub) as Node3D
			if sc_node == null:
				clear_route()
				return false
			_subchunk_roots[z_idx * subs_per_zone + sub] = sc_node

	_subchunk_aabbs.clear()
	_subchunk_aabbs.resize(total_chunks)
	for ci: int in range(total_chunks):
		_subchunk_aabbs[ci] = AABB()
	var raw_sc_aabbs: Variant = _world_root.get_meta("bsvn_subchunk_aabbs", [])
	if raw_sc_aabbs is Array:
		var src_arr: Array = raw_sc_aabbs as Array
		for ci: int in range(mini(src_arr.size(), total_chunks)):
			if src_arr[ci] is AABB:
				_subchunk_aabbs[ci] = src_arr[ci] as AABB

	_zone_aabbs.clear()
	var raw_z_aabbs: Variant = _world_root.get_meta("bsvn_zone_aabbs", {})
	if raw_z_aabbs is Dictionary:
		_zone_aabbs = (raw_z_aabbs as Dictionary).duplicate(true)

	_build_stats.clear()
	var raw_stats: Variant = _world_root.get_meta("bsvn_build_stats", {})
	if raw_stats is Dictionary:
		_build_stats = (raw_stats as Dictionary).duplicate(true)
	_build_stats["route_id"] = _route_id
	_build_stats["total_length_m"] = _total_length_m
	_build_stats["subchunk_count"] = total_chunks
	_build_stats["total_subchunks"] = total_chunks
	_build_stats["loaded_from_baked_cache"] = true

	_pooled_lamp_lights.clear()
	_lamp_light_positions = PackedVector3Array()
	_rebind_baked_world_tree(_world_root)

	var raw_lamp_pos: Variant = _world_root.get_meta("bsvn_lamp_positions", PackedVector3Array())
	if raw_lamp_pos is PackedVector3Array and (raw_lamp_pos as PackedVector3Array).size() == _pooled_lamp_lights.size():
		_lamp_light_positions = (raw_lamp_pos as PackedVector3Array).duplicate()

	return true


func _rebind_baked_world_tree(node: Node) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.has_meta("bsvn_mat_key"):
			var mat_key: String = str(mi.get_meta("bsvn_mat_key"))
			var live_mat: Material = _get_material_by_key(mat_key)
			if live_mat != null and mi.mesh != null and mi.mesh.get_surface_count() > 0:
				mi.mesh.surface_set_material(0, live_mat)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null:
			if mmi.has_meta("bsvn_mm_buffer"):
				var raw_buf: Variant = mmi.get_meta("bsvn_mm_buffer")
				if raw_buf is PackedFloat32Array:
					var saved_buf: PackedFloat32Array = raw_buf as PackedFloat32Array
					if saved_buf.size() == mmi.multimesh.instance_count * 12:
						mmi.multimesh.buffer = saved_buf
			if mmi.has_meta("bsvn_mm_aabb"):
				var raw_aabb: Variant = mmi.get_meta("bsvn_mm_aabb")
				if raw_aabb is AABB:
					mmi.multimesh.custom_aabb = raw_aabb as AABB
			var ptype: String = str(mmi.get_meta("bsvn_prop_type", ""))
			if ptype == "street_lamp" or ptype == "terminal_canopy" or mmi.name.begins_with("MM_street_lamp") or mmi.name.begins_with("MM_terminal_canopy"):
				if mmi.multimesh.mesh != null:
					_bind_lamp_emissive_to_prop_mesh(mmi.multimesh.mesh)
	elif node is OmniLight3D:
		var omni: OmniLight3D = node as OmniLight3D
		if omni.name.begins_with("PooledLampLight_"):
			_pooled_lamp_lights.append(omni)
			_lamp_light_positions.append(omni.position)

	for child: Node in node.get_children():
		_rebind_baked_world_tree(child)


# ==============================================================================
# Zone Chunked Road Surface + Exact 1:1 ConcavePolygonShape3D + Markings
# ==============================================================================

func _build_zone_road_and_markings(stations: Array[Dictionary]) -> void:
	var n_stations: int = stations.size()
	if n_stations < 2:
		return

	# Precompute exact 7-column 3D surface positions for EVERY station once so adjacent zone chunks
	# share bit-identical boundary vertices (0.000mm seam).
	var cols: int = ROAD_LATERAL_FRACS.size()
	var station_verts: Array[PackedVector3Array] = []
	var station_colors: Array[PackedColorArray] = []
	station_verts.resize(n_stations)
	station_colors.resize(n_stations)

	for i: int in range(n_stations):
		var st: Dictionary = stations[i]
		var s_q: float = float(st["s_query"])
		var pos: Vector3 = st["pos"]
		var right: Vector3 = st["right"]
		var up: Vector3 = st["up"]
		var w: float = float(st["width_m"])
		var zid: String = str(st["zone"])

		var row_v: PackedVector3Array = PackedVector3Array()
		var row_c: PackedColorArray = PackedColorArray()
		row_v.resize(cols)
		row_c.resize(cols)
		for j: int in range(cols):
			var frac: float = float(ROAD_LATERAL_FRACS[j])
			var lat_m: float = frac * w
			var pert: float = _eval_surface_perturbation(s_q, lat_m, w)
			row_v[j] = pos + right * lat_m + up * pert
			row_c[j] = _eval_road_vertex_color(s_q, frac, pert, zid)
		station_verts[i] = row_v
		station_colors[i] = row_c

	# Build 4 zones x 4 spatial sub-chunks = 16 visual sub-chunks + exact 1:1 zone physics collision
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var total_road_tris: int = 0

	for z_idx: int in range(ZONE_ORDER.size()):
		var z_key: String = str(ZONE_ORDER[z_idx])
		var z_container: Node3D = Node3D.new()
		z_container.name = "Zone_%s" % z_key
		_world_root.add_child(z_container)

		var z_visual: Node3D = Node3D.new()
		z_visual.name = "Visuals"
		z_container.add_child(z_visual)
		_zone_visual_roots[z_key] = z_visual

		var st_road_subs: Array[SurfaceTool] = []
		var st_mark_subs: Array[SurfaceTool] = []
		var road_seg_counts: PackedInt32Array = PackedInt32Array()
		var mark_prim_counts: PackedInt32Array = PackedInt32Array()
		st_road_subs.resize(subs_per_zone)
		st_mark_subs.resize(subs_per_zone)
		road_seg_counts.resize(subs_per_zone)
		mark_prim_counts.resize(subs_per_zone)

		for sub: int in range(subs_per_zone):
			var sc_node: Node3D = Node3D.new()
			sc_node.name = "SubChunk_%d" % sub
			z_visual.add_child(sc_node)
			_subchunk_roots[z_idx * subs_per_zone + sub] = sc_node

			var st_r: SurfaceTool = SurfaceTool.new()
			st_r.begin(Mesh.PRIMITIVE_TRIANGLES)
			st_road_subs[sub] = st_r

			var st_m: SurfaceTool = SurfaceTool.new()
			st_m.begin(Mesh.PRIMITIVE_TRIANGLES)
			st_mark_subs[sub] = st_m

			road_seg_counts[sub] = 0
			mark_prim_counts[sub] = 0

		var col_faces: PackedVector3Array = PackedVector3Array()
		var chunk_aabb: AABB = AABB()
		var has_aabb: bool = false
		var zone_seg_added: int = 0

		for i: int in range(n_stations - 1):
			var st0: Dictionary = stations[i]
			var st1: Dictionary = stations[i + 1]
			var seg_zone: String = str(st0["zone"])
			if seg_zone != z_key:
				continue

			var s0: float = float(st0["s_m"])
			var s1: float = float(st1["s_m"])
			var s_mid: float = 0.5 * (s0 + s1)
			var sub: int = _get_local_sub_at_s(z_key, s_mid)
			var chunk_idx: int = z_idx * subs_per_zone + sub

			var w0: float = float(st0["width_m"])
			var w1: float = float(st1["width_m"])
			var up_avg: Vector3 = ((st0["up"] as Vector3) + (st1["up"] as Vector3)).normalized()

			var rv0: PackedVector3Array = station_verts[i]
			var rv1: PackedVector3Array = station_verts[i + 1]
			var rc0: PackedColorArray = station_colors[i]
			var rc1: PackedColorArray = station_colors[i + 1]
			var st_road: SurfaceTool = st_road_subs[sub]

			for j: int in range(cols - 1):
				var v00: Vector3 = rv0[j]
				var v10: Vector3 = rv1[j]
				var v11: Vector3 = rv1[j + 1]
				var v01: Vector3 = rv0[j + 1]

				var f_j: float = float(ROAD_LATERAL_FRACS[j])
				var f_j1: float = float(ROAD_LATERAL_FRACS[j + 1])
				var uv_scale: float = (1.0 / 5.5) if z_key == "yard" else 0.25
				var u00: Vector2 = Vector2(f_j * w0 * uv_scale, s0 * uv_scale)
				var u10: Vector2 = Vector2(f_j * w1 * uv_scale, s1 * uv_scale)
				var u11: Vector2 = Vector2(f_j1 * w1 * uv_scale, s1 * uv_scale)
				var u01: Vector2 = Vector2(f_j1 * w0 * uv_scale, s0 * uv_scale)

				_add_quad_cw_with_collision(
					st_road, col_faces,
					v00, v10, v11, v01,
					u00, u10, u11, u01,
					rc0[j], rc1[j], rc1[j + 1], rc0[j + 1],
					up_avg
				)
				total_road_tris += 2

			if not has_aabb:
				chunk_aabb = AABB(rv0[0], Vector3.ZERO)
				has_aabb = true
			chunk_aabb = chunk_aabb.expand(rv0[0]).expand(rv0[cols - 1]).expand(rv1[0]).expand(rv1[cols - 1])

			_expand_subchunk_aabb(chunk_idx, rv0[0])
			_expand_subchunk_aabb(chunk_idx, rv0[cols - 1])
			_expand_subchunk_aabb(chunk_idx, rv1[0])
			_expand_subchunk_aabb(chunk_idx, rv1[cols - 1])

			_emit_segment_road_markings(st_mark_subs[sub], st0, st1, z_key)
			road_seg_counts[sub] += 1
			mark_prim_counts[sub] += 1
			zone_seg_added += 1

		# Add zone-specific painted markings routed into their owning SubChunk_<sub>
		if z_key == "yard":
			_emit_yard_special_markings(st_mark_subs, mark_prim_counts)
		elif z_key == "bumps":
			_emit_bumps_warning_bars(st_mark_subs, mark_prim_counts)
		elif z_key == "highway":
			_emit_highway_braking_markers(st_mark_subs, mark_prim_counts)

		var road_mat_key: String = "yard_concrete" if z_key == "yard" else "asphalt"
		var road_mat: Material = _mat_yard_concrete if z_key == "yard" else _mat_asphalt

		for sub: int in range(subs_per_zone):
			var sc_parent: Node3D = _subchunk_roots[z_idx * subs_per_zone + sub]
			if road_seg_counts[sub] > 0:
				var st_r: SurfaceTool = st_road_subs[sub]
				st_r.index()
				st_r.generate_normals()
				st_r.generate_tangents()
				var road_mesh: ArrayMesh = st_r.commit()
				if road_mesh.get_surface_count() > 0:
					road_mesh.surface_set_material(0, road_mat)
					var road_mi: MeshInstance3D = MeshInstance3D.new()
					road_mi.name = ("RoadSurface_%s" % z_key) if sub == 0 else ("RoadSurface_%s_%d" % [z_key, sub])
					road_mi.mesh = road_mesh
					_configure_geometry_lod(road_mi, VIS_RANGE_ROAD_TERRAIN_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
					road_mi.set_meta("bsvn_mat_key", road_mat_key)
					sc_parent.add_child(road_mi)
					_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1

			if mark_prim_counts[sub] > 0:
				var st_m: SurfaceTool = st_mark_subs[sub]
				st_m.index()
				st_m.generate_normals()
				var mark_mesh: ArrayMesh = st_m.commit()
				if mark_mesh.get_surface_count() > 0:
					mark_mesh.surface_set_material(0, _mat_markings)
					var mark_mi: MeshInstance3D = MeshInstance3D.new()
					mark_mi.name = "RoadMarkings_%s_%d" % [z_key, sub]
					mark_mi.mesh = mark_mesh
					_configure_geometry_lod(mark_mi, VIS_RANGE_FINE_DETAILS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
					mark_mi.set_meta("bsvn_mat_key", "markings")
					sc_parent.add_child(mark_mi)
					_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1

		if zone_seg_added > 0 and col_faces.size() >= 3:
			# 1:1 exact ConcavePolygonShape3D collision on LAYER_ROAD_TERRAIN (outside Visuals so always active)
			var body: StaticBody3D = StaticBody3D.new()
			body.name = "RoadCollision_%s" % z_key
			body.collision_layer = GameConstants.LAYER_ROAD_TERRAIN
			body.collision_mask = 0
			var shape: ConcavePolygonShape3D = ConcavePolygonShape3D.new()
			shape.set_faces(col_faces)
			var col_node: CollisionShape3D = CollisionShape3D.new()
			col_node.shape = shape
			body.add_child(col_node)
			z_container.add_child(body)

		if has_aabb:
			_zone_aabbs[z_key] = chunk_aabb.grow(70.0)

	_build_stats["road_triangles"] = total_road_tris


func _emit_segment_road_markings(st: SurfaceTool, st0: Dictionary, st1: Dictionary, zone_id: String) -> void:
	var s0: float = float(st0["s_m"])
	var s1: float = float(st1["s_m"])
	var w0: float = float(st0["width_m"])
	var w1: float = float(st1["width_m"])
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)
	var col_red: Color = Color(0.88, 0.22, 0.16, 1.0)

	# Outer white edge lines on all zones
	var edge_inset: float = 0.38
	_emit_marking_ribbon(st, st0, st1, -w0 * 0.5 + edge_inset, -w1 * 0.5 + edge_inset, 0.18, col_white)
	_emit_marking_ribbon(st, st0, st1, w0 * 0.5 - edge_inset, w1 * 0.5 - edge_inset, 0.18, col_white)

	if zone_id == "bumps" or zone_id == "mountain":
		# Authentic Vietnam QCVN double solid yellow centerline on 2-lane pass & test road
		_emit_marking_ribbon(st, st0, st1, -0.15, -0.15, 0.13, col_yellow)
		_emit_marking_ribbon(st, st0, st1, 0.15, 0.15, 0.13, col_yellow)

		# High-contrast hairpin edge warning dashes for night visibility
		if zone_id == "mountain" and absf(float(st0["bank_deg"])) > 1.0:
			var dash_phase: float = fposmod(s0, 4.0)
			if dash_phase < 2.0:
				_emit_marking_ribbon(st, st0, st1, -w0 * 0.5 + 0.14, -w1 * 0.5 + 0.14, 0.14, col_red)
				_emit_marking_ribbon(st, st0, st1, w0 * 0.5 - 0.14, w1 * 0.5 - 0.14, 0.14, col_red)

	elif zone_id == "highway":
		# 4-lane divided highway (s = 3200..4450)
		if s0 >= 3210.0 and s1 <= 4450.0 and w0 >= 14.5:
			# Inner yellow median shoulder lines
			_emit_marking_ribbon(st, st0, st1, -0.68, -0.68, 0.15, col_yellow)
			_emit_marking_ribbon(st, st0, st1, 0.68, 0.68, 0.15, col_yellow)
			# Dashed white lane dividers in both carriageways (4m dash / 6m gap)
			var mid_s: float = 0.5 * (s0 + s1)
			if fposmod(mid_s, 10.0) < 4.5:
				var lane_lat0: float = w0 * 0.26
				var lane_lat1: float = w1 * 0.26
				_emit_marking_ribbon(st, st0, st1, -lane_lat0, -lane_lat1, 0.16, col_white)
				_emit_marking_ribbon(st, st0, st1, lane_lat0, lane_lat1, 0.16, col_white)
		else:
			# Smooth transition back into wide yard apron
			if fposmod(0.5 * (s0 + s1), 8.0) < 3.5:
				_emit_marking_ribbon(st, st0, st1, 0.0, 0.0, 0.16, col_yellow)

	elif zone_id == "yard":
		# Center guide line exiting yard toward bumps zone
		if s0 >= 250.0:
			if fposmod(0.5 * (s0 + s1), 8.0) < 4.0:
				_emit_marking_ribbon(st, st0, st1, 0.0, 0.0, 0.16, col_yellow)


func _emit_yard_special_markings(st_subs: Array[SurfaceTool], prim_counts: PackedInt32Array) -> void:
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)
	var col_orange: Color = Color(0.90, 0.44, 0.12, 1.0)

	# 1. Three bus boarding bays aligned with 8m x 18m terminal canopy at s = 55m (pillars at X = +-3.65m)
	var sub_bay: int = _get_local_sub_at_s("yard", 55.0)
	_emit_road_rect_outline(st_subs[sub_bay], 45.0, 65.0, -2.3, 2.3, 0.20, col_white)
	_emit_road_rect_outline(st_subs[sub_bay], 45.0, 65.0, -9.8, -5.4, 0.20, col_white)
	_emit_road_rect_outline(st_subs[sub_bay], 45.0, 65.0, 5.4, 9.8, 0.20, col_white)
	_emit_road_filled_rect(st_subs[sub_bay], 68.0, 69.0, -10.0, 10.0, col_yellow)
	prim_counts[sub_bay] += 4

	# 2. Pedestrian zebra crosswalk at s = 26..30m and s = 78..82m
	for cross_s: float in [26.0, 78.0]:
		var sub_c: int = _get_local_sub_at_s("yard", cross_s + 1.6)
		var lat: float = -9.5
		while lat < 9.5:
			_emit_road_filled_rect(st_subs[sub_c], cross_s, cross_s + 3.2, lat, lat + 0.65, col_white)
			prim_counts[sub_c] += 1
			lat += 1.45

	# 3. Reverse Parking Bay ("Lui Chuong") matching the 4 left slalom cones (s = 110..128, lat = -10.5..-6.2)
	var sub_rev: int = _get_local_sub_at_s("yard", 119.0)
	_emit_road_rect_outline(st_subs[sub_rev], 108.0, 130.0, -10.5, -6.2, 0.24, col_yellow)
	_emit_road_filled_rect(st_subs[sub_rev], 108.0, 109.2, -10.5, -6.2, col_yellow)
	_emit_road_filled_rect(st_subs[sub_rev], 128.8, 130.0, -10.5, -6.2, col_yellow)
	prim_counts[sub_rev] += 3

	# 4. Slalom guide dashes connecting the 6 right slalom cones (s = 96..234, lat = +7.5)
	var sl_s: float = 96.0
	while sl_s < 232.0:
		var sl_end: float = minf(sl_s + 3.0, 234.0)
		var sub_sl: int = _get_local_sub_at_s("yard", 0.5 * (sl_s + sl_end))
		_emit_road_filled_rect(st_subs[sub_sl], sl_s, sl_end, 7.35, 7.65, col_orange)
		prim_counts[sub_sl] += 1
		sl_s += 6.5


func _emit_bumps_warning_bars(st_subs: Array[SurfaceTool], prim_counts: PackedInt32Array) -> void:
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	# Transverse optical rumble strips approaching each suspension test section
	for base_s: float in [602.0, 882.0, 1262.0]:
		for k: int in range(3):
			var rs: float = base_s + float(k) * 2.4
			var sub_b: int = _get_local_sub_at_s("bumps", rs + 0.22)
			var col: Color = col_yellow if k == 2 else col_white
			_emit_road_filled_rect(st_subs[sub_b], rs, rs + 0.45, -4.6, 4.6, col)
			prim_counts[sub_b] += 1


func _emit_highway_braking_markers(st_subs: Array[SurfaceTool], prim_counts: PackedInt32Array) -> void:
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	var col_red: Color = Color(0.88, 0.22, 0.16, 1.0)
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)

	# Highway braking countdown markers (100m at s=4150, 50m at s=4200, 0m stop line at s=4250)
	var sub_100: int = _get_local_sub_at_s("highway", 4150.0)
	for k: int in range(3):
		_emit_road_filled_rect(st_subs[sub_100], 4147.0 + float(k) * 1.8, 4147.6 + float(k) * 1.8, 1.1, 7.4, col_white)
	_emit_roadside_countdown_board(st_subs[sub_100], 4150.0, 9.2, 3, col_white, col_red)
	prim_counts[sub_100] += 4

	var sub_50: int = _get_local_sub_at_s("highway", 4200.0)
	for k: int in range(2):
		_emit_road_filled_rect(st_subs[sub_50], 4198.0 + float(k) * 2.0, 4198.7 + float(k) * 2.0, 1.1, 7.4, col_yellow)
	_emit_roadside_countdown_board(st_subs[sub_50], 4200.0, 9.2, 2, col_white, col_red)
	prim_counts[sub_50] += 3

	var sub_0: int = _get_local_sub_at_s("highway", 4250.0)
	_emit_road_filled_rect(st_subs[sub_0], 4249.0, 4251.0, 1.1, 7.4, col_white)
	var lat: float = 1.1
	var flip: bool = true
	while lat < 7.3:
		var seg_col: Color = col_red if flip else col_white
		_emit_road_filled_rect(st_subs[sub_0], 4251.0, 4252.2, lat, minf(lat + 0.9, 7.4), seg_col)
		lat += 0.9
		flip = not flip
	_emit_roadside_countdown_board(st_subs[sub_0], 4250.0, 9.2, 1, col_white, col_red)
	prim_counts[sub_0] += 3


func _emit_roadside_countdown_board(st: SurfaceTool, s_m: float, lateral_m: float, stripes: int, col_bg: Color, col_stripe: Color) -> void:
	var smp: Dictionary = get_spline_sample_at_s(s_m)
	var base: Vector3 = (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lateral_m + Vector3(0.0, -0.05, 0.0)
	var fwd: Vector3 = smp["forward"]
	var flat_fwd: Vector3 = Vector3(fwd.x, 0.0, fwd.z).normalized()
	var right: Vector3 = flat_fwd.cross(Vector3.UP).normalized()
	var up: Vector3 = Vector3.UP
	var face_n: Vector3 = -flat_fwd

	# Galvanized support post anchoring board cleanly into shoulder verge
	var p_bl: Vector3 = base - right * 0.05
	var p_br: Vector3 = base + right * 0.05
	var p_tr: Vector3 = base + right * 0.05 + up * 0.78
	var p_tl: Vector3 = base - right * 0.05 + up * 0.78
	var col_post: Color = Color(0.68, 0.70, 0.74, 1.0)
	_add_quad_oriented(st, p_bl, p_tl, p_tr, p_br, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_post, col_post, col_post, col_post, face_n)

	# Signboard face facing oncoming driver (-flat_fwd)
	var b_l: Vector3 = base - right * 0.28 + up * 0.75
	var b_r: Vector3 = base + right * 0.28 + up * 0.75
	var t_r: Vector3 = base + right * 0.28 + up * 2.25
	var t_l: Vector3 = base - right * 0.28 + up * 2.25
	_add_quad_oriented(st, b_l, t_l, t_r, b_r, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_bg, col_bg, col_bg, col_bg, face_n)

	# Red horizontal countdown bands
	for k: int in range(stripes):
		var y0: float = 1.88 - float(k) * 0.36
		var y1: float = y0 + 0.18
		var off: Vector3 = face_n * 0.02
		var sb_l: Vector3 = base - right * 0.26 + up * y0 + off
		var sb_r: Vector3 = base + right * 0.26 + up * y0 + off
		var st_r: Vector3 = base + right * 0.26 + up * y1 + off
		var st_l: Vector3 = base - right * 0.26 + up * y1 + off
		_add_quad_oriented(st, sb_l, st_l, st_r, sb_r, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_stripe, col_stripe, col_stripe, col_stripe, face_n)


func _emit_road_rect_outline(st: SurfaceTool, s0: float, s1: float, lat_l: float, lat_r: float, line_w: float, col: Color) -> void:
	_emit_road_filled_rect(st, s0, s1, lat_l, lat_l + line_w, col)
	_emit_road_filled_rect(st, s0, s1, lat_r - line_w, lat_r, col)
	_emit_road_filled_rect(st, s0, s0 + line_w, lat_l, lat_r, col)
	_emit_road_filled_rect(st, s1 - line_w, s1, lat_l, lat_r, col)


func _emit_road_filled_rect(st: SurfaceTool, s0: float, s1: float, lat_l: float, lat_r: float, col: Color) -> void:
	var smp0: Dictionary = get_spline_sample_at_s(s0)
	var smp1: Dictionary = get_spline_sample_at_s(s1)
	var p0: Vector3 = smp0["pos"]
	var r0: Vector3 = smp0["right"]
	var u0: Vector3 = smp0["up"]
	var w0: float = float(smp0["width_m"])
	var p1: Vector3 = smp1["pos"]
	var r1: Vector3 = smp1["right"]
	var u1: Vector3 = smp1["up"]
	var w1: float = float(smp1["width_m"])

	var lift: float = 0.018
	var v00: Vector3 = p0 + r0 * lat_l + u0 * (_eval_surface_perturbation(s0, lat_l, w0) + lift)
	var v01: Vector3 = p0 + r0 * lat_r + u0 * (_eval_surface_perturbation(s0, lat_r, w0) + lift)
	var v10: Vector3 = p1 + r1 * lat_l + u1 * (_eval_surface_perturbation(s1, lat_l, w1) + lift)
	var v11: Vector3 = p1 + r1 * lat_r + u1 * (_eval_surface_perturbation(s1, lat_r, w1) + lift)
	var up_avg: Vector3 = (u0 + u1).normalized()
	_add_quad_oriented(st, v00, v10, v11, v01, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, up_avg)


func _emit_marking_ribbon(st: SurfaceTool, st0: Dictionary, st1: Dictionary, lat0: float, lat1: float, half_total_w: float, col: Color) -> void:
	var hw: float = half_total_w * 0.5
	var s0: float = float(st0["s_query"])
	var s1: float = float(st1["s_query"])
	var p0: Vector3 = st0["pos"]
	var r0: Vector3 = st0["right"]
	var u0: Vector3 = st0["up"]
	var w0: float = float(st0["width_m"])
	var p1: Vector3 = st1["pos"]
	var r1: Vector3 = st1["right"]
	var u1: Vector3 = st1["up"]
	var w1: float = float(st1["width_m"])

	var lift: float = 0.018
	var pert0: float = _eval_surface_perturbation(s0, lat0, w0) + lift
	var pert1: float = _eval_surface_perturbation(s1, lat1, w1) + lift

	var v00: Vector3 = p0 + r0 * (lat0 - hw) + u0 * pert0
	var v01: Vector3 = p0 + r0 * (lat0 + hw) + u0 * pert0
	var v10: Vector3 = p1 + r1 * (lat1 - hw) + u1 * pert1
	var v11: Vector3 = p1 + r1 * (lat1 + hw) + u1 * pert1
	var up_avg: Vector3 = (u0 + u1).normalized()
	_add_quad_oriented(st, v00, v10, v11, v01, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, up_avg)


# ==============================================================================
# High-Visibility Yellow-Black Speed Bump Overlays (1 Draw Call)
# ==============================================================================

func _build_speed_bump_overlays() -> void:
	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var bumps_z_idx: int = maxi(0, ZONE_ORDER.find("bumps"))
	var st_subs: Array[SurfaceTool] = []
	var sub_counts: PackedInt32Array = PackedInt32Array()
	st_subs.resize(subs_per_zone)
	sub_counts.resize(subs_per_zone)
	for sub: int in range(subs_per_zone):
		var st_s: SurfaceTool = SurfaceTool.new()
		st_s.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_subs[sub] = st_s
		sub_counts[sub] = 0

	var col_yellow: Color = Color(0.98, 0.78, 0.06, 1.0)
	var col_black: Color = Color(0.08, 0.08, 0.09, 1.0)

	for feat: Dictionary in _surface_features:
		if str(feat.get("type", "")) != "speed_bump":
			continue
		var fs: float = float(feat.get("s_start", 620.0))
		var fe: float = float(feat.get("s_end", 820.0))
		var wl: float = maxf(float(feat.get("wavelength_m", 32.0)), 4.0)
		var bw: float = maxf(float(feat.get("bump_width_m", 1.8)), 0.5)

		var s_b: float = fs
		while s_b <= fe - 0.1:
			var sub: int = _get_local_sub_at_s("bumps", s_b + bw * 0.5)
			var st: SurfaceTool = st_subs[sub]
			var s_sub_steps: int = 6
			var lat_stripes: int = 12
			for si: int in range(s_sub_steps):
				var sa: float = s_b + bw * (float(si) / float(s_sub_steps))
				var sb: float = s_b + bw * (float(si + 1) / float(s_sub_steps))
				var smpa: Dictionary = get_spline_sample_at_s(sa)
				var smpb: Dictionary = get_spline_sample_at_s(sb)
				var wa: float = float(smpa["width_m"])
				var wb: float = float(smpb["width_m"])
				var up_avg: Vector3 = ((smpa["up"] as Vector3) + (smpb["up"] as Vector3)).normalized()

				for li: int in range(lat_stripes):
					var f0: float = lerpf(-0.46, 0.46, float(li) / float(lat_stripes))
					var f1: float = lerpf(-0.46, 0.46, float(li + 1) / float(lat_stripes))
					# Diagonal shift per s-band for crisp yellow-black chevron look
					var is_yel: bool = ((li + (si >> 1)) % 2) == 0
					var c: Color = col_yellow if is_yel else col_black

					var la0: float = f0 * wa
					var la1: float = f1 * wa
					var lb0: float = f0 * wb
					var lb1: float = f1 * wb

					var lift: float = 0.022
					var v00: Vector3 = (smpa["pos"] as Vector3) + (smpa["right"] as Vector3) * la0 + (smpa["up"] as Vector3) * (_eval_surface_perturbation(sa, la0, wa) + lift)
					var v01: Vector3 = (smpa["pos"] as Vector3) + (smpa["right"] as Vector3) * la1 + (smpa["up"] as Vector3) * (_eval_surface_perturbation(sa, la1, wa) + lift)
					var v10: Vector3 = (smpb["pos"] as Vector3) + (smpb["right"] as Vector3) * lb0 + (smpb["up"] as Vector3) * (_eval_surface_perturbation(sb, lb0, wb) + lift)
					var v11: Vector3 = (smpb["pos"] as Vector3) + (smpb["right"] as Vector3) * lb1 + (smpb["up"] as Vector3) * (_eval_surface_perturbation(sb, lb1, wb) + lift)
					_add_quad_oriented(st, v00, v10, v11, v01, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c, c, c, c, up_avg)
			sub_counts[sub] += 1
			s_b += wl

	for sub: int in range(subs_per_zone):
		if sub_counts[sub] <= 0:
			continue
		var st_s: SurfaceTool = st_subs[sub]
		st_s.index()
		st_s.generate_normals()
		var mesh: ArrayMesh = st_s.commit()
		if mesh.get_surface_count() <= 0:
			continue
		mesh.surface_set_material(0, _mat_speed_bump)
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.name = "SpeedBumpStripes_%d" % sub
		mi.mesh = mesh
		_configure_geometry_lod(mi, VIS_RANGE_FINE_DETAILS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
		mi.set_meta("bsvn_mat_key", "speed_bump")
		var parent_node: Node3D = _subchunk_roots[bumps_z_idx * subs_per_zone + sub]
		if parent_node == null:
			parent_node = _zone_visual_roots.get("bumps", _world_root) as Node3D
		parent_node.add_child(mi)
		_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1


# ==============================================================================
# Highway Concrete Jersey Median Barrier (1 Draw Call + LAYER_STATIC_PROPS)
# ==============================================================================

func _build_highway_jersey_median() -> void:
	if not _zones.has("highway"):
		return
	var s_start: float = 3220.0
	var s_end: float = 4420.0
	if s_end > _total_length_m - 40.0:
		s_end = _total_length_m - 40.0
	if s_end <= s_start + 10.0:
		return

	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var hwy_z_idx: int = maxi(0, ZONE_ORDER.find("highway"))
	var st_subs: Array[SurfaceTool] = []
	var sub_seg_counts: PackedInt32Array = PackedInt32Array()
	st_subs.resize(subs_per_zone)
	sub_seg_counts.resize(subs_per_zone)
	for sub: int in range(subs_per_zone):
		var st_m: SurfaceTool = SurfaceTool.new()
		st_m.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_subs[sub] = st_m
		sub_seg_counts[sub] = 0

	var col_faces: PackedVector3Array = PackedVector3Array()

	# Jersey barrier cross-section: (lateral_x, height_y) from left base to right base
	var prof_x: PackedFloat32Array = PackedFloat32Array([-0.35, -0.35, -0.15, -0.11, 0.11, 0.15, 0.35, 0.35])
	var prof_y: PackedFloat32Array = PackedFloat32Array([-0.04, 0.14, 0.32, 0.65, 0.65, 0.32, 0.14, -0.04])
	var pcount: int = prof_x.size()

	var step: float = 4.0
	var base_s_list: Array[float] = []
	var s: float = s_start
	while s < s_end:
		base_s_list.append(s)
		s += step
	base_s_list.append(s_end)
	var s_list: Array[float] = _insert_subchunk_boundaries_into_span(base_s_list, s_start, s_end)

	var col_concrete: Color = Color(0.92, 0.91, 0.88, 1.0)
	var col_splash: Color = Color(0.66, 0.63, 0.58, 1.0)
	var col_splash_mid: Color = col_concrete.lerp(col_splash, 0.55)
	var col_yellow: Color = Color(0.98, 0.78, 0.16, 1.0)
	var col_dark: Color = Color(0.22, 0.22, 0.24, 1.0)

	for i: int in range(s_list.size() - 1):
		var s0: float = s_list[i]
		var s1: float = s_list[i + 1]
		var smp0: Dictionary = get_spline_sample_at_s(s0)
		var smp1: Dictionary = get_spline_sample_at_s(s1)
		if float(smp0["width_m"]) < 14.5 or float(smp1["width_m"]) < 14.5:
			continue

		var sub: int = _get_local_sub_at_s("highway", 0.5 * (s0 + s1))
		var st: SurfaceTool = st_subs[sub]

		var h_scale0: float = minf(clampf((s0 - s_start) / 4.0, 0.12, 1.0), clampf((s_end - s0) / 4.0, 0.12, 1.0))
		var h_scale1: float = minf(clampf((s1 - s_start) / 4.0, 0.12, 1.0), clampf((s_end - s1) / 4.0, 0.12, 1.0))
		var band_yel: bool = (int(floor(s0 / 6.0)) % 2) == 0

		var p0: Vector3 = smp0["pos"]
		var r0: Vector3 = smp0["right"]
		var u0: Vector3 = smp0["up"]
		var p1: Vector3 = smp1["pos"]
		var r1: Vector3 = smp1["right"]
		var u1: Vector3 = smp1["up"]
		var r_avg: Vector3 = (r0 + r1).normalized()
		var u_avg: Vector3 = (u0 + u1).normalized()
		var u_s0: float = s0 * 0.25
		var u_s1: float = s1 * 0.25

		for k: int in range(pcount - 1):
			var v00: Vector3 = p0 + r0 * prof_x[k] + u0 * (prof_y[k] * h_scale0)
			var v01: Vector3 = p0 + r0 * prof_x[k + 1] + u0 * (prof_y[k + 1] * h_scale0)
			var v10: Vector3 = p1 + r1 * prof_x[k] + u1 * (prof_y[k] * h_scale1)
			var v11: Vector3 = p1 + r1 * prof_x[k + 1] + u1 * (prof_y[k + 1] * h_scale1)

			var exp_n: Vector3 = u_avg
			if k <= 2:
				exp_n = (-r_avg + u_avg * 0.25).normalized()
			elif k >= 4:
				exp_n = (r_avg + u_avg * 0.25).normalized()

			var vk0: float = float(k) / 7.0
			var vk1: float = float(k + 1) / 7.0
			var uv00: Vector2 = Vector2(u_s0, vk0)
			var uv10: Vector2 = Vector2(u_s1, vk0)
			var uv11: Vector2 = Vector2(u_s1, vk1)
			var uv01: Vector2 = Vector2(u_s0, vk1)

			var c_lo: Color = col_concrete
			var c_hi: Color = col_concrete
			if k == 0:
				c_lo = col_splash
				c_hi = col_splash_mid
			elif k == 1:
				c_lo = col_splash_mid
				c_hi = col_concrete
			elif k == 3:
				c_lo = col_yellow if band_yel else col_dark
				c_hi = c_lo
			elif k == 5:
				c_lo = col_concrete
				c_hi = col_splash_mid
			elif k == 6:
				c_lo = col_splash_mid
				c_hi = col_splash

			_add_quad_oriented(st, v00, v10, v11, v01, uv00, uv10, uv11, uv01, c_lo, c_lo, c_hi, c_hi, exp_n)

		sub_seg_counts[sub] += 1

		# Smooth 3-face box collision profile (left side, top, right side) so bus slides cleanly
		var cl0_b: Vector3 = p0 - r0 * 0.36
		var cl0_t: Vector3 = p0 - r0 * 0.36 + u0 * (0.70 * h_scale0)
		var cr0_t: Vector3 = p0 + r0 * 0.36 + u0 * (0.70 * h_scale0)
		var cr0_b: Vector3 = p0 + r0 * 0.36
		var cl1_b: Vector3 = p1 - r1 * 0.36
		var cl1_t: Vector3 = p1 - r1 * 0.36 + u1 * (0.70 * h_scale1)
		var cr1_t: Vector3 = p1 + r1 * 0.36 + u1 * (0.70 * h_scale1)
		var cr1_b: Vector3 = p1 + r1 * 0.36
		_append_collision_quad(col_faces, cl0_b, cl0_t, cl1_t, cl1_b, -r_avg)
		_append_collision_quad(col_faces, cl0_t, cr0_t, cr1_t, cl1_t, u_avg)
		_append_collision_quad(col_faces, cr0_b, cr1_b, cr1_t, cr0_t, r_avg)

	for sub: int in range(subs_per_zone):
		if sub_seg_counts[sub] <= 0:
			continue
		var st_m: SurfaceTool = st_subs[sub]
		st_m.index()
		st_m.generate_normals()
		st_m.generate_tangents()
		var mesh: ArrayMesh = st_m.commit()
		if mesh.get_surface_count() <= 0:
			continue
		mesh.surface_set_material(0, _mat_median)
		var mi: MeshInstance3D = MeshInstance3D.new()
		mi.name = "HighwayJerseyMedian_%d" % sub
		mi.mesh = mesh
		_configure_geometry_lod(mi, VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
		mi.set_meta("bsvn_mat_key", "median")
		var parent_vis: Node3D = _subchunk_roots[hwy_z_idx * subs_per_zone + sub]
		if parent_vis == null:
			parent_vis = _zone_visual_roots.get("highway", _world_root) as Node3D
		parent_vis.add_child(mi)
		_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1

	if col_faces.size() >= 3:
		var body: StaticBody3D = StaticBody3D.new()
		body.name = "HighwayJerseyMedianCollision"
		body.collision_layer = GameConstants.LAYER_STATIC_PROPS
		body.collision_mask = 0
		var shape: ConcavePolygonShape3D = ConcavePolygonShape3D.new()
		shape.set_faces(col_faces)
		var col_node: CollisionShape3D = CollisionShape3D.new()
		col_node.shape = shape
		body.add_child(col_node)
		_world_root.add_child(body)


# ==============================================================================
# 4-Zone Authentic Edge Geometry: 13cm Beveled Curbs, Terrazzo Sidewalk & Gutter
# (All Collision on LAYER_ROAD_TERRAIN — 100% Mountable, Zero Wheel Snag)
# ==============================================================================

func _eval_yard_curb_scale(s_m: float) -> float:
	if s_m >= 550.0:
		return 0.0
	return clampf((550.0 - s_m) / 8.0, 0.0, 1.0)


func _eval_yard_sidewalk_scale(s_m: float) -> float:
	if s_m >= 550.0:
		return 0.0
	var start_t: float = clampf(s_m / 6.0, 0.0, 1.0)
	var end_t: float = clampf((550.0 - s_m) / 8.0, 0.0, 1.0)
	return minf(start_t, end_t)


func _eval_highway_curb_scale(s_m: float) -> float:
	if s_m < 100.0:
		return 1.0
	if s_m < 3200.0:
		return 0.0
	return clampf((s_m - 3200.0) / 8.0, 0.0, 1.0)


func _eval_mountain_gutter_scale(s_q: float, side_sign: float, right: Vector3, kappa: float) -> float:
	var rock_w: float = _eval_rock_cliff_strength(s_q, side_sign, right, kappa)
	if rock_w <= 0.18:
		return 0.0
	return clampf((rock_w - 0.18) / 0.18, 0.0, 1.0)


func _get_station_edge_and_out_dir(st: Dictionary, side_sign: float) -> Array[Vector3]:
	var s_q: float = float(st["s_query"])
	var pos: Vector3 = st["pos"]
	var right: Vector3 = st["right"]
	var up: Vector3 = st["up"]
	var w: float = float(st["width_m"])
	var edge_lat: float = side_sign * w * 0.5
	var edge_pert: float = _eval_surface_perturbation(s_q, edge_lat, w)
	var edge_pos: Vector3 = pos + right * edge_lat + up * edge_pert

	var flat_right: Vector3 = Vector3(right.x, 0.0, right.z)
	if flat_right.length_squared() < 1e-6:
		flat_right = Vector3(1.0, 0.0, 0.0)
	else:
		flat_right = flat_right.normalized()
	return [edge_pos, flat_right * side_sign]


func _emit_profile_strip_quad(
	st: SurfaceTool,
	col_faces: PackedVector3Array,
	e0: Vector3, out0: Vector3,
	e1: Vector3, out1: Vector3,
	d_a: float, y_a0: float, y_a1: float,
	d_b: float, y_b0: float, y_b1: float,
	u0: float, u1: float, v_a: float, v_b: float,
	c_a: Color, c_b: Color
) -> void:
	var v00: Vector3 = e0 + out0 * d_a + Vector3(0.0, y_a0, 0.0)
	var v10: Vector3 = e1 + out1 * d_a + Vector3(0.0, y_a1, 0.0)
	var v11: Vector3 = e1 + out1 * d_b + Vector3(0.0, y_b1, 0.0)
	var v01: Vector3 = e0 + out0 * d_b + Vector3(0.0, y_b0, 0.0)

	var out_avg: Vector3 = (out0 + out1).normalized()
	var dd: float = d_b - d_a
	var dy: float = 0.5 * ((y_b0 - y_a0) + (y_b1 - y_a1))
	var exp_n: Vector3 = (-out_avg * dy + Vector3.UP * dd).normalized()
	if exp_n.length_squared() < 1e-6:
		exp_n = Vector3.UP

	_add_quad_cw_with_collision(
		st, col_faces,
		v00, v10, v11, v01,
		Vector2(u0, v_a), Vector2(u1, v_a), Vector2(u1, v_b), Vector2(u0, v_b),
		c_a, c_a, c_b, c_b,
		exp_n
	)


func _build_zone_curbs_and_sidewalks(stations: Array[Dictionary]) -> void:
	var n_st: int = stations.size()
	if n_st < 2:
		return

	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var st_yard_curbs: Array[SurfaceTool] = []
	var st_yard_sws: Array[SurfaceTool] = []
	var st_hwy_curbs: Array[SurfaceTool] = []
	var st_mtn_gutters: Array[SurfaceTool] = []
	var yard_curb_sub_tris: PackedInt32Array = PackedInt32Array()
	var yard_sw_sub_tris: PackedInt32Array = PackedInt32Array()
	var hwy_curb_sub_tris: PackedInt32Array = PackedInt32Array()
	var mtn_gutter_sub_tris: PackedInt32Array = PackedInt32Array()

	st_yard_curbs.resize(subs_per_zone)
	st_yard_sws.resize(subs_per_zone)
	st_hwy_curbs.resize(subs_per_zone)
	st_mtn_gutters.resize(subs_per_zone)
	yard_curb_sub_tris.resize(subs_per_zone)
	yard_sw_sub_tris.resize(subs_per_zone)
	hwy_curb_sub_tris.resize(subs_per_zone)
	mtn_gutter_sub_tris.resize(subs_per_zone)

	for sub: int in range(subs_per_zone):
		var syc: SurfaceTool = SurfaceTool.new()
		syc.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_yard_curbs[sub] = syc
		yard_curb_sub_tris[sub] = 0

		var sysw: SurfaceTool = SurfaceTool.new()
		sysw.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_yard_sws[sub] = sysw
		yard_sw_sub_tris[sub] = 0

		var shc: SurfaceTool = SurfaceTool.new()
		shc.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_hwy_curbs[sub] = shc
		hwy_curb_sub_tris[sub] = 0

		var smg: SurfaceTool = SurfaceTool.new()
		smg.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_mtn_gutters[sub] = smg
		mtn_gutter_sub_tris[sub] = 0

	var col_faces: PackedVector3Array = PackedVector3Array()
	var total_edge_tris: int = 0

	var c_white: Color = Color(1.0, 1.0, 1.0, 1.0)
	var c_sw_edge: Color = Color(0.96, 0.95, 0.93, 1.0)
	var c_sw_back: Color = Color(0.84, 0.82, 0.78, 1.0)
	var c_gut_edge: Color = Color(0.88, 0.86, 0.82, 1.0)
	var c_gut_trough: Color = Color(0.66, 0.63, 0.57, 1.0)
	var c_gut_crest: Color = Color(0.86, 0.83, 0.77, 1.0)
	var c_gut_back: Color = Color(0.72, 0.65, 0.58, 1.0)

	for i: int in range(n_st - 1):
		var st0: Dictionary = stations[i]
		var st1: Dictionary = stations[i + 1]
		var seg_zone: String = str(st0["zone"])
		if seg_zone == "bumps":
			continue

		var s0: float = float(st0["s_m"])
		var s1: float = float(st1["s_m"])
		var sub: int = _get_local_sub_at_s(seg_zone, 0.5 * (s0 + s1))

		for side_sign: float in [-1.0, 1.0]:
			var eo0: Array[Vector3] = _get_station_edge_and_out_dir(st0, side_sign)
			var eo1: Array[Vector3] = _get_station_edge_and_out_dir(st1, side_sign)
			var e0: Vector3 = eo0[0]
			var out0: Vector3 = eo0[1]
			var e1: Vector3 = eo1[0]
			var out1: Vector3 = eo1[1]

			if seg_zone == "yard":
				var cs0: float = _eval_yard_curb_scale(s0)
				var cs1: float = _eval_yard_curb_scale(s1)
				var sw0: float = _eval_yard_sidewalk_scale(s0)
				var sw1: float = _eval_yard_sidewalk_scale(s1)

				var cu0: float = s0 * 0.5
				var cu1: float = s1 * 0.5
				var yc_top0: float = 0.13 * cs0
				var yc_top1: float = 0.13 * cs1
				_emit_profile_strip_quad(st_yard_curbs[sub], col_faces, e0, out0, e1, out1, 0.0, 0.0, 0.0, 0.13, yc_top0, yc_top1, cu0, cu1, 0.98, 0.32, c_white, c_white)
				_emit_profile_strip_quad(st_yard_curbs[sub], col_faces, e0, out0, e1, out1, 0.13, yc_top0, yc_top1, 0.28, yc_top0, yc_top1, cu0, cu1, 0.32, 0.04, c_white, c_white)
				yard_curb_sub_tris[sub] += 4
				total_edge_tris += 4

				var su0: float = s0 / 1.6
				var su1: float = s1 / 1.6
				var ysw_out0: float = lerpf(-0.06, 0.10, sw0)
				var ysw_out1: float = lerpf(-0.06, 0.10, sw1)
				_emit_profile_strip_quad(st_yard_sws[sub], col_faces, e0, out0, e1, out1, 0.28, yc_top0, yc_top1, 2.68, ysw_out0, ysw_out1, su0, su1, 0.0, 1.50, c_sw_edge, c_sw_edge)
				_emit_profile_strip_quad(st_yard_sws[sub], col_faces, e0, out0, e1, out1, 2.68, ysw_out0, ysw_out1, 2.95, -0.08, -0.08, su0, su1, 1.50, 1.67, c_sw_edge, c_sw_back)
				yard_sw_sub_tris[sub] += 4
				total_edge_tris += 4

			elif seg_zone == "highway":
				var hs0: float = _eval_highway_curb_scale(s0)
				var hs1: float = _eval_highway_curb_scale(s1)
				var hu0: float = s0 * 0.5
				var hu1: float = s1 * 0.5
				var yh_top0: float = 0.13 * hs0
				var yh_top1: float = 0.13 * hs1
				_emit_profile_strip_quad(st_hwy_curbs[sub], col_faces, e0, out0, e1, out1, 0.0, 0.0, 0.0, 0.13, yh_top0, yh_top1, hu0, hu1, 0.98, 0.32, c_white, c_white)
				_emit_profile_strip_quad(st_hwy_curbs[sub], col_faces, e0, out0, e1, out1, 0.13, yh_top0, yh_top1, 0.28, yh_top0, yh_top1, hu0, hu1, 0.32, 0.04, c_white, c_white)
				_emit_profile_strip_quad(st_hwy_curbs[sub], col_faces, e0, out0, e1, out1, 0.28, yh_top0, yh_top1, 0.52, -0.06, -0.06, hu0, hu1, 0.04, 0.80, c_white, c_sw_back)
				hwy_curb_sub_tris[sub] += 6
				total_edge_tris += 6

			elif seg_zone == "mountain":
				var gs0: float = _eval_mountain_gutter_scale(float(st0["s_query"]), side_sign, st0["right"], float(st0["kappa"]))
				var gs1: float = _eval_mountain_gutter_scale(float(st1["s_query"]), side_sign, st1["right"], float(st1["kappa"]))
				if gs0 <= 0.001 and gs1 <= 0.001:
					continue
				var gu0: float = s0 * 0.25
				var gu1: float = s1 * 0.25
				var yg_dip0: float = -0.07 * gs0
				var yg_dip1: float = -0.07 * gs1
				var yg_top0: float = 0.10 * gs0
				var yg_top1: float = 0.10 * gs1
				_emit_profile_strip_quad(st_mtn_gutters[sub], col_faces, e0, out0, e1, out1, 0.0, 0.0, 0.0, 0.45, yg_dip0, yg_dip1, gu0, gu1, 0.0, 0.38, c_gut_edge, c_gut_trough)
				_emit_profile_strip_quad(st_mtn_gutters[sub], col_faces, e0, out0, e1, out1, 0.45, yg_dip0, yg_dip1, 0.95, yg_top0, yg_top1, gu0, gu1, 0.38, 0.78, c_gut_trough, c_gut_crest)
				_emit_profile_strip_quad(st_mtn_gutters[sub], col_faces, e0, out0, e1, out1, 0.95, yg_top0, yg_top1, 1.20, -0.11, -0.11, gu0, gu1, 0.78, 1.00, c_gut_crest, c_gut_back)
				mtn_gutter_sub_tris[sub] += 6
				total_edge_tris += 6

	for sub: int in range(subs_per_zone):
		if yard_curb_sub_tris[sub] > 0:
			_commit_edge_surface(st_yard_curbs[sub], _mat_curb, "curb", "Curb_yard_%d" % sub, "yard", sub)
		if yard_sw_sub_tris[sub] > 0:
			_commit_edge_surface(st_yard_sws[sub], _mat_sidewalk, "sidewalk", "Sidewalk_yard_%d" % sub, "yard", sub)
		if hwy_curb_sub_tris[sub] > 0:
			_commit_edge_surface(st_hwy_curbs[sub], _mat_curb, "curb", "Curb_highway_%d" % sub, "highway", sub)
		if mtn_gutter_sub_tris[sub] > 0:
			_commit_edge_surface(st_mtn_gutters[sub], _mat_gutter, "gutter", "MountainDrainageGutter_%d" % sub, "mountain", sub)

	if col_faces.size() >= 3:
		var cs_body: StaticBody3D = StaticBody3D.new()
		cs_body.name = "CurbSidewalkCollision"
		cs_body.collision_layer = GameConstants.LAYER_ROAD_TERRAIN
		cs_body.collision_mask = 0
		var cs_shape: ConcavePolygonShape3D = ConcavePolygonShape3D.new()
		cs_shape.set_faces(col_faces)
		var cs_col: CollisionShape3D = CollisionShape3D.new()
		cs_col.shape = cs_shape
		cs_body.add_child(cs_col)
		_world_root.add_child(cs_body)

	_build_stats["curb_sidewalk_triangles"] = total_edge_tris


func _commit_edge_surface(st: SurfaceTool, mat: Material, mat_key: String, node_name: String, zone_id: String, sub: int) -> void:
	st.index()
	st.generate_normals()
	st.generate_tangents()
	var mesh: ArrayMesh = st.commit()
	if mesh.get_surface_count() <= 0:
		return
	mesh.surface_set_material(0, mat)
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = mesh
	_configure_geometry_lod(mi, VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
	mi.set_meta("bsvn_mat_key", mat_key)
	var z_idx: int = maxi(0, ZONE_ORDER.find(zone_id))
	var chunk_idx: int = z_idx * GameConstants.ROUTE_SUBCHUNKS_PER_ZONE + sub
	var parent_vis: Node3D = _subchunk_roots[chunk_idx] if chunk_idx < _subchunk_roots.size() else null
	if parent_vis == null:
		parent_vis = _zone_visual_roots.get(zone_id, _world_root) as Node3D
	parent_vis.add_child(mi)
	_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1


# ==============================================================================
# Surrounding 3-Layer Splat Tropical Terrain Skirts, Rock Cliffs & Valley Horizon
# ==============================================================================

func _build_terrain_skirts_and_valley(stations: Array[Dictionary]) -> void:
	# Decimate high-density bumps stations slightly for outer terrain while keeping exact zone & sub-chunk borders
	var t_stations: Array[Dictionary] = []
	var last_s: float = -999.0
	var last_zone: String = ""
	var last_chunk: int = -1
	var n_all: int = stations.size()
	for i: int in range(n_all):
		var st: Dictionary = stations[i]
		var s: float = float(st["s_m"])
		var zid: String = str(st["zone"])
		var c_idx: int = get_subchunk_index_at_s(float(st["s_query"]), zid)
		var must_keep: bool = (i == 0) or (i == n_all - 1) or (zid != last_zone) or (c_idx != last_chunk) or (s - last_s >= 2.1)
		if must_keep:
			t_stations.append(st)
			last_s = s
			last_zone = zid
			last_chunk = c_idx

	var n_t: int = t_stations.size()
	if n_t < 2:
		return

	var subs_per_zone: int = GameConstants.ROUTE_SUBCHUNKS_PER_ZONE
	var rings: int = TERRAIN_RING_DISTS.size()
	var total_terrain_tris: int = 0

	# Precompute exact ring positions & 3-layer splat colors for every station and side so adjacent
	# rings, sub-chunks, and zone borders share bit-identical vertices & weights (0.000mm seam).
	var side_pts: Array = [[], []]
	var side_cols: Array = [[], []]
	for si: int in range(2):
		var side_sign: float = -1.0 if si == 0 else 1.0
		var pts_arr: Array = []
		var cols_arr: Array = []
		pts_arr.resize(n_t)
		cols_arr.resize(n_t)
		for i: int in range(n_t):
			var st: Dictionary = t_stations[i]
			var s_q: float = float(st["s_query"])
			var zid: String = str(st["zone"])
			var rock_w: float = _eval_rock_cliff_strength(s_q, side_sign, st["right"], float(st["kappa"]))
			var row_p: PackedVector3Array = PackedVector3Array()
			var row_c: PackedColorArray = PackedColorArray()
			row_p.resize(rings)
			row_c.resize(rings)
			for r_idx: int in range(rings):
				row_p[r_idx] = _eval_terrain_point_from_station(st, side_sign, float(TERRAIN_RING_DISTS[r_idx]))
			var edge_y: float = (st["pos"] as Vector3).y
			var is_cut_slope: bool = (rock_w > 0.12) and (row_p[3].y > edge_y + 1.0)
			for r_idx: int in range(rings):
				row_c[r_idx] = _eval_terrain_splat_color(row_p[r_idx], r_idx, zid, rock_w if is_cut_slope else 0.0)
			pts_arr[i] = row_p
			cols_arr[i] = row_c
		side_pts[si] = pts_arr
		side_cols[si] = cols_arr

	# Shoulder physics collision (d = 0..8.5m) on LAYER_ROAD_TERRAIN so leaving asphalt stays solid
	var shoulder_col_faces: PackedVector3Array = PackedVector3Array()

	for z_idx: int in range(ZONE_ORDER.size()):
		var z_key: String = str(ZONE_ORDER[z_idx])
		var st_subs: Array[SurfaceTool] = []
		var sub_tris: PackedInt32Array = PackedInt32Array()
		st_subs.resize(subs_per_zone)
		sub_tris.resize(subs_per_zone)
		for sub: int in range(subs_per_zone):
			var st_t: SurfaceTool = SurfaceTool.new()
			st_t.begin(Mesh.PRIMITIVE_TRIANGLES)
			st_subs[sub] = st_t
			sub_tris[sub] = 0

		for i: int in range(n_t - 1):
			var st0: Dictionary = t_stations[i]
			var st1: Dictionary = t_stations[i + 1]
			if str(st0["zone"]) != z_key:
				continue

			var s_mid: float = 0.5 * (float(st0["s_m"]) + float(st1["s_m"]))
			var sub: int = _get_local_sub_at_s(z_key, s_mid)
			var chunk_idx: int = z_idx * subs_per_zone + sub
			var st_terrain: SurfaceTool = st_subs[sub]

			for si: int in range(2):
				var side_sign: float = -1.0 if si == 0 else 1.0
				var rp0: PackedVector3Array = side_pts[si][i]
				var rp1: PackedVector3Array = side_pts[si][i + 1]
				var rc0: PackedColorArray = side_cols[si][i]
				var rc1: PackedColorArray = side_cols[si][i + 1]

				for r_idx: int in range(rings - 1):
					var p00: Vector3 = rp0[r_idx]
					var p01: Vector3 = rp0[r_idx + 1]
					var p10: Vector3 = rp1[r_idx]
					var p11: Vector3 = rp1[r_idx + 1]

					# Skip collapsed outer rings inside tight hairpins to prevent degenerate zero-area normals
					if p00.distance_squared_to(p01) < 1e-4 and p10.distance_squared_to(p11) < 1e-4:
						continue

					_expand_subchunk_aabb(chunk_idx, p00)
					_expand_subchunk_aabb(chunk_idx, p01)
					_expand_subchunk_aabb(chunk_idx, p10)
					_expand_subchunk_aabb(chunk_idx, p11)

					var u00: Vector2 = Vector2(p00.x * 0.09, p00.z * 0.09)
					var u10: Vector2 = Vector2(p10.x * 0.09, p10.z * 0.09)
					var u11: Vector2 = Vector2(p11.x * 0.09, p11.z * 0.09)
					var u01: Vector2 = Vector2(p01.x * 0.09, p01.z * 0.09)
					var c00: Color = rc0[r_idx]
					var c01: Color = rc0[r_idx + 1]
					var c10: Color = rc1[r_idx]
					var c11: Color = rc1[r_idx + 1]

					if side_sign > 0.0:
						_add_quad_oriented(st_terrain, p00, p10, p11, p01, u00, u10, u11, u01, c00, c10, c11, c01, Vector3.UP)
					else:
						_add_quad_oriented(st_terrain, p01, p11, p10, p00, u01, u11, u10, u00, c01, c11, c10, c00, Vector3.UP)
					sub_tris[sub] += 2

					# Solid shoulder collision for inner 2 rings (skip yard ring 0 where CurbSidewalkCollision covers 0..2.95m)
					if r_idx == 1 or (r_idx == 0 and z_key != "yard"):
						_append_collision_quad(shoulder_col_faces, p00, p10, p11, p01, Vector3.UP)

		var skirt_shadow: GeometryInstance3D.ShadowCastingSetting = (
			GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			if z_key == "mountain"
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		)
		for sub: int in range(subs_per_zone):
			if sub_tris[sub] <= 0:
				continue
			var st_t: SurfaceTool = st_subs[sub]
			st_t.index()
			st_t.generate_normals()
			st_t.generate_tangents()
			var t_mesh: ArrayMesh = st_t.commit()
			if t_mesh.get_surface_count() <= 0:
				continue
			t_mesh.surface_set_material(0, _mat_terrain)
			var t_mi: MeshInstance3D = MeshInstance3D.new()
			t_mi.name = "TerrainSkirt_%s_%d" % [z_key, sub]
			t_mi.mesh = t_mesh
			_configure_geometry_lod(t_mi, VIS_RANGE_ROAD_TERRAIN_M, skirt_shadow)
			t_mi.set_meta("bsvn_mat_key", "terrain")
			var parent_vis: Node3D = _subchunk_roots[z_idx * subs_per_zone + sub]
			if parent_vis == null:
				parent_vis = _zone_visual_roots.get(z_key, _world_root) as Node3D
			parent_vis.add_child(t_mi)
			_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1
			total_terrain_tris += sub_tris[sub]

	# Finalize tight road + terrain skirt subchunk AABBs grown by 18.0m (NOT 70.0m)
	for ci: int in range(_subchunk_aabbs.size()):
		if ci < _subchunk_has_aabb.size() and _subchunk_has_aabb[ci]:
			_subchunk_aabbs[ci] = _subchunk_aabbs[ci].grow(SUBCHUNK_AABB_GROW_M)

	# Add solid shoulder collision body
	if shoulder_col_faces.size() >= 3:
		var sh_body: StaticBody3D = StaticBody3D.new()
		sh_body.name = "ShoulderTerrainCollision"
		sh_body.collision_layer = GameConstants.LAYER_ROAD_TERRAIN
		sh_body.collision_mask = 0
		var sh_shape: ConcavePolygonShape3D = ConcavePolygonShape3D.new()
		sh_shape.set_faces(shoulder_col_faces)
		var sh_col: CollisionShape3D = CollisionShape3D.new()
		sh_col.shape = sh_shape
		sh_body.add_child(sh_col)
		_world_root.add_child(sh_body)

	# Continuous tropical valley base ground + distant highland rim so zero sky/void gaps ever show
	total_terrain_tris += _build_valley_floor_and_horizon()
	_build_stats["terrain_triangles"] = total_terrain_tris


func _eval_rock_cliff_strength(s_m: float, side_sign: float, right: Vector3, kappa: float) -> float:
	# Mountain pass corridor (s = 1660..3160m): exposes natural Vietnam highland laterite-granite cut slopes
	# along straight/outer uphill cut banks only, strictly fading to 0.0 inside tight curves/hairpins.
	if s_m < 1660.0 or s_m > 3160.0:
		return 0.0
	var mtn_fade: float = minf(clampf((s_m - 1660.0) / 45.0, 0.0, 1.0), clampf((3160.0 - s_m) / 45.0, 0.0, 1.0))
	var inside_curve_fade: float = clampf(1.0 - (side_sign * kappa - 0.002) / 0.008, 0.0, 1.0)
	if inside_curve_fade <= 0.001:
		return 0.0

	# 1. Mountain climb (s = 1660..2310m): left side rises into inner highland cut cliff
	var climb_w: float = 0.0
	if side_sign < 0.0 and s_m <= 2310.0:
		climb_w = clampf((2310.0 - s_m) / 45.0, 0.0, 1.0)

	# 2. Mountain descent uphill cut banks (s = 2270..3160m):
	#    Terrain rises toward -Z (north); straight/outer verges facing -Z expose natural rock cut strata.
	var desc_w: float = 0.0
	if s_m >= 2270.0:
		var desc_env: float = clampf((s_m - 2270.0) / 45.0, 0.0, 1.0)
		var flat_r: Vector2 = Vector2(right.x, right.z)
		if flat_r.length_squared() > 1e-6:
			flat_r = flat_r.normalized()
		var out_z: float = flat_r.y * side_sign
		var uphill_w: float = clampf((-out_z - 0.05) / 0.45, 0.0, 1.0)
		desc_w = desc_env * uphill_w

	return mtn_fade * inside_curve_fade * maxf(climb_w, desc_w)


func _eval_terrain_splat_color(world_p: Vector3, r_idx: int, zone_id: String, cliff_w: float) -> Color:
	# 3-layer splat weights for shaders/vn_terrain_splat.gdshader:
	#   R = red laterite dirt & crushed gravel verge
	#   G = desaturated tropical olive grass
	#   B = Central Highlands granite/laterite rock cliff
	#   A = subtle macro shade [0.75..1.10]
	var shade: float = clampf(
		0.95 + 0.08 * sin(world_p.x * 0.019 + world_p.z * 0.023) + 0.04 * cos((world_p.x - world_p.z) * 0.011),
		0.78,
		1.08
	)
	var patch_r: float = clampf(0.10 + 0.10 * sin(world_p.x * 0.031 - world_p.z * 0.027), 0.04, 0.22)

	var base_r: float = patch_r
	var base_g: float = 1.0 - patch_r
	var base_b: float = 0.0

	if r_idx == 0:
		if zone_id == "bumps":
			base_r = 0.92
			base_g = 0.08
		else:
			base_r = 0.86
			base_g = 0.14
		shade *= 0.94
	elif r_idx == 1:
		if zone_id == "bumps":
			base_r = 0.78
			base_g = 0.22
		else:
			base_r = 0.66
			base_g = 0.34
		shade *= 0.96
	elif r_idx == 2:
		base_r = 0.14 + patch_r * 0.45
		base_g = 1.0 - base_r
	else:
		base_r = 0.08
		base_g = 0.92
		if zone_id == "mountain" and world_p.y > 14.0 and r_idx >= 3:
			base_b = 0.08
			base_g = 0.84

	if cliff_w > 0.01:
		var cw: float = clampf(cliff_w, 0.0, 1.0)
		var rock_r: float = base_r
		var rock_g: float = base_g
		var rock_b: float = base_b
		if r_idx == 0:
			rock_r = 0.88
			rock_g = 0.08
			rock_b = 0.04
		elif r_idx == 1:
			# Talus red-laterite foot blending cleanly into granite cliff base
			rock_r = 0.34
			rock_g = 0.08
			rock_b = 0.58
			shade *= 0.92
		elif r_idx == 2:
			# Bold fractured granite/laterite rock cliff lower face
			rock_r = 0.18
			rock_g = 0.08
			rock_b = 0.74
		elif r_idx == 3:
			# Dramatic upper cliff wall
			rock_r = 0.14
			rock_g = 0.12
			rock_b = 0.74
			shade *= 1.02
		elif r_idx == 4:
			# Grass organically caps the top cliff crest
			rock_r = 0.08
			rock_g = 0.28
			rock_b = 0.64
		else:
			# Outer highland ridge blending smoothly back to olive valley
			rock_r = 0.06
			rock_g = 0.76
			rock_b = 0.18
		base_r = lerpf(base_r, rock_r, cw)
		base_g = lerpf(base_g, rock_g, cw)
		base_b = lerpf(base_b, rock_b, cw)

	return Color(base_r, base_g, base_b, clampf(shade, 0.75, 1.10))


func _eval_terrain_point_from_station(st: Dictionary, side_sign: float, raw_out_dist: float) -> Vector3:
	var s_q: float = float(st["s_query"])
	var s_m: float = float(st.get("s_m", s_q))
	var zid: String = str(st.get("zone", ""))
	var pos: Vector3 = st["pos"]
	var right: Vector3 = st["right"]
	var up: Vector3 = st["up"]
	var w: float = float(st["width_m"])
	var kappa: float = float(st["kappa"])

	var edge_lat: float = side_sign * w * 0.5
	var edge_pert: float = _eval_surface_perturbation(s_q, edge_lat, w)
	var edge_pos: Vector3 = pos + right * edge_lat + up * edge_pert
	if raw_out_dist <= 0.001:
		# Tuck inner terrain skirt edge cleanly below curbs, sidewalk, and mountain drainage gutter (ZERO Z-fighting!)
		if zid == "yard":
			var cs: float = _eval_yard_curb_scale(s_m)
			return edge_pos - Vector3(0.0, 0.06 * cs, 0.0)
		elif zid == "highway":
			var hs: float = _eval_highway_curb_scale(s_m)
			return edge_pos - Vector3(0.0, 0.06 * hs, 0.0)
		elif zid == "mountain":
			var gs: float = _eval_mountain_gutter_scale(s_q, side_sign, right, kappa)
			if gs > 0.001:
				return edge_pos - Vector3(0.0, 0.12 * gs, 0.0)
		return edge_pos

	# Prevent inside-hairpin ribbon bow-tie self-intersection by clamping reach smoothly inside tight turns
	var eff_dist: float = raw_out_dist
	if side_sign * kappa > 0.004:
		var inner_radius: float = 1.0 / absf(kappa)
		var max_inner_reach: float = maxf(2.4, inner_radius * 0.92 - w * 0.5)
		eff_dist = minf(raw_out_dist, max_inner_reach)

	var flat_right: Vector3 = Vector3(right.x, 0.0, right.z)
	if flat_right.length_squared() < 1e-6:
		flat_right = Vector3(1.0, 0.0, 0.0)
	else:
		flat_right = flat_right.normalized()

	var p_xz: Vector3 = edge_pos + flat_right * (side_sign * eff_dist)
	var target_y: float = edge_pos.y

	if raw_out_dist <= 2.3:
		# Stable flat-ish road verge where guardrails, lamps, and signs sit firmly (tucked cleanly beneath yard sidewalk)
		target_y = edge_pos.y - (0.06 if zid == "yard" else 0.05)
	else:
		# Always derive slope height from clamped eff_dist so clamped inner hairpin rings converge cleanly
		# to a single smooth downhill bowl point with zero vertical curtains or hollow arches.
		var eff_extra_d: float = maxf(0.0, eff_dist - 2.2)
		var organic: float = sin(p_xz.x * 0.017) * cos(p_xz.z * 0.019) * 1.4 + sin((p_xz.x + p_xz.z) * 0.009) * 1.1
		var rock_w: float = _eval_rock_cliff_strength(s_q, side_sign, right, kappa)

		if rock_w > 0.02:
			# Carved Vietnamese highland laterite-granite rock cut bank along straight/outer uphill slopes
			var cliff_rise: float = 0.0
			if raw_out_dist <= 40.5:
				cliff_rise = minf(eff_extra_d * 0.76, 20.5) * rock_w + organic * 0.65 * rock_w
			else:
				cliff_rise = minf(eff_extra_d * 0.56, 17.0) * rock_w + organic * 1.2 * rock_w
			var rock_y: float = edge_pos.y + cliff_rise

			# Blend seamlessly with valley slope where rock_w transitions in [0.02 .. 1.0]
			var base_y: float = edge_pos.y - 0.10
			if edge_pos.y > 4.5:
				var drop_t: float = clampf(eff_extra_d / 52.0, 0.0, 1.0)
				var smooth_t: float = drop_t * drop_t * (3.0 - 2.0 * drop_t)
				base_y = lerpf(edge_pos.y - 0.15, VALLEY_FLOOR_Y + maxf(0.0, organic), smooth_t)
			else:
				var blend_t: float = clampf(eff_extra_d / 28.0, 0.0, 1.0)
				base_y = lerpf(edge_pos.y - 0.08, VALLEY_FLOOR_Y + organic * 0.5, blend_t)
			target_y = lerpf(base_y, rock_y, rock_w)
		elif edge_pos.y > 4.5:
			# Mountain pass embankment & inside-hairpin bowl sloping smoothly downward toward valley/lower arm
			var drop_t: float = clampf(eff_extra_d / 52.0, 0.0, 1.0)
			var smooth_t: float = drop_t * drop_t * (3.0 - 2.0 * drop_t)
			target_y = lerpf(edge_pos.y - 0.15, VALLEY_FLOOR_Y + maxf(0.0, organic), smooth_t)
		else:
			# Lowland / yard / bumps / highway gentle tropical verge blending into valley floor
			var blend_t: float = clampf(eff_extra_d / 28.0, 0.0, 1.0)
			var hill_mod: float = organic * clampf((eff_dist - 12.0) / 40.0, 0.0, 1.0)
			target_y = lerpf(edge_pos.y - 0.08, VALLEY_FLOOR_Y + hill_mod, blend_t)

	# Guarantee ZERO terrain clipping through any neighboring non-adjacent road arm (e.g. hairpin switchbacks)
	if raw_out_dist > 2.3:
		target_y = _clamp_terrain_y_against_other_roads(p_xz.x, target_y, p_xz.z, s_q)

	return Vector3(p_xz.x, target_y, p_xz.z)


func _eval_terrain_point_at_s(s_m: float, lateral_m: float) -> Vector3:
	var smp: Dictionary = get_spline_sample_at_s(s_m)
	var w: float = float(smp["width_m"])
	var half_w: float = w * 0.5
	if absf(lateral_m) <= half_w:
		var pert: float = _eval_surface_perturbation(s_m, lateral_m, w)
		return (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lateral_m + (smp["up"] as Vector3) * pert

	var s_prev: float = s_m - 4.0
	var s_next: float = s_m + 4.0
	var f_prev: Vector3 = get_spline_sample_at_s(s_prev)["forward"]
	var f_next: Vector3 = get_spline_sample_at_s(s_next)["forward"]
	var fp: Vector2 = Vector2(f_prev.x, f_prev.z).normalized()
	var fn: Vector2 = Vector2(f_next.x, f_next.z).normalized()
	var kappa: float = atan2(fp.x * fn.y - fp.y * fn.x, clampf(fp.dot(fn), -1.0, 1.0)) / 8.0

	var s_q: float = fposmod(s_m, _total_length_m) if _is_closed_loop else clampf(s_m, 0.0, _total_length_m)
	var zone_id: String = str(smp["zone"])
	var side_sign: float = 1.0 if lateral_m >= 0.0 else -1.0
	var out_dist: float = absf(lateral_m) - half_w

	# Props mounted on the yard Terrazzo sidewalk (e.g. street_lamp at lat = +-13.8m) sit FLUSH on top of the sidewalk
	if zone_id == "yard" and out_dist >= 0.28 and out_dist <= 2.75:
		var right_v: Vector3 = smp["right"]
		var up_v: Vector3 = smp["up"]
		var edge_lat: float = side_sign * half_w
		var edge_pos: Vector3 = (smp["pos"] as Vector3) + right_v * edge_lat + up_v * _eval_surface_perturbation(s_q, edge_lat, w)
		var flat_r: Vector3 = Vector3(right_v.x, 0.0, right_v.z)
		if flat_r.length_squared() < 1e-6:
			flat_r = Vector3(1.0, 0.0, 0.0)
		else:
			flat_r = flat_r.normalized()
		var cs: float = _eval_yard_curb_scale(s_q)
		var sw: float = _eval_yard_sidewalk_scale(s_q)
		var y_in: float = 0.13 * cs
		var y_out: float = lerpf(-0.06, 0.10, sw)
		var sw_t: float = clampf((out_dist - 0.28) / 2.40, 0.0, 1.0)
		var p_sw: Vector3 = edge_pos + flat_r * (side_sign * out_dist)
		return Vector3(p_sw.x, edge_pos.y + lerpf(y_in, y_out, sw_t), p_sw.z)

	var pseudo_st: Dictionary = {
		"s_m": s_q,
		"s_query": s_q,
		"zone": zone_id,
		"pos": smp["pos"],
		"right": smp["right"],
		"up": smp["up"],
		"width_m": w,
		"kappa": kappa,
	}
	var rings: int = TERRAIN_RING_DISTS.size()
	if out_dist >= float(TERRAIN_RING_DISTS[rings - 1]):
		return _eval_terrain_point_from_station(pseudo_st, side_sign, out_dist)
	# Interpolate between the exact bracketing terrain skirt rings so props sit flush on rendered triangles
	for r_i: int in range(rings - 1):
		var d0: float = float(TERRAIN_RING_DISTS[r_i])
		var d1: float = float(TERRAIN_RING_DISTS[r_i + 1])
		if out_dist >= d0 and out_dist <= d1:
			var t: float = clampf((out_dist - d0) / maxf(d1 - d0, 1e-5), 0.0, 1.0)
			var pa: Vector3 = _eval_terrain_point_from_station(pseudo_st, side_sign, d0)
			var pb: Vector3 = _eval_terrain_point_from_station(pseudo_st, side_sign, d1)
			return pa.lerp(pb, t)
	return _eval_terrain_point_from_station(pseudo_st, side_sign, out_dist)


func _clamp_terrain_y_against_other_roads(wx: float, wy: float, wz: float, own_s: float) -> float:
	var cx: int = int(floor(wx / 64.0))
	var cz: int = int(floor(wz / 64.0))
	var out_y: float = wy
	for dz: int in range(-1, 2):
		for dx: int in range(-1, 2):
			var cell: Vector2i = Vector2i(cx + dx, cz + dz)
			if not _coarse_grid.has(cell):
				continue
			var bucket: PackedInt32Array = _coarse_grid[cell]
			for k: int in bucket:
				if _arc_distance_closed(own_s, _coarse_s[k]) < 75.0:
					continue
				var cp: Vector3 = _coarse_pos[k]
				var ddx: float = wx - cp.x
				var ddz: float = wz - cp.z
				var clear_r: float = _coarse_half_w[k] + 18.0
				var taper_r: float = clear_r + 14.0
				var dist_sq: float = ddx * ddx + ddz * ddz
				if dist_sq < clear_r * clear_r:
					var safe_y: float = cp.y - 1.6
					if out_y > safe_y:
						out_y = safe_y
				elif dist_sq < taper_r * taper_r:
					var dist_m: float = sqrt(dist_sq)
					var t: float = clampf((dist_m - clear_r) / 14.0, 0.0, 1.0)
					var max_y: float = lerpf(cp.y - 1.6, cp.y + 5.0, t)
					if out_y > max_y:
						out_y = max_y
	return out_y


func _build_valley_floor_and_horizon() -> int:
	# Wide rolling tropical valley & distant mountain rim surrounding the 4.5 km corridor
	var min_x: float = -480.0
	var max_x: float = 1920.0
	var min_z: float = -1480.0
	var max_z: float = 720.0
	var grid_x: int = 32
	var grid_z: int = 32

	var verts: Array[PackedVector3Array] = []
	var cols: Array[PackedColorArray] = []
	verts.resize(grid_z + 1)
	cols.resize(grid_z + 1)

	for gz: int in range(grid_z + 1):
		var row_v: PackedVector3Array = PackedVector3Array()
		var row_c: PackedColorArray = PackedColorArray()
		row_v.resize(grid_x + 1)
		row_c.resize(grid_x + 1)
		var tz: float = float(gz) / float(grid_z)
		var wz: float = lerpf(min_z, max_z, tz)
		for gx: int in range(grid_x + 1):
			var tx: float = float(gx) / float(grid_x)
			var wx: float = lerpf(min_x, max_x, tx)

			# Distance outside the core route rectangle [0..1360] x [-980..180]
			var ox: float = maxf(0.0, maxf(-60.0 - wx, wx - 1420.0))
			var oz: float = maxf(0.0, maxf(-1040.0 - wz, wz - 240.0))
			var rim_dist: float = sqrt(ox * ox + oz * oz)

			var wy: float = VALLEY_FLOOR_Y
			if rim_dist > 70.0:
				var rim_t: float = clampf((rim_dist - 70.0) / 380.0, 0.0, 1.0)
				var ridge: float = (0.55 + 0.45 * sin(wx * 0.0065 + wz * 0.0052) * cos(wx * 0.0041 - wz * 0.0073))
				wy = VALLEY_FLOOR_Y + rim_t * rim_t * 95.0 * ridge

			row_v[gx] = Vector3(wx, wy, wz)
			# 3-layer splat weights matching TerrainSkirt_* at valley floor and blending to rocky ridges
			var elev_t: float = clampf((wy - VALLEY_FLOOR_Y) / 85.0, 0.0, 1.0)
			var w_dirt: float = lerpf(0.08, 0.06, elev_t)
			var w_grass: float = lerpf(0.92, 0.56, elev_t)
			var w_rock: float = lerpf(0.0, 0.38, elev_t)
			var v_shade: float = lerpf(0.95, 0.84, elev_t)
			row_c[gx] = Color(w_dirt, w_grass, w_rock, v_shade)
		verts[gz] = row_v
		cols[gz] = row_c

	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tris: int = 0
	for gz: int in range(grid_z):
		for gx: int in range(grid_x):
			var v00: Vector3 = verts[gz][gx]
			var v01: Vector3 = verts[gz][gx + 1]
			var v10: Vector3 = verts[gz + 1][gx]
			var v11: Vector3 = verts[gz + 1][gx + 1]
			var u00: Vector2 = Vector2(v00.x * 0.09, v00.z * 0.09)
			var u01: Vector2 = Vector2(v01.x * 0.09, v01.z * 0.09)
			var u10: Vector2 = Vector2(v10.x * 0.09, v10.z * 0.09)
			var u11: Vector2 = Vector2(v11.x * 0.09, v11.z * 0.09)
			_add_quad_oriented(
				st, v00, v01, v11, v10,
				u00, u01, u11, u10,
				cols[gz][gx], cols[gz][gx + 1], cols[gz + 1][gx + 1], cols[gz + 1][gx],
				Vector3.UP
			)
			tris += 2

	st.index()
	st.generate_normals()
	st.generate_tangents()
	var v_mesh: ArrayMesh = st.commit()
	v_mesh.surface_set_material(0, _mat_terrain)
	var v_mi: MeshInstance3D = MeshInstance3D.new()
	v_mi.name = "TropicalValleyHorizon"
	v_mi.mesh = v_mesh
	_configure_geometry_lod(v_mi, VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
	v_mi.set_meta("bsvn_mat_key", "terrain")
	_world_root.add_child(v_mi)
	_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1

	# Solid safety floor collider beneath valley so nothing can ever fall into void
	var floor_body: StaticBody3D = StaticBody3D.new()
	floor_body.name = "ValleyFloorCollision"
	floor_body.collision_layer = GameConstants.LAYER_ROAD_TERRAIN
	floor_body.collision_mask = 0
	var box: BoxShape3D = BoxShape3D.new()
	box.size = Vector3(2400.0, 2.0, 2200.0)
	var col: CollisionShape3D = CollisionShape3D.new()
	col.shape = box
	col.position = Vector3(720.0, VALLEY_FLOOR_Y - 1.0, -380.0)
	floor_body.add_child(col)
	_world_root.add_child(floor_body)

	return tris


# ==============================================================================
# Corrugated W-Beam Guardrails (2 Draw Calls + Smooth LAYER_STATIC_PROPS)
# ==============================================================================

func _build_guardrails() -> void:
	if _guardrail_spans.is_empty():
		return

	var total_chunks: int = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	var st_rail_chunks: Array[SurfaceTool] = []
	var st_delin_chunks: Array[SurfaceTool] = []
	var rail_chunk_tris: PackedInt32Array = PackedInt32Array()
	var delin_chunk_tris: PackedInt32Array = PackedInt32Array()
	st_rail_chunks.resize(total_chunks)
	st_delin_chunks.resize(total_chunks)
	rail_chunk_tris.resize(total_chunks)
	delin_chunk_tris.resize(total_chunks)

	for ci: int in range(total_chunks):
		var sr: SurfaceTool = SurfaceTool.new()
		sr.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_rail_chunks[ci] = sr
		rail_chunk_tris[ci] = 0

		var sd: SurfaceTool = SurfaceTool.new()
		sd.begin(Mesh.PRIMITIVE_TRIANGLES)
		st_delin_chunks[ci] = sd
		delin_chunk_tris[ci] = 0

	var col_faces: PackedVector3Array = PackedVector3Array()

	# Authentic corrugated W-beam cross-section: depth_inward (toward road = negative), height_y
	var wb_d: PackedFloat32Array = PackedFloat32Array([0.04, -0.05, 0.01, -0.05, 0.04])
	var wb_y: PackedFloat32Array = PackedFloat32Array([0.42, 0.50, 0.60, 0.70, 0.78])
	var wb_n: int = wb_d.size()

	var col_steel: Color = Color(0.86, 0.88, 0.90, 1.0)
	var col_post: Color = Color(0.62, 0.64, 0.66, 1.0)
	var col_red: Color = Color(0.96, 0.18, 0.14, 1.0)
	var col_white: Color = Color(0.98, 0.98, 0.96, 1.0)

	var total_rail_tris: int = 0
	var step: float = 3.0

	for span: Dictionary in _guardrail_spans:
		var s_start: float = float(span.get("s_start", 0.0))
		var s_end: float = float(span.get("s_end", 0.0))
		var side_str: String = str(span.get("side", "both"))
		if s_end <= s_start + 1.0:
			continue

		var sides: Array[float] = []
		if side_str == "both" or side_str == "left":
			sides.append(-1.0)
		if side_str == "both" or side_str == "right":
			sides.append(1.0)

		var base_pts: Array[float] = []
		var s: float = s_start
		while s < s_end - 0.2:
			base_pts.append(s)
			s += step
		base_pts.append(s_end)
		var s_pts: Array[float] = _insert_subchunk_boundaries_into_span(base_pts, s_start, s_end)

		for side_sign: float in sides:
			for i: int in range(s_pts.size() - 1):
				var s0: float = s_pts[i]
				var s1: float = s_pts[i + 1]
				var chunk_idx: int = get_subchunk_index_at_s(0.5 * (s0 + s1))
				var st_rail: SurfaceTool = st_rail_chunks[chunk_idx]
				var st_delin: SurfaceTool = st_delin_chunks[chunk_idx]

				var smp0: Dictionary = get_spline_sample_at_s(s0)
				var smp1: Dictionary = get_spline_sample_at_s(s1)

				var w0: float = float(smp0["width_m"])
				var w1: float = float(smp1["width_m"])
				var r0: Vector3 = smp0["right"]
				var r1: Vector3 = smp1["right"]
				var u0: Vector3 = smp0["up"]
				var u1: Vector3 = smp1["up"]
				var p0: Vector3 = (smp0["pos"] as Vector3) + r0 * (side_sign * (w0 * 0.5 + 0.55))
				var p1: Vector3 = (smp1["pos"] as Vector3) + r1 * (side_sign * (w1 * 0.5 + 0.55))

				var inward_n: Vector3 = (-((r0 + r1).normalized()) * side_sign)
				var outward_n: Vector3 = -inward_n

				# Front (road-facing) corrugated W-beam ribbon
				for k: int in range(wb_n - 1):
					var f00: Vector3 = p0 + r0 * (side_sign * wb_d[k]) + u0 * wb_y[k]
					var f01: Vector3 = p0 + r0 * (side_sign * wb_d[k + 1]) + u0 * wb_y[k + 1]
					var f10: Vector3 = p1 + r1 * (side_sign * wb_d[k]) + u1 * wb_y[k]
					var f11: Vector3 = p1 + r1 * (side_sign * wb_d[k + 1]) + u1 * wb_y[k + 1]
					var shade: float = 1.0 if (k % 2 == 0) else 0.84
					var c: Color = Color(col_steel.r * shade, col_steel.g * shade, col_steel.b * shade, 1.0)
					_add_quad_oriented(st_rail, f00, f01, f11, f10, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c, c, c, c, inward_n)
					rail_chunk_tris[chunk_idx] += 2
					total_rail_tris += 2

				# Back face + top cap so W-beam looks solid from 3P chase & mountain hairpins
				var b0_lo: Vector3 = p0 + r0 * (side_sign * 0.08) + u0 * 0.42
				var b0_hi: Vector3 = p0 + r0 * (side_sign * 0.08) + u0 * 0.78
				var b1_lo: Vector3 = p1 + r1 * (side_sign * 0.08) + u1 * 0.42
				var b1_hi: Vector3 = p1 + r1 * (side_sign * 0.08) + u1 * 0.78
				_add_quad_oriented(st_rail, b0_lo, b1_lo, b1_hi, b0_hi, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_post, col_post, col_post, col_post, outward_n)
				var t0_in: Vector3 = p0 + r0 * (side_sign * 0.04) + u0 * 0.78
				var t1_in: Vector3 = p1 + r1 * (side_sign * 0.04) + u1 * 0.78
				_add_quad_oriented(st_rail, t0_in, b0_hi, b1_hi, t1_in, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_steel, col_steel, col_steel, col_steel, Vector3.UP)
				rail_chunk_tris[chunk_idx] += 4
				total_rail_tris += 4

				# Steel support I-post every 3m
				var post_center: Vector3 = p0 + r0 * (side_sign * 0.14)
				_emit_box_to_st(st_rail, post_center + u0 * 0.34, r0, u0, smp0["forward"], Vector3(0.11, 0.96, 0.11), col_post)
				rail_chunk_tris[chunk_idx] += 12
				total_rail_tris += 12

				# Reflective red/white delineator cap every 6m
				if (i % 2) == 0:
					var d_col: Color = col_red if side_sign > 0.0 else col_white
					_emit_box_to_st(st_delin, post_center + u0 * 0.90, r0, u0, smp0["forward"], Vector3(0.10, 0.16, 0.08), d_col)
					delin_chunk_tris[chunk_idx] += 12
					total_rail_tris += 12

				# Smooth continuous physical guardrail wall (zero step snags!)
				var cw_in0_b: Vector3 = p0 - r0 * (side_sign * 0.06)
				var cw_in0_t: Vector3 = p0 - r0 * (side_sign * 0.06) + u0 * 1.05
				var cw_in1_b: Vector3 = p1 - r1 * (side_sign * 0.06)
				var cw_in1_t: Vector3 = p1 - r1 * (side_sign * 0.06) + u1 * 1.05
				var cw_out0_b: Vector3 = p0 + r0 * (side_sign * 0.30)
				var cw_out0_t: Vector3 = p0 + r0 * (side_sign * 0.30) + u0 * 1.05
				var cw_out1_b: Vector3 = p1 + r1 * (side_sign * 0.30)
				var cw_out1_t: Vector3 = p1 + r1 * (side_sign * 0.30) + u1 * 1.05
				_append_collision_quad(col_faces, cw_in0_b, cw_in0_t, cw_in1_t, cw_in1_b, inward_n)
				_append_collision_quad(col_faces, cw_in0_t, cw_out0_t, cw_out1_t, cw_in1_t, Vector3.UP)
				_append_collision_quad(col_faces, cw_out0_b, cw_out1_b, cw_out1_t, cw_out0_t, outward_n)

	for ci: int in range(total_chunks):
		var sc_parent: Node3D = _subchunk_roots[ci] if ci < _subchunk_roots.size() else null
		if sc_parent == null:
			sc_parent = _world_root

		if rail_chunk_tris[ci] > 0:
			var st_r: SurfaceTool = st_rail_chunks[ci]
			st_r.index()
			st_r.generate_normals()
			var rail_mesh: ArrayMesh = st_r.commit()
			if rail_mesh.get_surface_count() > 0:
				rail_mesh.surface_set_material(0, _mat_guardrail)
				var rail_mi: MeshInstance3D = MeshInstance3D.new()
				rail_mi.name = "GuardrailWBeam_c%d" % ci
				rail_mi.mesh = rail_mesh
				_configure_geometry_lod(rail_mi, VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
				rail_mi.set_meta("bsvn_mat_key", "guardrail")
				sc_parent.add_child(rail_mi)
				_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1

		if delin_chunk_tris[ci] > 0:
			var st_d: SurfaceTool = st_delin_chunks[ci]
			st_d.index()
			st_d.generate_normals()
			var del_mesh: ArrayMesh = st_d.commit()
			if del_mesh.get_surface_count() > 0:
				del_mesh.surface_set_material(0, _mat_delineator)
				var del_mi: MeshInstance3D = MeshInstance3D.new()
				del_mi.name = "GuardrailDelineators_c%d" % ci
				del_mi.mesh = del_mesh
				_configure_geometry_lod(del_mi, VIS_RANGE_FINE_DETAILS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
				del_mi.set_meta("bsvn_mat_key", "delineator")
				sc_parent.add_child(del_mi)
				_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + 1

	if col_faces.size() >= 3:
		var body: StaticBody3D = StaticBody3D.new()
		body.name = "GuardrailCollision"
		body.collision_layer = GameConstants.LAYER_STATIC_PROPS
		body.collision_mask = 0
		var shape: ConcavePolygonShape3D = ConcavePolygonShape3D.new()
		shape.set_faces(col_faces)
		var col_node: CollisionShape3D = CollisionShape3D.new()
		col_node.shape = shape
		body.add_child(col_node)
		_world_root.add_child(body)

	_build_stats["guardrail_triangles"] = total_rail_tris


# ==============================================================================
# MultiMeshInstance3D Props Instancing + Colliders + Pooled Night Lamp Lights
# ==============================================================================

func _get_prop_visibility_range_end(ptype: String) -> float:
	if ptype == "terminal_canopy":
		return VIS_RANGE_CANOPY_M
	if ptype == "palm_tree" or ptype == "street_lamp":
		return VIS_RANGE_TALL_PROPS_M
	if ptype == "slalom_cone" or ptype == "convex_mirror" or ptype.begins_with("qcvn_sign"):
		return VIS_RANGE_FINE_DETAILS_M
	return VIS_RANGE_EDGE_BARRIERS_M


func _build_instanced_props() -> void:
	if _props_data.is_empty():
		return

	var total_chunks: int = GameConstants.ROUTE_TOTAL_SUBCHUNKS
	var grouped: Dictionary = {}
	for p: Dictionary in _props_data:
		var ptype: String = str(p.get("prop_type", "")).strip_edges()
		if ptype.is_empty():
			continue
		if not grouped.has(ptype):
			grouped[ptype] = []
		(grouped[ptype] as Array).append(p)

	# Keep PropsCollision and PooledLampLight_* directly under _world_root/InstancedProps (always active)
	var props_root: Node3D = Node3D.new()
	props_root.name = "InstancedProps"
	_world_root.add_child(props_root)

	var col_body: StaticBody3D = StaticBody3D.new()
	col_body.name = "PropsCollision"
	col_body.collision_layer = GameConstants.LAYER_STATIC_PROPS
	col_body.collision_mask = 0
	props_root.add_child(col_body)

	_shared_prop_shapes.clear()
	var total_instances: int = 0
	var total_multimeshes: int = 0

	# Track candidate street lamp positions for pooled OmniLight3D placement
	var lamp_transforms: Array[Transform3D] = []
	var lamp_s_list: PackedFloat32Array = PackedFloat32Array()

	for ptype_var: Variant in grouped.keys():
		var ptype: String = str(ptype_var)
		var items: Array = grouped[ptype] as Array
		if items.is_empty():
			continue

		var prop_mesh: Mesh = _load_or_build_prop_mesh(ptype)
		if prop_mesh == null:
			continue
		if ptype == "street_lamp" or ptype == "terminal_canopy":
			_bind_lamp_emissive_to_prop_mesh(prop_mesh)

		var prop_aabb: AABB = prop_mesh.get_aabb()
		if prop_aabb.size.length_squared() <= 1e-6:
			prop_aabb = AABB(Vector3(-0.5, 0.0, -0.5), Vector3(1.0, 2.0, 1.0))
		var chunk_xforms: Array = []
		chunk_xforms.resize(total_chunks)
		for ci: int in range(total_chunks):
			chunk_xforms[ci] = []

		for idx: int in range(items.size()):
			var item: Dictionary = items[idx] as Dictionary
			var s_m: float = float(item.get("s_m", 0.0))
			var lat_m: float = float(item.get("lateral_m", 0.0))
			var yaw_deg: float = float(item.get("yaw_offset_deg", 0.0))

			var xform: Transform3D = _compute_prop_transform(ptype, s_m, lat_m, yaw_deg)
			var chunk_idx: int = get_subchunk_index_at_s(s_m)
			(chunk_xforms[chunk_idx] as Array).append(xform)
			_add_prop_collider(col_body, ptype, xform, prop_aabb)

			if ptype == "street_lamp":
				lamp_transforms.append(xform)
				lamp_s_list.append(s_m)

		var vis_range: float = _get_prop_visibility_range_end(ptype)
		# Smart Prop Shadow Budget: preserve lush ground shadows on palm_tree & terminal_canopy;
		# disable directional shadow casting on thin poles, cones, signs, and mirrors.
		var shadow_mode: GeometryInstance3D.ShadowCastingSetting = (
			GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			if (ptype == "palm_tree" or ptype == "terminal_canopy")
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		)
		var surf_cnt: int = maxi(1, prop_mesh.get_surface_count())

		for ci: int in range(total_chunks):
			var xf_list: Array = chunk_xforms[ci] as Array
			if xf_list.is_empty():
				continue

			var inst_cnt: int = xf_list.size()
			var packed_buf: PackedFloat32Array = PackedFloat32Array()
			packed_buf.resize(inst_cnt * 12)
			var chunk_prop_aabb: AABB = AABB()
			var has_chunk_prop_aabb: bool = false

			for inst_i: int in range(inst_cnt):
				var xf: Transform3D = xf_list[inst_i] as Transform3D
				var base_off: int = inst_i * 12
				# Godot 4 MultiMesh TRANSFORM_3D 3x4 row-major buffer layout
				packed_buf[base_off + 0] = xf.basis.x.x
				packed_buf[base_off + 1] = xf.basis.y.x
				packed_buf[base_off + 2] = xf.basis.z.x
				packed_buf[base_off + 3] = xf.origin.x
				packed_buf[base_off + 4] = xf.basis.x.y
				packed_buf[base_off + 5] = xf.basis.y.y
				packed_buf[base_off + 6] = xf.basis.z.y
				packed_buf[base_off + 7] = xf.origin.y
				packed_buf[base_off + 8] = xf.basis.x.z
				packed_buf[base_off + 9] = xf.basis.y.z
				packed_buf[base_off + 10] = xf.basis.z.z
				packed_buf[base_off + 11] = xf.origin.z

				for corner_i: int in range(8):
					var world_corner: Vector3 = xf * prop_aabb.get_endpoint(corner_i)
					if not has_chunk_prop_aabb:
						chunk_prop_aabb = AABB(world_corner, Vector3.ZERO)
						has_chunk_prop_aabb = true
					else:
						chunk_prop_aabb = chunk_prop_aabb.expand(world_corner)

			chunk_prop_aabb = chunk_prop_aabb.grow(0.5)

			var mm: MultiMesh = MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = prop_mesh
			mm.instance_count = inst_cnt
			mm.buffer = packed_buf
			mm.custom_aabb = chunk_prop_aabb

			var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
			mmi.name = "MM_%s_c%d" % [ptype, ci]
			mmi.multimesh = mm
			_configure_geometry_lod(mmi, vis_range, shadow_mode)
			mmi.set_meta("bsvn_prop_type", ptype)
			# Persist CPU transform buffer & custom AABB in metadata so --headless RenderingServerDummy
			# bake never drops MultiMesh instance transforms (BUG-V0111-P1-001).
			mmi.set_meta("bsvn_mm_buffer", packed_buf)
			mmi.set_meta("bsvn_mm_aabb", chunk_prop_aabb)

			var sc_parent: Node3D = _subchunk_roots[ci] if ci < _subchunk_roots.size() else null
			if sc_parent == null:
				sc_parent = props_root
			sc_parent.add_child(mmi)

			total_instances += inst_cnt
			total_multimeshes += 1
			_build_stats["estimated_world_draw_calls"] = int(_build_stats["estimated_world_draw_calls"]) + surf_cnt

	_build_pooled_street_lights(props_root, lamp_transforms, lamp_s_list)

	_build_stats["prop_instances"] = total_instances
	_build_stats["prop_multimeshes"] = total_multimeshes


func _compute_prop_transform(ptype: String, s_m: float, lat_m: float, yaw_deg: float) -> Transform3D:
	var smp: Dictionary = get_spline_sample_at_s(s_m)
	var fwd: Vector3 = smp["forward"]
	var flat_fwd: Vector3 = Vector3(fwd.x, 0.0, fwd.z)
	if flat_fwd.length_squared() < 1e-6:
		flat_fwd = Vector3(0.0, 0.0, -1.0)
	else:
		flat_fwd = flat_fwd.normalized()
	var flat_right: Vector3 = flat_fwd.cross(Vector3.UP).normalized()

	var ground_pos: Vector3 = _eval_terrain_point_at_s(s_m, lat_m)
	if ptype == "palm_tree":
		# Sink trunk base slightly into embankment so steep slopes show zero gap
		ground_pos.y -= 0.25

	var basis: Basis = Basis(flat_right, Vector3.UP, -flat_fwd).orthonormalized()
	# Match exact Blender GLB local -Z forward convention (tools/blender/build_vn_props.py):
	# - QCVN signs & convex mirrors face local -Z -> rotate +180 deg so front faces oncoming driver (-flat_fwd).
	# - Street lamps overhang toward local -Z -> rotate +90 deg so yaw=0 (right shoulder) overhangs inward (-flat_right),
	#   and yaw=180 (left shoulder) overhangs inward (+flat_right).
	var model_yaw_bias_deg: float = 0.0
	if ptype == "qcvn_sign_steep" or ptype == "qcvn_sign_curve" or ptype == "convex_mirror":
		model_yaw_bias_deg = 180.0
	elif ptype == "street_lamp":
		model_yaw_bias_deg = 90.0
	basis = basis.rotated(Vector3.UP, deg_to_rad(yaw_deg + model_yaw_bias_deg))

	# Subtle natural scale/lean variation for palm trees using deterministic sin hash
	if ptype == "palm_tree":
		var h: float = sin(s_m * 0.37 + lat_m * 1.13)
		var sc: float = lerpf(0.88, 1.16, 0.5 + 0.5 * h)
		var lean: float = h * deg_to_rad(3.5)
		basis = basis.rotated(flat_fwd, lean).scaled(Vector3(sc, sc, sc))

	return Transform3D(basis, ground_pos)


func _get_or_create_prop_cylinder_shape(shape_key: String, radius: float, height: float) -> CylinderShape3D:
	if _shared_prop_shapes.has(shape_key):
		return _shared_prop_shapes[shape_key] as CylinderShape3D
	var cyl: CylinderShape3D = CylinderShape3D.new()
	cyl.radius = radius
	cyl.height = height
	_shared_prop_shapes[shape_key] = cyl
	return cyl


func _add_prop_collider(col_body: StaticBody3D, ptype: String, xform: Transform3D, mesh_aabb: AABB) -> void:
	if ptype == "terminal_canopy":
		# Matches prop_terminal_canopy.glb (8m W x 18m L x 5.25m clear): 8 outer columns at X=+-3.65m, Z=-7.5/-2.5/+2.5/+7.5.
		# Center bay (-3.35..+3.35m, 6.70m wide) remains 100% clear for the 2.50m-wide sleeper bus spawn.
		var pillar_x: float = maxf(3.65, mesh_aabb.size.x * 0.5 - 0.35)
		var pillar_h: float = 5.20
		var box_shape: BoxShape3D = null
		if _shared_prop_shapes.has("terminal_canopy_pillar"):
			box_shape = _shared_prop_shapes["terminal_canopy_pillar"] as BoxShape3D
		else:
			box_shape = BoxShape3D.new()
			box_shape.size = Vector3(0.58, pillar_h, 0.58)
			_shared_prop_shapes["terminal_canopy_pillar"] = box_shape
		for sx: float in [-pillar_x, pillar_x]:
			for cz: float in [-7.5, -2.5, 2.5, 7.5]:
				var cs: CollisionShape3D = CollisionShape3D.new()
				cs.shape = box_shape
				cs.transform = Transform3D(xform.basis.orthonormalized(), xform * Vector3(sx, pillar_h * 0.5, cz))
				col_body.add_child(cs)
		return

	var shape_key: String = ptype
	var height: float = 2.6
	var radius: float = 0.14
	if ptype == "palm_tree":
		radius = 0.28
		height = 5.2
	elif ptype == "street_lamp":
		radius = 0.15
		height = 6.2
	elif ptype == "slalom_cone":
		radius = 0.20
		height = 0.68
	elif ptype == "qcvn_sign_steep" or ptype == "qcvn_sign_curve" or ptype == "convex_mirror" or ptype.begins_with("qcvn_sign"):
		shape_key = "qcvn_sign"
		radius = 0.08
		height = 2.7
	else:
		return

	var cyl: CylinderShape3D = _get_or_create_prop_cylinder_shape(shape_key, radius, height)
	var cs: CollisionShape3D = CollisionShape3D.new()
	cs.shape = cyl
	cs.transform = Transform3D(Basis.IDENTITY, xform.origin + Vector3(0.0, height * 0.5, 0.0))
	col_body.add_child(cs)


func _build_pooled_street_lights(parent: Node3D, lamp_transforms: Array[Transform3D], lamp_s_list: PackedFloat32Array) -> void:
	if lamp_transforms.is_empty():
		return
	# Pick up to 6 key landmark lamp posts (Yard, Bumps, Mountain Summit, Highway) with shadows OFF
	var target_s_anchors: PackedFloat32Array = PackedFloat32Array([30.0, 115.0, 620.0, 2300.0, 3450.0, 4150.0])
	var chosen_indices: Array[int] = []
	for target_s: float in target_s_anchors:
		var best_i: int = -1
		var best_ds: float = 160.0
		for i: int in range(lamp_s_list.size()):
			if chosen_indices.has(i):
				continue
			var ds: float = absf(lamp_s_list[i] - target_s)
			if ds < best_ds:
				best_ds = ds
				best_i = i
		if best_i >= 0:
			chosen_indices.append(best_i)

	for idx: int in chosen_indices:
		var xf: Transform3D = lamp_transforms[idx]
		# Matches prop_street_lamp.glb LED luminaire tip at local (0.0, 8.435, -2.20)
		var bulb_pos: Vector3 = xf * Vector3(0.0, 8.05, -2.20)
		var omni: OmniLight3D = OmniLight3D.new()
		omni.name = "PooledLampLight_%d" % idx
		omni.position = bulb_pos
		omni.light_color = Color(1.0, 0.87, 0.64, 1.0)
		omni.light_energy = 0.0
		omni.omni_range = 32.0
		omni.omni_attenuation = 1.4
		omni.shadow_enabled = false
		omni.visible = false
		parent.add_child(omni)
		_pooled_lamp_lights.append(omni)
		_lamp_light_positions.append(bulb_pos)


# ==============================================================================
# GLB Mesh Extractor (Zero-Leak) & Clean Procedural Fallbacks
# ==============================================================================

func _load_or_build_prop_mesh(ptype: String) -> Mesh:
	var glb_path: String = "res://assets/models/props/prop_%s.glb" % ptype
	var extracted: Mesh = _extract_merged_mesh_from_glb(glb_path)
	if extracted != null:
		if ptype == "palm_tree":
			return _reinforce_palm_tree_mesh(extracted)
		return extracted
	return _build_fallback_prop_mesh(ptype)


func _reinforce_palm_tree_mesh(src_mesh: Mesh) -> Mesh:
	# BUG-V017-002 runtime reinforcement: strip auto-generated LODs so palm fronds never decimate
	# away at 50-220m, and enforce double-sided alpha-scissor threshold <= 0.22 without mutating
	# shared cached GLB materials.
	var scount: int = src_mesh.get_surface_count()
	if scount <= 0:
		return src_mesh

	var clean_mesh: ArrayMesh = ArrayMesh.new()
	var dup_mat_cache: Dictionary = {}
	var src_arr_mesh: ArrayMesh = src_mesh as ArrayMesh

	for si: int in range(scount):
		var arrays: Array = src_mesh.surface_get_arrays(si)
		if arrays.is_empty():
			continue
		var prim: Mesh.PrimitiveType = src_mesh.surface_get_primitive_type(si)
		var new_si: int = clean_mesh.get_surface_count()
		clean_mesh.add_surface_from_arrays(prim, arrays)
		if src_arr_mesh != null:
			var sname: String = src_arr_mesh.surface_get_name(si)
			if not sname.is_empty():
				clean_mesh.surface_set_name(new_si, sname)

		var mat: Material = src_mesh.surface_get_material(si)
		if mat is BaseMaterial3D:
			var bm: BaseMaterial3D = mat as BaseMaterial3D
			if bm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
				var mat_id: int = bm.get_instance_id()
				if not dup_mat_cache.has(mat_id):
					var dup_mat: BaseMaterial3D = bm.duplicate() as BaseMaterial3D
					if dup_mat != null:
						dup_mat.alpha_scissor_threshold = minf(dup_mat.alpha_scissor_threshold, 0.22)
						dup_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
						dup_mat_cache[mat_id] = dup_mat
					else:
						dup_mat_cache[mat_id] = bm
				mat = dup_mat_cache[mat_id] as Material
		if mat != null:
			clean_mesh.surface_set_material(new_si, mat)

	return clean_mesh if clean_mesh.get_surface_count() > 0 else src_mesh


func _extract_merged_mesh_from_glb(glb_path: String) -> Mesh:
	if not ResourceLoader.exists(glb_path):
		return null
	var packed: Resource = ResourceLoader.load(glb_path)
	if not (packed is PackedScene):
		return null
	var root: Node = (packed as PackedScene).instantiate()
	if root == null:
		return null

	var mesh_entries: Array[Dictionary] = []
	_collect_glb_meshes(root, Transform3D.IDENTITY, mesh_entries)

	if mesh_entries.is_empty():
		root.free()
		return null

	# Fast path: single mesh at identity transform
	if mesh_entries.size() == 1:
		var single_xf: Transform3D = mesh_entries[0]["xform"]
		var single_mesh: Mesh = mesh_entries[0]["mesh"]
		var single_mats: Array = mesh_entries[0]["materials"]
		if single_xf.is_equal_approx(Transform3D.IDENTITY):
			var dup_mesh: Mesh = single_mesh.duplicate() as Mesh
			if dup_mesh != null:
				for si: int in range(dup_mesh.get_surface_count()):
					if dup_mesh.surface_get_material(si) == null and si < single_mats.size() and single_mats[si] != null:
						dup_mesh.surface_set_material(si, single_mats[si] as Material)
				root.free()
				return dup_mesh

	# Merge all sub-meshes into a single multi-surface ArrayMesh grouped by (material, vertex_format)
	var surf_tools: Dictionary = {}
	var surf_mats: Dictionary = {}
	var surf_keys: Array[String] = []

	for entry: Dictionary in mesh_entries:
		var src_mesh: Mesh = entry["mesh"]
		var xf: Transform3D = entry["xform"]
		var mats: Array = entry["materials"]
		var scount: int = src_mesh.get_surface_count()
		for si: int in range(scount):
			if src_mesh.surface_get_primitive_type(si) != Mesh.PRIMITIVE_TRIANGLES:
				continue
			var mat: Material = mats[si] as Material
			var mat_id: int = mat.get_instance_id() if mat != null else 0
			var fmt: int = src_mesh.surface_get_format(si)
			var key: String = "%d_%d" % [mat_id, fmt]
			if not surf_tools.has(key):
				var st: SurfaceTool = SurfaceTool.new()
				st.begin(Mesh.PRIMITIVE_TRIANGLES)
				surf_tools[key] = st
				surf_mats[key] = mat
				surf_keys.append(key)
			(surf_tools[key] as SurfaceTool).append_from(src_mesh, si, xf)

	var combined: ArrayMesh = ArrayMesh.new()
	for key: String in surf_keys:
		var st: SurfaceTool = surf_tools[key] as SurfaceTool
		st.index()
		var prev_count: int = combined.get_surface_count()
		st.commit(combined)
		if combined.get_surface_count() > prev_count and surf_mats[key] != null:
			combined.surface_set_material(prev_count, surf_mats[key] as Material)

	root.free()
	return combined if combined.get_surface_count() > 0 else null


func _collect_glb_meshes(node: Node, parent_xf: Transform3D, out_list: Array[Dictionary]) -> void:
	var local_xf: Transform3D = parent_xf
	if node is Node3D:
		local_xf = parent_xf * (node as Node3D).transform

	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var mats: Array = []
			for si: int in range(mi.mesh.get_surface_count()):
				mats.append(mi.get_active_material(si))
			out_list.append({
				"mesh": mi.mesh,
				"xform": local_xf,
				"materials": mats,
			})

	for child: Node in node.get_children():
		_collect_glb_meshes(child, local_xf, out_list)


func _build_fallback_prop_mesh(ptype: String) -> Mesh:
	match ptype:
		"palm_tree":
			return _build_fallback_palm_tree()
		"street_lamp":
			return _build_fallback_street_lamp()
		"slalom_cone":
			return _build_fallback_slalom_cone()
		"qcvn_sign_steep":
			return _build_fallback_qcvn_sign(true)
		"qcvn_sign_curve":
			return _build_fallback_qcvn_sign(false)
		"convex_mirror":
			return _build_fallback_convex_mirror()
		"terminal_canopy":
			return _build_fallback_terminal_canopy()
		_:
			return _build_fallback_slalom_cone()


func _make_simple_mat(col: Color, rough: float = 0.78, metal: float = 0.0, double_sided: bool = false) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	if double_sided:
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


func _build_fallback_palm_tree() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_trunk: SurfaceTool = SurfaceTool.new()
	st_trunk.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_bark: Color = Color(0.46, 0.36, 0.26, 1.0)
	var segs: int = 6
	var sides: int = 6
	var prev_ring: PackedVector3Array = PackedVector3Array()
	for s_i: int in range(segs + 1):
		var t: float = float(s_i) / float(segs)
		var y: float = t * 7.6
		var curve_x: float = sin(t * PI * 0.65) * 0.55
		var rad: float = lerpf(0.26, 0.12, t)
		var ring: PackedVector3Array = PackedVector3Array()
		ring.resize(sides)
		for k: int in range(sides):
			var ang: float = TAU * float(k) / float(sides)
			ring[k] = Vector3(curve_x + cos(ang) * rad, y, sin(ang) * rad)
		if s_i > 0:
			for k: int in range(sides):
				var kn: int = (k + 1) % sides
				var out_n: Vector3 = ((ring[k] + ring[kn]) * 0.5 - Vector3(curve_x, y, 0.0)).normalized()
				_add_quad_oriented(st_trunk, prev_ring[k], ring[k], ring[kn], prev_ring[kn], Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_bark, col_bark, col_bark, col_bark, out_n)
		prev_ring = ring
	st_trunk.index()
	st_trunk.generate_normals()
	st_trunk.commit(mesh)
	mesh.surface_set_material(0, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.90, 0.0, false))

	# 7 arched tropical palm fronds (double-sided matte green, zero alpha blend)
	var st_leaf: SurfaceTool = SurfaceTool.new()
	st_leaf.begin(Mesh.PRIMITIVE_TRIANGLES)
	var crown: Vector3 = Vector3(sin(PI * 0.65) * 0.55, 7.55, 0.0)
	var col_frond_base: Color = Color(0.20, 0.48, 0.16, 1.0)
	var col_frond_tip: Color = Color(0.32, 0.60, 0.20, 1.0)
	for f_i: int in range(7):
		var ang: float = TAU * float(f_i) / 7.0 + 0.25
		var dir: Vector3 = Vector3(cos(ang), 0.0, sin(ang))
		var side: Vector3 = Vector3(-dir.z, 0.0, dir.x)
		var p0: Vector3 = crown
		var p1: Vector3 = crown + dir * 1.45 + Vector3(0.0, 0.65, 0.0)
		var p2: Vector3 = crown + dir * 2.95 + Vector3(0.0, -0.35, 0.0)
		var p3: Vector3 = crown + dir * 3.65 + Vector3(0.0, -1.25, 0.0)
		_add_quad_oriented(st_leaf, p0 - side * 0.18, p1 - side * 0.55, p1 + side * 0.55, p0 + side * 0.18, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_frond_base, col_frond_tip, col_frond_tip, col_frond_base, Vector3.UP)
		_add_quad_oriented(st_leaf, p1 - side * 0.55, p2 - side * 0.42, p2 + side * 0.42, p1 + side * 0.55, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_frond_tip, col_frond_tip, col_frond_tip, col_frond_tip, Vector3.UP)
		_add_tri_oriented(st_leaf, p2 - side * 0.42, p3, p2 + side * 0.42, col_frond_tip, col_frond_tip, col_frond_tip, Vector3.UP)
	st_leaf.index()
	st_leaf.generate_normals()
	st_leaf.commit(mesh)
	mesh.surface_set_material(1, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.80, 0.0, true))
	return mesh


func _build_fallback_street_lamp() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_pole: SurfaceTool = SurfaceTool.new()
	st_pole.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_metal: Color = Color(0.72, 0.75, 0.78, 1.0)
	var col_head: Color = Color(0.28, 0.30, 0.34, 1.0)
	# Matches prop_street_lamp.glb: 8.50m pole overhanging toward local -Z (2.18m)
	_emit_box_to_st(st_pole, Vector3(0.0, 0.25, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.38, 0.50, 0.38), col_metal)
	_emit_box_to_st(st_pole, Vector3(0.0, 4.25, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.16, 8.30, 0.16), col_metal)
	_emit_box_to_st(st_pole, Vector3(0.0, 8.44, -1.05), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.12, 0.12, 2.15), col_metal)
	_emit_box_to_st(st_pole, Vector3(0.0, 8.49, -2.18), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.34, 0.12, 0.64), col_head)
	st_pole.index()
	st_pole.generate_normals()
	st_pole.commit(mesh)
	mesh.surface_set_material(0, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.42, 0.65, false))

	var st_bulb: SurfaceTool = SurfaceTool.new()
	st_bulb.begin(Mesh.PRIMITIVE_TRIANGLES)
	_emit_box_to_st(st_bulb, Vector3(0.0, 8.41, -2.20), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.26, 0.05, 0.50), Color(1.0, 0.96, 0.84, 1.0))
	st_bulb.index()
	st_bulb.generate_normals()
	st_bulb.commit(mesh)
	mesh.surface_set_material(1, _mat_lamp_emissive)
	return mesh


func _build_fallback_slalom_cone() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_base: Color = Color(0.12, 0.12, 0.13, 1.0)
	var col_orange: Color = Color(0.98, 0.36, 0.05, 1.0)
	var col_white: Color = Color(0.98, 0.98, 0.98, 1.0)

	_emit_box_to_st(st, Vector3(0.0, 0.03, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.40, 0.06, 0.40), col_base)
	_emit_taper_frustum(st, 0.06, 0.30, 0.17, 0.11, 8, col_orange)
	_emit_taper_frustum(st, 0.30, 0.48, 0.11, 0.075, 8, col_white)
	_emit_taper_frustum(st, 0.48, 0.72, 0.075, 0.035, 8, col_orange)
	st.index()
	st.generate_normals()
	st.commit(mesh)
	mesh.surface_set_material(0, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.45, 0.0, false))
	return mesh


func _build_fallback_qcvn_sign(is_steep: bool) -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_pole: Color = Color(0.70, 0.72, 0.75, 1.0)
	var col_red: Color = Color(0.88, 0.12, 0.10, 1.0)
	var col_yellow: Color = Color(0.98, 0.80, 0.06, 1.0)
	var col_dark: Color = Color(0.10, 0.10, 0.11, 1.0)

	_emit_box_to_st(st, Vector3(0.0, 1.28, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.09, 2.55, 0.09), col_pole)
	# QCVN 41:2019 equilateral red-bordered yellow warning triangle facing local -Z (matches GLB convention)
	var z_f: float = -0.065
	var z_b: float = -0.045
	var tri_l: Vector3 = Vector3(-0.42, 1.94, z_f)
	var tri_r: Vector3 = Vector3(0.42, 1.94, z_f)
	var tri_t: Vector3 = Vector3(0.0, 2.62, z_f)
	_add_tri_oriented(st, tri_l, tri_t, tri_r, col_red, col_red, col_red, Vector3(0.0, 0.0, -1.0))
	_add_tri_oriented(st, Vector3(-0.42, 1.94, z_b), Vector3(0.42, 1.94, z_b), Vector3(0.0, 2.62, z_b), col_pole, col_pole, col_pole, Vector3(0.0, 0.0, 1.0))

	# Inner yellow triangle
	var y_l: Vector3 = Vector3(-0.31, 2.00, z_f - 0.01)
	var y_r: Vector3 = Vector3(0.31, 2.00, z_f - 0.01)
	var y_t: Vector3 = Vector3(0.0, 2.50, z_f - 0.01)
	_add_tri_oriented(st, y_l, y_t, y_r, col_yellow, col_yellow, col_yellow, Vector3(0.0, 0.0, -1.0))

	# Simple bold icon glyph (slope wedge for steep, chevron block for curve)
	if is_steep:
		_add_tri_oriented(st, Vector3(-0.18, 2.08, z_f - 0.02), Vector3(0.18, 2.26, z_f - 0.02), Vector3(0.18, 2.08, z_f - 0.02), col_dark, col_dark, col_dark, Vector3(0.0, 0.0, -1.0))
	else:
		_add_quad_oriented(st, Vector3(-0.07, 2.06, z_f - 0.02), Vector3(-0.07, 2.38, z_f - 0.02), Vector3(0.07, 2.38, z_f - 0.02), Vector3(0.07, 2.06, z_f - 0.02), Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_dark, col_dark, col_dark, col_dark, Vector3(0.0, 0.0, -1.0))

	st.index()
	st.generate_normals()
	st.commit(mesh)
	var sign_mat: StandardMaterial3D = _make_simple_mat(Color(1.0, 1.0, 1.0), 0.35, 0.10, false)
	mesh.surface_set_material(0, sign_mat)
	return mesh


func _build_fallback_convex_mirror() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_frame: SurfaceTool = SurfaceTool.new()
	st_frame.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_orange: Color = Color(0.96, 0.38, 0.06, 1.0)
	var col_white: Color = Color(0.95, 0.95, 0.95, 1.0)
	_emit_box_to_st(st_frame, Vector3(0.0, 1.15, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.10, 2.30, 0.10), col_white)
	_emit_box_to_st(st_frame, Vector3(0.0, 2.05, -0.10), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.84, 0.84, 0.14), col_orange)
	st_frame.index()
	st_frame.generate_normals()
	st_frame.commit(mesh)
	mesh.surface_set_material(0, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.42, 0.05, false))

	var st_glass: SurfaceTool = SurfaceTool.new()
	st_glass.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_silver: Color = Color(0.88, 0.92, 0.96, 1.0)
	_emit_box_to_st(st_glass, Vector3(0.0, 2.05, -0.18), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.72, 0.72, 0.04), col_silver)
	st_glass.index()
	st_glass.generate_normals()
	st_glass.commit(mesh)
	mesh.surface_set_material(1, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.08, 0.92, false))
	return mesh


func _build_fallback_terminal_canopy() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_body: SurfaceTool = SurfaceTool.new()
	st_body.begin(Mesh.PRIMITIVE_TRIANGLES)

	var col_pillar: Color = Color(0.76, 0.78, 0.82, 1.0)
	var col_teal: Color = Color(0.06, 0.36, 0.40, 1.0)
	var col_orange: Color = Color(0.92, 0.38, 0.10, 1.0)
	var col_roof: Color = Color(0.84, 0.86, 0.88, 1.0)

	# Matches prop_terminal_canopy.glb: 8.0m W x 18.0m L x 5.25m clear headroom, pillars at X=+-3.65m
	for sx: float in [-3.65, 3.65]:
		for sz: float in [-7.5, -2.5, 2.5, 7.5]:
			_emit_box_to_st(st_body, Vector3(sx, 0.35, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.58, 0.70, 0.58), col_pillar)
			_emit_box_to_st(st_body, Vector3(sx, 3.00, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.28, 4.60, 0.28), col_pillar)

	_emit_box_to_st(st_body, Vector3(0.0, 5.85, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(8.0, 0.50, 18.0), col_roof)
	for sx: float in [-3.98, 3.98]:
		_emit_box_to_st(st_body, Vector3(sx, 5.74, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.12, 0.64, 18.04), col_teal)
		_emit_box_to_st(st_body, Vector3(sx, 5.36, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.14, 0.14, 18.08), col_orange)
	for sz: float in [-8.98, 8.98]:
		_emit_box_to_st(st_body, Vector3(0.0, 5.74, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(8.04, 0.64, 0.12), col_teal)
		_emit_box_to_st(st_body, Vector3(0.0, 5.36, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(8.08, 0.14, 0.14), col_orange)

	st_body.index()
	st_body.generate_normals()
	st_body.commit(mesh)
	mesh.surface_set_material(0, _make_simple_mat(Color(1.0, 1.0, 1.0), 0.48, 0.25, false))

	var st_led: SurfaceTool = SurfaceTool.new()
	st_led.begin(Mesh.PRIMITIVE_TRIANGLES)
	for sz: float in [-6.0, 0.0, 6.0]:
		for sx: float in [-1.45, 1.45]:
			_emit_box_to_st(st_led, Vector3(sx, 5.36, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.36, 0.06, 1.65), Color(1.0, 0.96, 0.88, 1.0))
	st_led.index()
	st_led.generate_normals()
	st_led.commit(mesh)
	mesh.surface_set_material(1, _mat_lamp_emissive)
	return mesh


# ==============================================================================
# Winding-Guaranteed Geometry Primitives
# ==============================================================================

func _add_quad_cw_with_collision(
	st: SurfaceTool,
	col_faces: PackedVector3Array,
	a: Vector3, b: Vector3, c: Vector3, d: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2,
	ca: Color, cb: Color, cc: Color, cd: Color,
	expected_normal: Vector3
) -> void:
	# Godot 4 front-face winding is CW: Plane(a, b, c).normal == (a - c).cross(a - b)
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		_push_tri_st(st, a, b, c, ua, ub, uc, ca, cb, cc)
		_push_tri_st(st, a, c, d, ua, uc, ud, ca, cc, cd)
		col_faces.append(a)
		col_faces.append(b)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(d)
	else:
		_push_tri_st(st, a, d, c, ua, ud, uc, ca, cd, cc)
		_push_tri_st(st, a, c, b, ua, uc, ub, ca, cc, cb)
		col_faces.append(a)
		col_faces.append(d)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(b)


func _add_quad_oriented(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3, d: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2,
	ca: Color, cb: Color, cc: Color, cd: Color,
	expected_normal: Vector3
) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		_push_tri_st(st, a, b, c, ua, ub, uc, ca, cb, cc)
		_push_tri_st(st, a, c, d, ua, uc, ud, ca, cc, cd)
	else:
		_push_tri_st(st, a, d, c, ua, ud, uc, ca, cd, cc)
		_push_tri_st(st, a, c, b, ua, uc, ub, ca, cc, cb)


func _add_tri_oriented(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3,
	ca: Color, cb: Color, cc: Color,
	expected_normal: Vector3
) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		_push_tri_st(st, a, b, c, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, ca, cb, cc)
	else:
		_push_tri_st(st, a, c, b, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, ca, cc, cb)


func _append_collision_quad(col_faces: PackedVector3Array, a: Vector3, b: Vector3, c: Vector3, d: Vector3, expected_normal: Vector3) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		col_faces.append(a)
		col_faces.append(b)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(d)
	else:
		col_faces.append(a)
		col_faces.append(d)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(b)


func _push_tri_st(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2,
	ca: Color, cb: Color, cc: Color
) -> void:
	st.set_color(ca)
	st.set_uv(ua)
	st.add_vertex(a)
	st.set_color(cb)
	st.set_uv(ub)
	st.add_vertex(b)
	st.set_color(cc)
	st.set_uv(uc)
	st.add_vertex(c)


func _emit_box_to_st(st: SurfaceTool, center: Vector3, rx: Vector3, uy: Vector3, fz: Vector3, size: Vector3, col: Color) -> void:
	var hx: Vector3 = rx.normalized() * (size.x * 0.5)
	var hy: Vector3 = uy.normalized() * (size.y * 0.5)
	var hz: Vector3 = fz.normalized() * (size.z * 0.5)

	var p000: Vector3 = center - hx - hy - hz
	var p100: Vector3 = center + hx - hy - hz
	var p110: Vector3 = center + hx + hy - hz
	var p010: Vector3 = center - hx + hy - hz
	var p001: Vector3 = center - hx - hy + hz
	var p101: Vector3 = center + hx - hy + hz
	var p111: Vector3 = center + hx + hy + hz
	var p011: Vector3 = center - hx + hy + hz

	var z0: Vector2 = Vector2.ZERO
	_add_quad_oriented(st, p010, p110, p111, p011, z0, z0, z0, z0, col, col, col, col, uy)
	_add_quad_oriented(st, p000, p001, p101, p100, z0, z0, z0, z0, col, col, col, col, -uy)
	_add_quad_oriented(st, p100, p101, p111, p110, z0, z0, z0, z0, col, col, col, col, rx)
	_add_quad_oriented(st, p000, p010, p011, p001, z0, z0, z0, z0, col, col, col, col, -rx)
	_add_quad_oriented(st, p001, p011, p111, p101, z0, z0, z0, z0, col, col, col, col, fz)
	_add_quad_oriented(st, p000, p100, p110, p010, z0, z0, z0, z0, col, col, col, col, -fz)


func _emit_taper_frustum(st: SurfaceTool, y0: float, y1: float, r0: float, r1: float, sides: int, col: Color) -> void:
	for k: int in range(sides):
		var a0: float = TAU * float(k) / float(sides)
		var a1: float = TAU * float(k + 1) / float(sides)
		var b0: Vector3 = Vector3(cos(a0) * r0, y0, sin(a0) * r0)
		var b1: Vector3 = Vector3(cos(a1) * r0, y0, sin(a1) * r0)
		var t0: Vector3 = Vector3(cos(a0) * r1, y1, sin(a0) * r1)
		var t1: Vector3 = Vector3(cos(a1) * r1, y1, sin(a1) * r1)
		var mid_a: float = 0.5 * (a0 + a1)
		var out_n: Vector3 = Vector3(cos(mid_a), 0.25, sin(mid_a)).normalized()
		_add_quad_oriented(st, b0, t0, t1, b1, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, out_n)
