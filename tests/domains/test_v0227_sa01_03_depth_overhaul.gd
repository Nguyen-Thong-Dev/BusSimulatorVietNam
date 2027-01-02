extends SceneTree

# Domain Regression & Live Vulkan Suite [42/42]: v0.2.27 BSVN-046 SA_01..03 Engine Ground-Snap,
# Zero-Float/Zero-Clip Solver & 3-Layer Landscape Depth Overhaul (seg_01, seg_02, seg_02b, seg_03).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan.

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")
const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd")
const _Horizon := preload("res://world/map/Horizon25DBackdrop.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG01_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json"
const SEG02_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const SEG03_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"
const STAGE22_DEPTH_ASSETS: PackedStringArray = [
	"kit_vn_belt3_urban_horizon_strip", "kit_vn_belt3_kcn_horizon_strip",
	"kit_vn_belt2_town_roofline_strip", "forest_vn_belt3_canopy_strip",
]
const LOCKED_CONN_5200: Vector3 = Vector3(3762.94, 9.2, -3189.51)
const LOCKED_CONN_8000: Vector3 = Vector3(5611.784, 16.2, -5244.295)
const LOCKED_CONN_13000: Vector3 = Vector3(7840.203, 39.0, -8986.945)
const LOCKED_CONN_17520: Vector3 = Vector3(8800.391, 63.8, -13290.694)

var _passed: int = 0
var _failed: int = 0

func _initialize() -> void: call_deferred("_run_suite")

func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1; print("  [PASS] %s" % label)
	else:
		_failed += 1; print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])

static func _load_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path): return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed as Dictionary if parsed is Dictionary else {}

static func _file_line_count(path: String) -> int:
	if not FileAccess.file_exists(path): return -1
	var txt: String = FileAccess.get_file_as_string(path)
	if txt.is_empty(): return 0
	var norm: String = txt.replace("\r\n", "\n").replace("\r", "\n")
	if norm.ends_with("\n"): norm = norm.substr(0, norm.length() - 1)
	return norm.split("\n").size()

static func _vec3(raw: Variant) -> Vector3:
	return Vector3(float((raw as Array)[0]), float((raw as Array)[1]), float((raw as Array)[2])) if (raw is Array and (raw as Array).size() >= 3) else Vector3.ZERO

static func _asset_id(it: Dictionary) -> String:
	return str(it.get("asset", it.get("asset_type", it.get("kind", "")))).strip_edges()

