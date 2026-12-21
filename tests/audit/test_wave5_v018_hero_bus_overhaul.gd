extends SceneTree

# Wave 5 v0.1.8 Graphics Overhaul Pillar 3 Integration Gate:
# Hero Sleeper Bus, Dual-UV 1P Cockpit & BUSSID/ETS2 Craft Overhaul
# Boots real res://scenes/Main.tscn (--headless --audio-driver Dummy --fixed-fps 60)
# and verifies all 10 Wave 5 v0.1.8 checks:
# 1. Boot & 55/55 contract nodes on BusVisual (53 frozen + ParkingBrakeLever + Door_Front_Arm)
# 2. Visual render layer isolation (ParkingBrakeLever on VISUAL_LAYER_COCKPIT=2 excluded from MirrorCam cull_mask=1;
#    Door_Front_Arm and _ModCabin strictly on VISUAL_LAYER_WORLD=1)
# 3. True Dual-UV (Mesh.ARRAY_TEX_UV2) & ao_on_uv2 PBR on Cockpit_Interior (mat_interior_dash),
#    Dash_Trim_Inlay (mat_dash_trim), and SteeringWheel (mat_swheel_leather)
# 4. Dual-UV AO preservation across Wood -> Carbon -> Wood hot-swap (0 orphan delta)
# 5. Livery-independent Body AO & Seam Normal + Clearcoat preservation on pure-white custom PNG skin
#    across Body_Chassis and Door_Front, followed by clean default livery restore & temp file cleanup
# 6. PBR vulcanized radial tires (Wheel_FL..RR mat_tire_rubber) & baked-AO alloy rims (Wheel_FL/_ModRim)
# 7. Animated ParkingBrakeLever (>= 20 deg) & articulated Door_Front_Arm (>= 35 deg) + Door_Front swing-out
# 8. Retina 240x336 DashLCDViewport & own-flank MirrorCam_L / MirrorCam_R optics (fov >= 43.0 deg)
# 9. Zero 2D HUD vs 3D cockpit switch overlap on both 16:9 (1280x720) & 19.5:9 (1560x720) (SCEN-v0.1.6-P2-01)
# 10. Curved 20-VIP cabin (_ModCabin VIP_Bay_0..4 + Cabin_Shell_Ceiling_Floor_WC) & zero-leak teardown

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


func _step_sim_seconds(seconds: float, min_frames: int = 30, max_frames: int = 3600) -> void:
	var elapsed: float = 0.0
	var frames: int = 0
	while (elapsed < seconds or frames < min_frames) and frames < max_frames:
		await process_frame
		elapsed += root.get_process_delta_time()
		frames += 1


func _set_viewport_size(target_size: Vector2i, driving_hud: Control = null, restore_expand: bool = false) -> void:
	root.size = target_size
	root.content_scale_size = target_size
	if DisplayServer.get_name() == "headless" or not restore_expand:
		root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_IGNORE
	else:
		root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_size(target_size)
	await _step_process(2)
	if driving_hud != null and driving_hud.has_method("_update_layout"):
		driving_hud.call("_update_layout")


func _restore_profile_save(gc: Node, had_existing_save: bool, existing_save_bytes: PackedByteArray, save_abs_path: String) -> void:
	if had_existing_save:
		var f_restore: FileAccess = FileAccess.open(gc.SAVE_FILE_PATH, FileAccess.WRITE)
		if f_restore != null:
			f_restore.store_buffer(existing_save_bytes)
			f_restore.close()
	elif FileAccess.file_exists(gc.SAVE_FILE_PATH):
		DirAccess.remove_absolute(save_abs_path)


func _teardown_main(main_node: Node) -> void:
	paused = false
	if main_node != null and is_instance_valid(main_node):
		if main_node.get_parent() != null:
			main_node.get_parent().remove_child(main_node)
		main_node.queue_free()
	await _step_process(4)
	await create_timer(0.08).timeout


func _collect_visual_instances(node: Node, out: Array[VisualInstance3D]) -> void:
	if node == null:
		return
	if node is VisualInstance3D:
		out.append(node as VisualInstance3D)
	for child: Node in node.get_children():
		_collect_visual_instances(child, out)


func _all_visuals_on_layer(node: Node, expected_layer: int) -> Dictionary:
	var vis_list: Array[VisualInstance3D] = []
	_collect_visual_instances(node, vis_list)
	var bad_nodes: Array[String] = []
	for vi: VisualInstance3D in vis_list:
		if vi.layers != expected_layer:
			bad_nodes.append("%s(layers=%d)" % [vi.name, vi.layers])
	return {
		"count": vis_list.size(),
		"ok": vis_list.size() > 0 and bad_nodes.is_empty(),
		"bad": bad_nodes,
	}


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


func _basis_rotation_angle_rad(b0: Basis, b1: Basis) -> float:
	var q0: Quaternion = b0.orthonormalized().get_rotation_quaternion().normalized()
	var q1: Quaternion = b1.orthonormalized().get_rotation_quaternion().normalized()
	var d: float = clampf(absf(q0.dot(q1)), 0.0, 1.0)
	return 2.0 * acos(d)


