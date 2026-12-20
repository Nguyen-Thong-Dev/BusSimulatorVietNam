extends SceneTree

# Wave 1 v0.1.0 Core Driving Sandbox End-to-End Integration Gate
# Boots real res://scenes/Main.tscn headless (--audio-driver Dummy --fixed-fps 60)
# and verifies scene architecture, rt00_test_corridor road/zones, vn_sleeper_40.glb rig,
# heavy 15.2t driving physics (yard settle, highway accel/steer, AUTO<->MANUAL M1-M6,
# air brake drain, bumps suspension oscillation, mountain Retarder L3 zero air drain &
# slope parking hold), rescue, 5 cameras, mirrors toggle, lighting presets, cockpit/aux
# signals, DrivingHUD input contract, pause/unpause, and 0 leaked orphan nodes.

var _passed: int = 0
var _failed: int = 0

# EventBus signal counters / captures
var _speed_signal_count: int = 0
var _telemetry_signal_count: int = 0
var _drivetrain_signal_count: int = 0
var _air_brake_release_count: int = 0
var _bump_signal_count: int = 0
var _lights_signal_count: int = 0
var _wipers_signal_count: int = 0
var _doors_signal_count: int = 0
var _doors_state_signal_count: int = 0
var _horn_events: Array[bool] = []
var _camera_mode_events: Array[String] = []
var _time_of_day_events: Array[float] = []


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _initialize() -> void:
	call_deferred("_run_all")


func _step_physics(frames: int) -> void:
	for _i: int in range(frames):
		await physics_frame


func _step_process(frames: int) -> void:
	for _i: int in range(frames):
		await process_frame


func _connect_test_signals(eb: Node) -> void:
	if eb == null:
		return
	eb.connect("bus_speed_changed", Callable(self, "_on_bus_speed_changed"))
	eb.connect("bus_telemetry_updated", Callable(self, "_on_bus_telemetry_updated"))
	eb.connect("bus_drivetrain_changed", Callable(self, "_on_bus_drivetrain_changed"))
	eb.connect("bus_air_brake_release", Callable(self, "_on_bus_air_brake_release"))
	eb.connect("bus_suspension_bump", Callable(self, "_on_bus_suspension_bump"))
	eb.connect("bus_lights_changed", Callable(self, "_on_bus_lights_changed"))
	eb.connect("bus_wipers_changed", Callable(self, "_on_bus_wipers_changed"))
	eb.connect("bus_doors_changed", Callable(self, "_on_bus_doors_changed"))
	eb.connect("bus_doors_state_changed", Callable(self, "_on_bus_doors_state_changed"))
	eb.connect("bus_horn_triggered", Callable(self, "_on_bus_horn_triggered"))
	eb.connect("bus_camera_mode_changed", Callable(self, "_on_bus_camera_mode_changed"))
	eb.connect("time_of_day_changed", Callable(self, "_on_time_of_day_changed"))


func _disconnect_test_signals(eb: Node) -> void:
	if eb == null:
		return
	var pairs: Array = [
		["bus_speed_changed", "_on_bus_speed_changed"],
		["bus_telemetry_updated", "_on_bus_telemetry_updated"],
		["bus_drivetrain_changed", "_on_bus_drivetrain_changed"],
		["bus_air_brake_release", "_on_bus_air_brake_release"],
		["bus_suspension_bump", "_on_bus_suspension_bump"],
		["bus_lights_changed", "_on_bus_lights_changed"],
		["bus_wipers_changed", "_on_bus_wipers_changed"],
		["bus_doors_changed", "_on_bus_doors_changed"],
		["bus_doors_state_changed", "_on_bus_doors_state_changed"],
		["bus_horn_triggered", "_on_bus_horn_triggered"],
		["bus_camera_mode_changed", "_on_bus_camera_mode_changed"],
		["time_of_day_changed", "_on_time_of_day_changed"],
	]
	for pair: Variant in pairs:
		var arr: Array = pair as Array
		var sig: String = str(arr[0])
		var fn: Callable = Callable(self, str(arr[1]))
		if eb.is_connected(sig, fn):
			eb.disconnect(sig, fn)


func _on_bus_speed_changed(_spd: float, _rpm: float, _gear: String) -> void:
	_speed_signal_count += 1


func _on_bus_telemetry_updated(_telemetry: Dictionary) -> void:
	_telemetry_signal_count += 1


func _on_bus_drivetrain_changed(
	_gmode: int,
	_agear: int,
	_cgear: int,
	_ret: int,
	_pbrk: bool,
	_air: float
) -> void:
	_drivetrain_signal_count += 1


func _on_bus_air_brake_release(_is_parking: bool, _intensity: float) -> void:
	_air_brake_release_count += 1


