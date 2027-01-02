extends SceneTree

# Domain Regression Suite: v0.1.21 Wave 1 — Tech Debt, Mobile Lifecycle & Core Driving Realism
# Verifies frozen v0.1.21 contracts across MainMenu.tscn & Main.tscn:
#   1. Version 0.1.21 parity, BusRegistry drops unused template_livery_path (SCEN-v0.1.17-P2-02),
#      and ProfileState per-bus fuel/integrity persistence & realism keys roundtrip.
#   2. Cold-Start Engine Start/Stop (OFF at spawn -> crank 1.0s -> RUNNING -> stop -> out-of-fuel stall).
#   3. Cruise Control (refused < 25 km/h, engages >= 25 km/h in D, +-5 km/h step, brake/retarder cancel).
#   4. Rescue resets auto gear to D1 (SCEN-v0.1.17-P2-01) & Emergency Service refuel/repair VND fee.
#   5. 3-Step Interior Cabin Lights (shadowless +0 shadow DC) & Hold-to-Flash High Beam restore.
#   6. Auto-Cancel Turn Signal on steering unwind + Collision impact SFX (14 streams), shake & power loss.
#   7. Auto Reverse Camera PiP (0 DC / disabled in N/D -> active in R -> disabled in D).
#   8. Dynamic route_id wiring (AUDIT-V0117-P2-03), Mobile Auto-Pause on background/focus-out,
#      Android Back (NOTIFICATION_WM_GO_BACK_REQUEST) in Main & MainMenu, Garage Maintenance & 0 leaks.

const TMP_PROFILE_PATH: String = "user://test_v0121_profile_roundtrip.json"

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

func _initialize() -> void:
	call_deferred("_run_all")

