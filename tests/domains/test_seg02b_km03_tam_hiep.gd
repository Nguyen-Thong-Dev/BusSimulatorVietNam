extends SceneTree

# Domain Regression & Live Vulkan Suite [27/27]: seg_02b_tamhiep_daugiay Km 03 (8.00 -> 9.65 km).
# Verifies v0.2.11 ADR-0008 Rev 6.2 manifest, 3-sector streaming & floating-origin parity, +5 Stage 11
# Hero GLBs (176/176), 2-level Ham Chui & Vong Xoay Tam Hiep clearances/grounding, Cau Suoi Linh bridge,
# LIVE FuelPadTrigger (fuel_suoi_linh), Km 9.65 turnaround, Live Vulkan perf/night gate & 0 orphans.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG02_ID: String = "seg_02_bienhoa_daugay"; const SEG02B_ID: String = "seg_02b_tamhiep_daugiay"
const SEG02_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const NEW_KM03_GLBS: PackedStringArray = [
	"hero_tamhiep_roundabout_island", "hero_tamhiep_portal_gantry", "hero_tamhiep_welcome_arch",
	"hero_ben_xe_dong_nai_terminal", "hero_tram_xang_suoi_linh",
]
const ARCH_ROUTE_POS: Vector3 = Vector3(5774.69, 17.0, -6504.38)
const FUEL_ROUTE_POS: Vector3 = Vector3(5884.03, 17.0, -6632.86)
const FUEL_YAW_RAD: float = -0.18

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

static func _make_frame_xf(smp: Dictionary, origin_off: Vector3, lat_m: float = 0.0, y_clear: float = 0.28) -> Transform3D:
	var p: Vector3 = (smp.get("pos", Vector3.ZERO) as Vector3) - origin_off
	var f: Vector3 = (smp.get("forward", Vector3(0.0, 0.0, -1.0)) as Vector3).normalized()
	var r: Vector3 = (smp.get("right", Vector3.RIGHT) as Vector3).normalized()
	var u: Vector3 = (smp.get("up", Vector3.UP) as Vector3).normalized()
	return Transform3D(Basis(r, u, -f).orthonormalized(), p + r * lat_m + u * y_clear)

static func _raycast_mask(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary:
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))

static func _grounded_count(phys: Node3D) -> int:
	return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0

func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible): pm.call("close_pause")
	if paused: paused = false

func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, xf: Transform3D, ticks: int = 16) -> void:
	_ensure_unpaused()
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0); bus_ctrl.call("set_auto_gear", _GC.AutoGear.PARK)
	bus_ctrl.call("set_parking_brake", true); bus_ctrl.call("teleport_to_transform", xf)
	for _i: int in range(ticks): _ensure_unpaused(); await physics_frame
	var bpos: Vector3 = phys.global_position; ws.call("update_focus_position", bpos, true)
	if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", bpos))
	await process_frame

func _wait_sectors_loaded(ws: Node, timeout_ms: int = 8000) -> PackedStringArray:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		if int(st.get("loaded_sectors", 0)) >= 2 and int(st.get("pending_sector_loads", 0)) == 0:
			return st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		OS.delay_msec(12)
	return (ws.call("get_world_stats") as Dictionary).get("loaded_sector_ids", PackedStringArray()) as PackedStringArray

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


