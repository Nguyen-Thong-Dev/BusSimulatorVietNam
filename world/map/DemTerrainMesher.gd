extends RefCounted

# 2-Tier Real-DEM Terrain Mesher for Map Engine v2 (v0.2.2 — ADR-0008).
# Tier 1 (Near Terrain 0..200 m, 16 m grid, 550 m spatial chunks): Exact road-shoulder
# stitch + hero pad flattening + stacked bridge/under-bridge non-bridge road clamping &
# opaque-road quad skipping, river carving below (water_y - 2.4 m), lush tropical 4-layer
# splat (vn_terrain_splat_4l.gdshader), and ConcavePolygonShape3D collision (<= 135 m).
# Tier 2 (Far Vista Skirt +/-2,300 m): 160 m DEM skirt with 4x4 (40 m) river-quad
# subdivision so curved river channels stay deeply carved with 0 bridging dirt tris.

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")

const NEAR_CORRIDOR_MAX_M: float = 200.0; const NEAR_GRID_STEP_M: float = 16.0; const NEAR_CHUNK_TILE_M: float = 550.0
const COLLISION_MAX_DIST_M: float = 135.0; const SHOULDER_TAPER_M: float = 18.0
const SHOULDER_RINGS: Array = [0.0, 2.5, 7.5, 13.5, 18.0]
const ROAD_CLAMP_MARGIN_M: float = 8.0; const ROAD_CLAMP_TAPER_M: float = 22.0; const ROAD_CLAMP_DROP_M: float = 0.24
const RAMP_SUPPRESS_DIST_M: float = 16.0; const HERO_PAD_RULES: Array = _Catalog.HERO_PAD_RULES
const HERO_PAD_DROP_M: float = 0.14; const HERO_PAD_TAPER_M: float = 22.0
const RIVER_BED_DEPTH_M: float = 2.4; const RIVER_BANK_TAPER_M: float = 16.0; const RIVER_SPLAT_BAND_M: float = 28.0
const FAR_SKIRT_MARGIN_M: float = 2300.0; const FAR_SKIRT_STEP_M: float = 160.0; const FAR_CORE_SKIP_M: float = 105.0
const FAR_SKIRT_TILE_M: float = 1200.0; const COARSE_CELL_M: float = 540.0; const GND_CELL_M: float = 48.0; const DEFAULT_WATER_Y_M: float = 1.8

var _nx: int = 0; var _nz: int = 0; var _rows_s_to_n: bool = true; var _has_dem: bool = false
var _x_min: float = 0.0; var _x_max: float = 1.0; var _z_min: float = 0.0; var _z_max: float = 1.0
var _water_y_m: float = DEFAULT_WATER_Y_M
var _heights: PackedFloat32Array = PackedFloat32Array()
var _river_polys: Array[Dictionary] = []; var _hero_pads: Array[Dictionary] = []; var _landuse_polys: Array[Dictionary] = []
var _coarse_xz: PackedVector2Array = PackedVector2Array(); var _coarse_hw: PackedFloat32Array = PackedFloat32Array()
var _coarse_y: PackedFloat32Array = PackedFloat32Array(); var _coarse_grid: Dictionary = {}
var _gnd_pos: PackedVector3Array = PackedVector3Array(); var _gnd_hw: PackedFloat32Array = PackedFloat32Array()
var _gnd_eid: PackedStringArray = PackedStringArray(); var _gnd_grid: Dictionary = {}
var _road_graph: _RoadGraph = null

func clear() -> void:
	_nx = 0; _nz = 0; _has_dem = false
	_heights = PackedFloat32Array(); _river_polys.clear(); _hero_pads.clear(); _landuse_polys.clear()
	_coarse_xz = PackedVector2Array(); _coarse_hw = PackedFloat32Array(); _coarse_y = PackedFloat32Array(); _coarse_grid.clear()
	_gnd_pos = PackedVector3Array(); _gnd_hw = PackedFloat32Array(); _gnd_eid = PackedStringArray(); _gnd_grid.clear()
	_road_graph = null

func prepare(sector_data: Dictionary, road_graph: _RoadGraph) -> void:
	clear(); _road_graph = road_graph
	_parse_dem_heightfield(sector_data); _parse_river_polygons(sector_data); _parse_hero_pads(sector_data); _parse_landuse_zones(sector_data)
	if road_graph != null:
		var sid: String = str(sector_data.get("sector_id", "")).strip_edges()
		if not sid.is_empty(): _build_non_bridge_grid(road_graph, road_graph.get_sector_edges(sid))
		else:
			var all_e: Array[Dictionary] = []
			for s_id: String in road_graph.get_sector_ids(): all_e.append_array(road_graph.get_sector_edges(s_id))
			_build_non_bridge_grid(road_graph, all_e)

func build_sector_terrain(parent: Node3D, sector_id: String, sector_data: Dictionary, road_graph: _RoadGraph, mat_terrain_4l: Material, stats: Dictionary) -> AABB:
	prepare(sector_data, road_graph)
	var terrain_root: Node3D = Node3D.new(); terrain_root.name = "DemTerrain"; parent.add_child(terrain_root)
	var edges: Array[Dictionary] = road_graph.get_sector_edges(sector_id)
	if _gnd_pos.is_empty() and not edges.is_empty(): _build_non_bridge_grid(road_graph, edges)
	_build_coarse_road_grid(edges); var bounds: Dictionary = _compute_edges_xz_bounds(edges)
	var tile_sts: Dictionary = {}; var col_faces: PackedVector3Array = PackedVector3Array()
	var apron_tris: int = _emit_road_shoulder_aprons(tile_sts, col_faces, road_graph, edges, sector_data)
	var grid_res: Dictionary = _emit_near_dem_grid(terrain_root, tile_sts, col_faces, road_graph, bounds, mat_terrain_4l, stats)
	if col_faces.size() >= 3: _Mesher.add_concave_collision_body(terrain_root, "DemNearTerrainCollision", col_faces, _GC.LAYER_ROAD_TERRAIN)
	var far_tris: int = _build_far_vista_skirt(terrain_root, bounds, mat_terrain_4l, stats)
	stats["terrain_triangles"] = int(stats.get("terrain_triangles", 0)) + apron_tris + int(grid_res["tris"]) + far_tris
	return (grid_res["aabb"] as AABB) if bool(grid_res["has_aabb"]) else AABB(Vector3(-320.0, -10.0, -320.0), Vector3(640.0, 60.0, 640.0))

