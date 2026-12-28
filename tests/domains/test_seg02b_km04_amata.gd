extends SceneTree

# Domain Regression & Live Vulkan Suite [28/28]: seg_02b_tamhiep_daugiay Km 04 -> Nga Tu Amata (11.25 km).
# Verifies v0.2.12 ADR-0008 Rev 6.2 manifest, +4 Stage 12 Hero GLBs (180/180), 2-level Cau Vuot &
# Nga Tu Amata clearances/pier-free crossroad, Cong KCN Amata gatehouse, Duong Dong Khoi boulevard,
# LIVE RepairBayTrigger (repair_ho_nai 0.50->1.00), Km 11.25 turnaround, Live Vulkan perf/night & 0 orphans.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG02_ID: String = "seg_02_bienhoa_daugay"; const SEG02B_ID: String = "seg_02b_tamhiep_daugiay"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const NEW_KM04_GLBS: PackedStringArray = [
	"hero_amata_kcn_gatehouse", "hero_amata_admin_tower", "hero_amata_qcvn_gantry", "hero_honai_garage_bay",
]
const GATE_ROUTE_POS: Vector3 = Vector3(6384.39, 29.0, -7623.12)
const GARA_ROUTE_POS: Vector3 = Vector3(6708.70, 28.0, -8027.84)
const GARA_YAW_RAD: float = -0.868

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
	var no_dup_km: bool = not disp.contains("km)")
	var secs_ok: bool = rg.get_sector_ids().size() == 3 and rg.get_sector_ids().has(SEG02B_ID)

	var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_am: Dictionary = zones.get("nga_tu_amata", {}) as Dictionary
	var z_am_ok: bool = (
		not z_am.is_empty() and bool(z_am.get("selectable", false))
		and str(z_am.get("sector_id", "")) == SEG02B_ID and absf(float(z_am.get("speed_limit_kmh", 0.0)) - 60.0) < 0.5
		and zones.has("gara_ho_nai") and zones.has("cua_ngo_ho_nai")
		and not str(z_am.get("label_vi", "")).strip_edges().is_empty()
		and not str(z_am.get("label_en", "")).strip_edges().is_empty()
	)

	var se_all: Dictionary = seg2b.get("survey_evidence", {}) as Dictionary
	var se3: Dictionary = se_all.get("km03", {}) as Dictionary; var se4: Dictionary = se_all.get("km04", {}) as Dictionary
	var sha4: Dictionary = {}
	for it: Variant in (se4.get("streetview_sha256_samples", []) as Array):
		if it is Dictionary and str((it as Dictionary).get("sha256", "")).length() == 64:
			sha4[str((it as Dictionary)["sha256"])] = true
	var vl4: Dictionary = se4.get("vertical_profile_lock", {}) as Dictionary
	var sv_ok: bool = (
		(se3.get("streetview_sha256_samples", []) as Array).size() >= 16 and sha4.size() >= 16
		and int(se4.get("streetview_stops", 0)) == 16 and int(se4.get("streetview_captures", 0)) == 62
		and int(se4.get("side_road_captures", 0)) == 24 and bool(se4.get("dual_flank_verified", false))
		and vl4.has("max_join_dy_m") and absf(float(vl4.get("max_join_dy_m", 9.0))) <= 0.001
	)

	var edges: Array = (seg2b.get("road_graph", {}) as Dictionary).get("edges", []) as Array
	var old_ta_gone: bool = true; var p_km3_end: Vector3 = Vector3.ZERO; var p_km4_start: Vector3 = Vector3.ZERO
	for ev: Variant in edges:
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var eid: String = str(ed.get("id", ""))
		if eid == "km03_seg02b_turnaround_loop": old_ta_gone = false
		elif eid == "ml_ql1a_km03_north":
			var cps3: Array = ed.get("control_points", []) as Array
			if not cps3.is_empty(): p_km3_end = _vec3_from_arr(cps3[cps3.size() - 1])
		elif eid == "ml_ql1a_km04_south":
			var cps4: Array = ed.get("control_points", []) as Array
			if not cps4.is_empty(): p_km4_start = _vec3_from_arr(cps4[0])
	var join_d: float = p_km3_end.distance_to(p_km4_start)

	var c_out: Dictionary = seg2b.get("connector_out", {}) as Dictionary
	var out_pos: Vector3 = _vec3_from_arr(c_out.get("pos", []))
	var out_nid: String = str(c_out.get("node_id", ""))
	var conn_ok: bool = (
		old_ta_gone and join_d <= 0.01
		and (
			(out_nid == "n_ml_11250" and out_pos.distance_to(Vector3(6801.66, 27.0, -8142.425)) <= 0.05 and absf(float(c_out.get("yaw_rad", 0.0)) - (-0.8689)) <= 0.005)
			or (out_nid == "n_ml_13000" and float(c_out.get("s_m", 0.0)) >= 12990.0)
		)
	)

	var has_br_amata: bool = false
	for bv: Variant in (seg2b.get("bridge_spans", []) as Array):
		if bv is Dictionary and str((bv as Dictionary).get("id", "")) == "bridge_cau_vuot_amata" and int((bv as Dictionary).get("span_count", 0)) == 5:
			has_br_amata = true
	var mse_ok: bool = (seg2b.get("retaining_walls", []) as Array).size() >= 4
	var hzs: Array = seg2b.get("horizon_25d_ribbons", []) as Array; var hz_ok: bool = hzs.size() >= 3
	for hv: Variant in hzs:
		if not (hv is Dictionary) or float((hv as Dictionary).get("haze_factor", 0.0)) < 0.55: hz_ok = false
	var rev62_ok: bool = (
		(seg2b.get("city_blocks", []) as Array).is_empty() and (seg2b.get("treeline_curtains", []) as Array).is_empty()
		and bool((seg2b.get("verge_clutter", {}) as Dictionary).get("enabled", false)) and hz_ok and has_br_amata and mse_ok
	)
	rg.clear()

	_check(
		"Check 1: >=11.25 km manifest (>=7 selectable incl. nga_tu_amata, no dup km), flush n_ml_9650->n_ml_11250+, survey[km03+km04], bridge/MSE & Rev 6.2",
		rg_ok and total_len >= 11240.0 and rg_len >= 11240.0 and dist_km >= 11.24 and no_dup_km and secs_ok and sel_cnt >= 7 and z_am_ok and sv_ok and conn_ok and rev62_ok,
		"rg=%s len=%.1f/%.1f km=%.2f dup=%s sel=%d am=%s sv=%s(s4=%d) conn=%s(old=%s,jd=%.4f) r62=%s(br=%s,mse=%s)" % [
			str(rg_ok), total_len, rg_len, dist_km, str(no_dup_km), sel_cnt, str(z_am_ok),
			str(sv_ok), sha4.size(), str(conn_ok), str(old_ta_gone), join_d, str(rev62_ok), str(has_br_amata), str(mse_ok),
		]
	)


