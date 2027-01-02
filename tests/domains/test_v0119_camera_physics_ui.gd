extends SceneTree

# Domain Regression Suite: v0.1.19 4-Mode Camera, 1P Seat & Dual Mirrors, Thumb Sizing & Physics
# Verifies frozen v0.1.19 contracts across MainMenu.tscn & Main.tscn:
#   1. Version 0.1.19, GameConstants.CameraMode exact 4 modes (0..3), ProfileState 9 seat/mirror fields
#      clamp/save/load roundtrip, legacy v2/v3 default migration & reset helpers
#   2. 4-Mode Camera cycle (COCKPIT_1P..CINEMATIC), HUD index labels 1/4..4/4, 1P custom seat eye/FOV
#      live shift, 1P look drag -> is_look_off_center() -> smooth recenter_look()
#   3. CHASE_3P low-center framing (FOV ~52), 360-deg drag, anti-clip ellipsoidal zoom outside hull
#      (Y >= bus.y + 0.55m), chase orbit recenter, WHEEL_FRONT near Wheel_FL, CINEMATIC shot cycle + timer
#   4. Dual Mirror custom yaw/pitch offsets (MirrorCam_L/R basis), Right Mirror adjust preview pan & gating
#   5. Live HudSeatMirrorPanel open via DrivingHUD & PauseMenu (_btn_seat_mirror), 3 tabs, nudges into
#      ProfileState, reset, close, removed rect_quick_look & active rect_seat_adjust in More (...) drawer
#   6. Enlarged thumb-sized controls & toast, 0.00% Left Mirror & 0/8 1P 3D switch overlap on 1280x720,
#      MainMenu TopBar 72px, PauseMenu 552x536 & SettingsModal 840x624 zero-scroll
#   7. Physics & Bi-LED headlights: ChassisCollider bottom >= 0.43m, +0.05..0.07m equilibrium ride lift
#      with flush tires (|visual_bottom| < 0.015m), speed steering (40/60/100 km/h) & Bi-LED Low/High
#   8. Full teardown with ProfileState restore, temp file cleanup & 0 leaked orphan nodes

const TMP_PROFILE_PATH: String = "user://test_v0119_profile_rt.json"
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
	if f == null: return ""
	var ver: String = ""
	while not f.eof_reached():
		var ln: String = f.get_line().strip_edges()
		if ln.begins_with("config/version="):
			ver = ln.substr("config/version=".length()).strip_edges().trim_prefix("\"").trim_suffix("\"")
			break
	f.close()
	return ver

func _has_scroll(node: Node) -> bool:
	if node == null: return false
	if node is ScrollContainer: return true
	for child: Node in node.get_children():
		if _has_scroll(child): return true
	return false

func _basis_angle_deg(a: Basis, b: Basis) -> float:
	return rad_to_deg(a.orthonormalized().get_rotation_quaternion().angle_to(b.orthonormalized().get_rotation_quaternion()))

func _is_outside_bus_hull(bus_xf: Transform3D, wpos: Vector3) -> bool:
	var loc: Vector3 = bus_xf.affine_inverse() * wpos
	return not (absf(loc.x) < 1.32 and loc.y > -0.05 and loc.y < 3.65 and loc.z > -6.12 and loc.z < 6.22)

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

func _project_mesh_rect_raw(mi: MeshInstance3D, cam: Camera3D) -> Dictionary:
	if mi == null or mi.mesh == null or cam == null:
		return {"all_front": false, "rect": Rect2()}
	var aabb: AABB = mi.mesh.get_aabb()
	var mn: Vector2 = Vector2(INF, INF); var mx: Vector2 = Vector2(-INF, -INF)
	for ci: int in range(8):
		var wp: Vector3 = mi.global_transform * aabb.get_endpoint(ci)
		if cam.is_position_behind(wp):
			return {"all_front": false, "rect": Rect2()}
		var sp: Vector2 = cam.unproject_position(wp)
		mn = Vector2(minf(mn.x, sp.x), minf(mn.y, sp.y))
		mx = Vector2(maxf(mx.x, sp.x), maxf(mx.y, sp.y))
	return {"all_front": true, "rect": Rect2(mn, mx - mn)}

func _rects_overlap_keys(target: Rect2, rects: Dictionary, keys: Array[String], extra_rect: Rect2) -> Array[String]:
	var hits: Array[String] = []
	for k: String in keys:
		var rv: Variant = rects.get(k, Rect2())
		if rv is Rect2:
			var hr: Rect2 = rv as Rect2
			if hr.size.x > 1.0 and hr.size.y > 1.0:
				var inter: Rect2 = target.intersection(hr)
				if inter.size.x > 0.5 and inter.size.y > 0.5:
					hits.append("%s(%.0f)" % [k, inter.get_area()])
	if extra_rect.size.x > 1.0 and extra_rect.size.y > 1.0:
		var inter_p: Rect2 = target.intersection(extra_rect)
		if inter_p.size.x > 0.5 and inter_p.size.y > 0.5:
			hits.append("seat_panel(%.0f)" % inter_p.get_area())
	return hits

func _measure_overlaps(bus_vis: Node3D, cam: Camera3D, rects: Dictionary, vp: Vector2) -> Dictionary:
	var mir_mi: MeshInstance3D = bus_vis.find_child("MirrorSurface_L", true, false) as MeshInstance3D
	var mir_r: Rect2 = _project_mesh_rect(mir_mi, cam, vp)
	var mir_area: float = maxf(mir_r.get_area(), 1.0)
	var ov_area: float = 0.0; var mh: Array[String] = []; var sh: Array[String] = []
	for k: String in ACTIVE_HUD_KEYS:
		var rv: Variant = rects.get(k, Rect2())
		if not (rv is Rect2): continue
		var hr: Rect2 = rv as Rect2
		if hr.size.x <= 1.0 or hr.size.y <= 1.0: continue
		if mir_r.size.x > 1.0 and mir_r.size.y > 1.0:
			var inter: Rect2 = mir_r.intersection(hr)
			if inter.size.x > 0.5 and inter.size.y > 0.5:
				ov_area += inter.get_area(); mh.append("%s(%.0f)" % [k, inter.get_area()])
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
					sh.append("%s->%s" % [b_name, k])
	return {"valid": mir_r.size.x > 10.0 and mir_r.size.y > 10.0, "pct": (ov_area / mir_area) * 100.0, "mh": mh, "sh": sh}

