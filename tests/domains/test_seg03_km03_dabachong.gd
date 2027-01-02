extends SceneTree

# Domain Regression & Live Vulkan Suite [35/35]: seg_03_ql20_langa Km 03
# (Da Ba Chong & TT. Dinh Quan + LIVE Gara Sua Xe Dinh Quan + 5/5 P2 Guards, 17.52 km, v0.2.19 Build 45).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _Plinth := preload("res://world/map/BuildingPlinthMesher.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG02_ID: String = "seg_02_bienhoa_daugay"; const SEG03_ID: String = "seg_03_ql20_langa"
const SEG02_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const SEG03_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"
const WORLD_CAT_JSON: String = "res://data/world_catalogs/rt01_world_vn.json"
const STAGE17_ASSETS: PackedStringArray = [
	"hero_dabachong_three_boulders", "hero_dabachong_chevron_cliff", "kit_vn_granite_boulder_cluster", "hero_dabachong_park_gate",
	"hero_dinhquan_repair_garage", "hero_dinhquan_market_hall", "kit_vn_dinhquan_town_shophouse_row", "prop_vn_granite_roadside_boulder",
]
const PARKED_VEH_ASSETS: PackedStringArray = ["prop_vn_parking_car_sedan", "prop_vn_parking_suv_pickup", "prop_vn_parked_box_truck", "prop_vn_motorbike_row"]
const FORBIDDEN_TOKENS: PackedStringArray = ["petrolimex", "pvoil", "viettel", "vinamilk", "phuong trang", "futa ", "communist", "party_flag", "vn_flag"]
const EMPTY_SIGNING_KEYS: PackedStringArray = [
	"application/app_store_team_id=\"\"", "keystore/debug=\"\"", "keystore/debug_user=\"\"",
	"keystore/debug_password=\"\"", "keystore/release=\"\"", "keystore/release_user=\"\"", "keystore/release_password=\"\"",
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
	var p: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)); return p as Dictionary if p is Dictionary else {}
static func _vec3(raw: Variant) -> Vector3:
	return Vector3(float((raw as Array)[0]), float((raw as Array)[1]), float((raw as Array)[2])) if (raw is Array and (raw as Array).size() >= 3) else Vector3.ZERO
static func _parse_poly_xz(raw_pts: Variant) -> Array:
	var pts: Array = []
	if raw_pts is Array:
		for pv: Variant in (raw_pts as Array):
			if pv is Array and (pv as Array).size() >= 2: pts.append(Vector2(float((pv as Array)[0]), float((pv as Array)[(pv as Array).size() - 1])))
	return pts
static func _pt_in_poly_xz(px: float, pz: float, poly: Array) -> bool:
	var inside: bool = false; var n: int = poly.size(); var j: int = n - 1
	for i: int in range(n):
		var pi: Vector2 = poly[i] as Vector2; var pj: Vector2 = poly[j] as Vector2; var den: float = pj.y - pi.y
		if ((pi.y > pz) != (pj.y > pz)) and (px < (pj.x - pi.x) * (pz - pi.y) / (den if absf(den) > 1e-9 else 1e-9) + pi.x): inside = not inside
		j = i
	return inside
static func _collect_mesh_bounds(node: Node, xf_acc: Transform3D, out: Dictionary) -> void:
	var cur_xf: Transform3D = xf_acc * (node as Node3D).transform if node is Node3D else xf_acc
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var m: Mesh = (node as MeshInstance3D).mesh; out["surfs"] = int(out["surfs"]) + m.get_surface_count(); var ma: AABB = m.get_aabb()
		for ci: int in range(8):
			var wpt: Vector3 = cur_xf * ma.get_endpoint(ci)
			out["min_y"] = minf(float(out["min_y"]), wpt.y); out["max_y"] = maxf(float(out["max_y"]), wpt.y)
	for ch: Node in node.get_children(): _collect_mesh_bounds(ch, cur_xf, out)
static func _glb_bounds_and_surfs(path: String) -> Dictionary:
	var out: Dictionary = {"ok": false, "surfs": 0, "min_y": INF, "max_y": -INF}
	if path.is_empty() or not ResourceLoader.exists(path): return out
	var res: Resource = ResourceLoader.load(path)
	if not (res is PackedScene): return out
	var inst: Node = (res as PackedScene).instantiate()
	if inst == null: return out
	_collect_mesh_bounds(inst, Transform3D.IDENTITY, out); inst.free(); out["ok"] = int(out["surfs"]) >= 1; return out
static func _find_placements(sec: Dictionary, asset_id: String) -> Array:
	var out: Array = []
	for arr_k: String in ["hero_placements", "buildings", "props", "foliage"]:
		for it_v: Variant in (sec.get(arr_k, []) as Array):
			if it_v is Dictionary and str((it_v as Dictionary).get("asset", (it_v as Dictionary).get("asset_type", (it_v as Dictionary).get("kind", "")))) == asset_id: out.append(it_v)
	return out
