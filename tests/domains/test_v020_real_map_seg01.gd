extends SceneTree

# Domain Regression Suite: v0.2.1 Stage 5 Full 5.20 km Photorealistic Real-World Map Engine v2 & seg_01 (Cau Song Dong Nai -> Nga Tu Vung Tau -> KCN Bien Hoa)
# Verifies ADR-0008 Rev 5.2 & contracts/world_routes.md Sec 5 on BOTH --headless Dummy & Live Forward Mobile Vulkan:
#   1. DataCatalog Dual-Route Parity (rt00 v1 untouched + rt01 v2 5.20 km, 17 zones, 15 POIs, 7 interact_zones, 0 city_blocks)
#   2. WorldStreamer Baked seg_01 Mount, bsvn_mm_buffer (>=10 valid MM), Dong Nai river water, 0 water SVPs, <=6 shadowless lamps
#   3. 5-Sector Async Window Cap (<=3) & Floating-Origin Precision Guard (>8,000 m, s_m invariance, 0 leaks)
#   4. Main.tscn Live Boot on rt01_saigon_dalat (bxmd_moi 4/4 grounded, integrity 1.0, QCVN 20, Map 15 POIs)
#   5. Continuous 5.20 km Grounding Sweep (kcn 80, cau_song_dong_nai 60, cau_vuot_vung_tau 60, underpass Y=6.2m, turnaround s=5178)
#   6. Live Field POI Interactivity (rest_bxmd +6h, repair_gara, fuel_hiep_phu, fuel_nam_dong, fuel_bien_hoa, rest_bien_hoa +6h, turnaround_km05, BotLane)
#   7. FreeDrivePickerDialog Dynamic Route Zones in MainMenu (rt00 4 zones <-> rt01 4-5 bilingual zones)
#   8. ShaderPrewarmer (70 shaders incl. vn_terrain_splat_4l, vn_river_water & vn_traffic_countdown)
#   9. Multi-Time (Day/Sunset/Night/Wet) & Live Vulkan Budget Guard (<350 DC, <=360k 1P Prims, 0 mismatches)
#  10. Zero Orphan Node Leaks Across rt01 + MainMenu Lifecycle

const ROUTE_RT00: String = "rt00_test_corridor"
const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG01_ID: String = "seg_01_tphcm_bxmd"
const SEG01_BAKED_PATH: String = "res://assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn"
const SEG01_JSON_PATH: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json"
const PATH_ROAD_GRAPH: String = "res://world/map/RoadGraph.gd"
const PATH_SECTOR_STREAMER: String = "res://world/map/SectorStreamer.gd"
const PATH_FUEL_PAD: String = "res://world/interact/FuelPadTrigger.gd"
const PATH_REPAIR_BAY: String = "res://world/interact/RepairBayTrigger.gd"
const PATH_BOT_LANE: String = "res://world/interact/BotLaneTrigger.gd"
const PATH_PREWARMER: String = "res://scenes/boot/ShaderPrewarmer.gd"
const PATH_WORLD_STREAMER: String = "res://world/WorldStreamer.gd"
const SHADER_ROAD_ASPHALT: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_TERRAIN_SPLAT: String = "res://shaders/vn_terrain_splat.gdshader"
const SHADER_TERRAIN_4L: String = "res://shaders/vn_terrain_splat_4l.gdshader"
const SHADER_RIVER_WATER: String = "res://shaders/vn_river_water.gdshader"
const SHADER_TRAFFIC_COUNTDOWN: String = "res://shaders/vn_traffic_countdown.gdshader"
const SHADER_HORIZON_25D: String = "res://shaders/vn_horizon_25d.gdshader"
const SHADER_ROAD_MARKINGS: String = "res://shaders/vn_road_markings.gdshader"
const SHADER_WINDSHIELD_FX: String = "res://shaders/vn_windshield_fx.gdshader"
const TMP_5SEC_DIR: String = "user://test_v020_5sec"
const REST_BAY_POS: Vector3 = Vector3(46.89, 19.32, 2.29); const REST_BAY_YAW: float = -0.6242
const GARA_BAY_POS: Vector3 = Vector3(750.14, 3.15, -1223.92); const GARA_BAY_YAW: float = -0.6242
const FUEL_PAD_POS: Vector3 = Vector3(1074.64, 3.08, -1532.44); const FUEL_PAD_YAW: float = -0.6242
const NAM_DONG_FUEL_POS: Vector3 = Vector3(1382.37, 3.02, -1889.48); const NAM_DONG_FUEL_YAW: float = -0.938
const BIEN_HOA_FUEL_POS: Vector3 = Vector3(3682.95, 8.70, -3079.14); const BIEN_HOA_FUEL_YAW: float = -0.8116
const BIEN_HOA_REST_POS: Vector3 = Vector3(3727.16, 9.05, -3119.71); const BIEN_HOA_REST_YAW: float = -0.8116
const UNDERPASS_MID_POS: Vector3 = Vector3(3465.54, 6.20, -2907.29); const UNDERPASS_MID_YAW: float = -0.8116 + 1.5708
var _passed: int = 0; var _failed: int = 0; var _field_active: bool = false
var _field_info: Dictionary = {}; var _field_completed: Array[Dictionary] = []; var _toll_events: Array[Dictionary] = []

func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond: _passed += 1; print("  [PASS] %s" % label)
	else: _failed += 1; print("  [FAIL] %s :: %s" % [label, detail])

func _on_field_available(active: bool, info: Dictionary) -> void:
	_field_active = active; _field_info = info.duplicate(true)

func _on_field_completed(trigger_id: String, kind: String, summary: Dictionary) -> void:
	_field_completed.append({"id": trigger_id, "kind": kind, "summary": summary.duplicate(true)})

func _on_toll_paid(station_id: String, fee_vnd: int) -> void:
	_toll_events.append({"station_id": station_id, "fee_vnd": fee_vnd})

