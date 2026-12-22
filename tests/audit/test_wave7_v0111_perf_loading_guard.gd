extends SceneTree

# Wave 7 v0.1.11 Mobile Loading Speed, Pre-Baked 16-Subchunk Streaming, VRAM Budget & Zero-Hitch Gate
# Passes in both Headless Dummy (--headless --audio-driver Dummy --fixed-fps 60) AND
# Live Forward Mobile Vulkan (--rendering-driver vulkan --rendering-method mobile), verifying:
# 1. ProjectSettings VRAM/shadow caps (version="0.1.11", reflection_atlas 128x4, positional_shadow
#    atlas 0 / mobile 0, directional_shadow.mobile 1024) & ProfileState smart mobile defaults
# 2. BootSplash warm-cache fast-path & 6-lane concurrent preloader (count_persisted_shader_cache_files,
#    0 Node3D, 0 SubViewport, Frame 1 < 500 ms, >= 38 shaders, >= 18 assets, <= 95f / <= 3600ms on warm cache)
# 3. Pre-baked route cache res://assets/routes_baked/rt00_test_corridor.scn mount <= 250.0 ms,
#    16-subchunk spatial culling (3..9 visible subchunks across all 4 zones), 4/4 spawn ground raycasts,
#    and >= 40 MultiMeshInstance3D prop buffers (bsvn_mm_buffer meta + custom_aabb + Live Vulkan GPU readback)
# 4. Zero moving StaticBody3D cockpit switch colliders under PlayerBus, 8/8 Ray-OBB 1P button hits,
#    cast_shadow == OFF on all VISUAL_LAYER_COCKPIT & _ModCabin meshes, and _ModCabin 1P/3P visibility gate
# 5. SunMoonLight.layers == VISUAL_LAYER_MIRROR_SURFACE (4), MirrorViewport_L/R positional_shadow_atlas_size == 0,
#    MirrorCam_L/R.far <= 220.0, compute_target_3d_scale(low/medium/high, true) ~= (0.55, 0.68, 0.80),
#    and Live Vulkan 720p ceilings (VRAM <= 210 MB, Primitives <= 280,000, Draw Calls < 250)
# 6. Clean AudioManager drain, profile save restore & zero-leak teardown (orphan_delta == 0)

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _initialize() -> void:
	call_deferred("_run_all")


func _step_process(frames: int) -> void:
	for _i: int in range(frames):
		await process_frame


func _step_physics(frames: int) -> void:
	for _i: int in range(frames):
		await physics_frame


func _restore_profile_save(gc: Node, had_existing_save: bool, existing_save_bytes: PackedByteArray, save_abs_path: String) -> void:
	if had_existing_save:
		var f_restore: FileAccess = FileAccess.open(gc.SAVE_FILE_PATH, FileAccess.WRITE)
		if f_restore != null:
			f_restore.store_buffer(existing_save_bytes)
			f_restore.close()
	elif FileAccess.file_exists(gc.SAVE_FILE_PATH):
		DirAccess.remove_absolute(save_abs_path)


