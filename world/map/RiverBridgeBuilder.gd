extends RefCounted

# River Water Surface & Modular Bridge Span Builder for Map Engine v2 (v0.2.0 — ADR-0008).
# - River Water: Triangulated/subdivided OSM river polygons with vn_river_water.gdshader,
#   alluvial/turquoise vertex tint (tint_rgb / tint) + bank foam (COLOR.a), 0 SubViewports.
# - Bridges (e.g. Cau Dong Nai 453 m = 6 x 75.5 m): Modular GLB placement along exact parabolic
#   curve (with procedural box-girder/pier/railing fallback) + exact 1:1 StaticBody3D collision
#   (LAYER_ROAD_TERRAIN deck + LAYER_STATIC_PROPS guard railings).

const _GC := preload("res://core/GameConstants.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")
const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")

const DEFAULT_BRIDGE_GLB: String = ""
const DEFAULT_WATER_Y_M: float = 1.8
const ALLUVIAL_TINT: Color = Color(0.24, 0.28, 0.20, 0.0)
const TURQUOISE_TINT: Color = Color(0.11, 0.36, 0.40, 0.0)
const FOAM_BAND_M: float = 14.0
const WATER_SUBDIV_EDGE_M: float = 34.0
const BRIDGE_COL_STEP_M: float = 4.0
const BRIDGE_RAIL_H_M: float = 1.30


func build_rivers_and_bridges(
	parent: Node3D,
	sector_id: String,
	sector_data: Dictionary,
	road_graph: _RoadGraph,
	road_mats: _Mats,
	mat_river_water: Material,
	out_lamps: PackedVector3Array,
	stats: Dictionary
) -> PackedVector3Array:
	var root_node: Node3D = Node3D.new()
	root_node.name = "RiversAndBridges"
	parent.add_child(root_node)
	_build_river_water_meshes(root_node, sector_data, mat_river_water, stats)
	return _build_bridges(root_node, sector_id, sector_data, road_graph, road_mats, out_lamps, stats)


func _build_river_water_meshes(parent: Node3D, sector_data: Dictionary, mat_water: Material, stats: Dictionary) -> void:
	var raw_polys: Variant = sector_data.get("river_polygons", sector_data.get("water_features", []))
	if not (raw_polys is Array) or (raw_polys as Array).is_empty():
		return
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var water_tris: int = 0
	var def_wy: float = float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M))

	for pv: Variant in (raw_polys as Array):
		if not (pv is Dictionary):
			continue
		var pd: Dictionary = pv as Dictionary
		var poly: PackedVector2Array = _clean_polygon_xz(pd.get("points_xz", pd.get("polygon_xz", pd.get("xz", []))))
		if poly.size() < 3:
			continue
		var wy: float = float(pd.get("water_y_m", def_wy))
		var tint: Color = _parse_water_tint(pd.get("tint_rgb", pd.get("tint", "alluvial")))
		var tris_idx: PackedInt32Array = Geometry2D.triangulate_polygon(poly)
		if tris_idx.size() >= 3:
			var i: int = 0
			while i + 2 < tris_idx.size():
				water_tris += _emit_water_tri(st, poly[tris_idx[i]], poly[tris_idx[i + 1]], poly[tris_idx[i + 2]], wy, tint, poly, 0)
				i += 3
		else:
			water_tris += _emit_water_grid_fallback(st, poly, wy, tint)

	if water_tris > 0:
		_Mesher.commit_mesh_instance(
			st, mat_water, "river_water", "RiverWaterSurface", parent,
			_Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, stats
		)
		stats["water_triangles"] = int(stats.get("water_triangles", 0)) + water_tris


