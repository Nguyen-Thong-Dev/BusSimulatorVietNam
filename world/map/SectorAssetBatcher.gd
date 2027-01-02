extends RefCounted
# Sector Hero POI Instancer, Adaptive MultiMesh Batcher (BUG-V0111-P1-001), Rev 6.5 Sanitizer/Foliage & Tiered Night Lamps (v0.2.18).
const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _DemMesher := preload("res://world/map/DemTerrainMesher.gd"); const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")
const _Plinths := preload("res://world/map/BuildingPlinthMesher.gd"); const _LampPools := preload("res://world/map/SectorLampPoolBuilder.gd"); const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd")
const MAX_POOLED_NIGHT_LAMPS: int = 3; const VIS_RANGE_HIGHRISE_M: float = 900.0; const VIS_RANGE_MIDRISE_M: float = 780.0; const VIS_RANGE_BRIDGE_RIVER_M: float = 580.0; const VIS_RANGE_BELT3_M: float = 480.0
const VIS_RANGE_CRANE_BARGE_M: float = 380.0; const VIS_RANGE_VIADUCT_M: float = 360.0; const VIS_RANGE_FOREST_M: float = 320.0; const VIS_RANGE_BUILDINGS_M: float = 340.0; const VIS_RANGE_TALL_ASSET_M: float = 290.0; const VIS_RANGE_VEH_HEAVY_M: float = 200.0; const VIS_RANGE_FINE_ASSET_M: float = 140.0; const VIS_RANGE_VEH_SMALL_M: float = 120.0
const MIRROR_CULLED_BATCH_KEYWORDS: PackedStringArray = ["belt3", "belt3_urban_horizon_strip", "belt3_kcn_horizon_strip", "belt3_canopy_strip", "belt2_town_roofline_strip", "belt2_town_roofline", "alley_shophouse_row", "shophouse_row_3u_", "urban_shophouse_row", "ql1a_highway_showroom", "kcn_rev66_factory_complex", "container_stack", "belt2_neighborhood_block", "midrise_cluster", "skyline_cluster", "kcn_vertical_silhouette", "forest_vn_hill_grove", "forest_vn_bamboo_grove", "forest_vn_rubber_row", "forest_vn_orchard_grove", "forest_vn_rainforest_canopy", "forest_vn_macro_jungle_carpet", "forest_vn_baoloc_ridge_massif", "riverbank_treeline_grove", "river_reeds", "water_hyacinth", "langa_raft_cluster", "langa_old_bridge_span", "langa_floating_raft", "langa_fishing_boat", "corrugated_lot_fence", "utility_pole", "lamp_single_curved", "lamp_y_arm", "solar_median_lamp", "bridge_lamp_single", "parking_car_sedan", "parking_suv_pickup", "parked_coach", "parked_box_truck", "parked_flatbed_truck", "parked_chassis_flatbed", "parked_container_tractor", "traffic_vn_sedan", "traffic_vn_suv_pickup", "traffic_vn_motorbike", "traffic_vn_coach_45", "traffic_vn_box_truck", "traffic_vn_flatbed_truck", "traffic_vn_container_tractor", "port_trailer_convoy", "motorbike_row", "excavator_yard", "warehouse_rusty_crane", "truck_showroom_lot", "reach_stacker", "tower_crane", "jib_crane", "rtg_gantry_crane", "sidewalk_cafe_set", "sidewalk_clutter", "sidewalk_awning", "rooftop_tank", "guard_booth", "tree_planter_curb", "utility_cabinet", "port_quay_bollard_fender", "port_cargo_stack", "bollard", "trash_bin", "cable_coil", "roadwork_barrier", "orange_white_barrier", "tree_vn_", "palm", "shrub_", "flower_", "grass_vn_", "sign_speed", "sign_ped", "billboard", "banner", "ac_unit", "manhole", "shop_signboard_cluster", "banana_clump", "orchard_b40_fence", "wild_banana_slope_clump", "pass_chevron_sign", "pass_slope_sign", "pass_convex_mirror", "tree_vn_toe3_frangipani", "tree_vn_toe3_ashoka"]
const SHADOW_NEVER_KEYWORDS: PackedStringArray = ["belt3", "belt2", "belt3_urban_horizon_strip", "belt3_kcn_horizon_strip", "belt3_canopy_strip", "belt2_town_roofline_strip", "highrise", "midrise_cluster", "skyline_cluster", "kcn_vertical_silhouette", "forest", "treeline", "river_reeds", "water_hyacinth", "langa_raft_cluster", "langa_old_bridge_span", "langa_floating_raft", "langa_fishing_boat", "shrub_", "grass_vn_", "river_barge", "buoy", "motorbike", "cafe_set", "planter_curb", "utility_cabinet", "bollard", "cargo_stack", "roadwork_barrier", "orange_white_barrier", "drink_stall", "sign_ped", "sign_urban", "clearance_sign", "billboard_frame", "billboard_safety", "twin_billboard", "telecom_tower", "tower_crane", "jib_crane", "rtg_gantry_crane", "reach_stacker", "excavator_yard", "warehouse_rusty_crane", "truck_showroom_lot", "alley_shophouse", "bridge_camera_arm", "sidewalk_clutter", "sidewalk_awning", "rooftop_tank", "guard_booth", "corrugated_lot_fence", "aggregate_yard_fence", "banana_clump", "orchard_b40_fence", "shop_signboard_cluster", "wild_banana_slope_clump", "pass_chevron_sign", "pass_slope_sign", "pass_convex_mirror", "tree_vn_toe3_frangipani", "tree_vn_toe3_ashoka"]
const SHADOW_BELT1_KEYWORDS: PackedStringArray = ["shophouse", "townhouse", "house_", "terrace", "corner_", "shop_", "cafe_2f", "eatery", "showroom", "kcn_factory", "kcn_rev66_factory", "warehouse", "garage", "machinery_yard", "steel_depot", "fuel_canopy", "toll_canopy", "port_office", "container_stack", "service_canopy", "weighbridge", "gantry_", "bus_stop_shelter", "commercial_2f", "parts_shop", "metal_hall", "port_shed", "yard_office", "ochre_compound", "fruit_stall", "pass_rock_cut_cliff", "pass_gabion_retaining_wall", "baoloc_wet_basalt_cliff", "pass_concrete_buttress_wall"]
const VCOL_SKIP_MAT_KEYWORDS: PackedStringArray = ["glass", "window", "glaze", "windshield", "rubber", "tire", "wheel", "chrome", "trim", "headlight", "taillight", "light", "lamp", "plate", "grille", "dark_interior", "hydraulic", "steel_cable"]
const VEH_SMALL_VIS_KW: PackedStringArray = ["motorbike", "parking_car_sedan", "parking_suv_pickup", "traffic_vn_motorbike", "traffic_vn_sedan", "traffic_vn_suv_pickup"]; const VEH_HEAVY_VIS_KW: PackedStringArray = ["parked_box_truck", "parked_flatbed_truck", "parked_chassis_flatbed", "parked_container_tractor", "port_trailer_convoy", "parked_coach", "traffic_vn_box_truck", "traffic_vn_flatbed_truck", "traffic_vn_container_tractor", "traffic_vn_coach_45"]; const CRANE_BARGE_VIS_KW: PackedStringArray = ["tower_crane", "jib_crane", "rtg_gantry_crane", "reach_stacker", "river_barge", "river_crane_barge", "river_tug_barge"]
const SHADER_TRAFFIC_COUNTDOWN: String = "res://shaders/vn_traffic_countdown.gdshader"; const TEX_SHARED_DETAIL_NORMAL: String = "res://assets/world_vn/textures/vn_detail_micro_normal.png"
var lamp_positions: PackedVector3Array = PackedVector3Array(); var _mesh_cache: Dictionary = {}; var _shared_shapes: Dictionary = {}; var _countdown_mat: ShaderMaterial = null; var _detail_normal_tex: Texture2D = null; var _shader_mat_cache: Dictionary = {}
func clear() -> void: lamp_positions = PackedVector3Array(); _mesh_cache.clear(); _shared_shapes.clear(); _countdown_mat = null; _detail_normal_tex = null; _shader_mat_cache.clear()
func build_sector_assets(parent: Node3D, sector_data: Dictionary, road_graph: _RoadGraph, dem_mesher: _DemMesher, road_mats: _Mats, seed_lamps: PackedVector3Array, stats: Dictionary, shared_plinths: _Plinths = null) -> PackedVector3Array:
	clear(); lamp_positions = seed_lamps.duplicate(); var assets_root: Node3D = Node3D.new(); assets_root.name = "SectorAssets"; parent.add_child(assets_root); var col_body: StaticBody3D = StaticBody3D.new(); col_body.name = "SectorPropsCollision"; col_body.collision_layer = _GC.LAYER_STATIC_PROPS; col_body.collision_mask = 0; assets_root.add_child(col_body); var plinths: _Plinths = shared_plinths if shared_plinths != null else _Plinths.new()
	_build_hero_pois(assets_root, col_body, sector_data, road_graph, dem_mesher, road_mats, plinths, stats); _build_batched_multimeshes(assets_root, col_body, sector_data, road_graph, dem_mesher, road_mats, plinths, stats)
	plinths.commit_plinths(assets_root, road_mats, stats); plinths.clear(); return lamp_positions.duplicate()
