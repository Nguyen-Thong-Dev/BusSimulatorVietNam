class_name SectorStreamer
extends Node3D

# True Async 3-Sector Streaming Engine & Floating-Origin Precision Guard (v0.2.12 — ADR-0008).
# Streams active sector + distance-aware [idx - 1, idx + 1] neighbors (1150/1350m hysteresis, <= 3)
# from baked res://assets/routes_baked/<route_id>/<sector_id>.scn via load_threaded_request
# (sync frame-0 mount on initial sector + procedural SectorBuilder fallback), rebinds MultiMesh
# CPU metadata (BUG-V0111-P1-001) & shared live ShaderMaterials, and guarantees 0 orphan leaks.

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd"); const _SectorBuilder := preload("res://world/map/SectorBuilder.gd")
const _AssetBatcher := preload("res://world/map/SectorAssetBatcher.gd"); const _Horizon25D := preload("res://world/map/Horizon25DBackdrop.gd")
const _LampPools := preload("res://world/map/SectorLampPoolBuilder.gd"); const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd")

const FOCUS_MIN_DIST_SQ: float = 36.0; const NEIGHBOR_PRELOAD_DIST_M: float = 1150.0; const NEIGHBOR_UNLOAD_DIST_M: float = 1350.0; const CROSS_SECTOR_RETIRE_FRAMES: int = 4
const SHADER_TRAFFIC_COUNTDOWN: String = "res://shaders/vn_traffic_countdown.gdshader"; const MAT_COUNTDOWN_NAME: String = "mat_traffic_countdown_live"

var route_world_offset: Vector3 = Vector3.ZERO
var _route_id: String = ""; var _force_procedural: bool = false; var _active_zone_id: String = ""
var _active_sector_id: String = ""; var _active_sector_idx: int = -1; var _active_s_m: float = 0.0; var _has_focus_s: bool = false
var _shadow_mode: String = "high"; var _shadow_tier: String = "high"; var _last_focus_pos: Vector3 = Vector3(INF, INF, INF); var _deferred_mount_sid: String = ""; var _vram_retire_frames: int = 0

var _road_graph: _RoadGraph = _RoadGraph.new(); var _road_mats: _Mats = _Mats.new()
var _sector_builder: _SectorBuilder = _SectorBuilder.new(); var _map_mats: Dictionary = {}

var _sectors_container: Node3D = null; var _lamp_rig: Node3D = null; var _pooled_lamps: Array[OmniLight3D] = []
var _loaded_sectors: Dictionary = {}; var _loaded_order: Array[String] = []; var _pending_loads: Dictionary = {}
var _sector_lamps: Dictionary = {}; var _sector_stats: Dictionary = {}; var _combined_lamps: PackedVector3Array = PackedVector3Array()


func _init() -> void: process_mode = Node.PROCESS_MODE_PAUSABLE
func _ready() -> void: _ensure_containers()
func _exit_tree() -> void: _clear_state(false)

func _process(_delta: float) -> void:
	if _vram_retire_frames > 0:
		_vram_retire_frames -= 1
		if _vram_retire_frames > 0: return
		if not _deferred_mount_sid.is_empty():
			var dsid: String = _deferred_mount_sid; _deferred_mount_sid = ""
			if _is_sector_in_window(dsid) and not _loaded_sectors.has(dsid) and _mount_sector_sync(dsid):
				_request_window_neighbors(_active_sector_idx); _enforce_window_limit(); _rebuild_combined_lamps(); _refresh_pooled_lamps()
			_emit_sector_changed()
	if _pending_loads.is_empty(): return
	var done_ids: Array[String] = []; var fail_ids: Array[String] = []
	for sid_v: Variant in _pending_loads.keys():
		var sid: String = str(sid_v)
		var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(str(_pending_loads[sid]))
		if st == ResourceLoader.THREAD_LOAD_LOADED: done_ids.append(sid)
		elif st == ResourceLoader.THREAD_LOAD_FAILED or st == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE: fail_ids.append(sid)
	var changed: bool = false
	for sid: String in done_ids:
		var path: String = str(_pending_loads[sid]); _pending_loads.erase(sid)
		if not _is_sector_in_window(sid): _drain_pending_load(path); continue
		var res: Resource = ResourceLoader.load_threaded_get(path)
		if (res is PackedScene and _mount_baked_sector_scene(sid, res as PackedScene)) or _mount_procedural_sector(sid): changed = true
	for sid: String in fail_ids:
		var fpath: String = str(_pending_loads[sid]); _pending_loads.erase(sid); _drain_pending_load(fpath)
		if _is_sector_in_window(sid) and _mount_procedural_sector(sid): changed = true
	if changed:
		_enforce_window_limit(); _rebuild_combined_lamps(); _refresh_pooled_lamps(); _emit_sector_changed()

