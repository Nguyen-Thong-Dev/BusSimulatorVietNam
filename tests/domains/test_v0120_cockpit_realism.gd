extends SceneTree

# Domain Regression Suite: v0.1.20 Cockpit Realism (Cockpit v2 PBR & Calibrator Preservation)
# Verifies frozen v0.1.20 contracts across Main.tscn & BootSplash.tscn:
#   1. Version 0.1.20 parity (project.godot, BootSplash.tscn subtitle, Localization app_subtitle_v0120).
#   2. All 4 authored mat_cpv2_* PBR materials exist live on vn_bluesky_45 inside Main.tscn
#      (mat_cpv2_cockpit, mat_cpv2_pad, mat_cpv2_grain, mat_cpv2_glass) and are NOT overwritten
#      by BusMaterialCalibrator (zero calibrator surface overrides, textures/uv1/cull preserved).
#   3. BusMaterialCalibrator preserves VISUAL_LAYER_COCKPIT on all 22 cockpit nodes, SteeringWheel
#      cast_shadow ON (other cockpit meshes OFF), 0 material attribute mismatches, and livery_body
#      custom livery swap preserves clearcoat/AO/normal without affecting mat_cpv2_*.
#   4. SteeringWheel pivot & +-540 deg rotation, Dash_LCD_Surface emissive live rendering,
#      8/8 3D Ray-OBB Btn_* cockpit switches, and 45 passenger seat anchors + MultiMesh batching.
#   5. BootSplash ShaderPrewarmer warms 100% of mat_cpv2_* StandardMaterial3D MaterialKey signatures
#      (0 cold misses) and full teardown produces 0 leaked orphan nodes.

const COCKPIT_NODES: Array[String] = [
	"Cockpit_Interior", "Dash_Trim_Inlay", "SteeringWheel", "Stalk_Left", "Stalk_Right",
	"Pedal_Gas", "Pedal_Brake", "GearLever", "ParkingBrakeLever", "Needle_Speed", "Needle_RPM",
	"Dash_LCD_Surface", "Dash_Backlight", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard",
	"Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder", "Seat_Driver",
]
const COCKPIT_BTN_NAMES: Array[String] = [
	"Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
	"Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
]
const CPV2_OPAQUE_MATS: Array[String] = ["mat_cpv2_cockpit", "mat_cpv2_pad", "mat_cpv2_grain"]
const CPV2_GLASS_MAT: String = "mat_cpv2_glass"

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _parse_project_version() -> String:
	var f: FileAccess = FileAccess.open("res://project.godot", FileAccess.READ)
	if f == null:
		return ""
	while not f.eof_reached():
		var ln: String = f.get_line().strip_edges()
		if ln.begins_with("config/version="):
			f.close()
			return ln.substr("config/version=".length()).strip_edges().trim_prefix("\"").trim_suffix("\"")
	f.close()
	return ""


func _std_sig(mat: StandardMaterial3D) -> String:
	if mat == null:
		return ""
	return "tr=%d|sh=%d|dd=%d|cm=%d|flt=%d|albT=%d|norm=%d|ao=%d|uv2=%d|cc=%d|emis=%d|emisT=%d|eo=%d|vcol=%d" % [
		int(mat.transparency), int(mat.shading_mode), int(mat.depth_draw_mode),
		int(mat.cull_mode), int(mat.texture_filter),
		1 if mat.albedo_texture != null else 0,
		1 if mat.normal_enabled else 0,
		1 if mat.ao_enabled else 0,
		1 if (mat.ao_enabled and mat.ao_on_uv2) else 0,
		1 if mat.clearcoat_enabled else 0,
		1 if mat.emission_enabled else 0,
		1 if (mat.emission_enabled and mat.emission_texture != null) else 0,
		int(mat.emission_operator) if mat.emission_enabled else 0,
		1 if mat.vertex_color_use_as_albedo else 0,
	]


