extends RefCounted

# Urban Ground Lots & Scenic Visual Roads Mesher for Real-World Map Engine v2 (v0.2.4).
# Builds unified 260 m 2D-tiled layers under "UrbanGroundLayers"
# (SHADOW_CASTING_SETTING_OFF, 0 orphan leaks, bsvn_mat_key rebindable):
#   (A) paved_lots   :
#       - Slope-Conforming Mode (DEFAULT): subdivides tris <= 12 m (depth < 8), samples
#         y = sample_ground_y + 0.085 m, 0.38 m ground-tucked perimeter skirt, and <= 8 m
#         subdivided markings at sample_ground_y + 0.110 m (0 hovering cliffs, 0 grass bleed).
#       - Flat Terrace Mode (flat_terrace == true or port_quay): exact level top_y, deep
#         concrete retaining/seawall skirt (>= 3.5 m below riverbed/water), and ONE unified
#         StaticBody3D ("UrbanFlatTerraceCollision", LAYER_ROAD_TERRAIN) for zero wheel sink.
#   (B) scenic_roads : Visual-only hem alleys, Belt-2 collectors & deep urban continuations
#                      lifted cleanly +0.080 m above the stamped Unified Surface Field with
#                      13 cm curbs, 2.2 m brick sidewalks, -0.45 m aprons & QCVN markings.

const _GC := preload("res://core/GameConstants.gd"); const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const TILE_SIZE_M: float = 260.0; const VIS_LOTS_M: float = 380.0; const VIS_MARKINGS_M: float = 300.0
const MARK_LIFT_M: float = 0.025; const LOT_CONFORM_SUBDIV_M: float = 12.0; const LOT_CONFORM_LIFT_M: float = 0.085
const LOT_CONFORM_MARK_LIFT_M: float = 0.110; const LOT_CONFORM_SKIRT_DROP_M: float = 0.38; const MARK_SUBDIV_M: float = 8.0
const SCENIC_LIFT_M: float = 0.080; const CURB_H_M: float = 0.13; const CURB_BEVEL_M: float = 0.12; const CURB_TOP_M: float = 0.14
const SIDEWALK_W_M: float = 2.20; const APRON_W_M: float = 1.35; const APRON_DROP_M: float = 0.45
const SCENIC_STEP_M: float = 8.0; const SKIRT_EDGE_SUBDIV_M: float = 24.0; const LOT_TRI_SUBDIV_M: float = 56.0
const COL_WHITE: Color = Color(0.95, 0.95, 0.92, 1.0); const COL_YELLOW: Color = Color(0.98, 0.78, 0.12, 1.0)
const COL_CURB_W: Color = Color(0.95, 0.95, 0.93, 1.0); const COL_CURB_B: Color = Color(0.18, 0.18, 0.20, 1.0)

func clear() -> void: pass