func initialize_route(route_id: String, route_dict: Dictionary = {}, force_procedural: bool = false) -> bool:
	clear_world(); _ensure_containers()
	if not _road_graph.load_route_manifest(route_id, route_dict):
		push_error("SectorStreamer: failed to load format_version=2 manifest for '%s'." % route_id)
		return false
	_route_id = _road_graph.get_route_id(); _force_procedural = force_procedural
	route_world_offset = Vector3.ZERO; _sectors_container.position = Vector3.ZERO
	_road_mats.init_shared_materials()
	_map_mats = _SectorBuilder.create_map_materials(_road_mats)
	if not _map_mats.has("traffic_countdown"): _map_mats["traffic_countdown"] = _build_countdown_material(_road_mats.night_factor)
	if not _map_mats.has("horizon_25d"): _map_mats["horizon_25d"] = _Horizon25D.create_horizon_material(_road_mats.night_factor, _road_mats.wetness)
	if not _map_mats.has("valley_mist"): _map_mats["valley_mist"] = _Horizon25D.create_valley_mist_material(_road_mats.wetness)
	_apply_all_material_uniforms()
	var sids: PackedStringArray = _road_graph.get_sector_ids()
	if sids.is_empty(): clear_world(); return false
	_active_zone_id = _road_graph.get_default_spawn_zone()
	var zinfo: Dictionary = _road_graph.get_zones_info().get(_active_zone_id, {}) as Dictionary
	var init_sid: String = str(zinfo.get("sector_id", sids[0])).strip_edges()
	var init_idx: int = sids.find(init_sid)
	if init_idx < 0: init_idx = 0; init_sid = sids[0]
	_active_sector_idx = init_idx; _active_sector_id = init_sid; _active_s_m = 0.0; _has_focus_s = false
	if not _mount_sector_sync(init_sid):
		push_error("SectorStreamer: failed to mount initial sector '%s'." % init_sid)
		clear_world(); return false
	_request_window_neighbors(init_idx); _rebuild_combined_lamps(); _refresh_pooled_lamps(); _emit_sector_changed()
	return true

func clear_world() -> void: _clear_state(true)

func update_focus_position(world_pos: Vector3, force: bool = false) -> void:
	if _route_id.is_empty() or _road_graph.get_sector_ids().is_empty(): return
	if not force and _last_focus_pos.is_finite() and _last_focus_pos.distance_squared_to(world_pos) < FOCUS_MIN_DIST_SQ: return
	_last_focus_pos = world_pos
	var prog: Dictionary = get_nearest_route_progress(world_pos)
	_active_s_m = float(prog.get("s_m", 0.0)); _has_focus_s = true
	_active_zone_id = str(prog.get("zone_id", _active_zone_id))
	var target_sid: String = str(prog.get("sector_id", ""))
	if target_sid.is_empty(): target_sid = _road_graph.get_active_sector_id_at_s(_active_s_m)
	var target_idx: int = _road_graph.get_sector_index(target_sid)
	if target_idx < 0: target_idx = 0; target_sid = _road_graph.get_sector_ids()[0]
	var switched: bool = (target_idx != _active_sector_idx) or (not _loaded_sectors.has(target_sid))
	_active_sector_idx = target_idx; _active_sector_id = target_sid
	var unloaded: bool = _unload_out_of_window_sectors()
	var changed: bool = unloaded or switched
	var deferred: bool = false
	if not _loaded_sectors.has(target_sid):
		if (unloaded or _vram_retire_frames > 0) and (not _force_procedural) and (not DisplayServer.get_name().to_lower().contains("headless")):
			if unloaded: _vram_retire_frames = CROSS_SECTOR_RETIRE_FRAMES
			_deferred_mount_sid = target_sid; deferred = true; changed = true
		else:
			_deferred_mount_sid = ""; _vram_retire_frames = 0
			if _mount_sector_sync(target_sid): changed = true
	else:
		_deferred_mount_sid = ""; _vram_retire_frames = 0
	if not deferred and _request_window_neighbors(target_idx): changed = true
	if changed: _enforce_window_limit(); _rebuild_combined_lamps(); _emit_sector_changed()
	_refresh_pooled_lamps(); _sync_far_horizon_rings()

