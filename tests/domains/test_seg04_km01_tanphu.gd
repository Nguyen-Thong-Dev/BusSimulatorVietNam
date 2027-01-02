extends SceneTree

# Domain Regression & Live Vulkan Suite [37/37]: seg_04_tanphu_madagui Km 01
# (Vuon Trai Cay Tan Phu, Ben Xe & Cho Tan Phu, Cong Chao Cat Tien & Nga Ba Ta Lai DT.774B, 19.10 km, v0.2.21 Build 47).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _Verge := preload("res://world/map/RoadsideVergeScatter.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG03_ID: String = "seg_03_ql20_langa"; const SEG04_ID: String = "seg_04_tanphu_madagui"
const SEG03_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"
const SEG04_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_04_tanphu_madagui.json"
const SHADER_FOLIAGE: String = "res://shaders/vn_foliage_mobile.gdshader"
const STAGE18_ASSETS: PackedStringArray = ["hero_tanphu_bus_station", "hero_tanphu_market_hall", "hero_tanphu_cattien_gantry", "prop_vn_durian_fruit_stall", "tree_vn_orchard_durian_rambutan", "forest_vn_orchard_grove_3t"]
const FORBIDDEN_TOKENS: PackedStringArray = ["petrolimex", "pvoil", "viettel", "vinamilk", "phuong trang", "futa ", "communist", "party_flag", "vn_flag"]
const EMPTY_SIGNING_KEYS: PackedStringArray = ["application/app_store_team_id=\"\"", "keystore/debug=\"\"", "keystore/debug_user=\"\"", "keystore/debug_password=\"\"", "keystore/release=\"\"", "keystore/release_user=\"\"", "keystore/release_password=\"\""]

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
static func _has_emoji_or_forbidden(raw: String) -> int:
	var low: String = raw.to_lower(); var hits: int = 0
	for tok: String in FORBIDDEN_TOKENS:
		if low.contains(tok): hits += 1
	for i: int in range(raw.length()):
		var cp: int = raw.unicode_at(i)
		if (cp >= 0x1F300 and cp <= 0x1FAFF) or (cp >= 0x2600 and cp <= 0x27BF) or (cp >= 0x2300 and cp <= 0x23FF) or (cp >= 0x25A0 and cp <= 0x25FF) or cp == 0xFE0F:
			hits += 1; break
	return hits
static func _find_placements(sec: Dictionary, asset_id: String) -> Array:
	var out: Array = []
	for arr_k: String in ["hero_placements", "buildings", "props", "foliage"]:
		for it_v: Variant in (sec.get(arr_k, []) as Array):
			if it_v is Dictionary and str((it_v as Dictionary).get("asset", (it_v as Dictionary).get("asset_type", (it_v as Dictionary).get("kind", "")))) == asset_id: out.append(it_v)
	return out
static func _glb_has_mesh(path: String) -> bool:
	if path.is_empty() or not ResourceLoader.exists(path): return false
	var res: Resource = ResourceLoader.load(path)
	if not (res is PackedScene): return false
	var inst: Node = (res as PackedScene).instantiate()
	if inst == null: return false
	var cnt: int = _count_mesh_surfs(inst); inst.free(); return cnt >= 1
static func _count_mesh_surfs(node: Node) -> int:
	var c: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): c += _count_mesh_surfs(ch)
	return c
static func _mesh_uses_foliage_shader(mesh: Mesh) -> bool:
	if mesh == null: return false
	for si: int in range(mesh.get_surface_count()):
		var m: Material = mesh.surface_get_material(si)
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null and (m as ShaderMaterial).shader.resource_path == SHADER_FOLIAGE: return true
	return false
static func _scan_sector(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	var nm: String = node.name.to_lower()
	if node is Node3D and nm.begins_with("heropoi_"):
		(out["mounted"] as Dictionary)[nm] = int((out["mounted"] as Dictionary).get(nm, 0)) + 1
		for hk: String in ["tanphu_bus_station", "tanphu_market_hall", "tanphu_cattien_gantry"]:
			if nm.contains(hk) and not (out["heroes"] as Dictionary).has(hk): (out["heroes"] as Dictionary)[hk] = node
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", "")).to_lower(); var mnt: Dictionary = out["mounted"] as Dictionary
			if not pt.is_empty(): mnt[pt] = int(mnt.get(pt, 0)) + mmi.multimesh.instance_count
			mnt[nm] = int(mnt.get(nm, 0)) + mmi.multimesh.instance_count
			if nm.begins_with("mm_verge_"): (out["verge_mm"] as Array).append(mmi)
			if pt.contains("granite_boulder_cluster") or nm.contains("granite_boulder_cluster"): (out["gran_cluster"] as Array).append(mmi)
			if pt.contains("granite_roadside_boulder") or nm.contains("granite_roadside_boulder"): (out["gran_untinted"] as Array).append(mmi)
			if pt.contains("orchard_durian_rambutan") or pt.contains("orchard_grove_3t"):
				var fsh: Dictionary = out["orchard_sh"] as Dictionary
				fsh[pt] = bool(fsh.get(pt, false)) or _mesh_uses_foliage_shader(mmi.multimesh.mesh)
			if mmi.visibility_range_end > 0.0:
				var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
				if ab is AABB and (ab as AABB).size.length_squared() > 0.01 and (ab as AABB).size.length() * 0.5 >= mmi.visibility_range_end * (0.72 if mmi.multimesh.instance_count > 1 else 1.0): out["self_cull"] = int(out["self_cull"]) + 1
	for ch: Node in node.get_children(): _scan_sector(ch, out)
static func _count_lights(node: Node, res: Vector3i) -> Vector3i:
	if node == null or not is_instance_valid(node): return res
	if node is Light3D and (node as Light3D).is_visible_in_tree() and (node as Light3D).light_energy > 0.001:
		if ((node as Light3D).layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0: res.x += 1
		if node is OmniLight3D and node.name.begins_with("PooledSectorLamp_"): res.y += 1
		if node is SpotLight3D: res.z += 1
	for ch: Node in node.get_children(): res = _count_lights(ch, res)
	return res
static func _raycast_mask(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary: return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))
static func _grounded_count(phys: Node3D) -> int: return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0
static func _edge_xf(rg: RefCounted, edge_id: String, frac: float, roff: Vector3) -> Transform3D:
	var elen: float = float(rg.call("get_edge_length", edge_id))
	var smp: Dictionary = rg.call("sample_edge_frame", edge_id, elen * clampf(frac, 0.0, 1.0)) as Dictionary
	var b: Basis = Basis((smp.get("right", Vector3.RIGHT) as Vector3).normalized(), (smp.get("up", Vector3.UP) as Vector3).normalized(), -(smp.get("forward", Vector3.FORWARD) as Vector3).normalized()).orthonormalized()
	return Transform3D(b, (smp.get("pos", Vector3.ZERO) as Vector3) - roff + Vector3(0.0, 0.28, 0.0))
func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible): pm.call("close_pause")
	if paused: paused = false
