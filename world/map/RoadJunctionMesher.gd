extends RefCounted

# Curved Bell-Mouth Junction Aprons, Corner Sidewalk Fillets & Automatic Elevated-Approach
# MSE Concrete Retaining Walls for Real-World Map Engine v2 (v0.2.4 — Build 30).
# Builds 480 m 2D-tiled rebindable meshes under "RoadJunctionsAndApproaches" with 1:1 collision:
#   (A) junction_aprons : Exact-3D triangulated asphalt/concrete bell-mouths + 13 cm beveled
#                         curved curbs + brick/gravel sidewalks + curved merge/yield markings.
#   (B) elevated MSE    : Automatic precast concrete MSE retaining walls, 0.22 m coping lips,
#                         solid bottom soffits & closed start/end diaphragms on every non-bridge
#                         approach rising > 0.45 m above base terrain, with same-grade merge openings.

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")

const TILE_SIZE_M: float = 480.0; const VIS_CURB_SW_M: float = 500.0; const VIS_MARKINGS_M: float = 500.0
const APRON_TRI_SUBDIV_M: float = 14.0; const CURB_H_M: float = 0.13; const CURB_BEVEL_M: float = 0.14
const CURB_TOP_M: float = 0.14; const MARK_LIFT_M: float = 0.020; const MSE_STEP_M: float = 4.0
const MSE_ELEV_THRESHOLD_M: float = 0.45; const MSE_WALL_OFFSET_M: float = 0.08; const MSE_COPING_W_M: float = 0.22
const MSE_COPING_H_M: float = 0.24; const MSE_SOFFIT_DROP_M: float = 0.60; const MSE_MERGE_PAD_M: float = 0.25
const MSE_MERGE_MAX_DY_M: float = 1.20; const DEFAULT_WATER_Y_M: float = 1.80

const COL_ASPHALT: Color = Color(0.96, 0.96, 0.96, 1.0); const COL_CONCRETE: Color = Color(0.96, 0.96, 0.95, 1.0)
const COL_WHITE: Color = Color(0.95, 0.95, 0.92, 1.0); const COL_YELLOW: Color = Color(0.98, 0.80, 0.14, 1.0)
const COL_CURB_W: Color = Color(0.95, 0.95, 0.93, 1.0); const COL_CURB_B: Color = Color(0.18, 0.18, 0.20, 1.0)
const COL_SIDEWALK: Color = Color(0.98, 0.96, 0.95, 1.0); const COL_GRAVEL: Color = Color(0.92, 0.90, 0.87, 1.0)
const COL_GUTTER: Color = Color(0.76, 0.75, 0.72, 1.0); const COL_MSE_COPE: Color = Color(0.81, 0.80, 0.77, 1.0)
const COL_MSE_SOFFIT: Color = Color(0.54, 0.53, 0.51, 1.0); const COL_MSE_CAP: Color = Color(0.68, 0.67, 0.64, 1.0)

func clear() -> void: pass

