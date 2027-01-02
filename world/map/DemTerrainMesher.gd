extends RefCounted
# Unified Surface Field 2-Tier Real-DEM Terrain Mesher (v0.2.25 — ADR-0008): Near 0..200m (8/16m + rim/underpass) & Far Skirt +/-2,300m.
const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd"); const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd"); const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _Underpass := preload("res://world/map/UnderpassBuilder.gd")
const NEAR_CORRIDOR_MAX_M: float = 200.0; const NEAR_GRID_STEP_M: float = 16.0; const NEAR_SUBDIV_DIST_M: float = 44.0; const NEAR_CHUNK_TILE_M: float = 550.0; const COLLISION_MAX_DIST_M: float = 135.0; const ELEV_APPROACH_THRESH_M: float = 1.35; const ROAD_STAMP_MARGIN_M: float = 3.4; const ROAD_STAMP_TAPER_M: float = 16.0; const ROAD_STAMP_DROP_M: float = 0.08; const ROAD_VIS_SKIP_INSET_M: float = 1.2; const SCENIC_STEP_M: float = 6.0; const SCENIC_MARGIN_M: float = 2.4; const SCENIC_TAPER_M: float = 8.0; const SCENIC_DROP_M: float = 0.08; const FLAT_PAD_DROP_M: float = 0.04
const FLAT_PAD_TAPER_M: float = 10.0; const FLAT_PAD_RECT_GROW_M: float = 14.0; const HERO_PAD_DROP_M: float = 0.14; const HERO_PAD_TAPER_M: float = 22.0; const RIVER_BED_DEPTH_M: float = 2.4; const RIVER_BANK_TAPER_M: float = 16.0; const RIVER_SPLAT_BAND_M: float = 28.0; const DEFAULT_WATER_Y_M: float = 1.8; const FAR_SKIRT_MARGIN_M: float = 2300.0; const FAR_SKIRT_STEP_M: float = 160.0; const FAR_CORE_SKIP_M: float = 105.0; const FAR_SKIRT_TILE_M: float = 1200.0; const COARSE_CELL_M: float = 540.0; const GND_CELL_M: float = 48.0; const UP_BLND_M: float = 12.0
var _nx: int = 0; var _nz: int = 0; var _rows_s_to_n: bool = true; var _has_dem: bool = false; var _x_min: float = 0.0; var _x_max: float = 1.0; var _z_min: float = 0.0; var _z_max: float = 1.0; var _water_y_m: float = DEFAULT_WATER_Y_M; var _heights: PackedFloat32Array = PackedFloat32Array(); var _river_polys: Array[Dictionary] = []; var _hero_pads: Array[Dictionary] = []; var _flat_lot_pads: Array[Dictionary] = []; var _apron_pads: Array[Dictionary] = []; var _landuse_polys: Array[Dictionary] = []; var _up_troughs: Array[Dictionary] = []
var _coarse_xz: PackedVector2Array = PackedVector2Array(); var _coarse_hw: PackedFloat32Array = PackedFloat32Array(); var _coarse_y: PackedFloat32Array = PackedFloat32Array(); var _coarse_grid: Dictionary = {}; var _scenic_pos: PackedVector3Array = PackedVector3Array(); var _scenic_p1: PackedVector3Array = PackedVector3Array(); var _scenic_hw: PackedFloat32Array = PackedFloat32Array(); var _scenic_grid: Dictionary = {}
var _gnd_pos: PackedVector3Array = PackedVector3Array(); var _gnd_p1: PackedVector3Array = PackedVector3Array(); var _gnd_hw: PackedFloat32Array = PackedFloat32Array(); var _gnd_ry: PackedFloat32Array = PackedFloat32Array(); var _gnd_eidx: PackedInt32Array = PackedInt32Array(); var _gnd_elev: PackedByteArray = PackedByteArray(); var _gnd_eid_names: PackedStringArray = PackedStringArray(); var _gnd_grid: Dictionary = {}
var _road_graph: _RoadGraph = null; var _prepared_sid: String = ""; var _prepared_ok: bool = false; var _sector_index: int = 0; var _has_clip_in: bool = false; var _clip_in_pos: Vector2 = Vector2.ZERO; var _clip_in_tan: Vector2 = Vector2(0.0, -1.0); var _has_clip_out: bool = false; var _clip_out_pos: Vector2 = Vector2.ZERO; var _clip_out_tan: Vector2 = Vector2(0.0, -1.0)
func clear() -> void:
	_nx = 0; _nz = 0; _has_dem = false; _water_y_m = DEFAULT_WATER_Y_M; _heights = PackedFloat32Array(); _has_clip_in = false; _has_clip_out = false; _river_polys.clear(); _hero_pads.clear(); _flat_lot_pads.clear(); _apron_pads.clear(); _landuse_polys.clear(); _up_troughs.clear(); _coarse_xz = PackedVector2Array(); _coarse_hw = PackedFloat32Array(); _coarse_y = PackedFloat32Array(); _coarse_grid.clear()
	_gnd_pos = PackedVector3Array(); _gnd_p1 = PackedVector3Array(); _gnd_hw = PackedFloat32Array(); _gnd_ry = PackedFloat32Array(); _gnd_eidx = PackedInt32Array(); _gnd_elev = PackedByteArray(); _gnd_eid_names = PackedStringArray(); _gnd_grid.clear(); _scenic_pos = PackedVector3Array(); _scenic_p1 = PackedVector3Array(); _scenic_hw = PackedFloat32Array(); _scenic_grid.clear(); _road_graph = null; _prepared_sid = ""; _prepared_ok = false; _sector_index = 0
func _collect_all_edges(rg: _RoadGraph) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	if rg != null:
		for s_id: String in rg.get_sector_ids(): out.append_array(rg.get_sector_edges(s_id))
	return out
static func _extract_clip_plane(raw_c: Variant) -> Array:
	if not (raw_c is Dictionary): return [false, Vector2.ZERO, Vector2(0.0, -1.0)]
	var cd: Dictionary = raw_c as Dictionary; var rp: Variant = cd.get("pos", null)
	if not (rp is Array) or (rp as Array).size() < 2: return [false, Vector2.ZERO, Vector2(0.0, -1.0)]
	var pa: Array = rp as Array; var p2: Vector2 = Vector2(float(pa[0]), float(pa[2])) if pa.size() >= 3 else Vector2(float(pa[0]), float(pa[1]))
	var t2: Vector2 = Vector2.ZERO; var rt: Variant = cd.get("tangent", null)
	if rt is Array and (rt as Array).size() >= 2: var ta: Array = rt as Array; t2 = Vector2(float(ta[0]), float(ta[2])) if ta.size() >= 3 else Vector2(float(ta[0]), float(ta[1]))
	elif cd.has("yaw_rad"): var yr: float = float(cd["yaw_rad"]); t2 = Vector2(-sin(yr), -cos(yr))
	return [true, p2, t2.normalized()] if t2.length_squared() > 1e-6 else [false, Vector2.ZERO, Vector2(0.0, -1.0)]
func _parse_seam_clips(sector_data: Dictionary, sid: String, rg: _RoadGraph) -> void:
	_has_clip_in = false; _has_clip_out = false; var sec_cnt: int = rg.get_sector_ids().size() if rg != null else 1
	if sec_cnt <= 1: return
	var meta: Dictionary = rg.get_sector_meta(sid) if (rg != null and not sid.is_empty()) else {}; var rg_d: Variant = sector_data.get("road_graph", null); var sc: Dictionary = (rg_d as Dictionary).get("sector_connectors", {}) as Dictionary if rg_d is Dictionary else {}
	if _sector_index > 0:
		var ci: Array = _extract_clip_plane(sector_data.get("connector_in", sc.get("in", meta.get("connector_in", null))))
		if bool(ci[0]): _has_clip_in = true; _clip_in_pos = ci[1] as Vector2; _clip_in_tan = ci[2] as Vector2
	if _sector_index < sec_cnt - 1:
		var co: Array = _extract_clip_plane(sector_data.get("connector_out", sc.get("out", meta.get("connector_out", null))))
		if bool(co[0]): _has_clip_out = true; _clip_out_pos = co[1] as Vector2; _clip_out_tan = co[2] as Vector2
func _inside_sector_clip(x: float, z: float, margin_m: float) -> bool:
	if _has_clip_in and ((x - _clip_in_pos.x) * _clip_in_tan.x + (z - _clip_in_pos.y) * _clip_in_tan.y) < -margin_m: return false
	return not (_has_clip_out and ((x - _clip_out_pos.x) * _clip_out_tan.x + (z - _clip_out_pos.y) * _clip_out_tan.y) > margin_m)
func prepare(sector_data: Dictionary, road_graph: _RoadGraph) -> void:
	clear(); _road_graph = road_graph; _parse_dem_heightfield(sector_data); _parse_river_polygons(sector_data); _parse_hero_pads(sector_data); _parse_flat_lot_pads(sector_data); _parse_apron_pads(sector_data); _parse_landuse_zones(sector_data); _parse_scenic_roads(sector_data); _up_troughs = _Underpass.build_trough_records(sector_data, road_graph)
	var sid: String = str(sector_data.get("sector_id", "")).strip_edges(); _sector_index = maxi(0, road_graph.get_sector_index(sid)) if (road_graph != null and not sid.is_empty()) else 0; _parse_seam_clips(sector_data, sid, road_graph)
	if road_graph != null: _build_non_bridge_grid(road_graph, _collect_all_edges(road_graph))
	_prepared_sid = sid; _prepared_ok = true
