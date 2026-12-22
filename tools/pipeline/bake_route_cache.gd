extends SceneTree

# Offline Pre-Baked Route Cache Generator (v0.1.11)
# Builds rt00_test_corridor procedurally (16 spatial sub-chunks, SurfaceTool.index() indexed
# ArrayMesh surfaces, 1:1 ConcavePolygonShape3D collision, shared prop colliders, and AABB/stats
# metadata), packs GeneratedRoute_rt00_test_corridor into a ZSTD-compressed binary PackedScene
# (res://assets/routes_baked/rt00_test_corridor.scn), verifies 0 orphan leaks, and exits cleanly.

const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"


func _initialize() -> void:
	call_deferred("_run_bake")


func _set_owner_recursive(node: Node, root_owner: Node) -> int:
	var count: int = 0
	for child: Node in node.get_children():
		child.owner = root_owner
		count += 1
		count += _set_owner_recursive(child, root_owner)
	return count


func _audit_multimeshes_recursive(node: Node, audit: Dictionary) -> void:
	if node == null:
		return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		audit["mm_count"] = int(audit["mm_count"]) + 1
		var mm: MultiMesh = mmi.multimesh
		var fail_reasons: Array[String] = []
		if mm == null or mm.instance_count <= 0 or mm.mesh == null:
			fail_reasons.append("null_or_empty_multimesh")
		else:
			if not mmi.has_meta("bsvn_mm_buffer"):
				fail_reasons.append("missing_bsvn_mm_buffer")
			else:
				var raw_buf: Variant = mmi.get_meta("bsvn_mm_buffer")
				if not (raw_buf is PackedFloat32Array):
					fail_reasons.append("bad_buffer_type")
				else:
					var buf: PackedFloat32Array = raw_buf as PackedFloat32Array
					var expected_floats: int = mm.instance_count * 12
					if buf.size() != expected_floats:
						fail_reasons.append("buf_size=%d!=%d" % [buf.size(), expected_floats])
					var non_zero: int = 0
					for fv: float in buf:
						if absf(fv) > 1e-6:
							non_zero += 1
					audit["total_non_zero_floats"] = int(audit["total_non_zero_floats"]) + non_zero
					if non_zero < mm.instance_count * 3:
						fail_reasons.append("non_zero=%d<%d" % [non_zero, mm.instance_count * 3])

			if not mmi.has_meta("bsvn_mm_aabb"):
				fail_reasons.append("missing_bsvn_mm_aabb")
			else:
				var raw_aabb: Variant = mmi.get_meta("bsvn_mm_aabb")
				if not (raw_aabb is AABB):
					fail_reasons.append("bad_aabb_type")
				else:
					var box: AABB = raw_aabb as AABB
					if box.size.length() <= 0.5:
						fail_reasons.append("aabb_len=%.3f<=0.5" % box.size.length())

		if fail_reasons.is_empty():
			audit["valid_mm_count"] = int(audit["valid_mm_count"]) + 1
		else:
			var failures: Array = audit["failures"] as Array
			failures.append("%s:%s" % [mmi.name, ",".join(fail_reasons)])

	for child: Node in node.get_children():
		_audit_multimeshes_recursive(child, audit)


func _cleanup_road_builder(rb: RoadBuilder) -> void:
	if rb == null or not is_instance_valid(rb):
		return
	rb.clear_route()
	if rb.get_parent() != null:
		rb.get_parent().remove_child(rb)
	rb.free()