static func _scan_sector_tree(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	var nm: String = node.name.to_lower()
	if node is Node3D and nm.contains("dinhquan_repair_garage") and out.get("gara_node", null) == null: out["gara_node"] = node
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", "")).to_lower(); var mnt: Dictionary = out["mounted"] as Dictionary
			if not pt.is_empty(): mnt[pt] = int(mnt.get(pt, 0)) + mmi.multimesh.instance_count
			mnt[nm] = int(mnt.get(nm, 0)) + mmi.multimesh.instance_count
			if mmi.visibility_range_end > 0.0:
				var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
				if ab is AABB and (ab as AABB).size.length_squared() > 0.01 and (ab as AABB).size.length() * 0.5 >= mmi.visibility_range_end * (0.72 if mmi.multimesh.instance_count > 1 else 1.0): out["self_cull"] = int(out["self_cull"]) + 1
	elif nm.begins_with("heropoi_"): (out["mounted"] as Dictionary)[nm] = int((out["mounted"] as Dictionary).get(nm, 0)) + 1
	for ch: Node in node.get_children(): _scan_sector_tree(ch, out)
static func _count_lights(node: Node, res: Vector2i) -> Vector2i:
	if node == null or not is_instance_valid(node): return res
	if node is Light3D and (node as Light3D).is_visible_in_tree() and (node as Light3D).light_energy > 0.001:
		if ((node as Light3D).layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0: res.x += 1
		if node is OmniLight3D and node.name.begins_with("PooledSectorLamp_"): res.y += 1
	for ch: Node in node.get_children(): res = _count_lights(ch, res)
	return res
static func _has_emoji_or_forbidden(raw: String) -> int:
	var low: String = raw.to_lower(); var hits: int = 0
	for tok: String in FORBIDDEN_TOKENS:
		if low.contains(tok): hits += 1
	for i: int in range(raw.length()):
		var cp: int = raw.unicode_at(i)
		if (cp >= 0x1F300 and cp <= 0x1FAFF) or (cp >= 0x2600 and cp <= 0x27BF) or (cp >= 0x2300 and cp <= 0x23FF) or (cp >= 0x25A0 and cp <= 0x25FF) or cp == 0xFE0F:
			hits += 1; break
	return hits
static func _raycast_mask(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary: return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))
static func _grounded_count(phys: Node3D) -> int: return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0
static func _resolve_garage_bay_xf(rg: RefCounted, roff: Vector3, tpos: Vector3) -> Dictionary:
	var bay_len: float = float(rg.call("get_edge_length", "sr_dinhquan_garage_bay"))
	if bay_len <= 1.0: return {"ok": false, "dist": INF, "xf": Transform3D.IDENTITY}
	var best_d: float = INF; var best_smp: Dictionary = {}
	for i: int in range(17):
		var smp: Dictionary = rg.call("sample_edge_frame", "sr_dinhquan_garage_bay", bay_len * (float(i) / 16.0)) as Dictionary
		var sp: Vector3 = smp.get("pos", Vector3.ZERO) as Vector3; var d_xz: float = Vector2(sp.x - tpos.x, sp.z - tpos.z).length()
		if d_xz < best_d: best_d = d_xz; best_smp = smp
	var b: Basis = Basis((best_smp.get("right", Vector3.RIGHT) as Vector3).normalized(), (best_smp.get("up", Vector3.UP) as Vector3).normalized(), -(best_smp.get("forward", Vector3.FORWARD) as Vector3).normalized()).orthonormalized()
	var xf: Transform3D = Transform3D(b, Vector3(tpos.x, (best_smp.get("pos", tpos) as Vector3).y, tpos.z) - roff + Vector3(0.0, 0.28, 0.0))
	return {"ok": best_d <= 3.5, "dist": best_d, "xf": xf}
func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible): pm.call("close_pause")
	if paused: paused = false
func _wait_sector_loaded(ws: Node, target_sid: String, timeout_ms: int = 8000) -> PackedStringArray:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame; var st: Dictionary = ws.call("get_world_stats") as Dictionary
		var lids: PackedStringArray = st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		if int(st.get("pending_sector_loads", 0)) == 0 and (lids.has(target_sid) if not target_sid.is_empty() else lids.size() >= 1): return lids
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
	for _f: int in range(5): await process_frame
	await RenderingServer.frame_post_draw; var img: Image = root.get_texture().get_image()
	return img != null and img.save_png(out_path) == OK and FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240

