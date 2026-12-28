extends SceneTree

# Domain Regression & Live Vulkan Suite [25/25]: seg_02_bienhoa_daugay Km 02 -> Nga Tu Bon Nuoc (8.00 km).
# Verifies v0.2.8 ADR-0008 Rev 6.1 manifest, +8 Km 02 GLBs (169/169), QCVN gantry clearance, continuous DEM
# & curved-corridor grounding, BUG-SEG02-P2-02 live HUD speed-sign parity, Live Vulkan 5-spot perf/night gate & 0 orphans.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG02_ID: String = "seg_02_bienhoa_daugay"
const SEG02_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json"
const NEW_KM02_GLBS: PackedStringArray = [
	"hero_bon_nuoc_water_tower", "hero_bon_nuoc_reservoir_drum", "hero_kcn_bh2_mushroom_tower",
	"hero_bon_nuoc_showroom_se", "hero_bon_nuoc_ne_park_gateway", "kit_toe3_bon_nuoc_shophouse_3f",
	"shrub_vn_toe3_conical_topiary", "prop_vn_gantry_bon_nuoc_qcvn",
]

var _passed: int = 0; var _failed: int = 0
func _initialize() -> void: call_deferred("_run_suite")

func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond: _passed += 1; print("  [PASS] %s" % label)
	else: _failed += 1; print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])

static func _parse_capture_dir() -> String:
	var args: PackedStringArray = OS.get_cmdline_user_args(); args.append_array(OS.get_cmdline_args())
	for i: int in range(args.size()):
		if args[i] == "--capture-dir" and i + 1 < args.size(): return args[i + 1].strip_edges()
		if args[i].begins_with("--capture-dir="): return args[i].substr("--capture-dir=".length()).strip_edges()
	return ""

static func _load_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path): return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed as Dictionary if parsed is Dictionary else {}

static func _vec3_from_arr(raw: Variant) -> Vector3:
	return Vector3(float((raw as Array)[0]), float((raw as Array)[1]), float((raw as Array)[2])) if (raw is Array and (raw as Array).size() >= 3) else Vector3.ZERO

static func _count_mesh_surfaces(node: Node) -> int:
	if node == null: return 0
	var c: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): c += _count_mesh_surfaces(ch)
	return c

static func _count_mirror_lights(node: Node) -> int:
	if node == null or not is_instance_valid(node): return 0
	var cnt: int = 1 if (node is Light3D and (node as Light3D).is_visible_in_tree() and (node as Light3D).light_energy > 0.001 and ((node as Light3D).layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0) else 0
	for ch: Node in node.get_children(): cnt += _count_mirror_lights(ch)
	return cnt

static func _make_frame_xf(smp: Dictionary, lat_m: float = 0.0, y_clear: float = 0.28) -> Transform3D:
	var p: Vector3 = smp.get("pos", Vector3.ZERO) as Vector3
	var f: Vector3 = (smp.get("forward", Vector3(0.0, 0.0, -1.0)) as Vector3).normalized()
	var r: Vector3 = (smp.get("right", Vector3.RIGHT) as Vector3).normalized()
	var u: Vector3 = (smp.get("up", Vector3.UP) as Vector3).normalized()
	return Transform3D(Basis(r, u, -f).orthonormalized(), p + r * lat_m + u * y_clear)

static func _raycast_mask(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary: return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))
static func _grounded_count(phys: Node3D) -> int: return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0

func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible): pm.call("close_pause")
	if paused: paused = false

func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, xf: Transform3D, ticks: int = 18) -> void:
	_ensure_unpaused()
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0); bus_ctrl.call("set_auto_gear", _GC.AutoGear.PARK)
	bus_ctrl.call("set_parking_brake", true); bus_ctrl.call("teleport_to_transform", xf)
	for _i: int in range(ticks): _ensure_unpaused(); await physics_frame
	var bpos: Vector3 = phys.global_position; ws.call("update_focus_position", bpos, true)
	if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", bpos))
	await process_frame

