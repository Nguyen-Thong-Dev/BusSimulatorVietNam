extends RefCounted

# 4-Zone Mountable 13cm Beveled Curbs, 2.4m Terrazzo Sidewalk, Mountain Drainage Gutter,
# 3-Layer Splat Terrain Skirts & Tropical Valley Horizon.

const _GC := preload("res://core/GameConstants.gd")
const _SplineMath := preload("res://world/road/RoadSplineMath.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")

const TERRAIN_RING_DISTS: Array = [0.0, 2.2, 8.5, 20.0, 40.0, 65.0]
const VALLEY_FLOOR_Y: float = -0.45
const SUBCHUNK_AABB_GROW_M: float = 18.0


func build_zone_curbs_and_sidewalks(
	spline: _SplineMath,
	mats: _Mats,
	ctx: Dictionary,
	stations: Array[Dictionary]
) -> void:
	var n_st: int = stations.size()
	if n_st < 2:
		return

	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var st_yard_curbs: Array[SurfaceTool] = _Mesher.make_surface_tool_array(subs_per_zone)
	var st_yard_sws: Array[SurfaceTool] = _Mesher.make_surface_tool_array(subs_per_zone)
	var st_hwy_curbs: Array[SurfaceTool] = _Mesher.make_surface_tool_array(subs_per_zone)
	var st_mtn_gutters: Array[SurfaceTool] = _Mesher.make_surface_tool_array(subs_per_zone)
	var yard_curb_tris: PackedInt32Array = _make_zero_int_array(subs_per_zone)
	var yard_sw_tris: PackedInt32Array = _make_zero_int_array(subs_per_zone)
	var hwy_curb_tris: PackedInt32Array = _make_zero_int_array(subs_per_zone)
	var mtn_gutter_tris: PackedInt32Array = _make_zero_int_array(subs_per_zone)

	var col_faces: PackedVector3Array = PackedVector3Array()
	var total_edge_tris: int = 0

	var c_white: Color = Color(1.0, 1.0, 1.0, 1.0)
	var c_sw_edge: Color = Color(0.96, 0.95, 0.93, 1.0)
	var c_sw_back: Color = Color(0.84, 0.82, 0.78, 1.0)
	var c_gut_edge: Color = Color(0.88, 0.86, 0.82, 1.0)
	var c_gut_trough: Color = Color(0.66, 0.63, 0.57, 1.0)
	var c_gut_crest: Color = Color(0.86, 0.83, 0.77, 1.0)
	var c_gut_back: Color = Color(0.72, 0.65, 0.58, 1.0)

	for i: int in range(n_st - 1):
		var st0: Dictionary = stations[i]
		var st1: Dictionary = stations[i + 1]
		var seg_zone: String = str(st0["zone"])
		if seg_zone == "bumps":
			continue

		var s0: float = float(st0["s_m"])
		var s1: float = float(st1["s_m"])
		var sub: int = spline.get_local_sub_at_s(seg_zone, 0.5 * (s0 + s1))

		for side_sign: float in [-1.0, 1.0]:
			var eo0: Array[Vector3] = _get_station_edge_and_out_dir(spline, st0, side_sign)
			var eo1: Array[Vector3] = _get_station_edge_and_out_dir(spline, st1, side_sign)
			var e0: Vector3 = eo0[0]
			var out0: Vector3 = eo0[1]
			var e1: Vector3 = eo1[0]
			var out1: Vector3 = eo1[1]

			if seg_zone == "yard":
				var yc_top0: float = 0.13 * _eval_yard_curb_scale(s0)
				var yc_top1: float = 0.13 * _eval_yard_curb_scale(s1)
				var cu0: float = s0 * 0.5
				var cu1: float = s1 * 0.5
				_emit_profile_strip_quad(st_yard_curbs[sub], col_faces, e0, out0, e1, out1, 0.0, 0.0, 0.0, 0.13, yc_top0, yc_top1, cu0, cu1, 0.98, 0.32, c_white, c_white)
				_emit_profile_strip_quad(st_yard_curbs[sub], col_faces, e0, out0, e1, out1, 0.13, yc_top0, yc_top1, 0.28, yc_top0, yc_top1, cu0, cu1, 0.32, 0.04, c_white, c_white)
				yard_curb_tris[sub] += 4
				total_edge_tris += 4

				var su0: float = s0 / 1.6
				var su1: float = s1 / 1.6
				var ysw_out0: float = lerpf(-0.06, 0.10, _eval_yard_sidewalk_scale(s0))
				var ysw_out1: float = lerpf(-0.06, 0.10, _eval_yard_sidewalk_scale(s1))
				_emit_profile_strip_quad(st_yard_sws[sub], col_faces, e0, out0, e1, out1, 0.28, yc_top0, yc_top1, 2.68, ysw_out0, ysw_out1, su0, su1, 0.0, 1.50, c_sw_edge, c_sw_edge)
				_emit_profile_strip_quad(st_yard_sws[sub], col_faces, e0, out0, e1, out1, 2.68, ysw_out0, ysw_out1, 2.95, -0.08, -0.08, su0, su1, 1.50, 1.67, c_sw_edge, c_sw_back)
				yard_sw_tris[sub] += 4
				total_edge_tris += 4

			elif seg_zone == "highway":
				var yh_top0: float = 0.13 * _eval_highway_curb_scale(s0)
				var yh_top1: float = 0.13 * _eval_highway_curb_scale(s1)
				var hu0: float = s0 * 0.5
				var hu1: float = s1 * 0.5
				_emit_profile_strip_quad(st_hwy_curbs[sub], col_faces, e0, out0, e1, out1, 0.0, 0.0, 0.0, 0.13, yh_top0, yh_top1, hu0, hu1, 0.98, 0.32, c_white, c_white)
				_emit_profile_strip_quad(st_hwy_curbs[sub], col_faces, e0, out0, e1, out1, 0.13, yh_top0, yh_top1, 0.28, yh_top0, yh_top1, hu0, hu1, 0.32, 0.04, c_white, c_white)
				_emit_profile_strip_quad(st_hwy_curbs[sub], col_faces, e0, out0, e1, out1, 0.28, yh_top0, yh_top1, 0.52, -0.06, -0.06, hu0, hu1, 0.04, 0.80, c_white, c_sw_back)
				hwy_curb_tris[sub] += 6
				total_edge_tris += 6

			elif seg_zone == "mountain":
				var gs0: float = _eval_mountain_gutter_scale(float(st0["s_query"]), side_sign, st0["right"], float(st0["kappa"]))
				var gs1: float = _eval_mountain_gutter_scale(float(st1["s_query"]), side_sign, st1["right"], float(st1["kappa"]))
				if gs0 <= 0.001 and gs1 <= 0.001:
					continue
				var gu0: float = s0 * 0.25
				var gu1: float = s1 * 0.25
				var yg_dip0: float = -0.07 * gs0
				var yg_dip1: float = -0.07 * gs1
				var yg_top0: float = 0.10 * gs0
				var yg_top1: float = 0.10 * gs1
				_emit_profile_strip_quad(st_mtn_gutters[sub], col_faces, e0, out0, e1, out1, 0.0, 0.0, 0.0, 0.45, yg_dip0, yg_dip1, gu0, gu1, 0.0, 0.38, c_gut_edge, c_gut_trough)
				_emit_profile_strip_quad(st_mtn_gutters[sub], col_faces, e0, out0, e1, out1, 0.45, yg_dip0, yg_dip1, 0.95, yg_top0, yg_top1, gu0, gu1, 0.38, 0.78, c_gut_trough, c_gut_crest)
				_emit_profile_strip_quad(st_mtn_gutters[sub], col_faces, e0, out0, e1, out1, 0.95, yg_top0, yg_top1, 1.20, -0.11, -0.11, gu0, gu1, 0.78, 1.00, c_gut_crest, c_gut_back)
				mtn_gutter_tris[sub] += 6
				total_edge_tris += 6

	for sub: int in range(subs_per_zone):
		if yard_curb_tris[sub] > 0:
			_commit_edge_surface(ctx, st_yard_curbs[sub], mats.mat_curb, "curb", "Curb_yard_%d" % sub, "yard", sub)
		if yard_sw_tris[sub] > 0:
			_commit_edge_surface(ctx, st_yard_sws[sub], mats.mat_sidewalk, "sidewalk", "Sidewalk_yard_%d" % sub, "yard", sub)
		if hwy_curb_tris[sub] > 0:
			_commit_edge_surface(ctx, st_hwy_curbs[sub], mats.mat_curb, "curb", "Curb_highway_%d" % sub, "highway", sub)
		if mtn_gutter_tris[sub] > 0:
			_commit_edge_surface(ctx, st_mtn_gutters[sub], mats.mat_gutter, "gutter", "MountainDrainageGutter_%d" % sub, "mountain", sub)

	var world_root: Node3D = ctx["world_root"] as Node3D
	_Mesher.add_concave_collision_body(world_root, "CurbSidewalkCollision", col_faces, _GC.LAYER_ROAD_TERRAIN)
	(ctx["build_stats"] as Dictionary)["curb_sidewalk_triangles"] = total_edge_tris


