extends SceneTree

# Domain Regression & Live Vulkan Suite [41/41]: v0.2.25 BSVN-045 seg_01-seg_02b Rev 6.6 Overhaul
# (Stage-21 Urban/KCN GLBs, Belt-1 shadows, banana ground-snap, float32-safe hash21, aerial_elev,
# RiverBridgeBuilder soffit bounce & abutment cap, seg_01/seg_02/seg_02b invariants, Live Vulkan perf).
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan.

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")
const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG01_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json"
const SEG02_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"
const STAGE21_ASSETS: PackedStringArray = [
	"kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b",
	"kit_vn_ql1a_highway_showroom", "kit_vn_kcn_rev66_factory_complex",
]
const LOCKED_CONN_5200: Vector3 = Vector3(3762.94, 9.2, -3189.51)
const LOCKED_CONN_8000: Vector3 = Vector3(5611.784, 16.2, -5244.295)
const LOCKED_CONN_13000: Vector3 = Vector3(7840.203, 39.0, -8986.945)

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

static func _count_mesh_surfaces(node: Node) -> int:
	if node == null: return 0
	var c: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): c += _count_mesh_surfaces(ch)
	return c

static func _extract_poly_list(items: Array, filter_km05: bool = false) -> Array[PackedVector2Array]:
	var out: Array[PackedVector2Array] = []
	for iv: Variant in items:
		if not (iv is Dictionary): continue
		var d: Dictionary = iv as Dictionary
		if filter_km05 and not str(d.get("id", "")).to_lower().contains("km05"): continue
		var raw: Variant = d.get("points_xz", d.get("polygon_xz", d.get("xz", [])))
		if not (raw is Array) or (raw as Array).size() < 3: continue
		var poly: PackedVector2Array = PackedVector2Array()
		for pv: Variant in (raw as Array):
			if pv is Array and (pv as Array).size() >= 2:
				var pa: Array = pv as Array
				poly.append(Vector2(float(pa[0]), float(pa[pa.size() - 1])))
		if poly.size() >= 3: out.append(poly)
	return out

static func _pt_in_any_poly(pt: Vector2, polys: Array[PackedVector2Array]) -> bool:
	for poly: PackedVector2Array in polys:
		if Geometry2D.is_point_in_polygon(pt, poly): return true
	return false

static func _grounded_count(phys: Node3D) -> int:
	return int((phys.call("get_telemetry_snapshot") as Dictionary).get("grounded_wheels", 0)) if (phys != null and phys.has_method("get_telemetry_snapshot")) else 0

static func _count_floating_showroom_rooftop_ac(sec: Dictionary) -> int:
	var showrooms: Array[Vector3] = []
	for bv: Variant in (sec.get("buildings", []) as Array):
		if bv is Dictionary and _asset_id(bv as Dictionary) == "kit_vn_ql1a_highway_showroom":
			showrooms.append(_vec3((bv as Dictionary).get("pos", [])))
	if showrooms.is_empty(): return 0
	var bad: int = 0
	for pv: Variant in (sec.get("props", []) as Array):
		if not (pv is Dictionary) or _asset_id(pv as Dictionary) != "prop_vn_rooftop_tank_ac_cluster": continue
		var pp: Vector3 = _vec3((pv as Dictionary).get("pos", []))
		for bp: Vector3 in showrooms:
			if Vector2(pp.x - bp.x, pp.z - bp.z).length() <= 9.0 and pp.y > bp.y + 10.5:
				bad += 1; break
	return bad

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
	var xf: Transform3D = ws.call("get_clear_lane_transform", s_m, 4.5) as Transform3D
	bus_ctrl.call("teleport_to_transform", xf); ws.call("update_focus_position", phys.global_position, true)
	await _wait_sectors_loaded(ws, PackedStringArray([req_sid]), 10000)
	xf = ws.call("get_clear_lane_transform", s_m, 4.5) as Transform3D
	bus_ctrl.call("teleport_to_transform", xf)
	for _i: int in range(18): _ensure_unpaused(); await physics_frame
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

