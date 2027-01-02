extends SceneTree

# Domain Regression Suite: v0.1.27 Cockpit/HUD Ergonomics, Steering Wheel Horn,
# DrivingTab Horn Selector w/ Preview, LED Cabin Lights, Crossed-X Wipers & No-Haptic Collision.
# Verifies frozen v0.1.27 contracts (ui_av.md Section 12 & vehicle_physics.md Section 6):
#   1. Version 0.1.27 (build 24) parity across project.godot, export_presets, dlc_manifest, BootSplash & Localization
#   2. DrivingHUD CC <-> R0 swap across 1280x720 & 1560x720, Left/Right steer, hud_scale 0.80..1.30 & 0 HUD UI SFX
#   3. 2D HUD Steering Wheel center-hub horn vs outer-rim steering separation (WHEEL mode)
#   4. 3D Cockpit SteeringWheel center-hub horn (BusController.try_hit_cockpit_horn) in 1P (even in BUTTONS mode)
#   5. Default Horn moved SoundTab -> DrivingTab + UISfx.preview_horn() (5 UI + 3 horn streams, stop on modal close)
#   6. LED Cabin Lights (LED/L1/L2), dedicated "cabin_led" icon (slot 17) & real 3D ceiling LED emissive toggle
#   7. Crossed-X extended Wiper_L/Wiper_R geometry, 73 deg sweep & No-Haptic visual collision shake
#   8. Full ProfileState restore, temp file cleanup & 0 leaked orphan nodes

var _passed: int = 0
var _failed: int = 0
var _ui_sfx_events: Array[String] = []
var _horn_events: Array[Dictionary] = []

func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond: _passed += 1; print("  [PASS] %s" % label)
	else: _failed += 1; print("  [FAIL] %s :: %s" % [label, detail])

func _on_ui_sfx_spy(sfx_id: String) -> void: _ui_sfx_events.append(sfx_id)
func _on_horn_spy(horn_id: String, active: bool) -> void: _horn_events.append({"id": horn_id, "active": active})

func _collect_label_texts(node: Node, out: Array[String]) -> void:
	if node == null: return
	if node is Label: out.append((node as Label).text)
	for ch: Node in node.get_children(): _collect_label_texts(ch, out)

func _send_touch(idx: int, pos: Vector2, pressed_flag: bool) -> void:
	var ev := InputEventScreenTouch.new()
	ev.index = idx; ev.position = pos; ev.pressed = pressed_flag
	root.push_input(ev)

func _send_drag(idx: int, pos: Vector2, rel: Vector2) -> void:
	var ev := InputEventScreenDrag.new()
	ev.index = idx; ev.position = pos; ev.relative = rel
	root.push_input(ev)

func _collect_mesh_bounds(node: Node, root_inv: Transform3D, pivot_loc: Vector3, st: Dictionary) -> void:
	if node == null: return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			var aabb: AABB = mi.mesh.get_aabb()
			var rel_xf: Transform3D = root_inv * mi.global_transform
			for ci: int in range(8):
				var p: Vector3 = rel_xf * aabb.get_endpoint(ci)
				st["min_x"] = minf(float(st["min_x"]), p.x)
				st["max_x"] = maxf(float(st["max_x"]), p.x)
				st["reach"] = maxf(float(st["reach"]), p.distance_to(pivot_loc))
				st["valid"] = true
	for ch: Node in node.get_children(): _collect_mesh_bounds(ch, root_inv, pivot_loc, st)

func _wiper_bounds(wiper_node: Node3D, bus_vis: Node3D) -> Dictionary:
	var st: Dictionary = {"valid": false, "min_x": INF, "max_x": -INF, "reach": 0.0}
	if wiper_node == null or bus_vis == null: return st
	var root_inv: Transform3D = bus_vis.global_transform.affine_inverse()
	_collect_mesh_bounds(wiper_node, root_inv, (root_inv * wiper_node.global_transform).origin, st)
	return st

func _initialize() -> void: call_deferred("_run_all")

