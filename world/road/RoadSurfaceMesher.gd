extends RefCounted

# Indexed 16-Subchunk Road Surface, Markings, Speed-Bump Overlays,
# Exact 1:1 ConcavePolygonShape3D Road Collision & Shared Geometry Primitives.

const _GC := preload("res://core/GameConstants.gd")
const _SplineMath := preload("res://world/road/RoadSplineMath.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")

const ROAD_LATERAL_FRACS: Array = [-0.50, -0.35, -0.18, 0.0, 0.18, 0.35, 0.50]


func build_zone_road_and_markings(
	spline: _SplineMath,
	mats: _Mats,
	ctx: Dictionary,
	stations: Array[Dictionary]
) -> void:
	var n_stations: int = stations.size()
	if n_stations < 2:
		return

	var world_root: Node3D = ctx["world_root"] as Node3D
	var zone_visual_roots: Dictionary = ctx["zone_visual_roots"] as Dictionary
	var zone_aabbs: Dictionary = ctx["zone_aabbs"] as Dictionary
	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var stats: Dictionary = ctx["build_stats"] as Dictionary

	# Precompute exact 7-column 3D surface positions once so adjacent zone chunks share 0.000mm seams
	var cols: int = ROAD_LATERAL_FRACS.size()
	var station_verts: Array[PackedVector3Array] = []
	var station_colors: Array[PackedColorArray] = []
	station_verts.resize(n_stations)
	station_colors.resize(n_stations)

	for i: int in range(n_stations):
		var st: Dictionary = stations[i]
		var s_q: float = float(st["s_query"])
		var pos: Vector3 = st["pos"]
		var right: Vector3 = st["right"]
		var up: Vector3 = st["up"]
		var w: float = float(st["width_m"])
		var zid: String = str(st["zone"])

		var row_v: PackedVector3Array = PackedVector3Array()
		var row_c: PackedColorArray = PackedColorArray()
		row_v.resize(cols)
		row_c.resize(cols)
		for j: int in range(cols):
			var frac: float = float(ROAD_LATERAL_FRACS[j])
			var lat_m: float = frac * w
			var pert: float = spline.eval_surface_perturbation(s_q, lat_m, w)
			row_v[j] = pos + right * lat_m + up * pert
			row_c[j] = _eval_road_vertex_color(s_q, frac, pert, zid)
		station_verts[i] = row_v
		station_colors[i] = row_c

	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var total_road_tris: int = 0

	for z_idx: int in range(_SplineMath.ZONE_ORDER.size()):
		var z_key: String = str(_SplineMath.ZONE_ORDER[z_idx])
		var z_container: Node3D = Node3D.new()
		z_container.name = "Zone_%s" % z_key
		world_root.add_child(z_container)

		var z_visual: Node3D = Node3D.new()
		z_visual.name = "Visuals"
		z_container.add_child(z_visual)
		zone_visual_roots[z_key] = z_visual

		var st_road_subs: Array[SurfaceTool] = make_surface_tool_array(subs_per_zone)
		var st_mark_subs: Array[SurfaceTool] = make_surface_tool_array(subs_per_zone)
		var road_seg_counts: PackedInt32Array = PackedInt32Array()
		var mark_prim_counts: PackedInt32Array = PackedInt32Array()
		road_seg_counts.resize(subs_per_zone)
		mark_prim_counts.resize(subs_per_zone)

		for sub: int in range(subs_per_zone):
			var sc_node: Node3D = Node3D.new()
			sc_node.name = "SubChunk_%d" % sub
			z_visual.add_child(sc_node)
			subchunk_roots[z_idx * subs_per_zone + sub] = sc_node
			road_seg_counts[sub] = 0
			mark_prim_counts[sub] = 0

		var col_faces: PackedVector3Array = PackedVector3Array()
		var chunk_aabb: AABB = AABB()
		var has_aabb: bool = false
		var zone_seg_added: int = 0

		for i: int in range(n_stations - 1):
			var st0: Dictionary = stations[i]
			var st1: Dictionary = stations[i + 1]
			if str(st0["zone"]) != z_key:
				continue

			var s0: float = float(st0["s_m"])
			var s1: float = float(st1["s_m"])
			var sub: int = spline.get_local_sub_at_s(z_key, 0.5 * (s0 + s1))
			var chunk_idx: int = z_idx * subs_per_zone + sub

			var w0: float = float(st0["width_m"])
			var w1: float = float(st1["width_m"])
			var up_avg: Vector3 = ((st0["up"] as Vector3) + (st1["up"] as Vector3)).normalized()

			var rv0: PackedVector3Array = station_verts[i]
			var rv1: PackedVector3Array = station_verts[i + 1]
			var rc0: PackedColorArray = station_colors[i]
			var rc1: PackedColorArray = station_colors[i + 1]
			var st_road: SurfaceTool = st_road_subs[sub]
			var uv_scale: float = (1.0 / 5.5) if z_key == "yard" else 0.25

			for j: int in range(cols - 1):
				var f_j: float = float(ROAD_LATERAL_FRACS[j])
				var f_j1: float = float(ROAD_LATERAL_FRACS[j + 1])
				add_quad_cw_with_collision(
					st_road, col_faces,
					rv0[j], rv1[j], rv1[j + 1], rv0[j + 1],
					Vector2(f_j * w0 * uv_scale, s0 * uv_scale),
					Vector2(f_j * w1 * uv_scale, s1 * uv_scale),
					Vector2(f_j1 * w1 * uv_scale, s1 * uv_scale),
					Vector2(f_j1 * w0 * uv_scale, s0 * uv_scale),
					rc0[j], rc1[j], rc1[j + 1], rc0[j + 1],
					up_avg
				)
				total_road_tris += 2

			if not has_aabb:
				chunk_aabb = AABB(rv0[0], Vector3.ZERO)
				has_aabb = true
			chunk_aabb = chunk_aabb.expand(rv0[0]).expand(rv0[cols - 1]).expand(rv1[0]).expand(rv1[cols - 1])

			expand_subchunk_aabb(ctx, chunk_idx, rv0[0])
			expand_subchunk_aabb(ctx, chunk_idx, rv0[cols - 1])
			expand_subchunk_aabb(ctx, chunk_idx, rv1[0])
			expand_subchunk_aabb(ctx, chunk_idx, rv1[cols - 1])

			_emit_segment_road_markings(spline, st_mark_subs[sub], st0, st1, z_key)
			road_seg_counts[sub] += 1
			mark_prim_counts[sub] += 1
			zone_seg_added += 1

		if z_key == "yard":
			_emit_yard_special_markings(spline, st_mark_subs, mark_prim_counts)
		elif z_key == "bumps":
			_emit_bumps_warning_bars(spline, st_mark_subs, mark_prim_counts)
		elif z_key == "highway":
			_emit_highway_braking_markers(spline, st_mark_subs, mark_prim_counts)

		var road_mat_key: String = "yard_concrete" if z_key == "yard" else "asphalt"
		var road_mat: Material = mats.mat_yard_concrete if z_key == "yard" else mats.mat_asphalt

		for sub: int in range(subs_per_zone):
			var sc_parent: Node3D = subchunk_roots[z_idx * subs_per_zone + sub] as Node3D
			if road_seg_counts[sub] > 0:
				var r_name: String = ("RoadSurface_%s" % z_key) if sub == 0 else ("RoadSurface_%s_%d" % [z_key, sub])
				commit_mesh_instance(
					st_road_subs[sub], road_mat, road_mat_key, r_name, sc_parent,
					_Mats.VIS_RANGE_ROAD_TERRAIN_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, true, stats
				)
			if mark_prim_counts[sub] > 0:
				commit_mesh_instance(
					st_mark_subs[sub], mats.mat_markings, "markings", "RoadMarkings_%s_%d" % [z_key, sub], sc_parent,
					_Mats.VIS_RANGE_FINE_DETAILS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats
				)

		if zone_seg_added > 0 and col_faces.size() >= 3:
			add_concave_collision_body(z_container, "RoadCollision_%s" % z_key, col_faces, _GC.LAYER_ROAD_TERRAIN)

		if has_aabb:
			zone_aabbs[z_key] = chunk_aabb.grow(70.0)

	stats["road_triangles"] = total_road_tris


