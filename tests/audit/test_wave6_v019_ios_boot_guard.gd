extends SceneTree

# Wave 6 v0.1.10 iOS Boot Splash, #125817 Shader Pre-Warmer, MoltenVK Driver & Material-Attribute Safety Gate
# Verifies:
# 1. ProjectSettings & export_presets.cfg v0.1.10 iOS boot-safety invariants
#    (version="0.1.10", main_scene="res://scenes/BootSplash.tscn", worker_pool/max_threads>=32,
#     driver.ios="vulkan", msaa_3d=0, import_etc2_astc=true, 7/7 empty signing placeholders)
# 2. ProfileState.ensure_shader_cache_version_currency isolated upgrade purge ("0.1.9" -> "0.1.10"),
#    same-version preservation ("0.1.10" -> false), traversal rejection, and temp cleanup
# 3. Simulated upgraded iPhone player profile + res://scenes/BootSplash.tscn fast Frame 1
#    (< 500 ms, 0 Node3D, 0 SubViewport), 4-phase sequential pre-warmer (>= 38 shaders, >= 18 assets),
#    BUG-V019-P2-01 parent_node == tree.root current_scene guard, and clean transition to Main
# 4. Main scene integrity after BootSplash transition (EnvironmentLighting, WorldStreamer,
#    PlayerBus, BusVisual 55/55 contract nodes incl. ParkingBrakeLever & Door_Front_Arm,
#    DrivingHUD, SettingsModal, modular_config["dash_trim_style"] == "carbon")
# 5. PlayerBus.count_material_attribute_mismatches() == 0 in both "carbon" and "wood",
#    preserving Dual-UV AO (ao_enabled + ao_on_uv2) on Cockpit_Interior / Dash_Trim_Inlay /
#    SteeringWheel and clearcoat + AO + normal map on Body_Chassis livery_body
# 6. Clean AudioManager drain + Main teardown with 0 leaked orphan nodes (orphan_delta == 0)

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


func _find_first_mesh(node: Node) -> MeshInstance3D:
	if node == null:
		return null
	if node is MeshInstance3D:
		return node as MeshInstance3D
	for child: Node in node.get_children():
		var found: MeshInstance3D = _find_first_mesh(child)
		if found != null:
			return found
	return null


func _inspect_dual_uv_ao(target_node: Node, mat_name_substr: String) -> Dictionary:
	var mi: MeshInstance3D = _find_first_mesh(target_node)
	if mi == null or mi.mesh == null or mi.mesh.get_surface_count() <= 0:
		return {"found": false, "ok": false, "reason": "missing_mesh"}

	var needle: String = mat_name_substr.to_lower()
	var surf_count: int = mi.mesh.get_surface_count()
	var matched_surface: int = -1
	var matched_mat: StandardMaterial3D = null

	for s: int in range(surf_count):
		var act_mat: Material = mi.get_active_material(s)
		var base_mat: Material = mi.mesh.surface_get_material(s)
		var act_name: String = act_mat.resource_name.to_lower() if act_mat != null else ""
		var base_name: String = base_mat.resource_name.to_lower() if base_mat != null else ""
		if (act_name.contains(needle) or base_name.contains(needle)) and act_mat is StandardMaterial3D:
			matched_surface = s
			matched_mat = act_mat as StandardMaterial3D
			break

	if matched_mat == null and surf_count == 1:
		var fb: Material = mi.get_active_material(0)
		if fb is StandardMaterial3D:
			matched_surface = 0
			matched_mat = fb as StandardMaterial3D

	if matched_mat == null or matched_surface < 0:
		return {"found": false, "ok": false, "reason": "mat_not_found:%s" % mat_name_substr}

	var arrays: Array = mi.mesh.surface_get_arrays(matched_surface)
	var uv2_count: int = 0
	if arrays.size() > Mesh.ARRAY_TEX_UV2:
		var uv2_v: Variant = arrays[Mesh.ARRAY_TEX_UV2]
		if uv2_v is PackedVector2Array:
			uv2_count = (uv2_v as PackedVector2Array).size()

	var ao_en: bool = matched_mat.ao_enabled
	var ao_uv2: bool = matched_mat.ao_on_uv2
	var has_ao_tex: bool = matched_mat.ao_texture != null
	var ok: bool = uv2_count > 0 and ao_en and ao_uv2 and has_ao_tex
	return {
		"found": true,
		"ok": ok,
		"uv2_count": uv2_count,
		"ao_enabled": ao_en,
		"ao_on_uv2": ao_uv2,
		"has_ao_tex": has_ao_tex,
	}


