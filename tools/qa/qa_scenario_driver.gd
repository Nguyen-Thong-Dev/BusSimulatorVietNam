extends SceneTree

# Pillar 3 Reusable Read-Only QA Scenario Driver (v0.2.28+, ADR-0005 Rev 2).
# CLI: --script res://tools/qa/qa_scenario_driver.gd --
#      --mode=<full|e2e|chaos|torture|rebase|cold_start_dlc|s7_traffic_econ>
#      --out-dir=<abs_path> [--route=rt01_saigon_dalat] [--start-s=22750]
#      [--drive-m=1600] [--manifest-url=http://127.0.0.1:<port>/dlc_manifest.json]

const _GC := preload("res://core/GameConstants.gd")
const _Suites := preload("res://tools/qa/qa_scenario_suites.gd")

const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const RT01_DIST_PCK: String = "res://dist/dlc/pack_rt01_saigon_dalat.pck"
const INPUT_LOG_CAP: int = 20

var is_headless: bool = false
var allow_intentional_pause: bool = false
var vm_focus_resumes: int = 0
var total_touch_inputs: int = 0
var emulation_events_injected: int = 0
var input_log: Array[Dictionary] = []
var captured_pngs: Array[String] = []
var anomaly_captures: Array[Dictionary] = []

var _out_dir: String = ""
var _had_save: bool = false
var _orig_save_txt: String = ""
var _saved_prof_dict: Dictionary = {}
var _dlc_backup_abs: String = ""
var _dlc_isolated: bool = false


func _initialize() -> void:
	call_deferred("_run_driver")


func _parse_args() -> Dictionary:
	var cfg: Dictionary = {
		"mode": "e2e", "out_dir": "", "route": "rt01_saigon_dalat",
		"start_s": 22750.0, "drive_m": 1600.0, "manifest_url": "",
	}
	var args: PackedStringArray = OS.get_cmdline_user_args()
	args.append_array(OS.get_cmdline_args())
	var i: int = 0
	while i < args.size():
		var a: String = args[i].strip_edges()
		if a.begins_with("--mode="): cfg["mode"] = a.substr(7).strip_edges().to_lower()
		elif a == "--mode" and i + 1 < args.size(): i += 1; cfg["mode"] = args[i].strip_edges().to_lower()
		elif a.begins_with("--out-dir="): cfg["out_dir"] = a.substr(10).strip_edges()
		elif a == "--out-dir" and i + 1 < args.size(): i += 1; cfg["out_dir"] = args[i].strip_edges()
		elif a.begins_with("--route="): cfg["route"] = a.substr(8).strip_edges()
		elif a == "--route" and i + 1 < args.size(): i += 1; cfg["route"] = args[i].strip_edges()
		elif a.begins_with("--start-s="): cfg["start_s"] = float(a.substr(10))
		elif a == "--start-s" and i + 1 < args.size(): i += 1; cfg["start_s"] = float(args[i])
		elif a.begins_with("--drive-m="): cfg["drive_m"] = float(a.substr(10))
		elif a == "--drive-m" and i + 1 < args.size(): i += 1; cfg["drive_m"] = float(args[i])
		elif a.begins_with("--manifest-url="): cfg["manifest_url"] = a.substr(15).strip_edges()
		elif a == "--manifest-url" and i + 1 < args.size(): i += 1; cfg["manifest_url"] = args[i].strip_edges()
		i += 1
	if str(cfg["out_dir"]).is_empty():
		cfg["out_dir"] = ProjectSettings.globalize_path("user://qa_scenario_out")
	return cfg


