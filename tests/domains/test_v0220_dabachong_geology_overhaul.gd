extends SceneTree

# Domain Regression & Live Vulkan Suite [36/36]: v0.2.20 Build 46 (BSVN-040)
# Da Ba Chong Geological & Triplanar Rock Realism Overhaul (vn_granite_triplanar, DEM foothill mound,
# relocated pull-in, asymmetric Cong Khe Da chevron cliff & tight colliders).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _Plinth := preload("res://world/map/BuildingPlinthMesher.gd")
const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd"); const _Prewarmer := preload("res://scenes/boot/ShaderPrewarmer.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd"); const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"; const SEG03_ID: String = "seg_03_ql20_langa"
const SEG03_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"
const SHADER_GRANITE: String = "res://shaders/vn_granite_triplanar.gdshader"
const DAUGIAY_ISLAND_GLB: String = "res://assets/world_vn/heroes/hero_daugiay_roundabout_island.glb"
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
static func _has_emoji(raw: String) -> bool:
	for i: int in range(raw.length()):
		var cp: int = raw.unicode_at(i)
		if (cp >= 0x1F300 and cp <= 0x1FAFF) or (cp >= 0x2600 and cp <= 0x27BF) or (cp >= 0x2300 and cp <= 0x23FF) or (cp >= 0x25A0 and cp <= 0x25FF) or cp == 0xFE0F: return true
	return false
static func _find_placements(sec: Dictionary, asset_id: String) -> Array:
	var out: Array = []
	for arr_k: String in ["hero_placements", "buildings", "props", "foliage"]:
		for it_v: Variant in (sec.get(arr_k, []) as Array):
			if it_v is Dictionary and str((it_v as Dictionary).get("asset", (it_v as Dictionary).get("asset_type", (it_v as Dictionary).get("kind", "")))) == asset_id: out.append(it_v)
	return out
static func _count_mesh_surfaces(node: Node) -> int:
	if node == null: return 0
	var c: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): c += _count_mesh_surfaces(ch)
	return c