static func resolve_lamp_budget(graphics_quality: String) -> Dictionary: return _LampPools.resolve_lamp_budget(graphics_quality)
static func create_pooled_lamps(parent: Node3D, max_lights: int = MAX_POOLED_NIGHT_LAMPS) -> Array[OmniLight3D]:
	var lights: Array[OmniLight3D] = []; var cull_m: int = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL
	for i: int in range(clampi(max_lights, 1, MAX_POOLED_NIGHT_LAMPS)):
		var omni: OmniLight3D = OmniLight3D.new(); omni.name = "PooledSectorLamp_%d" % i; omni.light_color = Color(1.0, 0.90, 0.72, 1.0); omni.light_energy = 0.0; omni.omni_range = 22.0; omni.omni_attenuation = 1.35; omni.shadow_enabled = false; omni.visible = false; omni.layers = _GC.VISUAL_LAYER_WORLD_DETAIL; omni.light_cull_mask = cull_m; parent.add_child(omni); lights.append(omni)
	return lights
static func update_pooled_lamps(lights: Array[OmniLight3D], all_lamps: PackedVector3Array, focus_pos: Vector3, night_factor: float, max_dist_m: float = -1.0, graphics_quality: String = "medium") -> void:
	if lights.is_empty(): return
	if night_factor <= 0.30 or all_lamps.is_empty():
		for l: OmniLight3D in lights:
			if is_instance_valid(l): l.light_energy = 0.0; l.visible = false
		return
	var b: Dictionary = resolve_lamp_budget(graphics_quality); var cap: int = mini(lights.size(), int(b["max_lights"]))
	var eff_r: float = float(b["range"]); var eff_d: float = float(b["max_dist"]) if max_dist_m <= 0.0 else minf(max_dist_m, float(b["max_dist"]))
	var max_sq: float = eff_d * eff_d; var best_idx: PackedInt32Array = PackedInt32Array(); var best_dsq: PackedFloat32Array = PackedFloat32Array()
	for i: int in range(all_lamps.size()):
		var d_sq: float = focus_pos.distance_squared_to(all_lamps[i])
		if d_sq > max_sq: continue
		var ins: int = best_idx.size()
		for j: int in range(best_idx.size()):
			if d_sq < best_dsq[j]: ins = j; break
		if ins < cap: best_idx.insert(ins, i); best_dsq.insert(ins, d_sq)
		if best_idx.size() > cap: best_idx.resize(cap); best_dsq.resize(cap)
	var energy: float = lerpf(0.0, 2.8, clampf((night_factor - 0.30) / 0.70, 0.0, 1.0)); var cull_m: int = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL
	for li: int in range(lights.size()):
		var lamp: OmniLight3D = lights[li]
		if not is_instance_valid(lamp): continue
		if li < best_idx.size(): lamp.position = all_lamps[best_idx[li]]; lamp.omni_range = eff_r; lamp.light_energy = energy; lamp.layers = _GC.VISUAL_LAYER_WORLD_DETAIL; lamp.light_cull_mask = cull_m; lamp.shadow_enabled = false; lamp.visible = true
		else: lamp.light_energy = 0.0; lamp.visible = false
func _build_hero_pois(parent: Node3D, col_body: StaticBody3D, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, road_mats: _Mats, plinths: _Plinths, stats: Dictionary) -> void:
	var raw_heroes: Variant = sector_data.get("hero_placements", sector_data.get("hero_pois", sector_data.get("landmarks", [])))
	if not (raw_heroes is Array) or (raw_heroes as Array).is_empty(): return
	var hero_root: Node3D = Node3D.new(); hero_root.name = "HeroPOIs"; parent.add_child(hero_root)
	for i: int in range((raw_heroes as Array).size()):
		var hv: Variant = (raw_heroes as Array)[i]
		if not (hv is Dictionary): continue
		var hd: Dictionary = hv as Dictionary; var kind: String = str(hd.get("asset_type", hd.get("asset", hd.get("kind", hd.get("type", ""))))).strip_edges()
		var cat_p: String = str(_Catalog.get_asset_catalog().get(kind, _Catalog.get_hero_glb_map().get(kind, ""))); var glb_path: String = _resolve_existing_glb_path(str(hd.get("asset_path", hd.get("glb_path", cat_p))).strip_edges())
		var xf: Transform3D = _resolve_transform(hd, rg, dem); var poi: Node3D = null
		if not glb_path.is_empty() and ResourceLoader.exists(glb_path):
			var packed: Resource = ResourceLoader.load(glb_path); var inst: Node = (packed as PackedScene).instantiate() if packed is PackedScene else null
			if inst is Node3D: poi = inst as Node3D
			elif inst != null: inst.free()
		if poi == null: poi = _build_fallback_hero(kind, road_mats)
		poi.name = "HeroPOI_%d_%s" % [i, kind if not kind.is_empty() else "landmark"]; poi.transform = xf; _enable_vertex_color_on_node(poi)
		if not _is_vehicle_type(kind) and (kind.contains("bon_nuoc") or kind.contains("kcn_bh2_mushroom") or bool(hd.get("use_detail_normal", false))): _apply_detail_normal_on_node(poi)
		_sanitize_hero_node(poi, kind); _set_node_lod(poi, _resolve_hero_lod(kind)); hero_root.add_child(poi); stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + 2
		var haabb: AABB = _compute_node_aabb(poi); plinths.add_footprint(xf, haabb, dem, kind); _add_hero_colliders(col_body, kind, xf, hd, haabb); _append_hero_lamps(kind, xf)