func build_speed_bump_overlays(spline: _SplineMath, mats: _Mats, ctx: Dictionary) -> void:
	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var bumps_z_idx: int = maxi(0, _SplineMath.ZONE_ORDER.find("bumps"))
	var st_subs: Array[SurfaceTool] = make_surface_tool_array(subs_per_zone)
	var sub_counts: PackedInt32Array = PackedInt32Array()
	sub_counts.resize(subs_per_zone)
	for sub: int in range(subs_per_zone):
		sub_counts[sub] = 0

	var col_yellow: Color = Color(0.98, 0.78, 0.06, 1.0)
	var col_black: Color = Color(0.08, 0.08, 0.09, 1.0)

	for feat: Dictionary in spline.surface_features:
		if str(feat.get("type", "")) != "speed_bump":
			continue
		var fs: float = float(feat.get("s_start", 620.0))
		var fe: float = float(feat.get("s_end", 820.0))
		var wl: float = maxf(float(feat.get("wavelength_m", 32.0)), 4.0)
		var bw: float = maxf(float(feat.get("bump_width_m", 1.8)), 0.5)

		var s_b: float = fs
		while s_b <= fe - 0.1:
			var sub: int = spline.get_local_sub_at_s("bumps", s_b + bw * 0.5)
			var st: SurfaceTool = st_subs[sub]
			var s_sub_steps: int = 6
			var lat_stripes: int = 12
			for si: int in range(s_sub_steps):
				var sa: float = s_b + bw * (float(si) / float(s_sub_steps))
				var sb: float = s_b + bw * (float(si + 1) / float(s_sub_steps))
				var smpa: Dictionary = spline.get_spline_sample_at_s(sa)
				var smpb: Dictionary = spline.get_spline_sample_at_s(sb)
				var wa: float = float(smpa["width_m"])
				var wb: float = float(smpb["width_m"])
				var up_avg: Vector3 = ((smpa["up"] as Vector3) + (smpb["up"] as Vector3)).normalized()

				for li: int in range(lat_stripes):
					var f0: float = lerpf(-0.46, 0.46, float(li) / float(lat_stripes))
					var f1: float = lerpf(-0.46, 0.46, float(li + 1) / float(lat_stripes))
					var c: Color = col_yellow if (((li + (si >> 1)) % 2) == 0) else col_black

					var la0: float = f0 * wa
					var la1: float = f1 * wa
					var lb0: float = f0 * wb
					var lb1: float = f1 * wb
					var lift: float = 0.022

					var v00: Vector3 = (smpa["pos"] as Vector3) + (smpa["right"] as Vector3) * la0 + (smpa["up"] as Vector3) * (spline.eval_surface_perturbation(sa, la0, wa) + lift)
					var v01: Vector3 = (smpa["pos"] as Vector3) + (smpa["right"] as Vector3) * la1 + (smpa["up"] as Vector3) * (spline.eval_surface_perturbation(sa, la1, wa) + lift)
					var v10: Vector3 = (smpb["pos"] as Vector3) + (smpb["right"] as Vector3) * lb0 + (smpb["up"] as Vector3) * (spline.eval_surface_perturbation(sb, lb0, wb) + lift)
					var v11: Vector3 = (smpb["pos"] as Vector3) + (smpb["right"] as Vector3) * lb1 + (smpb["up"] as Vector3) * (spline.eval_surface_perturbation(sb, lb1, wb) + lift)
					add_quad_oriented(st, v00, v10, v11, v01, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c, c, c, c, up_avg)
			sub_counts[sub] += 1
			s_b += wl

	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var zone_visual_roots: Dictionary = ctx["zone_visual_roots"] as Dictionary
	var world_root: Node3D = ctx["world_root"] as Node3D
	var stats: Dictionary = ctx["build_stats"] as Dictionary

	for sub: int in range(subs_per_zone):
		if sub_counts[sub] <= 0:
			continue
		var parent_node: Node3D = subchunk_roots[bumps_z_idx * subs_per_zone + sub] as Node3D
		if parent_node == null:
			parent_node = zone_visual_roots.get("bumps", world_root) as Node3D
		commit_mesh_instance(
			st_subs[sub], mats.mat_speed_bump, "speed_bump", "SpeedBumpStripes_%d" % sub, parent_node,
			_Mats.VIS_RANGE_FINE_DETAILS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats
		)