func _test_1_manifest_stitch_zones(dc: Node, loc: Node, s3: Dictionary, s3_raw: String) -> Array:
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg"); var sign_ok: bool = true
	for sk: String in EMPTY_SIGNING_KEYS:
		if not exp_txt.contains(sk): sign_ok = false
	var prev_lang: String = str(loc.call("get_language")) if loc != null else "vi"; var sub_vi: String = ""; var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false); sub_vi = str(loc.call("t", "app_subtitle_v0219"))
		loc.call("set_language", "en", false); sub_en = str(loc.call("t", "app_subtitle_v0219")); loc.call("set_language", prev_lang, false)
	var ver_ok: bool = ((proj_ver == "0.2.19" and exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version=\"45\"") and exp_txt.contains("version/name=\"0.2.19\"") and exp_txt.contains("version/code=45") and exp_txt.contains("BusSimulatorVietNam-0.2.19-arm64.apk")) or (proj_ver == "0.2.20" and exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"") and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46") and exp_txt.contains("BusSimulatorVietNam-0.2.20-arm64.apk")) or (proj_ver == "0.2.21" and exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47") and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk")) or (proj_ver == "0.2.22" and exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk")) or (proj_ver == "0.2.23" and exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk")) or (proj_ver == "0.2.24" and exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk")) or (proj_ver == "0.2.25" and exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk")) or (proj_ver == "0.2.28" and exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk")) or (proj_ver == "0.2.27" and exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk")) or (proj_ver == "0.2.26" and exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk"))) and sign_ok and sub_vi.contains("v0.2.19") and sub_en.contains("v0.2.19") and sub_vi != sub_en
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_dbc: Dictionary = zones.get("da_ba_chong", {}) as Dictionary
	var bld_arr: Array = _find_placements(s3, "hero_dabachong_three_boulders")
	var ds_dbc: float = (float((bld_arr[0] as Dictionary).get("s_m", 0.0)) if not bld_arr.is_empty() else 0.0) - float(z_dbc.get("s_m", 0.0))
	var z_dbc_ok: bool = sel_cnt >= 11 and bool(z_dbc.get("selectable", false)) and str(z_dbc.get("sector_id", "")) == SEG03_ID and ds_dbc >= 110.0 and ds_dbc <= 220.0
	var ta_poi_gone: bool = true; var ta_edge_gone: bool = true; var ta_iz_gone: bool = true
	for pv: Variant in (detail.get("pois", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "poi_seg03_km02_turnaround": ta_poi_gone = false
	var has_in: bool = false; var has_out: bool = false; var p_in: Vector3 = Vector3.ZERO; var p_out: Vector3 = Vector3.ZERO
	for ev: Variant in ((s3.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var cps: Array = ed.get("control_points", []) as Array
		if str(ed.get("id", "")) == "km02_seg03_turnaround_loop": ta_edge_gone = false
		if not cps.is_empty() and str(ed.get("to", "")) == "n_ml_15900": p_in = _vec3(cps[cps.size() - 1]); has_in = true
		if not cps.is_empty() and str(ed.get("from", "")) == "n_ml_15900": p_out = _vec3(cps[0]); has_out = true
	for iz: Variant in (s3.get("interact_zones", []) as Array):
		if iz is Dictionary and str((iz as Dictionary).get("trigger_id", (iz as Dictionary).get("id", ""))) == "turnaround_seg03_km02": ta_iz_gone = false
	var stitch_dy: float = absf(p_in.y - p_out.y) if (has_in and has_out) else 99.0; var stitch_d: float = p_in.distance_to(p_out) if (has_in and has_out) else 99.0
	var c_out: Dictionary = s3.get("connector_out", {}) as Dictionary
	var cout_ok: bool = str(c_out.get("node_id", "")) == "n_ml_17520" and str(c_out.get("profile", "")) == "ql20_2lane" and absf(float(c_out.get("width_m", 0.0)) - 13.0) <= 0.05 and float(c_out.get("s_m", 0.0)) >= 17500.0
	var se3: Dictionary = (s3.get("survey_evidence", {}) as Dictionary).get("km03", {}) as Dictionary; var sha3: Dictionary = {}
	for sv: Variant in (se3.get("streetview_sha256_samples", []) as Array):
		if sv is Dictionary and str((sv as Dictionary).get("sha256", "")).length() == 64: sha3[str((sv as Dictionary)["sha256"])] = true
	var sv_ok: bool = int(se3.get("streetview_captures", 0)) >= 25 and sha3.size() >= 16 and absf(float((se3.get("vertical_profile_lock", {}) as Dictionary).get("max_join_dy_m", 9.0))) <= 0.001
	var neu_hits: int = _has_emoji_or_forbidden(s3_raw); rg.clear()
	var ok: bool = ver_ok and rg_ok and float(detail.get("total_length_m", 0.0)) >= 17500.0 and float(meta.get("distance_km", 0.0)) >= 17.50 and is_equal_approx(float(s3.get("s_start_m", 0.0)), 13000.0) and float(s3.get("s_end_m", 0.0)) >= 17500.0 and stitch_dy <= 0.001 and stitch_d <= 0.02 and cout_ok and z_dbc_ok and ta_edge_gone and ta_iz_gone and ta_poi_gone and sv_ok and neu_hits == 0 and (s3.get("city_blocks", []) as Array).is_empty() and (s3.get("treeline_curtains", []) as Array).is_empty()
	return [ok, "ver=%s len=%.0f s3=[%.0f..%.0f] st=(dy=%.4f,d=%.4f) cout=%s sel=%d(ds=%.1f) ta=%s/%s/%s sv=%s neu=%d" % [
		str(ver_ok), float(detail.get("total_length_m", 0.0)), float(s3.get("s_start_m", 0.0)), float(s3.get("s_end_m", 0.0)),
		stitch_dy, stitch_d, str(cout_ok), sel_cnt, ds_dbc, str(ta_edge_gone), str(ta_iz_gone), str(ta_poi_gone), str(sv_ok), neu_hits,
	]]

func _test_2_stage17_plinth_garage_colliders(s3: Dictionary, scan: Dictionary, space: PhysicsDirectSpaceState3D, origin_off: Vector3) -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var mounted: Dictionary = scan["mounted"] as Dictionary
	var miss_glb: Array[String] = []; var miss_json: Array[String] = []; var miss_mnt: Array[String] = []
	for ak: String in STAGE17_ASSETS:
		if not bool(_glb_bounds_and_surfs(str(cat_map.get(ak, "")).strip_edges())["ok"]): miss_glb.append(ak)
		if _find_placements(s3, ak).is_empty(): miss_json.append(ak)
		var short_tok: String = ak.replace("hero_", "").replace("kit_vn_", "").replace("prop_vn_", ""); var found_m: bool = false
		for mk: Variant in mounted.keys():
			if str(mk).contains(ak) or str(mk).contains(short_tok): found_m = true; break
		if not found_m: miss_mnt.append(ak)
	var plinth_ok: bool = _Plinth.SKIP_KEYWORDS.has("boulder") and _Plinth._should_skip_kind("hero_dabachong_three_boulders") and _Plinth._should_skip_kind("kit_vn_granite_boulder_cluster") and _Plinth._should_skip_kind("prop_vn_granite_roadside_boulder") and _Plinth._should_skip_kind("hero_dinhquan_repair_garage")
	var g_node: Node3D = scan.get("gara_node", null) as Node3D; var g_xf: Transform3D = Transform3D.IDENTITY; var has_g: bool = false
	if g_node != null: g_xf = g_node.global_transform; has_g = true
	else:
		var g_arr: Array = _find_placements(s3, "hero_dinhquan_repair_garage")
		if not g_arr.is_empty():
			var gd: Dictionary = g_arr[0] as Dictionary; g_xf = Transform3D(Basis(Vector3.UP, float(gd.get("yaw_rad", 0.0))), _vec3(gd.get("pos", [])) - origin_off); has_g = true
	var tunnel_hits: int = 0; var wing_hits: int = 0
	if has_g and space != null:
		for lx: float in [-4.5, -2.25, 0.0, 2.25, 4.5]:
			for ly: float in [0.5, 2.5, 4.5]:
				if not _raycast_mask(space, g_xf * Vector3(lx, ly, -6.2), g_xf * Vector3(lx, ly, 6.2), _GC.LAYER_STATIC_PROPS).is_empty(): tunnel_hits += 1
			if not _raycast_mask(space, g_xf * Vector3(lx, 0.5, 0.0), g_xf * Vector3(lx, 4.5, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): tunnel_hits += 1
		for wx: float in [-7.75, 7.75]:
			if not _raycast_mask(space, g_xf * Vector3(wx, 2.5, -8.0), g_xf * Vector3(wx, 2.5, 8.0), _GC.LAYER_STATIC_PROPS).is_empty(): wing_hits += 1
	var ok: bool = miss_glb.is_empty() and miss_json.is_empty() and miss_mnt.is_empty() and plinth_ok and has_g and tunnel_hits == 0 and wing_hits == 2
	return [ok, "glb=%s json=%s mnt=%s plinth=%s gara=(%s,tun=%d,wings=%d/2)" % [str(miss_glb), str(miss_json), str(miss_mnt), str(plinth_ok), str(has_g), tunnel_hits, wing_hits]]

func _test_3_live_repair_dinh_quan(s3: Dictionary, ps: Node, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, fic: Node) -> Array:
	var in_json: bool = false
	for iz: Variant in (s3.get("interact_zones", []) as Array):
		if iz is Dictionary and str((iz as Dictionary).get("trigger_id", (iz as Dictionary).get("id", ""))) == "repair_dinh_quan" and str((iz as Dictionary).get("kind", "")) == "repair": in_json = true; break
	var trig: RefCounted = fic.call("get_trigger_by_id", "repair_dinh_quan") as RefCounted
	if not in_json or trig == null: return [false, "json=%s trig=%s" % [str(in_json), str(trig != null)]]
	var bay: Dictionary = _resolve_garage_bay_xf(rg, ws.call("get_route_world_offset") as Vector3, trig.get("pos") as Vector3)
	if not bool(bay["ok"]): return [false, "bay_dist=%.2f" % float(bay["dist"])]
	if ps != null and int(ps.get("balance_vnd")) < 2000000: ps.set("balance_vnd", 5000000)
	var vnd_before: int = int(ps.get("balance_vnd")) if ps != null else 0
	bus_ctrl.call("apply_emergency_service", 1.0, 0.55); var hp_before: float = float(phys.call("get_integrity_ratio"))
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, bay["xf"] as Transform3D, 18)
	fic.call("step_interaction", 0.016); var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var r_av: bool = str(r_info.get("trigger_id", "")) == "repair_dinh_quan" and str(r_info.get("kind", "")) == "repair" and bool(r_info.get("can_trigger", false))
	var r_ex: bool = bool(fic.call("execute_active_interact")); await process_frame
	var hp_after: float = float(phys.call("get_integrity_ratio")); var ps_hp: float = float(ps.call("get_bus_integrity_ratio")) if (ps != null and ps.has_method("get_bus_integrity_ratio")) else 1.0
	var vnd_ded: int = vnd_before - (int(ps.get("balance_vnd")) if ps != null else 0)
	var ok: bool = _grounded_count(phys) == 4 and absf(hp_before - 0.55) <= 0.02 and r_av and r_ex and hp_after >= 0.999 and ps_hp >= 0.999 and vnd_ded > 0 and vnd_ded <= _GC.GARAGE_REPAIR_MAX_VND
	return [ok, "bay_d=%.2f gw=%d hp=%.2f->%.2f(ps=%.2f) av=%s ex=%s vnd_ded=%d" % [float(bay["dist"]), _grounded_count(phys), hp_before, hp_after, ps_hp, str(r_av), str(r_ex), vnd_ded]]

func _test_4_p2_regression_guards(s3: Dictionary) -> Array:
	var wcat: Dictionary = _load_json(WORLD_CAT_JSON); var p2_01_ok: bool = false
	for lr: Variant in (wcat.get("hero_lamp_rules", []) as Array):
		if lr is Array and (lr as Array).size() >= 2 and str((lr as Array)[0]) == "langa_viewpoint_rest_pavilion":
			var offs: Array = (lr as Array)[1] as Array; p2_01_ok = not offs.is_empty()
			for ov: Variant in offs:
				if not (ov is Array) or (ov as Array).size() < 3 or float((ov as Array)[1]) > 3.201: p2_01_ok = false
	var pyl: Dictionary = {}; var cai: Dictionary = {}; var water_y: float = float(s3.get("water_y_m", 34.0))
	for it: Variant in _find_placements(s3, "prop_vn_telecom_tower_lattice"):
		var sm: float = float((it as Dictionary).get("s_m", 0.0))
		if sm >= 15150.0 and sm <= 15500.0: pyl = it as Dictionary; break
	for it: Variant in _find_placements(s3, "hero_dong_nai_bridge_pier"):
		var sm: float = float((it as Dictionary).get("s_m", 0.0))
		if sm >= 15150.0 and sm <= 15500.0: cai = it as Dictionary; break
	var min_raft_d: float = INF; var py_p: Vector3 = _vec3(pyl.get("pos", [])); var ca_p: Vector3 = _vec3(cai.get("pos", []))
	if not pyl.is_empty():
		for rk: String in ["hero_langa_floating_raft_house", "kit_vn_langa_raft_cluster_3u"]:
			for rf: Variant in _find_placements(s3, rk):
				var rp: Vector3 = _vec3((rf as Dictionary).get("pos", [])); min_raft_d = minf(min_raft_d, Vector2(py_p.x - rp.x, py_p.z - rp.z).length())
	var p2_02_ok: bool = not pyl.is_empty() and not cai.is_empty() and bool(pyl.get("no_ground_snap", false)) and bool(cai.get("no_ground_snap", false)) and Vector2(py_p.x - ca_p.x, py_p.z - ca_p.z).length() <= 1.0 and py_p.y > ca_p.y and py_p.y >= water_y + 0.5 and min_raft_d >= 20.0
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	var port_b: Dictionary = _glb_bounds_and_surfs(str(cat_map.get("hero_langa_bridge_portal", "")))
	var oldb_b: Dictionary = _glb_bounds_and_surfs(str(cat_map.get("kit_vn_langa_old_bridge_span", "")))
	var oldb_cnt: int = _find_placements(s3, "kit_vn_langa_old_bridge_span").size()
	var p2_03_ok: bool = bool(port_b["ok"]) and float(port_b["min_y"]) <= -1.6 and bool(oldb_b["ok"]) and float(oldb_b["min_y"]) <= -1.6 and oldb_cnt == 8
	var s2: Dictionary = _load_json(SEG02_JSON); var bad_kcn: int = 0; var bad_fol: int = 0
	for bv: Variant in (s2.get("buildings", []) as Array):
		if bv is Dictionary and str((bv as Dictionary).get("asset", (bv as Dictionary).get("kind", ""))) == "kit_toe3_kcn_factory_wall_gate" and absf(float((bv as Dictionary).get("lateral_m", 0.0))) >= 50.0 and int((bv as Dictionary).get("belt", 1)) == 1: bad_kcn += 1
	for fv: Variant in (s2.get("foliage", []) as Array):
		if fv is Dictionary and absf(float((fv as Dictionary).get("lateral_m", 0.0))) >= 40.0 and int((fv as Dictionary).get("belt", 1)) < 2: bad_fol += 1
	var p2_04_ok: bool = (not s2.is_empty()) and bad_kcn == 0 and bad_fol == 0
	var s2b: Dictionary = _load_json(SEG02B_JSON); var polys: Array = []; var bad_boug: int = 0
	for lv: Variant in (s2b.get("landuse_zones", []) as Array):
		if lv is Dictionary and str((lv as Dictionary).get("id", "")) == "lu_km05_daugiay_town_w":
			var pts: Array = _parse_poly_xz((lv as Dictionary).get("polygon_xz", (lv as Dictionary).get("points_xz", [])))
			if pts.size() >= 3: polys.append(pts)
	for ltv: Variant in (s2b.get("paved_lots", []) as Array):
		if ltv is Dictionary and str((ltv as Dictionary).get("id", "")).contains("km05"):
			var pts2: Array = _parse_poly_xz((ltv as Dictionary).get("points_xz", (ltv as Dictionary).get("polygon_xz", [])))
			if pts2.size() >= 3: polys.append(pts2)
	for fv2: Variant in (s2b.get("foliage", []) as Array):
		if fv2 is Dictionary and str((fv2 as Dictionary).get("asset", (fv2 as Dictionary).get("kind", ""))) == "shrub_vn_bougainvillea":
			var fp: Vector3 = _vec3((fv2 as Dictionary).get("pos", []))
			for poly: Variant in polys:
				if _pt_in_poly_xz(fp.x, fp.z, poly as Array): bad_boug += 1; break
	var p2_05_ok: bool = (not s2b.is_empty()) and (not polys.is_empty()) and bad_boug == 0
	return [p2_01_ok and p2_02_ok and p2_03_ok and p2_04_ok and p2_05_ok, "p2_01=%s p2_02=%s(raft=%.1f) p2_03=%s(py=%.2f,old=%d) p2_04=%s(k=%d,f=%d) p2_05=%s(b=%d)" % [
		str(p2_01_ok), str(p2_02_ok), min_raft_d, str(p2_03_ok), float(port_b["min_y"]), oldb_cnt, str(p2_04_ok), bad_kcn, bad_fol, str(p2_05_ok), bad_boug,
	]]

func _capture_9_seg03_shots(capture_dir: String, s3: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node, fic: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new(); insp.name = "Seg03Km03InspCam"; insp.fov = 46.0; insp.near = 0.2; insp.far = 1600.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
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
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	var snap_eye := func(fn: String, s_ref: float, eye_w: Vector3, tgt_w: Vector3) -> bool:
		_ensure_unpaused()
		if hud != null: hud.visible = false
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", maxf(13050.0, s_ref - 55.0), 3.2) as Transform3D)
		ws.call("update_focus_position", eye_w, true); insp.current = true; insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok

	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var s_spawn: float = float(((rg.call("get_zones_info") as Dictionary).get("da_ba_chong", {}) as Dictionary).get("s_m", 16280.0))
	var bld_l: Array = _find_placements(s3, "hero_dabachong_three_boulders"); var bld_s: float = float((bld_l[0] as Dictionary).get("s_m", 16450.0)) if not bld_l.is_empty() else 16450.0
	var bld_p: Vector3 = (_vec3((bld_l[0] as Dictionary).get("pos", [])) - roff) if not bld_l.is_empty() else (ws.call("get_spline_sample_at_s", bld_s)["pos"] as Vector3)
	var gw_s: float = 16544.0
	var cc_l: Array = _find_placements(s3, "hero_dabachong_chevron_cliff")
	if not cc_l.is_empty(): gw_s = float((cc_l[0] as Dictionary).get("s_m", gw_s))
	else:
		for gb: Variant in _find_placements(s3, "prop_vn_granite_roadside_boulder"):
			if float((gb as Dictionary).get("lateral_m", 0.0)) > 0.0: gw_s = float((gb as Dictionary).get("s_m", gw_s)); break
	var veh_pts: Array = []
	for vk: String in PARKED_VEH_ASSETS:
		for vp: Variant in _find_placements(s3, vk):
			if float((vp as Dictionary).get("s_m", 0.0)) >= 16600.0: veh_pts.append(_vec3((vp as Dictionary).get("pos", [])))
	var sh_l: Array = _find_placements(s3, "kit_vn_dinhquan_town_shophouse_row"); var sh_pick: Dictionary = sh_l[0] as Dictionary if not sh_l.is_empty() else {}; var best_vd: float = INF
	for shv: Variant in sh_l:
		var shd: Dictionary = shv as Dictionary
		if int(shd.get("belt", 1)) != 1: continue
		var sp0: Vector3 = _vec3(shd.get("pos", []))
		for vpt: Variant in veh_pts:
			var dv: float = sp0.distance_to(vpt as Vector3)
			if dv < best_vd: best_vd = dv; sh_pick = shd
	var sh_s: float = float(sh_pick.get("s_m", 16860.0)); var sh_lat: float = float(sh_pick.get("lateral_m", 18.0)); var sh_p: Vector3 = _vec3(sh_pick.get("pos", [])) - roff
	var mk_l: Array = _find_placements(s3, "hero_dinhquan_market_hall"); var mk_s: float = float((mk_l[0] as Dictionary).get("s_m", 17055.0)) if not mk_l.is_empty() else 17055.0
	var rtrig: RefCounted = fic.call("get_trigger_by_id", "repair_dinh_quan") as RefCounted
	var gbay: Dictionary = _resolve_garage_bay_xf(rg, roff, rtrig.get("pos") as Vector3) if rtrig != null else {"ok": false}
	var gara_xf: Transform3D = gbay["xf"] as Transform3D if bool(gbay["ok"]) else (ws.call("get_clear_lane_transform", 17320.0, 3.2) as Transform3D)

	set_preset.call(_GC.TimePreset.DAY, false)
	for _df: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("01_dbc_spawn_approach_1p_day.png", ws.call("get_clear_lane_transform", s_spawn, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	var sp_cu: Dictionary = ws.call("get_spline_sample_at_s", bld_s - 40.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("02_dbc_boulders_closeup_oblique_day.png", bld_s - 40.0, (sp_cu["pos"] as Vector3) + (sp_cu["right"] as Vector3) * 6.5 + Vector3(0.0, 4.2, 0.0), bld_p + Vector3(0.0, 11.5, 0.0)))
	all_ok = all_ok and (await snap_bus.call("03_dbc_chevron_gateway_3p_day.png", ws.call("get_clear_lane_transform", gw_s - 18.0, 3.0) as Transform3D, _GC.CameraMode.CHASE_3P))
	var sp_sh: Dictionary = ws.call("get_spline_sample_at_s", sh_s - 16.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("04_dinhquan_town_walls_closeup_day.png", sh_s - 16.0, (sp_sh["pos"] as Vector3) - (sp_sh["right"] as Vector3) * (3.0 if sh_lat >= 0.0 else -3.0) + Vector3(0.0, 2.5, 0.0), sh_p + Vector3(0.0, 3.0, 0.0)))
	all_ok = all_ok and (await snap_bus.call("05_dinhquan_market_junction_day.png", ws.call("get_clear_lane_transform", mk_s - 25.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	all_ok = all_ok and (await snap_bus.call("06_dinhquan_garage_live_day.png", gara_xf, _GC.CameraMode.CHASE_3P))
	set_preset.call(_GC.TimePreset.SUNSET, false)
	for _sf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("07_dbc_dinhquan_sunset_3p.png", ws.call("get_clear_lane_transform", bld_s - 65.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	set_preset.call(_GC.TimePreset.NIGHT, true)
	for _nf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("08_dinhquan_night_bi_led.png", ws.call("get_clear_lane_transform", mk_s - 30.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	set_preset.call(_GC.TimePreset.DAY, false)
	for _df2: int in range(3): await process_frame
	var py_w: Vector3 = Vector3(7956.0, 35.1, -11238.0) - roff
	for it: Variant in _find_placements(s3, "prop_vn_telecom_tower_lattice"):
		var sm: float = float((it as Dictionary).get("s_m", 0.0))
		if sm >= 15150.0 and sm <= 15500.0: py_w = _vec3((it as Dictionary).get("pos", [])) - roff; break
	all_ok = all_ok and (await snap_eye.call("09_langa_pylon_caisson_p2_day.png", 15292.0, py_w + Vector3(-36.0, 7.0, -30.0), py_w + Vector3(4.0, 3.5, 24.0)))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free(); return all_ok

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [35/35]: seg_03_ql20_langa Km 03 Da Ba Chong & TT. Dinh Quan (17.52 km) ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir(); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog"); var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
	var s3_raw: String = FileAccess.get_file_as_string(SEG03_JSON); var s3: Dictionary = _load_json(SEG03_JSON)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "da_ba_chong", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(6): await process_frame
		for _p: int in range(18): _ensure_unpaused(); await physics_frame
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
	var t2_res: Array = [false, "missing Main subsystems"]; var t3_res: Array = [false, "missing Main subsystems"]
	var t5_ok: bool = false; var t5_diag: String = "missing Main subsystems"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and fic != null and ss != null and rg != null:
		await _wait_sector_loaded(ws, SEG03_ID, 8000)
		var scan: Dictionary = {"mounted": {}, "self_cull": 0, "gara_node": null}
		_scan_sector_tree(ss.call("get_sector_node", SEG03_ID) as Node, scan)
		t2_res = _test_2_stage17_plinth_garage_colliders(s3, scan, phys.get_world_3d().direct_space_state, ws.call("get_route_world_offset") as Vector3)
		t3_res = await _test_3_live_repair_dinh_quan(s3, ps, ws, rg, bus_ctrl, phys, hud, fic)
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high"); cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D; var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
		var peak_dc: int = 0; var peak_dc_3p: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
		var night_sun_sh: bool = true; var mir_lights: int = -1; var night_fill_e: float = 9.0; var night_lamps: int = 99
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, "day"], [_GC.TimePreset.SUNSET, false, "sunset"], [_GC.TimePreset.NIGHT, true, "night"]]:
			_ensure_unpaused(); env_l.call("set_time_preset", int(st_cfg[0])); bus_ctrl.call("set_headlights", bool(st_cfg[1])); bus_ctrl.call("set_high_beam", false)
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.DRIVER_DOME if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				night_sun_sh = sun.shadow_enabled if sun != null else true; night_fill_e = day_fill.light_energy if day_fill != null else 0.0
				var nl: Vector2i = _count_lights(main_inst, Vector2i.ZERO); mir_lights = nl.x; night_lamps = nl.y
			if not is_headless:
				for sp_s: float in [16280.0, 16450.0, 16535.0, 16880.0, 17120.0, 17320.0]:
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 3.2) as Transform3D)
					ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
				if int(st_cfg[0]) == _GC.TimePreset.DAY:
					cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m3: Vector3i = await _sample_live_perf(6); peak_dc_3p = m3.x; cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var cap_ok: bool = true
		if (not is_headless) and (not capture_dir.is_empty()): cap_ok = await _capture_9_seg03_shots(capture_dir, s3, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l, fic)
		var seg03_vram: float = peak_vram_mb
		var s5650_prims: int = 0; var s5650_dc: int = 0; var s5650_vram: float = 0.0
		if not is_headless:
			env_l.call("set_time_preset", _GC.TimePreset.SUNSET); bus_ctrl.call("set_headlights", false)
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF); cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
			bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", 5650.0, 4.5) as Transform3D)
			ws.call("update_focus_position", phys.global_position, true); await _wait_sector_loaded(ws, SEG02_ID, 8000)
			bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", 5650.0, 4.5) as Transform3D)
			if hud != null: hud.visible = true; hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
			cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
			for _w: int in range(12): await process_frame
			var m2: Vector3i = await _sample_live_perf(6); s5650_dc = m2.x; s5650_prims = m2.y; s5650_vram = float(m2.z) / 1024.0
			peak_dc = maxi(peak_dc, s5650_dc); peak_vram_mb = maxf(peak_vram_mb, s5650_vram)
			if not capture_dir.is_empty():
				var c10: bool = await _capture_png(capture_dir.path_join("10_seg02_s5650_sunset_p2.png"))
				print("  [INFO] Shot 10_seg02_s5650_sunset_p2.png: %s (DC=%d Prims=%d VRAM=%.1fMB seg03_VRAM=%.1fMB sectors=%s)" % ["OK" if c10 else "FAIL", s5650_dc, s5650_prims, s5650_vram, seg03_vram, str(ss.call("get_loaded_sector_ids"))])
				cap_ok = cap_ok and c10
		var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc < _GC.MAX_DRAW_CALLS_MOBILE and peak_dc_3p > 0 and peak_dc_3p < _GC.MAX_DRAW_CALLS_MOBILE and peak_prims > 0 and peak_prims <= _GC.MAX_PRIMITIVES_1P_WORLD_V2 and s5650_prims > 0 and s5650_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
		var night_ok: bool = (not night_sun_sh) and mir_lights == 0 and night_fill_e <= 0.001 and night_lamps <= 2
		if not is_headless: print("  [INFO] Live Vulkan seg_03 Km 03 + seg_02 s=5650: peak_DC=%d(3P=%d,target<=305,cap<350) peak_1P_Prims=%d(s5650=%d<=335k,cap<=360k) peak_VRAM=%.1fMB(<=230) night_sh=%s mir=%d fill=%.3f lamps=%d(<=2)" % [peak_dc, peak_dc_3p, peak_prims, s5650_prims, peak_vram_mb, str(night_sun_sh), mir_lights, night_fill_e, night_lamps])
		t5_ok = int(scan["self_cull"]) == 0 and perf_ok and night_ok and cap_ok
		t5_diag = "sc=%d perf=%s(dc=%d,dc3p=%d,prims=%d,s5650=%d,vram=%.1f) night=%s(sh=%s,mir=%d,df=%.3f,lamps=%d) cap=%s" % [
			int(scan["self_cull"]), str(perf_ok), peak_dc, peak_dc_3p, peak_prims, s5650_prims, peak_vram_mb, str(night_ok), str(night_sun_sh), mir_lights, night_fill_e, night_lamps, str(cap_ok),
		]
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
	elif FileAccess.file_exists(save_path): DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(4): await process_frame
	var t1_res: Array = _test_1_manifest_stitch_zones(dc, loc, s3, s3_raw); var t4_res: Array = _test_4_p2_regression_guards(s3)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Test 1: v0.2.19 B45 parity, >=17.50km manifest, n_ml_15900 dy=0 stitch, n_ml_17520 connector_out, 11 zones (da_ba_chong) & Km 02 turnaround retired", bool(t1_res[0]), str(t1_res[1]))
	_check("Test 2: 7/7 Stage-17 GLBs mounted in seg_03, BuildingPlinthMesher boulder guard & hero_dinhquan_repair_garage drive-through colliders clear", bool(t2_res[0]), str(t2_res[1]))
	_check("Test 3: LIVE RepairBayTrigger (repair_dinh_quan on sr_dinhquan_garage_bay) repairs HP 0.55->1.00 & deducts VND via ProfileState", bool(t3_res[0]), str(t3_res[1]))
	_check("Test 4: 5/5 Recent P2 Permanent Regression Guards (AUDIT-V0217-P2-01, QA-V0217-P2-02..03, QA-V0218-P2-01..02)", bool(t4_res[0]), str(t4_res[1]))
	_check("Test 5: Live Vulkan perf/night invariants, seg_02 s=5650 Sunset <=335k, 10x 1280x720 captures & 0 orphan leaks", t5_ok and orphan_delta == 0, "%s orph_delta=%d" % [t5_diag, orphan_delta])
	print("=== BSVN SEG_03 KM03 DA BA CHONG SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