func build_urban_ground_layers(parent: Node3D, _sector_id: String, sector_data: Dictionary, dem_mesher: RefCounted, road_mats: RefCounted, stats: Dictionary) -> AABB:
	var root: Node3D = Node3D.new(); root.name = "UrbanGroundLayers"; parent.add_child(root)
	if not stats.has("estimated_world_draw_calls"): stats["estimated_world_draw_calls"] = 0
	var mats: Dictionary = _resolve_materials(road_mats)
	var buckets: Dictionary = {"conc": {}, "brick": {}, "asph": {}, "curb": {}, "mark": {}}
	var flat_col_faces: PackedVector3Array = PackedVector3Array()
	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "tris": 0}
	_build_paved_lots(sector_data, dem_mesher, buckets, flat_col_faces, acc)
	_build_scenic_roads(sector_data, dem_mesher, buckets, acc)
	_commit_chunks(buckets["conc"] as Dictionary, mats["yard_concrete"] as Material, "yard_concrete", "UrbanGround_Concrete", root, VIS_LOTS_M, true, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(buckets["brick"] as Dictionary, mats["vn_brick_sidewalk"] as Material, "vn_brick_sidewalk", "UrbanGround_Brick", root, VIS_LOTS_M, true, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(buckets["asph"] as Dictionary, mats["asphalt"] as Material, "asphalt", "UrbanGround_Asphalt", root, VIS_LOTS_M, true, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(buckets["curb"] as Dictionary, mats["curb"] as Material, "curb", "UrbanGround_Curb", root, VIS_LOTS_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	_commit_chunks(buckets["mark"] as Dictionary, mats["markings"] as Material, "markings", "UrbanGround_Markings", root, VIS_MARKINGS_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	if flat_col_faces.size() >= 3:
		_Mesher.add_concave_collision_body(root, "UrbanFlatTerraceCollision", flat_col_faces, _GC.LAYER_ROAD_TERRAIN)
	stats["urban_ground_triangles"] = int(stats.get("urban_ground_triangles", 0)) + int(acc["tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

# (A) Paved Lots (Slope-Conforming Default + Flat Terrace Mode w/ StaticBody3D Collision)
func _build_paved_lots(sector_data: Dictionary, dem: RefCounted, buckets: Dictionary, flat_col_faces: PackedVector3Array, acc: Dictionary) -> void:
	var raw_lots: Variant = sector_data.get("paved_lots", [])
	if not (raw_lots is Array) or (raw_lots as Array).is_empty(): return
	var conc_c: Dictionary = buckets["conc"] as Dictionary; var brick_c: Dictionary = buckets["brick"] as Dictionary
	var asph_c: Dictionary = buckets["asph"] as Dictionary; var curb_c: Dictionary = buckets["curb"] as Dictionary
	var mark_c: Dictionary = buckets["mark"] as Dictionary
	for lv: Variant in (raw_lots as Array):
		if not (lv is Dictionary): continue
		var d: Dictionary = lv as Dictionary
		var poly: PackedVector2Array = _parse_poly_xz(d.get("points_xz", d.get("polygon_xz", d.get("pts", []))))
		if poly.size() < 3: continue
		var kind: String = str(d.get("kind", "concrete_forecourt")).strip_edges().to_lower()
		var marking: String = str(d.get("marking", "none")).strip_edges().to_lower()
		var is_flat: bool = bool(d.get("flat_terrace", kind == "port_quay"))
		var skirt_m: float = maxf(3.5, float(d.get("skirt_m", 3.5))) if is_flat else LOT_CONFORM_SKIRT_DROP_M
		var top_y: float = (float(d["y"]) if d.has("y") else _resolve_lot_top_y(poly, dem)) if is_flat else 0.0
		var surf_c: Dictionary = conc_c; var uv_sc: float = 1.0 / 5.5; var top_col: Color = Color(0.96, 0.96, 0.95, 1.0)
		var edge_grime: bool = (kind == "concrete_forecourt" or kind == "port_quay")
		if kind == "brick_apron": surf_c = brick_c; uv_sc = 1.0; top_col = Color(0.98, 0.96, 0.95, 1.0)
		elif kind == "commercial_plaza": surf_c = brick_c; uv_sc = 1.0; top_col = Color(0.96, 0.95, 0.92, 1.0)
		elif kind == "asphalt_yard": surf_c = asph_c; uv_sc = 0.25; top_col = Color(0.96, 0.96, 0.96, 1.0)
		elif kind == "port_quay": surf_c = conc_c; uv_sc = 1.0 / 5.5; top_col = Color(0.86, 0.85, 0.82, 1.0)
		var tris_idx: PackedInt32Array = Geometry2D.triangulate_polygon(poly)
		if tris_idx.size() < 3: continue
		var y_cache: Dictionary = {}; var ti: int = 0
		while ti + 2 < tris_idx.size():
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, poly[tris_idx[ti]], poly[tris_idx[ti + 1]], poly[tris_idx[ti + 2]], is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, 0)
			ti += 3
		var out_sign: float = 1.0 if _poly_signed_area2(poly) >= 0.0 else -1.0
		_emit_lot_skirt(surf_c, poly, is_flat, kind == "port_quay", top_y, skirt_m, uv_sc, top_col, out_sign, dem, y_cache, acc)
		if kind == "port_quay" or marking == "container_lanes": _emit_quay_container_markings(mark_c, poly, is_flat, top_y + MARK_LIFT_M, out_sign, dem, acc)
		elif marking == "parking_bays": _emit_parking_bay_markings(mark_c, poly, is_flat, top_y + MARK_LIFT_M, out_sign, dem, acc)
		elif marking == "curb_border": _emit_lot_curb_border(curb_c, mark_c, poly, is_flat, top_y, out_sign, dem, acc)

func _emit_lot_top_tri(surf_c: Dictionary, flat_col_faces: PackedVector3Array, poly: PackedVector2Array, a2: Vector2, b2: Vector2, c2: Vector2, is_flat: bool, edge_grime: bool, top_y: float, dem: RefCounted, y_cache: Dictionary, uv_sc: float, top_col: Color, acc: Dictionary, depth: int) -> void:
	if is_flat and depth == 0:
		var fa: Vector3 = Vector3(a2.x, top_y, a2.y); var fb: Vector3 = Vector3(b2.x, top_y, b2.y); var fc: Vector3 = Vector3(c2.x, top_y, c2.y)
		if (fa - fc).cross(fa - fb).dot(Vector3.UP) >= 0.0: flat_col_faces.append(fa); flat_col_faces.append(fb); flat_col_faces.append(fc)
		else: flat_col_faces.append(fa); flat_col_faces.append(fc); flat_col_faces.append(fb)
	var lab: float = a2.distance_to(b2); var lbc: float = b2.distance_to(c2); var lca: float = c2.distance_to(a2)
	var max_edge: float = maxf(lab, maxf(lbc, lca))
	var need_split: bool = depth < (4 if is_flat else 8) and max_edge > (LOT_TRI_SUBDIV_M if is_flat else LOT_CONFORM_SUBDIV_M)
	var da: float = 0.0; var db: float = 0.0; var dc: float = 0.0
	if edge_grime:
		da = _dist_to_poly_edges(a2, poly); db = _dist_to_poly_edges(b2, poly); dc = _dist_to_poly_edges(c2, poly)
		if (not need_split) and depth < (5 if is_flat else 8) and max_edge > 5.5:
			var mn_d: float = minf(da, minf(db, dc)); var mx_d: float = maxf(da, maxf(db, dc))
			if (mn_d < 2.2 and mx_d >= 2.2): need_split = true
			elif mx_d < 2.2:
				var lm: Vector2 = ((a2 + b2) if (lab >= lbc and lab >= lca) else ((b2 + c2) if lbc >= lca else (c2 + a2))) * 0.5
				if _dist_to_poly_edges(lm, poly) > 0.35: need_split = true
	if need_split:
		if lab >= lbc and lab >= lca:
			var m: Vector2 = (a2 + b2) * 0.5
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, a2, m, c2, is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, depth + 1)
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, m, b2, c2, is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, depth + 1)
		elif lbc >= lca:
			var m: Vector2 = (b2 + c2) * 0.5
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, a2, b2, m, is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, depth + 1)
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, a2, m, c2, is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, depth + 1)
		else:
			var m: Vector2 = (c2 + a2) * 0.5
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, a2, b2, m, is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, depth + 1)
			_emit_lot_top_tri(surf_c, flat_col_faces, poly, m, b2, c2, is_flat, edge_grime, top_y, dem, y_cache, uv_sc, top_col, acc, depth + 1)
		return
	var st: SurfaceTool = _get_st(surf_c, _tile_key((a2.x + b2.x + c2.x) / 3.0, (a2.y + b2.y + c2.y) / 3.0))
	var ya: float = top_y if is_flat else (_sample_ground_cached(dem, y_cache, a2.x, a2.y) + LOT_CONFORM_LIFT_M)
	var yb: float = top_y if is_flat else (_sample_ground_cached(dem, y_cache, b2.x, b2.y) + LOT_CONFORM_LIFT_M)
	var yc: float = top_y if is_flat else (_sample_ground_cached(dem, y_cache, c2.x, c2.y) + LOT_CONFORM_LIFT_M)
	var va: Vector3 = Vector3(a2.x, ya, a2.y); var vb: Vector3 = Vector3(b2.x, yb, b2.y); var vc: Vector3 = Vector3(c2.x, yc, c2.y)
	var ca: Color = Color(top_col.r, top_col.g, top_col.b, clampf(da / 2.2, 0.15, 1.0)) if edge_grime else top_col
	var cb: Color = Color(top_col.r, top_col.g, top_col.b, clampf(db / 2.2, 0.15, 1.0)) if edge_grime else top_col
	var cc: Color = Color(top_col.r, top_col.g, top_col.b, clampf(dc / 2.2, 0.15, 1.0)) if edge_grime else top_col
	if (va - vc).cross(va - vb).dot(Vector3.UP) >= 0.0:
		_Mesher.push_tri_st(st, va, vb, vc, a2 * uv_sc, b2 * uv_sc, c2 * uv_sc, ca, cb, cc)
	else:
		_Mesher.push_tri_st(st, va, vc, vb, a2 * uv_sc, c2 * uv_sc, b2 * uv_sc, ca, cc, cb)
	_expand_pt(acc, va); _expand_pt(acc, vb); _expand_pt(acc, vc); acc["tris"] = int(acc["tris"]) + 1

func _emit_lot_skirt(surf_c: Dictionary, poly: PackedVector2Array, is_flat: bool, is_quay: bool, top_y: float, skirt_m: float, uv_sc: float, top_col: Color, out_sign: float, dem: RefCounted, y_cache: Dictionary, acc: Dictionary) -> void:
	var n: int = poly.size(); var c_top: Color = _shade(top_col, 0.82); var c_bot: Color = _shade(top_col, 0.62)
	var max_drop: float = maxf(skirt_m, 7.5); var u_acc: float = 0.0
	var edge_step: float = SKIRT_EDGE_SUBDIV_M if is_flat else LOT_CONFORM_SUBDIV_M
	var water_floor: float = (_get_water_y(dem) - 2.6) if is_quay else INF
	for i: int in range(n):
		var p0: Vector2 = poly[i]; var p1: Vector2 = poly[(i + 1) % n]; var seg: Vector2 = p1 - p0; var slen: float = seg.length()
		if slen < 0.15: continue
		var dir: Vector2 = seg / slen; var out_n: Vector3 = Vector3(dir.y * out_sign, 0.0, -dir.x * out_sign).normalized()
		var n_sub: int = maxi(1, int(ceil(slen / edge_step)))
		for k: int in range(n_sub):
			var a2: Vector2 = p0.lerp(p1, float(k) / float(n_sub)); var b2: Vector2 = p0.lerp(p1, float(k + 1) / float(n_sub))
			var sub_l: float = a2.distance_to(b2)
			var gya: float = _sample_ground_cached(dem, y_cache, a2.x, a2.y); var gyb: float = _sample_ground_cached(dem, y_cache, b2.x, b2.y)
			var ta_y: float; var tb_y: float; var ba_y: float; var bb_y: float; var drop_v: float
			if is_flat:
				var ref_bot: float = minf(minf(gya, gyb) - 0.35, water_floor)
				drop_v = clampf(maxf(skirt_m, top_y - ref_bot), skirt_m, max_drop)
				ta_y = top_y; tb_y = top_y; ba_y = top_y - drop_v; bb_y = top_y - drop_v
			else:
				ta_y = gya + LOT_CONFORM_LIFT_M; tb_y = gyb + LOT_CONFORM_LIFT_M
				ba_y = gya - LOT_CONFORM_SKIRT_DROP_M; bb_y = gyb - LOT_CONFORM_SKIRT_DROP_M
				drop_v = LOT_CONFORM_LIFT_M + LOT_CONFORM_SKIRT_DROP_M
			var st: SurfaceTool = _get_st(surf_c, _tile_key(0.5 * (a2.x + b2.x), 0.5 * (a2.y + b2.y)))
			var v0: Vector3 = Vector3(a2.x, ta_y, a2.y); var v1: Vector3 = Vector3(b2.x, tb_y, b2.y)
			var v2: Vector3 = Vector3(b2.x, bb_y, b2.y); var v3: Vector3 = Vector3(a2.x, ba_y, a2.y)
			_Mesher.add_quad_oriented(st, v0, v1, v2, v3, Vector2(u_acc * uv_sc, 0.0), Vector2((u_acc + sub_l) * uv_sc, 0.0), Vector2((u_acc + sub_l) * uv_sc, drop_v * uv_sc), Vector2(u_acc * uv_sc, drop_v * uv_sc), c_top, c_top, c_bot, c_bot, out_n)
			_expand_quad(acc, v0, v1, v2, v3); u_acc += sub_l

func _emit_quay_container_markings(mark_c: Dictionary, poly: PackedVector2Array, is_flat: bool, y_m: float, out_sign: float, dem: RefCounted, acc: Dictionary) -> void:
	_emit_inset_perimeter_stripe(mark_c, poly, is_flat, y_m, out_sign, 0.55, 0.28, COL_YELLOW, dem, acc)
	var axes: Array = _poly_major_axes(poly); var orig: Vector2 = axes[0] as Vector2; var e_u: Vector2 = axes[1] as Vector2; var e_v: Vector2 = axes[2] as Vector2
	var u0: float = float(axes[3]) + 2.2; var u1: float = float(axes[4]) - 2.2; var v0: float = float(axes[5]) + 2.2; var v1: float = float(axes[6]) - 2.2
	if u1 - u0 < 6.0 or v1 - v0 < 4.0: return
	var u_cur: float = u0
	while u_cur <= u1 + 0.1:
		_emit_clipped_stripe(mark_c, poly, orig + e_u * u_cur + e_v * v0, orig + e_u * u_cur + e_v * v1, is_flat, y_m, 0.18, COL_YELLOW, dem, acc)
		u_cur += 13.5
	var v_cur: float = v0
	while v_cur <= v1 + 0.1:
		_emit_clipped_stripe(mark_c, poly, orig + e_u * u0 + e_v * v_cur, orig + e_u * u1 + e_v * v_cur, is_flat, y_m, 0.16, COL_WHITE, dem, acc)
		v_cur += 6.4

func _emit_parking_bay_markings(mark_c: Dictionary, poly: PackedVector2Array, is_flat: bool, y_m: float, out_sign: float, dem: RefCounted, acc: Dictionary) -> void:
	_emit_inset_perimeter_stripe(mark_c, poly, is_flat, y_m, out_sign, 0.45, 0.16, COL_WHITE, dem, acc)
	var axes: Array = _poly_major_axes(poly); var orig: Vector2 = axes[0] as Vector2; var e_u: Vector2 = axes[1] as Vector2; var e_v: Vector2 = axes[2] as Vector2
	var u0: float = float(axes[3]) + 1.6; var u1: float = float(axes[4]) - 1.6; var v0: float = float(axes[5]) + 1.4; var v1: float = float(axes[6]) - 1.4
	if u1 - u0 < 5.0 or v1 - v0 < 5.5: return
	var bay_d: float = minf(7.2, (v1 - v0) * 0.42); var v_rows: Array[Vector2] = [Vector2(v0, v0 + bay_d)]
	if v1 - v0 >= bay_d * 2.0 + 5.5: v_rows.append(Vector2(v1 - bay_d, v1))
	for vr: Vector2 in v_rows:
		_emit_clipped_stripe(mark_c, poly, orig + e_u * u0 + e_v * vr.x, orig + e_u * u1 + e_v * vr.x, is_flat, y_m, 0.15, COL_YELLOW, dem, acc)
		_emit_clipped_stripe(mark_c, poly, orig + e_u * u0 + e_v * vr.y, orig + e_u * u1 + e_v * vr.y, is_flat, y_m, 0.15, COL_YELLOW, dem, acc)
		var u_cur: float = u0
		while u_cur <= u1 + 0.1:
			_emit_clipped_stripe(mark_c, poly, orig + e_u * u_cur + e_v * vr.x, orig + e_u * u_cur + e_v * vr.y, is_flat, y_m, 0.14, COL_WHITE, dem, acc)
			u_cur += 3.5

func _emit_lot_curb_border(curb_c: Dictionary, mark_c: Dictionary, poly: PackedVector2Array, is_flat: bool, top_y: float, out_sign: float, dem: RefCounted, acc: Dictionary) -> void:
	_emit_inset_perimeter_stripe(mark_c, poly, is_flat, top_y + MARK_LIFT_M, out_sign, 0.34, 0.14, COL_WHITE, dem, acc)
	var n: int = poly.size(); var dy: Vector3 = Vector3(0.0, CURB_H_M, 0.0)
	for i: int in range(n):
		var p0: Vector2 = poly[i]; var p1: Vector2 = poly[(i + 1) % n]; var seg: Vector2 = p1 - p0; var slen: float = seg.length()
		if slen < 0.25: continue
		var dir: Vector2 = seg / slen; var in_2: Vector2 = Vector2(-dir.y * out_sign, dir.x * out_sign)
		var out_n: Vector3 = Vector3(-in_2.x, 0.0, -in_2.y).normalized(); var n_sub: int = maxi(1, int(ceil(slen / 4.0)))
		for k: int in range(n_sub):
			var a2: Vector2 = p0.lerp(p1, float(k) / float(n_sub)); var b2: Vector2 = p0.lerp(p1, float(k + 1) / float(n_sub))
			var ai2: Vector2 = a2 + in_2 * 0.22; var bi2: Vector2 = b2 + in_2 * 0.22
			var yao: float = top_y if is_flat else (_sample_ground_y(dem, a2.x, a2.y) + LOT_CONFORM_LIFT_M)
			var ybo: float = top_y if is_flat else (_sample_ground_y(dem, b2.x, b2.y) + LOT_CONFORM_LIFT_M)
			var yai: float = top_y if is_flat else (_sample_ground_y(dem, ai2.x, ai2.y) + LOT_CONFORM_LIFT_M)
			var ybi: float = top_y if is_flat else (_sample_ground_y(dem, bi2.x, bi2.y) + LOT_CONFORM_LIFT_M)
			var st: SurfaceTool = _get_st(curb_c, _tile_key(0.5 * (a2.x + b2.x), 0.5 * (a2.y + b2.y)))
			var col: Color = COL_CURB_W if (k % 2 == 0) else COL_CURB_B
			var ao: Vector3 = Vector3(a2.x, yao + CURB_H_M, a2.y); var bo: Vector3 = Vector3(b2.x, ybo + CURB_H_M, b2.y)
			var ai: Vector3 = Vector3(ai2.x, yai + CURB_H_M, ai2.y); var bi: Vector3 = Vector3(bi2.x, ybi + CURB_H_M, bi2.y)
			_Mesher.add_quad_oriented(st, ao, bo, bi, ai, Vector2.ZERO, Vector2(1.0, 0.0), Vector2(1.0, 0.5), Vector2(0.0, 0.5), col, col, col, col, Vector3.UP)
			_Mesher.add_quad_oriented(st, ai - dy, bi - dy, bi, ai, Vector2.ZERO, Vector2(1.0, 0.0), Vector2(1.0, 0.5), Vector2(0.0, 0.5), col, col, col, col, -out_n)
			_Mesher.add_quad_oriented(st, ao - dy, bo - dy, bo, ao, Vector2.ZERO, Vector2(1.0, 0.0), Vector2(1.0, 0.5), Vector2(0.0, 0.5), col, col, col, col, out_n)
			_expand_quad(acc, ao - dy, bo - dy, bi, ai); acc["tris"] = int(acc["tris"]) + 4

# (B) Scenic Visual-Only Roads (Hem Alleys, Belt-2 Collectors & 220-280 m Continuations)
func _build_scenic_roads(sector_data: Dictionary, dem: RefCounted, buckets: Dictionary, acc: Dictionary) -> void:
	var raw_roads: Variant = sector_data.get("scenic_roads", [])
	if not (raw_roads is Array) or (raw_roads as Array).is_empty(): return
	var conc_c: Dictionary = buckets["conc"] as Dictionary; var asph_c: Dictionary = buckets["asph"] as Dictionary
	var curb_c: Dictionary = buckets["curb"] as Dictionary; var sw_c: Dictionary = buckets["brick"] as Dictionary
	var mark_c: Dictionary = buckets["mark"] as Dictionary
	var c_sw: Color = Color(0.98, 0.96, 0.95, 1.0); var c_apr_t: Color = Color(0.72, 0.71, 0.68, 1.0); var c_apr_b: Color = Color(0.56, 0.55, 0.52, 1.0)
	for rv: Variant in (raw_roads as Array):
		if not (rv is Dictionary): continue
		var d: Dictionary = rv as Dictionary
		var pts: PackedVector3Array = _parse_scenic_polyline(d.get("points_xyz", d.get("points_xz", d.get("pts", []))), dem)
		if pts.size() < 2: continue
		var kind: String = str(d.get("kind", "collector_asphalt")).strip_edges().to_lower()
		var def_w: float = 5.0 if kind == "alley_concrete" else (15.0 if kind == "arterial_4lane" else 9.0)
		var hw: float = clampf(float(d.get("width_m", def_w)), 2.5, 28.0) * 0.5
		var has_curbs: bool = bool(d.get("curbs", true)); var has_sw: bool = bool(d.get("sidewalks", true))
		var markings: String = str(d.get("markings", "none")).strip_edges().to_lower()
		var is_conc: bool = (kind == "alley_concrete"); var road_c: Dictionary = conc_c if is_conc else asph_c
		var uv_sc: float = (1.0 / 5.5) if is_conc else 0.25
		var c_edge: Color = Color(0.97, 0.97, 0.96, 1.0) if is_conc else Color(0.98, 0.98, 0.98, 1.0)
		var c_mid: Color = Color(0.94, 0.94, 0.93, 1.0) if is_conc else Color(0.93, 0.93, 0.93, 1.0)
		var rights: PackedVector3Array = _compute_polyline_rights(pts); var s_acc: float = 0.0
		for i: int in range(pts.size() - 1):
			var pa: Vector3 = pts[i]; var pb: Vector3 = pts[i + 1]; var seg_l: float = pa.distance_to(pb)
			if seg_l < 0.05: continue
			var ra: Vector3 = rights[i]; var rb: Vector3 = rights[i + 1]; var sa: float = s_acc; var sb: float = s_acc + seg_l
			var tk: String = _tile_key(0.5 * (pa.x + pb.x), 0.5 * (pa.z + pb.z)); var st_r: SurfaceTool = _get_st(road_c, tk)
			var la: Vector3 = pa - ra * hw; var lb: Vector3 = pb - rb * hw; var ra_p: Vector3 = pa + ra * hw; var rb_p: Vector3 = pb + rb * hw
			_Mesher.add_quad_oriented(st_r, la, lb, pb, pa, Vector2(-hw * uv_sc, sa * uv_sc), Vector2(-hw * uv_sc, sb * uv_sc), Vector2(0.0, sb * uv_sc), Vector2(0.0, sa * uv_sc), c_edge, c_edge, c_mid, c_mid, Vector3.UP)
			_Mesher.add_quad_oriented(st_r, pa, pb, rb_p, ra_p, Vector2(0.0, sa * uv_sc), Vector2(0.0, sb * uv_sc), Vector2(hw * uv_sc, sb * uv_sc), Vector2(hw * uv_sc, sa * uv_sc), c_mid, c_mid, c_edge, c_edge, Vector3.UP)
			_expand_quad(acc, la, lb, rb_p, ra_p); acc["tris"] = int(acc["tris"]) + 2
			var st_cb: SurfaceTool = _get_st(curb_c, tk) if has_curbs else null
			var st_sw: SurfaceTool = _get_st(sw_c, tk) if has_sw else null
			var st_ap: SurfaceTool = _get_st(conc_c, tk)
			var cb_col: Color = COL_CURB_W if (int(floor(sa / 2.5)) % 2 == 0) else COL_CURB_B
			var r_avg: Vector3 = (ra + rb).normalized()
			for side: float in [-1.0, 1.0]:
				var lat_out: float = hw; var y_out: float = 0.0
				if has_curbs:
					var c0a: Vector3 = pa + ra * (side * hw); var c0b: Vector3 = pb + rb * (side * hw)
					var c1a: Vector3 = pa + ra * (side * (hw + CURB_BEVEL_M)) + Vector3(0.0, CURB_H_M, 0.0)
					var c1b: Vector3 = pb + rb * (side * (hw + CURB_BEVEL_M)) + Vector3(0.0, CURB_H_M, 0.0)
					var c2a: Vector3 = pa + ra * (side * (hw + CURB_BEVEL_M + CURB_TOP_M)) + Vector3(0.0, CURB_H_M, 0.0)
					var c2b: Vector3 = pb + rb * (side * (hw + CURB_BEVEL_M + CURB_TOP_M)) + Vector3(0.0, CURB_H_M, 0.0)
					_Mesher.add_quad_oriented(st_cb, c0a, c0b, c1b, c1a, Vector2(sa * 0.4, 0.0), Vector2(sb * 0.4, 0.0), Vector2(sb * 0.4, 0.5), Vector2(sa * 0.4, 0.5), cb_col, cb_col, cb_col, cb_col, (-r_avg * side + Vector3.UP * 0.7).normalized())
					_Mesher.add_quad_oriented(st_cb, c1a, c1b, c2b, c2a, Vector2(sa * 0.4, 0.5), Vector2(sb * 0.4, 0.5), Vector2(sb * 0.4, 1.0), Vector2(sa * 0.4, 1.0), cb_col, cb_col, cb_col, cb_col, Vector3.UP)
					acc["tris"] = int(acc["tris"]) + 4; lat_out = hw + CURB_BEVEL_M + CURB_TOP_M; y_out = CURB_H_M
				if has_sw:
					var sw_y: float = y_out if has_curbs else 0.03
					var s0a: Vector3 = pa + ra * (side * lat_out) + Vector3(0.0, sw_y, 0.0); var s0b: Vector3 = pb + rb * (side * lat_out) + Vector3(0.0, sw_y, 0.0)
					var s1a: Vector3 = pa + ra * (side * (lat_out + SIDEWALK_W_M)) + Vector3(0.0, sw_y, 0.0); var s1b: Vector3 = pb + rb * (side * (lat_out + SIDEWALK_W_M)) + Vector3(0.0, sw_y, 0.0)
					_Mesher.add_quad_oriented(st_sw, s0a, s0b, s1b, s1a, Vector2(0.0, sa), Vector2(0.0, sb), Vector2(SIDEWALK_W_M, sb), Vector2(SIDEWALK_W_M, sa), c_sw, c_sw, c_sw, c_sw, Vector3.UP)
					_expand_quad(acc, s0a, s0b, s1b, s1a); lat_out += SIDEWALK_W_M; y_out = sw_y
				var a0a: Vector3 = pa + ra * (side * lat_out) + Vector3(0.0, y_out, 0.0); var a0b: Vector3 = pb + rb * (side * lat_out) + Vector3(0.0, y_out, 0.0)
				var a1a: Vector3 = pa + ra * (side * (lat_out + APRON_W_M)) + Vector3(0.0, y_out - APRON_DROP_M, 0.0)
				var a1b: Vector3 = pb + rb * (side * (lat_out + APRON_W_M)) + Vector3(0.0, y_out - APRON_DROP_M, 0.0)
				_Mesher.add_quad_oriented(st_ap, a0a, a0b, a1b, a1a, Vector2(0.0, sa * 0.18), Vector2(0.0, sb * 0.18), Vector2(APRON_W_M * 0.18, sb * 0.18), Vector2(APRON_W_M * 0.18, sa * 0.18), c_apr_t, c_apr_t, c_apr_b, c_apr_b, (r_avg * (side * 0.35) + Vector3.UP * 0.94).normalized())
				_expand_quad(acc, a0a, a0b, a1b, a1a)
			if markings != "none": _emit_scenic_markings(_get_st(mark_c, tk), pa, pb, ra, rb, hw, sa, sb, markings, acc)
			s_acc = sb

func _emit_scenic_markings(st: SurfaceTool, pa: Vector3, pb: Vector3, ra: Vector3, rb: Vector3, hw: float, sa: float, sb: float, mode: String, acc: Dictionary) -> void:
	if mode == "lanes_4":
		for s: float in [-1.0, 1.0]:
			_add_road_stripe(st, pa, pb, ra, rb, s * (hw - 0.30), 0.15, COL_WHITE, acc)
			_add_dashed_stripe(st, pa, pb, ra, rb, s * (hw * 0.5), 0.13, sa, sb, COL_WHITE, acc)
		_add_road_stripe(st, pa, pb, ra, rb, -0.14, 0.13, COL_YELLOW, acc)
		_add_road_stripe(st, pa, pb, ra, rb, 0.14, 0.13, COL_YELLOW, acc)
	elif mode == "center_dash":
		for s: float in [-1.0, 1.0]: _add_road_stripe(st, pa, pb, ra, rb, s * (hw - 0.22), 0.12, COL_WHITE, acc)
		_add_dashed_stripe(st, pa, pb, ra, rb, 0.0, 0.13, sa, sb, COL_WHITE, acc)

static func _add_dashed_stripe(st: SurfaceTool, pa: Vector3, pb: Vector3, ra: Vector3, rb: Vector3, lat: float, w_m: float, sa: float, sb: float, col: Color, acc: Dictionary) -> void:
	var seg_l: float = maxf(sb - sa, 1e-4)
	for k: int in range(int(floor(sa / 9.0)), int(floor(sb / 9.0)) + 1):
		var d0: float = maxf(sa, float(k) * 9.0); var d1: float = minf(sb, float(k) * 9.0 + 4.0)
		if d1 - d0 < 0.25: continue
		var t0: float = (d0 - sa) / seg_l; var t1: float = (d1 - sa) / seg_l
		_add_road_stripe(st, pa.lerp(pb, t0), pa.lerp(pb, t1), ra.lerp(rb, t0), ra.lerp(rb, t1), lat, w_m, col, acc)

# Geometry, Polygon & Material Helpers
func _emit_inset_perimeter_stripe(mark_c: Dictionary, poly: PackedVector2Array, is_flat: bool, y_m: float, out_sign: float, inset_m: float, width_m: float, col: Color, dem: RefCounted, acc: Dictionary) -> void:
	var n: int = poly.size(); var step_m: float = SKIRT_EDGE_SUBDIV_M if is_flat else MARK_SUBDIV_M
	for i: int in range(n):
		var p0: Vector2 = poly[i]; var p1: Vector2 = poly[(i + 1) % n]; var seg: Vector2 = p1 - p0; var slen: float = seg.length()
		if slen < inset_m * 2.0 + 0.4: continue
		var dir: Vector2 = seg / slen; var in_2: Vector2 = Vector2(-dir.y * out_sign, dir.x * out_sign)
		var ea: Vector2 = p0 + dir * inset_m + in_2 * inset_m; var eb: Vector2 = p1 - dir * inset_m + in_2 * inset_m
		var n_sub: int = maxi(1, int(ceil(ea.distance_to(eb) / step_m)))
		for k: int in range(n_sub): _emit_stripe_2d(mark_c, ea.lerp(eb, float(k) / float(n_sub)), ea.lerp(eb, float(k + 1) / float(n_sub)), is_flat, y_m, width_m, col, dem, acc)

func _emit_clipped_stripe(mark_c: Dictionary, poly: PackedVector2Array, a2: Vector2, b2: Vector2, is_flat: bool, y_m: float, width_m: float, col: Color, dem: RefCounted, acc: Dictionary) -> void:
	var slen: float = a2.distance_to(b2)
	if slen < 0.4: return
	var steps: int = clampi(int(ceil(slen / 4.0)), 2, 32); var in_run: bool = false; var run_a: Vector2 = a2; var prev_p: Vector2 = a2
	for k: int in range(steps + 1):
		var p: Vector2 = a2.lerp(b2, float(k) / float(steps)); var inside: bool = Geometry2D.is_point_in_polygon(p, poly)
		if inside and not in_run: run_a = p; in_run = true
		elif (not inside) and in_run:
			if run_a.distance_to(prev_p) >= 0.6: _emit_stripe_2d(mark_c, run_a, prev_p, is_flat, y_m, width_m, col, dem, acc)
			in_run = false
		prev_p = p
	if in_run and run_a.distance_to(b2) >= 0.6: _emit_stripe_2d(mark_c, run_a, b2, is_flat, y_m, width_m, col, dem, acc)

func _emit_stripe_2d(mark_c: Dictionary, a2: Vector2, b2: Vector2, is_flat: bool, y_m: float, width_m: float, col: Color, dem: RefCounted, acc: Dictionary) -> void:
	var seg: Vector2 = b2 - a2; var slen: float = seg.length()
	if slen < 0.15: return
	var perp: Vector2 = Vector2(-seg.y, seg.x) * (width_m * 0.5 / slen)
	var n_sub: int = 1 if is_flat else maxi(1, int(ceil(slen / MARK_SUBDIV_M)))
	for k: int in range(n_sub):
		var sa2: Vector2 = a2 if n_sub == 1 else a2.lerp(b2, float(k) / float(n_sub))
		var sb2: Vector2 = b2 if n_sub == 1 else a2.lerp(b2, float(k + 1) / float(n_sub))
		var p0: Vector2 = sa2 - perp; var p1: Vector2 = sb2 - perp; var p2: Vector2 = sb2 + perp; var p3: Vector2 = sa2 + perp
		var y0: float = y_m if is_flat else (_sample_ground_y(dem, p0.x, p0.y) + LOT_CONFORM_MARK_LIFT_M)
		var y1: float = y_m if is_flat else (_sample_ground_y(dem, p1.x, p1.y) + LOT_CONFORM_MARK_LIFT_M)
		var y2: float = y_m if is_flat else (_sample_ground_y(dem, p2.x, p2.y) + LOT_CONFORM_MARK_LIFT_M)
		var y3: float = y_m if is_flat else (_sample_ground_y(dem, p3.x, p3.y) + LOT_CONFORM_MARK_LIFT_M)
		var st: SurfaceTool = _get_st(mark_c, _tile_key(0.5 * (sa2.x + sb2.x), 0.5 * (sa2.y + sb2.y)))
		var v0: Vector3 = Vector3(p0.x, y0, p0.y); var v1: Vector3 = Vector3(p1.x, y1, p1.y)
		var v2: Vector3 = Vector3(p2.x, y2, p2.y); var v3: Vector3 = Vector3(p3.x, y3, p3.y)
		_Mesher.add_quad_oriented(st, v0, v1, v2, v3, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, Vector3.UP)
		_expand_quad(acc, v0, v1, v2, v3)

static func _add_road_stripe(st: SurfaceTool, pa: Vector3, pb: Vector3, ra: Vector3, rb: Vector3, lat: float, w_m: float, col: Color, acc: Dictionary) -> void:
	var hw: float = w_m * 0.5; var dy: Vector3 = Vector3(0.0, MARK_LIFT_M, 0.0)
	_Mesher.add_quad_oriented(st, pa + ra * (lat - hw) + dy, pb + rb * (lat - hw) + dy, pb + rb * (lat + hw) + dy, pa + ra * (lat + hw) + dy, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, Vector3.UP)
	acc["tris"] = int(acc["tris"]) + 2

static func _parse_poly_xz(raw: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array; var p: Vector2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(p) > 0.04: out.append(p)
	if out.size() >= 2 and out[0].distance_squared_to(out[out.size() - 1]) <= 0.04: out.remove_at(out.size() - 1)
	return out

static func _parse_scenic_polyline(raw: Variant, dem: RefCounted) -> PackedVector3Array:
	var out: PackedVector3Array = PackedVector3Array()
	if not (raw is Array) or (raw as Array).size() < 2: return out
	var ctrl: Array[Dictionary] = []
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array; var has_y: bool = a.size() >= 3
			var x: float = float(a[0]); var z: float = float(a[2]) if has_y else float(a[1])
			var gy: float = _sample_ground_y(dem, x, z) + SCENIC_LIFT_M
			var p3: Vector3 = Vector3(x, maxf(float(a[1]), gy) if has_y else gy, z)
			if ctrl.is_empty() or (ctrl[ctrl.size() - 1]["p"] as Vector3).distance_squared_to(p3) > 0.09: ctrl.append({"p": p3, "has_y": has_y})
	if ctrl.size() < 2: return out
	for i: int in range(ctrl.size() - 1):
		var a3: Vector3 = ctrl[i]["p"] as Vector3; var b3: Vector3 = ctrl[i + 1]["p"] as Vector3
		var both_y: bool = bool(ctrl[i]["has_y"]) and bool(ctrl[i + 1]["has_y"])
		var n_sub: int = maxi(1, int(ceil(a3.distance_to(b3) / SCENIC_STEP_M)))
		for k: int in range(n_sub + 1 if i == ctrl.size() - 2 else n_sub):
			var p: Vector3 = a3.lerp(b3, float(k) / float(n_sub))
			if k > 0 and k < n_sub:
				var gy: float = _sample_ground_y(dem, p.x, p.z) + SCENIC_LIFT_M
				p.y = maxf(p.y, gy) if both_y else gy
			out.append(p)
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
		if d0.length_squared() > 0.0 and d1.length_squared() > 0.0:
			r *= (1.0 / clampf(r.dot(d0.cross(Vector3.UP).normalized()), 0.74, 1.0))
		out[i] = r
	return out

static func _dist_to_poly_edges(pt: Vector2, poly: PackedVector2Array) -> float:
	var best_sq: float = INF; var n: int = poly.size()
	for i: int in range(n):
		best_sq = minf(best_sq, pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])))
	return sqrt(best_sq)

