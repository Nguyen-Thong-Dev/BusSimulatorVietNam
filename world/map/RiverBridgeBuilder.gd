extends RefCounted

# River Water Surface & Modular Bridge Span Builder for Map Engine v2 (v0.2.4 — ADR-0008).
# - River Water: Triangulated/subdivided OSM river polygons with vn_river_water.gdshader,
#   alluvial/turquoise vertex tint + bank foam (COLOR.a), 0 SubViewports.
# - Bridges (Cau Dong Nai, Cau Vuot Nga Tu Vung Tau): Modular GLB or procedural concrete
#   box-girder (optional smooth_curved_box_girder every 4 m, emit_curved_parapets w/ 2-rail
#   steel railing & center divider, emit_abutment_walls w/ 32-deg flared wing-walls) + exact
#   1:1 StaticBody3D collision (LAYER_ROAD_TERRAIN deck + LAYER_STATIC_PROPS guard railings).

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd"); const _Revetments := preload("res://world/map/RiverbankRevetmentBuilder.gd")

const DEFAULT_BRIDGE_GLB: String = ""; const DEFAULT_WATER_Y_M: float = 1.8
const ALLUVIAL_TINT: Color = Color(0.24, 0.28, 0.20, 0.0); const TURQUOISE_TINT: Color = Color(0.11, 0.36, 0.40, 0.0)
const FOAM_BAND_M: float = 14.0; const WATER_SUBDIV_EDGE_M: float = 58.0
const BRIDGE_COL_STEP_M: float = 4.0; const BRIDGE_RAIL_H_M: float = 1.30
const SMOOTH_BRIDGE_STEP_M: float = 4.0; const ABUTMENT_WING_LEN_M: float = 10.5
const ABUTMENT_FLARE_RAD: float = 0.55850536 # 32 deg


func build_rivers_and_bridges(
	parent: Node3D, sector_id: String, sector_data: Dictionary,
	road_graph: _RoadGraph, road_mats: _Mats, mat_river_water: Material,
	out_lamps: PackedVector3Array, stats: Dictionary, dem_mesher: RefCounted = null
) -> PackedVector3Array:
	var root_node: Node3D = Node3D.new(); root_node.name = "RiversAndBridges"; parent.add_child(root_node)
	_build_river_water_meshes(root_node, sector_data, mat_river_water, stats)
	var rev_b: _Revetments = _Revetments.new(); rev_b.build_revetments(root_node, sector_id, sector_data, road_graph, road_mats, stats, dem_mesher)
	return _build_bridges(root_node, sector_id, sector_data, road_graph, road_mats, out_lamps, stats)


func _build_river_water_meshes(parent: Node3D, sector_data: Dictionary, mat_water: Material, stats: Dictionary) -> void:
	var raw_polys: Variant = sector_data.get("river_polygons", sector_data.get("water_features", []))
	if not (raw_polys is Array) or (raw_polys as Array).is_empty(): return
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var water_tris: int = 0; var def_wy: float = float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M))
	for pv: Variant in (raw_polys as Array):
		if not (pv is Dictionary): continue
		var pd: Dictionary = pv as Dictionary
		var poly: PackedVector2Array = _clean_polygon_xz(pd.get("points_xz", pd.get("polygon_xz", pd.get("xz", []))))
		if poly.size() < 3: continue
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
		_Mesher.commit_mesh_instance(st, mat_water, "river_water", "RiverWaterSurface", parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, stats)
		stats["water_triangles"] = int(stats.get("water_triangles", 0)) + water_tris


func _emit_water_tri(st: SurfaceTool, a: Vector2, b: Vector2, c: Vector2, wy: float, tint: Color, poly: PackedVector2Array, depth: int) -> int:
	if depth < 2 and maxf(a.distance_to(b), maxf(b.distance_to(c), c.distance_to(a))) > WATER_SUBDIV_EDGE_M:
		var mab: Vector2 = (a + b) * 0.5; var mbc: Vector2 = (b + c) * 0.5; var mca: Vector2 = (c + a) * 0.5
		return (
			_emit_water_tri(st, a, mab, mca, wy, tint, poly, depth + 1)
			+ _emit_water_tri(st, mab, b, mbc, wy, tint, poly, depth + 1)
			+ _emit_water_tri(st, mca, mbc, c, wy, tint, poly, depth + 1)
			+ _emit_water_tri(st, mab, mbc, mca, wy, tint, poly, depth + 1)
		)
	var va: Vector3 = Vector3(a.x, wy, a.y); var vb: Vector3 = Vector3(b.x, wy, b.y); var vc: Vector3 = Vector3(c.x, wy, c.y)
	var ca: Color = _water_vcol(a, tint, poly); var cb: Color = _water_vcol(b, tint, poly); var cc: Color = _water_vcol(c, tint, poly)
	if (va - vc).cross(va - vb).dot(Vector3.UP) >= 0.0:
		_Mesher.push_tri_st(st, va, vb, vc, a * 0.05, b * 0.05, c * 0.05, ca, cb, cc)
	else:
		_Mesher.push_tri_st(st, va, vc, vb, a * 0.05, c * 0.05, b * 0.05, ca, cc, cb)
	return 1