func _run_bake() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	await process_frame

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var route_id: String = DEFAULT_ROUTE_ID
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

	# BUG-V0111-P1-001 Pre-Pack Gate: verify all MultiMeshInstance3D nodes carry non-zero CPU
	# transform buffers & positive custom AABBs independent of RenderingServerDummy.
	var mm_audit: Dictionary = {
		"mm_count": 0,
		"valid_mm_count": 0,
		"total_non_zero_floats": 0,
		"failures": [],
	}
	_audit_multimeshes_recursive(world_root, mm_audit)
	var pre_mm_count: int = int(mm_audit["mm_count"])
	var pre_mm_valid: int = int(mm_audit["valid_mm_count"])
	var pre_mm_failures: Array = mm_audit["failures"] as Array
	if pre_mm_count < 40 or pre_mm_valid != pre_mm_count or not pre_mm_failures.is_empty():
		push_error(
			"bake_route_cache: MultiMesh pre-pack audit failed (valid=%d/%d, min=40, failures=%s)."
			% [pre_mm_valid, pre_mm_count, str(pre_mm_failures)]
		)
		_cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	var packed: PackedScene = PackedScene.new()
	var pack_err: Error = packed.pack(world_root)
	if pack_err != OK:
		push_error("bake_route_cache: PackedScene.pack() failed with error %d." % int(pack_err))
		packed = null
		_cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	var dir_err: Error = DirAccess.make_dir_recursive_absolute(out_dir_abs)
	if dir_err != OK and not DirAccess.dir_exists_absolute(out_dir_abs):
		push_error("bake_route_cache: failed to create directory '%s' (err=%d)." % [out_dir_abs, int(dir_err)])
		packed = null
		_cleanup_road_builder(rb)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	var t_save_start: int = Time.get_ticks_msec()
	var save_err: Error = ResourceSaver.save(packed, out_path, ResourceSaver.FLAG_COMPRESS)
	var save_ms: int = Time.get_ticks_msec() - t_save_start
	packed = null

	_cleanup_road_builder(rb)
	rb = null

	if save_err != OK or not FileAccess.file_exists(out_path):
		push_error("bake_route_cache: ResourceSaver.save('%s') failed (err=%d)." % [out_path, int(save_err)])
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	# Post-Save Roundtrip Gate: reload saved .scn from disk and verify serialized metadata intact
	var disk_mm_audit: Dictionary = {
		"mm_count": 0,
		"valid_mm_count": 0,
		"total_non_zero_floats": 0,
		"failures": [],
	}
	var reloaded_ps: PackedScene = ResourceLoader.load(
		out_path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE
	) as PackedScene
	if reloaded_ps != null:
		var reloaded_root: Node = reloaded_ps.instantiate()
		if reloaded_root != null:
			_audit_multimeshes_recursive(reloaded_root, disk_mm_audit)
			reloaded_root.free()
			reloaded_root = null
	reloaded_ps = null

	await process_frame
	await process_frame

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = maxi(0, orphans_after - orphans_before)

	var file_bytes: int = 0
	var f_check: FileAccess = FileAccess.open(out_path, FileAccess.READ)
	if f_check != null:
		file_bytes = int(f_check.get_length())
		f_check.close()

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
	print("  prop_instances     : %d (%d multimeshes)" % [
		int(stats.get("prop_instances", 0)),
		int(stats.get("prop_multimeshes", 0)),
	])
	print("  multimesh_audit    : %d/%d valid on disk (non_zero_floats=%d)" % [
		disk_mm_valid, disk_mm_count, disk_non_zero
	])
	print("  timings_ms         : build=%d save=%d total=%d" % [build_ms, save_ms, total_ms])
	print("  orphan_delta       : %d" % orphan_delta)

	if (
		file_bytes <= 0
		or orphan_delta != 0
		or disk_mm_count < 40
		or disk_mm_valid != disk_mm_count
		or not disk_failures.is_empty()
	):
		push_error(
			"bake_route_cache: validation failed (bytes=%d, orphan_delta=%d, disk_mm=%d/%d, failures=%s)."
			% [file_bytes, orphan_delta, disk_mm_valid, disk_mm_count, str(disk_failures)]
		)
		print("=== BSVN BAKE SUMMARY: PASSED=0 FAILED=1 ===")
		quit(1)
		return

	print("=== BSVN BAKE SUMMARY: PASSED=1 FAILED=0 ===")
	quit(0)