func check_and_rebase_origin(focus_pos: Vector3) -> Vector3:
	if not focus_pos.is_finite() or Vector2(focus_pos.x, focus_pos.z).length() <= _GC.ORIGIN_REBASE_THRESHOLD_M: return Vector3.ZERO
	var delta: Vector3 = Vector3(-focus_pos.x, 0.0, -focus_pos.z)
	if _sectors_container != null and is_instance_valid(_sectors_container): _sectors_container.position += delta
	route_world_offset -= delta
	if _last_focus_pos.is_finite(): _last_focus_pos += delta
	_apply_origin_offset_uniforms(); _sync_far_horizon_rings()
	return delta

func reset_world_origin() -> Vector3:
	if route_world_offset.length_squared() <= 1e-8: RenderingServer.global_shader_parameter_set(&"bsvn_world_origin_offset", Vector3.ZERO); return Vector3.ZERO
	var delta: Vector3 = route_world_offset
	if _sectors_container != null and is_instance_valid(_sectors_container): _sectors_container.position = Vector3.ZERO
	route_world_offset = Vector3.ZERO
	if _last_focus_pos.is_finite(): _last_focus_pos += delta
	_apply_origin_offset_uniforms(); _sync_far_horizon_rings()
	return delta

func get_route_world_offset() -> Vector3: return route_world_offset
func get_wetness() -> float: return _road_mats.get_wetness()
func get_draw_distance_mode() -> String: return _road_mats.get_draw_distance_mode()
func get_shadow_quality() -> String: return _shadow_mode
func get_shadow_tier() -> String: return _shadow_tier
func get_zones_info() -> Dictionary: return _road_graph.get_zones_info()
func get_route_total_length() -> float: return _road_graph.get_route_total_length()
func get_loaded_sector_ids() -> PackedStringArray: return PackedStringArray(_loaded_order)
func get_road_graph() -> RefCounted: return _road_graph

static func resolve_effective_shadow_tier(graphics_quality: String, shadow_mode: String) -> String:
	var gq: String = graphics_quality.strip_edges().to_lower(); var sm: String = shadow_mode.strip_edges().to_lower()
	return "low" if (sm == "off" or sm == "low" or gq == "low") else ("medium" if (gq == "medium" or sm == "medium") else "high")
func set_wetness(wet: float) -> void: _road_mats.set_wetness(wet); _apply_all_material_uniforms()
func set_graphics_quality(quality: String) -> void: _road_mats.set_graphics_quality(quality); _apply_all_material_uniforms(); _refresh_selective_shadows(); _refresh_pooled_lamps(); _Sanitizer.apply_foliage_wind_to_tree(_sectors_container, _road_mats.graphics_quality)
func set_shadow_quality(shadow_mode: String) -> void:
	var clean: String = shadow_mode.strip_edges().to_lower()
	_shadow_mode = clean if (clean == "off" or clean == "low" or clean == "medium") else "high"; _refresh_selective_shadows()
func _refresh_selective_shadows() -> void:
	_shadow_tier = resolve_effective_shadow_tier(_road_mats.graphics_quality, _shadow_mode)
	if _sectors_container != null and is_instance_valid(_sectors_container): _apply_selective_shadows_to_tree(_sectors_container)
func _apply_selective_shadows_to_tree(node: Node) -> void:
	if node == null or not is_instance_valid(node): return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.has_meta("bsvn_prop_type"):
			mmi.cast_shadow = _AssetBatcher.resolve_batch_shadow_mode(str(mmi.get_meta("bsvn_prop_type", "")), _shadow_tier, int(mmi.get_meta("bsvn_belt_tier", 1)))
	for ch: Node in node.get_children(): _apply_selective_shadows_to_tree(ch)
func set_draw_distance_mode(mode: String) -> void: _road_mats.set_draw_distance_mode(mode, _sectors_container)
func set_time_lighting_factor(night_val: float) -> void:
	_road_mats.set_time_lighting_factor(night_val, _pooled_lamps)
	_LampPools.set_lamp_pools_visible(_sectors_container, _road_mats.night_factor > _LampPools.LAMP_POOL_NIGHT_THRESHOLD)
	_apply_all_material_uniforms(); _refresh_pooled_lamps()