func _emit_water_grid_fallback(st: SurfaceTool, poly: PackedVector2Array, wy: float, tint: Color) -> int:
	var bmin: Vector2 = Vector2(INF, INF); var bmax: Vector2 = Vector2(-INF, -INF)
	for p: Vector2 in poly:
		bmin = Vector2(minf(bmin.x, p.x), minf(bmin.y, p.y)); bmax = Vector2(maxf(bmax.x, p.x), maxf(bmax.y, p.y))
	var cols: int = clampi(int(ceil((bmax.x - bmin.x) / 24.0)), 1, 96); var rows: int = clampi(int(ceil((bmax.y - bmin.y) / 24.0)), 1, 96)
	var dx: float = (bmax.x - bmin.x) / float(cols); var dz: float = (bmax.y - bmin.y) / float(rows); var tris: int = 0
	for iz: int in range(rows):
		for ix: int in range(cols):
			var p00: Vector2 = Vector2(bmin.x + float(ix) * dx, bmin.y + float(iz) * dz)
			var p10: Vector2 = p00 + Vector2(dx, 0.0); var p11: Vector2 = p00 + Vector2(dx, dz); var p01: Vector2 = p00 + Vector2(0.0, dz)
			if not Geometry2D.is_point_in_polygon((p00 + p11) * 0.5, poly): continue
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
	if specs.is_empty(): return out_lamps
	var bridges_root: Node3D = Node3D.new(); bridges_root.name = "ModularBridges"; parent.add_child(bridges_root)

	for b_idx: int in range(specs.size()):
		var sp: Dictionary = specs[b_idx]; var eid: String = str(sp.get("edge_id", ""))
		var s0: float = float(sp["s_start_m"]); var s1: float = float(sp["s_end_m"])
		if not eid.is_empty() and not road_graph.get_edge_meta(eid).is_empty():
			var elen: float = float(road_graph.get_edge_meta(eid)["length_m"])
			if s1 > elen + 1.0: s0 = 0.0; s1 = elen
		var len_m: float = maxf(10.0, s1 - s0)
		var span_cnt: int = clampi(int(sp.get("span_count", maxi(1, int(round(len_m / 75.5))))), 1, 24)
		var deck_w: float = float(sp.get("deck_width_m", 20.0)); var wy: float = float(sp.get("water_y_m", DEFAULT_WATER_Y_M))
		var glb_path: String = str(sp.get("glb_path", DEFAULT_BRIDGE_GLB)).strip_edges()
		var bnode: Node3D = Node3D.new(); bnode.name = "Bridge_%d" % b_idx; bridges_root.add_child(bnode)

		var used_glb: bool = false
		if not glb_path.is_empty() and ResourceLoader.exists(glb_path):
			used_glb = _place_bridge_glb_spans(bnode, road_graph, eid, s0, s1, span_cnt, glb_path, stats)
		if not used_glb:
			_build_procedural_bridge(bnode, road_graph, eid, s0, s1, span_cnt, deck_w, wy, sp, road_mats, stats)
		elif bool(sp.get("emit_abutment_walls", false)):
			var st_ab: SurfaceTool = SurfaceTool.new(); st_ab.begin(Mesh.PRIMITIVE_TRIANGLES)
			_emit_abutment_walls(st_ab, road_graph, eid, s0, s1, deck_w, wy)
			_Mesher.commit_mesh_instance(st_ab, road_mats.mat_median, "median", "BridgeAbutmentWalls", bnode, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_ON, false, stats)
		var has_center_div: bool = (not used_glb) and bool(sp.get("emit_curved_parapets", false)) and bool(sp.get("emit_center_divider", deck_w >= 14.0))
		_build_bridge_collision(bnode, b_idx, road_graph, eid, s0, s1, deck_w, has_center_div)

		var lstep: float = maxf(36.0, len_m / float(maxi(span_cnt * 2, 2))); var ls: float = s0 + lstep * 0.5
		while ls < s1 - 8.0:
			var smp: Dictionary = _sample_bridge(road_graph, eid, ls)
			var p: Vector3 = smp["pos"] as Vector3; var r: Vector3 = smp["right"] as Vector3; var u: Vector3 = smp["up"] as Vector3
			out_lamps.append(p + r * (deck_w * 0.44) + u * 7.6); out_lamps.append(p - r * (deck_w * 0.44) + u * 7.6)
			ls += lstep
	return out_lamps


func _place_bridge_glb_spans(parent: Node3D, rg: _RoadGraph, eid: String, s0: float, s1: float, span_cnt: int, glb_path: String, stats: Dictionary) -> bool:
	var res: Resource = ResourceLoader.load(glb_path)
	if not (res is PackedScene): return false
	var packed: PackedScene = res as PackedScene; var probe: Node = packed.instantiate()
	if not (probe is Node3D):
		if probe != null: probe.free()
		return false
	var mod_len: float = maxf(_hierarchy_aabb(probe as Node3D).size.z, 10.0); probe.free()
	var ds: float = (s1 - s0) / float(span_cnt)
	for i: int in range(span_cnt):
		var pa: Vector3 = _sample_bridge(rg, eid, s0 + float(i) * ds)["pos"] as Vector3
		var pb: Vector3 = _sample_bridge(rg, eid, s0 + float(i + 1) * ds)["pos"] as Vector3
		var chord: Vector3 = pb - pa; var clen: float = maxf(chord.length(), 1.0); var fwd: Vector3 = chord / clen
		var rv: Vector3 = fwd.cross(Vector3.UP); rv = rv.normalized() if rv.length_squared() > 1e-6 else Vector3.RIGHT
		var inst: Node3D = packed.instantiate() as Node3D
		if inst == null: continue
		inst.name = "BridgeSpan_%d" % i
		var basis: Basis = Basis(rv, rv.cross(fwd).normalized(), -fwd).orthonormalized()
		inst.transform = Transform3D(basis.scaled_local(Vector3(1.0, 1.0, clampf(clen / mod_len, 0.5, 2.0))), (pa + pb) * 0.5)
		_set_glb_lod(inst, 780.0); parent.add_child(inst)
		stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + 2
	return true