func _audit_check_1_stage21_catalog_shadows_snap() -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	var missing: Array[String] = []; var bad_load: Array[String] = []; var sh_issues: Array[String] = []
	var on_v: int = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	var off_v: int = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for k: String in STAGE21_ASSETS:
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
		if int(_Batcher.resolve_batch_shadow_mode(k, "medium", 1)) != on_v: sh_issues.append("%s(med,b1)" % k)
		if int(_Batcher.resolve_batch_shadow_mode(k, "medium", 2)) != off_v: sh_issues.append("%s(med,b2)" % k)
	var banana_ok: bool = _Sanitizer.is_ground_snapped_asset("foliage_vn_banana_clump")
	var ok: bool = missing.is_empty() and bad_load.is_empty() and sh_issues.is_empty() and banana_ok
	return [ok, "cat=%d miss=%s bad=%s sh=%s banana=%s" % [cat_map.size(), str(missing), str(bad_load), str(sh_issues), str(banana_ok)]]

func _audit_check_2_shader_bridge_line_guards() -> Array:
	var sh4_txt: String = FileAccess.get_file_as_string("res://shaders/vn_terrain_splat_4l.gdshader")
	var sh3_txt: String = FileAccess.get_file_as_string("res://shaders/vn_terrain_splat.gdshader")
	var hz_txt: String = FileAccess.get_file_as_string("res://shaders/vn_horizon_25d.gdshader")
	var rb_txt: String = FileAccess.get_file_as_string("res://world/map/RiverBridgeBuilder.gd")
	var boot_txt: String = FileAccess.get_file_as_string("res://scenes/BootSplash.tscn")
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var ver_ok: bool = (proj_ver == "0.2.25" and boot_txt.contains("v0.2.25")) or (proj_ver == "0.2.26" and boot_txt.contains("v0.2.26")) or (proj_ver == "0.2.28" and boot_txt.contains("v0.2.28")) or (proj_ver == "0.2.27" and boot_txt.contains("v0.2.27"))
	var hash4_ok: bool = sh4_txt.contains("mod(p, 2048.0)") and sh4_txt.contains("0.1031")
	var hash3_ok: bool = sh3_txt.contains("mod(p, 2048.0)") and sh3_txt.contains("0.1031")
	var aerial_ok: bool = hz_txt.contains("aerial_elev")
	var soffit_ok: bool = rb_txt.contains("Color(0.76, 0.75, 0.72)") and rb_txt.contains("Color(0.74, 0.73, 0.70)")
	var abut_ok: bool = rb_txt.contains("p.y - 0.14") and rb_txt.contains("deck_y_in - 0.16") and rb_txt.contains("0.18")
	var dem_l: int = _file_line_count("res://world/map/DemTerrainMesher.gd")
	var bat_l: int = _file_line_count("res://world/map/SectorAssetBatcher.gd")
	var rb_l: int = _file_line_count("res://world/map/RiverBridgeBuilder.gd")
	var lines_ok: bool = dem_l > 0 and dem_l <= 500 and bat_l > 0 and bat_l <= 500 and rb_l > 0 and rb_l <= 500
	var ok: bool = ver_ok and hash4_ok and hash3_ok and aerial_ok and soffit_ok and abut_ok and lines_ok
	return [ok, "ver=%s h4=%s h3=%s aer=%s sof=%s ab=%s L=(dem=%d,bat=%d,rb=%d)" % [str(ver_ok), str(hash4_ok), str(hash3_ok), str(aerial_ok), str(soffit_ok), str(abut_ok), dem_l, bat_l, rb_l]]