func _run_driver() -> void:
	var cfg: Dictionary = _parse_args()
	var mode: String = str(cfg["mode"])
	_out_dir = str(cfg["out_dir"])
	DirAccess.make_dir_recursive_absolute(_out_dir)

	is_headless = DisplayServer.get_name().to_lower().contains("headless")
	if not is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
		DisplayServer.window_set_size(Vector2i(1280, 720))
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	print("=== BSVN PILLAR 3 QA SCENARIO DRIVER (mode=%s, route=%s, headless=%s) ===" % [mode, str(cfg["route"]), str(is_headless)])
	_backup_user_state(mode == "cold_start_dlc")
	if mode != "cold_start_dlc":
		_ensure_rt01_mounted_if_needed(str(cfg["route"]))

	var results: Array[Dictionary] = []
	var suite_list: Array[String] = []
	if mode == "full":
		suite_list = ["e2e", "chaos", "torture", "rebase", "s7_traffic_econ"]
	else:
		suite_list = [mode]

	for sname: String in suite_list:
		var r: Dictionary = {}
		match sname:
			"e2e": r = await _Suites.run_e2e_drive(self, cfg)
			"chaos": r = await _Suites.run_chaos_suite(self, cfg)
			"torture": r = await _Suites.run_torture_suite(self, cfg)
			"rebase": r = await _Suites.run_rebase_suite(self, cfg)
			"cold_start_dlc": r = await _Suites.run_cold_start_dlc_suite(self, cfg)
			"s7_traffic_econ": r = await _Suites.run_s7_traffic_econ_suite(self, cfg)
			_: r = {"suite": sname, "passed": false, "reason": "unknown_mode"}
		results.append(r)
		var ok_tag: String = "PASS" if bool(r.get("passed", false)) else "FAIL"
		print("  [%s] Suite '%s': %s" % [ok_tag, sname, JSON.stringify(r)])

	await unmount_current_scene()
	_restore_user_state()
	for _df: int in range(8):
		await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	var passed_cnt: int = 0
	var failed_cnt: int = 0
	for r: Dictionary in results:
		if bool(r.get("passed", false)):
			passed_cnt += 1
		else:
			failed_cnt += 1
	if orphan_delta != 0:
		failed_cnt += 1
		print("  [FAIL] Zero orphan leaks :: delta=%d" % orphan_delta)
	else:
		passed_cnt += 1
		print("  [PASS] Zero orphan leaks (delta=0)")

	var report: Dictionary = {
		"mode": mode, "route": str(cfg["route"]), "is_headless": is_headless,
		"passed_suites": passed_cnt, "failed_suites": failed_cnt,
		"orphan_delta": orphan_delta, "vm_focus_resumes": vm_focus_resumes,
		"total_touch_inputs": total_touch_inputs,
		"emulation_events_injected": emulation_events_injected,
		"captured_pngs": captured_pngs, "anomaly_captures": anomaly_captures,
		"last_20_inputs": input_log, "suites": results,
	}
	var rep_path: String = _out_dir.path_join("qa_scenario_report.json")
	var rf: FileAccess = FileAccess.open(rep_path, FileAccess.WRITE)
	if rf != null:
		rf.store_string(JSON.stringify(report, "  "))
		rf.close()

	print("SUMMARY: PASSED=%d FAILED=%d VM_FOCUS_RESUMES=%d TOUCHES=%d ORPHANS=%d REPORT=%s" % [
		passed_cnt, failed_cnt, vm_focus_resumes, total_touch_inputs, orphan_delta, rep_path
	])
	quit(0 if failed_cnt == 0 else 1)


# --- VM Anti-Auto-Pause Protection (Harness-Only) ---
func guard_vm_focus_pause(main_inst: Node) -> bool:
	if allow_intentional_pause:
		return false
	var resumed: bool = false
	if main_inst != null and is_instance_valid(main_inst):
		var pm: Node = main_inst.call("get_pause_menu") as Node if main_inst.has_method("get_pause_menu") else main_inst.find_child("PauseMenu", true, false)
		if pm != null and is_instance_valid(pm):
			var is_open: bool = (pm is CanvasItem and (pm as CanvasItem).visible) or (pm.has_method("is_open") and bool(pm.call("is_open")))
			if is_open:
				if pm.has_method("close_pause"):
					pm.call("close_pause")
				elif pm is CanvasItem:
					(pm as CanvasItem).visible = false
				resumed = true
		var hud: Node = main_inst.call("get_driving_hud") as Node if main_inst.has_method("get_driving_hud") else null
		if resumed and hud != null and is_instance_valid(hud) and hud.has_method("set_hud_visible_for_modal"):
			hud.call("set_hud_visible_for_modal", true)
	if paused:
		paused = false
		resumed = true
	if resumed:
		vm_focus_resumes += 1
	return resumed