func _build_procedural_bridge(
	parent: Node3D, rg: _RoadGraph, eid: String, s0: float, s1: float,
	span_cnt: int, deck_w: float, wy: float, sp: Dictionary, road_mats: _Mats, stats: Dictionary
) -> void:
	var emit_deck: bool = bool(sp.get("emit_procedural_deck", true))
	var emit_piers: bool = bool(sp.get("emit_procedural_piers", true))
	var emit_rails: bool = bool(sp.get("emit_procedural_rails", true))
	var smooth_girder: bool = bool(sp.get("smooth_curved_box_girder", false))
	var curved_parapets: bool = bool(sp.get("emit_curved_parapets", false))
	var abutment_walls: bool = bool(sp.get("emit_abutment_walls", false))
	var center_div: bool = bool(sp.get("emit_center_divider", deck_w >= 14.0))
	var g_depth: float = maxf(0.8, float(sp.get("girder_depth_m", 2.35 if smooth_girder else 2.65)))
	var st_c: SurfaceTool = SurfaceTool.new(); var st_s: SurfaceTool = SurfaceTool.new()
	st_c.begin(Mesh.PRIMITIVE_TRIANGLES); st_s.begin(Mesh.PRIMITIVE_TRIANGLES)
	var has_concrete: bool = false; var has_steel: bool = false
	var c_g: Color = Color(0.74, 0.73, 0.70, 1.0); var c_p: Color = Color(0.66, 0.65, 0.62, 1.0); var c_r: Color = Color(0.80, 0.83, 0.86, 1.0)
	var hw: float = deck_w * 0.5; var g_hw: float = hw - 0.85

	if emit_deck or emit_rails or smooth_girder or curved_parapets:
		var step_m: float = SMOOTH_BRIDGE_STEP_M if (smooth_girder or curved_parapets) else 6.0
		var sts: Array[Dictionary] = []; var s_vals: PackedFloat32Array = PackedFloat32Array(); var s: float = s0
		while s < s1 - 0.2:
			sts.append(_sample_bridge(rg, eid, s)); s_vals.append(s); s += step_m
		sts.append(_sample_bridge(rg, eid, s1)); s_vals.append(s1)
		var last_seg: int = sts.size() - 2
		for i: int in range(sts.size() - 1):
			var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
			var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
			var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
			var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
			var r_avg: Vector3 = (ra + rb).normalized()
			var f_avg: Vector3 = (pb - pa).normalized() if pa.distance_squared_to(pb) > 1e-6 else (a["forward"] as Vector3)
			if smooth_girder:
				_emit_smooth_box_girder_seg(st_c, pa, pb, ra, rb, ua, ub, hw, g_depth, s_vals[i], s_vals[i + 1], i, last_seg); has_concrete = true
			elif emit_deck:
				var bl0: Vector3 = pa - ra * g_hw - ua * g_depth; var br0: Vector3 = pa + ra * g_hw - ua * g_depth
				var bl1: Vector3 = pb - rb * g_hw - ub * g_depth; var br1: Vector3 = pb + rb * g_hw - ub * g_depth
				var tl0: Vector3 = pa - ra * hw - ua * 0.08; var tr0: Vector3 = pa + ra * hw - ua * 0.08
				var tl1: Vector3 = pb - rb * hw - ub * 0.08; var tr1: Vector3 = pb + rb * hw - ub * 0.08
				var z0: Vector2 = Vector2.ZERO
				_Mesher.add_quad_oriented(st_c, bl0, br0, br1, bl1, z0, z0, z0, z0, c_g, c_g, c_g, c_g, Vector3.DOWN)
				_Mesher.add_quad_oriented(st_c, bl0, tl0, tl1, bl1, z0, z0, z0, z0, c_g, c_g, c_g, c_g, -r_avg)
				_Mesher.add_quad_oriented(st_c, br0, br1, tr1, tr0, z0, z0, z0, z0, c_g, c_g, c_g, c_g, r_avg)
				if i == 0: _Mesher.add_quad_oriented(st_c, tl0, tr0, br0, bl0, z0, z0, z0, z0, c_g, c_g, c_g, c_g, -f_avg)
				if i == last_seg: _Mesher.add_quad_oriented(st_c, tl1, bl1, br1, tr1, z0, z0, z0, z0, c_g, c_g, c_g, c_g, f_avg)
				has_concrete = true
			if curved_parapets:
				_emit_curved_parapet_seg(st_c, st_s, a, b, i, last_seg, hw, s_vals[i], s_vals[i + 1], center_div)
				has_concrete = true; has_steel = true
			elif emit_rails:
				for side: float in [-1.0, 1.0]:
					var rp0: Vector3 = pa + ra * (side * (hw - 0.14)); var rp1: Vector3 = pb + rb * (side * (hw - 0.14))
					var mp: Vector3 = (rp0 + rp1) * 0.5; var sl: float = rp0.distance_to(rp1) + 0.04; var sf: Vector3 = (rp1 - rp0).normalized()
					_Guardrails._emit_box_to_st(st_c, mp + ua * 0.18, r_avg, Vector3.UP, sf, Vector3(0.32, 0.36, sl), c_g)
					_Guardrails._emit_box_to_st(st_s, mp + ua * 0.68, r_avg, Vector3.UP, sf, Vector3(0.10, 0.10, sl), c_r)
					_Guardrails._emit_box_to_st(st_s, mp + ua * 1.12, r_avg, Vector3.UP, sf, Vector3(0.12, 0.10, sl), c_r)
					_Guardrails._emit_box_to_st(st_s, rp0 + ua * 0.72, ra, Vector3.UP, a["forward"] as Vector3, Vector3(0.11, 0.86, 0.11), c_r)
				has_concrete = true; has_steel = true

	if abutment_walls:
		_emit_abutment_walls(st_c, rg, eid, s0, s1, deck_w, wy); has_concrete = true
	if emit_piers:
		var ds: float = (s1 - s0) / float(span_cnt)
		for pi: int in range(1, span_cnt):
			var smp: Dictionary = _sample_bridge(rg, eid, s0 + float(pi) * ds)
			var p: Vector3 = smp["pos"] as Vector3; var rv: Vector3 = smp["right"] as Vector3; var fv: Vector3 = smp["forward"] as Vector3
			var top_y: float = p.y - g_depth + 0.15; var bot_y: float = wy - 4.0; var ph: float = maxf(3.0, top_y - bot_y)
			_Guardrails._emit_box_to_st(st_c, Vector3(p.x, top_y - 0.65, p.z), rv, Vector3.UP, fv, Vector3(deck_w - 1.4, 1.3, 3.0), c_p)
			for px: float in [-hw * 0.48, hw * 0.48]:
				_Guardrails._emit_box_to_st(st_c, Vector3(p.x, bot_y + ph * 0.5, p.z) + rv * px, rv, Vector3.UP, fv, Vector3(2.2, ph, 2.4), c_p)
			has_concrete = true

	if has_concrete:
		_Mesher.commit_mesh_instance(st_c, road_mats.mat_median, "median", "BridgeConcreteStructure", parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_ON, false, stats)
	if has_steel:
		_Mesher.commit_mesh_instance(st_s, road_mats.mat_guardrail, "guardrail", "BridgeSteelRailings", parent, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)