func _inspect_dual_uv_surface(target_node: Node, mat_name_substr: String) -> Dictionary:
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
		var fallback_mat: Material = mi.get_active_material(0)
		if fallback_mat is StandardMaterial3D:
			matched_surface = 0
			matched_mat = fallback_mat as StandardMaterial3D

	if matched_mat == null or matched_surface < 0:
		return {"found": false, "ok": false, "reason": "material_not_found:%s" % mat_name_substr}

	var arrays: Array = mi.mesh.surface_get_arrays(matched_surface)
	var uv2_count: int = 0
	if arrays.size() > Mesh.ARRAY_TEX_UV2:
		var uv2_v: Variant = arrays[Mesh.ARRAY_TEX_UV2]
		if uv2_v is PackedVector2Array:
			uv2_count = (uv2_v as PackedVector2Array).size()

	var ao_en: bool = matched_mat.ao_enabled
	var ao_uv2: bool = matched_mat.ao_on_uv2
	var has_ao_tex: bool = matched_mat.ao_texture != null
	var ao_affect: float = matched_mat.ao_light_affect
	var albedo_path: String = matched_mat.albedo_texture.resource_path if matched_mat.albedo_texture != null else ""
	var albedo_rid: int = matched_mat.albedo_texture.get_rid().get_id() if matched_mat.albedo_texture != null else 0
	var has_albedo_tex: bool = matched_mat.albedo_texture != null
	var ok: bool = (
		uv2_count > 0
		and ao_en
		and ao_uv2
		and has_ao_tex
		and ao_affect >= 0.75
	)
	return {
		"found": true,
		"ok": ok,
		"surface": matched_surface,
		"uv2_count": uv2_count,
		"ao_enabled": ao_en,
		"ao_on_uv2": ao_uv2,
		"has_ao_tex": has_ao_tex,
		"ao_light_affect": ao_affect,
		"has_albedo_tex": has_albedo_tex,
		"albedo_path": albedo_path,
		"albedo_rid": albedo_rid,
		"roughness": matched_mat.roughness,
		"metallic": matched_mat.metallic,
	}


func _inspect_livery_body_pbr(target_node: Node) -> Dictionary:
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

	var has_albedo: bool = matched_mat.albedo_texture != null
	var is_img_tex: bool = matched_mat.albedo_texture is ImageTexture
	var ao_en: bool = matched_mat.ao_enabled
	var has_ao_tex: bool = matched_mat.ao_texture != null
	var ao_affect: float = matched_mat.ao_light_affect
	var norm_en: bool = matched_mat.normal_enabled
	var has_norm_tex: bool = matched_mat.normal_texture != null
	var cc_en: bool = matched_mat.clearcoat_enabled

	var ok: bool = (
		has_albedo
		and ao_en
		and has_ao_tex
		and ao_affect >= 0.65
		and norm_en
		and has_norm_tex
		and cc_en
	)
	return {
		"found": true,
		"ok": ok,
		"has_albedo": has_albedo,
		"is_image_tex": is_img_tex,
		"ao_enabled": ao_en,
		"has_ao_tex": has_ao_tex,
		"ao_light_affect": ao_affect,
		"normal_enabled": norm_en,
		"has_normal_tex": has_norm_tex,
		"clearcoat_enabled": cc_en,
	}


func _inspect_wheel_tire_pbr(wheel_node: Node) -> Dictionary:
	var mi: MeshInstance3D = wheel_node as MeshInstance3D
	if mi == null:
		mi = _find_first_mesh(wheel_node)
	if mi == null or mi.mesh == null:
		return {"found": false, "ok": false, "reason": "missing_wheel_mesh"}

	var tire_mat: StandardMaterial3D = null
	var surf_count: int = mi.mesh.get_surface_count()
	for s: int in range(surf_count):
		var act_mat: Material = mi.get_active_material(s)
		var base_mat: Material = mi.mesh.surface_get_material(s)
		var act_name: String = act_mat.resource_name.to_lower() if act_mat != null else ""
		var base_name: String = base_mat.resource_name.to_lower() if base_mat != null else ""
		if (act_name.contains("mat_tire_rubber") or base_name.contains("mat_tire_rubber")) and act_mat is StandardMaterial3D:
			tire_mat = act_mat as StandardMaterial3D
			break

	if tire_mat == null:
		return {"found": false, "ok": false, "reason": "mat_tire_rubber_not_found"}

	var has_albedo: bool = tire_mat.albedo_texture != null
	var norm_en: bool = tire_mat.normal_enabled
	var has_norm_tex: bool = tire_mat.normal_texture != null
	var rough: float = tire_mat.roughness
	var metal: float = tire_mat.metallic
	var ok: bool = (
		has_albedo
		and norm_en
		and has_norm_tex
		and rough >= 0.80
		and metal <= 0.05
	)
	return {
		"found": true,
		"ok": ok,
		"has_albedo": has_albedo,
		"normal_enabled": norm_en,
		"has_normal_tex": has_norm_tex,
		"roughness": rough,
		"metallic": metal,
	}


