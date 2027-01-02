extends SceneTree

# Domain Regression & Live Vulkan Suite [29/29]: seg_02b_tamhiep_daugiay Km 05 -> BOT Trang Bom & Nga Tu Dau Giay (13.00 km).
# Verifies v0.2.13 ADR-0008 Rev 6.2 manifest (has_toll_bot=true, 8 selectable zones), +4 Stage 13 Hero GLBs (184/184),
# LIVE Multi-Lane BOT Trang Bom ETC (arm>=70deg, EventBus.toll_paid 45,000 VND), 2-level Nut Giao Nga Tu Dau Giay
# (360-deg roundabout + 5-span overhead Cau Vuot QL.1A dy>=5.15m, 0 pier blocks), LIVE RestBayTrigger (+6.0h),
# Km 13.0 turnaround, Live Forward Mobile Vulkan perf/night budgets & 0 orphans (supports --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _Plinth := preload("res://world/map/BuildingPlinthMesher.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG02_ID: String = "seg_02_bienhoa_daugay"; const SEG02B_ID: String = "seg_02b_tamhiep_daugiay"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const NEW_KM05_GLBS: PackedStringArray = [
	"hero_bot_trangbom_plaza", "hero_daugiay_roundabout_island", "hero_daugiay_qcvn_gantry", "hero_tram_dung_dau_giay",
]
const REST_ROUTE_POS: Vector3 = Vector3(7910.14, 38.0, -8818.53)
const REST_YAW_RAD: float = 0.245
const CONN_OUT_POS: Vector3 = Vector3(7840.203, 39.0, -8986.945)

var _passed: int = 0; var _failed: int = 0
var _toll_events: Array[Dictionary] = []

func _initialize() -> void: call_deferred("_run_suite")

func _on_toll_paid(station_id: String, fee_vnd: int) -> void:
	_toll_events.append({"station_id": station_id, "fee_vnd": fee_vnd})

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
		if int(st.get("loaded_sectors", 0)) >= 1 and int(st.get("pending_sector_loads", 0)) == 0:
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