func _sample_steer_inner_deg(bus_data: Dictionary, speed_kmh: float) -> float:
	var st_scr: Script = load("res://gameplay/vehicle/SteeringAndEsc.gd") as Script
	var st: RefCounted = st_scr.new() as RefCounted
	st.call("configure", bus_data)
	for _i: int in range(120):
		st.call("step_steering", 1.0, speed_kmh, 6.20, 2.12, 0.016)
	return float(st.get("inner_wheel_deg"))

func _initialize() -> void:
	call_deferred("_run_all")

func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.19 CAMERA, SEAT/MIRRORS, MOBILE SIZING & PHYSICS ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version 0.1.19, 4-Mode CameraMode Enum & ProfileState 9 Seat/Mirror Fields
	var cfg_ver: String = _parse_project_version()
	var cm_keys: Array = GameConstants.CameraMode.keys()
	var cm_ok: bool = (
		cm_keys.size() == 4
		and GameConstants.CameraMode.COCKPIT_1P == 0 and GameConstants.CameraMode.CHASE_3P == 1
		and GameConstants.CameraMode.WHEEL_FRONT == 2 and GameConstants.CameraMode.CINEMATIC == 3
	)
	_check("Check 1a: Version >= 0.1.19 & GameConstants.CameraMode exact 4 modes (0..3)", (cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25" or cfg_ver == "0.1.24" or cfg_ver == "0.1.23" or cfg_ver == "0.1.22" or cfg_ver == "0.1.21" or cfg_ver == "0.1.20" or cfg_ver == "0.1.19") and cm_ok, "ver=%s modes=%s" % [cfg_ver, str(cm_keys)])

	var ps9_ok: bool = false; var ps9_diag: String = "no ProfileState"
	if ps != null:
		ps.call("reset_to_defaults")
		var def_ok: bool = (
			is_equal_approx(float(ps.get("seat_offset_x_m")), 0.0) and is_equal_approx(float(ps.get("seat_offset_y_m")), 0.0)
			and is_equal_approx(float(ps.get("seat_offset_z_m")), 0.0) and is_equal_approx(float(ps.get("seat_pitch_offset_deg")), 0.0)
			and is_equal_approx(float(ps.get("seat_fov_deg")), 52.0) and is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 0.0)
			and is_equal_approx(float(ps.get("mirror_l_pitch_offset_deg")), 0.0) and is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), 0.0)
			and is_equal_approx(float(ps.get("mirror_r_pitch_offset_deg")), 0.0)
		)
		ps.call("apply_from_dictionary", {
			"seat_offset_x_m": 0.99, "seat_offset_y_m": -0.99, "seat_offset_z_m": 0.99,
			"seat_pitch_offset_deg": -40.0, "seat_fov_deg": 95.0,
			"mirror_l_yaw_offset_deg": 30.0, "mirror_l_pitch_offset_deg": -30.0,
			"mirror_r_yaw_offset_deg": -30.0, "mirror_r_pitch_offset_deg": 30.0,
		})
		var clamp_ok: bool = (
			is_equal_approx(float(ps.get("seat_offset_x_m")), 0.10) and is_equal_approx(float(ps.get("seat_offset_y_m")), -0.12)
			and is_equal_approx(float(ps.get("seat_offset_z_m")), 0.18) and is_equal_approx(float(ps.get("seat_pitch_offset_deg")), -10.0)
			and is_equal_approx(float(ps.get("seat_fov_deg")), 66.0) and is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 12.0)
			and is_equal_approx(float(ps.get("mirror_l_pitch_offset_deg")), -10.0) and is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), -12.0)
			and is_equal_approx(float(ps.get("mirror_r_pitch_offset_deg")), 10.0)
		)
		ps.call("apply_from_dictionary", {
			"seat_offset_x_m": 0.06, "seat_offset_y_m": 0.08, "seat_offset_z_m": -0.10,
			"seat_pitch_offset_deg": 4.5, "seat_fov_deg": 58.0,
			"mirror_l_yaw_offset_deg": 6.0, "mirror_l_pitch_offset_deg": -4.5,
			"mirror_r_yaw_offset_deg": -7.5, "mirror_r_pitch_offset_deg": 3.0,
		})
		var sv_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var rt_ok: bool = (
			sv_ok and ld_ok
			and is_equal_approx(float(ps.get("seat_offset_x_m")), 0.06) and is_equal_approx(float(ps.get("seat_offset_y_m")), 0.08)
			and is_equal_approx(float(ps.get("seat_offset_z_m")), -0.10) and is_equal_approx(float(ps.get("seat_pitch_offset_deg")), 4.5)
			and is_equal_approx(float(ps.get("seat_fov_deg")), 58.0) and is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 6.0)
			and is_equal_approx(float(ps.get("mirror_l_pitch_offset_deg")), -4.5) and is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), -7.5)
			and is_equal_approx(float(ps.get("mirror_r_pitch_offset_deg")), 3.0)
		)
		ps.call("reset_seat_view_defaults")
		var rst_seat_ok: bool = is_equal_approx(float(ps.get("seat_offset_x_m")), 0.0) and is_equal_approx(float(ps.get("seat_fov_deg")), 52.0) and is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 6.0)
		ps.call("reset_mirror_angles_defaults", "left")
		var rst_ml_ok: bool = is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 0.0) and is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), -7.5)
		ps.call("reset_mirror_angles_defaults", "right")
		var rst_mr_ok: bool = is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), 0.0) and is_equal_approx(float(ps.get("mirror_r_pitch_offset_deg")), 0.0)

		var leg_ok: bool = false
		var lf: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if lf != null:
			lf.store_string(JSON.stringify({"save_version": 2, "balance_vnd": 31000000, "hud_scale": 1.10}, "\t")); lf.close()
			ps.set("seat_fov_deg", 64.0); ps.set("mirror_r_yaw_offset_deg", 9.0)
			leg_ok = bool(ps.call("load_profile_from", TMP_PROFILE_PATH)) and int(ps.get("balance_vnd")) == 31000000 and is_equal_approx(float(ps.get("seat_fov_deg")), 52.0) and is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), 0.0)
		if FileAccess.file_exists(TMP_PROFILE_PATH): DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		ps9_ok = def_ok and clamp_ok and rt_ok and rst_seat_ok and rst_ml_ok and rst_mr_ok and leg_ok
		ps9_diag = "def=%s clamp=%s rt=%s rst=%s/%s/%s leg=%s" % [str(def_ok), str(clamp_ok), str(rt_ok), str(rst_seat_ok), str(rst_ml_ok), str(rst_mr_ok), str(leg_ok)]
	_check("Check 1b: ProfileState 9 seat/mirror fields clamp, roundtrip, legacy migration & reset helpers", ps9_ok, ps9_diag)

	# Pre-check MainMenu TopBar 72px before loading Main.tscn
	var menu_top_ok: bool = false; var menu_top_h: float = 0.0; var menu_orph: int = -1
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	if menu_ps != null:
		var m_inst: Control = menu_ps.instantiate() as Control
		root.add_child(m_inst); await process_frame; await process_frame
		var topbar: Control = m_inst.find_child("TopBar", true, false) as Control
		menu_top_h = topbar.size.y if topbar != null else 0.0
		menu_top_ok = (topbar != null and absf(topbar.position.x) <= 1.0 and topbar.size.x >= 1279.0 and absf(menu_top_h - 72.0) <= 1.0)
		topbar = null; root.remove_child(m_inst); m_inst.queue_free(); m_inst = null
		for _i: int in range(5): await process_frame
		menu_orph = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	menu_ps = null

	# Load Main.tscn
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish(ps, saved_profile, had_save_before, save_path, orphans_before)
		return
	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst); current_scene = main_inst
	for _mf: int in range(5): await process_frame
	await physics_frame; await physics_frame

	var ws: Node = main_inst.call("get_world_streamer")
	var bus_ctrl: Node = main_inst.call("get_bus_controller")
	var phys: RigidBody3D = bus_ctrl.call("get_physics") as RigidBody3D
	var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D
	var bus_vis: Node3D = bus_ctrl.call("get_bus_visual") as Node3D
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var tel: Control = main_inst.call("get_telemetry_overlay") as Control
	var smodal: Control = main_inst.call("get_settings_modal") as Control
	var pmenu: Control = main_inst.call("get_pause_menu") as Control
	var vp: Vector2 = root.get_visible_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0: vp = Vector2(1280.0, 720.0)

	# CHECK 2: 4-Mode Camera Cycle, HUD Labels 1/4..4/4, 1P Seat Offsets & Look Drag/Recenter
	cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
	await process_frame
	var top_mod: Variant = hud.get("_top")
	var cycle_ids: Array[String] = []; var cycle_lbls: Array[String] = []
	for _ci: int in range(5):
		var mid: String = str(cam_rig.call("get_camera_mode_id"))
		cycle_ids.append(mid)
		if _ci < 4 and top_mod != null:
			cycle_lbls.append(str(top_mod.call("get_camera_index_label", mid)))
		if _ci < 4:
			cam_rig.call("cycle_camera_mode"); await process_frame
	var c2a_ok: bool = (
		cycle_ids == ["COCKPIT_1P", "CHASE_3P", "WHEEL_FRONT", "CINEMATIC", "COCKPIT_1P"]
		and cycle_lbls == ["1/4", "2/4", "3/4", "4/4"]
	)
	_check("Check 2a: 4-mode camera cycle (COCKPIT_1P..CINEMATIC->COCKPIT_1P) & HUD index labels 1/4..4/4", c2a_ok, "ids=%s lbls=%s" % [str(cycle_ids), str(cycle_lbls)])

	var cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D
	var base_eye: Vector3 = cam_rig.call("get_cockpit_eye_local") as Vector3
	ps.set("seat_offset_x_m", 0.08); ps.set("seat_offset_y_m", 0.10); ps.set("seat_offset_z_m", -0.14)
	ps.set("seat_pitch_offset_deg", 6.0); ps.set("seat_fov_deg", 60.0)
	cam_rig.call("apply_profile_camera_settings")
	var eff_eye: Vector3 = cam_rig.call("get_effective_cockpit_eye_local") as Vector3
	var cam_loc_after: Vector3 = phys.global_transform.affine_inverse() * cam.global_position
	var seat_shift_ok: bool = (
		eff_eye.distance_to(base_eye + Vector3(0.08, 0.10, -0.14)) < 0.005
		and cam_loc_after.distance_to(eff_eye) < 0.03
		and is_equal_approx(cam.fov, 60.0)
	)
	ps.call("reset_seat_view_defaults"); cam_rig.call("apply_profile_camera_settings")
	cam_rig.call("apply_look_drag", Vector2(-160.0, 40.0))
	var off_after_drag: bool = bool(cam_rig.call("is_look_off_center"))
	cam_rig.call("recenter_look")
	var smooth_still_off: bool = bool(cam_rig.call("is_look_off_center"))
	for _rs: int in range(24): cam_rig.call("_process", 0.05)
	var centered_ok: bool = not bool(cam_rig.call("is_look_off_center"))
	_check("Check 2b: 1P custom seat eye/FOV shift & look drag -> off-center -> smooth recenter", seat_shift_ok and off_after_drag and smooth_still_off and centered_ok, "shift=%s drag=%s smooth=%s center=%s fov=%.1f" % [str(seat_shift_ok), str(off_after_drag), str(smooth_still_off), str(centered_ok), cam.fov])

	# CHECK 3: CHASE_3P Framing, 360 Drag, Ellipsoidal Anti-Clip Zoom, WHEEL_FRONT & CINEMATIC
	cam_rig.call("set_camera_mode", GameConstants.CameraMode.CHASE_3P); await process_frame
	var chase_fov_ok: bool = absf(cam.fov - 52.0) <= 0.5
	cam_rig.call("apply_look_drag", Vector2(260.0, 80.0)); cam_rig.call("_process", 0.016)
	var chase_off_ok: bool = bool(cam_rig.call("is_chase_orbit_off_center"))
	var hull_clear_all: bool = true; var min_ground_delta: float = 999.0
	for drag_step: int in range(4):
		cam_rig.call("apply_look_drag", Vector2(285.0, 0.0))
		cam_rig.call("apply_orbit_zoom", -25.0)
		cam_rig.call("_process", 0.016)
		if not _is_outside_bus_hull(phys.global_transform, cam.global_position): hull_clear_all = false
		min_ground_delta = minf(min_ground_delta, cam.global_position.y - phys.global_position.y)
	cam_rig.call("recenter_chase_orbit")
	for _rc: int in range(30): cam_rig.call("_process", 0.05)
	var chase_rec_ok: bool = not bool(cam_rig.call("is_chase_orbit_off_center"))
	_check("Check 3a: CHASE_3P FOV~52, 360 drag, ellipsoidal anti-clip zoom (Y>=bus+0.55m) & recenter", chase_fov_ok and chase_off_ok and hull_clear_all and min_ground_delta >= 0.54 and chase_rec_ok, "fov=%.1f off=%s hull=%s minY=+%.2fm rec=%s" % [cam.fov, str(chase_off_ok), str(hull_clear_all), min_ground_delta, str(chase_rec_ok)])

	cam_rig.call("set_camera_mode", GameConstants.CameraMode.WHEEL_FRONT); await process_frame
	var wf_loc: Vector3 = phys.global_transform.affine_inverse() * cam.global_position
	var wf_ok: bool = wf_loc.distance_to(Vector3(-1.58, 0.76, -1.75)) < 0.55 and absf(cam.fov - 56.0) <= 1.0
	cam_rig.call("set_camera_mode", GameConstants.CameraMode.CINEMATIC); await process_frame
	var cin_seq: Array[int] = [int(cam_rig.call("get_cinematic_shot_index"))]
	var cin_safe: bool = _is_outside_bus_hull(phys.global_transform, cam.global_position)
	for _cs: int in range(5):
		cam_rig.call("next_cinematic_shot")
		cin_seq.append(int(cam_rig.call("get_cinematic_shot_index")))
		if not _is_outside_bus_hull(phys.global_transform, cam.global_position): cin_safe = false
	for _ct: int in range(130): cam_rig.call("_process", 0.05)
	var cin_timer_idx: int = int(cam_rig.call("get_cinematic_shot_index"))
	_check("Check 3b: WHEEL_FRONT near Wheel_FL & CINEMATIC manual + timer shot cycling", wf_ok and cin_seq == [0, 1, 2, 3, 4, 0] and cin_timer_idx == 1 and cin_safe, "wf_loc=%s seq=%s timer_idx=%d safe=%s" % [str(wf_loc), str(cin_seq), cin_timer_idx, str(cin_safe)])

	# CHECK 4: Dual Mirror Custom Offsets & Right Mirror Adjust Preview
	cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
	ps.set("mirrors_enabled", true); ps.set("right_pip_mirror_enabled", false)
	ps.call("reset_mirror_angles_defaults", "all")
	cam_rig.call("apply_profile_camera_settings"); await process_frame
	var mcam_l: Camera3D = cam_rig.find_child("MirrorCam_L", true, false) as Camera3D
	var mcam_r: Camera3D = cam_rig.find_child("MirrorCam_R", true, false) as Camera3D
	var base_ml: Basis = mcam_l.global_basis if mcam_l != null else Basis.IDENTITY
	var r_paused_init: bool = not bool(cam_rig.call("is_right_mirror_rendering"))
	cam_rig.call("set_mirror_adjust_preview", "right")
	var base_mr: Basis = mcam_r.global_basis if mcam_r != null else Basis.IDENTITY
	var r_awake_prev: bool = bool(cam_rig.call("is_right_mirror_rendering"))
	ps.set("mirror_l_yaw_offset_deg", 9.0); ps.set("mirror_l_pitch_offset_deg", -6.0)
	ps.set("mirror_r_yaw_offset_deg", -9.0); ps.set("mirror_r_pitch_offset_deg", 6.0)
	cam_rig.call("apply_profile_camera_settings")
	for _mp: int in range(22): cam_rig.call("_process", 0.05)
	var pan_yaw: float = float(cam_rig.get("_look_yaw_deg"))
	var ang_l: float = _basis_angle_deg(base_ml, mcam_l.global_basis) if mcam_l != null else 0.0
	var ang_r: float = _basis_angle_deg(base_mr, mcam_r.global_basis) if mcam_r != null else 0.0
	cam_rig.call("set_mirror_adjust_preview", "")
	for _mp2: int in range(24): cam_rig.call("_process", 0.05)
	var yaw_returned: float = float(cam_rig.get("_look_yaw_deg"))
	var r_paused_after: bool = not bool(cam_rig.call("is_right_mirror_rendering"))
	ps.call("reset_mirror_angles_defaults", "all"); cam_rig.call("apply_profile_camera_settings")
	mcam_l = null; mcam_r = null
	_check("Check 4: Dual mirror custom yaw/pitch offsets & right preview pan + smart render gating", r_paused_init and r_awake_prev and pan_yaw <= -30.0 and ang_l >= 6.0 and ang_r >= 6.0 and r_paused_after and absf(yaw_returned) < 1.0, "init_off=%s awake=%s pan=%.1f dL=%.1f dR=%.1f end_off=%s ret=%.1f" % [str(r_paused_init), str(r_awake_prev), pan_yaw, ang_l, ang_r, str(r_paused_after), yaw_returned])

	# CHECK 5: Live HudSeatMirrorPanel (DrivingHUD + PauseMenu), 3 Tabs, Nudges, Reset & More Drawer
	hud.call("open_seat_mirror_panel"); await process_frame
	var spanel: Control = hud.get("_seat_panel") as Control
	var p_open1: bool = bool(hud.call("is_seat_mirror_panel_open")) and spanel != null and spanel.visible
	var tabs_ok: bool = false; var nudge_ok: bool = false; var rst_ok: bool = false
	if spanel != null:
		spanel.call("select_tab", 0); await process_frame
		var t0_ok: bool = (spanel.get("_seat_page") as Control).visible and not (spanel.get("_mirror_page") as Control).visible
		spanel.call("_on_seat_nudge", "fb", 1.0); spanel.call("_on_seat_nudge", "ud", 1.0)
		spanel.call("_on_seat_nudge", "lr", 1.0); spanel.call("_on_seat_nudge", "pitch", 1.0); spanel.call("_on_seat_nudge", "fov", 1.0)
		var sn_ok: bool = is_equal_approx(float(ps.get("seat_offset_z_m")), -0.02) and is_equal_approx(float(ps.get("seat_offset_y_m")), 0.02) and is_equal_approx(float(ps.get("seat_offset_x_m")), 0.02) and is_equal_approx(float(ps.get("seat_pitch_offset_deg")), 1.5) and is_equal_approx(float(ps.get("seat_fov_deg")), 54.0)
		spanel.call("_on_reset_pressed")
		var sr_ok: bool = is_equal_approx(float(ps.get("seat_offset_z_m")), 0.0) and is_equal_approx(float(ps.get("seat_fov_deg")), 52.0)

		spanel.call("select_tab", 1); await process_frame
		var t1_ok: bool = (spanel.get("_mirror_page") as Control).visible and not (spanel.get("_seat_page") as Control).visible
		spanel.call("_on_mirror_nudge", 1.5, -1.5)
		var mln_ok: bool = is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 1.5) and is_equal_approx(float(ps.get("mirror_l_pitch_offset_deg")), -1.5)
		spanel.call("_on_reset_pressed")
		var mlr_ok: bool = is_equal_approx(float(ps.get("mirror_l_yaw_offset_deg")), 0.0)

		spanel.call("select_tab", 2); await process_frame
		var t2_ok: bool = (spanel.get("_mirror_page") as Control).visible and bool(cam_rig.call("is_right_mirror_rendering"))
		spanel.call("_on_mirror_nudge", -1.5, 1.5)
		var mrn_ok: bool = is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), -1.5) and is_equal_approx(float(ps.get("mirror_r_pitch_offset_deg")), 1.5)
		spanel.call("_on_reset_pressed")
		var mrr_ok: bool = is_equal_approx(float(ps.get("mirror_r_yaw_offset_deg")), 0.0)
		tabs_ok = t0_ok and t1_ok and t2_ok; nudge_ok = sn_ok and mln_ok and mrn_ok; rst_ok = sr_ok and mlr_ok and mrr_ok
	hud.call("close_seat_mirror_panel"); await process_frame
	var p_closed1: bool = (not bool(hud.call("is_seat_mirror_panel_open"))) and (not bool(cam_rig.call("is_right_mirror_rendering")))

	pmenu.call("open_pause"); await process_frame
	var btn_sm: Button = pmenu.get("_btn_seat_mirror") as Button
	if btn_sm != null: btn_sm.pressed.emit()
	await process_frame
	var p_via_pause: bool = (not bool(pmenu.call("is_open"))) and (not paused) and bool(hud.call("is_seat_mirror_panel_open"))
	hud.call("close_seat_mirror_panel"); await process_frame
	hud.call("toggle_more_drawer"); await process_frame
	var r_more: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
	var ql_gone: bool = (r_more.get("quick_look", Rect2()) as Rect2).size.x <= 1.0
	var sa_present: bool = (r_more.get("seat_adjust", Rect2()) as Rect2).size.x >= 48.0
	hud.call("toggle_more_drawer"); await process_frame
	spanel = null; btn_sm = null
	_check("Check 5: Live HudSeatMirrorPanel (DrivingHUD + PauseMenu), 3 tabs, nudges, reset, close & More drawer swap", p_open1 and tabs_ok and nudge_ok and rst_ok and p_closed1 and p_via_pause and ql_gone and sa_present, "open=%s tabs=%s nudge=%s rst=%s close=%s pause_open=%s ql_rm=%s sa=%s" % [str(p_open1), str(tabs_ok), str(nudge_ok), str(rst_ok), str(p_closed1), str(p_via_pause), str(ql_gone), str(sa_present)])

	# CHECK 6: Thumb-Sized Controls, Toast Clearance, 0.00% Overlap & Modal/MainMenu Sizing
	ps.set("hud_scale", 1.00); ps.set("steer_position", "left")
	if eb != null: eb.emit_signal("settings_changed")
	await process_frame; await process_frame
	var hr: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
	var tel_r: Rect2 = tel.call("get_panel_rect") as Rect2
	var r_bn: Rect2 = hr.get("banner", Rect2()) as Rect2
	var hud_sz_ok: bool = (
		(hr.get("pause", Rect2()) as Rect2).size.x >= 52.0 and (hr.get("eye_toggle", Rect2()) as Rect2).size.x >= 52.0
		and (hr.get("camera", Rect2()) as Rect2).size.x >= 52.0 and (hr.get("lights", Rect2()) as Rect2).size.x >= 52.0
		and (hr.get("minimap_zoom_in", Rect2()) as Rect2).size.x >= 36.0 and (hr.get("minimap_zoom_out", Rect2()) as Rect2).size.x >= 36.0
		and r_bn.size.y >= 48.0 and r_bn.end.y <= tel_r.position.y
	)
	pmenu.call("open_pause"); await process_frame
	var pcard: Control = pmenu.find_child("PauseCard", true, false) as Control
	var pr: Rect2 = pcard.get_global_rect() if pcard != null else Rect2()
	var pm_sz_ok: bool = pr.size.x >= 548.0 and pr.size.x <= 560.0 and pr.size.y >= 532.0 and pr.size.y <= 544.0
	pmenu.call("close_pause"); await process_frame
	smodal.call("open_modal"); await process_frame; await process_frame
	var scard: Control = smodal.find_child("SettingsCard", true, false) as Control
	var sr: Rect2 = scard.get_global_rect() if scard != null else Rect2()
	var sm_sz_ok: bool = sr.size.x >= 836.0 and sr.size.x <= 850.0 and sr.size.y >= 620.0 and sr.size.y <= 634.0
	var sm_scroll_fit: bool = true
	var tab_names_19: Array[String] = ["DrivingTab", "GraphicsEnvTab", "SoundTab", "OtherMapsTab"]
	for ti: int in range(4):
		smodal.call("select_tab", ti); await process_frame
		var pg19: Control = smodal.find_child(tab_names_19[ti], true, false) as Control
		if pg19 == null or not (pg19 is ScrollContainer) or (pg19 as ScrollContainer).horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED or pg19.get_global_rect().end.y > sr.end.y + 2.0:
			sm_scroll_fit = false
	smodal.call("close_modal"); await process_frame
	pcard = null; scard = null
	_check("Check 6a: Thumb-sized HUD & toast above Telemetry, MainMenu TopBar 72px, PauseMenu 552x536 & SettingsModal 840x624 scrollable fit", menu_top_ok and menu_orph == 0 and hud_sz_ok and pm_sz_ok and sm_sz_ok and sm_scroll_fit, "menuH=%.0f(o=%d) hud=%s bn=%.0f(end=%.0f<=%.0f) pm=%.0fx%.0f sm=%.0fx%.0f scrfit=%s" % [menu_top_h, menu_orph, str(hud_sz_ok), r_bn.size.y, r_bn.end.y, tel_r.position.y, pr.size.x, pr.size.y, sr.size.x, sr.size.y, str(sm_scroll_fit)])

	cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
	cam_rig.call("sync_immediate"); await physics_frame; await process_frame
	var ov_ok: bool = true; var ov_parts: Array[String] = []
	for side: String in ["left", "right"]:
		ps.set("steer_position", side)
		if eb != null: eb.emit_signal("settings_changed")
		await process_frame; await process_frame
		var rep: Dictionary = _measure_overlaps(bus_vis, cam, hud.call("get_hud_layout_rects") as Dictionary, vp)
		if not (bool(rep["valid"]) and float(rep["pct"]) <= 0.001 and (rep["sh"] as Array).is_empty()): ov_ok = false
		ov_parts.append("%s(%.2f%%,sh=%s)" % [side, float(rep["pct"]), str(rep["sh"])])
	ps.set("steer_position", "left")
	if eb != null: eb.emit_signal("settings_changed")
	await process_frame
	_check("Check 6b: 0.00% Left Mirror & 0/8 1P 3D switch overlap on 1280x720 (Left & Right steer)", ov_ok, " ".join(ov_parts))

	# CHECK 7: Physics Clearance, +6cm Lift + Flush Tires, Speed Steering & Bi-LED Headlights
	var col_n: CollisionShape3D = phys.get_node_or_null("ChassisCollider") as CollisionShape3D
	var col_bot: float = (col_n.position.y - (col_n.shape as BoxShape3D).size.y * 0.5) if (col_n != null and col_n.shape is BoxShape3D) else -1.0
	col_n = null
	var hw_xf: Transform3D = ws.call("get_zone_spawn_transform", "highway") as Transform3D
	hud.set_process(false)
	bus_ctrl.call("set_gearbox_mode", GameConstants.GearboxMode.AUTO)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.NEUTRAL)
	bus_ctrl.call("set_parking_brake", false)
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("teleport_to_transform", hw_xf)
	ws.call("update_focus_position", phys.global_position)
	for _eq: int in range(90): await physics_frame
	await process_frame
	var wstates: Array = phys.call("get_wheel_states") as Array
	var sum_cy: float = 0.0; var grd_c: int = 0; var max_vis_err: float = 0.0
	var w_names: Array[String] = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
	for wi: int in range(mini(4, wstates.size())):
		var wd: Dictionary = wstates[wi] as Dictionary
		if bool(wd.get("grounded", false)):
			var cy: float = (wd["contact_point"] as Vector3).y
			sum_cy += cy; grd_c += 1
			var wn: Node3D = bus_vis.find_child(w_names[wi], true, false) as Node3D
			if wn != null:
				max_vis_err = maxf(max_vis_err, absf((wn.global_position.y - 0.51) - cy))
	var lift_m: float = (phys.global_position.y - (sum_cy / float(maxi(grd_c, 1)))) if grd_c == 4 else -1.0
	hud.set_process(true)
	_check("Check 7a: ChassisCollider bottom >= 0.43m & equilibrium lift +0.05..0.07m with flush tires (|err| < 0.015m)", col_bot >= 0.43 and grd_c == 4 and lift_m >= 0.05 and lift_m <= 0.075 and max_vis_err < 0.015, "col_bot=%.3fm grd=%d lift=%.4fm vis_err=%.4fm" % [col_bot, grd_c, lift_m, max_vis_err])

	var bdata: Dictionary = bus_ctrl.call("get_bus_data") as Dictionary
	var s40: float = _sample_steer_inner_deg(bdata, 40.0)
	var s60: float = _sample_steer_inner_deg(bdata, 60.0)
	var s100: float = _sample_steer_inner_deg(bdata, 100.0)
	var steer_ok: bool = s40 >= 24.0 and s60 >= 16.0 and s100 <= 12.0
	var hl_c: SpotLight3D = phys.get_node_or_null("HeadlightSpot_Center") as SpotLight3D
	var hl_beams: MeshInstance3D = phys.get_node_or_null("HeadlightBeamsMesh") as MeshInstance3D
	bus_ctrl.call("set_headlights", true); bus_ctrl.call("set_high_beam", false)
	var low_ok: bool = (hl_c != null and hl_c.visible and not hl_c.shadow_enabled and hl_c.light_energy >= 11.5 and hl_c.spot_range >= 65.0 and hl_c.spot_range <= 80.0 and hl_c.rotation_degrees.x <= -4.0 and hl_c.layers == GameConstants.VISUAL_LAYER_WORLD_DETAIL and hl_c.light_projector == null and phys.get_node_or_null("HeadlightSpot_L") == null and phys.get_node_or_null("HeadlightSpot_R") == null)
	bus_ctrl.call("set_high_beam", true)
	var high_ok: bool = (hl_c != null and hl_c.visible and not hl_c.shadow_enabled and hl_c.light_energy >= 19.5 and hl_c.spot_range >= 115.0 and hl_c.spot_range <= 135.0 and hl_c.rotation_degrees.x >= -2.5 and hl_c.light_projector == null and hl_beams != null)
	bus_ctrl.call("set_headlights", false)
	var hl_diag: String = "low=%s high=%s(e=%.1f r=%.0f p=%.1f sh=%s layers=%d beams=%s)" % [str(low_ok), str(high_ok), hl_c.light_energy if hl_c != null else -1.0, hl_c.spot_range if hl_c != null else -1.0, hl_c.rotation_degrees.x if hl_c != null else 0.0, str(hl_c.shadow_enabled) if hl_c != null else "null", hl_c.layers if hl_c != null else -1, str(hl_beams != null)]
	hl_c = null; hl_beams = null
	_check("Check 7b: Speed steering (40>=24, 60>=16, 100<=12 deg) & Single Central Bi-LED Low/High beams (shadow OFF, mirror-excluded)", steer_ok and low_ok and high_ok, "steer=%.1f/%.1f/%.1f deg | %s" % [s40, s60, s100, hl_diag])

	# CHECK 16 (BUG-V0119-P1-01 Permanent Guard): Right & Left Mirror Adjuster Framing & 0.00% Overlap (1280x720 & 1560x720, default & shifted seat)
	var c16_ok: bool = true; var c16_errs: Array[String] = []
	var mir_r_mi: MeshInstance3D = bus_vis.find_child("MirrorSurface_R", true, false) as MeshInstance3D
	var mir_l_mi: MeshInstance3D = bus_vis.find_child("MirrorSurface_L", true, false) as MeshInstance3D
	var r_check_keys: Array[String] = ["cluster_pill", "minimap", "camera", "parking", "wiper", "cruise_btn", "retarder", "door_front", "more_drawer"]
	var l_check_keys: Array[String] = ["pause", "eye_toggle", "clock", "cluster_pill", "lights", "hazard", "horn", "horn_toggle", "steer_box", "turn_l", "turn_r"]
	cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
	ps.set("hud_scale", 1.00); ps.set("steer_position", "left")
	if eb != null: eb.emit_signal("settings_changed")
	for vp_sz: Vector2i in [Vector2i(1280, 720), Vector2i(1560, 720)]:
		root.size = vp_sz; await process_frame; await process_frame
		var vp_c: Vector2 = root.get_visible_rect().size
		for seat_tag: String in ["def", "shift"]:
			ps.call("reset_seat_view_defaults")
			if seat_tag == "shift":
				ps.set("seat_offset_z_m", -0.10); ps.set("seat_offset_y_m", 0.08); ps.set("seat_fov_deg", 58.0)
			cam_rig.call("apply_profile_camera_settings")
			hud.call("open_seat_mirror_panel"); await process_frame
			var sp_c: Control = hud.get("_seat_panel") as Control
			var hrects_c: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
			var pnl_r: Rect2 = sp_c.call("get_panel_rect") as Rect2 if sp_c != null else Rect2()
			if sp_c != null:
				sp_c.call("select_tab", 2); cam_rig.call("sync_immediate"); await process_frame
				var pr_r: Dictionary = _project_mesh_rect_raw(mir_r_mi, cam)
				var mr_r: Rect2 = pr_r["rect"] as Rect2
				var r_in: bool = bool(pr_r["all_front"]) and mr_r.size.x > 10.0 and mr_r.position.x >= 20.0 and mr_r.end.x <= vp_c.x - 20.0 and mr_r.position.y >= 90.0 and mr_r.end.y <= vp_c.y - 260.0
				var r_ov: Array[String] = _rects_overlap_keys(mr_r, hrects_c, r_check_keys, pnl_r)
				if not r_in or not r_ov.is_empty():
					c16_ok = false; c16_errs.append("R@%dx%d/%s(in=%s,r=%s,ov=%s)" % [vp_sz.x, vp_sz.y, seat_tag, str(r_in), str(mr_r), str(r_ov)])
				sp_c.call("select_tab", 1); cam_rig.call("sync_immediate"); await process_frame
				var pr_l: Dictionary = _project_mesh_rect_raw(mir_l_mi, cam)
				var mr_l: Rect2 = pr_l["rect"] as Rect2
				var l_in: bool = bool(pr_l["all_front"]) and mr_l.size.x > 10.0 and mr_l.position.x >= 0.0 and mr_l.end.x <= vp_c.x and mr_l.position.y >= 0.0 and mr_l.end.y <= vp_c.y
				var l_ov: Array[String] = _rects_overlap_keys(mr_l, hrects_c, l_check_keys, pnl_r)
				if not l_in or not l_ov.is_empty():
					c16_ok = false; c16_errs.append("L@%dx%d/%s(in=%s,r=%s,ov=%s)" % [vp_sz.x, vp_sz.y, seat_tag, str(l_in), str(mr_l), str(l_ov)])
			else:
				c16_ok = false; c16_errs.append("no_spanel")
			hud.call("close_seat_mirror_panel"); await process_frame
			sp_c = null
	ps.call("reset_seat_view_defaults"); cam_rig.call("apply_profile_camera_settings")
	root.size = Vector2i(1280, 720); await process_frame
	mir_r_mi = null; mir_l_mi = null
	_check("Check 16 (BUG-V0119-P1-01): Tab 2 Right & Tab 1 Left mirror 100% inside viewport & 0.00% HUD/panel overlap (1280x720 & 1560x720, def & shifted seat)", c16_ok, "; ".join(c16_errs))

	# Teardown primary Main.tscn cleanly before cold-start Check 15
	top_mod = null; cam = null; ws = null; bus_ctrl = null; phys = null; cam_rig = null
	bus_vis = null; hud = null; tel = null; smodal = null; pmenu = null
	if current_scene == main_inst: current_scene = null
	root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	for _t: int in range(5): await process_frame
	await create_timer(0.10).timeout

	# CHECK 15 (SCEN-v0.1.19-P0-01 Permanent Guard): Cold-Start PauseMenu Mobile Touch + Emulated Mouse Tap (1280x720 & 1560x720)
	var c15_ok: bool = true; var c15_errs: Array[String] = []
	for vp_c15: Vector2i in [Vector2i(1280, 720), Vector2i(1560, 720)]:
		root.size = vp_c15; await process_frame; await process_frame
		var m_cold: Node = main_ps.instantiate()
		root.add_child(m_cold); current_scene = m_cold
		for _cf: int in range(5): await process_frame
		await physics_frame; await physics_frame
		var pm_c: Control = m_cold.call("get_pause_menu") as Control
		var hud_c: Control = m_cold.call("get_driving_hud") as Control
		var ret_flag: Array[bool] = [false]
		var ret_cb: Callable = func() -> void: ret_flag[0] = true
		if pm_c != null: pm_c.connect("return_to_garage_requested", ret_cb)
		var lay_c: Variant = hud_c.get("_layout") if hud_c != null else null
		var tap_pos: Vector2 = (lay_c.get("rect_pause") as Rect2).get_center() if lay_c != null else Vector2(36.0, 36.0)
		lay_c = null
		var st_dn := InputEventScreenTouch.new(); st_dn.index = 0; st_dn.pressed = true; st_dn.position = tap_pos
		var mb_dn := InputEventMouseButton.new(); mb_dn.device = InputEvent.DEVICE_ID_EMULATION; mb_dn.button_index = MOUSE_BUTTON_LEFT; mb_dn.pressed = true; mb_dn.position = tap_pos; mb_dn.global_position = tap_pos
		root.push_input(st_dn); root.push_input(mb_dn)
		await process_frame; await process_frame
		var st_up := InputEventScreenTouch.new(); st_up.index = 0; st_up.pressed = false; st_up.position = tap_pos
		var mb_up := InputEventMouseButton.new(); mb_up.device = InputEvent.DEVICE_ID_EMULATION; mb_up.button_index = MOUSE_BUTTON_LEFT; mb_up.pressed = false; mb_up.position = tap_pos; mb_up.global_position = tap_pos
		root.push_input(st_up); root.push_input(mb_up)
		await process_frame; await process_frame
		var valid_c: bool = is_instance_valid(m_cold) and is_instance_valid(pm_c)
		var open_c: bool = valid_c and bool(pm_c.call("is_open"))
		if not (valid_c and open_c and paused and not ret_flag[0]):
			c15_ok = false; c15_errs.append("%dx%d(valid=%s,open=%s,paused=%s,ret=%s,tap=%s)" % [vp_c15.x, vp_c15.y, str(valid_c), str(open_c), str(paused), str(ret_flag[0]), str(tap_pos)])
		if is_instance_valid(pm_c):
			if pm_c.is_connected("return_to_garage_requested", ret_cb): pm_c.disconnect("return_to_garage_requested", ret_cb)
			pm_c.call("close_pause")
		await process_frame
		pm_c = null; hud_c = null
		if is_instance_valid(m_cold):
			if current_scene == m_cold: current_scene = null
			root.remove_child(m_cold); m_cold.queue_free()
		m_cold = null
		for _tc: int in range(5): await process_frame
		await create_timer(0.10).timeout
	main_ps = null
	root.size = Vector2i(1280, 720); await process_frame
	_check("Check 15 (SCEN-v0.1.19-P0-01): Cold-start PauseMenu mobile touch + emulated mouse tap stays open & paused without returning to garage (1280x720 & 1560x720)", c15_ok, "; ".join(c15_errs))

	# CHECK 8: Full Teardown & 0 Orphan Leaks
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
	_check("Check 8: Zero leaked orphan nodes on full Main.tscn teardown", orphans_after - orphans_before == 0, "before=%d after=%d" % [orphans_before, orphans_after])
	print("=== BSVN v0.1.19 CAMERA, PHYSICS & UI SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
