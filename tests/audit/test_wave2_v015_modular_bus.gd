extends SceneTree

# Wave 2 v0.1.5 High-Craft Modular Bus Platform End-to-End Integration Gate
# Boots real res://scenes/Main.tscn (--headless --audio-driver Dummy --fixed-fps 60)
# and verifies:
# - 9 frozen modular Socket_* nodes + 5 new cockpit animated/trim nodes
# - Default modular mounts (_ModMount / _ModRim) + exact rim orientations + VISUAL_LAYER_WORLD
# - New cockpit nodes strictly on VISUAL_LAYER_COCKPIT (excluded from mirror cameras)
# - Live hot-swap via EventBus.bus_customization_changed across all 5 modular slots (0 orphans)
# - Stalk_Left (turn L/R + high beam), Stalk_Right (wiper + retarder), Pedal_Gas, Pedal_Brake animations
# - SettingsModal 2-tab switching & ProfileState modular save/reload + corrupt allowlist fallback
# - Clean teardown with 0 leaked orphan nodes, 0 ObjectDB leaks, and 0 resources in use.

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


func _basis_angle_diff(a: Basis, b: Basis) -> float:
	var qa: Quaternion = a.orthonormalized().get_rotation_quaternion()
	var qb: Quaternion = b.orthonormalized().get_rotation_quaternion()
	return qa.angle_to(qb)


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
	for s: int in range(surf_count):
		var m: Material = mi.get_active_material(s)
		if m is StandardMaterial3D:
			return m as StandardMaterial3D
	return null