func _build_batched_multimeshes(parent: Node3D, col_body: StaticBody3D, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, road_mats: _Mats, plinths: _Plinths, stats: Dictionary) -> void:
	var grouped: Dictionary = {}; var path_hints: Dictionary = {}
	for list_key: String in ["buildings", "foliage", "props", "signs", "batched_props", "instances"]:
		var raw_arr: Variant = sector_data.get(list_key, [])
		if not (raw_arr is Array): continue
		for item_v: Variant in (raw_arr as Array):
			if not (item_v is Dictionary): continue
			var item: Dictionary = item_v as Dictionary; var atype: String = str(item.get("asset_type", item.get("prop_type", item.get("asset", item.get("type", item.get("kind", "")))))).strip_edges()
			if atype.is_empty(): continue
			var ga: Array = grouped.get(atype, []) as Array; ga.append(item); grouped[atype] = ga
			var ap: String = str(item.get("asset_path", "")).strip_edges()
			if not ap.is_empty() and not path_hints.has(atype): path_hints[atype] = ap
	if grouped.is_empty(): return
	var mm_root: Node3D = Node3D.new(); mm_root.name = "BatchedMultiMeshes"; parent.add_child(mm_root); var paved_lots: Array = _parse_paved_lots(sector_data, dem); var lot_grid: Dictionary = _build_lot_tri_grid(parent); var total_inst: int = 0; var total_mm: int = 0
	for atype_v: Variant in grouped.keys():
		var atype: String = str(atype_v); var items: Array = grouped[atype] as Array; var mesh: Mesh = _get_or_load_batch_mesh(atype, str(path_hints.get(atype, "")), road_mats)
		if mesh == null: continue
		var is_tlight: bool = atype.contains("traffic_light"); var is_bldg: bool = _is_building_type(atype); var is_fol: bool = _is_foliage_type(atype); var is_veh: bool = _is_vehicle_type(atype); var is_rock: bool = atype.contains("granite") or atype.contains("boulder") or atype.contains("cliff") or atype.contains("gabion"); var is_tinted: bool = (is_bldg or is_fol or is_veh or is_rock) and _batch_has_tints(items)
		var needs_plinth: bool = is_bldg and not atype.contains("highrise") and not atype.contains("belt3") and not atype.contains("belt2_town_roofline") and not atype.begins_with("kit_toe3_roof") and not atype.begins_with("kit_toe3_awning") and not atype.begins_with("kit_toe3_balcony")
		if not is_fol and not is_veh and (atype.begins_with("kit_toe3_") or (not atype.begins_with("prop_") and (atype.contains("bon_nuoc") or atype.contains("kcn_bh2_mushroom"))) or _batch_uses_detail_normal(items)): apply_shared_detail_normal(mesh)
		if is_tinted or _mesh_has_color_array(mesh): _enable_vertex_color_albedo(mesh, not is_tinted, true)
		_Sanitizer.sanitize_mesh_materials(mesh, atype, is_fol, is_veh, _is_vcol_skip_mat, _shader_mat_cache)
		if atype == "street_lamp" or atype.contains("utility_pole") or atype.contains("lamp_") or atype.contains("median_lamp") or atype.contains("highmast_floodlight"): road_mats.bind_lamp_emissive_to_prop_mesh(mesh)
		if is_tlight: _bind_countdown_shader_to_mesh(mesh)
		if is_fol: _Sanitizer.bind_foliage_shader(mesh, 0.65, 0.35 if (atype.begins_with("tree_") or atype.begins_with("forest_") or atype.contains("treeline")) else 0.08, 6.0 if (atype.begins_with("tree_") or atype.begins_with("forest_") or atype.contains("treeline")) else 1.4)
		var t_lo: float = 0.18 if is_veh else (0.85 if is_rock else (0.72 if is_fol else 0.80)); var t_hi: float = 1.10 if (is_veh or is_rock) else (1.18 if is_fol else 1.12); var maabb: AABB = mesh.get_aabb()
		if maabb.size.length_squared() <= 1e-6: maabb = AABB(Vector3(-1.0, 0.0, -1.0), Vector3(2.0, 4.0, 2.0))
		var vis_r: float = _resolve_vis_range(atype); var can_b1_sh: bool = (resolve_batch_shadow_mode(atype, "high", 1) == GeometryInstance3D.SHADOW_CASTING_SETTING_ON); var base_span: float = _resolve_chunk_span(vis_r); var safe_vis: float = (vis_r * 0.72 * 1.10 - maxf(maabb.size.x, maabb.size.z)) if vis_r > 0.0 else 0.0
		var span_m: float = clampf(safe_vis, 80.0, base_span) if vis_r > 0.0 else base_span; var span_b1: float = clampf(safe_vis, 75.0, 95.0) if vis_r > 0.0 else 95.0; var span_b2: float = clampf(safe_vis, 80.0, clampf(base_span, 200.0, 240.0)) if vis_r > 0.0 else 220.0; var max_hd: float = vis_r * 0.72 * 0.90 if vis_r > 0.0 else 0.0; var chunks: Dictionary = {}
		for i: int in range(items.size()):
			var item_d: Dictionary = items[i] as Dictionary; var xf: Transform3D = _resolve_transform(item_d, rg, dem)
			xf = _align_parked_vehicle_to_surface(xf, dem, rg, paved_lots, maabb, lot_grid) if (is_veh and not bool(item_d.get("in_terminal_bay", false))) else _Sanitizer.snap_instance_transform(atype, item_d, xf, maabb, rg, dem, paved_lots, lot_grid)
			var is_b1: bool = false
			if can_b1_sh:
				var nq: Dictionary = rg.query_nearest_drivable_surface(Vector2(xf.origin.x, xf.origin.z)); var tag_b1: bool = (int(item_d["belt"]) <= 1) if item_d.has("belt") else (absf(float(item_d.get("lateral_m", 0.0))) <= 42.0)
				is_b1 = tag_b1 and bool(nq.get("found", false)) and float(nq.get("dist_m", INF)) <= float(nq.get("half_w", 11.0)) + 22.0
			var use_sp: float = (span_b1 if is_b1 else span_b2) if can_b1_sh else span_m; var ck: String = ("b%d_t%d_%d" % [1 if is_b1 else 2, int(floor(xf.origin.x / use_sp)), int(floor(xf.origin.z / use_sp))]) if can_b1_sh else ("t%d_%d" % [int(floor(xf.origin.x / use_sp)), int(floor(xf.origin.z / use_sp))])
			if not chunks.has(ck): chunks[ck] = {"xfs": [], "cols": PackedColorArray(), "customs": PackedFloat32Array(), "has_col": false, "bt": (1 if is_b1 else 2) if can_b1_sh else 2}
			var ch: Dictionary = chunks[ck] as Dictionary; (ch["xfs"] as Array).append(xf)
			if is_tinted:
				var tr: Variant = item_d.get("tint_rgb", null); var col: Color = Color.WHITE
				if tr is Array and (tr as Array).size() >= 3: var ta: Array = tr as Array; col = Color(clampf(float(ta[0]), t_lo, t_hi), clampf(float(ta[1]), t_lo, t_hi), clampf(float(ta[2]), t_lo, t_hi), 1.0); ch["has_col"] = true
				var ca: PackedColorArray = ch["cols"] as PackedColorArray; ca.append(col); ch["cols"] = ca
			if is_tlight: var cu: PackedFloat32Array = ch["customs"] as PackedFloat32Array; cu.append(float(item_d.get("phase_offset_s", 0.0)) / 50.0); cu.append(0.0); cu.append(0.0); cu.append(0.0); ch["customs"] = cu
			_add_batch_collider(col_body, atype, xf, maabb)
			if needs_plinth: plinths.add_footprint(xf, maabb, dem, atype)
			var ly_l: float = 11.5 if atype.contains("highmast_floodlight") else (7.6 if atype == "street_lamp" else ((8.6 if atype.contains("lamp_y_arm") else (8.2 if atype.contains("lamp_single_curved") else (7.6 if atype.contains("utility_pole") else (8.4 if atype.contains("median_lamp") else -1.0)))) if (i % 2) == 0 else -1.0))
			if ly_l > 0.0: lamp_positions.append(xf.origin + Vector3(0.0, ly_l, 0.0))
		var ckeys: Array = chunks.keys(); ckeys.sort()
		for ck_v: Variant in ckeys:
			var ck_s: String = str(ck_v); var subs: Array = _split_safe_chunk(chunks[ck_s] as Dictionary, maabb, max_hd, 0)
			for si_sub: int in range(subs.size()):
				var ch: Dictionary = subs[si_sub] as Dictionary; var xfs: Array = ch["xfs"] as Array; var cnt: int = xfs.size()
				var use_cols: bool = is_tinted and bool(ch["has_col"]); var cols: PackedColorArray = ch["cols"] as PackedColorArray; var customs: PackedFloat32Array = ch["customs"] as PackedFloat32Array
				var buf: PackedFloat32Array = PackedFloat32Array(); buf.resize(cnt * 12); var waabb: AABB = _compute_chunk_aabb(xfs, maabb)
				for j: int in range(cnt):
					var xf: Transform3D = xfs[j] as Transform3D; var o: int = j * 12; buf[o + 0] = xf.basis.x.x; buf[o + 1] = xf.basis.y.x; buf[o + 2] = xf.basis.z.x; buf[o + 3] = xf.origin.x; buf[o + 4] = xf.basis.x.y; buf[o + 5] = xf.basis.y.y; buf[o + 6] = xf.basis.z.y; buf[o + 7] = xf.origin.y; buf[o + 8] = xf.basis.x.z; buf[o + 9] = xf.basis.y.z; buf[o + 10] = xf.basis.z.z; buf[o + 11] = xf.origin.z
				var mm: MultiMesh = MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = use_cols; mm.use_custom_data = is_tlight; mm.mesh = mesh; mm.instance_count = cnt; mm.custom_aabb = waabb
				if use_cols or is_tlight:
					for j: int in range(cnt):
						mm.set_instance_transform(j, xfs[j] as Transform3D)
						if use_cols: mm.set_instance_color(j, cols[j])
						if is_tlight: mm.set_instance_custom_data(j, Color(customs[j * 4], 0.0, 0.0, 0.0))
				else: mm.buffer = buf
				var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new(); var ch_bt: int = int(ch.get("bt", 1)); mmi.name = ("MM_%s_%s" % [atype, ck_s]) if subs.size() == 1 else ("MM_%s_%s_%d" % [atype, ck_s, si_sub]); mmi.multimesh = mm; _Mats.configure_geometry_lod(mmi, vis_r, resolve_batch_shadow_mode(atype, "high", ch_bt))
				if is_veh: mmi.lod_bias = 0.42
				elif is_bldg and not atype.contains("belt3") and not atype.contains("belt2_town_roofline") and not atype.contains("highrise"): mmi.lod_bias = 0.32 if ch_bt >= 2 else 0.40
				if _is_mirror_culled_batch(atype, vis_r) or (can_b1_sh and ch_bt >= 2): mmi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
				mmi.set_meta("bsvn_prop_type", atype); mmi.set_meta("bsvn_belt_tier", ch_bt); mmi.set_meta("bsvn_mm_buffer", buf); mmi.set_meta("bsvn_mm_aabb", waabb)
				if use_cols: mmi.set_meta("bsvn_mm_colors", cols)
				if is_tlight: mmi.set_meta("bsvn_mm_custom", customs); mmi.set_meta("bsvn_countdown_mat", true)
				mm_root.add_child(mmi); total_inst += cnt; total_mm += 1; stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + maxi(1, mesh.get_surface_count())
	stats["prop_instances"] = int(stats.get("prop_instances", 0)) + total_inst; stats["prop_multimeshes"] = int(stats.get("prop_multimeshes", 0)) + total_mm
static func _resolve_chunk_span(vis_r: float) -> float: return 100.0 if (vis_r > 0.0 and vis_r < 165.0) else (120.0 if (vis_r > 0.0 and vis_r <= 240.0) else (200.0 if (vis_r > 0.0 and vis_r <= 360.0) else 420.0))
static func _compute_chunk_aabb(xfs: Array, maabb: AABB) -> AABB:
	var waabb: AABB = AABB(); var has_b: bool = false
	for j: int in range(xfs.size()):
		var xf: Transform3D = xfs[j] as Transform3D
		for ci: int in range(8): var wc: Vector3 = xf * maabb.get_endpoint(ci); waabb = AABB(wc, Vector3.ZERO) if not has_b else waabb.expand(wc); has_b = true
	return waabb.grow(0.5)
