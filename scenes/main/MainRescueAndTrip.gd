extends RefCounted

# Driving Scene Rescue, Emergency Refuel/Repair Service, Smart Anti-Stuck Detector
# & Restart-Trip Submodule for scenes/Main.gd (v0.1.23 — ADR-0007)

const HIGHWAY_RESCUE_LANE_OFFSET_M: float = 3.5
const DIVIDED_CORRIDOR_MIN_WIDTH_M: float = 16.0
const RESCUE_CLEARANCE_Y_M: float = 0.25
const EMERGENCY_REFUEL_TARGET_RATIO: float = 0.35
const EMERGENCY_REPAIR_TARGET_RATIO: float = 0.45

var stuck_throttle_sec: float = 0.0
var last_stuck_flag: bool = false
var last_stuck_reason: String = ""
var in_emergency_service: bool = false


func cleanup() -> void:
	stuck_throttle_sec = 0.0
	last_stuck_flag = false
	last_stuck_reason = ""
	in_emergency_service = false


func reset_stuck_state() -> void:
	stuck_throttle_sec = 0.0
	if last_stuck_flag:
		last_stuck_flag = false
		last_stuck_reason = ""
		if EventBus != null:
			EventBus.bus_stuck_state_changed.emit(false, "")


func update_smart_stuck_detector(phys: Node, offroad_dist_m: float, step_dt: float) -> void:
	if phys == null or not is_instance_valid(phys):
		return
	var tel: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
	var offroad: bool = offroad_dist_m > GameConstants.STUCK_OFFROAD_DIST_M
	var gear_lbl: String = str(tel.get("gear_label", "N"))
	var in_drive_gear: bool = (gear_lbl != "N" and gear_lbl != "P")
	var pushing_stuck: bool = (
		bool(phys.call("is_engine_running"))
		and in_drive_gear
		and (not bool(phys.call("get_parking_brake")))
		and (not bool(phys.call("is_rolled_over")))
		and float(tel.get("throttle", 0.0)) > 0.35
		and float(phys.call("get_speed_kmh")) < GameConstants.STUCK_MAX_SPEED_KMH
	)
	if pushing_stuck:
		stuck_throttle_sec += step_dt
	else:
		stuck_throttle_sec = maxf(0.0, stuck_throttle_sec - step_dt * 2.0)
	var stuck_now: bool = offroad or (stuck_throttle_sec >= GameConstants.STUCK_THROTTLE_HOLD_SEC)
	var reason: String = "offroad" if offroad else ("stuck_throttle" if stuck_now else "")
	if stuck_now != last_stuck_flag or reason != last_stuck_reason:
		last_stuck_flag = stuck_now
		last_stuck_reason = reason
		if EventBus != null:
			EventBus.bus_stuck_state_changed.emit(stuck_now, reason)


func perform_rescue(main_node: Node, ws: Node, bus: Node, hud: Node, trip_tracker: RefCounted, default_zone: String) -> void:
	if ws == null or not is_instance_valid(ws) or bus == null or not is_instance_valid(bus):
		return
	if not in_emergency_service:
		var phys_chk: Node = bus.call("get_physics") as Node
		if phys_chk != null and is_instance_valid(phys_chk):
			var empty_fuel: bool = float(phys_chk.call("get_fuel_ratio")) <= 0.01
			var broken_hp: bool = float(phys_chk.call("get_integrity_ratio")) <= 0.02
			if empty_fuel or broken_hp:
				var kind: String = "both" if (empty_fuel and broken_hp) else ("refuel" if empty_fuel else "repair")
				perform_emergency_service(kind, main_node, ws, bus, hud, trip_tracker, default_zone)
				return

	var bus_pos: Vector3 = main_node.call("_get_bus_world_position") as Vector3
	var progress: Dictionary = ws.call("get_nearest_route_progress", bus_pos) as Dictionary
	var s_m: float = float(progress.get("s_m", 0.0))
	var zone_id: String = str(progress.get("zone_id", default_zone)).strip_edges().to_lower()
	var sample: Dictionary = ws.call("get_spline_sample_at_s", s_m) as Dictionary

	var pos: Vector3 = sample.get("pos", Vector3.ZERO) as Vector3
	var forward: Vector3 = sample.get("forward", Vector3.FORWARD) as Vector3
	var right: Vector3 = sample.get("right", Vector3.RIGHT) as Vector3
	var up: Vector3 = sample.get("up", Vector3.UP) as Vector3
	if forward.length_squared() < 0.0001: forward = Vector3.FORWARD
	if right.length_squared() < 0.0001: right = Vector3.RIGHT
	if up.length_squared() < 0.0001: up = Vector3.UP
	forward = forward.normalized(); right = right.normalized(); up = up.normalized()

	# Clear concrete Jersey median on legacy 4-lane highway (BUG-V010-009) & sector-mode divided corridors (SCEN-v0.2.0-P0-01)
	var is_sector_divided: bool = (
		ws.has_method("is_sector_mode")
		and bool(ws.call("is_sector_mode"))
		and float(sample.get("width_m", 20.0)) >= DIVIDED_CORRIDOR_MIN_WIDTH_M
	)
	var lane_offset_m: float = HIGHWAY_RESCUE_LANE_OFFSET_M if (zone_id == "highway" or is_sector_divided) else 0.0
	var safe_pos: Vector3 = pos + right * lane_offset_m + up * RESCUE_CLEARANCE_Y_M
	var safe_xf: Transform3D = Transform3D(Basis(right, up, -forward).orthonormalized(), safe_pos)

	bus.call("rescue_upright", safe_xf)
	if trip_tracker != null:
		trip_tracker.call("notify_teleport", main_node.call("_get_bus_world_position"))
	reset_stuck_state()
	main_node.call("_sync_bus_road_zone", zone_id)
	ws.call("update_focus_position", safe_pos)
	main_node.call("_update_reflection_probe", safe_pos, false)
	if hud != null and is_instance_valid(hud):
		var rescue_msg: String = Localization.t("hud_rescue_done") if Localization != null else "Đã cứu hộ xe về làn an toàn"
		hud.call("show_toast", rescue_msg, 1.8)


