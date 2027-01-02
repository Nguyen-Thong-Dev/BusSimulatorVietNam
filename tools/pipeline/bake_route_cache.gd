extends SceneTree

# Offline Pre-Baked Route Cache Generator (v0.1.11 + v0.2.0 Multi-Sector ADR-0008)
# Supports:
#   - Legacy format_version == 1 (default: rt00_test_corridor -> res://assets/routes_baked/rt00_test_corridor.scn)
#   - Multi-sector format_version == 2 (e.g. -- --route rt01_saigon_dalat -> res://assets/routes_baked/<route>/<sector>.scn)
# Enforces BUG-V0111-P1-001 MultiMesh CPU metadata audit, disk roundtrip reload, and 0 orphan leaks.

const _MatsScript := preload("res://world/road/RoadMaterialsFactory.gd")
const _RoadGraphScript := preload("res://world/map/RoadGraph.gd")
const _SectorBuilderScript := preload("res://world/map/SectorBuilder.gd")

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const MIN_LEGACY_MM_COUNT: int = 40
const MIN_SECTOR_MM_COUNT: int = 10
const VRAM_SINGLE_WARN_MB: float = 44.0
const VRAM_SINGLE_FAIL_MB: float = 50.0
const VRAM_PAIR_WARN_MB: float = 48.0
const VRAM_PAIR_FAIL_MB: float = 54.0


func _initialize() -> void:
	call_deferred("_run_bake")


func _parse_route_id_arg() -> String:
	for args_arr: PackedStringArray in [OS.get_cmdline_user_args(), OS.get_cmdline_args()]:
		for i: int in range(args_arr.size()):
			var tok: String = args_arr[i].strip_edges()
			if tok == "--route" and i + 1 < args_arr.size():
				var val: String = args_arr[i + 1].strip_edges()
				if not val.is_empty(): return val
			elif tok.begins_with("--route="):
				var val: String = tok.substr("--route=".length()).strip_edges()
				if not val.is_empty(): return val
	return DEFAULT_ROUTE_ID


func _resolve_route_dict(route_id: String) -> Dictionary:
	var dc: Node = root.get_node_or_null("DataCatalog")
	if dc != null:
		for m: String in ["load_route_detail", "get_route_by_id"]:
			if dc.has_method(m):
				var res: Variant = dc.call(m, route_id)
				if res is Dictionary and not (res as Dictionary).is_empty(): return res as Dictionary
	for path: String in ["res://data/routes/%s/route_manifest.json" % route_id, "res://data/routes/%s.json" % route_id]:
		if FileAccess.file_exists(path):
			var f: FileAccess = FileAccess.open(path, FileAccess.READ)
			if f != null:
				var parsed: Variant = JSON.parse_string(f.get_as_text())
				f.close()
				if parsed is Dictionary: return parsed as Dictionary
	return {}


func _set_owner_recursive(node: Node, root_owner: Node) -> int:
	var count: int = 0
	for child: Node in node.get_children():
		if not child.scene_file_path.is_empty(): child.scene_file_path = ""
		child.owner = root_owner
		count += 1 + _set_owner_recursive(child, root_owner)
	return count


func _new_mm_audit() -> Dictionary:
	return {"mm_count": 0, "valid_mm_count": 0, "total_non_zero_floats": 0, "failures": []}


func _audit_multimeshes_recursive(node: Node, audit: Dictionary) -> void:
	if node == null: return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		audit["mm_count"] = int(audit["mm_count"]) + 1
		var mm: MultiMesh = mmi.multimesh
		var fail_reasons: Array[String] = []
		if mm == null or mm.instance_count <= 0 or mm.mesh == null:
			fail_reasons.append("null_or_empty_multimesh")
		else:
			if not mmi.has_meta("bsvn_mm_buffer"): fail_reasons.append("missing_bsvn_mm_buffer")
			else:
				var raw_buf: Variant = mmi.get_meta("bsvn_mm_buffer")
				if not (raw_buf is PackedFloat32Array): fail_reasons.append("bad_buffer_type")
				else:
					var buf: PackedFloat32Array = raw_buf as PackedFloat32Array
					var expected_floats: int = mm.instance_count * 12
					if buf.size() != expected_floats: fail_reasons.append("buf_size=%d!=%d" % [buf.size(), expected_floats])
					var non_zero: int = 0
					for fv: float in buf:
						if absf(fv) > 1e-6: non_zero += 1
					audit["total_non_zero_floats"] = int(audit["total_non_zero_floats"]) + non_zero
					if non_zero < mm.instance_count * 3: fail_reasons.append("non_zero=%d<%d" % [non_zero, mm.instance_count * 3])
			if not mmi.has_meta("bsvn_mm_aabb"): fail_reasons.append("missing_bsvn_mm_aabb")
			else:
				var raw_aabb: Variant = mmi.get_meta("bsvn_mm_aabb")
				if not (raw_aabb is AABB): fail_reasons.append("bad_aabb_type")
				elif (raw_aabb as AABB).size.length() <= 0.5: fail_reasons.append("aabb_len=%.3f<=0.5" % (raw_aabb as AABB).size.length())
		if fail_reasons.is_empty(): audit["valid_mm_count"] = int(audit["valid_mm_count"]) + 1
		else: (audit["failures"] as Array).append("%s:%s" % [mmi.name, ",".join(fail_reasons)])
	for child: Node in node.get_children():
		_audit_multimeshes_recursive(child, audit)