func _run_check_1_manifest(dc: Node, seg2: Dictionary, seg2b: Dictionary) -> void:
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var rg_len: float = rg.get_route_total_length(); var total_len: float = float(detail.get("total_length_m", 0.0))
	var dist_km: float = float(meta.get("distance_km", 0.0)); var sec_ids: PackedStringArray = rg.get_sector_ids()
	var secs_ok: bool = sec_ids.size() == 3 and sec_ids.has(SEG02_ID) and sec_ids.has(SEG02B_ID)

	var zones: Dictionary = rg.get_zones_info()
	var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_th: Dictionary = zones.get("ham_chui_tam_hiep", {}) as Dictionary
	var z_th_ok: bool = (
		not z_th.is_empty() and bool(z_th.get("selectable", false))
		and str(z_th.get("sector_id", "")) == SEG02B_ID
		and absf(float(z_th.get("speed_limit_kmh", 0.0)) - 60.0) < 0.5
		and zones.has("ben_xe_dong_nai") and zones.has("cau_suoi_linh")
		and not str(z_th.get("label_vi", "")).strip_edges().is_empty()
		and not str(z_th.get("label_en", "")).strip_edges().is_empty()
	)

	var se3: Dictionary = (seg2b.get("survey_evidence", {}) as Dictionary).get("km03", {}) as Dictionary
	var sha_set: Dictionary = {}
	for it: Variant in (se3.get("streetview_sha256_samples", []) as Array):
		if it is Dictionary:
			var h: String = str((it as Dictionary).get("sha256", "")).strip_edges()
			if h.length() == 64: sha_set[h] = true
	var vlock: Dictionary = se3.get("vertical_profile_lock", {}) as Dictionary
	var sv_ok: bool = (
		sha_set.size() >= 16 and int(se3.get("streetview_stops", 0)) == 16
		and int(se3.get("streetview_captures", 0)) == 64 and int(se3.get("side_road_captures", 0)) == 24
		and bool(se3.get("dual_flank_verified", false))
		and vlock.has("max_join_dy_m") and absf(float(vlock.get("max_join_dy_m", 9.0))) <= 0.001
	)

	var c_prev: Dictionary = seg2.get("connector_out", {}) as Dictionary; var c_in: Dictionary = seg2b.get("connector_in", {}) as Dictionary
	var c_out: Dictionary = seg2b.get("connector_out", {}) as Dictionary; var out_pos: Vector3 = _vec3_from_arr(c_out.get("pos", []))
	var join_dist: float = _vec3_from_arr(c_prev.get("pos", [])).distance_to(_vec3_from_arr(c_in.get("pos", [])))
	var join_dy: float = absf(_vec3_from_arr(c_prev.get("pos", [])).y - _vec3_from_arr(c_in.get("pos", [])).y)
	var out_id: String = str(c_out.get("node_id", ""))
	var conn_ok: bool = (
		str(c_in.get("node_id", "")) == "n_ml_8000" and join_dist <= 0.01 and join_dy <= 0.001
		and ((out_id == "n_ml_9650" and out_pos.distance_to(Vector3(5892.731, 14.6, -6870.078)) <= 0.05 and absf(float(c_out.get("yaw_rad", 0.0)) - (-0.1507)) <= 0.005)
			or (out_id != "n_ml_9650" and float(c_out.get("s_m", 0.0)) >= 11000.0))
	)

	var ups: Array = seg2b.get("underpasses", []) as Array; var brs: Array = seg2b.get("bridge_spans", []) as Array
	var up_ok: bool = ups.size() >= 1 and str((ups[0] as Dictionary).get("id", "")) == "underpass_tam_hiep" and str((ups[0] as Dictionary).get("edge_id", "")) == "ml_ql1a_km03" and float((ups[0] as Dictionary).get("clearance_m", 0.0)) >= 5.0
	var br_ok: bool = false
	for bv: Variant in brs:
		if bv is Dictionary and str((bv as Dictionary).get("edge_id", "")) == "ml_cau_suoi_linh": br_ok = true; break
	var hzs: Array = seg2b.get("horizon_25d_ribbons", []) as Array; var hz_ok: bool = hzs.size() >= 3
	for hv: Variant in hzs:
		if not (hv is Dictionary) or float((hv as Dictionary).get("haze_factor", 0.0)) < 0.55: hz_ok = false
	var rev62_ok: bool = (seg2b.get("city_blocks", []) as Array).is_empty() and (seg2b.get("treeline_curtains", []) as Array).is_empty() and bool((seg2b.get("verge_clutter", {}) as Dictionary).get("enabled", false)) and hz_ok
	rg.clear()

	_check(
		"Check 1: 9.65+ km 3-sector manifest, flush n_ml_8000, survey[km03], 6+ selectable (ham_chui_tam_hiep), underpass/bridge & Rev 6.2",
		rg_ok and total_len >= 9640.0 and rg_len >= 9640.0 and dist_km >= 9.64 and secs_ok and sel_cnt >= 6 and z_th_ok and sv_ok and conn_ok and up_ok and br_ok and rev62_ok,
		"rg=%s len=%.1f/%.1f km=%.2f secs=%d sel=%d th=%s sv=%s(sha=%d) conn=%s(d=%.4f,dy=%.4f) up=%s br=%s r62=%s" % [
			str(rg_ok), total_len, rg_len, dist_km, sec_ids.size(), sel_cnt, str(z_th_ok),
			str(sv_ok), sha_set.size(), str(conn_ok), join_dist, join_dy, str(up_ok), str(br_ok), str(rev62_ok),
		]
	)