static func _emit_smooth_box_girder_seg(
	st_c: SurfaceTool, pa: Vector3, pb: Vector3, ra: Vector3, rb: Vector3,
	ua: Vector3, ub: Vector3, hw: float, g_depth: float, sa: float, sb: float,
	idx: int = -1, last_seg: int = -1
) -> void:
	var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
	var f_avg: Vector3 = (pb - pa).normalized() if pa.distance_squared_to(pb) > 1e-6 else ua.cross(ra).normalized()
	var cant_w: float = minf(2.1, hw * 0.24); var haunch_hw: float = hw - cant_w
	var bot_hw: float = maxf(1.6, haunch_hw - g_depth * 0.36)
	var c_lip: Color = Color(0.78, 0.77, 0.74); var c_h: Color = Color(0.74, 0.73, 0.70)
	var c_w: Color = Color(0.75, 0.74, 0.71); var c_s: Color = Color(0.76, 0.75, 0.72)
	var ua_s: float = sa * 0.16; var ub_s: float = sb * 0.16
	for side: float in [-1.0, 1.0]:
		var t0: Vector3 = pa + ra * (side * hw) - ua * 0.05; var t1: Vector3 = pb + rb * (side * hw) - ub * 0.05
		var f0: Vector3 = pa + ra * (side * hw) - ua * 0.28; var f1: Vector3 = pb + rb * (side * hw) - ub * 0.28
		var h0: Vector3 = pa + ra * (side * haunch_hw) - ua * 0.46; var h1: Vector3 = pb + rb * (side * haunch_hw) - ub * 0.46
		var b0: Vector3 = pa + ra * (side * bot_hw) - ua * g_depth; var b1: Vector3 = pb + rb * (side * bot_hw) - ub * g_depth
		_Mesher.add_quad_oriented(st_c, t0, t1, f1, f0, Vector2(ua_s, 0.0), Vector2(ub_s, 0.0), Vector2(ub_s, 0.15), Vector2(ua_s, 0.15), c_lip, c_lip, c_lip, c_lip, r_avg * side)
		_Mesher.add_quad_oriented(st_c, f0, f1, h1, h0, Vector2(ua_s, 0.15), Vector2(ub_s, 0.15), Vector2(ub_s, 0.50), Vector2(ua_s, 0.50), c_h, c_h, c_h, c_h, (-u_avg + r_avg * (side * 0.12)).normalized())
		_Mesher.add_quad_oriented(st_c, h0, h1, b1, b0, Vector2(ua_s, 0.50), Vector2(ub_s, 0.50), Vector2(ub_s, 1.0), Vector2(ua_s, 1.0), c_w, c_w, c_w, c_w, (r_avg * (side * 0.88) - u_avg * 0.48).normalized())
	var bl0: Vector3 = pa - ra * bot_hw - ua * g_depth; var br0: Vector3 = pa + ra * bot_hw - ua * g_depth
	var bl1: Vector3 = pb - rb * bot_hw - ub * g_depth; var br1: Vector3 = pb + rb * bot_hw - ub * g_depth
	_Mesher.add_quad_oriented(st_c, bl0, br0, br1, bl1, Vector2(ua_s, 0.0), Vector2(ua_s, 1.0), Vector2(ub_s, 1.0), Vector2(ub_s, 0.0), c_s, c_s, c_s, c_s, -u_avg)
	if idx == 0:
		_emit_box_girder_endcap(st_c, pa, ra, ua, hw, haunch_hw, bot_hw, g_depth, -f_avg)
	if idx == last_seg:
		_emit_box_girder_endcap(st_c, pb, rb, ub, hw, haunch_hw, bot_hw, g_depth, f_avg)


static func _emit_box_girder_endcap(
	st_c: SurfaceTool, p: Vector3, r: Vector3, u: Vector3,
	hw: float, haunch_hw: float, bot_hw: float, g_depth: float, n_out: Vector3
) -> void:
	var c_top: Color = Color(0.76, 0.75, 0.72); var c_mid: Color = Color(0.72, 0.71, 0.68); var c_bot: Color = Color(0.68, 0.67, 0.64)
	var tl: Vector3 = p - r * hw - u * 0.05; var tr: Vector3 = p + r * hw - u * 0.05
	var fl: Vector3 = p - r * hw - u * 0.28; var fr: Vector3 = p + r * hw - u * 0.28
	var hl: Vector3 = p - r * haunch_hw - u * 0.46; var hr: Vector3 = p + r * haunch_hw - u * 0.46
	var bl: Vector3 = p - r * bot_hw - u * g_depth; var br: Vector3 = p + r * bot_hw - u * g_depth
	_Mesher.add_quad_oriented(st_c, tl, tr, fr, fl, Vector2(0.0, 0.0), Vector2(1.0, 0.0), Vector2(1.0, 0.15), Vector2(0.0, 0.15), c_top, c_top, c_top, c_top, n_out)
	_Mesher.add_quad_oriented(st_c, fl, fr, hr, hl, Vector2(0.0, 0.15), Vector2(1.0, 0.15), Vector2(0.9, 0.30), Vector2(0.1, 0.30), c_top, c_top, c_mid, c_mid, n_out)
	_Mesher.add_quad_oriented(st_c, hl, hr, br, bl, Vector2(0.1, 0.30), Vector2(0.9, 0.30), Vector2(0.8, 1.0), Vector2(0.2, 1.0), c_mid, c_mid, c_bot, c_bot, n_out)


