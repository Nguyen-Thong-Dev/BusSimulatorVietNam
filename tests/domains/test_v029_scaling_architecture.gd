extends SceneTree

# Domain Suite [26/26]: v0.2.9 Scaling Architecture Hardening
# Verifies all 4 Part I scaling milestones:
#   1. Data-Driven SectorAssetCatalog (res://data/world_catalogs/*.json: Base + rt01 + runtime rt02 override + DataCatalog reload)
#   2. Live >8 km Floating-Origin Rebase end-to-end (SectorStreamer, WorldStreamer, VehiclePhysics velocity preserved,
#      CameraRig 0-snap, TripSessionTracker 0-jump, FieldInteractController, HudMiniMap2D, HudFullRouteMap,
#      EventBus.world_origin_rebased, & shader world_origin_offset uniforms incl. vn_terrain_splat)
#   3. 1-Route-1-Pack DLC manifest depends_on validation & merge preservation
#   4. v0.3.0+ Traffic AI & Economy pooling / spatial streaming budgets in GameConstants
#   5. Zero ObjectDB / orphan node leaks

const _GC := preload("res://core/GameConstants.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")
const _RoadMatsScript := preload("res://world/road/RoadMaterialsFactory.gd")
const _DlcLoaderScript := preload("res://core/dlc/DlcManifestLoader.gd")
const _GT := preload("res://ui/GameTheme.gd")

var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	call_deferred("_run_suite")


func _check(label: String, ok: bool, detail: String = "") -> void:
	if ok:
		_passed += 1
		print("[PASS] %s%s" % [label, (" (%s)" % detail) if not detail.is_empty() else ""])
	else:
		_failed += 1
		print("[FAIL] %s%s" % [label, (" (%s)" % detail) if not detail.is_empty() else ""])


func _run_check_1_data_driven_catalog() -> void:
	var loaded_cnt: int = _Catalog.reload_catalogs()
	var paths: PackedStringArray = _Catalog.get_loaded_catalog_paths()
	var cat: Dictionary = _Catalog.get_asset_catalog()
	var batch_map: Dictionary = _Catalog.get_batch_glb_map()
	var hero_map: Dictionary = _Catalog.get_hero_glb_map()
	var pads: Array = _Catalog.get_hero_pad_rules()
	var vis_ov: Array = _Catalog.get_vis_range_overrides()
	var boxes: Array = _Catalog.get_custom_box_colliders()
	var lamps: Array = _Catalog.get_hero_lamp_rules()

	var box_vec_ok: bool = false
	if not boxes.is_empty():
		var first_spec: Array = boxes[0] as Array
		var shapes: Array = first_spec[1] as Array
		if not shapes.is_empty():
			var b0: Array = shapes[0] as Array
			box_vec_ok = (b0[1] is Vector3) and (b0[2] is Vector3)

	var lamp_vec_ok: bool = false
	if not lamps.is_empty():
		var l0: Array = lamps[0] as Array
		var offs: Array = l0[1] as Array
		lamp_vec_ok = (not offs.is_empty()) and (offs[0] is Vector3)

	# Simulate future rt02 DLC catalog JSON override in user:// temp dir (zero Base GDScript edits!)
	var tmp_dir: String = "user://v029_tmp_catalog_test"
	var abs_tmp: String = ProjectSettings.globalize_path(tmp_dir)
	DirAccess.make_dir_recursive_absolute(abs_tmp)
	var base_f: FileAccess = FileAccess.open(tmp_dir + "/00_base.json", FileAccess.WRITE)
	if base_f != null:
		base_f.store_string(JSON.stringify({
			"schema_version": 1, "catalog_id": "tmp_base", "priority": 0,
			"asset_catalog": {"kit_shared": "res://assets/world_vn/buildings/kit_vn_townhouse_a.glb"},
			"vis_range_overrides": [["kit_shared", 250.0]],
		}))
		base_f.close()
	var rt02_f: FileAccess = FileAccess.open(tmp_dir + "/10_rt02_mientay.json", FileAccess.WRITE)
	if rt02_f != null:
		rt02_f.store_string(JSON.stringify({
			"schema_version": 1, "catalog_id": "rt02_world_vn", "priority": 20,
			"asset_catalog": {
				"kit_shared": "res://assets/world_vn/buildings/kit_vn_townhouse_b.glb",
				"hero_cau_my_thuan": "res://assets/world_vn_rt02/heroes/hero_cau_my_thuan.glb",
			},
			"vis_range_overrides": [["hero_cau_my_thuan", 900.0]],
		}))
		rt02_f.close()

	var tmp_cnt: int = _Catalog.reload_catalogs(tmp_dir)
	var tmp_cat: Dictionary = _Catalog.get_asset_catalog()
	var rt02_override_ok: bool = (
		tmp_cnt == 2
		and str(tmp_cat.get("kit_shared", "")) == "res://assets/world_vn/buildings/kit_vn_townhouse_b.glb"
		and str(tmp_cat.get("hero_cau_my_thuan", "")) == "res://assets/world_vn_rt02/heroes/hero_cau_my_thuan.glb"
	)
	DirAccess.remove_absolute(abs_tmp.path_join("00_base.json"))
	DirAccess.remove_absolute(abs_tmp.path_join("10_rt02_mientay.json"))
	DirAccess.remove_absolute(abs_tmp)

	# Restore default res://data/world_catalogs via DataCatalog.reload_all()
	var dc: Node = root.get_node_or_null("DataCatalog")
	if dc != null and dc.has_method("reload_all"):
		dc.call("reload_all")
	else:
		_Catalog.reload_catalogs()
	var restored_cnt: int = _Catalog.get_asset_catalog().size()

	_check(
		"Check 1: Data-Driven SectorAssetCatalog JSON (>=171 GLBs, Vector3 parse, rt02 DLC override & DataCatalog reload)",
		loaded_cnt >= 2 and paths.size() >= 2 and cat.size() >= 171 and batch_map.size() >= 8 and hero_map.size() >= 50
			and pads.size() >= 30 and vis_ov.size() >= 40 and box_vec_ok and lamp_vec_ok and rt02_override_ok and restored_cnt >= 171,
		"loaded=%d cat=%d batch=%d hero=%d pads=%d vis=%d vec=%s/%s rt02=%s restored=%d" % [
			loaded_cnt, cat.size(), batch_map.size(), hero_map.size(), pads.size(), vis_ov.size(),
			str(box_vec_ok), str(lamp_vec_ok), str(rt02_override_ok), restored_cnt,
		]
	)