func sample_dem_raw_y(x: float, z: float) -> float:
	if not _has_dem or _nx < 2 or _nz < 2:
		if _road_graph != null:
			var near: Dictionary = _road_graph.query_nearest_drivable_surface(Vector2(x, z))
			if bool(near.get("found", false)): return float(near["road_y"]) - 0.6
		return 6.0
	var fx: float = clampf((x - _x_min) / maxf(_x_max - _x_min, 1e-4), 0.0, 1.0) * float(_nx - 1)
	var fz_n: float = ((_z_max - z) if _rows_s_to_n else (z - _z_min)) / maxf(_z_max - _z_min, 1e-4)
	var fz: float = clampf(fz_n, 0.0, 1.0) * float(_nz - 1)
	var ix0: int = clampi(int(floor(fx)), 0, _nx - 2); var iz0: int = clampi(int(floor(fz)), 0, _nz - 2)
	var tx: float = fx - float(ix0); var tz: float = fz - float(iz0)
	var h0: float = lerpf(_heights[iz0 * _nx + ix0], _heights[iz0 * _nx + ix0 + 1], tx)
	var h1: float = lerpf(_heights[(iz0 + 1) * _nx + ix0], _heights[(iz0 + 1) * _nx + ix0 + 1], tx)
	return lerpf(h0, h1, tz)

func sample_ground_y(x: float, z: float) -> float:
	var dem_y: float = sample_dem_raw_y(x, z)
	var near: Dictionary = _road_graph.query_nearest_drivable_surface(Vector2(x, z)) if _road_graph != null else {}
	return _eval_sculpted_y(x, z, dem_y, near, _road_graph)

func _eval_sculpted_y(x: float, z: float, dem_y: float, near: Dictionary, rg: _RoadGraph) -> float:
	var y: float = _apply_hero_pads(x, z, dem_y); var pt2: Vector2 = Vector2(x, z)
	if not _gnd_pos.is_empty():
		y = _clamp_non_bridge_roads(pt2, y)
		if bool(near.get("found", false)) and bool(near.get("bridge", false)) and not _is_under_non_bridge_road(pt2, "", ROAD_CLAMP_MARGIN_M): y = _apply_road_clamp(y, near)
	elif bool(near.get("found", false)):
		var oth: Dictionary = rg.query_nearest_drivable_surface(pt2, str(near.get("edge_id", ""))) if rg != null else {}
		if bool(near.get("bridge", false)) and bool(oth.get("found", false)) and not bool(oth.get("bridge", false)): y = _apply_road_clamp(y, oth)
		else:
			y = _apply_road_clamp(y, near)
			if bool(oth.get("found", false)): y = _apply_road_clamp(y, oth)
	return _apply_river_carve(x, z, y)

func _apply_road_clamp(y: float, road_q: Dictionary) -> float:
	var dm: float = float(road_q["dist_m"]); var hw: float = float(road_q["half_w"]); var ry: float = float(road_q["road_y"])
	if bool(road_q.get("bridge", false)): return minf(y, ry - 0.55) if dm <= hw + 4.0 else y
	var cr: float = hw + ROAD_CLAMP_MARGIN_M; var low_y: float = minf(y, ry - ROAD_CLAMP_DROP_M)
	if dm <= cr: return low_y
	return lerpf(low_y, y, _smoothstep(cr, cr + ROAD_CLAMP_TAPER_M, dm)) if dm <= cr + ROAD_CLAMP_TAPER_M else y