func perform_emergency_service(
	service_kind: String, main_node: Node, ws: Node, bus: Node, hud: Node, trip_tracker: RefCounted, default_zone: String
) -> void:
	in_emergency_service = true
	perform_rescue(main_node, ws, bus, hud, trip_tracker, default_zone)
	in_emergency_service = false
	if bus == null or not is_instance_valid(bus):
		return
	var phys: Node = bus.call("get_physics") as Node
	if phys == null or not is_instance_valid(phys):
		return
	var clean_kind: String = service_kind.strip_edges().to_lower()
	var cur_fuel_r: float = float(phys.call("get_fuel_ratio"))
	var cur_hp_r: float = float(phys.call("get_integrity_ratio"))
	var need_fuel: bool = (clean_kind == "refuel" or clean_kind == "both" or cur_fuel_r <= 0.02)
	var need_repair: bool = (clean_kind == "repair" or clean_kind == "both" or cur_hp_r <= 0.10)
	var fee_vnd: int = 0
	var realism_econ: bool = (ProfileState != null and ProfileState.is_realism_economy_active())
	if realism_econ:
		if need_fuel: fee_vnd += GameConstants.EMERGENCY_REFUEL_FEE_VND
		if need_repair: fee_vnd += GameConstants.EMERGENCY_REPAIR_FEE_VND
	var target_fuel: float = maxf(cur_fuel_r, EMERGENCY_REFUEL_TARGET_RATIO) if need_fuel else -1.0
	var target_hp: float = maxf(cur_hp_r, EMERGENCY_REPAIR_TARGET_RATIO) if need_repair else -1.0
	if ProfileState != null and fee_vnd > 0:
		ProfileState.balance_vnd = maxi(ProfileState.balance_vnd - fee_vnd, 0)
	bus.call("apply_emergency_service", target_fuel, target_hp)
	if EventBus != null:
		EventBus.player_profile_updated.emit()
	if hud != null and is_instance_valid(hud):
		if fee_vnd > 0 and Localization != null:
			hud.call("show_toast", Localization.tf("hud_emergency_service_fmt", [Localization.format_vnd(fee_vnd, true)]), 2.4)
		else:
			var free_msg: String = Localization.t("hud_emergency_service_free") if Localization != null else "Cứu hộ & tiếp dầu/vá xe khẩn cấp hoàn tất"
			hud.call("show_toast", free_msg, 2.2)


func reset_bus_for_restart(bus: Node, spawn_xf: Transform3D) -> void:
	if bus == null or not is_instance_valid(bus):
		return
	bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus.call("teleport_to_transform", spawn_xf)
	bus.call("stop_engine")
	bus.call("set_auto_gear", GameConstants.AutoGear.PARK)
	bus.call("set_parking_brake", true)
	bus.call("set_retarder_level", 0)
	bus.call("set_front_door_open", false)
	bus.call("set_luggage_doors_mode", GameConstants.LuggageDoorMode.CLOSED)
	bus.call("set_kneeling", false)
	bus.call("set_headlights", false)
	bus.call("set_high_beam", false)
	bus.call("set_flash_high_beam", false)
	bus.call("set_cabin_light_mode", 0)
	bus.call("set_turn_signal", 0)
	if bool(bus.call("is_hazard_on")):
		bus.call("toggle_hazard")
	bus.call("set_wiper_level", 0)