func _eval_road_vertex_color(_s_m: float, lat_frac: float, pert_h: float, zone_id: String) -> Color:
	var base_v: float = 0.98
	if absf(lat_frac) > 0.14 and absf(lat_frac) < 0.36:
		base_v -= 0.04
	if zone_id == "bumps":
		if pert_h < -0.02:
			var dip_t: float = clampf(-pert_h / 0.16, 0.0, 1.0)
			return Color(lerpf(base_v, 0.54, dip_t), lerpf(base_v, 0.50, dip_t), lerpf(base_v, 0.45, dip_t), 1.0)
		elif pert_h > 0.04:
			var crest_t: float = clampf((pert_h - 0.04) / 0.16, 0.0, 1.0)
			return Color(lerpf(base_v, 1.0, crest_t), lerpf(base_v, 0.98, crest_t), lerpf(base_v, 0.94, crest_t), 1.0)
	return Color(base_v, base_v, base_v, 1.0)


func _emit_segment_road_markings(
	spline: _SplineMath,
	st: SurfaceTool,
	st0: Dictionary,
	st1: Dictionary,
	zone_id: String
) -> void:
	var s0: float = float(st0["s_m"])
	var s1: float = float(st1["s_m"])
	var w0: float = float(st0["width_m"])
	var w1: float = float(st1["width_m"])
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)
	var col_red: Color = Color(0.88, 0.22, 0.16, 1.0)

	var edge_inset: float = 0.38
	_emit_marking_ribbon(spline, st, st0, st1, -w0 * 0.5 + edge_inset, -w1 * 0.5 + edge_inset, 0.18, col_white)
	_emit_marking_ribbon(spline, st, st0, st1, w0 * 0.5 - edge_inset, w1 * 0.5 - edge_inset, 0.18, col_white)

	if zone_id == "bumps" or zone_id == "mountain":
		_emit_marking_ribbon(spline, st, st0, st1, -0.15, -0.15, 0.13, col_yellow)
		_emit_marking_ribbon(spline, st, st0, st1, 0.15, 0.15, 0.13, col_yellow)
		if zone_id == "mountain" and absf(float(st0["bank_deg"])) > 1.0 and fposmod(s0, 4.0) < 2.0:
			_emit_marking_ribbon(spline, st, st0, st1, -w0 * 0.5 + 0.14, -w1 * 0.5 + 0.14, 0.14, col_red)
			_emit_marking_ribbon(spline, st, st0, st1, w0 * 0.5 - 0.14, w1 * 0.5 - 0.14, 0.14, col_red)
	elif zone_id == "highway":
		if s0 >= 3210.0 and s1 <= 4450.0 and w0 >= 14.5:
			_emit_marking_ribbon(spline, st, st0, st1, -0.68, -0.68, 0.15, col_yellow)
			_emit_marking_ribbon(spline, st, st0, st1, 0.68, 0.68, 0.15, col_yellow)
			if fposmod(0.5 * (s0 + s1), 10.0) < 4.5:
				_emit_marking_ribbon(spline, st, st0, st1, -w0 * 0.26, -w1 * 0.26, 0.16, col_white)
				_emit_marking_ribbon(spline, st, st0, st1, w0 * 0.26, w1 * 0.26, 0.16, col_white)
		elif fposmod(0.5 * (s0 + s1), 8.0) < 3.5:
			_emit_marking_ribbon(spline, st, st0, st1, 0.0, 0.0, 0.16, col_yellow)
	elif zone_id == "yard":
		if s0 >= 250.0 and fposmod(0.5 * (s0 + s1), 8.0) < 4.0:
			_emit_marking_ribbon(spline, st, st0, st1, 0.0, 0.0, 0.16, col_yellow)


