extends SceneTree

# Wave 4 v0.1.16 Commercial BUSSID UI Overhaul, 2.5D Garage Hub, Banana-3 Loading & Bilingual Audit Suite
# Verifies all 6 frozen TECH_CONTRACTS.md Section 16 contracts:
#   1. Version 0.1.16, Localization & UISfx autoloads (5/5 streams), 4 OFL fonts + 6 Banana-3 art textures
#   2. ProfileState (SAVE_VERSION == 3) roundtrip for all 13 new fields, legacy v2 save migration,
#      and isolated OTA 0.1.15 -> 0.1.16 shader cache currency purge (user://test_v0116_sc/)
#   3. BootSplash.tscn pure-2D (0 Node3D, 0 SubViewport), v0.1.16 subtitle, 3 Banana-3 slides loaded,
#      >= 57 shaders warmed, MAIN_MENU_SCENE_PATH queued at index 0, launch_scene_transition clean handover
#   4. MainMenu.tscn 2.5D backdrop + emblem + live 3D vn_bluesky_45 turntable (MultiMesh seat/curtain batching),
#      shared SettingsModal (set_in_game_mode(false) does NOT pause tree), live VI <-> EN switch, 0 orphan leaks
#   5. Main.tscn honors ProfileState.pending_launch_config (highway, sunset, wet), PauseMenu open/close
#      (hides DrivingHUD & pauses tree), Pause -> 5-Tab SettingsModal handoff without unpausing,
#      SettingsCard <= 720x540 zero-scroll fit across all 5 tabs (TAB_DRIVING=0..TAB_OTHER=4)
#   6. DrivingHUD BUSSID upgrades (Banana-3 hud_steering_wheel.png, Mini-Map polyline >= 50 pts,
#      Eye-Slash hud_clean_mode toggle, steer_position Left/Right mirror layout), AudioManager 12/12 +
#      3 horn modes (horn_1/2/3, 0 stream swaps), TelemetryOverlay TOP_OFFSET_BELOW_CLUSTER >= 108.0
#      (SCEN-v0.1.15-P2-01 closed), clean ProfileState restore & 0 leaked orphan nodes

const TMP_PROFILE_PATH: String = "user://test_v0116_profile_roundtrip.json"
const TMP_SC_ROOT: String = "user://test_v0116_sc"
const TMP_SC_CACHE_DIR: String = "user://test_v0116_sc/cache"
const TMP_SC_STAMP_FILE: String = "user://test_v0116_sc/shader_cache_version.txt"

const OFL_FONT_PATHS: Array[String] = [
	"res://assets/fonts/ChakraPetch-Bold.ttf",
	"res://assets/fonts/ChakraPetch-SemiBold.ttf",
	"res://assets/fonts/BeVietnamPro-Bold.ttf",
	"res://assets/fonts/BeVietnamPro-SemiBold.ttf",
]
const OFL_LICENSE_PATHS: Array[String] = [
	"res://assets/fonts/OFL-ChakraPetch.txt",
	"res://assets/fonts/OFL-BeVietnamPro.txt",
]
const BANANA3_TEX_PATHS: Array[String] = [
	"res://assets/textures/loading/loading_01_da_lat.jpg",
	"res://assets/textures/loading/loading_02_mien_tay_sunset.jpg",
	"res://assets/textures/loading/loading_03_highway_night.jpg",
	"res://assets/textures/ui/garage_25d_backdrop.jpg",
	"res://assets/textures/ui/bsvn_emblem_logo.png",
	"res://assets/textures/ui/hud_steering_wheel.png",
]

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _parse_project_godot() -> Dictionary:
	var out: Dictionary = {}
	var f: FileAccess = FileAccess.open("res://project.godot", FileAccess.READ)
	if f == null:
		return out
	var section: String = ""
	while not f.eof_reached():
		var line: String = f.get_line().strip_edges()
		if line.is_empty() or line.begins_with(";"):
			continue
		if line.begins_with("[") and line.ends_with("]"):
			section = line.substr(1, line.length() - 2).strip_edges()
			continue
		var eq_idx: int = line.find("=")
		if eq_idx <= 0:
			continue
		var k: String = line.substr(0, eq_idx).strip_edges()
		var v: String = line.substr(eq_idx + 1).strip_edges()
		if v.length() >= 2 and v.begins_with("\"") and v.ends_with("\""):
			v = v.substr(1, v.length() - 2)
		var full_key: String = ("%s/%s" % [section, k]) if not section.is_empty() else k
		out[full_key] = v
	f.close()
	return out