# --- 100% Pure Mobile Multi-Touch Input Dispatchers ---
func _record_input(kind: String, idx: int, pos: Vector2, pressed: bool, label: String) -> void:
	input_log.append({
		"t_ms": Time.get_ticks_msec(), "kind": kind, "idx": idx,
		"x": snappedf(pos.x, 0.1), "y": snappedf(pos.y, 0.1), "pressed": pressed, "lbl": label,
	})
	if input_log.size() > INPUT_LOG_CAP:
		input_log.pop_front()


func send_touch(index: int, pos: Vector2, pressed: bool, label: String = "") -> void:
	var ev := InputEventScreenTouch.new()
	ev.index = index
	ev.position = pos
	ev.pressed = pressed
	root.push_input(ev)
	total_touch_inputs += 1
	_record_input("touch", index, pos, pressed, label)


func send_drag(index: int, pos: Vector2, rel: Vector2, label: String = "") -> void:
	var ev := InputEventScreenDrag.new()
	ev.index = index
	ev.position = pos
	ev.relative = rel
	root.push_input(ev)
	total_touch_inputs += 1
	_record_input("drag", index, pos, true, label)


func send_emulated_mouse(pos: Vector2, pressed: bool, label: String = "") -> void:
	var ev := InputEventMouseButton.new()
	ev.device = InputEvent.DEVICE_ID_EMULATION
	ev.button_index = MOUSE_BUTTON_LEFT
	ev.position = pos
	ev.pressed = pressed
	root.push_input(ev)
	emulation_events_injected += 1
	_record_input("emul_mouse", -1, pos, pressed, label)


func tap_rect(hud: Control, rect_key: String, finger_id: int = 5) -> bool:
	if hud == null or not is_instance_valid(hud):
		return false
	var rects: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
	var r: Variant = rects.get(rect_key, Rect2())
	if not (r is Rect2) or (r as Rect2).size.x <= 1.0:
		return false
	var c: Vector2 = (r as Rect2).get_center()
	send_touch(finger_id, c, true, "tap_%s_dn" % rect_key)
	await process_frame
	await process_frame
	send_touch(finger_id, c, false, "tap_%s_up" % rect_key)
	await process_frame
	await process_frame
	return true


func start_engine_and_shift_d_touch(ctx: Dictionary) -> bool:
	var main_n: Node = ctx["main"] as Node
	var phys: Node3D = ctx["phys"] as Node3D
	var hud: Control = ctx["hud"] as Control
	guard_vm_focus_pause(main_n)
	await process_frame
	if not bool(phys.call("is_engine_running")):
		var tapped_auto: bool = await tap_rect(hud, "engine_auto", 6)
		if not tapped_auto:
			await tap_rect(hud, "more_drawer", 6)
			await tap_rect(hud, "engine_btn", 6)
			await tap_rect(hud, "more_drawer", 6)
		for _t: int in range(130):
			guard_vm_focus_pause(main_n)
			await physics_frame
			if bool(phys.call("is_engine_running")):
				break
	if int(phys.call("get_auto_gear")) != _GC.AutoGear.DRIVE:
		await tap_rect(hud, "auto_D", 7)
		for _g: int in range(6):
			guard_vm_focus_pause(main_n)
			await physics_frame
	if bool(phys.call("get_parking_brake")):
		await tap_rect(hud, "parking", 7)
		for _p: int in range(6):
			guard_vm_focus_pause(main_n)
			await physics_frame
	return bool(phys.call("is_engine_running")) and int(phys.call("get_auto_gear")) == _GC.AutoGear.DRIVE and (not bool(phys.call("get_parking_brake")))