static func _emit_curved_parapet_seg(
	st_c: SurfaceTool, st_s: SurfaceTool, a: Dictionary, b: Dictionary,
	idx: int, last_seg: int, hw: float, sa: float, sb: float, emit_center: bool
) -> void:
	var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
	var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
	var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
	var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
	var f_avg: Vector3 = (pb - pa).normalized() if pa.distance_squared_to(pb) > 1e-6 else (a["forward"] as Vector3)
	var c_curb: Color = Color(0.84, 0.22, 0.18) if (idx % 2 == 0) else Color(0.93, 0.92, 0.89)
	var c_con: Color = Color(0.76, 0.75, 0.72); var c_stl: Color = Color(0.82, 0.85, 0.88)
	var ua_s: float = sa * 0.25; var ub_s: float = sb * 0.25; var z0: Vector2 = Vector2.ZERO
	for side: float in [-1.0, 1.0]:
		var ib0: Vector3 = pa + ra * (side * (hw - 0.34)); var ib1: Vector3 = pb + rb * (side * (hw - 0.34))
		var ik0: Vector3 = pa + ra * (side * (hw - 0.24)) + ua * 0.24; var ik1: Vector3 = pb + rb * (side * (hw - 0.24)) + ub * 0.24
		var it0: Vector3 = pa + ra * (side * (hw - 0.18)) + ua * 0.58; var it1: Vector3 = pb + rb * (side * (hw - 0.18)) + ub * 0.58
		var ot0: Vector3 = pa + ra * (side * (hw + 0.08)) + ua * 0.58; var ot1: Vector3 = pb + rb * (side * (hw + 0.08)) + ub * 0.58
		var ob0: Vector3 = pa + ra * (side * (hw + 0.08)) - ua * 0.08; var ob1: Vector3 = pb + rb * (side * (hw + 0.08)) - ub * 0.08
		_Mesher.add_quad_oriented(st_c, ib0, ib1, ik1, ik0, Vector2(ua_s, 0.0), Vector2(ub_s, 0.0), Vector2(ub_s, 0.3), Vector2(ua_s, 0.3), c_curb, c_curb, c_curb, c_curb, (-r_avg * side + u_avg * 0.35).normalized())
		_Mesher.add_quad_oriented(st_c, ik0, ik1, it1, it0, Vector2(ua_s, 0.3), Vector2(ub_s, 0.3), Vector2(ub_s, 0.7), Vector2(ua_s, 0.7), c_con, c_con, c_con, c_con, (-r_avg * side + u_avg * 0.15).normalized())
		_Mesher.add_quad_oriented(st_c, it0, it1, ot1, ot0, Vector2(ua_s, 0.7), Vector2(ub_s, 0.7), Vector2(ub_s, 1.0), Vector2(ua_s, 1.0), c_curb, c_curb, c_curb, c_curb, u_avg)
		_Mesher.add_quad_oriented(st_c, ot0, ot1, ob1, ob0, Vector2(ua_s, 0.0), Vector2(ub_s, 0.0), Vector2(ub_s, 0.7), Vector2(ua_s, 0.7), c_con, c_con, c_con, c_con, r_avg * side)
		if idx == 0: _Mesher.add_quad_oriented(st_c, ib0, it0, ot0, ob0, z0, z0, z0, z0, c_con, c_con, c_con, c_con, -f_avg)
		if idx == last_seg: _Mesher.add_quad_oriented(st_c, ib1, ob1, ot1, it1, z0, z0, z0, z0, c_con, c_con, c_con, c_con, f_avg)
		var rlat: float = side * (hw - 0.05)
		for rail: Vector3 in [Vector3(0.84, 0.91, 0.032), Vector3(1.11, 1.18, 0.040)]:
			var y0: float = rail.x; var y1: float = rail.y; var rw: float = rail.z
			var rl0: Vector3 = pa + ra * (rlat - rw); var rl1: Vector3 = pb + rb * (rlat - rw)
			var rr0: Vector3 = pa + ra * (rlat + rw); var rr1: Vector3 = pb + rb * (rlat + rw)
			_Mesher.add_quad_oriented(st_s, rl0 + ua * y1, rl1 + ub * y1, rr1 + ub * y1, rr0 + ua * y1, z0, z0, z0, z0, c_stl, c_stl, c_stl, c_stl, u_avg)
			_Mesher.add_quad_oriented(st_s, rl0 + ua * y0, rr0 + ua * y0, rr1 + ub * y0, rl1 + ub * y0, z0, z0, z0, z0, c_stl, c_stl, c_stl, c_stl, -u_avg)
			_Mesher.add_quad_oriented(st_s, rl0 + ua * y0, rl1 + ub * y0, rl1 + ub * y1, rl0 + ua * y1, z0, z0, z0, z0, c_stl, c_stl, c_stl, c_stl, -r_avg)
			_Mesher.add_quad_oriented(st_s, rr0 + ua * y0, rr0 + ua * y1, rr1 + ub * y1, rr1 + ub * y0, z0, z0, z0, z0, c_stl, c_stl, c_stl, c_stl, r_avg)
		_Guardrails._emit_box_to_st(st_s, pa + ra * rlat + ua * 0.87, ra, ua, a["forward"] as Vector3, Vector3(0.07, 0.62, 0.07), c_stl)
		if idx == last_seg: _Guardrails._emit_box_to_st(st_s, pb + rb * rlat + ub * 0.87, rb, ub, b["forward"] as Vector3, Vector3(0.07, 0.62, 0.07), c_stl)
	if emit_center:
		var tc: Color = Color(0.96, 0.78, 0.16) if ((idx >> 1) % 2 == 0) else Color(0.22, 0.22, 0.24)
		var lb0: Vector3 = pa - ra * 0.42; var lt0: Vector3 = pa - ra * 0.18 + ua * 0.66; var rt0: Vector3 = pa + ra * 0.18 + ua * 0.66; var rb0: Vector3 = pa + ra * 0.42
		var lb1: Vector3 = pb - rb * 0.42; var lt1: Vector3 = pb - rb * 0.18 + ub * 0.66; var rt1: Vector3 = pb + rb * 0.18 + ub * 0.66; var rb1: Vector3 = pb + rb * 0.42
		_Mesher.add_quad_oriented(st_c, lb0, lb1, lt1, lt0, Vector2(ua_s, 0.0), Vector2(ub_s, 0.0), Vector2(ub_s, 0.5), Vector2(ua_s, 0.5), c_con, c_con, c_con, c_con, (-r_avg + u_avg * 0.25).normalized())
		_Mesher.add_quad_oriented(st_c, lt0, lt1, rt1, rt0, Vector2(ua_s, 0.5), Vector2(ub_s, 0.5), Vector2(ub_s, 0.8), Vector2(ua_s, 0.8), tc, tc, tc, tc, u_avg)
		_Mesher.add_quad_oriented(st_c, rt0, rt1, rb1, rb0, Vector2(ua_s, 0.8), Vector2(ub_s, 0.8), Vector2(ub_s, 1.0), Vector2(ua_s, 1.0), c_con, c_con, c_con, c_con, (r_avg + u_avg * 0.25).normalized())
		if idx == 0: _Mesher.add_quad_oriented(st_c, lb0, lt0, rt0, rb0, z0, Vector2(0.0, 0.5), Vector2(0.5, 0.5), Vector2(0.5, 0.0), tc, tc, tc, tc, -f_avg)
		if idx == last_seg: _Mesher.add_quad_oriented(st_c, lb1, rb1, rt1, lt1, z0, Vector2(0.5, 0.0), Vector2(0.5, 0.5), Vector2(0.0, 0.5), tc, tc, tc, tc, f_avg)


