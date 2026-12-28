extends SceneTree

# Domain Regression & Live Vulkan Suite [30/30]: v0.2.14 ADR-0008 Rev 6.3 Visual Realism,
# Crisp Sunlight, Belt-1 Shadows on Medium, Weathered Lots, Riverbanks, 3D Verticality & Soft Horizon.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")
const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")
const _UrbanLot := preload("res://world/map/UrbanGroundLotMesher.gd")
const _Plinth := preload("res://world/map/BuildingPlinthMesher.gd")
const _Revetment := preload("res://world/map/RiverbankRevetmentBuilder.gd")
const _Horizon := preload("res://world/map/Horizon25DBackdrop.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"
const SEG02B_ID: String = "seg_02b_tamhiep_daugiay"
const SEG02B_JSON: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json"

const STAGE14_NEW_GLBS: PackedStringArray = [
	"kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b", "kit_vn_shophouse_row_4u_low",
	"prop_vn_sidewalk_clutter_pots", "prop_vn_sidewalk_awning_stall",
	"prop_vn_rooftop_tank_ac_cluster", "prop_vn_yard_guard_booth_cones",
	"foliage_vn_river_reeds_clump", "foliage_vn_water_hyacinth_patch",
	"kit_vn_midrise_cluster_6f", "kit_vn_skyline_cluster_15f", "kit_vn_kcn_vertical_silhouette",
]
const STAGE14_REMODELED_GLBS: PackedStringArray = [
	"kit_vn_kcn_warehouse_twin", "kit_vn_eastbank_warehouse_teal", "kit_vn_kcn_factory_white_tall",
	"kit_toe3_kcn_factory_wall_gate", "hero_ben_xe_dong_nai_terminal",
]

var _passed: int = 0
var _failed: int = 0

func _initialize() -> void:
	call_deferred("_run_suite")

func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])

static func _parse_capture_dir() -> String:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	args.append_array(OS.get_cmdline_args())
	for i: int in range(args.size()):
		if args[i] == "--capture-dir" and i + 1 < args.size(): return args[i + 1].strip_edges()
		if args[i].begins_with("--capture-dir="): return args[i].substr("--capture-dir=".length()).strip_edges()
	return ""

static func _load_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path): return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed as Dictionary if parsed is Dictionary else {}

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

func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible):
			pm.call("close_pause")
	if paused: paused = false

func _wait_sectors_idle(ws: Node, timeout_ms: int = 8000) -> void:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		if int(st.get("pending_sector_loads", 0)) == 0 and int(st.get("loaded_sectors", 0)) >= 1: return
		OS.delay_msec(10)