func _emit_water_tri(st: SurfaceTool, a: Vector2, b: Vector2, c: Vector2, wy: float, tint: Color, poly: PackedVector2Array, depth: int) -> int:
	if depth < 2 and maxf(a.distance_to(b), maxf(b.distance_to(c), c.distance_to(a))) > WATER_SUBDIV_EDGE_M:
		var mab: Vector2 = (a + b) * 0.5
		var mbc: Vector2 = (b + c) * 0.5
		var mca: Vector2 = (c + a) * 0.5
		return (
			_emit_water_tri(st, a, mab, mca, wy, tint, poly, depth + 1)
			+ _emit_water_tri(st, mab, b, mbc, wy, tint, poly, depth + 1)
			+ _emit_water_tri(st, mca, mbc, c, wy, tint, poly, depth + 1)
			+ _emit_water_tri(st, mab, mbc, mca, wy, tint, poly, depth + 1)
		)
	var va: Vector3 = Vector3(a.x, wy, a.y)
	var vb: Vector3 = Vector3(b.x, wy, b.y)
	var vc: Vector3 = Vector3(c.x, wy, c.y)
	var ca: Color = _water_vcol(a, tint, poly)
	var cb: Color = _water_vcol(b, tint, poly)
	var cc: Color = _water_vcol(c, tint, poly)
	if (va - vc).cross(va - vb).dot(Vector3.UP) >= 0.0:
		_Mesher.push_tri_st(st, va, vb, vc, a * 0.05, b * 0.05, c * 0.05, ca, cb, cc)
	else:
		_Mesher.push_tri_st(st, va, vc, vb, a * 0.05, c * 0.05, b * 0.05, ca, cc, cb)
	return 1


func _emit_water_grid_fallback(st: SurfaceTool, poly: PackedVector2Array, wy: float, tint: Color) -> int:
	var bmin: Vector2 = Vector2(INF, INF)
	var bmax: Vector2 = Vector2(-INF, -INF)
	for p: Vector2 in poly:
		bmin = Vector2(minf(bmin.x, p.x), minf(bmin.y, p.y))
		bmax = Vector2(maxf(bmax.x, p.x), maxf(bmax.y, p.y))
	var cols: int = clampi(int(ceil((bmax.x - bmin.x) / 24.0)), 1, 96)
	var rows: int = clampi(int(ceil((bmax.y - bmin.y) / 24.0)), 1, 96)
	var dx: float = (bmax.x - bmin.x) / float(cols)
	var dz: float = (bmax.y - bmin.y) / float(rows)
	var tris: int = 0
	for iz: int in range(rows):
		for ix: int in range(cols):
			var p00: Vector2 = Vector2(bmin.x + float(ix) * dx, bmin.y + float(iz) * dz)
			var p10: Vector2 = p00 + Vector2(dx, 0.0)
			var p11: Vector2 = p00 + Vector2(dx, dz)
			var p01: Vector2 = p00 + Vector2(0.0, dz)
			if not Geometry2D.is_point_in_polygon((p00 + p11) * 0.5, poly):
				continue
			_Mesher.add_quad_oriented(
				st, Vector3(p00.x, wy, p00.y), Vector3(p01.x, wy, p01.y), Vector3(p11.x, wy, p11.y), Vector3(p10.x, wy, p10.y),
				p00 * 0.05, p01 * 0.05, p11 * 0.05, p10 * 0.05,
				_water_vcol(p00, tint, poly), _water_vcol(p01, tint, poly), _water_vcol(p11, tint, poly), _water_vcol(p10, tint, poly), Vector3.UP
			)
			tris += 2
	return tris