func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.27 COCKPIT/HUD ERGONOMICS & POLISH ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var loc: Node = root.get_node_or_null("Localization")
	var uis: Node = root.get_node_or_null("UISfx")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.27 (build 24) parity, BootSplash subtitle & Localization (app_subtitle_v0127, guide_body_*)
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (
		(exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk")) or (
			exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"")
			and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47")
			and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"")
			and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46")
			and exp_txt.contains("BusSimulatorVietNam-0.2.20-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version=\"45\"")
			and exp_txt.contains("version/name=\"0.2.19\"") and exp_txt.contains("version/code=45")
			and exp_txt.contains("BusSimulatorVietNam-0.2.19-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.17\"") and exp_txt.contains("version=\"43\"")
			and exp_txt.contains("version/name=\"0.2.17\"") and exp_txt.contains("version/code=43")
			and exp_txt.contains("BusSimulatorVietNam-0.2.17-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.16\"") and exp_txt.contains("version=\"42\"")
			and exp_txt.contains("version/name=\"0.2.16\"") and exp_txt.contains("version/code=42")
			and exp_txt.contains("BusSimulatorVietNam-0.2.16-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.15\"") and exp_txt.contains("version=\"41\"")
			and exp_txt.contains("version/name=\"0.2.15\"") and exp_txt.contains("version/code=41")
			and exp_txt.contains("BusSimulatorVietNam-0.2.15-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.14\"") and exp_txt.contains("version=\"40\"")
			and exp_txt.contains("version/name=\"0.2.14\"") and exp_txt.contains("version/code=40")
			and exp_txt.contains("BusSimulatorVietNam-0.2.14-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.13\"") and exp_txt.contains("version=\"39\"")
			and exp_txt.contains("version/name=\"0.2.13\"") and exp_txt.contains("version/code=39")
			and exp_txt.contains("BusSimulatorVietNam-0.2.13-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.12\"") and exp_txt.contains("version=\"38\"")
			and exp_txt.contains("version/name=\"0.2.12\"") and exp_txt.contains("version/code=38")
			and exp_txt.contains("BusSimulatorVietNam-0.2.12-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.11\"") and exp_txt.contains("version=\"37\"")
			and exp_txt.contains("version/name=\"0.2.11\"") and exp_txt.contains("version/code=37")
			and exp_txt.contains("BusSimulatorVietNam-0.2.11-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.10\"") and exp_txt.contains("version=\"36\"")
			and exp_txt.contains("version/name=\"0.2.10\"") and exp_txt.contains("version/code=36")
			and exp_txt.contains("BusSimulatorVietNam-0.2.10-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.9\"") and exp_txt.contains("version=\"35\"")
			and exp_txt.contains("version/name=\"0.2.9\"") and exp_txt.contains("version/code=35")
			and exp_txt.contains("BusSimulatorVietNam-0.2.9-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.8\"") and exp_txt.contains("version=\"34\"")
			and exp_txt.contains("version/name=\"0.2.8\"") and exp_txt.contains("version/code=34")
			and exp_txt.contains("BusSimulatorVietNam-0.2.8-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.7\"") and exp_txt.contains("version=\"33\"")
			and exp_txt.contains("version/name=\"0.2.7\"") and exp_txt.contains("version/code=33")
			and exp_txt.contains("BusSimulatorVietNam-0.2.7-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.6\"") and exp_txt.contains("version=\"32\"")
			and exp_txt.contains("version/name=\"0.2.6\"") and exp_txt.contains("version/code=32")
			and exp_txt.contains("BusSimulatorVietNam-0.2.6-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.5\"") and exp_txt.contains("version=\"31\"")
			and exp_txt.contains("version/name=\"0.2.5\"") and exp_txt.contains("version/code=31")
			and exp_txt.contains("BusSimulatorVietNam-0.2.5-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.4\"") and exp_txt.contains("version=\"30\"")
			and exp_txt.contains("version/name=\"0.2.4\"") and exp_txt.contains("version/code=30")
			and exp_txt.contains("BusSimulatorVietNam-0.2.4-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.3\"") and exp_txt.contains("version=\"29\"")
			and exp_txt.contains("version/name=\"0.2.3\"") and exp_txt.contains("version/code=29")
			and exp_txt.contains("BusSimulatorVietNam-0.2.3-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.1.28\"") and exp_txt.contains("version=\"28\"")
			and exp_txt.contains("version/name=\"0.1.28\"") and exp_txt.contains("version/code=28")
			and exp_txt.contains("BusSimulatorVietNam-0.1.28-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.2\"") and exp_txt.contains("version=\"27\"")
			and exp_txt.contains("version/name=\"0.2.2\"") and exp_txt.contains("version/code=27")
			and exp_txt.contains("BusSimulatorVietNam-0.2.2-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.1\"") and exp_txt.contains("version=\"26\"")
			and exp_txt.contains("version/name=\"0.2.1\"") and exp_txt.contains("version/code=26")
			and exp_txt.contains("BusSimulatorVietNam-0.2.1-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.0\"") and exp_txt.contains("version=\"25\"")
			and exp_txt.contains("version/name=\"0.2.0\"") and exp_txt.contains("version/code=25")
			and exp_txt.contains("BusSimulatorVietNam-0.2.0-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.1.27\"") and exp_txt.contains("version=\"24\"")
			and exp_txt.contains("version/name=\"0.1.27\"") and exp_txt.contains("version/code=24")
			and exp_txt.contains("BusSimulatorVietNam-0.1.27-arm64.apk")
		)
	)
	var man_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://dlc_manifest.json"))
	var man_ver: String = str((man_v as Dictionary).get("base_version", "")) if man_v is Dictionary else ""
	var boot_sub_ok: bool = false
	var boot_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	if boot_ps != null:
		var b_inst: Control = boot_ps.instantiate() as Control
		b_inst.set_process(false); root.add_child(b_inst); await process_frame
		var sub_lbl: Label = b_inst.find_child("SubtitleLabel", true, false) as Label
		boot_sub_ok = (sub_lbl != null and (sub_lbl.text.contains("v0.2.28") or sub_lbl.text.contains("v0.2.27") or sub_lbl.text.contains("v0.2.26") or sub_lbl.text.contains("v0.2.25") or sub_lbl.text.contains("v0.2.24") or sub_lbl.text.contains("v0.2.23") or sub_lbl.text.contains("v0.2.22") or sub_lbl.text.contains("v0.2.21") or sub_lbl.text.contains("v0.2.20") or sub_lbl.text.contains("v0.2.19") or sub_lbl.text.contains("v0.2.18") or sub_lbl.text.contains("v0.2.17") or sub_lbl.text.contains("v0.2.16") or sub_lbl.text.contains("v0.2.15") or sub_lbl.text.contains("v0.2.14") or sub_lbl.text.contains("v0.2.13") or sub_lbl.text.contains("v0.2.12") or sub_lbl.text.contains("v0.2.11") or sub_lbl.text.contains("v0.2.10") or sub_lbl.text.contains("v0.2.9") or sub_lbl.text.contains("v0.2.8") or sub_lbl.text.contains("v0.2.7") or sub_lbl.text.contains("v0.2.6") or sub_lbl.text.contains("v0.2.5") or sub_lbl.text.contains("v0.2.4") or sub_lbl.text.contains("v0.2.3") or sub_lbl.text.contains("v0.1.28") or sub_lbl.text.contains("v0.2.2") or sub_lbl.text.contains("v0.2.1") or sub_lbl.text.contains("v0.2.0") or sub_lbl.text.contains("v0.1.27")))
		sub_lbl = null; root.remove_child(b_inst); b_inst.queue_free(); b_inst = null
		for _bf: int in range(4): await process_frame
	boot_ps = null
	var boot_orph_ok: bool = (int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before == 0)

	var loc_ok: bool = false; var sub_vi: String = ""; var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false)
		sub_vi = str(loc.call("t", "app_subtitle_v0127"))
		var gc_vi: String = str(loc.call("t", "guide_body_core"))
		var gcp_vi: String = str(loc.call("t", "guide_body_cockpit"))
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v0127"))
		var gc_en: String = str(loc.call("t", "guide_body_core"))
		var gcp_en: String = str(loc.call("t", "guide_body_cockpit"))
		loc.call("set_language", "vi", false)
		loc_ok = sub_vi == "Xe Khách 45 Chỗ - v0.1.27" and sub_en.contains("0.1.27") and gc_vi.contains("CC") and gc_en.contains("CC") and gcp_vi.contains("LED") and gcp_en.contains("LED")
	_check(
		"Check 1: Version >= 0.1.27 parity across project.godot, export_presets, dlc_manifest, BootSplash & Localization",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27") and exp_ok and (man_ver == "0.2.28" or man_ver == "0.2.27" or man_ver == "0.2.26" or man_ver == "0.2.25" or man_ver == "0.2.24" or man_ver == "0.2.23" or man_ver == "0.2.22" or man_ver == "0.2.21" or man_ver == "0.2.20" or man_ver == "0.2.19" or man_ver == "0.2.18" or man_ver == "0.2.17" or man_ver == "0.2.16" or man_ver == "0.2.15" or man_ver == "0.2.14" or man_ver == "0.2.13" or man_ver == "0.2.12" or man_ver == "0.2.11" or man_ver == "0.2.10" or man_ver == "0.2.9" or man_ver == "0.2.8" or man_ver == "0.2.7" or man_ver == "0.2.6" or man_ver == "0.2.5" or man_ver == "0.2.4" or man_ver == "0.2.3" or man_ver == "0.1.28" or man_ver == "0.2.2" or man_ver == "0.2.1" or man_ver == "0.2.0" or man_ver == "0.1.27") and boot_sub_ok and boot_orph_ok and loc_ok,
		"ver=%s exp=%s man=%s boot=%s(orph=%s) loc=%s sub=[%s|%s]" % [cfg_ver, str(exp_ok), man_ver, str(boot_sub_ok), str(boot_orph_ok), str(loc_ok), sub_vi, sub_en]
	)

	# Boot Main.tscn for live HUD, Cockpit, Settings, LED & Wiper checks
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		await _finish(ps, saved_profile, had_save_before, orig_save_raw, save_path, orphans_before)
		return
	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst); current_scene = main_inst
	for _mf: int in range(5): await process_frame
	await physics_frame; await physics_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node
	var bus_vis: Node3D = bus_ctrl.call("get_bus_visual") as Node3D
	var animator: Node = bus_ctrl.call("get_cockpit_animator") as Node
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var smodal: Control = main_inst.call("get_settings_modal") as Control
	var lay_ref: RefCounted = hud.get("_layout") as RefCounted
	var actions: RefCounted = hud.get("_actions") as RefCounted
	var steering: RefCounted = hud.get("_steering") as RefCounted

	# Dismiss onboarding hint pill so 1P screen-space tap tests are never blocked by cold-start tip
	if ps != null and ps.has_method("mark_onboarding_hint_done"):
		ps.call("mark_onboarding_hint_done", "engine_start", false)
		ps.call("mark_onboarding_hint_done", "release_park_shift_d", false)
	var ob_ctrl: Control = hud.call("get_onboarding_hints") as Control
	if ob_ctrl != null and bool(ob_ctrl.call("is_hint_visible")): ob_ctrl.call("dismiss_active_hint")
	ob_ctrl = null

	# CHECK 2: DrivingHUD CC <-> R0 Swap across 1280x720 & 1560x720, L/R steer, hud_scale 0.80..1.30 & 0 HUD UI SFX
	var swap_ok: bool = true; var swap_bad: Array[String] = []
	for vp_sz: Vector2 in [Vector2(1280, 720), Vector2(1560, 720)]:
		for sp: String in ["left", "right"]:
			ps.set("steer_position", sp)
			for hs_v: float in [0.80, 1.00, 1.30]:
				ps.set("hud_scale", hs_v)
				# More (...) CLOSED: rect_cruise_btn on Right Primary Row 2 Col 0 (exact r_circ == rect_camera); rect_retarder empty
				lay_ref.call("update_layout", vp_sz, true, false, false, false, false, 0, false, false, false, true, false)
				var r_cam: Rect2 = lay_ref.get("rect_camera") as Rect2
				var r_cc0: Rect2 = lay_ref.get("rect_cruise_btn") as Rect2
				var r_ret0: Rect2 = lay_ref.get("rect_retarder") as Rect2
				var r_mr0: Rect2 = lay_ref.get("rect_more_drawer") as Rect2
				var closed_ok: bool = (
					r_cc0.size.x > 30.0 and is_equal_approx(r_cc0.size.x, r_cam.size.x) and is_equal_approx(r_cc0.size.y, r_cam.size.y)
					and is_equal_approx(r_cc0.position.x, r_cam.position.x) and r_cc0.position.y > r_cam.end.y
					and is_equal_approx(r_cc0.position.y, r_mr0.position.y) and r_ret0.size.x <= 1.0
				)
				# More (...) OPEN: rect_retarder at Row 1 Col 1 (between engine_btn & cabin_lights), 0 px^2 overlap
				lay_ref.call("update_layout", vp_sz, true, false, false, false, true, 0, false, false, false, true, false)
				var r_cc1: Rect2 = lay_ref.get("rect_cruise_btn") as Rect2
				var r_ret1: Rect2 = lay_ref.get("rect_retarder") as Rect2
				var r_eng: Rect2 = lay_ref.get("rect_engine_btn") as Rect2
				var r_cab: Rect2 = lay_ref.get("rect_cabin_lights") as Rect2
				var r_pill: Rect2 = lay_ref.get("rect_cruise_pill") as Rect2
				var r_tl: Rect2 = lay_ref.get("rect_turn_l") as Rect2
				var r_tr: Rect2 = lay_ref.get("rect_turn_r") as Rect2
				var r_bar: Rect2 = lay_ref.get("rect_more_drawer_bar") as Rect2
				var open_pos_ok: bool = (
					r_ret1.size.x > 30.0 and r_ret1.position.x > r_eng.end.x - 1.0 and r_ret1.end.x < r_cab.position.x + 1.0
					and is_equal_approx(r_ret1.position.y, r_eng.position.y) and is_equal_approx(r_ret1.position.y, r_cab.position.y)
				)
				var no_ov: bool = (
					not r_ret1.intersects(r_cc1) and not r_ret1.intersects(r_pill) and not r_ret1.intersects(r_tl) and not r_ret1.intersects(r_tr)
					and not r_bar.intersects(r_cc1) and not r_bar.intersects(r_pill) and not r_bar.intersects(r_tl) and not r_bar.intersects(r_tr)
					and not r_cc1.intersects(r_pill) and not r_cc1.intersects(r_tl) and not r_cc1.intersects(r_tr)
				)
				if not (closed_ok and open_pos_ok and no_ov):
					swap_ok = false
					swap_bad.append("%dx%d_%s_%.2f(cl=%s op=%s ov=%s)" % [int(vp_sz.x), int(vp_sz.y), sp, hs_v, str(closed_ok), str(open_pos_ok), str(no_ov)])
	ps.set("steer_position", "left"); ps.set("hud_scale", 1.00)
	if eb != null: eb.emit_signal("settings_changed")
	await process_frame

	_ui_sfx_events.clear()
	if eb != null: eb.connect("ui_sfx_requested", _on_ui_sfx_spy)
	bus_ctrl.call("set_retarder_level", 0)
	var cc_pt: Vector2 = (lay_ref.get("rect_cruise_btn") as Rect2).get_center()
	_send_touch(11, cc_pt, true); _send_touch(11, cc_pt, false)
	hud.call("toggle_more_drawer"); await process_frame
	var ret_pt: Vector2 = (lay_ref.get("rect_retarder") as Rect2).get_center()
	_send_touch(11, ret_pt, true); _send_touch(11, ret_pt, false)
	await process_frame
	var ret_clicked_ok: bool = (int(phys.call("get_retarder_level")) == 1)
	bus_ctrl.call("set_retarder_level", 0)
	hud.call("toggle_more_drawer"); await process_frame
	if eb != null and eb.is_connected("ui_sfx_requested", _on_ui_sfx_spy): eb.disconnect("ui_sfx_requested", _on_ui_sfx_spy)
	_check(
		"Check 2: DrivingHUD CC <-> R0 swap across 12 configs, 0 px^2 overlap, interactive hit & 0 live HUD UI SFX",
		swap_ok and ret_clicked_ok and _ui_sfx_events.is_empty(),
		"matrix=%s(%s) ret_click=%s sfx=%d" % [str(swap_ok), str(swap_bad), str(ret_clicked_ok), _ui_sfx_events.size()]
	)

	# CHECK 3: 2D HUD Steering Wheel Center-Hub Horn & Outer-Rim Steering Separation
	ps.set("steering_mode", GameConstants.SteeringMode.WHEEL); ps.set("selected_horn_idx", 1)
	if eb != null: eb.emit_signal("settings_changed")
	await process_frame; await process_frame
	steering.call("clear_inputs"); _horn_events.clear()
	if eb != null: eb.connect("bus_horn_triggered", _on_horn_spy)

	var steer_box: Rect2 = lay_ref.get("rect_steer_box") as Rect2
	var wc: Vector2 = steer_box.get_center()
	_send_touch(12, wc, true); await process_frame
	var hub_dn_ok: bool = bool(actions.get("sent_horn_active")) and str(actions.get("sent_horn_id")) == "horn_2" and (not bool(steering.get("touch_steer_active")))
	_send_drag(12, wc + Vector2(14.0, -5.0), Vector2(14.0, -5.0)); await process_frame
	var hub_drag_ok: bool = bool(actions.get("sent_horn_active")) and (not bool(steering.get("touch_steer_active"))) and absf(float(steering.get("touch_steer"))) < 0.001
	_send_touch(12, wc + Vector2(14.0, -5.0), false); await process_frame
	var hub_up_ok: bool = not bool(actions.get("sent_horn_active"))
	var spy_h2_on: bool = false; var spy_h2_off: bool = false
	for he: Dictionary in _horn_events:
		if str(he["id"]) == "horn_2" and bool(he["active"]): spy_h2_on = true
		if str(he["id"]) == "horn_2" and (not bool(he["active"])): spy_h2_off = true

	var rim_pt: Vector2 = wc + Vector2(steer_box.size.x * 0.36, 0.0)
	_send_touch(13, rim_pt, true); await process_frame
	var rim_dn_ok: bool = bool(steering.get("touch_steer_active")) and (not bool(actions.get("sent_horn_active")))
	_send_drag(13, rim_pt + Vector2(0.0, 28.0), Vector2(0.0, 28.0)); await process_frame
	var rim_drag_ok: bool = absf(float(steering.get("touch_steer"))) > 0.005 and (not bool(actions.get("sent_horn_active")))
	_send_touch(13, rim_pt + Vector2(0.0, 28.0), false); await process_frame
	var rim_up_ok: bool = not bool(steering.get("touch_steer_active"))
	if eb != null and eb.is_connected("bus_horn_triggered", _on_horn_spy): eb.disconnect("bus_horn_triggered", _on_horn_spy)
	steering.call("clear_inputs")
	_check(
		"Check 3: 2D Wheel center-hub triggers horn_2 without steering & outer-rim steers without honking",
		hub_dn_ok and hub_drag_ok and hub_up_ok and spy_h2_on and spy_h2_off and rim_dn_ok and rim_drag_ok and rim_up_ok,
		"hub=%s/%s/%s spy=%s/%s rim=%s/%s/%s" % [str(hub_dn_ok), str(hub_drag_ok), str(hub_up_ok), str(spy_h2_on), str(spy_h2_off), str(rim_dn_ok), str(rim_drag_ok), str(rim_up_ok)]
	)

	# CHECK 4: 3D Cockpit SteeringWheel Center-Hub Horn in 1P (works even in BUTTONS mode, 0 camera drift)
	cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
	cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
	ps.set("steering_mode", GameConstants.SteeringMode.BUTTONS); ps.set("selected_horn_idx", 2)
	if eb != null: eb.emit_signal("settings_changed")
	await physics_frame; await process_frame; await process_frame
	var ob2: Control = hud.call("get_onboarding_hints") as Control
	if ob2 != null and bool(ob2.call("is_hint_visible")): ob2.call("dismiss_active_hint")
	ob2 = null

	var sw_node: Node3D = bus_vis.find_child("SteeringWheel", true, false) as Node3D
	var cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D
	var hit_3d_ok: bool = false; var miss_3d_ok: bool = false
	var touch_3d_on: bool = false; var no_drift_ok: bool = false; var touch_3d_off: bool = false
	var hub_scr: Vector2 = Vector2.ZERO
	if sw_node != null and cam != null and bus_ctrl.has_method("try_hit_cockpit_horn"):
		hub_scr = cam.unproject_position(sw_node.global_position)
		hit_3d_ok = (not cam.is_position_behind(sw_node.global_position)) and bool(bus_ctrl.call("try_hit_cockpit_horn", hub_scr, cam))
		miss_3d_ok = not bool(bus_ctrl.call("try_hit_cockpit_horn", Vector2(640.0, 130.0), cam))
		var yaw0: float = float(cam_rig.get("_look_yaw_deg"))
		var pit0: float = float(cam_rig.get("_look_pitch_deg"))
		_send_touch(14, hub_scr, true); await process_frame
		touch_3d_on = bool(actions.get("sent_horn_active")) and str(actions.get("sent_horn_id")) == "horn_3"
		_send_drag(14, hub_scr + Vector2(24.0, -14.0), Vector2(24.0, -14.0)); await process_frame
		no_drift_ok = bool(actions.get("sent_horn_active")) and absf(float(cam_rig.get("_look_yaw_deg")) - yaw0) < 0.01 and absf(float(cam_rig.get("_look_pitch_deg")) - pit0) < 0.01
		_send_touch(14, hub_scr + Vector2(24.0, -14.0), false); await process_frame
		touch_3d_off = not bool(actions.get("sent_horn_active"))
	sw_node = null; cam = null
	ps.set("steering_mode", GameConstants.SteeringMode.WHEEL); ps.set("selected_horn_idx", 0)
	if eb != null: eb.emit_signal("settings_changed")
	await process_frame
	_check(
		"Check 4: 3D SteeringWheel center-hub horn works in 1P BUTTONS mode with continuous hold/release & 0 camera drift",
		hit_3d_ok and miss_3d_ok and touch_3d_on and no_drift_ok and touch_3d_off,
		"hit=%s miss=%s on=%s nodrift=%s off=%s scr=%s" % [str(hit_3d_ok), str(miss_3d_ok), str(touch_3d_on), str(no_drift_ok), str(touch_3d_off), str(hub_scr)]
	)

	# CHECK 5: Default Horn moved SoundTab -> DrivingTab + UISfx.preview_horn() (5 UI + 3 horn streams)
	var uis_cnt: int = int(uis.call("get_loaded_ui_stream_count")) if uis != null else -1
	var uis_hcnt: int = int(uis.call("get_loaded_horn_preview_count")) if (uis != null and uis.has_method("get_loaded_horn_preview_count")) else -1
	smodal.call("open_modal"); await process_frame; await process_frame
	var snd_tab: Control = smodal.find_child("SoundTab", true, false) as Control
	var drv_tab: Control = smodal.find_child("DrivingTab", true, false) as Control
	var snd_no_horn_btn: bool = snd_tab != null and snd_tab.find_child("HornStyleBtn_0", true, false) == null and snd_tab.find_child("HornStyleBtn_1", true, false) == null and snd_tab.find_child("HornStyleBtn_2", true, false) == null
	var snd_labels: Array[String] = []; _collect_label_texts(snd_tab, snd_labels)
	var snd_no_horn_lbl: bool = true
	for sl: String in snd_labels:
		if sl.contains("Kiểu còi mặc định") or sl.contains("Default Horn"): snd_no_horn_lbl = false
	smodal.call("select_tab", 0); await process_frame
	var hb0: Button = drv_tab.find_child("HornStyleBtn_0", true, false) as Button if drv_tab != null else null
	var hb1: Button = drv_tab.find_child("HornStyleBtn_1", true, false) as Button if drv_tab != null else null
	var hb2: Button = drv_tab.find_child("HornStyleBtn_2", true, false) as Button if drv_tab != null else null
	var drv_has_3: bool = (hb0 != null and hb1 != null and hb2 != null)
	var preview_active: bool = false; var preview_idx: int = -1; var hud_synced: bool = false; var ps_idx: int = -1
	if hb1 != null:
		hb1.pressed.emit(); await process_frame
		ps_idx = int(ps.get("selected_horn_idx"))
		preview_active = uis != null and uis.has_method("is_horn_preview_active") and bool(uis.call("is_horn_preview_active"))
		preview_idx = int(uis.call("get_last_preview_horn_idx")) if (uis != null and uis.has_method("get_last_preview_horn_idx")) else -1
		hud_synced = (int(actions.get("selected_horn_idx")) == 1)
	smodal.call("close_modal"); await process_frame
	var stopped_on_close: bool = uis != null and uis.has_method("is_horn_preview_active") and (not bool(uis.call("is_horn_preview_active")))
	snd_tab = null; drv_tab = null; hb0 = null; hb1 = null; hb2 = null
	_check(
		"Check 5: Horn selector moved SoundTab -> DrivingTab, UISfx 5 UI + 3 horn preview streams, live preview & stop on close",
		uis_cnt == 5 and uis_hcnt == 3 and snd_no_horn_btn and snd_no_horn_lbl and drv_has_3 and ps_idx == 1 and preview_active and preview_idx == 1 and hud_synced and stopped_on_close,
		"uis=%d/%d sndClean=%s/%s drv3=%s ps=%d prev=%s(%d) hud=%s stop=%s" % [uis_cnt, uis_hcnt, str(snd_no_horn_btn), str(snd_no_horn_lbl), str(drv_has_3), ps_idx, str(preview_active), preview_idx, str(hud_synced), str(stopped_on_close)]
	)

	# CHECK 6: LED Cabin Lights (LED/L1/L2), dedicated "cabin_led" icon (slot 17) & real 3D ceiling LED emissive toggle
	var led_reg: Rect2 = GameTheme.get_icon_region("cabin_led")
	var led_at: AtlasTexture = GameTheme.make_icon_atlas_texture("cabin_led")
	var led_icon_ok: bool = (led_reg == Rect2(128.0, 256.0, 128.0, 128.0) and GameTheme.get_icon_region("quick_look") == led_reg and led_at != null and led_at.atlas != null)
	if led_at != null: led_at.atlas = null
	led_at = null
	var drv_l: OmniLight3D = phys.get_node_or_null("CabinLight_Driver") as OmniLight3D
	var pax_l: OmniLight3D = phys.get_node_or_null("CabinLight_Passenger") as OmniLight3D
	var cal: RefCounted = bus_ctrl.get("_calibrator") as RefCounted
	var led_mat: StandardMaterial3D = cal.get("_cabin_led_emissive_mat") as StandardMaterial3D if cal != null else null
	bus_ctrl.call("set_cabin_light_mode", 0)
	var m0_ok: bool = drv_l != null and pax_l != null and led_mat != null and drv_l.light_energy <= 0.01 and pax_l.light_energy <= 0.01 and (not led_mat.emission_enabled)
	bus_ctrl.call("set_cabin_light_mode", 1)
	var m1_ok: bool = drv_l != null and pax_l != null and led_mat != null and drv_l.light_energy >= 1.4 and (not drv_l.shadow_enabled) and pax_l.light_energy <= 0.01 and (not led_mat.emission_enabled)
	bus_ctrl.call("set_cabin_light_mode", 2)
	var m2_ok: bool = drv_l != null and pax_l != null and led_mat != null and drv_l.light_energy >= 1.4 and pax_l.light_energy >= 2.0 and (not pax_l.shadow_enabled) and led_mat.emission_enabled and led_mat.emission_energy_multiplier >= 2.0
	bus_ctrl.call("set_cabin_light_mode", 0)
	var attr_mis: int = int(bus_ctrl.call("count_material_attribute_mismatches"))
	drv_l = null; pax_l = null; cal = null; led_mat = null
	_check(
		"Check 6: Dedicated 'cabin_led' atlas icon (slot 17) & 3-step LED lights + 3D ceiling emissive (0 mismatches)",
		led_icon_ok and m0_ok and m1_ok and m2_ok and attr_mis == 0,
		"icon=%s(%s) m0=%s m1=%s m2=%s mis=%d" % [str(led_icon_ok), str(led_reg), str(m0_ok), str(m1_ok), str(m2_ok), attr_mis]
	)

	# CHECK 7: Extended Crossed-X Wipers (Wiper_L/Wiper_R Geometry & 73 deg Sweep) + No-Haptic Collision Shake
	bus_ctrl.call("set_wiper_level", 0); animator.call("update_animation", 0.02)
	var wl_n: Node3D = bus_vis.find_child("Wiper_L", true, false) as Node3D
	var wr_n: Node3D = bus_vis.find_child("Wiper_R", true, false) as Node3D
	var wl_b: Dictionary = _wiper_bounds(wl_n, bus_vis)
	var wr_b: Dictionary = _wiper_bounds(wr_n, bus_vis)
	var geom_ok: bool = bool(wl_b["valid"]) and bool(wr_b["valid"]) and float(wl_b["max_x"]) > 0.20 and float(wr_b["min_x"]) < -0.20 and float(wl_b["reach"]) >= 1.20 and float(wr_b["reach"]) >= 1.20
	bus_ctrl.call("set_wiper_level", 3)
	var peak_wiper_deg: float = 0.0
	for _wi: int in range(45):
		animator.call("update_animation", 0.02)
		peak_wiper_deg = maxf(peak_wiper_deg, float(animator.get("_wiper_angle_deg")))
	bus_ctrl.call("set_wiper_level", 0)
	for _w0: int in range(35): animator.call("update_animation", 0.02)
	var rest_wiper_deg: float = float(animator.get("_wiper_angle_deg"))
	var sweep_ok: bool = (peak_wiper_deg >= 70.0 and peak_wiper_deg <= 74.0 and absf(rest_wiper_deg) <= 0.05)

	var cam_src: String = FileAccess.get_file_as_string("res://gameplay/CameraRig.gd")
	var no_haptic_ok: bool = (not cam_src.is_empty()) and (not cam_src.contains("vibrate_handheld"))
	cam_rig.call("trigger_collision_shake", 0.8)
	var cp1p: RefCounted = cam_rig.get("_cockpit_1p") as RefCounted
	var shake_ok: bool = (cp1p != null and bool(cp1p.call("is_shake_active")))
	if cp1p != null: cp1p.call("reset_shake")
	wl_n = null; wr_n = null; cp1p = null
	_check(
		"Check 7: Crossed-X Wiper_L/R geometry (>=1.20m), 73 deg sweep & No-Haptic visual collision shake",
		geom_ok and sweep_ok and no_haptic_ok and shake_ok,
		"geom=(Lmax=%.2f/%.2fm Rmin=%.2f/%.2fm) sweep=%.1f->%.2f noHapt=%s shake=%s" % [float(wl_b["max_x"]), float(wl_b["reach"]), float(wr_b["min_x"]), float(wr_b["reach"]), peak_wiper_deg, rest_wiper_deg, str(no_haptic_ok), str(shake_ok)]
	)

	# CHECK 8: Clean Main.tscn teardown, ProfileState restore & 0 leaked orphan nodes
	bus_ctrl = null; phys = null; cam_rig = null; bus_vis = null; animator = null
	hud = null; smodal = null; lay_ref = null; actions = null; steering = null
	if current_scene == main_inst: current_scene = null
	root.remove_child(main_inst); main_inst.queue_free(); main_inst = null; main_ps = null
	for _d: int in range(6): await process_frame
	await create_timer(0.10).timeout
	await _finish(ps, saved_profile, had_save_before, orig_save_raw, save_path, orphans_before)

func _finish(ps: Node, saved_profile: Dictionary, had_save_before: bool, orig_save_raw: String, save_path: String, orphans_before: int) -> void:
	if ps != null:
		if not saved_profile.is_empty(): ps.call("apply_from_dictionary", saved_profile)
		else: ps.call("reset_to_defaults")
	if had_save_before:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save_raw); wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	GameTheme.clear_static_font_cache()
	await process_frame; await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Check 8: Clean ProfileState restore & 0 leaked orphan nodes on full teardown", orphans_after - orphans_before == 0, "before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphans_after - orphans_before])
	print("=== BSVN v0.1.27 COCKPIT/HUD ERGONOMICS SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