static func _emit_abutment_walls(st_c: SurfaceTool, rg: _RoadGraph, eid: String, s0: float, s1: float, deck_w: float, wy: float) -> void:
	var c_ab: Color = Color(0.68, 0.67, 0.64); var c_wg: Color = Color(0.64, 0.63, 0.60); var z0: Vector2 = Vector2.ZERO
	var hw: float = deck_w * 0.5; var ab_hw: float = hw + 0.55; var cos_f: float = cos(ABUTMENT_FLARE_RAD); var sin_f: float = sin(ABUTMENT_FLARE_RAD)
	for end_cfg: Vector2 in [Vector2(s0, -1.0), Vector2(s1, 1.0)]:
		var smp: Dictionary = _sample_bridge(rg, eid, end_cfg.x); var p: Vector3 = smp["pos"] as Vector3
		var fv: Vector3 = smp["forward"] as Vector3; var rv: Vector3 = smp["right"] as Vector3
		var fh: Vector3 = Vector3(fv.x, 0.0, fv.z); fh = fh.normalized() if fh.length_squared() > 1e-6 else Vector3.FORWARD
		var rh: Vector3 = Vector3(rv.x, 0.0, rv.z); rh = rh.normalized() if rh.length_squared() > 1e-6 else Vector3.RIGHT
		var out_d: Vector3 = fh * end_cfg.y; var bot_y: float = minf(wy - 4.5, p.y - 14.0)
		var deck_y_in: float = (_sample_bridge(rg, eid, clampf(end_cfg.x - end_cfg.y * 2.5, s0, s1))["pos"] as Vector3).y
		var top_y_f: float = minf(p.y - 0.14, deck_y_in - 0.16); var top_y_b: float = p.y - 0.14
		var pb_xz: Vector3 = p + out_d * 6.0
		var bq: Dictionary = rg.query_nearest_drivable_surface(Vector2(pb_xz.x, pb_xz.z), eid)
		if bool(bq.get("found", false)) and not bool(bq.get("bridge", false)) and float(bq.get("dist_m", INF)) <= hw + 2.5 and absf(float(bq["road_y"]) - p.y) < 2.5:
			top_y_b = minf(top_y_b, float(bq["road_y"]) - 0.18)
		var p_f: Vector3 = Vector3(p.x, 0.0, p.z) - out_d * 2.5; var p_b: Vector3 = Vector3(p.x, 0.0, p.z) + out_d * 6.0
		var fl0: Vector3 = p_f - rh * ab_hw + Vector3(0.0, bot_y, 0.0); var fl1: Vector3 = p_f - rh * ab_hw + Vector3(0.0, top_y_f, 0.0)
		var fr0: Vector3 = p_f + rh * ab_hw + Vector3(0.0, bot_y, 0.0); var fr1: Vector3 = p_f + rh * ab_hw + Vector3(0.0, top_y_f, 0.0)
		var bl0: Vector3 = p_b - rh * ab_hw + Vector3(0.0, bot_y, 0.0); var bl1: Vector3 = p_b - rh * ab_hw + Vector3(0.0, top_y_b, 0.0)
		var br0: Vector3 = p_b + rh * ab_hw + Vector3(0.0, bot_y, 0.0); var br1: Vector3 = p_b + rh * ab_hw + Vector3(0.0, top_y_b, 0.0)
		var uw_a: float = ab_hw * 0.44; var ul_a: float = 8.5 * 0.22; var vhf: float = maxf(0.5, top_y_f - bot_y) * 0.22; var vhb: float = maxf(0.5, top_y_b - bot_y) * 0.22
		_Mesher.add_quad_oriented(st_c, fl1, fr1, br1, bl1, z0, Vector2(uw_a, 0.0), Vector2(uw_a, ul_a), Vector2(0.0, ul_a), c_ab, c_ab, c_ab, c_ab, Vector3.UP)
		_Mesher.add_quad_oriented(st_c, fl0, bl0, br0, fr0, z0, Vector2(0.0, ul_a), Vector2(uw_a, ul_a), Vector2(uw_a, 0.0), c_wg, c_wg, c_wg, c_wg, Vector3.DOWN)
		_Mesher.add_quad_oriented(st_c, fl0, fl1, bl1, bl0, Vector2(0.0, vhf), z0, Vector2(ul_a, 0.0), Vector2(ul_a, vhb), c_ab, c_ab, c_ab, c_ab, -rh)
		_Mesher.add_quad_oriented(st_c, fr0, br0, br1, fr1, Vector2(0.0, vhf), Vector2(ul_a, vhb), Vector2(ul_a, 0.0), z0, c_ab, c_ab, c_ab, c_ab, rh)
		_Mesher.add_quad_oriented(st_c, fl0, fr0, fr1, fl1, Vector2(0.0, vhf), Vector2(uw_a, vhf), Vector2(uw_a, 0.0), z0, c_ab, c_ab, c_ab, c_ab, -out_d)
		_Mesher.add_quad_oriented(st_c, bl0, bl1, br1, br0, Vector2(0.0, vhb), z0, Vector2(uw_a, 0.0), Vector2(uw_a, vhb), c_ab, c_ab, c_ab, c_ab, out_d)
		var wing_top0: float = lerpf(top_y_f, top_y_b, 7.7 / 8.5); var top_y1: float = maxf(bot_y + 1.5, wing_top0 - 4.0)
		for side: float in [-1.0, 1.0]:
			var w_dir: Vector3 = (out_d * cos_f + rh * (side * sin_f)).normalized()
			var w0: Vector3 = Vector3(p.x, 0.0, p.z) + rh * (side * (hw + 0.25)) + out_d * 5.2
			var flared_clear: bool = true
			for tf: float in [0.5, 0.75, 1.0]:
				var tp: Vector3 = w0 + w_dir * (ABUTMENT_WING_LEN_M * tf)
				var nq: Dictionary = rg.query_nearest_drivable_surface(Vector2(tp.x, tp.z), eid)
				if bool(nq.get("found", false)):
					var ometa: Dictionary = rg.get_edge_meta(str(nq.get("edge_id", "")))
					if not bool(ometa.get("bridge", false)) and not bool(ometa.get("is_mainline", false)) and float(nq.get("dist_m", INF)) <= float(nq.get("half_w", 4.0)) + 1.0:
						flared_clear = false; break
			if not flared_clear: w_dir = out_d
			var w_perp: Vector3 = w_dir.cross(Vector3.UP).normalized() * 0.32; var w1: Vector3 = w0 + w_dir * ABUTMENT_WING_LEN_M
			var a0: Vector3 = w0 - w_perp + Vector3(0.0, bot_y, 0.0); var a1: Vector3 = w0 - w_perp + Vector3(0.0, wing_top0, 0.0)
			var b0: Vector3 = w1 - w_perp + Vector3(0.0, bot_y, 0.0); var b1: Vector3 = w1 - w_perp + Vector3(0.0, top_y1, 0.0)
			var c0: Vector3 = w0 + w_perp + Vector3(0.0, bot_y, 0.0); var c1: Vector3 = w0 + w_perp + Vector3(0.0, wing_top0, 0.0)
			var d0: Vector3 = w1 + w_perp + Vector3(0.0, bot_y, 0.0); var d1: Vector3 = w1 + w_perp + Vector3(0.0, top_y1, 0.0)
			var ul_w: float = ABUTMENT_WING_LEN_M * 0.22; var vh0: float = maxf(0.5, wing_top0 - bot_y) * 0.22; var vh1: float = maxf(0.5, top_y1 - bot_y) * 0.22
			_Mesher.add_quad_oriented(st_c, a0, b0, b1, a1, Vector2(0.0, vh0), Vector2(ul_w, vh1), Vector2(ul_w, 0.0), z0, c_wg, c_wg, c_wg, c_wg, -w_perp.normalized())
			_Mesher.add_quad_oriented(st_c, c0, c1, d1, d0, Vector2(0.0, vh0), z0, Vector2(ul_w, 0.0), Vector2(ul_w, vh1), c_wg, c_wg, c_wg, c_wg, w_perp.normalized())
			_Mesher.add_quad_oriented(st_c, a1, b1, d1, c1, z0, Vector2(ul_w, 0.0), Vector2(ul_w, 0.15), Vector2(0.0, 0.15), c_ab, c_ab, c_ab, c_ab, Vector3.UP)
			_Mesher.add_quad_oriented(st_c, a0, c0, d0, b0, z0, Vector2(0.0, 0.15), Vector2(ul_w, 0.15), Vector2(ul_w, 0.0), c_wg, c_wg, c_wg, c_wg, Vector3.DOWN)
			_Mesher.add_quad_oriented(st_c, a0, a1, c1, c0, Vector2(0.0, vh0), z0, Vector2(0.15, 0.0), Vector2(0.15, vh0), c_wg, c_wg, c_wg, c_wg, -w_dir)
			_Mesher.add_quad_oriented(st_c, b0, d0, d1, b1, Vector2(0.0, vh1), Vector2(0.15, vh1), Vector2(0.15, 0.0), z0, c_wg, c_wg, c_wg, c_wg, w_dir)