static func _split_safe_chunk(ch: Dictionary, maabb: AABB, max_hd: float, depth: int) -> Array:
	var xfs: Array = ch["xfs"] as Array; var cnt: int = xfs.size()
	if max_hd <= 0.0 or cnt <= 1 or depth >= 4: return [ch]
	var waabb: AABB = _compute_chunk_aabb(xfs, maabb)
	if waabb.size.length() * 0.5 < max_hd: return [ch]
	var use_x: bool = waabb.size.x >= waabb.size.z; var mn: float = INF; var mx: float = -INF
	for j: int in range(cnt):
		var c: float = (xfs[j] as Transform3D).origin.x if use_x else (xfs[j] as Transform3D).origin.z; mn = minf(mn, c); mx = maxf(mx, c)
	var mid: float = 0.5 * (mn + mx); var cols: PackedColorArray = ch["cols"] as PackedColorArray; var cust: PackedFloat32Array = ch["customs"] as PackedFloat32Array
	var la: Dictionary = {"xfs": [], "cols": PackedColorArray(), "customs": PackedFloat32Array(), "has_col": bool(ch["has_col"]), "bt": int(ch.get("bt", 1))}
	var ra: Dictionary = {"xfs": [], "cols": PackedColorArray(), "customs": PackedFloat32Array(), "has_col": bool(ch["has_col"]), "bt": int(ch.get("bt", 1))}
	for j: int in range(cnt):
		var xf: Transform3D = xfs[j] as Transform3D; var c: float = xf.origin.x if use_x else xf.origin.z
		var dst: Dictionary = la if ((c <= mid) if (mx - mn > 0.1) else (j < cnt / 2)) else ra; (dst["xfs"] as Array).append(xf)
		if j < cols.size(): var dc: PackedColorArray = dst["cols"] as PackedColorArray; dc.append(cols[j]); dst["cols"] = dc
		if j * 4 + 3 < cust.size(): var dcu: PackedFloat32Array = dst["customs"] as PackedFloat32Array; dcu.append_array(PackedFloat32Array([cust[j * 4], cust[j * 4 + 1], cust[j * 4 + 2], cust[j * 4 + 3]])); dst["customs"] = dcu
	if (la["xfs"] as Array).is_empty() or (ra["xfs"] as Array).is_empty(): return [ch]
	var out: Array = _split_safe_chunk(la, maabb, max_hd, depth + 1); out.append_array(_split_safe_chunk(ra, maabb, max_hd, depth + 1)); return out
func _resolve_transform(item: Dictionary, rg: _RoadGraph, dem: _DemMesher) -> Transform3D:
	var pos: Vector3 = Vector3.ZERO; var yaw_r: float = float(item["yaw_rad"]) if item.has("yaw_rad") else deg_to_rad(float(item.get("yaw_deg", item.get("yaw_offset_deg", 0.0))))
	var rp: Variant = item.get("pos", null)
	if rp is Array and (rp as Array).size() >= 3: pos = Vector3(float((rp as Array)[0]), float((rp as Array)[1]), float((rp as Array)[2]))
	elif item.has("x") and item.has("z"): var x: float = float(item["x"]); var z: float = float(item["z"]); pos = Vector3(x, float(item["y"]) if item.has("y") else dem.sample_ground_y(x, z), z)
	else:
		var eid: String = str(item.get("edge_id", "")).strip_edges(); var s_m: float = float(item.get("edge_s_m", item.get("s_m", 0.0))); var lat: float = float(item.get("lateral_m", 0.0)); var smp: Dictionary = rg.sample_edge_frame(eid, s_m) if not eid.is_empty() else rg.get_spline_sample_at_s(s_m)
		var bp: Vector3 = (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lat; var gy: float = float(item["y"]) if item.has("y") else (bp.y if absf(lat) <= float(smp["width_m"]) * 0.5 + 3.0 else dem.sample_ground_y(bp.x, bp.z)); pos = Vector3(bp.x, gy, bp.z); var fwd: Vector3 = smp["forward"] as Vector3
		if not item.has("yaw_rad"): yaw_r += atan2(-fwd.x, -fwd.z)
	var sc_v: Variant = item.get("scale", 1.0); var sc: Vector3 = Vector3.ONE
	if sc_v is Array and (sc_v as Array).size() >= 3: sc = Vector3(maxf(0.1, float((sc_v as Array)[0])), maxf(0.1, float((sc_v as Array)[1])), maxf(0.1, float((sc_v as Array)[2])))
	elif typeof(sc_v) == TYPE_FLOAT or typeof(sc_v) == TYPE_INT: sc = Vector3.ONE * maxf(0.1, float(sc_v))
	var b: Basis = Basis.IDENTITY.rotated(Vector3.UP, yaw_r); var pitch_r: float = float(item.get("pitch_rad", 0.0))
	if absf(pitch_r) > 0.0001: b = b.rotated(b.x.normalized(), pitch_r)
	var tx_d: float = clampf(float(item.get("tilt_x_deg", 0.0)), -6.0, 6.0); var tz_d: float = clampf(float(item.get("tilt_z_deg", 0.0)), -6.0, 6.0)
	if absf(tx_d) > 0.01 or absf(tz_d) > 0.01: b = b * Basis.from_euler(Vector3(deg_to_rad(tx_d), 0.0, deg_to_rad(tz_d)))
	return Transform3D(b.scaled_local(sc), pos)
func _try_add_custom_collider(col_body: StaticBody3D, kind: String, xf: Transform3D) -> bool:
	var ob: Basis = xf.basis.orthonormalized()
	for spec_v: Variant in _Catalog.get_custom_box_colliders():
		var spec: Array = spec_v as Array
		if kind.contains(str(spec[0])):
			for bx_v: Variant in (spec[1] as Array): var bx: Array = bx_v as Array; _add_col(col_body, _get_box(str(bx[0]), bx[1] as Vector3), Transform3D(ob, xf * (bx[2] as Vector3)))
			return true
	for cspec_v: Variant in _Catalog.get_custom_cyl_colliders():
		var cs: Array = cspec_v as Array
		if kind.contains(str(cs[0])): _add_col(col_body, _get_cyl(str(cs[1]), float(cs[2]), float(cs[3])), Transform3D(ob, xf * Vector3(0.0, float(cs[4]), 0.0))); return true
	return false
func _add_hero_colliders(col_body: StaticBody3D, kind: String, xf: Transform3D, hd: Dictionary, local_aabb: AABB) -> void:
	if _is_no_collider_asset(kind) or _try_add_custom_collider(col_body, kind, xf): return
	var ob: Basis = xf.basis.orthonormalized()
	if kind.contains("gantry"):
		var shw: float = maxf(float(hd.get("span_width_m", 24.4)) * 0.5, 11.8); var ls: BoxShape3D = _get_box("gantry_leg", Vector3(0.80, 7.2, 0.80))
		for sx: float in [-shw, shw]: _add_col(col_body, ls, Transform3D(ob, xf * Vector3(sx, 3.6, 0.0)))
	elif kind.contains("metro_suoi_tien"):
		var sz: Vector3 = Vector3(clampf(local_aabb.size.x * 0.88, 10.0, 22.0), maxf(8.0, local_aabb.size.y * 0.85), clampf(local_aabb.size.z * 0.92, 40.0, 96.0)) if local_aabb.size.length_squared() > 1.0 else Vector3(14.0, 10.0, 72.0); var mc: Vector3 = local_aabb.get_center() if local_aabb.size.length_squared() > 1.0 else Vector3.ZERO; _add_col(col_body, _get_box("metro_station_box", sz), Transform3D(ob, xf * Vector3(mc.x, sz.y * 0.5, mc.z)))
	else:
		for hsp_v: Variant in _Catalog.get_hero_aabb_box_specs():
			var hsp: Array = hsp_v as Array
			if kind.contains(str(hsp[0])): var sz: Vector3 = Vector3(maxf(6.0, local_aabb.size.x * 0.90), maxf(6.0, local_aabb.size.y * 0.90), maxf(6.0, local_aabb.size.z * 0.90)) if local_aabb.size.length_squared() > 1.0 else (hsp[1] as Vector3); var mc: Vector3 = local_aabb.get_center() if local_aabb.size.length_squared() > 1.0 else Vector3.ZERO; _add_col(col_body, _get_box("hero_box_%s" % kind, sz), Transform3D(ob, xf * Vector3(mc.x, sz.y * 0.5, mc.z))); return
func _append_hero_lamps(kind: String, xf: Transform3D) -> void:
	for rl_v: Variant in _Catalog.get_hero_lamp_rules():
		var rl: Array = rl_v as Array
		if kind.contains(str(rl[0])):
			for off_v: Variant in (rl[1] as Array): lamp_positions.append(xf * (off_v as Vector3))
			return
func _add_batch_collider(col_body: StaticBody3D, atype: String, xf: Transform3D, maabb: AABB) -> void:
	if _is_no_collider_asset(atype) or _matches_any(atype, _Catalog.get_batch_skip_collider_keywords()) or atype.contains("parking_car_sedan") or atype.contains("parking_suv_pickup"): return
	var is_fol_col: bool = atype.begins_with("tree_") or atype.begins_with("shrub_") or atype.begins_with("forest_")
	if not is_fol_col and _try_add_custom_collider(col_body, atype, xf): return
	var ob: Basis = xf.basis.orthonormalized()
	if atype.contains("reach_stacker_port"): _add_col(col_body, _get_box("p_reach_stacker", Vector3(4.0, 5.5, 10.5)), Transform3D(ob, xf * Vector3(0.0, 2.75, 0.0)))
	elif atype.contains("parked_container_tractor"): _add_col(col_body, _get_box("p_cont_tractor", Vector3(2.6, 4.0, 14.8)), Transform3D(ob, xf * Vector3(0.0, 2.0, 0.0)))
	elif atype.contains("parked_box_truck"): _add_col(col_body, _get_box("p_box_truck", Vector3(2.4, 3.2, 7.6)), Transform3D(ob, xf * Vector3(0.0, 1.6, 0.0)))
	elif _is_building_type(atype): var sz: Vector3 = Vector3(maxf(3.0, maabb.size.x * 0.90), maxf(4.0, maabb.size.y * 0.90), maxf(3.0, maabb.size.z * 0.90)); var mc: Vector3 = maabb.get_center(); _add_col(col_body, _get_box("bldg_%s" % atype, sz), Transform3D(ob, xf * Vector3(mc.x, sz.y * 0.5, mc.z)))
	elif atype.contains("roadwork_barrier"): _add_col(col_body, _get_box("barrier_4m", Vector3(4.0, 1.35, 0.75)), Transform3D(ob, xf * Vector3(0.0, 0.675, 0.0)))
	elif atype.contains("orange_white_barrier_row"): var bsz: Vector3 = Vector3(clampf(maabb.size.x * 0.92, 0.50, 8.0), clampf(maabb.size.y * 0.95, 0.85, 1.5), clampf(maabb.size.z * 0.90, 0.50, 8.0)); var bc: Vector3 = maabb.get_center(); _add_col(col_body, _get_box("barrier_row_s5", bsz), Transform3D(ob, xf * Vector3(bc.x, bsz.y * 0.5, bc.z)))
	elif atype.contains("parked_coach"): _add_col(col_body, _get_box("p_coach", Vector3(2.5, 3.5, 11.8)), Transform3D(ob, xf * Vector3(0.0, 1.75, 0.0)))
	elif atype.contains("parked_flatbed_truck") or atype.contains("parked_chassis_flatbed"): _add_col(col_body, _get_box("p_flatbed", Vector3(2.5, 3.2, 8.6)), Transform3D(ob, xf * Vector3(0.0, 1.6, 0.0)))
	elif atype.contains("bus_stop_shelter"): _add_col(col_body, _get_box("bus_shelter", Vector3(5.2, 3.0, 2.0)), Transform3D(ob, xf * Vector3(0.0, 1.5, 0.0)))
	elif atype.contains("gantry_lane_blue"): _add_col(col_body, _get_cyl("cyl_gantry_lane", 0.22, 6.0), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 3.0, 0.0)))
	elif atype.contains("billboard_truss"):
		var bc: CylinderShape3D = _get_cyl("cyl_bb_truss", 0.35, 6.0)
		for sx: float in [-2.6, 2.6]: _add_col(col_body, bc, Transform3D(ob, xf * Vector3(sx, 3.0, 0.0)))
	elif atype.contains("telecom_tower_lattice") or atype.contains("billboard_frame_bare") or atype.contains("billboard_safety_mono") or atype.contains("twin_billboard_eastbank") or atype.contains("sign_urban_zone"): var rad: float = 0.55 if atype.contains("telecom_tower") else (0.45 if (atype.contains("billboard_frame_bare") or atype.contains("twin_billboard")) else (0.40 if atype.contains("billboard_safety") else 0.25)); var ch: float = 8.0 if atype.contains("telecom_tower") else (5.5 if atype.contains("sign_urban_zone") else 7.0); _add_col(col_body, _get_cyl("cyl_%s" % atype, rad, ch), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, ch * 0.5, 0.0)))
	elif atype.contains("highmast_floodlight"): _add_col(col_body, _get_cyl("cyl_highmast", 0.28, 8.0), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 4.0, 0.0)))
	elif atype.contains("bridge_camera_arm"): _add_col(col_body, _get_cyl("cyl_cam_arm", 0.18, 6.0), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 3.0, 0.0)))
	elif atype.contains("traffic_light"): _add_col(col_body, _get_cyl("cyl_tlight_mast", 0.20, 5.6), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 2.8, 0.0)))
	elif atype.contains("lamp_") or atype.contains("median_lamp") or atype.contains("utility_pole") or atype == "street_lamp" or atype.begins_with("tree_") or atype.contains("palm"): _add_col(col_body, _get_cyl("cyl_%s" % atype, 0.24 if (atype.begins_with("tree_") or atype.contains("palm")) else 0.16, 5.5), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 2.75, 0.0)))