func _count_ao_enabled_materials(node: Node, stats: Dictionary) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			var surf_count: int = mi.mesh.get_surface_count()
			for s: int in range(surf_count):
				var m: Material = mi.get_active_material(s)
				if m is StandardMaterial3D:
					var std: StandardMaterial3D = m as StandardMaterial3D
					stats["std_count"] = int(stats["std_count"]) + 1
					if std.ao_enabled and std.ao_texture != null:
						stats["ao_count"] = int(stats["ao_count"]) + 1
	for child: Node in node.get_children():
		_count_ao_enabled_materials(child, stats)


func _collect_right_hud_rects(driving_hud: Control) -> Dictionary:
	var out: Dictionary = {}
	if driving_hud == null:
		return out
	var named_fields: Array[String] = [
		"_rect_am_toggle",
		"_rect_parking",
		"_rect_retarder",
		"_rect_brake",
		"_rect_gas",
	]
	for fname: String in named_fields:
		var rv: Variant = driving_hud.get(fname)
		if rv is Rect2:
			out[fname] = rv as Rect2
	var auto_v: Variant = driving_hud.get("_rect_auto_gears")
	if auto_v is Array:
		var auto_arr: Array = auto_v as Array
		for idx: int in range(auto_arr.size()):
			if auto_arr[idx] is Rect2:
				out["_rect_auto_gears[%d]" % idx] = auto_arr[idx] as Rect2
	return out


func _verify_cockpit_buttons_and_hud_clearance(
	bus_visual: Node3D,
	player_bus: Node,
	main_cam: Camera3D,
	driving_hud: Control,
	expected_vp: Vector2,
	test_raycast_hits: bool
) -> Dictionary:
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
	var vp: Viewport = main_cam.get_viewport() if main_cam != null else null
	var vp_size: Vector2 = vp.get_visible_rect().size if vp != null else Vector2.ZERO
	var right_rects: Dictionary = _collect_right_hud_rects(driving_hud)
	var rects_valid: bool = right_rects.size() >= 9
	for rkey: String in right_rects.keys():
		var r: Rect2 = right_rects[rkey] as Rect2
		if r.size.x <= 0.0 or r.size.y <= 0.0:
			rects_valid = false
			break

	var init_headlights: bool = bool(player_bus.get("headlights_on"))
	var init_high_beam: bool = bool(player_bus.get("high_beam_on"))
	var init_hazard: bool = bool(player_bus.get("hazard_on"))
	var init_wiper: int = int(player_bus.get("wiper_level"))
	var init_door_front: bool = bool(player_bus.get("door_front_open"))
	var init_door_mid: bool = bool(player_bus.get("door_mid_open"))
	var init_pbrk: bool = bool(player_bus.get("parking_brake"))
	var init_retarder: int = int(player_bus.get("retarder_level"))

	var hits_ok: int = 0
	var on_screen_ok: int = 0
	var hit_failures: Array[String] = []
	var overlaps: Array[String] = []

	for btn_name: String in expected_buttons.keys():
		var expected_action: String = str(expected_buttons[btn_name])
		var bnode: Node3D = bus_visual.find_child(btn_name, true, false) as Node3D
		if bnode == null or main_cam == null:
			hit_failures.append("%s:missing" % btn_name)
			continue
		if main_cam.is_position_behind(bnode.global_position):
			hit_failures.append("%s:behind_cam" % btn_name)
			continue
		var sp: Vector2 = main_cam.unproject_position(bnode.global_position)
		if sp.x < 0.0 or sp.x > vp_size.x or sp.y < 0.0 or sp.y > vp_size.y:
			hit_failures.append("%s:offscreen(%.1f,%.1f)" % [btn_name, sp.x, sp.y])
			continue
		on_screen_ok += 1

		for rkey: String in right_rects.keys():
			var r: Rect2 = right_rects[rkey] as Rect2
			if r.has_point(sp):
				overlaps.append("%s@(%.1f,%.1f)in_%s" % [btn_name, sp.x, sp.y, rkey])

		if test_raycast_hits:
			var hit_action: String = str(player_bus.call("try_interact_cockpit_screen_pos", sp))
			if hit_action == expected_action:
				hits_ok += 1
			else:
				hit_failures.append("%s:exp=%s,got=%s@sp(%.1f,%.1f)" % [btn_name, expected_action, hit_action, sp.x, sp.y])

	if test_raycast_hits:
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

	var gas_rect: Rect2 = right_rects.get("_rect_gas", Rect2()) as Rect2
	var am_rect: Rect2 = right_rects.get("_rect_am_toggle", Rect2()) as Rect2
	var vp_match: bool = vp_size.is_equal_approx(expected_vp)
	return {
		"vp_size": vp_size,
		"vp_match": vp_match,
		"rects_count": right_rects.size(),
		"rects_valid": rects_valid,
		"on_screen_ok": on_screen_ok,
		"hits_ok": hits_ok,
		"hit_failures": hit_failures,
		"overlaps": overlaps,
		"am_left_x": am_rect.position.x,
		"gas_right_x": gas_rect.end.x,
	}