func _run_check_2_live_floating_origin_rebase() -> void:
	# Part A: Shader world_origin_offset uniform check (including vn_terrain_splat.gdshader)
	var rm: RefCounted = _RoadMatsScript.new()
	rm.call("init_shared_materials")
	var test_u: Vector3 = Vector3(8450.0, 0.0, -5120.0)
	rm.call("set_world_origin_offset", test_u)
	var mt: Material = rm.get("mat_terrain") as Material
	var mm: Material = rm.get("mat_markings") as Material
	var terrain_u_ok: bool = (mt is ShaderMaterial) and ((mt as ShaderMaterial).get_shader_parameter("world_origin_offset") as Vector3).is_equal_approx(test_u)
	var markings_u_ok: bool = (mm is ShaderMaterial) and ((mm as ShaderMaterial).get_shader_parameter("world_origin_offset") as Vector3).is_equal_approx(test_u)
	rm.call("clear_materials")

	# Part B: Full live Main.tscn > 8,000 m rebase verification (rt01_saigon_dalat)
	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var save_path: String = _GC.SAVE_FILE_PATH
	var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}

	if ps != null:
		ps.set("pending_launch_config", {"route_id": "rt01_saigon_dalat", "zone_id": "nga_tu_bon_nuoc", "time_preset": 0})

	var rebase_events: Array = []
	var cb: Callable = func(d: Vector3, tot: Vector3) -> void:
		rebase_events.append({"delta": d, "total": tot})
	if eb != null and eb.has_signal("world_origin_rebased"):
		eb.connect("world_origin_rebased", cb)

	var main_packed: PackedScene = ResourceLoader.load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_packed.instantiate() if main_packed != null else null
	if main_inst != null:
		root.add_child(main_inst)
	for _f: int in range(6):
		await process_frame

	var ws: Node = main_inst.get("_world_streamer") as Node
	var bus: Node = main_inst.get("_bus_controller") as Node
	var hud: Node = main_inst.get("_driving_hud") as Node
	var fmap: Node = main_inst.get("_full_route_map") as Node
	var fic: Node = main_inst.get("_field_interact") as Node
	var trip: RefCounted = main_inst.get("_trip_tracker") as RefCounted
	var phys: RigidBody3D = bus.call("get_physics") as RigidBody3D if (bus != null and bus.has_method("get_physics")) else null
	var cam_rig: Node = bus.call("get_camera_rig") as Node if (bus != null and bus.has_method("get_camera_rig")) else null

	var setup_ok: bool = (ws != null and bus != null and phys != null and cam_rig != null and hud != null and fmap != null and fic != null and trip != null)
	var vel_ok: bool = false
	var pos_ok: bool = false
	var cam_ok: bool = false
	var trip_ok: bool = false
	var map_ok: bool = false
	var fic_ok: bool = false
	var sig_ok: bool = false
	var restart_ok: bool = false
	var nonfinite_ok: bool = false
	var detail_s: String = ""

	if setup_ok:
		var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
		# Wait for neighbor sectors (seg_01 & seg_02b) threaded loads to finish before measuring 1-frame rebase invariance
		for _w: int in range(80):
			var st0: Dictionary = ws.call("get_world_stats") as Dictionary
			if int(st0.get("pending_sector_loads", 0)) == 0:
				break
			await process_frame
		# Pump 4 warmup frames so Vulkan GPU uploads settle before moving & measuring post-rebase camera continuity
		for _wu: int in range(4):
			await process_frame
		# Ensure Live Vulkan unfocused window auto-pause (NOTIFICATION_APPLICATION_FOCUS_OUT) does not stall Main._process()
		var pmenu: Node = main_inst.get("_pause_menu") as Node
		if pmenu != null and pmenu.has_method("is_open") and bool(pmenu.call("is_open")):
			pmenu.call("close_pause")
		paused = false

		# Verify non-finite focus_pos guard (AUDIT-V029-P2-01)
		var nan_delta: Vector3 = ws.call("check_and_rebase_origin", Vector3(INF, 0.0, NAN)) as Vector3
		nonfinite_ok = (nan_delta == Vector3.ZERO)

		# Move bus beyond ORIGIN_REBASE_THRESHOLD_M (8,000 m) horizontally with live driving velocity!
		# Spawning at nga_tu_bon_nuoc (s=6,950 m < 8,000 m) already preloads seg_02b naturally (<1,150 m ahead).
		var far_route_pos: Vector3 = Vector3(6800.0, 16.5, -6200.0) # hypot = 9,202.2 m > 8,000 m
		var main_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
		var cam_rel_before: Vector3 = (main_cam.global_position - phys.global_position) if main_cam != null else Vector3.ZERO
		var move_vel: Vector3 = Vector3(12.0, 0.0, -14.0) # ~66.4 km/h
		var xf_far: Transform3D = phys.global_transform
		xf_far.origin = far_route_pos
		phys.global_transform = xf_far
		PhysicsServer3D.body_set_state(phys.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, xf_far)
		phys.linear_velocity = move_vel
		PhysicsServer3D.body_set_state(phys.get_rid(), PhysicsServer3D.BODY_STATE_LINEAR_VELOCITY, move_vel)
		if main_cam != null:
			main_cam.global_position = far_route_pos + cam_rel_before
		trip.call("reset_trip", "nga_tu_bon_nuoc", far_route_pos, 200.0, 1.0)

		# Step the rebase frame: Main._process() triggers _apply_live_origin_rebase() & CameraRig._process() syncs on this frame.
		# On Live Vulkan, measure at frame_post_draw so zero extra physics ticks advance before CameraRig syncs!
		if is_headless:
			await process_frame
		else:
			await RenderingServer.frame_post_draw

		var total_off: Vector3 = ws.call("get_route_world_offset") as Vector3
		var rebased_pos: Vector3 = phys.global_position
		var recovered_route_pos: Vector3 = rebased_pos + total_off
		var vel_d_rebase: float = (phys.linear_velocity - move_vel).length()
		pos_ok = total_off.length() > _GC.ORIGIN_REBASE_THRESHOLD_M and Vector2(rebased_pos.x, rebased_pos.z).length() < 50.0 and Vector2(recovered_route_pos.x - far_route_pos.x, recovered_route_pos.z - far_route_pos.z).length() < 5.0
		vel_ok = vel_d_rebase < 1.5

		var cam_rel_after: Vector3 = (main_cam.global_position - phys.global_position) if main_cam != null else Vector3.ZERO
		cam_ok = (main_cam != null) and cam_rel_after.distance_to(cam_rel_before) < 0.8

		var trip_dist: float = float(trip.get("trip_distance_m"))
		trip_ok = trip_dist >= 0.0 and trip_dist < 5.0 # 0.00 m 9 km jump!

		var fic_off: Vector3 = fic.call("get_world_origin_offset") as Vector3
		fic_ok = fic_off.is_equal_approx(total_off) and fic.position.is_equal_approx(-total_off)

		var hud_off: Vector3 = hud.call("get_world_origin_offset") as Vector3
		var fmap_xz: Vector2 = fmap.call("_get_bus_world_xz") as Vector2
		var exp_xz: Vector2 = Vector2(recovered_route_pos.x, recovered_route_pos.z)
		map_ok = hud_off.is_equal_approx(total_off) and fmap_xz.distance_to(exp_xz) < 0.1

		sig_ok = rebase_events.size() >= 1 and ((rebase_events[0]["total"] as Vector3).is_equal_approx(total_off))

		# Verify post-rebase restart_trip() resets world origin cleanly to Vector3.ZERO (SCEN-v0.2.9-P1-01)
		main_inst.call("restart_trip")
		await process_frame
		await process_frame
		var off_after_rst: Vector3 = ws.call("get_route_world_offset") as Vector3
		var ss_node: Node = ws.call("get_sector_streamer") as Node if ws.has_method("get_sector_streamer") else null
		var sc_pos: Vector3 = Vector3.ZERO
		if ss_node != null:
			var sc_node: Node3D = ss_node.get("_sectors_container") as Node3D
			if sc_node != null: sc_pos = sc_node.position
		var fic_after_rst: Vector3 = fic.call("get_world_origin_offset") as Vector3
		var hud_after_rst: Vector3 = hud.call("get_world_origin_offset") as Vector3
		var exp_spawn: Transform3D = ws.call("get_zone_spawn_transform", str(main_inst.get("_initial_spawn_zone"))) as Transform3D
		var rst_bus_err: float = Vector2(phys.global_position.x - exp_spawn.origin.x, phys.global_position.z - exp_spawn.origin.z).length()
		restart_ok = (
			off_after_rst.is_equal_approx(Vector3.ZERO)
			and sc_pos.is_equal_approx(Vector3.ZERO)
			and fic_after_rst.is_equal_approx(Vector3.ZERO)
			and fic.position.is_equal_approx(Vector3.ZERO)
			and hud_after_rst.is_equal_approx(Vector3.ZERO)
			and rst_bus_err < 2.0
			and rebase_events.size() >= 2
			and (rebase_events[rebase_events.size() - 1]["total"] as Vector3).is_equal_approx(Vector3.ZERO)
		)

		detail_s = "off=%.1fm pos=%.1fm vel_d=%.2f cam_d=%.3f trip=%.2fm fic=%s map=%s sig=%d nan=%s rst=%s(err=%.2fm)" % [
			total_off.length(), Vector2(rebased_pos.x, rebased_pos.z).length(),
			vel_d_rebase, cam_rel_after.distance_to(cam_rel_before),
			trip_dist, str(fic_ok), str(map_ok), rebase_events.size(), str(nonfinite_ok), str(restart_ok), rst_bus_err,
		]

	if eb != null and eb.has_signal("world_origin_rebased") and eb.is_connected("world_origin_rebased", cb):
		eb.disconnect("world_origin_rebased", cb)
	root.remove_child(main_inst)
	main_inst.free()
	if ps != null:
		if not saved_prof.is_empty() and ps.has_method("from_dictionary"):
			ps.call("from_dictionary", saved_prof)
		ps.set("pending_launch_config", {})
	if had_save:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null:
			wf.store_string(orig_save)
			wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(4):
		await process_frame

	_check(
		"Check 2: Live >8km Floating-Origin Rebase + Post-Rebase Restart Reset (bus vel, cam 0-snap, trip 0-jump, FieldInteract, Maps, EventBus & shaders)",
		terrain_u_ok and markings_u_ok and setup_ok and nonfinite_ok and pos_ok and vel_ok and cam_ok and trip_ok and fic_ok and map_ok and sig_ok and restart_ok,
		"sh=%s/%s %s" % [str(terrain_u_ok), str(markings_u_ok), detail_s]
	)


