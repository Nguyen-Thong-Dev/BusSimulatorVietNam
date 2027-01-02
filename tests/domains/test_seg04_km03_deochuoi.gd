extends SceneTree

# Domain Regression & Live Vulkan Suite [40/40]: seg_04_tanphu_madagui Km 03 Deo Chuoi
# (MountainPassMesher asymmetric cross-section, 6 rumble strips, Cau Can Deo Chuoi, Escape Ramp,
# Dinh Deo Chuoi 350m LIVE RestBayTrigger +6h, flat_terrace offroad fix, Highland Mist, ShaderPrewarmer 85/85).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (auto-captures 12 PNGs to _staging/v0224_vulkan_shots/).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _Prewarmer := preload("res://scenes/boot/ShaderPrewarmer.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG04_ID: String = "seg_04_tanphu_madagui"
const SEG04_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_04_tanphu_madagui.json"
const SHADER_FOLIAGE: String = "res://shaders/vn_foliage_mobile.gdshader"
const SHADER_GRANITE: String = "res://shaders/vn_granite_triplanar.gdshader"
const DEFAULT_SHOT_DIR: String = "res://_staging/v0224_vulkan_shots"

const STAGE20_ASSETS: PackedStringArray = [
	"kit_vn_pass_rock_cut_cliff", "kit_vn_pass_gabion_retaining_wall",
	"prop_vn_pass_convex_mirror", "prop_vn_pass_chevron_sign", "prop_vn_pass_chevron_sign_left", "prop_vn_pass_slope_sign_set",
	"foliage_vn_wild_banana_slope_clump", "forest_vn_macro_jungle_carpet", "shrub_vn_pass_verge_ferns_strip",
	"hero_deochuoi_summit_viewpoint", "hero_deochuoi_escape_ramp_portal",
]
const STAGE20_PBRS: PackedStringArray = [
	"res://assets/world_vn/textures/vn_pass_qcvn_signs_albedo.jpg",
	"res://assets/world_vn/textures/vn_pass_gabion_wall_albedo.jpg",
	"res://assets/world_vn/textures/vn_pass_gabion_wall_normal.png",
]
const REST_SUMMIT_POS: Vector3 = Vector3(11849.25, 240.0, -16719.80); const REST_SUMMIT_YAW: float = -0.676
const BXDN_APRON_XZ: Vector2 = Vector2(5706.7, -6052.59); const SUMMIT_BAY_XZ: Vector2 = Vector2(11852.4, -16718.0)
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
static func _mesh_uses_shader(mesh: Mesh, shader_path: String) -> bool:
	if mesh == null: return false
	for si: int in range(mesh.get_surface_count()):
		var m: Material = mesh.surface_get_material(si)
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null and (m as ShaderMaterial).shader.resource_path == shader_path: return true
	return false
