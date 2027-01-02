extends SceneTree

# Domain Regression & Live Vulkan Suite [24/24]: Multi-Sector rt01_saigon_dalat
# (seg_01_tphcm_bxmd + seg_02_bienhoa_daugay Km 01, v0.2.7 ADR-0008 Rev 6.1).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _Batcher := preload("res://world/map/SectorAssetBatcher.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG01_ID: String = "seg_01_tphcm_bxmd"; const SEG02_ID: String = "seg_02_bienhoa_daugay"
const SEG01_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json"; const SEG02_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json"
const SEG01_SCN: String = "res://assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn"; const SEG02_SCN: String = "res://assets/routes_baked/rt01_saigon_dalat/seg_02_bienhoa_daugay.scn"
const FACADE_WALL_GLB: String = "res://assets/world_vn/modular/kit_toe3_facade_wall_4m.glb"; const PATH_WORLD_STREAMER: String = "res://world/WorldStreamer.gd"
const NEW_SEG02_GLBS: PackedStringArray = [
	"hero_kcn_bienhoa2_arch_gate", "kit_toe3_kcn_factory_wall_gate", "kit_toe3_kcn_silo_mega_plant",
	"tree_vn_toe3_frangipani_verge", "tree_vn_toe3_ashoka_columnar", "prop_vn_hv_lattice_pylon",
	"grass_vn_toe3_verge_tuft_a", "grass_vn_toe3_verge_tuft_b", "shrub_vn_toe3_verge_weed_c",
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

static func _audit_multimeshes(node: Node, st: Dictionary) -> void:
	if node == null: return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		st["mm_total"] = int(st["mm_total"]) + 1
		var mm: MultiMesh = mmi.multimesh
		var ok: bool = mm != null and mm.instance_count > 0 and mm.mesh != null and mmi.has_meta("bsvn_mm_buffer") and mmi.has_meta("bsvn_mm_aabb")
		if ok:
			var rb: Variant = mmi.get_meta("bsvn_mm_buffer"); var ra: Variant = mmi.get_meta("bsvn_mm_aabb")
			ok = rb is PackedFloat32Array and (rb as PackedFloat32Array).size() == mm.instance_count * 12 and ra is AABB and (ra as AABB).size.length() > 0.2
		if ok: st["mm_valid"] = int(st["mm_valid"]) + 1
	for ch: Node in node.get_children(): _audit_multimeshes(ch, st)

static func _count_mirror_lights(node: Node) -> int:
	if node == null or not is_instance_valid(node): return 0
	var cnt: int = 1 if (node is Light3D and (node as Light3D).is_visible_in_tree() and (node as Light3D).light_energy > 0.001 and ((node as Light3D).layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0) else 0
	for ch: Node in node.get_children(): cnt += _count_mirror_lights(ch)
	return cnt

static func _edge_min_radius_m(edge_d: Dictionary) -> float:
	var cps: Array = edge_d.get("control_points", []) as Array; var min_r: float = INF
	for i: int in range(1, cps.size() - 1):
		var a: Array = cps[i - 1] as Array; var b: Array = cps[i] as Array; var c: Array = cps[i + 1] as Array
		if a.size() < 3 or b.size() < 3 or c.size() < 3: continue
		var pa: Vector2 = Vector2(float(a[0]), float(a[2])); var pb: Vector2 = Vector2(float(b[0]), float(b[2])); var pc: Vector2 = Vector2(float(c[0]), float(c[2]))
		var area: float = 0.5 * absf((pb.x - pa.x) * (pc.y - pa.y) - (pc.x - pa.x) * (pb.y - pa.y))
		if area > 1e-4: min_r = minf(min_r, (pa.distance_to(pb) * pb.distance_to(pc) * pc.distance_to(pa)) / (4.0 * area))
	return min_r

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

func _wait_both_sectors_loaded(ws: Node, timeout_ms: int = 8000) -> int:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		if int(st.get("loaded_sectors", 0)) >= 2 and int(st.get("pending_sector_loads", 0)) == 0:
			return int(st.get("loaded_sectors", 0))
		OS.delay_msec(12)
	return int((ws.call("get_world_stats") as Dictionary).get("loaded_sectors", 0))

func _horizon_vis_state(ws: Node) -> Array:
	var ss: Node = ws.call("get_sector_streamer") as Node
	if ss == null: return [0, false, false]
	var n1: Node3D = ss.call("get_sector_node", SEG01_ID) as Node3D; var n2: Node3D = ss.call("get_sector_node", SEG02_ID) as Node3D
	var h1: Node3D = n1.get_node_or_null("Horizon25DBackdrop") as Node3D if n1 != null else null; var h2: Node3D = n2.get_node_or_null("Horizon25DBackdrop") as Node3D if n2 != null else null
	var v1: bool = h1 != null and h1.visible; var v2: bool = h2 != null and h2.visible
	return [(1 if v1 else 0) + (1 if v2 else 0), v1, v2]
func _capture_png(out_path: String) -> bool:
	for _f: int in range(4): await process_frame
	await RenderingServer.frame_post_draw; var img: Image = root.get_texture().get_image()
	if img == null or img.save_png(out_path) != OK: return false
	return FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240
func _sample_live_perf(frames: int = 6) -> Vector3i:
	var dc: int = 0; var prims: int = 0; var vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame; dc = maxi(dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		prims = maxi(prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))); vram_kb = maxi(vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(dc, prims, vram_kb)

func _drive_arch_bay(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, start_smp: Dictionary, lat_m: float, target_dist_m: float) -> Vector2:
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_frame_xf(start_smp, lat_m), 14)
	bus_ctrl.call("set_engine_running", true); bus_ctrl.call("set_auto_gear", _GC.AutoGear.DRIVE); bus_ctrl.call("set_parking_brake", false)
	var p0: Vector3 = phys.global_position
	for _t: int in range(360):
		_ensure_unpaused()
		bus_ctrl.call("set_control_inputs", 0.90, 0.0, 0.0); await physics_frame
		if p0.distance_to(phys.global_position) >= target_dist_m: break
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0); bus_ctrl.call("set_parking_brake", true)
	return Vector2(p0.distance_to(phys.global_position), float(phys.call("get_integrity_ratio")))