func _build_bridge_collision(parent: Node3D, b_idx: int, rg: _RoadGraph, eid: String, s0: float, s1: float, deck_w: float, center_div: bool = false) -> void:
	var deck_f: PackedVector3Array = PackedVector3Array(); var rail_f: PackedVector3Array = PackedVector3Array()
	var hw: float = deck_w * 0.5; var sv: Array[float] = []; var s: float = s0
	while s < s1 - 0.15: sv.append(s); s += BRIDGE_COL_STEP_M
	sv.append(s1)
	var last_seg: int = sv.size() - 2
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
		if center_div:
			var l0b: Vector3 = pa - ra * 0.42; var l0t: Vector3 = l0b + ua * BRIDGE_RAIL_H_M; var r0b: Vector3 = pa + ra * 0.42; var r0t: Vector3 = r0b + ua * BRIDGE_RAIL_H_M
			var l1b: Vector3 = pb - rb * 0.42; var l1t: Vector3 = l1b + ub * BRIDGE_RAIL_H_M; var r1b: Vector3 = pb + rb * 0.42; var r1t: Vector3 = r1b + ub * BRIDGE_RAIL_H_M
			var f_avg: Vector3 = (pb - pa).normalized() if pa.distance_squared_to(pb) > 1e-6 else (a["forward"] as Vector3)
			_Mesher.append_collision_quad(rail_f, l0b, l0t, l1t, l1b, -r_avg)
			_Mesher.append_collision_quad(rail_f, l0t, r0t, r1t, l1t, u_avg)
			_Mesher.append_collision_quad(rail_f, r0b, r1b, r1t, r0t, r_avg)
			if i == 0: _Mesher.append_collision_quad(rail_f, l0b, l0t, r0t, r0b, -f_avg)
			if i == last_seg: _Mesher.append_collision_quad(rail_f, l1b, r1b, r1t, l1t, f_avg)
	_Mesher.add_concave_collision_body(parent, "BridgeDeckCollision_%d" % b_idx, deck_f, _GC.LAYER_ROAD_TERRAIN)
	_Mesher.add_concave_collision_body(parent, "BridgeRailingCollision_%d" % b_idx, rail_f, _GC.LAYER_STATIC_PROPS)