func _run_check_1_manifest(dc: Node, seg2b: Dictionary) -> void:
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var rg_len: float = rg.get_route_total_length(); var total_len: float = float(detail.get("total_length_m", 0.0))
	var dist_km: float = float(meta.get("distance_km", 0.0)); var disp: String = str(meta.get("display_name", ""))
	var bot_flag: bool = bool(meta.get("has_toll_bot", false)); var no_dup_km: bool = not disp.contains("km)")
	var secs_ok: bool = rg.get_sector_ids().size() >= 3 and rg.get_sector_ids().has(SEG02B_ID)

	var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_dg: Dictionary = zones.get("nga_tu_dau_giay", {}) as Dictionary
	var z_dg_ok: bool = (
		not z_dg.is_empty() and bool(z_dg.get("selectable", false)) and str(z_dg.get("sector_id", "")) == SEG02B_ID
		and zones.has("bot_trang_bom") and zones.has("tram_dung_dau_giay") and zones.has("ql20_dau_giay")
		and not str(z_dg.get("label_vi", "")).strip_edges().is_empty()
		and not str(z_dg.get("label_en", "")).strip_edges().is_empty()
	)

	var se_all: Dictionary = seg2b.get("survey_evidence", {}) as Dictionary
	var se3: Dictionary = se_all.get("km03", {}) as Dictionary; var se4: Dictionary = se_all.get("km04", {}) as Dictionary
	var se5: Dictionary = se_all.get("km05", {}) as Dictionary
	var sha5: Dictionary = {}
	for it: Variant in (se5.get("streetview_sha256_samples", []) as Array):
		if it is Dictionary and str((it as Dictionary).get("sha256", "")).length() == 64:
			sha5[str((it as Dictionary)["sha256"])] = true
	var vl5: Dictionary = se5.get("vertical_profile_lock", {}) as Dictionary
	var sv_ok: bool = (
		(se3.get("streetview_sha256_samples", []) as Array).size() >= 16 and (se4.get("streetview_sha256_samples", []) as Array).size() >= 16
		and sha5.size() >= 16 and int(se5.get("streetview_stops", 0)) == 15 and int(se5.get("streetview_captures", 0)) == 36
		and int(se5.get("side_road_captures", 0)) == 10 and bool(se5.get("dual_flank_verified", false))
		and vl5.has("max_join_dy_m") and absf(float(vl5.get("max_join_dy_m", 9.0))) <= 0.001
	)

	var edges: Array = (seg2b.get("road_graph", {}) as Dictionary).get("edges", []) as Array
	var old_ta_gone: bool = true; var p_km4_end: Vector3 = Vector3.ZERO; var p_km5_start: Vector3 = Vector3.ZERO
	for ev: Variant in edges:
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var eid: String = str(ed.get("id", ""))
		if eid == "km04_seg02b_turnaround_loop": old_ta_gone = false
		elif eid == "ml_ql1a_km04_north":
			var cps4: Array = ed.get("control_points", []) as Array
			if not cps4.is_empty(): p_km4_end = _vec3_from_arr(cps4[cps4.size() - 1])
		elif eid == "ml_ql1a_km05_bot":
			var cps5: Array = ed.get("control_points", []) as Array
			if not cps5.is_empty(): p_km5_start = _vec3_from_arr(cps5[0])
	var join_d: float = p_km4_end.distance_to(p_km5_start)

	var c_out: Dictionary = seg2b.get("connector_out", {}) as Dictionary
	var out_pos: Vector3 = _vec3_from_arr(c_out.get("pos", []))
	var conn_ok: bool = (
		old_ta_gone and join_d <= 0.01 and str(c_out.get("node_id", "")) == "n_ml_13000"
		and out_pos.distance_to(CONN_OUT_POS) <= 0.05 and absf(float(c_out.get("yaw_rad", 0.0)) - 0.245) <= 0.005
	)

	var has_br_dg: bool = false
	for bv: Variant in (seg2b.get("bridge_spans", []) as Array):
		if bv is Dictionary and str((bv as Dictionary).get("id", "")) == "bridge_cau_vuot_dau_giay" and int((bv as Dictionary).get("span_count", 0)) == 5:
			has_br_dg = true
	var hzs: Array = seg2b.get("horizon_25d_ribbons", []) as Array; var hz_ok: bool = hzs.size() >= 6
	for hv: Variant in hzs:
		if not (hv is Dictionary) or float((hv as Dictionary).get("haze_factor", 0.0)) < 0.55: hz_ok = false
	var plinth_ok: bool = _Plinth._should_skip_kind("hero_bot_trangbom_plaza") and (not _Plinth._should_skip_kind("hero_bienhoa_plaza_wing"))
	var rev62_ok: bool = (
		(seg2b.get("city_blocks", []) as Array).is_empty() and (seg2b.get("treeline_curtains", []) as Array).is_empty()
		and bool((seg2b.get("verge_clutter", {}) as Dictionary).get("enabled", false)) and hz_ok and has_br_dg and plinth_ok
	)
	rg.clear()

	_check(
		"Check 1: >=13.00 km manifest (>=8 selectable incl. nga_tu_dau_giay, has_toll_bot=true), flush n_ml_11250->n_ml_13000, survey[km03..05], plinth guard & Rev 6.2",
		rg_ok and total_len >= 12990.0 and rg_len >= 12990.0 and dist_km >= 12.99 and bot_flag and no_dup_km and secs_ok and sel_cnt >= 8 and z_dg_ok and sv_ok and conn_ok and rev62_ok,
		"rg=%s len=%.1f/%.1f km=%.2f bot=%s dup=%s sel=%d dg=%s sv=%s(s5=%d) conn=%s(old=%s,jd=%.4f) r62=%s(br=%s,hz=%d,pl=%s)" % [
			str(rg_ok), total_len, rg_len, dist_km, str(bot_flag), str(no_dup_km), sel_cnt, str(z_dg_ok),
			str(sv_ok), sha5.size(), str(conn_ok), str(old_ta_gone), join_d, str(rev62_ok), str(has_br_dg), hzs.size(), str(plinth_ok),
		]
	)


func _audit_km05_catalog_glbs() -> Array:
	var missing: Array[String] = []; var bad_load: Array[String] = []
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	for k: String in NEW_KM05_GLBS:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p): missing.append(k); continue
		var res: Resource = ResourceLoader.load(p)
		if not (res is PackedScene): bad_load.append(k); continue
		var inst: Node = (res as PackedScene).instantiate()
		var sc: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if sc <= 0: bad_load.append(k)
	return [cat_map.size() >= 184 and missing.is_empty() and bad_load.is_empty(), missing, bad_load]