func build_terrain_skirts_and_valley(
	spline: _SplineMath,
	mats: _Mats,
	ctx: Dictionary,
	stations: Array[Dictionary]
) -> void:
	var t_stations: Array[Dictionary] = []
	var last_s: float = -999.0
	var last_zone: String = ""
	var last_chunk: int = -1
	var n_all: int = stations.size()
	for i: int in range(n_all):
		var st: Dictionary = stations[i]
		var s: float = float(st["s_m"])
		var zid: String = str(st["zone"])
		var c_idx: int = spline.get_subchunk_index_at_s(float(st["s_query"]), zid)
		if (i == 0) or (i == n_all - 1) or (zid != last_zone) or (c_idx != last_chunk) or (s - last_s >= 2.1):
			t_stations.append(st)
			last_s = s
			last_zone = zid
			last_chunk = c_idx

	var n_t: int = t_stations.size()
	if n_t < 2:
		return

	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var rings: int = TERRAIN_RING_DISTS.size()
	var total_terrain_tris: int = 0

	var side_pts: Array = [[], []]
	var side_cols: Array = [[], []]
	for si: int in range(2):
		var side_sign: float = -1.0 if si == 0 else 1.0
		var pts_arr: Array = []
		var cols_arr: Array = []
		pts_arr.resize(n_t)
		cols_arr.resize(n_t)
		for i: int in range(n_t):
			var st: Dictionary = t_stations[i]
			var s_q: float = float(st["s_query"])
			var zid: String = str(st["zone"])
			var rock_w: float = _eval_rock_cliff_strength(s_q, side_sign, st["right"], float(st["kappa"]))
			var row_p: PackedVector3Array = PackedVector3Array()
			var row_c: PackedColorArray = PackedColorArray()
			row_p.resize(rings)
			row_c.resize(rings)
			for r_idx: int in range(rings):
				row_p[r_idx] = _eval_terrain_point_from_station(spline, st, side_sign, float(TERRAIN_RING_DISTS[r_idx]))
			var edge_y: float = (st["pos"] as Vector3).y
			var is_cut_slope: bool = (rock_w > 0.12) and (row_p[3].y > edge_y + 1.0)
			for r_idx: int in range(rings):
				row_c[r_idx] = _eval_terrain_splat_color(row_p[r_idx], r_idx, zid, rock_w if is_cut_slope else 0.0)
			pts_arr[i] = row_p
			cols_arr[i] = row_c
		side_pts[si] = pts_arr
		side_cols[si] = cols_arr

	var shoulder_col_faces: PackedVector3Array = PackedVector3Array()
	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var zone_visual_roots: Dictionary = ctx["zone_visual_roots"] as Dictionary
	var world_root: Node3D = ctx["world_root"] as Node3D
	var stats: Dictionary = ctx["build_stats"] as Dictionary

	for z_idx: int in range(_SplineMath.ZONE_ORDER.size()):
		var z_key: String = str(_SplineMath.ZONE_ORDER[z_idx])
		var st_subs: Array[SurfaceTool] = _Mesher.make_surface_tool_array(subs_per_zone)
		var sub_tris: PackedInt32Array = _make_zero_int_array(subs_per_zone)

		for i: int in range(n_t - 1):
			var st0: Dictionary = t_stations[i]
			var st1: Dictionary = t_stations[i + 1]
			if str(st0["zone"]) != z_key:
				continue

			var sub: int = spline.get_local_sub_at_s(z_key, 0.5 * (float(st0["s_m"]) + float(st1["s_m"])))
			var chunk_idx: int = z_idx * subs_per_zone + sub
			var st_terrain: SurfaceTool = st_subs[sub]

			for si: int in range(2):
				var side_sign: float = -1.0 if si == 0 else 1.0
				var rp0: PackedVector3Array = side_pts[si][i]
				var rp1: PackedVector3Array = side_pts[si][i + 1]
				var rc0: PackedColorArray = side_cols[si][i]
				var rc1: PackedColorArray = side_cols[si][i + 1]

				for r_idx: int in range(rings - 1):
					var p00: Vector3 = rp0[r_idx]
					var p01: Vector3 = rp0[r_idx + 1]
					var p10: Vector3 = rp1[r_idx]
					var p11: Vector3 = rp1[r_idx + 1]
					if p00.distance_squared_to(p01) < 1e-4 and p10.distance_squared_to(p11) < 1e-4:
						continue

					_Mesher.expand_subchunk_aabb(ctx, chunk_idx, p00)
					_Mesher.expand_subchunk_aabb(ctx, chunk_idx, p01)
					_Mesher.expand_subchunk_aabb(ctx, chunk_idx, p10)
					_Mesher.expand_subchunk_aabb(ctx, chunk_idx, p11)

					var u00: Vector2 = Vector2(p00.x * 0.09, p00.z * 0.09)
					var u10: Vector2 = Vector2(p10.x * 0.09, p10.z * 0.09)
					var u11: Vector2 = Vector2(p11.x * 0.09, p11.z * 0.09)
					var u01: Vector2 = Vector2(p01.x * 0.09, p01.z * 0.09)
					if side_sign > 0.0:
						_Mesher.add_quad_oriented(st_terrain, p00, p10, p11, p01, u00, u10, u11, u01, rc0[r_idx], rc1[r_idx], rc1[r_idx + 1], rc0[r_idx + 1], Vector3.UP)
					else:
						_Mesher.add_quad_oriented(st_terrain, p01, p11, p10, p00, u01, u11, u10, u00, rc0[r_idx + 1], rc1[r_idx + 1], rc1[r_idx], rc0[r_idx], Vector3.UP)
					sub_tris[sub] += 2

					if r_idx == 1 or (r_idx == 0 and z_key != "yard"):
						_Mesher.append_collision_quad(shoulder_col_faces, p00, p10, p11, p01, Vector3.UP)

		var skirt_shadow: GeometryInstance3D.ShadowCastingSetting = (
			GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			if z_key == "mountain"
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		)
		for sub: int in range(subs_per_zone):
			if sub_tris[sub] <= 0:
				continue
			var parent_vis: Node3D = subchunk_roots[z_idx * subs_per_zone + sub] as Node3D
			if parent_vis == null:
				parent_vis = zone_visual_roots.get(z_key, world_root) as Node3D
			var mi: MeshInstance3D = _Mesher.commit_mesh_instance(
				st_subs[sub], mats.mat_terrain, "terrain", "TerrainSkirt_%s_%d" % [z_key, sub], parent_vis,
				_Mats.VIS_RANGE_ROAD_TERRAIN_M, skirt_shadow, true, stats
			)
			if mi != null:
				total_terrain_tris += sub_tris[sub]

	# Finalize tight road + terrain skirt subchunk AABBs grown by 18.0m
	var subchunk_aabbs: Array = ctx["subchunk_aabbs"] as Array
	var subchunk_has_aabb: Array = ctx["subchunk_has_aabb"] as Array
	for ci: int in range(subchunk_aabbs.size()):
		if ci < subchunk_has_aabb.size() and bool(subchunk_has_aabb[ci]):
			subchunk_aabbs[ci] = (subchunk_aabbs[ci] as AABB).grow(SUBCHUNK_AABB_GROW_M)

	_Mesher.add_concave_collision_body(world_root, "ShoulderTerrainCollision", shoulder_col_faces, _GC.LAYER_ROAD_TERRAIN)
	total_terrain_tris += _build_valley_floor_and_horizon(mats, world_root, stats)
	stats["terrain_triangles"] = total_terrain_tris