func _collect_bridge_specs(sector_id: String, sector_data: Dictionary, rg: _RoadGraph) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var raw: Variant = sector_data.get("bridge_spans", [])
	if raw is Array and not (raw as Array).is_empty():
		for bv: Variant in (raw as Array):
			if not (bv is Dictionary): continue
			var bd: Dictionary = bv as Dictionary
			var s0: float = float(bd.get("s_start_m", bd.get("s_start", 0.0)))
			var s1: float = float(bd.get("s_end_m", bd.get("s_end", s0 + float(bd.get("length_m", 0.0)))))
			if s1 > s0 + 5.0:
				var glb_raw: Variant = bd.get("glb_path", DEFAULT_BRIDGE_GLB)
				var dw: float = float(bd.get("deck_width_m", bd.get("width_m", 20.0)))
				var sm_g: bool = bool(bd.get("smooth_curved_box_girder", false))
				out.append({
					"s_start_m": s0, "s_end_m": s1, "edge_id": str(bd.get("edge_id", "")),
					"span_count": int(bd.get("span_count", maxi(1, int(round((s1 - s0) / 75.5))))), "deck_width_m": dw,
					"water_y_m": float(bd.get("water_y_m", sector_data.get("water_y_m", DEFAULT_WATER_Y_M))),
					"glb_path": "" if glb_raw == null else str(glb_raw),
					"emit_procedural_deck": bool(bd.get("emit_procedural_deck", true)), "emit_procedural_piers": bool(bd.get("emit_procedural_piers", true)),
					"emit_procedural_rails": bool(bd.get("emit_procedural_rails", true)), "smooth_curved_box_girder": sm_g,
					"girder_depth_m": float(bd.get("girder_depth_m", 2.35 if sm_g else 2.65)),
					"emit_curved_parapets": bool(bd.get("emit_curved_parapets", false)),
					"emit_center_divider": bool(bd.get("emit_center_divider", bd.get("emit_center_curb", dw >= 14.0))),
					"emit_abutment_walls": bool(bd.get("emit_abutment_walls", false)),
				})
		return out
	for ed: Dictionary in rg.get_sector_edges(sector_id):
		if bool(ed.get("bridge", false)) and float(ed.get("length_m", 0.0)) > 5.0:
			var lm: float = float(ed["length_m"])
			out.append({"s_start_m": 0.0, "s_end_m": lm, "edge_id": str(ed["id"]), "span_count": maxi(1, int(round(lm / 75.5))), "deck_width_m": float(ed.get("width_m", 20.0)), "water_y_m": float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M)), "glb_path": DEFAULT_BRIDGE_GLB, "emit_procedural_deck": true, "emit_procedural_piers": true, "emit_procedural_rails": true, "smooth_curved_box_girder": false, "emit_curved_parapets": false, "emit_abutment_walls": false})
	return out


static func _sample_bridge(rg: _RoadGraph, eid: String, s_m: float) -> Dictionary:
	return rg.sample_edge_frame(eid, s_m) if (not eid.is_empty() and not rg.get_edge_meta(eid).is_empty()) else rg.get_spline_sample_at_s(s_m)


static func _clean_polygon_xz(raw_pts: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw_pts is Array): return out
	for pt_v: Variant in (raw_pts as Array):
		if pt_v is Array and (pt_v as Array).size() >= 2:
			var p: Vector2 = Vector2(float((pt_v as Array)[0]), float((pt_v as Array)[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(p) > 0.25: out.append(p)
	if out.size() >= 2 and out[0].distance_squared_to(out[out.size() - 1]) <= 0.25: out.remove_at(out.size() - 1)
	return out


static func _parse_water_tint(raw_tint: Variant) -> Color:
	if raw_tint is Array and (raw_tint as Array).size() >= 3:
		var a: Array = raw_tint as Array; return Color(float(a[0]), float(a[1]), float(a[2]), 0.0)
	return TURQUOISE_TINT if (raw_tint is String and (raw_tint as String).strip_edges().to_lower() in ["turquoise", "dalat", "lake"]) else ALLUVIAL_TINT


static func _water_vcol(pt: Vector2, tint: Color, poly: PackedVector2Array) -> Color:
	var best_sq: float = INF; var n: int = poly.size()
	for i: int in range(n):
		best_sq = minf(best_sq, pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])))
	return Color(tint.r, tint.g, tint.b, clampf(1.0 - sqrt(best_sq) / FOAM_BAND_M, 0.0, 1.0))


static func _hierarchy_aabb(node: Node3D) -> AABB:
	var out: AABB = AABB(); var has_b: bool = false; var stk: Array[Node] = [node]
	while not stk.is_empty():
		var cur: Node = stk.pop_back() as Node
		if cur is MeshInstance3D and (cur as MeshInstance3D).mesh != null:
			var b: AABB = (cur as MeshInstance3D).mesh.get_aabb()
			out = b if not has_b else out.merge(b); has_b = true
		for ch: Node in cur.get_children(): stk.append(ch)
	return out if has_b else AABB(Vector3(-10.0, -2.5, -37.75), Vector3(20.0, 4.0, 75.5))


static func _set_glb_lod(node: Node, range_end: float) -> void:
	if not node.scene_file_path.is_empty(): node.scene_file_path = ""
	if node is GeometryInstance3D: _Mats.configure_geometry_lod(node as GeometryInstance3D, range_end, GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	for ch: Node in node.get_children(): _set_glb_lod(ch, range_end)
