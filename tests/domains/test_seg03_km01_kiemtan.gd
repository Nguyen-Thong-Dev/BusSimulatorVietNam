extends SceneTree

# Domain Regression & Live Vulkan Suite [32/32]: seg_03_ql20_langa Km 01
# (QL.20 Dau Giay Bac -> Rung Cao Su -> Pho Cho Kiem Tan, 14.38 km, v0.2.16 Build 42).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _Plinth := preload("res://world/map/BuildingPlinthMesher.gd")
const PATH_CRUISE_DMG: String = "res://gameplay/vehicle/CruiseAndDamage.gd"
const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG01_ID: String = "seg_01_tphcm_bxmd"
const SEG02_ID: String = "seg_02_bienhoa_daugay"; const SEG03_ID: String = "seg_03_ql20_langa"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const SEG03_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"
const STAGE15_GLBS: PackedStringArray = [
	"tree_vn_rubber_single", "forest_vn_rubber_row_3t", "hero_kiem_tan_market_hall",
	"hero_ql20_hammock_cafe_stall", "hero_kiem_tan_fuel_station",
	"hero_ql20_kiemtan_qcvn_gantry", "kit_vn_ql20_fruit_stall_canopy",
]
const SEG03_SIDE_EDGES: PackedStringArray = [
	"sr_ql20_hammock_pulloff", "sr_kiemtan_fuel_apron", "sr_rubber_farm_w", "sr_rubber_farm_e",
	"sr_phucnhac_west", "sr_kiemtan_west_lane", "sr_kiemtan_east_lane", "sr_bachlam_east", "km01_seg03_turnaround_loop",
]
const FUEL_PAD_ROUTE_POS: Vector3 = Vector3(7840.25, 53.5, -9842.20); const FUEL_PAD_YAW: float = 0.15

var _passed: int = 0; var _failed: int = 0; var _spy_impacts: Array[Vector3] = []

func _initialize() -> void: call_deferred("_run_suite")
func _on_spy_impact(_intensity: float, _integrity: float, pos: Vector3) -> void: _spy_impacts.append(pos)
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
	var p: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)); return p as Dictionary if p is Dictionary else {}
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
static func _count_self_culling_mm(node: Node) -> int:
	if node == null or not is_instance_valid(node): return 0
	var bad: int = 0
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0 and mmi.visibility_range_end > 0.0:
			var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
			if ab is AABB and (ab as AABB).size.length_squared() > 0.01 and (ab as AABB).size.length() * 0.5 >= mmi.visibility_range_end * (0.72 if mmi.multimesh.instance_count > 1 else 1.0): bad += 1
	for ch: Node in node.get_children(): bad += _count_self_culling_mm(ch)
	return bad
static func _make_frame_xf(smp: Dictionary, origin_off: Vector3, lat_m: float = 0.0, y_clear: float = 0.28) -> Transform3D:
	var p: Vector3 = (smp.get("pos", Vector3.ZERO) as Vector3) - origin_off
	var f: Vector3 = (smp.get("forward", Vector3(0.0, 0.0, -1.0)) as Vector3).normalized()
	var r: Vector3 = (smp.get("right", Vector3.RIGHT) as Vector3).normalized(); var u: Vector3 = (smp.get("up", Vector3.UP) as Vector3).normalized()
	return Transform3D(Basis(r, u, -f).orthonormalized(), p + r * lat_m + u * y_clear)
static func _raycast_mask(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary: return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))
static func _grounded_count(phys: Node3D) -> int: return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0
func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible): pm.call("close_pause")
	if paused: paused = false
func _wait_sectors_idle(ws: Node, timeout_ms: int = 8000) -> PackedStringArray:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame; var st: Dictionary = ws.call("get_world_stats") as Dictionary
		if int(st.get("loaded_sectors", 0)) >= 1 and int(st.get("pending_sector_loads", 0)) == 0: return st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		OS.delay_msec(10)
	return (ws.call("get_world_stats") as Dictionary).get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, xf: Transform3D, ticks: int = 16) -> void:
	_ensure_unpaused(); bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0); bus_ctrl.call("set_auto_gear", _GC.AutoGear.PARK)
	bus_ctrl.call("set_parking_brake", true); bus_ctrl.call("teleport_to_transform", xf)
	for _i: int in range(ticks): _ensure_unpaused(); await physics_frame
	var bpos: Vector3 = phys.global_position; ws.call("update_focus_position", bpos, true)
	if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", bpos))
	await process_frame