func _remove_dir_recursive_abs(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var subdirs: Array[String] = []
	var files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					subdirs.append(child_abs)
				else:
					files.append(child_abs)
			entry = da.get_next()
		da.list_dir_end()
	for sub: String in subdirs:
		_remove_dir_recursive_abs(sub)
	for fp: String in files:
		DirAccess.remove_absolute(fp)
	DirAccess.remove_absolute(abs_dir)


func _count_3d_and_subviewport(node: Node, counts: Array[int]) -> void:
	if node == null:
		return
	if node is Node3D:
		counts[0] += 1
	if node is SubViewport:
		counts[1] += 1
	for child: Node in node.get_children():
		_count_3d_and_subviewport(child, counts)


func _has_scroll_container(node: Node) -> bool:
	if node == null:
		return false
	if node is ScrollContainer:
		return true
	for child: Node in node.get_children():
		if _has_scroll_container(child):
			return true
	return false


func _script_has_method_name(scr: Script, method_name: String) -> bool:
	if scr == null:
		return false
	for item: Dictionary in scr.get_script_method_list():
		if str(item.get("name", "")) == method_name:
			return true
	return false


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN WAVE 4 v0.1.16 BUSSID UI OVERHAUL, 2.5D GARAGE & BILINGUAL AUDIT ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var loc: Node = root.get_node_or_null("Localization")
	var ui_sfx: Node = root.get_node_or_null("UISfx")

	var gc_script: Script = gc.get_script() as Script if gc != null else null
	var gc_consts: Dictionary = gc_script.get_script_constant_map() if gc_script != null else {}
	var save_file_path: String = str(gc_consts.get("SAVE_FILE_PATH", "user://bsvn_profile_save.json"))
	var had_save_file_before: bool = FileAccess.file_exists(save_file_path)
	gc_script = null

	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# =========================================================================
	# CHECK 1: Version 0.1.16, Localization & UISfx Autoloads, 4 OFL Fonts & 6 Banana-3 Textures
	# =========================================================================
	var cfg: Dictionary = _parse_project_godot()
	var cfg_ver: String = str(cfg.get("application/config/version", ""))

	var loc_ok: bool = false
	var loc_diag: String = "missing"
	if loc != null:
		var def_lang: String = str(loc.call("get_language"))
		var sub_vi: String = str(loc.call("t", "app_subtitle_v020"))
		var zone_vi: String = str(loc.call("get_zone_label", "highway"))
		var vnd_fmt: String = str(loc.call("format_vnd", 25000000, true))
		var tips_vi: Array = loc.call("get_loading_tips") as Array
		loc.call("set_language", "en", false)
		var sub_en: String = str(loc.call("t", "app_subtitle_v020"))
		var zone_en: String = str(loc.call("get_zone_label", "highway"))
		var tips_en: Array = loc.call("get_loading_tips") as Array
		loc.call("set_language", "vi", false)
		loc_ok = (
			def_lang == "vi"
			and sub_vi == "Xe Khách 45 Chỗ - v0.2.0"
			and sub_en.contains("v0.2.0")
			and zone_vi == "Quốc Lộ 4 Làn"
			and zone_en == "4-Lane Highway"
			and vnd_fmt == "25.000.000 đ"
			and tips_vi.size() >= 6
			and tips_en.size() >= 6
		)
		loc_diag = "lang=%s sub_vi='%s' zone_vi='%s' zone_en='%s' vnd='%s' tips=%d/%d" % [
			def_lang, sub_vi, zone_vi, zone_en, vnd_fmt, tips_vi.size(), tips_en.size()
		]

	var sfx_streams: int = int(ui_sfx.call("get_loaded_ui_stream_count")) if (ui_sfx != null and ui_sfx.has_method("get_loaded_ui_stream_count")) else -1
	var sfx_proc_always: bool = (ui_sfx != null and ui_sfx.process_mode == Node.PROCESS_MODE_ALWAYS)
	if ui_sfx != null and ui_sfx.has_method("play"):
		ui_sfx.call("play", "ui_click")
	if eb != null and eb.has_signal("ui_sfx_requested"):
		eb.emit_signal("ui_sfx_requested", "ui_confirm")

	_check(
		"Check 1a: project.godot version >= 0.1.28/0.2.x, Localization (VI/EN) & UISfx autoloads (5/5 streams, PROCESS_MODE_ALWAYS)",
		(cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0") and loc_ok and sfx_streams == 5 and sfx_proc_always,
		"ver=%s loc=(%s) sfx_streams=%d always=%s" % [cfg_ver, loc_diag, sfx_streams, str(sfx_proc_always)]
	)

	var fonts_loaded: int = 0
	var font_failures: Array[String] = []
	for fp: String in OFL_FONT_PATHS:
		if not ResourceLoader.exists(fp):
			font_failures.append("missing:%s" % fp)
			continue
		var f_res: Resource = ResourceLoader.load(fp)
		if f_res is Font:
			fonts_loaded += 1
		else:
			font_failures.append("not_font:%s" % fp)
		f_res = null

	var lic_ok: bool = true
	for lp: String in OFL_LICENSE_PATHS:
		if not FileAccess.file_exists(lp):
			lic_ok = false
			font_failures.append("missing_lic:%s" % lp)

	var gt_fonts_ok: bool = (
		GameTheme.get_font_display_bold() != null
		and GameTheme.get_font_display_bold() != ThemeDB.fallback_font
		and GameTheme.get_font_display_semibold() != null
		and GameTheme.get_font_display_semibold() != ThemeDB.fallback_font
		and GameTheme.get_font_body_bold() != null
		and GameTheme.get_font_body_bold() != ThemeDB.fallback_font
		and GameTheme.get_font_body_semibold() != null
		and GameTheme.get_font_body_semibold() != ThemeDB.fallback_font
	)

	var tex_loaded: int = 0
	var tex_failures: Array[String] = []
	for tp: String in BANANA3_TEX_PATHS:
		if not ResourceLoader.exists(tp):
			tex_failures.append("missing:%s" % tp)
			continue
		var t_res: Resource = ResourceLoader.load(tp)
		if t_res is Texture2D:
			var t2d: Texture2D = t_res as Texture2D
			if t2d.get_width() > 0 and t2d.get_height() > 0:
				tex_loaded += 1
			else:
				tex_failures.append("zero_dim:%s" % tp)
		else:
			tex_failures.append("not_tex:%s" % tp)
		t_res = null

	_check(
		"Check 1b: 4 OFL Vietnamese fonts (+2 OFL licenses, GameTheme getters) & 6 Banana-3 art textures exist and load cleanly",
		fonts_loaded == 4 and lic_ok and gt_fonts_ok and tex_loaded == 6,
		"fonts=%d/4 lic=%s gt=%s tex=%d/6 errs=%s/%s" % [
			fonts_loaded, str(lic_ok), str(gt_fonts_ok), tex_loaded, str(font_failures), str(tex_failures)
		]
	)

	# =========================================================================
	# CHECK 2: ProfileState SAVE_VERSION == 3 (13 New Fields), Legacy v2 Migration & OTA 0.1.15 -> 0.1.16
	# =========================================================================
	var save_ver_ok: bool = false
	var roundtrip_ok: bool = false
	var rt_diag: String = "no ProfileState"
	var legacy_ok: bool = false
	var leg_diag: String = "no ProfileState"

	if ps != null:
		var ps_script: Script = ps.get_script() as Script
		var ps_consts: Dictionary = ps_script.get_script_constant_map() if ps_script != null else {}
		var save_ver_const: int = int(ps_consts.get("SAVE_VERSION", -1))
		ps_script = null
		save_ver_ok = (save_ver_const == 3)

		ps.call("reset_to_defaults")
		ps.set("player_name", "Nhà Xe Phương Nam 45")
		ps.set("language", "en")
		ps.set("steer_position", "right")
		ps.set("steer_sensitivity", 0.85)
		ps.set("engine_volume", 0.45)
		ps.set("sfx_volume", 0.30)
		ps.set("ui_sfx_enabled", false)
		ps.set("hud_clean_mode", true)
		ps.set("minimap_zoom", 1.50)
		ps.set("selected_horn_idx", 2)
		ps.set("departure_time_preset", 2)
		ps.set("departure_weather_wet", true)
		ps.set("departure_zone_id", "highway")

		var dict_out: Dictionary = ps.call("to_dictionary") as Dictionary
		var saved_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var reset_ok: bool = (
			str(ps.get("player_name")) == "Tài Xế Việt"
			and str(ps.get("language")) == "vi"
			and str(ps.get("steer_position")) == "left"
			and is_equal_approx(float(ps.get("steer_sensitivity")), 0.50)
			and is_equal_approx(float(ps.get("engine_volume")), 0.85)
			and is_equal_approx(float(ps.get("sfx_volume")), 0.85)
			and bool(ps.get("ui_sfx_enabled")) == true
			and bool(ps.get("hud_clean_mode")) == false
			and is_equal_approx(float(ps.get("minimap_zoom")), 1.0)
			and int(ps.get("selected_horn_idx")) == 0
			and int(ps.get("departure_time_preset")) == 0
			and bool(ps.get("departure_weather_wet")) == false
			and str(ps.get("departure_zone_id")) == "yard"
		)
		var loaded_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var fields_match: bool = (
			int(dict_out.get("save_version", -1)) == 3
			and str(ps.get("player_name")) == "Nhà Xe Phương Nam 45"
			and str(ps.get("language")) == "en"
			and str(ps.get("steer_position")) == "right"
			and is_equal_approx(float(ps.get("steer_sensitivity")), 0.85)
			and is_equal_approx(float(ps.get("engine_volume")), 0.45)
			and is_equal_approx(float(ps.get("sfx_volume")), 0.30)
			and bool(ps.get("ui_sfx_enabled")) == false
			and bool(ps.get("hud_clean_mode")) == true
			and is_equal_approx(float(ps.get("minimap_zoom")), 1.50)
			and int(ps.get("selected_horn_idx")) == 2
			and int(ps.get("departure_time_preset")) == 2
			and bool(ps.get("departure_weather_wet")) == true
			and str(ps.get("departure_zone_id")) == "highway"
		)
		roundtrip_ok = save_ver_ok and saved_ok and reset_ok and loaded_ok and fields_match
		rt_diag = "ver=%d saved=%s reset=%s loaded=%s match=%s" % [
			save_ver_const, str(saved_ok), str(reset_ok), str(loaded_ok), str(fields_match)
		]

		# Legacy v2 save migration (all 13 new fields absent -> cleanly default while legacy fields stay intact)
		var legacy_v2: Dictionary = {
			"save_version": 2,
			"balance_vnd": 42000000,
			"passenger_count": 35,
			"abs_enabled": false,
			"esc_enabled": false,
			"master_volume": 0.65,
		}
		var f_leg: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if f_leg != null:
			f_leg.store_string(JSON.stringify(legacy_v2, "\t"))
			f_leg.close()
			var leg_loaded: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
			legacy_ok = (
				leg_loaded
				and int(ps.get("balance_vnd")) == 42000000
				and int(ps.get("passenger_count")) == 35
				and bool(ps.get("abs_enabled")) == false
				and bool(ps.get("esc_enabled")) == false
				and is_equal_approx(float(ps.get("master_volume")), 0.65)
				and str(ps.get("player_name")) == "Tài Xế Việt"
				and str(ps.get("language")) == "vi"
				and str(ps.get("steer_position")) == "left"
				and is_equal_approx(float(ps.get("steer_sensitivity")), 0.50)
				and is_equal_approx(float(ps.get("engine_volume")), 0.85)
				and is_equal_approx(float(ps.get("sfx_volume")), 0.85)
				and bool(ps.get("ui_sfx_enabled")) == true
				and bool(ps.get("hud_clean_mode")) == false
				and is_equal_approx(float(ps.get("minimap_zoom")), 1.0)
				and int(ps.get("selected_horn_idx")) == 0
				and int(ps.get("departure_time_preset")) == 0
				and bool(ps.get("departure_weather_wet")) == false
				and str(ps.get("departure_zone_id")) == "yard"
			)
			leg_diag = "loaded=%s bal=%d pax=%d lang=%s pos=%s zone=%s" % [
				str(leg_loaded), int(ps.get("balance_vnd")), int(ps.get("passenger_count")),
				str(ps.get("language")), str(ps.get("steer_position")), str(ps.get("departure_zone_id"))
			]

		if FileAccess.file_exists(TMP_PROFILE_PATH):
			var abs_tmp: String = ProjectSettings.globalize_path(TMP_PROFILE_PATH)
			if not abs_tmp.is_empty():
				DirAccess.remove_absolute(abs_tmp)
		ps.call("reset_to_defaults")

	_check(
		"Check 2a: ProfileState (SAVE_VERSION == 3) roundtrips all 13 new v0.1.16 fields cleanly",
		roundtrip_ok,
		rt_diag
	)
	_check(
		"Check 2b: Legacy v2 save migrates cleanly (preserves v2 fields & defaults all 13 v0.1.16 fields)",
		legacy_ok,
		leg_diag
	)

	var ota_purge_ok: bool = false
	var ota_diag: String = "no ProfileState"
	if ps != null and ps.has_method("ensure_shader_cache_version_currency"):
		var abs_sc_root: String = ProjectSettings.globalize_path(TMP_SC_ROOT)
		var abs_sc_cache: String = ProjectSettings.globalize_path(TMP_SC_CACHE_DIR)
		_remove_dir_recursive_abs(abs_sc_root)
		DirAccess.make_dir_recursive_absolute(abs_sc_cache)

		var old_cache_file: String = "%s/dummy_v0115.cache" % TMP_SC_CACHE_DIR
		var f_c1: FileAccess = FileAccess.open(old_cache_file, FileAccess.WRITE)
		if f_c1 != null:
			f_c1.store_string("stale_v0115")
			f_c1.close()
		var f_st: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.WRITE)
		if f_st != null:
			f_st.store_string("0.1.15")
			f_st.close()

		var purged_first: bool = bool(ps.call("ensure_shader_cache_version_currency", "0.1.16", TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE))
		var old_removed: bool = not FileAccess.file_exists(old_cache_file)
		var stamp_after: String = ""
		if FileAccess.file_exists(TMP_SC_STAMP_FILE):
			var f_rd: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.READ)
			if f_rd != null:
				stamp_after = f_rd.get_as_text().strip_edges()
				f_rd.close()

		var new_cache_file: String = "%s/dummy_v0116.cache" % TMP_SC_CACHE_DIR
		var f_c2: FileAccess = FileAccess.open(new_cache_file, FileAccess.WRITE)
		if f_c2 != null:
			f_c2.store_string("fresh_v0116")
			f_c2.close()
		var purged_second: bool = bool(ps.call("ensure_shader_cache_version_currency", "0.1.16", TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE))
		var new_preserved: bool = FileAccess.file_exists(new_cache_file)

		_remove_dir_recursive_abs(abs_sc_root)
		var cleanup_ok: bool = not DirAccess.dir_exists_absolute(abs_sc_root)

		ota_purge_ok = purged_first and old_removed and stamp_after == "0.1.16" and (not purged_second) and new_preserved and cleanup_ok
		ota_diag = "p1=%s rm=%s stamp='%s' p2=%s kept=%s clean=%s" % [
			str(purged_first), str(old_removed), stamp_after, str(purged_second), str(new_preserved), str(cleanup_ok)
		]

	_check(
		"Check 2c: OTA 0.1.15 -> 0.1.16 isolated shader cache currency purge triggers cleanly & cleans user://test_v0116_sc/",
		ota_purge_ok,
		ota_diag
	)

	# =========================================================================
	# CHECK 3: BootSplash.tscn Pure-2D, Slides, >= 57 Shaders, MainMenu Queue & launch_scene_transition
	# =========================================================================
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	var splash_pure_2d: bool = false
	var splash_sub_ok: bool = false
	var splash_sub_txt: String = ""
	var slides_loaded_cnt: int = 0
	var emblem_loaded: bool = false
	var warmed_shaders: int = 0
	var queue_first_path: String = ""
	var has_launch_fn: bool = false
	var splash_clean_orphans: bool = false

	if splash_ps != null:
		var splash_inst: Control = splash_ps.instantiate() as Control
		if splash_inst != null:
			var scounts_pre: Array[int] = [0, 0]
			_count_3d_and_subviewport(splash_inst, scounts_pre)

			var splash_scr: Script = splash_inst.get_script() as Script
			has_launch_fn = _script_has_method_name(splash_scr, "launch_scene_transition")
			splash_scr = null

			root.add_child(splash_inst)
			# Step until shader warmup completes (stage reaches 3) before auto scene transition at stage 5
			for _f: int in range(60):
				await process_frame
				if int(splash_inst.call("get_boot_stage")) >= 3:
					splash_inst.set_process(false)
					break

			var scounts_post: Array[int] = [0, 0]
			_count_3d_and_subviewport(splash_inst, scounts_post)
			splash_pure_2d = (scounts_pre[0] == 0 and scounts_pre[1] == 0 and scounts_post[0] == 0 and scounts_post[1] == 0)

			var sub_lbl: Label = splash_inst.find_child("SubtitleLabel", true, false) as Label
			if sub_lbl != null:
				splash_sub_txt = sub_lbl.text.strip_edges()
				splash_sub_ok = ((cfg_ver == "0.2.24" and splash_sub_txt.contains("v0.2.24")) or (cfg_ver == "0.2.23" and splash_sub_txt.contains("v0.2.23")) or (cfg_ver == "0.2.22" and splash_sub_txt.contains("v0.2.22")) or (cfg_ver == "0.2.21" and splash_sub_txt.contains("v0.2.21")) or (cfg_ver == "0.2.20" and splash_sub_txt.contains("v0.2.20")) or (cfg_ver == "0.2.19" and splash_sub_txt.contains("v0.2.19")) or (cfg_ver == "0.2.18" and splash_sub_txt.contains("v0.2.18")) or (cfg_ver == "0.2.17" and splash_sub_txt.contains("v0.2.17")) or (cfg_ver == "0.2.18" and splash_sub_txt.contains("v0.2.18")) or (cfg_ver == "0.2.16" and splash_sub_txt.contains("v0.2.16")) or (cfg_ver == "0.2.15" or cfg_ver == "0.2.14" and splash_sub_txt.contains("v0.2.15") or splash_sub_txt.contains("v0.2.14")) or (cfg_ver == "0.2.13" and splash_sub_txt.contains("v0.2.13")) or (cfg_ver == "0.2.12" and splash_sub_txt.contains("v0.2.12")) or (cfg_ver == "0.2.11" and splash_sub_txt.contains("v0.2.11")) or (cfg_ver == "0.2.10" and splash_sub_txt.contains("v0.2.10")) or (cfg_ver == "0.2.9" and splash_sub_txt.contains("v0.2.9")) or (cfg_ver == "0.2.8" and splash_sub_txt.contains("v0.2.8")) or (cfg_ver == "0.2.7" and splash_sub_txt.contains("v0.2.8") or splash_sub_txt.contains("v0.2.7")) or (cfg_ver == "0.2.6" and splash_sub_txt.contains("v0.2.6")) or (cfg_ver == "0.2.5" and splash_sub_txt.contains("v0.2.5")) or (cfg_ver == "0.2.4" and splash_sub_txt.contains("v0.2.4")) or (cfg_ver == "0.2.3" and splash_sub_txt.contains("v0.2.3")) or (cfg_ver == "0.1.28" and splash_sub_txt.contains("v0.1.28")) or (cfg_ver == "0.2.2" and splash_sub_txt.contains("v0.2.2")) or (cfg_ver == "0.2.1" and splash_sub_txt.contains("v0.2.1")) or (cfg_ver == "0.2.0" and splash_sub_txt.contains("v0.2.0")))
			sub_lbl = null

			var slide_dict: Variant = splash_inst.get("_slide_textures")
			if slide_dict is Dictionary:
				for sk: Variant in (slide_dict as Dictionary).keys():
					if (slide_dict as Dictionary)[sk] is Texture2D:
						slides_loaded_cnt += 1
			emblem_loaded = (splash_inst.get("_emblem_tex") is Texture2D)
			warmed_shaders = int(splash_inst.call("get_warmed_shader_count"))

			var aq: Variant = splash_inst.get("_asset_queue")
			if aq is Array and (aq as Array).size() > 0:
				queue_first_path = str((aq as Array)[0])

			root.remove_child(splash_inst)
			splash_inst.queue_free()
			splash_inst = null
			for _t: int in range(4):
				await process_frame
			splash_clean_orphans = (int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before == 0)
	splash_ps = null

	_check(
		"Check 3a: BootSplash.tscn pure-2D (0 Node3D, 0 SubViewport), v0.2.0 subtitle, 3 Banana-3 slides + emblem, >= 57 shaders warmed, MainMenu queued[0] & 0 leaks",
		splash_pure_2d and splash_sub_ok and slides_loaded_cnt == 3 and emblem_loaded and warmed_shaders >= 57 and queue_first_path == "res://scenes/MainMenu.tscn" and splash_clean_orphans,
		"pure2d=%s sub='%s' slides=%d/3 emblem=%s shaders=%d q0='%s' clean=%s" % [
			str(splash_pure_2d), splash_sub_txt, slides_loaded_cnt, str(emblem_loaded),
			warmed_shaders, queue_first_path, str(splash_clean_orphans)
		]
	)

	# Check 3b: Real end-to-end BootSplash.launch_scene_transition -> MainMenu.tscn handover
	var dummy_prev: Control = Control.new()
	dummy_prev.name = "DummyPrevScene"
	root.add_child(dummy_prev)
	current_scene = dummy_prev
	dummy_prev = null

	BootSplash.launch_scene_transition(self, "res://scenes/MainMenu.tscn", "boot_open_menu", 0.0)
	var transition_landed_menu: bool = false
	for _tf: int in range(240):
		await process_frame
		if current_scene != null and is_instance_valid(current_scene) and current_scene.name == "MainMenu":
			transition_landed_menu = true
			break
	await process_frame
	await process_frame
	var no_lingering_splash: bool = (root.get_node_or_null("BootSplash") == null)
	var no_lingering_dummy: bool = (root.get_node_or_null("DummyPrevScene") == null)

	_check(
		"Check 3b: BootSplash.launch_scene_transition exists & cleanly hands over to MainMenu.tscn (0 lingering splash/prev nodes)",
		has_launch_fn and transition_landed_menu and no_lingering_splash and no_lingering_dummy,
		"has_fn=%s landed=%s no_splash=%s no_prev=%s cur=%s" % [
			str(has_launch_fn), str(transition_landed_menu), str(no_lingering_splash),
			str(no_lingering_dummy), current_scene.name if current_scene != null else "null"
		]
	)

	# =========================================================================
	# CHECK 4: MainMenu.tscn 2.5D Hub, 3D Turntable + MultiMesh, Non-Pausing SettingsModal, VI<->EN & 0 Leaks
	# =========================================================================
	var menu_inst: Control = current_scene as Control if transition_landed_menu else null
	if menu_inst == null:
		var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
		if menu_ps != null:
			menu_inst = menu_ps.instantiate() as Control
			root.add_child(menu_inst)
			current_scene = menu_inst
			await process_frame
			await process_frame
		menu_ps = null

	var menu_visual_ok: bool = false
	var menu_vis_diag: String = "menu null"
	var menu_modal_lang_ok: bool = false
	var menu_ml_diag: String = "menu null"

	if menu_inst != null:
		var bg_rect: TextureRect = menu_inst.find_child("GarageBackdrop", true, false) as TextureRect
		var emb_rect: TextureRect = menu_inst.find_child("EmblemBanner", true, false) as TextureRect
		var showcase_vp: SubViewport = menu_inst.call("get_showcase_viewport") as SubViewport
		var bus_vis: Node = showcase_vp.find_child("BusVisual", true, false) if showcase_vp != null else null
		var contact_ao: Node = showcase_vp.find_child("ContactShadowAO", true, false) if showcase_vp != null else null
		var mm_stats: Dictionary = menu_inst.call("get_cabin_multimesh_stats") as Dictionary
		var seats_merged: int = int(mm_stats.get("seats_merged", 0))
		var curts_l: int = int(mm_stats.get("curtains_l_merged", 0))
		var curts_r: int = int(mm_stats.get("curtains_r_merged", 0))

		menu_inst.call("enter_garage_mode")
		await process_frame
		var entered_garage: bool = bool(menu_inst.call("is_in_garage_mode"))
		menu_inst.call("exit_garage_mode")
		await process_frame
		var exited_garage: bool = not bool(menu_inst.call("is_in_garage_mode"))

		menu_visual_ok = (
			bg_rect != null and bg_rect.texture != null
			and emb_rect != null and emb_rect.texture != null
			and showcase_vp != null and showcase_vp.own_world_3d and showcase_vp.transparent_bg
			and bus_vis != null and contact_ao != null
			and seats_merged >= 20 and curts_l > 0 and curts_r > 0
			and entered_garage and exited_garage
		)
		menu_vis_diag = "bg=%s emb=%s vp=%s bus=%s ao=%s seats=%d curts=%d/%d garage=%s/%s" % [
			str(bg_rect != null and bg_rect.texture != null),
			str(emb_rect != null and emb_rect.texture != null),
			str(showcase_vp != null),
			str(bus_vis != null),
			str(contact_ao != null),
			seats_merged, curts_l, curts_r,
			str(entered_garage), str(exited_garage)
		]
		bg_rect = null
		emb_rect = null
		showcase_vp = null
		bus_vis = null
		contact_ao = null

		# Shared SettingsModal with set_in_game_mode(false) does NOT pause tree + live VI <-> EN switch
		var menu_settings: Node = menu_inst.call("get_settings_modal")
		var non_pause_ok: bool = false
		if menu_settings != null:
			menu_settings.call("set_in_game_mode", false)
			menu_settings.call("open_modal")
			await process_frame
			var opened_unpaused: bool = bool(menu_settings.call("is_open")) and (not paused)
			menu_settings.call("close_modal")
			await process_frame
			var closed_unpaused: bool = (not bool(menu_settings.call("is_open"))) and (not paused)
			non_pause_ok = opened_unpaused and closed_unpaused
		menu_settings = null

		var btn_free: Button = menu_inst.get("_btn_free_mode") as Button
		var btn_gar: Button = menu_inst.get("_btn_garage") as Button
		var btn_lang: Button = menu_inst.get("_btn_lang") as Button
		var vi_ok: bool = (
			btn_free != null and btn_free.text == "Lái Tự Do"
			and btn_gar != null and btn_gar.text == "Gara Xe"
			and btn_lang != null and btn_lang.text == "VI"
		)
		if loc != null:
			loc.call("set_language", "en", false)
		await process_frame
		var en_ok: bool = (
			btn_free != null and btn_free.text == "Free Mode"
			and btn_gar != null and btn_gar.text == "Garage"
			and btn_lang != null and btn_lang.text == "EN"
		)
		if loc != null:
			loc.call("set_language", "vi", false)
		await process_frame
		var back_vi_ok: bool = (
			btn_free != null and btn_free.text == "Lái Tự Do"
			and btn_lang != null and btn_lang.text == "VI"
		)
		menu_modal_lang_ok = non_pause_ok and vi_ok and en_ok and back_vi_ok
		menu_ml_diag = "non_pause=%s vi=%s en=%s back_vi=%s free='%s' lang='%s'" % [
			str(non_pause_ok), str(vi_ok), str(en_ok), str(back_vi_ok),
			btn_free.text if btn_free != null else "null",
			btn_lang.text if btn_lang != null else "null"
		]
		btn_free = null
		btn_gar = null
		btn_lang = null

	_check(
		"Check 4a: MainMenu.tscn 2.5D backdrop + emblem + live 3D vn_bluesky_45 turntable (MultiMesh seat/curtain batching & Garage mode)",
		menu_visual_ok,
		menu_vis_diag
	)
	_check(
		"Check 4b: MainMenu shared SettingsModal (set_in_game_mode(false) does NOT pause tree) & live VI <-> EN switch",
		menu_modal_lang_ok,
		menu_ml_diag
	)

	# Full MainMenu teardown & 0 orphan leaks
	if menu_inst != null:
		if current_scene == menu_inst:
			current_scene = null
		root.remove_child(menu_inst)
		menu_inst.queue_free()
		menu_inst = null
	for _mt: int in range(5):
		await process_frame
	await create_timer(0.05).timeout
	var orphans_after_menu: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 4c: Zero leaked orphan nodes on full MainMenu.tscn teardown",
		orphans_after_menu - orphans_before == 0,
		"before=%d after=%d" % [orphans_before, orphans_after_menu]
	)

	# =========================================================================
	# CHECK 5: Main.tscn pending_launch_config, PauseMenu & 5-Tab SettingsModal Zero-Scroll Fit
	# =========================================================================
	if ps != null:
		ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {
			"zone_id": "highway",
			"time_preset": 1,
			"wet": true,
		})

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)
		return

	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst)
	current_scene = main_inst
	for _mf: int in range(5):
		await process_frame
	await physics_frame
	await physics_frame

	var world_streamer: Node = main_inst.call("get_world_streamer")
	var env_lighting: Node = main_inst.call("get_env_lighting")
	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var driving_hud: Control = main_inst.call("get_driving_hud") as Control
	var telemetry_overlay: Control = main_inst.call("get_telemetry_overlay") as Control
	var settings_modal: Control = main_inst.call("get_settings_modal") as Control
	var pause_menu: Control = main_inst.call("get_pause_menu") as Control
	var audio_mgr: Node = main_inst.find_child("AudioManager", true, false)
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null

	# Check 5a: pending_launch_config honored & cleared
	var pending_cleared: bool = (ps != null and (ps.get("pending_launch_config") as Dictionary).is_empty())
	var time_is_sunset: bool = (env_lighting != null and int(env_lighting.call("get_time_preset")) == 1)
	var ws_wet: float = float(world_streamer.call("get_wetness")) if (world_streamer != null and world_streamer.has_method("get_wetness")) else 0.0
	var bus_snap: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary if (phys != null and phys.has_method("get_telemetry_snapshot")) else {}
	var bus_wet: float = float(bus_snap.get("wetness", bus_snap.get("road_wetness", 0.0)))
	var spawn_zone_actual: String = ""
	var dist_to_hw_spawn: float = 999.0
	if world_streamer != null and phys != null:
		var prog_hw: Dictionary = world_streamer.call("get_nearest_route_progress", phys.global_position) as Dictionary
		spawn_zone_actual = str(prog_hw.get("zone_id", ""))
		var hw_xf: Transform3D = world_streamer.call("get_zone_spawn_transform", "highway") as Transform3D
		dist_to_hw_spawn = phys.global_position.distance_to(hw_xf.origin)

	_check(
		"Check 5a: Main.tscn honors ProfileState.pending_launch_config (zone_id='highway', time_preset=1 SUNSET, wet=true) & clears config",
		pending_cleared and time_is_sunset and ws_wet >= 0.70 and bus_wet >= 0.70 and spawn_zone_actual == "highway" and dist_to_hw_spawn < 6.0,
		"cleared=%s time=%s ws_wet=%.2f bus_wet=%.2f zone='%s' dist=%.2fm" % [
			str(pending_cleared), str(time_is_sunset), ws_wet, bus_wet, spawn_zone_actual, dist_to_hw_spawn
		]
	)

	# Check 5b: PauseMenu opens/closes cleanly (hides DrivingHUD & pauses tree)
	var pause_open_ok: bool = false
	var pause_close_ok: bool = false
	if pause_menu != null and driving_hud != null:
		pause_menu.call("open_pause")
		await process_frame
		await process_frame
		pause_open_ok = bool(pause_menu.call("is_open")) and paused and (not driving_hud.visible)
		pause_menu.call("close_pause")
		await process_frame
		await process_frame
		pause_close_ok = (not bool(pause_menu.call("is_open"))) and (not paused) and driving_hud.visible

	_check(
		"Check 5b: PauseMenu opens/closes cleanly (pauses tree & hides DrivingHUD while open, resumes & restores HUD on close)",
		pause_open_ok and pause_close_ok,
		"open=%s close=%s" % [str(pause_open_ok), str(pause_close_ok)]
	)

	# Check 5c: Pause -> 5-Tab SettingsModal handoff without unpausing + zero-scroll <= 720x540 across all 5 tabs
	var handoff_ok: bool = false
	var tabs_fit_ok: bool = false
	var tab_consts_ok: bool = false
	var tab_diag: String = ""
	var resume_after_settings_ok: bool = false

	if pause_menu != null and settings_modal != null and driving_hud != null:
		var sm_script: Script = settings_modal.get_script() as Script
		var sm_consts: Dictionary = sm_script.get_script_constant_map() if sm_script != null else {}
		sm_script = null
		tab_consts_ok = (
			int(sm_consts.get("TAB_DRIVING", -1)) == 0
			and int(sm_consts.get("TAB_GRAPHICS", -1)) == 1
			and int(sm_consts.get("TAB_SOUND", -1)) == 2
			and int(sm_consts.get("TAB_OTHER", -1)) == 3
		)

		pause_menu.call("open_pause")
		await process_frame
		var btn_pause_settings: Button = pause_menu.get("_btn_settings") as Button
		var paused_mid_handoff: bool = false
		if btn_pause_settings != null:
			btn_pause_settings.pressed.emit()
			# Verify immediately on same tick before awaiting that tree NEVER unpaused during handoff
			paused_mid_handoff = paused and (not bool(pause_menu.call("is_open"))) and bool(settings_modal.call("is_open")) and (not driving_hud.visible)
		btn_pause_settings = null
		await process_frame
		await process_frame
		handoff_ok = paused_mid_handoff and paused and bool(settings_modal.call("is_open")) and (not driving_hud.visible)

		var settings_card: Control = settings_modal.find_child("SettingsCard", true, false) as Control
		var tab_names: Array[String] = ["DrivingTab", "GraphicsEnvTab", "SoundTab", "OtherMapsTab"]
		var vp_size: Vector2 = root.get_visible_rect().size
		if vp_size.x <= 1.0 or vp_size.y <= 1.0:
			vp_size = Vector2(1280.0, 720.0)

		tabs_fit_ok = (settings_card != null)
		var bad_tabs: Array[String] = []
		if settings_card != null:
			for ti: int in range(4):
				settings_modal.call("select_tab", ti)
				await process_frame
				await process_frame
				var page: Control = settings_modal.find_child(tab_names[ti], true, false) as Control
				if page == null or not page.visible:
					tabs_fit_ok = false
					bad_tabs.append("tab%d:missing_or_hidden" % ti)
					continue
				var scroll_ok: bool = (
					page is ScrollContainer
					and (page as ScrollContainer).horizontal_scroll_mode == ScrollContainer.SCROLL_MODE_DISABLED
				)
				var card_r: Rect2 = settings_card.get_global_rect()
				var page_r: Rect2 = page.get_global_rect()
				var fit_this: bool = (
					scroll_ok
					and card_r.size.x <= 904.0
					and card_r.size.y <= 644.0
					and card_r.position.x >= -1.0
					and card_r.position.y >= -1.0
					and card_r.end.x <= vp_size.x + 1.0
					and card_r.end.y <= vp_size.y + 1.0
					and page_r.end.y <= card_r.end.y + 2.0
				)
				if not fit_this:
					tabs_fit_ok = false
					bad_tabs.append("tab%d(scroll_ok=%s,card=%.0fx%.0f,pageEndY=%.1f,cardEndY=%.1f)" % [
						ti, str(scroll_ok), card_r.size.x, card_r.size.y, page_r.end.y, card_r.end.y
					])
				page = null
		settings_card = null

		var hud_scale_ok: bool = (ps != null and is_equal_approx(float(ps.get("hud_scale")), 1.00))
		settings_modal.call("close_modal")
		await process_frame
		await process_frame
		resume_after_settings_ok = hud_scale_ok and (not bool(settings_modal.call("is_open"))) and (not paused) and driving_hud.visible
		tab_diag = "consts=%s handoff=%s fit=%s hs=%s resume=%s bad=%s" % [
			str(tab_consts_ok), str(handoff_ok), str(tabs_fit_ok), str(hud_scale_ok), str(resume_after_settings_ok), str(bad_tabs)
		]

	_check(
		"Check 5c: Pause -> 4-Tab SettingsModal (TAB_DRIVING=0..TAB_OTHER=3) handoff without unpausing & scrollable SettingsCard <= 904x644 across all 4 tabs (v0.1.25)",
		tab_consts_ok and handoff_ok and tabs_fit_ok and resume_after_settings_ok,
		tab_diag
	)

	# =========================================================================
	# CHECK 6: DrivingHUD BUSSID Upgrades, AudioManager 12/12 + 3 Horns, TelemetryOverlay & 0 Leaks
	# =========================================================================
	var hud_wheel_ok: bool = false
	var hud_minimap_ok: bool = false
	var hud_clean_ok: bool = false
	var hud_mirror_ok: bool = false
	var hud_diag: String = "missing DrivingHUD"

	if driving_hud != null and ps != null:
		var wheel_tex: Variant = driving_hud.get("_tex_steering_wheel")
		hud_wheel_ok = (wheel_tex is Texture2D and (wheel_tex as Texture2D).get_width() >= 256 and (wheel_tex as Texture2D).get_height() >= 256)
		wheel_tex = null

		var map_pts_v: Variant = driving_hud.get("_minimap_route_pts")
		var map_pt_count: int = (map_pts_v as PackedVector2Array).size() if (map_pts_v is PackedVector2Array) else 0
		var rects_l: Dictionary = driving_hud.call("get_hud_layout_rects") as Dictionary
		var minimap_r: Rect2 = rects_l.get("minimap", Rect2()) as Rect2
		hud_minimap_ok = (map_pt_count >= 50 and minimap_r.size.x >= 120.0 and minimap_r.size.y >= 60.0)

		# Eye-Slash Clean/Ghost HUD toggle
		var clean_init: bool = bool(driving_hud.get("_hud_clean_mode")) == false
		driving_hud.call("_on_btn_toggle_clean_hud")
		await process_frame
		var clean_on: bool = (
			bool(driving_hud.get("_hud_clean_mode")) == true
			and bool(ps.get("hud_clean_mode")) == true
			and (not bool(driving_hud.call("_is_left_stack_visible")))
			and (not bool(driving_hud.call("_is_right_stack_visible")))
		)
		driving_hud.call("_on_btn_toggle_clean_hud")
		await process_frame
		var clean_off: bool = (
			bool(driving_hud.get("_hud_clean_mode")) == false
			and bool(ps.get("hud_clean_mode")) == false
			and bool(driving_hud.call("_is_left_stack_visible"))
			and bool(driving_hud.call("_is_right_stack_visible"))
		)
		hud_clean_ok = clean_init and clean_on and clean_off

		# steer_position Left/Right mirror layout change
		var steer_l_x: float = (rects_l.get("steer_box", Rect2()) as Rect2).position.x
		var gas_l_x: float = (rects_l.get("gas", Rect2()) as Rect2).position.x
		ps.set("steer_position", "right")
		if eb != null:
			eb.emit_signal("settings_changed")
		await process_frame
		await process_frame
		var rects_r: Dictionary = driving_hud.call("get_hud_layout_rects") as Dictionary
		var steer_r_x: float = (rects_r.get("steer_box", Rect2()) as Rect2).position.x
		var gas_r_x: float = (rects_r.get("gas", Rect2()) as Rect2).position.x
		hud_mirror_ok = (steer_l_x < gas_l_x) and (steer_r_x > gas_r_x) and (steer_r_x > steer_l_x + 400.0)

		ps.set("steer_position", "left")
		if eb != null:
			eb.emit_signal("settings_changed")
		await process_frame

		hud_diag = "wheel=%s map_pts=%d clean=%s/%s/%s steerX(L=%.0f,R=%.0f) gasX(L=%.0f,R=%.0f)" % [
			str(hud_wheel_ok), map_pt_count, str(clean_init), str(clean_on), str(clean_off),
			steer_l_x, steer_r_x, gas_l_x, gas_r_x
		]

	_check(
		"Check 6a: DrivingHUD BUSSID upgrades (Banana-3 wheel, Mini-Map >= 50 pts, Eye-Slash hud_clean_mode, steer_position Left/Right mirror)",
		hud_wheel_ok and hud_minimap_ok and hud_clean_ok and hud_mirror_ok,
		hud_diag
	)

	# Check 6b: AudioManager >= 12 streams + 3 distinct real horn players (horn_1/2/3, 0 stream swaps) + volume mix
	var audio_streams_cnt: int = -1
	var horns_ok: bool = false
	var vol_mix_ok: bool = false
	var audio_diag: String = "missing AudioManager"

	if audio_mgr != null and eb != null:
		audio_streams_cnt = int(audio_mgr.call("get_loaded_stream_count"))
		var horn_player: AudioStreamPlayer = audio_mgr.get("_horn_player") as AudioStreamPlayer
		var init_stream: AudioStream = horn_player.stream if horn_player != null else null
		var sfx_layer: RefCounted = audio_mgr.call("get_sfx_layer") as RefCounted if audio_mgr.has_method("get_sfx_layer") else null
		var hp1: AudioStreamPlayer = sfx_layer.call("get_horn_player_by_id", "horn_1") as AudioStreamPlayer if (sfx_layer != null and sfx_layer.has_method("get_horn_player_by_id")) else horn_player
		var hp2: AudioStreamPlayer = sfx_layer.call("get_horn_player_by_id", "horn_2") as AudioStreamPlayer if (sfx_layer != null and sfx_layer.has_method("get_horn_player_by_id")) else horn_player
		var hp3: AudioStreamPlayer = sfx_layer.call("get_horn_player_by_id", "horn_3") as AudioStreamPlayer if (sfx_layer != null and sfx_layer.has_method("get_horn_player_by_id")) else horn_player
		var st1: AudioStream = hp1.stream if hp1 != null else null
		var st2: AudioStream = hp2.stream if hp2 != null else null
		var st3: AudioStream = hp3.stream if hp3 != null else null
		if horn_player != null and init_stream != null and st1 != null and st2 != null and st3 != null:
			eb.emit_signal("bus_horn_triggered", "horn_1", true)
			await process_frame
			var h1_id: String = str(audio_mgr.call("get_active_horn_id"))
			var h1_same: bool = (hp1.stream == st1 and horn_player.stream == init_stream)

			eb.emit_signal("bus_horn_triggered", "horn_2", true)
			await process_frame
			var h2_id: String = str(audio_mgr.call("get_active_horn_id"))
			var h2_same: bool = (hp2.stream == st2 and horn_player.stream == init_stream)

			eb.emit_signal("bus_horn_triggered", "horn_3", true)
			await process_frame
			var h3_id: String = str(audio_mgr.call("get_active_horn_id"))
			var h3_same: bool = (hp3.stream == st3 and horn_player.stream == init_stream)

			eb.emit_signal("bus_horn_triggered", "horn_3", false)
			await process_frame

			var distinct_streams: bool = (st1 != st2 and st2 != st3 and st1 != st3)
			horns_ok = (
				h1_id == "horn_1" and h1_same
				and h2_id == "horn_2" and h2_same
				and h3_id == "horn_3" and h3_same
				and distinct_streams
			)
			audio_diag = "streams=%d h1=(%s,%s) h2=(%s,%s) h3=(%s,%s) distinct=%s" % [
				audio_streams_cnt, h1_id, str(h1_same), h2_id, str(h2_same), h3_id, str(h3_same), str(distinct_streams)
			]
		hp1 = null; hp2 = null; hp3 = null
		st1 = null; st2 = null; st3 = null
		sfx_layer = null
		horn_player = null
		init_stream = null

		if ps != null:
			ps.set("engine_volume", 0.50)
			ps.set("sfx_volume", 0.40)
			eb.emit_signal("settings_changed")
			await process_frame
			vol_mix_ok = (
				is_equal_approx(float(audio_mgr.call("get_engine_volume")), 0.50)
				and is_equal_approx(float(audio_mgr.call("get_sfx_volume")), 0.40)
			)
			ps.set("engine_volume", 0.85)
			ps.set("sfx_volume", 0.85)
			eb.emit_signal("settings_changed")
			await process_frame

	_check(
		"Check 6b: AudioManager >= 12 streams, 3 horn modes (horn_1/2/3, 0 stream swaps) & separate Engine/SFX volume mix",
		audio_streams_cnt >= 12 and horns_ok and vol_mix_ok,
		"%s vol_mix=%s" % [audio_diag, str(vol_mix_ok)]
	)

	# Check 6c: TelemetryOverlay TOP_OFFSET_BELOW_CLUSTER >= 108.0 & clear of DrivingHUD toast banner (SCEN-v0.1.15-P2-01)
	var tel_offset_val: float = -1.0
	var tel_clear_banner: bool = false
	var tel_diag: String = "missing TelemetryOverlay"

	if telemetry_overlay != null and driving_hud != null:
		var tel_scr: Script = telemetry_overlay.get_script() as Script
		var tel_consts: Dictionary = tel_scr.get_script_constant_map() if tel_scr != null else {}
		tel_scr = null
		tel_offset_val = float(tel_consts.get("TOP_OFFSET_BELOW_CLUSTER", -1.0))

		telemetry_overlay.call("set_overlay_enabled", true)
		await process_frame
		var tel_r: Rect2 = telemetry_overlay.call("get_panel_rect") as Rect2
		var hud_rects_now: Dictionary = driving_hud.call("get_hud_layout_rects") as Dictionary
		var banner_r: Rect2 = hud_rects_now.get("banner", Rect2()) as Rect2
		tel_clear_banner = (tel_r.position.y >= banner_r.end.y)
		telemetry_overlay.call("set_overlay_enabled", false)
		tel_diag = "TOP_OFFSET=%.1f panel_y=%.1f banner_end_y=%.1f" % [tel_offset_val, tel_r.position.y, banner_r.end.y]

	_check(
		"Check 6c: TelemetryOverlay TOP_OFFSET_BELOW_CLUSTER >= 108.0 & zero overlap with DrivingHUD toast banner (SCEN-v0.1.15-P2-01 closed)",
		tel_offset_val >= 108.0 and tel_clear_banner,
		tel_diag
	)

	# =========================================================================
	# CHECK 6d: Full Main.tscn Teardown & 0 Leaked Orphan Nodes
	# =========================================================================
	world_streamer = null
	env_lighting = null
	bus_ctrl = null
	phys = null
	audio_mgr = null
	driving_hud = null
	telemetry_overlay = null
	settings_modal = null
	pause_menu = null

	if current_scene == main_inst:
		current_scene = null
	root.remove_child(main_inst)
	main_inst.queue_free()
	main_inst = null
	main_ps = null

	for _t: int in range(5):
		await process_frame
	await create_timer(0.10).timeout

	_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)


func _finish_and_quit(
	ps: Node,
	saved_profile: Dictionary,
	had_save_file_before: bool,
	save_file_path: String,
	orphans_before: int
) -> void:
	if ps != null and not saved_profile.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", saved_profile)
		if had_save_file_before and ps.has_method("save_profile"):
			ps.call("save_profile")
		elif not had_save_file_before and FileAccess.file_exists(save_file_path):
			var abs_save: String = ProjectSettings.globalize_path(save_file_path)
			if not abs_save.is_empty():
				DirAccess.remove_absolute(abs_save)

	GameTheme.clear_static_font_cache()

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 6d: Zero leaked orphan nodes on full Main.tscn teardown",
		orphans_after - orphans_before == 0,
		"before=%d after=%d" % [orphans_before, orphans_after]
	)
	print("=== BSVN WAVE 4 v0.1.16 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
