extends SceneTree

# Pillar 4 Automated 3D Rendered-Mesh Raycast Audit & Dual-Scale Rev 6.6 Capture Harness.
# CLI: --rendering-driver vulkan --rendering-method mobile
#      --script res://tools/qa/qa_world_raycast_audit.gd --
#      --sector=seg_05_deo_baoloc --prev-sector=seg_04_tanphu_madagui
#      --out-dir=<abs_path> [--mode=full|quick] [--route=rt01_saigon_dalat]

const _GC := preload("res://core/GameConstants.gd")
const _Shots := preload("res://tools/qa/qa_world_shot_catalog.gd")

const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const RT01_DIST_PCK: String = "res://dist/dlc/pack_rt01_saigon_dalat.pck"
const QA_RAYCAST_ALL_LAYER: int = 1 << 19
const QA_RAYCAST_TERRAIN_LAYER: int = 1 << 20
const MAX_REPORT_VIOLATIONS: int = 120

const AIRBORNE_EXCLUDE_KW: PackedStringArray = [
	"wire", "span", "overhead", "gantry_sign", "bridge_sign", "rooftop", "ac_unit",
	"lantern", "catenary", "vista_marker", "trigger", "light_pool", "hyacinth",
	"river_buoy", "bridge_lamp", "bridge_camera", "median_lamp", "floating_raft",
	"raft_cluster", "fishing_boat", "barge", "old_bridge", "viaduct", "overpass",
	"kit_toe3_roof", "kit_toe3_awning", "kit_toe3_balcony", "highmast",
	"river_reeds", "valley_mist", "horizon", "gantry_qcvn", "gateway_gantry",
	"border_gantry", "portal_gantry", "banner",
]
const FOLIAGE_KW: PackedStringArray = [
	"tree_", "forest_", "shrub_", "grass_", "foliage_", "bush", "fern",
	"bamboo", "banana", "palm", "treeline", "hedge", "understory",
]
const WIDE_FOOTPRINT_KW: PackedStringArray = [
	"forest_", "treeline", "shrub_", "belt2_", "belt3_", "kit_", "hero_",
	"shophouse", "house_", "factory", "warehouse", "carpet", "massif",
	"cliff", "buttress", "gabion", "fence", "parked_", "traffic_",
]
const RETAINING_WALL_KW: PackedStringArray = [
	"buttress_wall", "retaining_wall", "gabion", "basalt_cliff", "rock_cut_cliff",
]
const SLOPE_DRAPE_WIDE_KW: PackedStringArray = [
	"macro_jungle_carpet", "belt3_canopy_strip", "baoloc_wet_basalt_cliff",
	"pass_concrete_buttress_wall", "granite_boulder_cluster", "rock_cut_cliff",
]

var _had_save: bool = false
var _orig_save: String = ""
var _saved_prof: Dictionary = {}
var _vm_resumes: int = 0
var _active_ws: Node = null


func _initialize() -> void:
	call_deferred("_run_audit")


func _parse_args() -> Dictionary:
	var cfg: Dictionary = {"sector": "seg_05_deo_baoloc", "prev_sector": "seg_04_tanphu_madagui", "out_dir": "", "mode": "full", "route": "rt01_saigon_dalat"}
	var args: PackedStringArray = OS.get_cmdline_user_args(); args.append_array(OS.get_cmdline_args())
	var i: int = 0
	while i < args.size():
		var a: String = args[i].strip_edges()
		if a.begins_with("--sector="): cfg["sector"] = a.substr(9).strip_edges()
		elif a == "--sector" and i + 1 < args.size(): i += 1; cfg["sector"] = args[i].strip_edges()
		elif a.begins_with("--prev-sector="): cfg["prev_sector"] = a.substr(14).strip_edges()
		elif a == "--prev-sector" and i + 1 < args.size(): i += 1; cfg["prev_sector"] = args[i].strip_edges()
		elif a.begins_with("--out-dir="): cfg["out_dir"] = a.substr(10).strip_edges()
		elif a == "--out-dir" and i + 1 < args.size(): i += 1; cfg["out_dir"] = args[i].strip_edges()
		elif a.begins_with("--mode="): cfg["mode"] = a.substr(7).strip_edges().to_lower()
		elif a == "--mode" and i + 1 < args.size(): i += 1; cfg["mode"] = args[i].strip_edges().to_lower()
		elif a.begins_with("--route="): cfg["route"] = a.substr(8).strip_edges()
		elif a == "--route" and i + 1 < args.size(): i += 1; cfg["route"] = args[i].strip_edges()
		i += 1
	if str(cfg["out_dir"]).is_empty(): cfg["out_dir"] = ProjectSettings.globalize_path("user://qa_world_audit_out")
	return cfg