func _on_bus_suspension_bump(_wheel_idx: int, _intensity: float) -> void:
	_bump_signal_count += 1


func _on_bus_lights_changed(_head: bool, _high: bool, _turn: int, _haz: bool) -> void:
	_lights_signal_count += 1


func _on_bus_wipers_changed(_lvl: int) -> void:
	_wipers_signal_count += 1


func _on_bus_doors_changed(_open: bool) -> void:
	_doors_signal_count += 1


func _on_bus_doors_state_changed(_front: bool, _mid: bool) -> void:
	_doors_state_signal_count += 1


func _on_bus_horn_triggered(_horn_id: String, active: bool) -> void:
	_horn_events.append(active)


func _on_bus_camera_mode_changed(mode_id: String) -> void:
	_camera_mode_events.append(mode_id)


func _on_time_of_day_changed(hour_24: float) -> void:
	_time_of_day_events.append(hour_24)


func _run_all() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	print("=== BSVN WAVE 1 v0.1.0 CORE DRIVING SANDBOX GATE ===")
	await _step_process(2)

	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var ps: Node = root.get_node_or_null("ProfileState")
	_check("Core autoloads active (EventBus, GameConstants, ProfileState)", eb != null and gc != null and ps != null)
	if eb == null or gc == null or ps == null:
		print("=== BSVN WAVE 1 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# Preserve any existing user profile save so HUD save regression guards never pollute it
	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	# Reset in-memory ProfileState cleanly (without writing to user save)
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_connect_test_signals(eb)

	# ------------------------------------------------------------------------
	# 1. Main.tscn Instantiation & Pause Architecture
	# ------------------------------------------------------------------------
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("res://scenes/Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_disconnect_test_signals(eb)
		print("=== BSVN WAVE 1 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var main_node: Node = main_ps.instantiate()
	root.add_child(main_node)
	await _step_process(2)

	var world_container: Node3D = main_node.get_node_or_null("WorldContainer") as Node3D
	var env_lighting: Node3D = main_node.get_node_or_null("WorldContainer/EnvironmentLighting") as Node3D
	var world_streamer: Node3D = main_node.get_node_or_null("WorldContainer/WorldStreamer") as Node3D
	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var audio_mgr: Node = main_node.get_node_or_null("AudioManager")
	var driving_hud: Control = main_node.get_node_or_null("UILayer/DrivingHUD") as Control
	var telemetry_overlay: Control = main_node.get_node_or_null("UILayer/TelemetryOverlay") as Control
	var settings_modal: Control = main_node.get_node_or_null("UILayer/SettingsModal") as Control

	_check(
		"Main.tscn core scene nodes present",
		world_container != null and env_lighting != null and world_streamer != null
		and player_bus != null and audio_mgr != null and driving_hud != null
		and telemetry_overlay != null and settings_modal != null
	)
	_check(
		"WorldContainer uses PROCESS_MODE_PAUSABLE",
		world_container != null and world_container.process_mode == Node.PROCESS_MODE_PAUSABLE,
		"mode=%s" % str(world_container.process_mode if world_container != null else -1)
	)
	_check(
		"SettingsModal uses PROCESS_MODE_ALWAYS",
		settings_modal != null and settings_modal.process_mode == Node.PROCESS_MODE_ALWAYS,
		"mode=%s" % str(settings_modal.process_mode if settings_modal != null else -1)
	)

	var road_builder: Node = world_streamer.call("get_road_builder") if (world_streamer != null and world_streamer.has_method("get_road_builder")) else null
	_check("WorldStreamer owns active RoadBuilder", road_builder != null)

	# ------------------------------------------------------------------------
	# 2. Route rt00_test_corridor & 4 Zones Verification
	# ------------------------------------------------------------------------
	var route_len: float = float(world_streamer.call("get_route_total_length")) if (world_streamer != null and world_streamer.has_method("get_route_total_length")) else 0.0
	_check("Route rt00_test_corridor built with length > 4200m", route_len > 4200.0, "len=%.2fm" % route_len)

	var zones_dict: Dictionary = world_streamer.call("get_zones_info") as Dictionary if (world_streamer != null and world_streamer.has_method("get_zones_info")) else {}
	var has_all_zones: bool = zones_dict.has("yard") and zones_dict.has("bumps") and zones_dict.has("mountain") and zones_dict.has("highway")
	_check("Route has all 4 zones (yard, bumps, mountain, highway)", has_all_zones, "keys=%s" % str(zones_dict.keys()))

	# ------------------------------------------------------------------------
	# 3. Hero Bus vn_sleeper_40.glb Rig & Render Layer Verification
	# ------------------------------------------------------------------------
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var required_bus_nodes: Array[String] = [
		"Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR",
		"SteeringWheel", "MirrorSurface_L", "MirrorSurface_R",
		"Door_Front", "Door_Mid", "Wiper_L", "Wiper_R",
		"Needle_Speed", "Needle_RPM", "Btn_Headlights", "Btn_Retarder",
	]
	var missing_bus_nodes: Array[String] = []
	if bus_visual != null:
		for nname: String in required_bus_nodes:
			if bus_visual.find_child(nname, true, false) == null:
				missing_bus_nodes.append(nname)
	else:
		missing_bus_nodes.append("BusVisual")
	_check("Hero bus vn_sleeper_40.glb loaded with all required animated/button nodes", missing_bus_nodes.is_empty(), "missing=%s" % str(missing_bus_nodes))

	# ------------------------------------------------------------------------
	# 4. DrivingHUD -> BusController Input Forwarding Contract Check
	# ------------------------------------------------------------------------
	if driving_hud != null and player_bus != null:
		driving_hud.set("_touch_throttle", 0.85)
		driving_hud.set("_touch_brake", 0.0)
		driving_hud.set("_touch_steer", -0.50)
		driving_hud.set("_touch_steer_active", true)
		await _step_process(2)
		var hud_thr: float = float(player_bus.get("throttle_input"))
		var hud_brk: float = float(player_bus.get("brake_input"))
		var hud_str: float = float(player_bus.get("steer_input"))
		_check(
			"DrivingHUD forwards (throttle, brake, steer) in exact BusController contract order",
			hud_thr > 0.70 and hud_brk < 0.05 and hud_str < -0.30,
			"got throttle=%.2f brake=%.2f steer=%.2f" % [hud_thr, hud_brk, hud_str]
		)
		driving_hud.set("_touch_throttle", 0.0)
		driving_hud.set("_touch_brake", 0.0)
		driving_hud.set("_touch_steer", 0.0)
		driving_hud.set("_touch_steer_active", false)
		await _step_process(1)
		# Pause HUD input polling while deterministic physics maneuvers drive BusController directly
		driving_hud.set_process(false)

	# ------------------------------------------------------------------------
	# 5. Yard Settlement Stability Check
	# ------------------------------------------------------------------------
	player_bus.call("set_parking_brake", true)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	await _step_physics(45)
	var yard_snap: Dictionary = player_bus.call("get_telemetry_snapshot") as Dictionary
	var yard_grounded: Array = yard_snap.get("wheel_grounded", []) as Array
	var grounded_count: int = 0
	for g_val: Variant in yard_grounded:
		if bool(g_val):
			grounded_count += 1
	var yard_speed: float = float(yard_snap.get("speed_kmh", 99.0))
	var yard_tipped: bool = bool(yard_snap.get("is_tipped", true))
	_check(
		"Bus settles stably on yard tarmac (4/4 grounded, speed < 1.0 km/h)",
		grounded_count == 4 and yard_speed < 1.0 and not yard_tipped,
		"grounded=%d/4 speed=%.2f km/h tipped=%s" % [grounded_count, yard_speed, str(yard_tipped)]
	)

	# ------------------------------------------------------------------------
	# 6. Highway Accel (AUTO D), Steering L/R, AUTO<->MANUAL M1-M6, Air Brake Drain
	# ------------------------------------------------------------------------
	eb.emit_signal("sandbox_teleport_requested", "highway")
	await _step_physics(20)

	player_bus.call("set_parking_brake", false)
	player_bus.call("set_retarder_level", 0)
	player_bus.call("set_gearbox_mode", gc.GearboxMode.AUTO)
	player_bus.call("set_auto_gear", gc.AutoGear.DRIVE)
	player_bus.call("set_control_inputs", 1.0, 0.0, 0.0)

	_speed_signal_count = 0
	_telemetry_signal_count = 0
	await _step_physics(240)

	var hwy_speed: float = float(player_bus.get("speed_kmh"))
	var hwy_rpm: float = float(player_bus.get("rpm"))
	_check(
		"Highway acceleration in AUTO D reaches > 25 km/h with live telemetry",
		hwy_speed > 25.0 and hwy_rpm > 850.0 and _speed_signal_count > 5 and _telemetry_signal_count > 5,
		"speed=%.1f km/h rpm=%.0f spd_sigs=%d tel_sigs=%d" % [hwy_speed, hwy_rpm, _speed_signal_count, _telemetry_signal_count]
	)

	# Smooth steering Left then Right
	var fwd_before_left: Vector3 = -player_bus.global_basis.z
	var yaw_start: float = atan2(fwd_before_left.x, fwd_before_left.z)
	player_bus.call("set_control_inputs", 0.35, 0.0, -0.55)
	await _step_physics(45)
	var steer_rad_left: float = float(player_bus.get("front_steer_rad"))
	var fwd_after_left: Vector3 = -player_bus.global_basis.z
	var yaw_after_left: float = atan2(fwd_after_left.x, fwd_after_left.z)
	var dyaw_left: float = absf(wrapf(yaw_after_left - yaw_start, -PI, PI))

	player_bus.call("set_control_inputs", 0.35, 0.0, 0.55)
	await _step_physics(70)
	var steer_rad_right: float = float(player_bus.get("front_steer_rad"))
	var fwd_after_right: Vector3 = -player_bus.global_basis.z
	var yaw_after_right: float = atan2(fwd_after_right.x, fwd_after_right.z)
	var dyaw_right: float = absf(wrapf(yaw_after_right - yaw_after_left, -PI, PI))
	player_bus.call("set_control_inputs", 0.20, 0.0, 0.0)

	_check(
		"Ackermann hydraulic steering turns smoothly left and right",
		steer_rad_left > 0.05 and steer_rad_right < -0.05 and dyaw_left > 0.02 and dyaw_right > 0.02,
		"steerL=%.3f steerR=%.3f dyawL=%.3f dyawR=%.3f" % [steer_rad_left, steer_rad_right, dyaw_left, dyaw_right]
	)

	# AUTO <-> MANUAL M1-M6 shifting
	_drivetrain_signal_count = 0
	player_bus.call("set_gearbox_mode", gc.GearboxMode.MANUAL)
	for _s: int in range(6):
		player_bus.call("shift_manual_up")
	var label_m6: String = str(player_bus.get("gear_label"))
	var gear_m6: int = int(player_bus.get("current_gear"))
	for _s: int in range(5):
		player_bus.call("shift_manual_down")
	var label_m1: String = str(player_bus.get("gear_label"))
	var gear_m1: int = int(player_bus.get("current_gear"))
	player_bus.call("set_gearbox_mode", gc.GearboxMode.AUTO)
	player_bus.call("set_auto_gear", gc.AutoGear.DRIVE)
	var label_auto: String = str(player_bus.get("gear_label"))
	_check(
		"Gearbox shifts cleanly AUTO <-> MANUAL M1-M6",
		gear_m6 == 6 and label_m6 == "M6" and gear_m1 == 1 and label_m1 == "M1" and label_auto.begins_with("D") and _drivetrain_signal_count >= 10,
		"m6=(%d,%s) m1=(%d,%s) auto=%s sigs=%d" % [gear_m6, label_m6, gear_m1, label_m1, label_auto, _drivetrain_signal_count]
	)

	# Service air brake deceleration & air pressure drain
	var speed_pre_brake: float = float(player_bus.get("speed_kmh"))
	if speed_pre_brake < 20.0:
		player_bus.call("set_control_inputs", 1.0, 0.0, 0.0)
		await _step_physics(90)
		speed_pre_brake = float(player_bus.get("speed_kmh"))
	var air_pre_brake: float = float(player_bus.get("air_pressure_bar"))
	_air_brake_release_count = 0
	player_bus.call("set_control_inputs", 0.0, 1.0, 0.0)
	await _step_physics(90)
	var speed_post_brake: float = float(player_bus.get("speed_kmh"))
	var air_post_brake: float = float(player_bus.get("air_pressure_bar"))
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	await _step_physics(5)
	_check(
		"Service air brake decelerates coach, drains air bar, and emits hiss release",
		(speed_pre_brake - speed_post_brake) > 12.0 and (air_pre_brake - air_post_brake) > 0.35 and _air_brake_release_count >= 1,
		"spd %.1f->%.1f km/h air %.2f->%.2f bar releases=%d" % [speed_pre_brake, speed_post_brake, air_pre_brake, air_post_brake, _air_brake_release_count]
	)

	# ------------------------------------------------------------------------
	# 7. Bumps Zone: Wheel Compression Oscillation & bus_suspension_bump
	# ------------------------------------------------------------------------
	eb.emit_signal("sandbox_teleport_requested", "bumps")
	await _step_physics(20)
	player_bus.call("set_parking_brake", false)
	player_bus.call("set_retarder_level", 0)
	player_bus.call("set_gearbox_mode", gc.GearboxMode.AUTO)
	player_bus.call("set_auto_gear", gc.AutoGear.DRIVE)
	player_bus.call("set_control_inputs", 0.78, 0.0, 0.0)

	_bump_signal_count = 0
	var min_fl: float = 9.0
	var max_fl: float = -9.0
	for _f: int in range(360):
		await physics_frame
		var comps: PackedFloat32Array = player_bus.get("wheel_compressions") as PackedFloat32Array
		if comps.size() >= 4:
			min_fl = minf(min_fl, comps[0])
			max_fl = maxf(max_fl, comps[0])
	var comp_range: float = max_fl - min_fl
	_check(
		"Bumps zone produces real wheel suspension oscillation & bus_suspension_bump signals",
		comp_range > 0.04 and _bump_signal_count >= 1,
		"fl_range=%.4fm (min=%.3f max=%.3f) bump_sigs=%d" % [comp_range, min_fl, max_fl, _bump_signal_count]
	)

	# ------------------------------------------------------------------------
	# 8. Mountain Zone: Teleport, -9.9% Slope Parking Brake Hold & Retarder L3
	# ------------------------------------------------------------------------
	eb.emit_signal("sandbox_teleport_requested", "mountain")
	await _step_physics(10)
	var mtn_prog: Dictionary = world_streamer.call("get_nearest_route_progress", player_bus.global_position) as Dictionary
	_check("Teleport to mountain zone succeeds", str(mtn_prog.get("zone_id", "")) == "mountain", "zone=%s" % str(mtn_prog.get("zone_id", "")))

	# Position directly onto the straight 150m -9.9% mountain descent chute at s = 2465.0m
	var slope_sample: Dictionary = world_streamer.call("get_spline_sample_at_s", 2465.0) as Dictionary
	var s_pos: Vector3 = slope_sample["pos"] as Vector3
	var s_fwd: Vector3 = slope_sample["forward"] as Vector3
	var s_right: Vector3 = slope_sample["right"] as Vector3
	var s_up: Vector3 = slope_sample["up"] as Vector3
	var slope_basis: Basis = Basis(s_right, s_up, -s_fwd).orthonormalized()
	var slope_xf: Transform3D = Transform3D(slope_basis, s_pos + s_up * 0.35)
	world_streamer.call("update_focus_position", slope_xf.origin)
	player_bus.call("teleport_to_transform", slope_xf)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	player_bus.call("set_parking_brake", true)
	await _step_physics(25)

	var pbrk_start_pos: Vector3 = player_bus.global_position
	var slope_pitch_deg: float = float(player_bus.get("pitch_deg"))
	await _step_physics(90)
	var pbrk_drift: float = player_bus.global_position.distance_to(pbrk_start_pos)
	var pbrk_speed: float = float(player_bus.get("speed_kmh"))
	_check(
		"Parking brake holds 15.2t bus dead-still on -9.9% mountain descent",
		slope_pitch_deg < -3.0 and pbrk_drift < 0.20 and pbrk_speed < 0.8,
		"pitch=%.2f deg drift=%.3fm speed=%.2f km/h" % [slope_pitch_deg, pbrk_drift, pbrk_speed]
	)

	# Accelerate downhill along the straight -9.9% chute then engage Retarder Level 3 (zero air drain)
	player_bus.call("set_parking_brake", false)
	player_bus.call("set_retarder_level", 0)
	player_bus.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _k: int in range(210):
		await physics_frame
		if float(player_bus.get("speed_kmh")) >= 45.0:
			break

	var spd_before_ret: float = float(player_bus.get("speed_kmh"))
	var air_before_ret: float = float(player_bus.get("air_pressure_bar"))
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	player_bus.call("set_retarder_level", 3)
	await _step_physics(160)
	var spd_after_ret: float = float(player_bus.get("speed_kmh"))
	var air_after_ret: float = float(player_bus.get("air_pressure_bar"))
	var ret_lvl_now: int = int(player_bus.get("retarder_level"))
	player_bus.call("set_retarder_level", 0)
	_check(
		"Mountain Retarder Level 3 controls descent speed with zero air pressure drain",
		ret_lvl_now == 3 and spd_before_ret >= 35.0 and spd_after_ret < spd_before_ret - 1.0 and spd_after_ret < 42.0 and air_after_ret >= air_before_ret - 0.01,
		"ret=%d spd %.1f->%.1f km/h air %.2f->%.2f bar" % [ret_lvl_now, spd_before_ret, spd_after_ret, air_before_ret, air_after_ret]
	)

	# ------------------------------------------------------------------------
	# 9. Rescue Upright, 5 Camera Modes, Mirrors Toggle, Day/Sunset/Night, Aux Signals
	# ------------------------------------------------------------------------
	eb.emit_signal("sandbox_teleport_requested", "yard")
	await _step_physics(15)
	player_bus.call("set_parking_brake", true)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)

	# Tip coach sideways then invoke rescue_upright() via EventBus
	var tipped_xf: Transform3D = Transform3D(
		player_bus.global_transform.basis * Basis(Vector3.FORWARD, deg_to_rad(78.0)),
		player_bus.global_position + Vector3(0.0, 1.2, 0.0)
	)
	player_bus.call("teleport_to_transform", tipped_xf)
	await _step_physics(4)
	var was_tipped: bool = bool(player_bus.get("is_tipped"))
	eb.emit_signal("sandbox_rescue_requested")
	await _step_physics(15)
	var roll_after_rescue: float = absf(float(player_bus.get("roll_deg")))
	var tipped_after_rescue: bool = bool(player_bus.get("is_tipped"))
	_check(
		"rescue_upright() recovers tipped bus cleanly onto road",
		was_tipped and not tipped_after_rescue and roll_after_rescue < 8.0,
		"was_tipped=%s after_tipped=%s roll=%.2f deg" % [str(was_tipped), str(tipped_after_rescue), roll_after_rescue]
	)

	# All 5 Camera Modes (0..4) + Mirror SubViewport auto-pause check
	var cam_rig: Node = player_bus.call("get_camera_rig")
	var expected_cam_ids: Array[String] = ["COCKPIT_1P", "CHASE_3P", "CHASE_FAR", "ORBIT_CINEMATIC", "REVERSE_CAM"]
	_camera_mode_events.clear()
	var cams_ok: bool = (cam_rig != null)
	var mirror_paused_in_chase: bool = false
	if cam_rig != null:
		for m: int in range(5):
			player_bus.call("set_camera_mode", m)
			await _step_process(2)
			var active_m: int = int(cam_rig.call("get_camera_mode"))
			var main_cam: Camera3D = cam_rig.call("get_main_camera") as Camera3D
			if active_m != m or main_cam == null or not main_cam.global_position.is_finite():
				cams_ok = false
			if m == gc.CameraMode.CHASE_3P:
				var vps_chase: Array = cam_rig.call("get_mirror_viewports") as Array
				mirror_paused_in_chase = (vps_chase.size() == 2)
				for vp_v: Variant in vps_chase:
					var vp: SubViewport = vp_v as SubViewport
					if vp.render_target_update_mode != SubViewport.UPDATE_DISABLED:
						mirror_paused_in_chase = false
	_check(
		"All 5 camera modes (0..4) switch cleanly and auto-pause mirrors outside 1P",
		cams_ok and mirror_paused_in_chase and _camera_mode_events.size() == 5 and _camera_mode_events == expected_cam_ids,
		"events=%s paused_in_chase=%s" % [str(_camera_mode_events), str(mirror_paused_in_chase)]
	)

	# Mirrors toggle in COCKPIT_1P
	player_bus.call("set_camera_mode", gc.CameraMode.COCKPIT_1P)
	ps.set("mirrors_enabled", true)
	eb.emit_signal("settings_changed")
	await _step_process(3)
	var vps_on: Array = cam_rig.call("get_mirror_viewports") as Array if cam_rig != null else []
	var any_mirror_active_on: bool = false
	for vp_v: Variant in vps_on:
		if (vp_v as SubViewport).render_target_update_mode == SubViewport.UPDATE_ONCE:
			any_mirror_active_on = true

	ps.set("mirrors_enabled", false)
	eb.emit_signal("settings_changed")
	await _step_process(2)
	var all_mirrors_off: bool = (vps_on.size() == 2)
	for vp_v: Variant in vps_on:
		if (vp_v as SubViewport).render_target_update_mode != SubViewport.UPDATE_DISABLED:
			all_mirrors_off = false

	ps.set("mirrors_enabled", true)
	eb.emit_signal("settings_changed")
	_check(
		"Mirrors toggle activates alternating SubViewports when ON and disables when OFF",
		any_mirror_active_on and all_mirrors_off,
		"active_on=%s all_off=%s" % [str(any_mirror_active_on), str(all_mirrors_off)]
	)

	# Day / Sunset / Night lighting presets (0 / 1 / 2)
	_time_of_day_events.clear()
	eb.emit_signal("sandbox_time_preset_requested", gc.TimePreset.SUNSET)
	var p_sunset: int = int(env_lighting.call("get_time_preset"))
	eb.emit_signal("sandbox_time_preset_requested", gc.TimePreset.NIGHT)
	var p_night: int = int(env_lighting.call("get_time_preset"))
	eb.emit_signal("sandbox_time_preset_requested", gc.TimePreset.DAY)
	var p_day: int = int(env_lighting.call("get_time_preset"))
	_check(
		"Day/Sunset/Night lighting presets (0/1/2) apply and emit time_of_day_changed",
		p_sunset == 1 and p_night == 2 and p_day == 0 and _time_of_day_events.size() == 3,
		"presets=(%d,%d,%d) tod_events=%s" % [p_sunset, p_night, p_day, str(_time_of_day_events)]
	)

	# Doors, Wipers, Lights, Horn & Cockpit Button Signals
	_lights_signal_count = 0
	_wipers_signal_count = 0
	_doors_signal_count = 0
	_doors_state_signal_count = 0
	_horn_events.clear()

	player_bus.call("toggle_headlights")
	player_bus.call("toggle_high_beam")
	player_bus.call("toggle_turn_signal", -1)
	player_bus.call("toggle_hazard")
	player_bus.call("cycle_wipers")
	player_bus.call("cycle_wipers")
	player_bus.call("toggle_door_front")
	player_bus.call("toggle_door_mid")
	player_bus.call("set_horn_active", true, "air_horn_vn")
	player_bus.call("set_horn_active", false, "air_horn_vn")
	eb.emit_signal("cockpit_button_pressed", "headlights")

	_check(
		"Doors, wipers, lights, horn, and cockpit button signals fire cleanly",
		_lights_signal_count >= 5 and _wipers_signal_count == 2 and _doors_signal_count == 2
		and _doors_state_signal_count == 2 and _horn_events == [true, false],
		"lights=%d wipers=%d doors=%d/%d horn=%s" % [_lights_signal_count, _wipers_signal_count, _doors_signal_count, _doors_state_signal_count, str(_horn_events)]
	)

	# Re-enable HUD processing & verify Pause/Unpause via SettingsModal
	if driving_hud != null:
		driving_hud.set_process(true)
	await _step_process(1)

	# ------------------------------------------------------------------------
	# 9b. Permanent QA Regression Guards (BUG-V010-005, BUG-V010-008, BUG-V010-009)
	# ------------------------------------------------------------------------
	# Guard 1 (BUG-V010-005): HUD _toggle_gearbox_mode_and_save switches AUTO -> MANUAL and stays MANUAL
	player_bus.call("set_gearbox_mode", gc.GearboxMode.AUTO)
	player_bus.call("set_auto_gear", gc.AutoGear.DRIVE)
	await _step_process(2)
	driving_hud.call("_toggle_gearbox_mode_and_save")
	await _step_process(2)
	var bus_mode_after_m: int = int(player_bus.get("gearbox_mode"))
	var prof_mode_after_m: int = int(ps.get("gearbox_mode"))
	var gear_lbl_after_m: String = str(player_bus.get("gear_label"))
	driving_hud.call("_toggle_gearbox_mode_and_save")
	await _step_process(2)
	var bus_mode_back_auto: int = int(player_bus.get("gearbox_mode"))
	_check(
		"BUG-V010-005 guard: HUD gearbox toggle switches AUTO -> MANUAL and stays MANUAL",
		bus_mode_after_m == gc.GearboxMode.MANUAL
		and prof_mode_after_m == gc.GearboxMode.MANUAL
		and gear_lbl_after_m.begins_with("M")
		and bus_mode_back_auto == gc.GearboxMode.AUTO,
		"after_m=(bus:%d,prof:%d,lbl:%s) back_auto=%d" % [bus_mode_after_m, prof_mode_after_m, gear_lbl_after_m, bus_mode_back_auto]
	)

	# Guard 2 (BUG-V010-008): Corrupt & wrong-type save JSON recovers with 0 script/parse errors
	var qa_tmp_dir: String = "user://_qa_bug008_tmp"
	var qa_tmp_abs: String = ProjectSettings.globalize_path(qa_tmp_dir)
	DirAccess.make_dir_recursive_absolute(qa_tmp_abs)
	var corrupt_path: String = qa_tmp_dir + "/corrupt.json"
	var wrong_type_path: String = qa_tmp_dir + "/wrong_types.json"

	var f_corrupt: FileAccess = FileAccess.open(corrupt_path, FileAccess.WRITE)
	if f_corrupt != null:
		f_corrupt.store_string("{truncated_bad_json: [1, 2,")
		f_corrupt.close()

	var f_wrong: FileAccess = FileAccess.open(wrong_type_path, FileAccess.WRITE)
	if f_wrong != null:
		f_wrong.store_string('{"balance_vnd":[1,2],"steering_mode":{"bad":1},"gearbox_mode":null,"master_volume":{"x":2},"target_fps":null,"mirrors_enabled":[1],"owned_buses":[null,{"x":1}],"active_bus_id":999,"graphics_quality":["bad"]}')
		f_wrong.close()

	var corrupt_loaded: bool = bool(ps.call("load_profile_from", corrupt_path))
	var wrong_loaded: bool = bool(ps.call("load_profile_from", wrong_type_path))
	var recovered_buses: Array = ps.get("owned_buses") as Array
	var bug008_ok: bool = (
		not corrupt_loaded
		and wrong_loaded
		and int(ps.get("balance_vnd")) == 25000000
		and int(ps.get("steering_mode")) == 0
		and int(ps.get("gearbox_mode")) == 0
		and is_equal_approx(float(ps.get("master_volume")), 0.85)
		and int(ps.get("target_fps")) == 60
		and bool(ps.get("mirrors_enabled")) == true
		and recovered_buses.size() == 1
		and str(recovered_buses[0]) == "vn_sleeper_40"
		and str(ps.get("active_bus_id")) == "vn_sleeper_40"
		and str(ps.get("graphics_quality")) == "high"
	)
	DirAccess.remove_absolute(ProjectSettings.globalize_path(corrupt_path))
	DirAccess.remove_absolute(ProjectSettings.globalize_path(wrong_type_path))
	DirAccess.remove_absolute(qa_tmp_abs)
	_check(
		"BUG-V010-008 guard: Corrupt & wrong-type save JSON recover cleanly with 0 errors",
		bug008_ok,
		"corrupt=%s wrong=%s bal=%d steer=%d gear=%d vol=%.2f fps=%d" % [
			str(corrupt_loaded), str(wrong_loaded), int(ps.get("balance_vnd")),
			int(ps.get("steering_mode")), int(ps.get("gearbox_mode")),
			float(ps.get("master_volume")), int(ps.get("target_fps"))
		]
	)

	# Guard 3 (BUG-V010-009): Rescue directly on highway center median (lat=0.0) snaps to clear carriageway
	if driving_hud != null:
		driving_hud.set_process(false)
	var hwy_mid_sample: Dictionary = world_streamer.call("get_spline_sample_at_s", 3350.0) as Dictionary
	var hm_pos: Vector3 = hwy_mid_sample["pos"] as Vector3
	var hm_fwd: Vector3 = hwy_mid_sample["forward"] as Vector3
	var hm_right: Vector3 = hwy_mid_sample["right"] as Vector3
	var hm_up: Vector3 = hwy_mid_sample["up"] as Vector3
	var hm_basis: Basis = Basis(hm_right, hm_up, -hm_fwd).orthonormalized()
	var median_xf: Transform3D = Transform3D(hm_basis, hm_pos + hm_up * 1.15)
	world_streamer.call("update_focus_position", median_xf.origin)
	player_bus.call("teleport_to_transform", median_xf)
	player_bus.call("set_parking_brake", true)
	player_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	await _step_physics(6)

	player_bus.call("rescue_upright")
	await _step_physics(20)
	var hwy_prog_after: Dictionary = world_streamer.call("get_nearest_route_progress", player_bus.global_position) as Dictionary
	var rescued_lat_m: float = absf(float(hwy_prog_after.get("lateral_m", 0.0)))
	var rescued_roll_deg: float = absf(float(player_bus.get("roll_deg")))
	var rescued_tipped: bool = bool(player_bus.get("is_tipped"))
	_check(
		"BUG-V010-009 guard: Highway center-median rescue snaps cleanly onto clear carriageway",
		rescued_lat_m >= 2.0 and rescued_roll_deg < 8.0 and not rescued_tipped,
		"abs_lat=%.2fm roll=%.2f deg tipped=%s" % [rescued_lat_m, rescued_roll_deg, str(rescued_tipped)]
	)

	if driving_hud != null:
		driving_hud.set_process(true)
	await _step_process(1)

	var paused_initial: bool = paused
	eb.emit_signal("request_pause_toggle")
	await _step_process(1)
	var paused_open: bool = paused
	var modal_open: bool = bool(settings_modal.call("is_open"))

	eb.emit_signal("request_pause_toggle")
	await _step_process(1)
	var paused_closed: bool = paused
	var modal_closed: bool = bool(settings_modal.call("is_open"))
	_check(
		"SettingsModal pauses and unpauses SceneTree cleanly (false -> true -> false)",
		not paused_initial and paused_open and modal_open and not paused_closed and not modal_closed,
		"init=%s open=(%s,%s) closed=(%s,%s)" % [str(paused_initial), str(paused_open), str(modal_open), str(paused_closed), str(modal_closed)]
	)

	# ------------------------------------------------------------------------
	# 10. Clean Teardown & Zero Leaked Orphan Nodes
	# ------------------------------------------------------------------------
	_disconnect_test_signals(eb)
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# Restore pre-existing user save state so CI/local runs leave user:// spotless
	if had_existing_save:
		var f_restore: FileAccess = FileAccess.open(gc.SAVE_FILE_PATH, FileAccess.WRITE)
		if f_restore != null:
			f_restore.store_buffer(existing_save_bytes)
			f_restore.close()
	elif FileAccess.file_exists(gc.SAVE_FILE_PATH):
		DirAccess.remove_absolute(save_abs_path)

	main_node.queue_free()
	await _step_process(4)
	await create_timer(0.08).timeout

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Clean teardown with 0 leaked orphan nodes",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 1 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