func eval_terrain_point_at_s(spline: _SplineMath, s_m: float, lateral_m: float) -> Vector3:
	var smp: Dictionary = spline.get_spline_sample_at_s(s_m)
	var w: float = float(smp["width_m"])
	var half_w: float = w * 0.5
	if absf(lateral_m) <= half_w:
		var pert: float = spline.eval_surface_perturbation(s_m, lateral_m, w)
		return (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lateral_m + (smp["up"] as Vector3) * pert

	var kappa: float = spline.compute_signed_kappa_at_s(s_m)
	var s_q: float = fposmod(s_m, spline.total_length_m) if spline.is_closed_loop else clampf(s_m, 0.0, spline.total_length_m)
	var zone_id: String = str(smp["zone"])
	var side_sign: float = 1.0 if lateral_m >= 0.0 else -1.0
	var out_dist: float = absf(lateral_m) - half_w

	# Props mounted on the yard Terrazzo sidewalk sit flush on top of the sidewalk
	if zone_id == "yard" and out_dist >= 0.28 and out_dist <= 2.75:
		var right_v: Vector3 = smp["right"]
		var up_v: Vector3 = smp["up"]
		var edge_lat: float = side_sign * half_w
		var edge_pos: Vector3 = (smp["pos"] as Vector3) + right_v * edge_lat + up_v * spline.eval_surface_perturbation(s_q, edge_lat, w)
		var flat_r: Vector3 = Vector3(right_v.x, 0.0, right_v.z)
		flat_r = flat_r.normalized() if flat_r.length_squared() >= 1e-6 else Vector3(1.0, 0.0, 0.0)
		var y_in: float = 0.13 * _eval_yard_curb_scale(s_q)
		var y_out: float = lerpf(-0.06, 0.10, _eval_yard_sidewalk_scale(s_q))
		var sw_t: float = clampf((out_dist - 0.28) / 2.40, 0.0, 1.0)
		var p_sw: Vector3 = edge_pos + flat_r * (side_sign * out_dist)
		return Vector3(p_sw.x, edge_pos.y + lerpf(y_in, y_out, sw_t), p_sw.z)

	var pseudo_st: Dictionary = {
		"s_m": s_q, "s_query": s_q, "zone": zone_id,
		"pos": smp["pos"], "right": smp["right"], "up": smp["up"],
		"width_m": w, "kappa": kappa,
	}
	var rings: int = TERRAIN_RING_DISTS.size()
	if out_dist >= float(TERRAIN_RING_DISTS[rings - 1]):
		return _eval_terrain_point_from_station(spline, pseudo_st, side_sign, out_dist)
	for r_i: int in range(rings - 1):
		var d0: float = float(TERRAIN_RING_DISTS[r_i])
		var d1: float = float(TERRAIN_RING_DISTS[r_i + 1])
		if out_dist >= d0 and out_dist <= d1:
			var t: float = clampf((out_dist - d0) / maxf(d1 - d0, 1e-5), 0.0, 1.0)
			var pa: Vector3 = _eval_terrain_point_from_station(spline, pseudo_st, side_sign, d0)
			var pb: Vector3 = _eval_terrain_point_from_station(spline, pseudo_st, side_sign, d1)
			return pa.lerp(pb, t)
	return _eval_terrain_point_from_station(spline, pseudo_st, side_sign, out_dist)


func _eval_yard_curb_scale(s_m: float) -> float:
	return 0.0 if s_m >= 550.0 else clampf((550.0 - s_m) / 8.0, 0.0, 1.0)


func _eval_yard_sidewalk_scale(s_m: float) -> float:
	if s_m >= 550.0:
		return 0.0
	return minf(clampf(s_m / 6.0, 0.0, 1.0), clampf((550.0 - s_m) / 8.0, 0.0, 1.0))


func _eval_highway_curb_scale(s_m: float) -> float:
	if s_m < 100.0:
		return 1.0
	if s_m < 3200.0:
		return 0.0
	return clampf((s_m - 3200.0) / 8.0, 0.0, 1.0)


func _eval_mountain_gutter_scale(s_q: float, side_sign: float, right: Vector3, kappa: float) -> float:
	var rock_w: float = _eval_rock_cliff_strength(s_q, side_sign, right, kappa)
	return 0.0 if rock_w <= 0.18 else clampf((rock_w - 0.18) / 0.18, 0.0, 1.0)


func _get_station_edge_and_out_dir(spline: _SplineMath, st: Dictionary, side_sign: float) -> Array[Vector3]:
	var s_q: float = float(st["s_query"])
	var pos: Vector3 = st["pos"]
	var right: Vector3 = st["right"]
	var up: Vector3 = st["up"]
	var w: float = float(st["width_m"])
	var edge_lat: float = side_sign * w * 0.5
	var edge_pos: Vector3 = pos + right * edge_lat + up * spline.eval_surface_perturbation(s_q, edge_lat, w)
	var flat_right: Vector3 = Vector3(right.x, 0.0, right.z)
	flat_right = flat_right.normalized() if flat_right.length_squared() >= 1e-6 else Vector3(1.0, 0.0, 0.0)
	return [edge_pos, flat_right * side_sign]


func _emit_profile_strip_quad(
	st: SurfaceTool, col_faces: PackedVector3Array,
	e0: Vector3, out0: Vector3, e1: Vector3, out1: Vector3,
	d_a: float, y_a0: float, y_a1: float, d_b: float, y_b0: float, y_b1: float,
	u0: float, u1: float, v_a: float, v_b: float, c_a: Color, c_b: Color
) -> void:
	var v00: Vector3 = e0 + out0 * d_a + Vector3(0.0, y_a0, 0.0)
	var v10: Vector3 = e1 + out1 * d_a + Vector3(0.0, y_a1, 0.0)
	var v11: Vector3 = e1 + out1 * d_b + Vector3(0.0, y_b1, 0.0)
	var v01: Vector3 = e0 + out0 * d_b + Vector3(0.0, y_b0, 0.0)
	var out_avg: Vector3 = (out0 + out1).normalized()
	var exp_n: Vector3 = (-out_avg * (0.5 * ((y_b0 - y_a0) + (y_b1 - y_a1))) + Vector3.UP * (d_b - d_a)).normalized()
	if exp_n.length_squared() < 1e-6:
		exp_n = Vector3.UP
	_Mesher.add_quad_cw_with_collision(
		st, col_faces, v00, v10, v11, v01,
		Vector2(u0, v_a), Vector2(u1, v_a), Vector2(u1, v_b), Vector2(u0, v_b),
		c_a, c_a, c_b, c_b, exp_n
	)


func _commit_edge_surface(
	ctx: Dictionary, st: SurfaceTool, mat: Material, mat_key: String, node_name: String, zone_id: String, sub: int
) -> void:
	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var zone_visual_roots: Dictionary = ctx["zone_visual_roots"] as Dictionary
	var world_root: Node3D = ctx["world_root"] as Node3D
	var z_idx: int = maxi(0, _SplineMath.ZONE_ORDER.find(zone_id))
	var chunk_idx: int = z_idx * _GC.ROUTE_SUBCHUNKS_PER_ZONE + sub
	var parent_vis: Node3D = subchunk_roots[chunk_idx] as Node3D if chunk_idx < subchunk_roots.size() else null
	if parent_vis == null:
		parent_vis = zone_visual_roots.get(zone_id, world_root) as Node3D
	_Mesher.commit_mesh_instance(
		st, mat, mat_key, node_name, parent_vis,
		_Mats.VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, ctx["build_stats"] as Dictionary
	)


func _eval_rock_cliff_strength(s_m: float, side_sign: float, right: Vector3, kappa: float) -> float:
	if s_m < 1660.0 or s_m > 3160.0:
		return 0.0
	var mtn_fade: float = minf(clampf((s_m - 1660.0) / 45.0, 0.0, 1.0), clampf((3160.0 - s_m) / 45.0, 0.0, 1.0))
	var inside_curve_fade: float = clampf(1.0 - (side_sign * kappa - 0.002) / 0.008, 0.0, 1.0)
	if inside_curve_fade <= 0.001:
		return 0.0

	var climb_w: float = 0.0
	if side_sign < 0.0 and s_m <= 2310.0:
		climb_w = clampf((2310.0 - s_m) / 45.0, 0.0, 1.0)

	var desc_w: float = 0.0
	if s_m >= 2270.0:
		var desc_env: float = clampf((s_m - 2270.0) / 45.0, 0.0, 1.0)
		var flat_r: Vector2 = Vector2(right.x, right.z)
		if flat_r.length_squared() > 1e-6:
			flat_r = flat_r.normalized()
		var uphill_w: float = clampf((-(flat_r.y * side_sign) - 0.05) / 0.45, 0.0, 1.0)
		desc_w = desc_env * uphill_w

	return mtn_fade * inside_curve_fade * maxf(climb_w, desc_w)


func _eval_terrain_splat_color(world_p: Vector3, r_idx: int, zone_id: String, cliff_w: float) -> Color:
	var shade: float = clampf(
		0.95 + 0.08 * sin(world_p.x * 0.019 + world_p.z * 0.023) + 0.04 * cos((world_p.x - world_p.z) * 0.011),
		0.78, 1.08
	)
	var patch_r: float = clampf(0.10 + 0.10 * sin(world_p.x * 0.031 - world_p.z * 0.027), 0.04, 0.22)
	var base_r: float = 0.08
	var base_g: float = 0.92
	var base_b: float = 0.0
	match r_idx:
		0:
			base_r = 0.92 if zone_id == "bumps" else 0.86
			base_g = 1.0 - base_r
			shade *= 0.94
		1:
			base_r = 0.78 if zone_id == "bumps" else 0.66
			base_g = 1.0 - base_r
			shade *= 0.96
		2:
			base_r = 0.14 + patch_r * 0.45
			base_g = 1.0 - base_r
		_:
			if zone_id == "mountain" and world_p.y > 14.0 and r_idx >= 3:
				base_b = 0.08
				base_g = 0.84

	if cliff_w > 0.01:
		var cw: float = clampf(cliff_w, 0.0, 1.0)
		var rock_w: Vector3 = Vector3(0.06, 0.76, 0.18)
		match r_idx:
			0:
				rock_w = Vector3(0.88, 0.08, 0.04)
			1:
				rock_w = Vector3(0.34, 0.08, 0.58)
				shade *= 0.92
			2:
				rock_w = Vector3(0.18, 0.08, 0.74)
			3:
				rock_w = Vector3(0.14, 0.12, 0.74)
				shade *= 1.02
			4:
				rock_w = Vector3(0.08, 0.28, 0.64)
		base_r = lerpf(base_r, rock_w.x, cw)
		base_g = lerpf(base_g, rock_w.y, cw)
		base_b = lerpf(base_b, rock_w.z, cw)

	return Color(base_r, base_g, base_b, clampf(shade, 0.75, 1.10))


func _eval_terrain_point_from_station(
	spline: _SplineMath, st: Dictionary, side_sign: float, raw_out_dist: float
) -> Vector3:
	var s_q: float = float(st["s_query"])
	var s_m: float = float(st.get("s_m", s_q))
	var zid: String = str(st.get("zone", ""))
	var pos: Vector3 = st["pos"]
	var right: Vector3 = st["right"]
	var up: Vector3 = st["up"]
	var w: float = float(st["width_m"])
	var kappa: float = float(st["kappa"])

	var edge_lat: float = side_sign * w * 0.5
	var edge_pos: Vector3 = pos + right * edge_lat + up * spline.eval_surface_perturbation(s_q, edge_lat, w)
	if raw_out_dist <= 0.001:
		if zid == "yard":
			return edge_pos - Vector3(0.0, 0.06 * _eval_yard_curb_scale(s_m), 0.0)
		elif zid == "highway":
			return edge_pos - Vector3(0.0, 0.06 * _eval_highway_curb_scale(s_m), 0.0)
		elif zid == "mountain":
			var gs: float = _eval_mountain_gutter_scale(s_q, side_sign, right, kappa)
			if gs > 0.001:
				return edge_pos - Vector3(0.0, 0.12 * gs, 0.0)
		return edge_pos

	var eff_dist: float = raw_out_dist
	if side_sign * kappa > 0.004:
		var max_inner_reach: float = maxf(2.4, (1.0 / absf(kappa)) * 0.92 - w * 0.5)
		eff_dist = minf(raw_out_dist, max_inner_reach)

	var flat_right: Vector3 = Vector3(right.x, 0.0, right.z)
	flat_right = flat_right.normalized() if flat_right.length_squared() >= 1e-6 else Vector3(1.0, 0.0, 0.0)
	var p_xz: Vector3 = edge_pos + flat_right * (side_sign * eff_dist)
	var target_y: float = edge_pos.y

	if raw_out_dist <= 2.3:
		target_y = edge_pos.y - (0.06 if zid == "yard" else 0.05)
	else:
		var eff_extra_d: float = maxf(0.0, eff_dist - 2.2)
		var organic: float = sin(p_xz.x * 0.017) * cos(p_xz.z * 0.019) * 1.4 + sin((p_xz.x + p_xz.z) * 0.009) * 1.1
		var rock_w: float = _eval_rock_cliff_strength(s_q, side_sign, right, kappa)

		if rock_w > 0.02:
			var cliff_rise: float = (
				minf(eff_extra_d * 0.76, 20.5) * rock_w + organic * 0.65 * rock_w
				if raw_out_dist <= 40.5
				else minf(eff_extra_d * 0.56, 17.0) * rock_w + organic * 1.2 * rock_w
			)
			var rock_y: float = edge_pos.y + cliff_rise
			var base_y: float = edge_pos.y - 0.10
			if edge_pos.y > 4.5:
				var drop_t: float = clampf(eff_extra_d / 52.0, 0.0, 1.0)
				base_y = lerpf(edge_pos.y - 0.15, VALLEY_FLOOR_Y + maxf(0.0, organic), drop_t * drop_t * (3.0 - 2.0 * drop_t))
			else:
				base_y = lerpf(edge_pos.y - 0.08, VALLEY_FLOOR_Y + organic * 0.5, clampf(eff_extra_d / 28.0, 0.0, 1.0))
			target_y = lerpf(base_y, rock_y, rock_w)
		elif edge_pos.y > 4.5:
			var drop_t: float = clampf(eff_extra_d / 52.0, 0.0, 1.0)
			target_y = lerpf(edge_pos.y - 0.15, VALLEY_FLOOR_Y + maxf(0.0, organic), drop_t * drop_t * (3.0 - 2.0 * drop_t))
		else:
			var blend_t: float = clampf(eff_extra_d / 28.0, 0.0, 1.0)
			var hill_mod: float = organic * clampf((eff_dist - 12.0) / 40.0, 0.0, 1.0)
			target_y = lerpf(edge_pos.y - 0.08, VALLEY_FLOOR_Y + hill_mod, blend_t)

	if raw_out_dist > 2.3:
		target_y = spline.clamp_terrain_y_against_other_roads(p_xz.x, target_y, p_xz.z, s_q)

	return Vector3(p_xz.x, target_y, p_xz.z)


func _build_valley_floor_and_horizon(mats: _Mats, world_root: Node3D, stats: Dictionary) -> int:
	var min_x: float = -480.0
	var max_x: float = 1920.0
	var min_z: float = -1480.0
	var max_z: float = 720.0
	var grid_x: int = 32
	var grid_z: int = 32

	var verts: Array[PackedVector3Array] = []
	var cols: Array[PackedColorArray] = []
	verts.resize(grid_z + 1)
	cols.resize(grid_z + 1)

	for gz: int in range(grid_z + 1):
		var row_v: PackedVector3Array = PackedVector3Array()
		var row_c: PackedColorArray = PackedColorArray()
		row_v.resize(grid_x + 1)
		row_c.resize(grid_x + 1)
		var wz: float = lerpf(min_z, max_z, float(gz) / float(grid_z))
		for gx: int in range(grid_x + 1):
			var wx: float = lerpf(min_x, max_x, float(gx) / float(grid_x))
			var ox: float = maxf(0.0, maxf(-60.0 - wx, wx - 1420.0))
			var oz: float = maxf(0.0, maxf(-1040.0 - wz, wz - 240.0))
			var rim_dist: float = sqrt(ox * ox + oz * oz)
			var wy: float = VALLEY_FLOOR_Y
			if rim_dist > 70.0:
				var rim_t: float = clampf((rim_dist - 70.0) / 380.0, 0.0, 1.0)
				var ridge: float = 0.55 + 0.45 * sin(wx * 0.0065 + wz * 0.0052) * cos(wx * 0.0041 - wz * 0.0073)
				wy = VALLEY_FLOOR_Y + rim_t * rim_t * 95.0 * ridge

			row_v[gx] = Vector3(wx, wy, wz)
			var elev_t: float = clampf((wy - VALLEY_FLOOR_Y) / 85.0, 0.0, 1.0)
			row_c[gx] = Color(lerpf(0.08, 0.06, elev_t), lerpf(0.92, 0.56, elev_t), lerpf(0.0, 0.38, elev_t), lerpf(0.95, 0.84, elev_t))
		verts[gz] = row_v
		cols[gz] = row_c

	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tris: int = 0
	for gz: int in range(grid_z):
		for gx: int in range(grid_x):
			var v00: Vector3 = verts[gz][gx]
			var v01: Vector3 = verts[gz][gx + 1]
			var v10: Vector3 = verts[gz + 1][gx]
			var v11: Vector3 = verts[gz + 1][gx + 1]
			_Mesher.add_quad_oriented(
				st, v00, v01, v11, v10,
				Vector2(v00.x * 0.09, v00.z * 0.09), Vector2(v01.x * 0.09, v01.z * 0.09),
				Vector2(v11.x * 0.09, v11.z * 0.09), Vector2(v10.x * 0.09, v10.z * 0.09),
				cols[gz][gx], cols[gz][gx + 1], cols[gz + 1][gx + 1], cols[gz + 1][gx], Vector3.UP
			)
			tris += 2

	_Mesher.commit_mesh_instance(
		st, mats.mat_terrain, "terrain", "TropicalValleyHorizon", world_root,
		_Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, stats
	)

	var floor_body: StaticBody3D = StaticBody3D.new()
	floor_body.name = "ValleyFloorCollision"
	floor_body.collision_layer = _GC.LAYER_ROAD_TERRAIN
	floor_body.collision_mask = 0
	var box: BoxShape3D = BoxShape3D.new()
	box.size = Vector3(2400.0, 2.0, 2200.0)
	var col: CollisionShape3D = CollisionShape3D.new()
	col.shape = box
	col.position = Vector3(720.0, VALLEY_FLOOR_Y - 1.0, -380.0)
	floor_body.add_child(col)
	world_root.add_child(floor_body)
	return tris


func _make_zero_int_array(count: int) -> PackedInt32Array:
	var arr: PackedInt32Array = PackedInt32Array()
	arr.resize(count)
	for i: int in range(count):
		arr[i] = 0
	return arr