func build_junctions_and_approaches(
	parent: Node3D, sector_id: String, sector_data: Dictionary,
	road_graph: _RoadGraph, dem_mesher: _DemMesher, road_mats: _Mats, stats: Dictionary
) -> AABB:
	var root: Node3D = Node3D.new(); root.name = "RoadJunctionsAndApproaches"; parent.add_child(root)
	if not stats.has("estimated_world_draw_calls"): stats["estimated_world_draw_calls"] = 0
	var apron_zones: Array[Dictionary] = parse_apron_zones(sector_data)
	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "junc_tris": 0, "mse_tris": 0}
	_build_junction_aprons(root, sector_data, dem_mesher, road_mats, acc, stats)
	_build_elevated_approach_mse(root, sector_id, sector_data, road_graph, dem_mesher, road_mats, apron_zones, acc, stats)
	stats["junction_triangles"] = int(stats.get("junction_triangles", 0)) + int(acc["junc_tris"])
	stats["mse_wall_triangles"] = int(stats.get("mse_wall_triangles", 0)) + int(acc["mse_tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

# Shared Junction Apron Footprint Queries (also used by SectorBuilder for curb & stripe openings)
static func parse_apron_zones(sector_data: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var raw: Variant = sector_data.get("junction_aprons", [])
	if not (raw is Array) or (raw as Array).is_empty(): return out
	for av: Variant in (raw as Array):
		if not (av is Dictionary): continue
		var ad: Dictionary = av as Dictionary
		var pts3: PackedVector3Array = _parse_polygon_xyz(ad.get("polygon_xyz", ad.get("polygon", [])), null)
		if pts3.size() < 3: continue
		var poly2: PackedVector2Array = PackedVector2Array(); poly2.resize(pts3.size())
		var rmin: Vector2 = Vector2(INF, INF); var rmax: Vector2 = Vector2(-INF, -INF)
		var y_min: float = INF; var y_max: float = -INF
		for i: int in range(pts3.size()):
			var p: Vector3 = pts3[i]; poly2[i] = Vector2(p.x, p.z)
			rmin = Vector2(minf(rmin.x, p.x), minf(rmin.y, p.z)); rmax = Vector2(maxf(rmax.x, p.x), maxf(rmax.y, p.z))
			y_min = minf(y_min, p.y); y_max = maxf(y_max, p.y)
		out.append({"poly2": poly2, "rect": Rect2(rmin, rmax - rmin).grow(0.35), "y_min": y_min, "y_max": y_max})
	return out

static func is_point_in_apron_zones(pt: Vector3, apron_zones: Array[Dictionary], max_dy: float = 1.5) -> bool:
	if apron_zones.is_empty(): return false
	var pt2: Vector2 = Vector2(pt.x, pt.z)
	for az: Dictionary in apron_zones:
		if pt.y < float(az["y_min"]) - max_dy or pt.y > float(az["y_max"]) + max_dy: continue
		if (az["rect"] as Rect2).has_point(pt2) and Geometry2D.is_point_in_polygon(pt2, az["poly2"] as PackedVector2Array): return true
	return false

static func is_seg_in_apron_zones(pa: Vector3, pb: Vector3, apron_zones: Array[Dictionary], out_dir: Vector3 = Vector3.ZERO, max_dy: float = 1.5) -> bool:
	if apron_zones.is_empty(): return false
	var has_out: bool = out_dir.length_squared() > 0.01
	for p: Vector3 in [pa, 0.5 * (pa + pb), pb]:
		if is_point_in_apron_zones(p, apron_zones, max_dy): return true
		if has_out and (is_point_in_apron_zones(p + out_dir * 0.55, apron_zones, max_dy) or is_point_in_apron_zones(p + out_dir * 1.65, apron_zones, max_dy)): return true
	return false

# Part A — Curved Bell-Mouth Junction Aprons, Corner Sidewalk Fillets & Merge/Yield Markings
func _build_junction_aprons(root: Node3D, sector_data: Dictionary, dem_mesher: _DemMesher, road_mats: _Mats, acc: Dictionary, stats: Dictionary) -> void:
	var raw_aprons: Variant = sector_data.get("junction_aprons", [])
	if not (raw_aprons is Array) or (raw_aprons as Array).is_empty(): return
	var asph_c: Dictionary = {}; var conc_c: Dictionary = {}; var curb_c: Dictionary = {}
	var sw_c: Dictionary = {}; var gravel_c: Dictionary = {}; var mark_c: Dictionary = {}
	var col_road: PackedVector3Array = PackedVector3Array()
	for av: Variant in (raw_aprons as Array):
		if not (av is Dictionary): continue
		var ad: Dictionary = av as Dictionary
		var mat_name: String = str(ad.get("material", "asphalt")).strip_edges().to_lower()
		var is_conc: bool = (mat_name == "yard_concrete" or mat_name == "concrete")
		var uv_sc: float = (1.0 / 5.5) if is_conc else 0.25
		var surf_c: Dictionary = conc_c if is_conc else asph_c
		var surf_col: Color = COL_CONCRETE if is_conc else COL_ASPHALT
		var pts3: PackedVector3Array = _parse_polygon_xyz(ad.get("polygon_xyz", ad.get("polygon", [])), dem_mesher, float(ad.get("y_offset_m", 0.0)))
		if pts3.size() >= 3:
			var poly2: PackedVector2Array = PackedVector2Array(); poly2.resize(pts3.size())
			for i: int in range(pts3.size()): poly2[i] = Vector2(pts3[i].x, pts3[i].z)
			var tris_idx: PackedInt32Array = Geometry2D.triangulate_polygon(poly2); var ti: int = 0
			while ti + 2 < tris_idx.size():
				_emit_apron_tri(surf_c, col_road, pts3[tris_idx[ti]], pts3[tris_idx[ti + 1]], pts3[tris_idx[ti + 2]], uv_sc, surf_col, acc, 0)
				ti += 3
		var raw_curbs: Variant = ad.get("curb_arcs", [])
		if raw_curbs is Array:
			for cv: Variant in (raw_curbs as Array): _emit_curb_arc(curb_c, sw_c, gravel_c, col_road, cv, dem_mesher, acc)
		var raw_marks: Variant = ad.get("markings", [])
		if raw_marks is Array:
			for mv: Variant in (raw_marks as Array):
				if mv is Dictionary: _emit_junction_marking(mark_c, mv as Dictionary, dem_mesher, acc)
	var brick_m: Material = road_mats.mat_vn_brick_sidewalk if road_mats.mat_vn_brick_sidewalk != null else road_mats.make_vn_brick_sidewalk_material()
	var gravel_m: Material = road_mats.mat_gravel_shoulder if road_mats.mat_gravel_shoulder != null else road_mats.make_gravel_shoulder_material()
	_commit_chunks(asph_c, road_mats.mat_asphalt, "asphalt", "RoadJunctionAsphalt", root, _Mats.VIS_RANGE_INFINITE_M, true, stats)
	_commit_chunks(conc_c, road_mats.mat_yard_concrete, "yard_concrete", "RoadJunctionConcrete", root, _Mats.VIS_RANGE_INFINITE_M, true, stats)
	_commit_chunks(curb_c, road_mats.mat_curb, "curb", "RoadJunctionCurbs", root, VIS_CURB_SW_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(sw_c, brick_m, "vn_brick_sidewalk", "RoadJunctionSidewalks", root, VIS_CURB_SW_M, true, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(gravel_c, gravel_m, "gravel_shoulder", "RoadJunctionGravel", root, VIS_CURB_SW_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(mark_c, road_mats.mat_markings, "markings", "RoadJunctionMarkings", root, VIS_MARKINGS_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_Mesher.add_concave_collision_body(root, "RoadJunctionCollision", col_road, _GC.LAYER_ROAD_TERRAIN)

func _emit_apron_tri(surf_c: Dictionary, col_road: PackedVector3Array, va: Vector3, vb: Vector3, vc: Vector3, uv_sc: float, col: Color, acc: Dictionary, depth: int) -> void:
	if depth < 3 and maxf(va.distance_to(vb), maxf(vb.distance_to(vc), vc.distance_to(va))) > APRON_TRI_SUBDIV_M:
		var mab: Vector3 = 0.5 * (va + vb); var mbc: Vector3 = 0.5 * (vb + vc); var mca: Vector3 = 0.5 * (vc + va)
		_emit_apron_tri(surf_c, col_road, va, mab, mca, uv_sc, col, acc, depth + 1)
		_emit_apron_tri(surf_c, col_road, mab, vb, mbc, uv_sc, col, acc, depth + 1)
		_emit_apron_tri(surf_c, col_road, mca, mbc, vc, uv_sc, col, acc, depth + 1)
		_emit_apron_tri(surf_c, col_road, mab, mbc, mca, uv_sc, col, acc, depth + 1)
		return
	var st: SurfaceTool = _get_st(surf_c, _tile_key((va.x + vb.x + vc.x) / 3.0, (va.z + vb.z + vc.z) / 3.0))
	var ua: Vector2 = Vector2(va.x * uv_sc, va.z * uv_sc); var ub: Vector2 = Vector2(vb.x * uv_sc, vb.z * uv_sc); var uc: Vector2 = Vector2(vc.x * uv_sc, vc.z * uv_sc)
	if (va - vc).cross(va - vb).dot(Vector3.UP) >= 0.0:
		_Mesher.push_tri_st(st, va, vb, vc, ua, ub, uc, col, col, col); col_road.append(va); col_road.append(vb); col_road.append(vc)
	else:
		_Mesher.push_tri_st(st, va, vc, vb, ua, uc, ub, col, col, col); col_road.append(va); col_road.append(vc); col_road.append(vb)
	_expand_pt(acc, va); _expand_pt(acc, vb); _expand_pt(acc, vc); acc["junc_tris"] = int(acc["junc_tris"]) + 1

func _emit_curb_arc(curb_c: Dictionary, sw_c: Dictionary, gravel_c: Dictionary, col_road: PackedVector3Array, raw_arc: Variant, dem_mesher: _DemMesher, acc: Dictionary) -> void:
	var raw_pts: Variant = null; var side: float = 1.0; var sw_w: float = 2.6; var is_gravel: bool = false
	if raw_arc is Dictionary:
		var cd: Dictionary = raw_arc as Dictionary
		raw_pts = cd.get("points_xyz", cd.get("points", []))
		side = 1.0 if float(cd.get("side", 1.0)) >= 0.0 else -1.0
		sw_w = maxf(0.0, float(cd.get("sidewalk_w", 2.6))); is_gravel = bool(cd.get("gravel", false))
	elif raw_arc is Array: raw_pts = raw_arc
	else: return
	var pts: PackedVector3Array = _parse_polyline_xyz(raw_pts, dem_mesher)
	if pts.size() < 2: return
	var rights: PackedVector3Array = _compute_polyline_rights(pts); var s_acc: float = 0.0
	for i: int in range(pts.size() - 1):
		var pa: Vector3 = pts[i]; var pb: Vector3 = pts[i + 1]; var seg_l: float = pa.distance_to(pb)
		if seg_l < 0.02: continue
		var sa: float = s_acc; var sb: float = s_acc + seg_l
		var out_a: Vector3 = rights[i] * side; var out_b: Vector3 = rights[i + 1] * side; var out_avg: Vector3 = (out_a + out_b).normalized()
		var tk: String = _tile_key(0.5 * (pa.x + pb.x), 0.5 * (pa.z + pb.z)); var st_cb: SurfaceTool = _get_st(curb_c, tk)
		if is_gravel:
			var g1a: Vector3 = pa + out_a * 0.35 + Vector3(0.0, 0.015, 0.0); var g1b: Vector3 = pb + out_b * 0.35 + Vector3(0.0, 0.015, 0.0)
			_Mesher.add_quad_cw_with_collision(st_cb, col_road, pa, pb, g1b, g1a, Vector2(sa * 0.4, 0.0), Vector2(sb * 0.4, 0.0), Vector2(sb * 0.4, 0.5), Vector2(sa * 0.4, 0.5), COL_GUTTER, COL_GUTTER, COL_GUTTER, COL_GUTTER, Vector3.UP)
			_expand_quad(acc, pa, pb, g1b, g1a, "junc_tris")
			if sw_w > 0.05:
				var g2a: Vector3 = pa + out_a * (0.35 + sw_w) - Vector3(0.0, 0.08, 0.0); var g2b: Vector3 = pb + out_b * (0.35 + sw_w) - Vector3(0.0, 0.08, 0.0)
				_Mesher.add_quad_cw_with_collision(_get_st(gravel_c, tk), col_road, g1a, g1b, g2b, g2a, Vector2(0.0, sa), Vector2(0.0, sb), Vector2(sw_w, sb), Vector2(sw_w, sa), COL_GRAVEL, COL_GRAVEL, COL_GRAVEL, COL_GRAVEL, Vector3.UP)
				_expand_quad(acc, g1a, g1b, g2b, g2a, "junc_tris")
		else:
			var cc: Color = COL_CURB_W if (int(floor(sa / 2.5)) % 2 == 0) else COL_CURB_B; var in_n: Vector3 = (-out_avg + Vector3.UP * 0.7).normalized()
			var c1a: Vector3 = pa + out_a * CURB_BEVEL_M + Vector3(0.0, CURB_H_M, 0.0); var c1b: Vector3 = pb + out_b * CURB_BEVEL_M + Vector3(0.0, CURB_H_M, 0.0)
			var c2a: Vector3 = pa + out_a * (CURB_BEVEL_M + CURB_TOP_M) + Vector3(0.0, CURB_H_M, 0.0); var c2b: Vector3 = pb + out_b * (CURB_BEVEL_M + CURB_TOP_M) + Vector3(0.0, CURB_H_M, 0.0)
			_Mesher.add_quad_cw_with_collision(st_cb, col_road, pa, pb, c1b, c1a, Vector2(sa * 0.4, 0.0), Vector2(sb * 0.4, 0.0), Vector2(sb * 0.4, 0.5), Vector2(sa * 0.4, 0.5), cc, cc, cc, cc, in_n)
			_Mesher.add_quad_cw_with_collision(st_cb, col_road, c1a, c1b, c2b, c2a, Vector2(sa * 0.4, 0.5), Vector2(sb * 0.4, 0.5), Vector2(sb * 0.4, 1.0), Vector2(sa * 0.4, 1.0), cc, cc, cc, cc, Vector3.UP)
			_expand_quad(acc, pa, pb, c2b, c2a, "junc_tris"); acc["junc_tris"] = int(acc["junc_tris"]) + 2
			if sw_w > 0.05:
				var c3a: Vector3 = pa + out_a * (CURB_BEVEL_M + CURB_TOP_M + sw_w) + Vector3(0.0, CURB_H_M, 0.0); var c3b: Vector3 = pb + out_b * (CURB_BEVEL_M + CURB_TOP_M + sw_w) + Vector3(0.0, CURB_H_M, 0.0)
				_Mesher.add_quad_cw_with_collision(_get_st(sw_c, tk), col_road, c2a, c2b, c3b, c3a, Vector2(0.0, sa), Vector2(0.0, sb), Vector2(sw_w, sb), Vector2(sw_w, sa), COL_SIDEWALK, COL_SIDEWALK, COL_SIDEWALK, COL_SIDEWALK, Vector3.UP)
				_expand_quad(acc, c2a, c2b, c3b, c3a, "junc_tris")
		s_acc = sb

func _emit_junction_marking(mark_c: Dictionary, md: Dictionary, dem_mesher: _DemMesher, acc: Dictionary) -> void:
	var pts: PackedVector3Array = _parse_polyline_xyz(md.get("points_xyz", md.get("points", [])), dem_mesher)
	if pts.size() < 2: return
	var hw: float = maxf(0.06, float(md.get("width_m", 0.16))) * 0.5
	var col: Color = COL_YELLOW if str(md.get("color", "white")).strip_edges().to_lower() == "yellow" else COL_WHITE
	var dashed: bool = bool(md.get("dashed", false)); var dash_m: float = maxf(0.5, float(md.get("dash_m", 3.0)))
	var period_m: float = maxf(dash_m + 0.5, float(md.get("period_m", 6.0)))
	var rights: PackedVector3Array = _compute_polyline_rights(pts); var lift: Vector3 = Vector3(0.0, MARK_LIFT_M, 0.0); var s_acc: float = 0.0
	for i: int in range(pts.size() - 1):
		var pa: Vector3 = pts[i]; var pb: Vector3 = pts[i + 1]; var seg_l: float = pa.distance_to(pb)
		if seg_l < 0.02: continue
		var ra: Vector3 = rights[i]; var rb: Vector3 = rights[i + 1]; var sa: float = s_acc; var sb: float = s_acc + seg_l
		var st: SurfaceTool = _get_st(mark_c, _tile_key(0.5 * (pa.x + pb.x), 0.5 * (pa.z + pb.z)))
		if not dashed:
			_Mesher.add_quad_oriented(st, pa - ra * hw + lift, pb - rb * hw + lift, pb + rb * hw + lift, pa + ra * hw + lift, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, Vector3.UP)
			_expand_quad(acc, pa, pb, pb, pa, "junc_tris")
		else:
			for k: int in range(int(floor(sa / period_m)), int(floor(sb / period_m)) + 1):
				var d0: float = maxf(sa, float(k) * period_m); var d1: float = minf(sb, float(k) * period_m + dash_m)
				if d1 - d0 < 0.15: continue
				var t0: float = (d0 - sa) / seg_l; var t1: float = (d1 - sa) / seg_l
				var p0: Vector3 = pa.lerp(pb, t0); var p1: Vector3 = pa.lerp(pb, t1)
				var r0: Vector3 = ra.lerp(rb, t0).normalized(); var r1: Vector3 = ra.lerp(rb, t1).normalized()
				_Mesher.add_quad_oriented(st, p0 - r0 * hw + lift, p1 - r1 * hw + lift, p1 + r1 * hw + lift, p0 + r0 * hw + lift, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, Vector3.UP)
				_expand_quad(acc, p0, p1, p1, p0, "junc_tris")
		s_acc = sb

# Part B — Automatic Concrete MSE Retaining Walls + Solid Bottom Deck for Elevated Approaches
func _build_elevated_approach_mse(
	root: Node3D, sector_id: String, sector_data: Dictionary,
	road_graph: _RoadGraph, dem_mesher: _DemMesher, road_mats: _Mats,
	apron_zones: Array[Dictionary], acc: Dictionary, stats: Dictionary
) -> void:
	if road_graph == null: return
	var edges: Array[Dictionary] = road_graph.get_sector_edges(sector_id)
	if edges.is_empty(): return
	var mse_c: Dictionary = {}; var col_mse: PackedVector3Array = PackedVector3Array()
	var water_y: float = _get_water_y(dem_mesher, sector_data)
	for ed: Dictionary in edges:
		if bool(ed.get("bridge", false)): continue
		var eid: String = str(ed["id"]); var sts: Array[Dictionary] = road_graph.generate_edge_stations(eid, MSE_STEP_M); var n: int = sts.size()
		if n < 2: continue
		var h_above: PackedFloat32Array = PackedFloat32Array(); h_above.resize(n)
		for i: int in range(n):
			var p: Vector3 = sts[i]["pos"] as Vector3; h_above[i] = p.y - _sample_base_y(dem_mesher, p.x, p.z)
		var seg_elev: PackedByteArray = PackedByteArray(); seg_elev.resize(n - 1); var any_elev: bool = false
		for i: int in range(n - 1):
			if maxf(h_above[i], h_above[i + 1]) > MSE_ELEV_THRESHOLD_M: seg_elev[i] = 1; any_elev = true
			else: seg_elev[i] = 0
		if not any_elev: continue
		for i: int in range(n - 1):
			if seg_elev[i] == 0: continue
			var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
			var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
			var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
			var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
			var hwa: float = float(a["width_m"]) * 0.5; var hwb: float = float(b["width_m"]) * 0.5
			var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"])
			var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
			var dp: Vector3 = pb - pa; var f_avg: Vector3 = dp.normalized() if dp.length_squared() > 1e-6 else (a["forward"] as Vector3)
			var st: SurfaceTool = _get_st(mse_c, _tile_key(0.5 * (pa.x + pb.x), 0.5 * (pa.z + pb.z)))
			var pv: float = 0.78 if (i % 2 == 0) else 0.72
			var c_wt: Color = Color(pv, pv - 0.01, pv - 0.03, 1.0); var c_wb: Color = Color(pv * 0.80, (pv - 0.01) * 0.80, (pv - 0.03) * 0.80, 1.0)
			var bot_a_min: float = minf(minf(_sample_base_y(dem_mesher, pa.x, pa.z), water_y), pa.y - 4.0) - 3.5
			var bot_b_min: float = minf(minf(_sample_base_y(dem_mesher, pb.x, pb.z), water_y), pb.y - 4.0) - 3.5
			for side: float in [-1.0, 1.0]:
				var wa_p: Vector3 = pa + ra * (side * (hwa + MSE_WALL_OFFSET_M)); var wb_p: Vector3 = pb + rb * (side * (hwb + MSE_WALL_OFFSET_M))
				var bot_a: float = minf(minf(_sample_base_y(dem_mesher, wa_p.x, wa_p.z), water_y), pa.y - 4.0) - 3.5
				var bot_b: float = minf(minf(_sample_base_y(dem_mesher, wb_p.x, wb_p.z), water_y), pb.y - 4.0) - 3.5
				bot_a_min = minf(bot_a_min, bot_a); bot_b_min = minf(bot_b_min, bot_b)
				if _is_mse_side_merged(road_graph, eid, 0.5 * (wa_p + wb_p), apron_zones): continue
				var top_a: float = pa.y - 0.03; var top_b: float = pb.y - 0.03
				var lip_a: float = top_a - MSE_COPING_H_M; var lip_b: float = top_b - MSE_COPING_H_M
				var cin_a: float = side * (hwa + MSE_WALL_OFFSET_M - MSE_COPING_W_M); var cin_b: float = side * (hwb + MSE_WALL_OFFSET_M - MSE_COPING_W_M)
				var ci_a: Vector3 = Vector3(pa.x + ra.x * cin_a, top_a, pa.z + ra.z * cin_a); var ci_b: Vector3 = Vector3(pb.x + rb.x * cin_b, top_b, pb.z + rb.z * cin_b)
				var co_a: Vector3 = Vector3(wa_p.x, top_a, wa_p.z); var co_b: Vector3 = Vector3(wb_p.x, top_b, wb_p.z)
				var lo_a: Vector3 = Vector3(wa_p.x, lip_a, wa_p.z); var lo_b: Vector3 = Vector3(wb_p.x, lip_b, wb_p.z)
				var bo_a: Vector3 = Vector3(wa_p.x, bot_a, wa_p.z); var bo_b: Vector3 = Vector3(wb_p.x, bot_b, wb_p.z)
				var out_n: Vector3 = r_avg * side; var u0: float = sa * 0.22; var u1: float = sb * 0.22
				var vh_a: float = maxf(0.5, lip_a - bot_a) * 0.22; var vh_b: float = maxf(0.5, lip_b - bot_b) * 0.22
				_Mesher.add_quad_oriented(st, ci_a, ci_b, co_b, co_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.15), Vector2(u0, 0.15), COL_MSE_COPE, COL_MSE_COPE, COL_MSE_COPE, COL_MSE_COPE, u_avg)
				_Mesher.add_quad_oriented(st, co_a, co_b, lo_b, lo_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.15), Vector2(u0, 0.15), COL_MSE_COPE, COL_MSE_COPE, c_wt, c_wt, out_n)
				_Mesher.add_quad_oriented(st, lo_a, lo_b, bo_b, bo_a, Vector2(u0, 0.15), Vector2(u1, 0.15), Vector2(u1, vh_b), Vector2(u0, vh_a), c_wt, c_wt, c_wb, c_wb, out_n)
				_expand_quad(acc, co_a, co_b, bo_b, bo_a, "mse_tris"); acc["mse_tris"] = int(acc["mse_tris"]) + 4
				if maxf(pa.y - _sample_ground_y(dem_mesher, wa_p.x, wa_p.z), pb.y - _sample_ground_y(dem_mesher, wb_p.x, wb_p.z)) > MSE_ELEV_THRESHOLD_M:
					var ot_a: Vector3 = Vector3(wa_p.x, pa.y + 1.30, wa_p.z); var ot_b: Vector3 = Vector3(wb_p.x, pb.y + 1.30, wb_p.z)
					var in_a: Vector3 = pa + ra * (side * (hwa + 0.02)); var in_b: Vector3 = pb + rb * (side * (hwb + 0.02))
					var ib_a: Vector3 = Vector3(in_a.x, pa.y - 0.15, in_a.z); var ib_b: Vector3 = Vector3(in_b.x, pb.y - 0.15, in_b.z)
					var it_a: Vector3 = Vector3(in_a.x, pa.y + 1.30, in_a.z); var it_b: Vector3 = Vector3(in_b.x, pb.y + 1.30, in_b.z)
					_Mesher.append_collision_quad(col_mse, bo_a, bo_b, ot_b, ot_a, out_n)
					_Mesher.append_collision_quad(col_mse, ib_a, it_a, it_b, ib_b, -out_n)
					_Mesher.append_collision_quad(col_mse, it_a, ot_a, ot_b, it_b, u_avg)
			var sl0: Vector3 = pa - ra * (hwa + 0.06) - ua * MSE_SOFFIT_DROP_M; var sr0: Vector3 = pa + ra * (hwa + 0.06) - ua * MSE_SOFFIT_DROP_M
			var sl1: Vector3 = pb - rb * (hwb + 0.06) - ub * MSE_SOFFIT_DROP_M; var sr1: Vector3 = pb + rb * (hwb + 0.06) - ub * MSE_SOFFIT_DROP_M
			_Mesher.add_quad_oriented(st, sl0, sr0, sr1, sl1, Vector2(sa * 0.2, 0.0), Vector2(sa * 0.2, 1.0), Vector2(sb * 0.2, 1.0), Vector2(sb * 0.2, 0.0), COL_MSE_SOFFIT, COL_MSE_SOFFIT, COL_MSE_SOFFIT, COL_MSE_SOFFIT, -u_avg)
			_expand_quad(acc, sl0, sr0, sr1, sl1, "mse_tris")
			if i == 0 or seg_elev[i - 1] == 0: _emit_end_diaphragm(st, pa, ra, hwa + MSE_WALL_OFFSET_M, pa.y - 0.03, bot_a_min, -f_avg, acc)
			if i == n - 2 or seg_elev[i + 1] == 0: _emit_end_diaphragm(st, pb, rb, hwb + MSE_WALL_OFFSET_M, pb.y - 0.03, bot_b_min, f_avg, acc)
	_commit_chunks(mse_c, road_mats.mat_median, "median", "ElevatedApproachMSE", root, _Mats.VIS_RANGE_INFINITE_M, true, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_Mesher.add_concave_collision_body(root, "ElevatedApproachMSECollision", col_mse, _GC.LAYER_STATIC_PROPS)

static func _emit_end_diaphragm(st: SurfaceTool, p: Vector3, r: Vector3, hw: float, top_y: float, bot_y: float, n_out: Vector3, acc: Dictionary) -> void:
	var lt: Vector3 = Vector3(p.x - r.x * hw, top_y, p.z - r.z * hw); var rt: Vector3 = Vector3(p.x + r.x * hw, top_y, p.z + r.z * hw)
	var rb: Vector3 = Vector3(p.x + r.x * hw, bot_y, p.z + r.z * hw); var lb: Vector3 = Vector3(p.x - r.x * hw, bot_y, p.z - r.z * hw)
	var u_w: float = hw * 0.44; var v_h: float = maxf(0.5, top_y - bot_y) * 0.22
	var c_b: Color = Color(COL_MSE_CAP.r * 0.80, COL_MSE_CAP.g * 0.80, COL_MSE_CAP.b * 0.80, 1.0)
	_Mesher.add_quad_oriented(st, lt, rt, rb, lb, Vector2(0.0, 0.0), Vector2(u_w, 0.0), Vector2(u_w, v_h), Vector2(0.0, v_h), COL_MSE_CAP, COL_MSE_CAP, c_b, c_b, n_out)
	_Mesher.add_quad_oriented(st, lt, lb, rb, rt, Vector2(0.0, 0.0), Vector2(0.0, v_h), Vector2(u_w, v_h), Vector2(u_w, 0.0), COL_MSE_CAP, c_b, c_b, COL_MSE_CAP, -n_out)
	_expand_quad(acc, lt, rt, rb, lb, "mse_tris"); acc["mse_tris"] = int(acc["mse_tris"]) + 2

static func _is_mse_side_merged(rg: _RoadGraph, eid: String, w_mid: Vector3, apron_zones: Array[Dictionary]) -> bool:
	if is_point_in_apron_zones(w_mid, apron_zones, MSE_MERGE_MAX_DY_M): return true
	var oth: Dictionary = rg.query_nearest_drivable_surface(Vector2(w_mid.x, w_mid.z), eid)
	if not bool(oth.get("found", false)) or bool(oth.get("bridge", false)): return false
	return float(oth.get("dist_m", INF)) <= float(oth.get("half_w", 4.0)) + MSE_MERGE_PAD_M and absf(float(oth.get("road_y", w_mid.y)) - w_mid.y) < MSE_MERGE_MAX_DY_M

# Geometry, Polyline & DemMesher Frozen-Interface Helpers
static func _sample_base_y(dem: RefCounted, x: float, z: float) -> float:
	if dem == null: return 0.0
	if dem.has_method("sample_base_terrain_y"): return float(dem.call("sample_base_terrain_y", x, z))
	if dem.has_method("sample_dem_raw_y"): return float(dem.call("sample_dem_raw_y", x, z))
	return float(dem.call("sample_ground_y", x, z)) if dem.has_method("sample_ground_y") else 0.0

static func _sample_ground_y(dem: RefCounted, x: float, z: float) -> float:
	if dem == null: return 0.0
	return float(dem.call("sample_ground_y", x, z)) if dem.has_method("sample_ground_y") else _sample_base_y(dem, x, z)

static func _get_water_y(dem: RefCounted, sector_data: Dictionary) -> float:
	if dem != null and dem.has_method("get_water_y_m"): return float(dem.call("get_water_y_m"))
	return float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M))

static func _parse_polygon_xyz(raw: Variant, dem: RefCounted, y_off: float = 0.0) -> PackedVector3Array:
	var out: PackedVector3Array = PackedVector3Array()
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array
			var p: Vector3 = Vector3(float(a[0]), float(a[1]) + y_off, float(a[2])) if a.size() >= 3 else Vector3(float(a[0]), _sample_base_y(dem, float(a[0]), float(a[1])) + y_off, float(a[1]))
			if out.is_empty() or Vector2(out[out.size() - 1].x - p.x, out[out.size() - 1].z - p.z).length_squared() > 0.0025: out.append(p)
	if out.size() >= 2 and Vector2(out[0].x - out[out.size() - 1].x, out[0].z - out[out.size() - 1].z).length_squared() <= 0.0025: out.remove_at(out.size() - 1)
	return out

static func _parse_polyline_xyz(raw: Variant, dem: RefCounted) -> PackedVector3Array:
	var out: PackedVector3Array = PackedVector3Array()
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array
			var p: Vector3 = Vector3(float(a[0]), float(a[1]), float(a[2])) if a.size() >= 3 else Vector3(float(a[0]), _sample_base_y(dem, float(a[0]), float(a[1])), float(a[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(p) > 0.0025: out.append(p)
	return out

static func _compute_polyline_rights(pts: PackedVector3Array) -> PackedVector3Array:
	var n: int = pts.size(); var out: PackedVector3Array = PackedVector3Array(); out.resize(n)
	for i: int in range(n):
		var d0: Vector3 = Vector3.ZERO; var d1: Vector3 = Vector3.ZERO
		if i > 0:
			var v0: Vector3 = Vector3(pts[i].x - pts[i - 1].x, 0.0, pts[i].z - pts[i - 1].z)
			if v0.length_squared() > 1e-6: d0 = v0.normalized()
		if i + 1 < n:
			var v1: Vector3 = Vector3(pts[i + 1].x - pts[i].x, 0.0, pts[i + 1].z - pts[i].z)
			if v1.length_squared() > 1e-6: d1 = v1.normalized()
		var fwd: Vector3 = (d0 + d1) if (d0.length_squared() > 0.0 and d1.length_squared() > 0.0) else (d1 if d1.length_squared() > 0.0 else d0)
		fwd = fwd.normalized() if fwd.length_squared() > 1e-6 else Vector3(0.0, 0.0, -1.0)
		var r: Vector3 = fwd.cross(Vector3.UP); r = r.normalized() if r.length_squared() > 1e-6 else Vector3.RIGHT
		if d0.length_squared() > 0.0 and d1.length_squared() > 0.0: r *= (1.0 / clampf(r.dot(d0.cross(Vector3.UP).normalized()), 0.72, 1.0))
		out[i] = r
	return out

static func _tile_key(x: float, z: float) -> String: return "t%d_%d" % [int(floor(x / TILE_SIZE_M)), int(floor(z / TILE_SIZE_M))]
static func _get_st(chunks: Dictionary, key: String) -> SurfaceTool:
	if not chunks.has(key):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); chunks[key] = st
	return chunks[key] as SurfaceTool
static func _commit_chunks(chunks: Dictionary, mat: Material, mat_key: String, prefix: String, parent: Node3D, vis_range: float, with_tangents: bool, stats: Dictionary, layer_mask: int = _GC.VISUAL_LAYER_WORLD) -> void:
	if chunks.is_empty(): return
	var keys: Array = chunks.keys(); keys.sort()
	for kv: Variant in keys:
		var tk: String = str(kv)
		var mi: MeshInstance3D = _Mesher.commit_mesh_instance(chunks[tk] as SurfaceTool, mat, mat_key, "%s_%s" % [prefix, tk], parent, vis_range, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, with_tangents, stats)
		if mi != null and layer_mask != _GC.VISUAL_LAYER_WORLD: mi.layers = layer_mask
static func _expand_quad(acc: Dictionary, a: Vector3, b: Vector3, c: Vector3, d: Vector3, tri_key: String) -> void:
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, c); _expand_pt(acc, d); acc[tri_key] = int(acc[tri_key]) + 2
static func _expand_pt(acc: Dictionary, p: Vector3) -> void:
	acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p); acc["has_aabb"] = true