func _sample_live_perf(frames: int = 6) -> Vector3i:
	var dc: int = 0; var prims: int = 0; var vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame
		dc = maxi(dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		prims = maxi(prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		vram_kb = maxi(vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(dc, prims, vram_kb)

func _capture_png(out_path: String) -> bool:
	for _f: int in range(4): await process_frame
	await RenderingServer.frame_post_draw
	var img: Image = root.get_texture().get_image()
	if img == null or img.save_png(out_path) != OK: return false
	return FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240


func _audit_check_1_constants_catalog_shadows() -> Array:
	var consts_ok: bool = (
		_GC.TARGET_DRAW_CALLS_SEG01_MEDIUM == 305
		and (_GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM == 325000 or _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM == 335000)
		and _GC.MAX_DRAW_CALLS_MOBILE == 350
		and _GC.MAX_PRIMITIVES_1P_WORLD_V2 == 360000
		and is_equal_approx(_GC.MAX_VRAM_720P_WORLD_V2_MB, 230.0)
		and is_equal_approx(_GC.LOOKDEV_SHADOW_BLUR_MIN, 0.85)
		and is_equal_approx(_GC.REV63_SHADOW_BLUR_DEFAULT, 0.95)
		and is_equal_approx(_GC.REV63_PSSM_MEDIUM_MAX_DIST_M, 100.0)
		and is_equal_approx(_GC.REV62_HORIZON_MID_HAZE_MIN, 0.65)
		and is_equal_approx(_GC.REV62_HORIZON_MID_DIST_MIN_M, 600.0)
	)
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	var missing: Array[String] = []; var bad_load: Array[String] = []
	var all_glbs: PackedStringArray = PackedStringArray()
	all_glbs.append_array(STAGE14_NEW_GLBS); all_glbs.append_array(STAGE14_REMODELED_GLBS)
	for k: String in all_glbs:
		var p: String = str(cat_map.get(k, "")).strip_edges()
		if p.is_empty() or not ResourceLoader.exists(p): missing.append(k); continue
		var res: Resource = ResourceLoader.load(p)
		if not (res is PackedScene): bad_load.append(k); continue
		var inst: Node = (res as PackedScene).instantiate()
		var sc: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if sc < 1: bad_load.append(k)

	var on_v: int = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	var off_v: int = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var sh_issues: Array[String] = []
	for b1_k: String in [
		"kit_vn_shophouse_row_3u_a", "kit_vn_townhouse_a", "kit_vn_kcn_factory_white_tall",
		"kit_vn_vungtau_fuel_canopy_nw", "prop_vn_gantry_bon_nuoc_qcvn", "prop_vn_bus_stop_shelter",
		"tree_vn_oil_shade", "tree_vn_royal_palm",
	]:
		if int(_Batcher.resolve_batch_shadow_mode(b1_k, "medium", 1)) != on_v: sh_issues.append("%s(med,b1)" % b1_k)
		if int(_Batcher.resolve_batch_shadow_mode(b1_k, "high", 1)) != on_v: sh_issues.append("%s(hi,b1)" % b1_k)
		if int(_Batcher.resolve_batch_shadow_mode(b1_k, "medium", 2)) != off_v: sh_issues.append("%s(med,b2)" % b1_k)
		if int(_Batcher.resolve_batch_shadow_mode(b1_k, "low", 1)) != off_v: sh_issues.append("%s(low,b1)" % b1_k)
		if int(_Batcher.resolve_batch_shadow_mode(b1_k, "off", 1)) != off_v: sh_issues.append("%s(off,b1)" % b1_k)
	for never_k: String in [
		"kit_vn_midrise_cluster_6f", "kit_vn_skyline_cluster_15f", "kit_vn_kcn_vertical_silhouette",
		"foliage_vn_river_reeds_clump", "foliage_vn_water_hyacinth_patch",
	]:
		if int(_Batcher.resolve_batch_shadow_mode(never_k, "medium", 1)) != off_v: sh_issues.append("%s(med)" % never_k)
		if int(_Batcher.resolve_batch_shadow_mode(never_k, "high", 1)) != off_v: sh_issues.append("%s(hi)" % never_k)

	var ok: bool = consts_ok and cat_map.size() >= 197 and missing.is_empty() and bad_load.is_empty() and sh_issues.is_empty()
	return [ok, "consts=%s cat=%d miss=%s bad=%s sh=%s" % [str(consts_ok), cat_map.size(), str(missing), str(bad_load), str(sh_issues)]]


func _audit_check_3_world_subsystems(dc: Node) -> Array:
	var holder: Node3D = Node3D.new(); holder.name = "Rev63UnitSandbox"; root.add_child(holder)

	# 3a. UrbanGroundLotMesher emits COLOR.a <= 0.25 perimeter edge grime & >= 0.95 interior on concrete paved_lots
	var lot_m: _UrbanLot = _UrbanLot.new(); var lot_stats: Dictionary = {}
	lot_m.build_urban_ground_layers(holder, "rev63_lot_test", {
		"paved_lots": [{"id": "lot_c", "kind": "concrete_forecourt", "flat_terrace": true, "y": 10.0, "points_xz": [[0.0, 0.0], [30.0, 0.0], [30.0, 30.0], [0.0, 30.0]]}],
	}, null, null, lot_stats)
	var min_lot_a: float = 2.0; var max_lot_a: float = -1.0
	var lot_root: Node = holder.get_node_or_null("UrbanGroundLayers")
	if lot_root != null:
		for ch: Node in lot_root.get_children():
			if ch is MeshInstance3D and ch.name.begins_with("UrbanGround_Concrete") and (ch as MeshInstance3D).mesh != null:
				var arrs: Array = (ch as MeshInstance3D).mesh.surface_get_arrays(0)
				if arrs.size() > Mesh.ARRAY_COLOR and arrs[Mesh.ARRAY_COLOR] is PackedColorArray:
					for col: Color in (arrs[Mesh.ARRAY_COLOR] as PackedColorArray):
						min_lot_a = minf(min_lot_a, col.a); max_lot_a = maxf(max_lot_a, col.a)
	var lot_ok: bool = (min_lot_a <= 0.25 and max_lot_a >= 0.95)

	# 3b. BuildingPlinthMesher deepened Contact AO + terminal wall AO without blocking BOT/fuel/repair
	var dem: _DemMesher = _DemMesher.new(); var pl_m: _Plinth = _Plinth.new(); var pl_stats: Dictionary = {}
	var term_xf: Transform3D = Transform3D(Basis.IDENTITY, Vector3(0.0, 7.0, 0.0))
	var box_aabb: AABB = AABB(Vector3(-12.0, 0.0, -5.0), Vector3(24.0, 12.0, 10.0))
	for k_p: String in ["hero_ben_xe_dong_nai_terminal", "hero_bot_trangbom_plaza", "hero_tram_xang_suoi_linh", "hero_honai_garage_bay"]:
		pl_m.add_footprint(term_xf, box_aabb, dem, k_p)
	pl_m.commit_plinths(holder, null, pl_stats)
	var plinth_ok: bool = (
		_Plinth.AO_COLLAR_FLARE_M >= 0.40 and _Plinth.AO_COLLAR_HEIGHT_M >= 0.20 and _Plinth.COL_AO_INNER.r <= 0.18
		and int(pl_stats.get("building_ao_collars", 0)) == 1 and int(pl_stats.get("building_plinths", 0)) == 0
		and _Plinth._should_skip_kind("hero_bot_trangbom_plaza") and _Plinth._should_skip_kind("hero_tram_xang_suoi_linh")
		and _Plinth._should_skip_kind("hero_honai_garage_bay") and _Plinth._should_skip_plinth_box_only("hero_bxmd_moi_terminal")
		and (not _Plinth._should_skip_kind("hero_bxmd_moi_terminal"))
	)
	pl_m.clear(); dem.clear()

	# 3c. RiverbankRevetmentBuilder builds RiverbankStoneRevetments (>0 tris, SHADOW_OFF) on seg_02b Cau Suoi Linh
	var seg2b: Dictionary = _load_json(SEG02B_JSON); var rg: _RoadGraph = _RoadGraph.new()
	var detail: Dictionary = dc.call("load_route_detail", ROUTE_RT01) as Dictionary if dc != null else {}
	if not detail.is_empty(): rg.load_route_manifest(ROUTE_RT01, detail)
	var rev_b: _Revetment = _Revetment.new(); var rev_stats: Dictionary = {"estimated_world_draw_calls": 0}
	var rev_tris: int = rev_b.build_revetments(holder, SEG02B_ID, seg2b, rg, null, rev_stats, null)
	var rev_mi: MeshInstance3D = holder.get_node_or_null("RiverbankStoneRevetments") as MeshInstance3D
	var rev_ok: bool = (
		rev_tris > 0 and int(rev_stats.get("riverbank_revetment_triangles", 0)) == rev_tris
		and rev_mi != null and rev_mi.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		and rev_mi.layers == _GC.VISUAL_LAYER_WORLD_DETAIL
	)
	rg.clear()

	# 3d. Horizon25DBackdrop enforces HAZE_MID_MIN >= 0.65 & AUTO_RIBBON_MARGIN_M >= 650.0 + clamps under-hazed input
	var hz_b: _Horizon = _Horizon.new(); var hz_stats: Dictionary = {}
	hz_b.build_horizon_backdrop(holder, "rev63_hz_test", {
		"bbox_metric_xz": {"x_min": -100.0, "x_max": 100.0, "z_min": -100.0, "z_max": 100.0},
		"horizon_25d_ribbons": [{"id": "rib_clamp", "band": "urban", "haze_factor": 0.40, "points_xz": [[700.0, -100.0], [700.0, 100.0]]}],
	}, null, null, hz_stats)
	var mid_mi: MeshInstance3D = holder.find_child("HorizonMidRibbon", true, false) as MeshInstance3D
	var min_hz_g: float = 2.0
	if mid_mi != null and mid_mi.mesh != null and mid_mi.mesh.get_surface_count() > 0:
		var h_arrs: Array = mid_mi.mesh.surface_get_arrays(0)
		if h_arrs.size() > Mesh.ARRAY_COLOR and h_arrs[Mesh.ARRAY_COLOR] is PackedColorArray:
			for c: Color in (h_arrs[Mesh.ARRAY_COLOR] as PackedColorArray): min_hz_g = minf(min_hz_g, c.g)
	var hz_sh: String = FileAccess.get_file_as_string("res://shaders/vn_horizon_25d.gdshader")
	var rw_sh: String = FileAccess.get_file_as_string("res://shaders/vn_river_water.gdshader")
	var rd_sh: String = FileAccess.get_file_as_string("res://shaders/vn_road_asphalt.gdshader")
	var hz_ok: bool = (
		_Horizon.HAZE_MID_MIN >= 0.65 and _Horizon.AUTO_RIBBON_MARGIN_M >= 650.0 and min_hz_g >= 0.645
		and hz_sh.contains("0.65") and hz_sh.contains("top_feather")
		and rw_sh.contains("bank_refl_mask") and rd_sh.contains("lot_edge_m")
	)

	root.remove_child(holder); holder.free()
	var ok: bool = lot_ok and plinth_ok and rev_ok and hz_ok
	return [ok, "lot=%s(a=%.2f..%.2f) plinth=%s(ao=%d,pl=%d) rev=%s(tris=%d) hz=%s(min_g=%.2f,margin=%.0f)" % [
		str(lot_ok), min_lot_a, max_lot_a, str(plinth_ok), int(pl_stats.get("building_ao_collars", 0)),
		int(pl_stats.get("building_plinths", 0)), str(rev_ok), rev_tris, str(hz_ok), min_hz_g, _Horizon.AUTO_RIBBON_MARGIN_M,
	]]


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [30/30]: v0.2.14 ADR-0008 REV 6.3 VISUAL REALISM ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState"); var dc: Node = root.get_node_or_null("DataCatalog")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# Boot Main.tscn on rt01_saigon_dalat FIRST in clean medium+high shadows (zero VMA fragmentation)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(6): await process_frame
		_ensure_unpaused()
		for _p: int in range(12): _ensure_unpaused(); await physics_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null
	var world_env: WorldEnvironment = env_l.get_node_or_null("WorldEnvironment") as WorldEnvironment if env_l != null else null
	var env: Environment = world_env.environment if world_env != null else null
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D if env_l != null else null

	# CHECK 2 (Live): Day / Sunset / Night Lighting, Medium 100m PSSM, blur=0.95 & CockpitDayFillLight
	var c2_ok: bool = false; var c2_diag: String = "missing Main subsystems"
	if main_inst != null and env_l != null and env != null and sun != null and phys != null and bus_ctrl != null:
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		env_l.call("set_time_preset", _GC.TimePreset.DAY); await process_frame; await process_frame
		var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
		var no_heavy: bool = (not env.ssao_enabled) and (not env.ssil_enabled) and (not env.sdfgi_enabled) and (not env.volumetric_fog_enabled)
		var day_ok: bool = (
			no_heavy and absf(sun.light_energy - 2.30) <= 0.02 and absf(env.ambient_light_sky_contribution - 0.48) <= 0.01
			and absf(env.ambient_light_energy - 0.26) <= 0.02 and absf(sun.shadow_opacity - 0.94) <= 0.02
			and sun.shadow_enabled and sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			and is_equal_approx(sun.directional_shadow_max_distance, 100.0) and absf(sun.shadow_blur - 0.95) <= 0.02
			and sun.shadow_blur >= _GC.LOOKDEV_SHADOW_BLUR_MIN and env.adjustment_color_correction is ImageTexture3D
			and day_fill != null and day_fill.visible and day_fill.light_energy >= 0.30 and day_fill.layers == _GC.VISUAL_LAYER_COCKPIT
		)
		env_l.call("set_time_preset", _GC.TimePreset.SUNSET); await process_frame
		var sunset_ok: bool = absf(sun.light_energy - 2.25) <= 0.02 and absf(env.ambient_light_sky_contribution - 0.45) <= 0.01 and absf(sun.shadow_opacity - 0.90) <= 0.02
		env_l.call("set_time_preset", _GC.TimePreset.NIGHT); bus_ctrl.call("set_headlights", true)
		bus_ctrl.call("set_high_beam", true); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN)
		await process_frame; await process_frame
		var night_mir: int = _count_mirror_lights(main_inst)
		var night_ok: bool = (not sun.shadow_enabled) and sun.shadow_opacity <= 0.001 and night_mir == 0 and day_fill != null and (not day_fill.visible) and day_fill.light_energy <= 0.001
		env_l.call("set_time_preset", _GC.TimePreset.DAY); bus_ctrl.call("set_headlights", false)
		bus_ctrl.call("set_high_beam", false); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF); await process_frame
		c2_ok = day_ok and sunset_ok and night_ok
		c2_diag = "day=%s(sun=%.2f,sky=%.2f,amb=%.2f,op=%.2f,pssm=%.0f,blur=%.2f,fill=%.3f) sunset=%s night=%s(mir=%d)" % [
			str(day_ok), sun.light_energy, env.ambient_light_sky_contribution, env.ambient_light_energy, sun.shadow_opacity,
			sun.directional_shadow_max_distance, sun.shadow_blur, day_fill.light_energy if day_fill != null else -1.0, str(sunset_ok), str(night_ok), night_mir,
		]
		day_fill = null

	# CHECK 4 (Live): Forward Mobile Vulkan Perf & Night Gate across seg_01 + seg_02b (medium + high shadows)
	var c4_perf_ok: bool = true; var c4_night_ok: bool = false; var cap_ok: bool = true
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0; var mir_lights_n: int = -1
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var spots: Array = [
			["seg01_bxmd", 35.0, 4.5], ["seg01_xlhn", 1800.0, 4.5], ["seg01_dongnai", 3450.0, 4.5],
			["seg02b_suoilinh", 9548.0, 4.5], ["seg02b_daugiay", 12550.0, 4.5],
		]
		var do_cap: bool = (not is_headless) and (not capture_dir.is_empty())
		if do_cap: DirAccess.make_dir_recursive_absolute(capture_dir)
		for st_cfg: Array in [[_GC.TimePreset.DAY, false, "day"], [_GC.TimePreset.SUNSET, false, "sunset"], [_GC.TimePreset.NIGHT, true, "night"]]:
			_ensure_unpaused()
			env_l.call("set_time_preset", int(st_cfg[0])); bus_ctrl.call("set_headlights", bool(st_cfg[1]))
			bus_ctrl.call("set_high_beam", bool(st_cfg[1])); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN if bool(st_cfg[1]) else _GC.CabinLightMode.OFF)
			for _sf: int in range(3): await process_frame
			if int(st_cfg[0]) == _GC.TimePreset.NIGHT:
				mir_lights_n = _count_mirror_lights(main_inst)
				c4_night_ok = (sun != null and (not sun.shadow_enabled) and mir_lights_n == 0)
			if not is_headless:
				for sp: Array in spots:
					var sp_tag: String = str(sp[0]); _ensure_unpaused()
					var sp_xf: Transform3D = ws.call("get_clear_lane_transform", float(sp[1]), float(sp[2])) as Transform3D
					bus_ctrl.call("teleport_to_transform", sp_xf)
					ws.call("update_focus_position", phys.global_position, true); await _wait_sectors_idle(ws, 8000)
					sp_xf = ws.call("get_clear_lane_transform", float(sp[1]), float(sp[2])) as Transform3D
					bus_ctrl.call("teleport_to_transform", sp_xf)
					if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
					cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
					for _st_f: int in range(2): await process_frame
					var m: Vector3i = await _sample_live_perf(6)
					peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y); peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
					if do_cap and (str(st_cfg[2]) == "day" or (str(st_cfg[2]) == "sunset" and sp_tag == "seg02b_suoilinh") or (str(st_cfg[2]) == "night" and (sp_tag == "seg01_xlhn" or sp_tag == "seg02b_daugiay"))):
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("rev63_%s_%s.png" % [sp_tag, str(st_cfg[2])])))
					if do_cap and str(st_cfg[2]) == "day" and (sp_tag == "seg01_bxmd" or sp_tag == "seg02b_suoilinh"):
						cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
						for _c3: int in range(3): await process_frame
						cap_ok = cap_ok and (await _capture_png(capture_dir.path_join("rev63_%s_3p_day.png" % sp_tag)))
						cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		if not is_headless:
			c4_perf_ok = peak_dc > 0 and peak_dc <= _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			print("  [INFO] Live Vulkan Rev 6.3 (seg_01+seg_02b medium): peak_DC=%d(<=305) peak_1P_Prims=%d(<=%dk) peak_VRAM=%.1fMB(<=230) mir=%d" % [peak_dc, peak_prims, _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM / 1000, peak_vram_mb, mir_lights_n])

	# Teardown Main.tscn & restore ProfileState before standalone Check 1 & Check 3 audits
	env = null; world_env = null; sun = null; env_l = null; ws = null; bus_ctrl = null; phys = null; cam_rig = null; hud = null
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
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(4): await process_frame

	var c1_res: Array = _audit_check_1_constants_catalog_shadows()
	var c3_res: Array = _audit_check_3_world_subsystems(dc)
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	_check("Check 1: Rev 6.3 Constants, 12 new + 5 remodeled GLBs (>=190 world_vn + 7 traffic) & Belt-1 shadow matrix", bool(c1_res[0]), str(c1_res[1]))
	_check("Check 2: Day/Sunset/Night lighting, medium 100m PSSM (blur=0.95>=0.85), 0 SSAO & CockpitDayFillLight", c2_ok, c2_diag)
	_check("Check 3: UrbanLot edge grime, Plinth Contact AO, RiverbankStoneRevetments & Horizon25D >=650m/0.65", bool(c3_res[0]), str(c3_res[1]))
	_check(
		"Check 4: Live Vulkan perf/night gate (DC<=305, Prims<=335k, VRAM<=230MB, 0 mirror lights) & 0 orphans",
		c4_perf_ok and c4_night_ok and cap_ok and orphan_delta == 0,
		"headless=%s perf=%s(dc=%d,prims=%d,vram=%.1f) night=%s(mir=%d) cap=%s orph=%d" % [
			str(is_headless), str(c4_perf_ok), peak_dc, peak_prims, peak_vram_mb, str(c4_night_ok), mir_lights_n, str(cap_ok), orphan_delta,
		]
	)
	print("=== BSVN v0.2.14 VISUAL REALISM REV 6.3 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
