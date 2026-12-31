extends SceneTree

# Domain Regression Suite: v0.2.4 (Build 30) Seamless Terrain, Junction Aprons,
# MSE Retaining Walls, Unified 360-deg Roundabout Ring & Building Plinths.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan:
#   1. Sector JSON v0.2.4 contract (seam_audit_version==2, 46 aprons, closed ring, paved_lots bools)
#   2. Baked seg_01 v0.2.4 engine node & concave collision audit in Main.tscn
#   3. Bridge abutment lip continuity raycast sweep across all 4 bridge abutments (0 holes, <=0.45m step)
#   4. 16-spot Km 01-05 junction, U-turn, roundabout & waterfront bus grounding (0 wheel sink, hp>=0.99)
#   5. Continuous 4.0s driving test across Vung Tau merge gore (apron_vt_se_in_ml -> ground ramp)
#   6. Live Vulkan budget guard (1280x720 + 1560x720 steady 30 Hz mirror: DC<350, Prims<=360k, VRAM<=230MB) & 0 orphan leaks

const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG01_JSON_PATH: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json"
const SEG01_NODE_NAME: String = "Sector_seg_01_tphcm_bxmd"
const BRIDGE_LIP_OFFSETS: PackedFloat32Array = [-6.0, -2.0, -0.5, 0.0, 0.5, 2.0, 6.0]
const BRIDGE_LIP_LATS: PackedFloat32Array = [-5.0, 0.0, 5.0]
const VULKAN_SWEEP_S: PackedFloat32Array = [250.0, 1385.0, 2550.0, 3450.0, 4650.0]

var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	call_deferred("_run")


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])


static func _count_concave_faces(node: Node) -> int:
	if node == null: return 0
	var total: int = 0
	for ch: Node in node.get_children():
		if ch is CollisionShape3D and (ch as CollisionShape3D).shape is ConcavePolygonShape3D:
			total += ((ch as CollisionShape3D).shape as ConcavePolygonShape3D).get_faces().size()
	return total


static func _count_valid_meshes(node: Node) -> int:
	if node == null: return 0
	var cnt: int = 1 if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null and (node as MeshInstance3D).mesh.get_surface_count() > 0) else 0
	for ch: Node in node.get_children(): cnt += _count_valid_meshes(ch)
	return cnt


static func _compute_apron_centroid(apron: Dictionary) -> Vector3:
	var pts: Array = apron.get("polygon_xyz", apron.get("polygon", [])) as Array
	var sum: Vector3 = Vector3.ZERO; var n: int = 0
	for pv: Variant in pts:
		if pv is Array and (pv as Array).size() >= 3:
			var a: Array = pv as Array
			sum += Vector3(float(a[0]), float(a[1]), float(a[2])); n += 1
	return sum / float(n) if n > 0 else Vector3.ZERO


static func _nearest_edge_yaw(edges: Array, pt: Vector3) -> float:
	var best_d2: float = INF; var best_fwd: Vector2 = Vector2(0.0, -1.0)
	for ev: Variant in edges:
		if not (ev is Dictionary): continue
		var cps: Array = (ev as Dictionary).get("control_points", []) as Array
		for i: int in range(cps.size() - 1):
			var a: Array = cps[i] as Array; var b: Array = cps[i + 1] as Array
			if a.size() < 3 or b.size() < 3: continue
			var ax: float = float(a[0]); var az: float = float(a[2])
			var vx: float = float(b[0]) - ax; var vz: float = float(b[2]) - az
			var l2: float = vx * vx + vz * vz
			if l2 < 1e-4: continue
			var t: float = clampf(((pt.x - ax) * vx + (pt.z - az) * vz) / l2, 0.0, 1.0)
			var dx: float = pt.x - (ax + t * vx); var dz: float = pt.z - (az + t * vz)
			var d2: float = dx * dx + dz * dz
			if d2 < best_d2:
				best_d2 = d2; best_fwd = Vector2(vx, vz).normalized()
	return atan2(-best_fwd.x, -best_fwd.y)


static func _raycast_road(space: PhysicsDirectSpaceState3D, x: float, y_top: float, y_bot: float, z: float) -> Dictionary:
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(
		Vector3(x, y_top, z), Vector3(x, y_bot, z), GameConstants.LAYER_ROAD_TERRAIN
	)
	return space.intersect_ray(q)