func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	var xf: Transform3D = _road_graph.get_zone_spawn_transform(zone_id); xf.origin -= route_world_offset; return xf
func get_clear_lane_transform(s_m: float, lateral_m: float = 0.0) -> Transform3D:
	var xf: Transform3D = _road_graph.get_clear_lane_transform(s_m, lateral_m); xf.origin -= route_world_offset; return xf
func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	var res: Dictionary = _road_graph.get_nearest_route_progress(world_pos + route_world_offset)
	var rpos: Vector3 = res.get("road_pos", Vector3.ZERO) as Vector3
	res["route_pos"] = rpos; res["road_pos"] = rpos - route_world_offset; return res
func get_spline_sample_at_s(s_m: float) -> Dictionary:
	var res: Dictionary = _road_graph.get_spline_sample_at_s(s_m)
	var rpos: Vector3 = res.get("pos", Vector3.ZERO) as Vector3
	res["route_pos"] = rpos; res["pos"] = rpos - route_world_offset; return res
func get_sector_node(sector_id: String) -> Node3D:
	var n: Variant = _loaded_sectors.get(sector_id, null)
	return n as Node3D if (n is Node3D and is_instance_valid(n)) else null
func get_active_interact_zones() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for sid: String in _loaded_order:
		for iz: Dictionary in _road_graph.get_sector_interact_zones(sid): out.append(iz)
	return out


func get_world_stats() -> Dictionary:
	var dc: int = 0; var inst: int = 0; var mm: int = 0; var any_baked: bool = false
	for sid: String in _loaded_order:
		var st: Dictionary = _sector_stats.get(sid, {}) as Dictionary
		dc += int(st.get("estimated_world_draw_calls", 0))
		inst += int(st.get("prop_instances", 0))
		mm += int(st.get("prop_multimeshes", 0))
		any_baked = any_baked or bool(st.get("loaded_from_baked_cache", false))
	return {
		"route_id": _route_id, "active_route_id": _route_id, "format_version": _GC.MAP_FORMAT_SECTOR_GRAPH,
		"total_length_m": _road_graph.get_route_total_length(), "active_zone_id": _active_zone_id,
		"active_sector_id": _active_sector_id, "active_sector_idx": _active_sector_idx,
		"total_sectors": _road_graph.get_sector_ids().size(), "loaded_sectors": _loaded_order.size(),
		"loaded_sector_ids": get_loaded_sector_ids(), "pending_sector_loads": _pending_loads.size() + (1 if not _deferred_mount_sid.is_empty() else 0),
		"draw_distance_mode": _road_mats.get_draw_distance_mode(), "loaded_from_baked_cache": any_baked,
		"prop_instances": inst, "prop_multimeshes": mm, "estimated_world_draw_calls": dc,
		"route_world_offset": route_world_offset,
	}


func _mount_sector_sync(sector_id: String) -> bool:
	if _loaded_sectors.has(sector_id): return true
	if _pending_loads.has(sector_id):
		var ppath: String = str(_pending_loads[sector_id]); _pending_loads.erase(sector_id); _drain_pending_load(ppath)
	var bp: String = str(_road_graph.get_sector_meta(sector_id).get("baked_path", "")).strip_edges()
	if not _force_procedural and not bp.is_empty() and ResourceLoader.exists(bp):
		var res: Resource = ResourceLoader.load(bp, "PackedScene")
		if res is PackedScene and _mount_baked_sector_scene(sector_id, res as PackedScene): return true
	return _mount_procedural_sector(sector_id)

func _mount_baked_sector_scene(sector_id: String, packed: PackedScene) -> bool:
	var inst: Node = packed.instantiate()
	if not (inst is Node3D):
		if inst != null: inst.free()
		return false
	var snode: Node3D = inst as Node3D
	snode.name = "Sector_%s" % sector_id; snode.process_mode = Node.PROCESS_MODE_PAUSABLE
	_sectors_container.add_child(snode); _rebind_sector_tree(snode)
	_Mats.apply_draw_distance_to_tree(snode, _road_mats.draw_distance_scale); _apply_selective_shadows_to_tree(snode); _Sanitizer.apply_foliage_wind_to_tree(snode, _road_mats.graphics_quality)
	_LampPools.set_lamp_pools_visible(snode, _road_mats.night_factor > _LampPools.LAMP_POOL_NIGHT_THRESHOLD)
	var raw_st: Variant = snode.get_meta("bsvn_build_stats", {})
	var st: Dictionary = (raw_st as Dictionary).duplicate(true) if raw_st is Dictionary else {}
	st["loaded_from_baked_cache"] = true; _register_sector(sector_id, snode, st); _sync_far_horizon_rings(); return true