func build_sector_terrain(parent: Node3D, sector_id: String, sector_data: Dictionary, road_graph: _RoadGraph, mat_terrain_4l: Material, stats: Dictionary) -> AABB:
	var sid: String = sector_id.strip_edges()
	if not (_prepared_ok and _road_graph == road_graph and not sid.is_empty() and _prepared_sid == sid): prepare(sector_data, road_graph)
	if road_graph != null and not sid.is_empty(): _sector_index = maxi(0, road_graph.get_sector_index(sid)); _parse_seam_clips(sector_data, sid, road_graph)
	var terrain_root: Node3D = Node3D.new(); terrain_root.name = "DemTerrain"; parent.add_child(terrain_root); var own_edges: Array[Dictionary] = road_graph.get_sector_edges(sector_id); var all_edges: Array[Dictionary] = _collect_all_edges(road_graph)
	if _gnd_pos.is_empty() and not all_edges.is_empty(): _build_non_bridge_grid(road_graph, all_edges)
	_build_coarse_road_grid(own_edges); var bounds: Dictionary = _compute_edges_xz_bounds(own_edges); var tile_sts: Dictionary = {}; var col_faces: PackedVector3Array = PackedVector3Array()
	var grid_res: Dictionary = _emit_near_dem_grid(terrain_root, tile_sts, col_faces, road_graph, bounds, mat_terrain_4l, stats)
	if col_faces.size() >= 3: _Mesher.add_concave_collision_body(terrain_root, "DemNearTerrainCollision", col_faces, _GC.LAYER_ROAD_TERRAIN)
	if road_graph.get_sector_ids().size() > 1: _build_coarse_road_grid(all_edges)
	var far_tris: int = _build_far_vista_skirt(terrain_root, bounds, mat_terrain_4l, stats); stats["terrain_triangles"] = int(stats.get("terrain_triangles", 0)) + int(grid_res["tris"]) + far_tris
	return (grid_res["aabb"] as AABB) if bool(grid_res["has_aabb"]) else AABB(Vector3(-320.0, -10.0, -320.0), Vector3(640.0, 60.0, 640.0))
func get_water_y_m() -> float: return _water_y_m
func get_water_y_at(x: float, z: float) -> float:
	if _river_polys.is_empty(): return _water_y_m
	var pt: Vector2 = Vector2(x, z); var best_d: float = INF; var best_y: float = _water_y_m
	for rp: Dictionary in _river_polys:
		var poly: PackedVector2Array = rp["poly"] as PackedVector2Array
		if (rp["rect"] as Rect2).has_point(pt) and Geometry2D.is_point_in_polygon(pt, poly): return float(rp["water_y"])
		var d: float = _dist_to_poly_edges(pt, poly)
		if d < best_d: best_d = d; best_y = float(rp["water_y"])
	return best_y
func sample_base_terrain_y(x: float, z: float) -> float: return _apply_flat_lot_pads(x, z, _apply_hero_pads(x, z, _apply_river_carve(x, z, sample_dem_raw_y(x, z))))
func sample_ground_y(x: float, z: float) -> float: return _eval_sculpted_y(x, z, _road_graph.query_nearest_drivable_surface(Vector2(x, z)) if _road_graph != null else {})
func sample_dem_raw_y(x: float, z: float) -> float:
	if not _has_dem or _nx < 2 or _nz < 2:
		var nr: Dictionary = _road_graph.query_nearest_drivable_surface(Vector2(x, z)) if _road_graph != null else {}
		return float(nr["road_y"]) - 0.6 if bool(nr.get("found", false)) else 6.0
	var fx: float = clampf((x - _x_min) / maxf(_x_max - _x_min, 1e-4), 0.0, 1.0) * float(_nx - 1); var fz: float = clampf(((_z_max - z) if _rows_s_to_n else (z - _z_min)) / maxf(_z_max - _z_min, 1e-4), 0.0, 1.0) * float(_nz - 1)
	var ix0: int = clampi(int(floor(fx)), 0, _nx - 2); var iz0: int = clampi(int(floor(fz)), 0, _nz - 2); var tx: float = fx - float(ix0); var tz: float = fz - float(iz0)
	return lerpf(lerpf(_heights[iz0 * _nx + ix0], _heights[iz0 * _nx + ix0 + 1], tx), lerpf(_heights[(iz0 + 1) * _nx + ix0], _heights[(iz0 + 1) * _nx + ix0 + 1], tx), tz)
func _eval_sculpted_y(x: float, z: float, near: Dictionary) -> float:
	var pt2: Vector2 = Vector2(x, z); var y: float = _blend_scenic_roads(pt2, sample_base_terrain_y(x, z))
	if not _gnd_pos.is_empty():
		y = _blend_ground_roads(pt2, y)
		if bool(near.get("found", false)):
			var dm_n: float = float(near["dist_m"]); var hw_n: float = float(near["half_w"]); var ry_n: float = float(near["road_y"])
			if bool(near.get("bridge", false)) and dm_n <= hw_n + 4.0 and not _is_near_ground_road(pt2, 2.0): y = minf(y, ry_n - 0.55)
			elif not bool(near.get("bridge", false)) and dm_n <= hw_n + 4.2 and not _Underpass.is_sunken_near(_up_troughs, pt2, near): y = minf(y, ry_n - 0.14)
	elif bool(near.get("found", false)) and not bool(near.get("bridge", false)):
		var dm: float = float(near["dist_m"]); var cr: float = float(near["half_w"]) + ROAD_STAMP_MARGIN_M; var ry: float = float(near["road_y"])
		if ry - sample_dem_raw_y(x, z) <= ELEV_APPROACH_THRESH_M and dm <= cr + ROAD_STAMP_TAPER_M and not _Underpass.is_sunken_near(_up_troughs, pt2, near):
			y = (ry - ROAD_STAMP_DROP_M) if dm <= cr else lerpf(ry - ROAD_STAMP_DROP_M, y, _smoothstep(cr, cr + ROAD_STAMP_TAPER_M, dm))
	return _apply_apron_pads(pt2, _Underpass.blend_surface_y(_up_troughs, pt2, y, ROAD_STAMP_DROP_M, UP_BLND_M))
func _eval_near_vertex(x: float, z: float, rg: _RoadGraph) -> Array:
	if not _inside_sector_clip(x, z, 24.0): return [Vector3.ZERO, Color.WHITE, INF, false, false]
	var pt2: Vector2 = Vector2(x, z); var cd: Dictionary = _query_coarse_road(pt2)
	if not bool(cd["found"]): return [Vector3.ZERO, Color.WHITE, INF, false, false]
	var dm: float = float(cd["dist"]); var hw: float = float(cd["hw"])
	if dm > NEAR_CORRIDOR_MAX_M + hw + NEAR_GRID_STEP_M: return [Vector3.ZERO, Color.WHITE, INF, false, false]
	var near: Dictionary = rg.query_nearest_drivable_surface(pt2)
	if bool(near.get("found", false)): dm = minf(dm, float(near["dist_m"])); hw = maxf(hw, float(near["half_w"]))
	var py: float = _eval_sculpted_y(x, z, near) - (0.03 * float(_sector_index) if (_sector_index > 0 and _has_clip_in and ((x - _clip_in_pos.x) * _clip_in_tan.x + (z - _clip_in_pos.y) * _clip_in_tan.y) < 12.0) else 0.0)
	var p: Vector3 = Vector3(x, py, z); var nr: bool = _is_near_river_bank(x, z); var dx_y: float = sample_dem_raw_y(x + 8.0, z) - sample_dem_raw_y(x - 8.0, z); var dz_y: float = sample_dem_raw_y(x, z + 8.0) - sample_dem_raw_y(x, z - 8.0)
	return [p, _eval_splat_color(p, maxf(0.0, dm - (hw + 2.7)), Vector3(-dx_y, 16.0, -dz_y).normalized().y, nr, _query_landuse_group(x, z)), dm, nr, true]
func _eval_mid(cache: Dictionary, key: Vector2i, wx: float, wz: float, rg: _RoadGraph, pa: Vector3, pb: Vector3, ca: Color, cb: Color, split_edge: bool) -> Array:
	if not split_edge: return [(pa + pb) * 0.5, ca.lerp(cb, 0.5)]
	if not cache.has(key): cache[key] = _eval_near_vertex(wx, wz, rg)
	var v: Array = cache[key] as Array; return v if bool(v[4]) else [(pa + pb) * 0.5, ca.lerp(cb, 0.5)]