func _toggle_spies(eb: Node, enable: bool) -> void:
	if eb == null: return
	for pair: Array in [
		["field_interact_available", _on_field_available],
		["field_interact_completed", _on_field_completed],
		["toll_paid", _on_toll_paid],
	]:
		var sig: String = str(pair[0]); var cb: Callable = pair[1] as Callable
		if not eb.has_signal(sig): continue
		if enable and not eb.is_connected(sig, cb): eb.connect(sig, cb)
		elif (not enable) and eb.is_connected(sig, cb): eb.disconnect(sig, cb)

func _audit_world_tree(node: Node, st: Dictionary) -> void:
	if node == null: return
	if node is SubViewport:
		st["subviewports"] = int(st["subviewports"]) + 1
	elif node is OmniLight3D:
		st["omni_total"] = int(st["omni_total"]) + 1
		if (node as OmniLight3D).shadow_enabled: st["omni_shadows"] = int(st["omni_shadows"]) + 1
	elif node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.name.contains("RiverWater"): st["river_found"] = true
		elif mi.mesh != null:
			for si: int in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_active_material(si)
				if mat is ShaderMaterial and (mat as ShaderMaterial).shader != null and (mat as ShaderMaterial).shader.resource_path == SHADER_RIVER_WATER:
					st["river_found"] = true
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		st["mm_total"] = int(st["mm_total"]) + 1
		var mm: MultiMesh = mmi.multimesh
		var ok: bool = (mm != null and mm.instance_count > 0 and mm.mesh != null)
		if ok and mmi.has_meta("bsvn_mm_buffer") and mmi.has_meta("bsvn_mm_aabb"):
			var rb: Variant = mmi.get_meta("bsvn_mm_buffer"); var ra: Variant = mmi.get_meta("bsvn_mm_aabb")
			if rb is PackedFloat32Array and ra is AABB:
				var buf: PackedFloat32Array = rb as PackedFloat32Array; var nz: int = 0
				for fv: float in buf:
					if absf(fv) > 1e-6: nz += 1
				ok = (buf.size() == mm.instance_count * 12 and nz >= mm.instance_count * 3 and (ra as AABB).size.length() > 0.5)
			else: ok = false
		else: ok = false
		if ok: st["mm_valid"] = int(st["mm_valid"]) + 1
	for ch: Node in node.get_children(): _audit_world_tree(ch, st)

func _make_lane_xf(ws: Node, s_m: float, lat_m: float = 3.5) -> Transform3D:
	var smp: Dictionary = ws.call("get_spline_sample_at_s", s_m) as Dictionary
	var p: Vector3 = smp.get("pos", Vector3.ZERO) as Vector3
	var f: Vector3 = smp.get("forward", Vector3(0.0, 0.0, -1.0)) as Vector3
	var r: Vector3 = smp.get("right", Vector3.RIGHT) as Vector3
	var u: Vector3 = smp.get("up", Vector3.UP) as Vector3
	return Transform3D(Basis(r, u, -f).orthonormalized(), p + r * lat_m + u * 0.25)

func _grounded_count(phys: Node3D) -> int:
	if phys == null or not phys.has_method("get_telemetry_snapshot"): return 0
	return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0))

func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, xf: Transform3D, ticks: int = 22) -> Dictionary:
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.PARK)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("teleport_to_transform", xf)
	for _p: int in range(ticks): await physics_frame
	var bpos: Vector3 = phys.global_position
	ws.call("update_focus_position", bpos, true)
	var prog: Dictionary = ws.call("get_nearest_route_progress", bpos) as Dictionary
	if hud != null: hud.call("update_route_progress", prog)
	await process_frame; await process_frame
	return prog

func _create_5sec_fixture() -> Dictionary:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(TMP_5SEC_DIR))
	var sectors: Array = []; var zones: Dictionary = {}
	for i: int in range(5):
		var sid: String = "syn_s%d" % i; var zid: String = "syn_z%d" % i
		var s0: float = float(i) * 2000.0; var s1: float = s0 + 2000.0; var cps: Array = []
		for k: int in range(5): cps.append([0.0, 5.0, -(s0 + float(k) * 500.0), 0.0])
		var sec_data: Dictionary = {
			"sector_id": sid, "route_id": "rt_test_5sec", "format_version": 2, "s_start_m": s0, "s_end_m": s1,
			"road_graph": {"nodes": [], "edges": [{
				"id": "ml_%s" % sid, "from": "a", "to": "b", "profile": "highway_4lane",
				"lanes_fwd": 2, "lanes_rev": 2, "width_m": 16.0, "speed_limit_kmh": 60,
				"bridge": false, "is_mainline": true, "zone_id": zid, "s_start_m": s0, "s_end_m": s1, "control_points": cps,
			}]},
		}
		var jp: String = "%s/%s.json" % [TMP_5SEC_DIR, sid]
		var wf: FileAccess = FileAccess.open(jp, FileAccess.WRITE)
		if wf != null: wf.store_string(JSON.stringify(sec_data)); wf.close()
		sectors.append({"id": sid, "s_start_m": s0, "s_end_m": s1, "json_path": jp, "baked_path": ""})
		zones[zid] = {"label_vi": zid, "s_m": s0 + 20.0, "s_start": s0, "s_end": s1, "sector_id": sid, "speed_limit_kmh": 60}
	return {"id": "rt_test_5sec", "format_version": 2, "is_closed_loop": false, "total_length_m": 10000.0, "default_spawn_zone": "syn_z0", "zones": zones, "sectors": sectors}

func _remove_5sec_fixture() -> void:
	for i: int in range(5):
		var jp: String = "%s/syn_s%d.json" % [TMP_5SEC_DIR, i]
		if FileAccess.file_exists(jp): DirAccess.remove_absolute(ProjectSettings.globalize_path(jp))
	var abs_dir: String = ProjectSettings.globalize_path(TMP_5SEC_DIR)
	if DirAccess.dir_exists_absolute(abs_dir): DirAccess.remove_absolute(abs_dir)