func _build_bridges(
	parent: Node3D, sector_id: String, sector_data: Dictionary,
	road_graph: _RoadGraph, road_mats: _Mats, out_lamps: PackedVector3Array, stats: Dictionary
) -> PackedVector3Array:
	var specs: Array[Dictionary] = _collect_bridge_specs(sector_id, sector_data, road_graph)
	if specs.is_empty():
		return out_lamps
	var bridges_root: Node3D = Node3D.new()
	bridges_root.name = "ModularBridges"
	parent.add_child(bridges_root)

	for b_idx: int in range(specs.size()):
		var sp: Dictionary = specs[b_idx]
		var eid: String = str(sp.get("edge_id", ""))
		var s0: float = float(sp["s_start_m"])
		var s1: float = float(sp["s_end_m"])
		# Normalize global s_m -> local edge s_m when edge_id is explicitly bound
		if not eid.is_empty() and not road_graph.get_edge_meta(eid).is_empty():
			var em: Dictionary = road_graph.get_edge_meta(eid)
			var elen: float = float(em["length_m"])
			if s1 > elen + 1.0:
				s0 = 0.0
				s1 = elen
		var len_m: float = maxf(10.0, s1 - s0)
		var span_cnt: int = clampi(int(sp.get("span_count", maxi(1, int(round(len_m / 75.5))))), 1, 24)
		var deck_w: float = float(sp.get("deck_width_m", 20.0))
		var wy: float = float(sp.get("water_y_m", DEFAULT_WATER_Y_M))
		var glb_path: String = str(sp.get("glb_path", DEFAULT_BRIDGE_GLB)).strip_edges()
		var emit_deck: bool = bool(sp.get("emit_procedural_deck", true))
		var emit_piers: bool = bool(sp.get("emit_procedural_piers", true))
		var emit_rails: bool = bool(sp.get("emit_procedural_rails", true))

		var bnode: Node3D = Node3D.new()
		bnode.name = "Bridge_%d" % b_idx
		bridges_root.add_child(bnode)

		var used_glb: bool = false
		if not glb_path.is_empty() and ResourceLoader.exists(glb_path):
			used_glb = _place_bridge_glb_spans(bnode, road_graph, eid, s0, s1, span_cnt, glb_path, stats)
		if not used_glb:
			_build_procedural_bridge(bnode, road_graph, eid, s0, s1, span_cnt, deck_w, wy, road_mats, stats, emit_deck, emit_piers, emit_rails)
		_build_bridge_collision(bnode, b_idx, road_graph, eid, s0, s1, deck_w)

		var lstep: float = maxf(36.0, len_m / float(maxi(span_cnt * 2, 2)))
		var ls: float = s0 + lstep * 0.5
		while ls < s1 - 8.0:
			var smp: Dictionary = _sample_bridge(road_graph, eid, ls)
			var p: Vector3 = smp["pos"] as Vector3
			var r: Vector3 = smp["right"] as Vector3
			var u: Vector3 = smp["up"] as Vector3
			out_lamps.append(p + r * (deck_w * 0.44) + u * 7.6)
			out_lamps.append(p - r * (deck_w * 0.44) + u * 7.6)
			ls += lstep
	return out_lamps


func _place_bridge_glb_spans(parent: Node3D, rg: _RoadGraph, eid: String, s0: float, s1: float, span_cnt: int, glb_path: String, stats: Dictionary) -> bool:
	var res: Resource = ResourceLoader.load(glb_path)
	if not (res is PackedScene):
		return false
	var packed: PackedScene = res as PackedScene
	var probe: Node = packed.instantiate()
	if not (probe is Node3D):
		if probe != null:
			probe.free()
		return false
	var mod_len: float = maxf(_hierarchy_aabb(probe as Node3D).size.z, 10.0)
	probe.free()
	var ds: float = (s1 - s0) / float(span_cnt)

	for i: int in range(span_cnt):
		var pa: Vector3 = _sample_bridge(rg, eid, s0 + float(i) * ds)["pos"] as Vector3
		var pb: Vector3 = _sample_bridge(rg, eid, s0 + float(i + 1) * ds)["pos"] as Vector3
		var chord: Vector3 = pb - pa
		var clen: float = maxf(chord.length(), 1.0)
		var fwd: Vector3 = chord / clen
		var rv: Vector3 = fwd.cross(Vector3.UP)
		rv = rv.normalized() if rv.length_squared() > 1e-6 else Vector3.RIGHT
		var inst: Node3D = packed.instantiate() as Node3D
		if inst == null:
			continue
		inst.name = "BridgeSpan_%d" % i
		var basis: Basis = Basis(rv, rv.cross(fwd).normalized(), -fwd).orthonormalized()
		inst.transform = Transform3D(basis.scaled_local(Vector3(1.0, 1.0, clampf(clen / mod_len, 0.5, 2.0))), (pa + pb) * 0.5)
		_set_glb_lod(inst, 780.0)
		parent.add_child(inst)
		stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + 2
	return true