func _get_or_load_batch_mesh(atype: String, hint_path: String, road_mats: _Mats) -> Mesh:
	if _mesh_cache.has(atype): return _mesh_cache[atype] as Mesh
	var cat_p: String = str(_Catalog.get_asset_catalog().get(atype, _Catalog.get_batch_glb_map().get(atype, ""))); var raw_path: String = cat_p if (not cat_p.is_empty() and ResourceLoader.exists(cat_p)) else (hint_path if not hint_path.is_empty() else cat_p); var glb_path: String = _resolve_existing_glb_path(raw_path)
	var mesh: Mesh = _extract_glb_mesh(glb_path, _is_foliage_type(atype)) if not glb_path.is_empty() else null
	if mesh == null: mesh = _build_fallback_batch_mesh(atype, road_mats)
	_mesh_cache[atype] = mesh; return mesh
func _extract_glb_mesh(glb_path: String, foliage: bool) -> Mesh:
	if not ResourceLoader.exists(glb_path): return null
	var packed: Resource = ResourceLoader.load(glb_path); var root: Node = (packed as PackedScene).instantiate() if packed is PackedScene else null
	if root == null: return null
	var sts: Dictionary = {}; var mats: Dictionary = {}; var keys: Array[String] = []; _collect_meshes(root, Transform3D.IDENTITY, sts, mats, keys, foliage); var out: ArrayMesh = ArrayMesh.new(); var tot_tris: int = 0
	for k: String in keys:
		var st: SurfaceTool = sts[k] as SurfaceTool; st.index(); var idx: int = out.get_surface_count(); st.commit(out)
		if out.get_surface_count() > idx:
			tot_tris += (out.surface_get_array_index_len(idx) if out.surface_get_array_index_len(idx) > 0 else out.surface_get_array_len(idx)) / 3
			if mats[k] != null: var mat_k: Material = mats[k] as Material; out.surface_set_material(idx, mat_k); out.surface_set_name(idx, mat_k.resource_name)
	root.free()
	if not foliage and tot_tris >= 400 and out.get_surface_count() > 0:
		var imp: ImporterMesh = ImporterMesh.new()
		for si: int in range(out.get_surface_count()): imp.add_surface(Mesh.PRIMITIVE_TRIANGLES, out.surface_get_arrays(si), [], {}, out.surface_get_material(si), out.surface_get_name(si))
		imp.generate_lods(deg_to_rad(60.0), deg_to_rad(60.0), []); var lod_m: ArrayMesh = imp.get_mesh()
		if lod_m != null and lod_m.get_surface_count() == out.get_surface_count(): return lod_m
	return out if out.get_surface_count() > 0 else null
func _collect_meshes(node: Node, px: Transform3D, sts: Dictionary, mats: Dictionary, keys: Array[String], foliage: bool) -> void:
	var xf: Transform3D = px * (node as Node3D).transform if node is Node3D else px
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		for si: int in range(mi.mesh.get_surface_count()):
			if mi.mesh.surface_get_primitive_type(si) != Mesh.PRIMITIVE_TRIANGLES: continue
			var m: Material = mi.get_active_material(si)
			if foliage and m is BaseMaterial3D and (m as BaseMaterial3D).transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
				var dup: BaseMaterial3D = (m as BaseMaterial3D).duplicate() as BaseMaterial3D
				if dup != null: dup.alpha_scissor_threshold = minf(dup.alpha_scissor_threshold, 0.22); dup.cull_mode = BaseMaterial3D.CULL_DISABLED; m = dup
			var key: String = "%d_%d" % [m.get_instance_id() if m != null else 0, mi.mesh.surface_get_format(si)]
			if not sts.has(key): var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); sts[key] = st; mats[key] = m; keys.append(key)
			(sts[key] as SurfaceTool).append_from(mi.mesh, si, xf)
	for ch: Node in node.get_children(): _collect_meshes(ch, xf, sts, mats, keys, foliage)