func _emit_road_shoulder_aprons(tile_sts: Dictionary, col_faces: PackedVector3Array, rg: _RoadGraph, edges: Array[Dictionary], sector_data: Dictionary) -> int:
	var tris: int = 0; var rcnt: int = SHOULDER_RINGS.size(); var raw_sh: Dictionary = _parse_edge_shoulders(sector_data)
	for ed: Dictionary in edges:
		if bool(ed.get("bridge", false)): continue
		var eid: String = str(ed["id"]); var prof: String = str(ed.get("profile", "urban_4lane"))
		var is_mainline: bool = bool(ed.get("is_mainline", false)); var is_side: bool = (prof == "side_road")
		var is_front: bool = (prof == "frontage_2lane"); var is_turn: bool = (prof == "turnaround_loop")
		var base_sw: bool = (prof == "urban_4lane" or prof == "plaza_apron" or is_side or is_front or is_turn)
		var sh_meta: Dictionary = raw_sh.get(eid, {}) as Dictionary
		var is_gravel: bool = (str(sh_meta.get("sh", "brick")) == "gravel"); var sw_side: String = str(sh_meta.get("sw", "both"))
		var sts: Array[Dictionary] = rg.generate_edge_stations(eid, 6.0)
		if sts.size() < 2: continue
		for side: float in [-1.0, 1.0]:
			var side_sw: bool = (sw_side == "both") or (sw_side == "left" and side < 0.0) or (sw_side == "right" and side > 0.0)
			var prev_r: PackedVector3Array = PackedVector3Array(); var prev_c: PackedColorArray = PackedColorArray()
			for si: int in range(sts.size()):
				var smp: Dictionary = sts[si]; var pos: Vector3 = smp["pos"] as Vector3
				var rv: Vector3 = smp["right"] as Vector3; var uv: Vector3 = smp["up"] as Vector3; var hw: float = float(smp["width_m"]) * 0.5
				var edge_p: Vector3 = pos + rv * (side * hw)
				var has_sw: bool = base_sw and side_sw and not ((is_mainline or is_side or is_front or is_turn) and _is_branch_opening(rg, eid, edge_p, is_mainline))
				var outer_ex: float = (2.38 if is_side else 3.38) if has_sw else -0.35
				var y_off: float = (-0.09 if is_gravel else 0.11) if has_sw else -0.04
				var ep: Vector3 = pos + rv * (side * (hw + outer_ex)) + uv * y_off
				var fr: Vector3 = Vector3(rv.x, 0.0, rv.z); fr = fr.normalized() if fr.length_squared() > 1e-6 else Vector3.RIGHT
				var row: PackedVector3Array = PackedVector3Array(); var cols: PackedColorArray = PackedColorArray()
				row.resize(rcnt); cols.resize(rcnt)
				for ri: int in range(rcnt):
					var dout: float = float(SHOULDER_RINGS[ri]); var wp: Vector3 = ep if ri == 0 else (ep + fr * (side * dout)); var wy: float = ep.y
					if ri > 0: wy = lerpf(ep.y, _apply_river_carve(wp.x, wp.z, _apply_hero_pads(wp.x, wp.z, sample_dem_raw_y(wp.x, wp.z))), _smoothstep(0.0, SHOULDER_TAPER_M, dout))
					var wp2: Vector2 = Vector2(wp.x, wp.z); wy = _clamp_non_bridge_roads(wp2, wy, eid)
					if ri > 0 or not has_sw: wy = _clamp_non_bridge_roads(wp2, wy, "", 1.0)
					row[ri] = Vector3(wp.x, wy, wp.z); cols[ri] = _eval_splat_color(row[ri], dout, 1.0, _is_near_river_bank(wp.x, wp.z), _query_landuse_group(wp.x, wp.z))
				if si > 0:
					for ri: int in range(rcnt - 1):
						var p00: Vector3 = prev_r[ri]; var p01: Vector3 = prev_r[ri + 1]; var p10: Vector3 = row[ri]; var p11: Vector3 = row[ri + 1]
						var pc: Vector2 = Vector2(0.25 * (p00.x + p01.x + p10.x + p11.x), 0.25 * (p00.z + p01.z + p10.z + p11.z))
						if _is_under_non_bridge_road(pc, eid, -0.15): continue
						var st: SurfaceTool = _get_tile_st(tile_sts, Vector2i(int(floor(pc.x / NEAR_CHUNK_TILE_M)), int(floor(pc.y / NEAR_CHUNK_TILE_M))))
						_Mesher.add_quad_cw_with_collision(st, col_faces, p00, p10, p11, p01, Vector2(p00.x * 0.08, p00.z * 0.08), Vector2(p10.x * 0.08, p10.z * 0.08), Vector2(p11.x * 0.08, p11.z * 0.08), Vector2(p01.x * 0.08, p01.z * 0.08), prev_c[ri], cols[ri], cols[ri + 1], prev_c[ri + 1], Vector3.UP)
						tris += 2
				prev_r = row; prev_c = cols
	return tris

