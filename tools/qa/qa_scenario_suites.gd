extends RefCounted

# Pillar 3 Reusable QA Scenario Suites (S1-S7) for tools/qa/qa_scenario_driver.gd.
# Zero production edits; 100% pure mobile multi-touch input during active driving.

const _GC := preload("res://core/GameConstants.gd")
const RT01_PACK_ID: String = "pack_rt01_saigon_dalat"
const MENU_SCENE_PATH: String = "res://scenes/MainMenu.tscn"


static func run_e2e_drive(drv: SceneTree, cfg: Dictionary) -> Dictionary:
	var route_id: String = str(cfg.get("route", "rt01_saigon_dalat"))
	var start_s: float = float(cfg.get("start_s", 22750.0))
	var drive_m: float = maxf(60.0, float(cfg.get("drive_m", 1600.0)))
	var ctx: Dictionary = await drv.call("mount_main_session", route_id, _pick_zone_for_s(route_id, start_s), _GC.TimePreset.DAY)
	if not bool(ctx.get("ok", false)): return {"suite": "e2e", "passed": false, "reason": "mount_main_failed"}
	var ws: Node = ctx["ws"] as Node
	var total_len: float = float(ws.call("get_route_total_length"))
	start_s = clampf(start_s, 30.0, maxf(60.0, total_len - 120.0))
	var target_s: float = minf(start_s + drive_m, total_len - 55.0)
	var lat_off: float = 0.0 if (route_id == "rt00_test_corridor" and start_s < 2800.0) else (2.6 if start_s >= 20700.0 else 3.0)
	await drv.call("place_bus_initial_spawn", ctx, ws.call("get_clear_lane_transform", start_s, lat_off) as Transform3D)
	await drv.call("capture_png", "scen_start.png")
	var start_ok: bool = await drv.call("start_engine_and_shift_d_touch", ctx)
	var res: Dictionary = await _execute_pure_touch_drive(drv, ctx, start_s, target_s, lat_off, true)
	res["engine_touch_start_ok"] = start_ok
	var fuel_check: Dictionary = await _verify_live_fuel_pad_refuel(drv, ctx) if route_id == "rt01_saigon_dalat" else {"checked": false, "passed": true}
	res["live_fuel_pad"] = fuel_check
	await drv.call("capture_png", "scen_end.png")
	await drv.call("unmount_current_scene")
	res["suite"] = "e2e"
	res["passed"] = start_ok and bool(res.get("passed", false)) and bool(fuel_check.get("passed", false))
	return res