static func _fb_box(st: SurfaceTool, p: Vector3, sz: Vector3, c: Color) -> void: _Guardrails._emit_box_to_st(st, p, Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, sz, c)
func _build_fallback_hero(kind: String, _road_mats: _Mats) -> Node3D:
	var root: Node3D = Node3D.new(); var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if kind.contains("gantry"):
		for sx: float in [-12.2, 12.2]: _fb_box(st, Vector3(sx, 3.6, 0.0), Vector3(0.7, 7.2, 0.7), Color(0.72, 0.75, 0.78))
		_fb_box(st, Vector3(0.0, 6.8, 0.0), Vector3(25.2, 0.9, 0.7), Color(0.74, 0.78, 0.82)); _fb_box(st, Vector3(0.0, 6.8, 0.45), Vector3(12.0, 1.6, 0.14), Color(0.06, 0.36, 0.68))
	elif kind.contains("viaduct_span"): _fb_box(st, Vector3(0.0, 4.2, 0.0), Vector3(2.2, 8.4, 3.0), Color(0.76, 0.77, 0.78)); _fb_box(st, Vector3(0.0, 9.2, 0.0), Vector3(10.0, 1.8, 28.0), Color(0.84, 0.85, 0.84))
	elif kind.contains("bxmd_gate"):
		for sx: float in [-8.9, 8.9]: _fb_box(st, Vector3(sx, 2.1, 0.0), Vector3(2.6, 4.2, 4.4), Color(0.84, 0.86, 0.88))
		_fb_box(st, Vector3(0.0, 7.1, 0.0), Vector3(18.6, 1.2, 1.4), Color(0.14, 0.38, 0.68))
	elif kind.contains("metro_suoi_tien"): _fb_box(st, Vector3(0.0, 6.5, 0.0), Vector3(16.0, 11.0, 76.0), Color(0.18, 0.44, 0.74))
	elif kind.contains("ung_buou"): _fb_box(st, Vector3(0.0, 9.5, 0.0), Vector3(34.0, 19.0, 18.0), Color(0.92, 0.93, 0.94))
	elif kind.contains("showroom"): _fb_box(st, Vector3(0.0, 6.0, 0.0), Vector3(18.0, 12.0, 14.0), Color(0.78, 0.16, 0.16))
	else: _fb_box(st, Vector3(0.0, 7.0, -4.2), Vector3(54.0, 14.0, 14.0), Color(0.90, 0.92, 0.94)); _fb_box(st, Vector3(0.0, 6.1, 5.5), Vector3(56.0, 0.7, 9.0), Color(0.24, 0.42, 0.56))
	st.index(); st.generate_normals(); var mi: MeshInstance3D = MeshInstance3D.new(); mi.name = "FallbackMesh"; mi.mesh = st.commit(); mi.mesh.surface_set_material(0, _Mats.make_simple_mat(Color.WHITE, 0.48, 0.18, false)); root.add_child(mi); return root
func _build_fallback_batch_mesh(atype: String, road_mats: _Mats) -> Mesh:
	if atype == "street_lamp" or atype == "slalom_cone" or atype.begins_with("qcvn_sign"): return _Guardrails.build_fallback_sign_or_structure_mesh(atype, road_mats.mat_lamp_emissive)
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if atype.contains("viaduct_span"): _fb_box(st, Vector3(0.0, 4.2, 0.0), Vector3(2.2, 8.4, 3.0), Color(0.76, 0.77, 0.78)); _fb_box(st, Vector3(0.0, 9.2, 0.0), Vector3(10.0, 1.8, 28.0), Color(0.84, 0.85, 0.84))
	elif _is_building_type(atype): var h: float = 48.0 if atype.contains("highrise") else (7.5 if (atype.contains("machinery") or atype.contains("steel_depot")) else (11.5 if atype.contains("corner_cafe") else 12.0)); var w: float = 22.0 if atype.contains("highrise") else (16.0 if atype.contains("machinery") else (11.0 if (atype.contains("steel_depot") or atype.contains("corner_cafe")) else 6.0)); _fb_box(st, Vector3(0.0, h * 0.5, 0.0), Vector3(w, h, 18.0 if atype.contains("highrise") else (14.0 if atype.contains("machinery") else 10.0)), Color(0.86, 0.84, 0.78))
	elif _is_vehicle_type(atype) or atype.contains("reach_stacker_port"): var vz: Vector3 = Vector3(4.0, 5.5, 10.5) if atype.contains("reach_stacker") else (Vector3(2.6, 4.0, 14.8) if (atype.contains("container_tractor") or atype.contains("trailer_convoy")) else (Vector3(2.4, 3.2, 7.6) if atype.contains("box_truck") else (Vector3(1.9, 1.6, 4.6) if (atype.contains("sedan") or atype.contains("suv") or atype.contains("motorbike")) else Vector3(2.5, 3.5, 11.8)))); _fb_box(st, Vector3(0.0, vz.y * 0.5, 0.0), vz, Color(0.86, 0.32, 0.12))
	elif atype.contains("bus_stop_shelter"): _fb_box(st, Vector3(0.0, 1.5, 0.0), Vector3(5.2, 3.0, 2.0), Color(0.18, 0.44, 0.78))
	elif atype.contains("tree") or atype.contains("palm") or atype.contains("shrub") or atype.contains("forest"):
		var th: float = 0.6 if atype.contains("shrub") else 4.2; var cs: float = 1.6 if atype.contains("shrub") else (9.0 if atype.contains("forest") else 4.8)
		if not atype.contains("shrub"): _fb_box(st, Vector3(0.0, th * 0.5, 0.0), Vector3(0.38, th, 0.38), Color(0.42, 0.32, 0.22))
		_fb_box(st, Vector3(0.0, th + cs * 0.4, 0.0), Vector3(cs, cs * 0.85, cs), Color(0.22, 0.44, 0.18))
	elif atype.contains("roadwork_barrier") or atype.contains("barrier_row"): _fb_box(st, Vector3(0.0, 0.62, 0.0), Vector3(4.0, 1.24, 0.65), Color(0.95, 0.38, 0.08))
	else: _fb_box(st, Vector3(0.0, 4.5, 0.0), Vector3(0.26, 9.0, 0.26), Color(0.68, 0.69, 0.70))
	st.index(); st.generate_normals(); var m: ArrayMesh = st.commit(); m.surface_set_material(0, _Mats.make_simple_mat(Color.WHITE, 0.78, 0.0, false)); return m
func _get_box(key: String, sz: Vector3) -> BoxShape3D:
	if not _shared_shapes.has(key): var bs: BoxShape3D = BoxShape3D.new(); bs.size = sz; _shared_shapes[key] = bs
	return _shared_shapes[key] as BoxShape3D
func _get_cyl(key: String, rad: float, h: float) -> CylinderShape3D:
	if not _shared_shapes.has(key): var cs: CylinderShape3D = CylinderShape3D.new(); cs.radius = rad; cs.height = h; _shared_shapes[key] = cs
	return _shared_shapes[key] as CylinderShape3D
static func _add_col(body: StaticBody3D, shape: Shape3D, xf: Transform3D) -> void: var cs: CollisionShape3D = CollisionShape3D.new(); cs.shape = shape; cs.transform = xf; body.add_child(cs)
static func _compute_node_aabb(node: Node, px: Transform3D = Transform3D.IDENTITY, is_root: bool = true) -> AABB:
	var res: AABB = AABB(); var has_a: bool = false; var xf: Transform3D = Transform3D.IDENTITY if is_root else (px * (node as Node3D).transform if node is Node3D else px)
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var a: AABB = (node as MeshInstance3D).mesh.get_aabb()
		if a.size.length_squared() > 1e-6:
			for ci: int in range(8): var wc: Vector3 = xf * a.get_endpoint(ci); res = AABB(wc, Vector3.ZERO) if not has_a else res.expand(wc); has_a = true
	for ch: Node in node.get_children():
		var ca: AABB = _compute_node_aabb(ch, xf, false)
		if ca.size.length_squared() > 1e-6: res = ca if not has_a else res.merge(ca); has_a = true
	return res
func _get_countdown_material() -> ShaderMaterial:
	if _countdown_mat != null: return _countdown_mat
	var sh: Resource = ResourceLoader.load(SHADER_TRAFFIC_COUNTDOWN) if ResourceLoader.exists(SHADER_TRAFFIC_COUNTDOWN) else null
	if sh is Shader: _countdown_mat = ShaderMaterial.new(); _countdown_mat.shader = sh as Shader; _countdown_mat.resource_name = "mat_traffic_countdown_live"
	return _countdown_mat
func _bind_countdown_shader_to_mesh(mesh: Mesh) -> void:
	var cd_mat: ShaderMaterial = _get_countdown_material()
	if cd_mat == null or mesh == null: return
	for si: int in range(mesh.get_surface_count()):
		if mesh.surface_get_material(si) != null and mesh.surface_get_material(si).resource_name.begins_with("mat_traffic_countdown_live"): mesh.surface_set_material(si, cd_mat)