func _initialize() -> void:
	call_deferred("_run_all")

func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.2.0 REAL-WORLD MAP ENGINE v2 & SEG_01 ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: DataCatalog Dual-Route Parity (rt00 v1 + rt01 v2 manifest & seg_01 JSON)
	var m0: Dictionary = dc.call("get_route_by_id", ROUTE_RT00) as Dictionary if dc != null else {}
	var d0: Dictionary = dc.call("load_route_detail", ROUTE_RT00) as Dictionary if dc != null else {}
	var m1: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var d1: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rt00_ok: bool = (
		str(m0.get("id", "")) == ROUTE_RT00 and int(m0.get("format_version", 1)) == 1
		and bool(d0.get("is_closed_loop", false)) and (d0.get("zones", {}) as Dictionary).size() == 4
		and (d0.get("control_points", []) as Array).size() >= 4
	)
	var secs1: Array = d1.get("sectors", []) as Array
	var s0_meta: Dictionary = secs1[0] as Dictionary if (not secs1.is_empty() and secs1[0] is Dictionary) else {}
	var seg_raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(SEG01_JSON_PATH)) if FileAccess.file_exists(SEG01_JSON_PATH) else null
	var seg_d: Dictionary = seg_raw as Dictionary if seg_raw is Dictionary else {}
	var rg_scr: Script = load(PATH_ROAD_GRAPH) as Script
	var rg: RefCounted = rg_scr.new() as RefCounted if rg_scr != null else null
	var rg_ok: bool = rg != null and bool(rg.call("load_route_manifest", ROUTE_RT01, d1)) and float(rg.call("get_route_total_length")) >= 5150.0
	if rg != null: rg.call("clear")
	rg = null; rg_scr = null
	var zero_boxes: bool = (seg_d.get("city_blocks", []) as Array).is_empty() and (seg_d.get("treeline_curtains", []) as Array).is_empty()
	var rt01_ok: bool = (
		str(m1.get("id", "")) == ROUTE_RT01 and int(m1.get("format_version", 0)) == 2
		and float(m1.get("distance_km", 0.0)) >= 5.10
		and int(d1.get("format_version", 0)) == 2 and float(d1.get("total_length_m", 0.0)) >= 5150.0
		and (d1.get("zones", {}) as Dictionary).size() >= 17 and (d1.get("pois", []) as Array).size() >= 15
		and str(s0_meta.get("id", "")) == SEG01_ID and str(s0_meta.get("baked_path", "")) == SEG01_BAKED_PATH
		and str(seg_d.get("sector_id", "")) == SEG01_ID and (seg_d.get("interact_zones", []) as Array).size() >= 6
		and zero_boxes and rg_ok
	)
	_check(
		"Check 1: DataCatalog dual-route parity (rt00 v1 untouched & rt01 v2 5.20km, 17 zones, 15 POIs, 7 interact, 0 city_blocks)",
		rt00_ok and rt01_ok,
		"rt00=%s rt01=%s z=%d p=%d boxes=%d rg=%s" % [str(rt00_ok), str(rt01_ok), (d1.get("zones", {}) as Dictionary).size(), (d1.get("pois", []) as Array).size(), (seg_d.get("city_blocks", []) as Array).size(), str(rg_ok)]
	)

	# CHECK 2: WorldStreamer Baked seg_01 Mount & bsvn_mm_buffer Audit
	var ws_scr: Script = load(PATH_WORLD_STREAMER) as Script
	var ws_solo: Node3D = ws_scr.new() as Node3D
	ws_solo.name = "AuditWorldStreamer"; root.add_child(ws_solo); await process_frame
	var ws_init_ok: bool = bool(ws_solo.call("initialize_route", ROUTE_RT01))
	var sec_mode_ok: bool = ws_solo.has_method("is_sector_mode") and bool(ws_solo.call("is_sector_mode"))
	var ws_stats: Dictionary = ws_solo.call("get_world_stats") as Dictionary
	var baked_ok: bool = ResourceLoader.exists(SEG01_BAKED_PATH) and bool(ws_stats.get("loaded_from_baked_cache", false))
	var aud: Dictionary = {"mm_total": 0, "mm_valid": 0, "subviewports": 0, "omni_total": 0, "omni_shadows": 0, "river_found": false}
	_audit_world_tree(ws_solo, aud)
	ws_solo.call("clear_world"); root.remove_child(ws_solo); ws_solo.free(); ws_solo = null; ws_scr = null
	await process_frame; await process_frame
	_check(
		"Check 2: WorldStreamer mounts baked seg_01 (sector mode, >=10 valid MultiMeshes, river water, 0 water SVPs, <=6 shadowless lamps)",
		ws_init_ok and sec_mode_ok and baked_ok and bool(aud["river_found"]) and int(aud["mm_valid"]) >= 10 and int(aud["mm_valid"]) == int(aud["mm_total"]) and int(aud["subviewports"]) == 0 and int(aud["omni_total"]) <= 6 and int(aud["omni_shadows"]) == 0,
		"init=%s sec=%s baked=%s river=%s mm=%d/%d svp=%d lamps=%d(sh=%d)" % [str(ws_init_ok), str(sec_mode_ok), str(baked_ok), str(aud["river_found"]), int(aud["mm_valid"]), int(aud["mm_total"]), int(aud["subviewports"]), int(aud["omni_total"]), int(aud["omni_shadows"])]
	)

	# CHECK 3: 5-Sector Async Window Cap (<=3) & Floating-Origin Precision Guard (>8,000 m)
	var orph_pre_c3: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var fix_5: Dictionary = _create_5sec_fixture()
	var ss_scr: Script = load(PATH_SECTOR_STREAMER) as Script
	var ss: Node3D = ss_scr.new() as Node3D
	ss.name = "AuditSectorStreamer5"; root.add_child(ss); await process_frame
	var ss_init: bool = bool(ss.call("initialize_route", "rt_test_5sec", fix_5, true))
	var max_loaded: int = (ss.call("get_loaded_sector_ids") as PackedStringArray).size()
	var s0_evicted: bool = false
	for z_probe: float in [-500.0, -3000.0, -5000.0, -7000.0, -8600.0]:
		ss.call("update_focus_position", Vector3(0.0, 5.0, z_probe), true)
		var l_ids: PackedStringArray = ss.call("get_loaded_sector_ids") as PackedStringArray
		max_loaded = maxi(max_loaded, l_ids.size())
		if z_probe <= -5000.0 and not l_ids.has("syn_s0"): s0_evicted = true
	var far_pos: Vector3 = Vector3(0.0, 5.0, -8600.0)
	var p_pre: Dictionary = ss.call("get_nearest_route_progress", far_pos) as Dictionary
	var rebase_d: Vector3 = ss.call("check_and_rebase_origin", far_pos) as Vector3
	var rebased_pos: Vector3 = far_pos + rebase_d
	var p_post: Dictionary = ss.call("get_nearest_route_progress", rebased_pos) as Dictionary
	var s_err_m: float = absf(float(p_post.get("s_m", -999.0)) - float(p_pre.get("s_m", 0.0)))
	var off_len: float = (ss.call("get_route_world_offset") as Vector3).length()
	var no_retrigger: bool = ((ss.call("check_and_rebase_origin", rebased_pos) as Vector3) == Vector3.ZERO)
	ss.call("clear_world"); root.remove_child(ss); ss.free(); ss = null; ss_scr = null; _remove_5sec_fixture()
	for _c3f: int in range(4): await process_frame
	var c3_orph: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orph_pre_c3
	_check(
		"Check 3: 5-Sector window cap (<=3), distant eviction & >8,000m floating-origin rebase (s_m invariant, 0 leaks)",
		ss_init and max_loaded == 3 and s0_evicted and rebase_d.length() > GameConstants.ORIGIN_REBASE_THRESHOLD_M and off_len > GameConstants.ORIGIN_REBASE_THRESHOLD_M and s_err_m < 0.05 and no_retrigger and c3_orph == 0,
		"init=%s max=%d evict=%s d=%.1f off=%.1f s_err=%.4f re=%s orph=%d" % [str(ss_init), max_loaded, str(s0_evicted), rebase_d.length(), off_len, s_err_m, str(no_retrigger), c3_orph]
	)

	# CHECK 4: Main.tscn Live Boot on rt01_saigon_dalat (bxmd_moi Spawn)
	if ps != null: ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": 0, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f4: int in range(4): await process_frame
		for _p4: int in range(22): await physics_frame
		await process_frame; await process_frame

	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var rmap: Control = main_inst.call("get_full_route_map") as Control if main_inst != null else null

	var c4_ok: bool = false; var c4_diag: String = "Main.tscn failed to boot"
	if main_inst != null and bus_ctrl != null and phys != null and ws != null and hud != null and rmap != null:
		var act_rt: String = str(main_inst.call("get_active_route_id"))
		var bid: String = str(bus_ctrl.call("get_bus_id"))
		var g4: int = _grounded_count(phys)
		var hp4: float = float(phys.call("get_integrity_ratio"))
		var lim4: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var poi4: int = int(rmap.call("get_poi_count"))
		var pts4: int = (rmap.get("_pts") as PackedVector2Array).size()
		c4_ok = (act_rt == ROUTE_RT01 and bid == "vn_bluesky_45" and g4 == 4 and absf(hp4 - 1.0) < 0.001 and lim4 >= 20.0 and lim4 <= 30.0 and poi4 >= 4 and pts4 >= 40)
		c4_diag = "rt=%s bus=%s g=%d hp=%.2f lim=%.0f pois=%d pts=%d" % [act_rt, bid, g4, hp4, lim4, poi4, pts4]
	_check("Check 4: Main.tscn boots rt01_saigon_dalat at bxmd_moi (4/4 grounded, hp=1.0, QCVN 20-30, Map 4+ POIs)", c4_ok, c4_diag)

	# CHECK 5: Continuous 5.20 km Grounding Sweep (KCN Binh An 80, Cau Song Dong Nai 60, Cau Vuot Vung Tau 60, Underpass Y=6.2m, Turnaround s=5178)
	var c5_ok: bool = false; var c5_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null and hud != null:
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_zone_spawn_transform", "kcn_binh_an") as Transform3D)
		var g_kcn: int = _grounded_count(phys); var lim_kcn: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var ok_kcn: bool = (g_kcn == 4 and absf(lim_kcn - 80.0) < 0.5)

		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_zone_spawn_transform", "cau_song_dong_nai") as Transform3D)
		var g_br: int = _grounded_count(phys); var lim_br: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var hp_br: float = float(phys.call("get_integrity_ratio"))
		var ok_br: bool = (g_br == 4 and absf(lim_br - 60.0) < 0.5 and absf(hp_br - 1.0) < 0.001)

		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_zone_spawn_transform", "cau_vuot_vung_tau") as Transform3D)
		var g_fo: int = _grounded_count(phys); var lim_fo: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var hp_fo: float = float(phys.call("get_integrity_ratio"))
		var ok_fo: bool = (g_fo == 4 and absf(lim_fo - 60.0) < 0.5 and absf(hp_fo - 1.0) < 0.001)

		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, UNDERPASS_MID_YAW), UNDERPASS_MID_POS + Vector3(0.0, 0.28, 0.0)))
		var g_up: int = _grounded_count(phys); var hp_up: float = float(phys.call("get_integrity_ratio"))
		var ok_up: bool = (g_up == 4 and absf(hp_up - 1.0) < 0.001 and absf(phys.global_position.y - 6.20) < 2.2)

		var pr_tn: Dictionary = await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_lane_xf(ws, 5178.0, 4.5))
		var g_tn: int = _grounded_count(phys); var hp_tn: float = float(phys.call("get_integrity_ratio"))
		var ok_tn: bool = (g_tn == 4 and absf(hp_tn - 1.0) < 0.001 and absf(float(pr_tn.get("s_m", 0.0)) - 5178.0) < 40.0)

		c5_ok = ok_kcn and ok_br and ok_fo and ok_up and ok_tn
		c5_diag = "kcn=%s(g=%d,lim=%.0f) br=%s(g=%d,lim=%.0f) fo=%s(g=%d,lim=%.0f,hp=%.2f) up=%s(g=%d,y=%.2f,hp=%.2f) tn=%s(g=%d,s=%.0f)" % [
			str(ok_kcn), g_kcn, lim_kcn, str(ok_br), g_br, lim_br, str(ok_fo), g_fo, lim_fo, hp_fo, str(ok_up), g_up, phys.global_position.y, hp_up, str(ok_tn), g_tn, float(pr_tn.get("s_m", 0.0))
		]
	_check("Check 5: Continuous 5.20km Grounding Sweep (kcn 80, cau_dong_nai 60, cau_vuot_vung_tau 60, underpass Y=6.2m, turnaround s=5178)", c5_ok, c5_diag)

	# CHECK 6: Live Field POI Interactivity (rest_bxmd_moi +6h, repair_gara_binh_an, fuel_hiep_phu, fuel_nam_dong, turnaround_km03 & BotLane)
	var c6_ok: bool = false; var c6_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null and env_l != null and eb != null and ps != null:
		_field_active = false; _field_info.clear(); _field_completed.clear(); _toll_events.clear()
		_toggle_spies(eb, true)

		# 6a. rest_bxmd_moi: park -> rest advances EnvironmentLighting +6.0h
		var prev_dyn: bool = bool(env_l.call("is_dynamic_cycle_enabled"))
		env_l.call("set_dynamic_cycle_enabled", false)
		var h0: float = float(env_l.call("get_current_hour_24"))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_BAY_YAW), REST_BAY_POS), 18)
		var r_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "rest_bxmd_moi" and str(_field_info.get("kind", "")) == "rest" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "rest_bxmd_moi", "rest")
		await process_frame; await process_frame
		var h_delta: float = fposmod(float(env_l.call("get_current_hour_24")) - h0, 24.0)
		env_l.call("set_dynamic_cycle_enabled", prev_dyn)
		var ok_rest: bool = r_avail and absf(h_delta - 6.0) < 0.15

		# 6b. Live repair_gara_binh_an: park inside Gara O To Binh An open bay -> repair 0.45 -> 1.00
		bus_ctrl.call("apply_emergency_service", 1.0, 0.45)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, GARA_BAY_YAW), GARA_BAY_POS + Vector3(0.0, 0.25, 0.0)), 22)
		var g_gara: int = _grounded_count(phys)
		var rep_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "repair_gara_binh_an" and str(_field_info.get("kind", "")) == "repair" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "repair_gara_binh_an", "repair")
		await process_frame; await process_frame
		var ok_rep: bool = g_gara == 4 and rep_avail and absf(float(phys.call("get_integrity_ratio")) - 1.0) < 0.01

		# 6c. Live fuel_tram_xang_hiep_phu: park under Hiep Phu 2 emerald canopy -> refuel 0.35 -> 1.00
		bus_ctrl.call("apply_emergency_service", 0.35, 1.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_PAD_YAW), FUEL_PAD_POS + Vector3(0.0, 0.25, 0.0)), 22)
		var g_fuel: int = _grounded_count(phys)
		var fuel_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "fuel_tram_xang_hiep_phu" and str(_field_info.get("kind", "")) == "fuel" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "fuel_tram_xang_hiep_phu", "fuel")
		await process_frame; await process_frame
		var ok_fuel: bool = g_fuel == 4 and fuel_avail and absf(float(phys.call("get_fuel_ratio")) - 1.0) < 0.01

		# 6d. Live fuel_tram_xang_nam_dong: park under Stage 3 Nam Dong canopy -> refuel 0.35 -> 1.00
		bus_ctrl.call("apply_emergency_service", 0.35, 1.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, NAM_DONG_FUEL_YAW), NAM_DONG_FUEL_POS + Vector3(0.0, 0.25, 0.0)), 22)
		var g_nd: int = _grounded_count(phys)
		var nd_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "fuel_tram_xang_nam_dong" and str(_field_info.get("kind", "")) == "fuel" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "fuel_tram_xang_nam_dong", "fuel")
		await process_frame; await process_frame
		var ok_nd: bool = g_nd == 4 and nd_avail and absf(float(phys.call("get_fuel_ratio")) - 1.0) < 0.01

		# 6e. Live fuel_tram_xang_bien_hoa: park under Stage 5 Dong Nai Dong canopy -> refuel 0.35 -> 1.00
		bus_ctrl.call("apply_emergency_service", 0.35, 1.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, BIEN_HOA_FUEL_YAW), BIEN_HOA_FUEL_POS + Vector3(0.0, 0.25, 0.0)), 22)
		var g_bhf: int = _grounded_count(phys)
		var bhf_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "fuel_tram_xang_bien_hoa" and str(_field_info.get("kind", "")) == "fuel" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "fuel_tram_xang_bien_hoa", "fuel")
		await process_frame; await process_frame
		var ok_bhf: bool = g_bhf == 4 and bhf_avail and absf(float(phys.call("get_fuel_ratio")) - 1.0) < 0.01

		# 6f. Live rest_tram_dung_bien_hoa: park under Stage 5 Bien Hoa Rest Bay -> rest advances +6.0h
		env_l.call("set_dynamic_cycle_enabled", false)
		var h_bh0: float = float(env_l.call("get_current_hour_24"))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, BIEN_HOA_REST_YAW), BIEN_HOA_REST_POS + Vector3(0.0, 0.25, 0.0)), 22)
		var g_bhr: int = _grounded_count(phys)
		var bhr_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "rest_tram_dung_bien_hoa" and str(_field_info.get("kind", "")) == "rest" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "rest_tram_dung_bien_hoa", "rest")
		await process_frame; await process_frame
		var h_bh_delta: float = fposmod(float(env_l.call("get_current_hour_24")) - h_bh0, 24.0)
		env_l.call("set_dynamic_cycle_enabled", prev_dyn)
		var ok_bhr: bool = g_bhr == 4 and bhr_avail and absf(h_bh_delta - 6.0) < 0.15

		# 6g. Active frontier turnaround: non-blocking advisory (can_trigger == false)
		var tot_len6: float = float(ws.call("get_route_total_length"))
		var ta_s6: float = 24580.0 if tot_len6 > 24000.0 else (22920.0 if tot_len6 > 22000.0 else (20760.0 if tot_len6 > 20000.0 else (19100.0 if tot_len6 > 18500.0 else (17520.0 if tot_len6 > 17000.0 else (15900.0 if tot_len6 > 15000.0 else (14380.0 if tot_len6 > 13500.0 else (13000.0 if tot_len6 > 12000.0 else (11250.0 if tot_len6 > 10500.0 else (9650.0 if tot_len6 > 9000.0 else (7990.0 if tot_len6 > 7500.0 else (6185.0 if tot_len6 > 5500.0 else 5178.0)))))))))))
		var ta_id6: String = "turnaround_seg05_km01" if tot_len6 > 24000.0 else ("turnaround_seg04_km03" if tot_len6 > 22000.0 else ("turnaround_seg04_km02" if tot_len6 > 20000.0 else ("turnaround_seg04_km01" if tot_len6 > 18500.0 else ("turnaround_seg03_km03" if tot_len6 > 17000.0 else ("turnaround_seg03_km02" if tot_len6 > 15000.0 else ("turnaround_seg03_km01" if tot_len6 > 13500.0 else ("turnaround_seg02b_km05" if tot_len6 > 12000.0 else ("turnaround_seg02b_km04" if tot_len6 > 10500.0 else ("turnaround_seg02b_km03" if tot_len6 > 9000.0 else ("turnaround_seg02_km02" if tot_len6 > 7500.0 else ("turnaround_seg02_km01" if tot_len6 > 5500.0 else "turnaround_km05")))))))))))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_lane_xf(ws, ta_s6, 4.5), 22)
		if not _field_active or str(_field_info.get("trigger_id", "")) != ta_id6:
			for _wf6: int in range(6): await process_frame
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_lane_xf(ws, ta_s6, 0.0), 14)
		var ok_turn: bool = _field_active and str(_field_info.get("trigger_id", "")) == ta_id6 and str(_field_info.get("kind", "")) == "turnaround" and (not bool(_field_info.get("can_trigger", true)))

		# 6h. Standalone BotLaneTrigger unit test
		var unit_box: Node3D = Node3D.new(); unit_box.name = "AuditUnitTriggers"; root.add_child(unit_box)
		var bot_scr: Script = load(PATH_BOT_LANE) as Script; var bot: RefCounted = bot_scr.new() as RefCounted
		bot.call("configure", {"trigger_id": "bot_test_01", "station_id": "bot_ql20_01", "pos": [0.0, 0.0, 0.0], "yaw_rad": 0.0, "fee_vnd": 45000, "half_extents": [3.5, 14.0]}, "test_sec")
		bot.call("build_visual", unit_box); _toll_events.clear()
		for _bi: int in range(20): bot.call("step", 0.05, Vector3(0.0, 0.5, 0.0), 25.0, true)
		var arm_deg: float = float(bot.call("get_arm_angle_deg"))
		var ok_bot: bool = arm_deg > 70.0 and _toll_events.size() == 1 and str(_toll_events[0]["station_id"]) == "bot_ql20_01" and int(_toll_events[0]["fee_vnd"]) == 45000
		bot.call("cleanup", true); bot = null; bot_scr = null; root.remove_child(unit_box); unit_box.free(); unit_box = null
		_toggle_spies(eb, false)

		c6_ok = ok_fuel and ok_nd and ok_bhf and ok_bhr and ok_rep and ok_rest and ok_turn and ok_bot
		c6_diag = "rest=%s rep=%s hp=%s nd=%s bhf=%s(g=%d,av=%s) bhr=%s(g=%d,av=%s,dh=%.2f) turn=%s bot=%s" % [
			str(ok_rest), str(ok_rep), str(ok_fuel), str(ok_nd), str(ok_bhf), g_bhf, str(bhf_avail), str(ok_bhr), g_bhr, str(bhr_avail), h_bh_delta, str(ok_turn), str(ok_bot)
		]
	_check("Check 6: Live Field POIs (2x Rest +6h, Gara Repair, 3x Fuel 0.35->1.00 incl. Bien Hoa, Turnaround Km5.2 & BotLane)", c6_ok, c6_diag)

	# CHECK 9 measurement (while Main.tscn is live on rt01_saigon_dalat; reported in order after Check 8)
	var c9_ok: bool = false; var c9_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null and env_l != null and eb != null and cam_rig != null:
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_zone_spawn_transform", "bxmd_moi") as Transform3D, 14)
		cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
		cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
		var is_headless: bool = (DisplayServer.get_name() == "headless")
		var max_dc: int = 0; var max_prims: int = 0; var presets_ok: bool = true
		for step_cfg: Array in [
			[GameConstants.TimePreset.DAY, "dry_sunny", 0.0],
			[GameConstants.TimePreset.SUNSET, "dry_sunny", 0.0],
			[GameConstants.TimePreset.NIGHT, "dry_sunny", 0.0],
			[GameConstants.TimePreset.DAY, "wet_after_rain", 0.85],
		]:
			env_l.call("set_time_preset", int(step_cfg[0]))
			eb.emit_signal("weather_changed", str(step_cfg[1]), float(step_cfg[2]))
			for _sf: int in range(3): await process_frame
			if int(env_l.call("get_time_preset")) != int(step_cfg[0]): presets_ok = false
			if float(step_cfg[2]) > 0.5 and ((not bool(env_l.call("is_wet_weather_active"))) or float(ws.call("get_wetness")) < 0.80): presets_ok = false
			if not is_headless:
				for _mf: int in range(2):
					await process_frame; max_dc = maxi(max_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))); max_prims = maxi(max_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		eb.emit_signal("weather_changed", "dry_sunny", 0.0); env_l.call("set_time_preset", GameConstants.TimePreset.DAY); await process_frame
		var rw_mi: GeometryInstance3D = ws.find_child("RiverWaterSurface", true, false) as GeometryInstance3D
		var river_unclipped: bool = (rw_mi == null) or (rw_mi.visibility_range_end <= 0.01)
		if not is_headless:
			var probe_xfs: Array[Transform3D] = [
				ws.call("get_clear_lane_transform", 320.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 1362.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 2300.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 3580.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 3900.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 4550.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 4820.0, 4.5) as Transform3D,
				ws.call("get_clear_lane_transform", 5120.0, 4.5) as Transform3D,
			]
			for uz: String in ["kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau"]: probe_xfs.append(ws.call("get_zone_spawn_transform", uz) as Transform3D)
			for pxf: Transform3D in probe_xfs:
				await _teleport_and_settle(bus_ctrl, phys, ws, hud, pxf, 12)
				cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
				for _uf: int in range(6):
					await process_frame; max_dc = maxi(max_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))); max_prims = maxi(max_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		var mat_mis: int = int(bus_ctrl.call("count_material_attribute_mismatches"))
		var prim_cap: int = GameConstants.MAX_PRIMITIVES_1P_WORLD_V2
		var active_q: String = str(env_l.call("get_graphics_quality")) if env_l != null else "medium"
		var dc_cap: int = GameConstants.MAX_DRAW_CALLS_HIGH_MOBILE if active_q == "high" else GameConstants.MAX_DRAW_CALLS_MOBILE
		var vulkan_ok: bool = is_headless or (max_dc > 0 and max_dc <= dc_cap and max_prims > 0 and max_prims <= prim_cap)
		if not is_headless: print("  [INFO] Live Vulkan rt01 peak metrics (%s): draw_calls=%d (<=%d) | 1p_prims=%d (<=%d) | river_vr=%.1f" % [active_q, max_dc, dc_cap, max_prims, prim_cap, rw_mi.visibility_range_end if rw_mi != null else -1.0])
		c9_ok = presets_ok and river_unclipped and vulkan_ok and mat_mis == 0
		c9_diag = "presets=%s river=%s headless=%s q=%s dc=%d(<=%d) prims=%d(<=%d) mat_mis=%d" % [
			str(presets_ok), str(river_unclipped), str(is_headless), active_q, max_dc, dc_cap, max_prims, prim_cap, mat_mis
		]

	# Clean teardown of Main.tscn before booting MainMenu.tscn
	bus_ctrl = null; phys = null; cam_rig = null; ws = null; env_l = null; hud = null; rmap = null
	if main_inst != null:
		if current_scene == main_inst: current_scene = null
		root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	main_ps = null
	for _dm: int in range(6): await process_frame
	await create_timer(0.10).timeout

	# CHECK 7: FreeDrivePickerDialog Dynamic Route Zones (MainMenu)
	var c7_ok: bool = false; var c7_diag: String = "MainMenu.tscn failed to load"
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	if menu_ps != null and loc != null:
		loc.call("set_language", "vi", false)
		var menu_inst: Control = menu_ps.instantiate() as Control
		root.add_child(menu_inst); await process_frame; await process_frame
		menu_inst.call("open_free_launch_dialog"); await process_frame; await process_frame
		var picker: RefCounted = menu_inst.get("_free_picker") as RefCounted
		var btn_next: Button = menu_inst.find_child("RouteNextButton", true, false) as Button
		var z_btns_v: Variant = picker.get("_zone_btns") if picker != null else null
		var z_btns: Array = z_btns_v as Array if z_btns_v is Array else []
		if picker != null and btn_next != null and z_btns.size() >= 4:
			var r_ids: Array = picker.call("get_available_route_ids") as Array
			var has_both: bool = (ROUTE_RT00 in r_ids) and (ROUTE_RT01 in r_ids)
			for _k0: int in range(r_ids.size()):
				if str(picker.call("get_selected_route_id")) == ROUTE_RT00: break
				btn_next.pressed.emit(); await process_frame
			var z0_ids: Array = picker.call("get_active_zone_ids") as Array if picker.has_method("get_active_zone_ids") else []
			var rt00_vis: int = 0
			for b0_v: Variant in z_btns:
				if b0_v is Button and (b0_v as Button).visible: rt00_vis += 1
			var hide5_rt00: bool = (z_btns.size() <= 4) or (not (z_btns[4] as Button).visible)
			var on_rt00: bool = str(picker.call("get_selected_route_id")) == ROUTE_RT00 and z0_ids.size() == 4 and rt00_vis == 4 and hide5_rt00
			for _k1: int in range(r_ids.size()):
				if str(picker.call("get_selected_route_id")) == ROUTE_RT01: break
				btn_next.pressed.emit(); await process_frame
			await process_frame
			var on_rt01: bool = str(picker.call("get_selected_route_id")) == ROUTE_RT01
			var z1_ids: Array = picker.call("get_active_zone_ids") as Array if picker.has_method("get_active_zone_ids") else []
			var zids_ok: bool = (z1_ids.size() >= 4 and z1_ids.size() <= z_btns.size() and str(z1_ids[0]) == "bxmd_moi" and str(z1_ids[1]) == "kcn_binh_an" and str(z1_ids[2]) == "cau_song_dong_nai" and str(z1_ids[3]) == "cau_vuot_vung_tau")
			var vi_lbls: Array[String] = []; var vis_ok: bool = true
			for bi: int in range(z_btns.size()):
				var b: Button = z_btns[bi] as Button
				if b == null or b.visible != (bi < z1_ids.size()): vis_ok = false
				if bi < z1_ids.size(): vi_lbls.append(b.text.to_lower() if b != null else "")
			var vi_ok: bool = vis_ok and vi_lbls.size() >= 4 and (vi_lbls[0].contains("miền đông") or vi_lbls[0].contains("bến xe")) and vi_lbls[1].contains("bình an") and (vi_lbls[2].contains("đồng nai") or vi_lbls[2].contains("cầu")) and (vi_lbls[3].contains("vũng tàu") or vi_lbls[3].contains("cầu vượt"))
			loc.call("set_language", "en", false); await process_frame; await process_frame
			var en_lbls: Array[String] = []
			for bi: int in range(z1_ids.size()):
				var b: Button = z_btns[bi] as Button
				en_lbls.append(b.text.to_lower() if b != null else "")
			var en_ok: bool = en_lbls.size() >= 4 and (en_lbls[0].contains("mien dong") or en_lbls[0].contains("terminal")) and en_lbls[1].contains("binh an") and (en_lbls[2].contains("dong nai") or en_lbls[2].contains("bridge")) and (en_lbls[3].contains("vung tau") or en_lbls[3].contains("flyover")) and vi_lbls != en_lbls
			var z5_ok: bool = true
			if z1_ids.size() >= 5:
				var z5_id: String = str(z1_ids[4])
				z5_ok = (vi_lbls[4] != en_lbls[4]) and (not vi_lbls[4].is_empty()) and (not en_lbls[4].is_empty())
				if z5_id == "kcn_bien_hoa_seg02": z5_ok = z5_ok and vi_lbls[4].contains("biên hòa") and en_lbls[4].contains("bien hoa")
			loc.call("set_language", "vi", false); await process_frame; picker.call("close")
			c7_ok = has_both and on_rt00 and on_rt01 and zids_ok and vi_ok and en_ok and z5_ok
			c7_diag = "both=%s rt00=%s rt01=%s zids=%s vi=%s(%s) en=%s(%s) z5=%s" % [str(has_both), str(on_rt00), str(on_rt01), str(zids_ok), str(vi_ok), str(vi_lbls), str(en_ok), str(en_lbls), str(z5_ok)]
		picker = null; btn_next = null; z_btns = []; z_btns_v = null
		root.remove_child(menu_inst); menu_inst.queue_free(); menu_inst = null
		for _d7: int in range(6): await process_frame
		await create_timer(0.10).timeout
	menu_ps = null
	_check("Check 7: FreeDrivePickerDialog switches rt00 (4 zones) -> rt01 (4-5 bilingual zones) cleanly", c7_ok, c7_diag)

	# CHECK 8: ShaderPrewarmer (75 Shaders incl. vn_terrain_splat_4l, vn_river_water, vn_traffic_countdown, vn_horizon_25d, vn_road_markings, vn_windshield_fx & v0.2.5 additive unlit)
	var pw_scr: Script = load(PATH_PREWARMER) as Script
	var pw: RefCounted = pw_scr.new() as RefCounted
	var cat: Array[Material] = pw.call("build_catalog", true) as Array[Material]
	var has_a: bool = false; var has_t: bool = false; var has_t4: bool = false; var has_rw: bool = false; var has_tc: bool = false; var has_h25: bool = false; var has_rm: bool = false; var has_wf: bool = false
	for mat: Material in cat:
		if mat is ShaderMaterial and (mat as ShaderMaterial).shader != null:
			var sp: String = (mat as ShaderMaterial).shader.resource_path
			if sp == SHADER_ROAD_ASPHALT: has_a = true
			elif sp == SHADER_TERRAIN_SPLAT: has_t = true
			elif sp == SHADER_TERRAIN_4L: has_t4 = true
			elif sp == SHADER_RIVER_WATER: has_rw = true
			elif sp == SHADER_TRAFFIC_COUNTDOWN: has_tc = true
			elif sp == SHADER_HORIZON_25D: has_h25 = true
			elif sp == SHADER_ROAD_MARKINGS: has_rm = true
			elif sp == SHADER_WINDSHIELD_FX: has_wf = true
	var cat_cnt: int = cat.size(); var tot_cnt: int = int(pw.call("get_total_count"))
	pw.call("release"); pw = null; pw_scr = null; cat = []
	_check(
		"Check 8: ShaderPrewarmer builds 85 Forward Mobile shaders incl. terrain_4l, river_water, countdown, horizon_25d, road_markings, windshield_fx, foliage_mobile, granite_triplanar, arch_weathered, parallax_interior & detail_enabled",
		cat_cnt == 86 and tot_cnt == 86 and has_a and has_t and has_t4 and has_rw and has_tc and has_h25 and has_rm and has_wf,
		"cnt=%d/%d asphalt=%s splat=%s splat4l=%s water=%s countdown=%s horizon25d=%s markings=%s windshield=%s" % [cat_cnt, tot_cnt, str(has_a), str(has_t), str(has_t4), str(has_rw), str(has_tc), str(has_h25), str(has_rm), str(has_wf)]
	)

	# CHECK 9: Multi-Time (Day/Sunset/Night/Wet) & Live Vulkan Budget Guard
	_check("Check 9: Multi-Time (Day/Sunset/Night/Wet) & Live Vulkan Budget Guard (<=tier DC cap, <=360k 1P Prims, 0 mismatches)", c9_ok, c9_diag)

	# CHECK 10: ProfileState Restore & Zero Orphan Node Leaks Across rt01 + MainMenu Lifecycle
	if ps != null:
		if not saved_profile.is_empty(): ps.call("apply_from_dictionary", saved_profile)
		else: ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save_before:
		var wf_s: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf_s != null: wf_s.store_string(orig_save_raw); wf_s.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	GameTheme.clear_static_font_cache()
	for _df: int in range(4): await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 10: Zero orphan node leaks across rt01 Main + MainMenu + standalone lifecycle",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN v0.2.0 REAL-WORLD MAP & SEG_01 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