# --- Scene Session Mount, Initial Placement & Teardown ---
func mount_main_session(route_id: String, zone_id: String, time_preset: int = 0) -> Dictionary:
	await unmount_current_scene()
	var ps: Node = root.get_node_or_null("ProfileState")
	if ps != null:
		ps.call("reset_to_defaults")
		ps.set("graphics_quality", "medium")
		ps.set("shadow_quality", "high")
		ps.set("dynamic_day_night_cycle", false)
		ps.set("steering_mode", _GC.SteeringMode.WHEEL)
		ps.set("gearbox_mode", _GC.GearboxMode.AUTO)
		ps.set("pending_launch_config", {
			"route_id": route_id, "zone_id": zone_id, "time_preset": time_preset, "wet": false,
		})
	var main_ps: PackedScene = load(MAIN_SCENE_PATH) as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst == null:
		return {"ok": false}
	root.add_child(main_inst)
	current_scene = main_inst
	for _f: int in range(6):
		await process_frame
	for _p: int in range(18):
		guard_vm_focus_pause(main_inst)
		await physics_frame
	await process_frame
	var ws: Node = main_inst.call("get_world_streamer") as Node
	var bus_c: Node = main_inst.call("get_bus_controller") as Node
	var phys: Node3D = bus_c.call("get_physics") as Node3D if bus_c != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var fic: Node = main_inst.call("get_field_interact_controller") as Node if main_inst.has_method("get_field_interact_controller") else null
	if ws != null:
		var t0: int = Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 8000:
			guard_vm_focus_pause(main_inst)
			await process_frame
			var st: Dictionary = ws.call("get_world_stats") as Dictionary
			if int(st.get("pending_sector_loads", 0)) == 0:
				break
			OS.delay_msec(10)
	if main_inst == null or ws == null or bus_c == null or phys == null or hud == null:
		return {"ok": false}
	return {"ok": true, "main": main_inst, "ws": ws, "bus_ctrl": bus_c, "phys": phys, "hud": hud, "fic": fic}


func place_bus_initial_spawn(ctx: Dictionary, xf: Transform3D) -> void:
	var main_n: Node = ctx["main"] as Node
	var ws: Node = ctx["ws"] as Node
	var bus_c: Node = ctx["bus_ctrl"] as Node
	var phys: Node3D = ctx["phys"] as Node3D
	var hud: Control = ctx["hud"] as Control
	guard_vm_focus_pause(main_n)
	bus_c.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_c.call("set_auto_gear", _GC.AutoGear.PARK)
	bus_c.call("set_parking_brake", true)
	bus_c.call("teleport_to_transform", xf)
	for _i: int in range(16):
		guard_vm_focus_pause(main_n)
		await physics_frame
	ws.call("update_focus_position", phys.global_position, true)
	hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 6000:
		guard_vm_focus_pause(main_n)
		await process_frame
		if int((ws.call("get_world_stats") as Dictionary).get("pending_sector_loads", 0)) == 0:
			break
		OS.delay_msec(10)


func unmount_current_scene() -> void:
	if current_scene != null and is_instance_valid(current_scene):
		var sc: Node = current_scene
		current_scene = null
		if sc.get_parent() != null:
			sc.get_parent().remove_child(sc)
		sc.queue_free()
	paused = false
	for _f: int in range(6):
		await process_frame


# --- PNG & Suite S6 Anomaly Capture ---
func capture_png(filename: String) -> String:
	if is_headless or _out_dir.is_empty():
		return ""
	for _f: int in range(4):
		await process_frame
	await RenderingServer.frame_post_draw
	var img: Image = root.get_texture().get_image()
	var out_p: String = _out_dir.path_join(filename)
	if img != null and img.save_png(out_p) == OK:
		captured_pngs.append(out_p)
		return out_p
	return ""


func capture_anomaly(reason_tag: String) -> void:
	var clean_tag: String = reason_tag.replace(" ", "_").replace("/", "_")
	var fn: String = "anom_%s_%d.png" % [clean_tag, anomaly_captures.size()]
	var png_p: String = await capture_png(fn)
	anomaly_captures.append({"reason": reason_tag, "png": png_p, "last_20_inputs": input_log.duplicate(true)})


# --- User Profile & DLC Backup / Restore Helpers ---
func _ensure_rt01_mounted_if_needed(route_id: String) -> void:
	if route_id != "rt01_saigon_dalat":
		return
	if ResourceLoader.exists("res://assets/routes_baked/rt01_saigon_dalat/seg_05_deo_baoloc.scn"):
		return
	var abs_pck: String = ProjectSettings.globalize_path(RT01_DIST_PCK)
	if FileAccess.file_exists(abs_pck):
		if ProjectSettings.load_resource_pack(abs_pck, false):
			var dc: Node = root.get_node_or_null("DataCatalog")
			if dc != null and dc.has_method("refresh_from_mounted_dlc"):
				dc.call("refresh_from_mounted_dlc")