func apply_shared_detail_normal(mesh: Mesh, uv_scale: float = 6.0) -> int:
	if mesh == null: return 0
	if _detail_normal_tex == null and ResourceLoader.exists(TEX_SHARED_DETAIL_NORMAL): _detail_normal_tex = ResourceLoader.load(TEX_SHARED_DETAIL_NORMAL) as Texture2D
	if _detail_normal_tex == null: return 0
	var bound: int = 0
	for si: int in range(mesh.get_surface_count()):
		if not (mesh.surface_get_material(si) is StandardMaterial3D): continue
		var std: StandardMaterial3D = mesh.surface_get_material(si) as StandardMaterial3D; var sn: String = (mesh as ArrayMesh).surface_get_name(si) if mesh is ArrayMesh else ""
		if std.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED or _is_vcol_skip_mat(std, sn) or (std.albedo_texture != null and (mesh.surface_get_format(si) & Mesh.ARRAY_FORMAT_TEX_UV2) == 0): continue
		var dup: StandardMaterial3D = std.duplicate() as StandardMaterial3D
		if dup == null: continue
		dup.detail_enabled = true; dup.detail_normal = _detail_normal_tex; dup.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL; dup.uv1_triplanar = false
		if dup.albedo_texture != null: dup.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2; dup.normal_scale = minf(dup.normal_scale, 0.45)
		else: dup.detail_uv_layer = BaseMaterial3D.DETAIL_UV_1; dup.uv1_scale = Vector3(uv_scale, uv_scale, 1.0) if uv_scale > 0.0 else dup.uv1_scale
		mesh.surface_set_material(si, dup); bound += 1
	return bound
static func _is_vcol_skip_mat(bm: BaseMaterial3D, sname: String = "") -> bool:
	var tr: BaseMaterial3D.Transparency = bm.transparency
	if (tr != BaseMaterial3D.TRANSPARENCY_DISABLED and tr != BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR) or bm.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED or (bm.emission_enabled and (bm.albedo_texture == null or bm.emission_texture == null)): return true
	return _matches_any((bm.resource_name + " " + sname).to_lower(), VCOL_SKIP_MAT_KEYWORDS) or (bm.metallic >= 0.75 and bm.roughness <= 0.25)
static func _mesh_has_color_array(mesh: Mesh) -> bool:
	if mesh == null: return false
	for si: int in range(mesh.get_surface_count()):
		if (mesh.surface_get_format(si) & Mesh.ARRAY_FORMAT_COLOR) != 0: return true
	return false
static func _vcol_dup_mat(sm: Material, sn: String, skip_glass: bool) -> BaseMaterial3D:
	if not (sm is BaseMaterial3D): return null
	var bm: BaseMaterial3D = sm as BaseMaterial3D; var want_vc: bool = not (skip_glass and _is_vcol_skip_mat(bm, sn))
	var dup: BaseMaterial3D = (bm.duplicate() as BaseMaterial3D) if bm.vertex_color_use_as_albedo != want_vc else null
	if dup != null: dup.vertex_color_use_as_albedo = want_vc
	return dup
static func _enable_vertex_color_albedo(mesh: Mesh, require_color_stream: bool = false, skip_glass: bool = true) -> void:
	if mesh == null: return
	for si: int in range(mesh.get_surface_count()):
		if require_color_stream and (mesh.surface_get_format(si) & Mesh.ARRAY_FORMAT_COLOR) == 0: continue
		var dup: BaseMaterial3D = _vcol_dup_mat(mesh.surface_get_material(si), (mesh as ArrayMesh).surface_get_name(si) if mesh is ArrayMesh else "", skip_glass)
		if dup != null: mesh.surface_set_material(si, dup)
static func _enable_vertex_color_on_node(node: Node) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null and _mesh_has_color_array((node as MeshInstance3D).mesh):
		var mi: MeshInstance3D = node as MeshInstance3D; var dm: Mesh = mi.mesh.duplicate() as Mesh
		if dm != null: _enable_vertex_color_albedo(dm, true, true); mi.mesh = dm
	for ch: Node in node.get_children(): _enable_vertex_color_on_node(ch)
func _apply_detail_normal_on_node(node: Node) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D; var dm: Mesh = mi.mesh.duplicate() as Mesh
		if dm != null and apply_shared_detail_normal(dm) > 0: mi.mesh = dm
	for ch: Node in node.get_children(): _apply_detail_normal_on_node(ch)
func _sanitize_hero_node(node: Node, kind: String) -> void: _Sanitizer.sanitize_hero_node(node, kind, _is_foliage_type(kind), _is_vehicle_type(kind), _is_vcol_skip_mat, _shader_mat_cache)
static func _batch_has_tints(items: Array) -> bool:
	for iv: Variant in items:
		if iv is Dictionary and (iv as Dictionary).get("tint_rgb", null) is Array and ((iv as Dictionary)["tint_rgb"] as Array).size() >= 3: return true
	return false
static func _batch_uses_detail_normal(items: Array) -> bool:
	for iv: Variant in items:
		if iv is Dictionary and bool((iv as Dictionary).get("use_detail_normal", false)): return true
	return false
static func _matches_any(n: String, keywords: PackedStringArray) -> bool:
	for kw: String in keywords:
		if n.contains(kw): return true
	return false
static func _match_rule_float(n: String, rules: Array) -> float:
	for rl_v: Variant in rules:
		if n.contains(str((rl_v as Array)[0])): return float((rl_v as Array)[1])
	return -1.0
static func _is_foliage_type(atype: String) -> bool: return atype.begins_with("tree_") or atype.begins_with("shrub_") or atype.begins_with("grass_") or atype.begins_with("forest_") or atype.begins_with("foliage_vn_") or atype.contains("palm") or atype.contains("treeline") or atype.contains("wild_banana")
static func _is_vehicle_type(atype: String) -> bool: return atype.contains("parking_car_") or atype.contains("parking_suv_") or atype.contains("parked_") or atype.contains("motorbike_row") or atype.contains("port_trailer_convoy") or atype.contains("traffic_vn_")
static func _is_building_type(atype: String) -> bool: return false if (atype.begins_with("prop_") or _is_foliage_type(atype) or _is_vehicle_type(atype)) else _matches_any(atype, _Catalog.get_building_keywords())
static func _is_no_collider_asset(n: String) -> bool: return _matches_any(n, _Catalog.get_no_collider_keywords())
static func resolve_batch_shadow_mode(atype: String, shadow_tier: String, belt_tier: int = 1) -> GeometryInstance3D.ShadowCastingSetting:
	if belt_tier >= 2: return GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var tier: String = shadow_tier.strip_edges().to_lower(); var k: String = atype.strip_edges().to_lower()
	if (tier != "high" and tier != "medium") or k.is_empty() or _matches_any(k, SHADOW_NEVER_KEYWORDS): return GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return GeometryInstance3D.SHADOW_CASTING_SETTING_ON if (k.begins_with("tree_") or k.contains("palm") or _matches_any(k, SHADOW_BELT1_KEYWORDS)) else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
static func _is_mirror_culled_batch(atype: String, vis_r: float) -> bool: return is_equal_approx(vis_r, VIS_RANGE_BELT3_M) or _matches_any(atype, MIRROR_CULLED_BATCH_KEYWORDS)
static func _is_bridge_river_vis(n: String) -> bool: return _matches_any(n, _Catalog.get_bridge_river_vis_keywords())
static func _resolve_hero_lod(kind: String) -> float:
	var ov: float = _match_rule_float(kind, _Catalog.get_vis_range_overrides())
	if ov > 0.0: return ov
	if _matches_any(kind, CRANE_BARGE_VIS_KW): return VIS_RANGE_CRANE_BARGE_M
	var hr: float = _match_rule_float(kind, _Catalog.get_vis_range_hero_rules())
	return VIS_RANGE_BRIDGE_RIVER_M if _is_bridge_river_vis(kind) else (hr if hr > 0.0 else 460.0)
static func _resolve_existing_glb_path(p: String) -> String:
	if p.is_empty() or ResourceLoader.exists(p): return p
	var alt: String = p.replace("/world_vn/heroes/", "/world_vn/landmarks/") if p.contains("/world_vn/heroes/") else p.replace("/world_vn/landmarks/", "/world_vn/heroes/")
	return alt if ResourceLoader.exists(alt) else p
static func _resolve_vis_range(atype: String) -> float:
	var ov: float = _match_rule_float(atype, _Catalog.get_vis_range_overrides())
	if ov > 0.0: return ov
	if _matches_any(atype, VEH_SMALL_VIS_KW): return VIS_RANGE_VEH_SMALL_M
	if _matches_any(atype, VEH_HEAVY_VIS_KW): return VIS_RANGE_VEH_HEAVY_M
	if _matches_any(atype, CRANE_BARGE_VIS_KW): return VIS_RANGE_CRANE_BARGE_M
	if atype.contains("highrise") or atype.contains("westbank_twin_towers") or atype.contains("skyline_cluster"): return VIS_RANGE_HIGHRISE_M
	if atype.contains("midrise_cluster") or atype.contains("kcn_vertical_silhouette"): return VIS_RANGE_MIDRISE_M
	if atype.contains("river_reeds") or atype.contains("water_hyacinth"): return VIS_RANGE_FINE_ASSET_M
	if atype.contains("tree_planter_curb") or atype.contains("sidewalk_clutter") or atype.contains("bollard") or atype.contains("trash_bin"): return 85.0
	if _is_bridge_river_vis(atype): return VIS_RANGE_BRIDGE_RIVER_M
	if atype.contains("belt3") or atype.contains("telecom_tower") or atype.contains("billboard_frame_bare"): return VIS_RANGE_BELT3_M
	var br: float = _match_rule_float(atype, _Catalog.get_vis_range_batch_rules())
	return br if br > 0.0 else (VIS_RANGE_FOREST_M if atype.contains("forest") else (VIS_RANGE_BUILDINGS_M if _is_building_type(atype) else (VIS_RANGE_TALL_ASSET_M if (atype.contains("tree") or atype.contains("palm") or atype.contains("billboard") or atype.contains("gantry") or atype.contains("pole")) else VIS_RANGE_FINE_ASSET_M)))