func _build_procedural_bridge(
	parent: Node3D, rg: _RoadGraph, eid: String, s0: float, s1: float,
	span_cnt: int, deck_w: float, wy: float, road_mats: _Mats, stats: Dictionary,
	emit_deck: bool = true, emit_piers: bool = true, emit_rails: bool = true
) -> void:
	var st_c: SurfaceTool = SurfaceTool.new()
	var st_s: SurfaceTool = SurfaceTool.new()
	st_c.begin(Mesh.PRIMITIVE_TRIANGLES)
	st_s.begin(Mesh.PRIMITIVE_TRIANGLES)
	var has_concrete: bool = false
	var has_steel: bool = false
	var c_g: Color = Color(0.74, 0.73, 0.70, 1.0)
	var c_p: Color = Color(0.66, 0.65, 0.62, 1.0)
	var c_r: Color = Color(0.80, 0.83, 0.86, 1.0)
	var hw: float = deck_w * 0.5
	var g_depth: float = 2.65
	var g_hw: float = hw - 0.85

	if emit_deck or emit_rails:
		var sts: Array[Dictionary] = []
		var s: float = s0
		while s < s1 - 0.2:
			sts.append(_sample_bridge(rg, eid, s))
			s += 6.0
		sts.append(_sample_bridge(rg, eid, s1))

		for i: int in range(sts.size() - 1):
			var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
			var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
			var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
			var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
			var r_avg: Vector3 = (ra + rb).normalized()
			if emit_deck:
				var bl0: Vector3 = pa - ra * g_hw - ua * g_depth; var br0: Vector3 = pa + ra * g_hw - ua * g_depth
				var bl1: Vector3 = pb - rb * g_hw - ub * g_depth; var br1: Vector3 = pb + rb * g_hw - ub * g_depth
				var tl0: Vector3 = pa - ra * hw - ua * 0.08; var tr0: Vector3 = pa + ra * hw - ua * 0.08
				var tl1: Vector3 = pb - rb * hw - ub * 0.08; var tr1: Vector3 = pb + rb * hw - ub * 0.08
				var z0: Vector2 = Vector2.ZERO
				_Mesher.add_quad_oriented(st_c, bl0, br0, br1, bl1, z0, z0, z0, z0, c_g, c_g, c_g, c_g, Vector3.DOWN)
				_Mesher.add_quad_oriented(st_c, bl0, tl0, tl1, bl1, z0, z0, z0, z0, c_g, c_g, c_g, c_g, -r_avg)
				_Mesher.add_quad_oriented(st_c, br0, br1, tr1, tr0, z0, z0, z0, z0, c_g, c_g, c_g, c_g, r_avg)
				has_concrete = true
			if emit_rails:
				for side: float in [-1.0, 1.0]:
					var rp0: Vector3 = pa + ra * (side * (hw - 0.14))
					var rp1: Vector3 = pb + rb * (side * (hw - 0.14))
					var mp: Vector3 = (rp0 + rp1) * 0.5
					var sl: float = rp0.distance_to(rp1) + 0.04
					var sf: Vector3 = (rp1 - rp0).normalized()
					_Guardrails._emit_box_to_st(st_c, mp + ua * 0.18, r_avg, Vector3.UP, sf, Vector3(0.32, 0.36, sl), c_g)
					_Guardrails._emit_box_to_st(st_s, mp + ua * 0.68, r_avg, Vector3.UP, sf, Vector3(0.10, 0.10, sl), c_r)
					_Guardrails._emit_box_to_st(st_s, mp + ua * 1.12, r_avg, Vector3.UP, sf, Vector3(0.12, 0.10, sl), c_r)
					_Guardrails._emit_box_to_st(st_s, rp0 + ua * 0.72, ra, Vector3.UP, a["forward"] as Vector3, Vector3(0.11, 0.86, 0.11), c_r)
				has_concrete = true
				has_steel = true

	if emit_piers:
		var ds: float = (s1 - s0) / float(span_cnt)
		for pi: int in range(1, span_cnt):
			var smp: Dictionary = _sample_bridge(rg, eid, s0 + float(pi) * ds)
			var p: Vector3 = smp["pos"] as Vector3; var rv: Vector3 = smp["right"] as Vector3; var fv: Vector3 = smp["forward"] as Vector3
			var top_y: float = p.y - g_depth + 0.15; var bot_y: float = wy - 4.0
			var ph: float = maxf(3.0, top_y - bot_y)
			_Guardrails._emit_box_to_st(st_c, Vector3(p.x, top_y - 0.65, p.z), rv, Vector3.UP, fv, Vector3(deck_w - 1.4, 1.3, 3.0), c_p)
			for px: float in [-hw * 0.48, hw * 0.48]:
				_Guardrails._emit_box_to_st(st_c, Vector3(p.x, bot_y + ph * 0.5, p.z) + rv * px, rv, Vector3.UP, fv, Vector3(2.2, ph, 2.4), c_p)
			has_concrete = true

	if has_concrete:
		_Mesher.commit_mesh_instance(st_c, road_mats.mat_median, "median", "BridgeConcreteStructure", parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_ON, false, stats)
	if has_steel:
		_Mesher.commit_mesh_instance(st_s, road_mats.mat_guardrail, "guardrail", "BridgeSteelRailings", parent, _Mats.VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)