func _emit_yard_special_markings(
	spline: _SplineMath,
	st_subs: Array[SurfaceTool],
	prim_counts: PackedInt32Array
) -> void:
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)
	var col_orange: Color = Color(0.90, 0.44, 0.12, 1.0)

	var sub_bay: int = spline.get_local_sub_at_s("yard", 55.0)
	_emit_road_rect_outline(spline, st_subs[sub_bay], 45.0, 65.0, -2.3, 2.3, 0.20, col_white)
	_emit_road_rect_outline(spline, st_subs[sub_bay], 45.0, 65.0, -9.8, -5.4, 0.20, col_white)
	_emit_road_rect_outline(spline, st_subs[sub_bay], 45.0, 65.0, 5.4, 9.8, 0.20, col_white)
	_emit_road_filled_rect(spline, st_subs[sub_bay], 68.0, 69.0, -10.0, 10.0, col_yellow)
	prim_counts[sub_bay] += 4

	for cross_s: float in [26.0, 78.0]:
		var sub_c: int = spline.get_local_sub_at_s("yard", cross_s + 1.6)
		var lat: float = -9.5
		while lat < 9.5:
			_emit_road_filled_rect(spline, st_subs[sub_c], cross_s, cross_s + 3.2, lat, lat + 0.65, col_white)
			prim_counts[sub_c] += 1
			lat += 1.45

	var sub_rev: int = spline.get_local_sub_at_s("yard", 119.0)
	_emit_road_rect_outline(spline, st_subs[sub_rev], 108.0, 130.0, -10.5, -6.2, 0.24, col_yellow)
	_emit_road_filled_rect(spline, st_subs[sub_rev], 108.0, 109.2, -10.5, -6.2, col_yellow)
	_emit_road_filled_rect(spline, st_subs[sub_rev], 128.8, 130.0, -10.5, -6.2, col_yellow)
	prim_counts[sub_rev] += 3

	var sl_s: float = 96.0
	while sl_s < 232.0:
		var sl_end: float = minf(sl_s + 3.0, 234.0)
		var sub_sl: int = spline.get_local_sub_at_s("yard", 0.5 * (sl_s + sl_end))
		_emit_road_filled_rect(spline, st_subs[sub_sl], sl_s, sl_end, 7.35, 7.65, col_orange)
		prim_counts[sub_sl] += 1
		sl_s += 6.5