func _mount_procedural_sector(sector_id: String) -> bool:
	if _loaded_sectors.has(sector_id): return true
	var sdata: Dictionary = _road_graph.load_sector_json(sector_id)
	if sdata.is_empty(): return false
	var snode: Node3D = _sector_builder.build_sector(_road_graph, sector_id, sdata, _road_mats, _map_mats)
	if snode == null: return false
	_sectors_container.add_child(snode); _rebind_countdown_subtree(snode)
	_Mats.apply_draw_distance_to_tree(snode, _road_mats.draw_distance_scale); _apply_selective_shadows_to_tree(snode); _Sanitizer.apply_foliage_wind_to_tree(snode, _road_mats.graphics_quality)
	_LampPools.set_lamp_pools_visible(snode, _road_mats.night_factor > _LampPools.LAMP_POOL_NIGHT_THRESHOLD)
	var st: Dictionary = (snode.get_meta("bsvn_build_stats", {}) as Dictionary).duplicate(true)
	st["loaded_from_baked_cache"] = false; _register_sector(sector_id, snode, st); _sync_far_horizon_rings(); return true

func _register_sector(sector_id: String, snode: Node3D, stats: Dictionary) -> void:
	_loaded_sectors[sector_id] = snode
	if not _loaded_order.has(sector_id): _loaded_order.append(sector_id)
	_sector_stats[sector_id] = stats
	var rl: Variant = snode.get_meta("bsvn_lamp_positions", PackedVector3Array())
	_sector_lamps[sector_id] = (rl as PackedVector3Array).duplicate() if rl is PackedVector3Array else PackedVector3Array()

func _request_window_neighbors(center_idx: int) -> bool:
	var sids: PackedStringArray = _road_graph.get_sector_ids(); var mounted: bool = false
	for off: int in [-1, 1]:
		var ni: int = center_idx + off
		if ni < 0 or ni >= sids.size(): continue
		var sid: String = sids[ni]
		if _loaded_sectors.has(sid) or _pending_loads.has(sid) or not _is_sector_in_window(sid, true): continue
		var bp: String = str(_road_graph.get_sector_meta(sid).get("baked_path", "")).strip_edges()
		if not _force_procedural and not bp.is_empty() and ResourceLoader.exists(bp):
			if ResourceLoader.load_threaded_request(bp, "PackedScene") == OK:
				_pending_loads[sid] = bp; continue
		if _mount_procedural_sector(sid): mounted = true
	return mounted

func _is_sector_in_window(sector_id: String, for_preload: bool = false) -> bool:
	var idx: int = _road_graph.get_sector_index(sector_id)
	if idx < 0: return false
	if idx == _active_sector_idx: return true
	if abs(idx - _active_sector_idx) > 1: return false
	if not _has_focus_s: return true
	var meta: Dictionary = _road_graph.get_sector_meta(_active_sector_id)
	var s0: float = float(meta.get("s_start_m", 0.0)); var s1: float = float(meta.get("s_end_m", 0.0))
	if s1 <= s0: return true
	var lim: float = NEIGHBOR_PRELOAD_DIST_M if for_preload else NEIGHBOR_UNLOAD_DIST_M
	return ((_active_s_m - s0) <= lim) if idx < _active_sector_idx else ((s1 - _active_s_m) <= lim)

func _unload_out_of_window_sectors() -> bool:
	var unloaded: bool = false
	for sid: String in _loaded_order.duplicate():
		if not _is_sector_in_window(sid): _free_sector(sid); unloaded = true
	for sid_v: Variant in _pending_loads.keys().duplicate():
		var sid: String = str(sid_v)
		if not _is_sector_in_window(sid):
			var ppath: String = str(_pending_loads[sid]); _pending_loads.erase(sid); _drain_pending_load(ppath)
	return unloaded

static func _drain_pending_load(path: String) -> void:
	if path.is_empty(): return
	var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(path)
	if st == ResourceLoader.THREAD_LOAD_LOADED or st == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		var _discarded: Resource = ResourceLoader.load_threaded_get(path); _discarded = null

func _enforce_window_limit() -> void:
	while _loaded_order.size() > _GC.SECTOR_MAX_LOADED_WINDOW:
		var furthest: String = ""; var worst: int = -1
		for sid: String in _loaded_order:
			var d: int = abs(_road_graph.get_sector_index(sid) - _active_sector_idx)
			if d > worst: worst = d; furthest = sid
		if furthest.is_empty(): break
		_free_sector(furthest)

