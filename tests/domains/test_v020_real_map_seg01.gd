extends SceneTree

# Domain Regression Suite: v0.2.0 Real-World Map Engine v2 & seg_01 (TP.HCM -> Cau Dong Nai)
# Verifies ADR-0008 & contracts/world_routes.md Sec 5 on BOTH --headless Dummy & Live Forward Mobile Vulkan:
#   1. DataCatalog Dual-Route Parity (rt00 v1 untouched + rt01 v2 4.55 km, 6 zones, 6 POIs, seg_01)
#   2. WorldStreamer Baked seg_01 Mount, bsvn_mm_buffer (>=10 valid MM), 0 water SVPs, <=6 shadowless lamps
#   3. 5-Sector Async Window Cap (<=3) & Floating-Origin Precision Guard (>8,000 m, s_m invariance, 0 leaks)
#   4. Main.tscn Live Boot on rt01_saigon_dalat (bxmd_moi 4/4 grounded, integrity 1.0, QCVN 30, Map 6 POIs)
#   5. Real-World Landmarks & Bridge Grounding Sweep (xa_lo_ha_noi, binh_an_fuel, cau_dong_nai, dong_nai_east)
#   6. Field POI Interactivity (FuelPad 0.35->1.00, RepairBay 0.45->1.00, RestBay +6.0h, Turnaround, BotLane >70 deg)
#   7. FreeDrivePickerDialog Dynamic Route Zones in MainMenu (rt00 4 zones <-> rt01 4 bilingual zones)
#   8. ShaderPrewarmer (63 shaders incl. vn_terrain_splat_4l, vn_river_water & vn_traffic_countdown)
#   9. Multi-Time (Day/Sunset/Night/Wet) & Live Vulkan Budget Guard (<350 DC, <=280k 1P Prims, 0 mismatches)
#  10. Zero Orphan Node Leaks Across rt01 + MainMenu Lifecycle