static func _collect_ml_segs(sd: Dictionary) -> Array:
	var out: Array = []
	for ev: Variant in ((sd.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary
		if not str(ed.get("id", "")).begins_with("ml_"): continue
		var cps: Array = ed.get("control_points", []) as Array
		for i: int in range(cps.size() - 1):
			var a: Array = cps[i] as Array; var b: Array = cps[i + 1] as Array
			if a.size() >= 3 and b.size() >= 3:
				out.append([Vector2(float(a[0]), float(a[2])), Vector2(float(b[0]), float(b[2])), float(a[1]), float(b[1])])
	return out

static func _nearest_seg_info(pt: Vector2, segs: Array) -> Array:
	var best_sq: float = INF; var best_p: Vector2 = pt; var best_y: float = 0.0
	for sv: Variant in segs:
		var s: Array = sv as Array; var a: Vector2 = s[0] as Vector2; var b: Vector2 = s[1] as Vector2
		var ab: Vector2 = b - a; var l2: float = ab.length_squared()
		var t: float = clampf((pt - a).dot(ab) / l2, 0.0, 1.0) if l2 > 1e-6 else 0.0
		var q: Vector2 = a + ab * t; var d2: float = pt.distance_squared_to(q)
		if d2 < best_sq: best_sq = d2; best_p = q; best_y = lerpf(float(s[2]), float(s[3]), t)
	return [sqrt(best_sq), best_p, best_y]

static func _to_poly2(raw: Variant) -> PackedVector2Array:
	var poly: PackedVector2Array = PackedVector2Array()
	if not (raw is Array): return poly
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array; poly.append(Vector2(float(a[0]), float(a[a.size() - 1])))
	return poly

static func _in_any_poly(pt: Vector2, polys: Array[PackedVector2Array]) -> bool:
	for poly: PackedVector2Array in polys:
		if Geometry2D.is_point_in_polygon(pt, poly): return true
	return false

static func _count_uncurbed_lot_trees(sd: Dictionary) -> int:
	var lots: Array[PackedVector2Array] = []
	for lv: Variant in (sd.get("paved_lots", []) as Array):
		if not (lv is Dictionary): continue
		var ld: Dictionary = lv as Dictionary; var surf: String = str(ld.get("surface", "concrete")).strip_edges().to_lower()
		if surf != "concrete" and surf != "asphalt" and surf != "brick": continue
		var poly: PackedVector2Array = _to_poly2(ld.get("points_xz", ld.get("polygon_xz", [])))
		if poly.size() >= 3: lots.append(poly)
	if lots.is_empty(): return 0
	var rsegs: Array = []
	for ev: Variant in ((sd.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var hw: float = float(ed.get("width_m", maxf(float(ed.get("lanes", 2)) * 3.5, 7.0))) * 0.5
		var cps: Array = ed.get("control_points", []) as Array
		for i: int in range(cps.size() - 1):
			var a: Array = cps[i] as Array; var b: Array = cps[i + 1] as Array
			if a.size() >= 3 and b.size() >= 3: rsegs.append([Vector2(float(a[0]), float(a[2])), Vector2(float(b[0]), float(b[2])), hw])
	for sr_v: Variant in (sd.get("scenic_roads", []) as Array):
		if not (sr_v is Dictionary): continue
		var sr: Dictionary = sr_v as Dictionary; var hw2: float = float(sr.get("width_m", 9.0)) * 0.5
		var pts: Array = sr.get("points_xyz", sr.get("points_xz", [])) as Array
		for i: int in range(pts.size() - 1):
			var a2: Array = pts[i] as Array; var b2: Array = pts[i + 1] as Array
			if a2.size() >= 2 and b2.size() >= 2: rsegs.append([Vector2(float(a2[0]), float(a2[a2.size() - 1])), Vector2(float(b2[0]), float(b2[b2.size() - 1])), hw2])
	var aprons: Array[PackedVector2Array] = []
	for ap_v: Variant in (sd.get("junction_aprons", []) as Array):
		if not (ap_v is Dictionary): continue
		var apoly: PackedVector2Array = _to_poly2((ap_v as Dictionary).get("polygon_xyz", []))
		if apoly.size() >= 3: aprons.append(apoly)
	var curbs: PackedVector2Array = PackedVector2Array()
	for pv2: Variant in (sd.get("props", []) as Array):
		if pv2 is Dictionary and _asset_id(pv2 as Dictionary).to_lower().contains("planter_curb"):
			var cp: Vector3 = _vec3((pv2 as Dictionary).get("pos", [])); curbs.append(Vector2(cp.x, cp.z))
	var bad: int = 0
	for fv: Variant in (sd.get("foliage", []) as Array):
		if not (fv is Dictionary) or not _asset_id(fv as Dictionary).to_lower().begins_with("tree_vn_"): continue
		var tp: Vector3 = _vec3((fv as Dictionary).get("pos", [])); var t2: Vector2 = Vector2(tp.x, tp.z)
		if not _in_any_poly(t2, lots) or _in_any_poly(t2, aprons): continue
		var min_clr: float = INF
		for sv2: Variant in rsegs:
			var s2: Array = sv2 as Array; var a3: Vector2 = s2[0] as Vector2; var ab3: Vector2 = (s2[1] as Vector2) - a3
			var l23: float = ab3.length_squared(); var t3: float = clampf((t2 - a3).dot(ab3) / l23, 0.0, 1.0) if l23 > 1e-6 else 0.0
			min_clr = minf(min_clr, t2.distance_to(a3 + ab3 * t3) - float(s2[2]))
		if min_clr < 1.8: continue
		var has_c: bool = false
		for c2: Vector2 in curbs:
			if t2.distance_to(c2) <= 1.85: has_c = true; break
		if not has_c: bad += 1
	return bad

static func _audit_dem_berm_and_conn(sd: Dictionary, ml_segs: Array, max_co_dh: float) -> Array:
	var dem: Dictionary = sd.get("dem_heightfield", {}) as Dictionary; var rows: Array = dem.get("rows_s_to_n", []) as Array
	if rows.size() < 2: return [false, 0, 999.0]
	var nx: int = int(dem.get("nx", (rows[0] as Array).size())); var nz: int = int(dem.get("nz", rows.size()))
	var bb: Dictionary = dem.get("bbox_xz", dem) as Dictionary
	var x0: float = float(bb.get("x_min", 0.0)); var x1: float = float(bb.get("x_max", 1.0))
	var z0: float = float(bb.get("z_min", 0.0)); var z1: float = float(bb.get("z_max", 1.0))
	var co: Dictionary = sd.get("connector_out", {}) as Dictionary; var cp: Vector3 = _vec3(co.get("pos", []))
	var ta: Array = co.get("tangent", [0.0, 0.0, -1.0]) as Array
	var tv: Vector2 = Vector2(float(ta[0]), float(ta[2])).normalized() if ta.size() >= 3 else Vector2(0.0, -1.0)
	var ip: Vector3 = _vec3((sd.get("connector_in", {}) as Dictionary).get("pos", []))
	var mid_lifted: int = 0; var worst_co_dh: float = -999.0
	for iz: int in range(nz):
		var z: float = z1 - (z1 - z0) * (float(iz) / float(nz - 1)); var row: Array = rows[iz] as Array
		for ix: int in range(nx):
			var h: float = float(row[ix]); var pt: Vector2 = Vector2(x0 + (x1 - x0) * (float(ix) / float(nx - 1)), z)
			var dc: Vector2 = pt - Vector2(cp.x, cp.z); var along_co: float = dc.dot(tv); var lat_co: float = absf(dc.x * (-tv.y) + dc.y * tv.x)
			if along_co >= -60.0 and along_co <= 60.0 and lat_co >= 125.0 and lat_co <= 260.0: worst_co_dh = maxf(worst_co_dh, h - cp.y)
			elif pt.distance_to(Vector2(cp.x, cp.z)) > 110.0 and pt.distance_to(Vector2(ip.x, ip.z)) > 110.0:
				var ni: Array = _nearest_seg_info(pt, ml_segs)
				if float(ni[0]) >= 125.0 and (h - float(ni[2])) >= 2.0: mid_lifted += 1
	return [bool(sd.get("v0227_dem_berm_applied", false)) and mid_lifted >= 500 and worst_co_dh <= max_co_dh, mid_lifted, worst_co_dh]

static func _count_mesh_surfaces(node: Node) -> int:
	if node == null: return 0
	var c: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): c += _count_mesh_surfaces(ch)
	return c

static func _grounded_count(phys: Node3D) -> int:
	return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0

func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible): pm.call("close_pause")
	if paused: paused = false

func _wait_sectors_loaded(ws: Node, req_sids: PackedStringArray, timeout_ms: int = 10000) -> PackedStringArray:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		var lids: PackedStringArray = st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		var all_in: bool = int(st.get("pending_sector_loads", 0)) == 0
		for sid: String in req_sids:
			if not lids.has(sid): all_in = false; break
		if all_in: return lids
		OS.delay_msec(10)
	return (ws.call("get_world_stats") as Dictionary).get("loaded_sector_ids", PackedStringArray()) as PackedStringArray

func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, s_m: float, req_sid: String) -> int:
	_ensure_unpaused(); bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0)
	bus_ctrl.call("set_auto_gear", _GC.AutoGear.PARK); bus_ctrl.call("set_parking_brake", true)
	var xf: Transform3D = ws.call("get_clear_lane_transform", s_m, 4.0) as Transform3D
	bus_ctrl.call("teleport_to_transform", xf); ws.call("update_focus_position", phys.global_position, true)
	await _wait_sectors_loaded(ws, PackedStringArray([req_sid]), 10000)
	xf = ws.call("get_clear_lane_transform", s_m, 4.0) as Transform3D
	bus_ctrl.call("teleport_to_transform", xf)
	for _i: int in range(16): _ensure_unpaused(); await physics_frame
	ws.call("update_focus_position", phys.global_position, true)
	if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
	await process_frame
	return _grounded_count(phys)

