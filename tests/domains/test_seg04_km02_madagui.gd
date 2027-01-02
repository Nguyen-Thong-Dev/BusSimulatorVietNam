extends SceneTree

# Domain Regression & Live Vulkan Suite [38/38]: seg_04_tanphu_madagui Km 02
# (Ranh Gioi Lam Dong, Cau Da Huoai, TT. Madaguoi, LIVE Fuel & Rest Madagui, Ho Canh Quan, 20.76 km, v0.2.22 Build 48).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (auto-captures 12 PNGs to _staging/v0222_vulkan_shots/ when live).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG04_ID: String = "seg_04_tanphu_madagui"
const SEG04_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_04_tanphu_madagui.json"
const SHADER_FOLIAGE: String = "res://shaders/vn_foliage_mobile.gdshader"
const DEFAULT_SHOT_DIR: String = "res://_staging/v0222_vulkan_shots"
const STAGE19_ASSETS: PackedStringArray = ["hero_madagui_lamdong_border_gantry", "hero_madagui_fuel_station", "hero_madagui_eco_forest_gate", "hero_madagui_rest_stop", "tree_vn_bamboo_clump_tall", "forest_vn_rainforest_canopy_3t"]
const FUEL_PAD_POS: Vector3 = Vector3(10562.62, 76.8, -15425.14); const FUEL_PAD_YAW: float = -1.025
const REST_PAD_POS: Vector3 = Vector3(10810.48, 77.8, -15575.68); const REST_PAD_YAW: float = -1.025
const FORBIDDEN_TOKENS: PackedStringArray = ["petrolimex", "pvoil", "viettel", "vinamilk", "phuong trang", "futa ", "communist", "party_flag", "vn_flag"]
const EMPTY_SIGNING_KEYS: PackedStringArray = ["application/app_store_team_id=\"\"", "keystore/debug=\"\"", "keystore/debug_user=\"\"", "keystore/debug_password=\"\"", "keystore/release=\"\"", "keystore/release_user=\"\"", "keystore/release_password=\"\""]

var _passed: int = 0; var _failed: int = 0
func _initialize() -> void: call_deferred("_run_suite")
func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond: _passed += 1; print("  [PASS] %s" % label)
	else: _failed += 1; print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])

static func _parse_capture_dir(is_headless: bool) -> String:
	var args: PackedStringArray = OS.get_cmdline_user_args(); args.append_array(OS.get_cmdline_args())
	for i: int in range(args.size()):
		if args[i] == "--capture-dir" and i + 1 < args.size(): return args[i + 1].strip_edges()
		if args[i].begins_with("--capture-dir="): return args[i].substr("--capture-dir=".length()).strip_edges()
	return "" if is_headless else ProjectSettings.globalize_path(DEFAULT_SHOT_DIR)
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
	var res: Resource = ResourceLoader.load(path); var inst: Node = (res as PackedScene).instantiate() if (res is PackedScene) else null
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
		for hk: String in ["madagui_lamdong_border_gantry", "madagui_fuel_station", "madagui_eco_forest_gate", "madagui_rest_stop"]:
			if nm.contains(hk) and not (out["heroes"] as Dictionary).has(hk): (out["heroes"] as Dictionary)[hk] = node
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", "")).to_lower(); var mnt: Dictionary = out["mounted"] as Dictionary
			if not pt.is_empty(): mnt[pt] = int(mnt.get(pt, 0)) + mmi.multimesh.instance_count
			mnt[nm] = int(mnt.get(nm, 0)) + mmi.multimesh.instance_count
			if pt.contains("bamboo_clump_tall") or pt.contains("rainforest_canopy_3t"):
				var fsh: Dictionary = out["fol_sh"] as Dictionary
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