func _run_audit() -> void:
	var cfg: Dictionary = _parse_args()
	var sector_id: String = str(cfg["sector"]); var prev_sid: String = str(cfg["prev_sector"])
	var out_dir: String = str(cfg["out_dir"]); var mode: String = str(cfg["mode"]); var route_id: String = str(cfg["route"])
	DirAccess.make_dir_recursive_absolute(out_dir)

	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	if not is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED); DisplayServer.window_set_size(Vector2i(1280, 720))
	root.size = Vector2i(1280, 720); await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	print("=== BSVN PILLAR 4 WORLD RAYCAST & DUAL-SCALE AUDIT (sector=%s, prev=%s, mode=%s) ===" % [sector_id, prev_sid, mode])
	_backup_profile(); _ensure_rt01_mounted(route_id)

	var ps: Node = root.get_node_or_null("ProfileState")
	if ps != null:
		ps.call("reset_to_defaults"); ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high")
		ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": route_id, "zone_id": _resolve_zone_for_sector(route_id, sector_id), "time_preset": _GC.TimePreset.DAY, "wet": false})

	var main_ps: PackedScene = load(MAIN_SCENE_PATH) as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst == null:
		_restore_profile(); print("SUMMARY: STATUS=FAIL REASON=main_instantiate_failed"); quit(1); return
	root.add_child(main_inst); current_scene = main_inst
	for _f: int in range(6): await process_frame
	for _p: int in range(18): _ensure_unpaused(); await physics_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node; _active_ws = ws
	var bus_c: Node = main_inst.call("get_bus_controller") as Node
	var phys: Node3D = bus_c.call("get_physics") as Node3D if bus_c != null else null
	var cam_rig: Node = bus_c.call("get_camera_rig") as Node if bus_c != null else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null

	await _wait_sector_ready(sector_id, 10000)
	var sec_node: Node3D = ss.call("get_sector_node", sector_id) as Node3D if ss != null else null

	# 1. Automated 3D Raycast World Integrity Sweep against TRUE rendered GPU meshes
	var sweep: Dictionary = {}; var veh_route_pos: Vector3 = Vector3.ZERO; var has_veh: bool = false
	if sec_node != null and phys != null and ss != null:
		var qa_col_root := Node3D.new(); qa_col_root.name = "QaRaycastSurfaceColliders"
		ws.get_parent().add_child(qa_col_root)
		var surf_counts: Dictionary = _build_true_mesh_colliders(ss, qa_col_root)
		await physics_frame; await physics_frame
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
		var veh_out: Dictionary = {"found": false, "route_pos": Vector3.ZERO}
		sweep = _run_raycast_sweep(sec_node, space, rg, roff, surf_counts, veh_out)
		has_veh = bool(veh_out["found"]); veh_route_pos = veh_out["route_pos"] as Vector3
		qa_col_root.get_parent().remove_child(qa_col_root); qa_col_root.free()
		await physics_frame
	else:
		sweep = {"ok": false, "reason": "sector_node_missing", "p1_count": 1, "p2_count": 0}

	# 2. Dual-Scale Rev 6.6 + 360-deg + Street View 1:1 + Cross-Sector Regression Captures
	var specs: Array[Dictionary] = _Shots.build_shot_specs(
		sector_id, prev_sid, mode, _get_sector_s_bounds(rg, sector_id),
		_get_sector_s_bounds(rg, prev_sid) if not prev_sid.is_empty() else Vector2.ZERO,
		veh_route_pos, has_veh
	)
	var shot_res: Dictionary = await _Shots.capture_shot_matrix(
		self, out_dir, is_headless, ws, bus_c, phys, hud, cam_rig, env_l, specs,
		Callable(self, "_ensure_unpaused"), Callable(self, "_wait_sector_ready")
	)

	# 3. Spotless teardown & 0-orphan verification
	_active_ws = null; ws = null; bus_c = null; phys = null; cam_rig = null; env_l = null; hud = null; ss = null; rg = null; sec_node = null
	if current_scene == main_inst: current_scene = null
	root.remove_child(main_inst); main_inst.queue_free(); main_inst = null; main_ps = null
	_restore_profile()
	for _df: int in range(8): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	var p1_cnt: int = int(sweep.get("p1_count", 0)); var p2_cnt: int = int(sweep.get("p2_count", 0))
	var shot_fail: int = int(shot_res.get("failed_count", 0))
	var overall_ok: bool = (p1_cnt == 0) and (shot_fail == 0) and (orphan_delta == 0)
	var report: Dictionary = {
		"sector": sector_id, "prev_sector": prev_sid, "route": route_id, "mode": mode,
		"is_headless": is_headless, "passed": overall_ok,
		"orphan_delta": orphan_delta, "vm_focus_resumes": _vm_resumes,
		"thresholds": {"float_p1_m": _GC.QA_WORLD_RAYCAST_FLOAT_P1_M, "float_p2_m": 0.15, "slope_gap_p1_m": _GC.QA_WORLD_RAYCAST_SLOPE_GAP_P1_M},
		"raycast_sweep": sweep, "visual_captures": shot_res,
	}
	var rep_path: String = out_dir.path_join("qa_world_raycast_report.json")
	var rf: FileAccess = FileAccess.open(rep_path, FileAccess.WRITE)
	if rf != null: rf.store_string(JSON.stringify(report, "  ")); rf.close()

	print("SUMMARY: STATUS=%s SECTOR=%s SWEPT=%d P1=%d P2=%d PIERCE=%d SLOPE_GAPS=%d SHOTS=%d/%d ORPHANS=%d REPORT=%s" % [
		"PASS" if overall_ok else "FAIL", sector_id, int(sweep.get("total_swept", 0)),
		p1_cnt, p2_cnt, int(sweep.get("piercing_p1", 0)), int(sweep.get("slope_gap_p1", 0)),
		int(shot_res.get("captured_count", 0)), specs.size() if not is_headless else 0, orphan_delta, rep_path
	])
	quit(0 if overall_ok else 1)