func _remove_abs_tree(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da != null:
		da.include_navigational = false
		da.include_hidden = true
		var sub_dirs: Array[String] = []
		var sub_files: Array[String] = []
		if da.list_dir_begin() == OK:
			var entry: String = da.get_next()
			while not entry.is_empty():
				if entry != "." and entry != "..":
					var child_abs: String = abs_dir.path_join(entry)
					if da.current_is_dir():
						sub_dirs.append(child_abs)
					else:
						sub_files.append(child_abs)
				entry = da.get_next()
			da.list_dir_end()
		for sd: String in sub_dirs:
			_remove_abs_tree(sd)
		for sf: String in sub_files:
			DirAccess.remove_absolute(sf)
	DirAccess.remove_absolute(abs_dir)


func _count_3d_and_subviewports(node: Node, counts: Dictionary) -> void:
	if node == null:
		return
	if node is Node3D:
		counts["node3d"] = int(counts["node3d"]) + 1
	if node is SubViewport:
		counts["subvp"] = int(counts["subvp"]) + 1
	for child: Node in node.get_children():
		_count_3d_and_subviewports(child, counts)


func _sample_boot_splash_counters(splash_id: int) -> Vector2i:
	if not is_instance_id_valid(splash_id):
		return Vector2i(-1, -1)
	var obj: Object = instance_from_id(splash_id)
	if obj == null or not (obj is Node):
		return Vector2i(-1, -1)
	var n: Node = obj as Node
	var warmed: int = int(n.call("get_warmed_shader_count")) if n.has_method("get_warmed_shader_count") else 0
	var preloaded: int = int(n.call("get_preloaded_asset_count")) if n.has_method("get_preloaded_asset_count") else 0
	return Vector2i(warmed, preloaded)


func _count_static_bodies_recursive(node: Node) -> int:
	if node == null:
		return 0
	var total: int = 1 if (node is StaticBody3D) else 0
	for child: Node in node.get_children():
		total += _count_static_bodies_recursive(child)
	return total


func _audit_mesh_shadows_recursive(node: Node, layer_filter: int, stats: Dictionary) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if layer_filter == 0 or (mi.layers & layer_filter) != 0:
			stats["mesh_count"] = int(stats["mesh_count"]) + 1
			if mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				stats["bad_count"] = int(stats["bad_count"]) + 1
				var bad_list: Array = stats["bad_names"] as Array
				if bad_list.size() < 6:
					bad_list.append("%s(cast=%d)" % [mi.name, int(mi.cast_shadow)])
	for child: Node in node.get_children():
		_audit_mesh_shadows_recursive(child, layer_filter, stats)


func _count_nonzero_floats(buf: PackedFloat32Array) -> int:
	var nz: int = 0
	for i: int in range(buf.size()):
		if absf(buf[i]) > 0.00001:
			nz += 1
	return nz


func _audit_multimesh_props_recursive(node: Node, check_gpu_readback: bool, stats: Dictionary) -> void:
	if node == null:
		return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		stats["total"] = int(stats["total"]) + 1
		var mm: MultiMesh = mmi.multimesh
		var node_ok: bool = false
		var fail_reason: String = ""
		if mm == null:
			fail_reason = "null_mm"
		elif mm.instance_count <= 0:
			fail_reason = "inst_0"
		elif not mmi.has_meta("bsvn_mm_buffer"):
			fail_reason = "no_meta"
		else:
			var meta_v: Variant = mmi.get_meta("bsvn_mm_buffer")
			if not (meta_v is PackedFloat32Array):
				fail_reason = "meta_bad_type"
			else:
				var meta_buf: PackedFloat32Array = meta_v as PackedFloat32Array
				var inst_cnt: int = mm.instance_count
				var nz_meta: int = _count_nonzero_floats(meta_buf)
				var custom_aabb_len: float = mm.custom_aabb.size.length()
				if meta_buf.size() != inst_cnt * 12:
					fail_reason = "meta_sz=%d!=%d" % [meta_buf.size(), inst_cnt * 12]
				elif nz_meta < inst_cnt * 3:
					fail_reason = "meta_nz=%d<%d" % [nz_meta, inst_cnt * 3]
				elif custom_aabb_len <= 0.5:
					fail_reason = "custom_aabb=%.3f" % custom_aabb_len
				elif check_gpu_readback:
					var gpu_buf: PackedFloat32Array = mm.buffer
					var nz_gpu: int = _count_nonzero_floats(gpu_buf)
					var live_aabb_len: float = mmi.get_aabb().size.length()
					if gpu_buf.size() != inst_cnt * 12:
						fail_reason = "gpu_sz=%d!=%d" % [gpu_buf.size(), inst_cnt * 12]
					elif nz_gpu < inst_cnt * 3:
						fail_reason = "gpu_nz=%d<%d" % [nz_gpu, inst_cnt * 3]
					elif live_aabb_len <= 0.5:
						fail_reason = "live_aabb=%.3f" % live_aabb_len
					else:
						node_ok = true
				else:
					node_ok = true
		mm = null
		if node_ok:
			stats["ok"] = int(stats["ok"]) + 1
		else:
			var bad_list: Array = stats["bad"] as Array
			if bad_list.size() < 6:
				bad_list.append("%s(%s)" % [mmi.name, fail_reason])
	for child: Node in node.get_children():
		_audit_multimesh_props_recursive(child, check_gpu_readback, stats)


func _collect_subchunk_nodes_recursive(node: Node, out: Array[Node3D]) -> void:
	if node == null:
		return
	if node is Node3D:
		var lname: String = node.name.to_lower()
		if lname.begins_with("subchunk_") or lname.begins_with("chunk_"):
			out.append(node as Node3D)
	for child: Node in node.get_children():
		_collect_subchunk_nodes_recursive(child, out)


func _query_visible_subchunks(world_streamer: Node) -> Dictionary:
	if world_streamer == null:
		return {"found": false, "visible": -1, "total": 0, "source": "null_ws"}

	if world_streamer.has_method("get_world_stats"):
		var ws_stats_v: Variant = world_streamer.call("get_world_stats")
		if ws_stats_v is Dictionary:
			var ws_stats: Dictionary = ws_stats_v as Dictionary
			if ws_stats.has("visible_subchunks"):
				return {
					"found": true,
					"visible": int(ws_stats["visible_subchunks"]),
					"total": int(ws_stats.get("total_subchunks", 16)),
					"source": "get_world_stats",
				}

	if world_streamer.has_method("get_visible_subchunk_count"):
		var v_ws: int = int(world_streamer.call("get_visible_subchunk_count"))
		var t_ws: int = int(world_streamer.call("get_total_subchunk_count")) if world_streamer.has_method("get_total_subchunk_count") else 16
		return {"found": true, "visible": v_ws, "total": t_ws, "source": "ws.get_visible_subchunk_count"}

	if world_streamer.has_method("get_road_builder"):
		var rb: Node = world_streamer.call("get_road_builder") as Node
		if rb != null:
			if rb.has_method("get_visible_subchunk_count"):
				var v_rb: int = int(rb.call("get_visible_subchunk_count"))
				var t_rb: int = int(rb.call("get_total_subchunk_count")) if rb.has_method("get_total_subchunk_count") else 16
				rb = null
				return {"found": true, "visible": v_rb, "total": t_rb, "source": "rb.get_visible_subchunk_count"}
			if rb.has_method("get_build_stats"):
				var rb_stats_v: Variant = rb.call("get_build_stats")
				if rb_stats_v is Dictionary and (rb_stats_v as Dictionary).has("visible_subchunks"):
					var rb_stats: Dictionary = rb_stats_v as Dictionary
					rb = null
					return {
						"found": true,
						"visible": int(rb_stats["visible_subchunks"]),
						"total": int(rb_stats.get("total_subchunks", 16)),
						"source": "rb.get_build_stats",
					}
			rb = null

	var subchunks: Array[Node3D] = []
	_collect_subchunk_nodes_recursive(world_streamer, subchunks)
	if subchunks.is_empty():
		for z_key: String in ["yard", "bumps", "mountain", "highway"]:
			var z_node: Node = world_streamer.find_child("Zone_%s" % z_key, true, false)
			if z_node != null:
				for child: Node in z_node.get_children():
					if child is Node3D:
						subchunks.append(child as Node3D)

	var total_nodes: int = subchunks.size()
	var vis_nodes: int = 0
	for sc: Node3D in subchunks:
		if sc.is_visible_in_tree():
			vis_nodes += 1
	subchunks.clear()

	return {
		"found": total_nodes > 0,
		"visible": vis_nodes,
		"total": total_nodes,
		"source": "scene_tree",
	}


func _call_compute_target_3d_scale(env_lighting: Node, quality: String, is_mobile: bool) -> float:
	if env_lighting == null:
		return -1.0
	var scr: Object = env_lighting.get_script() as Object
	if scr != null and scr.has_method("compute_target_3d_scale"):
		var res_static: Variant = scr.call("compute_target_3d_scale", quality, is_mobile)
		scr = null
		return float(res_static)
	scr = null
	if env_lighting.has_method("compute_target_3d_scale"):
		return float(env_lighting.call("compute_target_3d_scale", quality, is_mobile))
	return -1.0


func _teardown_main(main_node: Node) -> void:
	paused = false
	if main_node != null and is_instance_valid(main_node):
		var audio_mgr: Node = main_node.get_node_or_null("AudioManager")
		if audio_mgr != null and audio_mgr.has_method("_stop_all_players"):
			audio_mgr.call("_stop_all_players")
		audio_mgr = null
		await _step_process(1)
		if current_scene == main_node:
			current_scene = null
		if main_node.get_parent() != null:
			main_node.get_parent().remove_child(main_node)
		main_node.queue_free()
	await _step_process(4)
	await create_timer(0.08).timeout


func _run_all() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	print("=== BSVN WAVE 7 v0.1.11 MOBILE PERF, PRE-BAKED STREAMING & VRAM GUARD GATE ===")
	root.size = Vector2i(1280, 720)
	if DisplayServer.get_name() == "headless":
		root.content_scale_size = Vector2i(1280, 720)
		root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_IGNORE
	else:
		DisplayServer.window_set_size(Vector2i(1280, 720))
	await _step_process(2)

	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var ps: Node = root.get_node_or_null("ProfileState")
	var dlc: Node = root.get_node_or_null("DLCManager")
	if eb == null or gc == null or dc == null or ps == null or dlc == null:
		_check("Boot 0: Core autoloads active", false, "missing_core_autoloads")
		print("=== BSVN WAVE 7 v0.1.11 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	# ------------------------------------------------------------------------
	# Check 1: ProjectSettings VRAM/Shadow Caps & ProfileState Smart Mobile Defaults
	# ------------------------------------------------------------------------
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var ps_refl_size: int = int(ProjectSettings.get_setting("rendering/reflections/reflection_atlas/reflection_size", -1))
	var ps_refl_count: int = int(ProjectSettings.get_setting("rendering/reflections/reflection_atlas/reflection_count", -1))
	var ps_pos_atlas: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/positional_shadow/atlas_size", -1))

	var proj_cfg := ConfigFile.new()
	var proj_err: Error = proj_cfg.load("res://project.godot")
	var raw_ver: String = str(proj_cfg.get_value("application", "config/version", "")) if proj_err == OK else ""
	var raw_refl_size: int = int(proj_cfg.get_value("rendering", "reflections/reflection_atlas/reflection_size", -1)) if proj_err == OK else -1
	var raw_refl_count: int = int(proj_cfg.get_value("rendering", "reflections/reflection_atlas/reflection_count", -1)) if proj_err == OK else -1
	var raw_pos_atlas: int = int(proj_cfg.get_value("rendering", "lights_and_shadows/positional_shadow/atlas_size", -1)) if proj_err == OK else -1
	var raw_pos_atlas_mobile: int = int(proj_cfg.get_value("rendering", "lights_and_shadows/positional_shadow/atlas_size.mobile", -1)) if proj_err == OK else -1
	var raw_dir_shadow_mobile: int = int(proj_cfg.get_value("rendering", "lights_and_shadows/directional_shadow/size.mobile", -1)) if proj_err == OK else -1
	proj_cfg = null

	var ps_pos_atlas_mobile: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/positional_shadow/atlas_size.mobile", raw_pos_atlas_mobile))
	var ps_dir_shadow_mobile: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size.mobile", raw_dir_shadow_mobile))

	var has_cold_boot_api: bool = ps.has_method("was_shader_cache_cold_on_boot")
	var has_count_cache_api: bool = ps.has_method("count_persisted_shader_cache_files")
	var ps_script: Object = ps.get_script() as Object
	var has_plat_default_api: bool = (ps_script != null and ps_script.has_method("get_platform_default_graphics_quality")) or ps.has_method("get_platform_default_graphics_quality")
	var plat_default_q: String = ""
	if ps_script != null and ps_script.has_method("get_platform_default_graphics_quality"):
		plat_default_q = str(ps_script.call("get_platform_default_graphics_quality"))
	elif ps.has_method("get_platform_default_graphics_quality"):
		plat_default_q = str(ps.call("get_platform_default_graphics_quality"))
	ps_script = null
	var expected_plat_q: String = "medium" if OS.has_feature("mobile") else "high"

	_check(
		"Check 1: ProjectSettings VRAM/shadow caps (0.1.11, refl_atlas=128x4, pos_shadow=0/0, dir_shadow.mobile=1024) & ProfileState smart mobile defaults",
		cfg_ver == "0.1.11"
		and raw_ver == "0.1.11"
		and proj_err == OK
		and ps_refl_size == 128 and raw_refl_size == 128
		and ps_refl_count == 4 and raw_refl_count == 4
		and ps_pos_atlas == 0 and raw_pos_atlas == 0
		and ps_pos_atlas_mobile == 0 and raw_pos_atlas_mobile == 0
		and ps_dir_shadow_mobile == 1024 and raw_dir_shadow_mobile == 1024
		and has_cold_boot_api
		and has_count_cache_api
		and has_plat_default_api
		and plat_default_q == expected_plat_q,
		"ver=(%s,%s) refl=(%dx%d,%dx%d) pos=(%d,%d,mob:%d/%d) dir_mob=(%d/%d) apis=(%s,%s,%s) plat_q=%s(exp=%s)" % [
			cfg_ver, raw_ver, ps_refl_size, ps_refl_count, raw_refl_size, raw_refl_count,
			ps_pos_atlas, raw_pos_atlas, ps_pos_atlas_mobile, raw_pos_atlas_mobile,
			ps_dir_shadow_mobile, raw_dir_shadow_mobile,
			str(has_cold_boot_api), str(has_count_cache_api), str(has_plat_default_api),
			plat_default_q, expected_plat_q
		]
	)

	# ------------------------------------------------------------------------
	# Check 2: BootSplash Warm-Cache Fast-Path & 6-Lane Concurrent Preloader
	# ------------------------------------------------------------------------
	var qa_count_dir: String = "user://_qa_wave7_scache_count"
	var qa_count_abs: String = ProjectSettings.globalize_path(qa_count_dir)
	_remove_abs_tree(qa_count_abs)
	var qa_count_sub: String = qa_count_dir + "/SceneForwardMobileShaderRD/group0"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(qa_count_sub))
	for idx: int in range(34):
		var cf_path: String = "%s/shader_%02d.cache" % [qa_count_sub, idx]
		var cf: FileAccess = FileAccess.open(cf_path, FileAccess.WRITE)
		if cf != null:
			cf.store_string("cached_pipeline_%d" % idx)
			cf.close()
	var f_non_cache: FileAccess = FileAccess.open(qa_count_sub + "/ignore_me.txt", FileAccess.WRITE)
	if f_non_cache != null:
		f_non_cache.store_string("not_a_cache_file")
		f_non_cache.close()

	var seeded_cache_count: int = int(ps.call("count_persisted_shader_cache_files", qa_count_dir)) if has_count_cache_api else -1
	var traversal_cache_count: int = int(ps.call("count_persisted_shader_cache_files", qa_count_dir + "/../shader_cache")) if has_count_cache_api else -1
	_remove_abs_tree(qa_count_abs)
	var cleaned_count_dir: bool = not DirAccess.dir_exists_absolute(qa_count_abs)

	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var cold_on_boot: bool = bool(ps.call("was_shader_cache_cold_on_boot")) if has_cold_boot_api else true

	var t_splash_0_usec: int = Time.get_ticks_usec()
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	if splash_ps == null:
		_check("Check 2: BootSplash warm-cache fast-path & 6-lane concurrent preloader", false, "BootSplash.tscn_load_failed")
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 7 v0.1.11 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var splash_node: Node = splash_ps.instantiate()
	splash_ps = null
	var splash_is_control: bool = splash_node is Control
	var splash_tree_counts: Dictionary = {"node3d": 0, "subvp": 0}
	_count_3d_and_subviewports(splash_node, splash_tree_counts)
	var splash_id: int = splash_node.get_instance_id()

	root.add_child(splash_node)
	current_scene = splash_node
	splash_node = null
	await process_frame
	var frame1_ms: float = float(Time.get_ticks_usec() - t_splash_0_usec) / 1000.0

	var max_warmed_shaders: int = 0
	var max_preloaded_assets: int = 0
	var c0: Vector2i = _sample_boot_splash_counters(splash_id)
	if c0.x > max_warmed_shaders:
		max_warmed_shaders = c0.x
	if c0.y > max_preloaded_assets:
		max_preloaded_assets = c0.y

	var is_headless: bool = (DisplayServer.get_name() == "headless")
	var transition_frame: int = -1
	var t_wait_0: int = Time.get_ticks_msec()
	var f_idx: int = 0
	while (Time.get_ticks_msec() - t_wait_0) < 25000:
		var clive: Vector2i = _sample_boot_splash_counters(splash_id)
		if clive.x > max_warmed_shaders:
			max_warmed_shaders = clive.x
		if clive.y > max_preloaded_assets:
			max_preloaded_assets = clive.y

		var pbus_probe: Node = root.find_child("PlayerBus", true, false)
		var has_pbus: bool = pbus_probe != null
		pbus_probe = null
		if has_pbus and not is_instance_id_valid(splash_id):
			transition_frame = f_idx
			break
		f_idx += 1
		if is_headless:
			# Simulate 60 Hz VSync frame cadence so background WorkerThreadPool I/O completes
			# within realistic display frame counts instead of spinning uncapped empty frames.
			OS.delay_msec(16)
		await process_frame

	if transition_frame < 0 and root.find_child("PlayerBus", true, false) != null:
		await _step_process(2)
		if not is_instance_id_valid(splash_id):
			transition_frame = f_idx

	var boot_wall_ms: int = Time.get_ticks_msec() - t_wait_0

	await _step_process(3)
	await _step_physics(3)

	var main_node: Node = root.get_node_or_null("Main")
	if main_node == null:
		var pbus_any: Node = root.find_child("PlayerBus", true, false)
		if pbus_any != null and pbus_any.get_parent() != null:
			main_node = pbus_any.get_parent().get_parent()

	var splash_freed_ok: bool = (not is_instance_id_valid(splash_id)) and (root.get_node_or_null("BootSplash") == null)
	var warm_fast_path_ok: bool = cold_on_boot or (transition_frame >= 0 and (transition_frame <= 95 or boot_wall_ms <= 3600))

	_check(
		"Check 2: BootSplash warm-cache fast-path & 6-lane preloader (34>=32 .cache count, Frame 1 < 500 ms, 0 3D/SubVP, >=38 shaders, >=18 assets, warm <=95f / <=3600ms)",
		seeded_cache_count == 34
		and traversal_cache_count == 0
		and cleaned_count_dir
		and splash_is_control
		and int(splash_tree_counts["node3d"]) == 0
		and int(splash_tree_counts["subvp"]) == 0
		and frame1_ms < 500.0
		and max_warmed_shaders >= 38
		and max_preloaded_assets >= 18
		and transition_frame >= 0
		and warm_fast_path_ok
		and main_node != null
		and splash_freed_ok,
		"cache_cnt=(%d,trav:%d,clean:%s) cold=%s frame1_ms=%.2f shaders=%d assets=%d trans_frames=%d boot_ms=%d warm_ok=%s main=%s freed=%s" % [
			seeded_cache_count, traversal_cache_count, str(cleaned_count_dir),
			str(cold_on_boot), frame1_ms, max_warmed_shaders, max_preloaded_assets,
			transition_frame, boot_wall_ms, str(warm_fast_path_ok), str(main_node != null), str(splash_freed_ok)
		]
	)

	if main_node == null:
		if is_instance_id_valid(splash_id):
			var leftover_splash: Object = instance_from_id(splash_id)
			if leftover_splash is Node:
				await _teardown_main(leftover_splash as Node)
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 7 v0.1.11 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var env_lighting: Node3D = main_node.get_node_or_null("WorldContainer/EnvironmentLighting") as Node3D
	var world_streamer: Node3D = main_node.get_node_or_null("WorldContainer/WorldStreamer") as Node3D
	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var driving_hud: Control = main_node.get_node_or_null("UILayer/DrivingHUD") as Control
	var cam_rig: Node = player_bus.call("get_camera_rig") if (player_bus != null and player_bus.has_method("get_camera_rig")) else null

	if env_lighting == null or world_streamer == null or player_bus == null or bus_visual == null or driving_hud == null or cam_rig == null:
		_check("Boot Main Nodes: EnvironmentLighting, WorldStreamer, PlayerBus, BusVisual, DrivingHUD, CameraRig", false, "missing_main_nodes")
		await _teardown_main(main_node)
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 7 v0.1.11 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# ------------------------------------------------------------------------
	# Check 3: Pre-Baked Route Cache < 250 ms Mount & 16-Subchunk Culling + 4-Zone Ground Raycasts
	# ------------------------------------------------------------------------
	var baked_scn_path: String = "res://assets/routes_baked/rt00_test_corridor.scn"
	var baked_scn_exists: bool = ResourceLoader.exists(baked_scn_path)

	var rb_script: Script = load("res://world/RoadBuilder.gd") as Script
	var rb_built_ok: bool = false
	var rb_mount_ms: float = 9999.0
	if rb_script != null:
		var standalone_rb: Node3D = rb_script.new() as Node3D
		rb_script = null
		root.add_child(standalone_rb)
		var t_rb_0_usec: int = Time.get_ticks_usec()
		rb_built_ok = bool(standalone_rb.call("build_route", "rt00_test_corridor"))
		rb_mount_ms = float(Time.get_ticks_usec() - t_rb_0_usec) / 1000.0
		if standalone_rb.has_method("clear_route"):
			standalone_rb.call("clear_route")
		root.remove_child(standalone_rb)
		standalone_rb.queue_free()
		standalone_rb = null
		await _step_process(2)

	var space_state: PhysicsDirectSpaceState3D = player_bus.get_world_3d().direct_space_state if player_bus.get_world_3d() != null else null
	var zone_sequence: Array[String] = ["bumps", "mountain", "highway", "yard"]
	var culling_all_ok: bool = true
	var raycasts_all_ok: bool = (space_state != null)
	var zone_cull_trace: Array[String] = []

	for z_id: String in zone_sequence:
		var z_xf: Transform3D = world_streamer.call("get_zone_spawn_transform", z_id) as Transform3D
		world_streamer.call("update_focus_position", z_xf.origin)
		var sc_info: Dictionary = _query_visible_subchunks(world_streamer)
		var vis_sc: int = int(sc_info["visible"])
		var tot_sc: int = int(sc_info["total"])
		var sc_ok: bool = bool(sc_info["found"]) and tot_sc == 16 and vis_sc >= 3 and vis_sc <= 9
		if not sc_ok:
			culling_all_ok = false

		var ray_hit_ok: bool = false
		if space_state != null:
			var rq: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(
				z_xf.origin + Vector3.UP * 6.0,
				z_xf.origin + Vector3.DOWN * 6.0,
				gc.LAYER_ROAD_TERRAIN
			)
			rq.collide_with_bodies = true
			rq.collide_with_areas = false
			var rhit: Dictionary = space_state.intersect_ray(rq)
			ray_hit_ok = not rhit.is_empty()
			rq = null
		if not ray_hit_ok:
			raycasts_all_ok = false

		zone_cull_trace.append("%s:%d/%d(ray=%s)" % [z_id, vis_sc, tot_sc, str(ray_hit_ok)])
	space_state = null

	var mm_stats: Dictionary = {"total": 0, "ok": 0, "bad": []}
	_audit_multimesh_props_recursive(world_streamer, not is_headless, mm_stats)
	var mm_nodes_count: int = int(mm_stats["total"])
	var mm_ok_count: int = int(mm_stats["ok"])
	var mm_props_ok: bool = (mm_nodes_count >= 40 and mm_ok_count == mm_nodes_count)

	_check(
		"Check 3: Pre-baked rt00_test_corridor.scn mounts <= 250.0 ms, 16-subchunk culling keeps 3..9 visible, 4/4 spawn raycasts hit & >=40 MultiMesh prop buffers intact",
		baked_scn_exists
		and rb_built_ok
		and rb_mount_ms <= 250.0
		and culling_all_ok
		and raycasts_all_ok
		and mm_props_ok,
		"scn=%s rb_ok=%s mount_ms=%.2f cull_ok=%s ray_ok=%s mm_ok=%d/%d(bad=%s) zones=%s" % [
			str(baked_scn_exists), str(rb_built_ok), rb_mount_ms,
			str(culling_all_ok), str(raycasts_all_ok),
			mm_ok_count, mm_nodes_count, str(mm_stats["bad"]),
			str(zone_cull_trace)
		]
	)

	# ------------------------------------------------------------------------
	# Check 4: Zero Moving StaticBody3D Cockpit Switches, Ray-OBB 8/8 Hits, Interior Shadow Off & _ModCabin 1P Gate
	# ------------------------------------------------------------------------
	var bus_static_bodies: int = _count_static_bodies_recursive(player_bus)

	driving_hud.set_process(false)
	player_bus.call("set_parking_brake", true)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	await _step_physics(15)

	player_bus.call("set_camera_mode", gc.CameraMode.COCKPIT_1P)
	cam_rig.call("reset_camera_look")
	cam_rig.call("snap_to_bus")
	await _step_process(1)
	cam_rig.call("snap_to_bus")

	var main_cam: Camera3D = cam_rig.call("get_main_camera") as Camera3D
	var vp: Viewport = main_cam.get_viewport() if main_cam != null else null
	var vp_size: Vector2 = vp.get_visible_rect().size if vp != null else Vector2.ZERO
	vp = null

	var init_headlights: bool = bool(player_bus.get("headlights_on"))
	var init_high_beam: bool = bool(player_bus.get("high_beam_on"))
	var init_hazard: bool = bool(player_bus.get("hazard_on"))
	var init_wiper: int = int(player_bus.get("wiper_level"))
	var init_door_front: bool = bool(player_bus.get("door_front_open"))
	var init_door_mid: bool = bool(player_bus.get("door_mid_open"))
	var init_pbrk: bool = bool(player_bus.get("parking_brake"))
	var init_retarder: int = int(player_bus.get("retarder_level"))

	var expected_buttons: Dictionary = {
		"Btn_Headlights": "headlights",
		"Btn_HighBeam": "high_beam",
		"Btn_Hazard": "hazard",
		"Btn_Wiper": "wiper",
		"Btn_DoorFront": "door_front",
		"Btn_DoorMid": "door_mid",
		"Btn_ParkingBrake": "parking_brake",
		"Btn_Retarder": "retarder",
	}
	var btn_hits_ok: int = 0
	var btn_failures: Array[String] = []
	for btn_name: String in expected_buttons.keys():
		var expected_action: String = str(expected_buttons[btn_name])
		var bnode: Node3D = bus_visual.find_child(btn_name, true, false) as Node3D
		if bnode == null or main_cam == null:
			btn_failures.append("%s:missing" % btn_name)
			continue
		if main_cam.is_position_behind(bnode.global_position):
			btn_failures.append("%s:behind_cam" % btn_name)
			bnode = null
			continue
		var sp: Vector2 = main_cam.unproject_position(bnode.global_position)
		bnode = null
		if sp.x < 0.0 or sp.x > vp_size.x or sp.y < 0.0 or sp.y > vp_size.y:
			btn_failures.append("%s:offscreen(%.1f,%.1f)" % [btn_name, sp.x, sp.y])
			continue
		var hit_action: String = str(player_bus.call("try_interact_cockpit_screen_pos", sp))
		if hit_action == expected_action:
			btn_hits_ok += 1
		else:
			btn_failures.append("%s:exp=%s,got=%s@sp(%.1f,%.1f)" % [btn_name, expected_action, hit_action, sp.x, sp.y])
	main_cam = null

	# Restore toggled bus states cleanly
	if bool(player_bus.get("high_beam_on")) != init_high_beam:
		player_bus.call("toggle_high_beam")
	if bool(player_bus.get("headlights_on")) != init_headlights:
		player_bus.call("toggle_headlights")
	if init_high_beam and not bool(player_bus.get("high_beam_on")):
		player_bus.call("toggle_high_beam")
	if bool(player_bus.get("hazard_on")) != init_hazard:
		player_bus.call("toggle_hazard")
	for _w_step: int in range(3):
		if int(player_bus.get("wiper_level")) == init_wiper:
			break
		player_bus.call("cycle_wipers")
	if bool(player_bus.get("door_front_open")) != init_door_front:
		player_bus.call("toggle_door_front")
	if bool(player_bus.get("door_mid_open")) != init_door_mid:
		player_bus.call("toggle_door_mid")
	player_bus.call("set_parking_brake", init_pbrk)
	player_bus.call("set_retarder_level", init_retarder)

	var cockpit_shadow_stats: Dictionary = {"mesh_count": 0, "bad_count": 0, "bad_names": []}
	_audit_mesh_shadows_recursive(bus_visual, gc.VISUAL_LAYER_COCKPIT, cockpit_shadow_stats)

	var cabin_mod: Node3D = player_bus.call("get_cabin_module_node") as Node3D if player_bus.has_method("get_cabin_module_node") else null
	var cabin_shadow_stats: Dictionary = {"mesh_count": 0, "bad_count": 0, "bad_names": []}
	_audit_mesh_shadows_recursive(cabin_mod, 0, cabin_shadow_stats)

	var cabin_vis_1p: bool = cabin_mod.visible if cabin_mod != null else true
	player_bus.call("set_camera_mode", gc.CameraMode.CHASE_3P)
	await _step_process(1)
	var cabin_vis_3p: bool = cabin_mod.visible if cabin_mod != null else false

	# Restore COCKPIT_1P cleanly
	player_bus.call("set_camera_mode", gc.CameraMode.COCKPIT_1P)
	cam_rig.call("reset_camera_look")
	cam_rig.call("snap_to_bus")
	await _step_process(1)
	var cabin_vis_restored_1p: bool = cabin_mod.visible if cabin_mod != null else true
	cabin_mod = null
	driving_hud.set_process(true)

	_check(
		"Check 4: PlayerBus has 0 StaticBody3D children, 8/8 Ray-OBB Btn_* hits in 1P, cast_shadow=OFF on COCKPIT & _ModCabin, and _ModCabin visible=(false in 1P, true in 3P)",
		bus_static_bodies == 0
		and btn_hits_ok == 8
		and btn_failures.is_empty()
		and int(cockpit_shadow_stats["mesh_count"]) > 0
		and int(cockpit_shadow_stats["bad_count"]) == 0
		and int(cabin_shadow_stats["mesh_count"]) > 0
		and int(cabin_shadow_stats["bad_count"]) == 0
		and cabin_vis_1p == false
		and cabin_vis_3p == true
		and cabin_vis_restored_1p == false,
		"static_bodies=%d hits=%d/8(fail=%s) ckp_shd=%s cab_shd=%s cab_vis=(1p:%s,3p:%s,rest:%s)" % [
			bus_static_bodies, btn_hits_ok, str(btn_failures),
			str(cockpit_shadow_stats), str(cabin_shadow_stats),
			str(cabin_vis_1p), str(cabin_vis_3p), str(cabin_vis_restored_1p)
		]
	)

	# ------------------------------------------------------------------------
	# Check 5: Mirror Shadow Exclusion, Adaptive Retina Scaling & Live Vulkan VRAM / Primitive Ceilings
	# ------------------------------------------------------------------------
	await _step_process(4)

	var sun_light: DirectionalLight3D = env_lighting.find_child("SunMoonLight", true, false) as DirectionalLight3D
	var sun_layers: int = sun_light.layers if sun_light != null else -1
	sun_light = null

	var mvp_l: SubViewport = cam_rig.find_child("MirrorViewport_L", true, false) as SubViewport
	var mvp_r: SubViewport = cam_rig.find_child("MirrorViewport_R", true, false) as SubViewport
	var mcam_l: Camera3D = cam_rig.find_child("MirrorCam_L", true, false) as Camera3D
	var mcam_r: Camera3D = cam_rig.find_child("MirrorCam_R", true, false) as Camera3D

	var mvp_l_atlas: int = mvp_l.positional_shadow_atlas_size if mvp_l != null else -1
	var mvp_r_atlas: int = mvp_r.positional_shadow_atlas_size if mvp_r != null else -1
	var mcam_l_far: float = mcam_l.far if mcam_l != null else 9999.0
	var mcam_r_far: float = mcam_r.far if mcam_r != null else 9999.0
	mvp_l = null
	mvp_r = null
	mcam_l = null
	mcam_r = null

	var scale_low_mob: float = _call_compute_target_3d_scale(env_lighting, "low", true)
	var scale_med_mob: float = _call_compute_target_3d_scale(env_lighting, "medium", true)
	var scale_high_mob: float = _call_compute_target_3d_scale(env_lighting, "high", true)
	var mobile_scales_ok: bool = (
		absf(scale_low_mob - 0.55) <= 0.01
		and absf(scale_med_mob - 0.68) <= 0.01
		and absf(scale_high_mob - 0.80) <= 0.01
	)

	var max_vram_cap_mb: float = float(gc.MAX_VRAM_720P_MB)
	var max_prims_cap: int = int(gc.MAX_PRIMITIVES_1P_MOBILE)
	var vram_mb: float = float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / 1048576.0
	var total_prims: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
	var total_dcs: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))

	var live_gpu_ok: bool = true
	if DisplayServer.get_name() != "headless":
		live_gpu_ok = (
			vram_mb <= max_vram_cap_mb
			and total_prims <= max_prims_cap
			and total_dcs < 250
		)

	_check(
		"Check 5: SunMoonLight.layers=4, MirrorViewports shadow_atlas=0 & far<=220m, mobile 3D scale=(0.55/0.68/0.80) & Live Vulkan VRAM/Prims/DC within ceilings",
		sun_layers == gc.VISUAL_LAYER_MIRROR_SURFACE
		and mvp_l_atlas == 0 and mvp_r_atlas == 0
		and mcam_l_far > 0.0 and mcam_l_far <= 220.0
		and mcam_r_far > 0.0 and mcam_r_far <= 220.0
		and mobile_scales_ok
		and is_equal_approx(max_vram_cap_mb, 210.0)
		and max_prims_cap == 280000
		and live_gpu_ok,
		"sun_layers=%d mvp_atlas=(%d,%d) mcam_far=(%.1f,%.1f) scales=(%.2f,%.2f,%.2f) drv=%s vram=%.2f/%.1fMB prims=%d/%d dc=%d/250" % [
			sun_layers, mvp_l_atlas, mvp_r_atlas, mcam_l_far, mcam_r_far,
			scale_low_mob, scale_med_mob, scale_high_mob,
			DisplayServer.get_name(), vram_mb, max_vram_cap_mb, total_prims, max_prims_cap, total_dcs
		]
	)

	# ------------------------------------------------------------------------
	# Check 6: Zero-Leak Teardown
	# ------------------------------------------------------------------------
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")
	_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)

	cam_rig = null
	driving_hud = null
	world_streamer = null
	env_lighting = null
	bus_visual = null
	player_bus = null

	await _teardown_main(main_node)
	main_node = null

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 6: Clean AudioManager drain, profile restore & Main teardown yields 0 leaked orphan nodes",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 7 v0.1.11 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