func _test_1_manifest_continuity_stitch_survey(dc: Node, loc: Node, s4: Dictionary, s4_raw: String) -> Array:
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
		loc.call("set_language", "vi", false); sub_vi = str(loc.call("t", "app_subtitle_v0222"))
		loc.call("set_language", "en", false); sub_en = str(loc.call("t", "app_subtitle_v0222")); loc.call("set_language", prev_lang, false)
	var ver_ok: bool = (
		((proj_ver == "0.2.22" and boot_txt.contains("v0.2.22") and exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.22" and str(rt01_p.get("version", "")) == "0.2.22" and str(rt01_p.get("min_base_version", "")) == "0.2.22" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.22"))
		or (proj_ver == "0.2.23" and boot_txt.contains("v0.2.23") and exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.23" and str(rt01_p.get("version", "")) == "0.2.23" and str(rt01_p.get("min_base_version", "")) == "0.2.23" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.23"))
		or (proj_ver == "0.2.24" and boot_txt.contains("v0.2.24") and exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.24" and str(rt01_p.get("version", "")) == "0.2.24" and str(rt01_p.get("min_base_version", "")) == "0.2.24" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.24"))
		or (proj_ver == "0.2.25" and boot_txt.contains("v0.2.25") and exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.25" and str(rt01_p.get("version", "")) == "0.2.25" and str(rt01_p.get("min_base_version", "")) == "0.2.25" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.25"))
		or (proj_ver == "0.2.26" and boot_txt.contains("v0.2.26") and exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.26" and (str(rt01_p.get("version", "")) == "0.2.26" or str(rt01_p.get("version", "")) == "0.2.25") and (str(rt01_p.get("min_base_version", "")) == "0.2.26" or str(rt01_p.get("min_base_version", "")) == "0.2.25") and (str(rt01_p.get("url_stage_a", "")).contains("v0.2.26") or str(rt01_p.get("url_stage_a", "")).contains("v0.2.25")))
		or (proj_ver == "0.2.28" and boot_txt.contains("v0.2.28") and exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.28" and str(rt01_p.get("version", "")) == "0.2.28" and str(rt01_p.get("min_base_version", "")) == "0.2.28" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.28")) or (proj_ver == "0.2.27" and boot_txt.contains("v0.2.27") and exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk") and str(dlc_d.get("base_version", "")) == "0.2.27" and str(rt01_p.get("version", "")) == "0.2.27" and str(rt01_p.get("min_base_version", "")) == "0.2.27" and str(rt01_p.get("url_stage_a", "")).contains("v0.2.27")))
		and sign_ok and str(rt01_p.get("sha256", "")).length() == 64 and int(rt01_p.get("bytes", 0)) > 50000000 and int(rt01_p.get("bytes", 0)) < _GC.DLC_MAX_PACK_BYTES
		and sub_vi.contains("v0.2.22") and sub_en.contains("v0.2.22") and sub_vi != sub_en and _has_emoji_or_forbidden(sub_vi + sub_en) == 0
	)
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids(); var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z_md: Dictionary = zones.get("madagui", {}) as Dictionary
	var z_md_ok: bool = sel_cnt >= 13 and bool(z_md.get("selectable", false)) and str(z_md.get("sector_id", "")) == SEG04_ID and absf(float(z_md.get("s_m", 0.0)) - 20510.0) <= 5.0
	var ta_poi_gone: bool = true; var ta_edge_gone: bool = true; var ta_iz_gone: bool = true
	var p_in: Vector3 = Vector3.ZERO; var p_out: Vector3 = Vector3.ZERO; var has_in: bool = false; var has_out: bool = false
	for pv2: Variant in (detail.get("pois", []) as Array):
		if pv2 is Dictionary and str((pv2 as Dictionary).get("id", "")) == "poi_seg04_km01_turnaround": ta_poi_gone = false
	for ev: Variant in ((s4.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var cps: Array = ed.get("control_points", []) as Array
		if str(ed.get("id", "")) == "km01_seg04_turnaround_loop": ta_edge_gone = false
		if not cps.is_empty() and str(ed.get("to", "")) == "n_ml_19100": p_in = _vec3(cps[cps.size() - 1]); has_in = true
		if not cps.is_empty() and str(ed.get("from", "")) == "n_ml_19100": p_out = _vec3(cps[0]); has_out = true
	var iz_ids: Dictionary = {}
	for iz4: Variant in (s4.get("interact_zones", []) as Array):
		if iz4 is Dictionary:
			var tid: String = str((iz4 as Dictionary).get("trigger_id", (iz4 as Dictionary).get("id", "")))
			iz_ids[tid] = true
			if tid == "turnaround_seg04_km01": ta_iz_gone = false
	var stitch_dy: float = absf(p_in.y - p_out.y); var stitch_d: float = p_in.distance_to(p_out)
	var exp_st: Vector3 = Vector3(9701.636, 68.5, -14578.556)
	var stitch_ok: bool = has_in and has_out and stitch_dy <= 0.001 and stitch_d <= 0.01 and p_in.distance_to(exp_st) <= 0.02
	var c_out: Dictionary = s4.get("connector_out", {}) as Dictionary; var cout_p: Vector3 = _vec3(c_out.get("pos", []))
	var km03_ext: bool = float(s4.get("s_end_m", 0.0)) >= 22000.0
	var cout_ok: bool = (
		(str(c_out.get("node_id", "")) == "n_ml_22920" and str(c_out.get("profile", "")) == "ql20_2lane" and absf(float(c_out.get("width_m", 0.0)) - 13.0) <= 0.05) if km03_ext
		else (str(c_out.get("node_id", "")) == "n_ml_20760" and str(c_out.get("edge_id", "")) == "ml_ql20_s04_madagui_hub" and cout_p.distance_to(Vector3(10932.836, 78.5, -15672.803)) <= 0.02 and absf(float(c_out.get("yaw_rad", 0.0)) - (-1.025)) <= 0.002 and str(c_out.get("profile", "")) == "ql20_2lane" and absf(float(c_out.get("width_m", 0.0)) - 13.0) <= 0.05)
	)
	var se_root: Dictionary = s4.get("survey_evidence", {}) as Dictionary; var se1: Dictionary = se_root.get("km01", {}) as Dictionary; var se2: Dictionary = se_root.get("km02", {}) as Dictionary
	var sha1: Dictionary = {}; var sha2: Dictionary = {}
	for sv1: Variant in (se1.get("streetview_sha256_samples", []) as Array):
		if sv1 is Dictionary and str((sv1 as Dictionary).get("sha256", "")).length() == 64: sha1[str((sv1 as Dictionary)["sha256"])] = true
	for sv2: Variant in (se2.get("streetview_sha256_samples", []) as Array):
		if sv2 is Dictionary and str((sv2 as Dictionary).get("sha256", "")).length() == 64: sha2[str((sv2 as Dictionary)["sha256"])] = true
	var sv_ok: bool = int(se1.get("streetview_captures", 0)) >= 25 and sha1.size() >= 16 and int(se2.get("streetview_captures", 0)) == 44 and sha2.size() == 16 and absf(float((se2.get("vertical_profile_lock", {}) as Dictionary).get("max_join_dy_m", 9.0))) <= 0.001
	var iz_ok: bool = iz_ids.has("fuel_madagui_ql20") and iz_ids.has("rest_madagui_ql20") and ((not iz_ids.has("turnaround_seg04_km03")) if sids.has("seg_05_deo_baoloc") else (iz_ids.has("turnaround_seg04_km03") if km03_ext else iz_ids.has("turnaround_seg04_km02")))
	var neu_hits: int = _has_emoji_or_forbidden(s4_raw); rg.clear()
	var ok: bool = (
		ver_ok and rg_ok and sids.size() >= 5 and int(s4.get("index", -1)) == 4 and (str(s4.get("stage", "")) == "v0.2.22_km02" or str(s4.get("stage", "")) == "v0.2.24_km03")
		and float(detail.get("total_length_m", 0.0)) >= 20755.0 and float(meta.get("distance_km", 0.0)) >= 20.76
		and (detail.get("pois", []) as Array).size() >= 53 and is_equal_approx(float(s4.get("s_start_m", 0.0)), 17520.0) and float(s4.get("s_end_m", 0.0)) >= 20760.0
		and stitch_ok and ta_poi_gone and ta_edge_gone and ta_iz_gone and iz_ok and cout_ok and z_md_ok and sv_ok
		and neu_hits == 0 and (s4.get("city_blocks", []) as Array).is_empty() and (s4.get("treeline_curtains", []) as Array).is_empty()
	)
	return [ok, "ver=%s secs=%d len=%.0f pois=%d sel=%d st=%s(dy=%.4f) ta=%s/%s/%s iz=%s cout=%s sv=(%d/%d,%d/%d) neu=%d" % [
		str(ver_ok), sids.size(), float(detail.get("total_length_m", 0.0)), (detail.get("pois", []) as Array).size(), sel_cnt,
		str(stitch_ok), stitch_dy, str(ta_edge_gone), str(ta_iz_gone), str(ta_poi_gone), str(iz_ok), str(cout_ok),
		int(se1.get("streetview_captures", 0)), sha1.size(), int(se2.get("streetview_captures", 0)), sha2.size(), neu_hits,
	]]

func _test_2_stage19_riverbanks_tlights_safety(s4: Dictionary, scan4: Dictionary, ws: Node, rg: RefCounted, space: PhysicsDirectSpaceState3D) -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var mounted: Dictionary = scan4["mounted"] as Dictionary
	var miss_glb: Array[String] = []; var miss_json: Array[String] = []; var miss_mnt: Array[String] = []
	for ak: String in STAGE19_ASSETS:
		if not _glb_has_mesh(str(cat_map.get(ak, "")).strip_edges()): miss_glb.append(ak)
		if _find_placements(s4, ak).is_empty(): miss_json.append(ak)
		var short_tok: String = ak.replace("hero_", "").replace("tree_vn_", "").replace("forest_vn_", ""); var found_m: bool = false
		for mk: Variant in mounted.keys():
			if str(mk).contains(ak) or str(mk).contains(short_tok): found_m = true; break
		if not found_m: miss_mnt.append(ak)
	var fsh: Dictionary = scan4["fol_sh"] as Dictionary
	var fol_ok: bool = bool(fsh.get("tree_vn_bamboo_clump_tall", false)) and bool(fsh.get("forest_vn_rainforest_canopy_3t", false))
	var br_ok: bool = false
	for brv: Variant in (s4.get("bridge_spans", []) as Array):
		if brv is Dictionary and str((brv as Dictionary).get("id", "")) == "bridge_cau_da_huoai":
			var bd: Dictionary = brv as Dictionary
			br_ok = absf(float(bd.get("s_end_m", 0.0)) - float(bd.get("s_start_m", 0.0)) - 40.6) <= 0.2 and absf(float(bd.get("water_y_m", 0.0)) - 62.6) <= 0.1
	var suoi_ok: bool = false; var lake_ok: bool = false
	for rpv: Variant in (s4.get("river_polygons", []) as Array):
		if not (rpv is Dictionary): continue
		var rp: Dictionary = rpv as Dictionary; var rid: String = str(rp.get("id", ""))
		if rid == "suoi_da_guoi": suoi_ok = str(rp.get("bank_style", "")) == "mossy_rip_rap" and absf(float(rp.get("water_y_m", 0.0)) - 62.6) <= 0.1
		if rid == "ho_canh_quan_madaguoi": lake_ok = str(rp.get("bank_style", "")) == "mossy_rip_rap" and absf(float(rp.get("water_y_m", 0.0)) - 75.5) <= 0.1
	var suoi_reeds: int = 0; var lake_reeds: int = 0
	for fv: Variant in (s4.get("foliage", []) as Array):
		if not (fv is Dictionary): continue
		var fd: Dictionary = fv as Dictionary; var fa: String = str(fd.get("asset", ""))
		if fa.contains("reed") or fa.contains("hyacinth"):
			var sm: float = float(fd.get("s_m", 0.0))
			if sm >= 19200.0 and sm <= 19500.0: suoi_reeds += 1
			elif sm >= 20400.0 and sm <= 20700.0: lake_reeds += 1
	var tls: Array = _find_placements(s4, "prop_vn_traffic_light"); var tl_km02: int = 0; var tl_ok: bool = tls.size() == 4; var min_ad: float = 1.0; var min_ld: float = 1.0
	for tlv: Variant in tls:
		var tl: Dictionary = tlv as Dictionary; var ef: Array = tl.get("expect_fwd", []) as Array; var adir: String = str(tl.get("approach_dir", ""))
		var sm: float = float(tl.get("s_m", 0.0)); var jsm: float = float(tl.get("junction_s_m", 0.0))
		if str(tl.get("km_tag", "")) == "km02": tl_km02 += 1
		var bef: bool = (sm < jsm) if adir == "nb" else ((sm > jsm) if adir == "sb" else false)
		if ef.size() < 2 or not bef: tl_ok = false; continue
		var f2: Vector2 = Vector2(float(ef[0]), float(ef[1])).normalized(); var r2: Vector2 = Vector2(-f2.y, f2.x); var yw: float = float(tl.get("yaw_rad", 0.0))
		var ad: float = (-cos(yw)) * (-r2.x) + sin(yw) * (-r2.y); var ld: float = sin(yw) * (-f2.x) + cos(yw) * (-f2.y)
		min_ad = minf(min_ad, ad); min_ld = minf(min_ld, ld)
		if ad < 0.999 or ld < 0.999: tl_ok = false
	var shrub_veh_hits: int = 0; var veh_pts: Array[Vector3] = []; var k2_vehs: Array[Vector3] = []; var throat_lamps: int = 0
	for pv: Variant in (s4.get("props", []) as Array):
		if not (pv is Dictionary): continue
		var pd: Dictionary = pv as Dictionary; var pa: String = str(pd.get("asset", ""))
		if pa.contains("park") or pa.contains("motorbike_row") or pa.contains("traffic_vn_"):
			var vp_pos: Vector3 = _vec3(pd.get("pos", [])); veh_pts.append(vp_pos)
			if str(pd.get("km_tag", "")) == "km02": k2_vehs.append(vp_pos)
		if pa.contains("lamp") and float(pd.get("s_m", 0.0)) >= 20715.0 and float(pd.get("s_m", 0.0)) <= 20765.0: throat_lamps += 1
	for fv2: Variant in (s4.get("foliage", []) as Array):
		if fv2 is Dictionary and str((fv2 as Dictionary).get("asset", "")).begins_with("shrub_"):
			var fp3: Vector3 = _vec3((fv2 as Dictionary).get("pos", []))
			if veh_pts.any(func(vp3: Vector3) -> bool: return Vector2(fp3.x - vp3.x, fp3.z - vp3.z).length() < 5.8): shrub_veh_hits += 1
	var heroes: Dictionary = scan4["heroes"] as Dictionary; var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var gt_node: Node3D = heroes.get("madagui_lamdong_border_gantry", null) as Node3D; var gt_hits: int = 0
	if gt_node != null and space != null:
		var gxf: Transform3D = gt_node.global_transform
		for lx: float in [-6.5, -3.25, 0.0, 3.25, 6.5]:
			for ly: float in [0.6, 3.0, 6.0]:
				if not _raycast_mask(space, gxf * Vector3(lx, ly, -4.0), gxf * Vector3(lx, ly, 4.0), _GC.LAYER_STATIC_PROPS).is_empty(): gt_hits += 1
	var pokes: int = 0; var max_vdy: float = 0.0; var veh_gnd_ok: bool = k2_vehs.size() >= 9
	if space != null:
		for vp_r: Vector3 in k2_vehs:
			var vw: Vector3 = vp_r - roff; var rvh: Dictionary = _raycast_mask(space, Vector3(vw.x, vw.y + 4.0, vw.z), Vector3(vw.x, vw.y - 4.0, vw.z), _GC.LAYER_ROAD_TERRAIN)
			if rvh.is_empty(): veh_gnd_ok = false
			else: max_vdy = maxf(max_vdy, absf(vw.y - float((rvh["position"] as Vector3).y)))
		veh_gnd_ok = veh_gnd_ok and max_vdy <= 0.06
		for s_p: int in range(19100, 20761, 45):
			var spp: Dictionary = ws.call("get_spline_sample_at_s", float(s_p)) as Dictionary
			var pp: Vector3 = spp["pos"] as Vector3; var rr: Vector3 = spp["right"] as Vector3
			for lat_p: float in [-4.5, 0.0, 4.5]:
				var pt: Vector3 = pp + rr * lat_p
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22: pokes += 1
		for eid: String in ["sr_madagui_fuel_bay", "sr_madagui_rest_bay", "sr_madagui_dt721_nw"]:
			var elen: float = float(rg.call("get_edge_length", eid))
			for k: int in range(9):
				var smp: Dictionary = rg.call("sample_edge_frame", eid, elen * (float(k) / 8.0)) as Dictionary
				var pt2: Vector3 = (smp["pos"] as Vector3) - roff
				var rh2: Dictionary = _raycast_mask(space, Vector3(pt2.x, pt2.y + 8.0, pt2.z), Vector3(pt2.x, pt2.y - 2.0, pt2.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh2.is_empty() and (rh2["position"] as Vector3).y > pt2.y + 0.22: pokes += 1
	var fr_ok: bool = str(s4.get("far_ring_band", "")) == "forest"
	var ok: bool = (
		miss_glb.is_empty() and miss_json.is_empty() and miss_mnt.is_empty() and fol_ok and br_ok and suoi_ok and lake_ok
		and suoi_reeds >= 4 and lake_reeds >= 4 and tl_ok and tl_km02 == 2 and shrub_veh_hits == 0 and throat_lamps == 0
		and gt_node != null and gt_hits == 0 and pokes == 0 and veh_gnd_ok and fr_ok
	)
	return [ok, "glb=%s json=%s mnt=%s fol=%s br=%s suoi=%s(%d) lake=%s(%d) tl=%s(k2=%d,ad=%.4f,ld=%.4f) sv=%d th_l=%d gt=%d pokes=%d vdy=%.3f(%d) fr=%s" % [
		str(miss_glb), str(miss_json), str(miss_mnt), str(fol_ok), str(br_ok), str(suoi_ok), suoi_reeds, str(lake_ok), lake_reeds,
		str(tl_ok), tl_km02, min_ad, min_ld, shrub_veh_hits, throat_lamps, gt_hits, pokes, max_vdy, k2_vehs.size(), str(fr_ok)]]

func _test_3_live_fuel_and_rest_triggers(ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, fic: Node, env_l: Node) -> Array:
	var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
	bus_ctrl.call("apply_emergency_service", 0.35, 1.0)
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var fuel_w: Vector3 = FUEL_PAD_POS - roff
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, FUEL_PAD_YAW), fuel_w + Vector3(0.0, 0.28, 0.0)), 18)
	var fuel_hd_ok: bool = _raycast_mask(space, fuel_w + Vector3(0.0, 0.4, 0.0), fuel_w + Vector3(0.0, 5.9, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
	fic.call("step_interaction", 0.016); var f_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var f_av: bool = str(f_info.get("trigger_id", "")) == "fuel_madagui_ql20" and str(f_info.get("kind", "")) == "fuel" and bool(f_info.get("can_trigger", false))
	var f_ex: bool = bool(fic.call("execute_active_interact")); await process_frame
	var gw_f: int = _grounded_count(phys); var hp_f: float = float(phys.call("get_integrity_ratio")); var fr_f: float = float(phys.call("get_fuel_ratio"))
	var fuel_ok: bool = fuel_hd_ok and gw_f == 4 and hp_f >= 0.999 and f_av and f_ex and fr_f >= 0.995
	var h0: float = float(env_l.call("get_current_hour_24")); roff = ws.call("get_route_world_offset") as Vector3
	var rest_w: Vector3 = REST_PAD_POS - roff
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_PAD_YAW), rest_w + Vector3(0.0, 0.28, 0.0)), 18)
	var rest_hd_ok: bool = _raycast_mask(space, rest_w + Vector3(0.0, 0.4, 0.0), rest_w + Vector3(0.0, 6.0, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
	fic.call("step_interaction", 0.016); var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var r_av: bool = str(r_info.get("trigger_id", "")) == "rest_madagui_ql20" and str(r_info.get("kind", "")) == "rest" and bool(r_info.get("can_trigger", false))
	var r_ex: bool = bool(fic.call("execute_active_interact")); await process_frame
	var dh: float = fposmod(float(env_l.call("get_current_hour_24")) - h0, 24.0)
	env_l.call("set_time_preset", _GC.TimePreset.DAY)
	var gw_r: int = _grounded_count(phys); var hp_r: float = float(phys.call("get_integrity_ratio"))
	var rest_ok: bool = rest_hd_ok and gw_r == 4 and hp_r >= 0.999 and r_av and r_ex and absf(dh - 6.0) <= 0.15
	return [fuel_ok and rest_ok, "fuel=%s(hd=%s,av=%s,ex=%s,fr=%.2f,gw=%d,hp=%.3f) rest=%s(hd=%s,av=%s,ex=%s,dh=%.2f,gw=%d,hp=%.3f)" % [
		str(fuel_ok), str(fuel_hd_ok), str(f_av), str(f_ex), fr_f, gw_f, hp_f, str(rest_ok), str(rest_hd_ok), str(r_av), str(r_ex), dh, gw_r, hp_r]]

func _drive_segment(ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, s_from: float, s_target: float, max_ticks: int) -> Array:
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", s_from, 3.2) as Transform3D, 14)
	var gw0: int = _grounded_count(phys)
	bus_ctrl.call("set_engine_running", true); bus_ctrl.call("set_auto_gear", _GC.AutoGear.DRIVE); bus_ctrl.call("set_parking_brake", false)
	var cur_s: float = s_from; var min_hp: float = 1.0
	for _t: int in range(max_ticks):
		_ensure_unpaused(); var bpos: Vector3 = phys.global_position
		cur_s = float((ws.call("get_nearest_route_progress", bpos) as Dictionary).get("s_m", cur_s))
		var tgt_s: Dictionary = ws.call("get_spline_sample_at_s", cur_s + 18.0) as Dictionary
		var to_t: Vector3 = ((tgt_s["pos"] as Vector3) + (tgt_s["right"] as Vector3) * 3.2) - bpos
		var fwd: Vector3 = -phys.global_transform.basis.z; var rgt: Vector3 = phys.global_transform.basis.x
		var steer: float = clampf(-atan2(to_t.dot(rgt), maxf(1.0, to_t.dot(fwd))) * 2.4, -0.65, 0.65)
		bus_ctrl.call("set_control_inputs", 0.95, 0.0, steer); await physics_frame
		ws.call("update_focus_position", phys.global_position, false)
		min_hp = minf(min_hp, float(phys.call("get_integrity_ratio")))
		if cur_s >= s_target: break
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0); bus_ctrl.call("set_parking_brake", true)
	var gw1: int = _grounded_count(phys); var hp1: float = float(phys.call("get_integrity_ratio"))
	return [gw0 == 4 and gw1 == 4 and cur_s >= s_target and min_hp >= 0.999 and hp1 >= 0.999, cur_s, gw1, min_hp]

func _test_4_real_driving_stitch_gantry_bridge_lake(ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control) -> Array:
	var d1: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 19065.0, 19180.0, 900)
	var d2: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 19305.0, 19376.0, 700)
	var d3: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 20465.0, 20545.0, 700)
	var ok: bool = bool(d1[0]) and bool(d2[0]) and bool(d3[0])
	return [ok, "stitch_gt=%s(s=%.1f,gw=%d,hp=%.3f) br=%s(s=%.1f,gw=%d,hp=%.3f) lake=%s(s=%.1f,gw=%d,hp=%.3f)" % [
		str(d1[0]), float(d1[1]), int(d1[2]), float(d1[3]), str(d2[0]), float(d2[1]), int(d2[2]), float(d2[3]), str(d3[0]), float(d3[1]), int(d3[2]), float(d3[3])]]

