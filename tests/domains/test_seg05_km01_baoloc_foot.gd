extends SceneTree

# Domain Regression & Live Vulkan Suite [43/43]: seg_05_deo_baoloc Km 01 TT. Da M'ri -> Cau Da M'Re -> Chan Deo Bao Loc
# (n_ml_22920 flush stitch, 24.58 km rt01, Zone #15 deo_baoloc_foot, LIVE Fuel + Rest +6h, Cau Da M'Re & Suoi Da M'Re
# get_water_y_at 218.0 m, 6/6 Stage-23A GLBs, 5/5 PBRs, asymmetric pass_2lane + 3 rumbles, valley_mist_layers + highland_pass).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (--capture-dir captures 12 crisp 1280x720 shots).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _Prewarmer := preload("res://scenes/boot/ShaderPrewarmer.gd"); const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG04_ID: String = "seg_04_tanphu_madagui"; const SEG05_ID: String = "seg_05_deo_baoloc"
const SEG04_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_04_tanphu_madagui.json"; const SEG05_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_05_deo_baoloc.json"
const SHADER_FOLIAGE: String = "res://shaders/vn_foliage_mobile.gdshader"; const SHADER_GRANITE: String = "res://shaders/vn_granite_triplanar.gdshader"; const DEFAULT_SHOT_DIR: String = "res://_staging/v0228_vulkan_shots"
const STAGE23A_ASSETS: PackedStringArray = ["kit_vn_baoloc_wet_basalt_cliff", "kit_vn_pass_concrete_buttress_wall", "tree_vn_baoloc_rainforest_giant", "forest_vn_baoloc_ridge_massif", "hero_baoloc_foot_gateway_gantry", "hero_baoloc_foot_rest_station"]
const STAGE23_PBRS: PackedStringArray = ["res://assets/world_vn/textures/vn_baoloc_basalt_cliff_albedo.jpg", "res://assets/world_vn/textures/vn_baoloc_basalt_cliff_normal.png", "res://assets/world_vn/textures/vn_baoloc_pass_signs_albedo.jpg", "res://assets/world_vn/textures/vn_baoloc_mossy_bark_albedo.jpg", "res://assets/world_vn/textures/vn_baoloc_mossy_bark_normal.png"]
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
	var env_d: String = OS.get_environment("BSVN_CAPTURE_DIR").strip_edges()
	if not env_d.is_empty(): return env_d
	return "" if is_headless else ProjectSettings.globalize_path(DEFAULT_SHOT_DIR)
static func _load_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path): return {}
	var p: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)); return p as Dictionary if p is Dictionary else {}