func _emit_near_dem_grid(parent: Node3D, tile_sts: Dictionary, col_faces: PackedVector3Array, rg: _RoadGraph, bounds: Dictionary, mat_t4l: Material, stats: Dictionary) -> Dictionary:
	var gx0: float = floor((float(bounds["x_min"]) - NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M; var gx1: float = ceil((float(bounds["x_max"]) + NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M; var gz0: float = floor((float(bounds["z_min"]) - NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M; var gz1: float = ceil((float(bounds["z_max"]) + NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M
	var cn: int = maxi(2, int(round((gx1 - gx0) / NEAR_GRID_STEP_M)) + 1); var rn: int = maxi(2, int(round((gz1 - gz0) / NEAR_GRID_STEP_M)) + 1); var n_tot: int = cn * rn; var pts: PackedVector3Array = PackedVector3Array(); var splats: PackedColorArray = PackedColorArray(); var act: PackedByteArray = PackedByteArray(); var riv_b: PackedByteArray = PackedByteArray(); var dists: PackedFloat32Array = PackedFloat32Array()
	pts.resize(n_tot); splats.resize(n_tot); act.resize(n_tot); riv_b.resize(n_tot); dists.resize(n_tot)
	for iz: int in range(rn):
		var z: float = gz0 + float(iz) * NEAR_GRID_STEP_M
		for ix: int in range(cn):
			var idx: int = iz * cn + ix; var v: Array = _eval_near_vertex(gx0 + float(ix) * NEAR_GRID_STEP_M, z, rg)
			if not bool(v[4]): act[idx] = 0; continue
			act[idx] = 1; pts[idx] = v[0] as Vector3; splats[idx] = v[1] as Color; dists[idx] = float(v[2]); riv_b[idx] = 1 if bool(v[3]) else 0
	var qcn: int = cn - 1; var qrn: int = rn - 1; var sub_mask: PackedByteArray = PackedByteArray(); sub_mask.resize(qcn * qrn)
	for iz: int in range(qrn):
		for ix: int in range(qcn):
			var i00: int = iz * cn + ix; var i10: int = i00 + 1; var i01: int = i00 + cn; var i11: int = i01 + 1
			if act[i00] != 0 and act[i10] != 0 and act[i01] != 0 and act[i11] != 0:
				sub_mask[iz * qcn + ix] = 2 if (minf(minf(dists[i00], dists[i10]), minf(dists[i01], dists[i11])) <= NEAR_SUBDIV_DIST_M or riv_b[i00] != 0 or riv_b[i10] != 0 or riv_b[i01] != 0 or riv_b[i11] != 0) else 1
	var tris: int = 0; var aabb: AABB = AABB(); var has_b: bool = false; var mid_cache: Dictionary = {}
	for iz: int in range(qrn):
		for ix: int in range(qcn):
			var sm: int = sub_mask[iz * qcn + ix]
			if sm == 0: continue
			var i00: int = iz * cn + ix; var i10: int = i00 + 1; var i01: int = i00 + cn; var i11: int = i01 + 1; var p00: Vector3 = pts[i00]; var p10: Vector3 = pts[i10]; var p01: Vector3 = pts[i01]; var p11: Vector3 = pts[i11]; var min_d: float = minf(minf(dists[i00], dists[i10]), minf(dists[i01], dists[i11]))
			var emit_col: bool = (min_d <= COLLISION_MAX_DIST_M); var chk_v: bool = (min_d <= 36.0); var c00: Color = splats[i00]; var c10: Color = splats[i10]; var c01: Color = splats[i01]; var c11: Color = splats[i11]; aabb = AABB(p00, Vector3.ZERO) if not has_b else aabb; has_b = true; aabb = aabb.expand(p00).expand(p10).expand(p01).expand(p11)
			if sm == 1:
				tris += _emit_near_quad(tile_sts, col_faces, rg, p00, p10, p01, p11, c00, c10, c01, c11, emit_col, chk_v) + (_emit_near_rims(tile_sts, sub_mask, qcn, qrn, ix, iz, p00, p10, p01, p11, c00, c10, c01, c11) if min_d >= 90.0 else 0); continue
			var mx: float = 0.5 * (p00.x + p10.x); var mz: float = 0.5 * (p00.z + p01.z); var vm: Array = _eval_near_vertex(mx, mz, rg)
			if not bool(vm[4]): vm = [0.25 * (p00 + p10 + p01 + p11), c00.lerp(c10, 0.5).lerp(c01.lerp(c11, 0.5), 0.5)]
			var vt: Array = _eval_mid(mid_cache, Vector2i(ix * 2 + 1, iz * 2), mx, p00.z, rg, p00, p10, c00, c10, iz > 0 and sub_mask[(iz - 1) * qcn + ix] == 2); var vb: Array = _eval_mid(mid_cache, Vector2i(ix * 2 + 1, iz * 2 + 2), mx, p01.z, rg, p01, p11, c01, c11, iz + 1 < qrn and sub_mask[(iz + 1) * qcn + ix] == 2); var vl: Array = _eval_mid(mid_cache, Vector2i(ix * 2, iz * 2 + 1), p00.x, mz, rg, p00, p01, c00, c01, ix > 0 and sub_mask[iz * qcn + ix - 1] == 2); var vr: Array = _eval_mid(mid_cache, Vector2i(ix * 2 + 2, iz * 2 + 1), p10.x, mz, rg, p10, p11, c10, c11, ix + 1 < qcn and sub_mask[iz * qcn + ix + 1] == 2)
			tris += _emit_near_quad(tile_sts, col_faces, rg, p00, vt[0] as Vector3, vl[0] as Vector3, vm[0] as Vector3, c00, vt[1] as Color, vl[1] as Color, vm[1] as Color, emit_col, chk_v) + _emit_near_quad(tile_sts, col_faces, rg, vt[0] as Vector3, p10, vm[0] as Vector3, vr[0] as Vector3, vt[1] as Color, c10, vm[1] as Color, vr[1] as Color, emit_col, chk_v) + _emit_near_quad(tile_sts, col_faces, rg, vl[0] as Vector3, vm[0] as Vector3, p01, vb[0] as Vector3, vl[1] as Color, vm[1] as Color, c01, vb[1] as Color, emit_col, chk_v) + _emit_near_quad(tile_sts, col_faces, rg, vm[0] as Vector3, vr[0] as Vector3, vb[0] as Vector3, p11, vm[1] as Color, vr[1] as Color, vb[1] as Color, c11, emit_col, chk_v)
	var tkeys: Array = tile_sts.keys(); tkeys.sort()
	for ci: int in range(tkeys.size()): _Mesher.commit_mesh_instance(tile_sts[tkeys[ci]] as SurfaceTool, mat_t4l, "terrain_4l", "DemNearTerrain_c%d" % ci, parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, stats)
	return {"tris": tris, "aabb": aabb, "has_aabb": has_b}
func _emit_near_rims(tile_sts: Dictionary, sub_mask: PackedByteArray, qcn: int, qrn: int, ix: int, iz: int, p00: Vector3, p10: Vector3, p01: Vector3, p11: Vector3, c00: Color, c10: Color, c01: Color, c11: Color) -> int:
	var tris: int = 0
	for e: Array in [[iz == 0 or sub_mask[(iz - 1) * qcn + ix] == 0, p00, p10, c00, c10, Vector3(0.0, 0.0, -1.0)], [iz + 1 >= qrn or sub_mask[(iz + 1) * qcn + ix] == 0, p11, p01, c11, c01, Vector3(0.0, 0.0, 1.0)], [ix == 0 or sub_mask[iz * qcn + ix - 1] == 0, p01, p00, c01, c00, Vector3(-1.0, 0.0, 0.0)], [ix + 1 >= qcn or sub_mask[iz * qcn + ix + 1] == 0, p10, p11, c10, c11, Vector3(1.0, 0.0, 0.0)]]:
		if not bool(e[0]): continue
		var pa: Vector3 = e[1] as Vector3; var pb: Vector3 = e[2] as Vector3; var mx: float = 0.5 * (pa.x + pb.x); var mz: float = 0.5 * (pa.z + pb.z)
		if not _inside_sector_clip(mx, mz, -10.0): continue
		var n_out: Vector3 = e[5] as Vector3; var drop: Vector3 = n_out * 0.35 + Vector3(0.0, -1.65, 0.0); var qa: Vector3 = pa + drop; var qb: Vector3 = pb + drop
		_Mesher.add_quad_oriented(_get_tile_st(tile_sts, Vector2i(int(floor(mx / NEAR_CHUNK_TILE_M)), int(floor(mz / NEAR_CHUNK_TILE_M)))), pa, pb, qb, qa, Vector2(pa.x * 0.08, pa.z * 0.08), Vector2(pb.x * 0.08, pb.z * 0.08), Vector2(qb.x * 0.08, qb.z * 0.08), Vector2(qa.x * 0.08, qa.z * 0.08), e[3] as Color, e[4] as Color, e[4] as Color, e[3] as Color, n_out); tris += 2
	return tris
func _emit_near_quad(tile_sts: Dictionary, col_faces: PackedVector3Array, rg: _RoadGraph, p00: Vector3, p10: Vector3, p01: Vector3, p11: Vector3, c00: Color, c10: Color, c01: Color, c11: Color, emit_col: bool, check_vis_skip: bool, up_depth: int = 0) -> int:
	var qx: float = 0.25 * (p00.x + p10.x + p01.x + p11.x); var qz: float = 0.25 * (p00.z + p10.z + p01.z + p11.z)
	if not _inside_sector_clip(qx, qz, 8.0): return 0
	if not _up_troughs.is_empty() and _Underpass.quad_hits_rect(_up_troughs, p00, p10, p01, p11):
		var qc: Array = _Underpass.query_trough_pt(_up_troughs, Vector2(qx, qz)); var q00: Array = _Underpass.query_trough_pt(_up_troughs, Vector2(p00.x, p00.z)); var q10: Array = _Underpass.query_trough_pt(_up_troughs, Vector2(p10.x, p10.z)); var q01: Array = _Underpass.query_trough_pt(_up_troughs, Vector2(p01.x, p01.z)); var q11: Array = _Underpass.query_trough_pt(_up_troughs, Vector2(p11.x, p11.z))
		var co: bool = _Underpass.pt_in_open(qc); var n_open: int = int(_Underpass.pt_in_open(q00)) + int(_Underpass.pt_in_open(q10)) + int(_Underpass.pt_in_open(q01)) + int(_Underpass.pt_in_open(q11)); var n_wall: int = int(_Underpass.pt_in_wall(q00)) + int(_Underpass.pt_in_wall(q10)) + int(_Underpass.pt_in_wall(q01)) + int(_Underpass.pt_in_wall(q11))
		if co and n_open == 4: return 0
		if up_depth < 3 and (co or n_wall > 0):
			var pm: Vector3 = 0.25 * (p00 + p10 + p01 + p11); var cm: Color = c00.lerp(c10, 0.5).lerp(c01.lerp(c11, 0.5), 0.5); var pt: Vector3 = 0.5 * (p00 + p10); var ct: Color = c00.lerp(c10, 0.5); var pb: Vector3 = 0.5 * (p01 + p11); var cb: Color = c01.lerp(c11, 0.5); var pl: Vector3 = 0.5 * (p00 + p01); var cl: Color = c00.lerp(c01, 0.5); var pr: Vector3 = 0.5 * (p10 + p11); var cr: Color = c10.lerp(c11, 0.5)
			return _emit_near_quad(tile_sts, col_faces, rg, p00, pt, pl, pm, c00, ct, cl, cm, emit_col, check_vis_skip, up_depth + 1) + _emit_near_quad(tile_sts, col_faces, rg, pt, p10, pm, pr, ct, c10, cm, cr, emit_col, check_vis_skip, up_depth + 1) + _emit_near_quad(tile_sts, col_faces, rg, pl, pm, p01, pb, cl, cm, c01, cb, emit_col, check_vis_skip, up_depth + 1) + _emit_near_quad(tile_sts, col_faces, rg, pm, pr, pb, p11, cm, cr, cb, c11, emit_col, check_vis_skip, up_depth + 1)
		if co or n_open >= 2: return 0
		p00 = _Underpass.clamp_wall_pt(p00, q00); p10 = _Underpass.clamp_wall_pt(p10, q10); p01 = _Underpass.clamp_wall_pt(p01, q01); p11 = _Underpass.clamp_wall_pt(p11, q11)
	if check_vis_skip and not _gnd_pos.is_empty():
		var e0: int = _single_ground_road_id(rg, Vector2(p00.x, p00.z))
		if e0 >= 0 and _single_ground_road_id(rg, Vector2(p10.x, p10.z)) == e0 and _single_ground_road_id(rg, Vector2(p01.x, p01.z)) == e0 and _single_ground_road_id(rg, Vector2(p11.x, p11.z)) == e0:
			if emit_col: _Mesher.append_collision_quad(col_faces, p00, p01, p11, p10, Vector3.UP)
			return 0
	var st: SurfaceTool = _get_tile_st(tile_sts, Vector2i(int(floor(qx / NEAR_CHUNK_TILE_M)), int(floor(qz / NEAR_CHUNK_TILE_M)))); var u00: Vector2 = Vector2(p00.x * 0.08, p00.z * 0.08); var u01: Vector2 = Vector2(p01.x * 0.08, p01.z * 0.08); var u11: Vector2 = Vector2(p11.x * 0.08, p11.z * 0.08); var u10: Vector2 = Vector2(p10.x * 0.08, p10.z * 0.08)
	if emit_col: _Mesher.add_quad_cw_with_collision(st, col_faces, p00, p01, p11, p10, u00, u01, u11, u10, c00, c01, c11, c10, Vector3.UP)
	else: _Mesher.add_quad_oriented(st, p00, p01, p11, p10, u00, u01, u11, u10, c00, c01, c11, c10, Vector3.UP)
	return 2
func _eval_far_skirt_vertex(wx: float, wz: float, c_grass: Color, c_urban: Color) -> Array:
	var pt2: Vector2 = Vector2(wx, wz); var cd: Dictionary = _query_coarse_road(pt2); var dm: float = float(cd["dist"]) if bool(cd["found"]) else INF
	var nr: Dictionary = _road_graph.query_nearest_drivable_surface(pt2) if _road_graph != null else {}
	if bool(nr.get("found", false)): dm = minf(dm, float(nr["dist_m"]))
	var wy: float = _blend_scenic_roads(pt2, sample_base_terrain_y(wx, wz)) - (lerpf(0.40, 0.0, _smoothstep(NEAR_CORRIDOR_MAX_M + 10.0, NEAR_CORRIDOR_MAX_M + 60.0, dm)) if dm <= NEAR_CORRIDOR_MAX_M + 60.0 else 0.0); var fy: float = wy - (0.16 * float(_sector_index) if dm > NEAR_CORRIDOR_MAX_M + 40.0 else 0.0); var lu_f: String = _query_landuse_group(wx, wz)
	for rp: Dictionary in _river_polys:
		if (rp["rect"] as Rect2).has_point(pt2) and Geometry2D.is_point_in_polygon(pt2, rp["poly"] as PackedVector2Array): fy = minf(fy, float(rp["water_y"]) - 3.5); break
	return [Vector3(wx, fy, wz), c_urban if ((lu_f == "urban" or lu_f == "industrial") and not _is_near_river_bank(wx, wz)) else c_grass, dm]
static func _lerp_far_v(a: Array, b: Array) -> Array: return [0.5 * ((a[0] as Vector3) + (b[0] as Vector3)), (a[1] as Color).lerp(b[1] as Color, 0.5), 0.5 * (float(a[2]) + float(b[2]))]
func _far_wants_split(x0: float, z0: float, span: float) -> bool:
	var mx: float = x0 + span * 0.5; var mz: float = z0 + span * 0.5; var qr: Rect2 = Rect2(x0, z0, span, span)
	var cd: Dictionary = _query_coarse_road(Vector2(mx, mz)); var d: float = float(cd["dist"]) if bool(cd["found"]) else INF
	if _Underpass.rect_hits_trough(_up_troughs, qr, 24.0) or _far_rect_hits_riv(qr) or d < NEAR_CORRIDOR_MAX_M + span * 1.15: return true
	if not _has_dem or span < 35.0 or d >= 620.0: return false
	var y00: float = sample_dem_raw_y(x0, z0); var y10: float = sample_dem_raw_y(x0 + span, z0); var y01: float = sample_dem_raw_y(x0, z0 + span); var y11: float = sample_dem_raw_y(x0 + span, z0 + span)
	return maxf(absf(sample_dem_raw_y(mx, mz) - 0.25 * (y00 + y10 + y01 + y11)), maxf(maxf(absf(sample_dem_raw_y(mx, z0) - 0.5 * (y00 + y10)), absf(sample_dem_raw_y(mx, z0 + span) - 0.5 * (y01 + y11))), maxf(absf(sample_dem_raw_y(x0, mz) - 0.5 * (y00 + y01)), absf(sample_dem_raw_y(x0 + span, mz) - 0.5 * (y10 + y11))))) > 2.0
func _far_rect_hits_riv(qr: Rect2) -> bool:
	for rp: Dictionary in _river_polys:
		if qr.intersects(rp["rect"] as Rect2, true): return true
	return false
func _far_pt_in_riv(pt: Vector2, pad: float) -> bool:
	for rp: Dictionary in _river_polys:
		if (rp["rect"] as Rect2).has_point(pt):
			var poly: PackedVector2Array = rp["poly"] as PackedVector2Array
			if Geometry2D.is_point_in_polygon(pt, poly) or (pad > 0.0 and _dist_to_poly_edges(pt, poly) <= pad): return true
	return false
func _emit_far_cell(far_tiles: Dictionary, v00: Array, v10: Array, v01: Array, v11: Array, cg: Color, cu: Color, depth: int, lock_mask: int = 0) -> int:
	var p00: Vector3 = v00[0] as Vector3; var p10: Vector3 = v10[0] as Vector3; var p01: Vector3 = v01[0] as Vector3; var p11: Vector3 = v11[0] as Vector3; var d00: float = float(v00[2]); var d10: float = float(v10[2]); var d01: float = float(v01[2]); var d11: float = float(v11[2]); var span: float = absf(p10.x - p00.x); var qx: float = 0.5 * (p00.x + p10.x); var qz: float = 0.5 * (p00.z + p01.z)
	if not _inside_sector_clip(qx, qz, maxf(80.0, span * 0.6)): return 0
	var min_d: float = minf(minf(d00, d10), minf(d01, d11)); var max_d: float = maxf(maxf(d00, d10), maxf(d01, d11)); var qr: Rect2 = Rect2(p00.x, p00.z, span, span); var hit_up: bool = _Underpass.rect_hits_trough(_up_troughs, qr, 24.0); var hit_r: bool = _far_rect_hits_riv(qr); var near_z: bool = (min_d < NEAR_CORRIDOR_MAX_M + span * 1.15)
	if not hit_up and not hit_r and max_d < FAR_CORE_SKIP_M: return 0
	if depth < 3 and _far_wants_split(p00.x, p00.z, span):
		var lt: bool = (lock_mask & 1) != 0 or not _far_wants_split(p00.x, p00.z - span, span); var lb: bool = (lock_mask & 2) != 0 or not _far_wants_split(p00.x, p00.z + span, span); var ll: bool = (lock_mask & 4) != 0 or not _far_wants_split(p00.x - span, p00.z, span); var lr: bool = (lock_mask & 8) != 0 or not _far_wants_split(p00.x + span, p00.z, span)
		var vm: Array = _eval_far_skirt_vertex(qx, qz, cg, cu); var vt: Array = _lerp_far_v(v00, v10) if lt else _eval_far_skirt_vertex(qx, p00.z, cg, cu); var vb: Array = _lerp_far_v(v01, v11) if lb else _eval_far_skirt_vertex(qx, p01.z, cg, cu); var vl: Array = _lerp_far_v(v00, v01) if ll else _eval_far_skirt_vertex(p00.x, qz, cg, cu); var vr: Array = _lerp_far_v(v10, v11) if lr else _eval_far_skirt_vertex(p10.x, qz, cg, cu)
		var mt: int = 1 if lt else 0; var mb: int = 2 if lb else 0; var ml: int = 4 if ll else 0; var mr: int = 8 if lr else 0; return _emit_far_cell(far_tiles, v00, vt, vl, vm, cg, cu, depth + 1, mt | ml) + _emit_far_cell(far_tiles, vt, v10, vm, vr, cg, cu, depth + 1, mt | mr) + _emit_far_cell(far_tiles, vl, vm, v01, vb, cg, cu, depth + 1, mb | ml) + _emit_far_cell(far_tiles, vm, vr, vb, v11, cg, cu, depth + 1, mb | mr)
	if near_z or hit_up or hit_r:
		var dm_c: float = float(_eval_far_skirt_vertex(qx, qz, cg, cu)[2]); var d_min5: float = minf(min_d, dm_c)
		if d_min5 < FAR_CORE_SKIP_M or maxf(max_d, dm_c) < NEAR_CORRIDOR_MAX_M - 35.0: return 0
		if hit_up or hit_r:
			var near_riv: bool = (d_min5 <= NEAR_CORRIDOR_MAX_M + 30.0); var all_in_riv: bool = hit_r
			for pt2: Vector2 in [Vector2(p00.x, p00.z), Vector2(p10.x, p10.z), Vector2(p01.x, p01.z), Vector2(p11.x, p11.z), Vector2(qx, qz), Vector2(qx, p00.z), Vector2(qx, p01.z), Vector2(p00.x, qz), Vector2(p10.x, qz)]:
				if (hit_up and _Underpass.pt_in_padded_trough(_up_troughs, pt2, 24.0)) or (hit_r and near_riv and _far_pt_in_riv(pt2, 16.0)): return 0
				if all_in_riv and not _far_pt_in_riv(pt2, 0.0): all_in_riv = false
			if all_in_riv: return 0
	return _emit_far_quad(_get_tile_st(far_tiles, Vector2i(int(floor(qx / FAR_SKIRT_TILE_M)), int(floor(qz / FAR_SKIRT_TILE_M)))), p00, p01, p11, p10, v00[1] as Color, v01[1] as Color, v11[1] as Color, v10[1] as Color)
func _build_far_vista_skirt(parent: Node3D, bounds: Dictionary, mat_t4l: Material, stats: Dictionary) -> int:
	var x0: float = floor((float(bounds["x_min"]) - FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M; var x1: float = ceil((float(bounds["x_max"]) + FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M; var z0: float = floor((float(bounds["z_min"]) - FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M; var z1: float = ceil((float(bounds["z_max"]) + FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M; var cn: int = maxi(2, int(round((x1 - x0) / FAR_SKIRT_STEP_M)) + 1); var rn: int = maxi(2, int(round((z1 - z0) / FAR_SKIRT_STEP_M)) + 1); var pts: PackedVector3Array = PackedVector3Array(); var cols: PackedColorArray = PackedColorArray(); var d_arr: PackedFloat32Array = PackedFloat32Array(); pts.resize(cn * rn); cols.resize(cn * rn); d_arr.resize(cn * rn); var c_grass: Color = Color(0.05, 0.90, 0.03, 0.02); var c_urban: Color = Color(0.05, 0.14, 0.03, 0.78)
	for iz: int in range(rn):
		for ix: int in range(cn): var idx: int = iz * cn + ix; var v: Array = _eval_far_skirt_vertex(x0 + float(ix) * FAR_SKIRT_STEP_M, z0 + float(iz) * FAR_SKIRT_STEP_M, c_grass, c_urban); pts[idx] = v[0] as Vector3; cols[idx] = v[1] as Color; d_arr[idx] = float(v[2])
	var far_tiles: Dictionary = {}; var tris: int = 0
	for iz: int in range(rn - 1):
		for ix: int in range(cn - 1): var i00: int = iz * cn + ix; var i10: int = i00 + 1; var i01: int = i00 + cn; var i11: int = i01 + 1; tris += _emit_far_cell(far_tiles, [pts[i00], cols[i00], d_arr[i00]], [pts[i10], cols[i10], d_arr[i10]], [pts[i01], cols[i01], d_arr[i01]], [pts[i11], cols[i11], d_arr[i11]], c_grass, c_urban, 0)
	var fkeys: Array = far_tiles.keys(); fkeys.sort()
	for fi: int in range(fkeys.size()):
		var fmi: MeshInstance3D = _Mesher.commit_mesh_instance(far_tiles[fkeys[fi]] as SurfaceTool, mat_t4l, "terrain_4l", "DemFarVistaSkirt_c%d" % fi, parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)
		if fmi != null: fmi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
	return tris
static func _emit_far_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, ca: Color, cb: Color, cc: Color, cd: Color) -> int: _Mesher.add_quad_oriented(st, a, b, c, d, Vector2(a.x * 0.02, a.z * 0.02), Vector2(b.x * 0.02, b.z * 0.02), Vector2(c.x * 0.02, c.z * 0.02), Vector2(d.x * 0.02, d.z * 0.02), ca, cb, cc, cd, Vector3.UP); return 2
func _build_non_bridge_grid(rg: _RoadGraph, edges: Array[Dictionary]) -> void:
	_gnd_pos = PackedVector3Array(); _gnd_p1 = PackedVector3Array(); _gnd_hw = PackedFloat32Array(); _gnd_ry = PackedFloat32Array(); _gnd_eidx = PackedInt32Array(); _gnd_elev = PackedByteArray(); _gnd_eid_names = PackedStringArray(); _gnd_grid.clear()
	for ed: Dictionary in edges:
		if bool(ed.get("bridge", false)): continue
		var eid: String = str(ed["id"]); var lm: float = float(ed.get("length_m", 0.0))
		if lm <= 0.05: continue
		var eidx: int = _gnd_eid_names.size(); _gnd_eid_names.append(eid); var pbit: int = 4 if (str(ed.get("profile", "")).strip_edges().to_lower() == "pass_2lane") else 0; var prev_p: Vector3 = Vector3.ZERO; var prev_hw: float = 4.0; var prev_ry: float = 0.0; var prev_el: int = 0; var has_p: bool = false; var s: float = 0.0
		while s <= lm + 0.05:
			var sc: float = minf(s, lm); var smp: Dictionary = rg.sample_edge_frame(eid, sc); var p: Vector3 = smp["pos"] as Vector3; var hw: float = float(smp["width_m"]) * 0.5; var ry_s: float = (smp["right"] as Vector3).y
			var dy_r: float = p.y - sample_dem_raw_y(p.x, p.z); var el: int = 2 if _Underpass.is_sunken_sample(_up_troughs, eid, sc, p.y) else (1 if dy_r > ELEV_APPROACH_THRESH_M else 0); var oq: Dictionary = rg.query_nearest_drivable_surface(Vector2(p.x, p.z), eid) if (el == 0 and dy_r > 0.45) else {}
			if bool(oq.get("found", false)) and not bool(oq.get("bridge", false)) and float(oq.get("dist_m", INF)) <= hw + float(oq.get("half_w", 0.0)) + 6.0 and p.y - float(oq.get("road_y", p.y)) > 0.45: el = 1
			if has_p: _append_gnd_seg(prev_p, p, 0.5 * (prev_hw + hw), 0.5 * (prev_ry + ry_s), eidx, (2 if (prev_el == 2 or el == 2) else (1 if (prev_el != 0 and el != 0) else 0)) | pbit)
			prev_p = p; prev_hw = hw; prev_ry = ry_s; prev_el = el; has_p = true
			if s >= lm: break
			s = minf(s + 5.0, lm)
func _append_gnd_seg(p0: Vector3, p1: Vector3, hw: float, ry_s: float, eidx: int, elev: int) -> void: var idx: int = _gnd_pos.size(); _gnd_pos.append(p0); _gnd_p1.append(p1); _gnd_hw.append(hw); _gnd_ry.append(ry_s); _gnd_eidx.append(eidx); _gnd_elev.append(elev); _grid_put(_gnd_grid, 0.5 * (p0.x + p1.x), 0.5 * (p0.z + p1.z), GND_CELL_M, idx)
func _blend_ground_roads(pt: Vector2, y: float) -> float:
	if _gnd_pos.is_empty(): return y
	var cx: int = int(floor(pt.x / GND_CELL_M)); var cz: int = int(floor(pt.y / GND_CELL_M)); var seen_e: PackedInt32Array = PackedInt32Array(); var seen_d: PackedFloat32Array = PackedFloat32Array(); var seen_y: PackedFloat32Array = PackedFloat32Array(); var seen_hw: PackedFloat32Array = PackedFloat32Array(); var seen_el: PackedByteArray = PackedByteArray()
	for d: int in range(9):
		var cell: Vector2i = Vector2i(cx + (d % 3) - 1, cz + int(d / 3) - 1)
		if not _gnd_grid.has(cell): continue
		for idx: int in (_gnd_grid[cell] as PackedInt32Array):
			var hw: float = _gnd_hw[idx]; var ry_s: float = _gnd_ry[idx]; var raw_el: int = _gnd_elev[idx]; var is_pass: bool = (raw_el & 4) != 0; var hw_eff: float = hw + (2.4 if (is_pass or absf(ry_s) > 0.004) else 0.0); var max_r: float = hw_eff + ROAD_STAMP_MARGIN_M + ROAD_STAMP_TAPER_M; var p0: Vector3 = _gnd_pos[idx]; var p1: Vector3 = _gnd_p1[idx]; var proj: Vector3 = _project_seg_xz(pt, p0, p1)
			if proj.x > max_r * max_r: continue
			var dm: float = sqrt(proj.x); var py_eff: float = proj.y - (0.30 if (is_pass and dm >= hw - 1.2) else 0.0)
			if absf(ry_s) > 0.004: var abx: float = p1.x - p0.x; var abz: float = p1.z - p0.z; var lat_s: float = ((pt.x - p0.x) * (-abz) + (pt.y - p0.z) * abx) / maxf(sqrt(abx * abx + abz * abz), 1e-4); py_eff += clampf(lat_s, -(hw + 2.0), hw + 2.0) * ry_s - (0.28 if (not is_pass and absf(lat_s) >= hw - 1.2) else 0.0)
			var eidx: int = _gnd_eidx[idx]; var fk: int = seen_e.find(eidx)
			if fk >= 0:
				if dm < seen_d[fk]: seen_d[fk] = dm; seen_y[fk] = py_eff; seen_hw[fk] = hw_eff; seen_el[fk] = raw_el
			else: seen_e.append(eidx); seen_d.append(dm); seen_y.append(py_eff); seen_hw.append(hw_eff); seen_el.append(raw_el)
	if seen_e.is_empty(): return y
	var in_riv: bool = _is_inside_river(pt.x, pt.y); var w_sum: float = 0.0; var ty_sum: float = 0.0; var max_a: float = 0.0; var min_ceil: float = INF
	for k: int in range(seen_e.size()):
		var dm: float = seen_d[k]; var hw: float = seen_hw[k]; var el_k: int = seen_el[k]
		if in_riv and dm > hw + 1.5: continue
		if (el_k & 3) != 2 and dm <= hw + 4.5: min_ceil = minf(min_ceil, seen_y[k] - (0.30 if (el_k & 4) != 0 else 0.14))
		if (el_k & 3) != 0: continue
		var cr: float = hw + ROAD_STAMP_MARGIN_M; var alpha: float = 1.0 if dm <= cr else (1.0 - _smoothstep(cr, cr + ROAD_STAMP_TAPER_M, dm))
		if alpha <= 0.0: continue
		var dw: float = maxf(0.0, dm - hw) + 0.6; var w: float = alpha / (dw * dw); w_sum += w; ty_sum += w * (seen_y[k] - ROAD_STAMP_DROP_M); max_a = maxf(max_a, alpha)
	var out_y: float = lerpf(y, ty_sum / w_sum, max_a) if (w_sum > 1e-6 and max_a > 0.0) else y
	return minf(out_y, min_ceil) if is_finite(min_ceil) else out_y
func _is_near_ground_road(pt: Vector2, pad_m: float) -> bool:
	var cx: int = int(floor(pt.x / GND_CELL_M)); var cz: int = int(floor(pt.y / GND_CELL_M))
	for d: int in range(9):
		var cell: Vector2i = Vector2i(cx + (d % 3) - 1, cz + int(d / 3) - 1)
		if not _gnd_grid.has(cell): continue
		for idx: int in (_gnd_grid[cell] as PackedInt32Array):
			if (_gnd_elev[idx] & 3) != 0: continue
			var lim: float = maxf(0.1, _gnd_hw[idx] + pad_m)
			if _project_seg_xz(pt, _gnd_pos[idx], _gnd_p1[idx]).x <= lim * lim: return true
	return false
func _single_ground_road_id(rg: _RoadGraph, pt: Vector2) -> int:
	var cx: int = int(floor(pt.x / GND_CELL_M)); var cz: int = int(floor(pt.y / GND_CELL_M)); var hit_e: int = -1
	for d: int in range(9):
		var cell: Vector2i = Vector2i(cx + (d % 3) - 1, cz + int(d / 3) - 1)
		if not _gnd_grid.has(cell): continue
		for idx: int in (_gnd_grid[cell] as PackedInt32Array):
			if (_gnd_elev[idx] & 3) != 0: continue
			var in_lim: float = _gnd_hw[idx] - ROAD_VIS_SKIP_INSET_M
			if in_lim > 0.2 and _project_seg_xz(pt, _gnd_pos[idx], _gnd_p1[idx]).x <= in_lim * in_lim:
				var eidx: int = _gnd_eidx[idx]
				if hit_e < 0: hit_e = eidx
				elif hit_e != eidx: return -1
	if hit_e < 0: return -1
	var oth: Dictionary = rg.query_nearest_drivable_surface(pt, _gnd_eid_names[hit_e])
	return -1 if (bool(oth.get("found", false)) and float(oth["dist_m"]) <= float(oth["half_w"]) + 4.0) else hit_e
func _parse_flat_lot_pads(sector_data: Dictionary) -> void:
	_flat_lot_pads.clear(); var raw_lots: Variant = sector_data.get("paved_lots", [])
	if not (raw_lots is Array): return
	for lv: Variant in (raw_lots as Array):
		if not (lv is Dictionary): continue
		var d: Dictionary = lv as Dictionary
		if not (bool(d.get("flat_terrace", false)) or str(d.get("kind", "")).strip_edges().to_lower() == "port_quay"): continue
		var poly: PackedVector2Array = _parse_poly_2d(d.get("points_xz", d.get("polygon_xz", d.get("pts", []))))
		if poly.size() < 3: continue
		var fb_y: float = -INF
		if not d.has("y"):
			for p2: Vector2 in poly: fb_y = maxf(fb_y, sample_dem_raw_y(p2.x, p2.y))
		_flat_lot_pads.append({"poly": poly, "rect": _poly_rect(poly, FLAT_PAD_RECT_GROW_M), "top_y": float(d["y"]) if d.has("y") else ((fb_y if is_finite(fb_y) else 0.0) + 0.08), "taper_m": FLAT_PAD_TAPER_M})
func _apply_flat_lot_pads(x: float, z: float, y: float) -> float:
	if _flat_lot_pads.is_empty(): return y
	var pt: Vector2 = Vector2(x, z); var in_riv: bool = _is_inside_river(x, z); var w_sum: float = 0.0; var ty_sum: float = 0.0; var max_a: float = 0.0
	for pd: Dictionary in _flat_lot_pads:
		if not (pd["rect"] as Rect2).has_point(pt): continue
		var poly: PackedVector2Array = pd["poly"]; var tgt_y: float = float(pd["top_y"]) - FLAT_PAD_DROP_M
		if Geometry2D.is_point_in_polygon(pt, poly): w_sum += 2.7778; ty_sum += 2.7778 * tgt_y; max_a = 1.0
		elif not in_riv:
			var tap: float = float(pd["taper_m"]); var ed: float = _dist_to_poly_edges(pt, poly)
			if ed < tap: var a: float = 1.0 - _smoothstep(0.0, tap, ed); var dw: float = ed + 0.6; var w: float = a / (dw * dw); w_sum += w; ty_sum += w * tgt_y; max_a = maxf(max_a, a)
	return lerpf(y, ty_sum / w_sum, max_a) if (w_sum > 1e-6 and max_a > 0.0) else y
func _parse_scenic_roads(sector_data: Dictionary) -> void:
	_scenic_pos = PackedVector3Array(); _scenic_p1 = PackedVector3Array(); _scenic_hw = PackedFloat32Array(); _scenic_grid.clear(); var raw_roads: Variant = sector_data.get("scenic_roads", [])
	if not (raw_roads is Array): return
	for rv: Variant in (raw_roads as Array):
		if not (rv is Dictionary): continue
		var d: Dictionary = rv as Dictionary; var kind: String = str(d.get("kind", "collector_asphalt")).strip_edges().to_lower(); var hw: float = clampf(float(d.get("width_m", 5.0 if kind == "alley_concrete" else (15.0 if kind == "arterial_4lane" else 9.0))), 2.5, 28.0) * 0.5 + SCENIC_MARGIN_M; var raw_pts: Variant = d.get("points_xyz", d.get("points_xz", d.get("pts", [])))
		if not (raw_pts is Array) or (raw_pts as Array).size() < 2: continue
		var pts3: PackedVector3Array = PackedVector3Array()
		for pv: Variant in (raw_pts as Array):
			if not (pv is Array) or (pv as Array).size() < 2: continue
			var a: Array = pv as Array; var has_y: bool = (a.size() >= 3); var px: float = float(a[0]); var pz: float = float(a[2]) if has_y else float(a[1])
			if _is_inside_river(px, pz): continue
			var py: float = float(a[1]) if has_y else sample_base_terrain_y(px, pz)
			if has_y or py > get_water_y_at(px, pz) + 0.15: pts3.append(Vector3(px, py, pz))
		for i: int in range(pts3.size() - 1):
			var a3: Vector3 = pts3[i]; var b3: Vector3 = pts3[i + 1]; var slen: float = a3.distance_to(b3)
			if slen < 0.1: continue
			var n_sub: int = maxi(1, int(ceil(slen / SCENIC_STEP_M)))
			for k: int in range(n_sub): var sp0: Vector3 = a3.lerp(b3, float(k) / float(n_sub)); var sp1: Vector3 = a3.lerp(b3, float(k + 1) / float(n_sub)); var idx: int = _scenic_pos.size(); _scenic_pos.append(sp0); _scenic_p1.append(sp1); _scenic_hw.append(hw); _grid_put(_scenic_grid, 0.5 * (sp0.x + sp1.x), 0.5 * (sp0.z + sp1.z), GND_CELL_M, idx)
func _blend_scenic_roads(pt: Vector2, y: float) -> float:
	if _scenic_pos.is_empty() or _is_inside_river(pt.x, pt.y): return y
	var cx: int = int(floor(pt.x / GND_CELL_M)); var cz: int = int(floor(pt.y / GND_CELL_M)); var w_sum: float = 0.0; var ty_sum: float = 0.0; var max_a: float = 0.0
	for d: int in range(9):
		var cell: Vector2i = Vector2i(cx + (d % 3) - 1, cz + int(d / 3) - 1)
		if not _scenic_grid.has(cell): continue
		for idx: int in (_scenic_grid[cell] as PackedInt32Array):
			var hw: float = _scenic_hw[idx]; var max_r: float = hw + SCENIC_TAPER_M; var proj: Vector3 = _project_seg_xz(pt, _scenic_pos[idx], _scenic_p1[idx])
			if proj.x > max_r * max_r: continue
			var dm: float = sqrt(proj.x); var alpha: float = 1.0 if dm <= hw else (1.0 - _smoothstep(hw, max_r, dm))
			if alpha <= 0.0: continue
			var dw: float = maxf(0.0, dm - hw) + 0.6; var w: float = alpha / (dw * dw); w_sum += w; ty_sum += w * (proj.y - SCENIC_DROP_M); max_a = maxf(max_a, alpha)
	return lerpf(y, ty_sum / w_sum, max_a) if (w_sum > 1e-6 and max_a > 0.0) else y
func _parse_apron_pads(sector_data: Dictionary) -> void:
	_apron_pads.clear(); var raw_ap: Variant = sector_data.get("junction_aprons", [])
	if raw_ap is Array:
		for av: Variant in (raw_ap as Array):
			if not (av is Dictionary): continue
			var raw_pts: Variant = (av as Dictionary).get("polygon_xyz", (av as Dictionary).get("polygon", []))
			if not (raw_pts is Array) or (raw_pts as Array).size() < 3: continue
			var poly2: PackedVector2Array = PackedVector2Array(); var ys: PackedFloat32Array = PackedFloat32Array()
			for pv: Variant in (raw_pts as Array):
				if pv is Array and (pv as Array).size() >= 3: var a: Array = pv as Array; poly2.append(Vector2(float(a[0]), float(a[2]))); ys.append(float(a[1]))
			if poly2.size() >= 3: _apron_pads.append({"poly": poly2, "ys": ys, "rect": _poly_rect(poly2, 6.5)})
func _apply_apron_pads(pt: Vector2, y: float) -> float:
	if _apron_pads.is_empty(): return y
	var out_y: float = y
	for ap: Dictionary in _apron_pads:
		if not (ap["rect"] as Rect2).has_point(pt): continue
		var poly: PackedVector2Array = ap["poly"]; var ys: PackedFloat32Array = ap["ys"]; var n: int = poly.size(); var best_sq: float = INF; var best_y: float = y
		for i: int in range(n):
			var j: int = (i + 1) % n; var a: Vector2 = poly[i]; var ab: Vector2 = poly[j] - a; var ab2: float = ab.length_squared()
			var t: float = clampf((pt - a).dot(ab) / ab2, 0.0, 1.0) if ab2 > 1e-6 else 0.0; var d_sq: float = pt.distance_squared_to(a + ab * t)
			if d_sq < best_sq: best_sq = d_sq; best_y = lerpf(ys[i], ys[j], t)
		if Geometry2D.is_point_in_polygon(pt, poly): out_y = minf(out_y, best_y - 0.14)
		elif best_sq < 36.0: out_y = minf(out_y, lerpf(best_y - 0.12, out_y, _smoothstep(0.0, 6.0, sqrt(best_sq))))
	return out_y
func _build_coarse_road_grid(edges: Array[Dictionary]) -> void:
	_coarse_xz = PackedVector2Array(); _coarse_hw = PackedFloat32Array(); _coarse_y = PackedFloat32Array(); _coarse_grid.clear()
	for ed: Dictionary in edges:
		var lpos: PackedVector3Array = ed["lut_pos"] as PackedVector3Array; var hw: float = float(ed.get("width_m", 16.0)) * 0.5; var last_p: Vector2 = Vector2(INF, INF)
		for i: int in range(lpos.size()):
			var p: Vector3 = lpos[i]; var p2: Vector2 = Vector2(p.x, p.z)
			if i != 0 and i != lpos.size() - 1 and last_p.distance_squared_to(p2) < 225.0: continue
			last_p = p2; var idx: int = _coarse_xz.size(); _coarse_xz.append(p2); _coarse_hw.append(hw); _coarse_y.append(p.y); _grid_put(_coarse_grid, p2.x, p2.y, COARSE_CELL_M, idx)
func _query_coarse_road(pt: Vector2) -> Dictionary:
	if _coarse_xz.is_empty(): return {"found": false, "dist": INF, "hw": 8.0, "y": 0.0}
	var cx: int = int(floor(pt.x / COARSE_CELL_M)); var cz: int = int(floor(pt.y / COARSE_CELL_M)); var best_sq: float = INF; var best_i: int = -1
	for d: int in range(9):
		var cell: Vector2i = Vector2i(cx + (d % 3) - 1, cz + int(d / 3) - 1)
		if not _coarse_grid.has(cell): continue
		for idx: int in (_coarse_grid[cell] as PackedInt32Array):
			var d_sq: float = pt.distance_squared_to(_coarse_xz[idx])
			if d_sq < best_sq: best_sq = d_sq; best_i = idx
	return {"found": false, "dist": INF, "hw": 8.0, "y": 0.0} if best_i < 0 else {"found": true, "dist": sqrt(best_sq), "hw": _coarse_hw[best_i], "y": _coarse_y[best_i]}
func _parse_hero_pads(sector_data: Dictionary) -> void:
	_hero_pads.clear(); var raw_heroes: Variant = sector_data.get("hero_placements", sector_data.get("hero_pois", []))
	if not (raw_heroes is Array): return
	for hv: Variant in (raw_heroes as Array):
		if not (hv is Dictionary): continue
		var hd: Dictionary = hv as Dictionary; var kind: String = str(hd.get("asset_type", hd.get("asset", hd.get("id", "")))).to_lower(); var rad: float = float(hd.get("pad_radius_m", 0.0))
		if not hd.has("pad_radius_m"):
			for rule: Variant in _Catalog.get_hero_pad_rules():
				if kind.contains(str((rule as Array)[0])): rad = float((rule as Array)[1]); break
		if rad <= 1.0: continue
		var rp: Variant = hd.get("pos", null)
		if rp is Array and (rp as Array).size() >= 3:
			var a: Array = rp as Array; _hero_pads.append({"xz": Vector2(float(a[0]), float(a[2])), "pad_y": float(a[1]) - HERO_PAD_DROP_M, "r": rad})
		elif hd.has("x") and hd.has("z"):
			_hero_pads.append({"xz": Vector2(float(hd["x"]), float(hd["z"])), "pad_y": (float(hd["y"]) if hd.has("y") else sample_dem_raw_y(float(hd["x"]), float(hd["z"]))) - HERO_PAD_DROP_M, "r": rad})
func _apply_hero_pads(x: float, z: float, y: float) -> float:
	if _hero_pads.is_empty() or _is_inside_river(x, z): return y
	var pt: Vector2 = Vector2(x, z); var out_y: float = y
	for pd: Dictionary in _hero_pads:
		var d: float = pt.distance_to(pd["xz"] as Vector2); var rad: float = float(pd["r"]); var py: float = float(pd["pad_y"])
		if d <= rad: out_y = py
		elif d <= rad + HERO_PAD_TAPER_M: out_y = lerpf(py, out_y, _smoothstep(rad, rad + HERO_PAD_TAPER_M, d))
	return out_y
func _parse_dem_heightfield(sector_data: Dictionary) -> void:
	var raw_dem: Variant = sector_data.get("dem_heightfield", sector_data.get("dem_grid", null))
	if not (raw_dem is Dictionary): return
	var dem: Dictionary = raw_dem as Dictionary; var bbox: Dictionary = sector_data.get("bbox_metric_xz", dem.get("bbox_xz", {})) as Dictionary; _nx = int(dem.get("nx", dem.get("cols", 0))); _nz = int(dem.get("nz", dem.get("rows", 0)))
	_x_min = float(dem.get("x_min", dem.get("origin_x", bbox.get("x_min", -1000.0)))); _z_min = float(dem.get("z_min", dem.get("origin_z", bbox.get("z_min", -3000.0)))); var cm: float = maxf(float(dem.get("cell_size_m", dem.get("step_m", 0.0))), 1.0)
	_x_max = float(dem.get("x_max", bbox.get("x_max", _x_min + maxf(1.0, float(_nx - 1)) * cm))); _z_max = float(dem.get("z_max", bbox.get("z_max", _z_min + maxf(1.0, float(_nz - 1)) * cm)))
	var raw_rows: Variant = dem.get("rows_s_to_n", dem.get("heights", dem.get("rows", null))); _rows_s_to_n = dem.has("rows_s_to_n") or str(dem.get("row_order", "")).to_lower() == "s_to_n"
	if not (raw_rows is Array) or (raw_rows as Array).is_empty(): return
	var arr: Array = raw_rows as Array
	if arr[0] is Array:
		_nz = arr.size(); _nx = (arr[0] as Array).size(); _heights.resize(_nx * _nz)
		for iz: int in range(_nz):
			for ix: int in range(mini(_nx, (arr[iz] as Array).size())): _heights[iz * _nx + ix] = float((arr[iz] as Array)[ix])
	elif _nx >= 2 and _nz >= 2 and arr.size() >= _nx * _nz:
		_heights.resize(_nx * _nz)
		for i: int in range(_nx * _nz): _heights[i] = float(arr[i])
	_has_dem = (_nx >= 2 and _nz >= 2 and _heights.size() == _nx * _nz)
func _parse_river_polygons(sector_data: Dictionary) -> void:
	_river_polys.clear(); _water_y_m = float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M)); var raw_list: Variant = sector_data.get("river_polygons", sector_data.get("water_features", []))
	if raw_list is Array:
		for pv: Variant in (raw_list as Array):
			if not (pv is Dictionary): continue
			var pd: Dictionary = pv as Dictionary; var poly: PackedVector2Array = _parse_poly_2d(pd.get("points_xz", pd.get("polygon_xz", pd.get("xz", []))))
			if poly.size() >= 3: _water_y_m = float(pd.get("water_y_m", pd.get("water_y", _water_y_m))); _river_polys.append({"poly": poly, "rect": _poly_rect(poly, RIVER_SPLAT_BAND_M), "water_y": _water_y_m})
func _is_inside_river(x: float, z: float) -> bool: return _far_pt_in_riv(Vector2(x, z), 0.0)
func _is_near_river_bank(x: float, z: float) -> bool: return _far_pt_in_riv(Vector2(x, z), RIVER_SPLAT_BAND_M)
func _apply_river_carve(x: float, z: float, y: float) -> float:
	var pt: Vector2 = Vector2(x, z); var out_y: float = y
	for rp: Dictionary in _river_polys:
		if not (rp["rect"] as Rect2).has_point(pt): continue
		var poly: PackedVector2Array = rp["poly"]; var wy: float = float(rp["water_y"])
		if Geometry2D.is_point_in_polygon(pt, poly): out_y = minf(out_y, wy - RIVER_BED_DEPTH_M)
		else:
			var ed: float = _dist_to_poly_edges(pt, poly)
			if ed < RIVER_BANK_TAPER_M: out_y = minf(out_y, lerpf(wy - 0.65, y, _smoothstep(0.0, RIVER_BANK_TAPER_M, ed)))
	return out_y
func _parse_landuse_zones(sector_data: Dictionary) -> void:
	_landuse_polys.clear(); var raw_lu: Variant = sector_data.get("landuse_zones", [])
	if raw_lu is Array:
		for lv: Variant in (raw_lu as Array):
			if not (lv is Dictionary): continue
			var ld: Dictionary = lv as Dictionary; var grp: String = str(ld.get("group", ld.get("kind", ""))).strip_edges().to_lower()
			if grp in ["urban", "industrial", "green", "laterite_dirt", "dry_meadow", "gravel_yard"]:
				var poly: PackedVector2Array = _parse_poly_2d(ld.get("polygon_xz", ld.get("points_xz", ld.get("xz", []))))
				if poly.size() >= 3: var rect: Rect2 = _poly_rect(poly); _landuse_polys.append({"group": grp, "poly": poly, "rect": rect, "area": rect.get_area()})
	if _landuse_polys.size() > 1: _landuse_polys.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["area"]) < float(b["area"]))
func _query_landuse_group(x: float, z: float) -> String:
	var pt: Vector2 = Vector2(x, z)
	for lp: Dictionary in _landuse_polys:
		if (lp["rect"] as Rect2).has_point(pt) and Geometry2D.is_point_in_polygon(pt, lp["poly"] as PackedVector2Array): return str(lp["group"])
	return ""
static func _grid_put(grid: Dictionary, x: float, z: float, cell_m: float, idx: int) -> void: var cell: Vector2i = Vector2i(int(floor(x / cell_m)), int(floor(z / cell_m))); var bk: PackedInt32Array = grid.get(cell, PackedInt32Array()); bk.append(idx); grid[cell] = bk
static func _poly_rect(poly: PackedVector2Array, grow_m: float = 0.0) -> Rect2:
	var rmin: Vector2 = Vector2(INF, INF); var rmax: Vector2 = Vector2(-INF, -INF)
	for p2: Vector2 in poly: rmin = Vector2(minf(rmin.x, p2.x), minf(rmin.y, p2.y)); rmax = Vector2(maxf(rmax.x, p2.x), maxf(rmax.y, p2.y))
	var r: Rect2 = Rect2(rmin, rmax - rmin); return r.grow(grow_m) if grow_m > 0.0 else r
static func _project_seg_xz(pt: Vector2, p0: Vector3, p1: Vector3) -> Vector3: var abx: float = p1.x - p0.x; var abz: float = p1.z - p0.z; var ab2: float = abx * abx + abz * abz; var t: float = clampf(((pt.x - p0.x) * abx + (pt.y - p0.z) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-6 else 0.0; var dx: float = pt.x - (p0.x + abx * t); var dz: float = pt.y - (p0.z + abz * t); return Vector3(dx * dx + dz * dz, lerpf(p0.y, p1.y, t), t)
static func _parse_poly_2d(raw: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if raw is Array:
		for pv: Variant in (raw as Array):
			if pv is Array and (pv as Array).size() >= 2: var a: Array = pv as Array; out.append(Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1])))
	return out
static func _get_tile_st(tiles: Dictionary, key: Vector2i) -> SurfaceTool:
	if not tiles.has(key): var nst: SurfaceTool = SurfaceTool.new(); nst.begin(Mesh.PRIMITIVE_TRIANGLES); tiles[key] = nst
	return tiles[key] as SurfaceTool
static func _dist_to_poly_edges(pt: Vector2, poly: PackedVector2Array) -> float:
	var best_sq: float = INF; var n: int = poly.size()
	for i: int in range(n): best_sq = minf(best_sq, pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])))
	return sqrt(best_sq)
static func _compute_edges_xz_bounds(edges: Array[Dictionary]) -> Dictionary:
	var x0: float = INF; var x1: float = -INF; var z0: float = INF; var z1: float = -INF
	for ed: Dictionary in edges:
		for p: Vector3 in (ed["lut_pos"] as PackedVector3Array): x0 = minf(x0, p.x); x1 = maxf(x1, p.x); z0 = minf(z0, p.z); z1 = maxf(z1, p.z)
	return {"x_min": x0, "x_max": x1, "z_min": z0, "z_max": z1} if is_finite(x0) else {"x_min": -200.0, "x_max": 200.0, "z_min": -200.0, "z_max": 200.0}
static func _eval_splat_color(pos: Vector3, d_edge: float, slope_up: float, near_river: bool, landuse_grp: String = "") -> Color:
	var is_urb: bool = (landuse_grp == "urban" or landuse_grp == "industrial") and not near_river; var w_r: float = 0.04; var w_g: float = 0.10; var w_b: float = 0.0; var w_a: float = 0.86
	if not is_urb:
		var wave: float = 0.02 * sin(pos.x * 0.029 + pos.z * 0.023); w_r = 0.06 - wave * 0.4; w_g = 0.90 + wave; w_b = 0.0; w_a = 0.04
		if landuse_grp == "laterite_dirt": w_r = 0.72; w_g = 0.24; w_a = 0.04
		elif landuse_grp == "dry_meadow": w_r = 0.36; w_g = 0.58; w_a = 0.06
		elif landuse_grp == "gravel_yard": w_r = 0.30; w_g = 0.14; w_b = 0.10; w_a = 0.46
		if d_edge < 6.0: var sh_t: float = _smoothstep(6.0, 0.0, d_edge); w_a = lerpf(w_a, 0.65, sh_t); w_g *= (1.0 - 0.68 * sh_t)
	var slope: float = sqrt(maxf(0.0, 1.0 - clampf(slope_up, 0.0, 1.0) * clampf(slope_up, 0.0, 1.0))); var rk_g: bool = (landuse_grp == "green"); var rk_s0: float = 0.58 if rk_g else 0.35
	if slope > rk_s0: var rk_t: float = clampf((slope - rk_s0) / 0.35, 0.0, 1.0); w_b = lerpf(w_b, 0.32 if rk_g else 0.62, rk_t); w_r = lerpf(w_r, 0.20 if rk_g else 0.28, rk_t); w_g *= (1.0 - (0.42 if rk_g else 0.82) * rk_t); w_a *= (1.0 - 0.72 * rk_t)
	if near_river: w_r = maxf(w_r, 0.56); w_g *= 0.44
	var s: float = maxf(w_r + w_g + w_b + w_a, 0.001); return Color(w_r / s, w_g / s, w_b / s, w_a / s)
static func _smoothstep(e0: float, e1: float, x: float) -> float: var t: float = clampf((x - e0) / maxf(e1 - e0, 1e-6), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)
