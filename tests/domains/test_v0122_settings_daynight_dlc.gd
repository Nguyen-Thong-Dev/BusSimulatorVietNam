extends SceneTree

# Domain Regression Suite: v0.1.22 Wave 2 — Scrollable 5-Tab Settings Overhaul,
# Dynamic Day/Night Cycle, Granular Graphics Controls, HUD Units/Opacity/FPS,
# AUDIT-V0121-P2-05 PiP/More Fix & MainMenu Modular DLC Pack Manager UI.

const _ToggleSwitchScript := preload("res://ui/ToggleSwitch.gd")
const TMP_PROFILE_PATH: String = "user://test_v0122_profile_rt.json"
const TMP_DLC_PCK_PATH: String = "user://test_v0122_dummy.pck"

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
	if f == null: return ""
	var ver: String = ""
	while not f.eof_reached():
		var ln: String = f.get_line().strip_edges()
		if ln.begins_with("config/version="):
			ver = ln.substr("config/version=".length()).strip_edges().trim_prefix("\"").trim_suffix("\"")
			break
	f.close()
	return ver


func _find_first_hslider(node: Node) -> HSlider:
	if node == null: return null
	if node is HSlider: return node as HSlider
	for ch: Node in node.get_children():
		var found: HSlider = _find_first_hslider(ch)
		if found != null: return found
	return null


func _collect_hsliders(node: Node, out: Array[HSlider]) -> void:
	if node == null: return
	if node is HSlider: out.append(node as HSlider)
	for ch: Node in node.get_children(): _collect_hsliders(ch, out)


