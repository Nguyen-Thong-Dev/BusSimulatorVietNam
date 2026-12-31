extends RefCounted

# Complete Drivable Sector Assembler for Real-World Map Engine v2 (v0.2.1 — ADR-0008 Rev 4).
# Builds Node3D ("Sector_<sector_id>") for express_6lane (22.6m + 1.6m Jersey + anti-glare mesh),
# frontage_2lane (7.4m + brick sidewalk / gravel shoulder), urban_4lane, highway_4lane,
# bridge_4lane, plaza_apron, ramp_1lane, side_road, turnaround_loop, ql20_2lane & pass_2lane.

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd"); const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")
const _RiverBridge := preload("res://world/map/RiverBridgeBuilder.gd"); const _AssetBatcher := preload("res://world/map/SectorAssetBatcher.gd")
const _JunctionMesher := preload("res://world/map/RoadJunctionMesher.gd"); const _StaticMerger := preload("res://world/map/SectorStaticMerger.gd"); const _LampPools := preload("res://world/map/SectorLampPoolBuilder.gd"); const _Plinths := preload("res://world/map/BuildingPlinthMesher.gd"); const _Underpass := preload("res://world/map/UnderpassBuilder.gd"); const _MountainPass := preload("res://world/map/MountainPassMesher.gd")
const SHADER_TERRAIN_4L: String = "res://shaders/vn_terrain_splat_4l.gdshader"; const SHADER_RIVER_WATER: String = "res://shaders/vn_river_water.gdshader"
const PATH_CITY_MESHER: String = "res://world/map/CityBlockMesher.gd"; const PATH_STREET_MESHER: String = "res://world/map/StreetDetailMesher.gd"; const PATH_UNDERPASS_MESHER: String = "res://world/map/UnderpassBuilder.gd"
const PATH_URBAN_MESHER: String = "res://world/map/UrbanGroundLotMesher.gd"; const PATH_HORIZON_MESHER: String = "res://world/map/Horizon25DBackdrop.gd"; const PATH_VERGE_SCATTER: String = "res://world/map/RoadsideVergeScatter.gd"
const SUBCHUNK_SPAN_M: float = 180.0; const MEDIAN_MESH_H_M: float = 0.85; const VIS_RANGE_MARKINGS_M: float = 285.0; const VIS_RANGE_EDGE_CHUNK_M: float = 280.0
const VIS_RANGE_DELINEATOR_M: float = 245.0; const VIS_RANGE_PLANTERS_M: float = 305.0; const RAMP_SUPPRESS_DIST_M: float = 16.0; const SIDE_LOOP_SUPPRESS_DIST_M: float = 14.0
const CURB_H_M: float = 0.13; const CURB_BEVEL_M: float = 0.14; const CURB_TOP_M: float = 0.14; const SIDEWALK_W_M: float = 3.20; const SIDEWALK_SIDE_ROAD_W_M: float = 2.20
const ROAD_LAT_FRACS: Array = [-0.50, -0.32, -0.14, 0.0, 0.14, 0.32, 0.50]

static func create_map_materials(road_mats: _Mats) -> Dictionary:
	var wet: float = road_mats.wetness if road_mats != null else 0.0; var qt: int = road_mats.quality_tier if road_mats != null else 2; var nf: float = road_mats.night_factor if road_mats != null else 0.0
	return {"terrain_4l": _build_terrain_4l_material(wet, qt), "river_water": _build_river_water_material(wet, nf, qt)}
func build_sector(road_graph: _RoadGraph, sector_id: String, sector_data: Dictionary, road_mats: _Mats, map_mats: Dictionary) -> Node3D:
	var sector_root: Node3D = Node3D.new(); sector_root.name = "Sector_%s" % sector_id; sector_root.process_mode = Node.PROCESS_MODE_PAUSABLE
	var stats: Dictionary = {"sector_id": sector_id, "road_edges": 0, "road_triangles": 0, "curb_sidewalk_triangles": 0, "guardrail_triangles": 0, "terrain_triangles": 0, "water_triangles": 0, "prop_instances": 0, "prop_multimeshes": 0, "estimated_world_draw_calls": 0, "loaded_from_baked_cache": false}
	var edges: Array[Dictionary] = road_graph.get_sector_edges(sector_id); stats["road_edges"] = edges.size()
	var dem_mesher: _DemMesher = _DemMesher.new(); dem_mesher.prepare(sector_data, road_graph); var plinths: _Plinths = _Plinths.new()
	var road_aabb: AABB = _build_road_network(sector_root, road_graph, edges, sector_data, road_mats, plinths, stats)
	var junc_mesher: _JunctionMesher = _JunctionMesher.new(); var junc_aabb: AABB = junc_mesher.build_junctions_and_approaches(sector_root, sector_id, sector_data, road_graph, dem_mesher, road_mats, stats); junc_mesher.clear()
	var terrain_aabb: AABB = dem_mesher.build_sector_terrain(sector_root, sector_id, sector_data, road_graph, map_mats.get("terrain_4l", road_mats.mat_terrain) as Material, stats)
	var rb_builder: _RiverBridge = _RiverBridge.new(); var lamps: PackedVector3Array = rb_builder.build_rivers_and_bridges(sector_root, sector_id, sector_data, road_graph, road_mats, map_mats.get("river_water", null) as Material, PackedVector3Array(), stats, dem_mesher)
	var underpass_aabb: AABB = _run_optional_mesher(PATH_UNDERPASS_MESHER, "build_underpasses", sector_root, sector_id, sector_data, dem_mesher, road_mats, stats, road_graph)
	var city_aabb: AABB = _run_optional_mesher(PATH_CITY_MESHER, "build_city_layers", sector_root, sector_id, sector_data, dem_mesher, road_mats, stats)
	var street_aabb: AABB = _run_optional_mesher(PATH_STREET_MESHER, "build_street_details", sector_root, sector_id, sector_data, dem_mesher, road_mats, stats)
	var urban_aabb: AABB = _run_optional_mesher(PATH_URBAN_MESHER, "build_urban_ground_layers", sector_root, sector_id, sector_data, dem_mesher, road_mats, stats)
	var horizon_aabb: AABB = _run_optional_mesher(PATH_HORIZON_MESHER, "build_horizon_backdrop", sector_root, sector_id, sector_data, dem_mesher, road_mats, stats)
	var batcher: _AssetBatcher = _AssetBatcher.new(); lamps = batcher.build_sector_assets(sector_root, sector_data, road_graph, dem_mesher, road_mats, lamps, stats, plinths)
	var verge_aabb: AABB = _run_optional_mesher(PATH_VERGE_SCATTER, "build_verge_clutter", sector_root, sector_id, sector_data, dem_mesher, road_mats, stats, road_graph)
	_LampPools.build_sector_lamp_pools(sector_root, lamps, road_graph, dem_mesher, road_mats, stats)
	dem_mesher.clear(); batcher.clear(); _StaticMerger.merge_sector_static_meshes(sector_root, stats)
	var sec_aabb: AABB = road_aabb.merge(terrain_aabb) if road_aabb.size.length_squared() > 0.1 else terrain_aabb
	for opt_aabb: AABB in [junc_aabb, underpass_aabb, city_aabb, street_aabb, urban_aabb, horizon_aabb, verge_aabb]:
		if opt_aabb.size.length_squared() > 0.1: sec_aabb = sec_aabb.merge(opt_aabb)
	sector_root.set_meta("bsvn_sector_id", sector_id); sector_root.set_meta("bsvn_sector_aabb", sec_aabb)
	sector_root.set_meta("bsvn_lamp_positions", lamps); sector_root.set_meta("bsvn_build_stats", stats.duplicate(true))
	return sector_root
func _run_optional_mesher(path: String, method_name: String, sector_root: Node3D, sector_id: String, sector_data: Dictionary, dem_mesher: _DemMesher, road_mats: _Mats, stats: Dictionary, road_graph: _RoadGraph = null) -> AABB:
	if not ResourceLoader.exists(path): return AABB()
	var scr: Script = ResourceLoader.load(path) as Script
	if scr == null or not scr.can_instantiate(): return AABB()
	var mod: RefCounted = scr.new() as RefCounted; var out: AABB = AABB()
	if mod != null and mod.has_method(method_name):
		var res: Variant = mod.call(method_name, sector_root, sector_id, sector_data, road_graph, dem_mesher, road_mats, stats) if road_graph != null else mod.call(method_name, sector_root, sector_id, sector_data, dem_mesher, road_mats, stats)
		if res is AABB: out = res as AABB
	if mod != null and mod.has_method("clear"): mod.call("clear")
	return out