static func _poly_signed_area2(poly: PackedVector2Array) -> float:
	var n: int = poly.size(); var s: float = 0.0
	for i: int in range(n): var a: Vector2 = poly[i]; var b: Vector2 = poly[(i + 1) % n]; s += a.x * b.y - b.x * a.y
	return s

static func _poly_major_axes(poly: PackedVector2Array) -> Array:
	var best_len: float = -1.0; var e_u: Vector2 = Vector2.RIGHT; var orig: Vector2 = poly[0]; var n: int = poly.size()
	for i: int in range(n):
		var seg: Vector2 = poly[(i + 1) % n] - poly[i]; var l: float = seg.length()
		if l > best_len: best_len = l; e_u = seg / maxf(l, 1e-5); orig = poly[i]
	var e_v: Vector2 = Vector2(-e_u.y, e_u.x); var u0: float = INF; var u1: float = -INF; var v0: float = INF; var v1: float = -INF
	for p: Vector2 in poly:
		var d: Vector2 = p - orig; var u: float = d.dot(e_u); var v: float = d.dot(e_v)
		u0 = minf(u0, u); u1 = maxf(u1, u); v0 = minf(v0, v); v1 = maxf(v1, v)
	return [orig, e_u, e_v, u0, u1, v0, v1]

static func _resolve_lot_top_y(poly: PackedVector2Array, dem: RefCounted) -> float:
	var max_y: float = -INF
	for p: Vector2 in poly: max_y = maxf(max_y, _sample_ground_y(dem, p.x, p.y))
	return (max_y if is_finite(max_y) else 0.0) + 0.08