func _build_bridge_collision(parent: Node3D, b_idx: int, rg: _RoadGraph, eid: String, s0: float, s1: float, deck_w: float) -> void:
	var deck_f: PackedVector3Array = PackedVector3Array()
	var rail_f: PackedVector3Array = PackedVector3Array()
	var hw: float = deck_w * 0.5
	var sv: Array[float] = []
	var s: float = s0
	while s < s1 - 0.15:
		sv.append(s)
		s += BRIDGE_COL_STEP_M
	sv.append(s1)

	for i: int in range(sv.size() - 1):
		var a: Dictionary = _sample_bridge(rg, eid, sv[i]); var b: Dictionary = _sample_bridge(rg, eid, sv[i + 1])
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
		var u_avg: Vector3 = (ua + ub).normalized(); var r_avg: Vector3 = (ra + rb).normalized()
		_Mesher.append_collision_quad(deck_f, pa - ra * hw, pb - rb * hw, pb + rb * hw, pa + ra * hw, u_avg)
		for side: float in [-1.0, 1.0]:
			var in_n: Vector3 = -r_avg * side
			var i0b: Vector3 = pa + ra * (side * (hw - 0.22)); var i0t: Vector3 = i0b + ua * BRIDGE_RAIL_H_M
			var i1b: Vector3 = pb + rb * (side * (hw - 0.22)); var i1t: Vector3 = i1b + ub * BRIDGE_RAIL_H_M
			var o0b: Vector3 = pa + ra * (side * (hw + 0.16)); var o0t: Vector3 = o0b + ua * BRIDGE_RAIL_H_M
			var o1b: Vector3 = pb + rb * (side * (hw + 0.16)); var o1t: Vector3 = o1b + ub * BRIDGE_RAIL_H_M
			_Mesher.append_collision_quad(rail_f, i0b, i0t, i1t, i1b, in_n)
			_Mesher.append_collision_quad(rail_f, i0t, o0t, o1t, i1t, u_avg)
			_Mesher.append_collision_quad(rail_f, o0b, o1b, o1t, o0t, -in_n)

	_Mesher.add_concave_collision_body(parent, "BridgeDeckCollision_%d" % b_idx, deck_f, _GC.LAYER_ROAD_TERRAIN)
	_Mesher.add_concave_collision_body(parent, "BridgeRailingCollision_%d" % b_idx, rail_f, _GC.LAYER_STATIC_PROPS)