func _roundtrip_verify_scn(out_path: String) -> Dictionary:
	var audit: Dictionary = _new_mm_audit()
	var reloaded_ps: PackedScene = ResourceLoader.load(out_path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if reloaded_ps != null:
		var reloaded_root: Node = reloaded_ps.instantiate()
		if reloaded_root != null:
			_audit_multimeshes_recursive(reloaded_root, audit)
			reloaded_root.free()
	reloaded_ps = null
	var file_bytes: int = 0
	var f_check: FileAccess = FileAccess.open(out_path, FileAccess.READ)
	if f_check != null:
		file_bytes = int(f_check.get_length())
		f_check.close()
	audit["file_bytes"] = file_bytes
	return audit


func _cleanup_road_builder(rb: RoadBuilder) -> void:
	if rb == null or not is_instance_valid(rb): return
	rb.clear_route()
	if rb.get_parent() != null: rb.get_parent().remove_child(rb)
	rb.free()


static func _record_vram_tex(tex: Texture2D, tex_map: Dictionary) -> void:
	if tex == null: return
	var p: String = tex.resource_path
	if p.begins_with("uid://"):
		var uid_id: int = ResourceUID.text_to_id(p)
		if ResourceUID.has_id(uid_id): p = ResourceUID.get_id_path(uid_id)
	if p.is_empty() or tex_map.has(p) or not (p.begins_with("res://assets/world_vn/textures/") or p.begins_with("res://assets/models/traffic/")): return
	var w: int = tex.get_width(); var h: int = tex.get_height()
	if w > 0 and h > 0: tex_map[p] = float(w) * float(h) * 1.333333 / 1048576.0


static func _collect_material_vram(mat: Material, tex_map: Dictionary, seen_mats: Dictionary) -> void:
	if mat == null: return
	var mid: int = mat.get_instance_id()
	if seen_mats.has(mid): return
	seen_mats[mid] = true
	if mat is BaseMaterial3D:
		var bm: BaseMaterial3D = mat as BaseMaterial3D
		for tp: int in range(BaseMaterial3D.TEXTURE_MAX): _record_vram_tex(bm.get_texture(tp as BaseMaterial3D.TextureParam), tex_map)
	elif mat is ShaderMaterial:
		var sm: ShaderMaterial = mat as ShaderMaterial
		if sm.shader != null:
			for u_v: Variant in sm.shader.get_shader_uniform_list():
				var uname: String = str((u_v as Dictionary).get("name", "")) if u_v is Dictionary else ""
				if not uname.is_empty():
					var uval: Variant = sm.get_shader_parameter(uname)
					if uval is Texture2D: _record_vram_tex(uval as Texture2D, tex_map)
	if mat.next_pass != null: _collect_material_vram(mat.next_pass, tex_map, seen_mats)


static func _collect_sector_vram_recursive(node: Node, tex_map: Dictionary, seen_mats: Dictionary) -> void:
	if node == null: return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		_collect_material_vram(mi.material_override, tex_map, seen_mats); _collect_material_vram(mi.material_overlay, tex_map, seen_mats)
		if mi.mesh != null:
			for si: int in range(mi.mesh.get_surface_count()):
				_collect_material_vram(mi.get_surface_override_material(si), tex_map, seen_mats)
				_collect_material_vram(mi.mesh.surface_get_material(si), tex_map, seen_mats)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		_collect_material_vram(mmi.material_override, tex_map, seen_mats); _collect_material_vram(mmi.material_overlay, tex_map, seen_mats)
		if mmi.multimesh != null and mmi.multimesh.mesh != null:
			for si: int in range(mmi.multimesh.mesh.get_surface_count()): _collect_material_vram(mmi.multimesh.mesh.surface_get_material(si), tex_map, seen_mats)
	for child: Node in node.get_children(): _collect_sector_vram_recursive(child, tex_map, seen_mats)


static func _sum_vram_mb(tex_map: Dictionary) -> float:
	var total: float = 0.0
	for v: Variant in tex_map.values(): total += float(v)
	return total


static func _log_vram_entry(kind_lbl: String, key: String, tmap: Dictionary, warn_mb: float, fail_mb: float) -> void:
	var mb: float = _sum_vram_mb(tmap); var st: String = "FAIL" if mb > fail_mb else ("WARN" if mb > warn_mb else "OK")
	print("  [BAKE_VRAM] %s=%s textures=%d est_vram_mb=%.2f status=%s" % [kind_lbl, key, tmap.size(), mb, st])
	if mb > fail_mb: print("  [BAKE_VRAM_EXCEED] %s=%s est_vram_mb=%.2f > %.1f MB hard cap (%d textures)" % [kind_lbl, key, mb, fail_mb, tmap.size()])
	elif mb > warn_mb: print("  [BAKE_VRAM_WARN] %s=%s est_vram_mb=%.2f > %.1f MB soft cap (%d textures)" % [kind_lbl, key, mb, warn_mb, tmap.size()])


static func _print_vram_summary(sector_ids: PackedStringArray, sector_tex_maps: Dictionary) -> void:
	print("=== [BAKE_VRAM] PER-SECTOR & ADJACENT-PAIR TEXTURE VRAM FOOTPRINT ===")
	var route_union: Dictionary = {}
	for sid: String in sector_ids:
		var tmap: Dictionary = sector_tex_maps.get(sid, {}) as Dictionary
		_log_vram_entry("sector", sid, tmap, VRAM_SINGLE_WARN_MB, VRAM_SINGLE_FAIL_MB)
		for k: Variant in tmap.keys(): route_union[k] = tmap[k]
	for i: int in range(sector_ids.size() - 1):
		var sa: String = sector_ids[i]; var sb: String = sector_ids[i + 1]
		var pair_map: Dictionary = (sector_tex_maps.get(sa, {}) as Dictionary).duplicate()
		var map_b: Dictionary = sector_tex_maps.get(sb, {}) as Dictionary
		for k: Variant in map_b.keys(): pair_map[k] = map_b[k]
		_log_vram_entry("pair", "%s+%s" % [sa, sb], pair_map, VRAM_PAIR_WARN_MB, VRAM_PAIR_FAIL_MB)
	print("  [BAKE_VRAM] route_union textures=%d est_vram_mb=%.2f" % [route_union.size(), _sum_vram_mb(route_union)])


func _run_bake() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	await process_frame

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var route_id: String = _parse_route_id_arg()
	var route_dict: Dictionary = _resolve_route_dict(route_id)
	var raw_sec: Variant = route_dict.get("sectors", [])
	var is_sector_route: bool = (
		int(route_dict.get("format_version", GameConstants.MAP_FORMAT_LEGACY_LOOP)) >= GameConstants.MAP_FORMAT_SECTOR_GRAPH
		or (raw_sec is Array and not (raw_sec as Array).is_empty())
	)

	if is_sector_route:
		await _bake_sector_route(route_id, route_dict, t_start_ms, orphans_before)
	else:
		await _bake_legacy_route(route_id, t_start_ms, orphans_before)


func _bake_sector_route(route_id: String, route_dict: Dictionary, t_start_ms: int, orphans_before: int) -> void:
	print("=== BSVN MULTI-SECTOR ROUTE CACHE PIPELINE (%s, format_version=2) ===" % route_id)
	var road_graph: _RoadGraphScript = _RoadGraphScript.new()
	if not road_graph.load_route_manifest(route_id, route_dict):
		push_error("bake_route_cache: RoadGraph.load_route_manifest('%s') failed." % route_id)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	var sector_ids: PackedStringArray = road_graph.get_sector_ids()
	if sector_ids.is_empty():
		push_error("bake_route_cache: route '%s' defines 0 sectors." % route_id)
		road_graph.clear()
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	var road_mats: _MatsScript = _MatsScript.new()
	road_mats.init_shared_materials()
	var map_mats: Dictionary = _SectorBuilderScript.create_map_materials(road_mats)
	var sector_builder: _SectorBuilderScript = _SectorBuilderScript.new()

	var passed: int = 0
	var failed: int = 0
	var sector_tex_maps: Dictionary = {}
	for sector_id: String in sector_ids:
		var tex_map: Dictionary = {}
		var ok: bool = _bake_single_sector(route_id, sector_id, road_graph, sector_builder, road_mats, map_mats, tex_map)
		sector_tex_maps[sector_id] = tex_map
		if ok:
			passed += 1
		else:
			failed += 1
	_print_vram_summary(sector_ids, sector_tex_maps)
	sector_tex_maps.clear()

	road_mats.clear_materials()
	map_mats.clear()
	road_graph.clear()
	sector_builder = null
	road_mats = null
	road_graph = null

	await process_frame
	await process_frame

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = maxi(0, orphans_after - orphans_before)
	var total_ms: int = Time.get_ticks_msec() - t_start_ms
	print("  route_sectors      : %d/%d baked | total_ms=%d | orphan_delta=%d" % [passed, sector_ids.size(), total_ms, orphan_delta])

	if failed > 0 or passed != sector_ids.size() or orphan_delta != 0:
		push_error("bake_route_cache: sector bake failed (passed=%d/%d, orphan_delta=%d)." % [passed, sector_ids.size(), orphan_delta])
		print("=== BSVN BAKE SUMMARY: PASSED=%d FAILED=%d ===" % [passed, maxi(failed, 1)])
		quit(1)
		return

	print("=== BSVN BAKE SUMMARY: PASSED=%d FAILED=0 ===" % passed)
	quit(0)


func _bake_single_sector(
	route_id: String, sector_id: String, road_graph: _RoadGraphScript,
	sector_builder: _SectorBuilderScript, road_mats: _MatsScript, map_mats: Dictionary,
	out_tex_map: Dictionary = {}
) -> bool:
	var sec_meta: Dictionary = road_graph.get_sector_meta(sector_id)
	var sec_data: Dictionary = road_graph.load_sector_json(sector_id)
	if sec_data.is_empty():
		push_error("bake_route_cache: failed to load sector JSON for '%s'." % sector_id)
		return false

	var out_path: String = str(sec_meta.get("baked_path", "")).strip_edges()
	if out_path.is_empty():
		out_path = "%s/%s/%s.scn" % [GameConstants.BAKED_ROUTE_CACHE_DIR, route_id, sector_id]
	var out_dir_abs: String = ProjectSettings.globalize_path(out_path.get_base_dir())

	var t_build: int = Time.get_ticks_msec()
	var sector_root: Node3D = sector_builder.build_sector(road_graph, sector_id, sec_data, road_mats, map_mats)
	var build_ms: int = Time.get_ticks_msec() - t_build
	if sector_root == null or not is_instance_valid(sector_root):
		push_error("bake_route_cache: SectorBuilder.build_sector('%s') returned null." % sector_id)
		return false

	root.add_child(sector_root)
	sector_root.owner = null
	var descendant_nodes: int = _set_owner_recursive(sector_root, sector_root)
	var stats: Dictionary = sector_root.get_meta("bsvn_build_stats", {}) as Dictionary

	var pre_audit: Dictionary = _new_mm_audit()
	_audit_multimeshes_recursive(sector_root, pre_audit)
	var pre_cnt: int = int(pre_audit["mm_count"])
	var pre_ok: int = int(pre_audit["valid_mm_count"])
	if pre_cnt < MIN_SECTOR_MM_COUNT or pre_ok != pre_cnt or not (pre_audit["failures"] as Array).is_empty():
		push_error(
			"bake_route_cache: sector '%s' MultiMesh pre-pack audit failed (valid=%d/%d, min=%d, failures=%s)."
			% [sector_id, pre_ok, pre_cnt, MIN_SECTOR_MM_COUNT, str(pre_audit["failures"])]
		)
		root.remove_child(sector_root)
		sector_root.free()
		return false

	var seen_mats: Dictionary = {}
	_collect_sector_vram_recursive(sector_root, out_tex_map, seen_mats)
	seen_mats.clear()

	var packed: PackedScene = PackedScene.new()
	var pack_err: Error = packed.pack(sector_root)
	root.remove_child(sector_root)
	sector_root.free()
	sector_root = null
	if pack_err != OK:
		push_error("bake_route_cache: PackedScene.pack('%s') failed (err=%d)." % [sector_id, int(pack_err)])
		packed = null
		return false

	var dir_err: Error = DirAccess.make_dir_recursive_absolute(out_dir_abs)
	if dir_err != OK and not DirAccess.dir_exists_absolute(out_dir_abs):
		push_error("bake_route_cache: failed to create '%s' (err=%d)." % [out_dir_abs, int(dir_err)])
		packed = null
		return false

	var t_save: int = Time.get_ticks_msec()
	var save_err: Error = ResourceSaver.save(packed, out_path, ResourceSaver.FLAG_COMPRESS)
	var save_ms: int = Time.get_ticks_msec() - t_save
	packed = null
	if save_err != OK or not FileAccess.file_exists(out_path):
		push_error("bake_route_cache: ResourceSaver.save('%s') failed (err=%d)." % [out_path, int(save_err)])
		return false

	var disk_audit: Dictionary = _roundtrip_verify_scn(out_path)
	var file_bytes: int = int(disk_audit["file_bytes"])
	var disk_cnt: int = int(disk_audit["mm_count"])
	var disk_ok: int = int(disk_audit["valid_mm_count"])
	var disk_nz: int = int(disk_audit["total_non_zero_floats"])
	var disk_fails: Array = disk_audit["failures"] as Array

	print("  [SECTOR %s]" % sector_id)
	print("    output_path        : %s" % out_path)
	print("    baked_size_bytes   : %d (%.2f MB)" % [file_bytes, float(file_bytes) / (1024.0 * 1024.0)])
	print("    packed_nodes       : %d (root + %d descendants)" % [descendant_nodes + 1, descendant_nodes])
	print("    road_edges/tris    : %d edges | road=%d curb_sw=%d rail=%d" % [
		int(stats.get("road_edges", 0)), int(stats.get("road_triangles", 0)),
		int(stats.get("curb_sidewalk_triangles", 0)), int(stats.get("guardrail_triangles", 0)),
	])
	print("    terrain/water tris : terrain=%d water=%d" % [
		int(stats.get("terrain_triangles", 0)), int(stats.get("water_triangles", 0)),
	])
	print("    prop_instances     : %d (%d multimeshes)" % [
		int(stats.get("prop_instances", 0)), int(stats.get("prop_multimeshes", 0)),
	])
	print("    multimesh_audit    : %d/%d valid on disk (non_zero_floats=%d)" % [disk_ok, disk_cnt, disk_nz])
	var sec_vram_mb: float = _sum_vram_mb(out_tex_map)
	var sec_vram_st: String = "FAIL" if sec_vram_mb > VRAM_SINGLE_FAIL_MB else ("WARN" if sec_vram_mb > VRAM_SINGLE_WARN_MB else "OK")
	print("    vram_footprint     : %d textures (%.2f MB) [%s]" % [out_tex_map.size(), sec_vram_mb, sec_vram_st])
	print("    timings_ms         : build=%d save=%d" % [build_ms, save_ms])

	if file_bytes <= 0 or disk_cnt < MIN_SECTOR_MM_COUNT or disk_ok != disk_cnt or not disk_fails.is_empty():
		push_error(
			"bake_route_cache: sector '%s' disk audit failed (bytes=%d, mm=%d/%d, failures=%s)."
			% [sector_id, file_bytes, disk_ok, disk_cnt, str(disk_fails)]
		)
		return false
	return true


func _bake_legacy_route(route_id: String, t_start_ms: int, orphans_before: int) -> void:
	var out_dir_res: String = GameConstants.BAKED_ROUTE_CACHE_DIR
	var out_dir_abs: String = ProjectSettings.globalize_path(out_dir_res)
	var out_path: String = "%s/%s.scn" % [out_dir_res, route_id]

	print("=== BSVN PRE-BAKED ROUTE CACHE PIPELINE (%s) ===" % route_id)
	var rb: RoadBuilder = RoadBuilder.new()
	rb.name = "BakeRoadBuilder"
	root.add_child(rb)

	var t_build_start: int = Time.get_ticks_msec()
	var built_ok: bool = rb.build_route(route_id, true)
	var build_ms: int = Time.get_ticks_msec() - t_build_start
	var world_root: Node3D = rb.get_world_root()

	if not built_ok or world_root == null or not is_instance_valid(world_root):
		push_error("bake_route_cache: procedural RoadBuilder.build_route('%s', true) failed." % route_id)
		_cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	world_root.owner = null
	var descendant_nodes: int = _set_owner_recursive(world_root, world_root)
	var stats: Dictionary = rb.get_build_stats()
	var subchunk_aabbs: Array[AABB] = rb.get_subchunk_aabbs()

	var mm_audit: Dictionary = _new_mm_audit()
	_audit_multimeshes_recursive(world_root, mm_audit)
	var pre_mm_count: int = int(mm_audit["mm_count"])
	var pre_mm_valid: int = int(mm_audit["valid_mm_count"])
	if pre_mm_count < MIN_LEGACY_MM_COUNT or pre_mm_valid != pre_mm_count or not (mm_audit["failures"] as Array).is_empty():
		push_error(
			"bake_route_cache: MultiMesh pre-pack audit failed (valid=%d/%d, min=%d, failures=%s)."
			% [pre_mm_valid, pre_mm_count, MIN_LEGACY_MM_COUNT, str(mm_audit["failures"])]
		)
		_cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	var packed: PackedScene = PackedScene.new()
	var pack_err: Error = packed.pack(world_root)
	if pack_err != OK:
		push_error("bake_route_cache: PackedScene.pack() failed with error %d." % int(pack_err))
		packed = null; _cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1); return

	var dir_err: Error = DirAccess.make_dir_recursive_absolute(out_dir_abs)
	if dir_err != OK and not DirAccess.dir_exists_absolute(out_dir_abs):
		push_error("bake_route_cache: failed to create directory '%s' (err=%d)." % [out_dir_abs, int(dir_err)])
		packed = null; _cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1); return

	var t_save_start: int = Time.get_ticks_msec()
	var save_err: Error = ResourceSaver.save(packed, out_path, ResourceSaver.FLAG_COMPRESS)
	var save_ms: int = Time.get_ticks_msec() - t_save_start
	packed = null; _cleanup_road_builder(rb); rb = null
	if save_err != OK or not FileAccess.file_exists(out_path):
		push_error("bake_route_cache: ResourceSaver.save('%s') failed (err=%d)." % [out_path, int(save_err)])
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1); return

	var disk_mm_audit: Dictionary = _roundtrip_verify_scn(out_path)
	await process_frame
	await process_frame

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = maxi(0, orphans_after - orphans_before)
	var file_bytes: int = int(disk_mm_audit["file_bytes"])
	var disk_mm_count: int = int(disk_mm_audit["mm_count"])
	var disk_mm_valid: int = int(disk_mm_audit["valid_mm_count"])
	var disk_non_zero: int = int(disk_mm_audit["total_non_zero_floats"])
	var disk_failures: Array = disk_mm_audit["failures"] as Array

	var total_ms: int = Time.get_ticks_msec() - t_start_ms
	print("  output_path        : %s" % out_path)
	print("  baked_size_bytes   : %d (%.2f MB)" % [file_bytes, float(file_bytes) / (1024.0 * 1024.0)])
	print("  packed_nodes       : %d (root + %d descendants)" % [descendant_nodes + 1, descendant_nodes])
	print("  subchunks          : %d" % subchunk_aabbs.size())
	print("  road_stations      : %d" % int(stats.get("road_stations", 0)))
	print("  road_triangles     : %d" % int(stats.get("road_triangles", 0)))
	print("  edge_triangles     : %d" % int(stats.get("curb_sidewalk_triangles", 0)))
	print("  terrain_triangles  : %d" % int(stats.get("terrain_triangles", 0)))
	print("  guardrail_triangles: %d" % int(stats.get("guardrail_triangles", 0)))
	print("  prop_instances     : %d (%d multimeshes)" % [int(stats.get("prop_instances", 0)), int(stats.get("prop_multimeshes", 0))])
	print("  multimesh_audit    : %d/%d valid on disk (non_zero_floats=%d)" % [disk_mm_valid, disk_mm_count, disk_non_zero])
	print("  timings_ms         : build=%d save=%d total=%d" % [build_ms, save_ms, total_ms])
	print("  orphan_delta       : %d" % orphan_delta)

	if file_bytes <= 0 or orphan_delta != 0 or disk_mm_count < MIN_LEGACY_MM_COUNT or disk_mm_valid != disk_mm_count or not disk_failures.is_empty():
		push_error(
			"bake_route_cache: validation failed (bytes=%d, orphan_delta=%d, disk_mm=%d/%d, failures=%s)."
			% [file_bytes, orphan_delta, disk_mm_valid, disk_mm_count, str(disk_failures)]
		)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	print("=== BSVN BAKE SUMMARY: PASSED=1 FAILED=0 ===")
	quit(0)
