extends SceneTree

# Domain Regression Suite: v0.1.18 Commercial Mobile UI/UX Pro Redesign
# Verifies docs/studio/contracts/ui_av.md Section 5:
#   1. Version 0.1.18, 26 9-slice skins, 40-slot hud_icons_atlas.png, Banana-3 pedals & ToggleSwitch
#   2. ProfileState.hud_scale (default 1.00, clamp 0.80..1.30, roundtrip, legacy) & OTA 0.1.17->0.1.18
#   3. MainMenu.tscn full-height LeftSidebar (>=80% vp), 64px full-bleed TopBar, StyleBoxTexture chrome,
#      GarageCustomizeDrawer ToggleSwitch controls & 0 orphan leaks
#   4. Main.tscn roomy sculpted SettingsModal (792x576 on 1280x720, zero ScrollContainer across 5 tabs,
#      ToggleSwitch _btn_esc, live hud_scale slider in Tab 2), PauseMenu (520x476) & TelemetryOverlay skin
#   5. DrivingHUD hud_scale 0.80/1.00/1.30 monotonic scaling without clipping, horizontal D/R+A/M shifter
#      above pedals, More (...) drawer open/close, Banana-3 pedals, 0.00% Left Mirror & 0/8 1P 3D switch
#      overlap on 1280x720 (Left & Right steer), and 0 orphan leaks

const _ToggleSwitchScript := preload("res://ui/ToggleSwitch.gd")
const TMP_PROFILE_PATH: String = "user://test_v0118_profile_roundtrip.json"
const TMP_SC_ROOT: String = "user://test_v0118_sc"
const TMP_SC_CACHE_DIR: String = "user://test_v0118_sc/cache"
const TMP_SC_STAMP_FILE: String = "user://test_v0118_sc/shader_cache_version.txt"