static func _execute_pure_touch_drive(drv: SceneTree, ctx: Dictionary, start_s: float, target_s: float, lat_off: float, capture_mid: bool) -> Dictionary:
	var ws: Node = ctx["ws"] as Node; var bus_c: Node = ctx["bus_ctrl"] as Node
	var phys: Node3D = ctx["phys"] as Node3D; var hud: Control = ctx["hud"] as Control
	var main_n: Node = ctx["main"] as Node; var is_headless: bool = bool(drv.get("is_headless"))
	var rects: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
	var sb: Rect2 = rects.get("steer_box", Rect2()) as Rect2
	var gr: Rect2 = rects.get("gas", Rect2()) as Rect2; var br: Rect2 = rects.get("brake", Rect2()) as Rect2
	var wc: Vector2 = sb.get_center(); var wr: float = maxf(36.0, sb.size.x * 0.36)
	var wheel_ang: float = -PI * 0.5; var wheel_pos: Vector2 = wc + Vector2(cos(wheel_ang), sin(wheel_ang)) * wr
	drv.call("send_touch", 1, wheel_pos, true, "steer_wheel_down")
	var gas_held: bool = false; var brk_held: bool = false
	var req_dist: float = maxf(35.0, target_s - start_s)
	var max_ticks: int = clampi(int(req_dist * 14.0), 900, 14000)
	var prev_pos: Vector3 = phys.global_position; var prev_off: Vector3 = ws.call("get_route_world_offset") as Vector3
	var dist_driven: float = 0.0; var cur_s: float = start_s; var max_offroad: float = 0.0
	var min_grounded: int = 4; var min_hp: float = 1.0; var speed_trap_sec: float = 0.0
	var speed_traps: int = 0; var emul_leaks: int = 0; var rebase_cnt: int = 0; var mid_snapped: bool = false
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	var sectors_seen: Array[String] = []; var anomalies: Array[String] = []
	var dt_phys: float = 1.0 / float(maxi(1, Engine.physics_ticks_per_second))
	var cam_rig: Node = bus_c.call("get_camera_rig") as Node if bus_c.has_method("get_camera_rig") else null

	for tick: int in range(max_ticks):
		drv.call("guard_vm_focus_pause", main_n)
		var bpos: Vector3 = phys.global_position
		var roff_now: Vector3 = ws.call("get_route_world_offset") as Vector3
		if roff_now.distance_to(prev_off) > 1.0:
			rebase_cnt += 1; prev_pos += (prev_off - roff_now); prev_off = roff_now
		var step_d: float = bpos.distance_to(prev_pos)
		if step_d < 8.0: dist_driven += step_d
		prev_pos = bpos

		var prog: Dictionary = ws.call("get_nearest_route_progress", bpos) as Dictionary
		cur_s = float(prog.get("s_m", cur_s))
		var sid_now: String = str(prog.get("sector_id", ""))
		if not sid_now.is_empty() and not sectors_seen.has(sid_now): sectors_seen.append(sid_now)
		var offroad_m: float = absf(float(prog.get("lateral_m", 0.0)))
		max_offroad = maxf(max_offroad, offroad_m)

		var snap: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
		var spd_kmh: float = float(snap.get("speed_kmh", 0.0)); var spd_mps: float = spd_kmh / 3.6
		min_grounded = mini(min_grounded, int(snap.get("grounded_wheels", 4)))
		var hp: float = float(phys.call("get_integrity_ratio")); min_hp = minf(min_hp, hp)

		# Closed-loop pure-touch road follower (lookahead spline + wheel rim drag)
		var look_m: float = clampf(spd_mps * 1.15, 13.0, 26.0)
		var s_ahead: Dictionary = ws.call("get_spline_sample_at_s", cur_s + look_m) as Dictionary
		var s_far: Dictionary = ws.call("get_spline_sample_at_s", cur_s + look_m + 24.0) as Dictionary
		var tgt_pt: Vector3 = (s_ahead.get("pos", bpos) as Vector3) + (s_ahead.get("right", Vector3.RIGHT) as Vector3) * lat_off
		var to_t: Vector3 = tgt_pt - bpos
		var fwd: Vector3 = -phys.global_transform.basis.z; var rgt: Vector3 = phys.global_transform.basis.x
		var desired_steer: float = clampf(atan2(to_t.dot(rgt), maxf(1.0, to_t.dot(fwd))) * 2.1, -0.82, 0.82)
		var steer_mod: RefCounted = hud.get("_steering") as RefCounted
		var cur_t_steer: float = float(steer_mod.get("touch_steer")) if steer_mod != null else 0.0
		var d_ang: float = clampf((desired_steer - cur_t_steer) * 6.68, -0.42, 0.42)
		if absf(d_ang) > 0.002:
			wheel_ang += d_ang
			var next_wp: Vector2 = wc + Vector2(cos(wheel_ang), sin(wheel_ang)) * wr
			drv.call("send_drag", 1, next_wp, next_wp - wheel_pos, "steer_drag")
			wheel_pos = next_wp

		# Curve-aware speed target via pure analog gas / brake pedal touch
		var f_a: Vector3 = (s_ahead.get("forward", fwd) as Vector3).normalized()
		var f_b: Vector3 = (s_far.get("forward", fwd) as Vector3).normalized()
		var curve_dot: float = clampf(f_a.dot(f_b), -1.0, 1.0)
		var tgt_kmh: float = 30.0 if curve_dot < 0.96 else (38.0 if curve_dot < 0.99 else 48.0)
		var want_gas: bool = spd_kmh < tgt_kmh; var want_brk: bool = spd_kmh > tgt_kmh + 6.0
		if want_gas and not gas_held:
			drv.call("send_touch", 2, Vector2(gr.get_center().x, gr.position.y + gr.size.y * 0.22), true, "gas_down"); gas_held = true
		elif (not want_gas) and gas_held:
			drv.call("send_touch", 2, gr.get_center(), false, "gas_up"); gas_held = false
		if want_brk and not brk_held:
			drv.call("send_touch", 3, br.get_center(), true, "brake_down"); brk_held = true
		elif (not want_brk) and brk_held:
			drv.call("send_touch", 3, br.get_center(), false, "brake_up"); brk_held = false

		# Periodic DEVICE_ID_EMULATION spoofing check (must NOT pause or switch camera!)
		if tick == 90 or tick == 320:
			var cam_b: String = str(cam_rig.call("get_camera_mode_id")) if (cam_rig != null and cam_rig.has_method("get_camera_mode_id")) else ""
			var cam_r: Rect2 = rects.get("camera", Rect2()) as Rect2; var pause_r: Rect2 = rects.get("pause", Rect2()) as Rect2
			drv.call("send_emulated_mouse", cam_r.get_center(), true, "emul_cam_dn")
			drv.call("send_emulated_mouse", cam_r.get_center(), false, "emul_cam_up")
			drv.call("send_emulated_mouse", pause_r.get_center(), true, "emul_pause_dn")
			drv.call("send_emulated_mouse", pause_r.get_center(), false, "emul_pause_up")
			await drv.physics_frame
			var cam_a: String = str(cam_rig.call("get_camera_mode_id")) if (cam_rig != null and cam_rig.has_method("get_camera_mode_id")) else ""
			if drv.paused or cam_a != cam_b:
				emul_leaks += 1; anomalies.append("emulation_leak_tick_%d" % tick)

		if gas_held and spd_mps < 0.30 and tick > 45:
			speed_trap_sec += dt_phys
			if speed_trap_sec > 2.2:
				speed_traps += 1; anomalies.append("speed_trap_s_%.1f" % cur_s)
				await drv.call("capture_anomaly", "speed_trap"); break
		else:
			speed_trap_sec = 0.0
		if offroad_m > 16.0 or hp < 0.90:
			var tag: String = "offroad_%.1fm" % offroad_m if offroad_m > 16.0 else "damage_%.2f" % hp
			anomalies.append(tag); await drv.call("capture_anomaly", tag); break
		if capture_mid and not mid_snapped and cur_s >= start_s + req_dist * 0.5:
			mid_snapped = true; await drv.call("capture_png", "scen_mid.png")

		await drv.physics_frame
		if (tick % 12) == 0:
			ws.call("update_focus_position", phys.global_position, false)
			if not is_headless:
				peak_dc = maxi(peak_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
				peak_prims = maxi(peak_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
				peak_vram_mb = maxf(peak_vram_mb, float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / 1048576.0)
		if cur_s >= target_s or dist_driven >= req_dist + 40.0: break

	if gas_held: drv.call("send_touch", 2, gr.get_center(), false, "gas_up_end")
	if brk_held: drv.call("send_touch", 3, br.get_center(), false, "brake_up_end")
	drv.call("send_touch", 1, wheel_pos, false, "steer_up_end")
	for _s: int in range(6): await drv.physics_frame

	var reached: bool = (cur_s >= target_s - 5.0) or (dist_driven >= req_dist * 0.92)
	var passed: bool = reached and speed_traps == 0 and emul_leaks == 0 and min_grounded >= 3 and min_hp >= 0.95 and anomalies.is_empty()
	return {
		"passed": passed, "s_start": snappedf(start_s, 0.1), "s_end": snappedf(cur_s, 0.1),
		"target_s": snappedf(target_s, 0.1), "distance_driven_m": snappedf(dist_driven, 0.1),
		"sectors_crossed": sectors_seen, "max_offroad_m": snappedf(max_offroad, 0.01),
		"min_grounded_wheels": min_grounded, "min_integrity": snappedf(min_hp, 0.001),
		"speed_traps": speed_traps, "emulation_leaks": emul_leaks, "rebase_events": rebase_cnt,
		"origin_offset_end": [snappedf(prev_off.x, 0.1), snappedf(prev_off.y, 0.1), snappedf(prev_off.z, 0.1)],
		"peak_dc": peak_dc, "peak_prims": peak_prims, "peak_vram_mb": snappedf(peak_vram_mb, 0.1),
		"anomalies": anomalies,
	}


static func _verify_live_fuel_pad_refuel(drv: SceneTree, ctx: Dictionary) -> Dictionary:
	var ws: Node = ctx["ws"] as Node; var bus_c: Node = ctx["bus_ctrl"] as Node
	var phys: Node3D = ctx["phys"] as Node3D; var fic: Node = ctx.get("fic", null) as Node
	var ss: Node = ws.call("get_sector_streamer") as Node if ws.has_method("get_sector_streamer") else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if (ss != null and ss.has_method("get_road_graph")) else null
	if fic == null or rg == null: return {"checked": false, "passed": true, "note": "no_fic_or_rg"}
	var elen: float = float(rg.call("get_edge_length", "sr_damri_fuel_bay"))
	if elen <= 1.0: return {"checked": false, "passed": true, "note": "no_fuel_bay_edge"}
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var smp: Dictionary = rg.call("sample_edge_frame", "sr_damri_fuel_bay", elen * 0.5) as Dictionary
	var b: Basis = Basis((smp["right"] as Vector3).normalized(), (smp["up"] as Vector3).normalized(), -(smp["forward"] as Vector3).normalized()).orthonormalized()
	await drv.call("place_bus_initial_spawn", ctx, Transform3D(b, (smp["pos"] as Vector3) - roff + Vector3(0.0, 0.28, 0.0)))
	bus_c.call("set_parking_brake", true)
	if bus_c.has_method("set_dynamic_load"): bus_c.call("set_dynamic_load", 28, 420.0, 0.50)
	var ps: Node = drv.root.get_node_or_null("ProfileState")
	var bal0: int = int(ps.get("balance_vnd")) if ps != null else 0
	var f0: float = float(phys.call("get_fuel_ratio"))
	fic.call("step_interaction", 0.016)
	var info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var trig_ok: bool = str(info.get("kind", "")) == "fuel" and bool(info.get("can_trigger", false))
	var exec_ok: bool = bool(fic.call("execute_active_interact")) if trig_ok else false
	await drv.process_frame
	var bal1: int = int(ps.get("balance_vnd")) if ps != null else 0
	var f1: float = float(phys.call("get_fuel_ratio"))
	fic.call("step_interaction", 0.016)
	var re_exec: bool = bool(fic.call("execute_active_interact"))
	var bal2: int = int(ps.get("balance_vnd")) if ps != null else 0
	var ok: bool = trig_ok and exec_ok and f1 >= 0.98 and f1 > f0 + 0.10 and bal1 < bal0 and bal1 >= 0 and (not re_exec) and bal2 == bal1
	return {
		"checked": true, "passed": ok, "trigger_id": str(info.get("trigger_id", "")),
		"fuel_before": snappedf(f0, 0.01), "fuel_after": snappedf(f1, 0.01),
		"bal_before": bal0, "bal_after": bal1, "repeat_blocked": (not re_exec) and bal2 == bal1,
	}


static func run_chaos_suite(drv: SceneTree, cfg: Dictionary) -> Dictionary:
	var route_id: String = str(cfg.get("route", "rt00_test_corridor"))
	var zid: String = "yard" if route_id == "rt00_test_corridor" else _pick_zone_for_s(route_id, float(cfg.get("start_s", 24040.0)))
	var ctx: Dictionary = await drv.call("mount_main_session", route_id, zid, _GC.TimePreset.DAY)
	if not bool(ctx.get("ok", false)): return {"suite": "chaos", "passed": false, "reason": "mount_main_failed"}
	var main_n: Node = ctx["main"] as Node; var hud: Control = ctx["hud"] as Control
	var rects: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
	var sb: Rect2 = rects.get("steer_box", Rect2()) as Rect2; var gr: Rect2 = rects.get("gas", Rect2()) as Rect2
	var br: Rect2 = rects.get("brake", Rect2()) as Rect2; var hr: Rect2 = rects.get("horn", Rect2()) as Rect2
	var cr: Rect2 = rects.get("camera", Rect2()) as Rect2; var mr: Rect2 = rects.get("more_drawer", Rect2()) as Rect2
	var pr: Rect2 = rects.get("pause", Rect2()) as Rect2
	var wc: Vector2 = sb.get_center(); var wr: float = maxf(36.0, sb.size.x * 0.36)

	drv.call("send_touch", 10, wc + Vector2(0.0, -wr), true, "chaos_wheel_dn")
	drv.call("send_touch", 11, gr.get_center(), true, "chaos_gas_dn")
	drv.call("send_touch", 12, br.get_center(), true, "chaos_brk_dn")
	drv.call("send_touch", 13, hr.get_center(), true, "chaos_horn_dn")
	for step_i: int in range(12):
		drv.call("guard_vm_focus_pause", main_n)
		var ang: float = -PI * 0.5 + sin(float(step_i) * 0.6) * 1.4
		drv.call("send_drag", 10, wc + Vector2(cos(ang), sin(ang)) * wr, Vector2(12.0, 4.0), "chaos_wheel_drag")
		drv.call("send_drag", 11, Vector2(gr.get_center().x, gr.position.y + gr.size.y * (0.2 + 0.05 * float(step_i))), Vector2(0.0, 4.0), "chaos_gas_drag")
		await drv.physics_frame
	drv.call("send_touch", 14, cr.get_center(), true, "chaos_cam_dn"); drv.call("send_touch", 14, cr.get_center(), false, "chaos_cam_up")
	drv.call("send_touch", 15, mr.get_center(), true, "chaos_more_dn"); drv.call("send_touch", 15, mr.get_center(), false, "chaos_more_up")
	drv.call("send_touch", 10, wc, false, "chaos_wheel_up"); drv.call("send_touch", 11, gr.get_center(), false, "chaos_gas_up")
	drv.call("send_touch", 12, br.get_center(), false, "chaos_brk_up"); drv.call("send_touch", 13, hr.get_center(), false, "chaos_horn_up")

	var ps_c: Node = drv.root.get_node_or_null("ProfileState"); var eb_c: Node = drv.root.get_node_or_null("EventBus")
	if ps_c != null:
		ps_c.set("steering_mode", _GC.SteeringMode.BUTTONS)
		if eb_c != null: eb_c.emit_signal("settings_changed")
		await drv.process_frame
		rects = hud.call("get_hud_layout_rects") as Dictionary
		var bl: Rect2 = rects.get("steer_left", Rect2()) as Rect2; var b_r: Rect2 = rects.get("steer_right", Rect2()) as Rect2
		drv.call("send_touch", 20, bl.get_center(), true, "chaos_btn_l_dn"); drv.call("send_touch", 21, b_r.get_center(), true, "chaos_btn_r_dn")
		await drv.physics_frame
		drv.call("send_touch", 20, bl.get_center(), false, "chaos_btn_l_up"); drv.call("send_touch", 21, b_r.get_center(), false, "chaos_btn_r_up")
		ps_c.set("steering_mode", _GC.SteeringMode.WHEEL)
		if eb_c != null: eb_c.emit_signal("settings_changed")

	drv.set("allow_intentional_pause", true)
	drv.call("send_touch", 22, pr.get_center(), true, "chaos_pause_dn"); drv.call("send_touch", 22, pr.get_center(), false, "chaos_pause_up")
	for _f: int in range(4): await drv.process_frame
	var paused_ok: bool = drv.paused
	var pm: Node = main_n.call("get_pause_menu") as Node
	if pm != null and pm.has_method("close_pause"): pm.call("close_pause")
	drv.paused = false; drv.set("allow_intentional_pause", false)
	for _f2: int in range(4): await drv.process_frame
	drv.call("send_emulated_mouse", pr.get_center(), true, "chaos_emul_pause_dn")
	drv.call("send_emulated_mouse", pr.get_center(), false, "chaos_emul_pause_up")
	for _f3: int in range(4): await drv.process_frame
	var emul_blocked: bool = not drv.paused

	for _w: int in range(30): drv.call("guard_vm_focus_pause", main_n); await drv.physics_frame
	var ped: RefCounted = hud.get("_pedals") as RefCounted; var st_m: RefCounted = hud.get("_steering") as RefCounted
	var act_m: RefCounted = hud.get("_actions") as RefCounted
	var inp_m: RefCounted = act_m.get("_input") as RefCounted if act_m != null else null
	var thr: float = float(ped.get("final_throttle")) if ped != null else 0.0
	var brk: float = float(ped.get("final_brake")) if ped != null else 0.0
	var str_v: float = float(st_m.get("final_steer")) if st_m != null else 0.0
	var horn_on: bool = bool(act_m.get("sent_horn_active")) if act_m != null else false
	var fing_cnt: int = (inp_m.get("active_fingers") as Dictionary).size() if (inp_m != null and inp_m.get("active_fingers") is Dictionary) else 0
	await drv.call("unmount_current_scene")
	var zero_stuck: bool = thr < 0.01 and brk < 0.01 and absf(str_v) < 0.05 and (not horn_on) and fing_cnt == 0
	return {
		"suite": "chaos", "passed": paused_ok and emul_blocked and zero_stuck,
		"paused_ok": paused_ok, "emul_blocked": emul_blocked, "zero_stuck": zero_stuck,
		"residual": {"thr": thr, "brk": brk, "steer": str_v, "horn": horn_on, "fingers": fing_cnt},
	}


static func run_torture_suite(drv: SceneTree, cfg: Dictionary) -> Dictionary:
	var orphans_0: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var route_id: String = str(cfg.get("route", "rt00_test_corridor"))
	var ctx: Dictionary = await drv.call("mount_main_session", route_id, "yard" if route_id == "rt00_test_corridor" else "deo_baoloc_foot", _GC.TimePreset.DAY)
	if not bool(ctx.get("ok", false)): return {"suite": "torture", "passed": false, "reason": "mount_main_failed"}
	var bus_c: Node = ctx["bus_ctrl"] as Node; var phys: Node3D = ctx["phys"] as Node3D

	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(_GC.LIVERY_USER_DIR))
	var bad_liv: String = _GC.LIVERY_USER_DIR + "/qa_corrupt_test.png"
	var f: FileAccess = FileAccess.open(bad_liv, FileAccess.WRITE)
	if f != null: f.store_string("NOT_A_VALID_PNG_HEADER_0123456789_QA_TORTURE"); f.close()
	var rej_corrupt: bool = not bool(bus_c.call("apply_custom_livery", bad_liv))
	var rej_trav: bool = not bool(bus_c.call("apply_custom_livery", _GC.LIVERY_USER_DIR + "/../evil.png"))
	if FileAccess.file_exists(bad_liv): DirAccess.remove_absolute(ProjectSettings.globalize_path(bad_liv))

	var eb_t: Node = drv.root.get_node_or_null("EventBus")
	if eb_t != null: eb_t.emit_signal("sandbox_rescue_requested")
	for _r: int in range(18): await drv.physics_frame
	var upright_ok: bool = phys.global_transform.basis.y.y > 0.90
	var gw_r: int = int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0))
	await drv.call("unmount_current_scene")

	var cycles_ok: bool = true
	for _c: int in range(3):
		var m_ps: PackedScene = load(MENU_SCENE_PATH) as PackedScene
		var m_inst: Node = m_ps.instantiate() if m_ps != null else null
		if m_inst == null: cycles_ok = false; break
		drv.root.add_child(m_inst); drv.current_scene = m_inst
		for _mf: int in range(4): await drv.process_frame
		await drv.call("unmount_current_scene")
		var d_ctx: Dictionary = await drv.call("mount_main_session", "rt00_test_corridor", "yard", _GC.TimePreset.DAY)
		if not bool(d_ctx.get("ok", false)): cycles_ok = false; break
		await drv.call("unmount_current_scene")
	for _df: int in range(8): await drv.process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_0
	return {
		"suite": "torture", "passed": rej_corrupt and rej_trav and upright_ok and gw_r >= 4 and cycles_ok and orphan_delta == 0,
		"livery_corrupt_rejected": rej_corrupt, "livery_traversal_rejected": rej_trav,
		"rescue_upright": upright_ok, "rescue_wheels": gw_r, "lifecycle_3x_ok": cycles_ok, "orphan_delta": orphan_delta,
	}