func _run_all() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	print("=== BSVN WAVE 5 v0.1.8 HERO SLEEPER BUS & DUAL-UV COCKPIT GATE ===")
	await _set_viewport_size(Vector2i(1280, 720))

	# ------------------------------------------------------------------------
	# Check 1: Boot & 55/55 Contract Nodes
	# ------------------------------------------------------------------------
	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var ps: Node = root.get_node_or_null("ProfileState")
	var dlc: Node = root.get_node_or_null("DLCManager")
	if eb == null or gc == null or dc == null or ps == null or dlc == null:
		_check("Check 1: Main.tscn boot & 55/55 contract nodes", false, "missing_core_autoloads")
		print("=== BSVN WAVE 5 v0.1.8 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	if main_ps == null:
		_check("Check 1: Main.tscn boot & 55/55 contract nodes", false, "Main.tscn_load_failed")
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 5 v0.1.8 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var main_node: Node = main_ps.instantiate()
	main_ps = null
	root.add_child(main_node)
	await _step_process(3)
	await _step_physics(3)

	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var driving_hud: Control = main_node.get_node_or_null("UILayer/DrivingHUD") as Control
	var cam_rig: Node = player_bus.call("get_camera_rig") if (player_bus != null and player_bus.has_method("get_camera_rig")) else null

	if player_bus == null or bus_visual == null or cam_rig == null or driving_hud == null:
		_check(
			"Check 1: Main.tscn boot & 55/55 contract nodes",
			false,
			"bus=%s vis=%s rig=%s hud=%s" % [
				str(player_bus != null), str(bus_visual != null), str(cam_rig != null), str(driving_hud != null)
			]
		)
		await _teardown_main(main_node)
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 5 v0.1.8 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var required_55_nodes: Array[String] = [
		# 38 Core structural, animated & interactive 3D dashboard buttons
		"Body_Chassis",
		"Cockpit_Interior",
		"Wheel_FL",
		"Wheel_FR",
		"Wheel_RL",
		"Wheel_RR",
		"SteeringWheel",
		"Wiper_L",
		"Wiper_R",
		"Door_Front",
		"Door_Mid",
		"Mirror_L",
		"Mirror_R",
		"MirrorSurface_L",
		"MirrorSurface_R",
		"Needle_Speed",
		"Needle_RPM",
		"GearLever",
		"Dash_LCD_Surface",
		"Light_Head_L",
		"Light_Head_R",
		"Light_Brake_L",
		"Light_Brake_R",
		"Light_Turn_FL",
		"Light_Turn_FR",
		"Light_Turn_RL",
		"Light_Turn_RR",
		"Light_Reverse_L",
		"Light_Reverse_R",
		"Dash_Backlight",
		"Btn_Headlights",
		"Btn_HighBeam",
		"Btn_Hazard",
		"Btn_Wiper",
		"Btn_DoorFront",
		"Btn_DoorMid",
		"Btn_ParkingBrake",
		"Btn_Retarder",
		# 6 High-craft 1P cockpit animated/trim details (5 frozen + ParkingBrakeLever)
		"Stalk_Left",
		"Stalk_Right",
		"Pedal_Gas",
		"Pedal_Brake",
		"Dash_Trim_Inlay",
		"ParkingBrakeLever",
		# 1 Articulated exterior door pantograph hinge arm (v0.1.8)
		"Door_Front_Arm",
		# 1 Hero 1P commanding camera anchor
		"Anchor_CockpitEye",
		# 9 Frozen modular attachment sockets
		"Socket_Grille",
		"Socket_SunVisor",
		"Socket_LedBoard",
		"Socket_CabinInterior",
		"Socket_PlateFront",
		"Socket_PlateRear",
		"Socket_Mirrors",
		"Socket_Wheels",
		"Socket_RoofAC",
	]
	var missing_55: Array[String] = []
	for nname: String in required_55_nodes:
		if bus_visual.find_child(nname, true, false) == null:
			missing_55.append(nname)
	_check(
		"Check 1: Main.tscn boots cleanly & BusVisual contains all 55/55 contract nodes (53 frozen + ParkingBrakeLever + Door_Front_Arm)",
		required_55_nodes.size() == 55 and missing_55.is_empty(),
		"expected=55 found=%d missing=%s" % [required_55_nodes.size() - missing_55.size(), str(missing_55)]
	)

	# ------------------------------------------------------------------------
	# Check 2: Visual Render Layer Isolation
	# ------------------------------------------------------------------------
	var pbrk_node: Node3D = bus_visual.find_child("ParkingBrakeLever", true, false) as Node3D
	var door_arm_node: Node3D = bus_visual.find_child("Door_Front_Arm", true, false) as Node3D
	var cabin_mod_node: Node3D = player_bus.call("get_cabin_module_node") as Node3D if player_bus.has_method("get_cabin_module_node") else null

	var pbrk_layers: Dictionary = _all_visuals_on_layer(pbrk_node, gc.VISUAL_LAYER_COCKPIT)
	var arm_layers: Dictionary = _all_visuals_on_layer(door_arm_node, gc.VISUAL_LAYER_WORLD)
	var cabin_layers: Dictionary = _all_visuals_on_layer(cabin_mod_node, gc.VISUAL_LAYER_WORLD)

	var mirror_cam_l: Camera3D = cam_rig.find_child("MirrorCam_L", true, false) as Camera3D
	var mirror_cam_r: Camera3D = cam_rig.find_child("MirrorCam_R", true, false) as Camera3D
	var mirror_cull_ok: bool = (
		mirror_cam_l != null
		and mirror_cam_r != null
		and mirror_cam_l.cull_mask == gc.VISUAL_LAYER_WORLD
		and mirror_cam_r.cull_mask == gc.VISUAL_LAYER_WORLD
		and (gc.VISUAL_LAYER_COCKPIT & mirror_cam_l.cull_mask) == 0
	)
	_check(
		"Check 2: Visual render layer isolation (ParkingBrakeLever=COCKPIT(2) excluded from MirrorCam=1; Door_Front_Arm & _ModCabin=WORLD(1))",
		bool(pbrk_layers["ok"]) and bool(arm_layers["ok"]) and bool(cabin_layers["ok"]) and mirror_cull_ok,
		"pbrk=%s arm=%s cabin=%s mirror_cull_ok=%s" % [
			str(pbrk_layers), str(arm_layers), str(cabin_layers), str(mirror_cull_ok)
		]
	)

	# ------------------------------------------------------------------------
	# Check 3: True Dual-UV (ARRAY_TEX_UV2) & ao_on_uv2 Cockpit PBR
	# ------------------------------------------------------------------------
	var cockpit_node: Node = bus_visual.find_child("Cockpit_Interior", true, false)
	var dash_inlay_node: Node = bus_visual.find_child("Dash_Trim_Inlay", true, false)
	var swheel_node: Node = bus_visual.find_child("SteeringWheel", true, false)

	var uv2_dash: Dictionary = _inspect_dual_uv_surface(cockpit_node, "mat_interior_dash")
	var uv2_trim: Dictionary = _inspect_dual_uv_surface(dash_inlay_node, "mat_dash_trim")
	var uv2_swheel: Dictionary = _inspect_dual_uv_surface(swheel_node, "mat_swheel_leather")

	_check(
		"Check 3: True Dual-UV (ARRAY_TEX_UV2) & ao_on_uv2 PBR active on Cockpit_Interior, Dash_Trim_Inlay, and SteeringWheel (ao_light_affect >= 0.75)",
		bool(uv2_dash["ok"]) and bool(uv2_trim["ok"]) and bool(uv2_swheel["ok"]),
		"dash=%s trim=%s swheel=%s" % [str(uv2_dash), str(uv2_trim), str(uv2_swheel)]
	)

	# ------------------------------------------------------------------------
	# Check 4: Dual-UV Preservation Across Wood <-> Carbon Hot-Swap (0 Orphans)
	# ------------------------------------------------------------------------
	var orphans_pre_trim: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var trim_wood_0: Dictionary = _inspect_dual_uv_surface(dash_inlay_node, "mat_dash_trim")

	eb.emit_signal("bus_customization_changed", {"dash_trim_style": "carbon"})
	await _step_process(1)
	var trim_carbon: Dictionary = _inspect_dual_uv_surface(dash_inlay_node, "mat_dash_trim")

	eb.emit_signal("bus_customization_changed", {"dash_trim_style": "wood"})
	await _step_process(1)
	var trim_wood_1: Dictionary = _inspect_dual_uv_surface(dash_inlay_node, "mat_dash_trim")
	var orphans_post_trim: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var trim_albedo_swapped: bool = (
		bool(trim_wood_0.get("has_albedo_tex", false))
		and bool(trim_carbon.get("has_albedo_tex", false))
		and int(trim_carbon.get("albedo_rid", 0)) != int(trim_wood_0.get("albedo_rid", 0))
		and int(trim_wood_1.get("albedo_rid", -1)) == int(trim_wood_0.get("albedo_rid", 0))
	)
	_check(
		"Check 4: Dash_Trim_Inlay preserves Dual-UV AO (ao_enabled, ao_on_uv2, ao_texture, ao_light_affect >= 0.75) across Wood -> Carbon -> Wood with 0 orphans",
		bool(trim_wood_0["ok"])
		and bool(trim_carbon["ok"])
		and bool(trim_wood_1["ok"])
		and trim_albedo_swapped
		and (orphans_post_trim - orphans_pre_trim) == 0,
		"wood0=%s carbon=%s wood1=%s orphans=%d->%d" % [
			str(trim_wood_0), str(trim_carbon), str(trim_wood_1), orphans_pre_trim, orphans_post_trim
		]
	)

	# ------------------------------------------------------------------------
	# Check 5: Livery-Independent Body AO & Seam Normal Preservation on Pure-White Custom PNG Skin
	# ------------------------------------------------------------------------
	var livery_dir_abs: String = ProjectSettings.globalize_path(gc.LIVERY_USER_DIR)
	DirAccess.make_dir_recursive_absolute(livery_dir_abs)
	var tmp_white_path: String = gc.LIVERY_USER_DIR + "/_qa_w5_pure_white.png"
	var tmp_white_abs: String = ProjectSettings.globalize_path(tmp_white_path)
	var def_livery_path: String = "res://assets/textures/liveries/vn_sleeper_40_default.png"

	var white_bytes := PackedByteArray()
	white_bytes.resize(256 * 256 * 4)
	white_bytes.fill(255)
	var white_img: Image = Image.create_from_data(256, 256, false, Image.FORMAT_RGBA8, white_bytes)
	white_img.fill(Color.WHITE)
	var save_white_err: Error = white_img.save_png(tmp_white_path)
	white_img = null

	var applied_white: bool = false
	if save_white_err == OK and FileAccess.file_exists(tmp_white_path):
		applied_white = bool(player_bus.call("apply_custom_livery", tmp_white_path))
		await _step_process(1)

	var body_chassis_node: Node = bus_visual.find_child("Body_Chassis", true, false)
	var door_front_node: Node3D = bus_visual.find_child("Door_Front", true, false) as Node3D
	var body_pbr_white: Dictionary = _inspect_livery_body_pbr(body_chassis_node)
	var door_pbr_white: Dictionary = _inspect_livery_body_pbr(door_front_node)

	var restored_default_livery: bool = bool(player_bus.call("apply_custom_livery", def_livery_path))
	await _step_process(1)

	if FileAccess.file_exists(tmp_white_path):
		DirAccess.remove_absolute(tmp_white_abs)
	var cleaned_white_png: bool = not FileAccess.file_exists(tmp_white_path)

	_check(
		"Check 5: Pure-white custom PNG livery preserves Body AO (>= 0.65), Seam Normal Map & Clearcoat on Body_Chassis and Door_Front",
		save_white_err == OK
		and applied_white
		and bool(body_pbr_white["ok"])
		and bool(body_pbr_white.get("is_image_tex", false))
		and bool(door_pbr_white["ok"])
		and bool(door_pbr_white.get("is_image_tex", false))
		and restored_default_livery
		and cleaned_white_png,
		"save_err=%d applied=%s body=%s door=%s restored=%s cleaned=%s" % [
			int(save_white_err), str(applied_white), str(body_pbr_white), str(door_pbr_white),
			str(restored_default_livery), str(cleaned_white_png)
		]
	)

	# ------------------------------------------------------------------------
	# Check 6: PBR Vulcanized Radial Tires & Baked-AO Alloy Rims
	# ------------------------------------------------------------------------
	var wheel_names: Array[String] = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
	var tires_all_ok: bool = true
	var tire_details: Array[String] = []
	for wname: String in wheel_names:
		var wnode: Node = bus_visual.find_child(wname, true, false)
		var tres: Dictionary = _inspect_wheel_tire_pbr(wnode)
		if not bool(tres["ok"]):
			tires_all_ok = false
		tire_details.append("%s:%s" % [wname, str(tres)])

	var wheel_fl_node: Node = bus_visual.find_child("Wheel_FL", true, false)
	var mod_rim_fl: Node = wheel_fl_node.get_node_or_null("_ModRim") if wheel_fl_node != null else null
	if mod_rim_fl == null and wheel_fl_node != null:
		mod_rim_fl = wheel_fl_node.find_child("_ModRim", true, false)
	var rim_ao_stats: Dictionary = {"std_count": 0, "ao_count": 0}
	_count_ao_enabled_materials(mod_rim_fl, rim_ao_stats)
	var rim_ao_ok: bool = mod_rim_fl != null and int(rim_ao_stats["ao_count"]) >= 1

	_check(
		"Check 6: All 4 Wheel_FL..RR use PBR mat_tire_rubber (albedo+normal, roughness>=0.80, metallic<=0.05) & Wheel_FL/_ModRim has baked AO",
		tires_all_ok and rim_ao_ok,
		"tires_ok=%s rim_exists=%s rim_stats=%s tires=%s" % [
			str(tires_all_ok), str(mod_rim_fl != null), str(rim_ao_stats), str(tire_details)
		]
	)

	# ------------------------------------------------------------------------
	# Check 7: Animated ParkingBrakeLever & Articulated Door_Front_Arm
	# ------------------------------------------------------------------------
	driving_hud.set_process(false)
	player_bus.call("set_auto_gear", gc.AutoGear.PARK)
	player_bus.call("set_control_inputs", 0.0, 1.0, 0.0)

	player_bus.call("set_parking_brake", false)
	await _step_sim_seconds(0.45, 28)
	var pbrk_basis_released: Basis = pbrk_node.basis if pbrk_node != null else Basis.IDENTITY

	player_bus.call("set_parking_brake", true)
	await _step_sim_seconds(0.45, 28)
	var pbrk_basis_engaged: Basis = pbrk_node.basis if pbrk_node != null else Basis.IDENTITY
	var pbrk_rot_rad: float = _basis_rotation_angle_rad(pbrk_basis_released, pbrk_basis_engaged)

	if bool(player_bus.get("door_front_open")):
		player_bus.call("toggle_door_front")
		await _step_sim_seconds(1.35, 85)

	var door_closed_flag: bool = not bool(player_bus.get("door_front_open"))
	var door_pos_closed: Vector3 = door_front_node.position if door_front_node != null else Vector3.ZERO
	var arm_basis_closed: Basis = door_arm_node.basis if door_arm_node != null else Basis.IDENTITY

	player_bus.call("toggle_door_front")
	await _step_sim_seconds(1.35, 85)
	var door_opened_flag: bool = bool(player_bus.get("door_front_open"))
	var door_pos_open: Vector3 = door_front_node.position if door_front_node != null else Vector3.ZERO
	var arm_basis_open: Basis = door_arm_node.basis if door_arm_node != null else Basis.IDENTITY
	var door_delta: Vector3 = door_pos_open - door_pos_closed
	var arm_rot_rad: float = _basis_rotation_angle_rad(arm_basis_closed, arm_basis_open)

	# Close front door cleanly
	if bool(player_bus.get("door_front_open")):
		player_bus.call("toggle_door_front")
		await _step_sim_seconds(1.35, 85)
	var door_reclosed_flag: bool = not bool(player_bus.get("door_front_open"))
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)

	_check(
		"Check 7: ParkingBrakeLever rotates >= 20 deg & Door_Front moves outward/rearward with Door_Front_Arm rotating >= 35 deg",
		pbrk_node != null
		and pbrk_rot_rad >= deg_to_rad(20.0)
		and door_front_node != null
		and door_arm_node != null
		and door_closed_flag
		and door_opened_flag
		and door_reclosed_flag
		and door_delta.x > 0.05
		and door_delta.z > 0.05
		and arm_rot_rad >= deg_to_rad(35.0),
		"pbrk_deg=%.2f door_delta=(%.3f,%.3f,%.3f) arm_deg=%.2f states=(%s->%s->%s)" % [
			rad_to_deg(pbrk_rot_rad),
			door_delta.x, door_delta.y, door_delta.z,
			rad_to_deg(arm_rot_rad),
			str(door_closed_flag), str(door_opened_flag), str(door_reclosed_flag)
		]
	)

	# ------------------------------------------------------------------------
	# Check 8: Retina 240x336 DashLCDViewport & Own-Flank Mirror Optics (BUG-V018-002 Guard)
	# ------------------------------------------------------------------------
	player_bus.call("set_camera_mode", gc.CameraMode.COCKPIT_1P)
	await _step_process(4)
	var lcd_vp: SubViewport = player_bus.get_node_or_null("CockpitAnimator/DashLCDViewport") as SubViewport
	if lcd_vp == null:
		lcd_vp = player_bus.find_child("DashLCDViewport", true, false) as SubViewport
	var lcd_size: Vector2i = lcd_vp.size if lcd_vp != null else Vector2i.ZERO
	var mcam_l_fov: float = mirror_cam_l.fov if mirror_cam_l != null else -1.0
	var mcam_r_fov: float = mirror_cam_r.fov if mirror_cam_r != null else -1.0

	var flank_l_inboard: float = -1.0
	var flank_r_inboard: float = -1.0
	if mirror_cam_l != null and mirror_cam_r != null:
		var rear_flank_l_w: Vector3 = player_bus.global_transform * Vector3(-1.245, 1.85, 6.10)
		var rear_flank_r_w: Vector3 = player_bus.global_transform * Vector3(1.245, 1.85, 6.10)
		if not mirror_cam_l.is_position_behind(rear_flank_l_w):
			flank_l_inboard = mirror_cam_l.unproject_position(rear_flank_l_w).x / 256.0
		if not mirror_cam_r.is_position_behind(rear_flank_r_w):
			flank_r_inboard = 1.0 - (mirror_cam_r.unproject_position(rear_flank_r_w).x / 256.0)

	_check(
		"Check 8: CockpitAnimator/DashLCDViewport renders at 240x336 & MirrorCam_L/R frame ~15-20% own coach flank",
		lcd_vp != null
		and lcd_size == Vector2i(240, 336)
		and mirror_cam_l != null
		and mirror_cam_r != null
		and mcam_l_fov >= 43.0
		and mcam_r_fov >= 43.0
		and flank_l_inboard >= 0.10 and flank_l_inboard <= 0.26
		and flank_r_inboard >= 0.10 and flank_r_inboard <= 0.26,
		"lcd_size=%s fov_L=%.2f fov_R=%.2f flank_L=%.3f flank_R=%.3f" % [
			str(lcd_size), mcam_l_fov, mcam_r_fov, flank_l_inboard, flank_r_inboard
		]
	)

	# ------------------------------------------------------------------------
	# Check 9: Zero 2D HUD vs 3D Cockpit Switch Overlap on 16:9 (1280x720) & 19.5:9 (1560x720)
	# ------------------------------------------------------------------------
	player_bus.call("set_parking_brake", true)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	await _step_physics(25)

	player_bus.call("set_camera_mode", gc.CameraMode.COCKPIT_1P)
	cam_rig.call("reset_camera_look")
	cam_rig.call("snap_to_bus")
	await _step_process(1)
	cam_rig.call("snap_to_bus")

	await _set_viewport_size(Vector2i(1280, 720), driving_hud)
	cam_rig.call("snap_to_bus")
	var main_cam: Camera3D = cam_rig.call("get_main_camera") as Camera3D
	var hud_16_9: Dictionary = _verify_cockpit_buttons_and_hud_clearance(
		bus_visual, player_bus, main_cam, driving_hud, Vector2(1280.0, 720.0), true
	)

	await _set_viewport_size(Vector2i(1560, 720), driving_hud)
	cam_rig.call("snap_to_bus")
	await _step_process(1)
	var hud_195_9: Dictionary = _verify_cockpit_buttons_and_hud_clearance(
		bus_visual, player_bus, main_cam, driving_hud, Vector2(1560.0, 720.0), false
	)

	# Restore 1280x720 viewport and DrivingHUD processing cleanly
	await _set_viewport_size(Vector2i(1280, 720), driving_hud, true)
	cam_rig.call("snap_to_bus")
	driving_hud.set_process(true)

	var overlap_16_9_empty: bool = (hud_16_9["overlaps"] as Array).is_empty()
	var overlap_195_9_empty: bool = (hud_195_9["overlaps"] as Array).is_empty()
	_check(
		"Check 9: Zero 2D right-HUD vs 3D cockpit Btn_* overlap on 16:9 (1280x720, 8/8 raycast hits) & 19.5:9 (1560x720, 0/8 overlap)",
		bool(hud_16_9["rects_valid"])
		and int(hud_16_9["on_screen_ok"]) == 8
		and int(hud_16_9["hits_ok"]) == 8
		and (hud_16_9["hit_failures"] as Array).is_empty()
		and overlap_16_9_empty
		and bool(hud_195_9["rects_valid"])
		and int(hud_195_9["on_screen_ok"]) == 8
		and (hud_195_9["hit_failures"] as Array).is_empty()
		and overlap_195_9_empty
		and float(hud_195_9["am_left_x"]) > float(hud_16_9["am_left_x"]) + 100.0,
		"16_9=%s | 19_5_9=%s" % [str(hud_16_9), str(hud_195_9)]
	)

	# ------------------------------------------------------------------------
	# Check 10: Curved 20-VIP Cabin + Half-Bulkhead & Zero-Leak Teardown
	# ------------------------------------------------------------------------
	var sock_cabin: Node3D = bus_visual.find_child("Socket_CabinInterior", true, false) as Node3D
	var sock_mod_cabin: Node3D = sock_cabin.get_node_or_null("_ModCabin") as Node3D if sock_cabin != null else null
	var missing_cabin_parts: Array[String] = []
	if cabin_mod_node != null:
		if cabin_mod_node.find_child("Cabin_Shell_Ceiling_Floor_WC", true, false) == null:
			missing_cabin_parts.append("Cabin_Shell_Ceiling_Floor_WC")
		for bay_idx: int in range(5):
			var bay_name: String = "VIP_Bay_%d" % bay_idx
			if cabin_mod_node.find_child(bay_name, true, false) == null:
				missing_cabin_parts.append(bay_name)
	else:
		missing_cabin_parts.append("_ModCabin")

	var cabin_ok: bool = (
		sock_cabin != null
		and cabin_mod_node != null
		and sock_mod_cabin == cabin_mod_node
		and missing_cabin_parts.is_empty()
		and cockpit_node != null
	)

	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")
	_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)

	# Release all local node references prior to teardown
	main_cam = null
	mirror_cam_l = null
	mirror_cam_r = null
	lcd_vp = null
	wheel_fl_node = null
	mod_rim_fl = null
	body_chassis_node = null
	door_front_node = null
	door_arm_node = null
	pbrk_node = null
	cockpit_node = null
	dash_inlay_node = null
	swheel_node = null
	sock_cabin = null
	sock_mod_cabin = null
	cabin_mod_node = null
	cam_rig = null
	driving_hud = null
	bus_visual = null
	player_bus = null

	await _teardown_main(main_node)
	main_node = null

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 10: _ModCabin mounts VIP_Bay_0..4 + Cabin_Shell_Ceiling_Floor_WC on Socket_CabinInterior & clean teardown yields 0 orphan delta",
		cabin_ok and orphan_delta == 0,
		"cabin_ok=%s missing=%s orphans=(before=%d,after=%d,delta=%d)" % [
			str(cabin_ok), str(missing_cabin_parts), orphans_before, orphans_after, orphan_delta
		]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 5 v0.1.8 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