func _run_check_1_manifest(dc: Node, seg1: Dictionary, seg2: Dictionary) -> void:
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids(); var rg_len: float = rg.get_route_total_length()
	var z_s2: Dictionary = rg.get_zones_info().get("kcn_bien_hoa_seg02", {}) as Dictionary
	var z_ok: bool = not z_s2.is_empty() and bool(z_s2.get("selectable", false)) and not str(z_s2.get("label_vi", "")).strip_edges().is_empty() and not str(z_s2.get("label_en", "")).strip_edges().is_empty()
	var zero_legacy: bool = (seg2.get("city_blocks", []) as Array).is_empty() and (seg2.get("treeline_curtains", []) as Array).is_empty()
	var se_km1: Dictionary = (seg2.get("survey_evidence", {}) as Dictionary).get("km01", {}) as Dictionary
	var vlock: Dictionary = se_km1.get("vertical_profile_lock", {}) as Dictionary
	var rev6_ok: bool = int(se_km1.get("side_road_captures", 0)) >= 2 and int(se_km1.get("streetview_captures", 0)) >= 25 and vlock.has("max_join_dy_m") and absf(float(vlock.get("max_join_dy_m", 9.0))) <= 0.001
	var c_out: Dictionary = seg1.get("connector_out", {}) as Dictionary; var c_in: Dictionary = seg2.get("connector_in", {}) as Dictionary
	var p_out: Vector3 = _vec3_from_arr(c_out.get("pos", [])); var p_in: Vector3 = _vec3_from_arr(c_in.get("pos", []))
	var dy: float = absf(p_in.y - p_out.y); var d_pos: float = p_in.distance_to(p_out)
	var conn_ok: bool = str(c_out.get("node_id", "")) == "n_ml_5200" and str(c_in.get("node_id", "")) == "n_ml_5200" and dy <= 0.0001 and d_pos < 0.05
	rg.clear()
	_check(
		"Check 1: Multi-sector manifest, Rev 6.0 survey_evidence & connector continuity (seg_01 <-> seg_02)",
		rg_ok and sids.size() >= 2 and sids[0] == SEG01_ID and sids[1] == SEG02_ID and float(detail.get("total_length_m", 0.0)) >= 6180.0 and rg_len >= 6180.0 and float(meta.get("distance_km", 0.0)) >= 6.15 and z_ok and zero_legacy and rev6_ok and conn_ok,
		"rg=%s sids=%s len=%.1f km=%.2f z=%s leg=%s rev6=%s conn=%s(dy=%.4f,dp=%.4f)" % [str(rg_ok), str(sids), rg_len, float(meta.get("distance_km", 0.0)), str(z_ok), str(zero_legacy), str(rev6_ok), str(conn_ok), dy, d_pos]
	)

static func _count_far_skirt_river_verts(sec_node: Node3D) -> int:
	if sec_node == null: return -1
	var dem_root: Node = sec_node.get_node_or_null("DemTerrain")
	if dem_root == null: return 0
	var bad: int = 0
	for ch: Node in dem_root.get_children():
		if ch is MeshInstance3D and ch.name.begins_with("DemFarVistaSkirt_") and (ch as MeshInstance3D).mesh != null and (ch as MeshInstance3D).mesh.get_surface_count() > 0:
			var arrs: Array = (ch as MeshInstance3D).mesh.surface_get_arrays(0)
			if arrs.size() > Mesh.ARRAY_VERTEX and arrs[Mesh.ARRAY_VERTEX] is PackedVector3Array:
				for v: Vector3 in (arrs[Mesh.ARRAY_VERTEX] as PackedVector3Array):
					if v.x >= 2500.0 and v.x <= 3050.0 and v.z >= -2650.0 and v.z <= -2300.0 and v.y > 1.80: bad += 1
	return bad