func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.21 CORE DRIVING REALISM & LIFECYCLE ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.21 parity & BusRegistry preload hygiene (SCEN-v0.1.17-P2-02)
	var cfg_ver: String = _parse_project_version()
	var sub_vi: String = str(loc.call("t", "app_subtitle_v0121")) if loc != null else ""
	var preloads: PackedStringArray = dc.call("get_preload_asset_paths") as PackedStringArray if (dc != null and dc.has_method("get_preload_asset_paths")) else PackedStringArray()
	var has_tpl: bool = false
	for p: String in preloads:
		if p.contains("template"): has_tpl = true
	_check(
		"Check 1: Version >= 0.1.21 parity & BusRegistry excludes unused template_livery_path (SCEN-v0.1.17-P2-02)",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25" or cfg_ver == "0.1.24" or cfg_ver == "0.1.23" or cfg_ver == "0.1.22" or cfg_ver == "0.1.21") and sub_vi == "Xe Khách 45 Chỗ - v0.1.21" and (not has_tpl) and preloads.size() >= 2,
		"ver=%s sub='%s' has_tpl=%s preloads=%d" % [cfg_ver, sub_vi, str(has_tpl), preloads.size()]
	)

	# CHECK 2: ProfileState per-bus fuel/integrity persistence, multi-bus getter & realism keys roundtrip
	var prof_ok: bool = false; var prof_diag: String = ""
	if ps != null:
		ps.call("reset_to_defaults")
		ps.call("set_bus_fuel_ratio", 0.42, "vn_bluesky_45")
		ps.call("set_bus_integrity_ratio", 0.63, "vn_bluesky_45")
		ps.call("set_bus_fuel_ratio", 0.77, "vn_sleeper_test")
		ps.set("active_bus_id", "vn_sleeper_test")
		var getter_b2: float = float(ps.get("fuel_fill_ratio"))
		ps.set("active_bus_id", "vn_bluesky_45")
		var getter_b1: float = float(ps.get("fuel_fill_ratio"))
		ps.set("auto_cancel_blinker", false)
		ps.set("simulation_realism", "basic")
		var sv_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var rf: float = float(ps.call("get_bus_fuel_ratio", "vn_bluesky_45"))
		var ri: float = float(ps.call("get_bus_integrity_ratio", "vn_bluesky_45"))
		var ab: bool = bool(ps.get("auto_cancel_blinker"))
		var econ: bool = bool(ps.call("is_realism_economy_active"))
		if FileAccess.file_exists(TMP_PROFILE_PATH):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		prof_ok = sv_ok and ld_ok and is_equal_approx(rf, 0.42) and is_equal_approx(ri, 0.63) and is_equal_approx(getter_b2, 0.77) and is_equal_approx(getter_b1, 0.42) and (not ab) and econ
		prof_diag = "sv=%s ld=%s fuel=%.2f hp=%.2f b2=%.2f b1=%.2f blink=%s econ=%s" % [str(sv_ok), str(ld_ok), rf, ri, getter_b2, getter_b1, str(ab), str(econ)]
	_check("Check 2: ProfileState per-bus fuel/integrity, multi-bus getter & locked-realistic migration", prof_ok, prof_diag)

	# CHECK 3: MainMenu Maintenance (Refuel/Repair), Android Back & VRAM Cleanup (SCEN-v0.1.18-P2-03)
	var mm_ok: bool = false; var mm_diag: String = ""
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	if menu_ps != null and ps != null:
		ps.call("reset_to_defaults")
		ps.call("set_bus_fuel_ratio", 0.50, "vn_bluesky_45")
		ps.call("set_bus_integrity_ratio", 0.50, "vn_bluesky_45")
		var bal_before: int = int(ps.get("balance_vnd"))
		var m_inst: Control = menu_ps.instantiate() as Control
		root.add_child(m_inst); await process_frame; await process_frame
		m_inst.call("enter_garage_mode"); await process_frame
		var in_gar_before: bool = bool(m_inst.call("is_in_garage_mode"))
		var btn_ref: Button = m_inst.find_child("GarageRefuelButton", true, false) as Button
		var btn_rep: Button = m_inst.find_child("GarageRepairButton", true, false) as Button
		if btn_ref != null: btn_ref.pressed.emit(); await process_frame
		if btn_rep != null: btn_rep.pressed.emit(); await process_frame
		var fuel_after: float = float(ps.call("get_bus_fuel_ratio", "vn_bluesky_45"))
		var hp_after: float = float(ps.call("get_bus_integrity_ratio", "vn_bluesky_45"))
		var bal_after: int = int(ps.get("balance_vnd"))
		var toast_panel: Control = m_inst.find_child("ToastPanel", true, false) as Control
		var toast_clear_hint: bool = (toast_panel != null and (toast_panel.position.y + toast_panel.size.y) <= 666.0)
		var toast_end_y: float = (toast_panel.position.y + toast_panel.size.y) if toast_panel != null else 999.0
		# Android Back from Garage exits Garage mode cleanly
		m_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST); await process_frame
		var in_gar_after: bool = bool(m_inst.call("is_in_garage_mode"))
		btn_ref = null; btn_rep = null; toast_panel = null
		root.remove_child(m_inst); m_inst.queue_free(); m_inst = null
		for _mf: int in range(5): await process_frame
		var m_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
		mm_ok = in_gar_before and (not in_gar_after) and is_equal_approx(fuel_after, 1.0) and is_equal_approx(hp_after, 1.0) and bal_after < bal_before and toast_clear_hint and m_orph == 0
		mm_diag = "gar=%s->%s fuel=%.2f hp=%.2f vnd=%d->%d toast_end_y=%.1f orph=%d" % [str(in_gar_before), str(in_gar_after), fuel_after, hp_after, bal_before, bal_after, toast_end_y, m_orph]
	menu_ps = null
	_check("Check 3: MainMenu Garage Refuel/Repair, Toast clearance, Android Back & 0 leaks", mm_ok, mm_diag)

	# CHECK 4..12: Live Main.tscn Driving Realism, Dynamic Route, Lifecycle & Reverse Cam
	if ps != null:
		ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {"route_id": "rt00_test_corridor", "zone_id": "highway"})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish(ps, saved_profile, had_save_before, save_path, orphans_before)
		return
	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst); current_scene = main_inst
	for _i: int in range(5): await process_frame
	await physics_frame; await physics_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var phys: RigidBody3D = bus_ctrl.call("get_physics") as RigidBody3D
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var pmenu: Control = main_inst.call("get_pause_menu") as Control
	var ws: Node = main_inst.call("get_world_streamer") as Node
	var audio_mgr: Node = main_inst.get_node_or_null("WorldContainer/AudioManager")
	hud.set_process(false)

	# Check 4: Dynamic route_id & Cold-Start Engine OFF -> CRANKING -> RUNNING -> STOP
	var active_rid: String = str(main_inst.call("get_active_route_id"))
	var init_state: int = int(bus_ctrl.call("get_engine_state"))
	var init_rpm: float = float(phys.call("get_engine_rpm"))
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _f: int in range(20): await physics_frame
	var off_spd: float = float(phys.call("get_speed_kmh"))
	var crank_ok: bool = bool(bus_ctrl.call("start_engine"))
	var crank_state: int = int(bus_ctrl.call("get_engine_state"))
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _c: int in range(72): await physics_frame
	var run_state: int = int(bus_ctrl.call("get_engine_state"))
	var run_rpm: float = float(phys.call("get_engine_rpm"))
	_check(
		"Check 4: Dynamic route_id (AUDIT-V0117-P2-03) & Cold-Start Engine OFF -> CRANKING -> RUNNING",
		active_rid == "rt00_test_corridor" and init_state == GameConstants.EngineState.OFF and init_rpm <= 1.0 and off_spd < 1.0 and crank_ok and crank_state == GameConstants.EngineState.CRANKING and run_state == GameConstants.EngineState.RUNNING and run_rpm >= 580.0,
		"rid=%s init=%d(rpm=%.0f,off_spd=%.2f) crank=%s(%d) run=%d(rpm=%.0f)" % [active_rid, init_state, init_rpm, off_spd, str(crank_ok), crank_state, run_state, run_rpm]
	)

	# Check 5: Cruise Control (refused <25 km/h -> arms >=25 km/h -> +5 step -> brake disengages)
	var cc_low_refused: bool = not bool(bus_ctrl.call("toggle_cruise_control"))
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _a: int in range(480):
		await physics_frame
		ws.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) >= 34.0: break
	var spd_arm: float = float(phys.call("get_speed_kmh"))
	var cc_armed: bool = bool(bus_ctrl.call("toggle_cruise_control"))
	var cc_tgt0: float = float(bus_ctrl.call("get_cruise_target_kmh"))
	var cc_tgt1: float = float(bus_ctrl.call("adjust_cruise_speed", 5.0))
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _h: int in range(45): await physics_frame
	var cc_still_on: bool = bool(bus_ctrl.call("is_cruise_active"))
	bus_ctrl.call("set_control_inputs", 0.0, 0.5, 0.0)
	for _b: int in range(4): await physics_frame
	var cc_cancelled: bool = not bool(bus_ctrl.call("is_cruise_active"))
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	_check(
		"Check 5: Cruise Control refuses <25 km/h, engages >=25 km/h, steps +5 km/h & disengages on brake",
		cc_low_refused and spd_arm >= 30.0 and cc_armed and cc_tgt1 >= cc_tgt0 + 4.5 and cc_still_on and cc_cancelled,
		"ref=%s spd=%.1f arm=%s tgt=%.0f->%.0f hold=%s cancel=%s" % [str(cc_low_refused), spd_arm, str(cc_armed), cc_tgt0, cc_tgt1, str(cc_still_on), str(cc_cancelled)]
	)

	# Check 6: Rescue resets gear to D1 (SCEN-v0.1.17-P2-01), HUD rescue single-emit & PauseMenu rescue auto-service
	var drv_ref: Variant = phys.get("_drv")
	if drv_ref != null: drv_ref.set("current_gear", 4)
	if eb != null: eb.emit_signal("sandbox_rescue_requested")
	await physics_frame; await process_frame
	var gear_post_rescue: int = int(phys.call("get_current_gear"))
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.0)
	bus_ctrl.call("set_integrity_ratio", 0.0)
	await physics_frame; await process_frame
	var stalled_zero: bool = not bool(bus_ctrl.call("is_engine_running"))
	var refuse_empty: bool = not bool(bus_ctrl.call("start_engine"))
	var bal_pre_em: int = int(ps.get("balance_vnd")) if ps != null else 0
	var top_ref: Variant = hud.get("_top")
	var act_ref: Variant = hud.get("_actions")
	if top_ref != null:
		top_ref.set("is_out_of_fuel", true)
		top_ref.set("is_destroyed", true)
	if act_ref != null: act_ref.call("on_btn_rescue")
	await physics_frame; await process_frame
	var fee_toast: String = str(top_ref.get("toast_text")) if top_ref != null else ""
	var fee_toast_ok: bool = fee_toast.contains("đ") or fee_toast.contains("650")
	var fuel_post_em: float = float(phys.call("get_fuel_ratio"))
	var hp_post_em: float = float(phys.call("get_integrity_ratio"))
	var bal_post_em: int = int(ps.get("balance_vnd")) if ps != null else 0
	# SCEN-v0.1.21-P1-03: PauseMenu sandbox_rescue_requested on stalled bus also auto-routes emergency service
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.0)
	bus_ctrl.call("set_integrity_ratio", 0.0)
	await physics_frame
	if eb != null: eb.emit_signal("sandbox_rescue_requested")
	await physics_frame; await process_frame
	var pause_resc_fuel: float = float(phys.call("get_fuel_ratio"))
	var pause_resc_hp: float = float(phys.call("get_integrity_ratio"))
	_check(
		"Check 6: Rescue D1 (SCEN-v0.1.17-P2-01), HUD single-emit VND toast (AUDIT-P1-02) & Pause rescue auto-service (SCEN-P1-03)",
		gear_post_rescue == 1 and stalled_zero and refuse_empty and fee_toast_ok and fuel_post_em >= 0.34 and hp_post_em >= 0.44 and bal_post_em < bal_pre_em and pause_resc_fuel >= 0.34 and pause_resc_hp >= 0.44,
		"gear=%d stall=%s ref=%s toast='%s' fuel=%.2f hp=%.2f vnd=%d->%d pause_r=%.2f/%.2f" % [gear_post_rescue, str(stalled_zero), str(refuse_empty), fee_toast, fuel_post_em, hp_post_em, bal_pre_em, bal_post_em, pause_resc_fuel, pause_resc_hp]
	)
	bus_ctrl.call("apply_emergency_service", 0.85, 1.0)
	bus_ctrl.call("set_engine_running", true)

	# Check 7: 3-Step Cabin Lights (shadowless) & Hold-to-Flash High Beam
	var c0: int = int(bus_ctrl.call("get_cabin_light_mode"))
	var c1: int = int(bus_ctrl.call("cycle_cabin_lights"))
	var drv_l: OmniLight3D = phys.get_node_or_null("CabinLight_Driver") as OmniLight3D
	var pax_l: OmniLight3D = phys.get_node_or_null("CabinLight_Passenger") as OmniLight3D
	var d_on_p_off: bool = (drv_l != null and drv_l.visible and (not drv_l.shadow_enabled) and pax_l != null and (not pax_l.visible))
	var c2: int = int(bus_ctrl.call("cycle_cabin_lights"))
	var both_on: bool = (drv_l != null and drv_l.visible and pax_l != null and pax_l.visible and (not pax_l.shadow_enabled))
	var c3: int = int(bus_ctrl.call("cycle_cabin_lights"))
	var hl_spot: SpotLight3D = phys.get_node_or_null("HeadlightSpot_Center") as SpotLight3D
	bus_ctrl.call("set_headlights", false)
	bus_ctrl.call("set_flash_high_beam", true)
	var flash_on_ok: bool = (hl_spot != null and hl_spot.visible and hl_spot.light_energy >= 19.5)
	bus_ctrl.call("set_flash_high_beam", false)
	var flash_off_ok: bool = (hl_spot != null and not hl_spot.visible)
	drv_l = null; pax_l = null; hl_spot = null
	_check(
		"Check 7: 3-step shadowless Cabin Lights (OFF->Driver->Full->OFF) & Hold-to-Flash High Beam",
		c0 == 0 and c1 == 1 and d_on_p_off and c2 == 2 and both_on and c3 == 0 and flash_on_ok and flash_off_ok,
		"modes=%d/%d/%d/%d d_only=%s both=%s flash=%s/%s" % [c0, c1, c2, c3, str(d_on_p_off), str(both_on), str(flash_on_ok), str(flash_off_ok)]
	)

	# Check 8: Auto-Cancel Turn Signal (+ AUDIT-V0121-P1-01 manual-cancel arm clear), Damage Power Loss & 14 Streams
	bus_ctrl.call("set_turn_signal", -1)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, -1.0)
	for _s1: int in range(35): await physics_frame; await process_frame
	# Manual cancel mid-turn, unwind straight, then re-engage same blinker -> must stay ON!
	bus_ctrl.call("set_turn_signal", 0)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _s1b: int in range(110): await physics_frame; await process_frame
	bus_ctrl.call("set_turn_signal", -1)
	for _s1c: int in range(8): await physics_frame; await process_frame
	var stay_on_straight: bool = (int(bus_ctrl.get("_sys").get("turn_dir")) == -1)
	# Now complete full turn & unwind -> must auto-cancel!
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, -1.0)
	for _s2a: int in range(35): await physics_frame; await process_frame
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _s2b: int in range(110): await physics_frame; await process_frame
	var cancelled_ok: bool = (int(bus_ctrl.get("_sys").get("turn_dir")) == 0)
	bus_ctrl.call("set_integrity_ratio", 0.20)
	var pwr_low: float = float(phys.call("get_power_scale"))
	bus_ctrl.call("set_integrity_ratio", 1.0)
	var pwr_full: float = float(phys.call("get_power_scale"))
	var aud_streams: int = int(audio_mgr.call("get_loaded_stream_count")) if audio_mgr != null else -1
	_check(
		"Check 8: Auto-Cancel Blinker (incl. AUDIT-P1-01 manual cancel clear), Damage Power Loss & >= 14 Streams",
		stay_on_straight and cancelled_ok and pwr_low < 0.90 and pwr_low >= 0.70 and is_equal_approx(pwr_full, 1.0) and aud_streams >= 14,
		"stay=%s cancel=%s pwr=%.2f/%.2f streams=%d" % [str(stay_on_straight), str(cancelled_ok), pwr_low, pwr_full, aud_streams]
	)

	# Check 9: Auto Reverse Camera PiP (0 DC in D/N -> Active in R + hides Right PiP -> Disabled in D)
	hud.set_process(true)
	if ps != null:
		ps.set("mirrors_enabled", true)
		ps.set("right_pip_mirror_enabled", true)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
	await physics_frame; await process_frame; await process_frame
	var rev_in_d: bool = bool(cam_rig.call("is_reverse_cam_rendering"))
	var pip_panel: Control = hud.find_child("RightPipMirrorPanel", true, false) as Control
	var pip_in_d: bool = (pip_panel != null and pip_panel.visible)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.REVERSE)
	await physics_frame; await process_frame; await process_frame
	var rev_in_r: bool = bool(cam_rig.call("is_reverse_cam_rendering"))
	var rev_panel: Control = hud.find_child("ReverseCamOverlayPanel", true, false) as Control
	var rev_ui_on: bool = (rev_panel != null and rev_panel.visible)
	var pip_hidden_in_r: bool = (pip_panel == null or not pip_panel.visible)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
	await physics_frame; await process_frame; await process_frame
	var rev_back_d: bool = bool(cam_rig.call("is_reverse_cam_rendering"))
	var rev_ui_off: bool = (rev_panel != null and not rev_panel.visible)
	rev_panel = null; pip_panel = null
	if ps != null: ps.set("right_pip_mirror_enabled", false)
	_check(
		"Check 9: Auto Reverse Cam PiP OFF in D, ON in R (hiding Right PiP, AUDIT-P2-01) & OFF in D",
		(not rev_in_d) and pip_in_d and rev_in_r and rev_ui_on and pip_hidden_in_r and (not rev_back_d) and rev_ui_off,
		"in_d=%s pip_d=%s in_r=%s ui_on=%s pip_hide_r=%s back_d=%s ui_off=%s" % [str(rev_in_d), str(pip_in_d), str(rev_in_r), str(rev_ui_on), str(pip_hidden_in_r), str(rev_back_d), str(rev_ui_off)]
	)

	# Check 10: Mobile OS Auto-Pause on background/focus-out & Android Back toggle
	bus_ctrl.call("set_control_inputs", 0.8, 0.0, 0.4)
	main_inst.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
	await process_frame
	var paused_bg: bool = bool(pmenu.call("is_open")) and self.paused
	main_inst.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
	await process_frame
	var resumed_back: bool = (not bool(pmenu.call("is_open"))) and (not self.paused)
	_check(
		"Check 10: Mobile Auto-Pause on NOTIFICATION_APPLICATION_PAUSED & Android Back resume",
		paused_bg and resumed_back,
		"paused_bg=%s resumed_back=%s" % [str(paused_bg), str(resumed_back)]
	)

	# Check 11: SCEN-v0.1.21-P0-01 (Bumps 0 phantom crashes + real wall crash), Offroad Stuck (P1-01) & MiniMap detail_path (P1-02)
	hud.set_process(false)
	var ev_box: Dictionary = {"impacts": 0, "stuck": false, "reason": ""}
	var impact_cb: Callable = func(_i: float, _hp: float, _p: Vector3) -> void: ev_box["impacts"] = int(ev_box["impacts"]) + 1
	if eb != null and not eb.is_connected("bus_collision_impact", impact_cb):
		eb.connect("bus_collision_impact", impact_cb)
	bus_ctrl.call("apply_emergency_service", 0.85, 1.0)
	var bumps_xf: Transform3D = ws.call("get_zone_spawn_transform", "bumps") as Transform3D
	bus_ctrl.call("teleport_to_transform", bumps_xf)
	ws.call("update_focus_position", bumps_xf.origin)
	bus_ctrl.call("set_engine_running", true)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
	for _bp: int in range(260):
		var spd_b: float = float(phys.call("get_speed_kmh"))
		bus_ctrl.call("set_control_inputs", 0.85 if spd_b < 42.0 else 0.15, 0.0, 0.0)
		await physics_frame
		ws.call("update_focus_position", phys.global_position)
	var bumps_hp: float = float(phys.call("get_integrity_ratio"))
	var bumps_impacts: int = int(ev_box["impacts"])
	var bumps_running: bool = bool(bus_ctrl.call("is_engine_running"))
	# Real barrier collision test against highway Jersey median (s=3220..4420m)
	var rb_ref: Node = ws.call("get_road_builder") as Node
	var hwy_xf: Transform3D = rb_ref.call("get_clear_lane_transform", 3400.0, 3.5) as Transform3D if rb_ref != null else (ws.call("get_zone_spawn_transform", "highway") as Transform3D)
	bus_ctrl.call("teleport_to_transform", hwy_xf)
	ws.call("update_focus_position", hwy_xf.origin)
	bus_ctrl.call("set_engine_running", true)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
	ev_box["impacts"] = 0
	var max_wall_contacts: int = 0
	for _hw: int in range(420):
		var spd_h: float = float(phys.call("get_speed_kmh"))
		bus_ctrl.call("set_control_inputs", 1.0, 0.0, -0.75 if spd_h >= 24.0 else 0.0)
		await physics_frame
		ws.call("update_focus_position", phys.global_position)
		max_wall_contacts = maxi(max_wall_contacts, phys.get_contact_count())
		if int(ev_box["impacts"]) > 0: break
	var wall_impacts: int = int(ev_box["impacts"])
	var wall_hp: float = float(phys.call("get_integrity_ratio"))
	if eb != null and eb.is_connected("bus_collision_impact", impact_cb):
		eb.disconnect("bus_collision_impact", impact_cb)
	# SCEN-v0.1.21-P1-01: Offroad lateral_m > 16m triggers stuck detector
	var stuck_cb: Callable = func(st: bool, rsn: String) -> void:
		if st:
			ev_box["stuck"] = true
			ev_box["reason"] = rsn
	if eb != null and not eb.is_connected("bus_stuck_state_changed", stuck_cb):
		eb.connect("bus_stuck_state_changed", stuck_cb)
	var off_xf: Transform3D = hwy_xf
	off_xf.origin += hwy_xf.basis.x * 22.0
	bus_ctrl.call("teleport_to_transform", off_xf)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	await create_timer(0.22).timeout
	await process_frame
	if eb != null and eb.is_connected("bus_stuck_state_changed", stuck_cb):
		eb.disconnect("bus_stuck_state_changed", stuck_cb)
	var stuck_seen: bool = bool(ev_box["stuck"])
	var stuck_reason: String = str(ev_box["reason"])
	# SCEN-v0.1.21-P1-02: HudMiniMap2D resolves detail_path via DataCatalog
	var mm_ref: Variant = hud.get("_minimap")
	var mm_path: String = str(mm_ref.call("_resolve_route_json_path", "rt00_test_corridor")) if mm_ref != null else ""
	var mm_pts: int = (mm_ref.get("route_pts") as PackedVector2Array).size() if mm_ref != null else 0
	_check(
		"Check 11: Bumps 0 phantom crashes & real wall impact (P0-01), Offroad stuck (P1-01) & MiniMap detail_path (P1-02)",
		bumps_impacts == 0 and is_equal_approx(bumps_hp, 1.0) and bumps_running and wall_impacts >= 1 and wall_hp < 1.0 and stuck_seen and stuck_reason == "offroad" and mm_path.ends_with("rt00_test_corridor.json") and mm_pts >= 50,
		"bumps=(imp=%d hp=%.2f run=%s) wall=(imp=%d hp=%.2f c=%d) stuck=%s(%s) mm=%s(%d)" % [bumps_impacts, bumps_hp, str(bumps_running), wall_impacts, wall_hp, max_wall_contacts, str(stuck_seen), stuck_reason, mm_path, mm_pts]
	)

	# Check 12: HUD Layout Matrix Overlap Guard (BUG-V0121-P1-01, BUG-V0121-P2-01, AUDIT-V0121-P2-01)
	var lay_ref: Variant = hud.get("_layout")
	var mat_ok: bool = (lay_ref != null)
	var mat_diag: String = ""
	if lay_ref != null and ps != null:
		ps.set("mirrors_enabled", true)
		ps.set("right_pip_mirror_enabled", true)
		for vp_sz: Vector2 in [Vector2(1280, 720), Vector2(1560, 720)]:
			for sp: String in ["left", "right"]:
				for hs_v: float in [0.80, 1.00, 1.30]:
					ps.set("steer_position", sp)
					ps.set("hud_scale", hs_v)
					lay_ref.call("update_layout", vp_sz, true, false, false, false, true, 0, false, false, true, true)
					var r_more: Rect2 = lay_ref.get("rect_more_drawer_bar") as Rect2
					var r_tl: Rect2 = lay_ref.get("rect_turn_l") as Rect2
					var r_tr: Rect2 = lay_ref.get("rect_turn_r") as Rect2
					var r_st: Rect2 = lay_ref.get("rect_steer_box") as Rect2
					var r_rev: Rect2 = lay_ref.get("rect_reverse_cam") as Rect2
					var r_pip: Rect2 = lay_ref.get("rect_pip_mirror") as Rect2
					var r_cc: Rect2 = lay_ref.get("rect_cruise_pill") as Rect2
					var r_eng: Rect2 = lay_ref.get("rect_engine_auto") as Rect2
					var bad: bool = (
						r_more.intersects(r_tl) or r_more.intersects(r_tr) or r_more.intersects(r_st)
						or r_more.intersects(r_rev) or r_more.end.y > 410.5
						or r_pip.intersects(r_cc) or r_pip.intersects(r_eng)
					)
					if bad:
						mat_ok = false
						mat_diag = "vp=%s sp=%s hs=%.2f more=%s tl=%s rev=%s pip=%s cc=%s eng=%s" % [str(vp_sz), sp, hs_v, str(r_more), str(r_tl), str(r_rev), str(r_pip), str(r_cc), str(r_eng)]
						break
				if not mat_ok: break
			if not mat_ok: break
		ps.set("steer_position", "left")
		ps.set("hud_scale", 1.00)
		ps.set("right_pip_mirror_enabled", false)
	_check("Check 12: HUD 12-config matrix 0px overlap (More vs turn/rev/3D & Right PiP vs Cruise/Engine)", mat_ok, mat_diag)

	# Teardown Main.tscn & Check 13: Zero orphan leaks
	bus_ctrl = null; phys = null; cam_rig = null; hud = null; pmenu = null; ws = null; audio_mgr = null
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
	_check("Check 13: Zero total leaked orphan nodes on MainMenu + Main teardown", orphans_after - orphans_before == 0, "before=%d after=%d" % [orphans_before, orphans_after])
	print("=== BSVN v0.1.21 CORE DRIVING & LIFECYCLE SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
