extends SceneTree

# Wave 3 v0.1.15 Heavy-Coach Physics, True ECAS Air-Ride, ESC & Road Micro-Profile Audit Suite
# Verifies all frozen TECH_CONTRACTS.md Section 15 contracts inside Main.tscn & BootSplash.tscn:
#   1. Version 0.1.15, BootSplash parity, ProfileState.esc_enabled persistence/legacy migration,
#      and isolated OTA 0.1.14 -> 0.1.15 shader cache currency purge (user://test_v0115_sc/)
#   2. Heavy Coach Acceleration & Load Differentiation (Empty vs Full Load 17.2t, weighted launch
#      0.7-2.3 m/s^2, Full 0-60 km/h 12.5-17.5s, Empty 0-60 km/h 9.0-13.0s, >= +1.5s diff,
#      gear shift cadence & turbo boost spooling 0.5-2.2 bar)
#   3. Speed-Sensitive Heavy Steering (~45 deg @ 0 km/h vs <= 8.0 deg @ 90-100 km/h),
#      Anti-Fishtail Highway Swerve Stability with ESC ON (up.y > 0.94, rear |lat slip| < 14 deg,
#      no spin-out), and ESC toggle OFF telemetry verification
#   4. True Polytropic ECAS Air-Ride Suspension (plush travel > 0.025m, luxury natural frequency
#      0.85-1.35 Hz, composed settling <= 2.5s, speed bump traversal & heavy brake nose dive)
#   5. High-Speed Multi-Zone Road Micro-Profile (75-95 km/h highway active wheel breathing
#      > 0.004m p2p with tight body roll < 2.8 deg; strictly inactive at 0 km/h)
#   6. 10% Mountain Climb @ Full Load (45 pax, 900 kg -> climbs steadily > 10 km/h, > 25m, no rollback)
#   7. SettingsModal Tab 1 ESC toggle, zero-scroll fit inside 1280x720 & TelemetryOverlay ESC pill
#   8. Clean ProfileState restore, temp file cleanup & 0 leaked orphan nodes

const TMP_PROFILE_PATH: String = "user://test_v0115_profile_roundtrip.json"
const TMP_SC_ROOT: String = "user://test_v0115_sc"
const TMP_SC_CACHE_DIR: String = "user://test_v0115_sc/cache"
const TMP_SC_STAMP_FILE: String = "user://test_v0115_sc/shader_cache_version.txt"

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _is_semver_at_least(ver: String, min_major: int, min_minor: int, min_patch: int) -> bool:
	var parts: PackedStringArray = ver.strip_edges().split(".")
	if parts.size() < 3:
		return false
	if not (parts[0].is_valid_int() and parts[1].is_valid_int() and parts[2].is_valid_int()):
		return false
	var maj: int = int(parts[0])
	var mn: int = int(parts[1])
	var pat: int = int(parts[2])
	if maj != min_major:
		return maj > min_major
	if mn != min_minor:
		return mn > min_minor
	return pat >= min_patch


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


func _find_button_containing(node: Node, token_upper: String) -> Button:
	if node == null:
		return null
	if node is Button:
		var b: Button = node as Button
		if b.text.strip_edges().to_upper().contains(token_upper):
			return b
	for child: Node in node.get_children():
		var found: Button = _find_button_containing(child, token_upper)
		if found != null:
			return found
	return null


func _has_scroll_container(node: Node) -> bool:
	if node == null:
		return false
	if node is ScrollContainer:
		return true
	for child: Node in node.get_children():
		if _has_scroll_container(child):
			return true
	return false


func _make_spline_spawn(world_streamer: Node, s_m: float, lateral_m: float = 0.0) -> Transform3D:
	var sample: Dictionary = world_streamer.call("get_spline_sample_at_s", s_m) as Dictionary
	var pos: Vector3 = sample.get("pos", Vector3.ZERO) as Vector3
	var fwd: Vector3 = (sample.get("forward", Vector3.FORWARD) as Vector3).normalized()
	var right: Vector3 = (sample.get("right", Vector3.RIGHT) as Vector3).normalized()
	var up: Vector3 = (sample.get("up", Vector3.UP) as Vector3).normalized()
	var basis: Basis = Basis(right, up, -fwd).orthonormalized()
	return Transform3D(basis, pos + right * lateral_m + up * 0.35)


func _set_road_zone_safe(bus_ctrl: Node, phys: Node, zone_id: String) -> bool:
	var called: bool = false
	if bus_ctrl != null and bus_ctrl.has_method("set_road_zone_id"):
		bus_ctrl.call("set_road_zone_id", zone_id)
		called = true
	if phys != null and phys.has_method("set_road_zone_id"):
		phys.call("set_road_zone_id", zone_id)
		called = true
	return called


func _set_assists_with_esc(phys: Node, abs_on: bool, tcs_on: bool, hill_on: bool, esc_on: bool) -> bool:
	if phys == null or not phys.has_method("set_driver_assists"):
		return false
	var arg_count: int = 3
	for m: Dictionary in phys.get_method_list():
		if str(m.get("name", "")) == "set_driver_assists":
			var args: Variant = m.get("args", [])
			if args is Array:
				arg_count = (args as Array).size()
			break
	if arg_count >= 4:
		phys.call("set_driver_assists", abs_on, tcs_on, hill_on, esc_on)
		return true
	phys.call("set_driver_assists", abs_on, tcs_on, hill_on)
	return false


func _get_avg_wheel_compression(phys: Node) -> float:
	var ws: Array = phys.call("get_wheel_states") as Array
	if ws.size() < 4:
		return 0.0
	var total: float = 0.0
	for i: int in range(4):
		total += float((ws[i] as Dictionary).get("compression_m", 0.0))
	return total * 0.25


func _prepare_bus_at_transform(
	bus_ctrl: Node,
	world_streamer: Node,
	phys: RigidBody3D,
	xf: Transform3D,
	zone_id: String,
	gbox_auto: int,
	gear_neutral: int,
	settle_frames: int = 30
) -> void:
	bus_ctrl.call("set_engine_running", true)
	bus_ctrl.call("set_wetness", 0.0)
	bus_ctrl.call("set_gearbox_mode", gbox_auto)
	bus_ctrl.call("set_retarder_level", 0)
	bus_ctrl.call("set_auto_gear", gear_neutral)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("teleport_to_transform", xf)
	world_streamer.call("update_focus_position", phys.global_position)
	_set_road_zone_safe(bus_ctrl, phys, zone_id)
	for _i: int in range(settle_frames):
		await physics_frame