func _free_sector(sector_id: String) -> void:
	if _loaded_sectors.has(sector_id):
		var n: Node3D = _loaded_sectors[sector_id] as Node3D
		if n != null and is_instance_valid(n):
			if n.get_parent() != null: n.get_parent().remove_child(n)
			n.free()
		_loaded_sectors.erase(sector_id)
	_loaded_order.erase(sector_id); _sector_lamps.erase(sector_id); _sector_stats.erase(sector_id)


func _rebind_sector_tree(node: Node) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.has_meta("bsvn_mat_key") and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var mk: String = str(mi.get_meta("bsvn_mat_key"))
			var lm: Material = (_map_mats[mk] as Material) if _map_mats.has(mk) else _road_mats.get_material_by_key(mk)
			if lm != null: mi.mesh.surface_set_material(0, lm)
		_rebind_countdown_on_node(mi)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null:
			_restore_multimesh_meta(mmi)
			var pt: String = str(mmi.get_meta("bsvn_prop_type", ""))
			if (pt == "street_lamp" or pt.contains("utility_pole") or pt.contains("median_lamp") or pt.contains("lamp_") or pt.contains("highmast_floodlight")) and mmi.multimesh.mesh != null:
				_road_mats.bind_lamp_emissive_to_prop_mesh(mmi.multimesh.mesh)
			_rebind_countdown_on_node(mmi)
	for ch: Node in node.get_children():
		_rebind_sector_tree(ch)

func _restore_multimesh_meta(mmi: MultiMeshInstance3D) -> void:
	var mm: MultiMesh = mmi.multimesh
	var cnt: int = mm.instance_count
	if cnt > 0:
		var stride: int = 12 + (4 if mm.use_colors else 0) + (4 if mm.use_custom_data else 0)
		if mmi.has_meta("bsvn_mm_buffer"):
			var rb: Variant = mmi.get_meta("bsvn_mm_buffer")
			if rb is PackedFloat32Array:
				var buf: PackedFloat32Array = rb as PackedFloat32Array
				if buf.size() == cnt * stride:
					mm.buffer = buf
				elif stride > 12 and buf.size() == cnt * 12:
					for i: int in range(cnt):
						var o: int = i * 12
						var b: Basis = Basis(Vector3(buf[o], buf[o + 4], buf[o + 8]), Vector3(buf[o + 1], buf[o + 5], buf[o + 9]), Vector3(buf[o + 2], buf[o + 6], buf[o + 10]))
						mm.set_instance_transform(i, Transform3D(b, Vector3(buf[o + 3], buf[o + 7], buf[o + 11])))
		if mm.use_colors and mmi.has_meta("bsvn_mm_colors"):
			var rc: Variant = mmi.get_meta("bsvn_mm_colors")
			if rc is PackedColorArray and (rc as PackedColorArray).size() == cnt:
				var cols: PackedColorArray = rc as PackedColorArray
				for i: int in range(cnt): mm.set_instance_color(i, cols[i])
			elif rc is PackedFloat32Array and (rc as PackedFloat32Array).size() == cnt * 4:
				var cf: PackedFloat32Array = rc as PackedFloat32Array
				for i: int in range(cnt): mm.set_instance_color(i, Color(cf[i * 4], cf[i * 4 + 1], cf[i * 4 + 2], cf[i * 4 + 3]))
		if mm.use_custom_data and mmi.has_meta("bsvn_mm_custom"):
			var rd: Variant = mmi.get_meta("bsvn_mm_custom")
			if rd is PackedFloat32Array and (rd as PackedFloat32Array).size() == cnt * 4:
				var df: PackedFloat32Array = rd as PackedFloat32Array
				for i: int in range(cnt): mm.set_instance_custom_data(i, Color(df[i * 4], df[i * 4 + 1], df[i * 4 + 2], df[i * 4 + 3]))
			elif rd is PackedColorArray and (rd as PackedColorArray).size() == cnt:
				var dc: PackedColorArray = rd as PackedColorArray
				for i: int in range(cnt): mm.set_instance_custom_data(i, dc[i])
	if mmi.has_meta("bsvn_mm_aabb") and mmi.get_meta("bsvn_mm_aabb") is AABB:
		mm.custom_aabb = mmi.get_meta("bsvn_mm_aabb") as AABB