func _wait_sectors_loaded(ws: Node, timeout_ms: int = 8000) -> int:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		if int(st.get("loaded_sectors", 0)) >= 2 and int(st.get("pending_sector_loads", 0)) == 0:
			return int(st.get("loaded_sectors", 0))
		OS.delay_msec(12)
	return int((ws.call("get_world_stats") as Dictionary).get("loaded_sectors", 0))

func _capture_png(out_path: String) -> bool:
	for _f: int in range(4): await process_frame
	await RenderingServer.frame_post_draw; var img: Image = root.get_texture().get_image()
	if img == null or img.save_png(out_path) != OK: return false
	return FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240

func _sample_live_perf(frames: int = 6) -> Vector3i:
	var dc: int = 0; var prims: int = 0; var vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame
		dc = maxi(dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		prims = maxi(prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		vram_kb = maxi(vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(dc, prims, vram_kb)


func _run_check_1_manifest(dc: Node, seg2: Dictionary) -> void:
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new()
	var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var rg_len: float = rg.get_route_total_length()
	var total_len: float = float(detail.get("total_length_m", 0.0))
	var dist_km: float = float(meta.get("distance_km", 0.0))

	var zones: Dictionary = rg.get_zones_info()
	var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		var zd: Dictionary = zones[zk] as Dictionary
		if bool(zd.get("selectable", false)):
			sel_cnt += 1
	var z_bn: Dictionary = zones.get("nga_tu_bon_nuoc", {}) as Dictionary
	var z_bn_ok: bool = (
		not z_bn.is_empty()
		and not bool(z_bn.get("selectable", true))
		and absf(float(z_bn.get("speed_limit_kmh", 0.0)) - 60.0) < 0.5
		and not str(z_bn.get("label_vi", "")).strip_edges().is_empty()
		and not str(z_bn.get("label_en", "")).strip_edges().is_empty()
	)

	var se_km2: Dictionary = (seg2.get("survey_evidence", {}) as Dictionary).get("km02", {}) as Dictionary
	var sha_cnt: int = (se_km2.get("streetview_sha256_samples", []) as Array).size()
	var stops: int = int(se_km2.get("streetview_stops", 0))
	var caps: int = int(se_km2.get("streetview_captures", 0))
	var side_caps: int = int(se_km2.get("side_road_captures", 0))
	var vlock: Dictionary = se_km2.get("vertical_profile_lock", {}) as Dictionary
	var survey_ok: bool = (
		sha_cnt >= 16 and stops == 20 and caps == 80 and side_caps == 36
		and bool(se_km2.get("dual_flank_verified", false))
		and vlock.has("max_join_dy_m") and absf(float(vlock.get("max_join_dy_m", 9.0))) <= 0.001
	)

	var c_out: Dictionary = seg2.get("connector_out", {}) as Dictionary
	var out_pos: Vector3 = _vec3_from_arr(c_out.get("pos", []))
	var exp_pos: Vector3 = Vector3(5611.784, 16.2, -5244.295)
	var out_yaw: float = float(c_out.get("yaw_rad", 0.0))
	var conn_ok: bool = (
		str(c_out.get("node_id", "")) == "n_ml_8000"
		and out_pos.distance_to(exp_pos) <= 0.05
		and absf(out_yaw - (-0.2117)) <= 0.005
	)

	var zero_legacy: bool = (seg2.get("city_blocks", []) as Array).is_empty() and (seg2.get("treeline_curtains", []) as Array).is_empty()
	var verge_on: bool = bool((seg2.get("verge_clutter", {}) as Dictionary).get("enabled", false))
	rg.clear()

	_check(
		"Check 1: >=8.00 km manifest, survey_evidence[km02], connector_out n_ml_8000, >=5 selectable + nga_tu_bon_nuoc (60 km/h), 0 legacy & verge_clutter",
		rg_ok and total_len >= 7980.0 and rg_len >= 7980.0 and dist_km >= 7.95 and survey_ok and conn_ok and sel_cnt >= 5 and z_bn_ok and zero_legacy and verge_on,
		"rg=%s len=%.1f/%.1f km=%.2f sv=%s(sha=%d,st=%d,c=%d,sr=%d) conn=%s(id=%s,d=%.3f,y=%.4f) sel=%d bn=%s leg=%s vg=%s" % [
			str(rg_ok), total_len, rg_len, dist_km, str(survey_ok), sha_cnt, stops, caps, side_caps,
			str(conn_ok), str(c_out.get("node_id", "")), out_pos.distance_to(exp_pos), out_yaw, sel_cnt, str(z_bn_ok), str(zero_legacy), str(verge_on),
		]
	)


func _audit_km02_catalog_glbs() -> Array:
	var missing: Array[String] = []
	var bad_load: Array[String] = []
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	for k: String in NEW_KM02_GLBS:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p):
			missing.append(k)
			continue
		var res: Resource = ResourceLoader.load(p)
		if not (res is PackedScene):
			bad_load.append(k)
			continue
		var inst: Node = (res as PackedScene).instantiate()
		var sc: int = _count_mesh_surfaces(inst)
		if inst != null:
			inst.free()
		if sc <= 0:
			bad_load.append(k)
	return [cat_map.size() >= 171 and missing.is_empty() and bad_load.is_empty(), missing, bad_load]


static func _sweep_km02_dem_pokes(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted) -> int:
	var pokes: int = 0
	var s_ml: float = 6200.0
	while s_ml <= 8000.5:
		var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 8000.0)) as Dictionary
		var p: Vector3 = sp["pos"] as Vector3
		var r: Vector3 = sp["right"] as Vector3
		for lat: float in [-7.5, 7.5]:
			var pt: Vector3 = p + r * lat
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 12.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.20:
				pokes += 1
		s_ml += 25.0
	for eid: String in ["sr_kcn_bh2_duong2a", "sr_bon_nuoc_duong17a", "sr_bon_nuoc_han_thuyen", "km02_seg02_turnaround_loop"]:
		var lm: float = float(rg.call("get_edge_length", eid))
		if lm <= 1.0:
			continue
		var es: float = 0.0
		while es <= lm + 0.5:
			var pt: Vector3 = (rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 12.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.20:
				pokes += 1
			es += 25.0
	return pokes


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [25/25]: seg_02_bienhoa_daugay Km 02 -> Nga Tu Bon Nuoc (8.00 km) ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var save_path: String = _GC.SAVE_FILE_PATH
	var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	var seg2: Dictionary = _load_json(SEG02_JSON)
	_run_check_1_manifest(dc, seg2)

	if ps != null:
		ps.set("graphics_quality", "medium")
		ps.set("shadow_quality", "high")
		ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "kcn_bien_hoa_seg02", "time_preset": _GC.TimePreset.DAY, "wet": false})

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst)
		current_scene = main_inst
		for _f: int in range(4):
			await process_frame
		_ensure_unpaused()
		for _p: int in range(20):
			_ensure_unpaused()
			await physics_frame
		await process_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null
	if ws != null:
		await _wait_sectors_loaded(ws, 8000)

	# CHECK 2A: QCVN Gantry Overhead Raycast Clearance (>= 6.4 m at +/-5.0 m, s=7865m); GLB audit runs post-Main teardown (zero VMA fragmentation)
	var gantry_clear_ok: bool = false
	var gantry_hits: int = -1
	if ws != null and phys != null:
		var space_g: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var sp_g: Dictionary = ws.call("get_spline_sample_at_s", 7865.0) as Dictionary
		var gp: Vector3 = sp_g["pos"] as Vector3
		var gr: Vector3 = sp_g["right"] as Vector3
		gantry_hits = 0
		for lat_g: float in [-5.0, 5.0]:
			var lane_p: Vector3 = gp + gr * lat_g
			if not _raycast_mask(space_g, lane_p + Vector3(0.0, 0.4, 0.0), lane_p + Vector3(0.0, 6.4, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
				gantry_hits += 1
		gantry_clear_ok = gantry_hits == 0

	# CHECK 3: Continuous 6200->8000m DEM Poke Sweep, Grounding & BUG-SEG02-P2-02 Live HUD Speed Sign
	var c3_ok: bool = false
	var c3_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and rg != null:
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var pokes: int = _sweep_km02_dem_pokes(space, ws, rg)
		var len_2a: float = float(rg.call("get_edge_length", "sr_kcn_bh2_duong2a"))
		var len_17a: float = float(rg.call("get_edge_length", "sr_bon_nuoc_duong17a"))
		var len_ht: float = float(rg.call("get_edge_length", "sr_bon_nuoc_han_thuyen"))
		var len_ta: float = float(rg.call("get_edge_length", "km02_seg02_turnaround_loop"))
		var probes: Array = [
			["ql1a_6500", ws.call("get_clear_lane_transform", 6500.0, 4.5), 70.0],
			["ql1a_7380", ws.call("get_clear_lane_transform", 7380.0, 4.5), 70.0],
			["duong2a_75", _make_frame_xf(rg.call("sample_edge_frame", "sr_kcn_bh2_duong2a", len_2a * 0.75) as Dictionary, 2.0), 40.0],
			["duong17a_50", _make_frame_xf(rg.call("sample_edge_frame", "sr_bon_nuoc_duong17a", len_17a * 0.50) as Dictionary, 0.0), 40.0],
			["han_thuyen_50", _make_frame_xf(rg.call("sample_edge_frame", "sr_bon_nuoc_han_thuyen", len_ht * 0.50) as Dictionary, 0.0), 40.0],
			["bon_nuoc_7930", ws.call("get_clear_lane_transform", 7930.0, 4.5), 60.0],
		]
		if len_ta > 1.0:
			probes.append(["turnaround_50", _make_frame_xf(rg.call("sample_edge_frame", "km02_seg02_turnaround_loop", len_ta * 0.50) as Dictionary, 0.0), 25.0])
		var ground_ok: bool = true
		var speed_ok: bool = true
		var bad_probes: Array[String] = []
		for pr: Array in probes:
			var tag: String = str(pr[0])
			var exp_lim: float = float(pr[2])
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, pr[1] as Transform3D, 16)
			var gw: int = _grounded_count(phys)
			var up_y: float = phys.global_transform.basis.y.y
			var hp: float = float(phys.call("get_integrity_ratio"))
			var lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
			if gw != 4 or up_y < 0.99 or hp < 0.999:
				ground_ok = false
				bad_probes.append("%s(g=%d,u=%.2f,hp=%.3f)" % [tag, gw, up_y, hp])
			if absf(lim - exp_lim) > 0.5:
				speed_ok = false
				bad_probes.append("%s(lim=%.0f!=%.0f)" % [tag, lim, exp_lim])
		c3_ok = pokes == 0 and ground_ok and speed_ok
		c3_diag = "pokes=%d ground=%s speed=%s issues=%s" % [pokes, str(ground_ok), str(speed_ok), str(bad_probes)]
	_check("Check 3: 6200->8000m DEM sweep (0 pokes), curved/side-road grounding (4/4, HP>=0.999) & BUG-SEG02-P2-02 HUD speed (70->40->60->25)", c3_ok, c3_diag)

	# CHECK 4: Live Forward Mobile Vulkan 5-Spot Perf, Night Lighting & 0 Orphans across Km 02 & Nga Tu Bon Nuoc
	var c4_perf_ok: bool = true
	var night_ok: bool = false
	var cap_ok: bool = true
	var peak_dc: int = 0
	var peak_prims: int = 0
	var peak_vram_mb: float = 0.0
	var mir_lights: int = -1
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null and rg != null:
		ws.call("set_graphics_quality", "medium")
		ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium")
		env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var len_2a_v: float = float(rg.call("get_edge_length", "sr_kcn_bh2_duong2a"))
		var spots: Array = [
			["kcn_6500", ws.call("get_clear_lane_transform", 6500.0, 4.5)],
			["mushroom_7380", ws.call("get_clear_lane_transform", 7380.0, 4.5)],
			["gantry_7850", ws.call("get_clear_lane_transform", 7850.0, 4.5)],
			["bon_nuoc_7935", ws.call("get_clear_lane_transform", 7935.0, 4.5)],
			["duong2a_75", _make_frame_xf(rg.call("sample_edge_frame", "sr_kcn_bh2_duong2a", len_2a_v * 0.75) as Dictionary, 2.0)],
		]
		var do_cap: bool = (not is_headless) and (not capture_dir.is_empty())
		if do_cap:
			DirAccess.make_dir_recursive_absolute(capture_dir)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, "day"], [_GC.TimePreset.SUNSET, false, "sunset"], [_GC.TimePreset.NIGHT, true, "night"]]:
			_ensure_unpaused()
			env_l.call("set_time_preset", int(st_cfg[0]))
			bus_ctrl.call("set_headlights", bool(st_cfg[1]))
			bus_ctrl.call("set_high_beam", bool(st_cfg[1]))
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3):
				await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				mir_lights = _count_mirror_lights(main_inst)
				night_ok = (sun != null and not sun.shadow_enabled and mir_lights == 0)
			if not is_headless:
				for sp_item: Array in spots:
					var sp_tag: String = str(sp_item[0])
					_ensure_unpaused()
					bus_ctrl.call("teleport_to_transform", sp_item[1] as Transform3D)
					ws.call("update_focus_position", phys.global_position, true)
					if hud != null:
						hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
					cam_rig.call("recenter_look")
					cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x)
					peak_prims = maxi(peak_prims, m.y)
					peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					if do_cap and (str(st_cfg[2]) == "day" or (str(st_cfg[2]) == "sunset" and sp_tag == "bon_nuoc_7935") or (str(st_cfg[2]) == "night" and (sp_tag == "gantry_7850" or sp_tag == "bon_nuoc_7935"))):
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km02_%s_%s.png" % [sp_tag, str(st_cfg[2])])))
					if do_cap and str(st_cfg[2]) == "day" and (sp_tag == "mushroom_7380" or sp_tag == "bon_nuoc_7935"):
						cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P)
						cam_rig.call("recenter_look")
						cam_rig.call("sync_immediate")
						for _c3: int in range(3):
							await process_frame
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km02_%s_3p_day.png" % sp_tag)))
						cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		if not is_headless:
			c4_perf_ok = peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 325000 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			print("  [INFO] Live Vulkan Km 02 5-spot Day/Sunset/Night: peak_DC=%d(<=305) peak_1P_Prims=%d(<=325k) peak_VRAM=%.1fMB(<=230) mirror_lights=%d" % [peak_dc, peak_prims, peak_vram_mb, mir_lights])

	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null; ss = null; rg = null
	if main_inst != null:
		if current_scene == main_inst:
			current_scene = null
		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
	main_ps = null
	for _df: int in range(8):
		await process_frame
	await create_timer(0.10).timeout
	if ps != null:
		if not saved_prof.is_empty():
			ps.call("apply_from_dictionary", saved_prof)
		else:
			ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null:
			wf.store_string(orig_save)
			wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(4):
		await process_frame

	var cat_res: Array = _audit_km02_catalog_glbs()
	_check(
		"Check 2: +8 Km 02 GLBs instantiable (169/169) & prop_vn_gantry_bon_nuoc_qcvn >=6.4m clearance at +/-5m (s=7865m)",
		bool(cat_res[0]) and gantry_clear_ok,
		"cat=%d miss=%s bad=%s gantry_hits=%d" % [_Catalog.get_asset_catalog().size(), str(cat_res[1]), str(cat_res[2]), gantry_hits]
	)
	for _tf2: int in range(2):
		await process_frame

	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check(
		"Check 4: Live Vulkan 5-spot perf/night lighting (DC<=305, Prims<=325k, VRAM<=230MB, 0 night sun shadows/mirror lights) & 0 orphans",
		c4_perf_ok and night_ok and cap_ok and orphan_delta == 0,
		"headless=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(mir=%d) cap=%s orph=%d" % [
			str(is_headless), str(c4_perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), mir_lights, str(cap_ok), orphan_delta,
		]
	)
	print("=== BSVN SEG_02 KM02 BON NUOC SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