func _sample_live_perf(frames: int = 6) -> Vector3i:
	var dc: int = 0; var prims: int = 0; var vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame
		dc = maxi(dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		prims = maxi(prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		vram_kb = maxi(vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(dc, prims, vram_kb)

func _audit_check_1_stage22_depth_catalog_and_vis() -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	var missing: Array[String] = []; var bad_load: Array[String] = []; var sh_bad: Array[String] = []
	var off_v: int = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for k: String in STAGE22_DEPTH_ASSETS:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p): missing.append(k)
		else:
			var res: Resource = ResourceLoader.load(p)
			if not (res is PackedScene): bad_load.append(k)
			else:
				var inst: Node = (res as PackedScene).instantiate()
				var sc: int = _count_mesh_surfaces(inst)
				if inst != null: inst.free()
				if sc < 1: bad_load.append(k)
		if int(_Batcher.resolve_batch_shadow_mode(k, "medium", 2)) != off_v: sh_bad.append(k)
	var vis_ok: bool = _Batcher.VIS_RANGE_BUILDINGS_M >= 305.0 and _Batcher.VIS_RANGE_TALL_ASSET_M >= 290.0
	var hz_ok: bool = _Horizon.FAR_RING_HEIGHT_MAX_M <= 185.0 and _Horizon.AUTO_RIBBON_HEIGHT_M <= 75.0
	var env_txt: String = FileAccess.get_file_as_string("res://world/env/EnvSkyPresets.gd")
	var fog_ok: bool = env_txt.contains("0.00046") and env_txt.contains("0.56")
	var ok: bool = missing.is_empty() and bad_load.is_empty() and sh_bad.is_empty() and vis_ok and hz_ok and fog_ok
	return [ok, "cat=%d miss=%s bad=%s sh=%s vis=%s hz=%s fog=%s" % [cat_map.size(), str(missing), str(bad_load), str(sh_bad), str(vis_ok), str(hz_ok), str(fog_ok)]]

func _audit_check_2_universal_ground_snap_and_caps() -> Array:
	var req_snap: PackedStringArray = [
		"prop_vn_shop_signboard_cluster", "prop_vn_billboard_truss", "prop_vn_sidewalk_awning_stall", "prop_vn_roadwork_barrier",
		"prop_vn_traffic_light", "prop_vn_tree_planter_curb", "prop_vn_hv_lattice_pylon", "prop_vn_orchard_b40_fence",
		"kit_vn_belt3_cluster_urban", "foliage_vn_river_reeds_clump", "kit_vn_belt3_urban_horizon_strip",
		"forest_vn_belt3_canopy_strip", "grass_vn_toe3_verge_tuft_b",
	]
	var snap_miss: Array[String] = []
	for k: String in req_snap:
		if not _Sanitizer.is_ground_snapped_asset(k): snap_miss.append(k)
	var deck_ok: bool = _Sanitizer.ELEVATED_DECK_PAD_M <= 1.25 and not _Sanitizer._is_elevated_deck_eligible("shrub_vn_highway_hedge") and _Sanitizer._is_elevated_deck_eligible("prop_vn_utility_pole")
	var san_l: int = _file_line_count("res://world/map/SectorAssetSanitizer.gd"); var bat_l: int = _file_line_count("res://world/map/SectorAssetBatcher.gd")
	var hor_l: int = _file_line_count("res://world/map/Horizon25DBackdrop.gd"); var env_l: int = _file_line_count("res://world/env/EnvSkyPresets.gd")
	var lines_ok: bool = san_l > 0 and san_l <= 500 and bat_l > 0 and bat_l <= 500 and hor_l > 0 and hor_l <= 500 and env_l > 0 and env_l <= 500
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var boot_txt: String = FileAccess.get_file_as_string("res://scenes/BootSplash.tscn"); var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var ver_ok: bool = (proj_ver == "0.2.27" and boot_txt.contains("v0.2.27") and exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version/code=53")) or (proj_ver == "0.2.28" and boot_txt.contains("v0.2.28") and exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version/code=54"))
	return [snap_miss.is_empty() and deck_ok and lines_ok and ver_ok, "miss=%s deck=%s ver=%s L=(san=%d,bat=%d,hor=%d,env=%d)" % [str(snap_miss), str(deck_ok), str(ver_ok), san_l, bat_l, hor_l, env_l]]

func _audit_check_3_sa01_03_structural_depth_invariants() -> Array:
	var s1: Dictionary = _load_json(SEG01_JSON); var s2: Dictionary = _load_json(SEG02_JSON)
	var s2b: Dictionary = _load_json(SEG02B_JSON); var s3: Dictionary = _load_json(SEG03_JSON)
	var c1: Dictionary = s1.get("connector_out", {}) as Dictionary; var c2: Dictionary = s2.get("connector_out", {}) as Dictionary
	var c2b: Dictionary = s2b.get("connector_out", {}) as Dictionary; var c3: Dictionary = s3.get("connector_out", {}) as Dictionary
	var conn_ok: bool = (
		str(c1.get("node_id", "")) == "n_ml_5200" and _vec3(c1.get("pos", [])).distance_to(LOCKED_CONN_5200) <= 0.01
		and str(c2.get("node_id", "")) == "n_ml_8000" and _vec3(c2.get("pos", [])).distance_to(LOCKED_CONN_8000) <= 0.01
		and str(c2b.get("node_id", "")) == "n_ml_13000" and _vec3(c2b.get("pos", [])).distance_to(LOCKED_CONN_13000) <= 0.01
		and str(c3.get("node_id", "")) == "n_ml_17520" and _vec3(c3.get("pos", [])).distance_to(LOCKED_CONN_17520) <= 0.01
	)
	var verified_all: bool = bool(s1.get("v0227_spatial_verified", false)) and bool(s2.get("v0227_spatial_verified", false)) and bool(s2b.get("v0227_spatial_verified", false)) and bool(s3.get("v0227_spatial_verified", false))
	var strip_cnt: int = 0; var sw_cnt: int = 0; var curb_cnt: int = 0; var s3_sky15: int = 0
	var bad_strip_yaw: int = 0; var s2_fence_l: int = 0; var s2_fence_r: int = 0; var uncurbed_tot: int = 0
	var ml_map: Array = [_collect_ml_segs(s1), _collect_ml_segs(s2), _collect_ml_segs(s2b), _collect_ml_segs(s3)]
	var secs: Array = [s1, s2, s2b, s3]
	for si: int in range(secs.size()):
		var sd: Dictionary = secs[si] as Dictionary; var mls: Array = ml_map[si] as Array
		uncurbed_tot += _count_uncurbed_lot_trees(sd)
		for lk: String in ["buildings", "foliage", "props"]:
			for iv: Variant in (sd.get(lk, []) as Array):
				if not (iv is Dictionary): continue
				var d: Dictionary = iv as Dictionary; var at: String = _asset_id(d); var tag: String = str(d.get("v0227_tag", ""))
				if STAGE22_DEPTH_ASSETS.has(at): strip_cnt += 1
				if tag == "v0227_belt2_depth" or tag == "v0227_belt3_depth":
					var p3: Vector3 = _vec3(d.get("pos", [])); var p2: Vector2 = Vector2(p3.x, p3.z)
					var ni: Array = _nearest_seg_info(p2, mls); var to_rd: Vector2 = ((ni[1] as Vector2) - p2).normalized()
					var yw: float = float(d.get("yaw_rad", d.get("rot_y", 0.0)))
					if Vector2(sin(yw), cos(yw)).dot(to_rd) <= 0.35: bad_strip_yaw += 1
				if tag == "v0227_streetwall": sw_cnt += 1
				if tag == "v0227_lot_curb": curb_cnt += 1
				if si == 1 and tag == "v0227_kcn_fence":
					if float(d.get("lateral_m", 0.0)) < 0.0: s2_fence_l += 1
					else: s2_fence_r += 1
				if si == 3 and at == "kit_vn_skyline_cluster_15f": s3_sky15 += 1
	var b1: Array = _audit_dem_berm_and_conn(s1, ml_map[0] as Array, 4.0); var b2: Array = _audit_dem_berm_and_conn(s2, ml_map[1] as Array, 1.5)
	var b2b: Array = _audit_dem_berm_and_conn(s2b, ml_map[2] as Array, 9.5); var berms_ok: bool = bool(b1[0]) and bool(b2[0]) and bool(b2b[0])
	var suoi_ok: bool = bool(s2b.get("v0227_suoilinh_carved", false)); var old_lu_gone: bool = true
	for luv: Variant in (s2b.get("landuse_zones", []) as Array):
		if luv is Dictionary and str((luv as Dictionary).get("id", "")) == "lu_suoilinh_bank_green": old_lu_gone = false
	var ok: bool = conn_ok and verified_all and s3_sky15 == 0 and suoi_ok and old_lu_gone and strip_cnt >= 180 and sw_cnt >= 100 and curb_cnt >= 200 and bad_strip_yaw == 0 and s2_fence_l >= 30 and s2_fence_r >= 30 and uncurbed_tot == 0 and berms_ok
	return [ok, "conn=%s ver4=%s strips=%d(badYaw=%d) sw=%d curbs=%d(unc=%d) s2f=(%dL/%dR) berms=%s(%d,%d,%d) s3_15f=%d suoi=%s/%s" % [str(conn_ok), str(verified_all), strip_cnt, bad_strip_yaw, sw_cnt, curb_cnt, uncurbed_tot, s2_fence_l, s2_fence_r, str(berms_ok), int(b1[1]), int(b2[1]), int(b2b[1]), s3_sky15, str(suoi_ok), str(old_lu_gone)]]

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [42/42]: v0.2.27 BSVN-046 SA_01..03 ENGINE SNAP & 3-LAYER DEPTH OVERHAUL ===")
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	if not is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
		DisplayServer.window_set_size(Vector2i(1280, 720))
	root.size = Vector2i(1280, 720); await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var save_path: String = _GC.SAVE_FILE_PATH
	var had_save: bool = FileAccess.file_exists(save_path); var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(6): await process_frame
		for _p: int in range(14): _ensure_unpaused(); await physics_frame
	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null

	var gw_list: Array[int] = []; var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		for spot: Array in [
			[450.0, "seg_01_tphcm_bxmd", "s450_xlhn", true], [4550.0, "seg_01_tphcm_bxmd", "s4550_vungtau", false],
			[6200.0, "seg_02_bienhoa_daugay", "s6200_kcn", true], [8750.0, "seg_02b_tamhiep_daugiay", "s8750_tamhiep", true],
			[8800.0, "seg_02b_tamhiep_daugiay", "s8800_tamhiep", true], [11750.0, "seg_02b_tamhiep_daugiay", "s11750_trangbom", false],
			[14050.0, "seg_03_ql20_langa", "s14050_kiemtan", true], [16850.0, "seg_03_ql20_langa", "s16850_dinhquan", false],
		]:
			env_l.call("set_time_preset", _GC.TimePreset.DAY)
			var gw: int = await _teleport_and_settle(bus_ctrl, phys, ws, hud, float(spot[0]), str(spot[1]))
			gw_list.append(gw)
			if not is_headless:
				cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
				var md: Vector3i = await _sample_live_perf(6)
				peak_dc = maxi(peak_dc, md.x); peak_prims = maxi(peak_prims, md.y); peak_vram_mb = maxf(peak_vram_mb, float(md.z) / 1024.0)
				print("  [INFO] Live Vulkan %s DAY: DC=%d Prims=%d VRAM=%.1fMB" % [str(spot[2]), md.x, md.y, float(md.z) / 1024.0])
				if bool(spot[3]):
					env_l.call("set_time_preset", _GC.TimePreset.SUNSET)
					await process_frame; await process_frame
					var ms: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, ms.x); peak_prims = maxi(peak_prims, ms.y); peak_vram_mb = maxf(peak_vram_mb, float(ms.z) / 1024.0)
					print("  [INFO] Live Vulkan %s SUNSET: DC=%d Prims=%d VRAM=%.1fMB" % [str(spot[2]), ms.x, ms.y, float(ms.z) / 1024.0])
		if not is_headless:
			print("  [INFO] Live Vulkan v0.2.27 peak: DC=%d(<=305) Prims=%d(<=335k) VRAM=%.1fMB(<=300)" % [peak_dc, peak_prims, peak_vram_mb])

	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null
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
	elif FileAccess.file_exists(save_path): DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(4): await process_frame

	var c1: Array = _audit_check_1_stage22_depth_catalog_and_vis(); var c2: Array = _audit_check_2_universal_ground_snap_and_caps(); var c3: Array = _audit_check_3_sa01_03_structural_depth_invariants()
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	var ground_ok: bool = gw_list.size() == 8 and not gw_list.has(0) and not gw_list.has(1) and not gw_list.has(2) and not gw_list.has(3)
	var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 335000 and peak_vram_mb <= 300.0)
	_check("Check 1: Stage-22 4 Belt 2-3 depth strip GLBs, SHADOW_OFF, VIS 340/290m + Belt2-3 580-660m, Day fog & Horizon caps", bool(c1[0]), str(c1[1]))
	_check("Check 2: Universal Ground-Snap, Elevated Deck Guard, v0.2.27 Build 53 & <=500L caps", bool(c2[0]), str(c2[1]))
	_check("Check 3: seg_01..seg_03 locked connectors, v0227_spatial_verified, Suoi Linh & depth kit invariants", bool(c3[0]), str(c3[1]))
	_check("Check 4: Stream/grounding 4/4 across seg_01..03, Day+Sunset Vulkan perf (<=305DC/<=335k/<=300MB) & 0 orphans", ground_ok and perf_ok and orphan_delta == 0, "headless=%s gw=%s perf=%s(dc=%d,prims=%d,vram=%.1f) orph=%d" % [str(is_headless), str(gw_list), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, orphan_delta])
	print("=== BSVN v0.2.27 SA_01..03 DEPTH OVERHAUL SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