static func _sweep_km05_dem_pokes(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted, origin_off: Vector3) -> Array:
	var pokes: int = 0; var hits: Array[String] = []
	var s_ml: float = 11250.0
	while s_ml <= 13000.5:
		var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 13000.0)) as Dictionary
		var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = sp["right"] as Vector3
		var top_h: float = 3.5 if (s_ml >= 12460.0 and s_ml <= 12550.0) else 8.0
		for lat: float in [-4.5, 4.5]:
			var pt: Vector3 = p + r * lat
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + top_h, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
				pokes += 1
				if hits.size() < 6: hits.append("ml(s=%.0f,dy=%.2f)" % [s_ml, (rh["position"] as Vector3).y - pt.y])
		s_ml += 25.0
	for eid: String in [
		"sr_daugiay_ring_nw", "sr_daugiay_flyover_w_ramp", "sr_daugiay_ql1a_east",
		"sr_daugiay_slip_e", "sr_daugiay_dt769_south", "sr_daugiay_rest_apron", "km05_seg02b_turnaround_loop",
	]:
		var lm: float = float(rg.call("get_edge_length", eid))
		if lm <= 1.0: continue
		var es: float = 0.0; var top_h: float = 3.5 if eid == "sr_daugiay_ring_nw" else 8.0
		while es <= lm + 0.5:
			var pt: Vector3 = ((rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3) - origin_off
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + top_h, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
				pokes += 1
				if hits.size() < 6: hits.append("%s(es=%.0f,dy=%.2f)" % [eid, es, (rh["position"] as Vector3).y - pt.y])
			es += 20.0
	return [pokes, hits]


func _check_km05_clearances(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted, origin_off: Vector3) -> Array:
	var issues: Array[String] = []
	var mask_all: int = _GC.LAYER_STATIC_PROPS | _GC.LAYER_ROAD_TERRAIN
	# 1. Under Cau Vuot QL.1A at BOTH East (ml_daugiay_ring_main end) & West (sr_daugiay_ring_nw mid): >=5.15m clear, 0 piers!
	var r_e: Vector3 = ((rg.call("sample_edge_frame", "ml_daugiay_ring_main", float(rg.call("get_edge_length", "ml_daugiay_ring_main"))) as Dictionary)["pos"] as Vector3) - origin_off
	if not _raycast_mask(space, r_e + Vector3(0.0, 0.40, 0.0), r_e + Vector3(0.0, 5.15, 0.0), mask_all).is_empty():
		issues.append("under_dg_flyover_east_low")
	var r_w: Vector3 = ((rg.call("sample_edge_frame", "sr_daugiay_ring_nw", float(rg.call("get_edge_length", "sr_daugiay_ring_nw")) * 0.65) as Dictionary)["pos"] as Vector3) - origin_off
	if not _raycast_mask(space, r_w + Vector3(0.0, 0.40, 0.0), r_w + Vector3(0.0, 5.15, 0.0), mask_all).is_empty():
		issues.append("under_dg_flyover_west_low")
	# 2. hero_bot_trangbom_plaza ETC Lanes 1 (+2.85m) & 2 (+8.55m): >=5.55m clear (ignoring LAYER_TOLL_AND_GATE arm)
	var sp_b: Dictionary = ws.call("get_spline_sample_at_s", 11810.0) as Dictionary
	var bp: Vector3 = sp_b["pos"] as Vector3; var br: Vector3 = sp_b["right"] as Vector3
	for lat_b: float in [2.85, 8.55]:
		var lp: Vector3 = bp + br * lat_b
		if not _raycast_mask(space, lp + Vector3(0.0, 0.40, 0.0), lp + Vector3(0.0, 5.55, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
			issues.append("bot_lane_blocked(lat=%.2f)" % lat_b)
	# 3. hero_daugiay_qcvn_gantry (s=12180m, +/-5.0m): >=6.35m clear
	var sp_g: Dictionary = ws.call("get_spline_sample_at_s", 12180.0) as Dictionary
	var gp: Vector3 = sp_g["pos"] as Vector3; var gr: Vector3 = sp_g["right"] as Vector3
	for lat_g: float in [-5.0, 5.0]:
		var lp: Vector3 = gp + gr * lat_g
		if not _raycast_mask(space, lp + Vector3(0.0, 0.40, 0.0), lp + Vector3(0.0, 6.35, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
			issues.append("dg_gantry_hit(lat=%.1f)" % lat_g)
	# 4. hero_tram_dung_dau_giay shaded coach bay: >=5.30m clear
	var rest_w: Vector3 = REST_ROUTE_POS - origin_off
	if not _raycast_mask(space, rest_w + Vector3(0.0, 0.40, 0.0), rest_w + Vector3(0.0, 5.30, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
		issues.append("rest_canopy_hit")
	return [issues.is_empty(), issues]


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [29/29]: seg_02b_tamhiep_daugiay Km 05 -> BOT Trang Bom & Nga Tu Dau Giay (13.00 km) ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog")
	var eb: Node = root.get_node_or_null("EventBus")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	_run_check_1_manifest(dc, _load_json(SEG02B_JSON))

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "nga_tu_dau_giay", "time_preset": _GC.TimePreset.DAY, "wet": false})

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

	# CHECK 2: 2-Level Nga Tu Dau Giay (dy>=5.15m, 0 pier block), BOT/Gantry/Rest Clearances & 0 DEM Pokes
	var c2_ok: bool = false; var c2_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and rg != null:
		var stream_ok: bool = loaded_ids.size() == 1 and loaded_ids.has(SEG02B_ID) and not loaded_ids.has(SEG02_ID) and not loaded_ids.has("seg_01_tphcm_bxmd")
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var clr_res: Array = _check_km05_clearances(space, ws, rg, origin_off)
		var poke_res: Array = _sweep_km05_dem_pokes(space, ws, rg, origin_off)
		var pokes: int = int(poke_res[0])

		var xf_fly: Transform3D = _make_frame_xf(rg.call("sample_edge_frame", "br_daugiay_ql1a_flyover", float(rg.call("get_edge_length", "br_daugiay_ql1a_flyover")) * 0.50) as Dictionary, origin_off, 2.5)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_fly, 16)
		var g_fly: int = _grounded_count(phys); var y_fly: float = phys.global_position.y; var hp_fly: float = float(phys.call("get_integrity_ratio"))

		var xf_ring: Transform3D = _make_frame_xf(rg.call("sample_edge_frame", "ml_daugiay_ring_main", float(rg.call("get_edge_length", "ml_daugiay_ring_main")) * 0.90) as Dictionary, origin_off, 0.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_ring, 16)
		var g_rg: int = _grounded_count(phys); var y_rg: float = phys.global_position.y; var hp_rg: float = float(phys.call("get_integrity_ratio"))

		var xf_rnw: Transform3D = _make_frame_xf(rg.call("sample_edge_frame", "sr_daugiay_ring_nw", float(rg.call("get_edge_length", "sr_daugiay_ring_nw")) * 0.55) as Dictionary, origin_off, 0.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_rnw, 16)
		var g_nw: int = _grounded_count(phys); var hp_nw: float = float(phys.call("get_integrity_ratio"))

		var dy_2lvl: float = y_fly - y_rg
		c2_ok = stream_ok and bool(clr_res[0]) and pokes == 0 and g_fly == 4 and g_rg == 4 and g_nw == 4 and hp_fly >= 0.999 and hp_rg >= 0.999 and hp_nw >= 0.999 and dy_2lvl >= 5.5
		c2_diag = "stream=%s clr=%s(%s) pokes=%d%s fly=(g=%d,y=%.2f) ring=(g=%d,y=%.2f,dy=%.2f) rnw=(g=%d,hp=%.2f)" % [
			str(stream_ok), str(clr_res[0]), str(clr_res[1]), pokes, str(poke_res[1]), g_fly, y_fly, g_rg, y_rg, dy_2lvl, g_nw, hp_nw,
		]
	_check("Check 2: 2-level Nga Tu Dau Giay (dy>=5.5m, >=5.15m headroom, 0 pier block), BOT/Gantry/Rest clear & 0 DEM pokes", c2_ok, c2_diag)

	# CHECK 3: LIVE Multi-Lane BOT Trang Bom ETC (arm>=70deg, 45,000 VND) + LIVE RestBayTrigger (+6h) + Speed Parity
	var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and env_l != null and rg != null and fic != null:
		_toll_events.clear()
		if eb != null and eb.has_signal("toll_paid") and not eb.toll_paid.is_connected(_on_toll_paid):
			eb.toll_paid.connect(_on_toll_paid)
		var bot_t1: RefCounted = fic.call("get_trigger_by_id", "bot_trang_bom_etc_1") as RefCounted
		var bot_t2: RefCounted = fic.call("get_trigger_by_id", "bot_trang_bom_etc_2") as RefCounted
		var xf_bot: Transform3D = ws.call("get_clear_lane_transform", 11805.0, 2.85) as Transform3D
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_bot, 14)
		for _bt: int in range(55):
			fic.call("step_interaction", 0.02); await physics_frame
		var arm_deg: float = float(bot_t1.call("get_arm_angle_deg")) if bot_t1 != null else 0.0
		var toll_ok: bool = (
			bot_t1 != null and bot_t2 != null and arm_deg >= 70.0 and _toll_events.size() >= 1
			and str(_toll_events[0].get("station_id", "")) == "bot_trang_bom_ql1a"
			and int(_toll_events[0].get("fee_vnd", 0)) == 45000
		)
		if eb != null and eb.has_signal("toll_paid") and eb.toll_paid.is_connected(_on_toll_paid):
			eb.toll_paid.disconnect(_on_toll_paid)

		# LIVE RestBayTrigger (rest_dau_giay -> +6.0h day/night advance!)
		var h_before: float = float(env_l.call("get_current_hour_24"))
		var rest_xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_YAW_RAD), (REST_ROUTE_POS - origin_off) + Vector3(0.0, 0.28, 0.0))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, rest_xf, 18)
		fic.call("step_interaction", 0.016)
		var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var r_gw: int = _grounded_count(phys); var r_lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var r_avail: bool = str(r_info.get("trigger_id", "")) == "rest_dau_giay" and str(r_info.get("kind", "")) == "rest" and bool(r_info.get("can_trigger", false))
		var r_exec: bool = bool(fic.call("execute_active_interact"))
		var h_after: float = float(env_l.call("get_current_hour_24"))
		var dh: float = fposmod(h_after - h_before, 24.0)
		var rest_ok: bool = r_gw == 4 and absf(r_lim - 20.0) <= 0.5 and r_avail and r_exec and absf(dh - 6.0) <= 0.15

		# Speed Parity & Active Frontier Turnaround Trigger
		var tot_len3: float = float(ws.call("get_route_total_length"))
		var ta_edge3: String = "km01_seg05_turnaround_loop" if tot_len3 > 24000.0 else ("km03_seg04_turnaround_loop" if tot_len3 > 22000.0 else ("km02_seg04_turnaround_loop" if tot_len3 > 20000.0 else ("km01_seg04_turnaround_loop" if tot_len3 > 18500.0 else ("km03_seg03_turnaround_loop" if tot_len3 > 17000.0 else ("km02_seg03_turnaround_loop" if tot_len3 > 15000.0 else ("km01_seg03_turnaround_loop" if tot_len3 > 13500.0 else "km05_seg02b_turnaround_loop"))))))
		var ta_exp3: String = "turnaround_seg05_km01" if tot_len3 > 24000.0 else ("turnaround_seg04_km03" if tot_len3 > 22000.0 else ("turnaround_seg04_km02" if tot_len3 > 20000.0 else ("turnaround_seg04_km01" if tot_len3 > 18500.0 else ("turnaround_seg03_km03" if tot_len3 > 17000.0 else ("turnaround_seg03_km02" if tot_len3 > 15000.0 else ("turnaround_seg03_km01" if tot_len3 > 13500.0 else "turnaround_seg02b_km05"))))))
		var spd_probes: Array = [
			["flyover", "br_daugiay_ql1a_flyover", 0.50, 2.5, 60.0],
			["ring", "ml_daugiay_ring_main", 0.50, 0.0, 30.0],
			["ql1a_e", "sr_daugiay_ql1a_east", 0.65, 0.0, 40.0],
			["dt769", "sr_daugiay_dt769_south", 0.55, 0.0, 40.0],
			["turnaround", ta_edge3, 0.50, 0.0, 25.0],
		]
		var sp_ok: bool = true; var bad_sp: Array[String] = []; var ta_id: String = ""
		for pr: Array in spd_probes:
			var pr_eid: String = str(pr[1])
			var pr_smp: Dictionary = rg.call("sample_edge_frame", pr_eid, float(rg.call("get_edge_length", pr_eid)) * float(pr[2])) as Dictionary
			var cur_off: Vector3 = ws.call("get_route_world_offset") as Vector3
			var pr_xf: Transform3D = _make_frame_xf(pr_smp, cur_off, float(pr[3]))
			if str(pr[0]) == "turnaround" and tot_len3 > 13500.0:
				ws.call("update_focus_position", pr_xf.origin, true)
				await _wait_sectors_loaded(ws, 8000)
				for _wt3: int in range(6): await process_frame
				cur_off = ws.call("get_route_world_offset") as Vector3
				pr_xf = _make_frame_xf(pr_smp, cur_off, float(pr[3]))
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, pr_xf, 14)
			var gw: int = _grounded_count(phys); var lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
			if str(pr[0]) == "turnaround":
				fic.call("step_interaction", 0.016)
				ta_id = str((fic.call("get_active_trigger_info") as Dictionary).get("trigger_id", ""))
			if gw != 4 or absf(lim - float(pr[4])) > 0.5:
				sp_ok = false; bad_sp.append("%s(g=%d,lim=%.0f!=%.0f)" % [str(pr[0]), gw, lim, float(pr[4])])

		c3_ok = toll_ok and rest_ok and sp_ok and ta_id == ta_exp3
		c3_diag = "toll=%s(arm=%.1f,ev=%s) rest=%s(dh=%.2f,av=%s,ex=%s) sp=%s%s ta=%s(exp=%s)" % [
			str(toll_ok), arm_deg, str(_toll_events), str(rest_ok), dh, str(r_avail), str(r_exec), str(sp_ok), str(bad_sp), ta_id, ta_exp3,
		]
	_check("Check 3: LIVE BOT Trang Bom ETC (arm>=70deg, 45k VND), LIVE RestBayTrigger (+6.0h), frontier turnaround & speed parity", c3_ok, c3_diag)

	# CHECK 4: Live Forward Mobile Vulkan Perf/Night Gate, +4 Stage 13 GLBs (184/184) & 0 Orphans
	var c4_perf_ok: bool = true; var night_ok: bool = false; var cap_ok: bool = true
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var mir_lights: int = -1
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null and rg != null:
		origin_off = ss.call("get_route_world_offset") as Vector3 if ss != null else origin_off
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var spots: Array = [
			["bot_approach", ws.call("get_clear_lane_transform", 11755.0, 2.85)],
			["gantry_dg", ws.call("get_clear_lane_transform", 12145.0, 2.85)],
			["flyover_dg", _make_frame_xf(rg.call("sample_edge_frame", "br_daugiay_ql1a_flyover", float(rg.call("get_edge_length", "br_daugiay_ql1a_flyover")) * 0.42) as Dictionary, origin_off, 2.5)],
			["roundabout_dg", _make_frame_xf(rg.call("sample_edge_frame", "ml_daugiay_ring_main", float(rg.call("get_edge_length", "ml_daugiay_ring_main")) * 0.45) as Dictionary, origin_off, 0.0)],
			["ql20_rubber", ws.call("get_clear_lane_transform", 12720.0, 4.5)],
			["rest_dau_giay", Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_YAW_RAD), (REST_ROUTE_POS - origin_off) + Vector3(0.0, 0.28, 0.0))],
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
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", sp_item[1] as Transform3D)
					ws.call("update_focus_position", phys.global_position, true)
					if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
					cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y)
					peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					if do_cap and (str(st_cfg[2]) == "day" or (str(st_cfg[2]) == "sunset" and sp_tag == "flyover_dg") or (str(st_cfg[2]) == "night" and (sp_tag == "bot_approach" or sp_tag == "rest_dau_giay"))):
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km05_%s_%s.png" % [sp_tag, str(st_cfg[2])])))
					if do_cap and str(st_cfg[2]) == "day" and (sp_tag == "bot_approach" or sp_tag == "roundabout_dg" or sp_tag == "rest_dau_giay"):
						cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P)
						cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
						for _c3: int in range(3): await process_frame
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km05_%s_3p_day.png" % sp_tag)))
						cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		if not is_headless:
			c4_perf_ok = peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 325000 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			print("  [INFO] Live Vulkan Km 05 6-spot Day/Sunset/Night: peak_DC=%d(<=305) peak_1P_Prims=%d(<=325k) peak_VRAM=%.1fMB(<=230) mirror_lights=%d" % [peak_dc, peak_prims, peak_vram_mb, mir_lights])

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

	var cat_res: Array = _audit_km05_catalog_glbs()
	for _tf2: int in range(2): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check(
		"Check 4: +4 Stage 13 GLBs (>=184), Live Vulkan perf/night lighting (DC<=305, Prims<=325k, VRAM<=230MB) & 0 orphans",
		bool(cat_res[0]) and c4_perf_ok and night_ok and cap_ok and orphan_delta == 0,
		"cat=%d miss=%s bad=%s headless=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(mir=%d) cap=%s orph=%d" % [
			_Catalog.get_asset_catalog().size(), str(cat_res[1]), str(cat_res[2]),
			str(is_headless), str(c4_perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), mir_lights, str(cap_ok), orphan_delta,
		]
	)
	print("=== BSVN SEG_02B KM05 DAU GIAY SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