const ROUTE_RT00: String = "rt00_test_corridor"
const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG01_ID: String = "seg_01_tphcm_bxmd"
const SEG01_BAKED_PATH: String = "res://assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn"
const SEG01_JSON_PATH: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json"
const PATH_ROAD_GRAPH: String = "res://world/map/RoadGraph.gd"
const PATH_SECTOR_STREAMER: String = "res://world/map/SectorStreamer.gd"
const PATH_BOT_LANE: String = "res://world/interact/BotLaneTrigger.gd"
const PATH_PREWARMER: String = "res://scenes/boot/ShaderPrewarmer.gd"
const PATH_WORLD_STREAMER: String = "res://world/WorldStreamer.gd"
const SHADER_ROAD_ASPHALT: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_TERRAIN_SPLAT: String = "res://shaders/vn_terrain_splat.gdshader"
const SHADER_TERRAIN_4L: String = "res://shaders/vn_terrain_splat_4l.gdshader"
const SHADER_RIVER_WATER: String = "res://shaders/vn_river_water.gdshader"
const SHADER_TRAFFIC_COUNTDOWN: String = "res://shaders/vn_traffic_countdown.gdshader"
const TMP_5SEC_DIR: String = "user://test_v020_5sec"
const FUEL_PAD_POS: Vector3 = Vector3(764.57, 3.37, -1180.33); const FUEL_PAD_YAW: float = -0.5931
const REPAIR_BAY_POS: Vector3 = Vector3(271.07, 5.82, -755.20); const REPAIR_BAY_YAW: float = -0.6261
const REST_BAY_POS: Vector3 = Vector3(-43.62, 19.57, 18.45); const REST_BAY_YAW: float = -0.6245
const WATER_DATUM_Y_M: float = 1.8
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
	var rg_ok: bool = rg != null and bool(rg.call("load_route_manifest", ROUTE_RT01, d1)) and float(rg.call("get_route_total_length")) > 4500.0
	if rg != null: rg.call("clear")
	rg = null; rg_scr = null
	var rt01_ok: bool = (
		str(m1.get("id", "")) == ROUTE_RT01 and int(m1.get("format_version", 0)) == 2
		and absf(float(m1.get("distance_km", 0.0)) - 4.55) < 0.05
		and int(d1.get("format_version", 0)) == 2 and absf(float(d1.get("total_length_m", 0.0)) - 4550.4) < 25.0
		and (d1.get("zones", {}) as Dictionary).size() == 6 and (d1.get("pois", []) as Array).size() >= 6
		and str(s0_meta.get("id", "")) == SEG01_ID and str(s0_meta.get("baked_path", "")) == SEG01_BAKED_PATH
		and str(seg_d.get("sector_id", "")) == SEG01_ID and (seg_d.get("interact_zones", []) as Array).size() >= 4 and rg_ok
	)
	_check(
		"Check 1: DataCatalog dual-route parity (rt00 v1 untouched & rt01 v2 4.55km, 6 zones, 6 POIs, 4 interacts, seg_01)",
		rt00_ok and rt01_ok,
		"rt00=%s rt01=%s z=%d p=%d rg=%s" % [str(rt00_ok), str(rt01_ok), (d1.get("zones", {}) as Dictionary).size(), (d1.get("pois", []) as Array).size(), str(rg_ok)]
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
		"Check 2: WorldStreamer mounts baked seg_01 (sector mode, >=10 valid MultiMeshes, 0 water SVPs, <=6 shadowless lamps)",
		ws_init_ok and sec_mode_ok and baked_ok and int(aud["mm_valid"]) >= 10 and int(aud["mm_valid"]) == int(aud["mm_total"]) and bool(aud["river_found"]) and int(aud["subviewports"]) == 0 and int(aud["omni_total"]) <= 6 and int(aud["omni_shadows"]) == 0,
		"init=%s sec=%s baked=%s mm=%d/%d river=%s svp=%d lamps=%d(sh=%d)" % [str(ws_init_ok), str(sec_mode_ok), str(baked_ok), int(aud["mm_valid"]), int(aud["mm_total"]), str(aud["river_found"]), int(aud["subviewports"]), int(aud["omni_total"]), int(aud["omni_shadows"])]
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
		c4_ok = (act_rt == ROUTE_RT01 and bid == "vn_bluesky_45" and g4 == 4 and absf(hp4 - 1.0) < 0.001 and absf(lim4 - 30.0) < 0.5 and poi4 >= 6 and pts4 >= 100)
		c4_diag = "rt=%s bus=%s g=%d hp=%.2f lim=%.0f pois=%d pts=%d" % [act_rt, bid, g4, hp4, lim4, poi4, pts4]
	_check("Check 4: Main.tscn boots rt01_saigon_dalat at bxmd_moi (4/4 grounded, hp=1.0, QCVN 30, Map 6 POIs & >=100 pts)", c4_ok, c4_diag)

	# CHECK 5: Real-World Landmarks & Bridge Grounding Sweep
	var c5_ok: bool = false; var c5_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null and hud != null:
		var pr_xl: Dictionary = await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_zone_spawn_transform", "xa_lo_ha_noi") as Transform3D)
		var g_xl: int = _grounded_count(phys); var lim_xl: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
		var ok_xl: bool = (g_xl == 4 and str(pr_xl.get("zone_id", "")) == "xa_lo_ha_noi" and absf(lim_xl - 60.0) < 0.5)

		var xf_fuel: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_PAD_YAW), FUEL_PAD_POS)
		var pr_ba: Dictionary = await _teleport_and_settle(bus_ctrl, phys, ws, hud, xf_fuel)
		var g_ba: int = _grounded_count(phys); var hp_ba: float = float(phys.call("get_integrity_ratio"))
		var ok_ba: bool = (g_ba == 4 and absf(hp_ba - 1.0) < 0.001 and str(pr_ba.get("zone_id", "")) == "binh_an_fuel")

		var pr_br: Dictionary = await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_lane_xf(ws, 3930.0, 3.5))
		var g_br: int = _grounded_count(phys); var y_br: float = phys.global_position.y
		var ok_br: bool = (g_br == 4 and y_br > 11.5 and y_br > WATER_DATUM_Y_M + 9.5 and absf(float(pr_br.get("s_m", 0.0)) - 3930.0) < 25.0 and str(pr_br.get("zone_id", "")) == "cau_dong_nai")

		var pr_dn: Dictionary = await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_lane_xf(ws, 4480.0, 3.5))
		var g_dn: int = _grounded_count(phys); var hp_dn: float = float(phys.call("get_integrity_ratio"))
		var ok_dn: bool = (g_dn == 4 and absf(hp_dn - 1.0) < 0.001 and absf(float(pr_dn.get("s_m", 0.0)) - 4480.0) < 25.0 and str(pr_dn.get("zone_id", "")) == "dong_nai_east")

		c5_ok = ok_xl and ok_ba and ok_br and ok_dn
		c5_diag = "xl=%s(g=%d,lim=%.0f) fuel=%s(g=%d,hp=%.2f) br=%s(g=%d,y=%.2f,s=%.0f) dn=%s(g=%d,s=%.0f)" % [
			str(ok_xl), g_xl, lim_xl, str(ok_ba), g_ba, hp_ba, str(ok_br), g_br, y_br, float(pr_br.get("s_m", 0.0)), str(ok_dn), g_dn, float(pr_dn.get("s_m", 0.0))
		]
	_check("Check 5: Landmarks & Bridge Grounding Sweep (xa_lo_ha_noi 60, VN-Oil bay 0 dmg, Cau Dong Nai Y>11.5m, dong_nai_east)", c5_ok, c5_diag)

	# CHECK 6: Field POI Interactivity (FuelPad, RestBay, TurnaroundZone, standalone BotLaneTrigger)
	var c6_ok: bool = false; var c6_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null and env_l != null and eb != null and ps != null:
		_field_active = false; _field_info.clear(); _field_completed.clear(); _toll_events.clear()
		_toggle_spies(eb, true)

		# 6a. binh_an_fuel_pad_01: drain to 0.35, park -> refuel to 1.00
		bus_ctrl.call("apply_emergency_service", 0.35, 1.0)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_PAD_YAW), FUEL_PAD_POS), 18)
		var f_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "binh_an_fuel_pad_01" and str(_field_info.get("kind", "")) == "fuel" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "binh_an_fuel_pad_01", "fuel")
		await process_frame; await physics_frame; await process_frame
		var f_phys: float = float(phys.call("get_fuel_ratio")); var f_prof: float = float(ps.call("get_bus_fuel_ratio"))
		var ok_fuel: bool = f_avail and absf(f_phys - 1.0) < 0.01 and absf(f_prof - 1.0) < 0.01

		# 6a2. binh_an_repair_bay_01: damage to 0.45, park inside Gara bay -> repair to 1.00
		bus_ctrl.call("apply_emergency_service", 1.0, 0.45)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REPAIR_BAY_YAW), REPAIR_BAY_POS), 18)
		var rp_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "binh_an_repair_bay_01" and str(_field_info.get("kind", "")) == "repair" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "binh_an_repair_bay_01", "repair")
		await process_frame; await physics_frame; await process_frame
		var rp_phys: float = float(phys.call("get_integrity_ratio")); var rp_prof: float = float(ps.call("get_bus_integrity_ratio"))
		var ok_rep: bool = rp_avail and absf(rp_phys - 1.0) < 0.01 and absf(rp_prof - 1.0) < 0.01

		# 6b. bxmd_rest_bay_01: park -> rest advances EnvironmentLighting +6.0h
		var prev_dyn: bool = bool(env_l.call("is_dynamic_cycle_enabled"))
		env_l.call("set_dynamic_cycle_enabled", false)
		var h0: float = float(env_l.call("get_current_hour_24"))
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_BAY_YAW), REST_BAY_POS), 18)
		var r_avail: bool = _field_active and str(_field_info.get("trigger_id", "")) == "bxmd_rest_bay_01" and str(_field_info.get("kind", "")) == "rest" and bool(_field_info.get("can_trigger", false))
		eb.emit_signal("field_interact_requested", "bxmd_rest_bay_01", "rest")
		await process_frame; await process_frame
		var h_delta: float = fposmod(float(env_l.call("get_current_hour_24")) - h0, 24.0)
		env_l.call("set_dynamic_cycle_enabled", prev_dyn)
		var ok_rest: bool = r_avail and absf(h_delta - 6.0) < 0.15

		# 6c. dong_nai_frontier_turnaround: non-blocking advisory (can_trigger == false)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_lane_xf(ws, 4480.0, 3.5), 18)
		var ok_turn: bool = _field_active and str(_field_info.get("trigger_id", "")) == "dong_nai_frontier_turnaround" and str(_field_info.get("kind", "")) == "turnaround" and (not bool(_field_info.get("can_trigger", true)))

		# 6d. Standalone BotLaneTrigger unit test: 25 km/h lifts arm > 70 deg & emits EventBus.toll_paid
		var bot_box: Node3D = Node3D.new(); bot_box.name = "AuditBotBox"; root.add_child(bot_box)
		var bot_scr: Script = load(PATH_BOT_LANE) as Script
		var bot: RefCounted = bot_scr.new() as RefCounted
		bot.call("configure", {"trigger_id": "bot_test_01", "station_id": "bot_ql20_01", "pos": [0.0, 0.0, 0.0], "yaw_rad": 0.0, "fee_vnd": 45000, "half_extents": [3.5, 14.0]}, "test_sec")
		bot.call("build_visual", bot_box); _toll_events.clear()
		for _bi: int in range(20): bot.call("step", 0.05, Vector3(0.0, 0.5, 0.0), 25.0, true)
		var arm_deg: float = float(bot.call("get_arm_angle_deg"))
		var ok_bot: bool = arm_deg > 70.0 and _toll_events.size() == 1 and str(_toll_events[0]["station_id"]) == "bot_ql20_01" and int(_toll_events[0]["fee_vnd"]) == 45000
		bot.call("cleanup", true); bot = null; bot_scr = null; root.remove_child(bot_box); bot_box.free(); bot_box = null
		_toggle_spies(eb, false)

		c6_ok = ok_fuel and ok_rep and ok_rest and ok_turn and ok_bot
		c6_diag = "fuel=%s(av=%s,%.2f/%.2f) rep=%s(av=%s,%.2f/%.2f) rest=%s(av=%s,dh=%.2f) turn=%s bot=%s(deg=%.1f,tolls=%d)" % [
			str(ok_fuel), str(f_avail), f_phys, f_prof, str(ok_rep), str(rp_avail), rp_phys, rp_prof, str(ok_rest), str(r_avail), h_delta, str(ok_turn), str(ok_bot), arm_deg, _toll_events.size()
		]
	_check("Check 6: Field POI Interactivity (FuelPad 0.35->1.00, RepairBay 0.45->1.00, RestBay +6h, Turnaround & BotLane >70 deg)", c6_ok, c6_diag)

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
		var river_unclipped: bool = rw_mi != null and rw_mi.visibility_range_end <= 0.01
		if not is_headless:
			var probe_xfs: Array[Transform3D] = [ws.call("get_clear_lane_transform", 700.0, 3.5) as Transform3D, ws.call("get_clear_lane_transform", 1000.0, 3.5) as Transform3D]
			for uz: String in ["xa_lo_ha_noi", "binh_an_fuel", "cau_dong_nai", "dong_nai_east"]: probe_xfs.append(ws.call("get_zone_spawn_transform", uz) as Transform3D)
			for pxf: Transform3D in probe_xfs:
				await _teleport_and_settle(bus_ctrl, phys, ws, hud, pxf, 12)
				cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
				for _uf: int in range(6):
					await process_frame; max_dc = maxi(max_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))); max_prims = maxi(max_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		var mat_mis: int = int(bus_ctrl.call("count_material_attribute_mismatches"))
		var vulkan_ok: bool = is_headless or (max_dc > 0 and max_dc < GameConstants.MAX_DRAW_CALLS_MOBILE and max_prims > 0 and max_prims <= GameConstants.MAX_PRIMITIVES_1P_MOBILE)
		if not is_headless: print("  [INFO] Live Vulkan rt01 peak metrics: draw_calls=%d (<%d) | 1p_prims=%d (<=%d) | river_vr=%.1f" % [max_dc, GameConstants.MAX_DRAW_CALLS_MOBILE, max_prims, GameConstants.MAX_PRIMITIVES_1P_MOBILE, rw_mi.visibility_range_end if rw_mi != null else -1.0])
		c9_ok = presets_ok and river_unclipped and vulkan_ok and mat_mis == 0
		c9_diag = "presets=%s river=%s headless=%s dc=%d(<%d) prims=%d(<=%d) mat_mis=%d" % [
			str(presets_ok), str(river_unclipped), str(is_headless), max_dc, GameConstants.MAX_DRAW_CALLS_MOBILE, max_prims, GameConstants.MAX_PRIMITIVES_1P_MOBILE, mat_mis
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
		if picker != null and btn_next != null and z_btns.size() == 4:
			var r_ids: Array = picker.call("get_available_route_ids") as Array
			var has_both: bool = (ROUTE_RT00 in r_ids) and (ROUTE_RT01 in r_ids)
			for _k0: int in range(r_ids.size()):
				if str(picker.call("get_selected_route_id")) == ROUTE_RT00: break
				btn_next.pressed.emit(); await process_frame
			var z0_ids: Array = picker.call("get_active_zone_ids") as Array if picker.has_method("get_active_zone_ids") else []
			var on_rt00: bool = str(picker.call("get_selected_route_id")) == ROUTE_RT00 and z0_ids.size() == 4 and (z_btns[0] as Button).visible and (z_btns[3] as Button).visible
			for _k1: int in range(r_ids.size()):
				if str(picker.call("get_selected_route_id")) == ROUTE_RT01: break
				btn_next.pressed.emit(); await process_frame
			await process_frame
			var on_rt01: bool = str(picker.call("get_selected_route_id")) == ROUTE_RT01
			var z1_ids: Array = picker.call("get_active_zone_ids") as Array if picker.has_method("get_active_zone_ids") else []
			var zids_ok: bool = (z1_ids.size() == 4 and str(z1_ids[0]) == "bxmd_moi" and str(z1_ids[1]) == "xa_lo_ha_noi" and str(z1_ids[2]) == "binh_an_fuel" and str(z1_ids[3]) == "cau_dong_nai")
			var vi_lbls: Array[String] = []; var all_vis: bool = true
			for b_v: Variant in z_btns:
				var b: Button = b_v as Button
				if b == null or not b.visible: all_vis = false
				vi_lbls.append(b.text.to_lower() if b != null else "")
			var vi_ok: bool = all_vis and (vi_lbls[0].contains("miền đông") or vi_lbls[0].contains("bến xe")) and vi_lbls[1].contains("hà nội") and (vi_lbls[2].contains("bình an") or vi_lbls[2].contains("xăng")) and vi_lbls[3].contains("đồng nai")
			loc.call("set_language", "en", false); await process_frame; await process_frame
			var en_lbls: Array[String] = []
			for b_v: Variant in z_btns:
				var b: Button = b_v as Button
				en_lbls.append(b.text.to_lower() if b != null else "")
			var en_ok: bool = (en_lbls[0].contains("mien dong") or en_lbls[0].contains("terminal")) and en_lbls[1].contains("hanoi") and (en_lbls[2].contains("binh an") or en_lbls[2].contains("fuel")) and en_lbls[3].contains("dong nai") and vi_lbls != en_lbls
			loc.call("set_language", "vi", false); await process_frame; picker.call("close")
			c7_ok = has_both and on_rt00 and on_rt01 and zids_ok and vi_ok and en_ok
			c7_diag = "both=%s rt00=%s rt01=%s zids=%s vi=%s(%s) en=%s(%s)" % [str(has_both), str(on_rt00), str(on_rt01), str(zids_ok), str(vi_ok), str(vi_lbls), str(en_ok), str(en_lbls)]
		picker = null; btn_next = null; z_btns = []; z_btns_v = null
		root.remove_child(menu_inst); menu_inst.queue_free(); menu_inst = null
		for _d7: int in range(6): await process_frame
		await create_timer(0.10).timeout
	menu_ps = null
	_check("Check 7: FreeDrivePickerDialog switches rt00 (4 zones) -> rt01 (4 bilingual zones) cleanly", c7_ok, c7_diag)

	# CHECK 8: ShaderPrewarmer (63 Shaders incl. vn_terrain_splat_4l, vn_river_water & vn_traffic_countdown)
	var pw_scr: Script = load(PATH_PREWARMER) as Script
	var pw: RefCounted = pw_scr.new() as RefCounted
	var cat: Array[Material] = pw.call("build_catalog", true) as Array[Material]
	var has_a: bool = false; var has_t: bool = false; var has_t4: bool = false; var has_rw: bool = false; var has_tc: bool = false
	for mat: Material in cat:
		if mat is ShaderMaterial and (mat as ShaderMaterial).shader != null:
			var sp: String = (mat as ShaderMaterial).shader.resource_path
			if sp == SHADER_ROAD_ASPHALT: has_a = true
			elif sp == SHADER_TERRAIN_SPLAT: has_t = true
			elif sp == SHADER_TERRAIN_4L: has_t4 = true
			elif sp == SHADER_RIVER_WATER: has_rw = true
			elif sp == SHADER_TRAFFIC_COUNTDOWN: has_tc = true
	var cat_cnt: int = cat.size(); var tot_cnt: int = int(pw.call("get_total_count"))
	pw.call("release"); pw = null; pw_scr = null; cat = []
	_check(
		"Check 8: ShaderPrewarmer builds 63 Forward Mobile shaders incl. terrain_4l, river_water & traffic_countdown",
		cat_cnt == 63 and tot_cnt == 63 and has_a and has_t and has_t4 and has_rw and has_tc,
		"cnt=%d/%d asphalt=%s splat=%s splat4l=%s water=%s countdown=%s" % [cat_cnt, tot_cnt, str(has_a), str(has_t), str(has_t4), str(has_rw), str(has_tc)]
	)

	# CHECK 9: Multi-Time (Day/Sunset/Night/Wet) & Live Vulkan Budget Guard
	_check("Check 9: Multi-Time (Day/Sunset/Night/Wet) & Live Vulkan Budget Guard (<350 DC, <=280k 1P Prims, 0 mismatches)", c9_ok, c9_diag)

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
