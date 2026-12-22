extends SceneTree

# Wave 3 v0.1.6 Hero Mobihome 20-VIP Sleeper Coach Integration Gate
# Boots real res://scenes/Main.tscn (--headless --audio-driver Dummy --fixed-fps 60)
# and verifies:
# 1. Core autoloads + Main.tscn + PlayerBus + BusVisual active
# 2. DataCatalog.get_bus_by_id("vn_sleeper_40") v0.1.6 Mobihome specs
# 3. All 53/53 required TECH_CONTRACTS.md nodes/sockets + Anchor_CockpitEye exist on BusVisual
# 4. Socket_CabinInterior auto-mounts _ModCabin with 5 instanced VIP_Bay_0..4 on VISUAL_LAYER_WORLD
# 5. CameraRig reads Anchor_CockpitEye (-0.68, 2.28, -4.24), FOV 62, pitch -8, near <= 0.061, reverse Z >= 6.20
# 6. COCKPIT_1P settled: MirrorSurface_L/R unproject cleanly inside viewport + all 8/8 Btn_* 3D raycast hits
# 7. Dash_Trim_Inlay loads mobihome_dash_trim_wood.jpg -> hot-swaps mobihome_dash_trim_carbon.jpg -> wood (0 orphans)
# 8. Live apply_custom_livery() swaps template PNG, rejects traversal, restores default PNG, cleans temp files
# 9. Preserved staging backup GLBs exist on disk + export_presets.cfg excludes assets/models/buses/staging/* & CI placeholders intact
# 10. Clean teardown with 0 leaked orphan nodes (orphan_delta == 0)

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


func _get_dash_trim_material(inlay_node: Node) -> StandardMaterial3D:
	var mi: MeshInstance3D = _find_first_mesh(inlay_node)
	if mi == null:
		return null
	if mi.material_override is StandardMaterial3D:
		return mi.material_override as StandardMaterial3D
	var surf_count: int = mi.get_surface_override_material_count()
	var fallback_mat: StandardMaterial3D = null
	for s: int in range(surf_count):
		var m: Material = mi.get_active_material(s)
		if m is StandardMaterial3D:
			if m.resource_name.to_lower().contains("mat_dash_trim"):
				return m as StandardMaterial3D
			if fallback_mat == null:
				fallback_mat = m as StandardMaterial3D
	return fallback_mat


func _find_livery_body_material(node: Node) -> StandardMaterial3D:
	if node == null:
		return null
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override is StandardMaterial3D and mi.material_override.resource_name.to_lower() == "livery_body":
			return mi.material_override as StandardMaterial3D
		var surf_count: int = mi.get_surface_override_material_count()
		for s: int in range(surf_count):
			var m: Material = mi.get_active_material(s)
			if m is StandardMaterial3D and m.resource_name.to_lower() == "livery_body":
				return m as StandardMaterial3D
	for child: Node in node.get_children():
		var found: StandardMaterial3D = _find_livery_body_material(child)
		if found != null:
			return found
	return null


func _restore_profile_save(gc: Node, had_existing_save: bool, existing_save_bytes: PackedByteArray, save_abs_path: String) -> void:
	if had_existing_save:
		var f_restore: FileAccess = FileAccess.open(gc.SAVE_FILE_PATH, FileAccess.WRITE)
		if f_restore != null:
			f_restore.store_buffer(existing_save_bytes)
			f_restore.close()
	elif FileAccess.file_exists(gc.SAVE_FILE_PATH):
		DirAccess.remove_absolute(save_abs_path)