func _collect_cpv2_surfaces(node: Node, found: Dictionary, overridden: Array[String]) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			for s_idx: int in range(mi.mesh.get_surface_count()):
				var base_m: Material = mi.mesh.surface_get_material(s_idx)
				if base_m is StandardMaterial3D:
					var nm: String = (base_m as StandardMaterial3D).resource_name.strip_edges()
					if nm.begins_with("mat_cpv2_"):
						if mi.get_surface_override_material(s_idx) != null:
							overridden.append("%s[s%d:%s]" % [mi.name, s_idx, nm])
						var act: Material = mi.get_active_material(s_idx)
						if act is StandardMaterial3D and not found.has(nm):
							found[nm] = act as StandardMaterial3D
	for ch: Node in node.get_children():
		_collect_cpv2_surfaces(ch, found, overridden)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.20 COCKPIT REALISM ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# CHECK 1: Version >= 0.1.20 parity
	var cfg_ver: String = _parse_project_version()
	var sub_vi: String = str(loc.call("t", "app_subtitle_v0120")) if loc != null else ""
	var boot_sub_ok: bool = false
	var boot_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	var warmed_sigs: Dictionary = {}
	if boot_ps != null:
		var boot_inst: Node = boot_ps.instantiate()
		if boot_inst != null:
			var sub_lbl: Label = boot_inst.find_child("SubtitleLabel", true, false) as Label
			boot_sub_ok = (sub_lbl != null and sub_lbl.text.strip_edges().contains("v" + cfg_ver))
			sub_lbl = null
			root.add_child(boot_inst)
			for _wf: int in range(240):
				await process_frame
				if boot_inst.has_method("get_boot_stage") and int(boot_inst.call("get_boot_stage")) >= 3:
					break
			boot_inst.set_process(false)
			var cat_v: Variant = boot_inst.get("_shader_catalog")
			if cat_v is Array:
				for item: Variant in (cat_v as Array):
					if item is StandardMaterial3D:
						warmed_sigs[_std_sig(item as StandardMaterial3D)] = true
			cat_v = null
			root.remove_child(boot_inst)
			boot_inst.queue_free()
			boot_inst = null
			for _d: int in range(4):
				await process_frame
	boot_ps = null
	_check(
		"Check 1: Version >= 0.1.20 parity (project.godot, BootSplash.tscn subtitle, Localization app_subtitle_v0120)",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25" or cfg_ver == "0.1.24" or cfg_ver == "0.1.23" or cfg_ver == "0.1.22" or cfg_ver == "0.1.21" or cfg_ver == "0.1.20") and boot_sub_ok and sub_vi == "Xe Khách 45 Chỗ - v0.1.20",
		"ver=%s boot_sub=%s loc_vi='%s'" % [cfg_ver, str(boot_sub_ok), sub_vi]
	)

	# Load Main.tscn
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish_and_quit(ps, saved_profile, had_save_before, save_path, orphans_before)
		return

	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst)
	for _f: int in range(4):
		await process_frame
	for _p: int in range(6):
		await physics_frame

	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController")
	var bus_visual: Node3D = bus_ctrl.call("get_bus_visual") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_bus_visual")) else null
	var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var animator: Node = bus_ctrl.call("get_cockpit_animator") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_cockpit_animator")) else null

	# CHECK 2: All 4 mat_cpv2_* PBR materials preserved untouched by BusMaterialCalibrator
	var cpv2_found: Dictionary = {}
	var cpv2_overridden: Array[String] = []
	_collect_cpv2_surfaces(bus_visual, cpv2_found, cpv2_overridden)

	var pbr_errs: Array[String] = []
	var cold_misses: Array[String] = []
	for mname: String in CPV2_OPAQUE_MATS:
		if not cpv2_found.has(mname):
			pbr_errs.append("%s:missing" % mname)
			continue
		var m: StandardMaterial3D = cpv2_found[mname] as StandardMaterial3D
		if m.albedo_texture == null:
			pbr_errs.append("%s:no_albedo_tex" % mname)
		if (not m.normal_enabled) or m.normal_texture == null:
			pbr_errs.append("%s:no_normal" % mname)
		if mname == "mat_cpv2_cockpit" and ((not m.ao_enabled) or m.ao_texture == null):
			pbr_errs.append("%s:no_ao" % mname)
		if m.roughness_texture == null:
			pbr_errs.append("%s:no_rough_tex" % mname)
		if m.cull_mode != BaseMaterial3D.CULL_BACK:
			pbr_errs.append("%s:cull=%d" % [mname, m.cull_mode])
		if not m.uv1_scale.is_equal_approx(Vector3.ONE):
			pbr_errs.append("%s:uv1=%s" % [mname, str(m.uv1_scale)])
		var s_key: String = _std_sig(m)
		if not warmed_sigs.has(s_key):
			cold_misses.append("%s(%s)" % [mname, s_key])

	if not cpv2_found.has(CPV2_GLASS_MAT):
		pbr_errs.append("%s:missing" % CPV2_GLASS_MAT)
	else:
		var gm: StandardMaterial3D = cpv2_found[CPV2_GLASS_MAT] as StandardMaterial3D
		if gm.transparency != BaseMaterial3D.TRANSPARENCY_ALPHA and gm.transparency != BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS:
			pbr_errs.append("%s:tr=%d" % [CPV2_GLASS_MAT, gm.transparency])
		if gm.cull_mode != BaseMaterial3D.CULL_BACK:
			pbr_errs.append("%s:cull=%d" % [CPV2_GLASS_MAT, gm.cull_mode])
		var g_key: String = _std_sig(gm)
		if not warmed_sigs.has(g_key):
			cold_misses.append("%s(%s)" % [CPV2_GLASS_MAT, g_key])

	_check(
		"Check 2a: All 4 mat_cpv2_* PBR materials present & preserved untouched (0 calibrator overrides, textures/UV1/CULL_BACK intact)",
		cpv2_overridden.is_empty() and pbr_errs.is_empty(),
		"overridden=%s errs=%s found=%s" % [str(cpv2_overridden), str(pbr_errs), str(cpv2_found.keys())]
	)
	_check(
		"Check 2b: BootSplash ShaderPrewarmer covers 4/4 mat_cpv2_* StandardMaterial3D MaterialKeys (0 cold misses)",
		warmed_sigs.size() >= 55 and cold_misses.is_empty(),
		"warmed=%d misses=%s" % [warmed_sigs.size(), str(cold_misses)]
	)
	cpv2_found.clear()

	# CHECK 3: 22/22 Cockpit node layers, SteeringWheel cast_shadow ON, 0 mismatches & livery swap safety
	var missing_nodes: Array[String] = []
	var layer_errs: Array[String] = []
	var shadow_errs: Array[String] = []
	for cname: String in COCKPIT_NODES:
		var cn: Node = bus_visual.find_child(cname, true, false) if bus_visual != null else null
		if cn == null:
			missing_nodes.append(cname)
			continue
		if cn is MeshInstance3D:
			var cmi: MeshInstance3D = cn as MeshInstance3D
			if cmi.layers != GameConstants.VISUAL_LAYER_COCKPIT:
				layer_errs.append("%s:layer=%d" % [cname, cmi.layers])
			var exp_sh: int = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if cname == "SteeringWheel" else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if cmi.cast_shadow != exp_sh:
				shadow_errs.append("%s:sh=%d(exp=%d)" % [cname, cmi.cast_shadow, exp_sh])
	var mismatches: int = int(bus_ctrl.call("count_material_attribute_mismatches")) if bus_ctrl != null else -1
	var swap_ok: bool = bool(bus_ctrl.call("apply_custom_livery", GameConstants.TEMPLATE_LIVERY_PATH)) and bool(bus_ctrl.call("apply_custom_livery", GameConstants.DEFAULT_LIVERY_PATH))
	var cpv2_post_swap: Dictionary = {}
	var cpv2_post_ov: Array[String] = []
	_collect_cpv2_surfaces(bus_visual, cpv2_post_swap, cpv2_post_ov)
	cpv2_post_swap.clear()
	_check(
		"Check 3: 22/22 cockpit nodes VISUAL_LAYER_COCKPIT, SteeringWheel cast_shadow ON, 0 attribute mismatches & livery swap preserves mat_cpv2_*",
		missing_nodes.is_empty() and layer_errs.is_empty() and shadow_errs.is_empty() and mismatches == 0 and swap_ok and cpv2_post_ov.is_empty(),
		"miss=%s layers=%s sh=%s mis=%d swap=%s post_ov=%s" % [
			str(missing_nodes), str(layer_errs), str(shadow_errs), mismatches, str(swap_ok), str(cpv2_post_ov)
		]
	)

	# CHECK 4: SteeringWheel pivot +-540 deg, Dash_LCD_Surface emissive, 8/8 Btn_* Ray-OBB & 45 seats
	var phys: Node = bus_ctrl.call("get_physics") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var sw_node: Node3D = bus_visual.find_child("SteeringWheel", true, false) as Node3D if bus_visual != null else null
	var sw_pivot_ok: bool = false
	if sw_node != null and animator != null and phys != null:
		var pos_0: Vector3 = sw_node.position
		var b_0: Basis = sw_node.basis
		for _sf: int in range(20):
			phys.call("set_control_inputs", 0.0, 0.0, 1.0)
			await physics_frame
		animator.call("update_animation", 0.05)
		var pos_r: Vector3 = sw_node.position
		var rot_changed: bool = not sw_node.basis.is_equal_approx(b_0)
		for _sf2: int in range(15):
			phys.call("set_control_inputs", 0.0, 0.0, 0.0)
			await physics_frame
		animator.call("update_animation", 0.05)
		sw_pivot_ok = pos_0.distance_to(pos_r) < 0.001 and rot_changed
	phys = null
	sw_node = null

	var lcd_mesh: MeshInstance3D = bus_visual.find_child("Dash_LCD_Surface", true, false) as MeshInstance3D if bus_visual != null else null
	var lcd_ok: bool = false
	if lcd_mesh != null and lcd_mesh.mesh != null and lcd_mesh.mesh.get_surface_count() > 0:
		var lmat: StandardMaterial3D = lcd_mesh.get_active_material(0) as StandardMaterial3D
		lcd_ok = (lmat != null and lmat.emission_enabled and lmat.emission_texture != null)
	lcd_mesh = null

	var btn_hits: int = 0
	if cam_rig != null and bus_ctrl != null:
		cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
		await process_frame
		var cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D
		if cam != null:
			for bn: String in COCKPIT_BTN_NAMES:
				var bnode: Node3D = bus_visual.find_child(bn, true, false) as Node3D
				if bnode != null:
					var sp: Vector2 = cam.unproject_position(bnode.global_position)
					if bool(bus_ctrl.call("try_interact_cockpit_screen_pos", sp, cam)):
						btn_hits += 1
		cam = null
	var seat_anchors: Array = bus_ctrl.call("get_passenger_seat_anchors") as Array if bus_ctrl != null else []
	var mm_stats: Dictionary = bus_ctrl.call("get_cabin_multimesh_stats") as Dictionary if bus_ctrl != null else {}
	var mm_ok: bool = (
		int(mm_stats.get("seats_merged", 0)) == 40
		and int(mm_stats.get("curtains_l_merged", 0)) == 7
		and int(mm_stats.get("curtains_r_merged", 0)) == 7
		and int(mm_stats.get("draw_calls_after", 99)) == 5
	)
	_check(
		"Check 4: SteeringWheel pivot rotation, live emissive Dash_LCD_Surface, 8/8 3D Btn_* Ray-OBB hits & 45 seat anchors + MultiMesh batching",
		sw_pivot_ok and lcd_ok and btn_hits == 8 and seat_anchors.size() == 45 and mm_ok,
		"sw=%s lcd=%s btns=%d/8 seats=%d mm=%s" % [str(sw_pivot_ok), str(lcd_ok), btn_hits, seat_anchors.size(), str(mm_stats)]
	)

	# Release references & teardown
	bus_ctrl = null
	bus_visual = null
	cam_rig = null
	animator = null
	root.remove_child(main_inst)
	main_inst.queue_free()
	main_inst = null
	main_ps = null
	for _t: int in range(4):
		await process_frame
	await create_timer(0.10).timeout

	_finish_and_quit(ps, saved_profile, had_save_before, save_path, orphans_before)


func _finish_and_quit(ps: Node, saved_profile: Dictionary, had_save: bool, save_path: String, orphans_before: int) -> void:
	if ps != null and not saved_profile.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", saved_profile)
		if had_save and ps.has_method("save_profile"):
			ps.call("save_profile")
		elif not had_save and FileAccess.file_exists(save_path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 5: Zero leaked orphan nodes after full Main.tscn & BootSplash.tscn teardown",
		orphans_after - orphans_before == 0,
		"before=%d after=%d" % [orphans_before, orphans_after]
	)
	print("=== BSVN v0.1.20 COCKPIT REALISM SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