static func run_rebase_suite(drv: SceneTree, cfg: Dictionary) -> Dictionary:
	var ctx: Dictionary = await drv.call("mount_main_session", str(cfg.get("route", "rt01_saigon_dalat")), "deo_baoloc_foot", _GC.TimePreset.DAY)
	if not bool(ctx.get("ok", false)): return {"suite": "rebase", "passed": false, "reason": "mount_main_failed"}
	var ws: Node = ctx["ws"] as Node; var phys: Node3D = ctx["phys"] as Node3D
	for _t: int in range(12): drv.call("guard_vm_focus_pause", ctx["main"] as Node); await drv.physics_frame
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var g_off: Variant = RenderingServer.global_shader_parameter_get(&"bsvn_world_origin_offset") if Engine.is_editor_hint() else null
	var ss: Node = ws.call("get_sector_streamer") as Node if ws.has_method("get_sector_streamer") else null
	var m_off: Variant = null
	if ss != null and ss.get("_map_mats") is Dictionary:
		var t4l: Variant = (ss.get("_map_mats") as Dictionary).get("terrain_4l", null)
		if t4l is ShaderMaterial: m_off = (t4l as ShaderMaterial).get_shader_parameter("world_origin_offset")
	var shader_sync: bool = ((g_off is Vector3) and (g_off as Vector3).distance_to(roff) <= 0.05) or ((m_off is Vector3) and (m_off as Vector3).distance_to(roff) <= 0.05)
	var rebased_ok: bool = Vector2(roff.x, roff.z).length() >= _GC.ORIGIN_REBASE_THRESHOLD_M
	var bus_near_origin: bool = Vector2(phys.global_position.x, phys.global_position.z).length() < _GC.ORIGIN_REBASE_THRESHOLD_M
	var start_s: float = float((ws.call("get_nearest_route_progress", phys.global_position) as Dictionary).get("s_m", 24040.0))
	var eng_ok: bool = await drv.call("start_engine_and_shift_d_touch", ctx)
	var d_res: Dictionary = await _execute_pure_touch_drive(drv, ctx, start_s, start_s + 70.0, 2.8, false)
	await drv.call("unmount_current_scene")
	return {
		"suite": "rebase", "passed": shader_sync and rebased_ok and bus_near_origin and eng_ok and bool(d_res.get("passed", false)),
		"rebased_gt_8km": rebased_ok, "bus_near_origin": bus_near_origin, "shader_offset_synced": shader_sync,
		"route_world_offset": [snappedf(roff.x, 0.1), snappedf(roff.y, 0.1), snappedf(roff.z, 0.1)],
		"drive_distance_m": float(d_res.get("distance_driven_m", 0.0)),
	}