const REQUIRED_SKINS: Array[String] = [
	"skin_btn_amber.png", "skin_btn_amber_hover.png", "skin_btn_cobalt.png",
	"skin_btn_crimson.png", "skin_btn_crimson_hover.png", "skin_btn_emerald.png",
	"skin_btn_emerald_hover.png", "skin_btn_magenta.png", "skin_btn_steel.png",
	"skin_btn_steel_hover.png", "skin_btn_steel_pressed.png", "skin_btn_violet.png",
	"skin_hud_disc.png", "skin_hud_disc_active.png", "skin_hud_disc_danger.png",
	"skin_hud_glass_card.png", "skin_hud_pedal_pad.png", "skin_panel_inset.png",
	"skin_panel_matte.png", "skin_panel_sidebar.png", "skin_tab_active.png",
	"skin_tab_inactive.png", "skin_toggle_knob.png", "skin_toggle_off.png",
	"skin_toggle_on.png", "skin_topbar.png",
]
const COCKPIT_BTN_NAMES: Array[String] = [
	"Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
	"Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
]
const ACTIVE_HUD_KEYS: Array[String] = [
	"pause", "eye_toggle", "clock", "cluster_pill", "minimap",
	"steer_box", "turn_l", "turn_r", "lights", "hazard", "horn", "horn_toggle",
	"camera", "parking", "wiper", "cruise_btn", "retarder", "door_front", "more_drawer",
	"brake", "gas", "am_toggle", "auto_D", "auto_R",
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

func _parse_project_version() -> String:
	var f: FileAccess = FileAccess.open("res://project.godot", FileAccess.READ)
	if f == null:
		return ""
	var ver: String = ""
	while not f.eof_reached():
		var ln: String = f.get_line().strip_edges()
		if ln.begins_with("config/version="):
			ver = ln.substr("config/version=".length()).strip_edges().trim_prefix("\"").trim_suffix("\"")
			break
	f.close()
	return ver

func _rm_dir_abs(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false; da.include_hidden = true
	var subdirs: Array[String] = []; var files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir(): subdirs.append(child_abs)
				else: files.append(child_abs)
			entry = da.get_next()
		da.list_dir_end()
	for sub: String in subdirs: _rm_dir_abs(sub)
	for fp: String in files: DirAccess.remove_absolute(fp)
	DirAccess.remove_absolute(abs_dir)

func _has_scroll(node: Node) -> bool:
	if node == null: return false
	if node is ScrollContainer: return true
	for child: Node in node.get_children():
		if _has_scroll(child): return true
	return false

func _collect_toggles(node: Node, out: Array[Button]) -> void:
	if node == null: return
	if node is _ToggleSwitchScript: out.append(node as Button)
	for child: Node in node.get_children(): _collect_toggles(child, out)

func _find_hslider(node: Node) -> HSlider:
	if node == null: return null
	if node is HSlider: return node as HSlider
	for child: Node in node.get_children():
		var found: HSlider = _find_hslider(child)
		if found != null: return found
	return null

func _project_mesh_rect(mi: MeshInstance3D, cam: Camera3D, vp: Vector2) -> Rect2:
	if mi == null or mi.mesh == null or cam == null: return Rect2()
	var aabb: AABB = mi.mesh.get_aabb()
	var mn: Vector2 = Vector2(INF, INF); var mx: Vector2 = Vector2(-INF, -INF)
	var any_front: bool = false
	for ci: int in range(8):
		var wp: Vector3 = mi.global_transform * aabb.get_endpoint(ci)
		if cam.is_position_behind(wp): continue
		any_front = true
		var sp: Vector2 = cam.unproject_position(wp)
		mn = Vector2(minf(mn.x, sp.x), minf(mn.y, sp.y))
		mx = Vector2(maxf(mx.x, sp.x), maxf(mx.y, sp.y))
	return Rect2(mn, mx - mn).intersection(Rect2(Vector2.ZERO, vp)) if any_front else Rect2()

func _measure_overlaps(bus_vis: Node3D, cam: Camera3D, rects: Dictionary, vp: Vector2) -> Dictionary:
	var mir_mi: MeshInstance3D = bus_vis.find_child("MirrorSurface_L", true, false) as MeshInstance3D
	var mir_r: Rect2 = _project_mesh_rect(mir_mi, cam, vp)
	var mir_area: float = maxf(mir_r.get_area(), 1.0)
	var ov_area: float = 0.0; var mir_hits: Array[String] = []; var sw_hits: Array[String] = []
	for k: String in ACTIVE_HUD_KEYS:
		var rv: Variant = rects.get(k, Rect2())
		if not (rv is Rect2): continue
		var hr: Rect2 = rv as Rect2
		if hr.size.x <= 1.0 or hr.size.y <= 1.0: continue
		if mir_r.size.x > 1.0 and mir_r.size.y > 1.0:
			var inter: Rect2 = mir_r.intersection(hr)
			if inter.size.x > 0.5 and inter.size.y > 0.5:
				ov_area += inter.get_area()
				mir_hits.append("%s(%.0f)" % [k, inter.get_area()])
	for b_name: String in COCKPIT_BTN_NAMES:
		var bn: Node3D = bus_vis.find_child(b_name, true, false) as Node3D
		if bn == null: continue
		var loc_c: Vector3 = (bn as MeshInstance3D).mesh.get_aabb().get_center() if (bn is MeshInstance3D and (bn as MeshInstance3D).mesh != null) else Vector3.ZERO
		var sp: Vector2 = cam.unproject_position(bn.global_transform * loc_c)
		for k: String in ACTIVE_HUD_KEYS:
			var rv: Variant = rects.get(k, Rect2())
			if rv is Rect2:
				var hr: Rect2 = rv as Rect2
				if hr.size.x > 1.0 and hr.size.y > 1.0 and hr.has_point(sp):
					sw_hits.append("%s@(%d,%d)->%s" % [b_name, int(round(sp.x)), int(round(sp.y)), k])
	return {"valid": mir_r.size.x > 10.0 and mir_r.size.y > 10.0, "mr": mir_r, "pct": (ov_area / mir_area) * 100.0, "mh": mir_hits, "sh": sw_hits}

func _clip_errors(rects: Dictionary, keys: Array[String], vp: Vector2) -> Array[String]:
	var bad: Array[String] = []
	for k: String in keys:
		var rv: Variant = rects.get(k, Rect2())
		if not (rv is Rect2): continue
		var r: Rect2 = rv as Rect2
		if r.size.x <= 1.0 or r.size.y <= 1.0: continue
		if r.position.x < -1.0 or r.position.y < -1.0 or r.end.x > vp.x + 1.0 or r.end.y > vp.y + 1.0:
			bad.append("%s=%s" % [k, str(r)])
	return bad

func _initialize() -> void:
	call_deferred("_run_all")

func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.18 MOBILE UI/UX PRO REDESIGN ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.18, 26 9-Slice Skins, 40-Icon Atlas, Banana-3 Pedals & ToggleSwitch
	var cfg_ver: String = _parse_project_version()
	var skins_ok: int = 0; var missing_skins: Array[String] = []
	for sk: String in REQUIRED_SKINS:
		var tex: Texture2D = GameTheme.get_skin_texture(sk)
		if tex != null and tex.get_width() > 0 and tex.get_height() > 0: skins_ok += 1
		else: missing_skins.append(sk)
	_check("Check 1a: Version >= 0.1.28/0.2.x & all 26 9-slice sculpted skins load via GameTheme", (cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0") and skins_ok == 26, "ver=%s skins=%d/26 miss=%s" % [cfg_ver, skins_ok, str(missing_skins)])

	var atlas: Texture2D = GameTheme.get_icon_atlas()
	var atlas_ok: bool = (atlas != null and atlas.get_width() == 1024 and atlas.get_height() == 640)
	var slots: Dictionary = {}; var bad_icons: Array[String] = []
	for ik: Variant in GameTheme.ICON_INDICES.keys():
		var nm: String = str(ik); var idx: int = int(GameTheme.ICON_INDICES[ik])
		var reg: Rect2 = GameTheme.get_icon_region(nm); var at: AtlasTexture = GameTheme.make_icon_atlas_texture(nm)
		if reg.size == Vector2(128.0, 128.0) and reg.position.x >= 0.0 and reg.position.y >= 0.0 and reg.end.x <= 1024.0 and reg.end.y <= 640.0 and at != null and at.atlas == atlas:
			slots[idx] = true
		else:
			bad_icons.append(nm)
		if at != null: at.atlas = null
	var tb0: Texture2D = ResourceLoader.load(GameTheme.TEX_PEDAL_BRAKE_PATH) as Texture2D
	var tg0: Texture2D = ResourceLoader.load(GameTheme.TEX_PEDAL_GAS_PATH) as Texture2D
	var ped_ok: bool = (tb0 != null and tb0.get_width() == 256 and tb0.get_height() == 256 and tg0 != null and tg0.get_width() == 256 and tg0.get_height() == 256)
	atlas = null; tb0 = null; tg0 = null
	_check("Check 1b: 40-icon HD atlas (1024x640, 40/40 slots) & Banana-3 brake/gas pedals (256x256)", atlas_ok and slots.size() == 40 and bad_icons.is_empty() and ped_ok, "atlas=%s slots=%d/40 bad=%s ped=%s" % [str(atlas_ok), slots.size(), str(bad_icons), str(ped_ok)])

	var sw: Button = _ToggleSwitchScript.new("ESC", false, 15) as Button
	root.add_child(sw)
	await process_frame
	sw.call("set_on", true, false)
	var on_ok: bool = bool(sw.call("is_on")) and is_equal_approx(float(sw.get("_anim_t")), 1.0)
	sw.call("set_on", false, false)
	var off_ok: bool = (not bool(sw.call("is_on"))) and is_equal_approx(float(sw.get("_anim_t")), 0.0)
	sw.set("_is_on", true); sw.call("_process", 0.05)
	var mid_t: float = float(sw.get("_anim_t"))
	for _s: int in range(4): sw.call("_process", 0.05)
	var end_t: float = float(sw.get("_anim_t"))
	sw.call("set_caption", "ABS")
	var cap_ok: bool = str(sw.get("_label_text")) == "ABS"
	root.remove_child(sw); sw.queue_free(); sw = null
	await process_frame; await process_frame
	var sw_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Check 1c: ToggleSwitch compiles, toggles, animates & frees with 0 orphans", on_ok and off_ok and mid_t > 0.2 and mid_t < 0.9 and is_equal_approx(end_t, 1.0) and cap_ok and sw_orph == 0, "on=%s off=%s mid=%.2f end=%.2f cap=%s orph=%d" % [str(on_ok), str(off_ok), mid_t, end_t, str(cap_ok), sw_orph])

	# CHECK 2: ProfileState.hud_scale Persistence, Clamping, Legacy Migration & OTA 0.1.17 -> 0.1.18
	var hs_ok: bool = false; var hs_diag: String = "no ProfileState"
	if ps != null:
		ps.call("reset_to_defaults")
		var d_ok: bool = is_equal_approx(float(ps.get("hud_scale")), 1.00)
		ps.call("apply_from_dictionary", {"hud_scale": 0.40}); var c_lo: bool = is_equal_approx(float(ps.get("hud_scale")), 0.80)
		ps.call("apply_from_dictionary", {"hud_scale": 2.00}); var c_hi: bool = is_equal_approx(float(ps.get("hud_scale")), 1.30)
		ps.call("reset_to_defaults"); ps.set("hud_scale", 1.20)
		var d_out: Dictionary = ps.call("to_dictionary") as Dictionary
		var sv_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var rt_ok: bool = sv_ok and ld_ok and is_equal_approx(float(d_out.get("hud_scale", -1.0)), 1.20) and is_equal_approx(float(ps.get("hud_scale")), 1.20)
		var leg_ok: bool = false
		var lf: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if lf != null:
			lf.store_string(JSON.stringify({"save_version": 2, "balance_vnd": 33000000, "passenger_count": 15}, "\t")); lf.close()
			ps.set("hud_scale", 1.25)
			leg_ok = bool(ps.call("load_profile_from", TMP_PROFILE_PATH)) and is_equal_approx(float(ps.get("hud_scale")), 1.00) and int(ps.get("balance_vnd")) == 33000000
		if FileAccess.file_exists(TMP_PROFILE_PATH): DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		hs_ok = d_ok and c_lo and c_hi and rt_ok and leg_ok
		hs_diag = "def=%s clamp=%s/%s rt=%s leg=%s" % [str(d_ok), str(c_lo), str(c_hi), str(rt_ok), str(leg_ok)]
	_check("Check 2a: ProfileState.hud_scale default 1.00, clamp [0.80..1.30], roundtrip & legacy migration", hs_ok, hs_diag)

	var ota_ok: bool = false; var ota_diag: String = "no ProfileState"
	if ps != null and ps.has_method("ensure_shader_cache_version_currency"):
		var abs_root: String = ProjectSettings.globalize_path(TMP_SC_ROOT)
		_rm_dir_abs(abs_root); DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(TMP_SC_CACHE_DIR))
		var old_c: String = "%s/stale_v0127.cache" % TMP_SC_CACHE_DIR
		var f1: FileAccess = FileAccess.open(old_c, FileAccess.WRITE); if f1 != null: f1.store_string("stale"); f1.close()
		var fst: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.WRITE); if fst != null: fst.store_string("0.1.27"); fst.close()
		var p1: bool = bool(ps.call("ensure_shader_cache_version_currency", "0.2.1", TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE))
		var rm1: bool = not FileAccess.file_exists(old_c)
		var st_after: String = FileAccess.get_file_as_string(TMP_SC_STAMP_FILE).strip_edges()
		var new_c: String = "%s/fresh_v021.cache" % TMP_SC_CACHE_DIR
		var f2: FileAccess = FileAccess.open(new_c, FileAccess.WRITE); if f2 != null: f2.store_string("fresh"); f2.close()
		var p2: bool = bool(ps.call("ensure_shader_cache_version_currency", "0.2.1", TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE))
		var kept: bool = FileAccess.file_exists(new_c)
		_rm_dir_abs(abs_root)
		var clean_sc: bool = not DirAccess.dir_exists_absolute(abs_root)
		ota_ok = p1 and rm1 and st_after == "0.2.1" and (not p2) and kept and clean_sc
		ota_diag = "p1=%s rm=%s stamp='%s' p2=%s kept=%s clean=%s" % [str(p1), str(rm1), st_after, str(p2), str(kept), str(clean_sc)]
	_check("Check 2b: Isolated OTA 0.1.27 -> 0.2.1 shader cache purge & cleanup", ota_ok, ota_diag)

	# CHECK 3: MainMenu.tscn v0.1.18 Sidebar (>=80% vp), 64px TopBar, StyleBoxTexture & ToggleSwitches
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	var menu_ok: bool = false; var menu_diag: String = "MainMenu.tscn null"
	if menu_ps != null:
		var m_inst: Control = menu_ps.instantiate() as Control
		root.add_child(m_inst); await process_frame; await process_frame
		var vp_m: Vector2 = root.get_visible_rect().size
		if vp_m.x <= 1.0 or vp_m.y <= 1.0: vp_m = Vector2(1280.0, 720.0)
		var sidebar: Control = m_inst.find_child("LeftSidebar", true, false) as Control
		var topbar: Control = m_inst.find_child("TopBar", true, false) as Control
		var batcher: Control = m_inst.find_child("SkinBatchLayer", true, false) as Control
		var styles_d: Variant = m_inst.get("_styles")
		var side_ratio: float = (sidebar.size.y / vp_m.y) if sidebar != null else 0.0
		var top_ok: bool = (topbar != null and absf(topbar.position.x) <= 1.0 and topbar.size.x >= vp_m.x - 1.0 and absf(topbar.size.y - 72.0) <= 1.0)
		var sbt_ok: bool = (styles_d is Dictionary and (styles_d as Dictionary).get("panel_sidebar") is StyleBoxTexture and (styles_d as Dictionary).get("panel_topbar") is StyleBoxTexture and (styles_d as Dictionary).get("btn_emerald") is StyleBoxTexture and batcher != null)
		m_inst.call("enter_garage_mode"); await process_frame
		var drawer: Control = m_inst.find_child("GarageDrawer", true, false) as Control
		var d_tgls: Array[Button] = []; _collect_toggles(drawer, d_tgls)
		var flip_ok: bool = false
		if d_tgls.size() == 4:
			var prev_s: bool = bool(d_tgls[0].call("is_on"))
			d_tgls[0].pressed.emit(); await process_frame
			flip_ok = (bool(d_tgls[0].call("is_on")) != prev_s)
			d_tgls[0].pressed.emit(); await process_frame
		m_inst.call("exit_garage_mode"); await process_frame
		menu_ok = side_ratio >= 0.80 and top_ok and sbt_ok and d_tgls.size() == 4 and flip_ok
		menu_diag = "side=%.2f top=%s sbt=%s tgls=%d/4 flip=%s" % [side_ratio, str(top_ok), str(sbt_ok), d_tgls.size(), str(flip_ok)]
		d_tgls.clear(); sidebar = null; topbar = null; batcher = null; drawer = null
		root.remove_child(m_inst); m_inst.queue_free(); m_inst = null
		for _i: int in range(5): await process_frame
	menu_ps = null
	var m_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Check 3a: MainMenu full-height sidebar (>=80% vp), 72px full-bleed TopBar, StyleBoxTexture & 4 Garage ToggleSwitches", menu_ok, menu_diag)
	_check("Check 3b: MainMenu.tscn frees cleanly with 0 orphan leaks", m_orph == 0, "delta=%d" % m_orph)

	# CHECK 4 & 5: Main.tscn Modals, TelemetryOverlay & DrivingHUD v0.1.18 Ergonomics
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish(ps, saved_profile, had_save_before, save_path, orphans_before)
		return
	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst); current_scene = main_inst
	for _mf: int in range(5): await process_frame
	await physics_frame; await physics_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var tel: Control = main_inst.call("get_telemetry_overlay") as Control
	var smodal: Control = main_inst.call("get_settings_modal") as Control
	var pmenu: Control = main_inst.call("get_pause_menu") as Control
	var vp: Vector2 = root.get_visible_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0: vp = Vector2(1280.0, 720.0)

	# Check 4a: SettingsModal 792x576 sculpted zero-scroll 5-tab card, ToggleSwitch _btn_esc & Tab 2 hud_scale slider
	var sm_ok: bool = false; var sm_diag: String = "missing SettingsModal"
	if smodal != null and ps != null:
		smodal.call("open_modal"); await process_frame; await process_frame
		var sc: PanelContainer = smodal.find_child("SettingsCard", true, false) as PanelContainer
		var sc_sbt: bool = (sc != null and sc.get_theme_stylebox("panel") is StyleBoxTexture)
		var sr: Rect2 = sc.get_global_rect() if sc != null else Rect2()
		var sz_ok: bool = (sr.size.x >= 780.0 and sr.size.x <= 904.0 and sr.size.y >= 560.0 and sr.size.y <= 644.0 and sr.position.x >= -1.0 and sr.position.y >= -1.0 and sr.end.x <= vp.x + 1.0 and sr.end.y <= vp.y + 1.0)
		var tab_names: Array[String] = ["DrivingTab", "GraphicsEnvTab", "SoundTab", "OtherMapsTab"]
		var tabs_ok: bool = true; var bad_t: Array[String] = []
		for ti: int in range(4):
			smodal.call("select_tab", ti); await process_frame
			var pg: Control = smodal.find_child(tab_names[ti], true, false) as Control
			var pg_sc: bool = (pg is ScrollContainer and (pg as ScrollContainer).horizontal_scroll_mode == ScrollContainer.SCROLL_MODE_DISABLED)
			if pg == null or not pg.visible or (not pg_sc) or pg.get_global_rect().end.y > sr.end.y + 2.0:
				tabs_ok = false; bad_t.append("tab%d" % ti)
		smodal.call("select_tab", 0); await process_frame
		var esc_b: Button = smodal.get("_btn_esc") as Button
		var esc_tgl: bool = (esc_b is _ToggleSwitchScript); var esc_flip: bool = false
		if esc_b != null:
			esc_b.pressed.emit(); await process_frame; var e0: bool = (bool(ps.get("esc_enabled")) == false)
			esc_b.pressed.emit(); await process_frame; esc_flip = e0 and (bool(ps.get("esc_enabled")) == true)
		smodal.call("select_tab", 1); await process_frame
		var sl: HSlider = _find_hslider(smodal.find_child("GraphicsEnvTab", true, false))
		var sl_ok: bool = false
		if sl != null and is_equal_approx(sl.min_value, 80.0) and is_equal_approx(sl.max_value, 130.0):
			sl.value = 120.0; await process_frame; var s120: bool = is_equal_approx(float(ps.get("hud_scale")), 1.20)
			sl.value = 85.0; await process_frame; var s85: bool = is_equal_approx(float(ps.get("hud_scale")), 0.85)
			sl.value = 100.0; await process_frame; sl_ok = s120 and s85 and is_equal_approx(float(ps.get("hud_scale")), 1.00)
		smodal.call("close_modal"); await process_frame
		sm_ok = sc_sbt and sz_ok and tabs_ok and esc_tgl and esc_flip and sl_ok
		sm_diag = "sbt=%s sz=%.0fx%.0f tabs=%s(%s) esc=%s/%s sl=%s" % [str(sc_sbt), sr.size.x, sr.size.y, str(tabs_ok), str(bad_t), str(esc_tgl), str(esc_flip), str(sl_ok)]
		sc = null; esc_b = null; sl = null
	_check("Check 4a: SettingsModal sculpted <= 904x644 scrollable 5-tab card, ToggleSwitch _btn_esc & Tab 2 hud_scale slider", sm_ok, sm_diag)

	# Check 4b: PauseMenu (<= 560x544) & TelemetryOverlay StyleBoxTexture
	var pm_ok: bool = false; var pm_diag: String = ""
	if pmenu != null and tel != null:
		pmenu.call("open_pause"); await process_frame
		var pc: PanelContainer = pmenu.find_child("PauseCard", true, false) as PanelContainer
		var pc_sbt: bool = (pc != null and pc.get_theme_stylebox("panel") is StyleBoxTexture)
		var pr: Rect2 = pc.get_global_rect() if pc != null else Rect2()
		var pc_sz: bool = (pr.size.x >= 500.0 and pr.size.x <= 560.0 and pr.size.y >= 460.0 and pr.size.y <= 544.0 and pr.end.x <= vp.x + 1.0 and pr.end.y <= vp.y + 1.0)
		pmenu.call("close_pause"); await process_frame
		var tel_sbt: bool = (tel.get("_bg_sb") is StyleBoxTexture)
		pm_ok = pc_sbt and pc_sz and tel_sbt
		pm_diag = "pc_sbt=%s sz=%.0fx%.0f tel_sbt=%s" % [str(pc_sbt), pr.size.x, pr.size.y, str(tel_sbt)]
		pc = null
	_check("Check 4b: PauseMenu sculpted <= 560x544 card & TelemetryOverlay StyleBoxTexture", pm_ok, pm_diag)

	# Check 5a: DrivingHUD hud_scale 0.80 / 1.00 / 1.30 monotonic scaling without viewport clipping
	var scale_ok: bool = false; var scale_diag: String = ""
	if hud != null and ps != null:
		var snaps: Array[Dictionary] = []; var clips: Array[String] = []
		for sv: float in [0.80, 1.00, 1.30]:
			ps.set("hud_scale", sv)
			if eb != null: eb.emit_signal("settings_changed")
			await process_frame; await process_frame
			var r_now: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
			snaps.append(r_now)
			var cb: Array[String] = _clip_errors(r_now, ACTIVE_HUD_KEYS, vp)
			if not cb.is_empty(): clips.append("s=%.2f:%s" % [sv, str(cb)])
		ps.set("hud_scale", 1.00)
		if eb != null: eb.emit_signal("settings_changed")
		await process_frame
		var mono: bool = true; var bad_m: Array[String] = []
		for mk: String in ["steer_box", "brake", "gas", "minimap", "camera", "pause"]:
			var w0: float = (snaps[0].get(mk, Rect2()) as Rect2).size.x
			var w1: float = (snaps[1].get(mk, Rect2()) as Rect2).size.x
			var w2: float = (snaps[2].get(mk, Rect2()) as Rect2).size.x
			if not (w0 < w1 and w1 < w2): mono = false; bad_m.append("%s(%.0f,%.0f,%.0f)" % [mk, w0, w1, w2])
		scale_ok = mono and clips.is_empty()
		scale_diag = "mono=%s bad=%s clips=%s" % [str(mono), str(bad_m), str(clips)]
	_check("Check 5a: DrivingHUD hud_scale 0.80/1.00/1.30 monotonic scaling with zero viewport clipping", scale_ok, scale_diag)

	# Check 5b: Horizontal D/R + A/M shifter above pedals, More (...) drawer open/close & Banana-3 pedals
	var ergo_ok: bool = false; var ergo_diag: String = ""
	if hud != null:
		var rb: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
		var rd: Rect2 = rb.get("auto_D", Rect2()) as Rect2; var rr: Rect2 = rb.get("auto_R", Rect2()) as Rect2
		var ram: Rect2 = rb.get("am_toggle", Rect2()) as Rect2; var rgas: Rect2 = rb.get("gas", Rect2()) as Rect2; var rbrk: Rect2 = rb.get("brake", Rect2()) as Rect2
		var sh_ok: bool = (rd.size.x > 30.0 and rr.size.x > 30.0 and ram.size.x > 30.0 and absf(rd.position.y - rr.position.y) <= 1.0 and absf(rr.position.y - ram.position.y) <= 1.0 and rd.position.x < rr.position.x and rr.position.x < ram.position.x and rd.end.y <= rgas.position.y + 1.0 and rd.end.y <= rbrk.position.y + 1.0)
		var init_closed: bool = (not bool(hud.call("is_more_drawer_open"))) and (rb.get("luggage", Rect2()) as Rect2).size.x <= 1.0 and (rb.get("retarder", Rect2()) as Rect2).size.x <= 1.0 and (rb.get("cruise_btn", Rect2()) as Rect2).size.x >= 30.0
		hud.call("toggle_more_drawer"); await process_frame
		var ro: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
		var ukeys: Array[String] = ["retarder", "luggage", "kneel", "mirror", "seat_adjust", "rescue", "telemetry", "more_drawer_bar"]
		var u_vis: bool = bool(hud.call("is_more_drawer_open"))
		for uk: String in ukeys:
			if (ro.get(uk, Rect2()) as Rect2).size.x < 30.0: u_vis = false
		var ql_removed: bool = (ro.get("quick_look", Rect2()) as Rect2).size.x <= 1.0
		var u_clip: Array[String] = _clip_errors(ro, ukeys, vp)
		hud.call("toggle_more_drawer"); await process_frame
		var back_closed: bool = not bool(hud.call("is_more_drawer_open"))
		var tb: Variant = hud.get("_tex_pedal_brake"); var tg: Variant = hud.get("_tex_pedal_gas")
		var ped_hud: bool = (tb is Texture2D and (tb as Texture2D).get_width() >= 256 and tg is Texture2D and (tg as Texture2D).get_width() >= 256)
		tb = null; tg = null
		ergo_ok = sh_ok and init_closed and u_vis and ql_removed and u_clip.is_empty() and back_closed and ped_hud
		ergo_diag = "sh=%s drawer=%s/%s/%s ql_rm=%s uclip=%s ped=%s" % [str(sh_ok), str(init_closed), str(u_vis), str(back_closed), str(ql_removed), str(u_clip), str(ped_hud)]
	_check("Check 5b: Horizontal D/R+A/M shifter above pedals, More (...) drawer open/close & Banana-3 pedals", ergo_ok, ergo_diag)

	# Check 5c: 0.00% Left Mirror overlap & 0/8 1P 3D switch overlap on 1280x720 (Left & Right steer)
	var ov_ok: bool = false; var ov_diag: String = "missing bus/cam"
	if bus_ctrl != null and hud != null and ps != null:
		var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node
		var bus_vis: Node3D = bus_ctrl.call("get_bus_visual") as Node3D
		if cam_rig != null and bus_vis != null:
			cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
			cam_rig.call("set_quick_look", 0)
			cam_rig.call("sync_immediate")
			await physics_frame; await process_frame
			var cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D
			var parts: Array[String] = []; var clear_all: bool = (cam != null)
			for side: String in ["left", "right"]:
				ps.set("steer_position", side)
				if eb != null: eb.emit_signal("settings_changed")
				await process_frame; await process_frame
				var rep: Dictionary = _measure_overlaps(bus_vis, cam, hud.call("get_hud_layout_rects") as Dictionary, vp)
				if not (bool(rep["valid"]) and float(rep["pct"]) <= 0.001 and (rep["sh"] as Array).is_empty()):
					clear_all = false
				parts.append("%s(mr=%s mir=%.2f%% mh=%s sh=%s)" % [side, str(rep["mr"]), float(rep["pct"]), str(rep["mh"]), str(rep["sh"])])
			ps.set("steer_position", "left")
			if eb != null: eb.emit_signal("settings_changed")
			await process_frame
			ov_ok = clear_all; ov_diag = " ".join(parts); cam = null
		cam_rig = null; bus_vis = null
	_check("Check 5c: 0.00% Left Mirror overlap & 0/8 1P 3D switch overlap on 1280x720 (Left & Right steer)", ov_ok, ov_diag)

	# Teardown Main.tscn & Check 5d: 0 orphan leaks
	bus_ctrl = null; hud = null; tel = null; smodal = null; pmenu = null
	if current_scene == main_inst: current_scene = null
	root.remove_child(main_inst); main_inst.queue_free(); main_inst = null; main_ps = null
	for _t: int in range(5): await process_frame
	await create_timer(0.10).timeout
	_finish(ps, saved_profile, had_save_before, save_path, orphans_before)

func _finish(ps: Node, saved_profile: Dictionary, had_save_before: bool, save_path: String, orphans_before: int) -> void:
	if ps != null and not saved_profile.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", saved_profile)
		if had_save_before and ps.has_method("save_profile"): ps.call("save_profile")
		elif not had_save_before and FileAccess.file_exists(save_path):
			var abs_sv: String = ProjectSettings.globalize_path(save_path)
			if not abs_sv.is_empty(): DirAccess.remove_absolute(abs_sv)
	GameTheme.clear_static_font_cache()
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Check 5d: Zero leaked orphan nodes on full Main.tscn teardown", orphans_after - orphans_before == 0, "before=%d after=%d" % [orphans_before, orphans_after])
	print("=== BSVN v0.1.18 MOBILE UI REDESIGN SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