func _audit_check_3_sector_layout_invariants() -> Array:
	var s1: Dictionary = _load_json(SEG01_JSON); var s2: Dictionary = _load_json(SEG02_JSON); var s2b: Dictionary = _load_json(SEG02B_JSON)
	var c1: Dictionary = s1.get("connector_out", {}) as Dictionary; var c2: Dictionary = s2.get("connector_out", {}) as Dictionary; var c2b: Dictionary = s2b.get("connector_out", {}) as Dictionary
	var conn_ok: bool = (
		str(c1.get("node_id", "")) == "n_ml_5200" and _vec3(c1.get("pos", [])).distance_to(LOCKED_CONN_5200) <= 0.01
		and str(c2.get("node_id", "")) == "n_ml_8000" and _vec3(c2.get("pos", [])).distance_to(LOCKED_CONN_8000) <= 0.01
		and str(c2b.get("node_id", "")) == "n_ml_13000" and _vec3(c2b.get("pos", [])).distance_to(LOCKED_CONN_13000) <= 0.01
	)
	var s1_lu: int = (s1.get("landuse_zones", []) as Array).size(); var s1_fol: int = (s1.get("foliage", []) as Array).size(); var s1_s21: int = 0
	for bv: Variant in (s1.get("buildings", []) as Array):
		if bv is Dictionary and STAGE21_ASSETS.has(_asset_id(bv as Dictionary)): s1_s21 += 1
	var trailer_seated: bool = false; var trailer_old_bad: bool = false
	for pv: Variant in (s1.get("props", []) as Array):
		if not (pv is Dictionary) or _asset_id(pv as Dictionary) != "prop_vn_port_trailer_convoy": continue
		var tp: Vector3 = _vec3((pv as Dictionary).get("pos", []))
		if Vector2(tp.x, tp.z).distance_to(Vector2(1577.11, -1982.20)) <= 1.0 and tp.y <= 3.10: trailer_seated = true
		if Vector2(tp.x, tp.z).distance_to(Vector2(1581.29, -1983.87)) <= 0.5: trailer_old_bad = true
	var s1_ok: bool = s1_lu >= 100 and s1_fol >= 1500 and s1_s21 >= 80 and trailer_seated and (not trailer_old_bad)

	var s2_lu: int = (s2.get("landuse_zones", []) as Array).size(); var s2_fol_arr: Array = s2.get("foliage", []) as Array
	var s2_b1: int = 0; var s2_w4m: int = 0; var s2_buf_bad: int = 0; var s2_wg_bad: int = 0; var s2_fol_belt_bad: int = 0
	for bv2: Variant in (s2.get("buildings", []) as Array):
		if not (bv2 is Dictionary): continue
		var bd: Dictionary = bv2 as Dictionary; var at: String = _asset_id(bd); var belt: int = int(bd.get("belt", 1)); var lat: float = absf(float(bd.get("lateral_m", 99.0)))
		if belt == 1: s2_b1 += 1
		if at == "kit_toe3_facade_wall_4m": s2_w4m += 1
		if str(bd.get("v0225_tag", "")) == "v0225_rev66" and float(bd.get("s_m", 0.0)) < 7820.0 and lat < 46.0: s2_buf_bad += 1
		if at == "kit_toe3_kcn_factory_wall_gate" and lat >= 50.0 and belt == 1: s2_wg_bad += 1
	for fv2: Variant in s2_fol_arr:
		if fv2 is Dictionary and absf(float((fv2 as Dictionary).get("lateral_m", 0.0))) >= 40.0 and int((fv2 as Dictionary).get("belt", 1)) < 2: s2_fol_belt_bad += 1
	var s2_ok: bool = s2_b1 >= 70 and s2_w4m == 0 and s2_buf_bad == 0 and s2_lu >= 65 and s2_fol_arr.size() >= 900 and s2_wg_bad == 0 and s2_fol_belt_bad == 0

	var s2b_lu: int = (s2b.get("landuse_zones", []) as Array).size(); var s2b_fol_arr: Array = s2b.get("foliage", []) as Array; var s2b_s21: int = 0
	for bv3: Variant in (s2b.get("buildings", []) as Array):
		if bv3 is Dictionary and STAGE21_ASSETS.has(_asset_id(bv3 as Dictionary)): s2b_s21 += 1
	var all_lots_2b: Array[PackedVector2Array] = _extract_poly_list(s2b.get("paved_lots", []) as Array, false)
	var km05_lots_2b: Array[PackedVector2Array] = _extract_poly_list(s2b.get("paved_lots", []) as Array, true)
	var s2b_weed_bad: int = 0; var s2b_apron_bad: int = 0; var s2b_boug_bad: int = 0
	for fv3: Variant in s2b_fol_arr:
		if not (fv3 is Dictionary): continue
		var fd: Dictionary = fv3 as Dictionary; var fat: String = _asset_id(fd); var fp: Vector3 = _vec3(fd.get("pos", [])); var fp2: Vector2 = Vector2(fp.x, fp.z)
		if fat == "shrub_vn_toe3_verge_weed_c" and _pt_in_any_poly(fp2, all_lots_2b): s2b_weed_bad += 1
		if str(fd.get("v0225_tag", "")) == "v0225_rev66":
			var sm3: float = float(fd.get("s_m", -1.0)); var lm3: float = float(fd.get("lateral_m", -999.0))
			if sm3 >= 12726.0 and sm3 <= 12915.0 and lm3 >= 10.0 and lm3 <= 56.0: s2b_apron_bad += 1
		if fat == "shrub_vn_bougainvillea" and _pt_in_any_poly(fp2, km05_lots_2b): s2b_boug_bad += 1
	var s2b_ok: bool = s2b_lu >= 115 and s2b_fol_arr.size() >= 1500 and s2b_s21 >= 50 and s2b_weed_bad == 0 and s2b_apron_bad == 0 and s2b_boug_bad == 0
	var float_ac_bad: int = _count_floating_showroom_rooftop_ac(s1) + _count_floating_showroom_rooftop_ac(s2) + _count_floating_showroom_rooftop_ac(s2b)
	var ok: bool = conn_ok and s1_ok and s2_ok and s2b_ok and float_ac_bad == 0
	return [ok, "conn=%s fac=%d s1=%s(lu=%d,fol=%d,s21=%d,tr=%s/%s) s2=%s(b1=%d,w4m=%d,buf=%d,lu=%d,fol=%d,wg=%d,fb=%d) s2b=%s(lu=%d,fol=%d,s21=%d,wd=%d,ap=%d,bg=%d)" % [
		str(conn_ok), float_ac_bad, str(s1_ok), s1_lu, s1_fol, s1_s21, str(trailer_seated), str(trailer_old_bad),
		str(s2_ok), s2_b1, s2_w4m, s2_buf_bad, s2_lu, s2_fol_arr.size(), s2_wg_bad, s2_fol_belt_bad,
		str(s2b_ok), s2b_lu, s2b_fol_arr.size(), s2b_s21, s2b_weed_bad, s2b_apron_bad, s2b_boug_bad,
	]]

