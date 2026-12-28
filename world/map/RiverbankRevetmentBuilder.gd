extends RefCounted
# Procedural Mossy Stone Riverbank Rip-Rap & Seawall Embankment Builder (v0.2.14 — ADR-0008 Rev 6.3).
# Builds ONE unified MeshInstance3D ("RiverbankStoneRevetments", +1 DC, 0 physics cost,
# SHADOW_CASTING_SETTING_OFF, VISUAL_LAYER_WORLD_DETAIL) along natural edges of
# sector_data["river_polygons"], skipping flat_terrace quays & non-bridge roads while hugging DEM slopes.
const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const TEX_STONE_ALBEDO: String = "res://assets/world_vn/textures/vn_rev63_riverbank_stone_albedo.jpg"
const TEX_STONE_NORMAL: String = "res://assets/world_vn/textures/vn_rev63_riverbank_stone_normal.png"
const SEG_MAX_M: float = 6.0; const VIS_RANGE_M: float = 420.0; const MAX_ROAD_DIST_M: float = 280.0; const UV_SCALE: float = 0.28; const DEFAULT_WATER_Y_M: float = 1.8
const COL_BOT: Color = Color(0.32, 0.36, 0.28, 1.0); const COL_TOE: Color = Color(0.46, 0.52, 0.40, 1.0)
const COL_TOP: Color = Color(0.76, 0.74, 0.68, 1.0); const COL_TUCK: Color = Color(0.56, 0.54, 0.48, 1.0)
const COL_CW_BOT: Color = Color(0.40, 0.42, 0.38, 1.0); const COL_CW_TOE: Color = Color(0.56, 0.58, 0.54, 1.0); const COL_CW_TOP: Color = Color(0.78, 0.78, 0.75, 1.0)