static func _count_uncurbed_in_lots(s5: Dictionary) -> int:
	var curbs: Array[Vector2] = []; var lots: Array[PackedVector2Array] = []; var unc: int = 0
	for pv: Variant in (s5.get("props", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("asset", (pv as Dictionary).get("asset_type", ""))).contains("planter_curb"):
			var cp: Vector3 = _vec3((pv as Dictionary).get("pos", [])); curbs.append(Vector2(cp.x, cp.z))
	for ltv: Variant in (s5.get("paved_lots", []) as Array):
		var pa: PackedVector2Array = PackedVector2Array()
		for pt: Variant in ((ltv as Dictionary).get("points_xz", []) as Array if ltv is Dictionary else []):
			if pt is Array and (pt as Array).size() >= 2: pa.append(Vector2(float((pt as Array)[0]), float((pt as Array)[(pt as Array).size() - 1])))
		if pa.size() >= 3: lots.append(pa)
	for fl: Variant in (s5.get("foliage", []) as Array):
		if not (fl is Dictionary): continue
		var fp: Vector3 = _vec3((fl as Dictionary).get("pos", [])); var p2: Vector2 = Vector2(fp.x, fp.z)
		if lots.any(func(lp: PackedVector2Array) -> bool: return Geometry2D.is_point_in_polygon(p2, lp)) and not curbs.any(func(cp2: Vector2) -> bool: return p2.distance_to(cp2) <= 1.2): unc += 1
	return unc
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
			if it_v is Dictionary and str((it_v as Dictionary).get("asset", (it_v as Dictionary).get("asset_type", ""))) == asset_id: out.append(it_v)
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
	if nm.contains("valleymist") or nm.contains("valley_mist"): out["valley_mist_nodes"] = int(out.get("valley_mist_nodes", 0)) + 1
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null and (node as MeshInstance3D).mesh.get_surface_count() > 0:
		var rm: Dictionary = out["road_meshes"] as Dictionary
		for rk: String in ["roadcurbs", "roadguardrails", "roadjerseymedian", "roadmarkings"]:
			if nm.contains(rk): rm[rk] = int(rm.get(rk, 0)) + 1
	if node is Node3D and nm.begins_with("heropoi_"):
		(out["mounted"] as Dictionary)[nm] = int((out["mounted"] as Dictionary).get(nm, 0)) + 1
		for hk: String in ["baoloc_foot_gateway_gantry", "baoloc_foot_rest_station", "kiem_tan_fuel_station"]:
			if nm.contains(hk) and not (out["heroes"] as Dictionary).has(hk): (out["heroes"] as Dictionary)[hk] = node
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", "")).to_lower(); var mnt: Dictionary = out["mounted"] as Dictionary
			if not pt.is_empty(): mnt[pt] = int(mnt.get(pt, 0)) + mmi.multimesh.instance_count
			mnt[nm] = int(mnt.get(nm, 0)) + mmi.multimesh.instance_count
			var sh_map: Dictionary = out["shaders"] as Dictionary
			if pt.contains("baoloc_wet_basalt_cliff"): sh_map["basalt_cliff"] = bool(sh_map.get("basalt_cliff", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_GRANITE)
			if pt.contains("baoloc_rainforest_giant"): sh_map["rainforest_giant"] = bool(sh_map.get("rainforest_giant", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_FOLIAGE)
			if pt.contains("macro_jungle_carpet"): sh_map["macro_carpet"] = bool(sh_map.get("macro_carpet", false)) or _mesh_uses_shader(mmi.multimesh.mesh, SHADER_FOLIAGE)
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

func _test_1_stitch_grades_zone15_survey(dc: Node, s4: Dictionary, s5: Dictionary, s5_raw: String) -> Array:
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var dlc_d: Dictionary = _load_json("res://dlc_manifest.json"); var rt01_p: Dictionary = {}
	for pv: Variant in (dlc_d.get("packs", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat": rt01_p = pv as Dictionary
	var sign_ok: bool = true
	for sk: String in EMPTY_SIGNING_KEYS:
		if not exp_txt.contains(sk): sign_ok = false
	var dlc_ok: bool = sign_ok and str(rt01_p.get("sha256", "")).length() == 64 and int(rt01_p.get("bytes", 0)) > 50000000 and int(rt01_p.get("bytes", 0)) < _GC.DLC_MAX_PACK_BYTES
	var meta: Dictionary = dc.call("get_route_by_id", ROUTE_RT01) as Dictionary if dc != null else {}
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	var rg: _RoadGraph = _RoadGraph.new(); var rg_ok: bool = rg.load_route_manifest(ROUTE_RT01, detail)
	var sids: PackedStringArray = rg.get_sector_ids(); var zones: Dictionary = rg.get_zones_info(); var sel_cnt: int = 0
	for zk: Variant in zones.keys():
		if bool((zones[zk] as Dictionary).get("selectable", false)): sel_cnt += 1
	var z15: Dictionary = zones.get("deo_baoloc_foot", {}) as Dictionary
	var z15_ok: bool = sel_cnt >= 15 and bool(z15.get("selectable", false)) and str(z15.get("sector_id", "")) == SEG05_ID and absf(float(z15.get("s_m", 0.0)) - 24040.0) <= 5.0 and int(z15.get("speed_limit_kmh", 0)) == 40
	var s4_ret_ok: bool = true
	for ev4: Variant in ((s4.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if ev4 is Dictionary and str((ev4 as Dictionary).get("id", "")) == "km03_seg04_turnaround_loop": s4_ret_ok = false
	for iz4: Variant in (s4.get("interact_zones", []) as Array):
		if iz4 is Dictionary and str((iz4 as Dictionary).get("id", "")) == "turnaround_seg04_km03": s4_ret_ok = false
	for pv2: Variant in (detail.get("pois", []) as Array):
		if pv2 is Dictionary and str((pv2 as Dictionary).get("id", "")) == "poi_seg04_km03_turnaround": s4_ret_ok = false
	var c4_out: Dictionary = s4.get("connector_out", {}) as Dictionary; var c5_in: Dictionary = s5.get("connector_in", {}) as Dictionary
	var p4: Vector3 = _vec3(c4_out.get("pos", [])); var p5: Vector3 = _vec3(c5_in.get("pos", []))
	var stitch_ok: bool = str(c4_out.get("node_id", "")) == "n_ml_22920" and str(c5_in.get("node_id", "")) == "n_ml_22920" and p4.distance_to(p5) <= 0.002 and absf(p4.y - p5.y) <= 0.001 and p4.distance_to(Vector3(11992.345, 235.5, -16922.212)) <= 0.01
	var c5_out: Dictionary = s5.get("connector_out", {}) as Dictionary; var p_out: Vector3 = _vec3(c5_out.get("pos", []))
	var cout_ok: bool = str(c5_out.get("node_id", "")) == "n_ml_24580" and absf(p_out.y - 254.0) <= 0.05 and str(c5_out.get("profile", "")) == "pass_2lane" and absf(float(c5_out.get("width_m", 0.0)) - 10.6) <= 0.05
	var max_g: float = 0.0; var elen_c: float = float(rg.get_edge_length("ml_ql20_s05_baoloc_climb1"))
	var prev_p: Vector3 = (rg.sample_edge_frame("ml_ql20_s05_baoloc_climb1", 0.0)["pos"] as Vector3)
	for st_i: int in range(1, int(elen_c / 10.0) + 1):
		var cur_p: Vector3 = (rg.sample_edge_frame("ml_ql20_s05_baoloc_climb1", minf(elen_c, float(st_i) * 10.0))["pos"] as Vector3)
		var dh: float = Vector2(cur_p.x - prev_p.x, cur_p.z - prev_p.z).length()
		if dh > 1.0: max_g = maxf(max_g, absf(cur_p.y - prev_p.y) / dh * 100.0)
		prev_p = cur_p
	var se1: Dictionary = (s5.get("survey_evidence", {}) as Dictionary).get("km01", {}) as Dictionary
	var shas: Dictionary = {}
	for sv: Variant in (se1.get("streetview_sha256_samples", []) as Array):
		if sv is Dictionary and str((sv as Dictionary).get("sha256", "")).length() == 64: shas[str((sv as Dictionary)["sha256"])] = true
	var sv_ok: bool = int(se1.get("streetview_captures", 0)) == 44 and int(se1.get("streetview_stops", 0)) == 11 and int(se1.get("side_road_captures", 0)) == 8 and shas.size() == 16 and absf(float((se1.get("vertical_profile_lock", {}) as Dictionary).get("max_join_dy_m", 9.0))) <= 0.001
	var iz_ids: Dictionary = {}
	for iz5: Variant in (s5.get("interact_zones", []) as Array):
		if iz5 is Dictionary: iz_ids[str((iz5 as Dictionary).get("id", ""))] = true
	var neu_hits: int = _has_emoji_or_forbidden(s5_raw); rg.clear()
	var ok: bool = (
		dlc_ok and rg_ok and sids.size() >= 6 and int(s5.get("index", -1)) == 5 and float(detail.get("total_length_m", 0.0)) >= 24575.0
		and float(meta.get("distance_km", 0.0)) >= 24.58 and (detail.get("pois", []) as Array).size() >= 60
		and stitch_ok and s4_ret_ok and cout_ok and z15_ok and max_g >= 6.5 and max_g <= 8.2 and sv_ok and neu_hits == 0
		and iz_ids.has("fuel_damri_ql20") and iz_ids.has("rest_chan_deo_baoloc") and iz_ids.has("turnaround_seg05_km01")
		and bool(s5.get("v0227_spatial_verified", false)) and str(s5.get("far_ring_band", "")) == "highland_pass"
		and (s5.get("valley_mist_layers", []) as Array).size() >= 2 and (s5.get("city_blocks", []) as Array).is_empty() and (s5.get("treeline_curtains", []) as Array).is_empty()
	)
	return [ok, "dlc=%s sec=%d len=%.0f pois=%d sel=%d st=%s ret=%s cout=%s gr=%.2f%% sv=(%d/%d) neu=%d" % [
		str(dlc_ok), sids.size(), float(detail.get("total_length_m", 0.0)), (detail.get("pois", []) as Array).size(), sel_cnt, str(stitch_ok), str(s4_ret_ok), str(cout_ok), max_g, int(se1.get("streetview_captures", 0)), shas.size(), neu_hits]]

func _probe_asymmetric_pass(space: PhysicsDirectSpaceState3D, ws: Node, s_probe: float, uphill_side: int) -> bool:
	var sp: Dictionary = ws.call("get_spline_sample_at_s", s_probe) as Dictionary
	var p: Vector3 = sp["pos"] as Vector3; var r: Vector3 = (sp["right"] as Vector3).normalized(); var hw: float = float(sp.get("width_m", 10.6)) * 0.5
	var up_s: float = float(uphill_side); var dn_s: float = -up_s
	var drain_pt: Vector3 = p + r * (up_s * (hw + 0.55))
	var drain_hit: Dictionary = _raycast_mask(space, drain_pt + Vector3(0.0, 2.0, 0.0), drain_pt - Vector3(0.0, 1.5, 0.0), _GC.LAYER_ROAD_TERRAIN)
	var drain_ok: bool = (not drain_hit.is_empty()) and (drain_hit["position"] as Vector3).y <= drain_pt.y - 0.12
	var toe_ok: bool = not _raycast_mask(space, p + r * (up_s * (hw + 0.85)) + Vector3(0.0, 0.48, 0.0), p + r * (up_s * (hw + 2.25)) + Vector3(0.0, 0.48, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
	var dn_rail_ok: bool = not _raycast_mask(space, p + r * (dn_s * (hw + 0.10)) + Vector3(0.0, 0.65, 0.0), p + r * (dn_s * (hw + 0.90)) + Vector3(0.0, 0.65, 0.0), _GC.LAYER_STATIC_PROPS).is_empty()
	return drain_ok and toe_ok and dn_rail_ok

func _test_2_bridge_water_pass_pokes_gateway(s5: Dictionary, scan5: Dictionary, ws: Node, rg: RefCounted, space: PhysicsDirectSpaceState3D) -> Array:
	var br_ok: bool = false
	for brv: Variant in (s5.get("bridge_spans", []) as Array):
		if brv is Dictionary and str((brv as Dictionary).get("id", "")) == "bridge_cau_damre":
			br_ok = absf(float((brv as Dictionary).get("s_end_m", 0.0)) - 42.0) <= 0.6 and absf(float((brv as Dictionary).get("water_y_m", 0.0)) - 218.0) <= 0.2
	var riv_ok: bool = false; var riv_pt: Vector2 = Vector2.ZERO
	for rpv: Variant in (s5.get("river_polygons", []) as Array):
		if rpv is Dictionary and str((rpv as Dictionary).get("id", "")) == "suoi_damre":
			riv_ok = str((rpv as Dictionary).get("bank_style", "")) == "mossy_rip_rap" and absf(float((rpv as Dictionary).get("water_y_m", 0.0)) - 218.0) <= 0.2
			var rpts: Array = (rpv as Dictionary).get("points_xz", []) as Array
			if rpts.size() >= 6:
				var sx: float = 0.0; var sz: float = 0.0
				for pt: Variant in rpts: sx += float((pt as Array)[0]); sz += float((pt as Array)[1])
				riv_pt = Vector2(sx / float(rpts.size()), sz / float(rpts.size()))
	var dm: _DemMesher = _DemMesher.new(); dm.prepare(s5, null)
	var wy_probe: float = dm.get_water_y_at(riv_pt.x, riv_pt.y); dm.clear(); dm = null
	var wy_ok: bool = absf(wy_probe - 218.0) <= 0.25 and _find_placements(s5, "foliage_vn_river_reeds_clump").size() >= 8
	var spans: Array = s5.get("mountain_pass_spans", []) as Array; var rumbles: Array = s5.get("rumble_strips", []) as Array
	var span_ok: bool = spans.size() == 1 and int((spans[0] as Dictionary).get("uphill_side", 0)) == -1 and rumbles.size() >= 3
	var asym_ok: bool = space != null and _probe_asymmetric_pass(space, ws, 24295.0, -1) and _probe_asymmetric_pass(space, ws, 24420.0, -1)
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3; var pokes: int = 0
	if space != null:
		for s_p: int in range(22940, 24581, 40):
			var spp: Dictionary = ws.call("get_spline_sample_at_s", float(s_p)) as Dictionary
			var pp: Vector3 = spp["pos"] as Vector3; var rr: Vector3 = spp["right"] as Vector3
			for lat_p: float in [-4.2, 0.0, 4.2]:
				var pt: Vector3 = pp + rr * lat_p
				var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.16: pokes += 1
		for eid: String in ["sr_damri_fuel_bay", "sr_baoloc_foot_rest_bay", "sr_damri_nguyen_van_cu", "sr_damri_le_thi_pha", "km01_seg05_turnaround_loop"]:
			var elen: float = float(rg.call("get_edge_length", eid))
			for step_i: int in range(9):
				var smp: Dictionary = rg.call("sample_edge_frame", eid, elen * (float(step_i) / 8.0)) as Dictionary
				var pt2: Vector3 = (smp["pos"] as Vector3) - roff
				var rh2: Dictionary = _raycast_mask(space, Vector3(pt2.x, pt2.y + 8.0, pt2.z), Vector3(pt2.x, pt2.y - 2.0, pt2.z), _GC.LAYER_ROAD_TERRAIN)
				if not rh2.is_empty() and float((rh2["position"] as Vector3).y) > pt2.y + 0.24: pokes += 1
	var gw_n: Node3D = (scan5["heroes"] as Dictionary).get("baoloc_foot_gateway_gantry", null) as Node3D; var gw_hits: int = 0
	if gw_n != null and space != null:
		var gxf: Transform3D = gw_n.global_transform
		for lx: float in [-5.5, -2.5, 0.0, 2.5, 5.5]:
			for ly: float in [0.8, 3.0, 5.4]:
				if not _raycast_mask(space, gxf * Vector3(lx, ly, -3.0), gxf * Vector3(lx, ly, 3.0), _GC.LAYER_STATIC_PROPS).is_empty(): gw_hits += 1
	var throat_lamps: int = 0
	for pv: Variant in (s5.get("props", []) as Array):
		if pv is Dictionary and str((pv as Dictionary).get("asset", "")).contains("lamp") and float((pv as Dictionary).get("s_m", 0.0)) >= 24535.0: throat_lamps += 1
	var ok: bool = br_ok and riv_ok and wy_ok and span_ok and asym_ok and pokes == 0 and gw_n != null and gw_hits == 0 and throat_lamps == 0
	return [ok, "br=%s riv=%s wy=%.1f(%s) span=%s asym=%s pokes=%d gw=%s(%d) th_l=%d" % [str(br_ok), str(riv_ok), wy_probe, str(wy_ok), str(span_ok), str(asym_ok), pokes, str(gw_n != null), gw_hits, throat_lamps]]

func _drive_segment(ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, s_from: float, s_target: float, max_ticks: int, lat_off: float = 2.8) -> Array:
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, ws.call("get_clear_lane_transform", s_from, lat_off) as Transform3D, 14)
	var gw0: int = _grounded_count(phys); bus_ctrl.call("set_engine_running", true); bus_ctrl.call("set_auto_gear", _GC.AutoGear.DRIVE); bus_ctrl.call("set_parking_brake", false)
	var cur_s: float = s_from; var min_hp: float = 1.0
	for _t: int in range(max_ticks):
		_ensure_unpaused(); var bpos: Vector3 = phys.global_position
		cur_s = float((ws.call("get_nearest_route_progress", bpos) as Dictionary).get("s_m", cur_s))
		var tgt_s: Dictionary = ws.call("get_spline_sample_at_s", cur_s + 16.0) as Dictionary
		var to_t: Vector3 = ((tgt_s["pos"] as Vector3) + (tgt_s["right"] as Vector3) * lat_off) - bpos
		var fwd: Vector3 = -phys.global_transform.basis.z; var rgt: Vector3 = phys.global_transform.basis.x
		var steer: float = clampf(-atan2(to_t.dot(rgt), maxf(1.0, to_t.dot(fwd))) * 2.5, -0.75, 0.75)
		bus_ctrl.call("set_control_inputs", 1.0, 0.0, steer); await physics_frame
		ws.call("update_focus_position", phys.global_position, false); min_hp = minf(min_hp, float(phys.call("get_integrity_ratio")))
		if cur_s >= s_target: break
	bus_ctrl.call("set_control_inputs", 0.0, 1.0, 0.0); bus_ctrl.call("set_parking_brake", true)
	return [gw0 == 4 and _grounded_count(phys) == 4 and cur_s >= s_target and min_hp >= 0.999, cur_s, min_hp]

func _test_3_live_fuel_rest_and_drives(main_inst: Node, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, fic: Node, env_l: Node) -> Array:
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3; var w_sess: RefCounted = main_inst.get("_world_session") as RefCounted
	# 1. LIVE Fuel Pad (fuel_damri_ql20)
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, _edge_xf(rg, "sr_damri_fuel_bay", 0.50, roff), 18)
	if phys.has_method("set_fuel_ratio"): phys.call("set_fuel_ratio", 0.45)
	elif phys.get("_fuel_liters") != null: phys.set("_fuel_liters", 120.0)
	fic.call("step_interaction", 0.016); var f_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var f_av: bool = str(f_info.get("trigger_id", "")) == "fuel_damri_ql20" and str(f_info.get("kind", "")) == "fuel"
	var f_ex: bool = bool(fic.call("execute_active_interact")) if bool(f_info.get("can_trigger", false)) else true
	var d_fuel: float = float(w_sess.call("compute_offroad_dist_m", phys.global_position, {"lateral_m": 20.0})) if w_sess != null else 99.0
	var fuel_ok: bool = _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999 and f_av and f_ex and d_fuel == 0.0
	# 2. LIVE Rest Bay (rest_chan_deo_baoloc +6h)
	var h0: float = float(env_l.call("get_current_hour_24")); roff = ws.call("get_route_world_offset") as Vector3
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, _edge_xf(rg, "sr_baoloc_foot_rest_bay", 0.50, roff), 18)
	fic.call("step_interaction", 0.016); var r_info: Dictionary = fic.call("get_active_trigger_info") as Dictionary
	var r_av: bool = str(r_info.get("trigger_id", "")) == "rest_chan_deo_baoloc" and str(r_info.get("kind", "")) == "rest" and bool(r_info.get("can_trigger", false))
	var r_ex: bool = bool(fic.call("execute_active_interact")); await process_frame
	var dh: float = fposmod(float(env_l.call("get_current_hour_24")) - h0, 24.0); env_l.call("set_time_preset", _GC.TimePreset.DAY)
	var d_rest: float = float(w_sess.call("compute_offroad_dist_m", phys.global_position, {"lateral_m": 18.0})) if w_sess != null else 99.0
	var rest_ok: bool = _grounded_count(phys) == 4 and float(phys.call("get_integrity_ratio")) >= 0.999 and r_av and r_ex and absf(dh - 6.0) <= 0.15 and d_rest == 0.0
	# 3. Real Bus Drives across n_ml_22920 stitch & Cau Da M'Re / Gateway
	var d1: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 22895.0, 22955.0, 750, 3.0)
	var d2: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 23915.0, 23990.0, 750, 3.0)
	var d3: Array = await _drive_segment(ws, bus_ctrl, phys, hud, 24205.0, 24265.0, 750, 2.8)
	var ok: bool = fuel_ok and rest_ok and bool(d1[0]) and bool(d2[0]) and bool(d3[0])
	return [ok, "fuel=%s(av=%s,off=%.1f) rest=%s(av=%s,dh=%.2f,off=%.1f) d_st=%s(%.0f) d_br=%s(%.0f) d_gw=%s(%.0f)" % [str(fuel_ok), str(f_av), d_fuel, str(rest_ok), str(r_av), dh, d_rest, str(d1[0]), float(d1[1]), str(d2[0]), float(d2[1]), str(d3[0]), float(d3[1])]]

func _test_4_highland_mist_night_prewarmer(main_inst: Node, env_l: Node, bus_ctrl: Node, phys: Node3D) -> Array:
	env_l.call("set_time_preset", _GC.TimePreset.DAY)
	var we: WorldEnvironment = env_l.get_node_or_null("WorldEnvironment") as WorldEnvironment
	var env_res: Environment = we.environment if we != null else null; var mir_env: Environment = env_l.call("get_mirror_environment") as Environment
	env_l.call("set_player_altitude_m", 130.0, true); var f_130: float = float(env_l.call("get_highland_mist_factor"))
	env_l.call("set_player_altitude_m", 254.0, true); var f_hi: float = float(env_l.call("get_highland_mist_factor"))
	var mist_ok: bool = f_130 == 0.0 and f_hi >= 0.95 and env_res != null and (not env_res.volumetric_fog_enabled) and mir_env != null and (not mir_env.fog_enabled)
	env_l.call("set_time_preset", _GC.TimePreset.NIGHT)
	bus_ctrl.call("set_headlights", true); bus_ctrl.call("set_high_beam", true); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN)
	for _nf: int in range(3): await process_frame
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
	var nl: Vector3i = _count_lights(main_inst, Vector3i.ZERO)
	var night_ok: bool = (sun != null and not sun.shadow_enabled) and bool(env_l.call("is_night_shadow_suppressed")) and nl.x == 0 and nl.y <= 2 and nl.z <= 1
	env_l.call("set_time_preset", _GC.TimePreset.DAY); bus_ctrl.call("set_headlights", false); bus_ctrl.call("set_high_beam", false); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF)
	var pw: RefCounted = _Prewarmer.new(); pw.call("build_catalog", false); var pw_tot: int = int(pw.call("get_total_count"))
	for _si: int in range(60):
		if bool((pw.call("step") as Dictionary).get("done", false)): break
		await process_frame
	var pw_w: int = int(pw.call("get_warmed_count")); pw.call("release"); pw = null
	return [mist_ok and night_ok and pw_tot == 86 and pw_w == 86, "mist=%s(130=%.2f,254=%.2f) night=%s(mir=%d,lmp=%d,sp=%d) pw=%d/%d" % [str(mist_ok), f_130, f_hi, str(night_ok), nl.x, nl.y, nl.z, pw_w, pw_tot]]

func _capture_12_baoloc_shots(capture_dir: String, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new(); insp.name = "Seg05Km01InspCam"; insp.fov = 48.0; insp.near = 0.2; insp.far = 2200.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp); var all_ok: bool = true; var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var set_p := func(tp: int, hl: bool, hb: bool, cab_m: int) -> void:
		env_l.call("set_time_preset", tp); bus_ctrl.call("set_headlights", hl); bus_ctrl.call("set_high_beam", hb); bus_ctrl.call("set_cabin_light_mode", cab_m)
	var snap_bus := func(fn: String, xf: Transform3D, mode: int, alt_m: float) -> bool:
		_ensure_unpaused(); insp.current = false
		if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
		if hud != null: hud.visible = true
		env_l.call("set_player_altitude_m", alt_m, true); bus_ctrl.call("teleport_to_transform", xf)
		ws.call("update_focus_position", phys.global_position, true)
		if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
		cam_rig.call("set_camera_mode", mode); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
		for _f: int in range(3): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	var snap_eye := func(fn: String, s_ref: float, eye_w: Vector3, tgt_w: Vector3, alt_m: float) -> bool:
		_ensure_unpaused(); env_l.call("set_player_altitude_m", alt_m, true)
		if hud != null: hud.visible = false
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", maxf(22950.0, s_ref - 55.0), 2.8) as Transform3D)
		ws.call("update_focus_position", eye_w, true); insp.current = true; insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok
	set_p.call(_GC.TimePreset.DAY, false, false, _GC.CabinLightMode.OFF)
	all_ok = all_ok and (await snap_bus.call("01_stitch_damri_entry_1p_day.png", ws.call("get_clear_lane_transform", 22925.0, 3.0) as Transform3D, _GC.CameraMode.COCKPIT_1P, 235.5))
	all_ok = all_ok and (await snap_bus.call("02_damri_town_orchards_3p_day.png", ws.call("get_clear_lane_transform", 23245.0, 3.0) as Transform3D, _GC.CameraMode.CHASE_3P, 228.8))
	all_ok = all_ok and (await snap_bus.call("03_fuel_station_damri_3p_day.png", _edge_xf(rg, "sr_damri_fuel_bay", 0.45, roff), _GC.CameraMode.CHASE_3P, 226.8))
	all_ok = all_ok and (await snap_bus.call("04_cau_damre_suoi_1p_day.png", ws.call("get_clear_lane_transform", 23922.0, 3.0) as Transform3D, _GC.CameraMode.COCKPIT_1P, 228.5))
	var sp_br: Dictionary = ws.call("get_spline_sample_at_s", 23951.0) as Dictionary; var sp_cl: Dictionary = ws.call("get_spline_sample_at_s", 24335.0) as Dictionary; var sp_cl_t: Dictionary = ws.call("get_spline_sample_at_s", 24352.0) as Dictionary
	var sp_bw: Dictionary = ws.call("get_spline_sample_at_s", 24242.0) as Dictionary; var sp_bw_t: Dictionary = ws.call("get_spline_sample_at_s", 24262.0) as Dictionary; var sp_vi: Dictionary = ws.call("get_spline_sample_at_s", 24485.0) as Dictionary
	var sp_ty: Dictionary = ws.call("get_spline_sample_at_s", 24015.0) as Dictionary; var sp_gl: Dictionary = ws.call("get_spline_sample_at_s", 24185.0) as Dictionary; var sp_up: Dictionary = ws.call("get_spline_sample_at_s", 24505.0) as Dictionary; var sp_ra: Dictionary = ws.call("get_spline_sample_at_s", 24395.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("05_cau_damre_river_closeup_day.png", 23951.0, (sp_br["pos"] as Vector3) + (sp_br["right"] as Vector3) * 20.0 + Vector3(0.0, 2.5, 0.0), (sp_br["pos"] as Vector3) + Vector3(0.0, -5.5, 0.0), 228.5))
	all_ok = all_ok and (await snap_bus.call("06_spawn15_rest_station_3p_day.png", _edge_xf(rg, "sr_baoloc_foot_rest_bay", 0.42, roff), _GC.CameraMode.CHASE_3P, 229.8))
	all_ok = all_ok and (await snap_bus.call("07_gateway_gantry_1p_day.png", ws.call("get_clear_lane_transform", 24198.0, 2.8) as Transform3D, _GC.CameraMode.COCKPIT_1P, 231.0))
	all_ok = all_ok and (await snap_eye.call("08_wet_basalt_cliff_closeup_day.png", 24335.0, (sp_cl["pos"] as Vector3) + (sp_cl["right"] as Vector3) * 4.2 + Vector3(0.0, 2.8, 0.0), (sp_cl_t["pos"] as Vector3) - (sp_cl_t["right"] as Vector3) * 8.5 + Vector3(0.0, 4.2, 0.0), 239.0))
	all_ok = all_ok and (await snap_eye.call("09_concrete_buttress_closeup_day.png", 24242.0, (sp_bw["pos"] as Vector3) + (sp_bw["right"] as Vector3) * 5.2 + Vector3(0.0, 2.8, 0.0), (sp_bw_t["pos"] as Vector3) - (sp_bw_t["right"] as Vector3) * 8.2 + Vector3(0.0, 4.2, 0.0), 233.0))
	all_ok = all_ok and (await snap_eye.call("10_valley_mist_massifs_vista_3p_day.png", 24485.0, (sp_vi["pos"] as Vector3) - (sp_vi["right"] as Vector3) * 1.5 + Vector3(0.0, 4.2, 0.0), (sp_vi["pos"] as Vector3) + (sp_vi["right"] as Vector3) * 120.0 + Vector3(0.0, -14.0, 0.0), 250.0))
	all_ok = all_ok and (await snap_eye.call("13_qa_truck_yard_sky_day.png", 24015.0, (sp_ty["pos"] as Vector3) + (sp_ty["right"] as Vector3) * 4.0 + Vector3(0.0, 2.4, 0.0), (sp_ty["pos"] as Vector3) + (sp_ty["right"] as Vector3) * 24.0 + Vector3(0.0, 2.0, 0.0), 229.0))
	all_ok = all_ok and (await snap_eye.call("14_qa_gateway_left_slope_day.png", 24185.0, (sp_gl["pos"] as Vector3) + (sp_gl["right"] as Vector3) * 4.5 + Vector3(0.0, 3.2, 0.0), (sp_gl["pos"] as Vector3) + (sp_gl["forward"] as Vector3) * 46.0 - (sp_gl["right"] as Vector3) * 14.0 + Vector3(0.0, 5.5, 0.0), 230.5))
	all_ok = all_ok and (await snap_eye.call("15_qa_upper_dome_turnaround_day.png", 24505.0, (sp_up["pos"] as Vector3) - (sp_up["right"] as Vector3) * 1.0 + Vector3(0.0, 3.8, 0.0), (sp_up["pos"] as Vector3) + (sp_up["forward"] as Vector3) * 75.0 + (sp_up["right"] as Vector3) * 14.0 + Vector3(0.0, 4.0, 0.0), 252.0))
	all_ok = all_ok and (await snap_eye.call("16_qa_ravine_aerial_mist_day.png", 24395.0, (sp_ra["pos"] as Vector3) + (sp_ra["right"] as Vector3) * 32.0 + Vector3(0.0, 26.0, 0.0), (sp_ra["pos"] as Vector3) + (sp_ra["right"] as Vector3) * 90.0 + Vector3(0.0, -32.0, 0.0), 243.0))
	set_p.call(_GC.TimePreset.SUNSET, false, false, _GC.CabinLightMode.OFF)
	all_ok = all_ok and (await snap_bus.call("11_opening_climb_highland_sunset_3p.png", ws.call("get_clear_lane_transform", 24395.0, 2.6) as Transform3D, _GC.CameraMode.CHASE_3P, 243.0))
	set_p.call(_GC.TimePreset.NIGHT, true, true, _GC.CabinLightMode.FULL_CABIN)
	all_ok = all_ok and (await snap_bus.call("12_opening_climb_night_biled_1p.png", ws.call("get_clear_lane_transform", 24365.0, 2.6) as Transform3D, _GC.CameraMode.COCKPIT_1P, 240.5))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free(); return all_ok

func _test_5_stage23a_assets_pbrs_perf(s5: Dictionary, scan5: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node, is_headless: bool, capture_dir: String) -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog(); var mounted: Dictionary = scan5["mounted"] as Dictionary
	var miss_glb: Array[String] = []; var miss_json: Array[String] = []; var miss_mnt: Array[String] = []
	for ak: String in STAGE23A_ASSETS:
		if not _glb_has_mesh(str(cat_map.get(ak, "")).strip_edges()): miss_glb.append(ak)
		if _find_placements(s5, ak).is_empty(): miss_json.append(ak)
		var short_t: String = ak.replace("hero_", "").replace("kit_vn_", "").replace("tree_vn_", "").replace("forest_vn_", ""); var found_m: bool = false
		for mk: Variant in mounted.keys():
			if str(mk).contains(ak) or str(mk).contains(short_t): found_m = true; break
		if not found_m: miss_mnt.append(ak)
	var sh_map: Dictionary = scan5["shaders"] as Dictionary
	var sh_ok: bool = bool(sh_map.get("basalt_cliff", false)) and bool(sh_map.get("rainforest_giant", false)) and bool(sh_map.get("macro_carpet", false))
	var pbr_ok: bool = true
	for tp: String in STAGE23_PBRS:
		if not ResourceLoader.exists(tp) or not (ResourceLoader.load(tp) is Texture2D): pbr_ok = false; break
	var hq_ok: bool = FileAccess.get_file_as_string("res://assets/world_vn/textures/vn_baoloc_basalt_cliff_normal.png.import").contains("compress/high_quality=true") and FileAccess.get_file_as_string("res://assets/world_vn/textures/vn_baoloc_mossy_bark_normal.png.import").contains("compress/high_quality=true")
	var unc_lots: int = _count_uncurbed_in_lots(s5)
	var peak_dc: int = 0; var peak_prims: int = 0; var sb_prims: int = 0; var peak_vram_mb: float = 0.0; var fps_min: float = 999.0
	if not is_headless:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high"); cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		for sp_s: float in [22940.0, 23270.0, 23780.0, 23951.0, 24040.0, 24210.0, 24420.0]:
			_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 2.8) as Transform3D)
			ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
			var m: Vector3i = await _sample_live_perf(6)
			peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
			fps_min = minf(fps_min, float(Engine.get_frames_per_second()))
		for sb_s: float in [24470.0, 24410.0, 24350.0, 24320.0]:
			_ensure_unpaused(); var xf_sb: Transform3D = ws.call("get_clear_lane_transform", sb_s, -2.6) as Transform3D
			xf_sb.basis = xf_sb.basis.rotated(Vector3.UP, PI); bus_ctrl.call("teleport_to_transform", xf_sb)
			ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
			var ms: Vector3i = await _sample_live_perf(6)
			peak_dc = maxi(peak_dc, ms.x); sb_prims = maxi(sb_prims, ms.y); peak_prims = maxi(peak_prims, ms.y); peak_vram_mb = maxf(peak_vram_mb, float(ms.z) / 1024.0)
		print("  [INFO] Live Vulkan v0.2.28 seg_05 Km01 Bao Loc Foot: peak_DC=%d(<=305) NB/Peak_1P=%d SB_1P=%d(<=335k) peak_VRAM=%.1fMB(<=%.0f) min_FPS=%.1f unc=%d" % [peak_dc, peak_prims, sb_prims, peak_vram_mb, _GC.MAX_VRAM_720P_WORLD_V2_MB, fps_min, unc_lots])
	var cap_ok: bool = true
	if (not is_headless) and (not capture_dir.is_empty()): cap_ok = await _capture_12_baoloc_shots(capture_dir, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l)
	var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and sb_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
	var ok: bool = miss_glb.is_empty() and miss_json.is_empty() and miss_mnt.is_empty() and sh_ok and pbr_ok and hq_ok and unc_lots == 0 and int(scan5["self_cull"]) == 0 and perf_ok and cap_ok
	return [ok, "glb=%s json=%s mnt=%s sh=%s pbr=%s hq=%s unc=%d sc=%d perf=%s(dc=%d,prims=%d,sb=%d,vram=%.1f) cap=%s" % [str(miss_glb), str(miss_json), str(miss_mnt), str(sh_ok), str(pbr_ok), str(hq_ok), unc_lots, int(scan5["self_cull"]), str(perf_ok), peak_dc, peak_prims, sb_prims, peak_vram_mb, str(cap_ok)]]

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [43/43]: v0.2.28 BSVN-047 SEG_05 KM01 BAO LOC FOOT (24.58 km) ===")
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	if not is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED); DisplayServer.window_set_size(Vector2i(1280, 720))
	root.size = Vector2i(1280, 720); await process_frame
	var capture_dir: String = _parse_capture_dir(is_headless); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
	var s4: Dictionary = _load_json(SEG04_JSON); var s5_raw: String = FileAccess.get_file_as_string(SEG05_JSON); var s5: Dictionary = _load_json(SEG05_JSON)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "deo_baoloc_foot", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene; var main_inst: Node = main_ps.instantiate() if main_ps != null else null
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
		await _wait_sectors_loaded(ws, PackedStringArray([SEG05_ID]), 8000)
		var scan5: Dictionary = {"mounted": {}, "heroes": {}, "shaders": {}, "road_meshes": {}, "self_cull": 0, "valley_mist_nodes": 0}
		_scan_sector(ss.call("get_sector_node", SEG05_ID) as Node, scan5)
		t2_res = _test_2_bridge_water_pass_pokes_gateway(s5, scan5, ws, rg, phys.get_world_3d().direct_space_state)
		t3_res = await _test_3_live_fuel_rest_and_drives(main_inst, ws, rg, bus_ctrl, phys, hud, fic, env_l)
		t4_res = await _test_4_highland_mist_night_prewarmer(main_inst, env_l, bus_ctrl, phys)
		t5_res = await _test_5_stage23a_assets_pbrs_perf(s5, scan5, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l, is_headless, capture_dir)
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
	var t1_res: Array = _test_1_stitch_grades_zone15_survey(dc, s4, s5, s5_raw)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Test 1: n_ml_22920 flush stitch, seg_04 turnaround retired, 24.58km rt01 (6 sectors), Zone #15 deo_baoloc_foot, +6.5-8.2% climb, n_ml_24580, survey_evidence & highland_pass/mist", bool(t1_res[0]), str(t1_res[1]))
	_check("Test 2: Cau Da M'Re & Suoi Da M'Re get_water_y_at(218m) + reeds, MountainPassMesher asymmetric climb + 3 rumbles, 0 DEM pokes & clear Gateway gantry", bool(t2_res[0]), str(t2_res[1]))
	_check("Test 3: LIVE Fuel (fuel_damri_ql20) + LIVE Rest (rest_chan_deo_baoloc +6h) + flat_terrace offroad & real bus drives across stitch/bridge/gateway", bool(t3_res[0]), str(t3_res[1]))
	_check("Test 4: Highland Altitude Mist (0.0 at 130m, >=0.95 at 254m, no vol/mirror fog), Night lighting invariants & ShaderPrewarmer 86/86", bool(t4_res[0]), str(t4_res[1]))
	_check("Test 5: 6/6 Stage-23A GLBs + 5/5 Stage-23 PBRs (HQ normals), granite/foliage shaders, Live Vulkan budgets/12 captures & 0 orphans", bool(t5_res[0]) and orphan_delta == 0, "%s orph_delta=%d" % [str(t5_res[1]), orphan_delta])
	print("=== BSVN SEG_05 KM01 BAO LOC FOOT SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