func _emit_bumps_warning_bars(
	spline: _SplineMath,
	st_subs: Array[SurfaceTool],
	prim_counts: PackedInt32Array
) -> void:
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	for base_s: float in [602.0, 882.0, 1262.0]:
		for k: int in range(3):
			var rs: float = base_s + float(k) * 2.4
			var sub_b: int = spline.get_local_sub_at_s("bumps", rs + 0.22)
			var col: Color = col_yellow if k == 2 else col_white
			_emit_road_filled_rect(spline, st_subs[sub_b], rs, rs + 0.45, -4.6, 4.6, col)
			prim_counts[sub_b] += 1


func _emit_highway_braking_markers(
	spline: _SplineMath,
	st_subs: Array[SurfaceTool],
	prim_counts: PackedInt32Array
) -> void:
	var col_white: Color = Color(0.88, 0.87, 0.84, 1.0)
	var col_red: Color = Color(0.88, 0.22, 0.16, 1.0)
	var col_yellow: Color = Color(0.92, 0.74, 0.14, 1.0)

	var sub_100: int = spline.get_local_sub_at_s("highway", 4150.0)
	for k: int in range(3):
		_emit_road_filled_rect(spline, st_subs[sub_100], 4147.0 + float(k) * 1.8, 4147.6 + float(k) * 1.8, 1.1, 7.4, col_white)
	_emit_roadside_countdown_board(spline, st_subs[sub_100], 4150.0, 9.2, 3, col_white, col_red)
	prim_counts[sub_100] += 4

	var sub_50: int = spline.get_local_sub_at_s("highway", 4200.0)
	for k: int in range(2):
		_emit_road_filled_rect(spline, st_subs[sub_50], 4198.0 + float(k) * 2.0, 4198.7 + float(k) * 2.0, 1.1, 7.4, col_yellow)
	_emit_roadside_countdown_board(spline, st_subs[sub_50], 4200.0, 9.2, 2, col_white, col_red)
	prim_counts[sub_50] += 3

	var sub_0: int = spline.get_local_sub_at_s("highway", 4250.0)
	_emit_road_filled_rect(spline, st_subs[sub_0], 4249.0, 4251.0, 1.1, 7.4, col_white)
	var lat: float = 1.1
	var flip: bool = true
	while lat < 7.3:
		_emit_road_filled_rect(spline, st_subs[sub_0], 4251.0, 4252.2, lat, minf(lat + 0.9, 7.4), col_red if flip else col_white)
		lat += 0.9
		flip = not flip
	_emit_roadside_countdown_board(spline, st_subs[sub_0], 4250.0, 9.2, 1, col_white, col_red)
	prim_counts[sub_0] += 3