func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [41/41]: v0.2.25 BSVN-045 SEG_01-SEG_02B REV 6.6 OVERHAUL ===")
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

	# Boot Main.tscn on rt01_saigon_dalat FIRST (clean medium + high shadows, zero VMA fragmentation)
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

	# Check 4 (Live/Headless Stream, Grounding & Day/Sunset Vulkan Perf)
	var gw_list: Array[int] = []; var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	if main_inst != null and ws != null and bus_ctrl != null and phys != null and cam_rig != null and env_l != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		for spot: Array in [
			[650.0, "seg_01_tphcm_bxmd", "s650_xlhn", true],
			[1360.0, "seg_01_tphcm_bxmd", "s1360_binhan", true],
			[2320.0, "seg_01_tphcm_bxmd", "s2320_tanvan", true],
			[2600.0, "seg_01_tphcm_bxmd", "s2600_port", true],
			[5650.0, "seg_02_bienhoa_daugay", "s5650_kcn", true],
			[10940.0, "seg_02b_tamhiep_daugiay", "s10940_seg02b", false],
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
			print("  [INFO] Live Vulkan v0.2.25 Day+Sunset peak: DC=%d(<=305) Prims=%d(<=335k) VRAM=%.1fMB(<=300)" % [peak_dc, peak_prims, peak_vram_mb])

	# Clean teardown of Main.tscn & ProfileState restore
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

	var c1: Array = _audit_check_1_stage21_catalog_shadows_snap()
	var c2: Array = _audit_check_2_shader_bridge_line_guards()
	var c3: Array = _audit_check_3_sector_layout_invariants()
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	var ground_ok: bool = gw_list.size() == 6 and not gw_list.has(0) and not gw_list.has(1) and not gw_list.has(2) and not gw_list.has(3)
	var perf_ok: bool = is_headless or (peak_dc > 0 and peak_dc <= 305 and peak_prims > 0 and peak_prims <= 335000 and peak_vram_mb <= 300.0)

	_check("Check 1: Stage-21 4 GLBs catalog+mesh, Belt-1 shadows (b1=ON, b2=OFF) & banana ground-snap", bool(c1[0]), str(c1[1]))
	_check("Check 2: Terrain hash21 float32-safe, Horizon aerial_elev, Bridge soffit/abutment & <=500L caps", bool(c2[0]), str(c2[1]))
	_check("Check 3: seg_01/seg_02/seg_02b locked connectors, 0 floating showroom AC & Rev 6.6 P2 invariants", bool(c3[0]), str(c3[1]))
	_check(
		"Check 4: Stream/grounding 4/4 at s=650/1360/2320/2600/5650/10940, Day+Sunset Vulkan perf (<=305DC/<=335k/<=300MB) & 0 orphans",
		ground_ok and perf_ok and orphan_delta == 0,
		"headless=%s gw=%s perf=%s(dc=%d,prims=%d,vram=%.1f) orph=%d" % [str(is_headless), str(gw_list), str(perf_ok), peak_dc, peak_prims, peak_vram_mb, orphan_delta],
	)
	print("=== BSVN v0.2.25 SEG_01-SEG_02B REV 6.6 OVERHAUL SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