static func _scan_sector(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	var nm: String = node.name.to_lower()
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null and (node as MeshInstance3D).mesh.get_surface_count() > 0:
		var rm: Dictionary = out["road_meshes"] as Dictionary
		for rk: String in ["roadcurbs", "roadguardrails", "roadjerseymedian", "roadmarkings"]:
			if nm.contains(rk): rm[rk] = int(rm.get(rk, 0)) + 1
	if node is Node3D and nm.begins_with("heropoi_"):
		(out["mounted"] as Dictionary)[nm] = int((out["mounted"] as Dictionary).get(nm, 0)) + 1
		for hk: String in ["deochuoi_summit_viewpoint", "deochuoi_escape_ramp_portal"]:
			if nm.contains(hk) and not (out["heroes"] as Dictionary).has(hk): (out["heroes"] as Dictionary)[hk] = node
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", "")).to_lower(); var mnt: Dictionary = out["mounted"] as Dictionary
			if not pt.is_empty(): mnt[pt] = int(mnt.get(pt, 0)) + mmi.multimesh.instance_count
			mnt[nm] = int(mnt.get(nm, 0)) + mmi.multimesh.instance_count
			var sh_map: Dictionary = out["shaders"] as Dictionary
			if pt.contains("wild_banana_slope_clump"):
				sh_map["wild_banana"] = bool(sh_map.get("wild_banana", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_FOLIAGE)
			if pt.contains("macro_jungle_carpet"):
				sh_map["macro_carpet"] = bool(sh_map.get("macro_carpet", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_FOLIAGE)
			if pt.contains("pass_verge_ferns_strip"):
				sh_map["verge_ferns"] = bool(sh_map.get("verge_ferns", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_FOLIAGE)
			if pt.contains("pass_rock_cut_cliff"):
				sh_map["rock_cut_cliff"] = bool(sh_map.get("rock_cut_cliff", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_GRANITE)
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

func _test_1_continuity_stitch_grades_zone14_survey(dc: Node, s4: Dictionary, s4_raw: String) -> Array:
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var dlc_d: Dictionary = _load_json("res://dlc_manifest.json"); var rt01_p: Dictionary = {}
	for pv: Variant in (dlc_d.get("packs", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat": rt01_p = pv as Dictionary
	var sign_ok: bool = true
	for sk: String in EMPTY_SIGNING_KEYS:
		if not exp_txt.contains(sk): sign_ok = false
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var boot_txt: String = FileAccess.get_file_as_string("res://scenes/BootSplash.tscn")
	var ver_ok: bool = (proj_ver == "0.2.24" and boot_txt.contains("v0.2.24") and str(dlc_d.get("base_version", "")) == "0.2.24" and str(rt01_p.get("version", "")) == "0.2.24" and str(rt01_p.get("min_base_version", "")) == "0.2.24") or (proj_ver == "0.2.25" and boot_txt.contains("v0.2.25") and str(dlc_d.get("base_version", "")) == "0.2.25" and str(rt01_p.get("version", "")) == "0.2.25" and str(rt01_p.get("min_base_version", "")) == "0.2.25") or (proj_ver == "0.2.26" and boot_txt.contains("v0.2.26") and str(dlc_d.get("base_version", "")) == "0.2.26" and (str(rt01_p.get("version", "")) == "0.2.26" or str(rt01_p.get("version", "")) == "0.2.25") and (str(rt01_p.get("min_base_version", "")) == "0.2.26" or str(rt01_p.get("min_base_version", "")) == "0.2.25")) or (proj_ver == "0.2.27" and boot_txt.contains("v0.2.27") and str(dlc_d.get("base_version", "")) == "0.2.27" and str(rt01_p.get("version", "")) == "0.2.27" and str(rt01_p.get("min_base_version", "")) == "0.2.27") or (proj_ver == "0.2.28" and boot_txt.contains("v0.2.28") and str(dlc_d.get("base_version", "")) == "0.2.28" and str(rt01_p.get("version", "")) == "0.2.28" and str(rt01_p.get("min_base_version", "")) == "0.2.28")
	var dlc_ok: bool = ver_ok and sign_ok and str(rt01_p.get("sha256", "")).length() == 64 and int(rt01_p.get("bytes", 0)) > 50000000 and int(rt01_p.get("bytes", 0)) < _GC.DLC_MAX_PACK_BYTES
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids(); var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var has_seg05: bool = sids.has("seg_05_deo_baoloc")
	var z_dc: Dictionary = zones.get("deo_chuoi", {}) as Dictionary
	var z14_ok: bool = sel_cnt >= 14 and bool(z_dc.get("selectable", false)) and str(z_dc.get("sector_id", "")) == SEG04_ID and absf(float(z_dc.get("s_m", 0.0)) - 20820.0) <= 5.0 and int(z_dc.get("speed_limit_kmh", 0)) == 40
	var ta2_poi_gone: bool = true; var ta2_edge_gone: bool = true; var ta2_iz_gone: bool = true; var has_ta3_edge: bool = false
	var p_in: Vector3 = Vector3.ZERO; var p_out: Vector3 = Vector3.ZERO; var has_in: bool = false; var has_out: bool = false
	for pv2: Variant in (detail.get("pois", []) as Array):
		if pv2 is Dictionary and str((pv2 as Dictionary).get("id", "")) == "poi_seg04_km02_turnaround": ta2_poi_gone = false
	var max_grade: float = 0.0; var y_min_k3: float = 999.0; var y_max_k3: float = -999.0
	for ev: Variant in ((s4.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if not (ev is Dictionary): continue
		var ed: Dictionary = ev as Dictionary; var eid: String = str(ed.get("id", "")); var cps: Array = ed.get("control_points", []) as Array
		if eid == "km02_seg04_turnaround_loop": ta2_edge_gone = false
		if eid == "km03_seg04_turnaround_loop": has_ta3_edge = true
		if not cps.is_empty() and str(ed.get("to", "")) == "n_ml_20760": p_in = _vec3(cps[cps.size() - 1]); has_in = true
		if not cps.is_empty() and str(ed.get("from", "")) == "n_ml_20760": p_out = _vec3(cps[0]); has_out = true
		if eid.begins_with("ml_ql20_s04_deochuoi_"):
			var elen: float = float(rg.get_edge_length(eid))
			var prev_p: Vector3 = (rg.sample_edge_frame(eid, 0.0)["pos"] as Vector3)
			for step_i: int in range(1, int(elen / 10.0) + 1):
				var sq: float = minf(elen, float(step_i) * 10.0)
				var cur_p: Vector3 = (rg.sample_edge_frame(eid, sq)["pos"] as Vector3)
				var dh_m: float = Vector2(cur_p.x - prev_p.x, cur_p.z - prev_p.z).length()
				if dh_m > 1.0: max_grade = maxf(max_grade, absf(cur_p.y - prev_p.y) / dh_m * 100.0)
				y_min_k3 = minf(y_min_k3, cur_p.y); y_max_k3 = maxf(y_max_k3, cur_p.y); prev_p = cur_p
	var iz_ids: Dictionary = {}
	for iz4: Variant in (s4.get("interact_zones", []) as Array):
		if iz4 is Dictionary:
			var tid: String = str((iz4 as Dictionary).get("trigger_id", (iz4 as Dictionary).get("id", "")))
			iz_ids[tid] = true
			if tid == "turnaround_seg04_km02": ta2_iz_gone = false
	var stitch_dy: float = absf(p_in.y - p_out.y); var stitch_d: float = p_in.distance_to(p_out)
	var exp_st: Vector3 = Vector3(10932.836, 78.5, -15672.803)
	var stitch_ok: bool = has_in and has_out and stitch_dy <= 0.001 and stitch_d <= 0.01 and p_in.distance_to(exp_st) <= 0.02
	var elev_gain: float = y_max_k3 - y_min_k3
	var grade_ok: bool = max_grade >= 8.5 and max_grade <= 10.5 and elev_gain >= 155.0 and elev_gain <= 170.0 and absf(y_max_k3 - 240.0) <= 1.0
	var c_out: Dictionary = s4.get("connector_out", {}) as Dictionary; var cout_p: Vector3 = _vec3(c_out.get("pos", []))
	var cout_ok: bool = str(c_out.get("node_id", "")) == "n_ml_22920" and str(c_out.get("edge_id", "")) == "ml_ql20_s04_deochuoi_exit" and cout_p.distance_to(Vector3(11992.345, 235.5, -16922.212)) <= 0.02 and absf(float(c_out.get("yaw_rad", 0.0)) - (-0.676)) <= 0.002 and str(c_out.get("profile", "")) == "ql20_2lane" and absf(float(c_out.get("width_m", 0.0)) - 13.0) <= 0.05
	var se_r: Dictionary = s4.get("survey_evidence", {}) as Dictionary
	var se1: Dictionary = se_r.get("km01", {}) as Dictionary; var se2: Dictionary = se_r.get("km02", {}) as Dictionary; var se3: Dictionary = se_r.get("km03", {}) as Dictionary
	var sha3: Dictionary = {}
	for sv3: Variant in (se3.get("streetview_sha256_samples", []) as Array):
		if sv3 is Dictionary and str((sv3 as Dictionary).get("sha256", "")).length() == 64: sha3[str((sv3 as Dictionary)["sha256"])] = true
	var sv_ok: bool = int(se1.get("streetview_captures", 0)) >= 25 and int(se2.get("streetview_captures", 0)) == 44 and int(se3.get("streetview_captures", 0)) == 36 and int(se3.get("streetview_stops", 0)) == 9 and sha3.size() == 16 and str(se3.get("side_road_survey_note", "")).length() >= 20 and absf(float((se3.get("vertical_profile_lock", {}) as Dictionary).get("max_join_dy_m", 9.0))) <= 0.001
	var ta3_ok: bool = ((not iz_ids.has("turnaround_seg04_km03")) and (not has_ta3_edge)) if has_seg05 else (iz_ids.has("turnaround_seg04_km03") and has_ta3_edge)
	var iz_ok: bool = iz_ids.has("fuel_madagui_ql20") and iz_ids.has("rest_madagui_ql20") and iz_ids.has("rest_deochuoi_summit") and ta3_ok
	var neu_hits: int = _has_emoji_or_forbidden(s4_raw); rg.clear()
	var ok: bool = (
		dlc_ok and rg_ok and sids.size() >= 5 and int(s4.get("index", -1)) == 4 and str(s4.get("stage", "")) == "v0.2.24_km03"
		and float(detail.get("total_length_m", 0.0)) >= 22915.0 and float(meta.get("distance_km", 0.0)) >= 22.92 and bool(meta.get("has_mountain_pass", false))
		and (detail.get("pois", []) as Array).size() >= 57 and is_equal_approx(float(s4.get("s_start_m", 0.0)), 17520.0) and is_equal_approx(float(s4.get("s_end_m", 0.0)), 22920.0)
		and stitch_ok and grade_ok and ta2_poi_gone and ta2_edge_gone and ta2_iz_gone and iz_ok and cout_ok and z14_ok and sv_ok
		and neu_hits == 0 and str(s4.get("far_ring_band", "")) == "forest" and (s4.get("city_blocks", []) as Array).is_empty() and (s4.get("treeline_curtains", []) as Array).is_empty()
	)
	return [ok, "dlc=%s len=%.0f pois=%d sel=%d st=%s(dy=%.4f) gr=%.2f%% gain=%.1f(ymax=%.1f) ta2=%s/%s/%s cout=%s sv3=(%d/%d) neu=%d" % [
		str(dlc_ok), float(detail.get("total_length_m", 0.0)), (detail.get("pois", []) as Array).size(), sel_cnt,
		str(stitch_ok), stitch_dy, max_grade, elev_gain, y_max_k3, str(ta2_edge_gone), str(ta2_iz_gone), str(ta2_poi_gone), str(cout_ok), int(se3.get("streetview_captures", 0)), sha3.size(), neu_hits]]

func _probe_asymmetric_pass(space: PhysicsDirectSpaceState3D, ws: Node, s_probe: float, uphill_side: int) -> bool:
	var sp: Dictionary = ws.call("get_spline_sample_at_s", s_probe) as Dictionary
	var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = (sp["right"] as Vector3).normalized(); var hw: float = float(sp.get("width_m", 10.4)) * 0.5
	var up_s: float = float(uphill_side); var dn_s: float = -up_s
	var drain_pt: Vector3 = p + r * (up_s * (hw + 0.55))
	var drain_hit: Dictionary = _raycast_mask(space, drain_pt + Vector3(0.0, 2.0, 0.0), drain_pt - Vector3(0.0, 1.5, 0.0), _GC.LAYER_ROAD_TERRAIN)
	var drain_ok: bool = (not drain_hit.is_empty()) and (drain_hit["position"] as Vector3).y <= p.y - 0.12
	var toe_a: Vector3 = p + r * (up_s * (hw + 0.85)) + Vector3(0.0, 0.48, 0.0); var toe_b: Vector3 = p + r * (up_s * (hw + 2.25)) + Vector3(0.0, 0.48, 0.0)
	var toe_ok: bool = not _raycast_mask(space, toe_a, toe_b, _GC.LAYER_STATIC_PROPS).is_empty()
	var no_up_rail: bool = _raycast_mask(space, p + r * (up_s * (hw + 0.10)) + Vector3(0.0, 0.65, 0.0), p + r * (up_s * (hw + 0.78)) + Vector3(0.0, 0.65, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
	var dn_a: Vector3 = p + r * (dn_s * (hw + 0.10)) + Vector3(0.0, 0.65, 0.0); var dn_b: Vector3 = p + r * (dn_s * (hw + 0.90)) + Vector3(0.0, 0.65, 0.0)
	var dn_rail_ok: bool = not _raycast_mask(space, dn_a, dn_b, _GC.LAYER_STATIC_PROPS).is_empty()
	return drain_ok and toe_ok and no_up_rail and dn_rail_ok

func _test_2_mountain_pass_mesher_rumbles_pokes_clearance(s4: Dictionary, scan4: Dictionary, ws: Node, rg: RefCounted, space: PhysicsDirectSpaceState3D) -> Array:
	var spans: Array = s4.get("mountain_pass_spans", []) as Array; var rumbles: Array = s4.get("rumble_strips", []) as Array
	var span_ok: bool = spans.size() == 2 and int((spans[0] as Dictionary).get("uphill_side", 0)) == 1 and int((spans[1] as Dictionary).get("uphill_side", 0)) == -1
	var br_ok: bool = false
	for brv: Variant in (s4.get("bridge_spans", []) as Array):
		if brv is Dictionary and str((brv as Dictionary).get("id", "")) == "bridge_cau_can_deochuoi":
			br_ok = absf(float((brv as Dictionary).get("s_end_m", 0.0)) - float((brv as Dictionary).get("s_start_m", 0.0)) - 52.0) <= 0.5 and absf(float((brv as Dictionary).get("water_y_m", 0.0)) - 130.0) <= 0.2
	var suoi_ok: bool = false
	for rpv: Variant in (s4.get("river_polygons", []) as Array):
		if rpv is Dictionary and str((rpv as Dictionary).get("id", "")) == "suoi_deo_chuoi":
			suoi_ok = str((rpv as Dictionary).get("bank_style", "")) == "mossy_rip_rap" and absf(float((rpv as Dictionary).get("water_y_m", 0.0)) - 130.0) <= 0.2
	var rm: Dictionary = scan4["road_meshes"] as Dictionary
	var mesh_ok: bool = int(rm.get("roadcurbs", 0)) >= 1 and int(rm.get("roadguardrails", 0)) >= 1 and int(rm.get("roadjerseymedian", 0)) >= 1 and int(rm.get("roadmarkings", 0)) >= 1
	var asym1_ok: bool = space != null and _probe_asymmetric_pass(space, ws, 21100.0, 1)
	var asym2_ok: bool = space != null and _probe_asymmetric_pass(space, ws, 21800.0, -1)
	var vdrain_pokes: int = 0
	if space != null:
		for vp_spec: Array in [[20900.0, 21460.0, 1.0], [21660.0, 22540.0, -1.0]]:
			var sv_d: float = float(vp_spec[0])
			while sv_d <= float(vp_spec[1]):
				var spd: Dictionary = ws.call("get_spline_sample_at_s", sv_d) as Dictionary
				var ppd: Vector3 = spd["pos"] as Vector3; var rrd: Vector3 = (spd["right"] as Vector3).normalized()
				var dpt: Vector3 = ppd + rrd * (float(vp_spec[2]) * (float(spd.get("width_m", 10.4)) * 0.5 + 0.55))
				var dhit: Dictionary = _raycast_mask(space, dpt + Vector3(0.0, 2.0, 0.0), dpt - Vector3(0.0, 1.5, 0.0), _GC.LAYER_ROAD_TERRAIN)
				if dhit.is_empty() or (dhit["position"] as Vector3).y > dpt.y - 0.16: vdrain_pokes += 1
				sv_d += 120.0
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3; var pokes: int = 0
	if space != null:
		for s_p: int in range(20760, 22921, 40):
			var spp: Dictionary = ws.call("get_spline_sample_at_s", float(s_p)) as Dictionary
			var pp: Vector3 = spp["pos"] as Vector3; var rr: Vector3 = spp["right"] as Vector3
			for lat_p: float in [-4.5, 0.0, 4.5]:
				var pt: Vector3 = pp + rr * lat_p
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.16: pokes += 1
		for eid: String in ["sr_deochuoi_escape_ramp", "sr_deochuoi_summit_rest", "km03_seg04_turnaround_loop"]:
			var elen: float = float(rg.call("get_edge_length", eid))
			if elen <= 0.1: continue
			var step_m: float = 1.0 if eid == "sr_deochuoi_escape_ramp" else (elen / 8.0)
			var prev_hy: float = NAN; var sq_e: float = 0.0
			while sq_e <= elen + 0.05:
				var smp: Dictionary = rg.call("sample_edge_frame", eid, minf(sq_e, elen)) as Dictionary
				var pt2: Vector3 = (smp["pos"] as Vector3) - roff
				var rh2: Dictionary = _raycast_mask(space, Vector3(pt2.x, pt2.y + 8.0, pt2.z), Vector3(pt2.x, pt2.y - 2.0, pt2.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh2.is_empty():
					var hy: float = float((rh2["position"] as Vector3).y)
					if hy > pt2.y + (0.14 if eid == "sr_deochuoi_escape_ramp" else 0.24): pokes += 1
					if eid == "sr_deochuoi_escape_ramp" and not is_nan(prev_hy) and absf(hy - prev_hy) > 0.26: pokes += 1
					prev_hy = hy
				sq_e += maxf(0.5, step_m)
	var heroes: Dictionary = scan4["heroes"] as Dictionary; var portal_hits: int = 0; var bay_hits: int = 0
	var portal_n: Node3D = heroes.get("deochuoi_escape_ramp_portal", null) as Node3D
	if portal_n != null and space != null:
		var pxf: Transform3D = portal_n.global_transform
		for lx: float in [-4.0, -2.0, 0.0, 2.0, 4.0]:
			for ly: float in [0.6, 2.8, 5.2]:
				if not _raycast_mask(space, pxf * Vector3(lx, ly, -3.0), pxf * Vector3(lx, ly, 3.0), _GC.LAYER_STATIC_PROPS).is_empty(): portal_hits += 1
	var bay_w: Vector3 = REST_SUMMIT_POS - roff
	if space != null:
		for dy_b: float in [0.8, 2.8, 4.8]:
			if not _raycast_mask(space, bay_w + Vector3(-5.0, dy_b, 5.0), bay_w + Vector3(5.0, dy_b, -5.0), _GC.LAYER_STATIC_PROPS).is_empty(): bay_hits += 1
	var throat_lamps: int = 0
	for pv: Variant in (s4.get("props", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("asset", "")).contains("lamp") and float((pv as Dictionary).get("s_m", 0.0)) >= 22875.0: throat_lamps += 1
	var ok: bool = span_ok and rumbles.size() == 6 and br_ok and suoi_ok and mesh_ok and asym1_ok and asym2_ok and vdrain_pokes == 0 and pokes == 0 and portal_n != null and portal_hits == 0 and bay_hits == 0 and throat_lamps == 0
	return [ok, "spans=%s rumbles=%d br=%s suoi=%s meshes=%s asym=(%s,%s) vd_pokes=%d pokes=%d portal=%d bay=%d th_l=%d" % [
		str(span_ok), rumbles.size(), str(br_ok), str(suoi_ok), str(mesh_ok), str(asym1_ok), str(asym2_ok), vdrain_pokes, pokes, portal_hits, bay_hits, throat_lamps]]

func _drive_segment(ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, s_from: float, s_target: float, max_ticks: int, lat_off: float = 2.6) -> Array:
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", s_from, lat_off) as Transform3D, 14)
	var gw0: int = _grounded_count(phys)
	bus_ctrl.call("set_engine_running", true); bus_ctrl.call("set_auto_gear", _GC.AutoGear.DRIVE); bus_ctrl.call("set_parking_brake", false)
	var cur_s: float = s_from; var min_hp: float = 1.0
	for _t: int in range(max_ticks):
		_ensure_unpaused(); var bpos: Vector3 = phys.global_position
		cur_s = float((ws.call("get_nearest_route_progress", bpos) as Dictionary).get("s_m", cur_s))
		var tgt_s: Dictionary = ws.call("get_spline_sample_at_s", cur_s + 16.0) as Dictionary
		var to_t: Vector3 = ((tgt_s["pos"] as Vector3) + (tgt_s["right"] as Vector3) * lat_off) - bpos
		var fwd: Vector3 = -phys.global_transform.basis.z; var rgt: Vector3 = phys.global_transform.basis.x
		var steer: float = clampf(-atan2(to_t.dot(rgt), maxf(1.0, to_t.dot(fwd))) * 2.5, -0.75, 0.75)
		bus_ctrl.call("set_control_inputs", 1.0, 0.0, steer); await physics_frame
		ws.call("update_focus_position", phys.global_position, false)
		min_hp = minf(min_hp, float(phys.call("get_integrity_ratio")))
		if cur_s >= s_target: break
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0); bus_ctrl.call("set_parking_brake", true)
	var gw1: int = _grounded_count(phys); var hp1: float = float(phys.call("get_integrity_ratio"))
	return [gw0 == 4 and gw1 == 4 and cur_s >= s_target and min_hp >= 0.999 and hp1 >= 0.999, cur_s, gw1, min_hp]

func _test_3_rest_summit_flat_terrace_and_pass_drive(main_inst: Node, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, fic: Node, env_l: Node) -> Array:
	var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
	var h0: float = float(env_l.call("get_current_hour_24")); var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var rest_w: Vector3 = REST_SUMMIT_POS - roff
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, Transform3D(Basis.IDENTITY.rotated(Vector3.UP, REST_SUMMIT_YAW), rest_w + Vector3(0.0, 0.28, 0.0)), 18)
	var hd_ok: bool = _raycast_mask(space, rest_w + Vector3(0.0, 0.4, 0.0), rest_w + Vector3(0.0, 6.2, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
	fic.call("step_interaction", 0.016); var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var r_av: bool = str(r_info.get("trigger_id", "")) == "rest_deochuoi_summit" and str(r_info.get("kind", "")) == "rest" and bool(r_info.get("can_trigger", false))
	var r_ex: bool = bool(fic.call("execute_active_interact")); await process_frame
	var dh: float = fposmod(float(env_l.call("get_current_hour_24")) - h0, 24.0)
	env_l.call("set_time_preset", _GC.TimePreset.DAY)
	var gw_r: int = _grounded_count(phys); var hp_r: float = float(phys.call("get_integrity_ratio"))
	var rest_ok: bool = hd_ok and gw_r == 4 and hp_r >= 0.999 and r_av and r_ex and absf(dh - 6.0) <= 0.15
	# SCEN-v0.2.14-P2-01 closure: RoadGraph.is_point_on_flat_terrace() + MainWorldSession.compute_offroad_dist_m()
	var w_sess: RefCounted = main_inst.get("_world_session") as RefCounted
	roff = ws.call("get_route_world_offset") as Vector3
	var bxdn_ft: bool = bool(rg.call("is_point_on_flat_terrace", BXDN_APRON_XZ))
	var sum_ft: bool = bool(rg.call("is_point_on_flat_terrace", SUMMIT_BAY_XZ))
	var far_ft: bool = bool(rg.call("is_point_on_flat_terrace", Vector2(12500.0, -17200.0)))
	var d_bxdn: float = float(w_sess.call("compute_offroad_dist_m", Vector3(BXDN_APRON_XZ.x - roff.x, 16.9, BXDN_APRON_XZ.y - roff.z), {"lateral_m": 42.0})) if w_sess != null else 99.0
	var d_sum: float = float(w_sess.call("compute_offroad_dist_m", Vector3(SUMMIT_BAY_XZ.x - roff.x, 240.0, SUMMIT_BAY_XZ.y - roff.z), {"lateral_m": 25.0})) if w_sess != null else 99.0
	var d_far: float = float(w_sess.call("compute_offroad_dist_m", Vector3(12500.0 - roff.x, 200.0, -17200.0 - roff.z), {"lateral_m": 80.0})) if w_sess != null else 0.0
	var ft_ok: bool = bxdn_ft and sum_ft and (not far_ft) and d_bxdn == 0.0 and d_sum == 0.0 and d_far > 20.0
	# Real driving across n_ml_20760 stitch & steep Cau Can Deo Chuoi viaduct
	var d1: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 20735.0, 20810.0, 800, 3.0)
	var d2: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 21512.0, 21602.0, 950, 2.5)
	var ok: bool = rest_ok and ft_ok and bool(d1[0]) and bool(d2[0])
	return [ok, "rest=%s(av=%s,ex=%s,dh=%.2f,gw=%d,hp=%.3f) ft=%s(bxdn=%s/%.1f,sum=%s/%.1f,far=%s/%.1f) d1=%s(s=%.1f) d2=%s(s=%.1f)" % [
		str(rest_ok), str(r_av), str(r_ex), dh, gw_r, hp_r, str(ft_ok), str(bxdn_ft), d_bxdn, str(sum_ft), d_sum, str(far_ft), d_far, str(d1[0]), float(d1[1]), str(d2[0]), float(d2[1])]]

func _test_4_highland_mist_and_shader_prewarmer(main_inst: Node, env_l: Node, bus_ctrl: Node, phys: Node3D) -> Array:
	env_l.call("set_time_preset", _GC.TimePreset.DAY)
	var we: WorldEnvironment = env_l.get_node_or_null("WorldEnvironment") as WorldEnvironment
	var env_res: Environment = we.environment if we != null else null
	var mir_env: Environment = env_l.call("get_mirror_environment") as Environment
	env_l.call("set_player_altitude_m", 78.5, true); var f_low: float = float(env_l.call("get_highland_mist_factor"))
	var fog_low: float = env_res.fog_density if env_res != null else 0.0
	env_l.call("set_player_altitude_m", 130.0, true); var f_130: float = float(env_l.call("get_highland_mist_factor"))
	env_l.call("set_player_altitude_m", 185.0, true); var f_mid: float = float(env_l.call("get_highland_mist_factor"))
	env_l.call("set_player_altitude_m", 240.0, true); var f_hi: float = float(env_l.call("get_highland_mist_factor"))
	var fog_hi: float = env_res.fog_density if env_res != null else 0.0
	var no_vol_fog: bool = env_res != null and (not env_res.volumetric_fog_enabled)
	var mir_no_fog: bool = mir_env != null and (not mir_env.fog_enabled)
	# Night lighting invariant at summit altitude (Y = 240 m)
	env_l.call("set_time_preset", _GC.TimePreset.NIGHT)
	bus_ctrl.call("set_headlights", true); bus_ctrl.call("set_high_beam", true); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN)
	for _nf: int in range(3): await process_frame
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
	var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
	var n_sh_off: bool = (sun != null and not sun.shadow_enabled) and bool(env_l.call("is_night_shadow_suppressed"))
	var nl: Vector3i = _count_lights(main_inst, Vector3i.ZERO)
	var night_ok: bool = n_sh_off and nl.x == 0 and (day_fill == null or day_fill.light_energy <= 0.001) and nl.y <= 2 and nl.z <= 1
	env_l.call("set_time_preset", _GC.TimePreset.DAY); bus_ctrl.call("set_headlights", false); bus_ctrl.call("set_high_beam", false); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF)
	var mist_ok: bool = f_low == 0.0 and f_130 == 0.0 and f_mid > 0.35 and f_mid < 0.70 and f_hi >= 0.95 and fog_hi > fog_low and no_vol_fog and mir_no_fog
	# ShaderPrewarmer 86/86 (AUDIT-V0223-P2-02 + v0.2.28 vn_valley_mist)
	var pw: RefCounted = _Prewarmer.new()
	pw.call("build_catalog", false)
	var pw_total: int = int(pw.call("get_total_count"))
	for _step_i: int in range(60):
		var st: Dictionary = pw.call("step") as Dictionary
		if bool(st.get("done", false)): break
		await process_frame
	var pw_warmed: int = int(pw.call("get_warmed_count"))
	pw.call("release"); pw = null
	var pw_ok: bool = pw_total == 86 and pw_warmed == 86
	return [mist_ok and night_ok and pw_ok, "mist=%s(low=%.2f,130=%.2f,mid=%.2f,hi=%.2f,fog=%.5f->%.5f,novol=%s,mir=%s) night=%s(sh=%s,mir=%d,lmp=%d,sp=%d) pw=%d/%d" % [
		str(mist_ok), f_low, f_130, f_mid, f_hi, fog_low, fog_hi, str(no_vol_fog), str(mir_no_fog), str(night_ok), str(n_sh_off), nl.x, nl.y, nl.z, pw_warmed, pw_total]]

func _capture_12_deochuoi_shots(capture_dir: String, s4: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new(); insp.name = "Seg04Km03InspCam"; insp.fov = 48.0; insp.near = 0.2; insp.far = 1800.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp); var all_ok: bool = true
	var set_preset := func(tp: int, hl: bool, hb: bool, cab_m: int) -> void:
		env_l.call("set_time_preset", tp); bus_ctrl.call("set_headlights", hl); bus_ctrl.call("set_high_beam", hb); bus_ctrl.call("set_cabin_light_mode", cab_m)
	var snap_bus := func(fn: String, xf: Transform3D, mode: int, alt_m: float) -> bool:
		_ensure_unpaused(); insp.current = false
		if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
		if hud != null: hud.visible = true
		env_l.call("set_player_altitude_m", alt_m, true)
		bus_ctrl.call("teleport_to_transform", xf); ws.call("update_focus_position", phys.global_position, true)
		if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
		cam_rig.call("set_camera_mode", mode); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
		for _f: int in range(3): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	var snap_eye := func(fn: String, s_ref: float, eye_w: Vector3, tgt_w: Vector3, alt_m: float) -> bool:
		_ensure_unpaused(); env_l.call("set_player_altitude_m", alt_m, true)
		if hud != null: hud.visible = false
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", maxf(20770.0, s_ref - 55.0), 2.5) as Transform3D)
		ws.call("update_focus_position", eye_w, true); insp.current = true; insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	set_preset.call(_GC.TimePreset.DAY, false, false, _GC.CabinLightMode.OFF)
	all_ok = all_ok and (await snap_bus.call("01_deochuoi_foot_spawn14_1p_day.png", ws.call("get_clear_lane_transform", 20820.0, 2.6) as Transform3D, _GC.CameraMode.COCKPIT_1P, 81.0))
	all_ok = all_ok and (await snap_bus.call("02_hairpin1_chevrons_mirror_1p_day.png", ws.call("get_clear_lane_transform", 21210.0, 2.5) as Transform3D, _GC.CameraMode.COCKPIT_1P, 114.0))
	var sp_cl: Dictionary = ws.call("get_spline_sample_at_s", 21100.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("03_rock_cut_cliff_vdrain_closeup_day.png", 21100.0, (sp_cl["pos"] as Vector3) - (sp_cl["right"] as Vector3) * 3.5 + Vector3(0.0, 2.6, 0.0), (sp_cl["pos"] as Vector3) + (sp_cl["right"] as Vector3) * 8.0 + Vector3(0.0, 3.2, 0.0), 104.0))
	all_ok = all_ok and (await snap_bus.call("04_cau_can_viaduct_1p_day.png", ws.call("get_clear_lane_transform", 21520.0, 2.5) as Transform3D, _GC.CameraMode.COCKPIT_1P, 145.0))
	var sp_v: Dictionary = ws.call("get_spline_sample_at_s", 21565.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("05_cau_can_ravine_gabion_closeup_day.png", 21565.0, (sp_v["pos"] as Vector3) - (sp_v["right"] as Vector3) * 18.0 + Vector3(0.0, 3.0, 0.0), (sp_v["pos"] as Vector3) + Vector3(0.0, -7.0, 0.0), 147.0))
	all_ok = all_ok and (await snap_bus.call("06_hairpin2_steep_climb_3p_day.png", ws.call("get_clear_lane_transform", 21785.0, 2.5) as Transform3D, _GC.CameraMode.CHASE_3P, 165.0))
	all_ok = all_ok and (await snap_bus.call("07_escape_ramp_portal_1p_day.png", _edge_xf(rg, "sr_deochuoi_escape_ramp", 0.35, roff), _GC.CameraMode.COCKPIT_1P, 198.0))
	all_ok = all_ok and (await snap_bus.call("08_scurve_wild_banana_mist_1p_day.png", ws.call("get_clear_lane_transform", 22360.0, 2.5) as Transform3D, _GC.CameraMode.COCKPIT_1P, 218.0))
	all_ok = all_ok and (await snap_bus.call("09_dinh_deochuoi_viewpoint_rest_3p_day.png", _edge_xf(rg, "sr_deochuoi_summit_rest", 0.45, roff), _GC.CameraMode.CHASE_3P, 240.0))
	var coach_w: Vector3 = Vector3(11833.94, 239.96, -16687.93) - roff + Vector3(0.0, 1.4, 0.0)
	all_ok = all_ok and (await snap_eye.call("10_summit_parked_vehicles_closeup_day.png", 22645.0, coach_w + Vector3(-8.5, 1.8, -5.5), coach_w, 240.0))
	set_preset.call(_GC.TimePreset.SUNSET, false, false, _GC.CabinLightMode.OFF)
	all_ok = all_ok and (await snap_bus.call("11_summit_misty_valley_sunset_3p.png", ws.call("get_clear_lane_transform", 22640.0, 2.5) as Transform3D, _GC.CameraMode.CHASE_3P, 240.0))
	set_preset.call(_GC.TimePreset.NIGHT, true, true, _GC.CabinLightMode.FULL_CABIN)
	all_ok = all_ok and (await snap_bus.call("12_hairpin2_night_biled_1p.png", ws.call("get_clear_lane_transform", 21770.0, 2.5) as Transform3D, _GC.CameraMode.COCKPIT_1P, 164.0))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free(); return all_ok

func _test_5_stage20_assets_pbrs_vehicles_perf(s4: Dictionary, scan4: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node, is_headless: bool, capture_dir: String) -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var mounted: Dictionary = scan4["mounted"] as Dictionary
	var miss_glb: Array[String] = []; var miss_json: Array[String] = []; var miss_mnt: Array[String] = []
	for ak: String in STAGE20_ASSETS:
		if not _glb_has_mesh(str(cat_map.get(ak, "")).strip_edges()): miss_glb.append(ak)
		if _find_placements(s4, ak).is_empty(): miss_json.append(ak)
		var short_tok: String = ak.replace("hero_", "").replace("kit_vn_", "").replace("prop_vn_", "").replace("foliage_vn_", "").replace("forest_vn_", "").replace("shrub_vn_", ""); var found_m: bool = false
		for mk: Variant in mounted.keys():
			if str(mk).contains(ak) or str(mk).contains(short_tok): found_m = true; break
		if not found_m: miss_mnt.append(ak)
	var sh_map: Dictionary = scan4["shaders"] as Dictionary
	var sh_ok: bool = bool(sh_map.get("wild_banana", false)) and bool(sh_map.get("macro_carpet", false)) and bool(sh_map.get("verge_ferns", false)) and bool(sh_map.get("rock_cut_cliff", false))
	var pbr_ok: bool = true
	for tp: String in STAGE20_PBRS:
		if not ResourceLoader.exists(tp): pbr_ok = false; break
		var tex: Resource = ResourceLoader.load(tp)
		if not (tex is Texture2D): pbr_ok = false; break
	var n_imp: String = FileAccess.get_file_as_string("res://assets/world_vn/textures/vn_pass_gabion_wall_normal.png.import")
	var hq_ok: bool = n_imp.contains("compress/high_quality=true")
	var k3_vehs: Array[Vector3] = []
	for pv: Variant in (s4.get("props", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("km_tag", "")) == "km03":
			var pa: String = str((pv as Dictionary).get("asset", ""))
			if pa.contains("traffic_vn_") or pa.contains("motorbike_row"): k3_vehs.append(_vec3((pv as Dictionary).get("pos", [])))
	var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state; var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var max_vdy: float = 0.0; var veh_ok: bool = k3_vehs.size() == 9
	for vp: Vector3 in k3_vehs:
		var vw: Vector3 = vp - roff
		var rvh: Dictionary = _raycast_mask(space, Vector3(vw.x, vw.y + 4.0, vw.z), Vector3(vw.x, vw.y - 4.0, vw.z), _GC.LAYER_ROAD_TERRAIN)
		if rvh.is_empty(): veh_ok = false
		else: max_vdy = maxf(max_vdy, absf(vw.y - float((rvh["position"] as Vector3).y)))
	veh_ok = veh_ok and max_vdy <= 0.05
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var fps_min: float = 999.0
	if not is_headless:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high"); cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		for sp_s: float in [20820.0, 21010.0, 21210.0, 21540.0, 21800.0, 22360.0, 22660.0]:
			_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 2.5) as Transform3D)
			ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
			var m: Vector3i = await _sample_live_perf(6)
			peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
			fps_min = minf(fps_min, float(Engine.get_frames_per_second()))
		print("  [INFO] Live Vulkan v0.2.24 seg_04 Deo Chuoi: peak_DC=%d(<=305) peak_1P_Prims=%d(<=335k) peak_VRAM=%.1fMB(<=%.0f) min_FPS=%.1f" % [peak_dc, peak_prims, peak_vram_mb, _GC.MAX_VRAM_720P_WORLD_V2_MB, fps_min])
	var cap_ok: bool = true
	if (not is_headless) and (not capture_dir.is_empty()): cap_ok = await _capture_12_deochuoi_shots(capture_dir, s4, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l)
	var chev_r_cnt: int = _find_placements(s4, "prop_vn_pass_chevron_sign").size()
	var chev_l_cnt: int = _find_placements(s4, "prop_vn_pass_chevron_sign_left").size()
	var macro_cnt: int = _find_placements(s4, "forest_vn_macro_jungle_carpet").size()
	var ferns_cnt: int = _find_placements(s4, "shrub_vn_pass_verge_ferns_strip").size()
	var chev_ok: bool = chev_r_cnt >= 11 and chev_l_cnt >= 11 and macro_cnt >= 400 and ferns_cnt >= 200
	var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
	var ok: bool = miss_glb.is_empty() and miss_json.is_empty() and miss_mnt.is_empty() and chev_ok and sh_ok and pbr_ok and hq_ok and veh_ok and int(scan4["self_cull"]) == 0 and perf_ok and cap_ok
	return [ok, "glb=%s json=%s mnt=%s chev=(%dR/%dL) macro=%d ferns=%d sh=%s pbr=%s hq=%s veh=%s(%d,dy=%.3f) sc=%d perf=%s(dc=%d,prims=%d,vram=%.1f) cap=%s" % [
		str(miss_glb), str(miss_json), str(miss_mnt), chev_r_cnt, chev_l_cnt, macro_cnt, ferns_cnt, str(sh_ok), str(pbr_ok), str(hq_ok), str(veh_ok), k3_vehs.size(), max_vdy, int(scan4["self_cull"]), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, str(cap_ok)]]

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [40/40]: v0.2.24 BSVN-044 SEG_04 KM03 DEO CHUOI (22.92 km) ===")
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	if not is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
		DisplayServer.window_set_size(Vector2i(1280, 720))
	root.size = Vector2i(1280, 720); await process_frame
	var capture_dir: String = _parse_capture_dir(is_headless); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
	var s4_raw: String = FileAccess.get_file_as_string(SEG04_JSON); var s4: Dictionary = _load_json(SEG04_JSON)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "deo_chuoi", "time_preset": _GC.TimePreset.DAY, "wet": false})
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
	var t2_res: Array = [false, "missing Main"]; var t3_res: Array = [false, "missing Main"]; var t4_res: Array = [false, "missing Main"]; var t5_res: Array = [false, "missing Main"]
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and fic != null and ss != null and rg != null:
		await _wait_sectors_loaded(ws, PackedStringArray([SEG04_ID]), 8000)
		var scan4: Dictionary = {"mounted": {}, "heroes": {}, "shaders": {}, "road_meshes": {}, "self_cull": 0}
		_scan_sector(ss.call("get_sector_node", SEG04_ID) as Node, scan4)
		t2_res = _test_2_mountain_pass_mesher_rumbles_pokes_clearance(s4, scan4, ws, rg, phys.get_world_3d().direct_space_state)
		t3_res = await _test_3_rest_summit_flat_terrace_and_pass_drive(main_inst, ws, rg, bus_ctrl, phys, hud, fic, env_l)
		t4_res = await _test_4_highland_mist_and_shader_prewarmer(main_inst, env_l, bus_ctrl, phys)
		t5_res = await _test_5_stage20_assets_pbrs_vehicles_perf(s4, scan4, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l, is_headless, capture_dir)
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
	var t1_res: Array = _test_1_continuity_stitch_grades_zone14_survey(dc, s4, s4_raw)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Test 1: n_ml_20760 flush stitch, 22.92km rt01, steep 8.5-10.5% grades (+161.5m to Y=240m), n_ml_22920, Zone #14 deo_chuoi & survey_evidence km01-03", bool(t1_res[0]), str(t1_res[1]))
	_check("Test 2: MountainPassMesher asymmetric Taluy Duong V-drain + Taluy Am W-beam/skirt + 6 rumble strips baked, 0 DEM pokes & clear Escape Portal/Summit bay", bool(t2_res[0]), str(t2_res[1]))
	_check("Test 3: LIVE RestBayTrigger (rest_deochuoi_summit +6h), flat_terrace offroad fix (BXDN + Summit closing SCEN-v0.2.14-P2-01) & real pass/viaduct drive", bool(t3_res[0]), str(t3_res[1]))
	_check("Test 4: Highland Altitude Mist (0.0 at <=130m, >0.95 at 240m, no vol/mirror fog, night shadow OFF) & ShaderPrewarmer 85/85 (closing AUDIT-V0223-P2-02)", bool(t4_res[0]), str(t4_res[1]))
	_check("Test 5: 11/11 Stage-20 GLBs (macro carpet, verge ferns, 11R/11L chevrons, foliage/granite shaders) + 3/3 PBRs (HQ normal), 9/9 flush vehicles, Vulkan budgets/captures & 0 orphans", bool(t5_res[0]) and orphan_delta == 0, "%s orph_delta=%d" % [str(t5_res[1]), orphan_delta])
	print("=== BSVN SEG_04 KM03 DEO CHUOI SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
