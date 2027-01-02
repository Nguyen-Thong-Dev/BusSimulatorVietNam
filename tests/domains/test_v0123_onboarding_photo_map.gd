extends SceneTree

# Domain Regression Suite: v0.1.23 Wave 3 — Contextual Onboarding Hints, PauseMenu Pro
# (Trip Summary, Restart Trip, Return-to-Garage Confirmation, Full Photo Mode),
# Interactive Full-Screen Route Map & QCVN Speed Limit Sign / Alerts / Trip Odometer.

const TMP_PROFILE_PATH: String = "user://test_v0123_profile_rt.json"
const TMP_SHOT_PATH: String = "user://screenshots/test_v0123_capture.png"
const COCKPIT_BTN_NAMES: Array[String] = [
	"Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
	"Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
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
	if f == null: return ""
	var ver: String = ""
	while not f.eof_reached():
		var ln: String = f.get_line().strip_edges()
		if ln.begins_with("config/version="):
			ver = ln.substr("config/version=".length()).strip_edges().trim_prefix("\"").trim_suffix("\"")
			break
	f.close()
	return ver


func _count_subviewports(node: Node) -> int:
	if node == null: return 0
	var cnt: int = 1 if (node is SubViewport) else 0
	for c: Node in node.get_children():
		cnt += _count_subviewports(c)
	return cnt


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


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.23 ONBOARDING, PHOTO MODE, ROUTE MAP & QCVN SPEED SIGN ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var loc: Node = root.get_node_or_null("Localization")
	var gc: Node = root.get_node_or_null("GameConstants")

	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.23 (build 20) parity & rt00_test_corridor speed_limit_kmh + 5 POIs
	var cfg_ver: String = _parse_project_version()
	var sub_vi: String = str(loc.call("t", "app_subtitle_v0123")) if loc != null else ""
	var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v0123"))
		loc.call("set_language", "vi", false)
	var man_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://dlc_manifest.json"))
	var man_ver: String = str((man_v as Dictionary).get("base_version", "")) if man_v is Dictionary else ""
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48")) or (exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47")) or (exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"") and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46")) or (exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version=\"45\"") and exp_txt.contains("version/name=\"0.2.19\"") and exp_txt.contains("version/code=45")) or (exp_txt.contains("short_version=\"0.2.17\"") and exp_txt.contains("version=\"43\"") and exp_txt.contains("version/name=\"0.2.17\"") and exp_txt.contains("version/code=43")) or (exp_txt.contains("short_version=\"0.2.16\"") and exp_txt.contains("version=\"42\"") and exp_txt.contains("version/name=\"0.2.16\"") and exp_txt.contains("version/code=42")) or (exp_txt.contains("short_version=\"0.2.15\"") and exp_txt.contains("version=\"41\"") and exp_txt.contains("version/name=\"0.2.15\"") and exp_txt.contains("version/code=41")) or (exp_txt.contains("short_version=\"0.2.14\"") and exp_txt.contains("version=\"40\"") and exp_txt.contains("version/name=\"0.2.14\"") and exp_txt.contains("version/code=40")) or (exp_txt.contains("short_version=\"0.2.13\"") and exp_txt.contains("version=\"39\"") and exp_txt.contains("version/name=\"0.2.13\"") and exp_txt.contains("version/code=39")) or (exp_txt.contains("short_version=\"0.2.12\"") and exp_txt.contains("version=\"38\"") and exp_txt.contains("version/name=\"0.2.12\"") and exp_txt.contains("version/code=38")) or (exp_txt.contains("short_version=\"0.2.11\"") and exp_txt.contains("version=\"37\"") and exp_txt.contains("version/name=\"0.2.11\"") and exp_txt.contains("version/code=37")) or (exp_txt.contains("short_version=\"0.2.10\"") and exp_txt.contains("version=\"36\"") and exp_txt.contains("version/name=\"0.2.10\"") and exp_txt.contains("version/code=36")) or (exp_txt.contains("short_version=\"0.2.9\"") and exp_txt.contains("version=\"35\"") and exp_txt.contains("version/name=\"0.2.9\"") and exp_txt.contains("version/code=35")) or (exp_txt.contains("short_version=\"0.2.8\"") and exp_txt.contains("version=\"34\"") and exp_txt.contains("version/name=\"0.2.8\"") and exp_txt.contains("version/code=34")) or (exp_txt.contains("short_version=\"0.2.7\"") and exp_txt.contains("version=\"33\"") and exp_txt.contains("version/name=\"0.2.7\"") and exp_txt.contains("version/code=33")) or (exp_txt.contains("short_version=\"0.2.6\"") and exp_txt.contains("version=\"32\"") and exp_txt.contains("version/name=\"0.2.6\"") and exp_txt.contains("version/code=32")) or (exp_txt.contains("short_version=\"0.2.5\"") and exp_txt.contains("version=\"31\"") and exp_txt.contains("version/name=\"0.2.5\"") and exp_txt.contains("version/code=31")) or (exp_txt.contains("short_version=\"0.2.4\"") and exp_txt.contains("version=\"30\"") and exp_txt.contains("version/name=\"0.2.4\"") and exp_txt.contains("version/code=30")) or (exp_txt.contains("short_version=\"0.2.3\"") and exp_txt.contains("version=\"29\"") and exp_txt.contains("version/name=\"0.2.3\"") and exp_txt.contains("version/code=29")) or (exp_txt.contains("short_version=\"0.1.28\"") and exp_txt.contains("version=\"28\"") and exp_txt.contains("version/name=\"0.1.28\"") and exp_txt.contains("version/code=28")) or (exp_txt.contains("short_version=\"0.2.2\"") and exp_txt.contains("version=\"27\"") and exp_txt.contains("version/name=\"0.2.2\"") and exp_txt.contains("version/code=27")) or (exp_txt.contains("short_version=\"0.2.1\"") and exp_txt.contains("version=\"26\"") and exp_txt.contains("version/name=\"0.2.1\"") and exp_txt.contains("version/code=26")) or (exp_txt.contains("short_version=\"0.2.0\"") and exp_txt.contains("version=\"25\"") and exp_txt.contains("version/name=\"0.2.0\"") and exp_txt.contains("version/code=25")) or (exp_txt.contains("short_version=\"0.1.27\"") and exp_txt.contains("version=\"24\"") and exp_txt.contains("version/name=\"0.1.27\"") and exp_txt.contains("version/code=24")) or (exp_txt.contains("short_version=\"0.1.26\"") and exp_txt.contains("version=\"23\"") and exp_txt.contains("version/name=\"0.1.26\"") and exp_txt.contains("version/code=23")) or (exp_txt.contains("short_version=\"0.1.25\"") and exp_txt.contains("version=\"22\"") and exp_txt.contains("version/name=\"0.1.25\"") and exp_txt.contains("version/code=22")) or (exp_txt.contains("short_version=\"0.1.24\"") and exp_txt.contains("version=\"21\"") and exp_txt.contains("version/name=\"0.1.24\"") and exp_txt.contains("version/code=21")) or (exp_txt.contains("short_version=\"0.1.23\"") and exp_txt.contains("version=\"20\"") and exp_txt.contains("version/name=\"0.1.23\"") and exp_txt.contains("version/code=20"))
	var rt_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/routes/rt00_test_corridor.json"))
	var rt_ok: bool = false
	if rt_v is Dictionary:
		var rtd: Dictionary = rt_v as Dictionary
		var zs: Dictionary = rtd.get("zones", {}) as Dictionary
		var pois: Array = rtd.get("pois", []) as Array
		rt_ok = (
			int((zs.get("yard", {}) as Dictionary).get("speed_limit_kmh", 0)) == 30
			and int((zs.get("bumps", {}) as Dictionary).get("speed_limit_kmh", 0)) == 50
			and int((zs.get("mountain", {}) as Dictionary).get("speed_limit_kmh", 0)) == 50
			and int((zs.get("highway", {}) as Dictionary).get("speed_limit_kmh", 0)) == 80
			and pois.size() == 5
		)
	_check(
		"Check 1: Version >= 0.1.23 parity & rt00_test_corridor QCVN limits (30/50/50/80) + 5 POIs",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25" or cfg_ver == "0.1.24" or cfg_ver == "0.1.23") and sub_vi == "Xe Khách 45 Chỗ - v0.1.23" and sub_en.contains("0.1.23") and (man_ver == "0.2.28" or man_ver == "0.2.27" or man_ver == "0.2.26" or man_ver == "0.2.25" or man_ver == "0.2.24" or man_ver == "0.2.23" or man_ver == "0.2.22" or man_ver == "0.2.21" or man_ver == "0.2.20" or man_ver == "0.2.19" or man_ver == "0.2.18" or man_ver == "0.2.17" or man_ver == "0.2.16" or man_ver == "0.2.15" or man_ver == "0.2.14" or man_ver == "0.2.13" or man_ver == "0.2.12" or man_ver == "0.2.11" or man_ver == "0.2.10" or man_ver == "0.2.9" or man_ver == "0.2.8" or man_ver == "0.2.7" or man_ver == "0.2.6" or man_ver == "0.2.5" or man_ver == "0.2.4" or man_ver == "0.2.3" or man_ver == "0.1.28" or man_ver == "0.2.2" or man_ver == "0.2.1" or man_ver == "0.2.0" or man_ver == "0.1.27" or man_ver == "0.1.26" or man_ver == "0.1.25" or man_ver == "0.1.24" or man_ver == "0.1.23") and exp_ok and rt_ok,
		"ver=%s sub='%s' man=%s exp=%s rt=%s" % [cfg_ver, sub_vi, man_ver, str(exp_ok), str(rt_ok)]
	)

	# CHECK 2: ProfileState onboarding_hints_done roundtrip via ProfileSerializer, reset_settings_only & wipe_save
	var prof_ok: bool = false; var prof_diag: String = "no ps"
	if ps != null:
		ps.call("reset_to_defaults")
		var h0: bool = not bool(ps.call("is_onboarding_hint_done", "engine_start"))
		var completed_ev: Array[String] = []
		var on_comp: Callable = func(hid: String) -> void: completed_ev.append(hid)
		if eb != null: eb.connect("onboarding_hint_completed", on_comp)
		ps.call("mark_onboarding_hint_done", "engine_start", false)
		ps.call("mark_onboarding_hint_done", "mountain_retarder", false)
		if eb != null and eb.is_connected("onboarding_hint_completed", on_comp): eb.disconnect("onboarding_hint_completed", on_comp)
		var sv_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var cleared_ok: bool = not bool(ps.call("is_onboarding_hint_done", "engine_start"))
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var rt_h: bool = bool(ps.call("is_onboarding_hint_done", "engine_start")) and bool(ps.call("is_onboarding_hint_done", "mountain_retarder")) and not bool(ps.call("is_onboarding_hint_done", "recenter_tap"))
		ps.call("reset_settings_only")
		var keep_on_set_rst: bool = bool(ps.call("is_onboarding_hint_done", "engine_start"))
		var wipe_ok: bool = bool(ps.call("wipe_save_and_reset", TMP_PROFILE_PATH))
		var wipe_clr: bool = not bool(ps.call("is_onboarding_hint_done", "engine_start"))
		ps.call("apply_from_dictionary", {"save_version": 2, "balance_vnd": 30000000})
		var leg_ok: bool = (not bool(ps.call("is_onboarding_hint_done", "engine_start"))) and int(ps.get("balance_vnd")) == 30000000
		if FileAccess.file_exists(TMP_PROFILE_PATH): DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		prof_ok = h0 and completed_ev.size() == 2 and sv_ok and cleared_ok and ld_ok and rt_h and keep_on_set_rst and wipe_ok and wipe_clr and leg_ok
		prof_diag = "h0=%s ev=%d rt=%s keep=%s wipe=%s/%s leg=%s" % [str(h0), completed_ev.size(), str(rt_h), str(keep_on_set_rst), str(wipe_ok), str(wipe_clr), str(leg_ok)]
	_check("Check 2: ProfileState onboarding_hints_done roundtrip (ProfileSerializer), reset_settings preserve & wipe clear", prof_ok, prof_diag)

	# Boot Main.tscn for full live integration checks (Checks 3..12)
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst)
		await process_frame; await process_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var tel: Control = main_inst.call("get_telemetry_overlay") as Control if main_inst != null else null
	var pmenu: Control = main_inst.call("get_pause_menu") as Control if main_inst != null else null
	var photo: Control = main_inst.call("get_photo_mode") as Control if main_inst != null else null
	var rmap: Control = main_inst.call("get_full_route_map") as Control if main_inst != null else null

	# CHECK 3: HudOnboardingHints 5-hint progressive flow, auto-completion, dismiss & reactive gas-while-parked toast
	var ob_ok: bool = false; var ob_diag: String = "missing hud/onboarding"
	if hud != null and bus_ctrl != null and cam_rig != null:
		var ob: Control = hud.call("get_onboarding_hints") as Control
		if ob != null:
			ps.call("reset_onboarding_hints")
			await process_frame; await process_frame
			var h1: String = str(ob.call("get_active_hint_id"))
			var vis1: bool = bool(ob.call("is_hint_visible"))
			bus_ctrl.call("set_engine_running", true)
			bus_ctrl.call("set_parking_brake", true)
			bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.PARK)
			await process_frame; await process_frame
			var h2: String = str(ob.call("get_active_hint_id"))
			var done1: bool = bool(ps.call("is_onboarding_hint_done", "engine_start"))
			hud.call("notify_gas_while_immobile")
			var top_mod: Variant = hud.get("_top")
			var gas_toast_ok: bool = top_mod != null and float(top_mod.get("toast_timer")) > 0.5
			bus_ctrl.call("set_parking_brake", false)
			bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
			await process_frame; await process_frame
			var done2: bool = bool(ps.call("is_onboarding_hint_done", "release_park_shift_d"))
			# Mountain pass -> retarder hint -> engage R1 completes it
			if eb != null: eb.emit_signal("sandbox_teleport_requested", "mountain")
			await process_frame; await process_frame
			var h3: String = str(ob.call("get_active_hint_id"))
			bus_ctrl.call("set_retarder_level", 1)
			await process_frame; await process_frame
			var done3: bool = bool(ps.call("is_onboarding_hint_done", "mountain_retarder"))
			bus_ctrl.call("set_retarder_level", 0)
			if eb != null: eb.emit_signal("sandbox_teleport_requested", "yard")
			await process_frame
			# Recenter hint when off-center -> notify_view_recentered completes it
			cam_rig.call("apply_look_drag", Vector2(80.0, 0.0))
			await process_frame; await process_frame
			var h4: String = str(ob.call("get_active_hint_id"))
			hud.call("notify_view_recentered")
			cam_rig.call("recenter_look")
			await process_frame; await process_frame
			var done4: bool = bool(ps.call("is_onboarding_hint_done", "recenter_tap"))
			# 3D cockpit switch hint completes on EventBus.cockpit_button_pressed
			if eb != null: eb.emit_signal("cockpit_button_pressed", "headlights")
			await process_frame
			var done5: bool = bool(ps.call("is_onboarding_hint_done", "cockpit_3d_switches"))
			# Manual dismiss test
			ps.call("reset_onboarding_hints")
			bus_ctrl.call("stop_engine")
			await process_frame; await process_frame
			ob.call("dismiss_active_hint")
			await process_frame
			var dism_ok: bool = bool(ps.call("is_onboarding_hint_done", "engine_start"))
			hud.call("update_route_progress", {"zone_id": "yard", "s_m": 55.0, "total_length_m": 4536.85})
			ob_ok = (h1 == "engine_start" and vis1 and done1 and h2 == "release_park_shift_d" and gas_toast_ok and done2 and h3 == "mountain_retarder" and done3 and h4 == "recenter_tap" and done4 and done5 and dism_ok)
			ob_diag = "h1=%s/%s d1=%s h2=%s gt=%s d2=%s h3=%s d3=%s h4=%s d4=%s d5=%s dm=%s" % [h1, str(vis1), str(done1), h2, str(gas_toast_ok), str(done2), h3, str(done3), h4, str(done4), str(done5), str(dism_ok)]
		ob = null
	_check("Check 3: HudOnboardingHints 5-hint progressive flow, auto-completion, dismiss & immobile-gas reminder", ob_ok, ob_diag)

	# CHECK 4: TripSessionTracker distance/fuel/teleport-spike immunity & Main.restart_trip()
	var tr_ok: bool = false; var tr_diag: String = "missing main"
	if main_inst != null and bus_ctrl != null and phys != null:
		var tracker: RefCounted = main_inst.get("_trip_tracker") as RefCounted
		if tracker != null:
			tracker.call("reset_trip", "yard", Vector3.ZERO, 300.0, 1.0)
			tracker.call("step", 0.5, Vector3(0.0, 0.0, -10.0), 299.6, 0.92, true)
			tracker.call("step", 0.5, Vector3(0.0, 0.0, -20.0), 299.2, 0.92, true)
			tracker.call("step", 0.1, Vector3(500.0, 0.0, -500.0), 380.0, 1.0, true) # teleport spike + refuel jump must be ignored!
			tracker.call("record_violation", "overspeed")
			var sm: Dictionary = tracker.call("get_summary") as Dictionary
			var d_ok: bool = absf(float(sm.get("trip_distance_m", 0.0)) - 20.0) < 0.1
			var f_ok: bool = absf(float(sm.get("fuel_consumed_l", 0.0)) - 0.8) < 0.05
			var v_ok: bool = int(sm.get("violation_count", 0)) == 1 and int(sm.get("overspeed_count", 0)) == 1
			bus_ctrl.call("set_front_door_open", true)
			bus_ctrl.call("set_headlights", true)
			bus_ctrl.call("set_cabin_light_mode", 2)
			bus_ctrl.call("set_wiper_level", 2)
			main_inst.call("restart_trip")
			await process_frame; await process_frame
			var sm_after: Dictionary = main_inst.call("get_trip_summary") as Dictionary
			var doors_lights_reset: bool = (not bool(bus_ctrl.call("is_front_door_open"))) and (not bool(bus_ctrl.call("is_headlights_on"))) and int(bus_ctrl.call("get_cabin_light_mode")) == 0 and int(bus_ctrl.call("get_wiper_level")) == 0
			var rst_ok: bool = float(sm_after.get("trip_distance_m", 9.0)) < 0.5 and int(sm_after.get("violation_count", 9)) == 0 and (not bool(bus_ctrl.call("is_engine_running"))) and bool(phys.call("get_parking_brake")) and doors_lights_reset
			tr_ok = d_ok and f_ok and v_ok and rst_ok
			tr_diag = "dist=%.1f fuel=%.2f viol=%d rst=%s dl=%s" % [float(sm.get("trip_distance_m", -1.0)), float(sm.get("fuel_consumed_l", -1.0)), int(sm.get("violation_count", -1)), str(rst_ok), str(doors_lights_reset)]
		tracker = null
	_check("Check 4: TripSessionTracker distance/fuel/spike-immunity, violations & Main.restart_trip()", tr_ok, tr_diag)

	# CHECK 5: PauseMenu Pro (552x536, Trip Summary km/mi, Return-to-Garage Confirmation enclosed on 1280 & 1560)
	var pm_ok: bool = false; var pm_diag: String = "missing pmenu"
	if pmenu != null:
		pmenu.call("set_trip_summary", {"trip_distance_m": 2500.0, "fuel_consumed_l": 1.4, "integrity_ratio": 0.88, "violation_count": 2})
		pmenu.call("open_pause"); await process_frame; await process_frame
		var pcard: Control = pmenu.find_child("PauseCard", true, false) as Control
		var pr: Rect2 = pcard.get_global_rect() if pcard != null else Rect2()
		var sz_ok: bool = pr.size.x >= 548.0 and pr.size.x <= 560.0 and pr.size.y >= 532.0 and pr.size.y <= 544.0
		var trip_panel: Control = pmenu.find_child("TripSummaryPanel", true, false) as Control
		var btn_photo: Button = pmenu.get("_btn_photo_mode") as Button
		var btn_rst: Button = pmenu.get("_btn_restart") as Button
		var btn_gar: Button = pmenu.get("_btn_garage") as Button
		var ret_emitted: Array[bool] = [false]
		var on_ret: Callable = func() -> void: ret_emitted[0] = true
		pmenu.connect("return_to_garage_requested", on_ret)
		pmenu.call("open_return_confirm"); await process_frame; await process_frame
		var conf_open: bool = bool(pmenu.call("is_confirm_open"))
		var card_hidden: bool = pcard != null and not pcard.visible
		var vp_now: Vector2 = root.get_visible_rect().size
		var cr1: Rect2 = pmenu.call("get_confirm_card_rect") as Rect2
		var enc1: bool = Rect2(Vector2.ZERO, vp_now).encloses(cr1) and cr1.size.x >= 380.0 and cr1.size.y >= 180.0
		var no_premature_ret: bool = not ret_emitted[0]
		pmenu.call("close_confirm"); await process_frame
		var card_restored: bool = pcard != null and pcard.visible and not bool(pmenu.call("is_confirm_open"))
		pmenu.disconnect("return_to_garage_requested", on_ret)
		pmenu.call("close_pause"); await process_frame
		pm_ok = sz_ok and trip_panel != null and btn_photo != null and btn_rst != null and btn_gar != null and conf_open and card_hidden and enc1 and no_premature_ret and card_restored
		pm_diag = "sz=%.0fx%.0f trip=%s conf=%s hid=%s enc=%s(%s) rest=%s" % [pr.size.x, pr.size.y, str(trip_panel != null), str(conf_open), str(card_hidden), str(enc1), str(cr1), str(card_restored)]
		pcard = null; trip_panel = null; btn_photo = null; btn_rst = null; btn_gar = null
	_check("Check 5: PauseMenu Pro 552x536, Trip Summary, Photo/Restart buttons & enclosed ConfirmGarageDialog", pm_ok, pm_diag)

	# CHECK 6: Full Photo Mode (pauses physics, 0 extra SubViewports, 360 orbit anti-clip, time/wet/lights/hide UI/save guard)
	var ph_ok: bool = false; var ph_diag: String = "missing photo"
	if main_inst != null and photo != null and cam_rig != null and phys != null and env_l != null:
		var svp_before: int = _count_subviewports(main_inst)
		var prev_mode: int = int(cam_rig.call("get_camera_mode"))
		main_inst.call("open_photo_mode"); await process_frame; await process_frame
		var is_p_open: bool = bool(photo.call("is_open")) and paused and (not hud.visible)
		var svp_after: int = _count_subviewports(main_inst)
		photo.call("set_orbit_angles", 145.0, -8.0, 5.5, 0.7, 38.0)
		await process_frame
		var st1: Dictionary = photo.call("get_camera_state") as Dictionary
		var cpos: Vector3 = st1.get("camera_pos", Vector3.ZERO) as Vector3
		var bpos: Vector3 = st1.get("bus_pos", Vector3.ZERO) as Vector3
		var floor_ok: bool = cpos.y >= bpos.y + 0.44
		var loc_p: Vector3 = phys.global_transform.affine_inverse() * cpos
		var outside_hull: bool = not (absf(loc_p.x) < 1.32 and loc_p.y > -0.05 and loc_p.y < 3.65 and loc_p.z > -6.12 and loc_p.z < 6.22)
		env_l.call("set_hour_of_day", 17.5, false)
		env_l.call("flush_pending_sky_refresh")
		var sky_flushed: bool = not bool(env_l.get("_sky_refresh_pending"))
		photo.call("set_ui_hidden", true)
		var hid_ok: bool = bool(photo.call("is_ui_hidden"))
		photo.call("set_ui_hidden", false)
		var bad_path_rej: bool = not bool(photo.call("capture_photo_sync", "res://forbidden.png"))
		photo.call("close_photo_mode", false); await process_frame; await process_frame
		var restored_ok: bool = (not bool(photo.call("is_open"))) and (not paused) and int(cam_rig.call("get_camera_mode")) == prev_mode and hud.visible
		ph_ok = is_p_open and svp_after == svp_before and floor_ok and outside_hull and sky_flushed and hid_ok and bad_path_rej and restored_ok
		ph_diag = "open=%s svp=%d->%d floor=%s hull=%s sky=%s hid=%s rej=%s rest=%s" % [str(is_p_open), svp_before, svp_after, str(floor_ok), str(outside_hull), str(sky_flushed), str(hid_ok), str(bad_path_rej), str(restored_ok)]
	_check("Check 6: PhotoMode freezes physics, +0 SubViewports, anti-clip orbit/floor, sky flush, hide UI & clean restore", ph_ok, ph_diag)

	# CHECK 7: Interactive Full-Screen Route Map (Mini-Map tap signal, enclosed card, 5 POIs, pan/zoom, tap-to-pin -> MiniMap sync, no teleport)
	var mp_ok: bool = false; var mp_diag: String = "missing rmap"
	if rmap != null and hud != null and phys != null and eb != null:
		var pre_pos: Vector3 = phys.global_position
		eb.emit_signal("full_route_map_toggled", true)
		await process_frame; await process_frame
		var m_open: bool = bool(rmap.call("is_open")) and paused and (not hud.visible)
		var vp_m: Vector2 = root.get_visible_rect().size
		var m_card: Rect2 = rmap.call("get_card_rect") as Rect2
		var m_enc: bool = Rect2(Vector2.ZERO, vp_m).encloses(m_card) and m_card.size.x >= 600.0 and m_card.size.y >= 400.0
		var poi_cnt: int = int(rmap.call("get_poi_count"))
		rmap.call("set_zoom", 2.4)
		var z_ok: bool = absf(float(rmap.call("get_zoom")) - 2.4) < 0.05
		rmap.call("pan_by_screen_delta", Vector2(45.0, -30.0))
		var pan_ok: bool = (rmap.call("get_pan_offset") as Vector2).length() > 5.0
		var pinned: bool = bool(rmap.call("pin_waypoint_at_world", Vector2(138.75, -960.57)))
		await process_frame
		var wp_info: Dictionary = rmap.call("get_waypoint_info") as Dictionary
		var mm_mod: Variant = hud.get("_minimap")
		var mm_synced: bool = mm_mod != null and bool(mm_mod.get("waypoint_active"))
		var no_tp: bool = phys.global_position.distance_to(pre_pos) < 0.05
		rmap.call("clear_waypoint")
		await process_frame
		var mm_cleared: bool = mm_mod != null and (not bool(mm_mod.get("waypoint_active")))
		rmap.call("close_map"); await process_frame; await process_frame
		var m_closed: bool = (not bool(rmap.call("is_open"))) and (not paused) and hud.visible
		mp_ok = m_open and m_enc and poi_cnt == 5 and z_ok and pan_ok and pinned and bool(wp_info.get("active", false)) and float(wp_info.get("distance_m", 0.0)) > 50.0 and mm_synced and no_tp and mm_cleared and m_closed
		mp_diag = "open=%s enc=%s pois=%d z=%s pan=%s pin=%s sync=%s/%s notp=%s cls=%s" % [str(m_open), str(m_enc), poi_cnt, str(z_ok), str(pan_ok), str(pinned), str(mm_synced), str(mm_cleared), str(no_tp), str(m_closed)]
	_check("Check 7: Full-Screen Route Map open, 5 POIs, pan/zoom, tap-to-pin synced to MiniMap (no teleport) & close", mp_ok, mp_diag)

	# CHECK 8 & 9: QCVN Speed Limit Sign (30/50/50/80 & mph), Overspeed Violation (fines ON/OFF), Low-Fuel (<15%) & Heavy-Damage (<40%)
	var qcvn_ok: bool = false; var warn_ok: bool = false
	var qcvn_diag: String = "missing speed_sign"; var warn_diag: String = "missing speed_sign"
	if hud != null and eb != null and ps != null:
		var ss: RefCounted = hud.get("_speed_sign") as RefCounted
		if ss != null:
			var l_y: float = float(ss.call("get_limit_kmh_for_zone", "yard"))
			var l_b: float = float(ss.call("get_limit_kmh_for_zone", "bumps"))
			var l_m: float = float(ss.call("get_limit_kmh_for_zone", "mountain"))
			var l_h: float = float(ss.call("get_limit_kmh_for_zone", "highway"))
			ss.call("reset_trip_alerts")
			var ov_ev: Array[int] = [0]; var viol_ev: Array[int] = [0]
			var cb_ov: Callable = func(_s: float, _l: float, _z: String) -> void: ov_ev[0] += 1
			var cb_vl: Callable = func(_c: String, _f: int, _lb: String) -> void: viol_ev[0] += 1
			eb.connect("overspeed_warning_triggered", cb_ov); eb.connect("traffic_violation", cb_vl)
			ps.set("realism_traffic_fines", true); ps.set("speed_unit", "kmh")
			ss.call("update_state", 1.5, 42.0, "yard", 0.80, 1.0, hud)
			ss.call("update_state", 1.8, 42.0, "yard", 0.80, 1.0, hud) # >3.0s over 30+5 -> triggers overspeed + violation
			var ov_true: bool = bool(ss.get("is_overspeed"))
			ps.set("speed_unit", "mph")
			var mph_lim: int = int(ss.call("get_display_limit")) # 30 km/h -> 19 mph
			ss.call("set_trip_distance_m", 1609.344)
			var mi_txt: String = str(ss.call("format_trip_text"))
			ps.set("speed_unit", "kmh")
			var km_txt: String = str(ss.call("format_trip_text"))
			# Fines OFF suppresses traffic_violation
			ss.call("reset_trip_alerts")
			ps.set("realism_traffic_fines", false)
			ss.call("update_state", 3.5, 95.0, "highway", 0.80, 1.0, hud)
			var fines_suppressed: bool = (ov_ev[0] == 2 and viol_ev[0] == 1)
			eb.disconnect("overspeed_warning_triggered", cb_ov); eb.disconnect("traffic_violation", cb_vl)
			ps.set("realism_traffic_fines", true)
			qcvn_ok = is_equal_approx(l_y, 30.0) and is_equal_approx(l_b, 50.0) and is_equal_approx(l_m, 50.0) and is_equal_approx(l_h, 80.0) and ov_true and mph_lim == 19 and mi_txt == "1.0 mi" and km_txt == "1.6 km" and fines_suppressed
			qcvn_diag = "lim=%.0f/%.0f/%.0f/%.0f ov=%s mph=%d txt=%s/%s fines=%d/%d" % [l_y, l_b, l_m, l_h, str(ov_true), mph_lim, mi_txt, km_txt, ov_ev[0], viol_ev[0]]

			# Check 9: Low-fuel (<15%) & Heavy-damage (<40%) states
			ss.call("reset_trip_alerts")
			ss.call("update_state", 0.1, 10.0, "yard", 0.12, 0.35, hud)
			var lf_on: bool = bool(ss.get("low_fuel_active"))
			var hd_on: bool = bool(ss.get("heavy_damage_active"))
			var top_m: Variant = hud.get("_top")
			if top_m != null:
				top_m.set("fuel_liters", 0.12 * float(top_m.get("max_fuel_liters")))
				top_m.set("is_out_of_fuel", false)
			var top_lf: bool = top_m != null and bool(top_m.call("is_low_fuel_warning"))
			ss.call("update_state", 0.1, 10.0, "yard", 0.50, 0.90, hud)
			var cleared_w: bool = (not bool(ss.get("low_fuel_active"))) and (not bool(ss.get("heavy_damage_active")))
			warn_ok = lf_on and hd_on and top_lf and cleared_w
			warn_diag = "lf=%s hd=%s top_lf=%s clr=%s" % [str(lf_on), str(hd_on), str(top_lf), str(cleared_w)]
		ss = null
	_check("Check 8: QCVN Speed Limit Sign (30/50/50/80 & mph), Overspeed Alert, Violation fines toggle & Odometer", qcvn_ok, qcvn_diag)
	_check("Check 9: Low-Fuel (<15%) & Heavy-Damage (<40%) visual warning states & hysteresis reset", warn_ok, warn_diag)

	# CHECK 10: 12-Config Zero-Overlap Geometry Sweep (speed_sign, odometer, onboarding vs MirrorSurface_L, 8 3D switches, cluster, banner, Telemetry)
	var geo_ok: bool = true; var geo_errs: Array[String] = []
	if hud != null and bus_ctrl != null and cam_rig != null and tel != null:
		var bus_vis: Node3D = bus_ctrl.call("get_bus_visual") as Node3D
		cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
		cam_rig.call("sync_immediate"); await physics_frame; await process_frame
		var cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D
		var mir_l: MeshInstance3D = bus_vis.find_child("MirrorSurface_L", true, false) as MeshInstance3D if bus_vis != null else null
		var tel_r: Rect2 = tel.call("get_panel_rect") as Rect2
		var vp_12: Vector2 = root.get_visible_rect().size
		var mir_r: Rect2 = _project_mesh_rect(mir_l, cam, vp_12)
		var sw_rects: Array[Rect2] = []
		for bn: String in COCKPIT_BTN_NAMES:
			var bm: MeshInstance3D = bus_vis.find_child(bn, true, false) as MeshInstance3D if bus_vis != null else null
			var br: Rect2 = _project_mesh_rect(bm, cam, vp_12)
			if br.size.x > 1.0: sw_rects.append(br)
		var ob_c: Control = hud.call("get_onboarding_hints") as Control
		ps.call("reset_onboarding_hints"); bus_ctrl.call("stop_engine")
		for side: String in ["left", "right"]:
			for hs: float in [0.80, 1.00, 1.30]:
				ps.set("steer_position", side); ps.set("hud_scale", hs)
				if eb != null: eb.emit_signal("settings_changed")
				await process_frame; await process_frame
				var r: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
				var rs: Rect2 = r.get("speed_sign", Rect2()) as Rect2
				var ro: Rect2 = r.get("odometer", Rect2()) as Rect2
				var rc: Rect2 = r.get("cluster_pill", Rect2()) as Rect2
				var rb: Rect2 = r.get("banner", Rect2()) as Rect2
				var rob: Rect2 = ob_c.call("get_card_rect") as Rect2 if ob_c != null else Rect2()
				if rs.size.x < 38.0 or ro.size.x < 56.0: geo_ok = false; geo_errs.append("%s/%.2f small sign/odo" % [side, hs])
				if rs.intersects(rc) or ro.intersects(rc) or rs.intersects(rb) or ro.intersects(rb): geo_ok = false; geo_errs.append("%s/%.2f sign/cluster/banner ov" % [side, hs])
				if mir_r.size.x > 1.0 and (rs.intersects(mir_r) or ro.intersects(mir_r) or rob.intersects(mir_r)): geo_ok = false; geo_errs.append("%s/%.2f mirror ov" % [side, hs])
				if rb.size.y < 48.0 or rb.end.y > tel_r.position.y: geo_ok = false; geo_errs.append("%s/%.2f banner/tel" % [side, hs])
				for swr: Rect2 in sw_rects:
					if rs.intersects(swr) or ro.intersects(swr) or rob.intersects(swr): geo_ok = false; geo_errs.append("%s/%.2f switch ov" % [side, hs])
		ps.set("steer_position", "left"); ps.set("hud_scale", 1.00)
		if eb != null: eb.emit_signal("settings_changed")
		await process_frame
		bus_vis = null; cam = null; mir_l = null; ob_c = null
	_check("Check 10: Zero overlap of QCVN Speed Sign, Odometer & Onboarding Hint across Left/Right x hud_scale 0.80..1.30", geo_ok, "; ".join(geo_errs))

	# CHECK 11: Android Back priority cascade (PhotoMode hidden -> unhide -> close to Pause -> Confirm -> Close; FullRouteMap close)
	var bk_ok: bool = false; var bk_diag: String = "missing main"
	if main_inst != null and photo != null and pmenu != null and rmap != null:
		main_inst.call("open_photo_mode"); await process_frame
		photo.call("set_ui_hidden", true)
		main_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST); await process_frame
		var s1: bool = bool(photo.call("is_open")) and (not bool(photo.call("is_ui_hidden")))
		main_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST); await process_frame; await process_frame
		var s2: bool = (not bool(photo.call("is_open"))) and bool(pmenu.call("is_open"))
		pmenu.call("open_return_confirm"); await process_frame
		main_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST); await process_frame
		var s3: bool = bool(pmenu.call("is_open")) and (not bool(pmenu.call("is_confirm_open")))
		main_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST); await process_frame
		var s4: bool = (not bool(pmenu.call("is_open"))) and (not paused)
		# Verify FullRouteMap blocked while PauseMenu is open & EventBus signal does not double-emit
		pmenu.call("open_pause"); await process_frame
		main_inst.call("open_full_route_map"); await process_frame
		var map_blocked_by_pause: bool = (not bool(rmap.call("is_open"))) and bool(pmenu.call("is_open"))
		pmenu.call("close_pause"); await process_frame
		var map_emit_cnt: Array[int] = [0]
		var on_map_tog: Callable = func(op: bool) -> void:
			if op: map_emit_cnt[0] += 1
		if eb != null: eb.connect("full_route_map_toggled", on_map_tog)
		if eb != null: eb.emit_signal("full_route_map_toggled", true)
		await process_frame
		if eb != null: eb.disconnect("full_route_map_toggled", on_map_tog)
		var single_emit: bool = bool(rmap.call("is_open")) and map_emit_cnt[0] == 1
		main_inst.notification(Node.NOTIFICATION_APPLICATION_PAUSED); await process_frame
		var s5_bg: bool = bool(rmap.call("is_open")) and (not bool(pmenu.call("is_open")))
		main_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST); await process_frame
		var s6: bool = (not bool(rmap.call("is_open"))) and (not paused)
		bk_ok = s1 and s2 and s3 and s4 and map_blocked_by_pause and single_emit and s5_bg and s6
		bk_diag = "s1=%s s2=%s s3=%s s4=%s blk=%s se=%s(%d) bg=%s s6=%s" % [str(s1), str(s2), str(s3), str(s4), str(map_blocked_by_pause), str(single_emit), map_emit_cnt[0], str(s5_bg), str(s6)]
	_check("Check 11: Android Back priority cascade & Background Auto-Pause safety across PhotoMode/FullRouteMap/Pause", bk_ok, bk_diag)

	# CHECK 12: Full teardown, ProfileState restore & 0 orphan leaks
	bus_ctrl = null; phys = null; cam_rig = null; env_l = null; ws = null
	hud = null; tel = null; pmenu = null; photo = null; rmap = null
	if main_inst != null:
		if current_scene == main_inst: current_scene = null
		root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	main_ps = null
	for _f: int in range(6): await process_frame
	await create_timer(0.10).timeout

	if ps != null and not saved_profile.is_empty():
		ps.call("apply_from_dictionary", saved_profile)
		if had_save_before:
			var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
			if wf != null: wf.store_string(orig_save_raw); wf.close()
		elif FileAccess.file_exists(save_path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	if FileAccess.file_exists(TMP_SHOT_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_SHOT_PATH))
	GameTheme.clear_static_font_cache()

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 12: Full Main.tscn v0.1.23 teardown with 0 leaked orphan nodes",
		orphans_after - orphans_before == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphans_after - orphans_before]
	)

	print("=== BSVN v0.1.23 ONBOARDING, PHOTO MODE, MAP & QCVN SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