func _run_check_3_dlc_policy_and_depends_on() -> void:
	var loader: RefCounted = _DlcLoaderScript.new()
	var valid_sha: String = "a".repeat(64)
	var base_entry: Dictionary = {
		"id": "pack_rt02_mientay", "kind": "route", "version": "1.0.0", "min_base_version": "0.2.9",
		"bytes": 1024000, "sha256": valid_sha,
		"url_stage_a": "https://example.com/pack_rt02.pck", "url_stage_b": "",
		"title_vi": "Tuyen Mien Tay", "title_en": "Mekong Delta Route",
		"depends_on": ["pack_world_vn_core", "pack_world_vn_core"],
	}
	var chk_ok: Dictionary = loader.call("validate_pack_entry", base_entry) as Dictionary
	var p_ok: Dictionary = chk_ok.get("pack", {}) as Dictionary
	var dedup_ok: bool = bool(chk_ok.get("ok", false)) and (p_ok.get("depends_on", []) as Array) == ["pack_world_vn_core"]

	var self_dep: Dictionary = base_entry.duplicate(true)
	self_dep["depends_on"] = ["pack_rt02_mientay"]
	var chk_self: Dictionary = loader.call("validate_pack_entry", self_dep) as Dictionary
	var reject_self: bool = (not bool(chk_self.get("ok", true))) and str(chk_self.get("reason", "")) == "invalid_depends_on"

	var bad_dep: Dictionary = base_entry.duplicate(true)
	bad_dep["depends_on"] = ["../escape"]
	var chk_bad: Dictionary = loader.call("validate_pack_entry", bad_dep) as Dictionary
	var reject_bad: bool = (not bool(chk_bad.get("ok", true))) and str(chk_bad.get("reason", "")) == "invalid_depends_on"

	var bundled: Dictionary = loader.call("load_bundled_manifest") as Dictionary
	var b_packs: Array = bundled.get("packs", []) as Array
	var b_ok: bool = (not b_packs.is_empty()) and (b_packs[0] as Dictionary).has("depends_on")

	_check(
		"Check 3: DlcManifestLoader depends_on validation (dedup, reject self/bad, bundled manifest parity)",
		dedup_ok and reject_self and reject_bad and b_ok,
		"dedup=%s self_rej=%s bad_rej=%s bundled_packs=%d" % [str(dedup_ok), str(reject_self), str(reject_bad), b_packs.size()]
	)