func _backup_user_state(isolate_dlc: bool) -> void:
	var ps: Node = root.get_node_or_null("ProfileState")
	_had_save = FileAccess.file_exists(_GC.SAVE_FILE_PATH)
	_orig_save_txt = FileAccess.get_file_as_string(_GC.SAVE_FILE_PATH) if _had_save else ""
	_saved_prof_dict = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if not isolate_dlc:
		return
	_dlc_isolated = true
	_dlc_backup_abs = ProjectSettings.globalize_path("user://qa_dlc_backup_%d" % Time.get_ticks_msec())
	DirAccess.make_dir_recursive_absolute(_dlc_backup_abs)
	for pair: Array in [[_GC.DLC_USER_DIR, "dlc"], [_GC.DLC_TMP_DIR, "dlc_tmp"]]:
		var src_abs: String = ProjectSettings.globalize_path(str(pair[0]))
		if DirAccess.dir_exists_absolute(src_abs):
			_copy_dir_recursive(src_abs, _dlc_backup_abs.path_join(str(pair[1])))
			_remove_dir_recursive(src_abs)


func _restore_user_state() -> void:
	if _dlc_isolated:
		var dlc: Node = root.get_node_or_null("DLCManager")
		if dlc != null:
			dlc.call("delete_pack", "pack_rt01_saigon_dalat")
		for pair: Array in [[_GC.DLC_USER_DIR, "dlc"], [_GC.DLC_TMP_DIR, "dlc_tmp"]]:
			var dst_abs: String = ProjectSettings.globalize_path(str(pair[0]))
			_remove_dir_recursive(dst_abs)
			var bak_sub: String = _dlc_backup_abs.path_join(str(pair[1]))
			if DirAccess.dir_exists_absolute(bak_sub):
				_copy_dir_recursive(bak_sub, dst_abs)
		_remove_dir_recursive(_dlc_backup_abs)
		_dlc_isolated = false
	var ps: Node = root.get_node_or_null("ProfileState")
	if _had_save:
		var f: FileAccess = FileAccess.open(_GC.SAVE_FILE_PATH, FileAccess.WRITE)
		if f != null:
			f.store_string(_orig_save_txt)
			f.close()
	elif FileAccess.file_exists(_GC.SAVE_FILE_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_GC.SAVE_FILE_PATH))
	if ps != null and not _saved_prof_dict.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", _saved_prof_dict)


static func _copy_dir_recursive(src_abs: String, dst_abs: String) -> void:
	DirAccess.make_dir_recursive_absolute(dst_abs)
	var da: DirAccess = DirAccess.open(src_abs)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	if da.list_dir_begin() != OK:
		return
	var entry: String = da.get_next()
	while not entry.is_empty():
		var s: String = src_abs.path_join(entry)
		var d: String = dst_abs.path_join(entry)
		if da.current_is_dir():
			_copy_dir_recursive(s, d)
		else:
			var sf: FileAccess = FileAccess.open(s, FileAccess.READ)
			var df: FileAccess = FileAccess.open(d, FileAccess.WRITE)
			if sf != null and df != null:
				var rem: int = sf.get_length()
				while rem > 0:
					var buf: PackedByteArray = sf.get_buffer(mini(1048576, rem))
					if buf.is_empty(): break
					df.store_buffer(buf); rem -= buf.size()
			if df != null: df.close()
			if sf != null: sf.close()
		entry = da.get_next()
	da.list_dir_end()


static func _remove_dir_recursive(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var dirs: Array[String] = []
	var files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			var p: String = abs_dir.path_join(entry)
			if da.current_is_dir(): dirs.append(p)
			else: files.append(p)
			entry = da.get_next()
		da.list_dir_end()
	for sub: String in dirs:
		_remove_dir_recursive(sub)
	for fp: String in files:
		DirAccess.remove_absolute(fp)
	DirAccess.remove_absolute(abs_dir)
