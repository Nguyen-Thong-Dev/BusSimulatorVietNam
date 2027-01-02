extends SceneTree

# Domain Regression & Live Vulkan Suite [33/33]: seg_03_ql20_langa Km 02
# (Pho Cho La Nga -> Diem Dung Chan -> Cau La Nga & Lang Be Ho Tri An -> n_ml_15900, 15.90 km, v0.2.17 Build 43).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir=<path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG01_ID: String = "seg_01_tphcm_bxmd"
const SEG02_ID: String = "seg_02_bienhoa_daugay"; const SEG03_ID: String = "seg_03_ql20_langa"
const SEG03_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"
const SEDAN_GLB: String = "res://assets/models/traffic/traffic_vn_sedan.glb"
const STAGE16_GLBS: PackedStringArray = [
	"hero_langa_floating_raft_house", "hero_langa_fishing_boat", "hero_langa_bridge_portal",
	"hero_langa_viewpoint_rest_pavilion", "kit_vn_langa_raft_cluster_3u", "kit_vn_langa_old_bridge_span",
]
const KM02_SIDE_EDGES: PackedStringArray = [
	"sr_langa_viewpoint_apron", "sr_langa_market_w", "sr_langa_pier_e",
]
const FORBIDDEN_TOKENS: PackedStringArray = [
	"petrolimex", "pvoil", "viettel", "vinamilk", "phuong trang", "futa ", "communist", "party_flag", "vn_flag",
]
const REST_ROUTE_POS: Vector3 = Vector3(7926.86, 45.5, -10999.75); const REST_YAW: float = -0.38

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
static func _count_active_pooled_lamps(node: Node) -> int:
	if node == null or not is_instance_valid(node): return 0
	var cnt: int = 1 if (node is OmniLight3D and node.name.begins_with("PooledSectorLamp_") and (node as OmniLight3D).visible and (node as OmniLight3D).light_energy > 0.001) else 0
	for ch: Node in node.get_children(): cnt += _count_active_pooled_lamps(ch)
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
static func _has_emoji_or_forbidden(raw: String) -> int:
	var low: String = raw.to_lower(); var hits: int = 0
	for tok: String in FORBIDDEN_TOKENS:
		if low.contains(tok): hits += 1
	for i: int in range(raw.length()):
		var cp: int = raw.unicode_at(i)
		if (cp >= 0x1F300 and cp <= 0x1FAFF) or (cp >= 0x2600 and cp <= 0x27BF) or cp == 0xFE0F: hits += 1; break
	return hits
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
	for _f: int in range(5): await process_frame
	await RenderingServer.frame_post_draw; var img: Image = root.get_texture().get_image()
	return img != null and img.save_png(out_path) == OK and FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240