func _collect_bridge_specs(sector_id: String, sector_data: Dictionary, rg: _RoadGraph) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var raw: Variant = sector_data.get("bridge_spans", [])
	if raw is Array and not (raw as Array).is_empty():
		for bv: Variant in (raw as Array):
			if not (bv is Dictionary):
				continue
			var bd: Dictionary = bv as Dictionary
			var s0: float = float(bd.get("s_start_m", bd.get("s_start", 0.0)))
			var s1: float = float(bd.get("s_end_m", bd.get("s_end", s0 + float(bd.get("length_m", 0.0)))))
			if s1 > s0 + 5.0:
				var glb_raw: Variant = bd.get("glb_path", DEFAULT_BRIDGE_GLB)
				var glb_str: String = "" if glb_raw == null else str(glb_raw)
				out.append({
					"s_start_m": s0, "s_end_m": s1, "edge_id": str(bd.get("edge_id", "")),
					"span_count": int(bd.get("span_count", maxi(1, int(round((s1 - s0) / 75.5))))),
					"deck_width_m": float(bd.get("deck_width_m", bd.get("width_m", 20.0))),
					"water_y_m": float(bd.get("water_y_m", sector_data.get("water_y_m", DEFAULT_WATER_Y_M))),
					"glb_path": glb_str,
					"emit_procedural_deck": bool(bd.get("emit_procedural_deck", true)),
					"emit_procedural_piers": bool(bd.get("emit_procedural_piers", true)),
					"emit_procedural_rails": bool(bd.get("emit_procedural_rails", true)),
				})
		return out
	for ed: Dictionary in rg.get_sector_edges(sector_id):
		if bool(ed.get("bridge", false)) and float(ed.get("length_m", 0.0)) > 5.0:
			var lm: float = float(ed["length_m"])
			out.append({"s_start_m": 0.0, "s_end_m": lm, "edge_id": str(ed["id"]), "span_count": maxi(1, int(round(lm / 75.5))), "deck_width_m": float(ed.get("width_m", 20.0)), "water_y_m": float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M)), "glb_path": DEFAULT_BRIDGE_GLB, "emit_procedural_deck": true, "emit_procedural_piers": true, "emit_procedural_rails": true})
	return out


static func _sample_bridge(rg: _RoadGraph, eid: String, s_m: float) -> Dictionary:
	return rg.sample_edge_frame(eid, s_m) if (not eid.is_empty() and not rg.get_edge_meta(eid).is_empty()) else rg.get_spline_sample_at_s(s_m)


static func _clean_polygon_xz(raw_pts: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw_pts is Array):
		return out
	for pt_v: Variant in (raw_pts as Array):
		if pt_v is Array and (pt_v as Array).size() >= 2:
			var p: Vector2 = Vector2(float((pt_v as Array)[0]), float((pt_v as Array)[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(p) > 0.25:
				out.append(p)
	if out.size() >= 2 and out[0].distance_squared_to(out[out.size() - 1]) <= 0.25:
		out.remove_at(out.size() - 1)
	return out


static func _parse_water_tint(raw_tint: Variant) -> Color:
	if raw_tint is Array and (raw_tint as Array).size() >= 3:
		var a: Array = raw_tint as Array
		return Color(float(a[0]), float(a[1]), float(a[2]), 0.0)
	if raw_tint is String and (raw_tint as String).strip_edges().to_lower() in ["turquoise", "dalat", "lake"]:
		return TURQUOISE_TINT
	return ALLUVIAL_TINT


static func _water_vcol(pt: Vector2, tint: Color, poly: PackedVector2Array) -> Color:
	var best_sq: float = INF
	var n: int = poly.size()
	for i: int in range(n):
		best_sq = minf(best_sq, pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])))
	return Color(tint.r, tint.g, tint.b, clampf(1.0 - sqrt(best_sq) / FOAM_BAND_M, 0.0, 1.0))


static func _hierarchy_aabb(node: Node3D) -> AABB:
	var out: AABB = AABB()
	var has_b: bool = false
	var stk: Array[Node] = [node]
	while not stk.is_empty():
		var cur: Node = stk.pop_back() as Node
		if cur is MeshInstance3D and (cur as MeshInstance3D).mesh != null:
			var b: AABB = (cur as MeshInstance3D).mesh.get_aabb()
			out = b if not has_b else out.merge(b)
			has_b = true
		for ch: Node in cur.get_children():
			stk.append(ch)
	return out if has_b else AABB(Vector3(-10.0, -2.5, -37.75), Vector3(20.0, 4.0, 75.5))


static func _set_glb_lod(node: Node, range_end: float) -> void:
	if not node.scene_file_path.is_empty():
		node.scene_file_path = ""
	if node is GeometryInstance3D:
		_Mats.configure_geometry_lod(node as GeometryInstance3D, range_end, GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	for ch: Node in node.get_children():
		_set_glb_lod(ch, range_end)