static func run_cold_start_dlc_suite(drv: SceneTree, cfg: Dictionary) -> Dictionary:
	var manifest_url: String = str(cfg.get("manifest_url", "")).strip_edges()
	var dlc: Node = drv.root.get_node_or_null("DLCManager"); var eb: Node = drv.root.get_node_or_null("EventBus"); var dc: Node = drv.root.get_node_or_null("DataCatalog")
	if manifest_url.is_empty() or dlc == null or eb == null or dc == null:
		return {"suite": "cold_start_dlc", "passed": false, "reason": "missing_url_or_autoloads"}
	dlc.call("delete_pack", RT01_PACK_ID); dlc.call("fetch_manifest", "")
	var clean_base_ok: bool = not bool(dlc.call("is_pack_mounted", RT01_PACK_ID))
	var man_ok: bool = false; var man_code: int = 0
	if manifest_url.to_lower().begins_with("https://"):
		dlc.call("fetch_manifest", manifest_url)
		for _w: int in range(600):
			await drv.process_frame
			for p_h: Variant in (dlc.call("list_packs") as Array):
				if p_h is Dictionary and str((p_h as Dictionary).get("id", "")) == RT01_PACK_ID: man_ok = true; man_code = 200; break
			if man_ok: break
			OS.delay_msec(10)
	else:
		var req := HTTPRequest.new(); req.name = "QaColdStartManifestReq"; req.use_threads = false; req.timeout = 15.0
		drv.root.add_child(req)
		var st_m: Dictionary = {"done": false, "res": -1, "code": 0, "body": PackedByteArray()}
		req.request_completed.connect(func(r: int, c: int, _h: PackedStringArray, b: PackedByteArray) -> void:
			st_m["done"] = true; st_m["res"] = r; st_m["code"] = c; st_m["body"] = b
		)
		var rerr: Error = req.request(manifest_url); var t0: int = Time.get_ticks_msec()
		while rerr == OK and not bool(st_m["done"]) and Time.get_ticks_msec() - t0 < 15000:
			await drv.process_frame; OS.delay_msec(5)
		req.get_parent().remove_child(req); req.free(); man_code = int(st_m["code"])
		if int(st_m["res"]) == HTTPRequest.RESULT_SUCCESS and man_code == 200:
			dlc.call("_on_remote_manifest_fetched", true, (st_m["body"] as PackedByteArray).get_string_from_utf8()); man_ok = true
	if not (clean_base_ok and man_ok):
		return {"suite": "cold_start_dlc", "passed": false, "clean_base": clean_base_ok, "manifest_ok": man_ok, "http_code": man_code}

	var spy: Dictionary = {"mounted": false, "err": false, "max_bytes": 0, "reloads": 0}
	var on_st := func(pid: String, st: int) -> void:
		if pid == RT01_PACK_ID:
			if st == _GC.DlcPackStatus.MOUNTED: spy["mounted"] = true
			elif st == _GC.DlcPackStatus.ERROR: spy["err"] = true
	var on_pr := func(pid: String, dl: int, _tot: int) -> void:
		if pid == RT01_PACK_ID: spy["max_bytes"] = maxi(int(spy["max_bytes"]), dl)
	var on_rl := func() -> void: spy["reloads"] = int(spy["reloads"]) + 1
	eb.dlc_pack_status_changed.connect(on_st); eb.dlc_pack_progress.connect(on_pr); eb.content_registry_reloaded.connect(on_rl)
	var dl_err: Error = dlc.call("download_pack", RT01_PACK_ID) as Error; var t_dl: int = Time.get_ticks_msec()
	while dl_err == OK and not bool(spy["mounted"]) and not bool(spy["err"]) and Time.get_ticks_msec() - t_dl < 120000:
		await drv.process_frame
	eb.dlc_pack_status_changed.disconnect(on_st); eb.dlc_pack_progress.disconnect(on_pr); eb.content_registry_reloaded.disconnect(on_rl)

	var mounted_ok: bool = bool(spy["mounted"]) and bool(dlc.call("is_pack_mounted", RT01_PACK_ID))
	var pck_disk: bool = FileAccess.file_exists("user://dlc/pack_rt01_saigon_dalat.pck")
	if int(spy["reloads"]) == 0: dc.call("refresh_from_mounted_dlc")
	var rt01_meta: Dictionary = dc.call("get_route_by_id", "rt01_saigon_dalat") as Dictionary
	var drive_ok: bool = false; var drive_m_done: float = 0.0
	if mounted_ok and not rt01_meta.is_empty():
		var ctx: Dictionary = await drv.call("mount_main_session", "rt01_saigon_dalat", "deo_baoloc_foot", _GC.TimePreset.DAY)
		if bool(ctx.get("ok", false)):
			var ws: Node = ctx["ws"] as Node
			var s0: float = float((ws.call("get_nearest_route_progress", (ctx["phys"] as Node3D).global_position) as Dictionary).get("s_m", 24040.0))
			var eng_ok: bool = await drv.call("start_engine_and_shift_d_touch", ctx)
			var dres: Dictionary = await _execute_pure_touch_drive(drv, ctx, s0, s0 + 48.0, 2.8, false)
			drive_m_done = float(dres.get("distance_driven_m", 0.0))
			drive_ok = eng_ok and drive_m_done >= 40.0 and int(dres.get("speed_traps", 0)) == 0
			await drv.call("capture_png", "scen_cold_dlc_drive.png"); await drv.call("unmount_current_scene")
	return {
		"suite": "cold_start_dlc", "passed": clean_base_ok and man_ok and dl_err == OK and mounted_ok and pck_disk and drive_ok,
		"clean_base": clean_base_ok, "manifest_http_code": man_code, "download_err": int(dl_err),
		"mounted": mounted_ok, "pck_on_disk": pck_disk, "last_error": str(dlc.call("get_last_error", RT01_PACK_ID)),
		"downloaded_bytes": int(spy["max_bytes"]), "catalog_reloads": int(spy["reloads"]),
		"drive_distance_m": snappedf(drive_m_done, 0.1), "drive_ok": drive_ok,
	}