func _rebind_countdown_subtree(node: Node) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D; var mk: String = str(mi.get_meta("bsvn_mat_key", ""))
		if (mk == "horizon_25d" or mk == "valley_mist") and _map_mats.has(mk) and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			mi.mesh.surface_set_material(0, _map_mats[mk] as Material)
		_rebind_countdown_on_node(mi)
	elif node is MultiMeshInstance3D: _rebind_countdown_on_node(node)
	for ch: Node in node.get_children(): _rebind_countdown_subtree(ch)

func _rebind_countdown_on_node(node: Node) -> void:
	var cd: Material = _map_mats.get("traffic_countdown", null) as Material
	if cd == null: return
	var mi: MeshInstance3D = node as MeshInstance3D if node is MeshInstance3D else null
	var mesh: Mesh = mi.mesh if mi != null else ((node as MultiMeshInstance3D).multimesh.mesh if (node is MultiMeshInstance3D and (node as MultiMeshInstance3D).multimesh != null) else null)
	if mi != null and mi.material_override != null and mi.material_override.resource_name == MAT_COUNTDOWN_NAME:
		mi.material_override = cd
	if mesh == null or mesh.get_surface_count() <= 0: return
	var matched: bool = false
	for si: int in range(mesh.get_surface_count()):
		var sm: Material = mesh.surface_get_material(si)
		var om: Material = mi.get_surface_override_material(si) if mi != null else null
		if (sm != null and sm.resource_name == MAT_COUNTDOWN_NAME) or (om != null and om.resource_name == MAT_COUNTDOWN_NAME):
			mesh.surface_set_material(si, cd); matched = true
			if om != null and mi != null: mi.set_surface_override_material(si, cd)
	if not matched and bool(node.get_meta("bsvn_countdown_mat", false)):
		var tsi: int = 0 if mesh.get_surface_count() == 1 else mesh.get_surface_count() - 1
		for si: int in range(mesh.get_surface_count()):
			var sm: Material = mesh.surface_get_material(si)
			if (sm != null and sm.resource_name.to_lower().contains("countdown")) or mesh.surface_get_name(si).to_lower().contains("countdown"):
				tsi = si; break
		mesh.surface_set_material(tsi, cd)
		if mi != null and mi.get_surface_override_material(tsi) != null: mi.set_surface_override_material(tsi, cd)

static func _build_countdown_material(night_val: float) -> Material:
	if not ResourceLoader.exists(SHADER_TRAFFIC_COUNTDOWN): return null
	var sh: Resource = ResourceLoader.load(SHADER_TRAFFIC_COUNTDOWN)
	if not (sh is Shader): return null
	var sm: ShaderMaterial = ShaderMaterial.new(); sm.shader = sh as Shader
	sm.resource_name = MAT_COUNTDOWN_NAME
	sm.set_shader_parameter("night_factor", clampf(night_val, 0.0, 1.0))
	return sm

func _apply_all_material_uniforms() -> void:
	var t4l: Material = _map_mats.get("terrain_4l", null) as Material
	if t4l is ShaderMaterial:
		(t4l as ShaderMaterial).set_shader_parameter("wetness", _road_mats.wetness); (t4l as ShaderMaterial).set_shader_parameter("quality_tier", _road_mats.quality_tier)
	var rw: Material = _map_mats.get("river_water", null) as Material
	if rw is ShaderMaterial:
		(rw as ShaderMaterial).set_shader_parameter("wetness", _road_mats.wetness); (rw as ShaderMaterial).set_shader_parameter("night_factor", _road_mats.night_factor); (rw as ShaderMaterial).set_shader_parameter("quality_tier", _road_mats.quality_tier)
	var cd: Material = _map_mats.get("traffic_countdown", null) as Material
	if cd is ShaderMaterial: (cd as ShaderMaterial).set_shader_parameter("night_factor", _road_mats.night_factor)
	var hz: Material = _map_mats.get("horizon_25d", null) as Material
	if hz is ShaderMaterial:
		var hsm: ShaderMaterial = hz as ShaderMaterial; var nf: float = _road_mats.night_factor
		var sf: float = _Horizon25D.compute_sunset_factor(nf)
		hsm.set_shader_parameter("night_factor", nf); hsm.set_shader_parameter("sunset_factor", sf); hsm.set_shader_parameter("wetness", _road_mats.wetness)
		_Horizon25D.sync_horizon_sky_fog(hsm, self)
	var vm: Material = _map_mats.get("valley_mist", null) as Material
	if vm is ShaderMaterial: (vm as ShaderMaterial).set_shader_parameter("wetness", _road_mats.wetness)
	_apply_origin_offset_uniforms()