func _build_road_network(parent: Node3D, rg: _RoadGraph, edges: Array[Dictionary], sector_data: Dictionary, mats: _Mats, plinths: _Plinths, stats: Dictionary) -> AABB:
	var road_root: Node3D = Node3D.new(); road_root.name = "RoadNetwork"; parent.add_child(road_root)
	var asph_c: Dictionary = {}; var plaza_c: Dictionary = {}; var mk_c: Dictionary = {}; var cb_c: Dictionary = {}
	var sw_c: Dictionary = {}; var gr_c: Dictionary = {}; var md_c: Dictionary = {}; var rl_c: Dictionary = {}
	var dl_c: Dictionary = {}; var pl_c: Dictionary = {}
	var col_road: PackedVector3Array = PackedVector3Array(); var col_bar: PackedVector3Array = PackedVector3Array()
	var cnt: Dictionary = {"asphalt": 0, "plaza": 0, "marks": 0, "curb": 0, "sw": 0, "gravel": 0, "median": 0, "rail": 0, "delin": 0, "planter": 0}
	var aabb: AABB = AABB(); var has_b: bool = false; var sec_s0: float = float(sector_data.get("s_start_m", 0.0))
	var raw_edges: Dictionary = _build_raw_edge_map(sector_data); var apron_zones: Array[Dictionary] = _JunctionMesher.parse_apron_zones(sector_data); var up_spans: Dictionary = _Underpass.build_edge_spans(sector_data, rg); var has_up: bool = not up_spans.is_empty()
	var cw_s_list: PackedFloat32Array = _emit_crosswalks(mk_c, rg, sector_data, sec_s0, cnt); _MountainPass.emit_rumble_strips(mk_c, rg, sector_data, cnt); var median_breaks: Array[Vector2] = _build_median_breaks(sector_data, cw_s_list); var mp_cfg: Dictionary = _parse_median_planter_cfg(sector_data)
	for ed: Dictionary in edges:
		var eid: String = str(ed["id"]); var prof: String = str(ed.get("profile", "urban_4lane")); var raw_ed: Dictionary = raw_edges.get(eid, ed) as Dictionary
		var is_br: bool = bool(ed.get("bridge", false)); var is_plaza: bool = (prof == "plaza_apron"); var is_exp6: bool = (prof == "express_6lane"); var is_turn: bool = (prof == "turnaround_loop")
		var is_up_edge: bool = bool(ed.get("underpass_trough", raw_ed.get("underpass_trough", false))); var ed_up: Array = up_spans.get(eid, []) as Array
		var out_sh: String = str(ed.get("outer_shoulder", raw_ed.get("outer_shoulder", "brick"))).strip_edges().to_lower(); var sw_side: String = str(ed.get("sidewalk_side", raw_ed.get("sidewalk_side", "both"))).strip_edges().to_lower()
		var is_curb_p: bool = (prof == "urban_4lane" or prof == "side_road" or prof == "frontage_2lane" or is_turn) and not is_br and out_sh != "gravel" and sw_side != "none"
		var ea_l: float = 1.0 if (is_br or is_plaza) else (0.55 if (is_curb_p and sw_side != "right") else 0.05); var ea_r: float = 1.0 if (is_br or is_plaza) else (0.55 if (is_curb_p and sw_side != "left") else 0.05)
		var sts: Array[Dictionary] = rg.generate_edge_stations(eid, 3.5 if (prof == "ramp_1lane" or prof == "pass_2lane" or is_turn) else 5.0)
		if sts.size() < 2: continue
		var skey: String = "plaza" if is_plaza else "asphalt"; var uv_sc: float = (1.0 / 5.5) if is_plaza else 0.25; var cn: int = ROAD_LAT_FRACS.size()
		for i: int in range(sts.size() - 1):
			var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]; var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
			var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3; var wa: float = float(a["width_m"]); var wb: float = float(b["width_m"])
			var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"]); var u_avg: Vector3 = ((a["up"] as Vector3) + (b["up"] as Vector3)).normalized()
			var in_up: bool = is_up_edge or _in_up_spans(ed_up, 0.5 * (sa + sb)); var sel: float = 0.55 if in_up else ea_l; var ser: float = 0.55 if in_up else ea_r
			var cidx: String = _tile_key_xz(0.5 * (pa + pb)); var st_s: SurfaceTool = _get_chunk_st(plaza_c if is_plaza else asph_c, cidx)
			for j: int in range(cn - 1):
				var f0: float = float(ROAD_LAT_FRACS[j]); var f1: float = float(ROAD_LAT_FRACS[j + 1])
				var c0: Color = _road_vcol(f0, is_plaza, sel, ser); var c1: Color = _road_vcol(f1, is_plaza, sel, ser)
				var u00: Vector2 = Vector2(f0 * wa * uv_sc, sa * uv_sc); var u10: Vector2 = Vector2(f0 * wb * uv_sc, sb * uv_sc)
				var u11: Vector2 = Vector2(f1 * wb * uv_sc, sb * uv_sc); var u01: Vector2 = Vector2(f1 * wa * uv_sc, sa * uv_sc)
				if is_br: _Mesher.add_quad_oriented(st_s, pa + ra * (f0 * wa), pb + rb * (f0 * wb), pb + rb * (f1 * wb), pa + ra * (f1 * wa), u00, u10, u11, u01, c0, c0, c1, c1, u_avg)
				else: _Mesher.add_quad_cw_with_collision(st_s, col_road, pa + ra * (f0 * wa), pb + rb * (f0 * wb), pb + rb * (f1 * wb), pa + ra * (f1 * wa), u00, u10, u11, u01, c0, c0, c1, c1, u_avg)
				cnt[skey] = int(cnt[skey]) + 2
			aabb = AABB(pa, Vector3.ZERO) if not has_b else aabb; has_b = true
			aabb = aabb.expand(pa - ra * (wa * 0.5)).expand(pa + ra * (wa * 0.5)).expand(pb - rb * (wb * 0.5)).expand(pb + rb * (wb * 0.5))
			_emit_qcvn_markings(_get_chunk_st(mk_c, cidx), rg, a, b, ed, apron_zones, cnt)
		var has_mesh: bool = bool(ed.get("median_mesh_fence", raw_ed.get("median_mesh_fence", false)))
		if (is_exp6 or prof == "urban_4lane" or prof == "highway_4lane") and not is_br and float(ed.get("width_m", 0.0)) >= 15.0 and int(ed.get("lanes_fwd", 2)) >= 2 and int(ed.get("lanes_rev", 2)) >= 2:
			_emit_jersey_median(md_c, rl_c, col_bar, rg, ed, sts, sec_s0, median_breaks, is_exp6, has_mesh, cnt)
			if prof == "urban_4lane" and bool(mp_cfg["enabled"]) and not is_up_edge:
				_emit_median_planters(pl_c, rg, ed, sts, sec_s0, mp_cfg["spans"] as Array, median_breaks, cnt, ed_up)
		if is_exp6 and not is_br and not is_up_edge and bool(ed.get("outer_jersey", raw_ed.get("outer_jersey", true))):
			_emit_express_outer_dividers(md_c, dl_c, col_bar, rg, ed, sts, sec_s0, median_breaks, apron_zones, cnt, ed_up)
		if (prof == "urban_4lane" or is_plaza or prof == "side_road" or prof == "frontage_2lane" or is_turn) and not is_br and not is_up_edge:
			_emit_curbs_sidewalks(cb_c, sw_c, gr_c, col_road, rg, ed, sts, out_sh, sw_side, apron_zones, cnt, ed_up, has_up)
		if prof == "pass_2lane" and not is_br and not is_up_edge and _MountainPass.has_pass_config(sector_data, ed, raw_ed):
			_MountainPass.build_pass_road_edges(rl_c, dl_c, cb_c, md_c, mk_c, col_road, col_bar, rg, ed, sts, sector_data, apron_zones, cnt, plinths, func(p0: Vector3, p1: Vector3, od: Vector3) -> bool: return _JunctionMesher.is_seg_in_apron_zones(p0, p1, apron_zones, od, 1.5) or (bool(ed.get("is_mainline", false)) and _MountainPass.is_branch_opening_on_side(rg, eid, p0, p1, od, has_up)))
		elif (prof == "highway_4lane" or prof == "pass_2lane") and not is_br and not is_up_edge:
			_emit_guardrails(rl_c, dl_c, col_bar, rg, ed, sts, apron_zones, cnt, plinths, ed_up, has_up)
	_emit_explicit_guardrails(rl_c, dl_c, col_bar, rg, sector_data, apron_zones, cnt, plinths)
	var sc_off := GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var brick_m: Material = mats.mat_vn_brick_sidewalk if mats.mat_vn_brick_sidewalk != null else mats.make_vn_brick_sidewalk_material()
	var gravel_m: Material = mats.mat_gravel_shoulder if mats.mat_gravel_shoulder != null else mats.make_gravel_shoulder_material()
	if int(cnt["asphalt"]) > 0: _commit_chunked_layer(asph_c, mats.mat_asphalt, "asphalt", "RoadSurface_Asphalt", road_root, _Mats.VIS_RANGE_INFINITE_M, sc_off, true, stats)
	if int(cnt["plaza"]) > 0: _commit_chunked_layer(plaza_c, mats.mat_yard_concrete, "yard_concrete", "RoadSurface_Plaza", road_root, _Mats.VIS_RANGE_INFINITE_M, sc_off, true, stats)
	_commit_chunked_layer(mk_c, mats.mat_markings, "markings", "RoadMarkings_QCVN", road_root, VIS_RANGE_MARKINGS_M, sc_off, false, stats)
	_commit_chunked_layer(cb_c, mats.mat_curb, "curb", "RoadCurbs_13cm", road_root, VIS_RANGE_EDGE_CHUNK_M, sc_off, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunked_layer(sw_c, brick_m, "vn_brick_sidewalk", "RoadSidewalks_Brick", road_root, VIS_RANGE_EDGE_CHUNK_M, sc_off, true, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunked_layer(gr_c, gravel_m, "gravel_shoulder", "RoadShoulders_Gravel", road_root, VIS_RANGE_EDGE_CHUNK_M, sc_off, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunked_layer(md_c, mats.mat_median, "median", "RoadJerseyMedian", road_root, VIS_RANGE_EDGE_CHUNK_M, sc_off, true, stats)
	if int(cnt["planter"]) > 0:
		var mp_mat: StandardMaterial3D = _Mats.make_simple_mat(Color.WHITE, 0.96, 0.0, false); mp_mat.metallic_specular = 0.08
		_commit_chunked_layer(pl_c, mp_mat, "median_planter", "MedianPlanters", road_root, VIS_RANGE_PLANTERS_M, sc_off, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunked_layer(rl_c, mats.mat_guardrail, "guardrail", "RoadGuardrails_WBeam", road_root, VIS_RANGE_EDGE_CHUNK_M, sc_off, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunked_layer(dl_c, mats.mat_delineator, "delineator", "RoadDelineators", road_root, VIS_RANGE_DELINEATOR_M, sc_off, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_Mesher.add_concave_collision_body(road_root, "RoadSurfaceCollision", col_road, _GC.LAYER_ROAD_TERRAIN)
	_Mesher.add_concave_collision_body(road_root, "RoadBarrierCollision", col_bar, _GC.LAYER_STATIC_PROPS)
	stats["road_triangles"] = int(cnt["asphalt"]) + int(cnt["plaza"]); stats["curb_sidewalk_triangles"] = int(cnt["curb"]) + int(cnt["sw"]) + int(cnt["gravel"]); stats["guardrail_triangles"] = int(cnt["rail"]) + int(cnt["delin"])
	return aabb
func _emit_qcvn_markings(st: SurfaceTool, rg: _RoadGraph, a: Dictionary, b: Dictionary, ed: Dictionary, apron_zones: Array[Dictionary], cnt: Dictionary) -> void:
	var wa: float = float(a["width_m"]); var wb: float = float(b["width_m"]); var is_br: bool = bool(ed.get("bridge", false))
	var yl: float = 0.024 if is_br else 0.018; var eid: String = str(ed.get("id", "")); var is_ml: bool = bool(ed.get("is_mainline", false))
	var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3; var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
	var cw: Color = Color(0.95, 0.95, 0.92, 1.0); var cy: Color = Color(0.98, 0.80, 0.14, 1.0)
	for s: float in [-1.0, 1.0]:
		if is_br or not _is_side_opening(rg, eid, pa, pb, ra, rb, wa, wb, s, is_ml, apron_zones):
			_add_stripe(st, a, b, s * (wa * 0.5 - 0.35), s * (wb * 0.5 - 0.35), 0.16, cw, yl); cnt["marks"] = int(cnt["marks"]) + 2
	var is_dash: bool = fposmod(float(a["s_local"]), 10.0) < 4.5; var prof: String = str(ed.get("profile", ""))
	if prof == "express_6lane":
		_add_stripe(st, a, b, -0.96, -0.96, 0.16, cy, yl); _add_stripe(st, a, b, 0.96, 0.96, 0.16, cy, yl); cnt["marks"] = int(cnt["marks"]) + 4
		if is_dash:
			var ca: float = maxf(3.0, wa * 0.5 - 0.80); var cb_w: float = maxf(3.0, wb * 0.5 - 0.80)
			for s: float in [-1.0, 1.0]:
				_add_stripe(st, a, b, s * (0.80 + ca / 3.0), s * (0.80 + cb_w / 3.0), 0.14, cw, yl)
				_add_stripe(st, a, b, s * (0.80 + 2.0 * ca / 3.0), s * (0.80 + 2.0 * cb_w / 3.0), 0.14, cw, yl)
				cnt["marks"] = int(cnt["marks"]) + 4
		return
	if prof == "frontage_2lane" or prof == "plaza_apron" or prof == "side_road" or prof == "turnaround_loop":
		if is_dash and (prof != "turnaround_loop" or int(ed.get("lanes_fwd", 2)) >= 2):
			_add_stripe(st, a, b, 0.0, 0.0, 0.18 if prof == "plaza_apron" else 0.14, cy if prof == "plaza_apron" else cw, yl); cnt["marks"] = int(cnt["marks"]) + 2
		return
	var lr: int = maxi(0, int(ed.get("lanes_rev", 2)))
	if lr > 0 and wa >= 15.0:
		_add_stripe(st, a, b, -0.58, -0.58, 0.15, cy, yl); _add_stripe(st, a, b, 0.58, 0.58, 0.15, cy, yl); cnt["marks"] = int(cnt["marks"]) + 4
		if is_dash:
			for s: float in [-1.0, 1.0]: _add_stripe(st, a, b, s * 0.255 * wa, s * 0.255 * wb, 0.14, cw, yl); cnt["marks"] = int(cnt["marks"]) + 2
	elif lr > 0:
		_add_stripe(st, a, b, -0.14, -0.14, 0.12, cy, yl); _add_stripe(st, a, b, 0.14, 0.14, 0.12, cy, yl); cnt["marks"] = int(cnt["marks"]) + 4
	elif maxi(1, int(ed.get("lanes_fwd", 2))) >= 2 and is_dash:
		_add_stripe(st, a, b, 0.0, 0.0, 0.14, cw, yl); cnt["marks"] = int(cnt["marks"]) + 2
static func _build_raw_edge_map(sector_data: Dictionary) -> Dictionary:
	var out: Dictionary = {}
	var raw_arr: Variant = (sector_data.get("road_graph", sector_data) as Dictionary).get("edges", sector_data.get("edges", []))
	if raw_arr is Array:
		for ev: Variant in (raw_arr as Array):
			if ev is Dictionary and not str((ev as Dictionary).get("id", "")).is_empty(): out[str((ev as Dictionary)["id"])] = ev as Dictionary
	return out
static func _build_median_breaks(sector_data: Dictionary, cw_s_list: PackedFloat32Array) -> Array[Vector2]:
	var brks: Array[Vector2] = []
	for cs: float in cw_s_list: brks.append(Vector2(cs - 9.5, cs + 9.5))
	var raw_mb: Variant = sector_data.get("median_breaks", [])
	if raw_mb is Array:
		for mv: Variant in (raw_mb as Array):
			if mv is Dictionary:
				var md: Dictionary = mv as Dictionary
				var s0: float = float(md.get("s_start_m", md.get("s_start", 0.0))); var s1: float = float(md.get("s_end_m", md.get("s_end", 0.0)))
				if s1 > s0: brks.append(Vector2(s0, s1))
	if brks.size() <= 1: return brks
	brks.sort_custom(func(a: Vector2, b: Vector2) -> bool: return a.x < b.x)
	var merged: Array[Vector2] = [brks[0]]
	for bi: int in range(1, brks.size()):
		var last: Vector2 = merged[merged.size() - 1]
		if brks[bi].x <= last.y + 0.5: merged[merged.size() - 1] = Vector2(last.x, maxf(last.y, brks[bi].y))
		else: merged.append(brks[bi])
	return merged
static func _in_median_break(sg: float, breaks: Array[Vector2], pad: float) -> bool:
	for b: Vector2 in breaks:
		if sg >= b.x - pad and sg <= b.y + pad: return true
	return false
static func _median_taper_scale(s_loc: float, s_glob: float, tot: float, breaks: Array[Vector2]) -> float:
	var sc: float = minf(clampf((s_loc - 12.0) / 5.0, 0.15, 1.0), clampf((tot - 12.0 - s_loc) / 5.0, 0.15, 1.0))
	for b: Vector2 in breaks:
		var d: float = (b.x - s_glob) if s_glob < b.x else ((s_glob - b.y) if s_glob > b.y else 0.0)
		sc = minf(sc, clampf(d / 4.0, 0.15, 1.0))
	return sc
static func _emit_jersey_prism(st: SurfaceTool, col_bar: PackedVector3Array, p0: Vector3, p1: Vector3, ra: Vector3, rb: Vector3, ua: Vector3, ub: Vector3, bw: float, tw: float, h0: float, h1: float, sa: float, sb: float, cc: Color, tc: Color, cnt: Dictionary) -> Array[Vector3]:
	var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
	var lb0: Vector3 = p0 - ra * bw; var lt0: Vector3 = p0 - ra * tw + ua * h0; var rt0: Vector3 = p0 + ra * tw + ua * h0; var rb0: Vector3 = p0 + ra * bw
	var lb1: Vector3 = p1 - rb * bw; var lt1: Vector3 = p1 - rb * tw + ub * h1; var rt1: Vector3 = p1 + rb * tw + ub * h1; var rb1: Vector3 = p1 + rb * bw
	_Mesher.add_quad_oriented(st, lb0, lb1, lt1, lt0, Vector2(sa * 0.25, 0.0), Vector2(sb * 0.25, 0.0), Vector2(sb * 0.25, 0.5), Vector2(sa * 0.25, 0.5), cc, cc, cc, cc, (-r_avg + u_avg * 0.2).normalized())
	_Mesher.add_quad_oriented(st, lt0, lt1, rt1, rt0, Vector2(sa * 0.25, 0.5), Vector2(sb * 0.25, 0.5), Vector2(sb * 0.25, 0.7), Vector2(sa * 0.25, 0.7), tc, tc, tc, tc, u_avg)
	_Mesher.add_quad_oriented(st, rt0, rt1, rb1, rb0, Vector2(sa * 0.25, 0.7), Vector2(sb * 0.25, 0.7), Vector2(sb * 0.25, 1.0), Vector2(sa * 0.25, 1.0), cc, cc, cc, cc, (r_avg + u_avg * 0.2).normalized())
	_Mesher.append_collision_quad(col_bar, lb0, lt0, lt1, lb1, -r_avg); _Mesher.append_collision_quad(col_bar, lt0, rt0, rt1, lt1, u_avg); _Mesher.append_collision_quad(col_bar, rb0, rb1, rt1, rt0, r_avg)
	cnt["median"] = int(cnt["median"]) + 6; return [lb0, lt0, rt0, rb0, lb1, lt1, rt1, rb1]
static func _emit_median_endcap(st: SurfaceTool, col_bar: PackedVector3Array, lb: Vector3, lt: Vector3, rt: Vector3, rb: Vector3, n_out: Vector3, cy: Color, cd: Color, cnt: Dictionary) -> void:
	var lm: Vector3 = lb.lerp(lt, 0.5); var rm: Vector3 = rb.lerp(rt, 0.5)
	_Mesher.add_quad_oriented(st, lb, lm, rm, rb, Vector2.ZERO, Vector2(0.0, 0.5), Vector2(0.5, 0.5), Vector2(0.5, 0.0), cd, cd, cd, cd, n_out)
	_Mesher.add_quad_oriented(st, lm, lt, rt, rm, Vector2(0.0, 0.5), Vector2(0.0, 1.0), Vector2(0.5, 1.0), Vector2(0.5, 0.5), cy, cy, cy, cy, n_out)
	_Mesher.append_collision_quad(col_bar, lb, lt, rt, rb, n_out); cnt["median"] = int(cnt["median"]) + 4

func _emit_jersey_median(md_c: Dictionary, rl_c: Dictionary, col_bar: PackedVector3Array, _rg: _RoadGraph, _ed: Dictionary, sts: Array[Dictionary], sec_s0: float, breaks: Array[Vector2], is_exp6: bool, has_mesh: bool, cnt: Dictionary) -> void:
	var n: int = sts.size()
	if n < 4: return
	var cc: Color = Color(0.90, 0.89, 0.86); var cy: Color = Color(0.98, 0.78, 0.16); var cd: Color = Color(0.20, 0.20, 0.22)
	var bw: float = 0.78 if is_exp6 else 0.34; var tw: float = 0.26 if is_exp6 else 0.14; var bh: float = 0.72 if is_exp6 else 0.66
	var tot: float = float(sts[n - 1]["s_local"]); var prev_ok: bool = false
	for i: int in range(1, n - 2):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"])
		var sga: float = float(a.get("s_global", sec_s0 + sa)); var sgb: float = float(b.get("s_global", sec_s0 + sb))
		if sa < 12.0 or sb > tot - 12.0 or _in_median_break(0.5 * (sga + sgb), breaks, 0.0):
			prev_ok = false; continue
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
		var cidx: String = _tile_key_xz(0.5 * (pa + pb)); var st: SurfaceTool = _get_chunk_st(md_c, cidx)
		var ts0: float = _median_taper_scale(sa, sga, tot, breaks); var ts1: float = _median_taper_scale(sb, sgb, tot, breaks)
		var h0: float = bh * ts0; var h1: float = bh * ts1
		var tc: Color = cy if (int(floor(sa / 6.0)) % 2 == 0) else cd
		var q: Array[Vector3] = _emit_jersey_prism(st, col_bar, pa, pb, ra, rb, ua, ub, bw, tw, h0, h1, sa, sb, cc, tc, cnt)
		var dp: Vector3 = pb - pa; var f_avg: Vector3 = dp.normalized() if dp.length_squared() > 1e-6 else Vector3.FORWARD
		if has_mesh and ts0 >= 0.85 and ts1 >= 0.85:
			_emit_anti_glare_mesh_seg(_get_chunk_st(rl_c, cidx), pa + ua * h0, pb + ub * h1, ra, rb, ua, ub, f_avg, (ra + rb).normalized(), cnt)
		if not prev_ok: _emit_median_endcap(st, col_bar, q[0], q[1], q[2], q[3], -f_avg, cy, cd, cnt)
		var next_ok: bool = false
		if i + 1 < n - 2:
			var c: Dictionary = sts[i + 2]
			var s_ng: float = 0.5 * (sgb + float(c.get("s_global", sec_s0 + float(c["s_local"]))))
			next_ok = (sb >= 12.0 and float(c["s_local"]) <= tot - 12.0 and not _in_median_break(s_ng, breaks, 0.0))
		if not next_ok: _emit_median_endcap(st, col_bar, q[4], q[5], q[6], q[7], f_avg, cy, cd, cnt)
		prev_ok = true

func _emit_anti_glare_mesh_seg(st: SurfaceTool, p0: Vector3, p1: Vector3, ra: Vector3, _rb: Vector3, ua: Vector3, ub: Vector3, fwd: Vector3, r_avg: Vector3, cnt: Dictionary) -> void:
	var c_rail: Color = Color(0.68, 0.72, 0.74); var c_mesh: Color = Color(0.20, 0.35, 0.26); var c_post: Color = Color(0.32, 0.42, 0.36)
	var u_avg: Vector3 = (ua + ub).normalized(); var mh: float = MEDIAN_MESH_H_M
	_Guardrails._emit_box_to_st(st, p0 + ua * (mh * 0.5), ra, ua, fwd, Vector3(0.06, mh, 0.06), c_post)
	for ry: float in [0.08, mh * 0.52, mh - 0.03]:
		var ro: Vector3 = r_avg * 0.025
		_Mesher.add_quad_oriented(st, p0 - ro + ua * (ry - 0.025), p1 - ro + ub * (ry - 0.025), p1 - ro + ub * (ry + 0.025), p0 - ro + ua * (ry + 0.025), Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_rail, c_rail, c_rail, c_rail, -r_avg)
		_Mesher.add_quad_oriented(st, p0 + ro + ua * (ry - 0.025), p0 + ro + ua * (ry + 0.025), p1 + ro + ub * (ry + 0.025), p1 + ro + ub * (ry - 0.025), Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_rail, c_rail, c_rail, c_rail, r_avg)
	var mo: Vector3 = r_avg * 0.015
	_Mesher.add_quad_oriented(st, p0 - mo + ua * 0.10, p1 - mo + ub * 0.10, p1 - mo + ub * (mh - 0.05), p0 - mo + ua * (mh - 0.05), Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_mesh, c_mesh, c_mesh, c_mesh, -r_avg)
	_Mesher.add_quad_oriented(st, p0 + mo + ua * 0.10, p0 + mo + ua * (mh - 0.05), p1 + mo + ub * (mh - 0.05), p1 + mo + ub * 0.10, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_mesh, c_mesh, c_mesh, c_mesh, r_avg)
	for bi: int in range(1, 4):
		_Guardrails._emit_box_to_st(st, p0.lerp(p1, float(bi) * 0.25) + u_avg * (mh * 0.50), ra, ua, fwd, Vector3(0.035, mh - 0.12, 0.14), c_mesh)
	cnt["rail"] = int(cnt["rail"]) + 64
func _emit_express_outer_dividers(md_c: Dictionary, dl_c: Dictionary, col_bar: PackedVector3Array, rg: _RoadGraph, ed: Dictionary, sts: Array[Dictionary], sec_s0: float, breaks: Array[Vector2], apron_zones: Array[Dictionary], cnt: Dictionary, up_sp: Array = []) -> void:
	if sts.size() < 4: return
	var eid: String = str(ed["id"]); var tot: float = float(sts[sts.size() - 1]["s_local"]); var cc: Color = Color(0.86, 0.85, 0.82); var cy: Color = Color(0.98, 0.80, 0.14)
	for i: int in range(sts.size() - 1):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]; var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"])
		var sg: float = 0.5 * (float(a.get("s_global", sec_s0 + sa)) + float(b.get("s_global", sec_s0 + sb)))
		if sa < 8.0 or sb > tot - 8.0 or _in_median_break(sg, breaks, 0.0) or _in_up_spans(up_sp, 0.5 * (sa + sb)): continue
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3; var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3; var cidx: String = _tile_key_xz(0.5 * (pa + pb))
		var st_m: SurfaceTool = _get_chunk_st(md_c, cidx); var st_d: SurfaceTool = _get_chunk_st(dl_c, cidx)
		for side: float in [-1.0, 1.0]:
			var ca: Vector3 = pa + ra * (side * (float(a["width_m"]) * 0.5 + 0.80)); var cb: Vector3 = pb + rb * (side * (float(b["width_m"]) * 0.5 + 0.80)); var mp: Vector3 = 0.5 * (ca + cb)
			if _JunctionMesher.is_point_in_apron_zones(mp, apron_zones, 1.5): continue
			var oth: Dictionary = rg.query_nearest_drivable_surface(Vector2(mp.x, mp.z), eid)
			if bool(oth.get("found", false)) and float(oth.get("dist_m", INF)) <= float(oth.get("half_w", 3.7)) + 0.35 and absf(float(oth.get("road_y", mp.y)) - mp.y) < 1.20: continue
			_emit_jersey_prism(st_m, col_bar, ca, cb, ra, rb, ua, ub, 0.62, 0.18, 0.60, 0.60, sa, sb, cc, cc, cnt)
			if (i % 2) == 0: _Guardrails._emit_box_to_st(st_d, ca + ua * 0.66, ra, ua, a["forward"] as Vector3, Vector3(0.14, 0.12, 0.09), cy); cnt["delin"] = int(cnt["delin"]) + 12

func _emit_crosswalks(mk_c: Dictionary, rg: _RoadGraph, sector_data: Dictionary, sec_s0: float, cnt: Dictionary) -> PackedFloat32Array:
	var out_s: PackedFloat32Array = PackedFloat32Array(); var raw_cw: Variant = sector_data.get("crosswalks", [])
	if not (raw_cw is Array) or (raw_cw as Array).is_empty(): return out_s
	var cw_col: Color = Color(0.96, 0.96, 0.94, 1.0)
	for cw_v: Variant in (raw_cw as Array):
		if not (cw_v is Dictionary): continue
		var d: Dictionary = cw_v as Dictionary; var pos: Vector3; var rv: Vector3; var fv: Vector3; var uv: Vector3 = Vector3.UP
		var wm: float = float(d.get("width_m", 0.0)); var s_m: float = float(d.get("s_m", -1.0))
		if (d.has("x") and d.has("z")) or (d.get("pos", null) is Array and (d["pos"] as Array).size() >= 3):
			var rp: Variant = d.get("pos", null)
			var x: float = float((rp as Array)[0]) if rp is Array else float(d["x"]); var z: float = float((rp as Array)[2]) if rp is Array else float(d["z"])
			var ny: float = float((rp as Array)[1]) if rp is Array else (float(d["y"]) if d.has("y") else float(rg.query_nearest_drivable_surface(Vector2(x, z)).get("road_y", 0.0)))
			pos = Vector3(x, ny, z); var yr: float = float(d.get("yaw_rad", deg_to_rad(float(d.get("yaw_deg", 0.0)))))
			fv = Vector3(-sin(yr), 0.0, -cos(yr)).normalized(); rv = Vector3(cos(yr), 0.0, -sin(yr)).normalized()
			if s_m < 0.0: s_m = float(rg.get_nearest_route_progress(pos).get("s_m", sec_s0))
			if wm <= 0.1: wm = 16.0
		else:
			if s_m < 0.0: s_m = sec_s0
			var eid: String = str(d.get("edge_id", "")).strip_edges()
			var smp: Dictionary = rg.sample_edge_frame(eid, s_m) if not eid.is_empty() else rg.get_spline_sample_at_s(s_m)
			pos = smp["pos"] as Vector3; rv = smp["right"] as Vector3; fv = smp["forward"] as Vector3; uv = smp["up"] as Vector3
			if d.has("lateral_m"): pos += rv * float(d["lateral_m"])
			if wm <= 0.1: wm = float(smp.get("width_m", 18.0))
		out_s.append(s_m); var hl: float = maxf(1.5, float(d.get("length_m", 3.2))) * 0.5
		var st: SurfaceTool = _get_chunk_st(mk_c, _tile_key_xz(pos))
		var n_bars: int = maxi(2, int(floor(maxf(wm - 1.2, 2.0) / 0.90))); var lat0: float = -0.5 * float(n_bars - 1) * 0.90
		var skip_med: bool = (wm >= 15.0 and bool(d.get("skip_median", false)))
		for bi: int in range(n_bars):
			var lat: float = lat0 + float(bi) * 0.90
			if skip_med and absf(lat) < 0.70: continue
			var bc: Vector3 = pos + rv * lat + uv * 0.026
			_Mesher.add_quad_oriented(st, bc - rv * 0.225 - fv * hl, bc - rv * 0.225 + fv * hl, bc + rv * 0.225 + fv * hl, bc + rv * 0.225 - fv * hl, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, cw_col, cw_col, cw_col, cw_col, uv)
			cnt["marks"] = int(cnt["marks"]) + 2
		var lat_out: float = wm * 0.5 - 0.5
		if lat_out > 1.1:
			for ds: float in [1.0, -1.0]:
				var sl_c: Vector3 = pos - fv * (ds * (hl + 2.2)) + uv * 0.026
				var l0: float = 0.6 if ds > 0.0 else -lat_out; var l1: float = lat_out if ds > 0.0 else -0.6
				_Mesher.add_quad_oriented(st, sl_c + rv * l0 - fv * 0.225, sl_c + rv * l0 + fv * 0.225, sl_c + rv * l1 + fv * 0.225, sl_c + rv * l1 - fv * 0.225, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, cw_col, cw_col, cw_col, cw_col, uv)
				cnt["marks"] = int(cnt["marks"]) + 2
	return out_s

static func _parse_median_planter_cfg(sector_data: Dictionary) -> Dictionary:
	if not sector_data.has("median_planters"): return {"enabled": true, "spans": []}
	var raw: Variant = sector_data.get("median_planters")
	if typeof(raw) == TYPE_BOOL: return {"enabled": bool(raw), "spans": []}
	if raw is Dictionary: return {"enabled": bool((raw as Dictionary).get("enabled", true)), "spans": []}
	return {"enabled": raw is Array and not (raw as Array).is_empty(), "spans": raw as Array if raw is Array else []}
func _emit_median_planters(pl_c: Dictionary, rg: _RoadGraph, ed: Dictionary, sts: Array[Dictionary], sec_s0: float, spans: Array, breaks: Array[Vector2], cnt: Dictionary, up_sp: Array = []) -> void:
	var n: int = sts.size()
	if n < 6: return
	var eid: String = str(ed["id"]); var tot: float = float(sts[n - 1]["s_local"]); var prev_ok: bool = false
	var c_low: Color = Color(0.05, 0.14, 0.05, 1.0); var c_hi: Color = Color(0.11, 0.27, 0.09, 1.0); var c_flw: Color = Color(0.56, 0.11, 0.26, 1.0)
	for i: int in range(1, n - 2):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"])
		var sg: float = 0.5 * (float(a.get("s_global", sec_s0 + sa)) + float(b.get("s_global", sec_s0 + sb)))
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		if (int(floor(sa / 5.0)) % 3) == 2 or sa < 18.0 or sb > tot - 18.0 or _in_up_spans(up_sp, 0.5 * (sa + sb)) or not _planter_seg_allowed(rg, eid, pa, pb, sg, spans, breaks):
			prev_ok = false; continue
		var st: SurfaceTool = _get_chunk_st(pl_c, _tile_key_xz(0.5 * (pa + pb)))
		var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
		var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
		var dp: Vector3 = pb - pa; var f_avg: Vector3 = dp.normalized() if dp.length_squared() > 1e-6 else Vector3.FORWARD
		var tone: float = 0.5 + 0.5 * sin(sa * 0.53); var yb: float = 0.62; var yt: float = 0.96 + 0.12 * tone
		var lb0: Vector3 = pa - ra * 0.20 + ua * yb; var lt0: Vector3 = pa - ra * 0.25 + ua * yt; var rt0: Vector3 = pa + ra * 0.25 + ua * yt; var rb0: Vector3 = pa + ra * 0.20 + ua * yb
		var lb1: Vector3 = pb - rb * 0.20 + ub * yb; var lt1: Vector3 = pb - rb * 0.25 + ub * yt; var rt1: Vector3 = pb + rb * 0.25 + ub * yt; var rb1: Vector3 = pb + rb * 0.20 + ub * yb
		var ct: Color = c_low.lerp(c_hi, 0.45 + 0.55 * tone)
		if (int(floor(sa / 5.0)) % 4) == 1: ct = ct.lerp(c_flw, 0.34)
		_Mesher.add_quad_oriented(st, lb0, lb1, lt1, lt0, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_low, c_low, ct, ct, -r_avg)
		_Mesher.add_quad_oriented(st, lt0, lt1, rt1, rt0, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, ct, ct, ct, ct, u_avg)
		_Mesher.add_quad_oriented(st, rt0, rt1, rb1, rb0, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, ct, ct, c_low, c_low, r_avg)
		cnt["planter"] = int(cnt["planter"]) + 6
		if not prev_ok: _Mesher.add_quad_oriented(st, lb0, lt0, rt0, rb0, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_low, ct, ct, c_low, -f_avg); cnt["planter"] = int(cnt["planter"]) + 2
		var next_ok: bool = false
		if i + 1 < n - 2:
			var c: Dictionary = sts[i + 2]
			var s_ng: float = 0.5 * (float(b.get("s_global", sec_s0 + sb)) + float(c.get("s_global", sec_s0 + float(c["s_local"]))))
			next_ok = ((int(floor(sb / 5.0)) % 3) != 2) and (sb >= 18.0 and float(c["s_local"]) <= tot - 18.0 and not _in_up_spans(up_sp, 0.5 * (sb + float(c["s_local"]))) and _planter_seg_allowed(rg, eid, pb, c["pos"] as Vector3, s_ng, spans, breaks))
		if not next_ok: _Mesher.add_quad_oriented(st, lb1, rb1, rt1, lt1, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_low, c_low, ct, ct, f_avg); cnt["planter"] = int(cnt["planter"]) + 2
		prev_ok = true

static func _planter_seg_allowed(rg: _RoadGraph, eid: String, pa: Vector3, pb: Vector3, sg: float, spans: Array, breaks: Array[Vector2]) -> bool:
	if _in_median_break(sg, breaks, 1.5): return false
	if not spans.is_empty():
		var in_sp: bool = false
		for sv: Variant in spans:
			if sv is Dictionary:
				var sd: Dictionary = sv as Dictionary
				if sg >= float(sd.get("s_start_m", sd.get("s_start", -1e9))) and sg <= float(sd.get("s_end_m", sd.get("s_end", 1e9))): in_sp = true; break
		if not in_sp: return false
	var mp: Vector3 = 0.5 * (pa + pb); var oth: Dictionary = rg.query_nearest_drivable_surface(Vector2(mp.x, mp.z), eid)
	if bool(oth.get("found", false)):
		var oeid: String = str(oth.get("edge_id", ""))
		if not oeid.is_empty() and not bool(rg.get_edge_meta(oeid).get("is_mainline", false)) and float(oth.get("dist_m", INF)) <= 16.0: return false
	return true

func _emit_curbs_sidewalks(cb_c: Dictionary, sw_c: Dictionary, gr_c: Dictionary, col_road: PackedVector3Array, rg: _RoadGraph, ed: Dictionary, sts: Array[Dictionary], outer_sh: String, sw_side: String, apron_zones: Array[Dictionary], cnt: Dictionary, up_sp: Array = [], check_dy: bool = false) -> void:
	if sw_side == "none": return
	var eid: String = str(ed["id"]); var prof: String = str(ed.get("profile", "")); var is_ml: bool = bool(ed.get("is_mainline", false)); var is_side: bool = (prof == "side_road")
	var check_br: bool = is_ml or is_side or prof == "frontage_2lane" or prof == "turnaround_loop"
	var sw_w: float = SIDEWALK_SIDE_ROAD_W_M if is_side else SIDEWALK_W_M; var is_gr: bool = (outer_sh == "gravel")
	var cw: Color = Color(0.95, 0.95, 0.93); var cb: Color = Color(0.18, 0.18, 0.20)
	var csw: Color = Color(0.98, 0.96, 0.95); var cgr: Color = Color(0.92, 0.90, 0.87); var cgt: Color = Color(0.76, 0.75, 0.72)
	for i: int in range(sts.size() - 1):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"]); var wa: float = float(a["width_m"]); var wb: float = float(b["width_m"])
		if _in_up_spans(up_sp, 0.5 * (sa + sb)): continue
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3; var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3; var u_avg: Vector3 = (ua + ub).normalized()
		var cc: Color = cw if (int(floor(sa / 2.5)) % 2 == 0) else cb; var cidx: String = _tile_key_xz(0.5 * (pa + pb))
		var st_cb: SurfaceTool = _get_chunk_st(cb_c, cidx); var st_sw: SurfaceTool = _get_chunk_st(gr_c if is_gr else sw_c, cidx)
		for side: float in [-1.0, 1.0]:
			if (sw_side == "left" and side > 0.0) or (sw_side == "right" and side < 0.0): continue
			var c0a: Vector3 = pa + ra * (side * wa * 0.5); var c0b: Vector3 = pb + rb * (side * wb * 0.5); var out_d: Vector3 = (ra + rb).normalized() * side
			if (check_br and _is_curb_suppressed_by_branch(rg, eid, c0a, c0b, is_ml, apron_zones, out_d, check_dy)) or (not check_br and _JunctionMesher.is_seg_in_apron_zones(c0a, c0b, apron_zones, out_d, 1.5)): continue
			if is_gr:
				var g1a: Vector3 = pa + ra * (side * (wa * 0.5 + 0.35)) + ua * 0.015; var g1b: Vector3 = pb + rb * (side * (wb * 0.5 + 0.35)) + ub * 0.015
				var g2a: Vector3 = pa + ra * (side * (wa * 0.5 + 0.35 + sw_w)) - ua * 0.08; var g2b: Vector3 = pb + rb * (side * (wb * 0.5 + 0.35 + sw_w)) - ub * 0.08
				_Mesher.add_quad_cw_with_collision(st_cb, col_road, c0a, c0b, g1b, g1a, Vector2(sa * 0.4, 0.0), Vector2(sb * 0.4, 0.0), Vector2(sb * 0.4, 0.5), Vector2(sa * 0.4, 0.5), cgt, cgt, cgt, cgt, u_avg)
				_Mesher.add_quad_cw_with_collision(st_sw, col_road, g1a, g1b, g2b, g2a, Vector2(0.0, sa), Vector2(0.0, sb), Vector2(sw_w, sb), Vector2(sw_w, sa), cgr, cgr, cgr, cgr, u_avg)
				cnt["curb"] = int(cnt["curb"]) + 2; cnt["gravel"] = int(cnt["gravel"]) + 2
			else:
				var in_n: Vector3 = (-((ra + rb).normalized()) * side + u_avg * 0.7).normalized()
				var c1a: Vector3 = pa + ra * (side * (wa * 0.5 + CURB_BEVEL_M)) + ua * CURB_H_M; var c1b: Vector3 = pb + rb * (side * (wb * 0.5 + CURB_BEVEL_M)) + ub * CURB_H_M
				var c2a: Vector3 = pa + ra * (side * (wa * 0.5 + CURB_BEVEL_M + CURB_TOP_M)) + ua * CURB_H_M; var c2b: Vector3 = pb + rb * (side * (wb * 0.5 + CURB_BEVEL_M + CURB_TOP_M)) + ub * CURB_H_M
				var c3a: Vector3 = pa + ra * (side * (wa * 0.5 + CURB_BEVEL_M + CURB_TOP_M + sw_w)) + ua * CURB_H_M; var c3b: Vector3 = pb + rb * (side * (wb * 0.5 + CURB_BEVEL_M + CURB_TOP_M + sw_w)) + ub * CURB_H_M
				_Mesher.add_quad_cw_with_collision(st_cb, col_road, c0a, c0b, c1b, c1a, Vector2(sa * 0.4, 0.0), Vector2(sb * 0.4, 0.0), Vector2(sb * 0.4, 0.5), Vector2(sa * 0.4, 0.5), cc, cc, cc, cc, in_n)
				_Mesher.add_quad_cw_with_collision(st_cb, col_road, c1a, c1b, c2b, c2a, Vector2(sa * 0.4, 0.5), Vector2(sb * 0.4, 0.5), Vector2(sb * 0.4, 1.0), Vector2(sa * 0.4, 1.0), cc, cc, cc, cc, u_avg)
				_Mesher.add_quad_cw_with_collision(st_sw, col_road, c2a, c2b, c3b, c3a, Vector2(0.0, sa), Vector2(0.0, sb), Vector2(sw_w, sb), Vector2(sw_w, sa), csw, csw, csw, csw, u_avg)
				cnt["curb"] = int(cnt["curb"]) + 4; cnt["sw"] = int(cnt["sw"]) + 2

func _emit_guardrails(rl_c: Dictionary, dl_c: Dictionary, col_bar: PackedVector3Array, rg: _RoadGraph, ed: Dictionary, sts: Array[Dictionary], apron_zones: Array[Dictionary], cnt: Dictionary, plinths: _Plinths = null, up_sp: Array = [], check_dy: bool = false) -> void:
	var eid: String = str(ed.get("id", "")); var is_ml: bool = bool(ed.get("is_mainline", false))
	var cs: Color = Color(0.84, 0.86, 0.88); var cp: Color = Color(0.62, 0.64, 0.66); var cr: Color = Color(0.96, 0.18, 0.14); var cw: Color = Color(0.98, 0.98, 0.96)
	for i: int in range(sts.size() - 1):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]; var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		if not up_sp.is_empty() and _in_up_spans(up_sp, 0.5 * (float(a.get("s_local", 0.0)) + float(b.get("s_local", 0.0)))): continue
		var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3; var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3; var r_avg: Vector3 = (ra + rb).normalized()
		var cidx: String = _tile_key_xz(0.5 * (pa + pb)); var st_rl: SurfaceTool = _get_chunk_st(rl_c, cidx); var st_dl: SurfaceTool = _get_chunk_st(dl_c, cidx)
		for side: float in [-1.0, 1.0]:
			var in_n: Vector3 = -r_avg * side
			var q0: Vector3 = pa + ra * (side * (float(a["width_m"]) * 0.5 + 0.55)); var q1: Vector3 = pb + rb * (side * (float(b["width_m"]) * 0.5 + 0.55))
			if is_ml and not eid.is_empty() and _is_curb_suppressed_by_branch(rg, eid, q0, q1, true, apron_zones, r_avg * side, check_dy): continue
			if plinths != null: plinths.add_guardrail_contact_strip(q0, q1, r_avg, (ua + ub).normalized())
			_Mesher.add_quad_oriented(st_rl, q0 + ua * 0.42, q0 + ua * 0.78, q1 + ub * 0.78, q1 + ub * 0.42, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, cs, cs, cs, cs, in_n)
			_Mesher.add_quad_oriented(st_rl, q0 + ua * 0.42 + ra * (side * 0.08), q1 + ub * 0.42 + rb * (side * 0.08), q1 + ub * 0.78 + rb * (side * 0.08), q0 + ua * 0.78 + ra * (side * 0.08), Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, cp, cp, cp, cp, -in_n)
			_Guardrails._emit_box_to_st(st_rl, q0 + ra * (side * 0.12) + ua * 0.36, ra, ua, a["forward"] as Vector3, Vector3(0.10, 0.92, 0.10), cp)
			if (i % 2) == 0: _Guardrails._emit_box_to_st(st_dl, q0 + ra * (side * 0.12) + ua * 0.88, ra, ua, a["forward"] as Vector3, Vector3(0.09, 0.15, 0.08), cr if side > 0.0 else cw); cnt["delin"] = int(cnt["delin"]) + 12
			_Mesher.append_collision_quad(col_bar, q0, q0 + ua * 1.05, q1 + ub * 1.05, q1, in_n); cnt["rail"] = int(cnt["rail"]) + 16
func _emit_explicit_guardrails(rl_c: Dictionary, dl_c: Dictionary, col_bar: PackedVector3Array, rg: _RoadGraph, sector_data: Dictionary, apron_zones: Array[Dictionary], cnt: Dictionary, plinths: _Plinths = null) -> void:
	var raw_spans: Variant = sector_data.get("guardrail_spans", [])
	if not (raw_spans is Array): return
	for sv: Variant in (raw_spans as Array):
		if not (sv is Dictionary): continue
		var sd: Dictionary = sv as Dictionary; var s0: float = float(sd.get("s_start_m", sd.get("s_start", 0.0))); var s1: float = float(sd.get("s_end_m", sd.get("s_end", 0.0)))
		if s1 <= s0 + 2.0: continue
		var arr: Array[Dictionary] = []; var s: float = s0
		while s < s1 - 0.2: arr.append(rg.get_spline_sample_at_s(s)); s += 5.0
		arr.append(rg.get_spline_sample_at_s(s1)); _emit_guardrails(rl_c, dl_c, col_bar, rg, {"is_mainline": false}, arr, apron_zones, cnt, plinths)
static func _get_chunk_st(chunks: Dictionary, key: Variant) -> SurfaceTool:
	if not chunks.has(key):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); chunks[key] = st
	return chunks[key] as SurfaceTool
static func _tile_key_xz(p: Vector3) -> String: return "t%d_%d" % [int(floor(p.x / SUBCHUNK_SPAN_M)), int(floor(p.z / SUBCHUNK_SPAN_M))]
static func _is_side_opening(rg: _RoadGraph, eid: String, pa: Vector3, pb: Vector3, ra: Vector3, rb: Vector3, wa: float, wb: float, side: float, _is_ml: bool, apron_zones: Array[Dictionary]) -> bool:
	var ea: Vector3 = pa + ra * (side * wa * 0.5); var eb: Vector3 = pb + rb * (side * wb * 0.5); var out_v: Vector3 = (ra + rb).normalized() * (side * 0.45)
	for p: Vector3 in [ea, 0.5 * (ea + eb), eb]:
		if _JunctionMesher.is_point_in_apron_zones(p, apron_zones, 1.5) or _JunctionMesher.is_point_in_apron_zones(p + out_v, apron_zones, 1.5): return true
		var oth: Dictionary = rg.query_nearest_drivable_surface(Vector2(p.x, p.z), eid)
		if bool(oth.get("found", false)) and not bool(oth.get("bridge", false)) and absf(float(oth.get("road_y", p.y)) - p.y) < 1.5 and float(oth.get("dist_m", INF)) <= float(oth.get("half_w", 4.0)) + 0.85: return true
	return false
static func _in_up_spans(spans: Array, s_loc: float) -> bool:
	for sp: Variant in spans:
		if s_loc >= (sp as Vector2).x - 0.5 and s_loc <= (sp as Vector2).y + 0.5: return true
	return false
static func _is_curb_suppressed_by_branch(rg: _RoadGraph, eid: String, pa: Vector3, pb: Vector3, is_mainline: bool = true, apron_zones: Array[Dictionary] = [], out_dir: Vector3 = Vector3.ZERO, check_dy: bool = false) -> bool:
	if _JunctionMesher.is_seg_in_apron_zones(pa, pb, apron_zones, out_dir, 1.5): return true
	for p: Vector3 in [pa, 0.5 * (pa + pb), pb]:
		var oth: Dictionary = rg.query_nearest_drivable_surface(Vector2(p.x, p.z), eid)
		if not bool(oth.get("found", false)) or (check_dy and absf(float(oth.get("road_y", p.y)) - p.y) >= 2.2): continue
		var oeid: String = str(oth.get("edge_id", ""))
		if oeid.is_empty(): continue
		var ometa: Dictionary = rg.get_edge_meta(oeid); var dist_m: float = float(oth.get("dist_m", INF))
		if is_mainline:
			if not bool(ometa.get("is_mainline", false)) and dist_m <= RAMP_SUPPRESS_DIST_M: return true
		else:
			var oprof: String = str(ometa.get("profile", "")); var base_t: float = float(oth.get("half_w", 8.0)) + 3.2
			if dist_m <= (maxf(base_t, SIDE_LOOP_SUPPRESS_DIST_M) if (oprof == "side_road" or oprof == "ramp_1lane") else base_t): return true
	return false
static func _commit_chunked_layer(chunks: Dictionary, mat: Material, mat_key: String, prefix: String, parent: Node3D, vis_range: float, shadow_mode: GeometryInstance3D.ShadowCastingSetting, with_tangents: bool, stats: Dictionary, layer_mask: int = _GC.VISUAL_LAYER_WORLD) -> void:
	var keys: Array = chunks.keys(); keys.sort()
	for k_v: Variant in keys:
		var cname: String = ("%s_c%d" % [prefix, int(k_v)]) if typeof(k_v) == TYPE_INT else ("%s_%s" % [prefix, str(k_v)])
		var mi: MeshInstance3D = _Mesher.commit_mesh_instance(chunks[k_v] as SurfaceTool, mat, mat_key, cname, parent, vis_range, shadow_mode, with_tangents, stats)
		if mi != null and layer_mask != _GC.VISUAL_LAYER_WORLD: mi.layers = layer_mask
static func _add_stripe(st: SurfaceTool, a: Dictionary, b: Dictionary, la: float, lb: float, w: float, col: Color, yl: float = 0.018) -> void:
	var hw: float = w * 0.5; var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
	var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3; var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
	_Mesher.add_quad_oriented(st, pa + ra * (la - hw) + ua * yl, pb + rb * (lb - hw) + ub * yl, pb + rb * (lb + hw) + ub * yl, pa + ra * (la + hw) + ua * yl, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, (ua + ub).normalized())
static func _road_vcol(lf: float, is_plaza: bool, ea_l: float = 1.0, ea_r: float = 1.0) -> Color:
	var v: float = 0.96 if is_plaza else (0.93 if (absf(lf) > 0.14 and absf(lf) < 0.36) else 0.99); return Color(v, v, v, ea_l if lf <= -0.49 else (ea_r if lf >= 0.49 else 1.0))
static func _build_terrain_4l_material(wet: float, qt: int) -> Material:
	var sh: Shader = _load_shader(SHADER_TERRAIN_4L)
	var dirt: Texture2D = _load_tex(_Mats.TEX_DIRT_ALBEDO); var grass: Texture2D = _load_tex(_Mats.TEX_GRASS_ALBEDO)
	var rock: Texture2D = _load_tex(_Mats.TEX_ROCK_ALBEDO); var shld: Texture2D = _load_tex(_Mats.TEX_YARD_CONCRETE_ALBEDO)
	var dnrm: Texture2D = _load_tex(_Mats.TEX_TERRAIN_DETAIL_NORMAL); var rnrm: Texture2D = _load_tex(_Mats.TEX_ROCK_NORMAL)
	if sh != null and dirt != null and grass != null and rock != null:
		var sm: ShaderMaterial = ShaderMaterial.new(); sm.shader = sh
		sm.set_shader_parameter("dirt_albedo", dirt); sm.set_shader_parameter("grass_albedo", grass)
		sm.set_shader_parameter("rock_albedo", rock); sm.set_shader_parameter("shoulder_albedo", shld if shld != null else dirt)
		if dnrm != null: sm.set_shader_parameter("detail_normal", dnrm)
		if rnrm != null: sm.set_shader_parameter("rock_normal", rnrm)
		sm.set_shader_parameter("wetness", wet); sm.set_shader_parameter("quality_tier", qt); return sm
	return _Mats.make_simple_mat(Color(0.32, 0.40, 0.22), 0.84, 0.0, false)
static func _build_river_water_material(wet: float, nf: float, qt: int) -> Material:
	var sh: Shader = _load_shader(SHADER_RIVER_WATER); var nrm: Texture2D = _load_tex(_Mats.TEX_TERRAIN_DETAIL_NORMAL)
	if sh != null and nrm != null:
		var sm: ShaderMaterial = ShaderMaterial.new(); sm.shader = sh; sm.set_shader_parameter("normal_tex", nrm)
		sm.set_shader_parameter("wetness", wet); sm.set_shader_parameter("night_factor", nf); sm.set_shader_parameter("quality_tier", qt); return sm
	return _Mats.make_simple_mat(Color(0.22, 0.29, 0.23), 0.14, 0.05, false)
static func _load_tex(p: String) -> Texture2D:
	var r: Resource = ResourceLoader.load(p) if ResourceLoader.exists(p) else null; return r as Texture2D if r is Texture2D else null
static func _load_shader(p: String) -> Shader:
	var r: Resource = ResourceLoader.load(p) if ResourceLoader.exists(p) else null; return r as Shader if r is Shader else null