static func run_s7_traffic_econ_suite(drv: SceneTree, cfg: Dictionary) -> Dictionary:
	var route_id: String = str(cfg.get("route", "rt01_saigon_dalat"))
	var ctx: Dictionary = await drv.call("mount_main_session", route_id, "yard" if route_id == "rt00_test_corridor" else "deo_baoloc_foot", _GC.TimePreset.DAY)
	if not bool(ctx.get("ok", false)): return {"suite": "s7_traffic_econ", "passed": false, "reason": "mount_main_failed"}
	var main_n: Node = ctx["main"] as Node; var actors: Array[Node3D] = []
	_find_dynamic_traffic_actors(main_n, actors)
	var traffic_status: String = "TRAFFIC_AI_READY_HOOK (0 dynamic actors in v0.2.x)"; var deadlocks: int = 0
	if not actors.is_empty():
		var stall_t: Dictionary = {}; var prev_p: Dictionary = {}
		for a: Node3D in actors: prev_p[a.get_instance_id()] = a.global_position; stall_t[a.get_instance_id()] = 0.0
		for _step: int in range(56):
			for _f: int in range(15): drv.call("guard_vm_focus_pause", main_n); await drv.physics_frame
			for a: Node3D in actors:
				if not is_instance_valid(a): continue
				var aid: int = a.get_instance_id()
				var spd: float = a.global_position.distance_to(prev_p.get(aid, a.global_position) as Vector3) / 0.25
				prev_p[aid] = a.global_position
				if spd < 0.20 and not bool(a.get_meta("stopped_at_red_light", false)):
					stall_t[aid] = float(stall_t[aid]) + 0.25
					if float(stall_t[aid]) > 12.0: deadlocks += 1
				else: stall_t[aid] = 0.0
		traffic_status = "LIVE_TRAFFIC_MONITORED (%d actors, %d deadlocks)" % [actors.size(), deadlocks]
	var ps7: Node = drv.root.get_node_or_null("ProfileState")
	var bal0_ok: bool = ps7 != null and int(ps7.get("balance_vnd")) >= 0
	var fuel_econ: Dictionary = await _verify_live_fuel_pad_refuel(drv, ctx)
	var bal1_ok: bool = ps7 != null and int(ps7.get("balance_vnd")) >= 0
	await drv.call("unmount_current_scene")
	return {
		"suite": "s7_traffic_econ", "passed": deadlocks == 0 and bal0_ok and bal1_ok and bool(fuel_econ.get("passed", false)),
		"dynamic_actors": actors.size(), "deadlocks": deadlocks, "traffic_status": traffic_status,
		"balance_non_negative": bal0_ok and bal1_ok, "fuel_economy": fuel_econ,
	}


static func _find_dynamic_traffic_actors(node: Node, out: Array[Node3D]) -> void:
	if node == null or not is_instance_valid(node): return
	var mask: int = _GC.LAYER_TRAFFIC_VEHICLE | _GC.LAYER_MOTORBIKE_AI
	if node is CollisionObject3D and ((node as CollisionObject3D).collision_layer & mask) != 0 and node is Node3D:
		out.append(node as Node3D)
	elif node is Node3D and (node.is_in_group("traffic_vehicle") or node.is_in_group("motorbike_ai")):
		out.append(node as Node3D)
	for ch: Node in node.get_children(): _find_dynamic_traffic_actors(ch, out)


static func _pick_zone_for_s(route_id: String, s_m: float) -> String:
	if route_id == "rt00_test_corridor": return "yard"
	if s_m >= 23972.0: return "deo_baoloc_foot"
	if s_m >= 22920.0: return "tt_damri"
	if s_m >= 20760.0: return "deo_chuoi"
	return "madagui" if s_m >= 19400.0 else "bxmd_moi"