func _run_check_4_v030_traffic_economy_budgets() -> void:
	var ok: bool = (
		_GC.TRAFFIC_MAX_POOLED_VEHICLES == 18
		and _GC.TRAFFIC_MAX_POOLED_MOTORBIKES == 28
		and _GC.TRAFFIC_SPAWN_RADIUS_M == 240.0
		and _GC.TRAFFIC_DESPAWN_RADIUS_M == 300.0
		and _GC.TRAFFIC_DESPAWN_RADIUS_M > _GC.TRAFFIC_SPAWN_RADIUS_M
		and _GC.TRAFFIC_MAX_DRAW_CALLS <= 24
		and is_equal_approx(_GC.TRAFFIC_AI_TICK_HZ, 20.0)
		and _GC.PASSENGER_MAX_POOLED_ACTORS == 24
	)
	_check(
		"Check 4: v0.3.0+ Traffic AI & Economy Object Pooling / Spatial Streaming budgets locked in GameConstants",
		ok,
		"veh=%d moto=%d r=%.0f/%.0fm dc<=%d hz=%.0f pax=%d" % [
			_GC.TRAFFIC_MAX_POOLED_VEHICLES, _GC.TRAFFIC_MAX_POOLED_MOTORBIKES,
			_GC.TRAFFIC_SPAWN_RADIUS_M, _GC.TRAFFIC_DESPAWN_RADIUS_M,
			_GC.TRAFFIC_MAX_DRAW_CALLS, _GC.TRAFFIC_AI_TICK_HZ, _GC.PASSENGER_MAX_POOLED_ACTORS,
		]
	)


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [26/26]: v0.2.9 SCALING ARCHITECTURE HARDENING ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	_run_check_1_data_driven_catalog()
	await _run_check_2_live_floating_origin_rebase()
	_run_check_3_dlc_policy_and_depends_on()
	_run_check_4_v030_traffic_economy_budgets()

	for _f: int in range(3):
		await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Check 5: Zero ObjectDB / orphan node leaks across v0.2.9 scaling suite", orphan_delta == 0, "orphan_delta=%d" % orphan_delta)

	print("=== BSVN v0.2.9 SCALING ARCHITECTURE SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