func _emit_near_dem_grid(parent: Node3D, tile_sts: Dictionary, col_faces: PackedVector3Array, rg: _RoadGraph, bounds: Dictionary, mat_t4l: Material, stats: Dictionary) -> Dictionary:
	var gx0: float = floor((float(bounds["x_min"]) - NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M
	var gx1: float = ceil((float(bounds["x_max"]) + NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M
	var gz0: float = floor((float(bounds["z_min"]) - NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M
	var gz1: float = ceil((float(bounds["z_max"]) + NEAR_CORRIDOR_MAX_M) / NEAR_GRID_STEP_M) * NEAR_GRID_STEP_M
	var cn: int = maxi(2, int(round((gx1 - gx0) / NEAR_GRID_STEP_M)) + 1); var rn: int = maxi(2, int(round((gz1 - gz0) / NEAR_GRID_STEP_M)) + 1)
	var pts: PackedVector3Array = PackedVector3Array(); var splats: PackedColorArray = PackedColorArray()
	var act: PackedByteArray = PackedByteArray(); var under: PackedByteArray = PackedByteArray(); var dists: PackedFloat32Array = PackedFloat32Array()
	pts.resize(cn * rn); splats.resize(cn * rn); act.resize(cn * rn); under.resize(cn * rn); dists.resize(cn * rn)
	for iz: int in range(rn):
		var z: float = gz0 + float(iz) * NEAR_GRID_STEP_M
		for ix: int in range(cn):
			var x: float = gx0 + float(ix) * NEAR_GRID_STEP_M; var idx: int = iz * cn + ix; var pt2: Vector2 = Vector2(x, z)
			var near: Dictionary = rg.query_nearest_drivable_surface(pt2); var dm: float = INF; var hw: float = 8.0
			if bool(near.get("found", false)): dm = float(near["dist_m"]); hw = float(near["half_w"])
			else:
				var cd: Dictionary = _query_coarse_road(pt2)
				if not bool(cd["found"]): act[idx] = 0; continue
				dm = float(cd["dist"]); hw = float(cd["hw"])
			if dm > NEAR_CORRIDOR_MAX_M + hw + NEAR_GRID_STEP_M: act[idx] = 0; continue
			act[idx] = 1; dists[idx] = dm
			under[idx] = 1 if (bool(near.get("found", false)) and _is_under_opaque_road_fast(rg, pt2, near)) else 0
			var y: float = _eval_sculpted_y(x, z, sample_dem_raw_y(x, z), near, rg); pts[idx] = Vector3(x, y, z)
			var dx_y: float = sample_dem_raw_y(x + 8.0, z) - sample_dem_raw_y(x - 8.0, z)
			var dz_y: float = sample_dem_raw_y(x, z + 8.0) - sample_dem_raw_y(x, z - 8.0)
			splats[idx] = _eval_splat_color(pts[idx], maxf(0.0, dm - (hw + 2.7)), Vector3(-dx_y, 16.0, -dz_y).normalized().y, _is_near_river_bank(x, z), _query_landuse_group(x, z))
	var tris: int = 0; var aabb: AABB = AABB(); var has_b: bool = false
	for iz: int in range(rn - 1):
		for ix: int in range(cn - 1):
			var i00: int = iz * cn + ix; var i10: int = i00 + 1; var i01: int = i00 + cn; var i11: int = i01 + 1
			if act[i00] == 0 or act[i10] == 0 or act[i01] == 0 or act[i11] == 0: continue
			if under[i00] != 0 and under[i10] != 0 and under[i01] != 0 and under[i11] != 0: continue
			var p00: Vector3 = pts[i00]; var p10: Vector3 = pts[i10]; var p01: Vector3 = pts[i01]; var p11: Vector3 = pts[i11]
			var pc_xz: Vector2 = Vector2(0.25 * (p00.x + p10.x + p01.x + p11.x), 0.25 * (p00.z + p10.z + p01.z + p11.z))
			var min_d: float = minf(minf(dists[i00], dists[i10]), minf(dists[i01], dists[i11]))
			if min_d <= 36.0 and _is_under_opaque_road(rg, pc_xz): continue
			var st: SurfaceTool = _get_tile_st(tile_sts, Vector2i(int(floor(pc_xz.x / NEAR_CHUNK_TILE_M)), int(floor(pc_xz.y / NEAR_CHUNK_TILE_M))))
			var u00: Vector2 = Vector2(p00.x * 0.08, p00.z * 0.08); var u01: Vector2 = Vector2(p01.x * 0.08, p01.z * 0.08)
			var u11: Vector2 = Vector2(p11.x * 0.08, p11.z * 0.08); var u10: Vector2 = Vector2(p10.x * 0.08, p10.z * 0.08)
			if min_d <= COLLISION_MAX_DIST_M: _Mesher.add_quad_cw_with_collision(st, col_faces, p00, p01, p11, p10, u00, u01, u11, u10, splats[i00], splats[i01], splats[i11], splats[i10], Vector3.UP)
			else: _Mesher.add_quad_oriented(st, p00, p01, p11, p10, u00, u01, u11, u10, splats[i00], splats[i01], splats[i11], splats[i10], Vector3.UP)
			tris += 2; aabb = AABB(p00, Vector3.ZERO) if not has_b else aabb; has_b = true; aabb = aabb.expand(p00).expand(p10).expand(p01).expand(p11)
	var tkeys: Array = tile_sts.keys(); tkeys.sort()
	for ci: int in range(tkeys.size()): _Mesher.commit_mesh_instance(tile_sts[tkeys[ci]] as SurfaceTool, mat_t4l, "terrain_4l", "DemNearTerrain_c%d" % ci, parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, stats)
	return {"tris": tris, "aabb": aabb, "has_aabb": has_b}

func _eval_far_skirt_vertex(wx: float, wz: float, c_grass: Color, c_urban: Color) -> Array:
	var dy: float = sample_dem_raw_y(wx, wz); var cd: Dictionary = _query_coarse_road(Vector2(wx, wz))
	var dm: float = float(cd["dist"]) if bool(cd["found"]) else INF; var ny: float = float(cd["y"]) if bool(cd["found"]) else dy
	var wy: float = dy; var low_y: float = minf(dy, ny) - 1.5
	if dm <= NEAR_CORRIDOR_MAX_M + 40.0: wy = low_y
	elif dm <= NEAR_CORRIDOR_MAX_M + 200.0: wy = lerpf(low_y, dy, _smoothstep(NEAR_CORRIDOR_MAX_M + 40.0, NEAR_CORRIDOR_MAX_M + 200.0, dm))
	var lu_f: String = _query_landuse_group(wx, wz)
	var col: Color = c_urban if ((lu_f == "urban" or lu_f == "industrial") and not _is_near_river_bank(wx, wz)) else c_grass
	return [Vector3(wx, _apply_river_carve(wx, wz, wy), wz), col, dm]

func _quad_intersects_river(qrect: Rect2) -> bool:
	for rp: Dictionary in _river_polys:
		if qrect.intersects(rp["rect"] as Rect2, true): return true
	return false

func _build_far_vista_skirt(parent: Node3D, bounds: Dictionary, mat_t4l: Material, stats: Dictionary) -> int:
	var x0: float = floor((float(bounds["x_min"]) - FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M
	var x1: float = ceil((float(bounds["x_max"]) + FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M
	var z0: float = floor((float(bounds["z_min"]) - FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M
	var z1: float = ceil((float(bounds["z_max"]) + FAR_SKIRT_MARGIN_M) / FAR_SKIRT_STEP_M) * FAR_SKIRT_STEP_M
	var cn: int = maxi(2, int(round((x1 - x0) / FAR_SKIRT_STEP_M)) + 1); var rn: int = maxi(2, int(round((z1 - z0) / FAR_SKIRT_STEP_M)) + 1)
	var pts: PackedVector3Array = PackedVector3Array(); var cols: PackedColorArray = PackedColorArray(); var d_arr: PackedFloat32Array = PackedFloat32Array()
	pts.resize(cn * rn); cols.resize(cn * rn); d_arr.resize(cn * rn)
	var c_grass: Color = Color(0.05, 0.90, 0.03, 0.02); var c_urban: Color = Color(0.05, 0.14, 0.03, 0.78)
	for iz: int in range(rn):
		var wz: float = z0 + float(iz) * FAR_SKIRT_STEP_M
		for ix: int in range(cn):
			var idx: int = iz * cn + ix; var v: Array = _eval_far_skirt_vertex(x0 + float(ix) * FAR_SKIRT_STEP_M, wz, c_grass, c_urban)
			pts[idx] = v[0] as Vector3; cols[idx] = v[1] as Color; d_arr[idx] = float(v[2])
	var far_tiles: Dictionary = {}; var tris: int = 0
	var spts: PackedVector3Array = PackedVector3Array(); var scols: PackedColorArray = PackedColorArray()
	spts.resize(25); scols.resize(25)
	for iz: int in range(rn - 1):
		for ix: int in range(cn - 1):
			var i00: int = iz * cn + ix; var i10: int = i00 + 1; var i01: int = i00 + cn; var i11: int = i01 + 1
			if d_arr[i00] < FAR_CORE_SKIP_M and d_arr[i10] < FAR_CORE_SKIP_M and d_arr[i01] < FAR_CORE_SKIP_M and d_arr[i11] < FAR_CORE_SKIP_M: continue
			var p00: Vector3 = pts[i00]; var p10: Vector3 = pts[i10]; var p01: Vector3 = pts[i01]; var p11: Vector3 = pts[i11]
			var st: SurfaceTool = _get_tile_st(far_tiles, Vector2i(int(floor((p00.x + FAR_SKIRT_STEP_M * 0.5) / FAR_SKIRT_TILE_M)), int(floor((p00.z + FAR_SKIRT_STEP_M * 0.5) / FAR_SKIRT_TILE_M))))
			if not _river_polys.is_empty() and _quad_intersects_river(Rect2(p00.x, p00.z, FAR_SKIRT_STEP_M, FAR_SKIRT_STEP_M)):
				for sv: int in range(5):
					var sz: float = lerpf(p00.z, p01.z, float(sv) * 0.25)
					for su: int in range(5):
						var si: int = sv * 5 + su
						if sv == 0 and su == 0: spts[si] = p00; scols[si] = cols[i00]
						elif sv == 0 and su == 4: spts[si] = p10; scols[si] = cols[i10]
						elif sv == 4 and su == 0: spts[si] = p01; scols[si] = cols[i01]
						elif sv == 4 and su == 4: spts[si] = p11; scols[si] = cols[i11]
						else:
							var svd: Array = _eval_far_skirt_vertex(lerpf(p00.x, p10.x, float(su) * 0.25), sz, c_grass, c_urban)
							spts[si] = svd[0] as Vector3; scols[si] = svd[1] as Color
				for sv: int in range(4):
					for su: int in range(4):
						var q00: int = sv * 5 + su; var q10: int = q00 + 1; var q01: int = q00 + 5; var q11: int = q01 + 1
						var sp00: Vector3 = spts[q00]; var sp10: Vector3 = spts[q10]; var sp01: Vector3 = spts[q01]; var sp11: Vector3 = spts[q11]
						_Mesher.add_quad_oriented(st, sp00, sp01, sp11, sp10, Vector2(sp00.x * 0.02, sp00.z * 0.02), Vector2(sp01.x * 0.02, sp01.z * 0.02), Vector2(sp11.x * 0.02, sp11.z * 0.02), Vector2(sp10.x * 0.02, sp10.z * 0.02), scols[q00], scols[q01], scols[q11], scols[q10], Vector3.UP)
						tris += 2
			else:
				_Mesher.add_quad_oriented(st, p00, p01, p11, p10, Vector2(p00.x * 0.02, p00.z * 0.02), Vector2(p01.x * 0.02, p01.z * 0.02), Vector2(p11.x * 0.02, p11.z * 0.02), Vector2(p10.x * 0.02, p10.z * 0.02), cols[i00], cols[i01], cols[i11], cols[i10], Vector3.UP)
				tris += 2
	var fkeys: Array = far_tiles.keys(); fkeys.sort()
	for fi: int in range(fkeys.size()):
		var fmi: MeshInstance3D = _Mesher.commit_mesh_instance(far_tiles[fkeys[fi]] as SurfaceTool, mat_t4l, "terrain_4l", "DemFarVistaSkirt_c%d" % fi, parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)
		if fmi != null: fmi.layers = _GC.VISUAL_LAYER_COCKPIT
	return tris

static func _get_tile_st(tiles: Dictionary, key: Vector2i) -> SurfaceTool:
	if not tiles.has(key):
		var nst: SurfaceTool = SurfaceTool.new(); nst.begin(Mesh.PRIMITIVE_TRIANGLES); tiles[key] = nst
	return tiles[key] as SurfaceTool

func _build_non_bridge_grid(rg: _RoadGraph, edges: Array[Dictionary]) -> void:
	_gnd_pos = PackedVector3Array(); _gnd_hw = PackedFloat32Array(); _gnd_eid = PackedStringArray(); _gnd_grid.clear()
	for ed: Dictionary in edges:
		if bool(ed.get("bridge", false)): continue
		var eid: String = str(ed["id"]); var lm: float = float(ed.get("length_m", 0.0)); var s: float = 0.0
		while s <= lm + 0.05:
			var smp: Dictionary = rg.sample_edge_frame(eid, minf(s, lm)); var p: Vector3 = smp["pos"] as Vector3
			var idx: int = _gnd_pos.size(); _gnd_pos.append(p); _gnd_hw.append(float(smp["width_m"]) * 0.5); _gnd_eid.append(eid)
			var cell: Vector2i = Vector2i(int(floor(p.x / GND_CELL_M)), int(floor(p.z / GND_CELL_M)))
			var bk: PackedInt32Array = _gnd_grid.get(cell, PackedInt32Array()); bk.append(idx); _gnd_grid[cell] = bk
			if s >= lm: break
			s = minf(s + 5.0, lm)

func _clamp_non_bridge_roads(pt: Vector2, y: float, ignore_eid: String = "", hard_pad_m: float = -1.0) -> float:
	if _gnd_pos.is_empty(): return y
	var cx: int = int(floor(pt.x / GND_CELL_M)); var cz: int = int(floor(pt.y / GND_CELL_M)); var out_y: float = y
	for dz: int in range(-1, 2):
		for dx: int in range(-1, 2):
			var cell: Vector2i = Vector2i(cx + dx, cz + dz)
			if not _gnd_grid.has(cell): continue
			for idx: int in (_gnd_grid[cell] as PackedInt32Array):
				if not ignore_eid.is_empty() and _gnd_eid[idx] == ignore_eid: continue
				var p: Vector3 = _gnd_pos[idx]; var hw: float = _gnd_hw[idx]; var d_sq: float = (pt.x - p.x) * (pt.x - p.x) + (pt.y - p.z) * (pt.y - p.z)
				if hard_pad_m >= 0.0:
					var hlim: float = hw + hard_pad_m
					if d_sq <= hlim * hlim: out_y = minf(out_y, p.y - ROAD_CLAMP_DROP_M)
					continue
				var cr: float = hw + ROAD_CLAMP_MARGIN_M; var max_r: float = cr + ROAD_CLAMP_TAPER_M
				if d_sq > max_r * max_r: continue
				var dm: float = sqrt(d_sq); var low_y: float = minf(y, p.y - ROAD_CLAMP_DROP_M)
				out_y = minf(out_y, low_y if dm <= cr else lerpf(low_y, y, _smoothstep(cr, max_r, dm)))
	return out_y

func _is_under_non_bridge_road(pt: Vector2, ignore_eid: String = "", pad_m: float = -0.15) -> bool:
	if _gnd_pos.is_empty(): return false
	var cx: int = int(floor(pt.x / GND_CELL_M)); var cz: int = int(floor(pt.y / GND_CELL_M))
	for dz: int in range(-1, 2):
		for dx: int in range(-1, 2):
			var cell: Vector2i = Vector2i(cx + dx, cz + dz)
			if not _gnd_grid.has(cell): continue
			for idx: int in (_gnd_grid[cell] as PackedInt32Array):
				if not ignore_eid.is_empty() and _gnd_eid[idx] == ignore_eid: continue
				var p: Vector3 = _gnd_pos[idx]; var lim: float = maxf(0.1, _gnd_hw[idx] + pad_m)
				if (pt.x - p.x) * (pt.x - p.x) + (pt.y - p.z) * (pt.y - p.z) <= lim * lim: return true
	return false

func _build_coarse_road_grid(edges: Array[Dictionary]) -> void:
	_coarse_xz = PackedVector2Array(); _coarse_hw = PackedFloat32Array(); _coarse_y = PackedFloat32Array(); _coarse_grid.clear()
	for ed: Dictionary in edges:
		var lpos: PackedVector3Array = ed["lut_pos"] as PackedVector3Array; var hw: float = float(ed.get("width_m", 16.0)) * 0.5; var last_p: Vector2 = Vector2(INF, INF)
		for i: int in range(lpos.size()):
			var p: Vector3 = lpos[i]; var p2: Vector2 = Vector2(p.x, p.z)
			if i != 0 and i != lpos.size() - 1 and last_p.distance_squared_to(p2) < 400.0: continue
			last_p = p2; var idx: int = _coarse_xz.size(); _coarse_xz.append(p2); _coarse_hw.append(hw); _coarse_y.append(p.y)
			var cell: Vector2i = Vector2i(int(floor(p2.x / COARSE_CELL_M)), int(floor(p2.y / COARSE_CELL_M)))
			var bk: PackedInt32Array = _coarse_grid.get(cell, PackedInt32Array()); bk.append(idx); _coarse_grid[cell] = bk

func _query_coarse_road(pt: Vector2) -> Dictionary:
	if _coarse_xz.is_empty(): return {"found": false, "dist": INF, "hw": 8.0, "y": 0.0}
	var cx: int = int(floor(pt.x / COARSE_CELL_M)); var cz: int = int(floor(pt.y / COARSE_CELL_M)); var best_sq: float = INF; var best_i: int = -1
	for dz: int in range(-1, 2):
		for dx: int in range(-1, 2):
			var cell: Vector2i = Vector2i(cx + dx, cz + dz)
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
		var hd: Dictionary = hv as Dictionary; var kind: String = str(hd.get("asset_type", hd.get("asset", hd.get("id", "")))).to_lower(); var def_rad: float = 0.0
		for rule: Variant in _Catalog.HERO_PAD_RULES:
			var ra: Array = rule as Array
			if kind.contains(str(ra[0])): def_rad = float(ra[1]); break
		var rad: float = float(hd["pad_radius_m"]) if hd.has("pad_radius_m") else def_rad
		if rad <= 1.0: continue
		var rp: Variant = hd.get("pos", null)
		if rp is Array and (rp as Array).size() >= 3:
			var a: Array = rp as Array; _hero_pads.append({"xz": Vector2(float(a[0]), float(a[2])), "pad_y": float(a[1]) - HERO_PAD_DROP_M, "r": rad})
		elif hd.has("x") and hd.has("z"):
			var py: float = float(hd["y"]) if hd.has("y") else sample_dem_raw_y(float(hd["x"]), float(hd["z"]))
			_hero_pads.append({"xz": Vector2(float(hd["x"]), float(hd["z"])), "pad_y": py - HERO_PAD_DROP_M, "r": rad})

static func _parse_edge_shoulders(sector_data: Dictionary) -> Dictionary:
	var out: Dictionary = {}; var gsrc: Dictionary = sector_data.get("road_graph", sector_data) as Dictionary
	var raw_arr: Variant = gsrc.get("edges", sector_data.get("edges", []))
	if raw_arr is Array:
		for ev: Variant in (raw_arr as Array):
			if ev is Dictionary and not str((ev as Dictionary).get("id", "")).is_empty():
				var ed_d: Dictionary = ev as Dictionary
				out[str(ed_d["id"])] = {"sh": str(ed_d.get("outer_shoulder", "brick")).strip_edges().to_lower(), "sw": str(ed_d.get("sidewalk_side", "both")).strip_edges().to_lower()}
	return out

func _apply_hero_pads(x: float, z: float, y: float) -> float:
	if _hero_pads.is_empty(): return y
	var pt: Vector2 = Vector2(x, z); var out_y: float = y
	for pd: Dictionary in _hero_pads:
		var d: float = pt.distance_to(pd["xz"] as Vector2); var rad: float = float(pd["r"]); var py: float = float(pd["pad_y"])
		if d <= rad: out_y = py
		elif d <= rad + HERO_PAD_TAPER_M: out_y = lerpf(py, out_y, _smoothstep(rad, rad + HERO_PAD_TAPER_M, d))
	return out_y

func _parse_dem_heightfield(sector_data: Dictionary) -> void:
	var raw_dem: Variant = sector_data.get("dem_heightfield", sector_data.get("dem_grid", null))
	if not (raw_dem is Dictionary): return
	var dem: Dictionary = raw_dem as Dictionary; var bbox: Dictionary = sector_data.get("bbox_metric_xz", dem.get("bbox_xz", {})) as Dictionary
	_nx = int(dem.get("nx", dem.get("cols", 0))); _nz = int(dem.get("nz", dem.get("rows", 0)))
	_x_min = float(dem.get("x_min", dem.get("origin_x", bbox.get("x_min", -1000.0)))); _z_min = float(dem.get("z_min", dem.get("origin_z", bbox.get("z_min", -3000.0))))
	var cm: float = float(dem.get("cell_size_m", dem.get("step_m", 0.0)))
	_x_max = float(dem.get("x_max", bbox.get("x_max", _x_min + maxf(1.0, float(_nx - 1)) * maxf(cm, 1.0))))
	_z_max = float(dem.get("z_max", bbox.get("z_max", _z_min + maxf(1.0, float(_nz - 1)) * maxf(cm, 1.0))))
	var raw_rows: Variant = dem.get("rows_s_to_n", dem.get("heights", dem.get("rows", null)))
	_rows_s_to_n = dem.has("rows_s_to_n") or str(dem.get("row_order", "")).to_lower() == "s_to_n"
	if not (raw_rows is Array) or (raw_rows as Array).is_empty(): return
	var arr: Array = raw_rows as Array
	if arr[0] is Array:
		_nz = arr.size(); _nx = (arr[0] as Array).size(); _heights.resize(_nx * _nz)
		for iz: int in range(_nz):
			var row: Array = arr[iz] as Array
			for ix: int in range(mini(_nx, row.size())): _heights[iz * _nx + ix] = float(row[ix])
	elif _nx >= 2 and _nz >= 2 and arr.size() >= _nx * _nz:
		_heights.resize(_nx * _nz)
		for i: int in range(_nx * _nz): _heights[i] = float(arr[i])
	_has_dem = (_nx >= 2 and _nz >= 2 and _heights.size() == _nx * _nz)

func _parse_river_polygons(sector_data: Dictionary) -> void:
	_river_polys.clear(); _water_y_m = float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M))
	var raw_list: Variant = sector_data.get("river_polygons", sector_data.get("water_features", []))
	if not (raw_list is Array): return
	for pv: Variant in (raw_list as Array):
		if not (pv is Dictionary): continue
		var pd: Dictionary = pv as Dictionary; var raw_pts: Variant = pd.get("points_xz", pd.get("polygon_xz", pd.get("xz", [])))
		if not (raw_pts is Array) or (raw_pts as Array).size() < 3: continue
		var poly: PackedVector2Array = PackedVector2Array(); var rmin: Vector2 = Vector2(INF, INF); var rmax: Vector2 = Vector2(-INF, -INF)
		for pt_v: Variant in (raw_pts as Array):
			if pt_v is Array and (pt_v as Array).size() >= 2:
				var p2: Vector2 = Vector2(float((pt_v as Array)[0]), float((pt_v as Array)[1]))
				poly.append(p2); rmin = Vector2(minf(rmin.x, p2.x), minf(rmin.y, p2.y)); rmax = Vector2(maxf(rmax.x, p2.x), maxf(rmax.y, p2.y))
		if poly.size() >= 3:
			_water_y_m = float(pd.get("water_y_m", _water_y_m))
			_river_polys.append({"poly": poly, "rect": Rect2(rmin, rmax - rmin).grow(RIVER_SPLAT_BAND_M), "water_y": _water_y_m})

func _is_near_river_bank(x: float, z: float) -> bool:
	if _river_polys.is_empty(): return false
	var pt: Vector2 = Vector2(x, z)
	for rp: Dictionary in _river_polys:
		if (rp["rect"] as Rect2).has_point(pt):
			var poly: PackedVector2Array = rp["poly"]
			if Geometry2D.is_point_in_polygon(pt, poly) or _dist_to_poly_edges(pt, poly) <= RIVER_SPLAT_BAND_M: return true
	return false
func _apply_river_carve(x: float, z: float, y: float) -> float:
	if _river_polys.is_empty(): return y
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
	if not (raw_lu is Array): return
	for lv: Variant in (raw_lu as Array):
		if not (lv is Dictionary): continue
		var ld: Dictionary = lv as Dictionary; var grp: String = str(ld.get("group", ld.get("kind", ""))).strip_edges().to_lower()
		if grp != "urban" and grp != "industrial" and grp != "green": continue
		var raw_pts: Variant = ld.get("polygon_xz", ld.get("points_xz", ld.get("xz", [])))
		if not (raw_pts is Array) or (raw_pts as Array).size() < 3: continue
		var poly: PackedVector2Array = PackedVector2Array(); var rmin: Vector2 = Vector2(INF, INF); var rmax: Vector2 = Vector2(-INF, -INF)
		for pt_v: Variant in (raw_pts as Array):
			if pt_v is Array and (pt_v as Array).size() >= 2:
				var p2: Vector2 = Vector2(float((pt_v as Array)[0]), float((pt_v as Array)[1]))
				poly.append(p2); rmin = Vector2(minf(rmin.x, p2.x), minf(rmin.y, p2.y)); rmax = Vector2(maxf(rmax.x, p2.x), maxf(rmax.y, p2.y))
		if poly.size() >= 3:
			var rect: Rect2 = Rect2(rmin, rmax - rmin); _landuse_polys.append({"group": grp, "poly": poly, "rect": rect, "area": rect.get_area()})
	if _landuse_polys.size() > 1: _landuse_polys.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["area"]) < float(b["area"]))
func _query_landuse_group(x: float, z: float) -> String:
	if _landuse_polys.is_empty(): return ""
	var pt: Vector2 = Vector2(x, z)
	for lp: Dictionary in _landuse_polys:
		if (lp["rect"] as Rect2).has_point(pt) and Geometry2D.is_point_in_polygon(pt, lp["poly"] as PackedVector2Array): return str(lp["group"])
	return ""
static func _is_branch_opening(rg: _RoadGraph, eid: String, edge_p: Vector3, is_mainline: bool = true) -> bool:
	var oth: Dictionary = rg.query_nearest_drivable_surface(Vector2(edge_p.x, edge_p.z), eid)
	if not bool(oth.get("found", false)): return false
	var oeid: String = str(oth.get("edge_id", ""))
	if oeid.is_empty(): return false
	if is_mainline: return (not bool(rg.get_edge_meta(oeid).get("is_mainline", false))) and float(oth.get("dist_m", INF)) <= RAMP_SUPPRESS_DIST_M
	return float(oth.get("dist_m", INF)) <= float(oth.get("half_w", 8.0)) + 3.2
func _is_under_opaque_road_fast(rg: _RoadGraph, pt: Vector2, n1: Dictionary) -> bool:
	if not _gnd_pos.is_empty(): return _is_under_non_bridge_road(pt, "", -0.15)
	if not bool(n1.get("bridge", false)) and float(n1["dist_m"]) <= float(n1["half_w"]) - 0.15: return true
	var n2: Dictionary = rg.query_nearest_drivable_surface(pt, str(n1["edge_id"]))
	return bool(n2.get("found", false)) and (not bool(n2.get("bridge", false))) and float(n2["dist_m"]) <= float(n2["half_w"]) - 0.15
func _is_under_opaque_road(rg: _RoadGraph, pt: Vector2) -> bool:
	if not _gnd_pos.is_empty(): return _is_under_non_bridge_road(pt, "", -0.15)
	var n1: Dictionary = rg.query_nearest_drivable_surface(pt)
	return bool(n1.get("found", false)) and _is_under_opaque_road_fast(rg, pt, n1)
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
	var is_urb: bool = (landuse_grp == "urban" or landuse_grp == "industrial") and not near_river
	var w_r: float = 0.04; var w_g: float = 0.10; var w_b: float = 0.0; var w_a: float = 0.86
	if not is_urb:
		var wave: float = 0.02 * sin(pos.x * 0.029 + pos.z * 0.023); w_r = 0.06 - wave * 0.4; w_g = 0.90 + wave; w_b = 0.0; w_a = 0.04
		if d_edge < 6.0:
			var sh_t: float = _smoothstep(6.0, 0.0, d_edge); w_a = lerpf(w_a, 0.65, sh_t); w_g *= (1.0 - 0.68 * sh_t)
	var slope: float = sqrt(maxf(0.0, 1.0 - clampf(slope_up, 0.0, 1.0) * clampf(slope_up, 0.0, 1.0)))
	if slope > 0.35:
		var rk_t: float = clampf((slope - 0.35) / 0.35, 0.0, 1.0)
		w_b = lerpf(w_b, 0.62, rk_t); w_r = lerpf(w_r, 0.28, rk_t); w_g *= (1.0 - 0.82 * rk_t); w_a *= (1.0 - 0.72 * rk_t)
	if near_river: w_r = maxf(w_r, 0.56); w_g *= 0.44
	var s: float = maxf(w_r + w_g + w_b + w_a, 0.001); return Color(w_r / s, w_g / s, w_b / s, w_a / s)
static func _smoothstep(e0: float, e1: float, x: float) -> float:
	var t: float = clampf((x - e0) / maxf(e1 - e0, 1e-6), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)