func _build_true_mesh_colliders(ss: Node, col_root: Node3D) -> Dictionary:
	var counts: Dictionary = {"terrain_near": 0, "terrain_far": 0, "road": 0, "paved_lot": 0, "bridge_deck": 0, "structure": 0}
	var sec_cont: Node = ss.get_node_or_null("SectorsContainer")
	if sec_cont != null: _walk_ground_meshes(sec_cont, col_root, counts)
	return counts


func _walk_ground_meshes(node: Node, col_root: Node3D, counts: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	if node.name in ["Horizon25DBackdrop", "LampRoadGlowPools", "HeroPOIs", "BatchedMultiMeshes", "RoadsideVergeClutter", "CityDepthLayers", "PooledLampRig"]:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.visible and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var kind: String = _classify_surface_mesh(mi)
			if not kind.is_empty():
				var shape: ConcavePolygonShape3D = mi.mesh.create_trimesh_shape()
				if shape != null and shape.get_faces().size() >= 3:
					var sb := StaticBody3D.new(); sb.name = "QaSurf_%s_%d" % [kind, col_root.get_child_count()]
					sb.collision_layer = QA_RAYCAST_ALL_LAYER | (QA_RAYCAST_TERRAIN_LAYER if (kind in ["terrain_near", "terrain_far", "road", "paved_lot"]) else 0)
					sb.collision_mask = 0; sb.set_meta("qa_surf_kind", kind); sb.set_meta("qa_mesh_name", mi.name)
					var cs := CollisionShape3D.new(); cs.shape = shape; sb.add_child(cs); col_root.add_child(sb)
					sb.global_transform = mi.global_transform; counts[kind] = int(counts.get(kind, 0)) + 1
	for ch: Node in node.get_children(): _walk_ground_meshes(ch, col_root, counts)


static func _classify_surface_mesh(mi: MeshInstance3D) -> String:
	var nm: String = mi.name.to_lower()
	var pnm: String = mi.get_parent().name.to_lower() if mi.get_parent() != null else ""
	var mk: String = str(mi.get_meta("bsvn_mat_key", "")).to_lower()
	for skip_kw: String in ["markings", "delineator", "lamp", "glow", "mist", "horizon", "water", "wire", "cable", "railing", "guardrail", "planter"]:
		if nm.contains(skip_kw): return ""
	if nm.begins_with("demnearterrain"): return "terrain_near"
	if nm.begins_with("demfarvistaskirt"): return "terrain_far"
	if nm.begins_with("urbanground_concrete") or nm.begins_with("urbanground_brick") or nm.begins_with("urbanground_asphalt") or nm.begins_with("roadsidewalks") or nm.begins_with("roadsurface_plaza") or (nm.begins_with("merged_") and (mk == "yard_concrete" or mk == "vn_brick_sidewalk")):
		return "paved_lot"
	if nm.begins_with("roadsurface_") or nm.begins_with("junction") or pnm.contains("roadjunction") or (nm.begins_with("merged_") and mk == "asphalt"):
		return "road"
	if nm.begins_with("bridgeconcrete") or nm.begins_with("bridgespan"): return "bridge_deck"
	if nm.begins_with("roadcurbs") or nm.begins_with("roadshoulders") or nm.begins_with("roadjerseymedian") or nm.begins_with("riverbankrevetment") or nm.begins_with("buildingplinth") or pnm.contains("buildingfoundationplinths") or nm.begins_with("underpassconcrete") or nm.begins_with("bridgeabutment") or (nm.begins_with("merged_") and (mk == "median" or mk == "curb" or mk == "gravel_shoulder")):
		return "structure"
	return ""


func _run_raycast_sweep(sec_node: Node3D, space: PhysicsDirectSpaceState3D, rg: RefCounted, roff: Vector3, surf_counts: Dictionary, veh_out: Dictionary) -> Dictionary:
	var curbs: PackedVector2Array = PackedVector2Array()
	_collect_curbs_and_vehicle(sec_node, roff, curbs, veh_out)
	var acc: Dictionary = {
		"total_swept": 0, "skipped_airborne": 0, "missed_ground": 0,
		"float_p1": 0, "float_p2": 0, "piercing_p1": 0, "slope_gap_p1": 0,
		"max_float_m": 0.0, "max_slope_gap_m": 0.0,
		"p1_by_asset": {}, "p1_violations": [] as Array, "p2_violations": [] as Array,
	}
	_sweep_scenery_nodes(sec_node, space, rg, roff, curbs, acc)
	_sweep_guardrail_and_abutment_feet(sec_node, space, roff, acc)
	var p1_total: int = int(acc["float_p1"]) + int(acc["piercing_p1"]) + int(acc["slope_gap_p1"])
	return {
		"ok": p1_total == 0, "rendered_surface_colliders": surf_counts,
		"total_swept": int(acc["total_swept"]), "skipped_airborne": int(acc["skipped_airborne"]),
		"missed_ground": int(acc["missed_ground"]), "p1_count": p1_total, "p2_count": int(acc["float_p2"]),
		"float_p1": int(acc["float_p1"]), "float_p2": int(acc["float_p2"]),
		"piercing_p1": int(acc["piercing_p1"]), "slope_gap_p1": int(acc["slope_gap_p1"]),
		"max_float_m": snappedf(float(acc["max_float_m"]), 0.001),
		"max_slope_gap_m": snappedf(float(acc["max_slope_gap_m"]), 0.001),
		"p1_by_asset": acc["p1_by_asset"],
		"p1_violations": acc["p1_violations"], "p2_violations": acc["p2_violations"],
	}


func _collect_curbs_and_vehicle(node: Node, roff: Vector3, curbs: PackedVector2Array, veh_out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", mmi.name)).to_lower(); var cnt: int = mmi.multimesh.instance_count
			if pt.contains("planter_curb") or pt.contains("tree_planter"):
				for i: int in range(cnt):
					var wp: Vector3 = (mmi.global_transform * mmi.multimesh.get_instance_transform(i)).origin
					curbs.append(Vector2(wp.x, wp.z))
			elif not bool(veh_out["found"]) and cnt > 0 and (pt.contains("traffic_vn_box_truck") or pt.contains("traffic_vn_suv") or pt.contains("traffic_vn_sedan") or pt.contains("parked_coach")):
				veh_out["found"] = true; veh_out["route_pos"] = (mmi.global_transform * mmi.multimesh.get_instance_transform(0)).origin + roff
	for ch: Node in node.get_children(): _collect_curbs_and_vehicle(ch, roff, curbs, veh_out)


func _sweep_scenery_nodes(node: Node, space: PhysicsDirectSpaceState3D, rg: RefCounted, roff: Vector3, curbs: PackedVector2Array, acc: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.mesh != null and mmi.multimesh.instance_count > 0:
			var atype: String = str(mmi.get_meta("bsvn_prop_type", mmi.name)).to_lower()
			var maabb: AABB = mmi.multimesh.mesh.get_aabb(); var cnt: int = mmi.multimesh.instance_count
			if _has_kw(atype, AIRBORNE_EXCLUDE_KW): acc["skipped_airborne"] = int(acc["skipped_airborne"]) + cnt
			else:
				for i: int in range(cnt):
					_audit_single_instance(atype, mmi.global_transform * mmi.multimesh.get_instance_transform(i), maabb, space, rg, roff, curbs, acc)
		return
	if node is Node3D and node.name.to_lower().begins_with("heropoi_"):
		var hname: String = node.name.to_lower()
		if _has_kw(hname, AIRBORNE_EXCLUDE_KW): acc["skipped_airborne"] = int(acc["skipped_airborne"]) + 1
		else: _audit_single_instance(hname, (node as Node3D).global_transform, _node_local_aabb(node, Transform3D.IDENTITY, true), space, rg, roff, curbs, acc)
		return
	for ch: Node in node.get_children(): _sweep_scenery_nodes(ch, space, rg, roff, curbs, acc)


func _sample_true_ground(space: PhysicsDirectSpaceState3D, wx: float, wz: float, base_y: float, top_y: float) -> Dictionary:
	var h_terr: Dictionary = _raycast(space, Vector3(wx, maxf(top_y, base_y) + 22.0, wz), Vector3(wx, base_y - 45.0, wz), QA_RAYCAST_TERRAIN_LAYER)
	var h_loc: Dictionary = _raycast(space, Vector3(wx, base_y + 2.5, wz), Vector3(wx, base_y - 45.0, wz), QA_RAYCAST_ALL_LAYER)
	if h_terr.is_empty(): return h_loc
	if h_loc.is_empty(): return h_terr
	return h_loc if (h_loc["position"] as Vector3).y > (h_terr["position"] as Vector3).y else h_terr


func _audit_single_instance(atype: String, wxf: Transform3D, maabb: AABB, space: PhysicsDirectSpaceState3D, rg: RefCounted, roff: Vector3, curbs: PackedVector2Array, acc: Dictionary) -> void:
	acc["total_swept"] = int(acc["total_swept"]) + 1
	var cx: float = maabb.position.x + maabb.size.x * 0.5; var cz: float = maabb.position.z + maabb.size.z * 0.5
	var bot_y_l: float = maabb.position.y; var top_y_l: float = maabb.position.y + maabb.size.y
	var bc_w: Vector3 = wxf * Vector3(cx, bot_y_l, cz); var top_w_y: float = (wxf * Vector3(cx, top_y_l, cz)).y
	var hit: Dictionary = _sample_true_ground(space, bc_w.x, bc_w.z, minf(bc_w.y, wxf.origin.y), maxf(top_w_y, wxf.origin.y))
	if hit.is_empty(): acc["missed_ground"] = int(acc["missed_ground"]) + 1; return
	var hit_y: float = (hit["position"] as Vector3).y
	var hit_kind: String = str(hit["collider"].get_meta("qa_surf_kind", "")); var hit_mesh: String = str(hit["collider"].get_meta("qa_mesh_name", ""))
	var center_float: float = bc_w.y - hit_y
	var worst_float: float = center_float
	var min_contact_float: float = center_float
	var is_slope_drape: bool = _has_kw(atype, SLOPE_DRAPE_WIDE_KW)
	var is_toe_backed_wall: bool = atype.contains("buttress_wall") or atype.contains("basalt_cliff")

	var is_single_tree: bool = (atype.begins_with("tree_") or atype.contains("palm")) and not atype.contains("treeline")
	var span_xz: float = maxf(maabb.size.x * wxf.basis.x.length(), maabb.size.z * wxf.basis.z.length())
	if (not is_single_tree) and (span_xz >= 4.0 or _has_kw(atype, WIDE_FOOTPRINT_KW)):
		var hx: float = maabb.size.x * 0.5 * 0.78; var hz: float = maabb.size.z * 0.5 * 0.78
		for c_off: Vector3 in [Vector3(cx - hx, bot_y_l, cz - hz), Vector3(cx + hx, bot_y_l, cz - hz), Vector3(cx - hx, bot_y_l, cz + hz), Vector3(cx + hx, bot_y_l, cz + hz)]:
			var cw: Vector3 = wxf * c_off
			var ch_hit: Dictionary = _sample_true_ground(space, cw.x, cw.z, minf(cw.y, wxf.origin.y), maxf(top_w_y, cw.y))
			if not ch_hit.is_empty():
				var cf: float = cw.y - (ch_hit["position"] as Vector3).y
				min_contact_float = minf(min_contact_float, cf)
				if cf > worst_float:
					worst_float = cf; hit_kind = str(ch_hit["collider"].get_meta("qa_surf_kind", hit_kind)); hit_mesh = str(ch_hit["collider"].get_meta("qa_mesh_name", hit_mesh))

	# Slope-draping mountain carpets/cliffs (>=16m wide on 35-55 deg ridges) fail P1 when their
	# true contact (center & full-footprint min contact) floats off the rendered mesh, while
	# single-corner overhang over a steep gully is logged as P2 advisory for 360-deg visual check.
	var eval_float_p1: float = worst_float
	var p1_thresh: float = _GC.QA_WORLD_RAYCAST_FLOAT_P1_M
	if is_slope_drape:
		eval_float_p1 = minf(center_float, min_contact_float) if center_float > p1_thresh else center_float
		if is_toe_backed_wall:
			p1_thresh = maxf(p1_thresh, _GC.QA_WORLD_RAYCAST_TOE_WALL_P1_M)

	acc["max_float_m"] = maxf(float(acc["max_float_m"]), maxf(0.0, eval_float_p1))
	if eval_float_p1 > p1_thresh:
		acc["float_p1"] = int(acc["float_p1"]) + 1
		_bump_p1_by_asset(acc, "floating_asset", atype)
		_push_violation(acc["p1_violations"] as Array, "P1", "floating_asset", atype, eval_float_p1, hit_kind + ":" + hit_mesh, wxf.origin + roff)
	elif eval_float_p1 > 0.15 or (is_slope_drape and worst_float > 3.0):
		acc["float_p2"] = int(acc["float_p2"]) + 1
		_push_violation(acc["p2_violations"] as Array, "P2", "minor_float_or_slope_overhang", atype, worst_float, hit_kind + ":" + hit_mesh, wxf.origin + roff)

	if _has_kw(atype, FOLIAGE_KW) and (hit_kind == "paved_lot" or hit_kind == "road") and absf(hit_y - wxf.origin.y) <= 1.25:
		var p2: Vector2 = Vector2(wxf.origin.x, wxf.origin.z); var in_curb: bool = false
		for cp: Vector2 in curbs:
			if p2.distance_squared_to(cp) <= 1.5625: in_curb = true; break
		var is_med_shrub: bool = false
		if not in_curb and atype.begins_with("shrub_") and rg != null and rg.has_method("query_nearest_drivable_surface"):
			var nq: Dictionary = rg.call("query_nearest_drivable_surface", p2 + Vector2(roff.x, roff.z)) as Dictionary
			is_med_shrub = bool(nq.get("found", false)) and float(nq.get("dist_m", INF)) <= 2.6
		if not in_curb and not is_med_shrub:
			acc["piercing_p1"] = int(acc["piercing_p1"]) + 1
			_bump_p1_by_asset(acc, "foliage_piercing_concrete_or_road", atype)
			_push_violation(acc["p1_violations"] as Array, "P1", "foliage_piercing_concrete_or_road", atype, hit_y - wxf.origin.y, hit_kind + ":" + hit_mesh, wxf.origin + roff)

	if _has_kw(atype, RETAINING_WALL_KW):
		var th: Dictionary = _raycast(space, Vector3(bc_w.x, maxf(top_w_y, bc_w.y) + 12.0, bc_w.z), Vector3(bc_w.x, bc_w.y - 30.0, bc_w.z), QA_RAYCAST_ALL_LAYER)
		if not th.is_empty():
			var gap: float = bc_w.y - (th["position"] as Vector3).y
			var wall_gap_p1: float = _GC.QA_WORLD_RAYCAST_TOE_WALL_P1_M if is_toe_backed_wall else _GC.QA_WORLD_RAYCAST_SLOPE_GAP_P1_M
			acc["max_slope_gap_m"] = maxf(float(acc["max_slope_gap_m"]), maxf(0.0, gap))
			if gap > wall_gap_p1:
				acc["slope_gap_p1"] = int(acc["slope_gap_p1"]) + 1
				_bump_p1_by_asset(acc, "slope_wall_foot_gap", atype)
				_push_violation(acc["p1_violations"] as Array, "P1", "slope_wall_foot_gap", atype, gap, "terrain", wxf.origin + roff)


func _sweep_guardrail_and_abutment_feet(node: Node, space: PhysicsDirectSpaceState3D, roff: Vector3, acc: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D; var nm: String = mi.name.to_lower(); var mk: String = str(mi.get_meta("bsvn_mat_key", "")).to_lower()
		var is_rail: bool = nm.contains("guardrail") or (nm.begins_with("merged_") and mk == "guardrail")
		var is_abut: bool = nm.contains("bridgeabutment")
		if (is_rail or is_abut) and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var arr: Array = mi.mesh.surface_get_arrays(0)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX] as PackedVector3Array if (arr.size() > Mesh.ARRAY_VERTEX and arr[Mesh.ARRAY_VERTEX] is PackedVector3Array) else PackedVector3Array()
			var bins: Dictionary = {}; var xf: Transform3D = mi.global_transform
			for v: Vector3 in verts:
				var wv: Vector3 = xf * v; var bk: Vector2i = Vector2i(int(floor(wv.x / 10.0)), int(floor(wv.z / 10.0)))
				if not bins.has(bk) or wv.y < (bins[bk] as Vector3).y: bins[bk] = wv
			var mask_use: int = QA_RAYCAST_ALL_LAYER if is_rail else QA_RAYCAST_TERRAIN_LAYER
			for bk_v: Variant in bins.keys():
				var bp: Vector3 = bins[bk_v] as Vector3
				var th: Dictionary = _raycast(space, Vector3(bp.x, bp.y + 4.0, bp.z), Vector3(bp.x, bp.y - 20.0, bp.z), mask_use)
				if not th.is_empty():
					var gap: float = bp.y - (th["position"] as Vector3).y
					acc["max_slope_gap_m"] = maxf(float(acc["max_slope_gap_m"]), maxf(0.0, gap))
					if gap > _GC.QA_WORLD_RAYCAST_SLOPE_GAP_P1_M:
						acc["slope_gap_p1"] = int(acc["slope_gap_p1"]) + 1
						_bump_p1_by_asset(acc, "guardrail_or_abutment_foot_gap", mi.name)
						_push_violation(acc["p1_violations"] as Array, "P1", "guardrail_or_abutment_foot_gap", mi.name, gap, "terrain", bp + roff)
	for ch: Node in node.get_children(): _sweep_guardrail_and_abutment_feet(ch, space, roff, acc)


static func _bump_p1_by_asset(acc: Dictionary, kind: String, asset: String) -> void:
	var m: Dictionary = acc["p1_by_asset"] as Dictionary
	var key: String = "%s|%s" % [kind, asset]
	m[key] = int(m.get(key, 0)) + 1


static func _raycast(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary:
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))

static func _has_kw(s: String, kws: PackedStringArray) -> bool:
	for kw: String in kws:
		if s.contains(kw): return true
	return false

static func _push_violation(arr: Array, sev: String, kind: String, asset: String, val_m: float, surf: String, pos: Vector3) -> void:
	if arr.size() < MAX_REPORT_VIOLATIONS:
		arr.append({"severity": sev, "kind": kind, "asset": asset, "value_m": snappedf(val_m, 0.001), "surface": surf, "pos": [snappedf(pos.x, 0.01), snappedf(pos.y, 0.01), snappedf(pos.z, 0.01)]})

static func _node_local_aabb(node: Node, px: Transform3D, is_root: bool) -> AABB:
	var out := AABB(); var has_a: bool = false
	var xf: Transform3D = Transform3D.IDENTITY if is_root else (px * (node as Node3D).transform if node is Node3D else px)
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var a: AABB = (node as MeshInstance3D).mesh.get_aabb()
		if a.size.length_squared() > 1e-6:
			for ci: int in range(8):
				var wc: Vector3 = xf * a.get_endpoint(ci)
				out = AABB(wc, Vector3.ZERO) if not has_a else out.expand(wc); has_a = true
	for ch: Node in node.get_children():
		var ca: AABB = _node_local_aabb(ch, xf, false)
		if ca.size.length_squared() > 1e-6: out = ca if not has_a else out.merge(ca); has_a = true
	return out if has_a else AABB(Vector3(-1.0, 0.0, -1.0), Vector3(2.0, 3.0, 2.0))

func _ensure_unpaused() -> void:
	if current_scene != null and is_instance_valid(current_scene):
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible):
			pm.call("close_pause"); _vm_resumes += 1
	if paused: paused = false; _vm_resumes += 1

func _wait_sector_ready(sid: String, timeout_ms: int = 8000) -> void:
	if _active_ws == null or not is_instance_valid(_active_ws) or sid.is_empty(): return
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		_ensure_unpaused(); await process_frame
		var st: Dictionary = _active_ws.call("get_world_stats") as Dictionary
		var lids: PackedStringArray = st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		if int(st.get("pending_sector_loads", 0)) == 0 and lids.has(sid): return
		OS.delay_msec(10)

func _ensure_rt01_mounted(route_id: String) -> void:
	if route_id != "rt01_saigon_dalat" or ResourceLoader.exists("res://assets/routes_baked/rt01_saigon_dalat/seg_05_deo_baoloc.scn"): return
	var abs_pck: String = ProjectSettings.globalize_path(RT01_DIST_PCK)
	if FileAccess.file_exists(abs_pck) and ProjectSettings.load_resource_pack(abs_pck, false):
		var dc: Node = root.get_node_or_null("DataCatalog")
		if dc != null and dc.has_method("refresh_from_mounted_dlc"): dc.call("refresh_from_mounted_dlc")

func _resolve_zone_for_sector(route_id: String, sector_id: String) -> String:
	if sector_id == "seg_05_deo_baoloc": return "deo_baoloc_foot"
	if sector_id == "seg_04_tanphu_madagui": return "deo_chuoi"
	var dc: Node = root.get_node_or_null("DataCatalog")
	var det: Dictionary = dc.call("load_route_detail", route_id) as Dictionary if (dc != null and dc.has_method("load_route_detail")) else {}
	var zones: Dictionary = det.get("zones", {}) as Dictionary
	for zk: Variant in zones.keys():
		if str((zones[zk] as Dictionary).get("sector_id", "")) == sector_id: return str(zk)
	return str(det.get("default_spawn_zone", "bxmd_moi"))

static func _get_sector_s_bounds(rg: RefCounted, sector_id: String) -> Vector2:
	if rg == null or sector_id.is_empty(): return Vector2(0.0, 1000.0)
	var m: Dictionary = rg.call("get_sector_meta", sector_id) as Dictionary
	return Vector2(float(m.get("s_start_m", 0.0)), float(m.get("s_end_m", 1000.0)))

func _backup_profile() -> void:
	var ps: Node = root.get_node_or_null("ProfileState")
	_had_save = FileAccess.file_exists(_GC.SAVE_FILE_PATH)
	_orig_save = FileAccess.get_file_as_string(_GC.SAVE_FILE_PATH) if _had_save else ""
	_saved_prof = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}

func _restore_profile() -> void:
	var ps: Node = root.get_node_or_null("ProfileState")
	if _had_save:
		var f: FileAccess = FileAccess.open(_GC.SAVE_FILE_PATH, FileAccess.WRITE)
		if f != null: f.store_string(_orig_save); f.close()
	elif FileAccess.file_exists(_GC.SAVE_FILE_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_GC.SAVE_FILE_PATH))
	if ps != null and not _saved_prof.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", _saved_prof)