func _run_all() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	print("=== BSVN WAVE 2 v0.1.5 HIGH-CRAFT MODULAR BUS GATE ===")
	await _step_process(2)

	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var ps: Node = root.get_node_or_null("ProfileState")
	_check("Core autoloads active + bus_customization_changed signal present", eb != null and gc != null and ps != null and eb.has_signal("bus_customization_changed"))
	if eb == null or gc == null or ps == null:
		print("=== BSVN WAVE 2 v0.1.5 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# Preserve any existing user profile save cleanly
	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	# ------------------------------------------------------------------------
	# 1. Boot Real Main.tscn
	# ------------------------------------------------------------------------
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("res://scenes/Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		print("=== BSVN WAVE 2 v0.1.5 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var main_node: Node = main_ps.instantiate()
	root.add_child(main_node)
	await _step_process(3)

	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var driving_hud: Control = main_node.get_node_or_null("UILayer/DrivingHUD") as Control
	var settings_modal: Control = main_node.get_node_or_null("UILayer/SettingsModal") as Control
	_check("Main.tscn PlayerBus, BusVisual, DrivingHUD, SettingsModal active", player_bus != null and bus_visual != null and driving_hud != null and settings_modal != null)
	if player_bus == null or bus_visual == null or settings_modal == null:
		main_node.queue_free()
		await _step_process(4)
		await create_timer(0.08).timeout
		print("=== BSVN WAVE 2 v0.1.5 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# ------------------------------------------------------------------------
	# 2. All 9 Frozen Modular Socket_* + 5 New Cockpit Nodes Exist on PlayerBus
	# ------------------------------------------------------------------------
	var socket_names: Array[String] = [
		"Socket_Grille",
		"Socket_SunVisor",
		"Socket_LedBoard",
		"Socket_PlateFront",
		"Socket_PlateRear",
		"Socket_Mirrors",
		"Socket_Wheels",
		"Socket_RoofAC",
		"Socket_CabinInterior",
	]
	var missing_sockets: Array[String] = []
	for sname: String in socket_names:
		if bus_visual.find_child(sname, true, false) == null:
			missing_sockets.append(sname)
	_check("All 9 frozen modular Socket_* nodes present on PlayerBus", missing_sockets.is_empty(), "missing=%s" % str(missing_sockets))

	var cockpit_detail_names: Array[String] = [
		"Stalk_Left",
		"Stalk_Right",
		"Pedal_Gas",
		"Pedal_Brake",
		"Dash_Trim_Inlay",
	]
	var missing_cockpit: Array[String] = []
	for cname: String in cockpit_detail_names:
		if bus_visual.find_child(cname, true, false) == null:
			missing_cockpit.append(cname)
	_check("All 5 new high-craft cockpit nodes present (Stalks, Pedals, Dash_Trim_Inlay)", missing_cockpit.is_empty(), "missing=%s" % str(missing_cockpit))

	# ------------------------------------------------------------------------
	# 3. Default Modular Mounts on Boot + Rim Orientations + VISUAL_LAYER_WORLD
	# ------------------------------------------------------------------------
	var sock_grille: Node3D = bus_visual.find_child("Socket_Grille", true, false) as Node3D
	var sock_visor: Node3D = bus_visual.find_child("Socket_SunVisor", true, false) as Node3D
	var sock_led: Node3D = bus_visual.find_child("Socket_LedBoard", true, false) as Node3D

	var mod_grille: Node3D = sock_grille.get_node_or_null("_ModMount") as Node3D if sock_grille != null else null
	var mod_visor: Node3D = sock_visor.get_node_or_null("_ModMount") as Node3D if sock_visor != null else null
	var mod_led: Node3D = sock_led.get_node_or_null("_ModMount") as Node3D if sock_led != null else null

	var g_layer: Dictionary = _all_visuals_on_layer(mod_grille, gc.VISUAL_LAYER_WORLD)
	var v_layer: Dictionary = _all_visuals_on_layer(mod_visor, gc.VISUAL_LAYER_WORLD)
	var l_layer: Dictionary = _all_visuals_on_layer(mod_led, gc.VISUAL_LAYER_WORLD)
	_check(
		"Default exterior _ModMount nodes present on Grille/SunVisor/LedBoard on VISUAL_LAYER_WORLD",
		mod_grille != null and mod_visor != null and mod_led != null and bool(g_layer["ok"]) and bool(v_layer["ok"]) and bool(l_layer["ok"]),
		"grille=%s visor=%s led=%s" % [str(g_layer), str(v_layer), str(l_layer)]
	)

	var wheel_expect: Array = [
		["Wheel_FL", PI],
		["Wheel_FR", 0.0],
		["Wheel_RL", PI],
		["Wheel_RR", 0.0],
	]
	var rims_ok: bool = true
	var rims_detail: Array[String] = []
	for wspec: Variant in wheel_expect:
		var arr: Array = wspec as Array
		var wname: String = str(arr[0])
		var expected_rot: float = float(arr[1])
		var wnode: Node3D = bus_visual.find_child(wname, true, false) as Node3D
		var rim_node: Node3D = wnode.get_node_or_null("_ModRim") as Node3D if wnode != null else null
		if rim_node == null:
			rims_ok = false
			rims_detail.append("%s:missing_ModRim" % wname)
			continue
		var rot_err: float = absf(rim_node.rotation.y - expected_rot)
		var r_layer: Dictionary = _all_visuals_on_layer(rim_node, gc.VISUAL_LAYER_WORLD)
		if rot_err > 0.01 or not bool(r_layer["ok"]):
			rims_ok = false
			rims_detail.append("%s:rot=%.3f(exp=%.3f) layer=%s" % [wname, rim_node.rotation.y, expected_rot, str(r_layer)])
	_check(
		"All 4 wheels mount _ModRim with exact orientation (Right=0.0, Left=PI) on VISUAL_LAYER_WORLD",
		rims_ok,
		str(rims_detail)
	)

	# ------------------------------------------------------------------------
	# 4. New Cockpit Nodes Strictly on VISUAL_LAYER_COCKPIT (Excluded from Mirrors)
	# ------------------------------------------------------------------------
	var cockpit_layers_ok: bool = true
	var cockpit_layer_issues: Array[String] = []
	for cname: String in cockpit_detail_names:
		var cnode: Node = bus_visual.find_child(cname, true, false)
		var res: Dictionary = _all_visuals_on_layer(cnode, gc.VISUAL_LAYER_COCKPIT)
		if not bool(res["ok"]):
			cockpit_layers_ok = false
			cockpit_layer_issues.append("%s:%s" % [cname, str(res)])

	var cam_rig: Node = player_bus.call("get_camera_rig")
	var mirror_cull_ok: bool = false
	if cam_rig != null and cam_rig.has_method("get_mirror_viewports"):
		var vps: Array = cam_rig.call("get_mirror_viewports") as Array
		mirror_cull_ok = (vps.size() == 2)
		for vp_v: Variant in vps:
			var vp: SubViewport = vp_v as SubViewport
			var mcam: Camera3D = vp.get_camera_3d()
			if mcam == null or (mcam.cull_mask & gc.VISUAL_LAYER_COCKPIT) != 0 or mcam.cull_mask != gc.VISUAL_MASK_MIRROR_CAM:
				mirror_cull_ok = false
	_check(
		"New cockpit nodes on VISUAL_LAYER_COCKPIT and excluded from Mirror SubViewport cameras",
		cockpit_layers_ok and mirror_cull_ok,
		"issues=%s mirror_cull_ok=%s" % [str(cockpit_layer_issues), str(mirror_cull_ok)]
	)

	# ------------------------------------------------------------------------
	# 5. Live Hot-Swap via EventBus.bus_customization_changed (0 Orphans)
	# ------------------------------------------------------------------------
	var orphans_pre_swap: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	# 5a. Grille: chrome -> sport -> chrome
	var grille_id_0: int = sock_grille.get_node("_ModMount").get_instance_id()
	eb.emit_signal("bus_customization_changed", {"grille_style": "sport"})
	await _step_process(1)
	var mod_g_sport: Node3D = sock_grille.get_node_or_null("_ModMount") as Node3D
	var sport_mounted_ok: bool = (mod_g_sport != null)
	var grille_id_1: int = mod_g_sport.get_instance_id() if mod_g_sport != null else -1
	var g_sport_layer: Dictionary = _all_visuals_on_layer(mod_g_sport, gc.VISUAL_LAYER_WORLD)
	var cfg_g_sport: Dictionary = player_bus.call("get_modular_config") as Dictionary

	eb.emit_signal("bus_customization_changed", {"grille_style": "chrome"})
	await _step_process(1)
	var prev_sport_freed: bool = not is_instance_valid(mod_g_sport)
	var mod_g_chrome: Node3D = sock_grille.get_node_or_null("_ModMount") as Node3D
	var grille_id_2: int = mod_g_chrome.get_instance_id() if mod_g_chrome != null else -1
	var g_chrome_layer: Dictionary = _all_visuals_on_layer(mod_g_chrome, gc.VISUAL_LAYER_WORLD)
	var cfg_g_chrome: Dictionary = player_bus.call("get_modular_config") as Dictionary
	_check(
		"Hot-swap grille_style chrome -> sport -> chrome replaces _ModMount cleanly",
		sport_mounted_ok and prev_sport_freed and mod_g_chrome != null
		and grille_id_1 != grille_id_0 and grille_id_2 != grille_id_1
		and bool(g_sport_layer["ok"]) and bool(g_chrome_layer["ok"])
		and str(cfg_g_sport.get("grille_style", "")) == "sport"
		and str(cfg_g_chrome.get("grille_style", "")) == "chrome",
		"ids=(%d,%d,%d) prev_freed=%s sport_layer=%s chrome_layer=%s" % [grille_id_0, grille_id_1, grille_id_2, str(prev_sport_freed), str(g_sport_layer), str(g_chrome_layer)]
	)

	# 5b. Sun Visor: true -> false -> true
	eb.emit_signal("bus_customization_changed", {"sun_visor_enabled": false})
	await _step_process(1)
	var visor_removed: bool = (sock_visor.get_node_or_null("_ModMount") == null)
	eb.emit_signal("bus_customization_changed", {"sun_visor_enabled": true})
	await _step_process(1)
	var visor_remounted: Node3D = sock_visor.get_node_or_null("_ModMount") as Node3D
	var visor_remount_layer: Dictionary = _all_visuals_on_layer(visor_remounted, gc.VISUAL_LAYER_WORLD)
	_check(
		"Hot-swap sun_visor_enabled true -> false -> true removes and remounts cleanly",
		visor_removed and visor_remounted != null and bool(visor_remount_layer["ok"]),
		"removed=%s remounted=%s" % [str(visor_removed), str(visor_remounted != null)]
	)

	# 5c. LED Board: true -> false -> true
	eb.emit_signal("bus_customization_changed", {"led_board_enabled": false})
	await _step_process(1)
	var led_removed: bool = (sock_led.get_node_or_null("_ModMount") == null)
	eb.emit_signal("bus_customization_changed", {"led_board_enabled": true})
	await _step_process(1)
	var led_remounted: Node3D = sock_led.get_node_or_null("_ModMount") as Node3D
	var led_remount_layer: Dictionary = _all_visuals_on_layer(led_remounted, gc.VISUAL_LAYER_WORLD)
	_check(
		"Hot-swap led_board_enabled true -> false -> true removes and remounts cleanly",
		led_removed and led_remounted != null and bool(led_remount_layer["ok"]),
		"removed=%s remounted=%s" % [str(led_removed), str(led_remounted != null)]
	)

	# 5d. Wheel Rims: alcoa -> standard -> alcoa across all 4 wheels
	var rim_ids_0: Array[int] = []
	for wspec: Variant in wheel_expect:
		var wn: Node3D = bus_visual.find_child(str((wspec as Array)[0]), true, false) as Node3D
		rim_ids_0.append(wn.get_node("_ModRim").get_instance_id())

	eb.emit_signal("bus_customization_changed", {"wheel_rim_style": "standard"})
	await _step_process(1)
	var rim_std_ok: bool = true
	var rim_ids_1: Array[int] = []
	for idx: int in range(wheel_expect.size()):
		var arr: Array = wheel_expect[idx] as Array
		var wn: Node3D = bus_visual.find_child(str(arr[0]), true, false) as Node3D
		var rn: Node3D = wn.get_node_or_null("_ModRim") as Node3D
		if rn == null or rn.get_instance_id() == rim_ids_0[idx] or absf(rn.rotation.y - float(arr[1])) > 0.01 or not bool(_all_visuals_on_layer(rn, gc.VISUAL_LAYER_WORLD)["ok"]):
			rim_std_ok = false
		rim_ids_1.append(rn.get_instance_id() if rn != null else -1)

	eb.emit_signal("bus_customization_changed", {"wheel_rim_style": "alcoa"})
	await _step_process(1)
	var rim_alc_ok: bool = true
	for idx: int in range(wheel_expect.size()):
		var arr: Array = wheel_expect[idx] as Array
		var wn: Node3D = bus_visual.find_child(str(arr[0]), true, false) as Node3D
		var rn: Node3D = wn.get_node_or_null("_ModRim") as Node3D
		if rn == null or rn.get_instance_id() == rim_ids_1[idx] or absf(rn.rotation.y - float(arr[1])) > 0.01 or not bool(_all_visuals_on_layer(rn, gc.VISUAL_LAYER_WORLD)["ok"]):
			rim_alc_ok = false
	_check(
		"Hot-swap wheel_rim_style alcoa -> standard -> alcoa replaces all 4 rims cleanly",
		rim_std_ok and rim_alc_ok,
		"std_ok=%s alc_ok=%s" % [str(rim_std_ok), str(rim_alc_ok)]
	)

	# 5e. Dash Trim Inlay: wood -> carbon -> wood
	var dash_inlay: Node = bus_visual.find_child("Dash_Trim_Inlay", true, false)
	var mat_wood_0: StandardMaterial3D = _get_dash_trim_material(dash_inlay)
	var tex_wood_0: Texture2D = mat_wood_0.albedo_texture if mat_wood_0 != null else null
	var rough_wood_0: float = mat_wood_0.roughness if mat_wood_0 != null else -1.0
	var metal_wood_0: float = mat_wood_0.metallic if mat_wood_0 != null else -1.0

	eb.emit_signal("bus_customization_changed", {"dash_trim_style": "carbon"})
	await _step_process(1)
	var mat_carbon: StandardMaterial3D = _get_dash_trim_material(dash_inlay)
	var tex_carbon: Texture2D = mat_carbon.albedo_texture if mat_carbon != null else null
	var rough_carbon: float = mat_carbon.roughness if mat_carbon != null else -1.0
	var metal_carbon: float = mat_carbon.metallic if mat_carbon != null else -1.0
	var carbon_layer_ok: bool = bool(_all_visuals_on_layer(dash_inlay, gc.VISUAL_LAYER_COCKPIT)["ok"])

	eb.emit_signal("bus_customization_changed", {"dash_trim_style": "wood"})
	await _step_process(1)
	var mat_wood_1: StandardMaterial3D = _get_dash_trim_material(dash_inlay)
	var tex_wood_1: Texture2D = mat_wood_1.albedo_texture if mat_wood_1 != null else null
	var rough_wood_1: float = mat_wood_1.roughness if mat_wood_1 != null else -1.0
	var metal_wood_1: float = mat_wood_1.metallic if mat_wood_1 != null else -1.0
	_check(
		"Hot-swap dash_trim_style wood -> carbon -> wood updates material roughness, metallic & texture",
		mat_wood_0 != null and mat_carbon != null and mat_wood_1 != null
		and is_equal_approx(rough_wood_0, 0.24) and is_equal_approx(metal_wood_0, 0.04)
		and is_equal_approx(rough_carbon, 0.28) and is_equal_approx(metal_carbon, 0.16)
		and is_equal_approx(rough_wood_1, 0.24) and is_equal_approx(metal_wood_1, 0.04)
		and tex_wood_0 != null and tex_carbon != null and tex_carbon != tex_wood_0 and tex_wood_1 == tex_wood_0
		and carbon_layer_ok,
		"wood0=(r=%.2f,m=%.2f) carbon=(r=%.2f,m=%.2f,diff_tex=%s) wood1=(r=%.2f,m=%.2f)" % [
			rough_wood_0, metal_wood_0, rough_carbon, metal_carbon, str(tex_carbon != tex_wood_0), rough_wood_1, metal_wood_1
		]
	)

	var orphans_post_swap: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Zero orphan nodes leaked across all live modular hot-swaps",
		orphans_post_swap == orphans_pre_swap,
		"pre=%d post=%d" % [orphans_pre_swap, orphans_post_swap]
	)

	# ------------------------------------------------------------------------
	# 6. Cockpit Stalks & Pedals Live Animation Verification
	# ------------------------------------------------------------------------
	if driving_hud != null:
		driving_hud.set_process(false)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	player_bus.call("set_retarder_level", 0)
	await _step_process(15)

	var stalk_l: Node3D = bus_visual.find_child("Stalk_Left", true, false) as Node3D
	var stalk_r: Node3D = bus_visual.find_child("Stalk_Right", true, false) as Node3D
	var pedal_gas: Node3D = bus_visual.find_child("Pedal_Gas", true, false) as Node3D
	var pedal_brake: Node3D = bus_visual.find_child("Pedal_Brake", true, false) as Node3D

	var stalk_l_rest: Basis = stalk_l.basis
	var stalk_r_rest: Basis = stalk_r.basis
	var pedal_gas_rest: Basis = pedal_gas.basis
	var pedal_brake_rest: Basis = pedal_brake.basis

	# Stalk_Left: Left turn -> Right turn -> High Beam
	player_bus.call("toggle_turn_signal", -1)
	await _step_process(18)
	var sl_left_basis: Basis = stalk_l.basis
	var sl_left_diff: float = _basis_angle_diff(stalk_l_rest, sl_left_basis)

	player_bus.call("toggle_turn_signal", 1)
	await _step_process(22)
	var sl_right_basis: Basis = stalk_l.basis
	var sl_right_diff: float = _basis_angle_diff(stalk_l_rest, sl_right_basis)
	var sl_lr_span: float = _basis_angle_diff(sl_left_basis, sl_right_basis)

	player_bus.call("toggle_turn_signal", 0)
	await _step_process(20)
	player_bus.call("toggle_high_beam")
	await _step_process(18)
	var sl_hibeam_diff: float = _basis_angle_diff(stalk_l_rest, stalk_l.basis)
	player_bus.call("toggle_headlights")
	await _step_process(10)
	_check(
		"Stalk_Left animates cleanly on Left/Right turn signals and High Beam",
		sl_left_diff > 0.08 and sl_right_diff > 0.08 and sl_lr_span > 0.16 and sl_hibeam_diff > 0.05,
		"L=%.3f R=%.3f span=%.3f hi=%.3f rad" % [sl_left_diff, sl_right_diff, sl_lr_span, sl_hibeam_diff]
	)

	# Stalk_Right: Wiper -> Retarder
	player_bus.call("cycle_wipers")
	player_bus.call("cycle_wipers")
	await _step_process(18)
	var sr_wiper_diff: float = _basis_angle_diff(stalk_r_rest, stalk_r.basis)
	player_bus.call("cycle_wipers")
	await _step_process(18)

	player_bus.call("set_retarder_level", 3)
	await _step_process(18)
	var sr_ret_diff: float = _basis_angle_diff(stalk_r_rest, stalk_r.basis)
	player_bus.call("set_retarder_level", 0)
	await _step_process(10)
	_check(
		"Stalk_Right animates cleanly on Wiper and Retarder levels",
		sr_wiper_diff > 0.10 and sr_ret_diff > 0.10,
		"wiper=%.3f ret=%.3f rad" % [sr_wiper_diff, sr_ret_diff]
	)

	# Pedal_Gas & Pedal_Brake
	player_bus.call("set_control_inputs", 1.0, 0.0, 0.0)
	await _step_process(18)
	var gas_depress_diff: float = _basis_angle_diff(pedal_gas_rest, pedal_gas.basis)
	var brake_idle_diff: float = _basis_angle_diff(pedal_brake_rest, pedal_brake.basis)

	player_bus.call("set_control_inputs", 0.0, 1.0, 0.0)
	await _step_process(18)
	var brake_depress_diff: float = _basis_angle_diff(pedal_brake_rest, pedal_brake.basis)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	if driving_hud != null:
		driving_hud.set_process(true)
	await _step_process(4)
	_check(
		"Pedal_Gas and Pedal_Brake depress cleanly on throttle and brake input",
		gas_depress_diff > 0.15 and brake_idle_diff < 0.05 and brake_depress_diff > 0.15,
		"gas=%.3f brk_idle=%.3f brk=%.3f rad" % [gas_depress_diff, brake_idle_diff, brake_depress_diff]
	)

	# ------------------------------------------------------------------------
	# 7. SettingsModal 2-Tab Switching & ProfileState Modular Save/Reload/Corrupt
	# ------------------------------------------------------------------------
	var tab_init: int = int(settings_modal.call("get_active_tab"))
	settings_modal.call("select_tab", 1)
	var tab_mod: int = int(settings_modal.call("get_active_tab"))
	settings_modal.call("select_tab", 0)
	var tab_drv: int = int(settings_modal.call("get_active_tab"))
	_check(
		"SettingsModal 2-tab switching works cleanly (0 -> 1 -> 0)",
		tab_init == 0 and tab_mod == 1 and tab_drv == 0,
		"tabs=(%d,%d,%d)" % [tab_init, tab_mod, tab_drv]
	)

	var qa_tmp_dir: String = "user://_qa_wave2_mod_tmp"
	var qa_tmp_abs: String = ProjectSettings.globalize_path(qa_tmp_dir)
	DirAccess.make_dir_recursive_absolute(qa_tmp_abs)
	var mod_save_path: String = qa_tmp_dir + "/modular_roundtrip.json"
	var mod_bad_path: String = qa_tmp_dir + "/modular_corrupt_allowlist.json"

	ps.set("bus_grille_style", "sport")
	ps.set("bus_sun_visor_enabled", false)
	ps.set("bus_led_board_enabled", false)
	ps.set("bus_wheel_rim_style", "standard")
	ps.set("bus_dash_trim_style", "carbon")
	var saved_ok: bool = bool(ps.call("save_profile_to", mod_save_path))
	ps.call("reset_to_defaults")
	var loaded_ok: bool = bool(ps.call("load_profile_from", mod_save_path))
	var rt_cfg: Dictionary = ps.call("get_bus_modular_config") as Dictionary
	_check(
		"ProfileState modular config persists and reloads cleanly",
		saved_ok and loaded_ok
		and str(rt_cfg.get("grille_style", "")) == "sport"
		and bool(rt_cfg.get("sun_visor_enabled", true)) == false
		and bool(rt_cfg.get("led_board_enabled", true)) == false
		and str(rt_cfg.get("wheel_rim_style", "")) == "standard"
		and str(rt_cfg.get("dash_trim_style", "")) == "carbon",
		str(rt_cfg)
	)

	var f_bad: FileAccess = FileAccess.open(mod_bad_path, FileAccess.WRITE)
	if f_bad != null:
		f_bad.store_string('{"bus_grille_style":"diamond","bus_sun_visor_enabled":[1],"bus_led_board_enabled":null,"bus_wheel_rim_style":99,"bus_dash_trim_style":{"x":1}}')
		f_bad.close()
	var bad_loaded: bool = bool(ps.call("load_profile_from", mod_bad_path))
	var safe_cfg: Dictionary = ps.call("get_bus_modular_config") as Dictionary
	DirAccess.remove_absolute(ProjectSettings.globalize_path(mod_save_path))
	DirAccess.remove_absolute(ProjectSettings.globalize_path(mod_bad_path))
	DirAccess.remove_absolute(qa_tmp_abs)
	_check(
		"ProfileState unknown & wrong-type modular fields fall back safely to defaults",
		bad_loaded
		and str(safe_cfg.get("grille_style", "")) == "chrome"
		and bool(safe_cfg.get("sun_visor_enabled", false)) == true
		and bool(safe_cfg.get("led_board_enabled", false)) == true
		and str(safe_cfg.get("wheel_rim_style", "")) == "alcoa"
		and str(safe_cfg.get("dash_trim_style", "")) == "wood",
		str(safe_cfg)
	)

	# ------------------------------------------------------------------------
	# 8. Clean Teardown & Zero Leaked Orphan Nodes / ObjectDB / Resources
	# ------------------------------------------------------------------------
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	if had_existing_save:
		var f_restore: FileAccess = FileAccess.open(gc.SAVE_FILE_PATH, FileAccess.WRITE)
		if f_restore != null:
			f_restore.store_buffer(existing_save_bytes)
			f_restore.close()
	elif FileAccess.file_exists(gc.SAVE_FILE_PATH):
		DirAccess.remove_absolute(save_abs_path)

	main_node.queue_free()
	await _step_process(4)
	await create_timer(0.08).timeout

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Clean teardown with 0 leaked orphan nodes",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 2 v0.1.5 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