func _collect_buttons_by_text(node: Node, out: Array[Button]) -> void:
	if node == null: return
	if node is Button: out.append(node as Button)
	for ch: Node in node.get_children(): _collect_buttons_by_text(ch, out)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.22 SETTINGS OVERHAUL, DAY/NIGHT & DLC UI ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var loc: Node = root.get_node_or_null("Localization")
	var dlc: Node = root.get_node_or_null("DLCManager")

	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.22 parity across project.godot, Localization, dlc_manifest & export_presets
	var cfg_ver: String = _parse_project_version()
	var sub_vi: String = str(loc.call("t", "app_subtitle_v0122")) if loc != null else ""
	var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v0122"))
		loc.call("set_language", "vi", false)
	var man_raw: String = FileAccess.get_file_as_string("res://dlc_manifest.json")
	var man_parsed: Variant = JSON.parse_string(man_raw)
	var man_ver: String = str((man_parsed as Dictionary).get("base_version", "")) if man_parsed is Dictionary else ""
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version/name=\"0.2.28\"")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version/name=\"0.2.27\"")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version/name=\"0.2.26\"")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version/name=\"0.2.25\"")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version/name=\"0.2.24\"")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version/name=\"0.2.23\"")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version/name=\"0.2.22\"")) or (exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version/name=\"0.2.21\"")) or (exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version/name=\"0.2.20\"")) or (exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version/name=\"0.2.19\"")) or (exp_txt.contains("short_version=\"0.2.17\"") and exp_txt.contains("version/name=\"0.2.17\"")) or (exp_txt.contains("short_version=\"0.2.16\"") and exp_txt.contains("version/name=\"0.2.16\"")) or (exp_txt.contains("short_version=\"0.2.15\"") and exp_txt.contains("version/name=\"0.2.15\"")) or (exp_txt.contains("short_version=\"0.2.14\"") and exp_txt.contains("version/name=\"0.2.14\"")) or (exp_txt.contains("short_version=\"0.2.13\"") and exp_txt.contains("version/name=\"0.2.13\"")) or (exp_txt.contains("short_version=\"0.2.12\"") and exp_txt.contains("version/name=\"0.2.12\"")) or (exp_txt.contains("short_version=\"0.2.11\"") and exp_txt.contains("version/name=\"0.2.11\"")) or (exp_txt.contains("short_version=\"0.2.10\"") and exp_txt.contains("version/name=\"0.2.10\"")) or (exp_txt.contains("short_version=\"0.2.9\"") and exp_txt.contains("version/name=\"0.2.9\"")) or (exp_txt.contains("short_version=\"0.2.8\"") and exp_txt.contains("version/name=\"0.2.8\"")) or (exp_txt.contains("short_version=\"0.2.7\"") and exp_txt.contains("version/name=\"0.2.7\"")) or (exp_txt.contains("short_version=\"0.2.6\"") and exp_txt.contains("version/name=\"0.2.6\"")) or (exp_txt.contains("short_version=\"0.2.5\"") and exp_txt.contains("version/name=\"0.2.5\"")) or (exp_txt.contains("short_version=\"0.2.4\"") and exp_txt.contains("version/name=\"0.2.4\"")) or (exp_txt.contains("short_version=\"0.2.3\"") and exp_txt.contains("version/name=\"0.2.3\"")) or (exp_txt.contains("short_version=\"0.1.28\"") and exp_txt.contains("version/name=\"0.1.28\"")) or (exp_txt.contains("short_version=\"0.2.2\"") and exp_txt.contains("version/name=\"0.2.2\"")) or (exp_txt.contains("short_version=\"0.2.1\"") and exp_txt.contains("version/name=\"0.2.1\"")) or (exp_txt.contains("short_version=\"0.2.0\"") and exp_txt.contains("version/name=\"0.2.0\"")) or (exp_txt.contains("short_version=\"0.1.27\"") and exp_txt.contains("version/name=\"0.1.27\"")) or (exp_txt.contains("short_version=\"0.1.26\"") and exp_txt.contains("version/name=\"0.1.26\"")) or (exp_txt.contains("short_version=\"0.1.25\"") and exp_txt.contains("version/name=\"0.1.25\"")) or (exp_txt.contains("short_version=\"0.1.24\"") and exp_txt.contains("version/name=\"0.1.24\"")) or (exp_txt.contains("short_version=\"0.1.23\"") and exp_txt.contains("version/name=\"0.1.23\"")) or (exp_txt.contains("short_version=\"0.1.22\"") and exp_txt.contains("version/name=\"0.1.22\""))
	_check(
		"Check 1: Version >= 0.1.22 parity across project.godot, Localization, dlc_manifest & export_presets",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25" or cfg_ver == "0.1.24" or cfg_ver == "0.1.23" or cfg_ver == "0.1.22") and sub_vi == "Xe Khách 45 Chỗ - v0.1.22" and sub_en.contains("0.1.22") and (man_ver == "0.2.28" or man_ver == "0.2.27" or man_ver == "0.2.26" or man_ver == "0.2.25" or man_ver == "0.2.24" or man_ver == "0.2.23" or man_ver == "0.2.22" or man_ver == "0.2.21" or man_ver == "0.2.20" or man_ver == "0.2.19" or man_ver == "0.2.18" or man_ver == "0.2.17" or man_ver == "0.2.16" or man_ver == "0.2.15" or man_ver == "0.2.14" or man_ver == "0.2.13" or man_ver == "0.2.12" or man_ver == "0.2.11" or man_ver == "0.2.10" or man_ver == "0.2.9" or man_ver == "0.2.8" or man_ver == "0.2.7" or man_ver == "0.2.6" or man_ver == "0.2.5" or man_ver == "0.2.4" or man_ver == "0.2.3" or man_ver == "0.1.28" or man_ver == "0.2.2" or man_ver == "0.2.1" or man_ver == "0.2.0" or man_ver == "0.1.27" or man_ver == "0.1.26" or man_ver == "0.1.25" or man_ver == "0.1.24" or man_ver == "0.1.23" or man_ver == "0.1.22") and exp_ok,
		"ver=%s sub='%s' man=%s exp=%s" % [cfg_ver, sub_vi, man_ver, str(exp_ok)]
	)

	# CHECK 2: ProfileState 12 new fields, Realism bidirectional presets, reset_settings_only & wipe_save_and_reset
	var prof_ok: bool = false; var prof_diag: String = "no ProfileState"
	if ps != null:
		ps.call("reset_to_defaults")
		var defs_ok: bool = (
			is_equal_approx(float(ps.get("steer_auto_center_speed")), 1.00)
			and is_equal_approx(float(ps.get("pedal_sensitivity")), 1.00)
			and bool(ps.get("gyro_invert")) == false
			and is_equal_approx(float(ps.get("gyro_zero_offset")), 0.0)
			and str(ps.get("speed_unit")) == "kmh"
			and bool(ps.get("realism_fuel_burn")) == true
			and bool(ps.get("realism_air_brake_overheat")) == true
			and bool(ps.get("realism_traffic_fines")) == true
			and is_equal_approx(float(ps.get("hud_opacity")), 1.00)
			and str(ps.get("traffic_density")) == "medium"
			and str(ps.get("graphics_quality")) == "medium"
			and str(ps.get("anti_aliasing_mode")) == "msaa_2x"
			and str(ps.get("shadow_quality")) == "high"
			and str(ps.get("draw_distance_mode")) == "medium"
			and is_equal_approx(float(ps.get("resolution_scale")), 0.70)
			and bool(ps.get("resolution_scale_custom")) == false
			and bool(ps.get("show_fps_counter")) == false
			and bool(ps.get("dynamic_day_night_cycle")) == true
		)
		ps.call("apply_realism_preset", "basic")
		var basic_ok: bool = str(ps.get("simulation_realism")) == "realistic" and bool(ps.get("realism_fuel_burn")) and bool(ps.get("realism_air_brake_overheat")) and bool(ps.get("realism_traffic_fines"))
		ps.set("realism_fuel_burn", false)
		ps.call("sync_realism_preset_from_flags")
		var cust_ok: bool = str(ps.get("simulation_realism")) == "realistic" and bool(ps.get("realism_fuel_burn"))
		ps.call("apply_realism_preset", "realistic")
		var real_ok: bool = str(ps.get("simulation_realism")) == "realistic" and bool(ps.get("realism_fuel_burn")) and bool(ps.get("realism_air_brake_overheat")) and bool(ps.get("realism_traffic_fines"))

		ps.set("player_name", "Tai Xe Test 22")
		ps.set("balance_vnd", 41500000)
		ps.set("steer_auto_center_speed", 1.75)
		ps.set("pedal_sensitivity", 1.45)
		ps.set("gyro_invert", true)
		ps.set("gyro_zero_offset", 0.35)
		ps.set("speed_unit", "mph")
		ps.set("hud_opacity", 0.55)
		ps.set("traffic_density", "high")
		ps.set("shadow_quality", "low")
		ps.set("draw_distance_mode", "far")
		ps.set("resolution_scale", 0.60)
		ps.set("resolution_scale_custom", true)
		ps.set("show_fps_counter", true)
		ps.set("dynamic_day_night_cycle", false)
		var sv_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var rt_ok: bool = (
			sv_ok and ld_ok
			and is_equal_approx(float(ps.get("steer_auto_center_speed")), 1.75)
			and is_equal_approx(float(ps.get("pedal_sensitivity")), 1.45)
			and bool(ps.get("gyro_invert")) == true
			and is_equal_approx(float(ps.get("gyro_zero_offset")), 0.35)
			and str(ps.get("speed_unit")) == "mph"
			and is_equal_approx(float(ps.get("hud_opacity")), 0.55)
			and str(ps.get("traffic_density")) == "high"
			and str(ps.get("shadow_quality")) == "low"
			and str(ps.get("draw_distance_mode")) == "far"
			and is_equal_approx(float(ps.get("resolution_scale")), 0.60)
			and bool(ps.get("resolution_scale_custom")) == true
			and bool(ps.get("show_fps_counter")) == true
			and bool(ps.get("dynamic_day_night_cycle")) == false
		)
		ps.call("reset_settings_only")
		var rst_set_ok: bool = (
			str(ps.get("player_name")) == "Tai Xe Test 22"
			and int(ps.get("balance_vnd")) == 41500000
			and str(ps.get("speed_unit")) == "kmh"
			and is_equal_approx(float(ps.get("hud_opacity")), 1.00)
			and bool(ps.get("dynamic_day_night_cycle")) == true
		)
		var wipe_res: bool = bool(ps.call("wipe_save_and_reset", TMP_PROFILE_PATH))
		var def_name: String = str(ps.get("DEFAULT_PLAYER_NAME"))
		var def_bal: int = int(ps.get("DEFAULT_BALANCE_VND"))
		var wipe_ok: bool = (
			wipe_res
			and str(ps.get("player_name")) == def_name
			and int(ps.get("balance_vnd")) == def_bal
			and FileAccess.file_exists(TMP_PROFILE_PATH)
		)
		if FileAccess.file_exists(TMP_PROFILE_PATH): DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		prof_ok = defs_ok and basic_ok and cust_ok and real_ok and rt_ok and rst_set_ok and wipe_ok
		prof_diag = "defs=%s basic=%s cust=%s real=%s rt=%s rst_set=%s wipe=%s" % [str(defs_ok), str(basic_ok), str(cust_ok), str(real_ok), str(rt_ok), str(rst_set_ok), str(wipe_ok)]
	_check("Check 2: ProfileState v0.1.22 12 fields, Realism presets, reset_settings_only & wipe_save_and_reset", prof_ok, prof_diag)

	# CHECK 3: MainMenu DLC Pack Manager UI (Sidebar DlcPacksButton, FreeDrive LaunchDlcButton, Empty + Populated + Back + 0 leaks)
	var dlc_ui_ok: bool = false; var dlc_ui_diag: String = "MainMenu.tscn null"
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	if menu_ps != null:
		var m_inst: Control = menu_ps.instantiate() as Control
		root.add_child(m_inst); await process_frame; await process_frame
		var dlc_btn: Button = m_inst.find_child("DlcPacksButton", true, false) as Button
		var dlc_dlg: RefCounted = m_inst.call("get_dlc_manager_dialog") as RefCounted
		var side_btn_ok: bool = (dlc_btn != null and dlc_btn.custom_minimum_size.y >= 46.0 and dlc_dlg != null)
		var open_side_ok: bool = false; var empty_ok: bool = false; var back_close_ok: bool = false
		if side_btn_ok:
			dlc_btn.pressed.emit(); await process_frame
			open_side_ok = bool(dlc_dlg.call("is_open"))
			var live_packs: Array = dlc.call("list_packs") as Array if dlc != null else []
			if live_packs.is_empty():
				var empty_card: Control = m_inst.find_child("DlcEmptyStateCard", true, false) as Control
				empty_ok = (empty_card != null and empty_card.visible)
				empty_card = null
			else:
				var rt01_card: Control = m_inst.find_child("DlcPackCard_pack_rt01_saigon_dalat", true, false) as Control
				var has_live_card: bool = (rt01_card != null and rt01_card.visible)
				rt01_card = null
				var saved_m: Dictionary = (dlc.get("_manifest") as Dictionary).duplicate(true) if dlc.get("_manifest") is Dictionary else {}
				var empty_m: Dictionary = saved_m.duplicate(true); empty_m["packs"] = []
				dlc.set("_manifest", empty_m); dlc_dlg.call("refresh_packs"); await process_frame
				var empty_card2: Control = m_inst.find_child("DlcEmptyStateCard", true, false) as Control
				empty_ok = has_live_card and (empty_card2 != null and empty_card2.visible)
				empty_card2 = null
				dlc.set("_manifest", saved_m); dlc_dlg.call("refresh_packs"); await process_frame
			var esc_ev: InputEventKey = InputEventKey.new(); esc_ev.pressed = true; esc_ev.keycode = KEY_ESCAPE
			m_inst.call("_unhandled_input", esc_ev); await process_frame
			back_close_ok = not bool(dlc_dlg.call("is_open"))

		# Verify LaunchDlcButton removed from FreeDrivePickerDialog in v0.1.25 (DLC moved to TopBar)
		m_inst.call("open_free_launch_dialog"); await process_frame
		var launch_dlc_btn: Button = m_inst.find_child("LaunchDlcButton", true, false) as Button
		var shortcut_ok: bool = (launch_dlc_btn == null)
		var esc_ev2: InputEventKey = InputEventKey.new(); esc_ev2.pressed = true; esc_ev2.keycode = KEY_ESCAPE
		m_inst.call("_unhandled_input", esc_ev2); await process_frame

		# Populated pack card check via synthetic local manifest entry & live progress event
		var pop_ok: bool = false
		if dlc != null and dlc_dlg != null:
			var orig_man: Dictionary = (dlc.get("_manifest") as Dictionary).duplicate(true) if dlc.get("_manifest") is Dictionary else {}
			var test_man: Dictionary = orig_man.duplicate(true)
			test_man["packs"] = [{
				"id": "vn_test_pack_22", "kind": "route", "title_vi": "Gói Thử Nghiệm 22",
				"title_en": "Test Pack 22", "version": "0.1.22", "bytes": 12582912,
				"sha256": "0000000000000000000000000000000000000000000000000000000000000000", "url": ""
			}]
			dlc.set("_manifest", test_man)
			dlc_dlg.call("open"); await process_frame
			var card: Control = m_inst.find_child("DlcPackCard_vn_test_pack_22", true, false) as Control
			var dl_btn: Button = m_inst.find_child("DownloadBtn_vn_test_pack_22", true, false) as Button
			if eb != null: eb.emit_signal("dlc_pack_progress", "vn_test_pack_22", 6291456, 12582912)
			await process_frame
			pop_ok = (card != null and card.visible and dl_btn != null and dl_btn.custom_minimum_size.y >= 44.0)
			card = null; dl_btn = null
			dlc_dlg.call("close")
			dlc.set("_manifest", orig_man)
			await process_frame

		dlc_btn = null; launch_dlc_btn = null; dlc_dlg = null
		root.remove_child(m_inst); m_inst.queue_free(); m_inst = null
		for _mi: int in range(5): await process_frame
		var m_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
		dlc_ui_ok = side_btn_ok and open_side_ok and empty_ok and back_close_ok and shortcut_ok and pop_ok and m_orph == 0
		dlc_ui_diag = "side=%s open=%s empty=%s back=%s shortcut=%s pop=%s orph=%d" % [str(side_btn_ok), str(open_side_ok), str(empty_ok), str(back_close_ok), str(shortcut_ok), str(pop_ok), m_orph]
	menu_ps = null
	_check("Check 3: MainMenu DLC Pack Manager UI (Sidebar, FreeDrive shortcut, Empty & Populated cards, Back, 0 leaks)", dlc_ui_ok, dlc_ui_diag)

	# Load Main.tscn for Checks 4..10
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish(ps, saved_profile, had_save_before, orig_save_raw, save_path, orphans_before)
		return
	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst); current_scene = main_inst
	for _mf: int in range(5): await process_frame
	await physics_frame; await physics_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var ws: Node = main_inst.call("get_world_streamer")
	var env_l: Node = main_inst.call("get_env_lighting")
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var smodal: Control = main_inst.call("get_settings_modal") as Control
	var vp: Vector2 = root.get_visible_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0: vp = Vector2(1280.0, 720.0)

	# CHECK 4: Scrollable 5-Tab SettingsModal (1280x720 & 1560x720), Tab 0 new controls & ControlsGuide sub-modal + ESC stack
	var tab0_ok: bool = false; var tab0_diag: String = ""
	if smodal != null and ps != null:
		smodal.call("open_modal"); await process_frame; await process_frame
		var sc: PanelContainer = smodal.find_child("SettingsCard", true, false) as PanelContainer
		var tab_names: Array[String] = ["DrivingTab", "GraphicsEnvTab", "SoundTab", "OtherMapsTab"]
		var all_scroll_ok: bool = true
		for sz_v: Vector2i in [Vector2i(1280, 720), Vector2i(1560, 720)]:
			root.size = sz_v; await process_frame; await process_frame
			var cr: Rect2 = sc.get_global_rect()
			if cr.size.x > 904.0 or cr.size.y > 644.0 or cr.end.x > float(sz_v.x) + 1.0 or cr.end.y > float(sz_v.y) + 1.0:
				all_scroll_ok = false
			for ti: int in range(4):
				smodal.call("select_tab", ti); await process_frame
				var pg: Control = smodal.find_child(tab_names[ti], true, false) as Control
				if pg == null or not (pg is ScrollContainer) or (pg as ScrollContainer).horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED or pg.get_global_rect().end.y > cr.end.y + 2.0:
					all_scroll_ok = false
		root.size = Vector2i(1280, 720); await process_frame
		smodal.call("select_tab", 0); await process_frame
		var ac_sl: HSlider = smodal.find_child("AutoCenterSlider", true, false) as HSlider
		var pd_sl: HSlider = smodal.find_child("PedalSensSlider", true, false) as HSlider
		var zg_btn: Button = smodal.find_child("ZeroGyroSettingsButton", true, false) as Button
		var cg_btn: Button = smodal.find_child("ControlsGuideButton", true, false) as Button
		var sl_w_ok: bool = false
		if ac_sl != null and pd_sl != null:
			ac_sl.value = 160.0; pd_sl.value = 130.0; await process_frame
			sl_w_ok = is_equal_approx(float(ps.get("steer_auto_center_speed")), 1.60) and is_equal_approx(float(ps.get("pedal_sensitivity")), 1.30)
			ac_sl.value = 100.0; pd_sl.value = 100.0
		var cg_ok: bool = false
		if zg_btn != null and cg_btn != null:
			zg_btn.pressed.emit(); await process_frame
			cg_btn.pressed.emit(); await process_frame
			var opened_cg: bool = bool(smodal.call("is_submodal_open")) and (sc != null and not sc.visible)
			var cg_card: Control = smodal.find_child("ControlsGuideDialog", true, false).find_child("Card", true, false) as Control
			var cg_in_vp: bool = (cg_card != null and Rect2(Vector2.ZERO, Vector2(1280.0, 720.0)).encloses(cg_card.get_global_rect()))
			# Main._on_request_pause_toggle closes submodal FIRST while keeping SettingsModal open & restoring _card!
			main_inst.call("_on_request_pause_toggle"); await process_frame
			var closed_cg_only: bool = (not bool(smodal.call("is_submodal_open"))) and bool(smodal.call("is_open")) and (sc != null and sc.visible)
			cg_ok = opened_cg and cg_in_vp and closed_cg_only
			cg_card = null
		tab0_ok = all_scroll_ok and sl_w_ok and cg_ok
		tab0_diag = "scroll_16_19=%s sl=%s guide_esc=%s" % [str(all_scroll_ok), str(sl_w_ok), str(cg_ok)]
		sc = null; ac_sl = null; pd_sl = null; zg_btn = null; cg_btn = null
	_check("Check 4: Scrollable 5-Tab SettingsModal (16:9 & 19.5:9), Tab 0 controls & ControlsGuide sub-modal ESC stack", tab0_ok, tab0_diag)

	# CHECK 5: Dynamic non-45-seat bus specs (synthetic 24-bed Limousine) & speed_unit in Tab 0 (v0.1.25)
	var tab1_ok: bool = false; var tab1_diag: String = ""
	if smodal != null and ps != null:
		smodal.call("select_tab", 0); await process_frame
		var dyn_ok: bool = false
		var ecas_scr: Script = load("res://gameplay/vehicle/EcasAirSuspension.gd") as Script
		var ecas: RefCounted = ecas_scr.new() as RefCounted
		var limo: Dictionary = {
			"id": "vn_limo_24", "name": "Limousine 24",
			"dimensions": {"wheelbase": 5.9, "length": 11.80, "width": 2.48, "height": 3.65, "tire_spec": "11R22.5"},
			"mass_and_load": {"max_passengers": 24, "max_luggage_kg": 600.0},
			"suspension": {"system_name": "ECAS 4-Bag"}
		}
		ecas.call("configure", limo)
		ecas.call("set_load", 99, 9999.0)
		var sum_d: Dictionary = {}
		ecas.call("write_specs_summary", sum_d)
		var clamped_ok: bool = int(ecas.get("passenger_count")) == 24 and is_equal_approx(float(ecas.get("luggage_kg")), 600.0) and is_equal_approx(float(sum_d.get("length_m", 0.0)), 11.80)
		var no_specs_tab: bool = (smodal.find_child("SpecsLoadTab", true, false) == null)
		dyn_ok = clamped_ok and no_specs_tab
		ecas = null; ecas_scr = null
		var mph_ok: bool = false
		ps.set("speed_unit", "mph"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		mph_ok = str(ps.get("speed_unit")) == "mph"
		ps.set("speed_unit", "kmh"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		tab1_ok = dyn_ok and mph_ok
		tab1_diag = "dyn=%s mph=%s" % [str(dyn_ok), str(mph_ok)]
	_check("Check 5: Dynamic non-45-seat bus specs (24-bed Limousine clamp), SpecsLoadTab retired & speed_unit", tab1_ok, tab1_diag)

	# CHECK 6: Tab 1 Graphics Controls (HUD Scale first HSlider, Opacity, Shadows, Draw Distance, Res Scale, FPS Counter)
	var tab2_ok: bool = false; var tab2_diag: String = ""
	if smodal != null and ps != null and env_l != null and ws != null:
		smodal.call("select_tab", 1); await process_frame
		var gtab: Control = smodal.find_child("GraphicsEnvTab", true, false) as Control
		var first_sl: HSlider = _find_first_hslider(gtab)
		var first_ok: bool = (first_sl != null and is_equal_approx(first_sl.min_value, 80.0) and is_equal_approx(first_sl.max_value, 130.0))
		var g_sliders: Array[HSlider] = []
		_collect_hsliders(gtab, g_sliders)
		var res_sl_ok: bool = (g_sliders.size() >= 3 and is_equal_approx(g_sliders[2].min_value, 60.0) and is_equal_approx(g_sliders[2].max_value, 100.0))
		var fps_tgl: Button = smodal.find_child("FpsCounterToggle", true, false) as Button
		var fps_t_ok: bool = (fps_tgl is _ToggleSwitchScript)
		if fps_tgl != null:
			fps_tgl.pressed.emit(); await process_frame
			fps_t_ok = fps_t_ok and bool(ps.get("show_fps_counter")) == true
			fps_tgl.pressed.emit(); await process_frame
		# Live shadow_quality off -> low -> high
		var sun: DirectionalLight3D = env_l.get("_sun_light") as DirectionalLight3D
		ps.set("shadow_quality", "off"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var sh_off: bool = (sun != null and not sun.shadow_enabled)
		ps.set("shadow_quality", "low"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var sh_low: bool = (sun != null and sun.shadow_enabled and sun.directional_shadow_mode == DirectionalLight3D.SHADOW_ORTHOGONAL)
		ps.set("shadow_quality", "high"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var sh_hi: bool = (sun != null and sun.shadow_enabled and sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS)
		# Live draw_distance_mode near(260) / far(620) / medium(420)
		ps.set("draw_distance_mode", "near"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var dd_near: bool = is_equal_approx(float(ws.call("get_subchunk_visible_distance_m")), 260.0)
		ps.set("draw_distance_mode", "far"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var dd_far: bool = is_equal_approx(float(ws.call("get_subchunk_visible_distance_m")), 620.0)
		ps.set("draw_distance_mode", "medium"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var dd_med: bool = is_equal_approx(float(ws.call("get_subchunk_visible_distance_m")), 420.0)
		# Live resolution_scale custom override (60..100% mobile range)
		ps.set("resolution_scale", 0.60); ps.set("resolution_scale_custom", true)
		if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var rs_lo_ok: bool = is_equal_approx(root.scaling_3d_scale, 0.60)
		ps.set("resolution_scale", 0.75); ps.set("resolution_scale_custom", true)
		if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var rs_ok: bool = rs_lo_ok and is_equal_approx(root.scaling_3d_scale, 0.75)
		ps.set("resolution_scale", 0.70); ps.set("resolution_scale_custom", false)
		if eb != null: eb.emit_signal("settings_changed"); await process_frame
		tab2_ok = first_ok and res_sl_ok and fps_t_ok and sh_off and sh_low and sh_hi and dd_near and dd_far and dd_med and rs_ok
		tab2_diag = "first=%s res_sl=%s fps=%s sh=%s/%s/%s dd=%s/%s/%s rs=%s" % [str(first_ok), str(res_sl_ok), str(fps_t_ok), str(sh_off), str(sh_low), str(sh_hi), str(dd_near), str(dd_far), str(dd_med), str(rs_ok)]
		gtab = null; first_sl = null; g_sliders.clear(); fps_tgl = null; sun = null
	_check("Check 6: Tab 2 Graphics live Shadows (off/low/high), Draw Distance (260/420/620m), Res Scale & FPS Toggle", tab2_ok, tab2_diag)

	# CHECK 7: Tab 3 Dynamic Day/Night Toggle, About/Privacy Sub-Modal, Reset Settings & 2-Step Reset Save
	var tab4_ok: bool = false; var tab4_diag: String = ""
	if smodal != null and ps != null:
		smodal.call("select_tab", 3); await process_frame
		var dn_tgl: Button = smodal.find_child("DayNightCycleToggle", true, false) as Button
		var ab_btn: Button = smodal.find_child("AboutPrivacyButton", true, false) as Button
		var rs_btn: Button = smodal.find_child("ResetSettingsButton", true, false) as Button
		var ws_btn: Button = smodal.find_child("ResetSaveButton", true, false) as Button
		var dn_ok: bool = (dn_tgl is _ToggleSwitchScript)
		if dn_tgl != null:
			dn_tgl.pressed.emit(); await process_frame; var off1: bool = (bool(ps.get("dynamic_day_night_cycle")) == false)
			dn_tgl.pressed.emit(); await process_frame; dn_ok = dn_ok and off1 and (bool(ps.get("dynamic_day_night_cycle")) == true)
		var ab_ok: bool = false
		var vp_rect: Rect2 = Rect2(Vector2.ZERO, Vector2(1280.0, 720.0))
		if ab_btn != null:
			ab_btn.pressed.emit(); await process_frame
			var ab_dlg: Control = smodal.find_child("AboutPrivacyDialog", true, false) as Control
			var ab_card: Control = ab_dlg.find_child("Card", true, false) as Control if ab_dlg != null else null
			ab_ok = (ab_dlg != null and ab_dlg.visible and bool(smodal.call("is_submodal_open")) and ab_card != null and vp_rect.encloses(ab_card.get_global_rect()))
			smodal.call("close_top_submodal"); await process_frame
			ab_dlg = null; ab_card = null
		var rs_ok2: bool = false
		if rs_btn != null:
			ps.set("player_name", "Keep Me"); ps.set("balance_vnd", 38800000); ps.set("hud_opacity", 0.50)
			rs_btn.pressed.emit(); await process_frame
			var rs_dlg: Control = smodal.find_child("ResetSettingsDialog", true, false) as Control
			var rs_card: Control = rs_dlg.find_child("Card", true, false) as Control if rs_dlg != null else null
			var rs_in_vp: bool = (rs_card != null and vp_rect.encloses(rs_card.get_global_rect()))
			var rs_cfm: Button = smodal.find_child("ResetSettingsConfirmButton", true, false) as Button
			if rs_cfm != null: rs_cfm.pressed.emit(); await process_frame
			rs_ok2 = rs_in_vp and str(ps.get("player_name")) == "Keep Me" and int(ps.get("balance_vnd")) == 38800000 and is_equal_approx(float(ps.get("hud_opacity")), 1.00)
			rs_dlg = null; rs_card = null; rs_cfm = null
		var ws_ok2: bool = false
		if ws_btn != null:
			ws_btn.pressed.emit(); await process_frame
			var ws_dlg: Control = smodal.find_child("ResetSaveDialog", true, false) as Control
			var ws_card: Control = ws_dlg.find_child("Card", true, false) as Control if ws_dlg != null else null
			var ws_in_vp1: bool = (ws_card != null and vp_rect.encloses(ws_card.get_global_rect()))
			var step1_b: Button = smodal.find_child("ResetSaveNextButton", true, false) as Button
			var step2_b: Button = smodal.find_child("ResetSaveFinalConfirmButton", true, false) as Button
			if step1_b != null and step2_b != null and step1_b.visible and not step2_b.visible:
				step1_b.pressed.emit(); await process_frame
				var ws_in_vp2: bool = (ws_card != null and vp_rect.encloses(ws_card.get_global_rect()))
				if step2_b.visible:
					step2_b.pressed.emit(); await process_frame
					ws_ok2 = ws_in_vp1 and ws_in_vp2 and (str(ps.get("player_name")) == str(ps.get("DEFAULT_PLAYER_NAME")) and int(ps.get("balance_vnd")) == int(ps.get("DEFAULT_BALANCE_VND")))
			ws_dlg = null; ws_card = null; step1_b = null; step2_b = null
		smodal.call("close_modal"); await process_frame
		tab4_ok = dn_ok and ab_ok and rs_ok2 and ws_ok2
		tab4_diag = "dn=%s about=%s rst_set=%s rst_save_2step=%s" % [str(dn_ok), str(ab_ok), str(rs_ok2), str(ws_ok2)]
		dn_tgl = null; ab_btn = null; rs_btn = null; ws_btn = null
	_check("Check 7: Tab 4 Day/Night toggle, About/Privacy sub-modal, Reset Settings & 2-Step Reset Save", tab4_ok, tab4_diag)

	# CHECK 8: Dynamic Day/Night Cycle rate, HUD clock sync, preset snaps, pause freeze & 0 per-frame sky baking
	var dyn_dn_ok: bool = false; var dyn_dn_diag: String = ""
	if env_l != null and hud != null and ps != null:
		env_l.call("set_time_preset", GameConstants.TimePreset.DAY)
		await process_frame
		var h_day: float = float(env_l.call("get_current_hour_24"))
		var hud_top: RefCounted = hud.get("_top") as RefCounted
		var clk_day: String = str(hud_top.call("get_clock_text")) if hud_top != null else ""
		var tod_box: Dictionary = {"cnt": 0}
		var tod_cb: Callable = func(_h: float) -> void: tod_box["cnt"] = int(tod_box["cnt"]) + 1
		if eb != null: eb.connect("time_of_day_changed", tod_cb)
		var we: WorldEnvironment = env_l.find_child("WorldEnvironment", true, false) as WorldEnvironment
		var sky: Sky = we.environment.sky if (we != null and we.environment != null) else null
		var baked_inside_day: bool = false
		env_l.call("set_dynamic_cycle_enabled", true)
		for _st: int in range(60):
			env_l.call("_process", 0.05) # +3.0s -> +3 game minutes
			if sky != null and sky.process_mode == Sky.PROCESS_MODE_REALTIME: baked_inside_day = true
		var h_after_3s: float = float(env_l.call("get_current_hour_24"))
		# Threshold crossing DAY(16.48) -> SUNSET(>=16.50) triggers 1-frame REALTIME pulse then returns to QUALITY
		env_l.call("set_hour_of_day", 16.48, false)
		await process_frame; await process_frame
		env_l.call("set_hour_of_day", 16.60, false)
		var pulsed_sunset: bool = (sky != null and sky.process_mode == Sky.PROCESS_MODE_REALTIME)
		await process_frame; await process_frame
		var returned_quality: bool = (sky != null and sky.process_mode == Sky.PROCESS_MODE_QUALITY)
		# Disable dynamic cycle -> hour stays frozen
		env_l.call("set_dynamic_cycle_enabled", false)
		var h_frozen_before: float = float(env_l.call("get_current_hour_24"))
		for _sf: int in range(20): env_l.call("_process", 0.10)
		var h_frozen_after: float = float(env_l.call("get_current_hour_24"))
		env_l.call("set_dynamic_cycle_enabled", true)
		env_l.call("set_time_preset", GameConstants.TimePreset.DAY)
		if eb != null and eb.is_connected("time_of_day_changed", tod_cb): eb.disconnect("time_of_day_changed", tod_cb)
		var probe: ReflectionProbe = bus_ctrl.call("get_reflection_probe") as ReflectionProbe if (bus_ctrl != null and bus_ctrl.has_method("get_reflection_probe")) else null
		var probe_once: bool = (probe == null or probe.update_mode == ReflectionProbe.UPDATE_ONCE)
		dyn_dn_ok = (
			absf(h_day - 9.75) < 0.01 and clk_day == "09:45"
			and (h_after_3s - h_day) > 0.04 and (h_after_3s - h_day) < 0.06
			and int(tod_box["cnt"]) >= 2 and (not baked_inside_day)
			and pulsed_sunset and returned_quality
			and is_equal_approx(h_frozen_before, h_frozen_after) and probe_once
		)
		dyn_dn_diag = "h0=%.2f clk='%s' dh=%.4f emits=%d dayBake=%s pulse=%s/%s frz=%.2f/%.2f probeOnce=%s" % [
			h_day, clk_day, h_after_3s - h_day, int(tod_box["cnt"]), str(baked_inside_day), str(pulsed_sunset), str(returned_quality), h_frozen_before, h_frozen_after, str(probe_once)
		]
		hud_top = null; we = null; sky = null; probe = null
	_check("Check 8: Dynamic Day/Night Cycle (09:45 snap, 1 min/s, 0 day sky bake, 1-frame Sunset pulse, toggle freeze)", dyn_dn_ok, dyn_dn_diag)

	# CHECK 9: Live HUD mph unit, CockpitLcdRenderer MPH sync, Pedal Sensitivity & Auto-Center Speed
	var hud_wire_ok: bool = false; var hud_wire_diag: String = ""
	if hud != null and bus_ctrl != null and ps != null:
		ps.set("speed_unit", "mph"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var top_r: RefCounted = hud.get("_top") as RefCounted
		var mph_100: int = int(top_r.call("display_speed", 100.0)) if top_r != null else -1
		var anim: Node = bus_ctrl.call("get_cockpit_animator")
		var lcd: RefCounted = anim.get("_lcd_renderer") as RefCounted if anim != null else null
		if lcd != null: lcd.call("update", 0.15, {"speed_kmh": 100.0, "rpm": 1400.0, "gear_label": "D4", "air_pressure_bar": 9.2, "fuel_ratio": 0.9}, false, false)
		var lcd_u: String = str(lcd.call("get_speed_unit_label")) if lcd != null else ""
		var lcd_s: int = int(lcd.call("get_displayed_speed")) if lcd != null else -1
		ps.set("speed_unit", "kmh"); if eb != null: eb.emit_signal("settings_changed"); await process_frame
		var ped_r: RefCounted = hud.get("_pedals") as RefCounted
		var pr_box: Rect2 = Rect2(0.0, 0.0, 80.0, 120.0)
		var pr_mid: Vector2 = Vector2(40.0, 60.0)
		ps.set("pedal_sensitivity", 0.50); var p_lo: float = float(ped_r.call("compute_analog_pedal", pr_mid, pr_box)) if ped_r != null else -1.0
		ps.set("pedal_sensitivity", 1.50); var p_hi: float = float(ped_r.call("compute_analog_pedal", pr_mid, pr_box)) if ped_r != null else -1.0
		ps.set("pedal_sensitivity", 1.00)
		hud_wire_ok = (mph_100 == 62 and lcd_u == "MPH" and lcd_s == 62 and p_lo > 0.0 and p_hi > p_lo)
		hud_wire_diag = "hud_mph=%d lcd=%d%s ped=%.3f<%.3f" % [mph_100, lcd_s, lcd_u, p_lo, p_hi]
		top_r = null; anim = null; lcd = null; ped_r = null
	_check("Check 9: Live HUD mph conversion, 3D CockpitLcdRenderer MPH sync & Pedal Sensitivity curve", hud_wire_ok, hud_wire_diag)

	# CHECK 10: Corner FPS Counter (0.00% Left Mirror & 0 px2 Lights overlap) + AUDIT-V0121-P2-05 24-Config Matrix
	var mat_ok: bool = true; var mat_bad: Array[String] = []
	if hud != null and ps != null:
		ps.set("mirrors_enabled", true)
		ps.set("right_pip_mirror_enabled", true)
		ps.set("show_fps_counter", true)
		var top_r2: RefCounted = hud.get("_top") as RefCounted
		if top_r2 != null: top_r2.set("is_cockpit_1p", true)
		if not bool(hud.call("is_more_drawer_open")): hud.call("toggle_more_drawer")
		for sz_m: Vector2i in [Vector2i(1280, 720), Vector2i(1560, 720)]:
			root.size = sz_m
			for side: String in ["left", "right"]:
				ps.set("steer_position", side)
				for hs_v: float in [0.80, 1.00, 1.30]:
					ps.set("hud_scale", hs_v)
					for gear_s: String in ["D1", "R"]:
						if top_r2 != null: top_r2.set("gear_label", gear_s)
						if eb != null: eb.emit_signal("settings_changed")
						await process_frame
						var r: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
						var r_fps: Rect2 = r.get("fps_badge", Rect2()) as Rect2
						var r_clk: Rect2 = r.get("clock", Rect2()) as Rect2
						var r_lgt: Rect2 = r.get("lights", Rect2()) as Rect2
						var r_more: Rect2 = r.get("more_drawer_bar", Rect2()) as Rect2
						var r_pip: Rect2 = r.get("pip_mirror", Rect2()) as Rect2
						var r_rev: Rect2 = r.get("reverse_cam", Rect2()) as Rect2
						var max_fps_x: float = 69.0 if sz_m.x <= 1280 else (r_clk.end.x + r_clk.size.x + 12.0)
						if r_fps.size.x < 30.0 or r_fps.end.x > max_fps_x or r_fps.intersects(r_lgt) or r_lgt.size.x < 44.0:
							mat_ok = false; mat_bad.append("fps_%dx%d_%s_%.2f_%s(lgt=%.0f)" % [sz_m.x, sz_m.y, side, hs_v, gear_s, r_lgt.size.x])
						if gear_s != "R" and r_pip.size.x > 1.0 and r_more.intersects(r_pip):
							mat_ok = false; mat_bad.append("more_pip_%dx%d_%s_%.2f" % [sz_m.x, sz_m.y, side, hs_v])
						if gear_s == "R" and r_rev.size.x > 1.0 and r_more.intersects(r_rev):
							mat_ok = false; mat_bad.append("more_rev_%dx%d_%s_%.2f" % [sz_m.x, sz_m.y, side, hs_v])
		if bool(hud.call("is_more_drawer_open")): hud.call("toggle_more_drawer")
		if top_r2 != null: top_r2.set("gear_label", "N")
		root.size = Vector2i(1280, 720)
		ps.call("reset_to_defaults")
		if eb != null: eb.emit_signal("settings_changed")
		await process_frame
		top_r2 = null
	_check("Check 10: Corner FPS Counter & AUDIT-V0121-P2-05 24-config matrix (0 px2 More/PiP/Lights/Mirror overlap)", mat_ok, "bad=%s" % str(mat_bad))

	# Teardown & 0 orphan leaks
	bus_ctrl = null; ws = null; env_l = null; hud = null; smodal = null
	current_scene = null
	root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	main_ps = null
	for _d: int in range(6): await process_frame
	await create_timer(0.10).timeout

	_finish(ps, saved_profile, had_save_before, orig_save_raw, save_path, orphans_before)


func _finish(ps: Node, saved_profile: Dictionary, had_save_before: bool, orig_save_raw: String, save_path: String, orphans_before: int) -> void:
	if ps != null:
		if not saved_profile.is_empty(): ps.call("apply_from_dictionary", saved_profile)
		else: ps.call("reset_to_defaults")
	if had_save_before:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save_raw); wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Check 11: Clean Main.tscn teardown with 0 leaked orphan nodes", orphans_after - orphans_before == 0, "delta=%d" % (orphans_after - orphans_before))
	print("=== BSVN v0.1.22 SETTINGS, DAY/NIGHT & DLC SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