static func _raycast_bridge_lip_y(space: PhysicsDirectSpaceState3D, sp: Vector3, fwd: Vector3, ref_y: float) -> float:
	# Sample tire-contact micro-bracket (+/- 2 cm) so a <2 mm ConcavePolygon edge seam cannot false-slip
	var best_y: float = -INF
	for d_off: float in [0.0, -0.02, 0.02]:
		var p: Vector3 = sp + fwd * d_off
		var h: Dictionary = _raycast_road(space, p.x, ref_y + 6.0, ref_y - 12.0, p.z)
		if not h.is_empty():
			best_y = maxf(best_y, (h["position"] as Vector3).y)
	return best_y


static func _grounded_count(phys: Node3D) -> int:
	if phys == null or not phys.has_method("get_telemetry_snapshot"): return 0
	return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0))


func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, xf: Transform3D, ticks: int = 22) -> void:
	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.PARK)
	bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("teleport_to_transform", xf)
	for _i: int in range(ticks): await physics_frame
	ws.call("update_focus_position", phys.global_position, true)
	await process_frame


func _run() -> void:
	print("=== BSVN DOMAIN SUITE: v0.2.4 SEAMLESS TERRAIN, JUNCTIONS & PLINTHS ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Sector JSON v0.2.4 Seamless Contract (seg_01_tphcm_bxmd.json)
	var seg_raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(SEG01_JSON_PATH)) if FileAccess.file_exists(SEG01_JSON_PATH) else null
	var seg: Dictionary = seg_raw as Dictionary if seg_raw is Dictionary else {}
	var seam_ver: int = int(seg.get("seam_audit_version", 0))
	var aprons: Array = seg.get("junction_aprons", []) as Array
	var apron_map: Dictionary = {}
	for av: Variant in aprons:
		if av is Dictionary:
			var ad: Dictionary = av as Dictionary
			apron_map[str(ad.get("id", ""))] = ad

	var edges: Array = (seg.get("road_graph", {}) as Dictionary).get("edges", []) as Array
	var ring_edge: Dictionary = {}; var has_old_se: bool = false; var has_old_nw: bool = false
	for ev: Variant in edges:
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var eid: String = str(ed.get("id", ""))
		if eid == "sr_vungtau_roundabout_ring": ring_edge = ed
		elif eid == "sr_vungtau_roundabout_se": has_old_se = true
		elif eid == "sr_vungtau_roundabout_nw": has_old_nw = true

	var ring_cps: Array = ring_edge.get("control_points", []) as Array
	var ring_closed: bool = false; var ring_y_ok: bool = ring_cps.size() >= 24
	if ring_cps.size() >= 24:
		var c0: Array = ring_cps[0] as Array; var cn: Array = ring_cps[ring_cps.size() - 1] as Array
		if c0.size() >= 3 and cn.size() >= 3:
			ring_closed = Vector3(float(c0[0]), float(c0[1]), float(c0[2])).distance_to(Vector3(float(cn[0]), float(cn[1]), float(cn[2]))) <= 0.01
		for cpv: Variant in ring_cps:
			var cp: Array = cpv as Array
			if cp.size() < 3 or absf(float(cp[1]) - 6.20) > 0.01:
				ring_y_ok = false; break

	var lots: Array = seg.get("paved_lots", []) as Array
	var lots_all_bool: bool = lots.size() >= 135; var flat_cnt: int = 0; var conf_cnt: int = 0
	for lv: Variant in lots:
		if not (lv is Dictionary): lots_all_bool = false; continue
		var ft: Variant = (lv as Dictionary).get("flat_terrace", null)
		if typeof(ft) != TYPE_BOOL: lots_all_bool = false
		elif bool(ft): flat_cnt += 1
		else: conf_cnt += 1

	var ring_meta_ok: bool = (str(ring_edge.get("zone_id", "")) == "cau_vuot_vung_tau" and int(ring_edge.get("speed_limit_kmh", 0)) == 40)
	_check(
		"Check 1: Sector JSON v0.2.4 seamless contract (seam_ver=2, 46 aprons, closed 360-deg ring + zone/speed, paved_lots bools)",
		seam_ver == 2 and aprons.size() == 46 and not ring_edge.is_empty() and ring_closed and ring_y_ok and ring_meta_ok and not has_old_se and not has_old_nw and lots_all_bool and flat_cnt >= 30 and conf_cnt >= 90,
		"ver=%d aprons=%d ring=%d(closed=%s,y=%s,meta=%s,old=%s/%s) lots=%d(bool=%s,flat=%d,conf=%d)" % [
			seam_ver, aprons.size(), ring_cps.size(), str(ring_closed), str(ring_y_ok), str(ring_meta_ok),
			str(has_old_se), str(has_old_nw), lots.size(), str(lots_all_bool), flat_cnt, conf_cnt
		]
	)

	# Boot Main.tscn on rt01_saigon_dalat (medium)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "medium")
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": GameConstants.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(4): await process_frame
		for _p: int in range(22): await physics_frame
		await process_frame; await process_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var sec_node: Node = ws.find_child(SEG01_NODE_NAME, true, false) if ws != null else null

	# CHECK 2: Baked Map Engine v0.2.4 Node & Collision Audit
	var c2_ok: bool = false; var c2_diag: String = "missing sector root"
	if sec_node != null:
		var junc_root: Node = sec_node.find_child("RoadJunctionsAndApproaches", true, false)
		var junc_col: StaticBody3D = sec_node.find_child("RoadJunctionCollision", true, false) as StaticBody3D
		var plinth_root: Node = sec_node.find_child("BuildingFoundationPlinths", true, false)
		var terrace_col: StaticBody3D = sec_node.find_child("UrbanFlatTerraceCollision", true, false) as StaticBody3D
		var mse_col: StaticBody3D = sec_node.find_child("ElevatedApproachMSECollision", true, false) as StaticBody3D
		var dem_col: StaticBody3D = sec_node.find_child("DemNearTerrainCollision", true, false) as StaticBody3D
		var rb_root: Node = sec_node.find_child("RiversAndBridges", true, false)
		var br_col0: StaticBody3D = rb_root.find_child("BridgeDeckCollision_0", true, false) as StaticBody3D if rb_root != null else null
		var br_col1: StaticBody3D = rb_root.find_child("BridgeDeckCollision_1", true, false) as StaticBody3D if rb_root != null else null
		var river_mi: MeshInstance3D = rb_root.find_child("RiverWaterSurface", true, false) as MeshInstance3D if rb_root != null else null

		var jm: int = _count_valid_meshes(junc_root); var jf: int = _count_concave_faces(junc_col)
		var pm: int = _count_valid_meshes(plinth_root); var tf: int = _count_concave_faces(terrace_col)
		var mf: int = _count_concave_faces(mse_col); var df: int = _count_concave_faces(dem_col)
		var b0f: int = _count_concave_faces(br_col0); var b1f: int = _count_concave_faces(br_col1)
		var rw_ok: bool = river_mi != null and river_mi.mesh != null and river_mi.mesh.get_surface_count() > 0
		var layers_ok: bool = (
			junc_col != null and junc_col.collision_layer == GameConstants.LAYER_ROAD_TERRAIN
			and terrace_col != null and terrace_col.collision_layer == GameConstants.LAYER_ROAD_TERRAIN
			and mse_col != null and mse_col.collision_layer == GameConstants.LAYER_STATIC_PROPS
			and dem_col != null and dem_col.collision_layer == GameConstants.LAYER_ROAD_TERRAIN
			and br_col0 != null and br_col0.collision_layer == GameConstants.LAYER_ROAD_TERRAIN
			and br_col1 != null and br_col1.collision_layer == GameConstants.LAYER_ROAD_TERRAIN
		)
		var self_cull_fails: int = 0
		for layer_root: Node in [junc_root, plinth_root]:
			if layer_root == null: continue
			for ch: Node in layer_root.get_children():
				if ch is MeshInstance3D:
					var mi: MeshInstance3D = ch as MeshInstance3D
					if mi.mesh != null and mi.visibility_range_end > 0.0:
						var hd: float = mi.mesh.get_aabb().size.length() * 0.5
						if hd >= mi.visibility_range_end * 0.72:
							self_cull_fails += 1
		c2_ok = jm > 0 and jf > 0 and pm >= 1 and tf > 0 and mf > 0 and df > 0 and b0f > 0 and b1f > 0 and rw_ok and layers_ok and self_cull_fails == 0
		c2_diag = "junc=%d/%df plinth=%d terr=%df mse=%df dem=%df br=%df/%df rw=%s layers=%s self_cull=%d" % [jm, jf, pm, tf, mf, df, b0f, b1f, str(rw_ok), str(layers_ok), self_cull_fails]
	_check("Check 2: Baked v0.2.4 engine nodes, concave collisions & 0 Near(0.72x) self-culling (Junctions, Plinths, Terraces, MSE, DEM, Bridges)", c2_ok, c2_diag)

	# CHECK 3: Bridge Abutment Lip Continuity Raycast Sweep (ALL 4 Bridge Abutments)
	var c3_ok: bool = false; var c3_diag: String = "missing physics world"
	if phys != null and phys.get_world_3d() != null:
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var dn_fwd: Vector3 = Vector3(19.22, 0.0, -7.38).normalized()
		var vt_fwd: Vector3 = Vector3(14.51, 0.0, -13.77).normalized()
		var abutments: Array[Dictionary] = [
			{"id": "dongnai_W", "pos": Vector3(2524.70, 12.10, -2397.70), "fwd": dn_fwd},
			{"id": "dongnai_E", "pos": Vector3(2947.61, 10.20, -2560.04), "fwd": dn_fwd},
			{"id": "vungtau_W", "pos": Vector3(3356.73, 11.40, -2804.03), "fwd": vt_fwd},
			{"id": "vungtau_E", "pos": Vector3(3574.35, 11.20, -3010.54), "fwd": vt_fwd},
		]
		var total_rays: int = 0; var hit_rays: int = 0; var max_step_m: float = 0.0; var worst_tag: String = ""
		for ab: Dictionary in abutments:
			var p: Vector3 = ab["pos"] as Vector3; var fwd: Vector3 = ab["fwd"] as Vector3
			var right: Vector3 = fwd.cross(Vector3.UP).normalized(); var aid: String = str(ab["id"])
			for lat: float in BRIDGE_LIP_LATS:
				var prev_y: float = INF
				for off: float in BRIDGE_LIP_OFFSETS:
					total_rays += 1
					var hy: float = _raycast_bridge_lip_y(space, p + fwd * off + right * lat, fwd, p.y)
					if not is_finite(hy):
						worst_tag = "%s(lat=%.0f,off=%.1f)=MISS" % [aid, lat, off]; prev_y = INF; continue
					hit_rays += 1
					if is_finite(prev_y):
						var step_m: float = absf(hy - prev_y)
						if step_m > max_step_m:
							max_step_m = step_m; worst_tag = "%s(lat=%.0f,off=%.1f,dy=%.3f)" % [aid, lat, off, step_m]
					prev_y = hy
		# SCEN-v0.2.4-P1-01 & P1-02 guards: 0 DEM poke on U-turn ramps + solid elevated MSE deck containment!
		var uturn_pokes: int = 0; var worst_poke: float = 0.0
		var road_col: StaticBody3D = sec_node.find_child("RoadSurfaceCollision", true, false) as StaticBody3D if sec_node != null else null
		var junc_col3: StaticBody3D = sec_node.find_child("RoadJunctionCollision", true, false) as StaticBody3D if sec_node != null else null
		var excl_rids: Array[RID] = []
		if road_col != null: excl_rids.append(road_col.get_rid())
		if junc_col3 != null: excl_rids.append(junc_col3.get_rid())
		for ev3: Variant in edges:
			if not (ev3 is Dictionary): continue
			var eid3: String = str((ev3 as Dictionary).get("id", ""))
			if eid3 != "sr_cau_dong_nai_uturn_w" and eid3 != "sr_cau_dong_nai_uturn_e": continue
			var cps3: Array = (ev3 as Dictionary).get("control_points", []) as Array
			for cpv3: Variant in cps3:
				var a3: Array = cpv3 as Array
				var q3: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(Vector3(float(a3[0]), float(a3[1]) + 1.5, float(a3[2])), Vector3(float(a3[0]), float(a3[1]) - 1.5, float(a3[2])), GameConstants.LAYER_ROAD_TERRAIN)
				q3.exclude = excl_rids
				var h3: Dictionary = space.intersect_ray(q3)
				if not h3.is_empty():
					var dy3: float = (h3["position"] as Vector3).y - float(a3[1])
					if dy3 > 0.02: uturn_pokes += 1; worst_poke = maxf(worst_poke, dy3)
		var smp_el: Dictionary = ws.call("get_spline_sample_at_s", 3600.0) as Dictionary
		var p_el: Vector3 = smp_el["pos"] as Vector3; var r_el: Vector3 = smp_el["right"] as Vector3
		var q_mse: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(p_el + r_el * 8.5 + Vector3(0.0, 0.80, 0.0), p_el + r_el * 13.0 + Vector3(0.0, 0.80, 0.0), GameConstants.LAYER_STATIC_PROPS)
		var mse_wall_hit: bool = not space.intersect_ray(q_mse).is_empty()
		c3_ok = total_rays == 84 and hit_rays == total_rays and max_step_m <= 0.45 and uturn_pokes == 0 and mse_wall_hit
		c3_diag = "hits=%d/%d max_step=%.3fm worst=%s uturn_pokes=%d(%.3fm) mse_deck_wall=%s" % [hit_rays, total_rays, max_step_m, worst_tag, uturn_pokes, worst_poke, str(mse_wall_hit)]
	_check("Check 3: Bridge abutment lip continuity (84/84), 0 U-turn DEM pokes & elevated MSE deck containment", c3_ok, c3_diag)

	# CHECK 4: 16-Spot Full 5.20 km Junction, U-Turn, Roundabout & Waterfront Bus Grounding
	var c4_ok: bool = false; var c4_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null:
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var spots: Array[Dictionary] = []
		for aid: String in [
			"apron_duong_so_13_exit_end", "apron_sr_thong_nhat_w_start", "apron_plaza_den_hung_in", "apron_hiep_phu_fuel_in",
			"apron_sr_dt743_tan_van_w_start", "apron_nam_dong_fuel_in", "apron_sr_icd_port_loop_in",
			"apron_uturn_w_in", "apron_uturn_e_in", "apron_vt_ring_se_in", "apron_vt_ring_ql51",
		]:
			var ad: Dictionary = apron_map.get(aid, {}) as Dictionary
			spots.append({"id": aid, "pos": _compute_apron_centroid(ad), "ok_src": not ad.is_empty()})
		spots.append({"id": "icd_waterfront", "pos": Vector3(1628.11, 3.32, -1989.26), "ok_src": true})
		spots.append({"id": "uturn_w_underbridge", "pos": Vector3(2552.99, 4.65, -2408.56), "ok_src": true})
		spots.append({"id": "uturn_e_underbridge", "pos": Vector3(2916.29, 3.55, -2544.80), "ok_src": true})
		spots.append({"id": "vt_roundabout_sw", "pos": Vector3(3465.54, 6.20, -2907.29), "ok_src": true})
		spots.append({"id": "turnaround_apex_km05", "pos": Vector3(3793.05, 9.20, -3218.08), "ok_src": true})

		var pass_spots: int = 0; var worst_sink: float = 0.0; var fails: Array[String] = []
		var space4: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		for sp: Dictionary in spots:
			var sid: String = str(sp["id"]); var pos: Vector3 = sp["pos"] as Vector3
			if not bool(sp["ok_src"]): fails.append("%s(missing)" % sid); continue
			# Tight vertical ray window (+1.8 m .. -2.5 m) stays strictly below overhead bridges at underpass spots
			var hit4: Dictionary = _raycast_road(space4, pos.x, pos.y + 1.8, pos.y - 2.5, pos.z)
			var ref_y: float = (hit4["position"] as Vector3).y if not hit4.is_empty() else pos.y
			var xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, _nearest_edge_yaw(edges, pos)), Vector3(pos.x, ref_y + 0.30, pos.z))
			await _teleport_and_settle(bus_ctrl, phys, ws, xf, 22)
			var gw: int = _grounded_count(phys); var bus_y: float = phys.global_position.y
			var sink_err: float = maxf(0.0, (ref_y + 0.09) - bus_y); var hp: float = float(phys.call("get_integrity_ratio"))
			worst_sink = maxf(worst_sink, sink_err)
			if gw == 4 and sink_err <= 0.05 and hp >= 0.99: pass_spots += 1
			else: fails.append("%s(g=%d,sink=%.3f,hp=%.2f,by=%.2f,ry=%.2f)" % [sid, gw, sink_err, hp, bus_y, ref_y])
		c4_ok = spots.size() == 16 and pass_spots == 16
		c4_diag = "passed=%d/%d worst_sink=%.3fm fails=%s" % [pass_spots, spots.size(), worst_sink, ", ".join(fails)]
	_check("Check 4: 16-spot Km 01-05 junction/U-turn/roundabout/waterfront bus grounding (4/4 wheels, sink <= 0.05 m, hp >= 0.99)", c4_ok, c4_diag)

	# CHECK 5: Real Continuous Driving Test Across Vung Tau Merge Gore (apron_vt_se_in_ml -> ground ramp)
	var c5_ok: bool = false; var c5_diag: String = "missing Main subsystems"
	if bus_ctrl != null and phys != null and ws != null:
		if hud != null: hud.set_process(false)
		bus_ctrl.call("apply_emergency_service", 1.0, 1.0)
		var merge_xf: Transform3D = ws.call("get_clear_lane_transform", 4465.0, 5.0) as Transform3D
		await _teleport_and_settle(bus_ctrl, phys, ws, merge_xf, 14)
		bus_ctrl.call("set_engine_running", true)
		bus_ctrl.call("set_auto_gear", GameConstants.AutoGear.DRIVE)
		bus_ctrl.call("set_parking_brake", false)
		var start_p: Vector3 = phys.global_position; var grounded_ticks: int = 0; var max_drive_sink: float = 0.0
		var space5: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var drive_ticks: int = 240
		for _t: int in range(drive_ticks):
			bus_ctrl.call("set_control_inputs", 0.85, 0.0, 0.0)
			await physics_frame
			var bp: Vector3 = phys.global_position
			ws.call("update_focus_position", bp, false)
			if _grounded_count(phys) == 4: grounded_ticks += 1
			var hit5: Dictionary = _raycast_road(space5, bp.x, bp.y + 1.8, bp.y - 3.0, bp.z)
			if not hit5.is_empty():
				max_drive_sink = maxf(max_drive_sink, maxf(0.0, ((hit5["position"] as Vector3).y + 0.09) - bp.y))
		bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0); bus_ctrl.call("set_parking_brake", true)
		if hud != null: hud.set_process(true)
		var dist_m: float = start_p.distance_to(phys.global_position)
		var g_ratio: float = float(grounded_ticks) / float(drive_ticks); var hp5: float = float(phys.call("get_integrity_ratio"))
		c5_ok = dist_m >= 8.0 and g_ratio >= 0.95 and hp5 >= 0.99 and max_drive_sink <= 0.05
		c5_diag = "dist=%.2fm grounded=%d/%d(%.1f%%) hp=%.3f max_sink=%.3fm" % [dist_m, grounded_ticks, drive_ticks, g_ratio * 100.0, hp5, max_drive_sink]
	_check("Check 5: Continuous 4.0s drive across Vung Tau merge gore (dist >= 8 m, >= 95% 4/4 grounded, hp >= 0.99, 0 sink)", c5_ok, c5_diag)

	# CHECK 6: Live Vulkan Budget Guard (when not headless) & Clean Teardown with 0 Orphan Leaks
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var vulkan_ok: bool = true
	if not is_headless and bus_ctrl != null and phys != null and ws != null and cam_rig != null:
		if env_l != null: env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "medium")
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "medium")
		cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
		for vp_sz: Vector2i in [Vector2i(1280, 720), Vector2i(1560, 720)]:
			root.size = vp_sz
			for _rf: int in range(3): await process_frame
			for sm: float in VULKAN_SWEEP_S:
				await _teleport_and_settle(bus_ctrl, phys, ws, ws.call("get_clear_lane_transform", sm, 4.5) as Transform3D, 12)
				cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
				for _vf: int in range(10):
					await process_frame
					peak_dc = maxi(peak_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
					peak_prims = maxi(peak_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
					peak_vram_mb = maxf(peak_vram_mb, float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / 1048576.0)
		root.size = Vector2i(1280, 720)
		vulkan_ok = peak_dc > 0 and peak_dc < 350 and peak_prims > 0 and peak_prims <= 360000 and peak_vram_mb <= GameConstants.MAX_VRAM_720P_WORLD_V2_MB
		print("  [INFO] Live Vulkan 1280+1560 medium sweep: peak_DC=%d (<350) | peak_1P_Prims=%d (<=360k) | peak_VRAM=%.2f MB (<=%.0f MB)" % [peak_dc, peak_prims, peak_vram_mb, GameConstants.MAX_VRAM_720P_WORLD_V2_MB])

	sec_node = null; ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null
	if main_inst != null:
		if current_scene == main_inst: current_scene = null
		root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
	main_ps = null
	for _df: int in range(8): await process_frame
	await create_timer(0.10).timeout

	if ps != null:
		if not saved_profile.is_empty(): ps.call("apply_from_dictionary", saved_profile)
		else: ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save_before:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save_raw); wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	GameTheme.clear_static_font_cache()
	for _tf: int in range(4): await process_frame

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 6: Live Vulkan budget guard (medium DC<350, Prims<=360k, VRAM<=230MB) & zero orphan node leaks",
		vulkan_ok and orphan_delta == 0,
		"headless=%s vulkan=%s dc=%d prims=%d vram=%.2fMB orphans=%d" % [str(is_headless), str(vulkan_ok), peak_dc, peak_prims, peak_vram_mb, orphan_delta]
	)

	print("=== BSVN v0.2.4 SEAMLESS TERRAIN & JUNCTIONS SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