static func _set_node_lod(node: Node, range_end: float) -> void:
	if not node.scene_file_path.is_empty(): node.scene_file_path = ""
	if node is GeometryInstance3D: _Mats.configure_geometry_lod(node as GeometryInstance3D, range_end, GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	for ch: Node in node.get_children(): _set_node_lod(ch, range_end)
static func _build_lot_tri_grid(parent: Node3D) -> Dictionary:
	var grid: Dictionary = {}; var root_n: Node = parent.get_parent() if (parent != null and parent.name == "SectorAssets" and parent.get_parent() != null) else parent
	if root_n == null: return grid
	for grp_n: String in ["UrbanGroundLayers", "DemTerrain", "RoadNetwork"]:
		var grp: Node = root_n.get_node_or_null(grp_n)
		if grp == null: continue
		for ch: Node in grp.get_children():
			if not (ch is MeshInstance3D) or (ch as MeshInstance3D).mesh == null: continue
			var cn: String = ch.name
			if not ((cn.begins_with("UrbanGround_Concrete") or cn.begins_with("UrbanGround_Brick") or cn.begins_with("UrbanGround_Asphalt")) if grp_n == "UrbanGroundLayers" else (cn.begins_with("DemNearTerrain") if grp_n == "DemTerrain" else (cn.begins_with("RoadSurface_Asphalt") or cn.begins_with("RoadSurface_Plaza") or cn.begins_with("RoadSidewalks_Brick")))): continue
			var faces: PackedVector3Array = (ch as MeshInstance3D).mesh.get_faces()
			for fi: int in range(0, faces.size(), 3):
				var a: Vector3 = faces[fi]; var b: Vector3 = faces[fi + 1]; var c: Vector3 = faces[fi + 2]; var cr: Vector3 = (b - a).cross(c - a)
				if cr.length_squared() < 1e-6 or absf(cr.normalized().y) < 0.20: continue
				var rec: Array = [a, b, c]; var x0: int = int(floor(minf(a.x, minf(b.x, c.x)) / 16.0)); var x1: int = int(floor(maxf(a.x, maxf(b.x, c.x)) / 16.0)); var z0: int = int(floor(minf(a.z, minf(b.z, c.z)) / 16.0)); var z1: int = int(floor(maxf(a.z, maxf(b.z, c.z)) / 16.0))
				for cz: int in range(z0, z1 + 1):
					for cx: int in range(x0, x1 + 1): var k: Vector2i = Vector2i(cx, cz); var arr: Array = grid.get(k, []) as Array; arr.append(rec); grid[k] = arr
	return grid
static func _sample_lot_tri_y(grid: Dictionary, px: float, pz: float, max_y: float = INF) -> float: return _Sanitizer.sample_lot_tri_y(grid, px, pz, max_y)
static func _sample_surf_y(x: float, z: float, dem: _DemMesher, lot_grid: Dictionary, fb_lift: float, max_y: float = INF) -> float: var my: float = _sample_lot_tri_y(lot_grid, x, z, max_y) if not lot_grid.is_empty() else -INF; return my if is_finite(my) else (dem.sample_ground_y(x, z) + fb_lift)
static func _parse_paved_lots(sector_data: Dictionary, dem: RefCounted) -> Array:
	var out: Array = []; var raw: Variant = sector_data.get("paved_lots", [])
	if not (raw is Array): return out
	for lv: Variant in (raw as Array):
		if not (lv is Dictionary): continue
		var d: Dictionary = lv as Dictionary; var rpts: Variant = d.get("points_xz", d.get("polygon_xz", d.get("pts", [])))
		if not (rpts is Array): continue
		var poly: PackedVector2Array = PackedVector2Array(); var mnx: float = INF; var mxx: float = -INF; var mnz: float = INF; var mxz: float = -INF
		for pv: Variant in (rpts as Array):
			if pv is Array and (pv as Array).size() >= 2:
				var a: Array = pv as Array; var p: Vector2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
				if poly.is_empty() or poly[poly.size() - 1].distance_squared_to(p) > 0.04: poly.append(p); mnx = minf(mnx, p.x); mxx = maxf(mxx, p.x); mnz = minf(mnz, p.y); mxz = maxf(mxz, p.y)
		if poly.size() >= 2 and poly[0].distance_squared_to(poly[poly.size() - 1]) <= 0.04: poly.remove_at(poly.size() - 1)
		if poly.size() < 3: continue
		var kind: String = str(d.get("kind", "concrete_forecourt")).strip_edges().to_lower(); var is_flat: bool = bool(d.get("flat_terrace", kind == "port_quay")); var top_y: float = float(d["y"]) if (is_flat and d.has("y")) else 0.0
		if is_flat and not d.has("y"):
			var my: float = -INF
			for p: Vector2 in poly: my = maxf(my, float(dem.call("sample_ground_y", p.x, p.y)) if (dem != null and dem.has_method("sample_ground_y")) else 0.0)
			top_y = (my if is_finite(my) else 0.0) + 0.08
		out.append({"poly": poly, "min_x": mnx, "max_x": mxx, "min_z": mnz, "max_z": mxz, "is_flat": is_flat, "top_y": top_y})
	return out
static func _align_parked_vehicle_to_surface(xf: Transform3D, dem: _DemMesher, rg: _RoadGraph, paved_lots: Array, maabb: AABB, lot_grid: Dictionary = {}) -> Transform3D:
	if dem == null: return xf
	var c: Vector3 = xf.origin; var pt2: Vector2 = Vector2(c.x, c.z); var gy: float = dem.sample_ground_y(c.x, c.z); var matched: bool = false; var best_flat: bool = false; var best_y: float = -INF
	for lv: Variant in paved_lots:
		var lr: Dictionary = lv as Dictionary
		if c.x < float(lr["min_x"]) or c.x > float(lr["max_x"]) or c.z < float(lr["min_z"]) or c.z > float(lr["max_z"]): continue
		if not Geometry2D.is_point_in_polygon(pt2, lr["poly"] as PackedVector2Array): continue
		var lf: bool = bool(lr["is_flat"]); var ly: float = float(lr["top_y"]) if lf else (gy + 0.085)
		if (not matched) or (lf and not best_flat) or (lf == best_flat and ly > best_y): matched = true; best_flat = lf; best_y = ly
	var max_surf: float = c.y + 2.5; var mesh_y: float = _sample_lot_tri_y(lot_grid, c.x, c.z, max_surf) if not lot_grid.is_empty() else -INF; var surf_y: float = mesh_y if is_finite(mesh_y) else (best_y if matched else gy)
	var conform_slope: bool = (not (matched and best_flat and absf(mesh_y - best_y) < 0.02)) if is_finite(mesh_y) else ((not best_flat) if matched else true)
	if not is_finite(mesh_y) and not matched and rg != null:
		var nq: Dictionary = rg.query_nearest_drivable_surface(pt2)
		if bool(nq.get("found", false)) and float(nq.get("dist_m", INF)) <= float(nq.get("half_w", 0.0)) + 0.5: surf_y = float(nq.get("road_y", nq.get("y", c.y))); conform_slope = false
	if absf(c.y - surf_y) > 2.5: return xf
	if not conform_slope: return Transform3D(xf.basis, Vector3(c.x, surf_y, c.z))
	var hl: float = clampf(maabb.size.z * 0.36, 0.75, 4.5); var hw: float = clampf(maabb.size.x * 0.40, 0.45, 1.35); var lift: float = 0.085 if matched else 0.0
	var fwd: Vector3 = -xf.basis.z; fwd.y = 0.0; fwd = fwd.normalized() if fwd.length_squared() > 1e-4 else Vector3.FORWARD; var rgt: Vector3 = fwd.cross(Vector3.UP).normalized()
	var y_f: float = _sample_surf_y(c.x + fwd.x * hl, c.z + fwd.z * hl, dem, lot_grid, lift, max_surf); var y_b: float = _sample_surf_y(c.x - fwd.x * hl, c.z - fwd.z * hl, dem, lot_grid, lift, max_surf)
	var y_r: float = _sample_surf_y(c.x + rgt.x * hw, c.z + rgt.z * hw, dem, lot_grid, lift, max_surf); var y_l: float = _sample_surf_y(c.x - rgt.x * hw, c.z - rgt.z * hw, dem, lot_grid, lift, max_surf)
	var pitch_r: float = clampf(atan2(y_f - y_b, 2.0 * hl), -0.24, 0.24); var roll_r: float = clampf(atan2(y_r - y_l, 2.0 * hw), -0.18, 0.18); var surf_top: float = maxf(surf_y, maxf(0.5 * (y_f + y_b), 0.5 * (y_r + y_l)))
	return Transform3D(Basis(rgt, Vector3.UP, -fwd).rotated(rgt, pitch_r).rotated(-fwd, roll_r).scaled_local(xf.basis.get_scale()), Vector3(c.x, surf_top, c.z))