static func _resolve_materials(road_mats: RefCounted) -> Dictionary:
	return {
		"yard_concrete": _get_mat(road_mats, "yard_concrete", Color(0.62, 0.61, 0.58)),
		"vn_brick_sidewalk": _get_mat(road_mats, "vn_brick_sidewalk", Color(0.74, 0.52, 0.46)),
		"asphalt": _get_mat(road_mats, "asphalt", Color(0.28, 0.29, 0.31)),
		"curb": _get_mat(road_mats, "curb", Color(0.76, 0.75, 0.72)),
		"markings": _get_mat(road_mats, "markings", Color.WHITE),
	}

static func _get_mat(road_mats: RefCounted, key: String, fb_col: Color) -> Material:
	if road_mats != null and road_mats.has_method("get_material_by_key"):
		var m: Variant = road_mats.call("get_material_by_key", key)
		if m is Material: return m as Material
		if key == "vn_brick_sidewalk" and road_mats.has_method("make_vn_brick_sidewalk_material"):
			return road_mats.call("make_vn_brick_sidewalk_material") as Material
	return _Mats.make_simple_mat(fb_col, 0.84, 0.0, false)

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
static func _expand_quad(acc: Dictionary, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, c); _expand_pt(acc, d); acc["tris"] = int(acc["tris"]) + 2
static func _expand_pt(acc: Dictionary, p: Vector3) -> void:
	acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p); acc["has_aabb"] = true
static func _shade(c: Color, mult: float) -> Color: return Color(clampf(c.r * mult, 0.0, 1.0), clampf(c.g * mult, 0.0, 1.0), clampf(c.b * mult, 0.0, 1.0), 1.0)
static func _sample_ground_y(dem: RefCounted, x: float, z: float) -> float:
	return float(dem.call("sample_ground_y", x, z)) if (dem != null and dem.has_method("sample_ground_y")) else 0.0
static func _sample_ground_cached(dem: RefCounted, cache: Dictionary, x: float, z: float) -> float:
	var k: Vector2i = Vector2i(int(round(x * 10.0)), int(round(z * 10.0)))
	if not cache.has(k): cache[k] = _sample_ground_y(dem, x, z)
	return float(cache[k])
static func _get_water_y(dem: RefCounted) -> float:
	return float(dem.call("get_water_y_m")) if (dem != null and dem.has_method("get_water_y_m")) else 1.8