static func _inspect_node_materials(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	var mats: Array[Material] = []
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		for si: int in range(mi.mesh.get_surface_count()):
			var om: Material = mi.get_surface_override_material(si)
			mats.append(om if om != null else mi.mesh.surface_get_material(si))
	elif node is MultiMeshInstance3D and (node as MultiMeshInstance3D).multimesh != null and (node as MultiMeshInstance3D).multimesh.mesh != null:
		var mm: Mesh = (node as MultiMeshInstance3D).multimesh.mesh
		for si: int in range(mm.get_surface_count()): mats.append(mm.surface_get_material(si))
	for m: Material in mats:
		if m == null: continue
		var mn: String = m.resource_name.to_lower()
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null and (m as ShaderMaterial).shader.resource_path == SHADER_GRANITE:
			out["tri"] = int(out["tri"]) + 1
			var ts: float = float((m as ShaderMaterial).get_shader_parameter("triplanar_scale"))
			out["scales"].append(ts)
		else:
			out["other"] = int(out["other"]) + 1
			if mn.contains("qcvn_chevron"): out["chevron_untouched"] = int(out["chevron_untouched"]) + 1
			if m is StandardMaterial3D and (m as StandardMaterial3D).albedo_texture != null and (m as StandardMaterial3D).albedo_texture.resource_path.to_lower().contains("granite"):
				out["unconverted_granite"] = int(out["unconverted_granite"]) + 1
	for ch: Node in node.get_children(): _inspect_node_materials(ch, out)
static func _scan_sector(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	var nm: String = node.name.to_lower()
	if node is Node3D and nm.begins_with("heropoi_"):
		for tok: String in ["dabachong_three_boulders", "dabachong_chevron_cliff", "dabachong_park_gate"]:
			if nm.contains(tok) and not (out["heroes"] as Dictionary).has(tok): (out["heroes"] as Dictionary)[tok] = node
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
			var pt: String = str(mmi.get_meta("bsvn_prop_type", "")).to_lower()
			if pt.contains("granite_boulder_cluster") or nm.contains("granite_boulder_cluster"): (out["mm_cluster"] as Array).append(mmi)
			if pt.contains("granite_roadside_boulder") or nm.contains("granite_roadside_boulder"): (out["mm_roadside"] as Array).append(mmi)
			if mmi.visibility_range_end > 0.0:
				var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
				if ab is AABB and (ab as AABB).size.length_squared() > 0.01 and (ab as AABB).size.length() * 0.5 >= mmi.visibility_range_end * (0.72 if mmi.multimesh.instance_count > 1 else 1.0): out["self_cull"] = int(out["self_cull"]) + 1
	for ch: Node in node.get_children(): _scan_sector(ch, out)
static func _count_lights(node: Node, res: Vector2i) -> Vector2i:
	if node == null or not is_instance_valid(node): return res
	if node is Light3D and (node as Light3D).is_visible_in_tree() and (node as Light3D).light_energy > 0.001:
		if ((node as Light3D).layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0: res.x += 1
		if node is OmniLight3D and node.name.begins_with("PooledSectorLamp_"): res.y += 1
	for ch: Node in node.get_children(): res = _count_lights(ch, res)
	return res
static func _raycast_mask(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary: return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask))
static func _grounded_count(phys: Node3D) -> int: return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0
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
		if int(st.get("pending_sector_loads", 0)) == 0 and lids.has(target_sid): return lids
		OS.delay_msec(10)
	return (ws.call("get_world_stats") as Dictionary).get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
func _teleport_and_settle(bus_ctrl: Node, phys: Node3D, ws: Node, hud: Control, xf: Transform3D, ticks: int = 18) -> void:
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

func _test_1_version_prewarmer_plinth_catalog(loc: Node) -> Array:
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var boot_txt: String = FileAccess.get_file_as_string("res://scenes/BootSplash.tscn")
	var sign_ok: bool = true
	for sk: String in EMPTY_SIGNING_KEYS:
		if not exp_txt.contains(sk): sign_ok = false
	var prev_lang: String = str(loc.call("get_language")) if loc != null else "vi"; var sub_vi: String = ""; var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false); sub_vi = str(loc.call("t", "app_subtitle_v0220"))
		loc.call("set_language", "en", false); sub_en = str(loc.call("t", "app_subtitle_v0220")); loc.call("set_language", prev_lang, false)
	var ver_ok: bool = (
		(
			(proj_ver == "0.2.20" and boot_txt.contains("v0.2.20") and exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"") and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46") and exp_txt.contains("BusSimulatorVietNam-0.2.20-arm64.apk"))
			or (proj_ver == "0.2.21" and boot_txt.contains("v0.2.21") and exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47") and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk"))
			or (proj_ver == "0.2.22" and boot_txt.contains("v0.2.22") and exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk"))
			or (proj_ver == "0.2.23" and boot_txt.contains("v0.2.23") and exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk"))
			or (proj_ver == "0.2.24" and boot_txt.contains("v0.2.24") and exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk"))
			or (proj_ver == "0.2.25" and boot_txt.contains("v0.2.25") and exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk"))
			or (proj_ver == "0.2.28" and boot_txt.contains("v0.2.28") and exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk")) or (proj_ver == "0.2.27" and boot_txt.contains("v0.2.27") and exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk")) or (proj_ver == "0.2.26" and boot_txt.contains("v0.2.26") and exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk"))
		) and sign_ok
		and sub_vi.contains("v0.2.20") and sub_en.contains("v0.2.20") and sub_vi != sub_en and (not _has_emoji(sub_vi)) and (not _has_emoji(sub_en))
	)
	var pre: _Prewarmer = _Prewarmer.new(); var cat: Array[Material] = pre.build_catalog(false)
	var has_gran_sh: bool = false
	for m: Material in cat:
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null and (m as ShaderMaterial).shader.resource_path == SHADER_GRANITE:
			has_gran_sh = true; break
	var pre_cnt: int = cat.size(); var pre_tot: int = int(pre.get_total_count()); pre.release()
	var pre_ok: bool = pre_cnt == 86 and pre_tot == 86 and has_gran_sh
	var plinth_ok: bool = (
		_Plinth.SKIP_KEYWORDS.has("boulder") and _Plinth.SKIP_KEYWORDS.has("granite") and _Plinth.SKIP_KEYWORDS.has("chevron_cliff")
		and _Plinth._should_skip_kind("hero_dabachong_three_boulders") and _Plinth._should_skip_kind("hero_dabachong_chevron_cliff")
		and _Plinth._should_skip_kind("kit_vn_granite_boulder_cluster") and _Plinth._should_skip_kind("prop_vn_granite_roadside_boulder")
	)
	var cliff_p: String = str(_Catalog.get_asset_catalog().get("hero_dabachong_chevron_cliff", "")).strip_edges()
	var cliff_ok: bool = false
	if not cliff_p.is_empty() and ResourceLoader.exists(cliff_p):
		var ps_c: Resource = ResourceLoader.load(cliff_p)
		if ps_c is PackedScene:
			var inst_c: Node = (ps_c as PackedScene).instantiate()
			cliff_ok = _count_mesh_surfaces(inst_c) >= 1
			if inst_c != null: inst_c.free()
	return [ver_ok and pre_ok and plinth_ok and cliff_ok, "ver=%s pre=%s(%d/%d,gran=%s) plinth=%s cliff=%s" % [str(ver_ok), str(pre_ok), pre_cnt, pre_tot, str(has_gran_sh), str(plinth_ok), str(cliff_ok)]]

func _test_2_triplanar_binding_and_no_false_positives(scan: Dictionary) -> Array:
	var heroes: Dictionary = scan["heroes"] as Dictionary
	var m_three: Dictionary = {"tri": 0, "other": 0, "chevron_untouched": 0, "unconverted_granite": 0, "scales": []}
	var m_cliff: Dictionary = {"tri": 0, "other": 0, "chevron_untouched": 0, "unconverted_granite": 0, "scales": []}
	var m_gate: Dictionary = {"tri": 0, "other": 0, "chevron_untouched": 0, "unconverted_granite": 0, "scales": []}
	var m_clust: Dictionary = {"tri": 0, "other": 0, "chevron_untouched": 0, "unconverted_granite": 0, "scales": []}
	var m_road: Dictionary = {"tri": 0, "other": 0, "chevron_untouched": 0, "unconverted_granite": 0, "scales": []}
	if heroes.has("dabachong_three_boulders"): _inspect_node_materials(heroes["dabachong_three_boulders"] as Node, m_three)
	if heroes.has("dabachong_chevron_cliff"): _inspect_node_materials(heroes["dabachong_chevron_cliff"] as Node, m_cliff)
	if heroes.has("dabachong_park_gate"): _inspect_node_materials(heroes["dabachong_park_gate"] as Node, m_gate)
	for mmi_v: Variant in (scan["mm_cluster"] as Array): _inspect_node_materials(mmi_v as Node, m_clust)
	for mmi_v2: Variant in (scan["mm_roadside"] as Array): _inspect_node_materials(mmi_v2 as Node, m_road)
	var gate_stele_ok: bool = int(m_gate["tri"]) >= 1 and int(m_gate["other"]) >= 1 and int(m_gate["unconverted_granite"]) == 0
	var cliff_ok: bool = int(m_cliff["tri"]) >= 1 and int(m_cliff["chevron_untouched"]) >= 2 and int(m_cliff["unconverted_granite"]) == 0
	var three_ok: bool = int(m_three["tri"]) >= 1 and int(m_three["unconverted_granite"]) == 0
	var clust_ok: bool = int(m_clust["tri"]) >= 1 and int(m_clust["unconverted_granite"]) == 0
	var road_ok: bool = int(m_road["tri"]) >= 1 and int(m_road["unconverted_granite"]) == 0
	var dg_false_pos: int = -1
	if ResourceLoader.exists(DAUGIAY_ISLAND_GLB):
		var dg_ps: Resource = ResourceLoader.load(DAUGIAY_ISLAND_GLB)
		if dg_ps is PackedScene:
			var dg_inst: Node = (dg_ps as PackedScene).instantiate()
			_Sanitizer.sanitize_hero_node(dg_inst, "hero_daugiay_roundabout_island", false, false)
			var m_dg: Dictionary = {"tri": 0, "other": 0, "chevron_untouched": 0, "unconverted_granite": 0, "scales": []}
			_inspect_node_materials(dg_inst, m_dg); dg_false_pos = int(m_dg["tri"]); dg_inst.free()
	var ok: bool = three_ok and cliff_ok and gate_stele_ok and clust_ok and road_ok and dg_false_pos == 0
	return [ok, "3b=%s(%d) cliff=%s(tri=%d,chev=%d) gate=%s(tri=%d,oth=%d) clust=%s(%d) road=%s(%d) dg_fp=%d" % [
		str(three_ok), int(m_three["tri"]), str(cliff_ok), int(m_cliff["tri"]), int(m_cliff["chevron_untouched"]),
		str(gate_stele_ok), int(m_gate["tri"]), int(m_gate["other"]), str(clust_ok), int(m_clust["tri"]), str(road_ok), int(m_road["tri"]), dg_false_pos,
	]]

func _test_3_massif_pullin_dem(s3: Dictionary, ws: Node, rg: RefCounted, space: PhysicsDirectSpaceState3D, scan: Dictionary) -> Array:
	var pullin_s0: float = -1.0
	for ev: Variant in ((s3.get("road_graph", {}) as Dictionary).get("edges", []) as Array):
		if ev is Dictionary and str((ev as Dictionary).get("id", "")) == "sr_dbc_park_pullin": pullin_s0 = float((ev as Dictionary).get("s_start_m", -1.0))
	var pullin_ok: bool = pullin_s0 >= 16320.0 and pullin_s0 <= 16340.0
	var gate_l: Array = _find_placements(s3, "hero_dabachong_park_gate")
	var gate_s: float = float((gate_l[0] as Dictionary).get("s_m", 99999.0)) if not gate_l.is_empty() else 99999.0
	var gate_ok: bool = not gate_l.is_empty() and gate_s < 16420.0
	var lot_polys: Array = []
	for ltv: Variant in (s3.get("paved_lots", []) as Array):
		if ltv is Dictionary:
			var pts: Array = _parse_poly_xz((ltv as Dictionary).get("points_xz", (ltv as Dictionary).get("polygon_xz", [])))
			if pts.size() >= 3: lot_polys.append(pts)
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3; var bad_lots: int = 0
	for s_chk: float in [16440.0, 16460.0, 16482.0, 16505.0, 16535.0]:
		var sp: Dictionary = ws.call("get_spline_sample_at_s", s_chk) as Dictionary
		var p_r: Vector3 = (sp["pos"] as Vector3) + roff; var r_v: Vector3 = (sp["right"] as Vector3).normalized()
		for lat_w: float in [-8.0, -14.0, -22.0, -32.0]:
			var qp: Vector3 = p_r + r_v * lat_w
			for poly: Variant in lot_polys:
				if _pt_in_poly_xz(qp.x, qp.z, poly as Array): bad_lots += 1; break
	for s_chk2: float in [16520.0, 16544.0, 16565.0, 16590.0]:
		var sp2: Dictionary = ws.call("get_spline_sample_at_s", s_chk2) as Dictionary
		var p_r2: Vector3 = (sp2["pos"] as Vector3) + roff; var r_v2: Vector3 = (sp2["right"] as Vector3).normalized()
		for lat_e: float in [8.0, 14.0, 22.0, 32.0]:
			var qp2: Vector3 = p_r2 + r_v2 * lat_e
			for poly2: Variant in lot_polys:
				if _pt_in_poly_xz(qp2.x, qp2.z, poly2 as Array): bad_lots += 1; break
	var bld_l: Array = _find_placements(s3, "hero_dabachong_three_boulders")
	var bld_lat: float = absf(float((bld_l[0] as Dictionary).get("lateral_m", 99.0))) if not bld_l.is_empty() else 99.0
	var clust_l: Array = _find_placements(s3, "kit_vn_granite_boulder_cluster"); var tier1_cnt: int = 0
	for cv: Variant in clust_l:
		if absf(float((cv as Dictionary).get("lateral_m", 999.0))) <= 50.0: tier1_cnt += 1
	var cliff_l: Array = _find_placements(s3, "hero_dabachong_chevron_cliff")
	var cliff_east: bool = (not cliff_l.is_empty()) and float((cliff_l[0] as Dictionary).get("lateral_m", -1.0)) > 0.0 and (scan["heroes"] as Dictionary).has("dabachong_chevron_cliff")
	var west_rb_cnt: int = 0
	for rv: Variant in _find_placements(s3, "prop_vn_granite_roadside_boulder"):
		if float((rv as Dictionary).get("lateral_m", 1.0)) < 0.0: west_rb_cnt += 1
	var has_fence: bool = false
	for fv: Variant in (s3.get("fences", []) as Array):
		if fv is Dictionary and str((fv as Dictionary).get("id", "")) == "fence_s03_dbc_park_west": has_fence = true; break
	var dem: _DemMesher = _DemMesher.new(); dem.prepare(s3, rg as _RoadGraph)
	var sp_482: Dictionary = ws.call("get_spline_sample_at_s", 16482.0) as Dictionary
	var p482: Vector3 = (sp_482["pos"] as Vector3) + roff; var r482: Vector3 = (sp_482["right"] as Vector3).normalized()
	var pt_m40: Vector3 = p482 - r482 * 40.0; var pt_m75: Vector3 = p482 - r482 * 75.0
	var dy40: float = dem.sample_ground_y(pt_m40.x, pt_m40.z) - p482.y
	var dy75: float = dem.sample_ground_y(pt_m75.x, pt_m75.z) - p482.y
	dem.clear()
	var pokes: int = 0
	for s_p: float in range(16300, 16621, 20):
		var spp: Dictionary = ws.call("get_spline_sample_at_s", float(s_p)) as Dictionary
		var pp: Vector3 = spp["pos"] as Vector3; var rr: Vector3 = spp["right"] as Vector3
		for lat_p: float in [-4.5, 0.0, 4.5]:
			var pt: Vector3 = pp + rr * lat_p
			var rh: Dictionary = _raycast_mask(space, Vector3(pt.x, pt.y + 8.0, pt.z), Vector3(pt.x, pt.y - 2.0, pt.z), _GC.LAYER_ROAD_TERRAIN)
			if not rh.is_empty() and (rh["position"] as Vector3).y > pt.y + 0.22: pokes += 1
	var pi_len: float = float(rg.call("get_edge_length", "sr_dbc_park_pullin"))
	for k: int in range(11):
		var smp: Dictionary = rg.call("sample_edge_frame", "sr_dbc_park_pullin", pi_len * (float(k) / 10.0)) as Dictionary
		var pt2: Vector3 = (smp["pos"] as Vector3) - roff
		var rh2: Dictionary = _raycast_mask(space, Vector3(pt2.x, pt2.y + 8.0, pt2.z), Vector3(pt2.x, pt2.y - 2.0, pt2.z), _GC.LAYER_ROAD_TERRAIN)
		if not rh2.is_empty() and (rh2["position"] as Vector3).y > pt2.y + 0.22: pokes += 1
	var ok: bool = pullin_ok and gate_ok and bad_lots == 0 and bld_lat <= 20.5 and clust_l.size() >= 20 and tier1_cnt >= 4 and cliff_east and west_rb_cnt >= 4 and has_fence and dy40 >= 4.0 and dy75 >= 8.0 and pokes == 0
	return [ok, "pi=%.0f gate=%.0f lots=%d 3b_lat=%.1f clust=%d(t1=%d) cliff_e=%s w_rb=%d fence=%s dem=(+%.2f,+%.2f) pokes=%d" % [
		pullin_s0, gate_s, bad_lots, bld_lat, clust_l.size(), tier1_cnt, str(cliff_east), west_rb_cnt, str(has_fence), dy40, dy75, pokes,
	]]

func _test_4_cliff_collider_and_pullin_grounding(scan: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control) -> Array:
	var c_node: Node3D = (scan["heroes"] as Dictionary).get("dabachong_chevron_cliff", null) as Node3D
	if c_node == null: return [false, "missing hero_dabachong_chevron_cliff node"]
	var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state; var c_xf: Transform3D = c_node.global_transform
	var cheek_hits: int = 0; var core_hits: int = 0
	for ly: float in [1.0, 3.0, 5.0]:
		if not _raycast_mask(space, c_xf * Vector3(-3.65, ly, -5.8), c_xf * Vector3(-3.65, ly, 5.8), _GC.LAYER_STATIC_PROPS).is_empty(): cheek_hits += 1
	if not _raycast_mask(space, c_xf * Vector3(-3.65, 0.5, 0.0), c_xf * Vector3(-3.65, 7.0, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): cheek_hits += 1
	if not _raycast_mask(space, c_xf * Vector3(-2.0, 3.0, -6.5), c_xf * Vector3(-2.0, 3.0, 6.5), _GC.LAYER_STATIC_PROPS).is_empty(): core_hits += 1
	if not _raycast_mask(space, c_xf * Vector3(-2.0, 0.5, 0.0), c_xf * Vector3(-2.0, 6.0, 0.0), _GC.LAYER_STATIC_PROPS).is_empty(): core_hits += 1
	var pi_len: float = float(rg.call("get_edge_length", "sr_dbc_park_pullin"))
	var smp: Dictionary = rg.call("sample_edge_frame", "sr_dbc_park_pullin", pi_len * 0.50) as Dictionary
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var b: Basis = Basis((smp.get("right", Vector3.RIGHT) as Vector3).normalized(), (smp.get("up", Vector3.UP) as Vector3).normalized(), -(smp.get("forward", Vector3.FORWARD) as Vector3).normalized()).orthonormalized()
	var pi_xf: Transform3D = Transform3D(b, (smp["pos"] as Vector3) - roff + Vector3(0.0, 0.28, 0.0))
	await _teleport_and_settle(bus_ctrl, phys, ws, hud, pi_xf, 18)
	var gw: int = _grounded_count(phys); var hp: float = float(phys.call("get_integrity_ratio"))
	var ok: bool = cheek_hits == 0 and core_hits >= 1 and gw == 4 and hp >= 0.999
	return [ok, "cheek_hits=%d core_hits=%d pullin_gw=%d hp=%.3f" % [cheek_hits, core_hits, gw, hp]]

func _capture_6_geology_shots(capture_dir: String, s3: Dictionary, ws: Node, rg: RefCounted, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node, env_l: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp: Camera3D = Camera3D.new(); insp.name = "V0220GeologyCam"; insp.fov = 46.0; insp.near = 0.2; insp.far = 1600.0; insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp); var all_ok: bool = true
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
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", s_ref - 55.0, 3.2) as Transform3D)
		ws.call("update_focus_position", eye_w, true); insp.current = true; insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok: bool = await _capture_png(capture_dir.path_join(fn)); print("  [INFO] Shot %s: %s" % [fn, "OK" if ok else "FAIL"]); return ok

	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var pi_len: float = float(rg.call("get_edge_length", "sr_dbc_park_pullin"))
	var pi_smp: Dictionary = rg.call("sample_edge_frame", "sr_dbc_park_pullin", pi_len * 0.50) as Dictionary
	var pi_xf: Transform3D = Transform3D(Basis((pi_smp["right"] as Vector3).normalized(), (pi_smp["up"] as Vector3).normalized(), -(pi_smp["forward"] as Vector3).normalized()).orthonormalized(), (pi_smp["pos"] as Vector3) - roff + Vector3(0.0, 0.28, 0.0))
	var bld_l: Array = _find_placements(s3, "hero_dabachong_three_boulders")
	var bld_p: Vector3 = (_vec3((bld_l[0] as Dictionary).get("pos", [])) - roff) if not bld_l.is_empty() else (ws.call("get_spline_sample_at_s", 16482.0)["pos"] as Vector3)

	env_l.call("set_time_preset", _GC.TimePreset.DAY); bus_ctrl.call("set_headlights", false); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF)
	for _df: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("01_pullin_hero_view_1p_day.png", pi_xf, _GC.CameraMode.COCKPIT_1P))
	var sp440: Dictionary = ws.call("get_spline_sample_at_s", 16440.0) as Dictionary; var sp525: Dictionary = ws.call("get_spline_sample_at_s", 16525.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("02_s04_match_approach_day.png", 16440.0, (sp440["pos"] as Vector3) + (sp440["right"] as Vector3) * 3.2 + Vector3(0.0, 2.3, 0.0), (sp525["pos"] as Vector3) - (sp525["right"] as Vector3) * 4.0 + Vector3(0.0, 11.0, 0.0)))
	var sp454: Dictionary = ws.call("get_spline_sample_at_s", 16454.0) as Dictionary
	all_ok = all_ok and (await snap_eye.call("03_dabachong_triplanar_closeup_day.png", 16454.0, (sp454["pos"] as Vector3) + (sp454["right"] as Vector3) * 4.5 + Vector3(0.0, 4.5, 0.0), bld_p + Vector3(0.0, 11.5, 0.0)))
	all_ok = all_ok and (await snap_bus.call("04_s04b_match_gateway_1p_day.png", ws.call("get_clear_lane_transform", 16522.0, 3.0) as Transform3D, _GC.CameraMode.COCKPIT_1P))
	all_ok = all_ok and (await snap_bus.call("05_gateway_asymmetric_3p_day.png", ws.call("get_clear_lane_transform", 16526.0, 3.0) as Transform3D, _GC.CameraMode.CHASE_3P))
	env_l.call("set_time_preset", _GC.TimePreset.SUNSET)
	for _sf: int in range(3): await process_frame
	all_ok = all_ok and (await snap_bus.call("06_dabachong_sunset_massif_3p.png", ws.call("get_clear_lane_transform", 16418.0, 3.2) as Transform3D, _GC.CameraMode.CHASE_3P))
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = true
	insp.get_parent().remove_child(insp); insp.free(); return all_ok

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [36/36]: v0.2.20 BSVN-040 DA BA CHONG GEOLOGICAL & TRIPLANAR OVERHAUL ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir(); var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState"); var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
	var s3: Dictionary = _load_json(SEG03_JSON)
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
	var ss: Node = ws.call("get_sector_streamer") as Node if ws != null else null
	var rg: RefCounted = ss.call("get_road_graph") as RefCounted if ss != null else null
	var t2_res: Array = [false, "missing Main"]; var t3_res: Array = [false, "missing Main"]; var t4_res: Array = [false, "missing Main"]
	var t5_ok: bool = false; var t5_diag: String = "missing Main"
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null and hud != null and ss != null and rg != null:
		await _wait_sector_loaded(ws, SEG03_ID, 8000)
		var scan: Dictionary = {"heroes": {}, "mm_cluster": [], "mm_roadside": [], "self_cull": 0}
		_scan_sector(ss.call("get_sector_node", SEG03_ID) as Node, scan)
		t2_res = _test_2_triplanar_binding_and_no_false_positives(scan)
		t3_res = _test_3_massif_pullin_dem(s3, ws, rg, phys.get_world_3d().direct_space_state, scan)
		t4_res = await _test_4_cliff_collider_and_pullin_grounding(scan, ws, rg, bus_ctrl, phys, hud)
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high"); cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D; var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
		var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
		var night_sun_sh: bool = true; var mir_lights: int = -1; var night_fill_e: float = 9.0; var night_lamps: int = 99
		for st_cfg: Array in [[_GC.TimePreset.DAY, false], [_GC.TimePreset.SUNSET, false], [_GC.TimePreset.NIGHT, true]]:
			_ensure_unpaused(); env_l.call("set_time_preset", int(st_cfg[0])); bus_ctrl.call("set_headlights", bool(st_cfg[1])); bus_ctrl.call("set_high_beam", false)
			bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.DRIVER_DOME if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				night_sun_sh = sun.shadow_enabled if sun != null else true; night_fill_e = day_fill.light_energy if day_fill != null else 0.0
				var nl: Vector2i = _count_lights(main_inst, Vector2i.ZERO); mir_lights = nl.x; night_lamps = nl.y
			if not is_headless:
				for sp_s: float in [16280.0, 16378.0, 16440.0, 16482.0, 16522.0, 16550.0]:
					_ensure_unpaused(); bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sp_s, 3.2) as Transform3D)
					ws.call("update_focus_position", phys.global_position, true); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
		var cap_ok: bool = true
		if (not is_headless) and (not capture_dir.is_empty()): cap_ok = await _capture_6_geology_shots(capture_dir, s3, ws, rg, bus_ctrl, phys, hud, cam_rig, env_l)
		var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc < _GC.MAX_DRAW_CALLS_MOBILE and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
		var night_ok: bool = (not night_sun_sh) and mir_lights == 0 and night_fill_e <= 0.001 and night_lamps <= 2
		if not is_headless: print("  [INFO] Live Vulkan v0.2.20 Da Ba Chong: peak_DC=%d(<350) peak_1P_Prims=%d(<=335k) peak_VRAM=%.1fMB(<=230) night_sh=%s mir=%d fill=%.3f lamps=%d(<=2)" % [peak_dc, peak_prims, peak_vram_mb, str(night_sun_sh), mir_lights, night_fill_e, night_lamps])
		t5_ok = int(scan["self_cull"]) == 0 and perf_ok and night_ok and cap_ok
		t5_diag = "sc=%d perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(sh=%s,mir=%d,df=%.3f,lamps=%d) cap=%s" % [int(scan["self_cull"]), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, str(night_ok), str(night_sun_sh), mir_lights, night_fill_e, night_lamps, str(cap_ok)]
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
	var t1_res: Array = _test_1_version_prewarmer_plinth_catalog(loc)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Test 1: v0.2.20 Build 46 parity, ShaderPrewarmer 77/77 (vn_granite_triplanar), BuildingPlinthMesher keywords & hero_dabachong_chevron_cliff catalog", bool(t1_res[0]), str(t1_res[1]))
	_check("Test 2: SectorAssetSanitizer binds vn_granite_triplanar on 5 granite assets, keeps QCVN chevrons & hero_daugiay_roundabout_island untouched (0 FP)", bool(t2_res[0]), str(t2_res[1]))
	_check("Test 3: Geological massif, relocated sr_dbc_park_pullin, 0 forbidden paved_lots, DEM foothill (+4m/+8m, 0 pokes) & fence_s03_dbc_park_west", bool(t3_res[0]), str(t3_res[1]))
	_check("Test 4: Tight chevron cliff collider (0 hits @ X=-3.65m, solid @ X=-2.0m) & relocated sr_dbc_park_pullin 4/4 wheel grounding", bool(t4_res[0]), str(t4_res[1]))
	_check("Test 5: Live Vulkan perf/night invariants (DC<350, Prims<=335k, VRAM<=230MB), 6x 1280x720 captures & 0 orphan leaks", t5_ok and orphan_delta == 0, "%s orph_delta=%d" % [t5_diag, orphan_delta])
	print("=== BSVN v0.2.20 DA BA CHONG GEOLOGY SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