func _sample_live_perf(frames: int = 6) -> Vector3i:
	var dc: int = 0; var prims: int = 0; var vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame; dc = maxi(dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		prims = maxi(prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))); vram_kb = maxi(vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(dc, prims, vram_kb)
func _capture_png(out_path: String) -> bool:
	for _f: int in range(4): await process_frame
	await RenderingServer.frame_post_draw; var img: Image = root.get_texture().get_image()
	return img != null and img.save_png(out_path) == OK and FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240

func _audit_check_1_static(dc: Node, eb: Node) -> Array:
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var seg2b: Dictionary = _load_json(SEG02B_JSON); var seg3: Dictionary = _load_json(SEG03_JSON)
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids()
	var total_len: float = float(detail.get("total_length_m", 0.0)); var rg_len: float = rg.get_route_total_length()
	var dist_km: float = float(meta.get("distance_km", 0.0))

	var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_kt: Dictionary = zones.get("pho_cho_kiem_tan", {}) as Dictionary
	var zones_ok: bool = (
		sel_cnt >= 9 and not z_kt.is_empty() and bool(z_kt.get("selectable", false))
		and str(z_kt.get("sector_id", "")) == SEG03_ID
		and not str(z_kt.get("label_vi", "")).strip_edges().is_empty() and not str(z_kt.get("label_en", "")).strip_edges().is_empty()
		and zones.has("rung_cao_su_ql20") and zones.has("tram_xang_kiem_tan") and zones.has("ql20_kiem_tan_north")
	)

	var c2b_out: Dictionary = seg2b.get("connector_out", {}) as Dictionary
	var c3_in: Dictionary = seg3.get("connector_in", {}) as Dictionary; var c3_out: Dictionary = seg3.get("connector_out", {}) as Dictionary
	var p_in: Vector3 = _vec3_from_arr(c3_in.get("pos", [])); var p_2b: Vector3 = _vec3_from_arr(c2b_out.get("pos", []))
	var out_nid: String = str(c3_out.get("node_id", ""))
	var conn_ok: bool = (
		str(c3_in.get("node_id", "")) == "n_ml_13000" and (out_nid == "n_ml_14380" or (out_nid == "n_ml_15900" and float(c3_out.get("s_m", 0.0)) >= 15895.0) or (out_nid == "n_ml_17520" and float(c3_out.get("s_m", 0.0)) >= 17500.0))
		and p_in.distance_to(p_2b) <= 0.01 and absf(p_in.y - p_2b.y) <= 0.001
		and float(c3_out.get("s_m", 0.0)) >= 14375.0 and str(c3_out.get("profile", "")) == "ql20_2lane"
		and absf(float(c3_out.get("width_m", 0.0)) - 13.0) <= 0.05
	)

	var retired_ok: bool = true
	for ev: Variant in ((seg2b.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if ev is Dictionary and str((ev as Dictionary).get("id", "")) == "km05_seg02b_turnaround_loop": retired_ok = false
	for iz: Variant in (seg2b.get("interact_zones", []) as Array):
		if iz is Dictionary and str((iz as Dictionary).get("trigger_id", (iz as Dictionary).get("id", ""))) == "turnaround_seg02b_km05": retired_ok = false

	var se1: Dictionary = (seg3.get("survey_evidence", {}) as Dictionary).get("km01", {}) as Dictionary
	var shas: Dictionary = {}
	for sv: Variant in (se1.get("streetview_sha256_samples", []) as Array):
		if sv is Dictionary and str((sv as Dictionary).get("sha256", "")).length() == 64: shas[str((sv as Dictionary)["sha256"])] = true
	var vl: Dictionary = se1.get("vertical_profile_lock", {}) as Dictionary
	var sv_ok: bool = (
		int(se1.get("streetview_captures", 0)) >= 25 and shas.size() >= 16 and bool(se1.get("dual_flank_verified", false))
		and not str(se1.get("side_road_survey_note", "")).strip_edges().is_empty()
		and vl.has("max_join_dy_m") and absf(float(vl.get("max_join_dy_m", 9.0))) <= 0.001
		and (seg3.get("city_blocks", []) as Array).is_empty() and (seg3.get("treeline_curtains", []) as Array).is_empty()
	)

	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var miss_glbs: Array[String] = []
	for gk: String in STAGE15_GLBS:
		var gp: String = str(cat_map.get(gk, "")).strip_edges()
		if gp.is_empty() or not ResourceLoader.exists(gp): miss_glbs.append("miss:%s" % gk); continue
		var res: Resource = ResourceLoader.load(gp)
		if not (res is PackedScene): miss_glbs.append("bad:%s" % gk); continue
		var inst: Node = (res as PackedScene).instantiate(); var sc: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if sc < 1: miss_glbs.append("0surf:%s" % gk)

	var plinth_ok: bool = _Plinth._should_skip_kind("hero_kiem_tan_fuel_station") and _Plinth._should_skip_kind("fuel_station") and not _Plinth._should_skip_kind("kit_vn_shophouse_row_3u_a")
	var cd_src: String = FileAccess.get_file_as_string(PATH_CRUISE_DMG)
	var cd_src_ok: bool = (not cd_src.contains("state.transform.origin + state.get_contact_local_position")) and cd_src.contains("get_contact_local_position(i)") and cd_src.contains(".is_finite()")
	_spy_impacts.clear()
	if eb != null and eb.has_signal("bus_collision_impact") and not eb.bus_collision_impact.is_connected(_on_spy_impact):
		eb.bus_collision_impact.connect(_on_spy_impact)
	var cd_scr: Script = load(PATH_CRUISE_DMG) as Script
	var cd: RefCounted = cd_scr.new() as RefCounted if cd_scr != null else null
	var exp_pos: Vector3 = Vector3(12.5, 1.2, -34.0); var bus_fb: Vector3 = Vector3(10.0, 0.5, -30.0)
	var hit1: bool = false; var hit2: bool = false
	if cd != null:
		cd.set("_pending_impact_mps", 6.5); cd.set("_pending_impact_pos", exp_pos); hit1 = bool(cd.call("step_collision_impact", bus_fb, 1.0))
		cd.set("_pending_impact_mps", 6.5); cd.set("_pending_impact_pos", Vector3(NAN, 0.0, 0.0)); hit2 = bool(cd.call("step_collision_impact", bus_fb, 2.0))
	if eb != null and eb.has_signal("bus_collision_impact") and eb.bus_collision_impact.is_connected(_on_spy_impact):
		eb.bus_collision_impact.disconnect(_on_spy_impact)
	var cd_beh_ok: bool = hit1 and hit2 and _spy_impacts.size() == 2 and _spy_impacts[0].is_equal_approx(exp_pos) and _spy_impacts[1].is_equal_approx(bus_fb)
	cd = null; cd_scr = null; rg.clear()

	var ok: bool = rg_ok and sids.size() >= 4 and sids.has(SEG03_ID) and total_len >= 14375.0 and rg_len >= 14375.0 and dist_km >= 14.37 and zones_ok and conn_ok and retired_ok and sv_ok and miss_glbs.is_empty() and plinth_ok and cd_src_ok and cd_beh_ok
	return [ok, "secs=%d len=%.1f/%.1f sel=%d conn=%s ret=%s sv=%s(sha=%d) glbs=%s plinth=%s cd=%s/%s" % [
		sids.size(), total_len, rg_len, sel_cnt, str(conn_ok), str(retired_ok), str(sv_ok), shas.size(), str(miss_glbs), str(plinth_ok), str(cd_src_ok), str(cd_beh_ok),
	]]

func _audit_check_2_geometry(ws: Node, ss: Node, rg: RefCounted, phys: Node3D) -> Array:
	var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
	var seg3_node: Node3D = ss.call("get_sector_node", SEG03_ID) as Node3D
	ws.call("update_focus_position", (ws.call("get_spline_sample_at_s", 13000.0) as Dictionary)["pos"] as Vector3, true)
	await _wait_sectors_idle(ws, 8000); for _w2: int in range(4): await process_frame
	var max_step: float = 0.0; var max_res: float = 0.0; var prev_res: float = INF; var splice_hits: int = 0
	for s_p: float in [12998.0, 12999.5, 13000.0, 13000.5, 13002.0]:
		var sp: Dictionary = ws.call("get_spline_sample_at_s", s_p) as Dictionary
		var pt: Vector3 = (sp["pos"] as Vector3) + (sp["right"] as Vector3) * 3.2
		var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 4.0, pt.z), Vector3(pt.x, pt.y - 4.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
		if not rh.is_empty():
			splice_hits += 1; var res_y: float = (rh["position"] as Vector3).y - pt.y; max_res = maxf(max_res, absf(res_y))
			if is_finite(prev_res): max_step = maxf(max_step, absf(res_y - prev_res))
			prev_res = res_y
	var splice_ok: bool = splice_hits == 5 and max_step <= 0.015 and max_res <= 0.08

	var w_start: float = float((rg.call("get_spline_sample_at_s", 13000.0) as Dictionary).get("width_m", 0.0))
	var w_end: float = float((rg.call("get_spline_sample_at_s", 13180.0) as Dictionary).get("width_m", 0.0))
	var taper_ok: bool = w_start >= 22.5 and w_end <= 13.1; var prev_w: float = w_start
	for s_t: int in range(13020, 13181, 20):
		var wt: float = float((rg.call("get_spline_sample_at_s", float(s_t)) as Dictionary).get("width_m", 0.0))
		if wt > prev_w + 0.05 or (prev_w - wt) > 2.5: taper_ok = false
		prev_w = wt
	var max_grade_pct: float = 0.0; var prev_p: Vector3 = (rg.call("get_spline_sample_at_s", 13000.0) as Dictionary)["pos"] as Vector3
	for s_g: int in range(13010, 14381, 10):
		var cur_p: Vector3 = (rg.call("get_spline_sample_at_s", float(s_g)) as Dictionary)["pos"] as Vector3
		var dxz: float = Vector2(cur_p.x - prev_p.x, cur_p.z - prev_p.z).length()
		if dxz > 0.5: max_grade_pct = maxf(max_grade_pct, 100.0 * absf(cur_p.y - prev_p.y) / dxz)
		prev_p = cur_p
	var grade_ok: bool = max_grade_pct <= 5.20

	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var pokes: int = 0; var poke_hits: Array[String] = []; var s_ml: float = 13000.0
	while s_ml <= 14380.5:
		var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 14380.0)) as Dictionary
		var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = sp["right"] as Vector3
		for lat: float in [-4.5, 4.5]:
			var pt: Vector3 = p + r * lat
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
				pokes += 1; if poke_hits.size() < 5: poke_hits.append("ml(%.0f)" % s_ml)
		s_ml += 25.0
	for eid: String in SEG03_SIDE_EDGES:
		var lm: float = float(rg.call("get_edge_length", eid)); var es: float = 0.0
		if lm <= 1.0: continue
		while es <= lm + 0.5:
			var pt: Vector3 = ((rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3) - roff
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22:
				pokes += 1; if poke_hits.size() < 5: poke_hits.append("%s(%.0f)" % [eid, es])
			es += 20.0

	var verge_intrusions: int = 0; var verge_total: int = 0
	var rv: Node = seg3_node.get_node_or_null("RoadsideVergeClutter") if seg3_node != null else null
	if rv != null:
		for ch: Node in rv.get_children():
			if ch is MultiMeshInstance3D and (ch as MultiMeshInstance3D).multimesh != null:
				var mmi: MultiMeshInstance3D = ch as MultiMeshInstance3D; var cnt: int = mmi.multimesh.instance_count
				var rb: Variant = mmi.get_meta("bsvn_mm_buffer", null)
				if rb is PackedFloat32Array and (rb as PackedFloat32Array).size() == cnt * 12:
					var buf: PackedFloat32Array = rb as PackedFloat32Array
					for j: int in range(cnt):
						verge_total += 1
						var ns: Dictionary = rg.call("query_nearest_drivable_surface", Vector2(buf[j * 12 + 3], buf[j * 12 + 11])) as Dictionary
						if bool(ns.get("found", false)) and float(ns["dist_m"]) < float(ns["half_w"]) - 0.15: verge_intrusions += 1
	var self_cull: int = _count_self_culling_mm(seg3_node)
	var ok: bool = splice_ok and taper_ok and grade_ok and pokes == 0 and verge_total > 0 and verge_intrusions == 0 and self_cull == 0
	return [ok, "splice=%s(step=%.4f,res=%.4f) taper=%s(%.1f->%.1f) grade=%.2f%% pokes=%d%s verge=%d/%d sc=%d" % [
		str(splice_ok), max_step, max_res, str(taper_ok), w_start, w_end, max_grade_pct, pokes, str(poke_hits), verge_intrusions, verge_total, self_cull,
	]]

func _capture_10_vulkan_shots(capture_dir: String, ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new()
	insp.name = "Seg03CloseupCam"; insp.fov = 46.0; insp.near = 0.2; insp.far = 1600.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp); var all_ok: bool = true
	var set_preset := func(tp: int, hl: bool) -> void:
		env_l.call("set_time_preset", tp); bus_ctrl.call("set_headlights", hl); bus_ctrl.call("set_high_beam", false)
		bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.DRIVER_DOME if hl else _GC.CabinLightMode.OFF)
	var snap_bus := func(fn: String, xf: Transform3D, mode: int) -> bool:
		_ensure_unpaused(); insp.current = false
		if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
		if hud != null: hud.visible = true
		bus_ctrl.call("teleport_to_transform", xf); ws.call("update_focus_position", phys.global_position, true)
		if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
		cam_rig.call("set_camera_mode", mode); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
		for _f: int in range(3): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn))
		print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	var snap_eye := func(fn: String, s_ref: float, raw_eye: Vector3, raw_tgt: Vector3) -> bool:
		_ensure_unpaused(); if hud != null: hud.visible = false
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", s_ref, 3.2) as Transform3D)
		ws.call("update_focus_position", phys.global_position, true)
		var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
		var eye: Vector3 = raw_eye - roff; var tgt: Vector3 = raw_tgt - roff
		ws.call("update_focus_position", eye, true); insp.current = true; insp.look_at_from_position(eye, tgt, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn))
		print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok

	set_preset.call(_GC.TimePreset.DAY, false); for _df: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("01_taper_rubber_day.png", ws.call("get_clear_lane_transform", 13060.0, 3.5) as Transform3D, _GC.CameraMode.CHASE_3P))
	all_ok = all_ok and (await snap_eye.call("02_rubber_plantation_closeup_day.png", 13260.0, Vector3(7816.5, 49.8, -9238.5), Vector3(7828.5, 49.5, -9251.5)))
	all_ok = all_ok and (await snap_eye.call("03_hammock_cafe_day.png", 13440.0, Vector3(7840.0, 56.2, -9402.0), Vector3(7861.5, 54.4, -9418.5)))
	all_ok = all_ok and (await snap_bus.call("04_kiemtan_gantry_entry_day.png", ws.call("get_clear_lane_transform", 13655.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	var fuel_xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_PAD_YAW), (FUEL_PAD_ROUTE_POS - (ws.call("get_route_world_offset") as Vector3)) + Vector3(0.0, 0.28, 0.0))
	all_ok = all_ok and (await snap_bus.call("05_fuel_station_drivethrough_day.png", fuel_xf, _GC.CameraMode.CHASE_3P))
	all_ok = all_ok and (await snap_eye.call("06_cho_kiem_tan_market_day.png", 14030.0, Vector3(7798.0, 60.5, -9992.0), Vector3(7768.0, 57.6, -10016.0)))
	all_ok = all_ok and (await snap_eye.call("07_kiemtan_wall_vehicle_ao_closeup_day.png", 14010.0, Vector3(7802.0, 57.4, -9957.5), Vector3(7813.0, 57.1, -9969.5)))
	all_ok = all_ok and (await snap_bus.call("08_kiemtan_crossroad_lights_day.png", ws.call("get_clear_lane_transform", 14048.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	set_preset.call(_GC.TimePreset.NIGHT, true); for _nf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("09_kiemtan_night_cos.png", ws.call("get_clear_lane_transform", 14010.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	set_preset.call(_GC.TimePreset.SUNSET, false); for _sf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("10_rubber_sunset_and_turnaround.png", ws.call("get_clear_lane_transform", 13340.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	set_preset.call(_GC.TimePreset.DAY, false); insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free()
	return all_ok

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [32/32]: seg_03_ql20_langa Km 01 QL.20 Rung Cao Su -> Pho Cho Kiem Tan (14.38 km) ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir(); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog"); var eb: Node = root.get_node_or_null("EventBus")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "pho_cho_kiem_tan", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(6): await process_frame
		_ensure_unpaused(); for _p: int in range(18): _ensure_unpaused(); await physics_frame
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

	var c2_res: Array = [false, "missing Main subsystems"]; var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	var night_sun_sh: bool = true; var mir_lights: int = -1; var night_fill_e: float = 9.0

	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and fic != null and ss != null and rg != null:
		var init_loaded: PackedStringArray = await _wait_sectors_idle(ws, 8000)
		var init_st: Dictionary = ws.call("get_world_stats") as Dictionary
		var spawn_ok: bool = (
			str(init_st.get("active_sector_id", "")) == SEG03_ID and init_loaded.has(SEG03_ID) and init_loaded.size() <= 2
			and not init_loaded.has(SEG02_ID) and not init_loaded.has(SEG01_ID)
			and _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999
			and absf(float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0)) - 50.0) <= 0.5
		)
		c2_res = await _audit_check_2_geometry(ws, ss, rg, phys)

		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_zone_spawn_transform", "rung_cao_su_ql20") as Transform3D, 14)
		var tp_rubber_ok: bool = _grounded_count(phys) == 4 and absf(float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0)) - 70.0) <= 0.5

		bus_ctrl.call("apply_emergency_service", 0.35, 1.0)
		var fuel_w: Vector3 = FUEL_PAD_ROUTE_POS - (ws.call("get_route_world_offset") as Vector3)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_PAD_YAW), fuel_w + Vector3(0.0, 0.28, 0.0)), 18)
		var fuel_hd_ok: bool = _raycast_mask(phys.get_world_3d().direct_space_state, fuel_w + Vector3(0.0, 0.4, 0.0), fuel_w + Vector3(0.0, 5.4, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
		fic.call("step_interaction", 0.016); var f_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var f_avail: bool = str(f_info.get("trigger_id", "")) == "fuel_kiem_tan_ql20" and str(f_info.get("kind", "")) == "fuel" and bool(f_info.get("can_trigger", false))
		var f_exec: bool = bool(fic.call("execute_active_interact")); await process_frame
		var fuel_ok: bool = fuel_hd_ok and _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999 and f_avail and f_exec and float(phys.call("get_fuel_ratio")) >= 0.995

		var tot_s3: float = float(ws.call("get_route_total_length"))
		var ta_edge_s3: String = "km01_seg05_turnaround_loop" if tot_s3 > 24000.0 else ("km03_seg04_turnaround_loop" if tot_s3 > 22000.0 else ("km02_seg04_turnaround_loop" if tot_s3 > 20000.0 else ("km01_seg04_turnaround_loop" if tot_s3 > 18500.0 else ("km03_seg03_turnaround_loop" if tot_s3 > 17000.0 else ("km02_seg03_turnaround_loop" if tot_s3 > 15000.0 else "km01_seg03_turnaround_loop")))))
		var ta_exp_s3: String = "turnaround_seg05_km01" if tot_s3 > 24000.0 else ("turnaround_seg04_km03" if tot_s3 > 22000.0 else ("turnaround_seg04_km02" if tot_s3 > 20000.0 else ("turnaround_seg04_km01" if tot_s3 > 18500.0 else ("turnaround_seg03_km03" if tot_s3 > 17000.0 else ("turnaround_seg03_km02" if tot_s3 > 15000.0 else "turnaround_seg03_km01")))))
		var ta_smp: Dictionary = rg.call("sample_edge_frame", ta_edge_s3, float(rg.call("get_edge_length", ta_edge_s3)) * 0.5) as Dictionary
		if tot_s3 > 18500.0:
			ws.call("update_focus_position", (ta_smp["pos"] as Vector3) - (ws.call("get_route_world_offset") as Vector3), true)
			await _wait_sectors_idle(ws, 8000)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_frame_xf(ta_smp, ws.call("get_route_world_offset") as Vector3, 0.0), 18)
		var deep_loaded: PackedStringArray = await _wait_sectors_idle(ws, 4000)
		fic.call("step_interaction", 0.016); var ta_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var ta_ok: bool = (
			_grounded_count(phys) == 4 and (deep_loaded.has(SEG03_ID) or deep_loaded.has("seg_04_tanphu_madagui") or deep_loaded.has("seg_05_deo_baoloc")) and deep_loaded.size() <= 2
			and not deep_loaded.has(SEG02_ID) and not deep_loaded.has(SEG01_ID)
			and str(ta_info.get("trigger_id", "")) == ta_exp_s3
			and str(ta_info.get("kind", "")) == "turnaround" and not bool(ta_info.get("can_trigger", true))
		)

		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
		var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, "day"], [_GC.TimePreset.SUNSET, false, "sunset"], [_GC.TimePreset.NIGHT, true, "night"]]:
			_ensure_unpaused(); env_l.call("set_time_preset", int(st_cfg[0]))
			bus_ctrl.call("set_headlights", bool(st_cfg[1])); bus_ctrl.call("set_high_beam", false)
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.DRIVER_DOME if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				night_sun_sh = sun.shadow_enabled if sun != null else true
				mir_lights = _count_mirror_lights(main_inst); night_fill_e = day_fill.light_energy if day_fill != null else 0.0
			if not is_headless:
				for sp_s: float in [13060.0, 13340.0, 13660.0, 13860.0, 14030.0, 14350.0]:
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 3.2) as Transform3D)
					ws.call("update_focus_position", phys.global_position, true)
					cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					if m.y > peak_prims: print("  [INFO] New peak prims @ %s s=%.0f: DC=%d Prims=%d VRAM=%.1fMB" % [str(st_cfg[2]), sp_s, m.x, m.y, float(m.z) / 1024.0])
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
		var cap_ok: bool = true
		if (not is_headless) and (not capture_dir.is_empty()):
			cap_ok = await _capture_10_vulkan_shots(capture_dir, ws, bus_ctrl, phys, hud, cam_rig, env_l)

		var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 335000 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
		var night_ok: bool = (not night_sun_sh) and mir_lights == 0 and night_fill_e <= 0.001
		if not is_headless:
			print("  [INFO] Live Vulkan seg_03 (6 spots Day/Sunset/Night): peak_DC=%d(<=305) peak_1P_Prims=%d(<=335k) peak_VRAM=%.1fMB(<=230) night_sun_sh=%s mirror_lights=%d day_fill=%.3f" % [
				peak_dc, peak_prims, peak_vram_mb, str(night_sun_sh), mir_lights, night_fill_e,
			])
		c3_ok = spawn_ok and tp_rubber_ok and fuel_ok and ta_ok and perf_ok and night_ok and cap_ok
		c3_diag = "spawn=%s tp=%s fuel=%s(hd=%s,av=%s,ex=%s) ta=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(sh=%s,mir=%d,df=%.3f) cap=%s" % [
			str(spawn_ok), str(tp_rubber_ok), str(fuel_ok), str(fuel_hd_ok), str(f_avail), str(f_exec),
			str(ta_ok), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), str(night_sun_sh), mir_lights, night_fill_e, str(cap_ok),
		]

	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null; fic = null; ss = null; rg = null
	if main_inst != null:
		if current_scene == main_inst: current_scene = null
		root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	main_ps = null; for _df: int in range(8): await process_frame
	await create_timer(0.10).timeout
	if ps != null:
		if not saved_prof.is_empty(): ps.call("apply_from_dictionary", saved_prof)
		else: ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save); wf.close()
	elif FileAccess.file_exists(save_path): DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache(); for _tf: int in range(4): await process_frame

	var c1_res: Array = _audit_check_1_static(dc, eb); for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	_check("Check 1: 14.38 km 4-sector manifest (9 selectable incl. pho_cho_kiem_tan), flush n_ml_13000->n_ml_14380, retired seg02b TA, survey_evidence, +7 GLBs, Plinth & CruiseAndDamage fix", bool(c1_res[0]), str(c1_res[1]))
	_check("Check 2: Seamless seg_02b->seg_03 splice (<=0.015m), taper 22.6->13.0m, grade <=5.2%, 0 DEM pokes, 0 verge intrusions & 0 self-cull", bool(c2_res[0]), str(c2_res[1]))
	_check("Check 3: Live Main.tscn on seg_03 (pho_cho_kiem_tan spawn, seg_02 unload, LIVE FuelPad & Turnaround, Vulkan medium perf/night & 10 PNGs)", c3_ok, c3_diag)
	_check("Check 4: Zero total orphan node leaks on exit", orphan_delta == 0, "before=%d delta=%d" % [orphans_before, orphan_delta])
	print("=== BSVN SEG_03 KM01 KIEM TAN SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