func _emit_roadside_countdown_board(
	spline: _SplineMath,
	st: SurfaceTool,
	s_m: float,
	lateral_m: float,
	stripes: int,
	col_bg: Color,
	col_stripe: Color
) -> void:
	var smp: Dictionary = spline.get_spline_sample_at_s(s_m)
	var base: Vector3 = (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lateral_m + Vector3(0.0, -0.05, 0.0)
	var fwd: Vector3 = smp["forward"]
	var flat_fwd: Vector3 = Vector3(fwd.x, 0.0, fwd.z).normalized()
	var right: Vector3 = flat_fwd.cross(Vector3.UP).normalized()
	var up: Vector3 = Vector3.UP
	var face_n: Vector3 = -flat_fwd

	var col_post: Color = Color(0.68, 0.70, 0.74, 1.0)
	add_quad_oriented(
		st, base - right * 0.05, base - right * 0.05 + up * 0.78,
		base + right * 0.05 + up * 0.78, base + right * 0.05,
		Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO,
		col_post, col_post, col_post, col_post, face_n
	)
	add_quad_oriented(
		st, base - right * 0.28 + up * 0.75, base - right * 0.28 + up * 2.25,
		base + right * 0.28 + up * 2.25, base + right * 0.28 + up * 0.75,
		Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO,
		col_bg, col_bg, col_bg, col_bg, face_n
	)

	for k: int in range(stripes):
		var y0: float = 1.88 - float(k) * 0.36
		var y1: float = y0 + 0.18
		var off: Vector3 = face_n * 0.02
		add_quad_oriented(
			st, base - right * 0.26 + up * y0 + off, base - right * 0.26 + up * y1 + off,
			base + right * 0.26 + up * y1 + off, base + right * 0.26 + up * y0 + off,
			Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO,
			col_stripe, col_stripe, col_stripe, col_stripe, face_n
		)


func _emit_road_rect_outline(
	spline: _SplineMath,
	st: SurfaceTool,
	s0: float, s1: float, lat_l: float, lat_r: float, line_w: float, col: Color
) -> void:
	_emit_road_filled_rect(spline, st, s0, s1, lat_l, lat_l + line_w, col)
	_emit_road_filled_rect(spline, st, s0, s1, lat_r - line_w, lat_r, col)
	_emit_road_filled_rect(spline, st, s0, s0 + line_w, lat_l, lat_r, col)
	_emit_road_filled_rect(spline, st, s1 - line_w, s1, lat_l, lat_r, col)


func _emit_road_filled_rect(
	spline: _SplineMath,
	st: SurfaceTool,
	s0: float, s1: float, lat_l: float, lat_r: float, col: Color
) -> void:
	var smp0: Dictionary = spline.get_spline_sample_at_s(s0)
	var smp1: Dictionary = spline.get_spline_sample_at_s(s1)
	var p0: Vector3 = smp0["pos"]
	var r0: Vector3 = smp0["right"]
	var u0: Vector3 = smp0["up"]
	var w0: float = float(smp0["width_m"])
	var p1: Vector3 = smp1["pos"]
	var r1: Vector3 = smp1["right"]
	var u1: Vector3 = smp1["up"]
	var w1: float = float(smp1["width_m"])

	var lift: float = 0.018
	var v00: Vector3 = p0 + r0 * lat_l + u0 * (spline.eval_surface_perturbation(s0, lat_l, w0) + lift)
	var v01: Vector3 = p0 + r0 * lat_r + u0 * (spline.eval_surface_perturbation(s0, lat_r, w0) + lift)
	var v10: Vector3 = p1 + r1 * lat_l + u1 * (spline.eval_surface_perturbation(s1, lat_l, w1) + lift)
	var v11: Vector3 = p1 + r1 * lat_r + u1 * (spline.eval_surface_perturbation(s1, lat_r, w1) + lift)
	add_quad_oriented(st, v00, v10, v11, v01, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, (u0 + u1).normalized())


func _emit_marking_ribbon(
	spline: _SplineMath,
	st: SurfaceTool,
	st0: Dictionary, st1: Dictionary,
	lat0: float, lat1: float, half_total_w: float, col: Color
) -> void:
	var hw: float = half_total_w * 0.5
	var s0: float = float(st0["s_query"])
	var s1: float = float(st1["s_query"])
	var p0: Vector3 = st0["pos"]
	var r0: Vector3 = st0["right"]
	var u0: Vector3 = st0["up"]
	var w0: float = float(st0["width_m"])
	var p1: Vector3 = st1["pos"]
	var r1: Vector3 = st1["right"]
	var u1: Vector3 = st1["up"]
	var w1: float = float(st1["width_m"])

	var lift: float = 0.018
	var pert0: float = spline.eval_surface_perturbation(s0, lat0, w0) + lift
	var pert1: float = spline.eval_surface_perturbation(s1, lat1, w1) + lift

	var v00: Vector3 = p0 + r0 * (lat0 - hw) + u0 * pert0
	var v01: Vector3 = p0 + r0 * (lat0 + hw) + u0 * pert0
	var v10: Vector3 = p1 + r1 * (lat1 - hw) + u1 * pert1
	var v11: Vector3 = p1 + r1 * (lat1 + hw) + u1 * pert1
	add_quad_oriented(st, v00, v10, v11, v01, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, (u0 + u1).normalized())


# ==============================================================================
# Shared SurfaceTool Commit, Collision & Winding-Guaranteed Geometry Primitives
# ==============================================================================

static func make_surface_tool_array(count: int) -> Array[SurfaceTool]:
	var arr: Array[SurfaceTool] = []
	arr.resize(count)
	for i: int in range(count):
		var st: SurfaceTool = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		arr[i] = st
	return arr


static func expand_subchunk_aabb(ctx: Dictionary, chunk_idx: int, pt: Vector3) -> void:
	var subchunk_aabbs: Array = ctx["subchunk_aabbs"] as Array
	var subchunk_has_aabb: Array = ctx["subchunk_has_aabb"] as Array
	if chunk_idx < 0 or chunk_idx >= subchunk_aabbs.size():
		return
	if not bool(subchunk_has_aabb[chunk_idx]):
		subchunk_aabbs[chunk_idx] = AABB(pt, Vector3.ZERO)
		subchunk_has_aabb[chunk_idx] = true
	else:
		subchunk_aabbs[chunk_idx] = (subchunk_aabbs[chunk_idx] as AABB).expand(pt)


static func commit_mesh_instance(
	st: SurfaceTool,
	mat: Material,
	mat_key: String,
	node_name: String,
	parent: Node3D,
	vis_range: float,
	shadow_mode: GeometryInstance3D.ShadowCastingSetting,
	with_tangents: bool,
	stats: Dictionary
) -> MeshInstance3D:
	st.index()
	st.generate_normals()
	if with_tangents:
		st.generate_tangents()
	var mesh: ArrayMesh = st.commit()
	if mesh.get_surface_count() <= 0:
		return null
	mesh.surface_set_material(0, mat)
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = mesh
	_Mats.configure_geometry_lod(mi, vis_range, shadow_mode)
	mi.set_meta("bsvn_mat_key", mat_key)
	parent.add_child(mi)
	stats["estimated_world_draw_calls"] = int(stats["estimated_world_draw_calls"]) + 1
	return mi


static func add_concave_collision_body(
	parent: Node3D,
	body_name: String,
	col_faces: PackedVector3Array,
	layer: int
) -> void:
	if col_faces.size() < 3:
		return
	var body: StaticBody3D = StaticBody3D.new()
	body.name = body_name
	body.collision_layer = layer
	body.collision_mask = 0
	var shape: ConcavePolygonShape3D = ConcavePolygonShape3D.new()
	shape.set_faces(col_faces)
	var col_node: CollisionShape3D = CollisionShape3D.new()
	col_node.shape = shape
	body.add_child(col_node)
	parent.add_child(body)


static func add_quad_cw_with_collision(
	st: SurfaceTool,
	col_faces: PackedVector3Array,
	a: Vector3, b: Vector3, c: Vector3, d: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2,
	ca: Color, cb: Color, cc: Color, cd: Color,
	expected_normal: Vector3
) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		push_tri_st(st, a, b, c, ua, ub, uc, ca, cb, cc)
		push_tri_st(st, a, c, d, ua, uc, ud, ca, cc, cd)
		col_faces.append(a)
		col_faces.append(b)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(d)
	else:
		push_tri_st(st, a, d, c, ua, ud, uc, ca, cd, cc)
		push_tri_st(st, a, c, b, ua, uc, ub, ca, cc, cb)
		col_faces.append(a)
		col_faces.append(d)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(b)


static func add_quad_oriented(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3, d: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2,
	ca: Color, cb: Color, cc: Color, cd: Color,
	expected_normal: Vector3
) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		push_tri_st(st, a, b, c, ua, ub, uc, ca, cb, cc)
		push_tri_st(st, a, c, d, ua, uc, ud, ca, cc, cd)
	else:
		push_tri_st(st, a, d, c, ua, ud, uc, ca, cd, cc)
		push_tri_st(st, a, c, b, ua, uc, ub, ca, cc, cb)


static func add_tri_oriented(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3,
	ca: Color, cb: Color, cc: Color,
	expected_normal: Vector3
) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		push_tri_st(st, a, b, c, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, ca, cb, cc)
	else:
		push_tri_st(st, a, c, b, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, ca, cc, cb)


static func append_collision_quad(
	col_faces: PackedVector3Array,
	a: Vector3, b: Vector3, c: Vector3, d: Vector3,
	expected_normal: Vector3
) -> void:
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_normal) >= 0.0:
		col_faces.append(a)
		col_faces.append(b)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(d)
	else:
		col_faces.append(a)
		col_faces.append(d)
		col_faces.append(c)
		col_faces.append(a)
		col_faces.append(c)
		col_faces.append(b)


static func push_tri_st(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2,
	ca: Color, cb: Color, cc: Color
) -> void:
	st.set_color(ca)
	st.set_uv(ua)
	st.add_vertex(a)
	st.set_color(cb)
	st.set_uv(ub)
	st.add_vertex(b)
	st.set_color(cc)
	st.set_uv(uc)
	st.add_vertex(c)