func _audit_km04_catalog_glbs() -> Array:
	var missing: Array[String] = []; var bad_load: Array[String] = []
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	for k: String in NEW_KM04_GLBS:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p): missing.append(k); continue
		var res: Resource = ResourceLoader.load(p)
		if not (res is PackedScene): bad_load.append(k); continue
		var inst: Node = (res as PackedScene).instantiate()
		var sc: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if sc <= 0: bad_load.append(k)
	return [cat_map.size() >= 180 and missing.is_empty() and bad_load.is_empty(), missing, bad_load]


static func _sweep_km04_dem_pokes(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted, origin_off: Vector3) -> Array:
	var pokes: int = 0; var hits: Array[String] = []
	var s_ml: float = 9650.0
	while s_ml <= 11250.5:
		if s_ml < 10248.0 or s_ml > 10895.0:
			var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 11250.0)) as Dictionary
			var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = sp["right"] as Vector3
			for lat: float in [-5.5, 5.5]:
				var pt: Vector3 = p + r * lat
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
					pokes += 1
					if hits.size() < 6: hits.append("ml(s=%.0f,dy=%.2f)" % [s_ml, (rh["position"] as Vector3).y - pt.y])
		s_ml += 25.0
	for eid: String in [
		"sr_amata_frontage_w", "sr_amata_frontage_e", "sr_amata_crossroad",
		"sr_duong_dong_khoi_nw", "sr_cong_kcn_amata_se", "sr_honai_garage_apron", "km04_seg02b_turnaround_loop",
	]:
		var lm: float = float(rg.call("get_edge_length", eid))
		if lm <= 1.0: continue
		var es: float = 0.0; var top_h: float = 3.5 if eid == "sr_amata_crossroad" else 8.0
		while es <= lm + 0.5:
			var pt: Vector3 = ((rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3) - origin_off
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + top_h, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
				pokes += 1
				if hits.size() < 6: hits.append("%s(es=%.0f,dy=%.2f)" % [eid, es, (rh["position"] as Vector3).y - pt.y])
			es += 20.0
	return [pokes, hits]


func _check_km04_clearances(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted, origin_off: Vector3) -> Array:
	var issues: Array[String] = []
	var mask_all: int = _GC.LAYER_STATIC_PROPS | _GC.LAYER_ROAD_TERRAIN
	# 1. Under Cau Vuot Nga Tu Amata along sr_amata_crossroad: >=5.0m headroom & 0 pier collision
	var clen: float = float(rg.call("get_edge_length", "sr_amata_crossroad"))
	for t_v: float in [0.20, 0.50, 0.80]:
		var cp: Vector3 = ((rg.call("sample_edge_frame", "sr_amata_crossroad", clen * t_v) as Dictionary)["pos"] as Vector3) - origin_off
		if not _raycast_mask(space, cp + Vector3(0.0, 0.40, 0.0), cp + Vector3(0.0, 5.00, 0.0), mask_all).is_empty():
			issues.append("under_amata_low(t=%.2f)" % t_v)
	# 2. hero_amata_qcvn_gantry (s=10165m, +/-5.0m): >=6.30m clear
	var sp_g: Dictionary = ws.call("get_spline_sample_at_s", 10165.0) as Dictionary
	var gp: Vector3 = sp_g["pos"] as Vector3; var gr: Vector3 = sp_g["right"] as Vector3
	for lat_g: float in [-5.0, 5.0]:
		var lp: Vector3 = gp + gr * lat_g
		if not _raycast_mask(space, lp + Vector3(0.0, 0.40, 0.0), lp + Vector3(0.0, 6.30, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
			issues.append("amata_gantry_hit(lat=%.1f)" % lat_g)
	# 3. hero_amata_kcn_gatehouse (>=5.45m clear) & hero_honai_garage_bay (>=5.25m clear)
	var gate_w: Vector3 = GATE_ROUTE_POS - origin_off
	if not _raycast_mask(space, gate_w + Vector3(0.0, 0.40, 0.0), gate_w + Vector3(0.0, 5.45, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
		issues.append("kcn_gatehouse_hit")
	var gara_w: Vector3 = GARA_ROUTE_POS - origin_off
	if not _raycast_mask(space, gara_w + Vector3(0.0, 0.40, 0.0), gara_w + Vector3(0.0, 5.25, 0.0), _GC.LAYER_STATIC_PROPS).is_empty():
		issues.append("honai_garage_hit")
	return [issues.is_empty(), issues]


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [28/28]: seg_02b_tamhiep_daugiay Km 04 -> Nga Tu Amata (11.25 km) ===")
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

	_run_check_1_manifest(dc, _load_json(SEG02B_JSON))

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "nga_tu_amata", "time_preset": _GC.TimePreset.DAY, "wet": false})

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

	# CHECK 2: 2-Level Cau Vuot Amata Clearances, Pier-Free Crossroad, Gatehouse, Gantry & 0 DEM Pokes
	var c2_ok: bool = false; var c2_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and rg != null:
		var stream_ok: bool = loaded_ids.size() == 1 and loaded_ids.has(SEG02B_ID) and not loaded_ids.has(SEG02_ID) and not loaded_ids.has("seg_01_tphcm_bxmd")
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var clr_res: Array = _check_km04_clearances(space, ws, rg, origin_off)
		var poke_res: Array = _sweep_km04_dem_pokes(space, ws, rg, origin_off)
		var pokes: int = int(poke_res[0])

		var xf_fly: Transform3D = _make_frame_xf(rg.call("sample_edge_frame", "ml_ql1a_km04_amata_flyover", float(rg.call("get_edge_length", "ml_ql1a_km04_amata_flyover")) * 0.50) as Dictionary, origin_off, 3.8)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_fly, 16)
		var g_fly: int = _grounded_count(phys); var y_fly: float = phys.global_position.y; var hp_fly: float = float(phys.call("get_integrity_ratio"))

		var xf_cross: Transform3D = _make_frame_xf(rg.call("sample_edge_frame", "sr_amata_crossroad", float(rg.call("get_edge_length", "sr_amata_crossroad")) * 0.50) as Dictionary, origin_off, 0.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_cross, 16)
		var g_cr: int = _grounded_count(phys); var y_cr: float = phys.global_position.y; var hp_cr: float = float(phys.call("get_integrity_ratio"))

		var xf_gate: Transform3D = _make_frame_xf(rg.call("sample_edge_frame", "sr_cong_kcn_amata_se", 48.0) as Dictionary, origin_off, 0.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_gate, 16)
		var g_gt: int = _grounded_count(phys); var hp_gt: float = float(phys.call("get_integrity_ratio"))

		var dy_2lvl: float = y_fly - y_cr
		c2_ok = stream_ok and bool(clr_res[0]) and pokes == 0 and g_fly == 4 and g_cr == 4 and g_gt == 4 and hp_fly >= 0.999 and hp_cr >= 0.999 and hp_gt >= 0.999 and dy_2lvl >= 5.5
		c2_diag = "stream=%s clr=%s(%s) pokes=%d%s fly=(g=%d,y=%.2f) cross=(g=%d,y=%.2f,dy=%.2f) gate=(g=%d,hp=%.2f)" % [
			str(stream_ok), str(clr_res[0]), str(clr_res[1]), pokes, str(poke_res[1]), g_fly, y_fly, g_cr, y_cr, dy_2lvl, g_gt, hp_gt,
		]
	_check("Check 2: 2-level Cau Vuot Amata (dy>=5.5m, >=5.0m headroom, 0 pier block), KCN gatehouse, gantry & 0 DEM pokes", c2_ok, c2_diag)

	# CHECK 3: LIVE RepairBayTrigger (repair_ho_nai 0.50->1.00), Turnaround & HUD Speed Parity (60/40/20/25)
	var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and rg != null and fic != null:
		var spd_probes: Array = [
			["flyover", _make_frame_xf(rg.call("sample_edge_frame", "ml_ql1a_km04_amata_flyover", float(rg.call("get_edge_length", "ml_ql1a_km04_amata_flyover")) * 0.50) as Dictionary, origin_off, 3.8), 60.0],
			["frontage_e", _make_frame_xf(rg.call("sample_edge_frame", "sr_amata_frontage_e", float(rg.call("get_edge_length", "sr_amata_frontage_e")) * 0.25) as Dictionary, origin_off, 0.0), 40.0],
			["dong_khoi", _make_frame_xf(rg.call("sample_edge_frame", "sr_duong_dong_khoi_nw", float(rg.call("get_edge_length", "sr_duong_dong_khoi_nw")) * 0.50) as Dictionary, origin_off, 0.0), 40.0],
			["kcn_amata", _make_frame_xf(rg.call("sample_edge_frame", "sr_cong_kcn_amata_se", float(rg.call("get_edge_length", "sr_cong_kcn_amata_se")) * 0.65) as Dictionary, origin_off, 0.0), 40.0],
		]
		var has_km04_ta: bool = float(rg.call("get_edge_length", "km04_seg02b_turnaround_loop")) > 1.0
		if has_km04_ta:
			spd_probes.append(["turnaround", _make_frame_xf(rg.call("sample_edge_frame", "km04_seg02b_turnaround_loop", float(rg.call("get_edge_length", "km04_seg02b_turnaround_loop")) * 0.50) as Dictionary, origin_off, 0.0), 25.0])
		var sp_ok: bool = true; var bad_sp: Array[String] = []; var ta_id: String = "retired_by_km05"
		for pr: Array in spd_probes:
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, pr[1] as Transform3D, 14)
			var gw: int = _grounded_count(phys); var lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
			if str(pr[0]) == "turnaround":
				fic.call("step_interaction", 0.016)
				ta_id = str((fic.call("get_active_trigger_info") as Dictionary).get("trigger_id", ""))
			if gw != 4 or absf(lim - float(pr[2])) > 0.5:
				sp_ok = false; bad_sp.append("%s(g=%d,lim=%.0f!=%.0f)" % [str(pr[0]), gw, lim, float(pr[2])])

		# LIVE RepairBayTrigger (repair_ho_nai): damage to 0.50 -> park inside Gara Sua Xe Ho Nai -> repair to 1.00!
		bus_ctrl.call("apply_emergency_service", 1.0, 0.50)
		var gara_xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, GARA_YAW_RAD), (GARA_ROUTE_POS - origin_off) + Vector3(0.0, 0.28, 0.0))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, gara_xf, 18)
		fic.call("step_interaction", 0.016)
		var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var r_gw: int = _grounded_count(phys); var r_lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var r_avail: bool = str(r_info.get("trigger_id", "")) == "repair_ho_nai" and str(r_info.get("kind", "")) == "repair" and bool(r_info.get("can_trigger", false))
		var r_exec: bool = bool(fic.call("execute_active_interact"))
		var hp_after: float = float(phys.call("get_integrity_ratio"))
		var rep_ok: bool = r_gw == 4 and absf(r_lim - 20.0) <= 0.5 and r_avail and r_exec and hp_after >= 0.999

		c3_ok = sp_ok and ((not has_km04_ta) or ta_id == "turnaround_seg02b_km04") and rep_ok
		c3_diag = "sp=%s%s ta=%s rep=%s(g=%d,lim=%.0f,av=%s,ex=%s,hp=%.2f)" % [
			str(sp_ok), str(bad_sp), ta_id, str(rep_ok), r_gw, r_lim, str(r_avail), str(r_exec), hp_after,
		]
	_check("Check 3: LIVE RepairBayTrigger (repair_ho_nai 0.50->1.00), Km 11.25 turnaround & HUD speed parity (60/40/20/25)", c3_ok, c3_diag)

	# CHECK 4: Live Forward Mobile Vulkan Perf/Night Gate, +4 Stage 12 GLBs (180/180) & 0 Orphans
	var c4_perf_ok: bool = true; var night_ok: bool = false; var cap_ok: bool = true
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var mir_lights: int = -1
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null and rg != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var spots: Array = [
			["gantry_10150", ws.call("get_clear_lane_transform", 10150.0, 4.5)],
			["flyover_10582", _make_frame_xf(rg.call("sample_edge_frame", "ml_ql1a_km04_amata_flyover", float(rg.call("get_edge_length", "ml_ql1a_km04_amata_flyover")) * 0.50) as Dictionary, origin_off, 3.8)],
			["under_amata", _make_frame_xf(rg.call("sample_edge_frame", "sr_amata_crossroad", float(rg.call("get_edge_length", "sr_amata_crossroad")) * 0.50) as Dictionary, origin_off, 0.0)],
			["kcn_gate", _make_frame_xf(rg.call("sample_edge_frame", "sr_cong_kcn_amata_se", 32.0) as Dictionary, origin_off, 0.0)],
			["dong_khoi", _make_frame_xf(rg.call("sample_edge_frame", "sr_duong_dong_khoi_nw", 48.0) as Dictionary, origin_off, 0.0)],
			["honai_garage", Transform3D(Basis.IDENTITY.rotated(Vector3.UP, GARA_YAW_RAD), (GARA_ROUTE_POS - origin_off) + Vector3(0.0, 0.28, 0.0))],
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
					if do_cap and (str(st_cfg[2]) == "day" or (str(st_cfg[2]) == "sunset" and sp_tag == "flyover_10582") or (str(st_cfg[2]) == "night" and (sp_tag == "kcn_gate" or sp_tag == "honai_garage"))):
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km04_%s_%s.png" % [sp_tag, str(st_cfg[2])])))
					if do_cap and str(st_cfg[2]) == "day" and (sp_tag == "flyover_10582" or sp_tag == "kcn_gate" or sp_tag == "honai_garage"):
						cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P)
						cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
						for _c3: int in range(3): await process_frame
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("km04_%s_3p_day.png" % sp_tag)))
						cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		if not is_headless:
			c4_perf_ok = peak_dc > 0 and peak_dc <= 290 and peak_prims > 0 and peak_prims <= 310000 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			print("  [INFO] Live Vulkan Km 04 6-spot Day/Sunset/Night: peak_DC=%d(<=290) peak_1P_Prims=%d(<=310k) peak_VRAM=%.1fMB(<=230) mirror_lights=%d" % [peak_dc, peak_prims, peak_vram_mb, mir_lights])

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

	var cat_res: Array = _audit_km04_catalog_glbs()
	for _tf2: int in range(2): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check(
		"Check 4: +4 Stage 12 GLBs (180/180), Live Vulkan perf/night lighting (DC<=290, Prims<=310k, VRAM<=230MB) & 0 orphans",
		bool(cat_res[0]) and c4_perf_ok and night_ok and cap_ok and orphan_delta == 0,
		"cat=%d miss=%s bad=%s headless=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(mir=%d) cap=%s orph=%d" % [
			_Catalog.get_asset_catalog().size(), str(cat_res[1]), str(cat_res[2]),
			str(is_headless), str(c4_perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), mir_lights, str(cap_ok), orphan_delta,
		]
	)
	print("=== BSVN SEG_02B KM04 AMATA SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