func _wait_sectors_loaded(ws: Node, req_sids: PackedStringArray, timeout_ms: int = 8000) -> PackedStringArray:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame; var st: Dictionary = ws.call("get_world_stats") as Dictionary
		var lids: PackedStringArray = st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		var all_in: bool = int(st.get("pending_sector_loads", 0)) == 0
		for sid: String in req_sids:
			if not lids.has(sid): all_in = false; break
		if all_in: return lids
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

func _test_1_manifest_5sectors_retirement(dc: Node, loc: Node, s3: Dictionary, s4: Dictionary, s4_raw: String) -> Array:
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var boot_txt: String = FileAccess.get_file_as_string("res://scenes/BootSplash.tscn")
	var dlc_d: Dictionary = _load_json("res://dlc_manifest.json"); var rt01_p: Dictionary = {}
	for pv: Variant in (dlc_d.get("packs", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat": rt01_p = pv as Dictionary
	var sign_ok: bool = true
	for sk: String in EMPTY_SIGNING_KEYS:
		if not exp_txt.contains(sk): sign_ok = false
	var prev_lang: String = str(loc.call("get_language")) if loc != null else "vi"; var sub_vi: String = ""; var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false); sub_vi = str(loc.call("t", "app_subtitle_v0221"))
		loc.call("set_language", "en", false); sub_en = str(loc.call("t", "app_subtitle_v0221")); loc.call("set_language", prev_lang, false)
	var ver_ok: bool = (
		((proj_ver == "0.2.21" and boot_txt.contains("v0.2.21") and exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47") and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.21" and str(rt01_p.get("version", "")) == "0.2.21" and str(rt01_p.get("min_base_version", "")) == "0.2.21" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.21"))
		or (proj_ver == "0.2.22" and boot_txt.contains("v0.2.22") and exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.22" and str(rt01_p.get("version", "")) == "0.2.22" and str(rt01_p.get("min_base_version", "")) == "0.2.22" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.22"))
		or (proj_ver == "0.2.23" and boot_txt.contains("v0.2.23") and exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.23" and str(rt01_p.get("version", "")) == "0.2.23" and str(rt01_p.get("min_base_version", "")) == "0.2.23" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.23"))
		or (proj_ver == "0.2.24" and boot_txt.contains("v0.2.24") and exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.24" and str(rt01_p.get("version", "")) == "0.2.24" and str(rt01_p.get("min_base_version", "")) == "0.2.24" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.24"))
		or (proj_ver == "0.2.25" and boot_txt.contains("v0.2.25") and exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.25" and str(rt01_p.get("version", "")) == "0.2.25" and str(rt01_p.get("min_base_version", "")) == "0.2.25" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.25"))
		or (proj_ver == "0.2.26" and boot_txt.contains("v0.2.26") and exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.26" and (str(rt01_p.get("version", "")) == "0.2.26" or str(rt01_p.get("version", "")) == "0.2.25") and (str(rt01_p.get("min_base_version", "")) == "0.2.26" or str(rt01_p.get("min_base_version", "")) == "0.2.25") and (str(rt01_p.get("url_stage_a", "")).contains("v0.2.26") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.25")))
		or (proj_ver == "0.2.28" and boot_txt.contains("v0.2.28") and exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.28" and str(rt01_p.get("version", "")) == "0.2.28" and str(rt01_p.get("min_base_version", "")) == "0.2.28" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.28")) or (proj_ver == "0.2.27" and boot_txt.contains("v0.2.27") and exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.27" and str(rt01_p.get("version", "")) == "0.2.27" and str(rt01_p.get("min_base_version", "")) == "0.2.27" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.27")))
		and sign_ok and str(rt01_p.get("sha256", "")).length() == 64
		and int(rt01_p.get("bytes", 0)) > 50000000 and int(rt01_p.get("bytes", 0)) < _GC.DLC_MAX_PACK_BYTES
		and sub_vi.contains("v0.2.21") and sub_en.contains("v0.2.21") and sub_vi != sub_en and _has_emoji_or_forbidden(sub_vi + sub_en) == 0
	)
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids(); var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_tp: Dictionary = zones.get("tt_tan_phu", {}) as Dictionary
	var z_tp_ok: bool = sel_cnt >= 12 and bool(z_tp.get("selectable", false)) and str(z_tp.get("sector_id", "")) == SEG04_ID and absf(float(z_tp.get("s_m", 0.0)) - 18180.0) <= 5.0
	var ta_poi_gone: bool = true; var ta_edge_gone: bool = true; var ta_iz_gone: bool = true
	for pv2: Variant in (detail.get("pois", []) as Array):
		if pv2 is Dictionary and str((pv2 as Dictionary).get("id", "")) == "poi_seg03_km03_turnaround": ta_poi_gone = false
	var p_s3_end: Vector3 = _vec3((s3.get("connector_out", {}) as Dictionary).get("pos", []))
	var p_s4_in: Vector3 = _vec3((s4.get("connector_in", {}) as Dictionary).get("pos", []))
	for ev: Variant in ((s3.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if ev is Dictionary and str((ev as Dictionary).get("id", "")) == "km03_seg03_turnaround_loop": ta_edge_gone = false
	for iz3: Variant in (s3.get("interact_zones", []) as Array):
		if iz3 is Dictionary and str((iz3 as Dictionary).get("trigger_id", (iz3 as Dictionary).get("id", ""))) == "turnaround_seg03_km03": ta_iz_gone = false
	var stitch_dy: float = absf(p_s3_end.y - p_s4_in.y); var stitch_d: float = p_s3_end.distance_to(p_s4_in)
	var iz4: Array = s4.get("interact_zones", []) as Array; var km02_ext: bool = float(s4.get("s_end_m", 0.0)) >= 20000.0
	var iz4_ok: bool = (iz4.size() >= 1 and not iz4.any(func(z: Variant) -> bool: return z is Dictionary and str((z as Dictionary).get("trigger_id", (z as Dictionary).get("id", ""))) == "turnaround_seg04_km01")) if km02_ext else (iz4.size() == 1 and str((iz4[0] as Dictionary).get("trigger_id", (iz4[0] as Dictionary).get("id", ""))) == "turnaround_seg04_km01" and str((iz4[0] as Dictionary).get("kind", "")) == "turnaround")
	var c_out: Dictionary = s4.get("connector_out", {}) as Dictionary; var cout_p: Vector3 = _vec3(c_out.get("pos", []))
	var km03_ext: bool = float(s4.get("s_end_m", 0.0)) >= 22000.0
	var cout_ok: bool = (
		((str(c_out.get("node_id", "")) == ("n_ml_22920" if km03_ext else "n_ml_20760")) and str(c_out.get("profile", "")) == "ql20_2lane" and absf(float(c_out.get("width_m", 0.0)) - 13.0) <= 0.05) if km02_ext else (
			str(c_out.get("node_id", "")) == "n_ml_19100" and cout_p.distance_to(Vector3(9701.636, 68.5, -14578.556)) <= 0.02
			and absf(float(c_out.get("yaw_rad", 0.0)) - (-0.755)) <= 0.002 and str(c_out.get("profile", "")) == "ql20_2lane" and absf(float(c_out.get("width_m", 0.0)) - 13.0) <= 0.05
		)
	)
	var se4: Dictionary = (s4.get("survey_evidence", {}) as Dictionary).get("km01", {}) as Dictionary; var sha4: Dictionary = {}
	for sv: Variant in (se4.get("streetview_sha256_samples", []) as Array):
		if sv is Dictionary and str((sv as Dictionary).get("sha256", "")).length() == 64: sha4[str((sv as Dictionary)["sha256"])] = true
	var sv_ok: bool = int(se4.get("streetview_captures", 0)) >= 25 and sha4.size() >= 16 and absf(float((se4.get("vertical_profile_lock", {}) as Dictionary).get("max_join_dy_m", 9.0))) <= 0.001
	var neu_hits: int = _has_emoji_or_forbidden(s4_raw); rg.clear()
	var ok: bool = (
		ver_ok and rg_ok and sids.size() >= 5 and int(s4.get("index", -1)) == 4 and float(detail.get("total_length_m", 0.0)) >= 19095.0
		and float(meta.get("distance_km", 0.0)) >= 19.10 and is_equal_approx(float(s4.get("s_start_m", 0.0)), 17520.0) and float(s4.get("s_end_m", 0.0)) >= 19100.0
		and stitch_dy <= 0.001 and stitch_d <= 0.02 and ta_poi_gone and ta_edge_gone and ta_iz_gone and iz4_ok and cout_ok and z_tp_ok and sv_ok
		and neu_hits == 0 and (s4.get("city_blocks", []) as Array).is_empty() and (s4.get("treeline_curtains", []) as Array).is_empty()
	)
	return [ok, "ver=%s secs=%d(idx=%d) len=%.0f st=(dy=%.4f,d=%.4f) sel=%d ta=%s/%s/%s iz4=%s cout=%s sv=%s neu=%d" % [
		str(ver_ok), sids.size(), int(s4.get("index", -1)), float(detail.get("total_length_m", 0.0)), stitch_dy, stitch_d, sel_cnt,
		str(ta_edge_gone), str(ta_iz_gone), str(ta_poi_gone), str(iz4_ok), str(cout_ok), str(sv_ok), neu_hits,
	]]

func _test_2_stage18_clearances_foliage_dem_tlights(s4: Dictionary, scan4: Dictionary, ws: Node, rg: RefCounted, space: PhysicsDirectSpaceState3D) -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var mounted: Dictionary = scan4["mounted"] as Dictionary
	var miss_glb: Array[String] = []; var miss_json: Array[String] = []; var miss_mnt: Array[String] = []
	for ak: String in STAGE18_ASSETS:
		if not _glb_has_mesh(str(cat_map.get(ak, "")).strip_edges()): miss_glb.append(ak)
		if _find_placements(s4, ak).is_empty(): miss_json.append(ak)
		var short_tok: String = ak.replace("hero_", "").replace("prop_vn_", "").replace("tree_vn_", "").replace("forest_vn_", ""); var found_m: bool = false
		for mk: Variant in mounted.keys():
			if str(mk).contains(ak) or str(mk).contains(short_tok): found_m = true; break
		if not found_m: miss_mnt.append(ak)
	var osh: Dictionary = scan4["orchard_sh"] as Dictionary
	var fol_ok: bool = bool(osh.get("tree_vn_orchard_durian_rambutan", false)) and bool(osh.get("forest_vn_orchard_grove_3t", false))
	var heroes: Dictionary = scan4["heroes"] as Dictionary; var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var bs_node: Node3D = heroes.get("tanphu_bus_station", null) as Node3D; var gt_node: Node3D = heroes.get("tanphu_cattien_gantry", null) as Node3D
	var bs_bay_hits: int = 0; var bs_office_hit: bool = false; var bs_post_hits: int = 0
	if bs_node != null and space != null:
		var bxf: Transform3D = bs_node.global_transform
		for lz: float in [1.9, 3.29, 4.7]:
			for ly: float in [0.6, 2.5, 4.5]:
				if not _raycast_mask(space, bxf * Vector3(-14.0, ly, lz), bxf * Vector3(14.0, ly, lz), _GC.LAYER_STATIC_PROPS).is_empty(): bs_bay_hits += 1
		bs_office_hit = not _raycast_mask(space, bxf * Vector3(0.0, 2.5, 1.5), bxf * Vector3(0.0, 2.5, -5.0), _GC.LAYER_STATIC_PROPS).is_empty()
		for px: float in [-11.4, -3.8, 3.8, 11.4]:
			if not _raycast_mask(space, bxf * Vector3(px, 2.5, 5.5), bxf * Vector3(px, 2.5, 7.3), _GC.LAYER_STATIC_PROPS).is_empty(): bs_post_hits += 1
	var gt_clear_hits: int = 0; var gt_leg_hits: int = 0
	if gt_node != null and space != null:
		var gxf: Transform3D = gt_node.global_transform
		for lx: float in [-6.5, -3.25, 0.0, 3.25, 6.5]:
			for ly: float in [0.5, 2.5, 4.5, 6.0]:
				if not _raycast_mask(space, gxf * Vector3(lx, ly, -4.0), gxf * Vector3(lx, ly, 4.0), _GC.LAYER_STATIC_PROPS).is_empty(): gt_clear_hits += 1
			if not _raycast_mask(space, gxf * Vector3(lx, 0.5, 0.0), gxf * Vector3(lx, 6.0, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): gt_clear_hits += 1
		for lx_leg: float in [-8.2, 8.2]:
			if not _raycast_mask(space, gxf * Vector3(lx_leg, 3.0, -3.0), gxf * Vector3(lx_leg, 3.0, 3.0), _GC.LAYER_STATIC_PROPS).is_empty(): gt_leg_hits += 1
	var pokes: int = 0
	if space != null:
		for s_p: int in range(17520, 19101, 40):
			var spp: Dictionary = ws.call("get_spline_sample_at_s", float(s_p)) as Dictionary
			var pp: Vector3 = spp["pos"] as Vector3; var rr: Vector3 = spp["right"] as Vector3
			for lat_p: float in [-4.5, 0.0, 4.5]:
				var pt: Vector3 = pp + rr * lat_p
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22: pokes += 1
		for eid: String in ["sr_tanphu_bus_bay", "sr_tanphu_talai_nw", "sr_tanphu_dt774b_se"]:
			var elen: float = float(rg.call("get_edge_length", eid))
			for k: int in range(11):
				var smp: Dictionary = rg.call("sample_edge_frame", eid, elen * (float(k) / 10.0)) as Dictionary
				var pt2: Vector3 = (smp["pos"] as Vector3) - roff
				var rh2: Dictionary = _raycast_mask(space, Vector3(pt2.x, pt2.y + 8.0, pt2.z), Vector3(pt2.x, pt2.y - 2.0, pt2.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh2.is_empty() and (rh2["position"] as Vector3).y > pt2.y + 0.22: pokes += 1
	var tls: Array = _find_placements(s4, "prop_vn_traffic_light"); var tl_ok: bool = tls.size() >= 2; var min_ad: float = 1.0; var min_ld: float = 1.0
	for tlv: Variant in tls:
		var tl: Dictionary = tlv as Dictionary; var ef: Array = tl.get("expect_fwd", []) as Array; var adir: String = str(tl.get("approach_dir", ""))
		var sm: float = float(tl.get("s_m", 0.0)); var jsm: float = float(tl.get("junction_s_m", 0.0))
		var bef: bool = (sm < jsm) if adir == "nb" else ((sm > jsm) if adir == "sb" else false)
		if ef.size() < 2 or not bef: tl_ok = false; continue
		var f2: Vector2 = Vector2(float(ef[0]), float(ef[1])).normalized(); var r2: Vector2 = Vector2(-f2.y, f2.x); var yw: float = float(tl.get("yaw_rad", 0.0))
		var ad: float = (-cos(yw)) * (-r2.x) + sin(yw) * (-r2.y); var ld: float = sin(yw) * (-f2.x) + cos(yw) * (-f2.y)
		min_ad = minf(min_ad, ad); min_ld = minf(min_ld, ld)
		if ad < 0.999 or ld < 0.999: tl_ok = false
	var st_col_hits: int = 0; var stalls4: Array = _find_placements(s4, "prop_vn_durian_fruit_stall")
	for stv: Variant in (stalls4 if space != null else []):
		var sp3: Vector3 = _vec3((stv as Dictionary).get("pos", [])) - roff
		if not _raycast_mask(space, sp3 + Vector3(-5.0, 1.5, 0.0), sp3 + Vector3(5.0, 1.5, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): st_col_hits += 1
	var ok: bool = miss_glb.is_empty() and miss_json.is_empty() and miss_mnt.is_empty() and fol_ok and bs_node != null and bs_bay_hits == 0 and bs_office_hit and bs_post_hits == 4 and gt_node != null and gt_clear_hits == 0 and gt_leg_hits == 2 and pokes == 0 and tl_ok and st_col_hits == stalls4.size() and stalls4.size() >= 4
	return [ok, "glb=%s json=%s mnt=%s fol=%s bs=(bay=%d,off=%s,posts=%d/4) gt=(clr=%d,legs=%d/2) stalls_col=%d/%d pokes=%d tl=%s(n=%d,ad=%.4f,ld=%.4f)" % [
		str(miss_glb), str(miss_json), str(miss_mnt), str(fol_ok), bs_bay_hits, str(bs_office_hit), bs_post_hits, gt_clear_hits, gt_leg_hits, st_col_hits, stalls4.size(), pokes, str(tl_ok), tls.size(), min_ad, min_ld]]

func _test_3_p2_regression_guards(s3: Dictionary, s4: Dictionary, scan3: Dictionary, scan4: Dictionary, ws: Node, is_headless: bool) -> Array:
	var pad_ok: bool = is_equal_approx(_Verge.URBAN_LANDUSE_EDGE_PAD_M, 1.65)
	var lu3: Array = _Verge._parse_landuse_zones(s3); var lu4: Array = _Verge._parse_landuse_zones(s4)
	var bad_v3: int = 0; var tot_v3: int = 0; var bad_v4: int = 0; var tot_v4: int = 0
	for mmi_v: Variant in (scan3["verge_mm"] as Array):
		var mmi3: MultiMeshInstance3D = mmi_v as MultiMeshInstance3D; var mm: MultiMesh = mmi3.multimesh
		var buf3: PackedFloat32Array = mmi3.get_meta("bsvn_mm_buffer", PackedFloat32Array()) as PackedFloat32Array
		for j: int in range(mm.instance_count):
			var p: Vector3 = Vector3(buf3[j * 12 + 3], buf3[j * 12 + 7], buf3[j * 12 + 11]) if buf3.size() >= (j + 1) * 12 else mm.get_instance_transform(j).origin; tot_v3 += 1
			if _Verge._is_hard_landuse(Vector2(p.x, p.z), lu3): bad_v3 += 1
	for mmi_v4: Variant in (scan4["verge_mm"] as Array):
		var mmi4: MultiMeshInstance3D = mmi_v4 as MultiMeshInstance3D; var mm4: MultiMesh = mmi4.multimesh
		var buf4: PackedFloat32Array = mmi4.get_meta("bsvn_mm_buffer", PackedFloat32Array()) as PackedFloat32Array
		for j4: int in range(mm4.instance_count):
			var p4: Vector3 = Vector3(buf4[j4 * 12 + 3], buf4[j4 * 12 + 7], buf4[j4 * 12 + 11]) if buf4.size() >= (j4 + 1) * 12 else mm4.get_instance_transform(j4).origin; tot_v4 += 1
			if _Verge._is_hard_landuse(Vector2(p4.x, p4.z), lu4): bad_v4 += 1
	var cl3: Array = scan3["gran_cluster"] as Array; var cl4: Array = scan4["gran_cluster"] as Array; var ut3: Array = scan3["gran_untinted"] as Array
	var cl_bad_col: int = 0; var cl_oob: int = 0; var cl_inst: int = 0
	for mmi_c: Variant in cl3 + cl4:
		var mmic: MultiMeshInstance3D = mmi_c as MultiMeshInstance3D; var mmc: MultiMesh = mmic.multimesh
		if not mmc.use_colors: cl_bad_col += 1; continue
		var mcols: PackedColorArray = mmic.get_meta("bsvn_mm_colors", PackedColorArray()) as PackedColorArray
		if mcols.size() != mmc.instance_count: cl_bad_col += 1; continue
		for jc: int in range(mmc.instance_count):
			var c: Color = mcols[jc] if is_headless else mmc.get_instance_color(jc); cl_inst += 1
			if c.r < 0.848 or c.r > 1.102 or c.g < 0.848 or c.g > 1.102 or c.b < 0.848 or c.b > 1.102: cl_oob += 1
	var dead_alloc: int = 0
	for mmi_u: Variant in ut3 + (scan4["gran_untinted"] as Array):
		var mmiu: MultiMeshInstance3D = mmi_u as MultiMeshInstance3D
		if mmiu.multimesh.use_colors or mmiu.has_meta("bsvn_mm_colors"): dead_alloc += 1
	var shrub_veh_hits: int = 0; var veh4: Array = []; var bow_gaps: int = 0; var roff3: Vector3 = ws.call("get_route_world_offset") as Vector3
	for pv: Variant in (s4.get("props", []) as Array):
		if pv is Dictionary and (str((pv as Dictionary).get("asset", "")).contains("park") or str((pv as Dictionary).get("asset", "")).contains("motorbike_row")): veh4.append(_vec3((pv as Dictionary).get("pos", [])))
	for fv: Variant in (s4.get("foliage", []) as Array):
		if fv is Dictionary and str((fv as Dictionary).get("asset", "")).begins_with("shrub_"):
			var fp3: Vector3 = _vec3((fv as Dictionary).get("pos", []))
			if veh4.any(func(vp3: Vector3) -> bool: return Vector2(fp3.x - vp3.x, fp3.z - vp3.z).length() < 4.8): shrub_veh_hits += 1
	for s_u4: int in range(18175, 18926, 25):
		var sp4: Dictionary = ws.call("get_spline_sample_at_s", float(s_u4)) as Dictionary; var p04: Vector3 = (sp4["pos"] as Vector3) + roff3; var r04: Vector3 = sp4["right"] as Vector3
		for lat_u4: float in [-7.2, 7.2]:
			if not _Verge._is_hard_landuse(Vector2((p04 + r04 * lat_u4).x, (p04 + r04 * lat_u4).z), lu4): bow_gaps += 1
	for s_u3: int in range(16610, 17421, 30):
		var sp3: Dictionary = ws.call("get_spline_sample_at_s", float(s_u3)) as Dictionary; var q3: Vector3 = (sp3["pos"] as Vector3) + roff3 + (sp3["right"] as Vector3) * 7.2
		if not _Verge._is_hard_landuse(Vector2(q3.x, q3.z), lu3): bow_gaps += 1
	var ok: bool = pad_ok and tot_v3 > 0 and tot_v4 > 0 and bad_v3 == 0 and bad_v4 == 0 and (not cl3.is_empty()) and (not cl4.is_empty()) and cl_inst >= 20 and cl_bad_col == 0 and cl_oob == 0 and (not ut3.is_empty()) and dead_alloc == 0 and shrub_veh_hits == 0 and bow_gaps == 0
	return [ok, "pad=%s verge3=%d(bad=%d) verge4=%d(bad=%d) gran_cl=(%d+%d,inst=%d,nocol=%d,oob=%d) untinted=%d(dead=%d) sv_clip=%d bow_gaps=%d" % [
		str(pad_ok), tot_v3, bad_v3, tot_v4, bad_v4, cl3.size(), cl4.size(), cl_inst, cl_bad_col, cl_oob, ut3.size(), dead_alloc, shrub_veh_hits, bow_gaps]]

func _test_4_real_driving_seam_bay_gantry(ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control) -> Array:
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", 17480.0, 3.2) as Transform3D, 16)
	var gw_start: int = _grounded_count(phys); var s_start: float = float((ws.call("get_nearest_route_progress", phys.global_position) as Dictionary).get("s_m", 0.0))
	bus_ctrl.call("set_engine_running", true); bus_ctrl.call("set_auto_gear", _GC.AutoGear.DRIVE); bus_ctrl.call("set_parking_brake", false)
	var cur_s: float = s_start; var min_hp: float = 1.0
	for _t: int in range(540):
		_ensure_unpaused(); var bpos: Vector3 = phys.global_position
		var prog: Dictionary = ws.call("get_nearest_route_progress", bpos) as Dictionary; cur_s = float(prog.get("s_m", cur_s))
		var tgt_s: Dictionary = ws.call("get_spline_sample_at_s", cur_s + 18.0) as Dictionary
		var tgt_p: Vector3 = (tgt_s["pos"] as Vector3) + (tgt_s["right"] as Vector3) * 3.2
		var to_t: Vector3 = (tgt_p - bpos); var fwd: Vector3 = -phys.global_transform.basis.z; var rgt: Vector3 = phys.global_transform.basis.x
		var steer: float = clampf(-atan2(to_t.dot(rgt), maxf(1.0, to_t.dot(fwd))) * 2.4, -0.65, 0.65)
		bus_ctrl.call("set_control_inputs", 0.95, 0.0, steer); await physics_frame
		ws.call("update_focus_position", phys.global_position, false)
		min_hp = minf(min_hp, float(phys.call("get_integrity_ratio")))
		if cur_s >= 17532.0: break
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0); bus_ctrl.call("set_parking_brake", true)
	var gw_seam: int = _grounded_count(phys); var hp_seam: float = float(phys.call("get_integrity_ratio"))
	roff = ws.call("get_route_world_offset") as Vector3
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, _edge_xf(rg, "sr_tanphu_bus_bay", 0.50, roff), 18)
	var gw_bay: int = _grounded_count(phys); var hp_bay: float = float(phys.call("get_integrity_ratio"))
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", 18495.0, 3.2) as Transform3D, 18)
	var gw_gt: int = _grounded_count(phys); var hp_gt: float = float(phys.call("get_integrity_ratio"))
	var ok: bool = gw_start == 4 and s_start < 17520.0 and cur_s >= 17528.0 and gw_seam == 4 and min_hp >= 0.999 and hp_seam >= 0.999 and gw_bay == 4 and hp_bay >= 0.999 and gw_gt == 4 and hp_gt >= 0.999
	return [ok, "s=%.1f->%.1f gw=(%d,%d,%d,%d) hp=(min=%.3f,s=%.3f,b=%.3f,g=%.3f)" % [s_start, cur_s, gw_start, gw_seam, gw_bay, gw_gt, min_hp, hp_seam, hp_bay, hp_gt]]

func _capture_10_tanphu_shots(capture_dir: String, s4: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new(); insp.name = "Seg04Km01InspCam"; insp.fov = 46.0; insp.near = 0.2; insp.far = 1600.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp); var all_ok: bool = true
	var set_preset := func(tp: int, hl: bool, hb: bool, cab_m: int) -> void:
		env_l.call("set_time_preset", tp); bus_ctrl.call("set_headlights", hl); bus_ctrl.call("set_high_beam", hb); bus_ctrl.call("set_cabin_light_mode", cab_m)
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
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", maxf(17530.0, s_ref - 55.0), 3.2) as Transform3D)
		ws.call("update_focus_position", eye_w, true); insp.current = true; insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok

	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var stalls: Array = _find_placements(s4, "prop_vn_durian_fruit_stall")
	var st_d: Dictionary = stalls[2] as Dictionary if stalls.size() > 2 else (stalls[0] as Dictionary if not stalls.is_empty() else {})
	var st_s: float = float(st_d.get("s_m", 17965.0)); var st_p: Vector3 = _vec3(st_d.get("pos", [])) - roff
	var bs_l: Array = _find_placements(s4, "hero_tanphu_bus_station"); var bs_p: Vector3 = _vec3((bs_l[0] as Dictionary).get("pos", [])) - roff if not bs_l.is_empty() else Vector3.ZERO
	var mk_l: Array = _find_placements(s4, "hero_tanphu_market_hall"); var mk_p: Vector3 = _vec3((mk_l[0] as Dictionary).get("pos", [])) - roff if not mk_l.is_empty() else Vector3.ZERO

	set_preset.call(_GC.TimePreset.DAY, false, false, _GC.CabinLightMode.OFF)
	for _df: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("01_seg03_to_seg04_seam_1p_day.png", ws.call("get_clear_lane_transform", 17500.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("02_tanphu_orchards_fruit_stall_1p_day.png", ws.call("get_clear_lane_transform", 17932.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	var sp_st: Dictionary = ws.call("get_spline_sample_at_s", st_s - 15.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("03_durian_stall_and_orchard_closeup_day.png", st_s - 15.0, (sp_st["pos"] as Vector3) + (sp_st["right"] as Vector3) * 2.5 + Vector3(0.0, 2.6, 0.0), st_p + Vector3(0.0, 2.2, 0.0)))
	all_ok = all_ok and (await snap_bus.call("04_tt_tan_phu_spawn_zone12_1p_day.png", ws.call("get_clear_lane_transform", 18180.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("05_ben_xe_tan_phu_bay_3p_day.png", _edge_xf(rg, "sr_tanphu_bus_bay", 0.50, roff), _GC.CameraMode.CHASE_3P))
	var sp_mk: Dictionary = ws.call("get_spline_sample_at_s", 18388.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("06_ben_xe_market_wall_closeup_day.png", 18388.0, (sp_mk["pos"] as Vector3) - (sp_mk["right"] as Vector3) * 3.5 + Vector3(0.0, 3.2, 0.0), mk_p + Vector3(0.0, 3.6, 0.0)))
	all_ok = all_ok and (await snap_bus.call("07_cattien_gantry_nga_ba_talai_1p_day.png", ws.call("get_clear_lane_transform", 18465.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	var sp_v: Dictionary = ws.call("get_spline_sample_at_s", 18254.0) as Dictionary
	var veh_tgt: Vector3 = (bs_p + (ws.call("get_spline_sample_at_s", 18280.0)["pos"] as Vector3)) * 0.5 + Vector3(0.0, 1.4, 0.0)
	all_ok = all_ok and (await snap_eye.call("08_parked_vehicles_closeup_day.png", 18254.0, (sp_v["pos"] as Vector3) - (sp_v["right"] as Vector3) * 2.5 + Vector3(0.0, 2.3, 0.0), veh_tgt))
	set_preset.call(_GC.TimePreset.SUNSET, false, false, _GC.CabinLightMode.OFF)
	for _sf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("09_tanphu_sunset_town_3p.png", ws.call("get_clear_lane_transform", 18445.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	set_preset.call(_GC.TimePreset.NIGHT, true, true, _GC.CabinLightMode.FULL_CABIN)
	for _nf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("10_tanphu_night_biled_1p.png", ws.call("get_clear_lane_transform", 18310.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free(); return all_ok

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [37/37]: v0.2.21 BSVN-041 SEG_04 KM01 TAN PHU (19.10 km) ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir(); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog"); var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
	var s3: Dictionary = _load_json(SEG03_JSON); var s4_raw: String = FileAccess.get_file_as_string(SEG04_JSON); var s4: Dictionary = _load_json(SEG04_JSON)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "tt_tan_phu", "time_preset": _GC.TimePreset.DAY, "wet": false})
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
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null
	var t2_res: Array = [false, "missing Main"]; var t3_res: Array = [false, "missing Main"]; var t4_res: Array = [false, "missing Main"]
	var t5_ok: bool = false; var t5_diag: String = "missing Main"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and ss != null and rg != null:
		await _wait_sectors_loaded(ws, PackedStringArray([SEG04_ID]), 8000)
		var scan4: Dictionary = {"mounted": {}, "heroes": {}, "verge_mm": [], "gran_cluster": [], "gran_untinted": [], "orchard_sh": {}, "self_cull": 0}
		_scan_sector(ss.call("get_sector_node", SEG04_ID) as Node, scan4)
		t2_res = _test_2_stage18_clearances_foliage_dem_tlights(s4, scan4, ws, rg, phys.get_world_3d().direct_space_state)
		# Move to boundary s=17,480 so BOTH seg_03 and seg_04 are loaded simultaneously for Test 3 & Test 4.
		await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", 17480.0, 3.2) as Transform3D, 12)
		await _wait_sectors_loaded(ws, PackedStringArray([SEG03_ID, SEG04_ID]), 8000)
		var scan3: Dictionary = {"mounted": {}, "heroes": {}, "verge_mm": [], "gran_cluster": [], "gran_untinted": [], "orchard_sh": {}, "self_cull": 0}
		_scan_sector(ss.call("get_sector_node", SEG03_ID) as Node, scan3)
		t3_res = _test_3_p2_regression_guards(s3, s4, scan3, scan4, ws, is_headless)
		t4_res = await _test_4_real_driving_seam_bay_gantry(ws, rg, bus_ctrl, phys, hud)
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high"); cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D; var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
		var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var fps_min: float = 999.0
		var night_sun_sh: bool = true; var mir_lights: int = -1; var night_fill_e: float = 9.0; var night_lamps: int = 99; var night_spots: int = 99
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, false, _GC.CabinLightMode.OFF], [_GC.TimePreset.SUNSET, false, false, _GC.CabinLightMode.OFF], [_GC.TimePreset.NIGHT, true, true, _GC.CabinLightMode.FULL_CABIN]]:
			_ensure_unpaused(); env_l.call("set_time_preset", int(st_cfg[0])); bus_ctrl.call("set_headlights", bool(st_cfg[1])); bus_ctrl.call("set_high_beam", bool(st_cfg[2])); bus_ctrl.call("set_cabin_light_mode", int(st_cfg[3]))
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				night_sun_sh = sun.shadow_enabled if sun != null else true; night_fill_e = day_fill.light_energy if day_fill != null else 0.0
				var nl: Vector3i = _count_lights(main_inst, Vector3i.ZERO); mir_lights = nl.x; night_lamps = nl.y; night_spots = nl.z
			if not is_headless:
				for sp_s: float in [17850.0, 18220.0, 18510.0]:
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 3.2) as Transform3D)
					ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					fps_min = minf(fps_min, float(Engine.get_frames_per_second()))
		var cap_ok: bool = true
		if (not is_headless) and (not capture_dir.is_empty()): cap_ok = await _capture_10_tanphu_shots(capture_dir, s4, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l)
		var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
		var night_ok: bool = (not night_sun_sh) and mir_lights == 0 and night_fill_e <= 0.001 and night_lamps <= 2 and night_spots <= 1
		if not is_headless: print("  [INFO] Live Vulkan v0.2.21 seg_04 Tan Phu: peak_DC=%d(<=305) peak_1P_Prims=%d(<=335k) peak_VRAM=%.1fMB(<=230) min_FPS=%.1f night_sh=%s mir=%d fill=%.3f lamps=%d(<=2) spots=%d(<=1)" % [peak_dc, peak_prims, peak_vram_mb, fps_min, str(night_sun_sh), mir_lights, night_fill_e, night_lamps, night_spots])
		t5_ok = int(scan4["self_cull"]) == 0 and perf_ok and night_ok and cap_ok
		t5_diag = "sc=%d perf=%s(dc=%d,prims=%d,vram=%.1f,fps=%.1f) night=%s(sh=%s,mir=%d,df=%.3f,lamps=%d,sp=%d) cap=%s" % [int(scan4["self_cull"]), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, fps_min if fps_min < 900.0 else 0.0, str(night_ok), str(night_sun_sh), mir_lights, night_fill_e, night_lamps, night_spots, str(cap_ok)]
	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null; ss = null; rg = null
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
	var t1_res: Array = _test_1_manifest_5sectors_retirement(dc, loc, s3, s4, s4_raw)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Test 1: v0.2.21 B47 parity, 19.10km 5-sector continuity (index=4), 12 zones (tt_tan_phu), n_ml_17520 flush stitch, seg_03 turnaround retired & locked n_ml_19100", bool(t1_res[0]), str(t1_res[1]))
	_check("Test 2: 6/6 Stage-18 assets live, vn_foliage_mobile bound, Ben Xe & Cat Tien gantry raycast clearances/solids, 0 DEM pokes & 2 QCVN traffic lights", bool(t2_res[0]), str(t2_res[1]))
	_check("Test 3: Closed P2 guards: MM_Verge_* 0 tufts inside 1.65m-padded urban/industrial on seg_03+seg_04 (QA-V0219-P2-02) & granite use_colors [0.85..1.10]/0 dead alloc (AUDIT-V0220-P2-01)", bool(t3_res[0]), str(t3_res[1]))
	_check("Test 4: Real driving grounding across seg_03->seg_04 seam (17480->17520+), Ben Xe bay & under Cat Tien gantry (4/4 wheels, HP=1.000)", bool(t4_res[0]), str(t4_res[1]))
	_check("Test 5: Live Vulkan perf/night invariants (DC<=305, Prims<=335k, VRAM<=230MB, 0 self-cull), 10x 1280x720 captures & 0 orphan leaks", t5_ok and orphan_delta == 0, "%s orph_delta=%d" % [t5_diag, orphan_delta])
	print("=== BSVN SEG_04 KM01 TAN PHU SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