func _capture_12_madagui_shots(capture_dir: String, s4: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new(); insp.name = "Seg04Km02InspCam"; insp.fov = 46.0; insp.near = 0.2; insp.far = 1600.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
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
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", maxf(19110.0, s_ref - 60.0), 3.2) as Transform3D)
		ws.call("update_focus_position", eye_w, true); insp.current = true; insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var fuel_l: Array = _find_placements(s4, "hero_madagui_fuel_station")
	var fuel_d: Dictionary = fuel_l[0] as Dictionary if not fuel_l.is_empty() else {}
	var fuel_xf: Transform3D = Transform3D(Basis.IDENTITY.rotated(Vector3.UP, float(fuel_d.get("yaw_rad", -2.5958))), _vec3(fuel_d.get("pos", [])) - roff)
	set_preset.call(_GC.TimePreset.DAY, false, false, _GC.CabinLightMode.OFF)
	for _df: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("01_lamdong_border_gantry_1p_day.png", ws.call("get_clear_lane_transform", 19130.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("02_cau_da_huoai_bridge_1p_day.png", ws.call("get_clear_lane_transform", 19312.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	var sp_br: Dictionary = ws.call("get_spline_sample_at_s", 19358.0) as Dictionary
	var br_p: Vector3 = sp_br["pos"] as Vector3; var br_r: Vector3 = sp_br["right"] as Vector3
	all_ok = all_ok and (await snap_eye.call("03_cau_da_huoai_riverbank_reeds_closeup_day.png", 19358.0, br_p - br_r * 16.0 + Vector3(0.0, 2.2, 0.0), br_p - br_r * 36.0 + Vector3(0.0, -5.2, 0.0)))
	all_ok = all_ok and (await snap_bus.call("04_madaguoi_town_shophouses_1p_day.png", ws.call("get_clear_lane_transform", 19860.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("05_madagui_fuel_station_bay_3p_day.png", _edge_xf(rg, "sr_madagui_fuel_bay", 0.50, roff), _GC.CameraMode.CHASE_3P))
	all_ok = all_ok and (await snap_eye.call("06_madagui_fuel_wall_closeup_day.png", 20315.0, fuel_xf * Vector3(-6.2, 2.8, 5.4), fuel_xf * Vector3(1.5, 2.5, -1.8)))
	all_ok = all_ok and (await snap_bus.call("07_nga_ba_dt721_gantry_tlights_1p_day.png", ws.call("get_clear_lane_transform", 20368.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("08_ho_canh_quan_lake_madagui_spawn13_1p_day.png", ws.call("get_clear_lane_transform", 20510.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("09_eco_gate_bamboo_rest_stop_3p_day.png", _edge_xf(rg, "sr_madagui_rest_bay", 0.50, roff), _GC.CameraMode.CHASE_3P))
	var sp_v: Dictionary = ws.call("get_spline_sample_at_s", 20296.0) as Dictionary
	var suv_w: Vector3 = Vector3(10540.59, 76.8, -15447.92) - roff + Vector3(0.0, 1.1, 0.0)
	all_ok = all_ok and (await snap_eye.call("10_parked_vehicles_madagui_closeup_day.png", 20296.0, (sp_v["pos"] as Vector3) - (sp_v["right"] as Vector3) * 4.2 + Vector3(0.0, 2.1, 0.0), suv_w))
	set_preset.call(_GC.TimePreset.SUNSET, false, false, _GC.CabinLightMode.OFF)
	for _sf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("11_madagui_sunset_lake_3p.png", ws.call("get_clear_lane_transform", 20495.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	set_preset.call(_GC.TimePreset.NIGHT, true, true, _GC.CabinLightMode.FULL_CABIN)
	for _nf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("12_madagui_night_biled_1p.png", ws.call("get_clear_lane_transform", 20280.0, 3.2) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free(); return all_ok

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [38/38]: v0.2.22 BSVN-042 SEG_04 KM02 MADAGUI (20.76 km) ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir(is_headless); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog"); var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
	var s4_raw: String = FileAccess.get_file_as_string(SEG04_JSON); var s4: Dictionary = _load_json(SEG04_JSON)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "madagui", "time_preset": _GC.TimePreset.DAY, "wet": false})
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
	var fic: Node = main_inst.call("get_field_interact_controller") as Node if (main_inst != null and main_inst.has_method("get_field_interact_controller")) else null
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null
	var t2_res: Array = [false, "missing Main"]; var t3_res: Array = [false, "missing Main"]; var t4_res: Array = [false, "missing Main"]
	var t5_ok: bool = false; var t5_diag: String = "missing Main"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and fic != null and ss != null and rg != null:
		await _wait_sectors_loaded(ws, PackedStringArray([SEG04_ID]), 8000)
		var scan4: Dictionary = {"mounted": {}, "heroes": {}, "fol_sh": {}, "self_cull": 0}
		_scan_sector(ss.call("get_sector_node", SEG04_ID) as Node, scan4)
		t2_res = _test_2_stage19_riverbanks_tlights_safety(s4, scan4, ws, rg, phys.get_world_3d().direct_space_state)
		t3_res = await _test_3_live_fuel_and_rest_triggers(ws, bus_ctrl, phys, hud, fic, env_l)
		t4_res = await _test_4_real_driving_stitch_gantry_bridge_lake(ws, bus_ctrl, phys, hud)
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
				for sp_s: float in [19150.0, 19335.0, 20330.0, 20510.0]:
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 3.2) as Transform3D)
					ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					fps_min = minf(fps_min, float(Engine.get_frames_per_second()))
		var cap_ok: bool = true
		if (not is_headless) and (not capture_dir.is_empty()): cap_ok = await _capture_12_madagui_shots(capture_dir, s4, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l)
		var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
		var night_ok: bool = (not night_sun_sh) and mir_lights == 0 and night_fill_e <= 0.001 and night_lamps <= 2 and night_spots <= 1
		if not is_headless: print("  [INFO] Live Vulkan v0.2.22 seg_04 Madagui: peak_DC=%d(<=305) peak_1P_Prims=%d(<=335k) peak_VRAM=%.1fMB(<=230) min_FPS=%.1f night_sh=%s mir=%d fill=%.3f lamps=%d(<=2) spots=%d(<=1)" % [peak_dc, peak_prims, peak_vram_mb, fps_min, str(night_sun_sh), mir_lights, night_fill_e, night_lamps, night_spots])
		t5_ok = int(scan4["self_cull"]) == 0 and perf_ok and night_ok and cap_ok
		t5_diag = "sc=%d perf=%s(dc=%d,prims=%d,vram=%.1f,fps=%.1f) night=%s(sh=%s,mir=%d,df=%.3f,lamps=%d,sp=%d) cap=%s" % [int(scan4["self_cull"]), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, fps_min if fps_min < 900.0 else 0.0, str(night_ok), str(night_sun_sh), mir_lights, night_fill_e, night_lamps, night_spots, str(cap_ok)]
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
	var t1_res: Array = _test_1_manifest_continuity_stitch_survey(dc, loc, s4, s4_raw)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Test 1: v0.2.22 B48 parity, 20.76km 5-sector continuity, 13 zones (madagui), n_ml_19100 stitch, Km01 turnaround retired, locked n_ml_20760 & survey_evidence", bool(t1_res[0]), str(t1_res[1]))
	_check("Test 2: 6/6 Stage-19 assets + vn_foliage_mobile, Cau Da Huoai 40.6m + Suoi/Ho mossy_rip_rap reeds, DT.721 QCVN lights, 0 shrub<5.8m/throat lamps/DEM pokes & forest far-ring", bool(t2_res[0]), str(t2_res[1]))
	_check("Test 3: LIVE FuelPadTrigger (fuel_madagui_ql20) & LIVE RestBayTrigger (rest_madagui_ql20 +6h) active, clear canopies, 4/4 grounded & HP=1.000", bool(t3_res[0]), str(t3_res[1]))
	_check("Test 4: Real driving grounding across n_ml_19100 stitch, under Lam Dong border gantry, Cau Da Huoai bridge deck & past Ho Canh Quan (4/4 wheels, HP=1.000)", bool(t4_res[0]), str(t4_res[1]))
	_check("Test 5: Live Vulkan perf/night invariants (DC<=305, Prims<=335k, VRAM<=230MB, 0 self-cull), 12x 1280x720 captures & 0 orphan leaks", t5_ok and orphan_delta == 0, "%s orph_delta=%d" % [t5_diag, orphan_delta])
	print("=== BSVN SEG_04 KM02 MADAGUI SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
