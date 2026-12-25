extends SceneTree

# Wave 1 v0.1.12 Official Primary Bus (vn_bluesky_45 BlueSky 45 Touring) End-to-End Audit Suite
# Verifies all 10 frozen v0.1.12 contracts inside Main.tscn on both --headless (Dummy) & Live Vulkan:
#   1. Bus spec schema (vn_bluesky_45, 375 HP, 1800 Nm, 12800 curb / 17200 max GVW, RWD, 6 gears, 4 wheels)
#   2. MultiMesh cabin optimization (40 seats + 7 L + 7 R curtains -> 3 MultiMeshInstance3D, 45 anchors, 134 -> 5 DC)
#   3. 10/10 attachment sockets & 0 material attribute mismatches
#   4. 2K BUSSID Livery PBR preservation (AO/Normal/Clearcoat preserved) + unsafe path rejection
#   5. 1P Anchor_CockpitEye optics (-0.64, 2.14, -4.18 / FOV 52) & Smart Right Mirror gating
#   6. Rearward Swing-Plug Door_Front + Door_Front_Arm (-118 deg, +X/+Z), 6 LuggageDoor_L1..R3 (-62/+62 deg), Kneeling + Auto-Kneel
#   7. Dynamic load mass & CoG shift (0 pax / 0 kg vs 45 pax / 900 kg -> +>3500 kg, CoG Y rises)
#   8. Real physics drive on rt00_test_corridor (4/4 grounded, RWD only, Ackermann asymmetry, >25 km/h, door speed interlock)
#   9. Wet grip & stopping distance (+>=15% wet vs dry, mu<=0.58), Retarder L3 0-heat vs Brake heat+air, <3.5b lock, Real-Frame Highway Rescue (SCEN-v0.1.12-P0-01/P1-01)
#  10. 8/8 3D Ray-OBB cockpit switches + 1280x720 HUD non-overlap (AUDIT-V0112-P1-02) + Light_Head_L surf1 emissive (AUDIT-V0112-P1-01) + 3-tab SettingsModal + Audio 12/12 + Profile roundtrip/migration + 0 orphans

const REQUIRED_SOCKETS: Array[String] = [
	"Socket_Emblem_Front",
	"Socket_Emblem_Rear",
	"Socket_CabinInterior",
	"Socket_Grille",
	"Socket_SunVisor",
	"Socket_LedBoard",
	"Socket_PlateFront",
	"Socket_PlateRear",
	"Socket_Mirrors",
	"Socket_RoofAC",
]

const LUGGAGE_NAMES: Array[String] = [
	"LuggageDoor_L1",
	"LuggageDoor_L2",
	"LuggageDoor_L3",
	"LuggageDoor_R1",
	"LuggageDoor_R2",
	"LuggageDoor_R3",
]

const COCKPIT_BTN_NAMES: Array[String] = [
	"Btn_Headlights",
	"Btn_HighBeam",
	"Btn_Hazard",
	"Btn_Wiper",
	"Btn_DoorFront",
	"Btn_DoorMid",
	"Btn_ParkingBrake",
	"Btn_Retarder",
]

const COCKPIT_BTN_ACTIONS: Array[String] = [
	"headlights",
	"high_beam",
	"hazard",
	"wiper",
	"door_front",
	"luggage_all",
	"parking_brake",
	"retarder",
]

const TMP_PROFILE_PATH: String = "user://test_v0112_profile_roundtrip.json"

var _passed: int = 0
var _failed: int = 0
var _received_cockpit_actions: Array[String] = []


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _on_cockpit_button_pressed(action_id: String) -> void:
	_received_cockpit_actions.append(action_id)


func _count_legacy_cabin_nodes(node: Node) -> int:
	var count: int = 0
	for child: Node in node.get_children():
		if child is MeshInstance3D:
			var nm: String = child.name
			if (nm.begins_with("Seat_L") or nm.begins_with("Seat_R")) and nm != "Seat_RearBench_5":
				count += 1
			elif nm.begins_with("Cabin_Curtain_"):
				count += 1
		count += _count_legacy_cabin_nodes(child)
	return count


func _signed_rotation_deg_around_axis(rel_basis: Basis, axis: Vector3) -> float:
	var q: Quaternion = rel_basis.orthonormalized().get_rotation_quaternion()
	var ang_rad: float = q.get_angle()
	if ang_rad < 0.0001:
		return 0.0
	var sign_dir: float = 1.0 if q.get_axis().dot(axis) >= 0.0 else -1.0
	return rad_to_deg(ang_rad) * sign_dir