func _inspect_body_livery_pbr(target_node: Node) -> Dictionary:
	var mi: MeshInstance3D = _find_first_mesh(target_node)
	if mi == null or mi.mesh == null:
		return {"found": false, "ok": false, "reason": "missing_mesh"}

	var matched_mat: StandardMaterial3D = null
	if mi.material_override is StandardMaterial3D and mi.material_override.resource_name.to_lower().contains("livery_body"):
		matched_mat = mi.material_override as StandardMaterial3D
	else:
		var surf_count: int = mi.mesh.get_surface_count()
		for s: int in range(surf_count):
			var act_mat: Material = mi.get_active_material(s)
			var base_mat: Material = mi.mesh.surface_get_material(s)
			var act_name: String = act_mat.resource_name.to_lower() if act_mat != null else ""
			var base_name: String = base_mat.resource_name.to_lower() if base_mat != null else ""
			if (act_name.contains("livery_body") or base_name.contains("livery_body")) and act_mat is StandardMaterial3D:
				matched_mat = act_mat as StandardMaterial3D
				break

	if matched_mat == null:
		return {"found": false, "ok": false, "reason": "livery_body_not_found"}

	var cc_en: bool = matched_mat.clearcoat_enabled
	var ao_en: bool = matched_mat.ao_enabled and matched_mat.ao_texture != null
	var norm_en: bool = matched_mat.normal_enabled and matched_mat.normal_texture != null
	return {
		"found": true,
		"ok": cc_en and ao_en and norm_en,
		"clearcoat_enabled": cc_en,
		"ao_enabled": ao_en,
		"normal_enabled": norm_en,
	}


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
	print("=== BSVN WAVE 6 v0.1.10 iOS BOOT SPLASH, SHADER PRE-WARMER & DRIVER GUARD GATE ===")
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
		print("=== BSVN WAVE 6 v0.1.10 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	# ------------------------------------------------------------------------
	# Check 1: ProjectSettings & export_presets.cfg v0.1.10 iOS Boot Invariants
	# ------------------------------------------------------------------------
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var main_scene_setting: String = str(ProjectSettings.get_setting("application/run/main_scene", ""))
	var worker_max_threads: int = int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	var ios_driver: String = str(ProjectSettings.get_setting("rendering/rendering_device/driver.ios", ""))
	var msaa_3d: int = int(ProjectSettings.get_setting("rendering/anti_aliasing/quality/msaa_3d", -1))
	var etc2_astc: bool = bool(ProjectSettings.get_setting("rendering/textures/vram_compression/import_etc2_astc", false))

	var proj_cfg := ConfigFile.new()
	var proj_err: Error = proj_cfg.load("res://project.godot")
	var raw_worker_max_threads: int = int(proj_cfg.get_value("threading", "worker_pool/max_threads", -1)) if proj_err == OK else -1
	var raw_ios_driver: String = str(proj_cfg.get_value("rendering", "rendering_device/driver.ios", "")) if proj_err == OK else ""
	var raw_msaa_3d: int = int(proj_cfg.get_value("rendering", "anti_aliasing/quality/msaa_3d", -1)) if proj_err == OK else -1
	proj_cfg = null

	var exp_cfg := ConfigFile.new()
	var exp_err: Error = exp_cfg.load("res://export_presets.cfg")
	var ios_short_ver: String = str(exp_cfg.get_value("preset.0.options", "application/short_version", "")) if exp_err == OK else ""
	var ios_build_ver: String = str(exp_cfg.get_value("preset.0.options", "application/version", "")) if exp_err == OK else ""
	var and_ver_name: String = str(exp_cfg.get_value("preset.1.options", "version/name", "")) if exp_err == OK else ""
	var and_ver_code: int = int(exp_cfg.get_value("preset.1.options", "version/code", -1)) if exp_err == OK else -1
	var ios_excl: String = str(exp_cfg.get_value("preset.0", "exclude_filter", "")) if exp_err == OK else ""
	var and_excl: String = str(exp_cfg.get_value("preset.1", "exclude_filter", "")) if exp_err == OK else ""
	exp_cfg = null

	var raw_export_text: String = FileAccess.get_file_as_string("res://export_presets.cfg") if FileAccess.file_exists("res://export_presets.cfg") else ""
	var placeholders_ok: bool = (
		raw_export_text.count('application/app_store_team_id=""') == 1
		and raw_export_text.count('keystore/debug=""') == 1
		and raw_export_text.count('keystore/debug_user=""') == 1
		and raw_export_text.count('keystore/debug_password=""') == 1
		and raw_export_text.count('keystore/release=""') == 1
		and raw_export_text.count('keystore/release_user=""') == 1
		and raw_export_text.count('keystore/release_password=""') == 1
	)

	_check(
		"Check 1: ProjectSettings & export_presets.cfg enforce v0.1.10 BootSplash.tscn, worker_pool/max_threads>=32, driver.ios=vulkan, msaa_3d=0, ETC2/ASTC=true & 7/7 signing placeholders",
		cfg_ver == "0.1.10"
		and main_scene_setting == "res://scenes/BootSplash.tscn"
		and worker_max_threads >= 32
		and ios_driver == "vulkan"
		and msaa_3d == 0
		and etc2_astc == true
		and proj_err == OK
		and raw_worker_max_threads >= 32
		and raw_ios_driver == "vulkan"
		and raw_msaa_3d == 0
		and exp_err == OK
		and ios_short_ver == "0.1.10"
		and ios_build_ver == "7"
		and and_ver_name == "0.1.10"
		and and_ver_code == 7
		and ios_excl.contains("assets/models/buses/staging/*")
		and and_excl.contains("assets/models/buses/staging/*")
		and placeholders_ok,
		"ver=%s main=%s threads=(%d,%d) ios_drv=(%s,%s) msaa=(%d,%d) astc=%s ios=(%s,%s) and=(%s,%d) placeholders=%s" % [
			cfg_ver, main_scene_setting, worker_max_threads, raw_worker_max_threads,
			ios_driver, raw_ios_driver, msaa_3d, raw_msaa_3d, str(etc2_astc),
			ios_short_ver, ios_build_ver, and_ver_name, and_ver_code, str(placeholders_ok)
		]
	)

	# ------------------------------------------------------------------------
	# Check 2: ProfileState.ensure_shader_cache_version_currency Upgrade Purge & Preservation
	# ------------------------------------------------------------------------
	var qa_scache_root: String = "user://_qa_wave6_scache"
	var qa_scache_root_abs: String = ProjectSettings.globalize_path(qa_scache_root)
	_remove_abs_tree(qa_scache_root_abs)

	var qa_cache_dir: String = qa_scache_root + "/shader_cache"
	var qa_nested_dir: String = qa_cache_dir + "/SceneForwardMobileShaderRD"
	var qa_nested_abs: String = ProjectSettings.globalize_path(qa_nested_dir)
	var qa_dummy_path: String = qa_nested_dir + "/dummy.cache"
	var qa_fresh_path: String = qa_nested_dir + "/fresh.cache"
	var qa_ver_path: String = qa_scache_root + "/ver.txt"

	DirAccess.make_dir_recursive_absolute(qa_nested_abs)
	var f_ver_seed: FileAccess = FileAccess.open(qa_ver_path, FileAccess.WRITE)
	if f_ver_seed != null:
		f_ver_seed.store_string("0.1.9")
		f_ver_seed.close()
	var f_dummy: FileAccess = FileAccess.open(qa_dummy_path, FileAccess.WRITE)
	if f_dummy != null:
		f_dummy.store_string("stale_v019_pipeline_cache")
		f_dummy.close()
	var seeded_dummy_ok: bool = FileAccess.file_exists(qa_dummy_path)

	var has_scache_api: bool = ps.has_method("ensure_shader_cache_version_currency")
	var upgrade_returned_true: bool = false
	var dummy_deleted_ok: bool = false
	var stamped_ver_0110: String = ""
	var repeat_returned_false: bool = true
	var fresh_preserved_ok: bool = false
	var traversal_rejected_ok: bool = false

	if has_scache_api:
		upgrade_returned_true = bool(ps.call("ensure_shader_cache_version_currency", "0.1.10", qa_cache_dir, qa_ver_path))
		dummy_deleted_ok = not FileAccess.file_exists(qa_dummy_path)
		stamped_ver_0110 = FileAccess.get_file_as_string(qa_ver_path).strip_edges() if FileAccess.file_exists(qa_ver_path) else ""

		DirAccess.make_dir_recursive_absolute(qa_nested_abs)
		var f_fresh: FileAccess = FileAccess.open(qa_fresh_path, FileAccess.WRITE)
		if f_fresh != null:
			f_fresh.store_string("fresh_v0110_moltenvk_cache")
			f_fresh.close()
		repeat_returned_false = not bool(ps.call("ensure_shader_cache_version_currency", "0.1.10", qa_cache_dir, qa_ver_path))
		fresh_preserved_ok = FileAccess.file_exists(qa_fresh_path)
		traversal_rejected_ok = not bool(ps.call("ensure_shader_cache_version_currency", "0.1.10", "user://_qa_wave6_scache/../shader_cache", qa_ver_path))

	_remove_abs_tree(qa_scache_root_abs)
	var cleaned_scache_tmp: bool = not DirAccess.dir_exists_absolute(qa_scache_root_abs)

	_check(
		"Check 2: ProfileState.ensure_shader_cache_version_currency purges stale 0.1.9 cache on 0.1.10 upgrade, preserves fresh 0.1.10 cache, rejects traversal & cleans temp",
		has_scache_api
		and seeded_dummy_ok
		and upgrade_returned_true
		and dummy_deleted_ok
		and stamped_ver_0110 == "0.1.10"
		and repeat_returned_false
		and fresh_preserved_ok
		and traversal_rejected_ok
		and cleaned_scache_tmp,
		"api=%s seeded=%s upg=%s del=%s ver=%s rep_false=%s fresh=%s trav_rej=%s clean=%s" % [
			str(has_scache_api), str(seeded_dummy_ok), str(upgrade_returned_true),
			str(dummy_deleted_ok), stamped_ver_0110, str(repeat_returned_false),
			str(fresh_preserved_ok), str(traversal_rejected_ok), str(cleaned_scache_tmp)
		]
	)

	# ------------------------------------------------------------------------
	# Check 3: Upgraded iPhone Profile + BootSplash.tscn 4-Phase Pre-Warmer, BUG-V019-P2-01 Guard & Main Handover
	# ------------------------------------------------------------------------
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")
	ps.set("steering_mode", 1)
	ps.set("gearbox_mode", 1)
	ps.set("bus_dash_trim_style", "carbon")
	ps.set("mirrors_enabled", true)
	ps.set("graphics_quality", "high")
	if ps.has_method("save_profile"):
		ps.call("save_profile")

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var t_splash_0_usec: int = Time.get_ticks_usec()
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	if splash_ps == null:
		_check("Check 3: BootSplash.tscn fast 2D Frame 1, 4-Phase shader pre-warmer & transition to Main", false, "BootSplash.tscn_load_failed")
		if ps.has_method("reset_to_defaults"):
			ps.call("reset_to_defaults")
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 6 v0.1.10 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var splash_node: Node = splash_ps.instantiate()
	splash_ps = null
	var splash_is_2d_control: bool = splash_node is Control
	var has_warmer_apis: bool = (
		splash_node.has_method("get_warmed_shader_count")
		and splash_node.has_method("get_preloaded_asset_count")
	)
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
	var initial_counts: Vector2i = _sample_boot_splash_counters(splash_id)
	if initial_counts.x > max_warmed_shaders:
		max_warmed_shaders = initial_counts.x
	if initial_counts.y > max_preloaded_assets:
		max_preloaded_assets = initial_counts.y

	var transition_frame: int = -1
	var t_wait_0: int = Time.get_ticks_msec()
	var f_idx: int = 0
	while (Time.get_ticks_msec() - t_wait_0) < 25000:
		var live_counts: Vector2i = _sample_boot_splash_counters(splash_id)
		if live_counts.x > max_warmed_shaders:
			max_warmed_shaders = live_counts.x
		if live_counts.y > max_preloaded_assets:
			max_preloaded_assets = live_counts.y

		var pbus_probe: Node = root.find_child("PlayerBus", true, false)
		var has_pbus: bool = pbus_probe != null
		pbus_probe = null
		if has_pbus and not is_instance_id_valid(splash_id):
			transition_frame = f_idx
			break
		f_idx += 1
		await process_frame

	if transition_frame < 0 and root.find_child("PlayerBus", true, false) != null:
		await _step_process(2)
		if not is_instance_id_valid(splash_id):
			transition_frame = f_idx

	await _step_process(3)
	await _step_physics(3)

	var main_node: Node = root.get_node_or_null("Main")
	if main_node == null:
		var pbus_any: Node = root.find_child("PlayerBus", true, false)
		if pbus_any != null and pbus_any.get_parent() != null:
			main_node = pbus_any.get_parent().get_parent()

	var splash_freed_ok: bool = (not is_instance_id_valid(splash_id)) and (root.get_node_or_null("BootSplash") == null)
	var current_scene_bound_ok: bool = (main_node != null and current_scene == main_node)
	var boot_splash_src: String = FileAccess.get_file_as_string("res://scenes/BootSplash.gd") if FileAccess.file_exists("res://scenes/BootSplash.gd") else ""
	var has_root_parent_guard: bool = (
		boot_splash_src.contains("parent_node == tree.root")
		or boot_splash_src.contains("tree.root == parent_node")
		or boot_splash_src.contains("== get_tree().root")
	)
	var bug_p2_01_guard_ok: bool = current_scene_bound_ok and has_root_parent_guard

	_check(
		"Check 3: BootSplash.tscn presents pure-2D Frame 1 (< 500 ms, 0 Node3D, 0 SubViewport), pre-warms >= 38 shaders & >= 18 assets, enforces BUG-V019-P2-01 guard & transitions cleanly to Main",
		splash_is_2d_control
		and has_warmer_apis
		and int(splash_tree_counts["node3d"]) == 0
		and int(splash_tree_counts["subvp"]) == 0
		and frame1_ms < 500.0
		and max_warmed_shaders >= 38
		and max_preloaded_assets >= 18
		and transition_frame >= 0
		and main_node != null
		and splash_freed_ok
		and bug_p2_01_guard_ok,
		"is_ctrl=%s apis=%s 3d=%d subvp=%d frame1_ms=%.2f shaders=%d assets=%d trans_frame=%d main=%s splash_freed=%s p2_01_guard=%s" % [
			str(splash_is_2d_control),
			str(has_warmer_apis),
			int(splash_tree_counts["node3d"]),
			int(splash_tree_counts["subvp"]),
			frame1_ms,
			max_warmed_shaders,
			max_preloaded_assets,
			transition_frame,
			str(main_node != null),
			str(splash_freed_ok),
			str(bug_p2_01_guard_ok)
		]
	)

	if main_node == null:
		if is_instance_id_valid(splash_id):
			var leftover_splash: Object = instance_from_id(splash_id)
			if leftover_splash is Node:
				await _teardown_main(leftover_splash as Node)
		if ps.has_method("reset_to_defaults"):
			ps.call("reset_to_defaults")
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 6 v0.1.10 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# ------------------------------------------------------------------------
	# Check 4: Main Scene Integrity After BootSplash Transition With Upgraded iPhone Profile
	# ------------------------------------------------------------------------
	var env_lighting: Node3D = main_node.get_node_or_null("WorldContainer/EnvironmentLighting") as Node3D
	var world_streamer: Node3D = main_node.get_node_or_null("WorldContainer/WorldStreamer") as Node3D
	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var driving_hud: Control = main_node.get_node_or_null("UILayer/DrivingHUD") as Control
	var settings_modal: Control = main_node.get_node_or_null("UILayer/SettingsModal") as Control

	var required_55_nodes: Array[String] = [
		"Body_Chassis", "Cockpit_Interior", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR",
		"SteeringWheel", "Wiper_L", "Wiper_R", "Door_Front", "Door_Mid", "Mirror_L", "Mirror_R",
		"MirrorSurface_L", "MirrorSurface_R", "Needle_Speed", "Needle_RPM", "GearLever",
		"Dash_LCD_Surface", "Light_Head_L", "Light_Head_R", "Light_Brake_L", "Light_Brake_R",
		"Light_Turn_FL", "Light_Turn_FR", "Light_Turn_RL", "Light_Turn_RR", "Light_Reverse_L",
		"Light_Reverse_R", "Dash_Backlight", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard",
		"Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
		"Stalk_Left", "Stalk_Right", "Pedal_Gas", "Pedal_Brake", "Dash_Trim_Inlay",
		"ParkingBrakeLever", "Door_Front_Arm", "Anchor_CockpitEye", "Socket_Grille",
		"Socket_SunVisor", "Socket_LedBoard", "Socket_CabinInterior", "Socket_PlateFront",
		"Socket_PlateRear", "Socket_Mirrors", "Socket_Wheels", "Socket_RoofAC",
	]
	var missing_nodes: Array[String] = []
	if bus_visual != null:
		for nname: String in required_55_nodes:
			if bus_visual.find_child(nname, true, false) == null:
				missing_nodes.append(nname)
	else:
		missing_nodes.append("BusVisual")

	var mod_cfg: Dictionary = player_bus.call("get_modular_config") as Dictionary if (player_bus != null and player_bus.has_method("get_modular_config")) else {}
	var active_trim_style: String = str(mod_cfg.get("dash_trim_style", ""))
	var bus_gearbox_mode: int = int(player_bus.get("gearbox_mode")) if player_bus != null else -1
	var prof_steer_mode: int = int(ps.get("steering_mode"))

	_check(
		"Check 4: Main scene systems & 55/55 BusVisual contract nodes active after BootSplash with upgraded iPhone profile (dash_trim_style=carbon, gearbox=1, steer=1)",
		env_lighting != null
		and world_streamer != null
		and player_bus != null
		and bus_visual != null
		and driving_hud != null
		and settings_modal != null
		and required_55_nodes.size() == 55
		and missing_nodes.is_empty()
		and active_trim_style == "carbon"
		and bus_gearbox_mode == 1
		and prof_steer_mode == 1,
		"env=%s ws=%s bus=%s vis=%s hud=%s sm=%s missing=%s trim=%s gear_mode=%d steer_mode=%d" % [
			str(env_lighting != null), str(world_streamer != null), str(player_bus != null),
			str(bus_visual != null), str(driving_hud != null), str(settings_modal != null),
			str(missing_nodes), active_trim_style, bus_gearbox_mode, prof_steer_mode
		]
	)

	# ------------------------------------------------------------------------
	# Check 5: Vertex-Format vs Material-Attribute Parity (0 Mismatches) & PBR Preservation
	# ------------------------------------------------------------------------
	var has_mismatch_api: bool = player_bus != null and player_bus.has_method("count_material_attribute_mismatches")
	var mismatches_carbon: int = int(player_bus.call("count_material_attribute_mismatches")) if has_mismatch_api else -1

	var cockpit_node: Node = bus_visual.find_child("Cockpit_Interior", true, false) if bus_visual != null else null
	var dash_inlay_node: Node = bus_visual.find_child("Dash_Trim_Inlay", true, false) if bus_visual != null else null
	var swheel_node: Node = bus_visual.find_child("SteeringWheel", true, false) if bus_visual != null else null
	var body_chassis_node: Node = bus_visual.find_child("Body_Chassis", true, false) if bus_visual != null else null

	var trim_uv2_carbon: Dictionary = _inspect_dual_uv_ao(dash_inlay_node, "mat_dash_trim")

	if player_bus != null and player_bus.has_method("apply_modular_config"):
		player_bus.call("apply_modular_config", {"dash_trim_style": "wood"})
		await _step_process(1)

	var mismatches_wood: int = int(player_bus.call("count_material_attribute_mismatches")) if has_mismatch_api else -1
	var dash_uv2_wood: Dictionary = _inspect_dual_uv_ao(cockpit_node, "mat_interior_dash")
	var trim_uv2_wood: Dictionary = _inspect_dual_uv_ao(dash_inlay_node, "mat_dash_trim")
	var swheel_uv2_wood: Dictionary = _inspect_dual_uv_ao(swheel_node, "mat_swheel_leather")
	var body_livery_pbr: Dictionary = _inspect_body_livery_pbr(body_chassis_node)

	_check(
		"Check 5: PlayerBus.count_material_attribute_mismatches() == 0 (carbon & wood) while preserving Dual-UV AO & exterior clearcoat/AO/normal PBR",
		has_mismatch_api
		and mismatches_carbon == 0
		and mismatches_wood == 0
		and bool(trim_uv2_carbon["ok"])
		and bool(dash_uv2_wood["ok"])
		and bool(trim_uv2_wood["ok"])
		and bool(swheel_uv2_wood["ok"])
		and bool(body_livery_pbr["ok"]),
		"api=%s mis_carbon=%d mis_wood=%d trim_c=%s dash=%s trim_w=%s swheel=%s body=%s" % [
			str(has_mismatch_api), mismatches_carbon, mismatches_wood,
			str(trim_uv2_carbon), str(dash_uv2_wood), str(trim_uv2_wood),
			str(swheel_uv2_wood), str(body_livery_pbr)
		]
	)

	# ------------------------------------------------------------------------
	# Check 6: Clean Teardown & Zero Leaked Orphan Nodes
	# ------------------------------------------------------------------------
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")
	_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)

	cockpit_node = null
	dash_inlay_node = null
	swheel_node = null
	body_chassis_node = null
	settings_modal = null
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
		"Check 6: Clean AudioManager drain & Main teardown yields 0 leaked orphan nodes",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 6 v0.1.10 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