func _apply_origin_offset_uniforms() -> void:
	RenderingServer.global_shader_parameter_set(&"bsvn_world_origin_offset", route_world_offset)
	_road_mats.set_world_origin_offset(route_world_offset)
	for k: String in ["terrain_4l", "river_water", "horizon_25d"]:
		var m: Material = _map_mats.get(k, null) as Material
		if m is ShaderMaterial:
			(m as ShaderMaterial).set_shader_parameter("world_origin_offset", route_world_offset)

func _rebuild_combined_lamps() -> void:
	_combined_lamps = PackedVector3Array()
	for sid: String in _loaded_order:
		for p: Vector3 in (_sector_lamps.get(sid, PackedVector3Array()) as PackedVector3Array):
			_combined_lamps.append(p)

func _sync_far_horizon_rings() -> void:
	var fp: Vector3 = (_last_focus_pos + route_world_offset) if _last_focus_pos.is_finite() else Vector3.ZERO
	var has_active: bool = not _active_sector_id.is_empty() and _loaded_sectors.has(_active_sector_id)
	for sid: String in _loaded_order:
		var sn: Node3D = _loaded_sectors.get(sid, null) as Node3D
		if sn == null or not is_instance_valid(sn): continue
		var hz: Node3D = sn.get_node_or_null("Horizon25DBackdrop") as Node3D
		if hz != null:
			var is_act: bool = (sid == _active_sector_id) if has_active else (sid == _loaded_order[0])
			hz.visible = is_act
			if is_act:
				var ring: Node3D = hz.get_node_or_null("HorizonFarRing360") as Node3D
				if ring != null: ring.position = Vector3(fp.x, maxf(0.0, fp.y - 75.0), fp.z)

func _refresh_pooled_lamps() -> void:
	var fp: Vector3 = (_last_focus_pos + route_world_offset) if _last_focus_pos.is_finite() else Vector3.ZERO
	_AssetBatcher.update_pooled_lamps(_pooled_lamps, _combined_lamps, fp, _road_mats.night_factor, -1.0, _road_mats.graphics_quality)

func _emit_sector_changed() -> void:
	_sync_far_horizon_rings()
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb != null and eb.has_signal("world_sector_changed"):
		eb.emit_signal("world_sector_changed", _route_id, _active_sector_id, get_loaded_sector_ids())

func _ensure_containers() -> void:
	if _sectors_container == null or not is_instance_valid(_sectors_container):
		_sectors_container = Node3D.new(); _sectors_container.name = "SectorsContainer"
		_sectors_container.process_mode = Node.PROCESS_MODE_PAUSABLE
		add_child(_sectors_container)
	if _lamp_rig == null or not is_instance_valid(_lamp_rig):
		_lamp_rig = Node3D.new(); _lamp_rig.name = "PooledLampRig"
		_lamp_rig.process_mode = Node.PROCESS_MODE_PAUSABLE
		_sectors_container.add_child(_lamp_rig)
		_pooled_lamps = _AssetBatcher.create_pooled_lamps(_lamp_rig, _AssetBatcher.MAX_POOLED_NIGHT_LAMPS)

func _clear_state(free_nodes: bool) -> void:
	if free_nodes:
		for sid: String in _loaded_order.duplicate():
			_free_sector(sid)
		if _sectors_container != null and is_instance_valid(_sectors_container):
			_sectors_container.position = Vector3.ZERO
	else:
		_loaded_sectors.clear(); _loaded_order.clear(); _pooled_lamps.clear()
		_sectors_container = null; _lamp_rig = null
	for sid_v: Variant in _pending_loads.keys().duplicate():
		_drain_pending_load(str(_pending_loads[sid_v]))
	_pending_loads.clear(); _sector_lamps.clear(); _sector_stats.clear()
	_combined_lamps = PackedVector3Array(); _map_mats.clear()
	_road_mats.clear_materials(); _road_graph.clear()
	_route_id = ""; _active_sector_id = ""; _active_sector_idx = -1; _active_zone_id = ""; _active_s_m = 0.0; _has_focus_s = false
	_last_focus_pos = Vector3(INF, INF, INF); route_world_offset = Vector3.ZERO; _deferred_mount_sid = ""; _vram_retire_frames = 0
	RenderingServer.global_shader_parameter_set(&"bsvn_world_origin_offset", Vector3.ZERO)