func _step_animator(animator: Node, steps: int = 32, dt: float = 0.05) -> void:
	if animator == null:
		return
	for _i: int in range(steps):
		animator.call("update_animation", dt)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN WAVE 1 v0.1.12 BLUESKY 45 PHYSICS & COCKPIT AUDIT ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var gc_script: Script = gc.get_script() as Script if gc != null else null
	var gc_consts: Dictionary = gc_script.get_script_constant_map() if gc_script != null else {}
	var cam_modes: Dictionary = gc_consts.get("CameraMode", {}) as Dictionary if gc_consts.get("CameraMode") is Dictionary else {}
	var lugg_modes: Dictionary = gc_consts.get("LuggageDoorMode", {}) as Dictionary if gc_consts.get("LuggageDoorMode") is Dictionary else {}
	var gbox_modes: Dictionary = gc_consts.get("GearboxMode", {}) as Dictionary if gc_consts.get("GearboxMode") is Dictionary else {}
	var auto_gears: Dictionary = gc_consts.get("AutoGear", {}) as Dictionary if gc_consts.get("AutoGear") is Dictionary else {}
	var cam_cockpit_1p: int = int(cam_modes.get("COCKPIT_1P", 0))
	var lugg_closed: int = int(lugg_modes.get("CLOSED", 0))
	var lugg_right_only: int = int(lugg_modes.get("RIGHT_ONLY", 1))
	var lugg_left_only: int = int(lugg_modes.get("LEFT_ONLY", 2))
	var lugg_all_open: int = int(lugg_modes.get("ALL_OPEN", 3))
	var gbox_auto: int = int(gbox_modes.get("AUTO", 0))
	var gear_neutral: int = int(auto_gears.get("NEUTRAL", 2))
	var gear_drive: int = int(auto_gears.get("DRIVE", 3))
	var default_livery_path: String = str(gc_consts.get("DEFAULT_LIVERY_PATH", "res://assets/textures/liveries/vn_bluesky_45_default.png"))
	var template_livery_path: String = str(gc_consts.get("TEMPLATE_LIVERY_PATH", "res://assets/textures/liveries/vn_bluesky_45_template.png"))
	gc_script = null
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}

	# Start from clean defaults so test checks are deterministic regardless of prior local user state
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish_and_quit(ps, saved_profile, orphans_before)
		return

	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst)
	for _f: int in range(4):
		await process_frame
	for _p: int in range(15):
		await physics_frame

	var world_streamer: Node = main_inst.get_node_or_null("WorldContainer/WorldStreamer")
	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController")
	var audio_mgr: Node = main_inst.get_node_or_null("WorldContainer/AudioManager")
	var driving_hud: Control = main_inst.get_node_or_null("UILayer/DrivingHUD") as Control
	var telemetry_overlay: Control = main_inst.get_node_or_null("UILayer/TelemetryOverlay") as Control
	var settings_modal: Control = main_inst.get_node_or_null("UILayer/SettingsModal") as Control

	var phys: RigidBody3D = bus_ctrl.call("get_physics") as RigidBody3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var animator: Node = bus_ctrl.call("get_cockpit_animator") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_cockpit_animator")) else null
	var bus_visual: Node3D = bus_ctrl.call("get_bus_visual") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_bus_visual")) else null

	var subsystems_ok: bool = (
		world_streamer != null
		and bus_ctrl != null
		and audio_mgr != null
		and driving_hud != null
		and telemetry_overlay != null
		and settings_modal != null
		and phys != null
		and cam_rig != null
		and animator != null
		and bus_visual != null
	)
	_check(
		"Setup: Main.tscn subsystems & BusController stack active",
		subsystems_ok,
		"ws=%s bus=%s audio=%s hud=%s tel=%s modal=%s phys=%s cam=%s anim=%s vis=%s" % [
			str(world_streamer != null), str(bus_ctrl != null), str(audio_mgr != null),
			str(driving_hud != null), str(telemetry_overlay != null), str(settings_modal != null),
			str(phys != null), str(cam_rig != null), str(animator != null), str(bus_visual != null)
		]
	)
	if not subsystems_ok:
		world_streamer = null
		bus_ctrl = null
		audio_mgr = null
		driving_hud = null
		telemetry_overlay = null
		settings_modal = null
		phys = null
		cam_rig = null
		animator = null
		bus_visual = null
		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
		main_ps = null
		for _i: int in range(4):
			await process_frame
		_finish_and_quit(ps, saved_profile, orphans_before)
		return

	# =========================================================================
	# CHECK 1: Bus Spec Schema (vn_bluesky_45)
	# =========================================================================
	var specs: Dictionary = bus_ctrl.call("get_specs_summary") as Dictionary
	var bus_data: Dictionary = bus_ctrl.call("get_bus_data") as Dictionary
	var gear_ratios: Array = specs.get("gear_ratios", []) as Array if specs.get("gear_ratios") is Array else []
	var data_wheels: Array = bus_data.get("wheels", []) as Array if bus_data.get("wheels") is Array else []
	var wheel_states_init: Array = phys.call("get_wheel_states") as Array
	var c1_ok: bool = (
		str(specs.get("bus_id", "")) == "vn_bluesky_45"
		and is_equal_approx(float(specs.get("max_power_hp", 0.0)), 375.0)
		and is_equal_approx(float(specs.get("max_torque_nm", 0.0)), 1800.0)
		and is_equal_approx(float(specs.get("curb_mass_kg", 0.0)), 12800.0)
		and is_equal_approx(float(specs.get("max_gvw_kg", 0.0)), 17200.0)
		and str(specs.get("drivetrain_layout", "")) == "RWD"
		and gear_ratios.size() == 6
		and data_wheels.size() == 4
		and wheel_states_init.size() == 4
	)
	_check(
		"Check 1: Bus spec schema (vn_bluesky_45, 375 HP, 1800 Nm, 12800/17200 kg, RWD, 6 gears, 4 wheels)",
		c1_ok,
		"id=%s hp=%.1f nm=%.1f curb=%.1f gvw=%.1f drv=%s gears=%d wheels=%d/%d" % [
			str(specs.get("bus_id", "")), float(specs.get("max_power_hp", 0.0)),
			float(specs.get("max_torque_nm", 0.0)), float(specs.get("curb_mass_kg", 0.0)),
			float(specs.get("max_gvw_kg", 0.0)), str(specs.get("drivetrain_layout", "")),
			gear_ratios.size(), data_wheels.size(), wheel_states_init.size()
		]
	)

	# =========================================================================
	# CHECK 2: MultiMesh Cabin Optimization (134 -> 5 DC, 45 Seat Anchors)
	# =========================================================================
	var mm_stats: Dictionary = bus_ctrl.call("get_cabin_multimesh_stats") as Dictionary
	var seat_anchors: Array = bus_ctrl.call("get_passenger_seat_anchors") as Array
	var cabin_socket: Node3D = bus_ctrl.call("get_socket_node", "Socket_CabinInterior") as Node3D
	var mm_seats: MultiMeshInstance3D = cabin_socket.find_child("CabinSeatsMultiMesh", true, false) as MultiMeshInstance3D if cabin_socket != null else null
	var mm_curt_l: MultiMeshInstance3D = cabin_socket.find_child("CabinCurtainsLMultiMesh", true, false) as MultiMeshInstance3D if cabin_socket != null else null
	var mm_curt_r: MultiMeshInstance3D = cabin_socket.find_child("CabinCurtainsRMultiMesh", true, false) as MultiMeshInstance3D if cabin_socket != null else null
	var rem_seat_l01: Node = bus_visual.find_child("Seat_L01_A", true, false)
	var rem_curt_l1: Node = bus_visual.find_child("Cabin_Curtain_L1", true, false)
	var rem_legacy_total: int = _count_legacy_cabin_nodes(cabin_socket) if cabin_socket != null else -1

	var c2_stats_ok: bool = (
		int(mm_stats.get("seats_merged", -1)) == 40
		and int(mm_stats.get("curtains_l_merged", -1)) == 7
		and int(mm_stats.get("curtains_r_merged", -1)) == 7
		and int(mm_stats.get("seat_anchors", -1)) == 45
		and seat_anchors.size() == 45
		and int(mm_stats.get("draw_calls_before", -1)) == 134
		and int(mm_stats.get("draw_calls_after", -1)) == 5
	)
	var c2_nodes_ok: bool = (
		mm_seats != null and mm_seats.multimesh != null and mm_seats.multimesh.instance_count == 40
		and mm_curt_l != null and mm_curt_l.multimesh != null and mm_curt_l.multimesh.instance_count == 7
		and mm_curt_r != null and mm_curt_r.multimesh != null and mm_curt_r.multimesh.instance_count == 7
		and rem_seat_l01 == null
		and rem_curt_l1 == null
		and rem_legacy_total == 0
	)
	_check(
		"Check 2: MultiMesh cabin optimization (40 seats + 7L + 7R -> 3 MMIs, 45 anchors, 134->5 DC, 0 individual nodes left)",
		c2_stats_ok and c2_nodes_ok,
		"stats=%s anchors=%d mm=%s/%s/%s legacy_left=%d" % [
			str(mm_stats), seat_anchors.size(),
			str(mm_seats != null), str(mm_curt_l != null), str(mm_curt_r != null), rem_legacy_total
		]
	)
	mm_seats = null
	mm_curt_l = null
	mm_curt_r = null
	rem_seat_l01 = null
	rem_curt_l1 = null
	cabin_socket = null

	# =========================================================================
	# CHECK 3: 10/10 Attachment Sockets & 0 Material Attribute Mismatches
	# =========================================================================
	var sock_names: PackedStringArray = bus_ctrl.call("get_all_socket_names") as PackedStringArray
	var missing_socks: Array[String] = []
	for sn: String in REQUIRED_SOCKETS:
		if bus_ctrl.call("get_socket_node", sn) == null:
			missing_socks.append(sn)
	var attr_mismatches: int = int(bus_ctrl.call("count_material_attribute_mismatches"))
	_check(
		"Check 3: 10/10 sockets registered & 0 material attribute mismatches",
		sock_names.size() == 10 and missing_socks.is_empty() and attr_mismatches == 0,
		"socket_count=%d missing=%s mismatches=%d" % [sock_names.size(), str(missing_socks), attr_mismatches]
	)

	# =========================================================================
	# CHECK 4: 2K BUSSID Livery PBR Preservation & Unsafe Path Rejection
	# =========================================================================
	var liv_mat: StandardMaterial3D = bus_ctrl.call("get_shared_livery_material") as StandardMaterial3D
	var tex_before: Texture2D = liv_mat.albedo_texture if liv_mat != null else null
	var swap_tpl_ok: bool = bool(bus_ctrl.call("apply_custom_livery", template_livery_path))
	var tex_tpl: Texture2D = liv_mat.albedo_texture if liv_mat != null else null
	var pbr_on_tpl_ok: bool = (
		liv_mat != null
		and tex_tpl != null
		and tex_tpl != tex_before
		and liv_mat.ao_texture != null
		and liv_mat.normal_texture != null
		and liv_mat.clearcoat_enabled
	)
	var swap_def_ok: bool = bool(bus_ctrl.call("apply_custom_livery", default_livery_path))
	var tex_restored: Texture2D = liv_mat.albedo_texture if liv_mat != null else null
	var pbr_on_def_ok: bool = (
		liv_mat != null
		and tex_restored != null
		and tex_restored != tex_tpl
		and liv_mat.ao_texture != null
		and liv_mat.normal_texture != null
		and liv_mat.clearcoat_enabled
	)
	var unsafe_trav_rejected: bool = not bool(bus_ctrl.call("apply_custom_livery", "user://liveries/../hack.png"))
	var invalid_missing_rejected: bool = not bool(bus_ctrl.call("apply_custom_livery", "res://assets/textures/liveries/nonexistent_livery.png"))
	_check(
		"Check 4: 2K BUSSID livery swap preserves AO/Normal/Clearcoat & rejects unsafe/invalid paths",
		swap_tpl_ok and pbr_on_tpl_ok and swap_def_ok and pbr_on_def_ok and unsafe_trav_rejected and invalid_missing_rejected,
		"tpl=%s pbr_tpl=%s def=%s pbr_def=%s rej_trav=%s rej_miss=%s" % [
			str(swap_tpl_ok), str(pbr_on_tpl_ok), str(swap_def_ok), str(pbr_on_def_ok),
			str(unsafe_trav_rejected), str(invalid_missing_rejected)
		]
	)
	liv_mat = null
	tex_before = null
	tex_tpl = null
	tex_restored = null

	# =========================================================================
	# CHECK 5: 1P Anchor_CockpitEye Optics & Smart Right Mirror Gating
	# =========================================================================
	cam_rig.call("set_camera_mode", cam_cockpit_1p)
	cam_rig.call("set_mirrors_enabled", true)
	cam_rig.call("set_right_pip_enabled", false)
	cam_rig.call("set_quick_look", 0)
	cam_rig.call("sync_immediate")
	await process_frame

	var eye_local: Vector3 = cam_rig.call("get_cockpit_eye_local") as Vector3
	var fov_1p: float = float(cam_rig.call("get_cockpit_fov"))
	var eye_match: bool = eye_local.distance_to(Vector3(-0.64, 2.14, -4.18)) < 0.02
	var fov_match: bool = is_equal_approx(fov_1p, 52.0)

	var r_paused_forward: bool = not bool(cam_rig.call("is_right_mirror_rendering"))
	cam_rig.call("set_quick_look", 1)
	await process_frame
	var r_woke_quick_look: bool = bool(cam_rig.call("is_right_mirror_rendering"))

	cam_rig.call("set_quick_look", 0)
	cam_rig.call("sync_immediate")
	await process_frame
	var r_paused_again: bool = not bool(cam_rig.call("is_right_mirror_rendering"))

	cam_rig.call("set_right_pip_enabled", true)
	await process_frame
	var r_woke_pip: bool = bool(cam_rig.call("is_right_mirror_rendering"))

	cam_rig.call("set_right_pip_enabled", false)
	cam_rig.call("set_quick_look", 0)
	cam_rig.call("sync_immediate")

	_check(
		"Check 5: 1P Anchor_CockpitEye (-0.64, 2.14, -4.18 / FOV 52) & Smart Right Mirror pause/wake (QuickLook & PiP)",
		eye_match and fov_match and r_paused_forward and r_woke_quick_look and r_paused_again and r_woke_pip,
		"eye=%s fov=%.1f paused_fwd=%s woke_ql=%s paused_back=%s woke_pip=%s" % [
			str(eye_local), fov_1p, str(r_paused_forward), str(r_woke_quick_look),
			str(r_paused_again), str(r_woke_pip)
		]
	)

	# =========================================================================
	# CHECK 6: Rearward Swing-Plug Door_Front + Arm, 6 Luggage Doors, Kneeling + Auto-Kneel
	# =========================================================================
	if ps != null:
		ps.set("auto_kneel_on_door", true)

	var door_front: Node3D = bus_visual.find_child("Door_Front", true, false) as Node3D
	var door_arm: Node3D = bus_visual.find_child("Door_Front_Arm", true, false) as Node3D
	var door_closed_pos: Vector3 = door_front.position if door_front != null else Vector3.ZERO
	var arm_closed_basis: Basis = door_arm.basis if door_arm != null else Basis.IDENTITY

	var lugg_nodes: Array[Node3D] = []
	var lugg_rest_bases: Array[Basis] = []
	for ln: String in LUGGAGE_NAMES:
		var n3: Node3D = bus_visual.find_child(ln, true, false) as Node3D
		lugg_nodes.append(n3)
		lugg_rest_bases.append(n3.basis if n3 != null else Basis.IDENTITY)

	# Open front door while stopped -> triggers rearward swing-plug AND Auto-Kneel (-0.06m)
	var front_opened: bool = bool(bus_ctrl.call("toggle_front_door"))
	var auto_kneel_on: bool = bool(bus_ctrl.call("is_kneeling"))
	_step_animator(animator, 34, 0.05)
	for _kp: int in range(85):
		await physics_frame

	var door_dx: float = (door_front.position.x - door_closed_pos.x) if door_front != null else 0.0
	var door_dz: float = (door_front.position.z - door_closed_pos.z) if door_front != null else 0.0
	var arm_deg: float = _signed_rotation_deg_around_axis(door_arm.basis * arm_closed_basis.inverse(), Vector3.UP) if door_arm != null else 0.0
	var tel_kneel: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
	var kneel_off_m: float = float(tel_kneel.get("kneel_offset_m", 0.0))

	# Close front door -> Auto-Kneel releases
	var front_closed: bool = bool(bus_ctrl.call("toggle_front_door")) and not bool(bus_ctrl.call("is_front_door_open"))
	var auto_kneel_off: bool = not bool(bus_ctrl.call("is_kneeling"))
	_step_animator(animator, 34, 0.05)

	# Manual kneeling toggle verification
	var manual_kneel_on: bool = bool(bus_ctrl.call("toggle_kneeling")) and bool(bus_ctrl.call("is_kneeling"))
	var manual_kneel_off: bool = bool(bus_ctrl.call("toggle_kneeling")) and not bool(bus_ctrl.call("is_kneeling"))

	# 6 Luggage doors cycling: RIGHT_ONLY -> LEFT_ONLY -> ALL_OPEN -> CLOSED
	var m_right: int = int(bus_ctrl.call("cycle_luggage_doors"))
	_step_animator(animator, 34, 0.05)
	var r_only_ok: bool = (m_right == lugg_right_only)
	for i: int in range(6):
		if lugg_nodes[i] == null:
			r_only_ok = false
			continue
		var deg_z: float = _signed_rotation_deg_around_axis(lugg_rest_bases[i].inverse() * lugg_nodes[i].basis, Vector3.BACK)
		if i < 3:
			r_only_ok = r_only_ok and absf(deg_z) < 1.5
		else:
			r_only_ok = r_only_ok and absf(deg_z - 62.0) < 2.5

	var m_left: int = int(bus_ctrl.call("cycle_luggage_doors"))
	_step_animator(animator, 34, 0.05)
	var l_only_ok: bool = (m_left == lugg_left_only)
	for i: int in range(6):
		if lugg_nodes[i] == null:
			l_only_ok = false
			continue
		var deg_z: float = _signed_rotation_deg_around_axis(lugg_rest_bases[i].inverse() * lugg_nodes[i].basis, Vector3.BACK)
		if i < 3:
			l_only_ok = l_only_ok and absf(deg_z + 62.0) < 2.5
		else:
			l_only_ok = l_only_ok and absf(deg_z) < 1.5

	var m_all: int = int(bus_ctrl.call("cycle_luggage_doors"))
	_step_animator(animator, 34, 0.05)
	var all_open_ok: bool = (m_all == lugg_all_open)
	for i: int in range(6):
		if lugg_nodes[i] == null:
			all_open_ok = false
			continue
		var deg_z: float = _signed_rotation_deg_around_axis(lugg_rest_bases[i].inverse() * lugg_nodes[i].basis, Vector3.BACK)
		var expected_z: float = -62.0 if i < 3 else 62.0
		all_open_ok = all_open_ok and absf(deg_z - expected_z) < 2.5

	var m_closed: int = int(bus_ctrl.call("cycle_luggage_doors"))
	_step_animator(animator, 34, 0.05)
	var closed_ok: bool = (m_closed == lugg_closed)
	for i: int in range(6):
		if lugg_nodes[i] == null:
			closed_ok = false
			continue
		var deg_z: float = _signed_rotation_deg_around_axis(lugg_rest_bases[i].inverse() * lugg_nodes[i].basis, Vector3.BACK)
		closed_ok = closed_ok and absf(deg_z) < 1.5

	var door_swing_ok: bool = (
		front_opened and front_closed
		and door_dx > 0.15 and door_dz > 0.65
		and absf(arm_deg + 118.0) < 2.5
	)
	var kneel_ok: bool = auto_kneel_on and absf(kneel_off_m - 0.06) < 0.006 and auto_kneel_off and manual_kneel_on and manual_kneel_off
	_check(
		"Check 6: Rearward Swing-Plug Door_Front (-118 deg, +X/+Z), 6 LuggageDoors cycle (-62/+62 deg), Kneeling (-0.06m) + Auto-Kneel",
		door_swing_ok and kneel_ok and r_only_ok and l_only_ok and all_open_ok and closed_ok,
		"dx=%.3f dz=%.3f arm=%.1fdeg kneel=%.3fm ak=%s/%s mk=%s/%s lugg=%s/%s/%s/%s" % [
			door_dx, door_dz, arm_deg, kneel_off_m, str(auto_kneel_on), str(auto_kneel_off),
			str(manual_kneel_on), str(manual_kneel_off),
			str(r_only_ok), str(l_only_ok), str(all_open_ok), str(closed_ok)
		]
	)
	door_front = null
	door_arm = null
	lugg_nodes.clear()

	# =========================================================================
	# CHECK 7: Dynamic Load Shifts Real Mass & Center of Gravity
	# =========================================================================
	bus_ctrl.call("set_dynamic_load", 0, 0.0, 0.85)
	var mass_empty: float = phys.mass
	var cog_empty_y: float = phys.center_of_mass.y

	bus_ctrl.call("set_dynamic_load", 45, 900.0, 0.85)
	var mass_full: float = phys.mass
	var cog_full_y: float = phys.center_of_mass.y
	var mass_delta: float = mass_full - mass_empty

	_check(
		"Check 7: Dynamic load shifts real RigidBody3D mass (+>3500 kg) & CoG Y upward",
		mass_delta > 3500.0 and cog_full_y > cog_empty_y + 0.05 and mass_full <= 17200.0,
		"empty=%.1fkg (cog_y=%.4f) -> full=%.1fkg (cog_y=%.4f) delta=%.1fkg" % [
			mass_empty, cog_empty_y, mass_full, cog_full_y, mass_delta
		]
	)
	bus_ctrl.call("set_dynamic_load", 28, 420.0, 0.85)

	# =========================================================================
	# CHECK 8: Real Physics Drive on rt00_test_corridor (RWD, Ackermann, >25 km/h, Door Lock)
	# =========================================================================
	# Suspend HUD per-frame polling during scripted physics checks so DrivingHUD does not overwrite inputs
	driving_hud.set_process(false)

	var hw_spawn: Transform3D = world_streamer.call("get_zone_spawn_transform", "highway") as Transform3D
	bus_ctrl.call("teleport_to_transform", hw_spawn)
	world_streamer.call("update_focus_position", phys.global_position)
	bus_ctrl.call("set_gearbox_mode", gbox_auto)
	bus_ctrl.call("set_retarder_level", 0)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _s: int in range(20):
		await physics_frame

	bus_ctrl.call("set_engine_running", true)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	var peak_speed_kmh: float = 0.0
	for _drv: int in range(360):
		await physics_frame
		world_streamer.call("update_focus_position", phys.global_position)
		var cur_spd: float = float(phys.call("get_speed_kmh"))
		if cur_spd > peak_speed_kmh:
			peak_speed_kmh = cur_spd
		if cur_spd >= 32.0 and _drv >= 60:
			break

	var ws_drive: Array = phys.call("get_wheel_states") as Array
	var grounded_cnt: int = 0
	for i: int in range(mini(4, ws_drive.size())):
		if bool((ws_drive[i] as Dictionary).get("grounded", false)):
			grounded_cnt += 1

	var rwd_layout_ok: bool = (
		ws_drive.size() == 4
		and not bool((ws_drive[0] as Dictionary).get("driven", true))
		and not bool((ws_drive[1] as Dictionary).get("driven", true))
		and bool((ws_drive[2] as Dictionary).get("driven", false))
		and bool((ws_drive[3] as Dictionary).get("driven", false))
	)
	var speed_at_lock_test: float = float(phys.call("get_speed_kmh"))
	var door_blocked_at_speed: bool = (
		speed_at_lock_test > 5.0
		and not bool(bus_ctrl.call("toggle_front_door"))
		and not bool(bus_ctrl.call("is_front_door_open"))
		and not bool(bus_ctrl.call("set_luggage_doors_mode", lugg_all_open))
	)

	# Steer right while rolling to verify Front-Only Ackermann asymmetry (|FR| > |FL|, |RL|==|RR|==0)
	bus_ctrl.call("set_control_inputs", 0.25, 0.0, 0.85)
	for _st: int in range(35):
		await physics_frame
	var ws_steer: Array = phys.call("get_wheel_states") as Array
	var fl_deg: float = absf(float((ws_steer[0] as Dictionary).get("steer_deg", 0.0)))
	var fr_deg: float = absf(float((ws_steer[1] as Dictionary).get("steer_deg", 0.0)))
	var rl_deg: float = absf(float((ws_steer[2] as Dictionary).get("steer_deg", 0.0)))
	var rr_deg: float = absf(float((ws_steer[3] as Dictionary).get("steer_deg", 0.0)))
	var ackermann_ok: bool = (
		fl_deg > 5.0
		and fr_deg > 5.0
		and absf(fr_deg - fl_deg) > 0.4
		and fr_deg > fl_deg
		and is_equal_approx(rl_deg, 0.0)
		and is_equal_approx(rr_deg, 0.0)
	)

	_check(
		"Check 8: Real drive (4/4 grounded, RWD only, Ackermann |FL|!=|FR| & rear 0, >25 km/h, door speed lock)",
		grounded_cnt == 4 and rwd_layout_ok and peak_speed_kmh > 25.0 and door_blocked_at_speed and ackermann_ok,
		"grounded=%d/4 rwd=%s peak_spd=%.1f door_blk=%s ack(FL=%.2f FR=%.2f RL=%.2f RR=%.2f)" % [
			grounded_cnt, str(rwd_layout_ok), peak_speed_kmh, str(door_blocked_at_speed),
			fl_deg, fr_deg, rl_deg, rr_deg
		]
	)

	# =========================================================================
	# CHECK 9: Wet Grip & Stopping Distance, Retarder L3 0-Heat vs Brake Heat/Air, Low-Air Lock & Real-Frame Highway Rescue
	# =========================================================================
	# 9a (SCEN-v0.1.12-P1-01). Dry vs Wet (0.85) grip mu (<= 0.58) & real 50->0 km/h emergency stopping distance (>= +15% longer on wet)
	bus_ctrl.call("set_wetness", 0.0)
	bus_ctrl.call("teleport_to_transform", hw_spawn)
	world_streamer.call("update_focus_position", phys.global_position)
	bus_ctrl.call("set_gearbox_mode", gbox_auto)
	bus_ctrl.call("set_retarder_level", 0)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _sd0: int in range(15):
		await physics_frame
	var mu_dry: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("effective_mu", 0.0))

	bus_ctrl.call("set_engine_running", true)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _ad: int in range(720):
		await physics_frame
		world_streamer.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) >= 50.0:
			break
	var dry_start_pos: Vector3 = phys.global_position
	var dry_start_spd: float = float(phys.call("get_speed_kmh"))
	var air_before_brk: float = float(phys.call("get_air_pressure_bar"))
	var air_min_brk: float = air_before_brk
	var temp_max_brk: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("brake_temp_c", 45.0))
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0)
	for _bd: int in range(420):
		await physics_frame
		world_streamer.call("update_focus_position", phys.global_position)
		var a_now: float = float(phys.call("get_air_pressure_bar"))
		if a_now < air_min_brk:
			air_min_brk = a_now
		var t_now: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("brake_temp_c", 45.0))
		if t_now > temp_max_brk:
			temp_max_brk = t_now
		if float(phys.call("get_speed_kmh")) <= 1.0:
			break
	var dry_stop_raw_m: float = dry_start_pos.distance_to(phys.global_position)
	var dry_stop_norm_m: float = dry_stop_raw_m * pow(50.0 / maxf(dry_start_spd, 1.0), 2.0)

	# Repeat identical emergency stop from 50 km/h on wet asphalt (wetness = 0.85)
	bus_ctrl.call("set_wetness", 0.85)
	bus_ctrl.call("teleport_to_transform", hw_spawn)
	world_streamer.call("update_focus_position", phys.global_position)
	bus_ctrl.call("set_retarder_level", 0)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	for _sw0: int in range(15):
		await physics_frame
	var mu_wet: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("effective_mu", 0.0))

	bus_ctrl.call("set_engine_running", true)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _aw: int in range(720):
		await physics_frame
		world_streamer.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) >= 50.0:
			break
	var wet_start_pos: Vector3 = phys.global_position
	var wet_start_spd: float = float(phys.call("get_speed_kmh"))
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0)
	for _bw: int in range(540):
		await physics_frame
		world_streamer.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) <= 1.0:
			break
	var wet_stop_raw_m: float = wet_start_pos.distance_to(phys.global_position)
	var wet_stop_norm_m: float = wet_stop_raw_m * pow(50.0 / maxf(wet_start_spd, 1.0), 2.0)
	var wet_stop_ratio: float = wet_stop_norm_m / maxf(dry_stop_norm_m, 0.01)
	bus_ctrl.call("set_wetness", 0.0)

	var wet_grip_and_stop_ok: bool = (
		mu_dry >= 0.80
		and mu_wet <= 0.58
		and mu_wet < mu_dry - 0.25
		and dry_start_spd >= 48.0
		and wet_start_spd >= 48.0
		and dry_stop_norm_m > 3.0
		and wet_stop_ratio >= 1.15
	)
	_check(
		"Check 9a (SCEN-v0.1.12-P1-01): Wet grip mu<=0.58 & 50->0 km/h wet stopping distance >= +15% longer than dry",
		wet_grip_and_stop_ok,
		"mu=%.2f->%.2f dry=%.2fm(v0=%.1f) wet=%.2fm(v0=%.1f) ratio=%.2fx" % [
			mu_dry, mu_wet, dry_stop_norm_m, dry_start_spd, wet_stop_norm_m, wet_start_spd, wet_stop_ratio
		]
	)

	# 9b. Retarder L3 brakes with zero thermal rise vs Service Brake heating (> 45 C) & air consumption
	bus_ctrl.call("teleport_to_transform", hw_spawn)
	world_streamer.call("update_focus_position", phys.global_position)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_auto_gear", gear_drive)
	bus_ctrl.call("set_retarder_level", 0)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _a1: int in range(360):
		await physics_frame
		world_streamer.call("update_focus_position", phys.global_position)
		if float(phys.call("get_speed_kmh")) >= 45.0:
			break

	var spd_before_ret: float = float(phys.call("get_speed_kmh"))
	var temp_before_ret: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("brake_temp_c", 45.0))
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("set_retarder_level", 3)
	for _r1: int in range(90):
		await physics_frame
	var spd_after_ret: float = float(phys.call("get_speed_kmh"))
	var temp_after_ret: float = float((phys.call("get_telemetry_snapshot") as Dictionary).get("brake_temp_c", 45.0))
	var retarder_ok: bool = (spd_after_ret < spd_before_ret - 5.0) and (temp_after_ret <= temp_before_ret + 0.05)
	var service_brake_heat_air_ok: bool = (temp_max_brk > 45.5) and (air_min_brk < air_before_brk - 0.15)
	bus_ctrl.call("set_retarder_level", 0)

	# 9c. Low-air & Spring-Brake < 3.5 bar emergency lock (bring bus to full stop first)
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0)
	for _stop: int in range(120):
		await physics_frame
		if float(phys.call("get_speed_kmh")) < 0.35:
			break
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("set_parking_brake", false)
	for _st0: int in range(6):
		await physics_frame
	var drain_amt: float = maxf(float(phys.call("get_air_pressure_bar")) - 3.0, 0.0)
	phys.call("consume_air", drain_amt)
	await physics_frame
	await physics_frame
	var tel_low_air: Dictionary = phys.call("get_telemetry_snapshot") as Dictionary
	var low_air_lock_flags_ok: bool = (
		float(tel_low_air.get("air_pressure_bar", 10.0)) < 3.5
		and bool(tel_low_air.get("air_low_warning", false))
		and bool(tel_low_air.get("spring_brake_locked", false))
		and bool(phys.call("get_parking_brake"))
	)
	bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0)
	for _lk: int in range(30):
		await physics_frame
	var locked_stationary: bool = float(phys.call("get_speed_kmh")) < 1.5
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)

	_check(
		"Check 9b-c: Retarder L3 0-heat vs Service Brake heat+air consumption & <3.5 bar spring-brake lock",
		retarder_ok and service_brake_heat_air_ok and low_air_lock_flags_ok and locked_stationary,
		"ret=%.1f->%.1f(T=%.1f->%.1f) brkT=%.1f air=%.2f->%.2f lock=%s/%s" % [
			spd_before_ret, spd_after_ret, temp_before_ret, temp_after_ret,
			temp_max_brk, air_before_brk, air_min_brk, str(low_air_lock_flags_ok), str(locked_stationary)
		]
	)

	# 9d (SCEN-v0.1.12-P0-01). Real process_frame Rescue persistence on highway median across 15 physics frames
	var hw_mid_sample: Dictionary = world_streamer.call("get_spline_sample_at_s", 3400.0) as Dictionary
	var hw_pos: Vector3 = hw_mid_sample.get("pos", Vector3.ZERO) as Vector3
	var hw_fwd: Vector3 = hw_mid_sample.get("forward", Vector3.FORWARD) as Vector3
	var hw_right: Vector3 = hw_mid_sample.get("right", Vector3.RIGHT) as Vector3
	var hw_up: Vector3 = hw_mid_sample.get("up", Vector3.UP) as Vector3
	var tipped_basis: Basis = Basis(hw_right, hw_up, -hw_fwd).orthonormalized().rotated(hw_fwd.normalized(), deg_to_rad(70.0))
	phys.global_transform = Transform3D(tipped_basis, hw_pos + hw_up * 1.2)
	phys.linear_velocity = hw_right * 1.5
	phys.angular_velocity = hw_fwd.normalized() * 0.8
	world_streamer.call("update_focus_position", phys.global_position)
	# Let physics simulate the crashed/tilted median state, then trigger rescue strictly on a process_frame (UI frame)
	for _crash_f: int in range(4):
		await physics_frame
	await process_frame
	if eb != null:
		eb.emit_signal("sandbox_rescue_requested")
	for _rs: int in range(15):
		await physics_frame
	world_streamer.call("update_focus_position", phys.global_position)
	var rescue_prog: Dictionary = world_streamer.call("get_nearest_route_progress", phys.global_position) as Dictionary
	var rescue_zone: String = str(rescue_prog.get("zone_id", ""))
	var rescue_lat_signed: float = float(rescue_prog.get("lateral_m", 0.0))
	var rescue_lat: float = absf(rescue_lat_signed)
	var rescue_up_y: float = phys.global_basis.y.y
	var rescue_upright: bool = rescue_up_y > 0.96 and not bool(phys.call("is_rolled_over"))
	var rescue_ok: bool = (rescue_zone == "highway" and rescue_lat >= 2.0 and rescue_upright)

	driving_hud.set_process(true)

	_check(
		"Check 9d (SCEN-v0.1.12-P0-01): Real process_frame Highway Rescue persists upright (up.y>0.96) in clear lane (|lat|>=2.0m) after 15 physics frames",
		rescue_ok,
		"zone=%s lat=%.2fm (|lat|=%.2fm) up.y=%.4f rolled=%s" % [
			rescue_zone, rescue_lat_signed, rescue_lat, rescue_up_y, str(bool(phys.call("is_rolled_over")))
		]
	)

	# =========================================================================
	# CHECK 10: 8/8 3D Cockpit Switches, 3-Tab SettingsModal, HUD Hide, Audio 12/12, Profile Roundtrip/Migration & 0 Orphans
	# =========================================================================
	# 10a. 8/8 3D Ray-OBB cockpit switches via try_interact_cockpit_screen_pos
	bus_ctrl.call("set_auto_gear", gear_neutral)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	cam_rig.call("set_camera_mode", cam_cockpit_1p)
	cam_rig.call("set_quick_look", 0)
	cam_rig.call("sync_immediate")
	await physics_frame
	await process_frame

	_received_cockpit_actions.clear()
	if eb != null and not eb.is_connected("cockpit_button_pressed", _on_cockpit_button_pressed):
		eb.connect("cockpit_button_pressed", _on_cockpit_button_pressed)

	var active_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D
	var hud_rects: Dictionary = driving_hud.call("get_hud_layout_rects") as Dictionary if driving_hud.has_method("get_hud_layout_rects") else {}
	var right_hud_rects: Array[Dictionary] = []
	var right_keys: Array[String] = [
		"auto_P", "auto_R", "auto_N", "auto_D",
		"am_toggle", "manual_up", "manual_down", "manual_disp",
		"parking", "retarder", "gas", "brake",
	]
	var has_explicit_shifter_rects: bool = false
	for rk: String in right_keys:
		if hud_rects.has(rk) and hud_rects[rk] is Rect2:
			var r_val: Rect2 = hud_rects[rk] as Rect2
			if r_val.size.x > 0.0 and r_val.size.y > 0.0:
				right_hud_rects.append({"name": rk, "rect": r_val})
				if rk.begins_with("auto_") or rk.begins_with("manual_"):
					has_explicit_shifter_rects = true
	if hud_rects.has("auto_gears") and hud_rects["auto_gears"] is Array:
		var ag_arr: Array = hud_rects["auto_gears"] as Array
		for gi: int in range(ag_arr.size()):
			if ag_arr[gi] is Rect2:
				var gr: Rect2 = ag_arr[gi] as Rect2
				if gr.size.x > 0.0 and gr.size.y > 0.0:
					right_hud_rects.append({"name": "auto_gear_%d" % gi, "rect": gr})
					has_explicit_shifter_rects = true
	if not has_explicit_shifter_rects and hud_rects.has("am_toggle") and hud_rects.has("gas"):
		var am_r: Rect2 = hud_rects["am_toggle"] as Rect2
		var gas_r: Rect2 = hud_rects["gas"] as Rect2
		if am_r.size.x > 0.0 and gas_r.end.y > am_r.end.y:
			right_hud_rects.append({
				"name": "shifter_col",
				"rect": Rect2(am_r.position.x, am_r.end.y, am_r.size.x, gas_r.end.y - am_r.end.y),
			})

	var hit_count: int = 0
	var matched_actions: int = 0
	var hud_overlaps: Array[String] = []
	for i: int in range(COCKPIT_BTN_NAMES.size()):
		var b_name: String = COCKPIT_BTN_NAMES[i]
		var exp_action: String = COCKPIT_BTN_ACTIONS[i]
		var bn: Node3D = bus_visual.find_child(b_name, true, false) as Node3D
		if bn == null or active_cam == null:
			continue
		var loc_center: Vector3 = Vector3.ZERO
		if bn is MeshInstance3D and (bn as MeshInstance3D).mesh != null:
			loc_center = (bn as MeshInstance3D).mesh.get_aabb().get_center()
		var world_center: Vector3 = bn.global_transform * loc_center
		var scr_pos: Vector2 = active_cam.unproject_position(world_center)
		for entry: Dictionary in right_hud_rects:
			var hr: Rect2 = entry["rect"] as Rect2
			if hr.has_point(scr_pos):
				hud_overlaps.append("%s@(%d,%d)->%s" % [b_name, int(round(scr_pos.x)), int(round(scr_pos.y)), str(entry["name"])])
		var prev_len: int = _received_cockpit_actions.size()
		if bool(bus_ctrl.call("try_interact_cockpit_screen_pos", scr_pos, active_cam)):
			hit_count += 1
			if _received_cockpit_actions.size() > prev_len and _received_cockpit_actions[_received_cockpit_actions.size() - 1] == exp_action:
				matched_actions += 1
		bn = null
	active_cam = null

	if eb != null and eb.is_connected("cockpit_button_pressed", _on_cockpit_button_pressed):
		eb.disconnect("cockpit_button_pressed", _on_cockpit_button_pressed)
	_received_cockpit_actions.clear()

	_check(
		"Check 10a: 8/8 3D Ray-OBB cockpit switches clicked & matched exact actions",
		hit_count == 8 and matched_actions == 8,
		"hits=%d/8 matched_actions=%d/8" % [hit_count, matched_actions]
	)
	_check(
		"Check 10a-HUD (AUDIT-V0112-P1-02 / BUG-V0112-P1-01): 0/8 projected 3D Btn_* switches overlap right-side HUD rects",
		right_hud_rects.size() >= 5 and hud_overlaps.is_empty(),
		"checked_rects=%d overlaps=%s" % [right_hud_rects.size(), str(hud_overlaps)]
	)

	# 10a-Lights (AUDIT-V0112-P1-01): Light_Head_L surface 1 (mat_led_white) toggles emission while surface 0 (mat_exhaust_chrome) stays non-emissive
	var head_l: MeshInstance3D = bus_visual.find_child("Light_Head_L", true, false) as MeshInstance3D
	var head_surf_names_ok: bool = false
	var head_s0_non_emissive_ok: bool = false
	var head_s1_toggle_ok: bool = false
	var e1_off: float = -1.0
	var e1_on: float = -1.0
	var e1_off2: float = -1.0
	if head_l != null and head_l.mesh != null and head_l.mesh.get_surface_count() >= 2:
		var base_m0: Material = head_l.mesh.surface_get_material(0)
		var base_m1: Material = head_l.mesh.surface_get_material(1)
		head_surf_names_ok = (
			base_m0 != null and base_m0.resource_name == "mat_exhaust_chrome"
			and base_m1 != null and base_m1.resource_name == "mat_led_white"
		)
		base_m0 = null
		base_m1 = null

		bus_ctrl.call("set_headlights", false)
		await process_frame
		var s0_off: StandardMaterial3D = head_l.get_active_material(0) as StandardMaterial3D
		var s1_off: StandardMaterial3D = head_l.get_active_material(1) as StandardMaterial3D
		var s0_off_clean: bool = s0_off != null and ((not s0_off.emission_enabled) or s0_off.emission_energy_multiplier <= 0.01)
		e1_off = (s1_off.emission_energy_multiplier if s1_off.emission_enabled else 0.0) if s1_off != null else -1.0

		bus_ctrl.call("set_headlights", true)
		await process_frame
		var s0_on: StandardMaterial3D = head_l.get_active_material(0) as StandardMaterial3D
		var s1_on: StandardMaterial3D = head_l.get_active_material(1) as StandardMaterial3D
		var s0_on_clean: bool = s0_on != null and ((not s0_on.emission_enabled) or s0_on.emission_energy_multiplier <= 0.01)
		e1_on = (s1_on.emission_energy_multiplier if s1_on.emission_enabled else 0.0) if s1_on != null else -1.0

		bus_ctrl.call("set_headlights", false)
		await process_frame
		var s0_off2: StandardMaterial3D = head_l.get_active_material(0) as StandardMaterial3D
		var s1_off2: StandardMaterial3D = head_l.get_active_material(1) as StandardMaterial3D
		var s0_off2_clean: bool = s0_off2 != null and ((not s0_off2.emission_enabled) or s0_off2.emission_energy_multiplier <= 0.01)
		e1_off2 = (s1_off2.emission_energy_multiplier if s1_off2.emission_enabled else 0.0) if s1_off2 != null else -1.0

		head_s0_non_emissive_ok = s0_off_clean and s0_on_clean and s0_off2_clean
		head_s1_toggle_ok = (e1_off >= 0.0 and e1_off <= 0.5 and e1_on > 1.5 and e1_on > e1_off + 1.0 and e1_off2 <= 0.5)
		s0_off = null
		s1_off = null
		s0_on = null
		s1_on = null
		s0_off2 = null
		s1_off2 = null
	head_l = null

	_check(
		"Check 10a-Lights (AUDIT-V0112-P1-01): Light_Head_L surf1 (mat_led_white) toggles emission ON/OFF while surf0 (mat_exhaust_chrome) stays non-emissive",
		head_surf_names_ok and head_s0_non_emissive_ok and head_s1_toggle_ok,
		"surf_names=%s s0_non_emis=%s s1_energy=(off=%.2f -> on=%.2f -> off=%.2f)" % [
			str(head_surf_names_ok), str(head_s0_non_emissive_ok), e1_off, e1_on, e1_off2
		]
	)

	# 10b. SettingsModal 4 tabs (TAB_DRIVING, TAB_GRAPHICS, TAB_SOUND, TAB_OTHER) & DrivingHUD hides on modal open
	var sm_script: Script = settings_modal.get_script() as Script
	var sm_consts: Dictionary = sm_script.get_script_constant_map() if sm_script != null else {}
	var tab_drv: int = int(sm_consts.get("TAB_DRIVING", -1))
	var tab_gfx: int = int(sm_consts.get("TAB_GRAPHICS", -1))
	var tab_snd: int = int(sm_consts.get("TAB_SOUND", -1))
	var tab_oth: int = int(sm_consts.get("TAB_OTHER", -1))
	sm_script = null
	var tab_const_ok: bool = (
		tab_drv == 0
		and tab_gfx == 1
		and tab_snd == 2
		and tab_oth == 3
	)
	settings_modal.call("open_modal")
	await process_frame
	var modal_opened_ok: bool = bool(settings_modal.call("is_open")) and self.paused and (not driving_hud.visible)

	settings_modal.call("select_tab", tab_drv)
	var p_drv: Control = settings_modal.find_child("DrivingTab", true, false) as Control
	var p_gfx: Control = settings_modal.find_child("GraphicsEnvTab", true, false) as Control
	var p_snd: Control = settings_modal.find_child("SoundTab", true, false) as Control
	var t0_ok: bool = p_drv != null and p_drv.visible and p_gfx != null and (not p_gfx.visible) and p_snd != null and (not p_snd.visible)

	settings_modal.call("select_tab", tab_gfx)
	var t1_ok: bool = p_drv != null and (not p_drv.visible) and p_gfx != null and p_gfx.visible and p_snd != null and (not p_snd.visible)

	settings_modal.call("select_tab", tab_snd)
	var t2_ok: bool = p_drv != null and (not p_drv.visible) and p_gfx != null and (not p_gfx.visible) and p_snd != null and p_snd.visible

	settings_modal.call("close_modal")
	await process_frame
	var modal_closed_ok: bool = (not bool(settings_modal.call("is_open"))) and (not self.paused) and driving_hud.visible
	p_drv = null
	p_gfx = null
	p_snd = null

	_check(
		"Check 10b: SettingsModal 4 tabs (TAB_DRIVING/GRAPHICS/SOUND/OTHER) & DrivingHUD hides on modal open",
		tab_const_ok and modal_opened_ok and t0_ok and t1_ok and t2_ok and modal_closed_ok,
		"consts=%s open=%s tabs=%s/%s/%s close=%s" % [
			str(tab_const_ok), str(modal_opened_ok), str(t0_ok), str(t1_ok), str(t2_ok), str(modal_closed_ok)
		]
	)

	# 10c. AudioManager >= 12 synthesized streams (14 in v0.1.21)
	var stream_count: int = int(audio_mgr.call("get_loaded_stream_count")) if audio_mgr.has_method("get_loaded_stream_count") else -1
	_check("Check 10c: AudioManager loaded >= 12 synthesized streams", stream_count >= 12, "streams=%d" % stream_count)

	# 10d. ProfileState save/load roundtrip + legacy vn_sleeper_40 -> vn_bluesky_45 migration
	var rt_ok: bool = false
	var mig_ok: bool = false
	if ps != null:
		ps.call("reset_to_defaults")
		ps.set("passenger_count", 40)
		ps.set("luggage_mass_kg", 750.0)
		ps.set("fuel_fill_ratio", 0.60)
		ps.set("right_pip_mirror_enabled", true)
		ps.set("abs_enabled", false)
		ps.set("auto_kneel_on_door", false)
		var saved_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var loaded_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		rt_ok = (
			saved_ok and loaded_ok
			and int(ps.get("passenger_count")) == 40
			and is_equal_approx(float(ps.get("luggage_mass_kg")), 750.0)
			and is_equal_approx(float(ps.get("fuel_fill_ratio")), 0.60)
			and bool(ps.get("right_pip_mirror_enabled")) == true
			and bool(ps.get("abs_enabled")) == false
			and bool(ps.get("auto_kneel_on_door")) == false
			and str(ps.get("active_bus_id")) == "vn_bluesky_45"
		)

		var legacy_dict: Dictionary = {
			"save_version": 1,
			"balance_vnd": 33000000,
			"owned_buses": ["vn_sleeper_40"],
			"active_bus_id": "vn_sleeper_40",
			"active_livery_path": "res://assets/textures/liveries/vn_sleeper_40_default.png",
		}
		var f_leg: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if f_leg != null:
			f_leg.store_string(JSON.stringify(legacy_dict, "\t"))
			f_leg.close()
			var leg_loaded: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
			var owned_arr: Array = ps.get("owned_buses") as Array
			mig_ok = (
				leg_loaded
				and str(ps.get("active_bus_id")) == "vn_bluesky_45"
				and str(ps.get("active_livery_path")) == default_livery_path
				and owned_arr.has("vn_bluesky_45")
				and int(ps.get("balance_vnd")) == 33000000
			)

		var abs_tmp: String = ProjectSettings.globalize_path(TMP_PROFILE_PATH)
		if FileAccess.file_exists(TMP_PROFILE_PATH) and not abs_tmp.is_empty():
			DirAccess.remove_absolute(abs_tmp)

	_check(
		"Check 10d: ProfileState save/load roundtrip & legacy vn_sleeper_40 -> vn_bluesky_45 migration",
		rt_ok and mig_ok,
		"roundtrip=%s migration=%s" % [str(rt_ok), str(mig_ok)]
	)

	# =========================================================================
	# Clean Teardown & 0-Orphan Leak Verification
	# =========================================================================
	world_streamer = null
	bus_ctrl = null
	audio_mgr = null
	driving_hud = null
	telemetry_overlay = null
	settings_modal = null
	phys = null
	cam_rig = null
	animator = null
	bus_visual = null

	root.remove_child(main_inst)
	main_inst.queue_free()
	main_inst = null
	main_ps = null

	for _t: int in range(4):
		await process_frame
	await create_timer(0.10).timeout

	_finish_and_quit(ps, saved_profile, orphans_before)


func _finish_and_quit(ps: Node, saved_profile: Dictionary, orphans_before: int) -> void:
	if ps != null and not saved_profile.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", saved_profile)

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 10e: Zero leaked orphan nodes on full Main.tscn teardown",
		orphans_after - orphans_before == 0,
		"before=%d after=%d" % [orphans_before, orphans_after]
	)
	print("=== BSVN WAVE 1 v0.1.12 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