func _audit_check_1_static(dc: Node, loc: Node) -> Array:
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var dlc_d: Dictionary = _load_json("res://dlc_manifest.json")
	var rt01_p: Dictionary = {}
	for pv: Variant in (dlc_d.get("packs", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat": rt01_p = pv as Dictionary
	var prev_lang: String = str(loc.call("get_language")) if loc != null else "vi"
	var sub_vi: String = ""; var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false); sub_vi = str(loc.call("t", "app_subtitle_v0217"))
		loc.call("set_language", "en", false); sub_en = str(loc.call("t", "app_subtitle_v0217"))
		loc.call("set_language", prev_lang, false)
	var ver_ok: bool = (
		(proj_ver == "0.2.17" or proj_ver == "0.2.18" or proj_ver == "0.2.19" or proj_ver == "0.2.20" or proj_ver == "0.2.21" or proj_ver == "0.2.22" or proj_ver == "0.2.23" or proj_ver == "0.2.24" or proj_ver == "0.2.25" or proj_ver == "0.2.26" or proj_ver == "0.2.28" or proj_ver == "0.2.27")
		and ((exp_txt.contains("short_version=\"0.2.17\"") and exp_txt.contains("version=\"43\"") and exp_txt.contains("version/name=\"0.2.17\"") and exp_txt.contains("version/code=43")) or (exp_txt.contains("short_version=\"0.2.18\"") and exp_txt.contains("version=\"44\"") and exp_txt.contains("version/name=\"0.2.18\"") and exp_txt.contains("version/code=44")) or (exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version=\"45\"") and exp_txt.contains("version/name=\"0.2.19\"") and exp_txt.contains("version/code=45")) or (exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"") and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46")) or (exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52")) or (exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53")))
		and (str(dlc_d.get("base_version", "")) == "0.2.17" or str(dlc_d.get("base_version", "")) == "0.2.18" or str(dlc_d.get("base_version", "")) == "0.2.19" or str(dlc_d.get("base_version", "")) == "0.2.20" or str(dlc_d.get("base_version", "")) == "0.2.21" or str(dlc_d.get("base_version", "")) == "0.2.22" or str(dlc_d.get("base_version", "")) == "0.2.23" or str(dlc_d.get("base_version", "")) == "0.2.24" or str(dlc_d.get("base_version", "")) == "0.2.25" or str(dlc_d.get("base_version", "")) == "0.2.26" or str(dlc_d.get("base_version", "")) == "0.2.28" or str(dlc_d.get("base_version", "")) == "0.2.27")
		and (str(rt01_p.get("version", "")) == "0.2.17" or str(rt01_p.get("version", "")) == "0.2.18" or str(rt01_p.get("version", "")) == "0.2.19" or str(rt01_p.get("version", "")) == "0.2.20" or str(rt01_p.get("version", "")) == "0.2.21" or str(rt01_p.get("version", "")) == "0.2.22" or str(rt01_p.get("version", "")) == "0.2.23" or str(rt01_p.get("version", "")) == "0.2.24" or str(rt01_p.get("version", "")) == "0.2.25" or str(rt01_p.get("version", "")) == "0.2.26" or str(rt01_p.get("version", "")) == "0.2.28" or str(rt01_p.get("version", "")) == "0.2.27")
		and (str(rt01_p.get("min_base_version", "")) == "0.2.17" or str(rt01_p.get("min_base_version", "")) == "0.2.18" or str(rt01_p.get("min_base_version", "")) == "0.2.19" or str(rt01_p.get("min_base_version", "")) == "0.2.20" or str(rt01_p.get("min_base_version", "")) == "0.2.21" or str(rt01_p.get("min_base_version", "")) == "0.2.22" or str(rt01_p.get("min_base_version", "")) == "0.2.23" or str(rt01_p.get("min_base_version", "")) == "0.2.24" or str(rt01_p.get("min_base_version", "")) == "0.2.25" or str(rt01_p.get("min_base_version", "")) == "0.2.26" or str(rt01_p.get("min_base_version", "")) == "0.2.28" or str(rt01_p.get("min_base_version", "")) == "0.2.27")
		and int(rt01_p.get("bytes", 0)) > 50000000 and int(rt01_p.get("bytes", 0)) < _GC.DLC_MAX_PACK_BYTES
		and str(rt01_p.get("sha256", "")).length() == 64
		and (str(rt01_p.get("url_stage_a", "")).contains("v0.2.17") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.18") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.19") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.20") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.21") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.22") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.23") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.24") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.25") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.26") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.28") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.27"))
		and sub_vi.contains("v0.2.17") and sub_en.contains("v0.2.17") and sub_vi != sub_en
	)

	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids(); var zones: Dictionary = rg.get_zones_info()
	var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_ln: Dictionary = zones.get("cau_la_nga", {}) as Dictionary
	var z_ktn: Dictionary = zones.get("ql20_kiem_tan_north", {}) as Dictionary
	var pois: Array = detail.get("pois", []) as Array; var poi_ids: Dictionary = {}
	for pv2: Variant in pois:
		if pv2 is Dictionary: poi_ids[str((pv2 as Dictionary).get("id", ""))] = true
	var km03_ext: bool = float(detail.get("total_length_m", 0.0)) >= 17000.0
	var man_ok: bool = (
		rg_ok and sids.size() >= 4 and sids.has(SEG03_ID) and float(detail.get("total_length_m", 0.0)) >= 15895.0
		and rg.get_route_total_length() >= 15895.0 and float(meta.get("distance_km", 0.0)) >= 15.90
		and sel_cnt >= 10 and not z_ln.is_empty() and bool(z_ln.get("selectable", false)) and str(z_ln.get("sector_id", "")) == SEG03_ID
		and pois.size() >= 40 and not poi_ids.has("poi_seg03_km01_turnaround")
		and poi_ids.has("poi_rest_cau_la_nga") and poi_ids.has("poi_cau_la_nga")
		and poi_ids.has("poi_lang_be_ho_tri_an") and (km03_ext or poi_ids.has("poi_seg03_km02_turnaround"))
	)

	var s3_raw: String = FileAccess.get_file_as_string(SEG03_JSON)
	var s3: Dictionary = _load_json(SEG03_JSON)
	var km01_ta_retired: bool = true
	for ev: Variant in ((s3.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if ev is Dictionary and str((ev as Dictionary).get("id", "")) == "km01_seg03_turnaround_loop": km01_ta_retired = false
	var has_rest: bool = false; var has_ta2: bool = false
	for iz: Variant in (s3.get("interact_zones", []) as Array):
		if not (iz is Dictionary): continue
		var tid: String = str((iz as Dictionary).get("trigger_id", (iz as Dictionary).get("id", "")))
		if tid == "turnaround_seg03_km01": km01_ta_retired = false
		elif tid == "rest_cau_la_nga" and str((iz as Dictionary).get("kind", "")) == "rest": has_rest = true
		elif tid == "turnaround_seg03_km02" and str((iz as Dictionary).get("kind", "")) == "turnaround": has_ta2 = true
	var br_ok: bool = false
	for bv: Variant in (s3.get("bridge_spans", []) as Array):
		if bv is Dictionary and str((bv as Dictionary).get("id", "")) == "bridge_cau_la_nga" and is_equal_approx(float((bv as Dictionary).get("water_y_m", 0.0)), 34.0) and (float((bv as Dictionary).get("s_end_m", 0.0)) - float((bv as Dictionary).get("s_start_m", 0.0))) >= 309.0: br_ok = true
	var riv_ok: bool = false
	for rv: Variant in (s3.get("river_polygons", []) as Array):
		if rv is Dictionary and str((rv as Dictionary).get("id", "")) == "river_song_la_nga_tri_an" and str((rv as Dictionary).get("bank_style", "")) == "mossy_rip_rap" and is_equal_approx(float((rv as Dictionary).get("water_y_m", 0.0)), 34.0): riv_ok = true
	var counts: Dictionary = {}
	for arr_k: String in ["buildings", "foliage", "props", "hero_placements"]:
		for it: Variant in (s3.get(arr_k, []) as Array):
			if it is Dictionary:
				var ak: String = str((it as Dictionary).get("asset", (it as Dictionary).get("kind", (it as Dictionary).get("asset_type", ""))))
				counts[ak] = int(counts.get(ak, 0)) + 1
	var reeds_tot: int = int(counts.get("foliage_vn_river_reeds_clump", 0)) + int(counts.get("foliage_vn_water_hyacinth_patch", 0))
	var s16_placed_ok: bool = (
		int(counts.get("hero_langa_floating_raft_house", 0)) >= 8 and int(counts.get("kit_vn_langa_raft_cluster_3u", 0)) >= 8
		and int(counts.get("hero_langa_fishing_boat", 0)) >= 6 and int(counts.get("kit_vn_langa_old_bridge_span", 0)) == 8
		and int(counts.get("hero_langa_bridge_portal", 0)) == 2 and int(counts.get("hero_langa_viewpoint_rest_pavilion", 0)) == 1 and reeds_tot >= 16
	)
	var se_all: Dictionary = s3.get("survey_evidence", {}) as Dictionary
	var se2: Dictionary = se_all.get("km02", {}) as Dictionary; var sha2: Dictionary = {}
	for sv: Variant in (se2.get("streetview_sha256_samples", []) as Array):
		if sv is Dictionary and str((sv as Dictionary).get("sha256", "")).length() == 64: sha2[str((sv as Dictionary)["sha256"])] = true
	var vl2: Dictionary = se2.get("vertical_profile_lock", {}) as Dictionary
	var sv_ok: bool = se_all.has("km01") and int(se2.get("streetview_captures", 0)) >= 25 and sha2.size() >= 16 and bool(se2.get("dual_flank_verified", false)) and vl2.has("max_join_dy_m") and absf(float(vl2.get("max_join_dy_m", 9.0))) <= 0.001
	var neutral_hits: int = _has_emoji_or_forbidden(s3_raw)
	var s3_ok: bool = (
		float(s3.get("s_end_m", 0.0)) >= 15899.0 and is_equal_approx(float(s3.get("water_y_m", 0.0)), 34.0)
		and (km03_ext or str((s3.get("connector_out", {}) as Dictionary).get("node_id", "")) == "n_ml_15900")
		and km01_ta_retired and has_rest and (km03_ext or has_ta2) and br_ok and riv_ok and s16_placed_ok and sv_ok
		and neutral_hits == 0 and (s3.get("city_blocks", []) as Array).is_empty() and (s3.get("treeline_curtains", []) as Array).is_empty()
	)

	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var miss_glbs: Array[String] = []
	for gk: String in STAGE16_GLBS:
		var gp: String = str(cat_map.get(gk, "")).strip_edges()
		if gp.is_empty() or not ResourceLoader.exists(gp): miss_glbs.append("miss:%s" % gk); continue
		var res: Resource = ResourceLoader.load(gp)
		if not (res is PackedScene): miss_glbs.append("bad:%s" % gk); continue
		var inst: Node = (res as PackedScene).instantiate(); var sc: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if sc < 1: miss_glbs.append("0surf:%s" % gk)

	# Bundled v0.2.16 P2 fixes: QA-V0216-P2-03, AUDIT-V0216-P2-01, QA-V0216-P2-01
	var p2_lbl_ok: bool = str(z_ktn.get("label_vi", "")) == "QL.20 - Kiệm Tân Bắc"
	var p2_lamp_ok: bool = false
	for lr: Variant in _Catalog.get_hero_lamp_rules():
		if lr is Array and (lr as Array).size() >= 2 and str((lr as Array)[0]) == "kiem_tan_market_hall":
			var offs: Array = (lr as Array)[1] as Array
			if offs.size() == 1 and (offs[0] as Vector3).is_equal_approx(Vector3(0.0, 5.2, 5.5)): p2_lamp_ok = true
	var batcher: _Batcher = _Batcher.new(); var sedan_mesh: Mesh = batcher._extract_glb_mesh(SEDAN_GLB, true)
	var rub_ok: bool = false; var glass_ok: bool = false; var paint_ok: bool = false
	if sedan_mesh != null:
		_Batcher._enable_vertex_color_albedo(sedan_mesh, false, true)
		for si: int in range(sedan_mesh.get_surface_count()):
			var bm: BaseMaterial3D = sedan_mesh.surface_get_material(si) as BaseMaterial3D
			if bm == null: continue
			var mn: String = bm.resource_name.to_lower()
			if mn.contains("rubber"): rub_ok = not bm.vertex_color_use_as_albedo
			elif mn.contains("glass"): glass_ok = not bm.vertex_color_use_as_albedo
			elif mn.contains("paint"): paint_ok = bm.vertex_color_use_as_albedo
	batcher.clear(); rg.clear()
	var p2_veh_ok: bool = rub_ok and glass_ok and paint_ok
	var ok: bool = ver_ok and man_ok and s3_ok and miss_glbs.is_empty() and p2_lbl_ok and p2_lamp_ok and p2_veh_ok
	return [ok, "ver=%s man=%s(sel=%d,pois=%d) s3=%s(br=%s,riv=%s,s16=%s,sv=%s,neu=%d) glbs=%s p2=(lbl=%s,lamp=%s,veh=%s)" % [
		str(ver_ok), str(man_ok), sel_cnt, pois.size(), str(s3_ok), str(br_ok), str(riv_ok), str(s16_placed_ok), str(sv_ok), neutral_hits, str(miss_glbs), str(p2_lbl_ok), str(p2_lamp_ok), str(p2_veh_ok),
	]]

func _capture_10_vulkan_shots(capture_dir: String, ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new()
	insp.name = "Seg03Km02CloseupCam"; insp.fov = 46.0; insp.near = 0.2; insp.far = 1600.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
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
	# 1. Descending into La Nga valley & secular Pho Cho La Nga (Day)
	all_ok = all_ok and (await snap_bus.call("01_seg03_km02_valley_descent_cho_langa.png", ws.call("get_clear_lane_transform", 14680.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	# 2. Bus parked LIVE inside rest_cau_la_nga overlooking pavilion & Lake Tri An
	var rest_xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_YAW), (REST_ROUTE_POS - (ws.call("get_route_world_offset") as Vector3)) + Vector3(0.0, 0.28, 0.0))
	all_ok = all_ok and (await snap_bus.call("02_seg03_km02_viewpoint_rest_live.png", rest_xf, _GC.CameraMode.CHASE_3P))
	# 3. Approaching Cau La Nga West portal, curved bridge lamps & parallel Cau La Nga cu on Left
	all_ok = all_ok and (await snap_bus.call("03_seg03_km02_bridge_portal_approach.png", ws.call("get_clear_lane_transform", 15125.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	# 4. Mid-span panoramic view across BOTH parallel bridges (open water gap), water-pier pylon, forested shores & Lang Be
	all_ok = all_ok and (await snap_eye.call("04_seg03_km02_midspan_twin_bridge_langbe.png", 15325.0, Vector3(7980.0, 56.0, -11175.0), Vector3(8000.0, 42.0, -11295.0)))
	# 5. Close-Up (SUNLIT): Hybrid 3D fishing sampan + floating raft house + mossy stone rip-rap riverbank & reeds/hyacinth
	all_ok = all_ok and (await snap_eye.call("05_seg03_km02_closeup_raft_boat_bank.png", 15060.0, Vector3(7923.0, 36.6, -11162.0), Vector3(7931.0, 35.1, -11186.5)))
	# 6. Close-Up: Oblique sunlit Belt-1 Pho Cho La Nga shophouse/pavilion walls (Rev 6.4 anti-crumpled normals)
	all_ok = all_ok and (await snap_eye.call("06_seg03_km02_closeup_wall_cho_langa.png", 14650.0, Vector3(7804.0, 50.6, -10686.0), Vector3(7822.0, 50.8, -10704.0)))
	# 7. Bundled P2 Proof: Kiem Tan tinted SUV (non-tinted tires/glass/AO quad) + clean weed-free urban shoulder
	all_ok = all_ok and (await snap_eye.call("07_seg03_km01_p2_fixes_kiemtan_veh_verge.png", 14010.0, Vector3(7801.5, 57.1, -9958.5), Vector3(7811.5, 56.6, -9966.5)))
	# 8. Golden Sunset over BOTH Cau La Nga & Cau La Nga cu, forested shores & Lang Be Ho Tri An
	set_preset.call(_GC.TimePreset.SUNSET, false); for _sf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_eye.call("08_seg03_km02_sunset_langbe_panorama.png", 15325.0, Vector3(7984.0, 56.5, -11172.0), Vector3(7988.0, 42.0, -11295.0)))
	# 9. Night Cos driving across Cau La Nga (central Bi-LED, bridge lamps, warm portal/pavilion glow)
	set_preset.call(_GC.TimePreset.NIGHT, true); for _nf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("09_seg03_km02_night_cos_bridge.png", ws.call("get_clear_lane_transform", 15215.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	# 10. North bank climb & km02_seg03_turnaround_loop at n_ml_15900 (clean minimap header visible!)
	set_preset.call(_GC.TimePreset.DAY, false); for _df2: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("10_seg03_km02_north_turnaround_n15900.png", ws.call("get_clear_lane_transform", 15845.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free()
	return all_ok

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [33/33]: seg_03_ql20_langa Km 02 Cau La Nga & Lang Be Ho Tri An (15.90 km) ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir(); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog"); var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "cau_la_nga", "time_preset": _GC.TimePreset.DAY, "wet": false})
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
	var rmap: Control = main_inst.call("get_full_route_map") as Control if main_inst != null else null
	var fic: Node = main_inst.call("get_field_interact_controller") as Node if main_inst != null else null
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null

	var c2_ok: bool = false; var c2_diag: String = "missing Main subsystems"
	var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"
	var cap_ok: bool = true; var wp_p2_ok: bool = false
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	var night_sun_sh: bool = true; var mir_lights: int = -1; var night_fill_e: float = 9.0; var night_lamps: int = 99

	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and fic != null and ss != null and rg != null:
		var init_loaded: PackedStringArray = await _wait_sectors_idle(ws, 8000)
		var init_st: Dictionary = ws.call("get_world_stats") as Dictionary
		var spawn_ok: bool = (
			str(init_st.get("active_sector_id", "")) == SEG03_ID and init_loaded.has(SEG03_ID) and init_loaded.size() <= 2
			and not init_loaded.has(SEG02_ID) and not init_loaded.has(SEG01_ID)
			and _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999
			and absf(float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0)) - 50.0) <= 0.5
		)
		# SCEN-v0.2.16-P2-02: HudFullRouteMap._resolve_waypoint_label() resolves rt01 cau_la_nga & ql20_kiem_tan_north cleanly
		if rmap != null:
			var wp_d: Dictionary = rmap.get("_wp") as Dictionary; var prev_wp: Dictionary = wp_d.duplicate(true)
			wp_d["poi_idx"] = -1; wp_d["zone_id"] = "cau_la_nga"; var l_ln: String = str(rmap.call("_resolve_waypoint_label"))
			wp_d["zone_id"] = "ql20_kiem_tan_north"; var l_kt: String = str(rmap.call("_resolve_waypoint_label"))
			for wk: Variant in prev_wp.keys(): wp_d[wk] = prev_wp[wk]
			wp_p2_ok = l_ln.contains("La Ngà") and l_kt == "QL.20 - Kiệm Tân Bắc" and not l_ln.contains("Bến Xe") and not l_kt.contains("Bến Xe")

		# CHECK 2: LIVE RestBayTrigger (rest_cau_la_nga -> +6.0h advance)
		var h0: float = float(env_l.call("get_current_hour_24"))
		var rest_w: Vector3 = REST_ROUTE_POS - (ws.call("get_route_world_offset") as Vector3)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_YAW), rest_w + Vector3(0.0, 0.28, 0.0)), 18)
		fic.call("step_interaction", 0.016); var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var r_av: bool = str(r_info.get("trigger_id", "")) == "rest_cau_la_nga" and str(r_info.get("kind", "")) == "rest" and bool(r_info.get("can_trigger", false))
		var r_ex: bool = bool(fic.call("execute_active_interact")); await process_frame
		var dh: float = fposmod(float(env_l.call("get_current_hour_24")) - h0, 24.0)
		env_l.call("set_time_preset", _GC.TimePreset.DAY)
		var rest_ok: bool = _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999 and r_av and r_ex and absf(dh - 6.0) <= 0.15
		c2_ok = spawn_ok and rest_ok and wp_p2_ok
		c2_diag = "spawn=%s rest=%s(av=%s,ex=%s,dh=%.2f) wp_p2=%s" % [str(spawn_ok), str(rest_ok), str(r_av), str(r_ex), dh, str(wp_p2_ok)]

		# CHECK 3: Valley -> Bridgehead -> Mid-Span (Y~45.5, clear portals) -> North Climb -> Turnaround + DEM/SelfCull + Perf/Night
		var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
		var probes_ok: bool = true; var deck_y: float = 0.0
		for pr: Array in [[14720.0, 50.0], [15005.0, 50.0], [15325.0, 50.0], [15650.0, 60.0]]:
			await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", float(pr[0]), 3.2) as Transform3D, 14)
			var gw: int = _grounded_count(phys); var lim: float = float((hud.call("get_speed_sign_state") as Dictionary).get("limit_kmh", 0.0))
			if is_equal_approx(float(pr[0]), 15325.0): deck_y = phys.global_position.y
			if gw != 4 or float(phys.call("get_integrity_ratio")) < 0.999 or absf(lim - float(pr[1])) > 0.5: probes_ok = false
		var portal_clr_ok: bool = true
		for ps_m: float in [15174.0, 15476.0]:
			var sp_p: Dictionary = ws.call("get_spline_sample_at_s", ps_m) as Dictionary
			var pp: Vector3 = sp_p["pos"] as Vector3; var pr_v: Vector3 = sp_p["right"] as Vector3
			for lat_p: float in [-3.2, 3.2]:
				var lp: Vector3 = pp + pr_v * lat_p
				if not _raycast_mask(space, lp + Vector3(0.0, 0.4, 0.0), lp + Vector3(0.0, 5.8, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): portal_clr_ok = false
		var roff_c3: Vector3 = ws.call("get_route_world_offset") as Vector3; var pokes: int = 0; var s_ml: float = 14380.0
		while s_ml <= 15900.5:
			var sp: Dictionary = ws.call("get_spline_sample_at_s", minf(s_ml, 15900.0)) as Dictionary
			var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = sp["right"] as Vector3
			for lat: float in [-4.5, 4.5]:
				var pt: Vector3 = p + r * lat
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22: pokes += 1
			s_ml += 25.0
		for eid: String in KM02_SIDE_EDGES:
			var lm: float = float(rg.call("get_edge_length", eid)); var es: float = 0.0
			while es <= lm + 0.5:
				var pt: Vector3 = ((rg.call("sample_edge_frame", eid, minf(es, lm)) as Dictionary)["pos"] as Vector3) - roff_c3
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22: pokes += 1
				es += 20.0
		var self_cull: int = _count_self_culling_mm(ss.call("get_sector_node", SEG03_ID) as Node3D)

		var tot_s3_2: float = float(ws.call("get_route_total_length"))
		var ta_e2: String = "km01_seg05_turnaround_loop" if tot_s3_2 > 24000.0 else ("km03_seg04_turnaround_loop" if tot_s3_2 > 22000.0 else ("km02_seg04_turnaround_loop" if tot_s3_2 > 20000.0 else ("km01_seg04_turnaround_loop" if tot_s3_2 > 18500.0 else ("km03_seg03_turnaround_loop" if tot_s3_2 > 17000.0 else "km02_seg03_turnaround_loop"))))
		var ta_id2: String = "turnaround_seg05_km01" if tot_s3_2 > 24000.0 else ("turnaround_seg04_km03" if tot_s3_2 > 22000.0 else ("turnaround_seg04_km02" if tot_s3_2 > 20000.0 else ("turnaround_seg04_km01" if tot_s3_2 > 18500.0 else ("turnaround_seg03_km03" if tot_s3_2 > 17000.0 else "turnaround_seg03_km02"))))
		var ta_smp: Dictionary = rg.call("sample_edge_frame", ta_e2, float(rg.call("get_edge_length", ta_e2)) * 0.5) as Dictionary
		if tot_s3_2 > 18500.0:
			ws.call("update_focus_position", (ta_smp["pos"] as Vector3) - (ws.call("get_route_world_offset") as Vector3), true)
			await _wait_sectors_idle(ws, 8000)
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, _make_frame_xf(ta_smp, ws.call("get_route_world_offset") as Vector3, 0.0), 16)
		fic.call("step_interaction", 0.016); var ta_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
		var ta_ok: bool = _grounded_count(phys) == 4 and str(ta_info.get("trigger_id", "")) == ta_id2 and str(ta_info.get("kind", "")) == "turnaround" and not bool(ta_info.get("can_trigger", true))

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
				night_sun_sh = sun.shadow_enabled if sun != null else true; mir_lights = _count_mirror_lights(main_inst)
				night_fill_e = day_fill.light_energy if day_fill != null else 0.0; night_lamps = _count_active_pooled_lamps(ws)
			if not is_headless:
				for sp_s: float in [14720.0, 15005.0, 15130.0, 15325.0, 15650.0, 15860.0]:
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 3.2) as Transform3D)
					ws.call("update_focus_position", phys.global_position, true)
					cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					if m.y > peak_prims: print("  [INFO] Peak prims @ %s s=%.0f: DC=%d Prims=%d VRAM=%.1fMB" % [str(st_cfg[2]), sp_s, m.x, m.y, float(m.z) / 1024.0])
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
		if (not is_headless) and (not capture_dir.is_empty()):
			cap_ok = await _capture_10_vulkan_shots(capture_dir, ws, bus_ctrl, phys, hud, cam_rig, env_l)

		var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc < _GC.MAX_DRAW_CALLS_MOBILE and peak_prims > 0 and peak_prims <= _GC.MAX_PRIMITIVES_1P_WORLD_V2 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
		var night_ok: bool = (not night_sun_sh) and mir_lights == 0 and night_fill_e <= 0.001 and night_lamps <= 2
		if not is_headless:
			print("  [INFO] Live Vulkan seg_03 Km 02 (6 spots Day/Sunset/Night): peak_DC=%d(target<=305,cap<350) peak_1P_Prims=%d(target<=335k,cap<=360k) peak_VRAM=%.1fMB(<=230) night_sun_sh=%s mirror_lights=%d day_fill=%.3f lamps=%d(<=2)" % [
				peak_dc, peak_prims, peak_vram_mb, str(night_sun_sh), mir_lights, night_fill_e, night_lamps,
			])
		c3_ok = probes_ok and absf(deck_y - 45.5) <= 1.2 and portal_clr_ok and ta_ok and pokes == 0 and self_cull == 0 and perf_ok and night_ok
		c3_diag = "probes=%s deck_y=%.2f portals=%s ta=%s pokes=%d sc=%d perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(sh=%s,mir=%d,df=%.3f,lamps=%d)" % [
			str(probes_ok), deck_y, str(portal_clr_ok), str(ta_ok), pokes, self_cull, str(perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), str(night_sun_sh), mir_lights, night_fill_e, night_lamps,
		]

	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null; rmap = null; fic = null; ss = null; rg = null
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

	var c1_res: Array = _audit_check_1_static(dc, loc); for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	_check("Check 1: v0.2.17 Build 43 parity, 15.90 km 10-zone 40-POI manifest, Stage-16 GLBs, La Nga bridge/river/survey, neutrality & bundled P2 fixes", bool(c1_res[0]), str(c1_res[1]))
	_check("Check 2: Live Main.tscn spawn at cau_la_nga (#10), HudFullRouteMap rt01 waypoint label & LIVE rest_cau_la_nga (+6.0h)", c2_ok, c2_diag)
	_check("Check 3: Bridge crossing (Y~45.5m, portals clear), North climb, n_ml_15900 turnaround, 0 DEM pokes/self-cull & mobile perf/night invariants", c3_ok, c3_diag)
	_check("Check 4: Optional 10x 1280x720 Live Vulkan captures & zero total orphan node leaks on exit", cap_ok and orphan_delta == 0, "cap=%s before=%d delta=%d" % [str(cap_ok), orphans_before, orphan_delta])
	print("=== BSVN SEG_03 KM02 LA NGA SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