static func _sweep_dem_pokes(space: PhysicsDirectSpaceState3D, ws: Node, rg: RefCounted, seg1_dem_col: Object) -> Vector2i:
	var pokes: int = 0; var s1_hits: int = 0; var s_ml: float = 5200.0
	while s_ml <= 6200.5:
		var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 6200.0)) as Dictionary
		var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = sp["right"] as Vector3
		for lat: float in [-7.5, 7.5]:
			var pt: Vector3 = p + r * lat
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 12.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty():
				if (rh["position"] as Vector3).y > pt.y + 0.20: pokes += 1
				if s_ml >= 5225.0 and seg1_dem_col != null and rh.get("collider", null) == seg1_dem_col: s1_hits += 1
		s_ml += 25.0
	for eid: String in ["sr_kcn_bh2_duong2a", "sr_kcn_bh1_duong1"]:
		var lm: float = float(rg.call("get_edge_length", eid)); var es: float = 0.0
		while es <= lm + 0.5:
			var pt: Vector3 = (rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 12.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty():
				if (rh["position"] as Vector3).y > pt.y + 0.20: pokes += 1
				if seg1_dem_col != null and rh.get("collider", null) == seg1_dem_col: s1_hits += 1
			es += 25.0
	return Vector2i(pokes, s1_hits)

static func _audit_verge_clutter(sec_node: Node3D) -> Vector3i:
	var rv: Node = sec_node.get_node_or_null("RoadsideVergeClutter") if sec_node != null else null
	if rv == null: return Vector3i.ZERO
	var mms: int = 0; var insts: int = 0; var sc: int = 0
	for ch: Node in rv.get_children():
		if ch is MultiMeshInstance3D and (ch as MultiMeshInstance3D).multimesh != null and (ch as MultiMeshInstance3D).multimesh.instance_count > 0:
			var mmi: MultiMeshInstance3D = ch as MultiMeshInstance3D; mms += 1; insts += mmi.multimesh.instance_count
			var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
			if ab is AABB and mmi.visibility_range_end > 0.0 and (ab as AABB).size.length() * 0.5 >= mmi.visibility_range_end * 0.72: sc += 1
	return Vector3i(mms, insts, sc)

static func _count_vcol_matte_surfs(node: Node) -> int:
	if node == null: return 0
	var c: int = 0
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		for si: int in range(mi.mesh.get_surface_count()):
			var m: Material = mi.get_active_material(si)
			if m is BaseMaterial3D and (m as BaseMaterial3D).vertex_color_use_as_albedo and not _Batcher._is_vcol_skip_mat(m as BaseMaterial3D, (mi.mesh as ArrayMesh).surface_get_name(si) if mi.mesh is ArrayMesh else ""): c += 1
	for ch: Node in node.get_children(): c += _count_vcol_matte_surfs(ch)
	return c

func _run_check_2_streamer(seg1: Dictionary) -> void:
	var scn_ok: bool = ResourceLoader.exists(SEG01_SCN) and ResourceLoader.exists(SEG02_SCN)
	var ws_scr: Script = load(PATH_WORLD_STREAMER) as Script
	var ws: Node3D = ws_scr.new() as Node3D; ws.name = "AuditMultiSectorStreamer"; root.add_child(ws); await process_frame
	var init_ok: bool = bool(ws.call("initialize_route", ROUTE_RT01))
	var loaded_cnt: int = await _wait_both_sectors_loaded(ws, 8000)
	var baked_ok: bool = bool((ws.call("get_world_stats") as Dictionary).get("loaded_from_baked_cache", false))
	var ss: Node = ws.call("get_sector_streamer") as Node
	var n1: Node3D = ss.call("get_sector_node", SEG01_ID) as Node3D if ss != null else null; var n2: Node3D = ss.call("get_sector_node", SEG02_ID) as Node3D if ss != null else null
	var mm_st: Dictionary = {"mm_total": 0, "mm_valid": 0}; _audit_multimeshes(n2, mm_st); var riv_blanket: int = _count_far_skirt_river_verts(n2)
	var vg1: Vector3i = _audit_verge_clutter(n1); var vg2: Vector3i = _audit_verge_clutter(n2)
	var verge_ok: bool = vg2.x > 0 and vg2.y > 0 and vg2.z == 0 and vg1.x > 0 and vg1.y > 0 and vg1.z == 0

	var p4800: Vector3 = (ws.call("get_spline_sample_at_s", 4800.0) as Dictionary).get("pos", Vector3.ZERO) as Vector3
	var p5500: Vector3 = (ws.call("get_spline_sample_at_s", 5500.0) as Dictionary).get("pos", Vector3.ZERO) as Vector3
	ws.call("update_focus_position", p4800, true); await process_frame; var hz_a: Array = _horizon_vis_state(ws)
	ws.call("update_focus_position", p5500, true); await process_frame; var hz_b: Array = _horizon_vis_state(ws)
	ws.call("update_focus_position", p4800, true); await process_frame; var hz_c: Array = _horizon_vis_state(ws)
	var hz_ok: bool = int(hz_a[0]) == 1 and bool(hz_a[1]) and not bool(hz_a[2]) and int(hz_b[0]) == 1 and not bool(hz_b[1]) and bool(hz_b[2]) and int(hz_c[0]) == 1 and bool(hz_c[1]) and not bool(hz_c[2])

	var intrude: int = 0; var c_out: Dictionary = seg1.get("connector_out", {}) as Dictionary
	var op: Vector3 = _vec3_from_arr(c_out.get("pos", [3762.94, 9.2, -3189.51]))
	var ot: Vector3 = _vec3_from_arr(c_out.get("tangent", [0.7254, 0.0, -0.6884])).normalized()
	for k: String in ["buildings", "foliage", "props", "hero_placements"]:
		for iv: Variant in (seg1.get(k, []) as Array):
			if not (iv is Dictionary): continue
			var rp: Variant = (iv as Dictionary).get("pos", null)
			if not (rp is Array) or (rp as Array).size() < 3: continue
			var p: Vector3 = _vec3_from_arr(rp); var dx: float = p.x - op.x; var dz: float = p.z - op.z
			var along: float = dx * ot.x + dz * ot.z; var lat: float = absf(-dx * ot.z + dz * ot.x)
			if (along > 12.0 and lat < 150.0) or (k == "props" and along > 1.0 and lat < 20.0): intrude += 1

	var hz_cap_bad: int = 0
	for rv: Variant in (seg1.get("horizon_25d_ribbons", []) as Array):
		if not (rv is Dictionary): continue
		var rd: Dictionary = rv as Dictionary
		if str(rd.get("id", "")) == "horizon_km05_bienhoa_ne_cap": hz_cap_bad += 1; continue
		for pv: Variant in (rd.get("points_xz", []) as Array):
			if pv is Array and (pv as Array).size() >= 2:
				var dx: float = float((pv as Array)[0]) - op.x; var dz: float = float((pv as Array)[1]) - op.z
				if (dx * ot.x + dz * ot.z) > 12.0 and absf(-dx * ot.z + dz * ot.x) < 150.0: hz_cap_bad += 1; break

	ws.call("clear_world"); root.remove_child(ws); ws.free(); ws = null; ws_scr = null
	await process_frame; await process_frame
	_check("Check 2: 2-sector baked mount, >=100 seg_02 MM, RoadsideVergeClutter (0 Near self-cull), 1 Horizon25D & 0 intrusions/FarSkirt",
		scn_ok and init_ok and loaded_cnt == 2 and baked_ok and int(mm_st["mm_valid"]) >= 100 and int(mm_st["mm_valid"]) == int(mm_st["mm_total"]) and verge_ok and hz_ok and intrude == 0 and hz_cap_bad == 0 and riv_blanket == 0,
		"scn=%s init=%s loaded=%d baked=%s mm=%d/%d vg1=%s vg2=%s hz=%s/%s/%s intr=%d hzc=%d riv=%d" % [str(scn_ok), str(init_ok), loaded_cnt, str(baked_ok), int(mm_st["mm_valid"]), int(mm_st["mm_total"]), str(vg1), str(vg2), str(hz_a), str(hz_b), str(hz_c), intrude, hz_cap_bad, riv_blanket])

func _run_check_5_toe3_and_glass() -> void:
	var missing: Array[String] = []; var bad_load: Array[String] = []; var arch_vcol_surfs: int = 0
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	for k: String in NEW_SEG02_GLBS:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p): missing.append(k); continue
		var res: Resource = ResourceLoader.load(p)
		if not (res is PackedScene): bad_load.append(k); continue
		var inst: Node = (res as PackedScene).instantiate(); var sc: int = _count_mesh_surfaces(inst)
		if k == "hero_kcn_bienhoa2_arch_gate" and inst != null: _Batcher._enable_vertex_color_on_node(inst); arch_vcol_surfs = _count_vcol_matte_surfs(inst)
		if inst != null: inst.free()
		if sc <= 0: bad_load.append(k)
	var cat_ok: bool = cat_map.size() >= 171
	var batcher: _Batcher = _Batcher.new(); var wall_mesh: Mesh = batcher._extract_glb_mesh(FACADE_WALL_GLB, false)
	var wall_bound: int = batcher.apply_shared_detail_normal(wall_mesh, 6.0) if wall_mesh != null else -1
	var uv2_mesh: ArrayMesh = ArrayMesh.new(); var st_u2: SurfaceTool = SurfaceTool.new(); st_u2.begin(Mesh.PRIMITIVE_TRIANGLES)
	for vi: int in range(3): st_u2.set_uv(Vector2(float(vi & 1), float(vi >> 1))); st_u2.set_uv2(Vector2(float(vi & 1), float(vi >> 1))); st_u2.add_vertex([Vector3.ZERO, Vector3.RIGHT, Vector3.UP][vi])
	st_u2.commit(uv2_mesh); var m_u2: StandardMaterial3D = StandardMaterial3D.new()
	m_u2.albedo_texture = ImageTexture.create_from_image(Image.create(4, 4, false, Image.FORMAT_RGB8)); m_u2.normal_scale = 0.75; uv2_mesh.surface_set_material(0, m_u2)
	var uv2_bound: int = batcher.apply_shared_detail_normal(uv2_mesh, 6.0)
	var wm: StandardMaterial3D = uv2_mesh.surface_get_material(0) as StandardMaterial3D
	var wall_ok: bool = wall_mesh != null and wall_bound == 0 and uv2_bound == 1 and wm != null and wm.detail_enabled and wm.detail_uv_layer == BaseMaterial3D.DETAIL_UV_2 and wm.normal_scale <= 0.451
	var glass_mesh: ArrayMesh = ArrayMesh.new()
	for sp_v: Variant in [["mat_window_glass", "s0", 0.0, 0.15], ["plain_panel", "glass_pane", 0.0, 0.2], ["facade_glaze", "s2", 0.0, 0.3], ["windshield_front", "s3", 0.0, 0.1], ["chrome_mirror", "s4", 0.85, 0.20]]:
		var sp: Array = sp_v as Array; var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.add_vertex(Vector3.ZERO); st.add_vertex(Vector3.RIGHT); st.add_vertex(Vector3.UP)
		var si: int = glass_mesh.get_surface_count(); st.commit(glass_mesh); var mat: StandardMaterial3D = StandardMaterial3D.new()
		mat.resource_name = str(sp[0]); mat.metallic = float(sp[2]); mat.roughness = float(sp[3]); glass_mesh.surface_set_material(si, mat); glass_mesh.surface_set_name(si, str(sp[1]))
	var glass_bound: int = batcher.apply_shared_detail_normal(glass_mesh, 6.0); batcher.clear()
	_check("Check 5: Catalog (incl. 3 verge tufts), Arch Gate COLOR_0 Baked AO & Rev 6.4 UV2-gated detail-normal / glass skip",
		cat_ok and missing.is_empty() and bad_load.is_empty() and arch_vcol_surfs >= 1 and wall_ok and glass_bound == 0,
		"cat=%d missing=%s bad=%s arch_ao=%d wall_ok=%s(uv1=%d,uv2=%d) glass_bound=%d" % [cat_map.size(), str(missing), str(bad_load), arch_vcol_surfs, str(wall_ok), wall_bound, uv2_bound, glass_bound])

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [24/24]: MULTI-SECTOR seg_02_bienhoa_daugay Km 01 ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	var seg1: Dictionary = _load_json(SEG01_JSON); var seg2: Dictionary = _load_json(SEG02_JSON)
	_run_check_1_manifest(dc, seg1, seg2)

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "kcn_bien_hoa_seg02", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(4): await process_frame
		var pm_init: Node = main_inst.find_child("PauseMenu", true, false)
		if pm_init != null and pm_init.has_method("close_pause"): pm_init.call("close_pause")
		paused = false
		for _p: int in range(20):
			if paused:
				if pm_init != null and pm_init.has_method("close_pause"): pm_init.call("close_pause")
				paused = false
			await physics_frame
		await process_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var fic: Node3D = main_inst.call("get_field_interact_controller") as Node3D if main_inst != null else null
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null
	if ws != null: await _wait_both_sectors_loaded(ws, 8000)

	# CHECK 3: Cross-Sector Seam, Arch Gate Drive-Through, Duong 2A/1 Loops & Live Km 8.0 Turnaround Trigger
	var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"; var ta_pos: Vector3 = Vector3(5609.71, 16.18, -5234.51)
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and hud != null and rg != null and fic != null:
		var init_sec_ok: bool = str((ws.call("get_world_stats") as Dictionary).get("active_sector_id", "")) == SEG02_ID
		var init_lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state

		var s1_node: Node3D = ss.call("get_sector_node", SEG01_ID) as Node3D if ss != null else null
		var s1_dem_col: Object = s1_node.find_child("DemNearTerrainCollision", true, false) if s1_node != null else null
		var poke_res: Vector2i = _sweep_dem_pokes(space, ws, rg, s1_dem_col)
		var seam_ok: bool = (poke_res.x == 0 and poke_res.y == 0); var max_seam_dy: float = 0.0; var prev_ry: float = INF
		for s_probe: float in [5198.0, 5199.5, 5200.0, 5200.5, 5202.0]:
			var sp_s: Dictionary = ws.call("get_spline_sample_at_s", s_probe) as Dictionary
			var pt: Vector3 = (sp_s["pos"] as Vector3) + (sp_s["right"] as Vector3) * 4.5
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 4.0, pt.z), Vector3(pt.x, pt.y - 4.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if rh.is_empty(): seam_ok = false
			else:
				var hy: float = (rh["position"] as Vector3).y
				if is_finite(prev_ry): max_seam_dy = maxf(max_seam_dy, absf(hy - prev_ry))
				prev_ry = hy
		var lim5175: float = 0.0; var lim5220: float = 0.0; var old_ta_gone: bool = true
		for s_g: float in [5175.0, 5178.0, 5200.0, 5220.0]:
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", s_g, 4.5) as Transform3D, 16)
			if _grounded_count(phys) != 4 or phys.global_transform.basis.y.y < 0.99 or float(phys.call("get_integrity_ratio")) < 0.999: seam_ok = false
			if is_equal_approx(s_g, 5175.0): lim5175 = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
			elif is_equal_approx(s_g, 5178.0): fic.call("step_interaction", 0.016); old_ta_gone = str((fic.call("get_active_trigger_info") as Dictionary).get("trigger_id", "")) != "turnaround_km05"
			elif is_equal_approx(s_g, 5220.0): lim5220 = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		seam_ok = seam_ok and max_seam_dy <= 0.15 and absf(lim5175 - 60.0) < 0.5 and absf(lim5220 - 70.0) < 0.5 and old_ta_gone

		var len_3a: float = float(rg.call("get_edge_length", "sr_kcn_bh2_duong3a"))
		var arch_mid: Dictionary = rg.call("sample_edge_frame", "sr_kcn_bh2_duong3a", len_3a * 0.5) as Dictionary
		var headroom_ok: bool = true
		for bay_lat: float in [-5.0, 5.0]:
			var bp: Vector3 = (arch_mid["pos"] as Vector3) + (arch_mid["right"] as Vector3) * bay_lat
			if not _raycast_mask(space, bp + Vector3(0.0, 0.5, 0.0), bp + Vector3(0.0, 6.5, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): headroom_ok = false
		var arch_start: Dictionary = rg.call("sample_edge_frame", "sr_kcn_bh2_duong3a", 5.5) as Dictionary
		hud.set_process(false)
		var dr_r: Vector2 = await _drive_arch_bay(bus_ctrl, phys, ws, hud, arch_start, 5.0, 16.0)
		var dr_l: Vector2 = await _drive_arch_bay(bus_ctrl, phys, ws, hud, arch_start, -5.0, 16.0)
		hud.set_process(true)
		var arch_ok: bool = headroom_ok and dr_r.x >= 14.0 and dr_r.y >= 0.999 and dr_l.x >= 14.0 and dr_l.y >= 0.999 and _grounded_count(phys) == 4

		var e2a: Dictionary = {}
		for ev: Variant in ((seg2.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
			if ev is Dictionary and str((ev as Dictionary).get("id", "")) == "sr_kcn_bh2_duong2a": e2a = ev as Dictionary; break
		var len_2a: float = float(rg.call("get_edge_length", "sr_kcn_bh2_duong2a"))
		var min_r_2a: float = _edge_min_radius_m(e2a); var loops_ok: bool = min_r_2a >= 22.0 and len_2a > 2400.0
		for probe_e: Array in [["sr_kcn_bh2_duong2a", 0.50, 2.2], ["sr_kcn_bh2_duong2a", 0.94, 0.0], ["sr_kcn_bh1_duong1", 0.50, 2.2]]:
			var esmp: Dictionary = rg.call("sample_edge_frame", str(probe_e[0]), float(rg.call("get_edge_length", str(probe_e[0]))) * float(probe_e[1])) as Dictionary
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_frame_xf(esmp, float(probe_e[2])), 16)
			if _grounded_count(phys) != 4 or phys.global_transform.basis.y.y < 0.99 or float(phys.call("get_integrity_ratio")) < 0.999: loops_ok = false

		var tot_len_c3: float = float(ws.call("get_route_total_length"))
		var ta_edge_id: String = "km01_seg05_turnaround_loop" if tot_len_c3 > 24000.0 else ("km03_seg04_turnaround_loop" if tot_len_c3 > 22000.0 else ("km02_seg04_turnaround_loop" if tot_len_c3 > 20000.0 else ("km01_seg04_turnaround_loop" if tot_len_c3 > 18500.0 else ("km03_seg03_turnaround_loop" if tot_len_c3 > 17000.0 else ("km02_seg03_turnaround_loop" if tot_len_c3 > 15000.0 else ("km01_seg03_turnaround_loop" if tot_len_c3 > 13500.0 else ("km05_seg02b_turnaround_loop" if tot_len_c3 > 12000.0 else ("km04_seg02b_turnaround_loop" if tot_len_c3 > 10500.0 else ("km03_seg02b_turnaround_loop" if tot_len_c3 > 9000.0 else "km02_seg02_turnaround_loop")))))))))
		var ta_exp_zone: String = "deo_baoloc_climb" if tot_len_c3 > 24000.0 else ("deo_chuoi" if tot_len_c3 > 22000.0 else ("madagui" if tot_len_c3 > 20000.0 else ("ql20_tan_phu_north" if tot_len_c3 > 18500.0 else ("ql20_dinh_quan_north" if tot_len_c3 > 17000.0 else ("ql20_la_nga_north" if tot_len_c3 > 15000.0 else ("ql20_kiem_tan_north" if tot_len_c3 > 13500.0 else ("ql20_dau_giay" if tot_len_c3 > 12000.0 else ("cua_ngo_ho_nai" if tot_len_c3 > 10500.0 else ("cau_suoi_linh" if tot_len_c3 > 9000.0 else "nga_tu_bon_nuoc")))))))))
		var ta_exp_id: String = "turnaround_seg05_km01" if tot_len_c3 > 24000.0 else ("turnaround_seg04_km03" if tot_len_c3 > 22000.0 else ("turnaround_seg04_km02" if tot_len_c3 > 20000.0 else ("turnaround_seg04_km01" if tot_len_c3 > 18500.0 else ("turnaround_seg03_km03" if tot_len_c3 > 17000.0 else ("turnaround_seg03_km02" if tot_len_c3 > 15000.0 else ("turnaround_seg03_km01" if tot_len_c3 > 13500.0 else ("turnaround_seg02b_km05" if tot_len_c3 > 12000.0 else ("turnaround_seg02b_km04" if tot_len_c3 > 10500.0 else ("turnaround_seg02b_km03" if tot_len_c3 > 9000.0 else "turnaround_seg02_km02")))))))))
		var ta_mid: Dictionary = rg.call("sample_edge_frame", ta_edge_id, float(rg.call("get_edge_length", ta_edge_id)) * 0.5) as Dictionary
		var ta_mid_xf: Transform3D = _make_frame_xf(ta_mid, 0.0); ta_mid_xf.origin -= ws.call("get_route_world_offset") as Vector3
		ws.call("update_focus_position", ta_mid_xf.origin, true)
		for _wta: int in range(8): await process_frame
		ta_mid_xf = _make_frame_xf(ta_mid, 0.0); ta_mid_xf.origin -= ws.call("get_route_world_offset") as Vector3
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ta_mid_xf, 18)
		var ta_zone: String = str((ws.call("get_nearest_route_progress", phys.global_position) as Dictionary).get("zone_id", ""))
		var ta_loop_ok: bool = _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999 and ta_zone == ta_exp_zone
		ta_pos = phys.global_position + (ws.call("get_route_world_offset") as Vector3)
		fic.call("step_interaction", 0.016)
		var ta_id: String = str((fic.call("get_active_trigger_info") as Dictionary).get("trigger_id", ""))
		c3_ok = init_sec_ok and absf(init_lim - 70.0) < 0.5 and seam_ok and arch_ok and loops_ok and ta_loop_ok and ta_id == ta_exp_id
		c3_diag = "sec=%s lim=%.0f seam=%s(dy=%.3f,pokes=%d/%d,l5175=%.0f,l5220=%.0f,no_ta5=%s) arch=%s(hd=%s,R=%.1f/%.2f,L=%.1f/%.2f) loops=%s(R=%.1f,L2a=%.0f) ta=%s(%s,%s)" % [str(init_sec_ok), init_lim, str(seam_ok), max_seam_dy, poke_res.x, poke_res.y, lim5175, lim5220, str(old_ta_gone), str(arch_ok), str(headroom_ok), dr_r.x, dr_r.y, dr_l.x, dr_l.y, str(loops_ok), min_r_2a, len_2a, str(ta_loop_ok), ta_zone, ta_id]
	_check("Check 3: Cross-sector seam (0 DEM pokes, 60->70), Arch Gate (+/-5m, >=6m), Duong 2A (>2400m)/1 & active frontier turnaround", c3_ok, c3_diag)

	# CHECK 4: Phase 0 FieldInteractController Origin Rebase Parity (AUDIT-V020-R2-P2-02)
	var c4_ok: bool = false; var c4_diag: String = "missing Main/FieldInteract"
	if main_inst != null and fic != null and bus_ctrl != null and phys != null:
		var tot_len_c4: float = float(ws.call("get_route_total_length"))
		var ta_exp_id4: String = "turnaround_seg05_km01" if tot_len_c4 > 24000.0 else ("turnaround_seg04_km03" if tot_len_c4 > 22000.0 else ("turnaround_seg04_km02" if tot_len_c4 > 20000.0 else ("turnaround_seg04_km01" if tot_len_c4 > 18500.0 else ("turnaround_seg03_km03" if tot_len_c4 > 17000.0 else ("turnaround_seg03_km02" if tot_len_c4 > 15000.0 else ("turnaround_seg03_km01" if tot_len_c4 > 13500.0 else ("turnaround_seg02b_km05" if tot_len_c4 > 12000.0 else ("turnaround_seg02b_km04" if tot_len_c4 > 10500.0 else ("turnaround_seg02b_km03" if tot_len_c4 > 9000.0 else "turnaround_seg02_km02")))))))))
		main_inst.set_process(false); var prev_fic_off: Vector3 = fic.call("get_world_origin_offset") as Vector3
		var test_off: Vector3 = Vector3(4000.0, 0.0, -3000.0)
		fic.call("set_world_origin_offset", test_off)
		var off_ok: bool = (fic.call("get_world_origin_offset") as Vector3).is_equal_approx(test_off) and fic.position.is_equal_approx(-test_off)
		var saved_xf: Transform3D = phys.global_transform
		bus_ctrl.call("teleport_to_transform", Transform3D(Basis.IDENTITY, ta_pos - test_off)); fic.call("step_interaction", 0.016)
		var hit_id: String = str((fic.call("get_active_trigger_info") as Dictionary).get("trigger_id", ""))
		bus_ctrl.call("teleport_to_transform", Transform3D(Basis.IDENTITY, ta_pos)); fic.call("step_interaction", 0.016)
		var miss_empty: bool = (fic.call("get_active_trigger_info") as Dictionary).is_empty()
		fic.call("set_world_origin_offset", prev_fic_off)
		var reset_ok: bool = (fic.call("get_world_origin_offset") as Vector3).is_equal_approx(prev_fic_off) and fic.position.is_equal_approx(-prev_fic_off)
		bus_ctrl.call("teleport_to_transform", saved_xf); main_inst.set_process(true)
		c4_ok = off_ok and hit_id == ta_exp_id4 and miss_empty and reset_ok
		c4_diag = "off=%s hit=%s miss=%s reset=%s" % [str(off_ok), hit_id, str(miss_empty), str(reset_ok)]
	_check("Check 4: FieldInteractController origin-offset rebase parity (AUDIT-V020-R2-P2-02)", c4_ok, c4_diag)

	# CHECK 6: Live Forward Mobile Vulkan Perf & Night Lighting on seg_02 (+ optional capture + 0 orphans)
	var c6_perf_ok: bool = true; var night_ok: bool = false; var cap_ok: bool = true
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var mir_lights: int = -1
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null and rg != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var spots: Array = [
			["seam", ws.call("get_clear_lane_transform", 5220.0, 4.5)],
			["arch", _make_frame_xf(rg.call("sample_edge_frame", "sr_kcn_bh2_duong3a", 4.0), 5.0)],
			["silo", ws.call("get_clear_lane_transform", 5600.0, 4.5)],
			["duong2a", _make_frame_xf(rg.call("sample_edge_frame", "sr_kcn_bh2_duong2a", float(rg.call("get_edge_length", "sr_kcn_bh2_duong2a")) * 0.5), 2.2)],
			["km62", ws.call("get_clear_lane_transform", 6150.0, 4.5)],
		]
		var do_cap: bool = (not is_headless) and (not capture_dir.is_empty())
		if do_cap: DirAccess.make_dir_recursive_absolute(capture_dir)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
		var pm_cap: Node = main_inst.find_child("PauseMenu", true, false)
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, "day"], [_GC.TimePreset.SUNSET, false, "sunset"], [_GC.TimePreset.NIGHT, true, "night"]]:
			if paused:
				if pm_cap != null and pm_cap.has_method("close_pause"): pm_cap.call("close_pause")
				paused = false
			env_l.call("set_time_preset", int(st_cfg[0])); bus_ctrl.call("set_headlights", bool(st_cfg[1])); bus_ctrl.call("set_high_beam", bool(st_cfg[1]))
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				mir_lights = _count_mirror_lights(main_inst); night_ok = (sun != null and not sun.shadow_enabled and mir_lights == 0)
			if not is_headless:
				for sp_item: Array in spots:
					var sp_tag: String = str(sp_item[0])
					if paused:
						if pm_cap != null and pm_cap.has_method("close_pause"): pm_cap.call("close_pause")
						paused = false
					bus_ctrl.call("teleport_to_transform", sp_item[1] as Transform3D); ws.call("update_focus_position", phys.global_position, true)
					cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					if do_cap and ((str(st_cfg[2]) == "day" and sp_tag != "duong2a") or (str(st_cfg[2]) == "sunset" and sp_tag == "duong2a") or (str(st_cfg[2]) == "night" and (sp_tag == "arch" or sp_tag == "silo"))):
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("seg02_%s_%s.png" % [sp_tag, str(st_cfg[2])])))
					if do_cap and str(st_cfg[2]) == "day" and (sp_tag == "arch" or sp_tag == "silo"):
						cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
						for _c3: int in range(3): await process_frame
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("seg02_%s_3p_day.png" % sp_tag)))
						cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		if not is_headless:
			c6_perf_ok = peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 325000 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			print("  [INFO] Live Vulkan seg_02 5-spot Day/Sunset/Night: peak_DC=%d(<=305) peak_1P_Prims=%d(<=325k) peak_VRAM=%.1fMB(<=230) mirror_lights=%d" % [peak_dc, peak_prims, peak_vram_mb, mir_lights])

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

	await _run_check_2_streamer(seg1)
	_run_check_5_toe3_and_glass()
	for _tf2: int in range(2): await process_frame

	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Check 6: Live Vulkan perf/night lighting (DC<=305, Prims<=325k, VRAM<=230MB, 0 night sun shadows/mirror lights) & 0 orphans",
		c6_perf_ok and night_ok and cap_ok and orphan_delta == 0,
		"headless=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(mir=%d) cap=%s orph=%d" % [str(is_headless), str(c6_perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), mir_lights, str(cap_ok), orphan_delta])
	print("=== BSVN SEG_02 KM01 MULTISECTOR SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