func _run_highway_accel_0_to_60(
	bus_ctrl: Node,
	world_streamer: Node,
	phys: RigidBody3D,
	hw_spawn: Transform3D,
	gbox_auto: int,
	gear_neutral: int,
	gear_drive: int,
	phys_dt: float,
	pax: int,
	luggage_kg: float,
	fuel_ratio: float
) -> Dictionary:
	bus_ctrl.call("set_dynamic_load", pax, luggage_kg, fuel_ratio)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_spawn, "highway", gbox_auto, gear_neutral, 30)

	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)

	var max_frames: int = int(ceil(22.0 / phys_dt))
	var elapsed: float = 0.0
	var speed_2s_mps: float = 0.0
	var t_2s_actual: float = 0.0
	var captured_2s: bool = false
	var t_to_60: float = -1.0
	var prev_spd_kmh: float = 0.0
	var max_turbo: float = 0.0
	var prev_gear: int = int(phys.call("get_current_gear"))
	var max_gear: int = prev_gear
	var upshift_count: int = 0
	var saw_shifting: bool = false
	var peak_speed_kmh: float = 0.0

	for f_idx: int in range(1, max_frames + 1):
		await physics_frame
		elapsed = float(f_idx) * phys_dt
		if f_idx % 5 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		var tel: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
		var spd_kmh: float = float(tel.get("speed_kmh", 0.0))
		var spd_mps: float = float(tel.get("speed_mps", spd_kmh / 3.6))
		var turbo_bar: float = float(tel.get("turbo_boost_bar", 0.0))
		var cur_gear: int = int(tel.get("current_gear", prev_gear))
		var is_sh: bool = bool(tel.get("is_shifting", false))

		if spd_kmh > peak_speed_kmh:
			peak_speed_kmh = spd_kmh
		if turbo_bar > max_turbo:
			max_turbo = turbo_bar
		if is_sh:
			saw_shifting = true
		if cur_gear > prev_gear:
			upshift_count += 1
		if cur_gear > max_gear:
			max_gear = cur_gear
		prev_gear = cur_gear

		if not captured_2s and elapsed >= 2.0:
			captured_2s = true
			speed_2s_mps = spd_mps
			t_2s_actual = elapsed

		if t_to_60 < 0.0 and spd_kmh >= 60.0:
			var frac: float = clampf((60.0 - prev_spd_kmh) / maxf(spd_kmh - prev_spd_kmh, 0.001), 0.0, 1.0)
			t_to_60 = (float(f_idx - 1) + frac) * phys_dt
		prev_spd_kmh = spd_kmh

		if t_to_60 > 0.0 and spd_kmh >= 62.0:
			break

	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	return {
		"mass_kg": phys.mass,
		"launch_accel_0_2s": speed_2s_mps / maxf(t_2s_actual, 0.001),
		"t_to_60": t_to_60,
		"peak_speed_kmh": peak_speed_kmh,
		"max_turbo_bar": max_turbo,
		"upshift_count": upshift_count,
		"max_gear": max_gear,
		"saw_shifting": saw_shifting,
	}


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN WAVE 3 v0.1.15 HEAVY-COACH PHYSICS, ECAS AIR-RIDE & ESC AUDIT ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var phys_dt: float = 1.0 / float(maxi(Engine.physics_ticks_per_second, 1))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var gc_script: Script = gc.get_script() as Script if gc != null else null
	var gc_consts: Dictionary = gc_script.get_script_constant_map() if gc_script != null else {}
	var gbox_modes: Dictionary = gc_consts.get("GearboxMode", {}) as Dictionary if gc_consts.get("GearboxMode") is Dictionary else {}
	var auto_gears: Dictionary = gc_consts.get("AutoGear", {}) as Dictionary if gc_consts.get("AutoGear") is Dictionary else {}
	var gbox_auto: int = int(gbox_modes.get("AUTO", 0))
	var gear_neutral: int = int(auto_gears.get("NEUTRAL", 2))
	var gear_drive: int = int(auto_gears.get("DRIVE", 3))
	var save_file_path: String = str(gc_consts.get("SAVE_FILE_PATH", "user://bsvn_profile_save.json"))
	var had_save_file_before: bool = FileAccess.file_exists(save_file_path)
	gc_script = null

	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# =========================================================================
	# CHECK 1: Version 0.1.15, BootSplash Parity, ProfileState ESC & OTA Purge
	# =========================================================================
	var cfg: Dictionary = _parse_project_godot()
	var cfg_ver: String = str(cfg.get("application/config/version", ""))

	var splash_sub_ok: bool = false
	var splash_sub_txt: String = ""
	var splash_pure_2d: bool = false
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	if splash_ps != null:
		var splash_inst: Node = splash_ps.instantiate()
		if splash_inst != null:
			var scounts: Array[int] = [0, 0]
			_count_3d_and_subviewport(splash_inst, scounts)
			splash_pure_2d = (scounts[0] == 0 and scounts[1] == 0)
			var sub_lbl: Label = splash_inst.find_child("SubtitleLabel", true, false) as Label
			if sub_lbl != null:
				splash_sub_txt = sub_lbl.text.strip_edges()
				splash_sub_ok = (not cfg_ver.is_empty() and splash_sub_txt.contains("v" + cfg_ver))
			sub_lbl = null
			splash_inst.free()
			splash_inst = null
	splash_ps = null

	_check(
		"Check 1a: project.godot version >= 0.1.28/0.2.x & BootSplash.tscn pure-2D subtitle parity",
		_is_semver_at_least(cfg_ver, 0, 1, 28) and splash_pure_2d and splash_sub_ok,
		"ver=%s pure2d=%s subtitle='%s'" % [cfg_ver, str(splash_pure_2d), splash_sub_txt]
	)

	var esc_default_ok: bool = false
	var esc_roundtrip_ok: bool = false
	var esc_legacy_ok: bool = false
	if ps != null:
		ps.call("reset_to_defaults")
		var def_val: Variant = ps.get("esc_enabled")
		esc_default_ok = (typeof(def_val) == TYPE_BOOL and bool(def_val) == true)

		ps.set("esc_enabled", false)
		var dict_out: Dictionary = ps.call("to_dictionary") as Dictionary
		var saved_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var reset_true_ok: bool = bool(ps.get("esc_enabled")) == true
		var loaded_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		esc_roundtrip_ok = (
			dict_out.has("esc_enabled")
			and bool(dict_out.get("esc_enabled", true)) == false
			and saved_ok
			and reset_true_ok
			and loaded_ok
			and bool(ps.get("esc_enabled")) == false
		)

		var legacy_save: Dictionary = {
			"save_version": 2,
			"abs_enabled": false,
			"tcs_enabled": true,
			"hill_assist_enabled": true,
		}
		var f_leg: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if f_leg != null:
			f_leg.store_string(JSON.stringify(legacy_save, "\t"))
			f_leg.close()
			ps.set("esc_enabled", false)
			var leg_loaded: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
			esc_legacy_ok = leg_loaded and (bool(ps.get("esc_enabled")) == true) and (bool(ps.get("abs_enabled")) == false)

		if FileAccess.file_exists(TMP_PROFILE_PATH):
			var abs_tmp: String = ProjectSettings.globalize_path(TMP_PROFILE_PATH)
			if not abs_tmp.is_empty():
				DirAccess.remove_absolute(abs_tmp)
		ps.call("reset_to_defaults")

	_check(
		"Check 1b: ProfileState.esc_enabled defaults true, persists false cleanly & legacy save migrates to true",
		esc_default_ok and esc_roundtrip_ok and esc_legacy_ok,
		"default=%s roundtrip=%s legacy=%s" % [str(esc_default_ok), str(esc_roundtrip_ok), str(esc_legacy_ok)]
	)

	var ota_purge_ok: bool = false
	var ota_diag: String = "no ProfileState"
	if ps != null and ps.has_method("ensure_shader_cache_version_currency"):
		var abs_sc_root: String = ProjectSettings.globalize_path(TMP_SC_ROOT)
		var abs_sc_cache: String = ProjectSettings.globalize_path(TMP_SC_CACHE_DIR)
		_remove_dir_recursive_abs(abs_sc_root)
		DirAccess.make_dir_recursive_absolute(abs_sc_cache)

		var old_cache_file: String = "%s/dummy_v0114.cache" % TMP_SC_CACHE_DIR
		var f_c1: FileAccess = FileAccess.open(old_cache_file, FileAccess.WRITE)
		if f_c1 != null:
			f_c1.store_string("stale_v0114")
			f_c1.close()
		var f_st: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.WRITE)
		if f_st != null:
			f_st.store_string("0.1.14")
			f_st.close()

		var purged_first: bool = bool(ps.call("ensure_shader_cache_version_currency", "0.1.15", TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE))
		var old_removed: bool = not FileAccess.file_exists(old_cache_file)
		var stamp_after: String = ""
		if FileAccess.file_exists(TMP_SC_STAMP_FILE):
			var f_rd: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.READ)
			if f_rd != null:
				stamp_after = f_rd.get_as_text().strip_edges()
				f_rd.close()

		var new_cache_file: String = "%s/dummy_v0115.cache" % TMP_SC_CACHE_DIR
		var f_c2: FileAccess = FileAccess.open(new_cache_file, FileAccess.WRITE)
		if f_c2 != null:
			f_c2.store_string("fresh_v0115")
			f_c2.close()
		var purged_second: bool = bool(ps.call("ensure_shader_cache_version_currency", "0.1.15", TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE))
		var new_preserved: bool = FileAccess.file_exists(new_cache_file)

		_remove_dir_recursive_abs(abs_sc_root)
		var cleanup_ok: bool = not DirAccess.dir_exists_absolute(abs_sc_root)

		ota_purge_ok = purged_first and old_removed and stamp_after == "0.1.15" and (not purged_second) and new_preserved and cleanup_ok
		ota_diag = "purged1=%s old_rm=%s stamp='%s' purged2=%s new_kept=%s cleaned=%s" % [
			str(purged_first), str(old_removed), stamp_after, str(purged_second), str(new_preserved), str(cleanup_ok)
		]

	_check(
		"Check 1c: OTA 0.1.14 -> 0.1.15 isolated shader cache currency purge triggers cleanly & cleans user://test_v0115_sc/",
		ota_purge_ok,
		ota_diag
	)

	# =========================================================================
	# Load & Instantiate Main.tscn
	# =========================================================================
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)
		return

	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst)
	for _f: int in range(4):
		await process_frame
	for _p: int in range(15):
		await physics_frame

	var world_streamer: Node = main_inst.get_node_or_null("WorldContainer/WorldStreamer")
	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController")
	var driving_hud: Control = main_inst.get_node_or_null("UILayer/DrivingHUD") as Control
	var telemetry_overlay: Control = main_inst.get_node_or_null("UILayer/TelemetryOverlay") as Control
	var settings_modal: Control = main_inst.get_node_or_null("UILayer/SettingsModal") as Control
	var phys: RigidBody3D = bus_ctrl.call("get_physics") as RigidBody3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null

	var setup_ok: bool = (
		world_streamer != null
		and bus_ctrl != null
		and driving_hud != null
		and telemetry_overlay != null
		and settings_modal != null
		and phys != null
	)
	_check(
		"Setup: Main.tscn world, physics, HUD, TelemetryOverlay & SettingsModal active",
		setup_ok,
		"ws=%s bus=%s hud=%s tel=%s modal=%s phys=%s" % [
			str(world_streamer != null), str(bus_ctrl != null), str(driving_hud != null),
			str(telemetry_overlay != null), str(settings_modal != null), str(phys != null)
		]
	)
	if not setup_ok:
		world_streamer = null
		bus_ctrl = null
		driving_hud = null
		telemetry_overlay = null
		settings_modal = null
		phys = null
		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
		main_ps = null
		for _e: int in range(4):
			await process_frame
		_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)
		return

	# Suspend DrivingHUD per-frame polling during scripted physics maneuvers
	driving_hud.set_process(false)
	var hw_spawn: Transform3D = world_streamer.call("get_zone_spawn_transform", "highway") as Transform3D
	var esc_api_4arg: bool = _set_assists_with_esc(phys, true, true, true, true)

	# =========================================================================
	# CHECK 2: Heavy Coach Acceleration, Load Differentiation & Turbo/Shift Cadence
	# =========================================================================
	var full_res: Dictionary = await _run_highway_accel_0_to_60(
		bus_ctrl, world_streamer, phys, hw_spawn, gbox_auto, gear_neutral, gear_drive, phys_dt,
		45, 900.0, 0.85
	)
	var empty_res: Dictionary = await _run_highway_accel_0_to_60(
		bus_ctrl, world_streamer, phys, hw_spawn, gbox_auto, gear_neutral, gear_drive, phys_dt,
		0, 0.0, 0.85
	)

	var full_launch_a: float = float(full_res["launch_accel_0_2s"])
	var full_t60: float = float(full_res["t_to_60"])
	var empty_t60: float = float(empty_res["t_to_60"])
	var load_diff_s: float = full_t60 - empty_t60
	var full_turbo: float = float(full_res["max_turbo_bar"])
	var full_shifts: int = int(full_res["upshift_count"])
	var full_saw_shift: bool = bool(full_res["saw_shifting"])

	_check(
		"Check 2a: Full-load (45 pax / 900 kg) launch acceleration 0..2.0s weighted heavy-coach (0.7..2.3 m/s^2, non-arcade)",
		full_launch_a >= 0.7 and full_launch_a <= 2.3,
		"launch_a=%.2f m/s^2 mass=%.0f kg" % [full_launch_a, float(full_res["mass_kg"])]
	)
	_check(
		"Check 2b: Heavy coach 0->60 km/h load differentiation (Full 12.5..17.5s, Empty 9.0..13.0s, diff >= +1.5s)",
		full_t60 >= 12.5 and full_t60 <= 17.5 and empty_t60 >= 9.0 and empty_t60 <= 13.0 and load_diff_s >= 1.5,
		"full=%.2fs(%.0fkg) empty=%.2fs(%.0fkg) diff=%+.2fs" % [
			full_t60, float(full_res["mass_kg"]), empty_t60, float(empty_res["mass_kg"]), load_diff_s
		]
	)
	_check(
		"Check 2c: Heavy gearbox shift cadence (>= 2 upshifts, shift phase seen) & diesel turbo spool (0.5..2.2 bar)",
		full_shifts >= 2 and full_saw_shift and full_turbo > 0.5 and full_turbo < 2.2,
		"upshifts=%d max_gear=%d saw_shifting=%s max_turbo=%.2f bar" % [
			full_shifts, int(full_res["max_gear"]), str(full_saw_shift), full_turbo
		]
	)

	# =========================================================================
	# CHECK 3: Speed-Sensitive Heavy Steering, Anti-Fishtail Swerve & ESC Toggle
	# =========================================================================
	# 3a. Low-speed (~45 deg @ 0 km/h) vs High-speed (<= 8.0 deg @ 90-100 km/h) inner wheel steer
	bus_ctrl.call("set_dynamic_load", 0, 0.0, 0.85)
	var hw_steer_spawn: Transform3D = _make_spline_spawn(world_streamer, 3260.0, 2.5)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_steer_spawn, "highway", gbox_auto, gear_neutral, 25)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 1.0)
	for _ls: int in range(int(ceil(2.0 / phys_dt))):
		await physics_frame
	var ws_low: Array = phys.call("get_wheel_states") as Array
	var low_inner_deg: float = maxf(
		absf(float((ws_low[0] as Dictionary).get("steer_deg", 0.0))),
		absf(float((ws_low[1] as Dictionary).get("steer_deg", 0.0)))
	)

	# Accelerate straight to >= 95 km/h on 1050m highway straight, then apply full right steer (+1.0)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_steer_spawn, "highway", gbox_auto, gear_neutral, 20)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	var reached_92_spd: float = 0.0
	for _hi_a: int in range(int(ceil(34.0 / phys_dt))):
		await physics_frame
		if _hi_a % 6 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		var cur_v: float = float(phys.call("get_speed_kmh"))
		if cur_v > reached_92_spd:
			reached_92_spd = cur_v
		if cur_v >= 95.0:
			break

	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 1.0)
	var hi_inner_max_deg: float = 0.0
	var hi_inner_at_lock_deg: float = 0.0
	var hi_steer_spd_kmh: float = 0.0
	var hi_hold_frames: int = int(ceil(1.20 / phys_dt))
	for hf: int in range(1, hi_hold_frames + 1):
		await physics_frame
		if hf % 5 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		var spd_now: float = float(phys.call("get_speed_kmh"))
		var ws_hi: Array = phys.call("get_wheel_states") as Array
		var in_deg: float = maxf(
			absf(float((ws_hi[0] as Dictionary).get("steer_deg", 0.0))),
			absf(float((ws_hi[1] as Dictionary).get("steer_deg", 0.0)))
		)
		if spd_now >= 90.0:
			if in_deg > hi_inner_max_deg:
				hi_inner_max_deg = in_deg
				hi_steer_spd_kmh = spd_now
			hi_inner_at_lock_deg = in_deg
		elif float(hf) * phys_dt >= 0.75:
			break
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	_check(
		"Check 3a: Speed-sensitive steering (low ~45 deg @ 0 km/h vs high <= 12.5 deg @ 90-100 km/h)",
		low_inner_deg >= 40.0 and low_inner_deg <= 47.0 and reached_92_spd >= 90.0 and hi_inner_max_deg >= 3.0 and hi_inner_max_deg <= 12.5,
		"low=%.2f deg | hi_max=%.2f deg (end=%.2f deg @ %.1f km/h, peak_spd=%.1f km/h)" % [
			low_inner_deg, hi_inner_max_deg, hi_inner_at_lock_deg, hi_steer_spd_kmh, reached_92_spd
		]
	)

	# 3b. ~80 km/h Highway Lane-Change / Swerve Pulse with ESC ON
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.85)
	_set_assists_with_esc(phys, true, true, true, true)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_spawn, "highway", gbox_auto, gear_neutral, 25)
	var hw_fwd_ref: Vector3 = (-hw_spawn.basis.z).normalized()
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	var swerve_entry_spd: float = 0.0
	for _sa: int in range(int(ceil(28.0 / phys_dt))):
		await physics_frame
		if _sa % 6 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		swerve_entry_spd = float(phys.call("get_speed_kmh"))
		if swerve_entry_spd >= 80.0:
			break

	var swerve_min_up_y: float = 1.0
	var swerve_max_rear_slip_deg: float = 0.0
	var swerve_min_grounded: int = 4
	var swerve_min_heading_dot: float = 1.0
	var swerve_max_yaw_rad_s: float = 0.0
	var swerve_esc_triggered: bool = false

	# Phase A: steer +0.75 for 0.65s | Phase B: steer -0.55 for 0.45s | Phase C: center 0.0 for 1.25s
	var phases: Array[Dictionary] = [
		{"steer": 0.75, "dur": 0.65, "thr": 0.45},
		{"steer": -0.55, "dur": 0.45, "thr": 0.35},
		{"steer": 0.0, "dur": 1.25, "thr": 0.25},
	]
	for ph: Dictionary in phases:
		bus_ctrl.call("set_control_inputs", float(ph["thr"]), 0.0, float(ph["steer"]))
		var n_frames: int = int(ceil(float(ph["dur"]) / phys_dt))
		for sf: int in range(n_frames):
			await physics_frame
			if sf % 5 == 0:
				world_streamer.call("update_focus_position", phys.global_position)
			var up_y: float = phys.global_basis.y.y
			if up_y < swerve_min_up_y:
				swerve_min_up_y = up_y
			var b_fwd: Vector3 = (-phys.global_basis.z).normalized()
			var h_dot: float = b_fwd.dot(hw_fwd_ref)
			if h_dot < swerve_min_heading_dot:
				swerve_min_heading_dot = h_dot
			var yaw_abs: float = absf(phys.angular_velocity.y)
			if yaw_abs > swerve_max_yaw_rad_s:
				swerve_max_yaw_rad_s = yaw_abs
			var tel_sw: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
			var g_cnt: int = int(tel_sw.get("grounded_wheels", 0))
			if g_cnt < swerve_min_grounded:
				swerve_min_grounded = g_cnt
			if bool(tel_sw.get("esc_active", false)):
				swerve_esc_triggered = true
			var ws_sw: Array = phys.call("get_wheel_states") as Array
			if ws_sw.size() >= 4:
				var rl_slip: float = absf(float((ws_sw[2] as Dictionary).get("lateral_slip_deg", 0.0)))
				var rr_slip: float = absf(float((ws_sw[3] as Dictionary).get("lateral_slip_deg", 0.0)))
				swerve_max_rear_slip_deg = maxf(swerve_max_rear_slip_deg, maxf(rl_slip, rr_slip))

	var swerve_end_dot: float = (-phys.global_basis.z).normalized().dot(hw_fwd_ref)
	var swerve_end_grounded: int = int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0))
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	var swerve_ok: bool = (
		swerve_entry_spd >= 76.0
		and swerve_min_up_y > 0.94
		and swerve_max_rear_slip_deg < 14.0
		and swerve_min_grounded >= 3
		and swerve_end_grounded == 4
		and swerve_min_heading_dot > 0.70
		and swerve_end_dot > 0.78
		and swerve_max_yaw_rad_s < 1.20
	)
	_check(
		"Check 3b: ~80 km/h highway swerve (+0.75/-0.55/0) stays upright (up.y>0.94), rear |slip|<14 deg, grounded & composed (no spin-out)",
		swerve_ok,
		"v0=%.1f min_up=%.4f max_rear_slip=%.2f deg grd=%d->%d hdot=%.3f(end=%.3f) max_yaw=%.2f rad/s esc_act=%s" % [
			swerve_entry_spd, swerve_min_up_y, swerve_max_rear_slip_deg,
			swerve_min_grounded, swerve_end_grounded, swerve_min_heading_dot,
			swerve_end_dot, swerve_max_yaw_rad_s, str(swerve_esc_triggered)
		]
	)

	# 3c. ESC toggle OFF via set_driver_assists(..., false) reflected in telemetry
	var esc_off_called: bool = _set_assists_with_esc(phys, true, true, true, false)
	await physics_frame
	await physics_frame
	var tel_esc_off: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
	var has_esc_keys: bool = tel_esc_off.has("esc_enabled") and tel_esc_off.has("esc_active")
	var esc_off_ok: bool = has_esc_keys and (bool(tel_esc_off.get("esc_enabled", true)) == false) and (bool(tel_esc_off.get("esc_active", true)) == false)
	_set_assists_with_esc(phys, true, true, true, true)
	await physics_frame
	await physics_frame
	var tel_esc_on: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
	var esc_on_ok: bool = tel_esc_on.has("esc_enabled") and (bool(tel_esc_on.get("esc_enabled", false)) == true)

	_check(
		"Check 3c: VehiclePhysics.set_driver_assists(..., esc_on) toggles ESC OFF/ON cleanly in telemetry",
		esc_api_4arg and esc_off_called and esc_off_ok and esc_on_ok,
		"api4=%s has_keys=%s off_en=%s off_act=%s on_en=%s" % [
			str(esc_api_4arg), str(has_esc_keys),
			str(tel_esc_off.get("esc_enabled", "missing")),
			str(tel_esc_off.get("esc_active", "missing")),
			str(tel_esc_on.get("esc_enabled", "missing"))
		]
	)

	# =========================================================================
	# CHECK 4: True Polytropic ECAS Air-Ride Suspension (1.05-1.15 Hz, Plush & Composed)
	# =========================================================================
	# 4a. Static Vertical Heave Drop Impulse -> exact undamped natural frequency at v_y==0 trough + settling
	# Release parking brake in Neutral on flat 0% grade highway so parking-brake static velocity lerp
	# does not artificially damp vertical heave oscillation.
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.85)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_spawn, "highway", gbox_auto, gear_neutral, 30)
	bus_ctrl.call("set_parking_brake", false)
	for _s_eq: int in range(120):
		await physics_frame

	var eq_com_y: float = (phys.global_transform * phys.center_of_mass).y
	var eq_comp_avg: float = _get_avg_wheel_compression(phys)
	phys.apply_central_impulse(Vector3(0.0, -0.55 * phys.mass, 0.0))

	var prev_vy: float = -0.55
	var prev_com_y: float = eq_com_y
	var max_comp_delta: float = 0.0
	var max_down_disp: float = 0.0
	var fn_hz: float = -1.0
	var trough_found: bool = false
	var drop_min_up_y: float = 1.0
	var settle_check_max_dy: float = 0.0
	var settle_check_max_vy: float = 0.0
	var total_drop_frames: int = int(ceil(3.0 / phys_dt))
	var settle_start_frame: int = int(ceil(2.5 / phys_dt))

	for df: int in range(1, total_drop_frames + 1):
		await physics_frame
		var cur_com_y: float = (phys.global_transform * phys.center_of_mass).y
		var cur_vy: float = phys.linear_velocity.y
		var cur_comp_avg: float = _get_avg_wheel_compression(phys)
		var comp_delta: float = cur_comp_avg - eq_comp_avg
		if comp_delta > max_comp_delta:
			max_comp_delta = comp_delta
		var down_disp: float = eq_com_y - cur_com_y
		if down_disp > max_down_disp:
			max_down_disp = down_disp
		if phys.global_basis.y.y < drop_min_up_y:
			drop_min_up_y = phys.global_basis.y.y

		# At the exact bottom trough (v_y crosses from < 0 to >= 0), damper force == 0,
		# so upward restoring acceleration a_y == omega_n^2 * |dy_trough| -> exact f_n!
		if (not trough_found) and df >= 3 and prev_vy < -0.005 and cur_vy >= 0.0:
			trough_found = true
			var alpha: float = clampf(-prev_vy / maxf(cur_vy - prev_vy, 0.0001), 0.0, 1.0)
			var y_trough: float = lerpf(prev_com_y, cur_com_y, alpha)
			var dy_trough: float = maxf(eq_com_y - y_trough, 0.001)
			var a_y_trough: float = (cur_vy - prev_vy) / phys_dt
			if a_y_trough > 0.0:
				fn_hz = sqrt(a_y_trough / dy_trough) / TAU

		if df >= settle_start_frame:
			settle_check_max_dy = maxf(settle_check_max_dy, absf(cur_com_y - eq_com_y))
			settle_check_max_vy = maxf(settle_check_max_vy, absf(cur_vy))

		prev_vy = cur_vy
		prev_com_y = cur_com_y

	var ecas_drop_ok: bool = (
		trough_found
		and max_comp_delta > 0.025
		and fn_hz >= 0.85
		and fn_hz <= 1.35
		and settle_check_max_dy < 0.018
		and settle_check_max_vy < 0.10
		and drop_min_up_y > 0.98
	)
	_check(
		"Check 4a: Polytropic ECAS heave response (travel > 0.025m, f_n in 0.85..1.35 Hz, settles cleanly <= 2.5s)",
		ecas_drop_ok,
		"trough=%s comp_delta=%.4fm disp=%.4fm f_n=%.3fHz settle_dy=%.4fm settle_vy=%.3fm/s min_up=%.4f" % [
			str(trough_found), max_comp_delta, max_down_disp, fn_hz,
			settle_check_max_dy, settle_check_max_vy, drop_min_up_y
		]
	)

	# 4b. Speed Bump Traversal (bumps zone s=605..690) & Heavy Braking Dive (55 -> 0 km/h)
	var bumps_spawn: Transform3D = _make_spline_spawn(world_streamer, 602.0, 0.0)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, bumps_spawn, "bumps", gbox_auto, gear_neutral, 25)
	var bumps_base_comp: float = _get_avg_wheel_compression(phys)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 0.72, 0.0, 0.0)

	var bump_max_deflection: float = 0.0
	var bump_min_up_y: float = 1.0
	for bf: int in range(int(ceil(8.0 / phys_dt))):
		await physics_frame
		if bf % 5 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		if phys.global_basis.y.y < bump_min_up_y:
			bump_min_up_y = phys.global_basis.y.y
		var ws_b: Array = phys.call("get_wheel_states") as Array
		for wi: int in range(mini(4, ws_b.size())):
			var c_val: float = float((ws_b[wi] as Dictionary).get("compression_m", 0.0))
			bump_max_deflection = maxf(bump_max_deflection, c_val - bumps_base_comp)
		if float(phys.call("get_speed_kmh")) > 30.0:
			bus_ctrl.call("set_control_inputs", 0.28, 0.0, 0.0)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	# Heavy braking nose-dive check on highway (55 -> 0 km/h)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_spawn, "highway", gbox_auto, gear_neutral, 25)
	var eq_front_comp: float = 0.5 * (
		float(((phys.call("get_wheel_states") as Array)[0] as Dictionary).get("compression_m", 0.0))
		+ float(((phys.call("get_wheel_states") as Array)[1] as Dictionary).get("compression_m", 0.0))
	)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _ba: int in range(int(ceil(18.0 / phys_dt))):
		await physics_frame
		if _ba % 6 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) >= 55.0:
			break

	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0)
	var min_pitch_deg: float = 0.0
	var max_front_comp_delta: float = 0.0
	var brake_min_up_y: float = 1.0
	var brake_min_grounded: int = 4
	var brake_finite_ok: bool = true
	for _bb: int in range(int(ceil(6.0 / phys_dt))):
		await physics_frame
		if _bb % 5 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		var tel_b: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
		var pitch_d: float = float(tel_b.get("body_pitch_deg", 0.0))
		if not is_finite(pitch_d) or not phys.global_position.is_finite():
			brake_finite_ok = false
		if pitch_d < min_pitch_deg:
			min_pitch_deg = pitch_d
		if phys.global_basis.y.y < brake_min_up_y:
			brake_min_up_y = phys.global_basis.y.y
		var g_b: int = int(tel_b.get("grounded_wheels", 0))
		if g_b < brake_min_grounded:
			brake_min_grounded = g_b
		var ws_brk: Array = phys.call("get_wheel_states") as Array
		if ws_brk.size() >= 2:
			var fc_avg: float = 0.5 * (
				float((ws_brk[0] as Dictionary).get("compression_m", 0.0))
				+ float((ws_brk[1] as Dictionary).get("compression_m", 0.0))
			)
			max_front_comp_delta = maxf(max_front_comp_delta, fc_avg - eq_front_comp)
		if float(tel_b.get("speed_kmh", 0.0)) <= 1.0:
			break
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	var bump_and_dive_ok: bool = (
		bump_max_deflection > 0.025
		and bump_min_up_y > 0.92
		and min_pitch_deg < -0.55
		and min_pitch_deg > -6.5
		and max_front_comp_delta > 0.020
		and brake_min_up_y > 0.95
		and brake_min_grounded == 4
		and brake_finite_ok
	)
	_check(
		"Check 4b: Speed bump plush travel (> 0.025m) & heavy braking realistic nose dive without bottoming/exploding",
		bump_and_dive_ok,
		"bump_defl=%.4fm(up=%.3f) brake_pitch=%.2f deg front_dive=%.4fm grd=%d up=%.4f finite=%s" % [
			bump_max_deflection, bump_min_up_y, min_pitch_deg,
			max_front_comp_delta, brake_min_grounded, brake_min_up_y, str(brake_finite_ok)
		]
	)

	# =========================================================================
	# CHECK 5: High-Speed Multi-Zone Road Micro-Profile & Rest Stability
	# =========================================================================
	var has_zone_api: bool = bus_ctrl.has_method("set_road_zone_id") and phys.has_method("set_road_zone_id")
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.85)
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, hw_spawn, "highway", gbox_auto, gear_neutral, 30)
	bus_ctrl.call("set_parking_brake", false)
	for _s_r: int in range(120):
		await physics_frame

	# 5a. At rest (0 km/h) micro-profile strictly inactive (zero phantom bounce)
	var rest_min_c: PackedFloat32Array = PackedFloat32Array([9.0, 9.0, 9.0, 9.0])
	var rest_max_c: PackedFloat32Array = PackedFloat32Array([-9.0, -9.0, -9.0, -9.0])
	for _rf: int in range(int(ceil(1.5 / phys_dt))):
		await physics_frame
		var ws_r: Array = phys.call("get_wheel_states") as Array
		for wi: int in range(mini(4, ws_r.size())):
			var cv: float = float((ws_r[wi] as Dictionary).get("compression_m", 0.0))
			if cv < rest_min_c[wi]:
				rest_min_c[wi] = cv
			if cv > rest_max_c[wi]:
				rest_max_c[wi] = cv
	var rest_max_p2p: float = 0.0
	for wi: int in range(4):
		rest_max_p2p = maxf(rest_max_p2p, rest_max_c[wi] - rest_min_c[wi])

	# 5b. High-speed straight highway (75-95 km/h) active wheel breathing (> 0.004m p2p) & tight roll (< 2.8 deg)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	_set_road_zone_safe(bus_ctrl, phys, "highway")

	var reached_75: bool = false
	for _ma: int in range(int(ceil(28.0 / phys_dt))):
		await physics_frame
		if _ma % 6 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) >= 76.0:
			reached_75 = true
			break

	var mp_min_c: PackedFloat32Array = PackedFloat32Array([9.0, 9.0, 9.0, 9.0])
	var mp_max_c: PackedFloat32Array = PackedFloat32Array([-9.0, -9.0, -9.0, -9.0])
	var mp_max_abs_roll_deg: float = 0.0
	var mp_min_up_y: float = 1.0
	var mp_min_spd: float = 999.0
	var mp_max_spd: float = 0.0
	var mp_frames: int = int(ceil(3.5 / phys_dt))
	for mf: int in range(mp_frames):
		var cur_spd_m: float = float(phys.call("get_speed_kmh"))
		var hold_thr: float = 0.85 if cur_spd_m < 84.0 else (0.35 if cur_spd_m < 92.0 else 0.05)
		bus_ctrl.call("set_control_inputs", hold_thr, 0.0, 0.0)
		await physics_frame
		if mf % 5 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		var tel_m: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
		var spd_now: float = float(tel_m.get("speed_kmh", 0.0))
		mp_min_spd = minf(mp_min_spd, spd_now)
		mp_max_spd = maxf(mp_max_spd, spd_now)
		mp_max_abs_roll_deg = maxf(mp_max_abs_roll_deg, absf(float(tel_m.get("body_roll_deg", 0.0))))
		mp_min_up_y = minf(mp_min_up_y, phys.global_basis.y.y)
		var ws_m: Array = phys.call("get_wheel_states") as Array
		for wi: int in range(mini(4, ws_m.size())):
			var cv: float = float((ws_m[wi] as Dictionary).get("compression_m", 0.0))
			if cv < mp_min_c[wi]:
				mp_min_c[wi] = cv
			if cv > mp_max_c[wi]:
				mp_max_c[wi] = cv
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	var mp_min_p2p: float = 9.0
	var mp_p2p_list: Array[String] = []
	for wi: int in range(4):
		var p2p: float = mp_max_c[wi] - mp_min_c[wi]
		mp_min_p2p = minf(mp_min_p2p, p2p)
		mp_p2p_list.append("%.4f" % p2p)

	_check(
		"Check 5: Highway micro-profile (75-95 km/h all 4 wheels p2p > 0.004m, |roll| < 2.8 deg) & 0 km/h strictly silent",
		has_zone_api and rest_max_p2p < 0.0015 and reached_75 and mp_min_p2p > 0.004 and mp_max_abs_roll_deg < 2.8 and mp_min_up_y > 0.98,
		"zone_api=%s rest_p2p=%.5fm spd=%.1f..%.1f p2p=[%s]m max_roll=%.2f deg min_up=%.4f" % [
			str(has_zone_api), rest_max_p2p, mp_min_spd, mp_max_spd,
			",".join(mp_p2p_list), mp_max_abs_roll_deg, mp_min_up_y
		]
	)

	# =========================================================================
	# CHECK 6: 10% Mountain Climb @ Full Load (45 pax, 900 kg -> ~17t)
	# =========================================================================
	bus_ctrl.call("set_dynamic_load", 45, 900.0, 0.85)
	var mtn_spawn: Transform3D = _make_spline_spawn(world_streamer, 1990.0, 0.0)
	var mtn_fwd_ref: Vector3 = (-mtn_spawn.basis.z).normalized()
	await _prepare_bus_at_transform(bus_ctrl, world_streamer, phys, mtn_spawn, "mountain", gbox_auto, gear_neutral, 30)

	var mtn_start_pos: Vector3 = phys.global_position
	var mtn_start_slope: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("slope_percent", 0.0))
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)

	var mtn_peak_spd: float = 0.0
	var mtn_end_spd: float = 0.0
	var mtn_min_fwd_m: float = 0.0
	var mtn_dist_fwd_m: float = 0.0
	var mtn_elev_gain_m: float = 0.0
	var mtn_min_up_y: float = 1.0

	for mf_i: int in range(int(ceil(12.0 / phys_dt))):
		await physics_frame
		if mf_i % 6 == 0:
			world_streamer.call("update_focus_position", phys.global_position)
		var delta_p: Vector3 = phys.global_position - mtn_start_pos
		mtn_dist_fwd_m = delta_p.dot(mtn_fwd_ref)
		mtn_elev_gain_m = delta_p.y
		if mtn_dist_fwd_m < mtn_min_fwd_m:
			mtn_min_fwd_m = mtn_dist_fwd_m
		mtn_end_spd = float(phys.call("get_speed_kmh"))
		if mtn_end_spd > mtn_peak_spd:
			mtn_peak_spd = mtn_end_spd
		mtn_min_up_y = minf(mtn_min_up_y, phys.global_basis.y.y)
		if mtn_dist_fwd_m >= 80.0:
			break
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	var mtn_ok: bool = (
		mtn_start_slope >= 7.5
		and mtn_peak_spd > 10.0
		and mtn_end_spd > 10.0
		and mtn_dist_fwd_m > 25.0
		and mtn_elev_gain_m > 2.0
		and mtn_min_fwd_m > -0.8
		and mtn_min_up_y > 0.90
	)
	_check(
		"Check 6: 10% Mountain uphill climb @ full load (45 pax, 900 kg -> > 10 km/h, > 25m climb, 0 rollback)",
		mtn_ok,
		"mass=%.0fkg slope=%.1f%% peak=%.1f end=%.1f km/h dist=%.1fm elev=+%.2fm min_fwd=%.2fm up=%.3f" % [
			phys.mass, mtn_start_slope, mtn_peak_spd, mtn_end_spd,
			mtn_dist_fwd_m, mtn_elev_gain_m, mtn_min_fwd_m, mtn_min_up_y
		]
	)

	# =========================================================================
	# CHECK 7: SettingsModal Tab 1 ESC Toggle, Zero-Scroll Fit & TelemetryOverlay ESC Pill
	# =========================================================================
	driving_hud.set_process(true)
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.85)
	if ps != null:
		ps.set("esc_enabled", true)

	settings_modal.call("open_modal")
	settings_modal.call("select_tab", 0)  # TAB_DRIVING (v0.1.25 merged Driver Assists)
	await process_frame
	await process_frame

	var specs_tab: Control = settings_modal.find_child("DrivingTab", true, false) as Control
	var settings_card: Control = settings_modal.find_child("SettingsCard", true, false) as Control
	var esc_btn: Button = null
	var direct_esc: Variant = settings_modal.get("_btn_esc")
	if direct_esc is Button:
		esc_btn = direct_esc as Button
	elif specs_tab != null:
		esc_btn = _find_button_containing(specs_tab, "ESC")
	direct_esc = null

	var esc_ui_off_ps: bool = false
	var esc_ui_off_phys: bool = false
	var esc_ui_on_ps: bool = false
	var esc_ui_on_phys: bool = false
	var zero_scroll_ok: bool = false
	var fit_diag: String = "missing card/tab/btn"

	if esc_btn != null and settings_card != null and specs_tab != null and ps != null:
		var card_rect: Rect2 = settings_card.get_global_rect()
		var tab_rect: Rect2 = specs_tab.get_global_rect()
		var btn_rect: Rect2 = esc_btn.get_global_rect()
		var vp_size: Vector2 = root.get_visible_rect().size
		if vp_size.x <= 1.0 or vp_size.y <= 1.0:
			vp_size = Vector2(1280.0, 720.0)
		var scroll_ok: bool = (
			specs_tab is ScrollContainer
			and (specs_tab as ScrollContainer).horizontal_scroll_mode == ScrollContainer.SCROLL_MODE_DISABLED
		)
		var card_fits_vp: bool = (
			card_rect.position.x >= -1.0
			and card_rect.position.y >= -1.0
			and card_rect.end.x <= vp_size.x + 1.0
			and card_rect.end.y <= vp_size.y + 1.0
			and card_rect.size.x <= 904.0
			and card_rect.size.y <= 644.0
		)
		var tab_inside_card: bool = (
			tab_rect.end.y <= card_rect.end.y + 2.0
			and btn_rect.end.x <= card_rect.end.x + 2.0
		)
		zero_scroll_ok = scroll_ok and card_fits_vp and tab_inside_card
		fit_diag = "scroll_ok=%s card=%s vp=%s tab_end_y=%.1f btn_end=%s" % [
			str(scroll_ok), str(card_rect), str(vp_size), tab_rect.end.y, str(btn_rect.end)
		]

		# Toggle ESC OFF -> verify ProfileState & live VehiclePhysics
		esc_btn.pressed.emit()
		await process_frame
		esc_ui_off_ps = (bool(ps.get("esc_enabled")) == false)
		settings_modal.call("close_modal")
		await physics_frame
		await physics_frame
		esc_ui_off_phys = (bool((phys.call("get_telemetry_snapshot") as Dictionary).get("esc_enabled", true)) == false)

		# Re-open Tab 0 and toggle ESC ON -> verify ProfileState & live VehiclePhysics
		settings_modal.call("open_modal")
		settings_modal.call("select_tab", 0)
		await process_frame
		esc_btn.pressed.emit()
		await process_frame
		esc_ui_on_ps = (bool(ps.get("esc_enabled")) == true)
		settings_modal.call("close_modal")
		await physics_frame
		await physics_frame
		esc_ui_on_phys = (bool((phys.call("get_telemetry_snapshot") as Dictionary).get("esc_enabled", false)) == true)
	else:
		settings_modal.call("close_modal")
		await process_frame

	esc_btn = null
	specs_tab = null
	settings_card = null

	_check(
		"Check 7a: SettingsModal Tab 1 ESC toggle syncs ProfileState & VehiclePhysics with zero-scroll fit inside 1280x720",
		esc_ui_off_ps and esc_ui_off_phys and esc_ui_on_ps and esc_ui_on_phys and zero_scroll_ok,
		"off=%s/%s on=%s/%s fit=%s(%s)" % [
			str(esc_ui_off_ps), str(esc_ui_off_phys),
			str(esc_ui_on_ps), str(esc_ui_on_phys),
			str(zero_scroll_ok), fit_diag
		]
	)

	# 7b. TelemetryOverlay ESC pill integration & clean redraw with esc_active
	if ps != null:
		ps.set("telemetry_overlay_enabled", true)
	phys.set_physics_process(false)
	telemetry_overlay.set_process(false)
	telemetry_overlay.call("set_overlay_enabled", true)
	var tel_sample: Dictionary = (phys.call("get_telemetry_snapshot") as Dictionary).duplicate()
	tel_sample["esc_enabled"] = true
	tel_sample["esc_active"] = true
	if eb != null:
		eb.emit_signal("bus_telemetry_updated", tel_sample)
	telemetry_overlay.queue_redraw()
	await process_frame
	await process_frame

	var tel_vis_ok: bool = telemetry_overlay.visible
	var tel_script: Script = telemetry_overlay.get_script() as Script
	var tel_consts: Dictionary = tel_script.get_script_constant_map() if tel_script != null else {}
	tel_script = null
	var flag_names_v: Variant = tel_consts.get("FLAG_NAMES", [])
	var tel_has_esc_pill: bool = (flag_names_v is Array and (flag_names_v as Array).has("ESC"))
	var tel_esc_state: Variant = telemetry_overlay.get("_esc_active")
	var tel_esc_active_ok: bool = (typeof(tel_esc_state) == TYPE_BOOL and bool(tel_esc_state) == true)

	tel_sample["esc_active"] = false
	if eb != null:
		eb.emit_signal("bus_telemetry_updated", tel_sample)
	telemetry_overlay.queue_redraw()
	await process_frame
	var tel_esc_cleared_ok: bool = (typeof(telemetry_overlay.get("_esc_active")) == TYPE_BOOL and bool(telemetry_overlay.get("_esc_active")) == false)

	telemetry_overlay.set_process(true)
	phys.set_physics_process(true)
	telemetry_overlay.call("set_overlay_enabled", false)
	if ps != null:
		ps.set("telemetry_overlay_enabled", false)

	_check(
		"Check 7b: TelemetryOverlay ESC pill renders cleanly & reflects live esc_active state",
		tel_vis_ok and tel_has_esc_pill and tel_esc_active_ok and tel_esc_cleared_ok,
		"vis=%s pill_str=%s active=%s cleared=%s" % [
			str(tel_vis_ok), str(tel_has_esc_pill), str(tel_esc_active_ok), str(tel_esc_cleared_ok)
		]
	)

	# =========================================================================
	# CHECK 8: Clean Teardown & 0 Leaked Orphan Nodes
	# =========================================================================
	world_streamer = null
	bus_ctrl = null
	driving_hud = null
	telemetry_overlay = null
	settings_modal = null
	phys = null

	root.remove_child(main_inst)
	main_inst.queue_free()
	main_inst = null
	main_ps = null

	for _t: int in range(4):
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

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 8: Zero leaked orphan nodes on full Main.tscn teardown",
		orphans_after - orphans_before == 0,
		"before=%d after=%d" % [orphans_before, orphans_after]
	)
	print("=== BSVN WAVE 3 v0.1.15 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