func build_revetments(parent: Node3D, sector_id: String, sector_data: Dictionary, road_graph: _RoadGraph, road_mats: _Mats, stats: Dictionary, dem_mesher: RefCounted = null) -> int:
	var raw_polys: Variant = sector_data.get("river_polygons", sector_data.get("water_features", []))
	if not (raw_polys is Array) or (raw_polys as Array).is_empty(): return 0
	var def_wy: float = float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M)); var polys_info: Array[Dictionary] = []
	for pv: Variant in (raw_polys as Array):
		if not (pv is Dictionary): continue
		var pd: Dictionary = pv as Dictionary
		var poly: PackedVector2Array = _parse_poly_xz(pd.get("points_xz", pd.get("polygon_xz", pd.get("xz", []))))
		if poly.size() < 3: continue
		polys_info.append({"poly": poly, "rect": _poly_rect(poly, 4.0), "wy": float(pd.get("water_y_m", def_wy)), "style": str(pd.get("bank_style", "mossy_rip_rap")).strip_edges().to_lower(), "out_sign": 1.0 if _poly_signed_area2(poly) >= 0.0 else -1.0, "has_bt": pd.has("bank_top_y_m"), "bank_top_y": float(pd.get("bank_top_y_m", 0.0))})
	if polys_info.is_empty(): return 0
	var flat_lots: Array[Dictionary] = _parse_flat_lots(sector_data); var road_pts: PackedVector2Array = _collect_road_pts(road_graph, sector_id)
	var dem_grid: Dictionary = {} if dem_mesher != null else _parse_dem_grid(sector_data)
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var tris: int = 0
	for pi: int in range(polys_info.size()):
		var info: Dictionary = polys_info[pi]; var style: String = str(info["style"])
		if style == "none": continue
		var poly: PackedVector2Array = info["poly"] as PackedVector2Array; var wy: float = float(info["wy"]); var out_sign: float = float(info["out_sign"])
		var has_bt: bool = bool(info["has_bt"]); var bt_y: float = float(info["bank_top_y"]); var is_wall: bool = (style == "concrete_seawall")
		var d_in: float = -0.35 if is_wall else -0.60; var d_toe: float = 0.10 if is_wall else 0.25
		var d_top: float = 0.65 if is_wall else 3.20; var d_tuck: float = 1.65 if is_wall else 4.20
		var c_bot: Color = COL_CW_BOT if is_wall else COL_BOT; var c_toe: Color = COL_CW_TOE if is_wall else COL_TOE; var c_top: Color = COL_CW_TOP if is_wall else COL_TOP
		var u_acc: float = 0.0; var n: int = poly.size()
		for ei: int in range(n):
			var p0: Vector2 = poly[ei]; var p1: Vector2 = poly[(ei + 1) % n]; var seg: Vector2 = p1 - p0; var slen: float = seg.length()
			if slen < 0.25: continue
			var dir2: Vector2 = seg / slen; var out2: Vector2 = Vector2(dir2.y * out_sign, -dir2.x * out_sign); var emid: Vector2 = 0.5 * (p0 + p1)
			if Geometry2D.is_point_in_polygon(emid + out2 * 0.5, poly) and not Geometry2D.is_point_in_polygon(emid - out2 * 0.5, poly): out2 = -out2
			var out3: Vector3 = Vector3(out2.x, 0.0, out2.y)
			var n_lo: Vector3 = (-out3 * 0.72 + Vector3.UP * 0.69).normalized(); var n_hi: Vector3 = (-out3 * 0.62 + Vector3.UP * 0.78).normalized(); var n_bk: Vector3 = (out3 * 0.55 + Vector3.UP * 0.84).normalized()
			var n_sub: int = maxi(1, int(ceil(slen / SEG_MAX_M)))
			for k: int in range(n_sub):
				var a2: Vector2 = p0.lerp(p1, float(k) / float(n_sub)); var b2: Vector2 = p0.lerp(p1, float(k + 1) / float(n_sub))
				var sub_l: float = a2.distance_to(b2); var mid: Vector2 = 0.5 * (a2 + b2)
				var u0: float = u_acc * UV_SCALE; var u1: float = (u_acc + sub_l) * UV_SCALE; u_acc += sub_l
				if not road_pts.is_empty() and not _near_any_pt(mid, road_pts, MAX_ROAD_DIST_M): continue
				if _inside_other_river(mid + out2 * 1.5, pi, polys_info): continue
				if _hits_flat_lots(mid, flat_lots, 2.2) or _hits_flat_lots(mid + out2 * (d_top * 0.75), flat_lots, 1.5): continue
				var y_ceil: float = _query_road_clearance(road_graph, mid, mid + out2 * d_top)
				if is_nan(y_ceil): continue
				var ya_top: float = _eval_crest_y(a2 + out2 * d_top, wy, has_bt, bt_y, y_ceil, dem_mesher, dem_grid)
				var yb_top: float = _eval_crest_y(b2 + out2 * d_top, wy, has_bt, bt_y, y_ceil, dem_mesher, dem_grid)
				var ya_tk: float = _eval_tuck_y(a2 + out2 * d_tuck, wy, ya_top, d_tuck, dem_mesher, dem_grid)
				var yb_tk: float = _eval_tuck_y(b2 + out2 * d_tuck, wy, yb_top, d_tuck, dem_mesher, dem_grid)
				var a_in: Vector3 = _v3(a2 + out2 * d_in, wy - 0.65); var b_in: Vector3 = _v3(b2 + out2 * d_in, wy - 0.65)
				var a_toe: Vector3 = _v3(a2 + out2 * d_toe, wy + 0.15); var b_toe: Vector3 = _v3(b2 + out2 * d_toe, wy + 0.15)
				var a_top: Vector3 = _v3(a2 + out2 * d_top, ya_top); var b_top: Vector3 = _v3(b2 + out2 * d_top, yb_top)
				var a_tk: Vector3 = _v3(a2 + out2 * d_tuck, ya_tk); var b_tk: Vector3 = _v3(b2 + out2 * d_tuck, yb_tk)
				var v_toe: float = 0.35
				var v_top_a: float = v_toe + a_toe.distance_to(a_top) * UV_SCALE; var v_top_b: float = v_toe + b_toe.distance_to(b_top) * UV_SCALE
				var v_tk_a: float = v_top_a + a_top.distance_to(a_tk) * UV_SCALE; var v_tk_b: float = v_top_b + b_top.distance_to(b_tk) * UV_SCALE
				_Mesher.add_quad_oriented(st, a_in, b_in, b_toe, a_toe, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, v_toe), Vector2(u0, v_toe), c_bot, c_bot, c_toe, c_toe, n_lo)
				_Mesher.add_quad_oriented(st, a_toe, b_toe, b_top, a_top, Vector2(u0, v_toe), Vector2(u1, v_toe), Vector2(u1, v_top_b), Vector2(u0, v_top_a), c_toe, c_toe, c_top, c_top, n_hi)
				_Mesher.add_quad_oriented(st, a_top, b_top, b_tk, a_tk, Vector2(u0, v_top_a), Vector2(u1, v_top_b), Vector2(u1, v_tk_b), Vector2(u0, v_tk_a), c_top, c_top, COL_TUCK, COL_TUCK, n_bk)
				tris += 6
	if tris <= 0: return 0
	var mat_pair: Array = _build_stone_material(road_mats)
	var mi: MeshInstance3D = _Mesher.commit_mesh_instance(st, mat_pair[0] as Material, "riverbank_stone", "RiverbankStoneRevetments", parent, VIS_RANGE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, bool(mat_pair[1]), stats)
	if mi != null:
		if mi.mesh != null and mi.mesh.get_aabb().size.length() * 0.5 >= VIS_RANGE_M * 0.72 * 0.90:
			_Mats.configure_geometry_lod(mi, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
		mi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
	stats["riverbank_revetment_triangles"] = int(stats.get("riverbank_revetment_triangles", 0)) + tris
	return tris

static func _query_road_clearance(rg: _RoadGraph, mid: Vector2, top_pt: Vector2) -> float:
	if rg == null: return INF
	var y_ceil: float = INF
	for probe: Array in [[mid, 1.2], [top_pt, 0.8]]:
		var nq: Dictionary = rg.query_nearest_drivable_surface(probe[0] as Vector2)
		if bool(nq.get("found", false)):
			var dm: float = float(nq["dist_m"]); var hw: float = float(nq["half_w"])
			if not bool(nq.get("bridge", false)) and dm <= hw + float(probe[1]): return NAN
			if dm <= hw + 3.5: y_ceil = minf(y_ceil, float(nq["road_y"]) - 0.50)
	return y_ceil

static func _build_stone_material(road_mats: _Mats) -> Array:
	if ResourceLoader.exists(TEX_STONE_ALBEDO):
		var alb: Texture2D = ResourceLoader.load(TEX_STONE_ALBEDO) as Texture2D
		if alb != null:
			var m: StandardMaterial3D = StandardMaterial3D.new()
			m.resource_name = "mat_riverbank_stone_rev63"; m.albedo_texture = alb; m.albedo_color = Color.WHITE
			m.vertex_color_use_as_albedo = true; m.roughness = 0.88; m.metallic = 0.0
			if ResourceLoader.exists(TEX_STONE_NORMAL):
				var nrm: Texture2D = ResourceLoader.load(TEX_STONE_NORMAL) as Texture2D
				if nrm != null: m.normal_enabled = true; m.normal_texture = nrm; m.normal_scale = 0.85
			return [m, m.normal_enabled]
	var fb: Material = road_mats.mat_median if (road_mats != null and road_mats.mat_median != null) else _Mats.make_simple_mat(Color(0.62, 0.60, 0.54, 1.0), 0.88, 0.0, false)
	return [fb, false]

static func _eval_crest_y(pt: Vector2, wy: float, has_bt: bool, bt_y: float, y_ceil: float, dem: RefCounted, grid: Dictionary) -> float:
	var dem_y: float = bt_y if has_bt else (float(dem.call("sample_ground_y", pt.x, pt.y)) if (dem != null and dem.has_method("sample_ground_y")) else _sample_dem_grid(grid, pt.x, pt.y, wy + 1.90))
	var yt: float = clampf(dem_y + 0.08, wy + 0.90, wy + 2.80)
	return minf(yt, maxf(wy + 0.45, y_ceil)) if is_finite(y_ceil) else yt

static func _eval_tuck_y(pt: Vector2, wy: float, y_top: float, d_tuck: float, dem: RefCounted, grid: Dictionary) -> float:
	var g_tuck: float
	if dem != null and dem.has_method("sample_ground_y"): g_tuck = float(dem.call("sample_ground_y", pt.x, pt.y))
	else:
		var raw_y: float = _sample_dem_grid(grid, pt.x, pt.y, wy + 1.90); var t: float = clampf(d_tuck / 16.0, 0.0, 1.0)
		g_tuck = minf(raw_y, lerpf(wy - 0.65, raw_y, t * t * (3.0 - 2.0 * t)))
	return maxf(wy - 0.85, minf(y_top - 0.45, g_tuck - 0.35))

static func _parse_dem_grid(sector_data: Dictionary) -> Dictionary:
	var raw_dem: Variant = sector_data.get("dem_heightfield", sector_data.get("dem_grid", null))
	if not (raw_dem is Dictionary): return {}
	var d: Dictionary = raw_dem as Dictionary; var bbox: Dictionary = sector_data.get("bbox_metric_xz", d.get("bbox_xz", {})) as Dictionary
	var nx: int = int(d.get("nx", d.get("cols", 0))); var nz: int = int(d.get("nz", d.get("rows", 0)))
	var x0: float = float(d.get("x_min", d.get("origin_x", bbox.get("x_min", -1000.0)))); var z0: float = float(d.get("z_min", d.get("origin_z", bbox.get("z_min", -3000.0))))
	var cm: float = maxf(float(d.get("cell_size_m", d.get("step_m", 0.0))), 1.0)
	var x1: float = float(d.get("x_max", bbox.get("x_max", x0 + maxf(1.0, float(nx - 1)) * cm))); var z1: float = float(d.get("z_max", bbox.get("z_max", z0 + maxf(1.0, float(nz - 1)) * cm)))
	var raw_rows: Variant = d.get("rows_s_to_n", d.get("heights", d.get("rows", null)))
	var s2n: bool = d.has("rows_s_to_n") or str(d.get("row_order", "")).to_lower() == "s_to_n"
	if not (raw_rows is Array) or (raw_rows as Array).is_empty(): return {}
	var arr: Array = raw_rows as Array; var hs: PackedFloat32Array = PackedFloat32Array()
	if arr[0] is Array:
		nz = arr.size(); nx = (arr[0] as Array).size(); hs.resize(nx * nz)
		for iz: int in range(nz):
			for ix: int in range(mini(nx, (arr[iz] as Array).size())): hs[iz * nx + ix] = float((arr[iz] as Array)[ix])
	elif nx >= 2 and nz >= 2 and arr.size() >= nx * nz:
		hs.resize(nx * nz)
		for i: int in range(nx * nz): hs[i] = float(arr[i])
	return {"nx": nx, "nz": nz, "x0": x0, "x1": x1, "z0": z0, "z1": z1, "s2n": s2n, "hs": hs} if (nx >= 2 and nz >= 2 and hs.size() == nx * nz) else {}

static func _sample_dem_grid(g: Dictionary, x: float, z: float, fallback: float) -> float:
	if g.is_empty(): return fallback
	var nx: int = int(g["nx"]); var nz: int = int(g["nz"]); var hs: PackedFloat32Array = g["hs"] as PackedFloat32Array
	var fx: float = clampf((x - float(g["x0"])) / maxf(float(g["x1"]) - float(g["x0"]), 1e-4), 0.0, 1.0) * float(nx - 1)
	var fz: float = clampf(((float(g["z1"]) - z) if bool(g["s2n"]) else (z - float(g["z0"]))) / maxf(float(g["z1"]) - float(g["z0"]), 1e-4), 0.0, 1.0) * float(nz - 1)
	var ix: int = clampi(int(floor(fx)), 0, nx - 2); var iz: int = clampi(int(floor(fz)), 0, nz - 2)
	var tx: float = fx - float(ix); var tz: float = fz - float(iz)
	return lerpf(lerpf(hs[iz * nx + ix], hs[iz * nx + ix + 1], tx), lerpf(hs[(iz + 1) * nx + ix], hs[(iz + 1) * nx + ix + 1], tx), tz)

static func _parse_flat_lots(sector_data: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var raw: Variant = sector_data.get("paved_lots", [])
	if not (raw is Array): return out
	for lv: Variant in (raw as Array):
		if not (lv is Dictionary): continue
		var d: Dictionary = lv as Dictionary
		if not bool(d.get("flat_terrace", str(d.get("kind", "")).strip_edges().to_lower() == "port_quay")): continue
		var poly: PackedVector2Array = _parse_poly_xz(d.get("points_xz", d.get("polygon_xz", d.get("pts", []))))
		if poly.size() >= 3: out.append({"poly": poly, "rect": _poly_rect(poly, 3.0)})
	return out

static func _collect_road_pts(rg: _RoadGraph, sector_id: String) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if rg == null: return out
	for ed: Dictionary in rg.get_sector_edges(sector_id):
		var lpos: PackedVector3Array = ed.get("lut_pos", PackedVector3Array()) as PackedVector3Array; var last: Vector2 = Vector2(INF, INF)
		for i: int in range(lpos.size()):
			var p2: Vector2 = Vector2(lpos[i].x, lpos[i].z)
			if i != 0 and i != lpos.size() - 1 and last.distance_squared_to(p2) < 625.0: continue
			last = p2; out.append(p2)
	return out

static func _near_any_pt(pt: Vector2, pts: PackedVector2Array, max_d: float) -> bool:
	var r2: float = max_d * max_d
	for p: Vector2 in pts:
		if pt.distance_squared_to(p) <= r2: return true
	return false

static func _inside_other_river(pt: Vector2, self_idx: int, polys_info: Array[Dictionary]) -> bool:
	for j: int in range(polys_info.size()):
		if j != self_idx and (polys_info[j]["rect"] as Rect2).has_point(pt) and Geometry2D.is_point_in_polygon(pt, polys_info[j]["poly"] as PackedVector2Array): return true
	return false

static func _hits_flat_lots(pt: Vector2, lots: Array[Dictionary], pad: float) -> bool:
	var p2: float = pad * pad
	for lt: Dictionary in lots:
		if not (lt["rect"] as Rect2).has_point(pt): continue
		var poly: PackedVector2Array = lt["poly"] as PackedVector2Array
		if Geometry2D.is_point_in_polygon(pt, poly): return true
		for i: int in range(poly.size()):
			if pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % poly.size()])) <= p2: return true
	return false

static func _parse_poly_xz(raw: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array; var p: Vector2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(p) > 0.25: out.append(p)
	if out.size() >= 2 and out[0].distance_squared_to(out[out.size() - 1]) <= 0.25: out.remove_at(out.size() - 1)
	return out

static func _poly_rect(poly: PackedVector2Array, grow_m: float) -> Rect2:
	var mn: Vector2 = Vector2(INF, INF); var mx: Vector2 = Vector2(-INF, -INF)
	for p: Vector2 in poly: mn = Vector2(minf(mn.x, p.x), minf(mn.y, p.y)); mx = Vector2(maxf(mx.x, p.x), maxf(mx.y, p.y))
	return Rect2(mn, mx - mn).grow(grow_m)

static func _poly_signed_area2(poly: PackedVector2Array) -> float:
	var s: float = 0.0; var n: int = poly.size()
	for i: int in range(n): var a: Vector2 = poly[i]; var b: Vector2 = poly[(i + 1) % n]; s += a.x * b.y - b.x * a.y
	return s

static func _v3(p: Vector2, y: float) -> Vector3: return Vector3(p.x, y, p.y)