func _run_all() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	print("=== BSVN WAVE 3 v0.1.6 HERO MOBIHOME 20-VIP GATE ===")
	root.size = Vector2i(1280, 720)
	if DisplayServer.get_name() == "headless":
		root.content_scale_size = Vector2i(1280, 720)
		root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_IGNORE
	else:
		DisplayServer.window_set_size(Vector2i(1280, 720))
	await _step_process(2)

	# ------------------------------------------------------------------------
	# Check 1: Core Autoloads + Main.tscn + PlayerBus + BusVisual Active
	# ------------------------------------------------------------------------
	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var ps: Node = root.get_node_or_null("ProfileState")
	var dlc: Node = root.get_node_or_null("DLCManager")
	_check(
		"Check 1a: Core autoloads active (EventBus, GameConstants, DataCatalog, ProfileState, DLCManager)",
		eb != null and gc != null and dc != null and ps != null and dlc != null
	)
	if eb == null or gc == null or dc == null or ps == null:
		print("=== BSVN WAVE 3 v0.1.6 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# Preserve any existing user profile save cleanly
	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Check 1b: res://scenes/Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 3 v0.1.6 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var main_node: Node = main_ps.instantiate()
	root.add_child(main_node)
	await _step_process(3)

	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var driving_hud: Control = main_node.get_node_or_null("UILayer/DrivingHUD") as Control
	var cam_rig: Node = player_bus.call("get_camera_rig") if (player_bus != null and player_bus.has_method("get_camera_rig")) else null
	_check(
		"Check 1c: Main.tscn PlayerBus, BusVisual, and CameraRig active",
		player_bus != null and bus_visual != null and cam_rig != null
	)
	if player_bus == null or bus_visual == null or cam_rig == null:
		main_node.queue_free()
		await _step_process(4)
		await create_timer(0.08).timeout
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 3 v0.1.6 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# ------------------------------------------------------------------------
	# Check 2: DataCatalog vn_sleeper_40 v0.1.6 Mobihome Specs
	# ------------------------------------------------------------------------
	var bus_spec: Dictionary = dc.call("get_bus_by_id", "vn_sleeper_40") as Dictionary
	var spec_seats: int = int(bus_spec.get("seats_count", -1))
	var spec_cabin_glb: String = str(bus_spec.get("cabin_module_glb", ""))
	var spec_fov: float = float(bus_spec.get("cockpit_fov_deg", -1.0))
	var spec_pitch: float = float(bus_spec.get("cockpit_pitch_deg", 99.0))
	var spec_wood_path: String = str(bus_spec.get("dash_trim_wood_path", ""))
	var spec_carbon_path: String = str(bus_spec.get("dash_trim_carbon_path", ""))
	_check(
		"Check 2: DataCatalog vn_sleeper_40 has v0.1.6 Mobihome 20-VIP specs",
		spec_seats == 20
		and spec_cabin_glb == "res://assets/models/buses/modules/mod_cabin_20vip.glb"
		and is_equal_approx(spec_fov, 62.0)
		and is_equal_approx(spec_pitch, -8.0)
		and spec_wood_path == "res://assets/textures/interior/mobihome_dash_trim_wood.jpg"
		and spec_carbon_path == "res://assets/textures/interior/mobihome_dash_trim_carbon.jpg",
		"seats=%d cabin=%s fov=%.1f pitch=%.1f wood=%s carbon=%s" % [
			spec_seats, spec_cabin_glb, spec_fov, spec_pitch, spec_wood_path, spec_carbon_path
		]
	)

	# ------------------------------------------------------------------------
	# Check 3: All 53/53 Required Nodes Exist on BusVisual
	# ------------------------------------------------------------------------
	var required_53_nodes: Array[String] = [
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
		# 5 High-craft 1P cockpit animated/trim details
		"Stalk_Left",
		"Stalk_Right",
		"Pedal_Gas",
		"Pedal_Brake",
		"Dash_Trim_Inlay",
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
	var missing_53: Array[String] = []
	for nname: String in required_53_nodes:
		if bus_visual.find_child(nname, true, false) == null:
			missing_53.append(nname)
	_check(
		"Check 3: All 53/53 required TECH_CONTRACTS.md nodes/sockets + Anchor_CockpitEye present on BusVisual",
		required_53_nodes.size() == 53 and missing_53.is_empty(),
		"expected=53 found=%d missing=%s" % [required_53_nodes.size() - missing_53.size(), str(missing_53)]
	)

	# ------------------------------------------------------------------------
	# Check 4: Socket_CabinInterior Auto-Mounted _ModCabin + 5 VIP_Bay_0..4 on VISUAL_LAYER_WORLD
	# ------------------------------------------------------------------------
	var sock_cabin: Node3D = bus_visual.find_child("Socket_CabinInterior", true, false) as Node3D
	var cabin_mod: Node3D = player_bus.call("get_cabin_module_node") as Node3D if player_bus.has_method("get_cabin_module_node") else null
	var sock_mod_child: Node3D = sock_cabin.get_node_or_null("_ModCabin") as Node3D if sock_cabin != null else null
	var missing_bays: Array[String] = []
	if cabin_mod != null:
		for bay_i: int in range(5):
			var bay_name: String = "VIP_Bay_%d" % bay_i
			if cabin_mod.find_child(bay_name, true, false) == null:
				missing_bays.append(bay_name)
	else:
		missing_bays.append("_ModCabin")

	var cabin_layer_res: Dictionary = _all_visuals_on_layer(cabin_mod, gc.VISUAL_LAYER_WORLD)
	var cabin_vis_list: Array[VisualInstance3D] = []
	_collect_visual_instances(cabin_mod, cabin_vis_list)
	var cabin_has_cockpit_bit: bool = false
	for vi: VisualInstance3D in cabin_vis_list:
		if (vi.layers & gc.VISUAL_LAYER_COCKPIT) != 0:
			cabin_has_cockpit_bit = true
			break

	_check(
		"Check 4: Socket_CabinInterior auto-mounted _ModCabin with 5 VIP_Bay_0..4 strictly on VISUAL_LAYER_WORLD",
		cabin_mod != null
		and sock_mod_child != null
		and cabin_mod == sock_mod_child
		and missing_bays.is_empty()
		and bool(cabin_layer_res["ok"])
		and not cabin_has_cockpit_bit,
		"cabin_mod=%s match_child=%s missing_bays=%s layers=%s cockpit_bit=%s" % [
			str(cabin_mod != null), str(cabin_mod == sock_mod_child), str(missing_bays), str(cabin_layer_res), str(cabin_has_cockpit_bit)
		]
	)

	# ------------------------------------------------------------------------
	# Check 5: CameraRig Reads Anchor_CockpitEye + v0.1.6 Framing & Reverse Cam
	# ------------------------------------------------------------------------
	if driving_hud != null:
		driving_hud.set_process(false)
	player_bus.call("set_parking_brake", true)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	await _step_physics(30)

	player_bus.call("set_camera_mode", gc.CameraMode.COCKPIT_1P)
	cam_rig.call("reset_camera_look")
	cam_rig.call("snap_to_bus")
	await _step_process(1)
	cam_rig.call("snap_to_bus")

	var main_cam: Camera3D = cam_rig.call("get_main_camera") as Camera3D
	var expected_eye: Vector3 = Vector3(-0.68, 2.28, -4.24)
	var anchor_eye_node: Node3D = bus_visual.find_child("Anchor_CockpitEye", true, false) as Node3D
	var anchor_local: Vector3 = player_bus.to_local(anchor_eye_node.global_position) if anchor_eye_node != null else Vector3(999.0, 999.0, 999.0)
	var live_cam_local: Vector3 = player_bus.to_local(main_cam.global_position) if main_cam != null else Vector3(999.0, 999.0, 999.0)
	var eye_base: Vector3 = cam_rig.call("get_cockpit_eye_local") as Vector3 if cam_rig.has_method("get_cockpit_eye_local") else Vector3(999.0, 999.0, 999.0)

	var eye_dist: float = eye_base.distance_to(expected_eye)
	var anchor_dist: float = anchor_local.distance_to(expected_eye)
	var live_cam_dist: float = live_cam_local.distance_to(expected_eye)
	var cockpit_fov: float = float(cam_rig.call("get_cockpit_fov")) if cam_rig.has_method("get_cockpit_fov") else -1.0
	var cockpit_pitch: float = float(cam_rig.call("get_cockpit_base_pitch_deg")) if cam_rig.has_method("get_cockpit_base_pitch_deg") else 99.0
	var cam_near: float = main_cam.near if main_cam != null else 99.0
	var rev_pos: Vector3 = cam_rig.call("get_reverse_cam_pos") as Vector3 if cam_rig.has_method("get_reverse_cam_pos") else Vector3.ZERO

	_check(
		"Check 5: CameraRig reads Anchor_CockpitEye (-0.68, 2.28, -4.24), FOV=62, pitch=-8, near<=0.061, reverse Z>=6.20",
		main_cam != null
		and anchor_dist < 0.01
		and eye_dist < 0.01
		and live_cam_dist < 0.015
		and is_equal_approx(cockpit_fov, 62.0)
		and is_equal_approx(main_cam.fov, 62.0)
		and is_equal_approx(cockpit_pitch, -8.0)
		and cam_near > 0.0 and cam_near <= 0.061
		and rev_pos.z >= 6.20,
		"anchor_dist=%.4f eye_dist=%.4f live_dist=%.4f fov=(%.1f,%.1f) pitch=%.1f near=%.4f rev_z=%.3f" % [
			anchor_dist, eye_dist, live_cam_dist, cockpit_fov, main_cam.fov if main_cam != null else -1.0, cockpit_pitch, cam_near, rev_pos.z
		]
	)

	# ------------------------------------------------------------------------
	# Check 6: COCKPIT_1P Settled Mirror Visibility + All 8/8 Clickable 3D Btn_* Hits
	# ------------------------------------------------------------------------
	var vp: Viewport = main_cam.get_viewport() if main_cam != null else null
	var vp_size: Vector2 = vp.get_visible_rect().size if vp != null else Vector2.ZERO
	var vp_aspect: float = vp_size.x / maxf(vp_size.y, 1.0)
	var vp_16_9_ok: bool = (vp_size == Vector2(1280.0, 720.0)) or (vp_size.x >= 640.0 and vp_aspect >= 1.70)
	var mirror_l: Node3D = bus_visual.find_child("MirrorSurface_L", true, false) as Node3D
	var mirror_r: Node3D = bus_visual.find_child("MirrorSurface_R", true, false) as Node3D

	var margin_x: float = 16.0
	var margin_y: float = 16.0
	var mirror_l_ok: bool = false
	var mirror_r_ok: bool = false
	var sp_ml: Vector2 = Vector2(-1.0, -1.0)
	var sp_mr: Vector2 = Vector2(-1.0, -1.0)
	if main_cam != null and vp_size.x > 64.0 and vp_size.y > 64.0:
		if mirror_l != null and not main_cam.is_position_behind(mirror_l.global_position):
			sp_ml = main_cam.unproject_position(mirror_l.global_position)
			mirror_l_ok = (
				sp_ml.x >= margin_x and sp_ml.x <= vp_size.x - margin_x
				and sp_ml.y >= margin_y and sp_ml.y <= vp_size.y - margin_y
				and sp_ml.x < vp_size.x * 0.5
			)
		if mirror_r != null and not main_cam.is_position_behind(mirror_r.global_position):
			sp_mr = main_cam.unproject_position(mirror_r.global_position)
			mirror_r_ok = (
				sp_mr.x >= margin_x and sp_mr.x <= vp_size.x - margin_x
				and sp_mr.y >= margin_y and sp_mr.y <= vp_size.y - margin_y
				and sp_mr.x > vp_size.x * 0.5
			)

	_check(
		"Check 6a: In settled COCKPIT_1P (16:9 1280x720), both MirrorSurface_L and MirrorSurface_R unproject inside viewport bounds",
		vp_16_9_ok and mirror_l_ok and mirror_r_ok,
		"vp=(%.0fx%.0f,aspect=%.2f,ok=%s) L=(%.1f,%.1f,ok=%s) R=(%.1f,%.1f,ok=%s)" % [
			vp_size.x, vp_size.y, vp_aspect, str(vp_16_9_ok), sp_ml.x, sp_ml.y, str(mirror_l_ok), sp_mr.x, sp_mr.y, str(mirror_r_ok)
		]
	)

	# Capture initial toggled bus states so all 8 switches are restored cleanly afterward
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
			continue
		var sp: Vector2 = main_cam.unproject_position(bnode.global_position)
		if sp.x < 0.0 or sp.x > vp_size.x or sp.y < 0.0 or sp.y > vp_size.y:
			btn_failures.append("%s:offscreen(%.1f,%.1f)" % [btn_name, sp.x, sp.y])
			continue
		var hit_action: String = str(player_bus.call("try_interact_cockpit_screen_pos", sp))
		if hit_action == expected_action:
			btn_hits_ok += 1
		else:
			btn_failures.append("%s:exp=%s,got=%s@sp(%.1f,%.1f)" % [btn_name, expected_action, hit_action, sp.x, sp.y])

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

	_check(
		"Check 6b: All 8/8 clickable 3D dashboard buttons (Btn_*) hit cleanly via unproject + raycast",
		btn_hits_ok == 8 and btn_failures.is_empty(),
		"hits=%d/8 failures=%s" % [btn_hits_ok, str(btn_failures)]
	)

	# ------------------------------------------------------------------------
	# Check 7: Dash_Trim_Inlay Mobihome Wood -> Carbon -> Wood Hot-Swap (0 Orphans)
	# ------------------------------------------------------------------------
	var orphans_pre_trim: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var dash_inlay: Node = bus_visual.find_child("Dash_Trim_Inlay", true, false)

	var mat_wood_0: StandardMaterial3D = _get_dash_trim_material(dash_inlay)
	var tex_wood_0: Texture2D = mat_wood_0.albedo_texture if mat_wood_0 != null else null
	var wood_path_0: String = tex_wood_0.resource_path if tex_wood_0 != null else ""
	var rough_wood_0: float = mat_wood_0.roughness if mat_wood_0 != null else -1.0
	var metal_wood_0: float = mat_wood_0.metallic if mat_wood_0 != null else -1.0

	eb.emit_signal("bus_customization_changed", {"dash_trim_style": "carbon"})
	await _step_process(1)
	var mat_carbon: StandardMaterial3D = _get_dash_trim_material(dash_inlay)
	var tex_carbon: Texture2D = mat_carbon.albedo_texture if mat_carbon != null else null
	var carbon_path: String = tex_carbon.resource_path if tex_carbon != null else ""
	var rough_carbon: float = mat_carbon.roughness if mat_carbon != null else -1.0
	var metal_carbon: float = mat_carbon.metallic if mat_carbon != null else -1.0
	var carbon_layer_ok: bool = bool(_all_visuals_on_layer(dash_inlay, gc.VISUAL_LAYER_COCKPIT)["ok"])

	eb.emit_signal("bus_customization_changed", {"dash_trim_style": "wood"})
	await _step_process(1)
	var mat_wood_1: StandardMaterial3D = _get_dash_trim_material(dash_inlay)
	var tex_wood_1: Texture2D = mat_wood_1.albedo_texture if mat_wood_1 != null else null
	var rough_wood_1: float = mat_wood_1.roughness if mat_wood_1 != null else -1.0
	var metal_wood_1: float = mat_wood_1.metallic if mat_wood_1 != null else -1.0
	var orphans_post_trim: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	_check(
		"Check 7: Dash_Trim_Inlay loads mobihome_dash_trim_wood.jpg -> carbon -> wood cleanly with 0 orphans",
		mat_wood_0 != null and mat_carbon != null and mat_wood_1 != null
		and tex_wood_0 != null and tex_carbon != null and tex_carbon != tex_wood_0 and tex_wood_1 == tex_wood_0
		and (wood_path_0 == "res://assets/textures/interior/mobihome_dash_trim_wood.jpg" or wood_path_0 == "res://assets/models/buses/vn_sleeper_40_mobihome_dash_trim_wood.jpg")
		and carbon_path == "res://assets/textures/interior/mobihome_dash_trim_carbon.jpg"
		and is_equal_approx(rough_wood_0, 0.24) and is_equal_approx(metal_wood_0, 0.04)
		and is_equal_approx(rough_carbon, 0.28) and is_equal_approx(metal_carbon, 0.16)
		and is_equal_approx(rough_wood_1, 0.24) and is_equal_approx(metal_wood_1, 0.04)
		and carbon_layer_ok
		and orphans_post_trim == orphans_pre_trim,
		"wood=%s(r=%.2f,m=%.2f) carbon=%s(r=%.2f,m=%.2f,diff=%s) wood1=(r=%.2f,m=%.2f) orphans=%d->%d" % [
			wood_path_0, rough_wood_0, metal_wood_0, carbon_path, rough_carbon, metal_carbon,
			str(tex_carbon != tex_wood_0), rough_wood_1, metal_wood_1, orphans_pre_trim, orphans_post_trim
		]
	)

	# ------------------------------------------------------------------------
	# Check 8: Live apply_custom_livery() Template Swap, Traversal Rejection & Default Restore
	# ------------------------------------------------------------------------
	var livery_dir_abs: String = ProjectSettings.globalize_path(gc.LIVERY_USER_DIR)
	DirAccess.make_dir_recursive_absolute(livery_dir_abs)
	var tmp_livery_path: String = gc.LIVERY_USER_DIR + "/_qa_w3_template.png"
	var tmp_livery_abs: String = ProjectSettings.globalize_path(tmp_livery_path)
	var tpl_src_path: String = "res://assets/textures/liveries/vn_sleeper_40_template.png"
	var def_src_path: String = "res://assets/textures/liveries/vn_sleeper_40_default.png"

	var tpl_bytes: PackedByteArray = FileAccess.get_file_as_bytes(tpl_src_path) if FileAccess.file_exists(tpl_src_path) else PackedByteArray()
	var copied_tpl_ok: bool = false
	if tpl_bytes.size() >= 24:
		var f_tpl: FileAccess = FileAccess.open(tmp_livery_path, FileAccess.WRITE)
		if f_tpl != null:
			f_tpl.store_buffer(tpl_bytes)
			f_tpl.close()
			copied_tpl_ok = FileAccess.file_exists(tmp_livery_path)

	var mat_liv_0: StandardMaterial3D = _find_livery_body_material(bus_visual)
	var tex_liv_0: Texture2D = mat_liv_0.albedo_texture if mat_liv_0 != null else null

	var applied_tpl: bool = bool(player_bus.call("apply_custom_livery", tmp_livery_path)) if copied_tpl_ok else false
	var mat_liv_tpl: StandardMaterial3D = _find_livery_body_material(bus_visual)
	var tex_liv_tpl: Texture2D = mat_liv_tpl.albedo_texture if mat_liv_tpl != null else null

	var rejected_traversal: bool = not bool(player_bus.call("apply_custom_livery", "user://liveries/../bsvn_profile_save.json"))
	var rejected_outside: bool = not bool(player_bus.call("apply_custom_livery", "res://project.godot"))

	var restored_def: bool = bool(player_bus.call("apply_custom_livery", def_src_path))
	var mat_liv_def: StandardMaterial3D = _find_livery_body_material(bus_visual)
	var tex_liv_def: Texture2D = mat_liv_def.albedo_texture if mat_liv_def != null else null

	if FileAccess.file_exists(tmp_livery_path):
		DirAccess.remove_absolute(tmp_livery_abs)
	var cleaned_tmp: bool = not FileAccess.file_exists(tmp_livery_path)

	_check(
		"Check 8: Live apply_custom_livery() swaps user template PNG, rejects traversal, restores bundled default PNG & cleans temp",
		copied_tpl_ok
		and applied_tpl
		and tex_liv_tpl != null and tex_liv_tpl is ImageTexture and tex_liv_tpl != tex_liv_0
		and rejected_traversal and rejected_outside
		and restored_def
		and tex_liv_def != null and tex_liv_def is Texture2D and tex_liv_def != tex_liv_tpl
		and tex_liv_def.get_width() > 0 and tex_liv_def.get_height() > 0
		and cleaned_tmp,
		"copied=%s applied_tpl=%s rej_trav=%s rej_out=%s restored_def=%s def_cls=%s cleaned=%s" % [
			str(copied_tpl_ok), str(applied_tpl), str(rejected_traversal), str(rejected_outside),
			str(restored_def), tex_liv_def.get_class() if tex_liv_def != null else "null", str(cleaned_tmp)
		]
	)

	# ------------------------------------------------------------------------
	# Check 9: Preserved Staging Backups Exist + export_presets.cfg Hygiene & CI Placeholders
	# ------------------------------------------------------------------------
	var staging_bus_exists: bool = FileAccess.file_exists("res://assets/models/buses/staging/vn_mobihome_20vip.glb")
	var staging_cabin_exists: bool = FileAccess.file_exists("res://assets/models/buses/staging/mod_cabin_20vip.glb")

	var cfg := ConfigFile.new()
	var cfg_err: Error = cfg.load("res://export_presets.cfg")
	var ios_excl: String = str(cfg.get_value("preset.0", "exclude_filter", "")) if cfg_err == OK else ""
	var and_excl: String = str(cfg.get_value("preset.1", "exclude_filter", "")) if cfg_err == OK else ""
	var ios_excl_staging: bool = ios_excl.contains("assets/models/buses/staging/*")
	var and_excl_staging: bool = and_excl.contains("assets/models/buses/staging/*")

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
		"Check 9: Preserved staging GLBs exist + export_presets.cfg excludes staging/* on iOS & Android with CI placeholders intact",
		staging_bus_exists and staging_cabin_exists and cfg_err == OK and ios_excl_staging and and_excl_staging and placeholders_ok,
		"bus=%s cabin=%s cfg_err=%d ios_excl=%s and_excl=%s placeholders=%s" % [
			str(staging_bus_exists), str(staging_cabin_exists), int(cfg_err),
			str(ios_excl_staging), str(and_excl_staging), str(placeholders_ok)
		]
	)

	# ------------------------------------------------------------------------
	# Check 10: Clean Teardown & Zero Leaked Orphan Nodes
	# ------------------------------------------------------------------------
	if driving_hud != null:
		driving_hud.set_process(true)
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)

	main_node.queue_free()
	await _step_process(4)
	await create_timer(0.08).timeout

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 10: Clean teardown with 0 leaked orphan nodes",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 3 v0.1.6 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