func _audit_km03_catalog_glbs() -> Array:
	var missing: Array[String] = []; var bad_load: Array[String] = []
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	for k: String in NEW_KM03_GLBS:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p): missing.append(k); continue
		var res: Resource = ResourceLoader.load(p)
		if not (res is PackedScene): bad_load.append(k); continue
		var inst: Node = (res as PackedScene).instantiate()
		var sc: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if sc <= 0: bad_load.append(k)
	return [cat_map.size() >= 176 and missing.is_empty() and bad_load.is_empty(), missing, bad_load]


static func _sweep_km03_dem_pokes(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted, origin_off: Vector3) -> Array:
	var pokes: int = 0; var hits: Array[String] = []
	var s_ml: float = 8000.0
	while s_ml <= 9650.5:
		if s_ml < 9215.0 or s_ml > 9325.0:
			var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 9650.0)) as Dictionary
			var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = sp["right"] as Vector3
			for lat: float in [-5.5, 5.5]:
				var pt: Vector3 = p + r * lat
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 12.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
					pokes += 1
					if hits.size() < 8: hits.append("ml(s=%.0f,l=%.1f,dy=%.2f,%s)" % [s_ml, lat, (rh["position"] as Vector3).y - pt.y, str((rh["collider"] as Node).name)])
		s_ml += 25.0
	for eid: String in [
		"sr_tamhiep_roundabout_ring", "sr_tamhiep_frontage_e", "sr_tamhiep_frontage_w",
		"sr_tamhiep_exit_e", "sr_tamhiep_exit_w", "sr_pham_van_thuan_w",
		"sr_bui_van_hoa_se", "apron_suoi_linh_fuel_e", "km03_seg02b_turnaround_loop",
	]:
		var lm: float = float(rg.call("get_edge_length", eid))
		if lm <= 1.0: continue
		var es: float = 0.0
		while es <= lm + 0.5:
			var pt: Vector3 = ((rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3) - origin_off
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 12.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
				pokes += 1
				if hits.size() < 8: hits.append("%s(es=%.0f,dy=%.2f,%s)" % [eid, es, (rh["position"] as Vector3).y - pt.y, str((rh["collider"] as Node).name)])
			es += 20.0
	return [pokes, hits]


func _check_overhead_clearances(space: PhysicsDirectSpaceState3D, ws: Node, origin_off: Vector3) -> Array:
	var issues: Array[String] = []
	# 1. Ham Chui Tam Hiep tunnel box headroom (s=9270m, +/-3.5m): >=4.90m clear & roof soffit >=4.95m
	var sp_mid: Dictionary = ws.call("get_spline_sample_at_s", 9270.0) as Dictionary
	var mp: Vector3 = sp_mid["pos"] as Vector3; var mr: Vector3 = sp_mid["right"] as Vector3
	for lat: float in [-3.5, 3.5]:
		var bp: Vector3 = mp + mr * lat
		if not _raycast_mask(space, bp + Vector3(0.0, 0.35, 0.0), bp + Vector3(0.0, 4.90, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
			issues.append("tunnel_low_hit(lat=%.1f)" % lat)
		var roof_h: Dictionary = _raycast_mask(space, bp + Vector3(0.0, 0.35, 0.0), bp + Vector3(0.0, 6.50, 0.0), _GC.LAYER_STATIC_PROPS)
		if roof_h.is_empty() or ((roof_h["position"] as Vector3).y - bp.y) < 4.95:
			issues.append("tunnel_soffit(lat=%.1f)" % lat)
	# 2. Twin South (s=9212m) & North (s=9328m) Portal Gantries: >=5.30m clear at +/-4.0m
	for s_g: float in [9212.0, 9328.0]:
		var sp_g: Dictionary = ws.call("get_spline_sample_at_s", s_g) as Dictionary
		var gp: Vector3 = sp_g["pos"] as Vector3; var gr: Vector3 = sp_g["right"] as Vector3
		for lat_g: float in [-4.0, 4.0]:
			var lp: Vector3 = gp + gr * lat_g
			if not _raycast_mask(space, lp + Vector3(0.0, 0.40, 0.0), lp + Vector3(0.0, 5.30, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
				issues.append("gantry_hit(s=%.0f,lat=%.1f)" % [s_g, lat_g])
	# 3. Welcome Arch (Pham Van Thuan) >=6.30m & Tram Xang Suoi Linh Canopy >=5.00m
	var arch_w: Vector3 = ARCH_ROUTE_POS - origin_off
	if not _raycast_mask(space, arch_w + Vector3(0.0, 0.40, 0.0), arch_w + Vector3(0.0, 6.30, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
		issues.append("welcome_arch_hit")
	var fuel_w: Vector3 = FUEL_ROUTE_POS - origin_off
	if not _raycast_mask(space, fuel_w + Vector3(0.0, 0.40, 0.0), fuel_w + Vector3(0.0, 5.00, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
		issues.append("fuel_canopy_hit")
	return [issues.is_empty(), issues]


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [27/27]: seg_02b_tamhiep_daugiay Km 03 -> Ham Chui Tam Hiep (9.65 km) ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	_run_check_1_manifest(dc, _load_json(SEG02_JSON), _load_json(SEG02B_JSON))

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "ham_chui_tam_hiep", "time_preset": _GC.TimePreset.DAY, "wet": false})

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(4): await process_frame
		_ensure_unpaused()
		for _p: int in range(20): _ensure_unpaused(); await physics_frame
		await process_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var fic: Node = main_inst.call("get_field_interact_controller") as Node if main_inst != null else null
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null
	var loaded_ids: PackedStringArray = await _wait_sectors_loaded(ws, 8000) if ws != null else PackedStringArray()
	var origin_off: Vector3 = ss.call("get_route_world_offset") as Vector3 if ss != null else Vector3.ZERO

	# CHECK 2A: Live Overhead Clearances (tunnel box, twin portal gantries, welcome arch, fuel canopy)
	var clr_res: Array = [false, ["missing_subsystems"]]
	if ws != null and phys != null:
		clr_res = _check_overhead_clearances(phys.get_world_3d().direct_space_state, ws, origin_off)

	# CHECK 3: 3-Sector Streaming Window, DEM Sweep, 2-Level Grounding, Cau Suoi Linh Bridge, LIVE fuel_suoi_linh & Turnaround
	var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and rg != null and fic != null:
		var stream_ok: bool = loaded_ids.size() == 2 and loaded_ids.has(SEG02B_ID) and loaded_ids.has(SEG02_ID) and not loaded_ids.has("seg_01_tphcm_bxmd")
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var poke_res: Array = _sweep_km03_dem_pokes(phys.get_world_3d().direct_space_state, ws, rg, origin_off)
		var pokes: int = int(poke_res[0]); var poke_hits: Array = poke_res[1] as Array
		var probes: Array = [
			["ql1a_8400", ws.call("get_clear_lane_transform", 8400.0, 4.5), 60.0],
			["tunnel_lower_9270", ws.call("get_clear_lane_transform", 9270.0, 3.8), 60.0],
			["roundabout_upper", _make_frame_xf(rg.call("sample_edge_frame", "sr_tamhiep_roundabout_ring", float(rg.call("get_edge_length", "sr_tamhiep_roundabout_ring")) * 0.25) as Dictionary, origin_off, 0.0), 30.0],
			["frontage_e", _make_frame_xf(rg.call("sample_edge_frame", "sr_tamhiep_frontage_e", float(rg.call("get_edge_length", "sr_tamhiep_frontage_e")) * 0.50) as Dictionary, origin_off, 0.0), 40.0],
			["pham_van_thuan_w", _make_frame_xf(rg.call("sample_edge_frame", "sr_pham_van_thuan_w", float(rg.call("get_edge_length", "sr_pham_van_thuan_w")) * 0.50) as Dictionary, origin_off, 0.0), 40.0],
			["bui_van_hoa_se", _make_frame_xf(rg.call("sample_edge_frame", "sr_bui_van_hoa_se", float(rg.call("get_edge_length", "sr_bui_van_hoa_se")) * 0.50) as Dictionary, origin_off, 0.0), 40.0],
			["cau_suoi_linh", _make_frame_xf(rg.call("sample_edge_frame", "ml_cau_suoi_linh", float(rg.call("get_edge_length", "ml_cau_suoi_linh")) * 0.50) as Dictionary, origin_off, 4.5), 60.0],
		]
		var has_km03_ta: bool = float(rg.call("get_edge_length", "km03_seg02b_turnaround_loop")) > 1.0
		if has_km03_ta:
			probes.append(["turnaround_km03", _make_frame_xf(rg.call("sample_edge_frame", "km03_seg02b_turnaround_loop", float(rg.call("get_edge_length", "km03_seg02b_turnaround_loop")) * 0.50) as Dictionary, origin_off, 0.0), 25.0])
		var ground_ok: bool = true; var speed_ok: bool = true; var bad_p: Array[String] = []
		var y_lower: float = 0.0; var y_upper: float = 0.0; var y_bridge: float = 0.0
		var ta_id: String = ""
		for pr: Array in probes:
			var tag: String = str(pr[0]); var exp_lim: float = float(pr[2])
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, pr[1] as Transform3D, 16)
			var gw: int = _grounded_count(phys); var up_y: float = phys.global_transform.basis.y.y
			var hp: float = float(phys.call("get_integrity_ratio"))
			var lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
			if tag == "tunnel_lower_9270": y_lower = phys.global_position.y
			elif tag == "roundabout_upper": y_upper = phys.global_position.y
			elif tag == "cau_suoi_linh": y_bridge = phys.global_position.y
			elif tag == "turnaround_km03":
				fic.call("step_interaction", 0.016)
				ta_id = str((fic.call("get_active_trigger_info") as Dictionary).get("trigger_id", ""))
			if gw != 4 or up_y < 0.99 or hp < 0.999:
				ground_ok = false; bad_p.append("%s(g=%d,u=%.2f,hp=%.3f)" % [tag, gw, up_y, hp])
			if absf(lim - exp_lim) > 0.5:
				speed_ok = false; bad_p.append("%s(lim=%.0f!=%.0f)" % [tag, lim, exp_lim])
		var two_lvl_ok: bool = (y_upper - y_lower) >= 5.40 and absf(y_bridge - 14.80) <= 1.20
		var ta_ok: bool = (not has_km03_ta) or ta_id == "turnaround_seg02b_km03"

		# LIVE FuelPadTrigger (fuel_suoi_linh): drain to 0.50 -> park under canopy -> refuel to 1.00
		bus_ctrl.call("apply_emergency_service", 0.50, 1.0)
		var fuel_xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_YAW_RAD), (FUEL_ROUTE_POS - origin_off) + Vector3(0.0, 0.28, 0.0))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, fuel_xf, 18)
		fic.call("step_interaction", 0.016)
		var f_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var f_gw: int = _grounded_count(phys); var f_hp: float = float(phys.call("get_integrity_ratio"))
		var f_avail: bool = str(f_info.get("trigger_id", "")) == "fuel_suoi_linh" and str(f_info.get("kind", "")) == "fuel" and bool(f_info.get("can_trigger", false))
		var f_exec: bool = bool(fic.call("execute_active_interact"))
		var f_after: float = float(phys.call("get_fuel_ratio"))
		var fuel_ok: bool = f_gw == 4 and f_hp >= 0.999 and f_avail and f_exec and f_after >= 0.99

		c3_ok = stream_ok and pokes == 0 and ground_ok and speed_ok and two_lvl_ok and ta_ok and fuel_ok
		c3_diag = "stream=%s(%s) pokes=%d%s g=%s sp=%s 2lvl=%s(lo=%.2f,hi=%.2f,br=%.2f) ta=%s(%s) fuel=%s(av=%s,ex=%s,r=%.2f) bad=%s" % [
			str(stream_ok), str(loaded_ids), pokes, str(poke_hits), str(ground_ok), str(speed_ok), str(two_lvl_ok),
			y_lower, y_upper, y_bridge, str(ta_ok), ta_id, str(fuel_ok), str(f_avail), str(f_exec), f_after, str(bad_p),
		]
	_check("Check 3: 3-sector window, 0 DEM pokes, 2-level Tam Hiep (dy>=5.4m), Cau Suoi Linh, LIVE fuel_suoi_linh (0.50->1.00) & Km 9.65 turnaround", c3_ok, c3_diag)

	# CHECK 4: Live Forward Mobile Vulkan Perf/Night Gate & 0 Orphans across Km 03
	var c4_perf_ok: bool = true; var night_ok: bool = false; var cap_ok: bool = true
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var mir_lights: int = -1
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null and rg != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var spots: Array = [
			["bxdn_8814", ws.call("get_clear_lane_transform", 8814.0, 4.5)],
			["tunnel_s_9195", ws.call("get_clear_lane_transform", 9195.0, 3.8)],
			["tunnel_mid_9270", ws.call("get_clear_lane_transform", 9270.0, 3.8)],
			["roundabout_top", _make_frame_xf(rg.call("sample_edge_frame", "sr_tamhiep_roundabout_ring", float(rg.call("get_edge_length", "sr_tamhiep_roundabout_ring")) * 0.25) as Dictionary, origin_off, 0.0)],
			["fuel_suoi_linh", Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_YAW_RAD), (FUEL_ROUTE_POS - origin_off) + Vector3(0.0, 0.28, 0.0))],
			["bridge_9548", _make_frame_xf(rg.call("sample_edge_frame", "ml_cau_suoi_linh", float(rg.call("get_edge_length", "ml_cau_suoi_linh")) * 0.50) as Dictionary, origin_off, 4.5)],
		]
		var do_cap: bool = (not is_headless) and (not capture_dir.is_empty())
		if do_cap: DirAccess.make_dir_recursive_absolute(capture_dir)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, "day"], [_GC.TimePreset.SUNSET, false, "sunset"], [_GC.TimePreset.NIGHT, true, "night"]]:
			_ensure_unpaused()
			env_l.call("set_time_preset", int(st_cfg[0]))
			bus_ctrl.call("set_headlights", bool(st_cfg[1])); bus_ctrl.call("set_high_beam", bool(st_cfg[1]))
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				mir_lights = _count_mirror_lights(main_inst)
				night_ok = (sun != null and not sun.shadow_enabled and mir_lights == 0)
			if not is_headless:
				for sp_item: Array in spots:
					var sp_tag: String = str(sp_item[0])
					_ensure_unpaused()
					bus_ctrl.call("teleport_to_transform", sp_item[1] as Transform3D)
					ws.call("update_focus_position", phys.global_position, true)
					if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
					cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y)
					peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					if do_cap and (str(st_cfg[2]) == "day" or (str(st_cfg[2]) == "sunset" and sp_tag == "roundabout_top") or (str(st_cfg[2]) == "night" and (sp_tag == "tunnel_mid_9270" or sp_tag == "fuel_suoi_linh"))):
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km03_%s_%s.png" % [sp_tag, str(st_cfg[2])])))
					if do_cap and str(st_cfg[2]) == "day" and (sp_tag == "roundabout_top" or sp_tag == "bridge_9548"):
						cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P)
						cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
						for _c3: int in range(3): await process_frame
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km03_%s_3p_day.png" % sp_tag)))
						cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		if not is_headless:
			c4_perf_ok = peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 325000 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			print("  [INFO] Live Vulkan Km 03 6-spot Day/Sunset/Night: peak_DC=%d(<=305) peak_1P_Prims=%d(<=325k) peak_VRAM=%.1fMB(<=230) mirror_lights=%d" % [peak_dc, peak_prims, peak_vram_mb, mir_lights])

	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null; fic = null; ss = null; rg = null
	if main_inst != null:
		if current_scene == main_inst: current_scene = null
		root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	main_ps = null
	for _df: int in range(8): await process_frame
	await create_timer(0.10).timeout
	if ps != null:
		if not saved_prof.is_empty(): ps.call("apply_from_dictionary", saved_prof)
		else: ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save); wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(4): await process_frame

	var cat_res: Array = _audit_km03_catalog_glbs()
	_check(
		"Check 2: +5 Stage 11 Hero GLBs instantiable (176/176) & tunnel/gantry/arch/fuel-canopy overhead clearances",
		bool(cat_res[0]) and bool(clr_res[0]),
		"cat=%d miss=%s bad=%s clr_issues=%s" % [_Catalog.get_asset_catalog().size(), str(cat_res[1]), str(cat_res[2]), str(clr_res[1])]
	)
	for _tf2: int in range(2): await process_frame

	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check(
		"Check 4: Live Vulkan 6-spot perf/night lighting (DC<=305, Prims<=325k, VRAM<=230MB, 0 night sun shadows/mirror lights) & 0 orphans",
		c4_perf_ok and night_ok and cap_ok and orphan_delta == 0,
		"headless=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(mir=%d) cap=%s orph=%d" % [
			str(is_headless), str(c4_perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), mir_lights, str(cap_ok), orphan_delta,
		]
	)
	print("=== BSVN SEG_02B KM03 TAM HIEP SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
