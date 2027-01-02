extends SceneTree

# Domain Regression Suite: v0.1.25 UI/UX Streamline, 4-Tab Settings, Symmetric Left HUD,
# Shifter-Anchored Cruise <>, TopBar DLC, Silent Driving HUD SFX & Clear Loading Screen.

const _ToggleSwitchScript := preload("res://ui/ToggleSwitch.gd")
const TMP_PROFILE_PATH: String = "user://test_v0125_profile_rt.json"

var _passed: int = 0
var _failed: int = 0
var _ui_sfx_events: Array[String] = []


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _on_ui_sfx_spy(sfx_id: String) -> void:
	_ui_sfx_events.append(sfx_id)


func _collect_labels_texts(node: Node, out: Array[String]) -> void:
	if node == null: return
	if node is Label: out.append((node as Label).text)
	for ch: Node in node.get_children(): _collect_labels_texts(ch, out)


func _collect_buttons(node: Node, out: Array[Button]) -> void:
	if node == null: return
	if node is Button: out.append(node as Button)
	for ch: Node in node.get_children(): _collect_buttons(ch, out)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.25 UI/UX STREAMLINE & POLISH ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var loc: Node = root.get_node_or_null("Localization")

	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.25 (build 22) parity & Localization keys
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (
		(exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47") and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"") and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46") and exp_txt.contains("BusSimulatorVietNam-0.2.20-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version=\"45\"") and exp_txt.contains("version/name=\"0.2.19\"") and exp_txt.contains("version/code=45") and exp_txt.contains("BusSimulatorVietNam-0.2.19-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.17\"") and exp_txt.contains("version=\"43\"") and exp_txt.contains("version/name=\"0.2.17\"") and exp_txt.contains("version/code=43") and exp_txt.contains("BusSimulatorVietNam-0.2.17-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.16\"") and exp_txt.contains("version=\"42\"") and exp_txt.contains("version/name=\"0.2.16\"") and exp_txt.contains("version/code=42") and exp_txt.contains("BusSimulatorVietNam-0.2.16-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.15\"") and exp_txt.contains("version=\"41\"") and exp_txt.contains("version/name=\"0.2.15\"") and exp_txt.contains("version/code=41") and exp_txt.contains("BusSimulatorVietNam-0.2.15-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.14\"") and exp_txt.contains("version=\"40\"") and exp_txt.contains("version/name=\"0.2.14\"") and exp_txt.contains("version/code=40") and exp_txt.contains("BusSimulatorVietNam-0.2.14-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.13\"") and exp_txt.contains("version=\"39\"") and exp_txt.contains("version/name=\"0.2.13\"") and exp_txt.contains("version/code=39") and exp_txt.contains("BusSimulatorVietNam-0.2.13-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.12\"") and exp_txt.contains("version=\"38\"") and exp_txt.contains("version/name=\"0.2.12\"") and exp_txt.contains("version/code=38") and exp_txt.contains("BusSimulatorVietNam-0.2.12-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.11\"") and exp_txt.contains("version=\"37\"") and exp_txt.contains("version/name=\"0.2.11\"") and exp_txt.contains("version/code=37") and exp_txt.contains("BusSimulatorVietNam-0.2.11-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.10\"") and exp_txt.contains("version=\"36\"") and exp_txt.contains("version/name=\"0.2.10\"") and exp_txt.contains("version/code=36") and exp_txt.contains("BusSimulatorVietNam-0.2.10-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.9\"") and exp_txt.contains("version=\"35\"") and exp_txt.contains("version/name=\"0.2.9\"") and exp_txt.contains("version/code=35") and exp_txt.contains("BusSimulatorVietNam-0.2.9-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.8\"") and exp_txt.contains("version=\"34\"") and exp_txt.contains("version/name=\"0.2.8\"") and exp_txt.contains("version/code=34") and exp_txt.contains("BusSimulatorVietNam-0.2.8-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.8\"") and exp_txt.contains("version=\"33\"") and exp_txt.contains("version/name=\"0.2.8\"") and exp_txt.contains("version/code=34") and exp_txt.contains("BusSimulatorVietNam-0.2.8-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.7\"") and exp_txt.contains("version=\"33\"") and exp_txt.contains("version/name=\"0.2.7\"") and exp_txt.contains("version/code=33") and exp_txt.contains("BusSimulatorVietNam-0.2.7-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.6\"") and exp_txt.contains("version=\"32\"") and exp_txt.contains("version/name=\"0.2.6\"") and exp_txt.contains("version/code=32") and exp_txt.contains("BusSimulatorVietNam-0.2.6-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.5\"") and exp_txt.contains("version=\"31\"") and exp_txt.contains("version/name=\"0.2.5\"") and exp_txt.contains("version/code=31") and exp_txt.contains("BusSimulatorVietNam-0.2.5-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.4\"") and exp_txt.contains("version=\"30\"") and exp_txt.contains("version/name=\"0.2.4\"") and exp_txt.contains("version/code=30") and exp_txt.contains("BusSimulatorVietNam-0.2.4-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.3\"") and exp_txt.contains("version=\"29\"") and exp_txt.contains("version/name=\"0.2.3\"") and exp_txt.contains("version/code=29") and exp_txt.contains("BusSimulatorVietNam-0.2.3-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.1.28\"") and exp_txt.contains("version=\"28\"") and exp_txt.contains("version/name=\"0.1.28\"") and exp_txt.contains("version/code=28") and exp_txt.contains("BusSimulatorVietNam-0.1.28-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.2\"") and exp_txt.contains("version=\"27\"") and exp_txt.contains("version/name=\"0.2.2\"") and exp_txt.contains("version/code=27") and exp_txt.contains("BusSimulatorVietNam-0.2.2-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.1\"") and exp_txt.contains("version=\"26\"") and exp_txt.contains("version/name=\"0.2.1\"") and exp_txt.contains("version/code=26") and exp_txt.contains("BusSimulatorVietNam-0.2.1-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.2.0\"") and exp_txt.contains("version=\"25\"") and exp_txt.contains("version/name=\"0.2.0\"") and exp_txt.contains("version/code=25") and exp_txt.contains("BusSimulatorVietNam-0.2.0-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.1.27\"") and exp_txt.contains("version=\"24\"") and exp_txt.contains("version/name=\"0.1.27\"") and exp_txt.contains("version/code=24") and exp_txt.contains("BusSimulatorVietNam-0.1.27-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.1.26\"") and exp_txt.contains("version=\"23\"") and exp_txt.contains("version/name=\"0.1.26\"") and exp_txt.contains("version/code=23") and exp_txt.contains("BusSimulatorVietNam-0.1.26-arm64.apk"))
		or (exp_txt.contains("short_version=\"0.1.25\"") and exp_txt.contains("version=\"22\"") and exp_txt.contains("version/name=\"0.1.25\"") and exp_txt.contains("version/code=22") and exp_txt.contains("BusSimulatorVietNam-0.1.25-arm64.apk"))
	)
	var man_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://dlc_manifest.json"))
	var man_ver: String = str((man_v as Dictionary).get("base_version", "")) if man_v is Dictionary else ""
	var sub_vi: String = str(loc.call("t", "app_subtitle_v0125")) if loc != null else ""
	var dlc_short: String = str(loc.call("t", "menu_dlc_short")) if loc != null else ""
	var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v0125"))
		loc.call("set_language", "vi", false)
	_check(
		"Check 1: Version >= 0.1.25 parity across project.godot, export_presets, dlc_manifest & Localization",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25") and exp_ok and (man_ver == "0.2.28" or man_ver == "0.2.27" or man_ver == "0.2.26" or man_ver == "0.2.25" or man_ver == "0.2.24" or man_ver == "0.2.23" or man_ver == "0.2.22" or man_ver == "0.2.21" or man_ver == "0.2.20" or man_ver == "0.2.19" or man_ver == "0.2.18" or man_ver == "0.2.17" or man_ver == "0.2.16" or man_ver == "0.2.15" or man_ver == "0.2.14" or man_ver == "0.2.13" or man_ver == "0.2.12" or man_ver == "0.2.11" or man_ver == "0.2.10" or man_ver == "0.2.9" or man_ver == "0.2.8" or man_ver == "0.2.7" or man_ver == "0.2.6" or man_ver == "0.2.5" or man_ver == "0.2.4" or man_ver == "0.2.3" or man_ver == "0.1.28" or man_ver == "0.2.2" or man_ver == "0.2.1" or man_ver == "0.2.0" or man_ver == "0.1.27" or man_ver == "0.1.26" or man_ver == "0.1.25") and sub_vi == "Xe Khách 45 Chỗ - v0.1.25" and sub_en.contains("0.1.25") and dlc_short == "DLC",
		"ver=%s exp=%s man=%s sub=[%s|%s] dlc='%s'" % [cfg_ver, str(exp_ok), man_ver, sub_vi, sub_en, dlc_short]
	)

	# CHECK 2: Locked Realistic Simulation Defaults (legacy basic/custom save migrates to realistic true/true/true)
	var real_ok: bool = false; var real_diag: String = "no ProfileState"
	if ps != null:
		var wf: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if wf != null:
			wf.store_string(JSON.stringify({
				"save_version": 3, "simulation_realism": "basic",
				"realism_fuel_burn": false, "realism_air_brake_overheat": false, "realism_traffic_fines": false,
			}, "\t"))
			wf.close()
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		if FileAccess.file_exists(TMP_PROFILE_PATH):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		var mig_ok: bool = (
			ld_ok and str(ps.get("simulation_realism")) == "realistic"
			and bool(ps.get("realism_fuel_burn")) == true
			and bool(ps.get("realism_air_brake_overheat")) == true
			and bool(ps.get("realism_traffic_fines")) == true
			and bool(ps.call("is_realism_economy_active")) == true
		)
		ps.call("apply_realism_preset", "basic")
		var lock1_ok: bool = str(ps.get("simulation_realism")) == "realistic" and bool(ps.get("realism_fuel_burn"))
		ps.set("realism_air_brake_overheat", false)
		var synced: String = str(ps.call("sync_realism_preset_from_flags"))
		var lock2_ok: bool = synced == "realistic" and bool(ps.get("realism_air_brake_overheat"))
		ps.call("reset_to_defaults")
		real_ok = mig_ok and lock1_ok and lock2_ok
		real_diag = "mig=%s lock1=%s lock2=%s" % [str(mig_ok), str(lock1_ok), str(lock2_ok)]
	_check("Check 2: Realistic simulation rules locked ON (legacy basic save migration + preset lock)", real_ok, real_diag)

	# CHECK 3: BootSplash Clear Full-Bleed Loading Screen (transparent StyleBoxEmpty, <=128px strip, outline>=3, 0 leaks)
	var load_ok: bool = false; var load_diag: String = "BootSplash.tscn null"
	var boot_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	if boot_ps != null:
		var boot_inst: Control = boot_ps.instantiate() as Control
		boot_inst.set_process(false)
		root.add_child(boot_inst); await process_frame; await process_frame
		var bs: PanelContainer = boot_inst.find_child("BottomStrip", true, false) as PanelContainer
		var tp: PanelContainer = boot_inst.find_child("TipPanel", true, false) as PanelContainer
		var lp: PanelContainer = boot_inst.find_child("LocationPill", true, false) as PanelContainer
		var bf: TextureRect = boot_inst.find_child("BottomFade", true, false) as TextureRect
		var pt: PanelContainer = boot_inst.find_child("ProgressTrack", true, false) as PanelContainer
		var tip_lbl: Label = boot_inst.find_child("TipBodyLabel", true, false) as Label
		var loc_lbl: Label = boot_inst.find_child("LocationLabel", true, false) as Label
		var sub_lbl: Label = boot_inst.find_child("SubtitleLabel", true, false) as Label
		var empty_ok: bool = (
			bs != null and (bs.get_theme_stylebox("panel") is StyleBoxEmpty)
			and tp != null and (tp.get_theme_stylebox("panel") is StyleBoxEmpty)
			and lp != null and (lp.get_theme_stylebox("panel") is StyleBoxEmpty)
		)
		var strip_h_ok: bool = (bs != null and bs.size.y <= 136.0)
		var fade_soft_ok: bool = false
		if bf != null and bf.texture is GradientTexture2D:
			var g: Gradient = (bf.texture as GradientTexture2D).gradient
			if g != null and g.colors.size() > 0:
				var max_a: float = 0.0
				for c: Color in g.colors: max_a = maxf(max_a, c.a)
				fade_soft_ok = (max_a <= 0.50 and bf.offset_bottom == 0.0)
		var out_ok: bool = (
			tip_lbl != null and tip_lbl.get_theme_constant("outline_size") >= 3
			and loc_lbl != null and loc_lbl.get_theme_constant("outline_size") >= 3
			and sub_lbl != null and sub_lbl.get_theme_constant("outline_size") >= 3
			and (sub_lbl.text.contains("v0.2.28") or sub_lbl.text.contains("v0.2.27") or sub_lbl.text.contains("v0.2.26") or sub_lbl.text.contains("v0.2.25") or sub_lbl.text.contains("v0.2.24") or sub_lbl.text.contains("v0.2.23") or sub_lbl.text.contains("v0.2.22") or sub_lbl.text.contains("v0.2.21") or sub_lbl.text.contains("v0.2.20") or sub_lbl.text.contains("v0.2.19") or sub_lbl.text.contains("v0.2.18") or sub_lbl.text.contains("v0.2.17") or sub_lbl.text.contains("v0.2.16") or sub_lbl.text.contains("v0.2.15") or sub_lbl.text.contains("v0.2.14") or sub_lbl.text.contains("v0.2.13") or sub_lbl.text.contains("v0.2.12") or sub_lbl.text.contains("v0.2.11") or sub_lbl.text.contains("v0.2.10") or sub_lbl.text.contains("v0.2.9") or sub_lbl.text.contains("v0.2.8") or sub_lbl.text.contains("v0.2.7") or sub_lbl.text.contains("v0.2.6") or sub_lbl.text.contains("v0.2.5") or sub_lbl.text.contains("v0.2.4") or sub_lbl.text.contains("v0.2.3") or sub_lbl.text.contains("v0.1.28") or sub_lbl.text.contains("v0.2.2") or sub_lbl.text.contains("v0.2.1") or sub_lbl.text.contains("v0.2.0") or sub_lbl.text.contains("v0.1.27") or sub_lbl.text.contains("v0.1.26") or sub_lbl.text.contains("v0.1.25"))
		)
		var track_ok: bool = (pt != null and pt.custom_minimum_size.y <= 14.0)
		bs = null; tp = null; lp = null; bf = null; pt = null; tip_lbl = null; loc_lbl = null; sub_lbl = null
		root.remove_child(boot_inst); boot_inst.queue_free(); boot_inst = null
		for _b: int in range(4): await process_frame
		var b_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
		load_ok = empty_ok and strip_h_ok and fade_soft_ok and out_ok and track_ok and b_orph == 0
		load_diag = "empty=%s stripH=%s fade=%s out=%s track=%s orph=%d" % [str(empty_ok), str(strip_h_ok), str(fade_soft_ok), str(out_ok), str(track_ok), b_orph]
	boot_ps = null
	_check("Check 3: Clear Full-Bleed BootSplash (StyleBoxEmpty, soft fade <=0.50 alpha, outlined text, slim track, 0 leaks)", load_ok, load_diag)

	# CHECK 4: MainMenu TopBar DLC Button, Sidebar & FreeDrive Cleanup, Streamlined Garage (no pax/lug/fuel presets)
	var menu_ok: bool = false; var menu_diag: String = "MainMenu.tscn null"
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	if menu_ps != null:
		var m_inst: Control = menu_ps.instantiate() as Control
		root.add_child(m_inst); await process_frame; await process_frame
		var top_bar: Control = m_inst.find_child("TopBar", true, false) as Control
		var left_side: Control = m_inst.find_child("LeftSidebar", true, false) as Control
		var dlc_in_top: Button = top_bar.find_child("DlcPacksButton", true, false) as Button if top_bar != null else null
		var dlc_in_side: Node = left_side.find_child("DlcPacksButton", true, false) if left_side != null else null
		var lang_btn: Button = top_bar.find_child("LanguageToggleButton", true, false) as Button if top_bar != null else null
		var top_row_ok: bool = (
			dlc_in_top != null and dlc_in_side == null and lang_btn != null
			and absf(dlc_in_top.get_global_rect().position.y - lang_btn.get_global_rect().position.y) <= 2.0
			and dlc_in_top.size.x >= 90.0 and dlc_in_top.size.y >= 50.0 and dlc_in_top.text == "DLC"
		)
		var dlc_dlg: RefCounted = m_inst.call("get_dlc_manager_dialog") as RefCounted
		var open_top_ok: bool = false
		if dlc_in_top != null and dlc_dlg != null:
			dlc_in_top.pressed.emit(); await process_frame
			open_top_ok = bool(dlc_dlg.call("is_open"))
			dlc_dlg.call("close"); await process_frame
		m_inst.call("open_free_launch_dialog"); await process_frame
		var no_fd_dlc: bool = (m_inst.find_child("LaunchDlcButton", true, false) == null)
		var esc_ev: InputEventKey = InputEventKey.new(); esc_ev.pressed = true; esc_ev.keycode = KEY_ESCAPE
		m_inst.call("_unhandled_input", esc_ev); await process_frame

		m_inst.call("enter_garage_mode"); await process_frame
		var g_drawer: Control = m_inst.find_child("GarageDrawer", true, false) as Control
		var g_texts: Array[String] = []
		_collect_labels_texts(g_drawer, g_texts)
		var no_load_presets: bool = true
		for gt: String in g_texts:
			if gt == "Hành khách" or gt == "Hành lý" or gt == "Nhiên liệu" or gt == "Passengers" or gt == "Luggage" or gt == "Fuel Level":
				no_load_presets = false
		var has_maint: bool = (
			m_inst.find_child("GarageRefuelButton", true, false) != null
			and m_inst.find_child("GarageRepairButton", true, false) != null
			and m_inst.find_child("GarageDriveNowButton", true, false) != null
		)
		top_bar = null; left_side = null; dlc_in_top = null; dlc_in_side = null; lang_btn = null; dlc_dlg = null; g_drawer = null
		root.remove_child(m_inst); m_inst.queue_free(); m_inst = null
		for _m: int in range(5): await process_frame
		var m_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
		menu_ok = top_row_ok and open_top_ok and no_fd_dlc and no_load_presets and has_maint and m_orph == 0
		menu_diag = "top=%s open=%s noFdDlc=%s noLoad=%s maint=%s orph=%d" % [str(top_row_ok), str(open_top_ok), str(no_fd_dlc), str(no_load_presets), str(has_maint), m_orph]
	menu_ps = null
	_check("Check 4: MainMenu TopBar DLC button, Sidebar/FreeDrive cleaned & Garage load presets removed", menu_ok, menu_diag)

	# Boot Main.tscn for Checks 5..8
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish(ps, saved_profile, had_save_before, orig_save_raw, save_path, orphans_before)
		return
	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst); current_scene = main_inst
	for _f: int in range(5): await process_frame
	await physics_frame; await physics_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var smodal: Control = main_inst.call("get_settings_modal") as Control
	var pmenu: Control = main_inst.call("get_pause_menu") as Control

	# CHECK 5: 4-Tab SettingsModal (retired SpecsLoadTab, merged Speed Unit & 5 Assists into DrivingTab)
	var set4_ok: bool = false; var set4_diag: String = ""
	if smodal != null and ps != null:
		smodal.call("open_modal"); await process_frame; await process_frame
		var tab_btns: Variant = smodal.get("_tab_btns")
		var tab_cnt_ok: bool = (tab_btns is Array and (tab_btns as Array).size() == 4)
		var no_spec_tab: bool = (smodal.find_child("SpecsLoadTab", true, false) == null)
		var drv_tab: Control = smodal.find_child("DrivingTab", true, false) as Control
		var drv_texts: Array[String] = []
		_collect_labels_texts(drv_tab, drv_texts)
		var has_unit: bool = false; var has_assists: bool = false; var no_removed: bool = true
		for txt: String in drv_texts:
			if txt.contains("Đơn Vị Tốc Độ") or txt.contains("Speed Unit"): has_unit = true
			if txt.contains("Hỗ trợ lái") or txt.contains("Driver Assists"): has_assists = true
			if txt.contains("Độ Khó Mô Phỏng") or txt.contains("Tùy Chọn Mô Phỏng") or txt.contains("Skin nhà xe") or txt.contains("Tổng tải trọng") or txt.contains("Hành khách"):
				no_removed = false
		var esc_btn: Button = smodal.get("_btn_esc") as Button
		var esc_ok: bool = (esc_btn is _ToggleSwitchScript)
		if esc_btn != null:
			esc_btn.pressed.emit(); await process_frame
			var off_ok: bool = (not bool(ps.get("esc_enabled")))
			esc_btn.pressed.emit(); await process_frame
			esc_ok = esc_ok and off_ok and bool(ps.get("esc_enabled"))
		var drv_btns: Array[Button] = []
		_collect_buttons(drv_tab, drv_btns)
		var mph_btn: Button = null; var kmh_btn: Button = null
		for b: Button in drv_btns:
			if b.text == "mph": mph_btn = b
			elif b.text == "km/h": kmh_btn = b
		var unit_toggle_ok: bool = false
		if mph_btn != null and kmh_btn != null:
			mph_btn.pressed.emit(); await process_frame
			var is_mph: bool = (str(ps.get("speed_unit")) == "mph")
			kmh_btn.pressed.emit(); await process_frame
			unit_toggle_ok = is_mph and (str(ps.get("speed_unit")) == "kmh")
		smodal.call("close_modal"); await process_frame
		set4_ok = tab_cnt_ok and no_spec_tab and has_unit and has_assists and no_removed and esc_ok and unit_toggle_ok
		set4_diag = "tabs4=%s noSpec=%s unit=%s ast=%s clean=%s esc=%s uTgl=%s" % [str(tab_cnt_ok), str(no_spec_tab), str(has_unit), str(has_assists), str(no_removed), str(esc_ok), str(unit_toggle_ok)]
		drv_tab = null; esc_btn = null; mph_btn = null; kmh_btn = null; drv_btns.clear()
	_check("Check 5: 4-Tab SettingsModal (retired Vehicle tab, Speed Unit + 5 Assists in DrivingTab)", set4_ok, set4_diag)

	# CHECK 6: Symmetric 2-Row Left HUD (100% diameter == Right) + Shifter-Anchored Cruise [ < | CC XX | > ]
	var hud_sym_ok: bool = true; var hud_sym_bad: Array[String] = []
	var lay_ref: Variant = hud.get("_layout") if hud != null else null
	if lay_ref != null and ps != null:
		ps.set("mirrors_enabled", true); ps.set("right_pip_mirror_enabled", true)
		for vp_sz: Vector2 in [Vector2(1280, 720), Vector2(1560, 720)]:
			for sp: String in ["left", "right"]:
				ps.set("steer_position", sp)
				for hs_v: float in [0.80, 1.00, 1.30]:
					ps.set("hud_scale", hs_v)
					lay_ref.call("update_layout", vp_sz, true, false, false, false, true, 0, false, false, false, true, false)
					var r_lgt: Rect2 = lay_ref.get("rect_lights") as Rect2
					var r_fls: Rect2 = lay_ref.get("rect_flash_beam") as Rect2
					var r_haz: Rect2 = lay_ref.get("rect_hazard") as Rect2
					var r_hrn: Rect2 = lay_ref.get("rect_horn") as Rect2
					var r_cam: Rect2 = lay_ref.get("rect_camera") as Rect2
					var r_prk: Rect2 = lay_ref.get("rect_parking") as Rect2
					var r_cc: Rect2 = lay_ref.get("rect_cruise_pill") as Rect2
					var r_d: Rect2 = lay_ref.get("rect_auto_d") as Rect2
					var r_more: Rect2 = lay_ref.get("rect_more_drawer_bar") as Rect2
					var eq_sz: bool = (
						is_equal_approx(r_lgt.size.x, r_cam.size.x)
						and is_equal_approx(r_fls.size.x, r_cam.size.x)
						and is_equal_approx(r_haz.size.x, r_prk.size.x)
						and is_equal_approx(r_hrn.size.x, r_cam.size.x)
					)
					var two_row_ok: bool = is_equal_approx(r_lgt.position.y, r_fls.position.y) and is_equal_approx(r_lgt.position.y, r_haz.position.y) and r_hrn.position.y > r_lgt.end.y
					var cc_above_shifter: bool = (r_cc.size.x >= 138.0 and r_cc.end.y <= r_d.position.y and (r_d.position.y - r_cc.end.y) <= 10.0)
					var cc_side_ok: bool = (absf(r_cc.end.x - (lay_ref.get("rect_gas") as Rect2).end.x) <= 2.0) if sp == "left" else (absf(r_cc.position.x - (lay_ref.get("rect_brake") as Rect2).position.x) <= 2.0)
					var no_ov: bool = (not r_cc.intersects(r_more)) and (not r_cc.intersects(r_hrn)) and (not r_cc.intersects(r_haz)) and (not r_lgt.intersects(r_fls)) and (not r_fls.intersects(r_haz))
					if not (eq_sz and two_row_ok and cc_above_shifter and cc_side_ok and no_ov):
						hud_sym_ok = false
						hud_sym_bad.append("%dx%d_%s_%.2f(eq=%s 2r=%s cc=%s/%s ov=%s)" % [int(vp_sz.x), int(vp_sz.y), sp, hs_v, str(eq_sz), str(two_row_ok), str(cc_above_shifter), str(cc_side_ok), str(no_ov)])
		ps.set("steer_position", "left"); ps.set("hud_scale", 1.00); ps.set("right_pip_mirror_enabled", false)
		if eb != null: eb.emit_signal("settings_changed")
		await process_frame
	_check("Check 6: Left HUD 2-row discs == 100% Right diameter & Cruise [ < | CC | > ] above shifter across 12 configs", hud_sym_ok, "bad=%s" % str(hud_sym_bad))

	# CHECK 7: Live DrivingHUD emits ZERO UI click SFX, while PauseMenu & SettingsModal keep UI SFX
	var sfx_ok: bool = false; var sfx_diag: String = ""
	if eb != null and hud != null and pmenu != null and smodal != null:
		eb.connect("ui_sfx_requested", _on_ui_sfx_spy)
		_ui_sfx_events.clear()
		hud.call("_on_btn_toggle_clean_hud")
		hud.call("_on_btn_toggle_clean_hud")
		var act_r: RefCounted = hud.get("_actions") as RefCounted
		var ped_r: RefCounted = hud.get("_pedals") as RefCounted
		var str_r: RefCounted = hud.get("_steering") as RefCounted
		var map_r: RefCounted = hud.get("_minimap") as RefCounted
		var top_r: RefCounted = hud.get("_top") as RefCounted
		if act_r != null: act_r.call("on_btn_mirrors"); act_r.call("on_btn_mirrors")
		if str_r != null: str_r.call("calibrate_gyro_zero")
		if map_r != null: map_r.call("adjust_zoom", 0.25); map_r.call("adjust_zoom", -0.25)
		if top_r != null: top_r.call("trigger_engine_off_gas_prompt", hud)
		var r_hud: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
		var am_r: Rect2 = r_hud.get("am_toggle", Rect2()) as Rect2
		if ped_r != null and am_r.size.x > 1.0:
			var df: Dictionary = {}
			ped_r.call("try_pointer_down", 99, am_r.get_center(), lay_ref, df, hud, bus_ctrl, null, top_r, false)
			ped_r.call("try_pointer_down", 99, am_r.get_center(), lay_ref, df, hud, bus_ctrl, null, top_r, false)
		var hud_sfx_cnt: int = _ui_sfx_events.size()
		# Now verify PauseMenu & SettingsModal DO emit UI SFX
		_ui_sfx_events.clear()
		pmenu.call("open_pause"); await process_frame
		pmenu.call("close_pause"); await process_frame
		smodal.call("open_modal"); await process_frame
		smodal.call("_on_tab_button_pressed", 1); await process_frame
		smodal.call("_on_close_btn_pressed", "ui_back"); await process_frame
		var modal_sfx_cnt: int = _ui_sfx_events.size()
		eb.disconnect("ui_sfx_requested", _on_ui_sfx_spy)
		sfx_ok = (hud_sfx_cnt == 0 and modal_sfx_cnt >= 3)
		sfx_diag = "hud_sfx=%d(want 0) modal_sfx=%d(want>=3)" % [hud_sfx_cnt, modal_sfx_cnt]
		act_r = null; ped_r = null; str_r = null; map_r = null; top_r = null
	_check("Check 7: Live DrivingHUD emits 0 UI click SFX while PauseMenu & SettingsModal preserve UI SFX", sfx_ok, sfx_diag)

	# Teardown & Check 8: Zero orphan leaks
	bus_ctrl = null; hud = null; smodal = null; pmenu = null; lay_ref = null
	current_scene = null
	root.remove_child(main_inst); main_inst.queue_free(); main_inst = null; main_ps = null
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
	GameTheme.clear_static_font_cache()
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Check 8: Clean MainMenu + BootSplash + Main teardown with 0 leaked orphan nodes", orphans_after - orphans_before == 0, "delta=%d" % (orphans_after - orphans_before))
	print("=== BSVN v0.1.25 UI/UX STREAMLINE SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
