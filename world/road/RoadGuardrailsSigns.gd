extends RefCounted

# W-Beam Guardrails, Highway Jersey Median Barrier, Delineators, Pooled Night Lamps
# & Fallback Meshes for QCVN 41:2019 Signs, Convex Road Mirrors, Street Lamps, Cones & Canopy.

const _GC := preload("res://core/GameConstants.gd")
const _SplineMath := preload("res://world/road/RoadSplineMath.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")
const _LampPools := preload("res://world/map/SectorLampPoolBuilder.gd")

var pooled_lamp_lights: Array[OmniLight3D] = []
var lamp_light_positions: PackedVector3Array = PackedVector3Array()


func clear() -> void:
	pooled_lamp_lights.clear()
	lamp_light_positions = PackedVector3Array()


func update_pooled_lights_for_focus(world_pos: Vector3, night_factor: float, max_active_dist: float = 135.0, graphics_quality: String = "medium") -> void:
	if pooled_lamp_lights.is_empty(): return
	if night_factor <= 0.30:
		for lamp: OmniLight3D in pooled_lamp_lights:
			if is_instance_valid(lamp): lamp.light_energy = 0.0; lamp.visible = false
		return
	var budget: Dictionary = _LampPools.resolve_lamp_budget(graphics_quality)
	var cap: int = mini(pooled_lamp_lights.size(), int(budget["max_lights"]))
	var eff_range: float = float(budget["range"])
	var eff_dist: float = float(budget["max_dist"]) if max_active_dist <= 0.0 else minf(max_active_dist, float(budget["max_dist"]))
	var max_dist_sq: float = eff_dist * eff_dist
	var best_idx: PackedInt32Array = PackedInt32Array(); var best_dsq: PackedFloat32Array = PackedFloat32Array()
	var cnt: int = mini(pooled_lamp_lights.size(), lamp_light_positions.size())
	for i: int in range(cnt):
		if not is_instance_valid(pooled_lamp_lights[i]): continue
		var d_sq: float = world_pos.distance_squared_to(lamp_light_positions[i])
		if d_sq > max_dist_sq: continue
		var ins: int = best_idx.size()
		for j: int in range(best_idx.size()):
			if d_sq < best_dsq[j]: ins = j; break
		if ins < cap:
			best_idx.insert(ins, i); best_dsq.insert(ins, d_sq)
			if best_idx.size() > cap: best_idx.resize(cap); best_dsq.resize(cap)
	var energy: float = lerpf(0.0, 2.8, clampf((night_factor - 0.30) / 0.70, 0.0, 1.0))
	var cull_m: int = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL
	for i: int in range(pooled_lamp_lights.size()):
		var lamp: OmniLight3D = pooled_lamp_lights[i]
		if not is_instance_valid(lamp): continue
		if best_idx.has(i):
			lamp.omni_range = eff_range; lamp.light_energy = energy; lamp.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
			lamp.light_cull_mask = cull_m; lamp.shadow_enabled = false; lamp.visible = true
		else: lamp.light_energy = 0.0; lamp.visible = false


func build_highway_jersey_median(spline: _SplineMath, mats: _Mats, ctx: Dictionary) -> void:
	if not spline.zones.has("highway"):
		return
	var s_start: float = 3220.0
	var s_end: float = minf(4420.0, spline.total_length_m - 40.0)
	if s_end <= s_start + 10.0:
		return

	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var hwy_z_idx: int = maxi(0, _SplineMath.ZONE_ORDER.find("highway"))
	var st_subs: Array[SurfaceTool] = _Mesher.make_surface_tool_array(subs_per_zone)
	var sub_seg_counts: PackedInt32Array = PackedInt32Array()
	sub_seg_counts.resize(subs_per_zone)
	for sub: int in range(subs_per_zone):
		sub_seg_counts[sub] = 0

	var col_faces: PackedVector3Array = PackedVector3Array()
	var prof_x: PackedFloat32Array = PackedFloat32Array([-0.35, -0.35, -0.15, -0.11, 0.11, 0.15, 0.35, 0.35])
	var prof_y: PackedFloat32Array = PackedFloat32Array([-0.04, 0.14, 0.32, 0.65, 0.65, 0.32, 0.14, -0.04])
	var pcount: int = prof_x.size()

	var base_s_list: Array[float] = []
	var s: float = s_start
	while s < s_end:
		base_s_list.append(s)
		s += 4.0
	base_s_list.append(s_end)
	var s_list: Array[float] = spline.insert_subchunk_boundaries_into_span(base_s_list, s_start, s_end)

	var col_concrete: Color = Color(0.92, 0.91, 0.88, 1.0)
	var col_splash: Color = Color(0.66, 0.63, 0.58, 1.0)
	var col_splash_mid: Color = col_concrete.lerp(col_splash, 0.55)
	var col_yellow: Color = Color(0.98, 0.78, 0.16, 1.0)
	var col_dark: Color = Color(0.22, 0.22, 0.24, 1.0)

	for i: int in range(s_list.size() - 1):
		var s0: float = s_list[i]
		var s1: float = s_list[i + 1]
		var smp0: Dictionary = spline.get_spline_sample_at_s(s0)
		var smp1: Dictionary = spline.get_spline_sample_at_s(s1)
		if float(smp0["width_m"]) < 14.5 or float(smp1["width_m"]) < 14.5:
			continue

		var sub: int = spline.get_local_sub_at_s("highway", 0.5 * (s0 + s1))
		var st: SurfaceTool = st_subs[sub]
		var h_scale0: float = minf(clampf((s0 - s_start) / 4.0, 0.12, 1.0), clampf((s_end - s0) / 4.0, 0.12, 1.0))
		var h_scale1: float = minf(clampf((s1 - s_start) / 4.0, 0.12, 1.0), clampf((s_end - s1) / 4.0, 0.12, 1.0))
		var band_yel: bool = (int(floor(s0 / 6.0)) % 2) == 0

		var p0: Vector3 = smp0["pos"]
		var r0: Vector3 = smp0["right"]
		var u0: Vector3 = smp0["up"]
		var p1: Vector3 = smp1["pos"]
		var r1: Vector3 = smp1["right"]
		var u1: Vector3 = smp1["up"]
		var r_avg: Vector3 = (r0 + r1).normalized()
		var u_avg: Vector3 = (u0 + u1).normalized()
		var u_s0: float = s0 * 0.25
		var u_s1: float = s1 * 0.25

		for k: int in range(pcount - 1):
			var v00: Vector3 = p0 + r0 * prof_x[k] + u0 * (prof_y[k] * h_scale0)
			var v01: Vector3 = p0 + r0 * prof_x[k + 1] + u0 * (prof_y[k + 1] * h_scale0)
			var v10: Vector3 = p1 + r1 * prof_x[k] + u1 * (prof_y[k] * h_scale1)
			var v11: Vector3 = p1 + r1 * prof_x[k + 1] + u1 * (prof_y[k + 1] * h_scale1)

			var exp_n: Vector3 = u_avg
			if k <= 2:
				exp_n = (-r_avg + u_avg * 0.25).normalized()
			elif k >= 4:
				exp_n = (r_avg + u_avg * 0.25).normalized()

			var vk0: float = float(k) / 7.0
			var vk1: float = float(k + 1) / 7.0
			var c_lo: Color = col_concrete
			var c_hi: Color = col_concrete
			match k:
				0:
					c_lo = col_splash
					c_hi = col_splash_mid
				1:
					c_lo = col_splash_mid
				3:
					c_lo = col_yellow if band_yel else col_dark
					c_hi = c_lo
				5:
					c_hi = col_splash_mid
				6:
					c_lo = col_splash_mid
					c_hi = col_splash

			_Mesher.add_quad_oriented(
				st, v00, v10, v11, v01,
				Vector2(u_s0, vk0), Vector2(u_s1, vk0), Vector2(u_s1, vk1), Vector2(u_s0, vk1),
				c_lo, c_lo, c_hi, c_hi, exp_n
			)

		sub_seg_counts[sub] += 1

		var cl0_b: Vector3 = p0 - r0 * 0.36
		var cl0_t: Vector3 = p0 - r0 * 0.36 + u0 * (0.70 * h_scale0)
		var cr0_t: Vector3 = p0 + r0 * 0.36 + u0 * (0.70 * h_scale0)
		var cr0_b: Vector3 = p0 + r0 * 0.36
		var cl1_b: Vector3 = p1 - r1 * 0.36
		var cl1_t: Vector3 = p1 - r1 * 0.36 + u1 * (0.70 * h_scale1)
		var cr1_t: Vector3 = p1 + r1 * 0.36 + u1 * (0.70 * h_scale1)
		var cr1_b: Vector3 = p1 + r1 * 0.36
		_Mesher.append_collision_quad(col_faces, cl0_b, cl0_t, cl1_t, cl1_b, -r_avg)
		_Mesher.append_collision_quad(col_faces, cl0_t, cr0_t, cr1_t, cl1_t, u_avg)
		_Mesher.append_collision_quad(col_faces, cr0_b, cr1_b, cr1_t, cr0_t, r_avg)

	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var zone_visual_roots: Dictionary = ctx["zone_visual_roots"] as Dictionary
	var world_root: Node3D = ctx["world_root"] as Node3D
	var stats: Dictionary = ctx["build_stats"] as Dictionary

	for sub: int in range(subs_per_zone):
		if sub_seg_counts[sub] <= 0:
			continue
		var parent_vis: Node3D = subchunk_roots[hwy_z_idx * subs_per_zone + sub] as Node3D
		if parent_vis == null:
			parent_vis = zone_visual_roots.get("highway", world_root) as Node3D
		_Mesher.commit_mesh_instance(
			st_subs[sub], mats.mat_median, "median", "HighwayJerseyMedian_%d" % sub, parent_vis,
			_Mats.VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_ON, true, stats
		)

	_Mesher.add_concave_collision_body(world_root, "HighwayJerseyMedianCollision", col_faces, _GC.LAYER_STATIC_PROPS)


func build_guardrails(
	spline: _SplineMath,
	mats: _Mats,
	ctx: Dictionary,
	guardrail_spans: Array[Dictionary]
) -> void:
	if guardrail_spans.is_empty():
		return

	var total_chunks: int = _GC.ROUTE_TOTAL_SUBCHUNKS
	var st_rail_chunks: Array[SurfaceTool] = _Mesher.make_surface_tool_array(total_chunks)
	var st_delin_chunks: Array[SurfaceTool] = _Mesher.make_surface_tool_array(total_chunks)
	var rail_chunk_tris: PackedInt32Array = PackedInt32Array()
	var delin_chunk_tris: PackedInt32Array = PackedInt32Array()
	rail_chunk_tris.resize(total_chunks)
	delin_chunk_tris.resize(total_chunks)
	for ci: int in range(total_chunks):
		rail_chunk_tris[ci] = 0
		delin_chunk_tris[ci] = 0

	var col_faces: PackedVector3Array = PackedVector3Array()
	var wb_d: PackedFloat32Array = PackedFloat32Array([0.04, -0.05, 0.01, -0.05, 0.04])
	var wb_y: PackedFloat32Array = PackedFloat32Array([0.42, 0.50, 0.60, 0.70, 0.78])
	var wb_n: int = wb_d.size()

	var col_steel: Color = Color(0.86, 0.88, 0.90, 1.0)
	var col_post: Color = Color(0.62, 0.64, 0.66, 1.0)
	var col_red: Color = Color(0.96, 0.18, 0.14, 1.0)
	var col_white: Color = Color(0.98, 0.98, 0.96, 1.0)

	var total_rail_tris: int = 0
	var step: float = 3.0

	for span: Dictionary in guardrail_spans:
		var s_start: float = float(span.get("s_start", 0.0))
		var s_end: float = float(span.get("s_end", 0.0))
		var side_str: String = str(span.get("side", "both"))
		if s_end <= s_start + 1.0:
			continue

		var sides: Array[float] = []
		if side_str == "both" or side_str == "left":
			sides.append(-1.0)
		if side_str == "both" or side_str == "right":
			sides.append(1.0)

		var base_pts: Array[float] = []
		var s: float = s_start
		while s < s_end - 0.2:
			base_pts.append(s)
			s += step
		base_pts.append(s_end)
		var s_pts: Array[float] = spline.insert_subchunk_boundaries_into_span(base_pts, s_start, s_end)

		for side_sign: float in sides:
			for i: int in range(s_pts.size() - 1):
				var s0: float = s_pts[i]
				var s1: float = s_pts[i + 1]
				var chunk_idx: int = spline.get_subchunk_index_at_s(0.5 * (s0 + s1))
				var st_rail: SurfaceTool = st_rail_chunks[chunk_idx]
				var st_delin: SurfaceTool = st_delin_chunks[chunk_idx]

				var smp0: Dictionary = spline.get_spline_sample_at_s(s0)
				var smp1: Dictionary = spline.get_spline_sample_at_s(s1)
				var w0: float = float(smp0["width_m"])
				var w1: float = float(smp1["width_m"])
				var r0: Vector3 = smp0["right"]
				var r1: Vector3 = smp1["right"]
				var u0: Vector3 = smp0["up"]
				var u1: Vector3 = smp1["up"]
				var p0: Vector3 = (smp0["pos"] as Vector3) + r0 * (side_sign * (w0 * 0.5 + 0.55))
				var p1: Vector3 = (smp1["pos"] as Vector3) + r1 * (side_sign * (w1 * 0.5 + 0.55))

				var inward_n: Vector3 = (-((r0 + r1).normalized()) * side_sign)
				var outward_n: Vector3 = -inward_n

				for k: int in range(wb_n - 1):
					var f00: Vector3 = p0 + r0 * (side_sign * wb_d[k]) + u0 * wb_y[k]
					var f01: Vector3 = p0 + r0 * (side_sign * wb_d[k + 1]) + u0 * wb_y[k + 1]
					var f10: Vector3 = p1 + r1 * (side_sign * wb_d[k]) + u1 * wb_y[k]
					var f11: Vector3 = p1 + r1 * (side_sign * wb_d[k + 1]) + u1 * wb_y[k + 1]
					var shade: float = 1.0 if (k % 2 == 0) else 0.84
					var c: Color = Color(col_steel.r * shade, col_steel.g * shade, col_steel.b * shade, 1.0)
					_Mesher.add_quad_oriented(st_rail, f00, f01, f11, f10, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c, c, c, c, inward_n)
					rail_chunk_tris[chunk_idx] += 2
					total_rail_tris += 2

				var b0_lo: Vector3 = p0 + r0 * (side_sign * 0.08) + u0 * 0.42
				var b0_hi: Vector3 = p0 + r0 * (side_sign * 0.08) + u0 * 0.78
				var b1_lo: Vector3 = p1 + r1 * (side_sign * 0.08) + u1 * 0.42
				var b1_hi: Vector3 = p1 + r1 * (side_sign * 0.08) + u1 * 0.78
				_Mesher.add_quad_oriented(st_rail, b0_lo, b1_lo, b1_hi, b0_hi, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_post, col_post, col_post, col_post, outward_n)
				var t0_in: Vector3 = p0 + r0 * (side_sign * 0.04) + u0 * 0.78
				var t1_in: Vector3 = p1 + r1 * (side_sign * 0.04) + u1 * 0.78
				_Mesher.add_quad_oriented(st_rail, t0_in, b0_hi, b1_hi, t1_in, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_steel, col_steel, col_steel, col_steel, Vector3.UP)
				rail_chunk_tris[chunk_idx] += 4
				total_rail_tris += 4

				var post_center: Vector3 = p0 + r0 * (side_sign * 0.14)
				_emit_box_to_st(st_rail, post_center + u0 * 0.34, r0, u0, smp0["forward"], Vector3(0.11, 0.96, 0.11), col_post)
				rail_chunk_tris[chunk_idx] += 12
				total_rail_tris += 12

				if (i % 2) == 0:
					var d_col: Color = col_red if side_sign > 0.0 else col_white
					_emit_box_to_st(st_delin, post_center + u0 * 0.90, r0, u0, smp0["forward"], Vector3(0.10, 0.16, 0.08), d_col)
					delin_chunk_tris[chunk_idx] += 12
					total_rail_tris += 12

				var cw_in0_b: Vector3 = p0 - r0 * (side_sign * 0.06)
				var cw_in0_t: Vector3 = p0 - r0 * (side_sign * 0.06) + u0 * 1.05
				var cw_in1_b: Vector3 = p1 - r1 * (side_sign * 0.06)
				var cw_in1_t: Vector3 = p1 - r1 * (side_sign * 0.06) + u1 * 1.05
				var cw_out0_b: Vector3 = p0 + r0 * (side_sign * 0.30)
				var cw_out0_t: Vector3 = p0 + r0 * (side_sign * 0.30) + u0 * 1.05
				var cw_out1_b: Vector3 = p1 + r1 * (side_sign * 0.30)
				var cw_out1_t: Vector3 = p1 + r1 * (side_sign * 0.30) + u1 * 1.05
				_Mesher.append_collision_quad(col_faces, cw_in0_b, cw_in0_t, cw_in1_t, cw_in1_b, inward_n)
				_Mesher.append_collision_quad(col_faces, cw_in0_t, cw_out0_t, cw_out1_t, cw_in1_t, Vector3.UP)
				_Mesher.append_collision_quad(col_faces, cw_out0_b, cw_out1_b, cw_out1_t, cw_out0_t, outward_n)

	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var world_root: Node3D = ctx["world_root"] as Node3D
	var stats: Dictionary = ctx["build_stats"] as Dictionary

	for ci: int in range(total_chunks):
		var sc_parent: Node3D = subchunk_roots[ci] as Node3D if ci < subchunk_roots.size() else null
		if sc_parent == null:
			sc_parent = world_root
		if rail_chunk_tris[ci] > 0:
			_Mesher.commit_mesh_instance(
				st_rail_chunks[ci], mats.mat_guardrail, "guardrail", "GuardrailWBeam_c%d" % ci, sc_parent,
				_Mats.VIS_RANGE_EDGE_BARRIERS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats
			)
		if delin_chunk_tris[ci] > 0:
			_Mesher.commit_mesh_instance(
				st_delin_chunks[ci], mats.mat_delineator, "delineator", "GuardrailDelineators_c%d" % ci, sc_parent,
				_Mats.VIS_RANGE_FINE_DETAILS_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats
			)

	_Mesher.add_concave_collision_body(world_root, "GuardrailCollision", col_faces, _GC.LAYER_STATIC_PROPS)
	stats["guardrail_triangles"] = total_rail_tris


func build_pooled_street_lights(
	parent: Node3D,
	lamp_transforms: Array[Transform3D],
	lamp_s_list: PackedFloat32Array
) -> void:
	if lamp_transforms.is_empty():
		return
	var target_s_anchors: PackedFloat32Array = PackedFloat32Array([30.0, 115.0, 620.0, 2300.0, 3450.0, 4150.0])
	var chosen_indices: Array[int] = []
	for target_s: float in target_s_anchors:
		var best_i: int = -1
		var best_ds: float = 160.0
		for i: int in range(lamp_s_list.size()):
			if chosen_indices.has(i):
				continue
			var ds: float = absf(lamp_s_list[i] - target_s)
			if ds < best_ds:
				best_ds = ds
				best_i = i
		if best_i >= 0:
			chosen_indices.append(best_i)

	for idx: int in chosen_indices:
		var xf: Transform3D = lamp_transforms[idx]
		var bulb_pos: Vector3 = xf * Vector3(0.0, 8.05, -2.20)
		var omni: OmniLight3D = OmniLight3D.new()
		omni.name = "PooledLampLight_%d" % idx
		omni.position = bulb_pos
		omni.light_color = Color(1.0, 0.87, 0.64, 1.0)
		omni.light_energy = 0.0
		omni.omni_range = 22.0
		omni.omni_attenuation = 1.35
		omni.shadow_enabled = false
		omni.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
		omni.light_cull_mask = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL
		omni.visible = false
		parent.add_child(omni)
		pooled_lamp_lights.append(omni)
		lamp_light_positions.append(bulb_pos)


static func build_fallback_sign_or_structure_mesh(ptype: String, mat_lamp_emissive: StandardMaterial3D) -> Mesh:
	match ptype:
		"street_lamp":
			return _build_fallback_street_lamp(mat_lamp_emissive)
		"slalom_cone":
			return _build_fallback_slalom_cone()
		"qcvn_sign_steep":
			return _build_fallback_qcvn_sign(true)
		"qcvn_sign_curve":
			return _build_fallback_qcvn_sign(false)
		"convex_mirror":
			return _build_fallback_convex_mirror()
		"terminal_canopy":
			return _build_fallback_terminal_canopy(mat_lamp_emissive)
		_:
			return _build_fallback_slalom_cone()


static func _build_fallback_street_lamp(mat_lamp_emissive: StandardMaterial3D) -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_pole: SurfaceTool = SurfaceTool.new()
	st_pole.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_metal: Color = Color(0.72, 0.75, 0.78, 1.0)
	var col_head: Color = Color(0.28, 0.30, 0.34, 1.0)
	_emit_box_to_st(st_pole, Vector3(0.0, 0.25, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.38, 0.50, 0.38), col_metal)
	_emit_box_to_st(st_pole, Vector3(0.0, 4.25, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.16, 8.30, 0.16), col_metal)
	_emit_box_to_st(st_pole, Vector3(0.0, 8.44, -1.05), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.12, 0.12, 2.15), col_metal)
	_emit_box_to_st(st_pole, Vector3(0.0, 8.49, -2.18), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.34, 0.12, 0.64), col_head)
	st_pole.index()
	st_pole.generate_normals()
	st_pole.commit(mesh)
	mesh.surface_set_material(0, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.42, 0.65, false))

	var st_bulb: SurfaceTool = SurfaceTool.new()
	st_bulb.begin(Mesh.PRIMITIVE_TRIANGLES)
	_emit_box_to_st(st_bulb, Vector3(0.0, 8.41, -2.20), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.26, 0.05, 0.50), Color(1.0, 0.96, 0.84, 1.0))
	st_bulb.index()
	st_bulb.generate_normals()
	st_bulb.commit(mesh)
	mesh.surface_set_material(1, mat_lamp_emissive)
	return mesh


static func _build_fallback_slalom_cone() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_base: Color = Color(0.12, 0.12, 0.13, 1.0)
	var col_orange: Color = Color(0.98, 0.36, 0.05, 1.0)
	var col_white: Color = Color(0.98, 0.98, 0.98, 1.0)
	_emit_box_to_st(st, Vector3(0.0, 0.03, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.40, 0.06, 0.40), col_base)
	_emit_taper_frustum(st, 0.06, 0.30, 0.17, 0.11, 8, col_orange)
	_emit_taper_frustum(st, 0.30, 0.48, 0.11, 0.075, 8, col_white)
	_emit_taper_frustum(st, 0.48, 0.72, 0.075, 0.035, 8, col_orange)
	st.index()
	st.generate_normals()
	st.commit(mesh)
	mesh.surface_set_material(0, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.45, 0.0, false))
	return mesh


static func _build_fallback_qcvn_sign(is_steep: bool) -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_pole: Color = Color(0.70, 0.72, 0.75, 1.0)
	var col_red: Color = Color(0.88, 0.12, 0.10, 1.0)
	var col_yellow: Color = Color(0.98, 0.80, 0.06, 1.0)
	var col_dark: Color = Color(0.10, 0.10, 0.11, 1.0)

	_emit_box_to_st(st, Vector3(0.0, 1.28, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.09, 2.55, 0.09), col_pole)
	var z_f: float = -0.065
	var z_b: float = -0.045
	_Mesher.add_tri_oriented(st, Vector3(-0.42, 1.94, z_f), Vector3(0.0, 2.62, z_f), Vector3(0.42, 1.94, z_f), col_red, col_red, col_red, Vector3(0.0, 0.0, -1.0))
	_Mesher.add_tri_oriented(st, Vector3(-0.42, 1.94, z_b), Vector3(0.42, 1.94, z_b), Vector3(0.0, 2.62, z_b), col_pole, col_pole, col_pole, Vector3(0.0, 0.0, 1.0))
	_Mesher.add_tri_oriented(st, Vector3(-0.31, 2.00, z_f - 0.01), Vector3(0.0, 2.50, z_f - 0.01), Vector3(0.31, 2.00, z_f - 0.01), col_yellow, col_yellow, col_yellow, Vector3(0.0, 0.0, -1.0))

	if is_steep:
		_Mesher.add_tri_oriented(st, Vector3(-0.18, 2.08, z_f - 0.02), Vector3(0.18, 2.26, z_f - 0.02), Vector3(0.18, 2.08, z_f - 0.02), col_dark, col_dark, col_dark, Vector3(0.0, 0.0, -1.0))
	else:
		_Mesher.add_quad_oriented(st, Vector3(-0.07, 2.06, z_f - 0.02), Vector3(-0.07, 2.38, z_f - 0.02), Vector3(0.07, 2.38, z_f - 0.02), Vector3(0.07, 2.06, z_f - 0.02), Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_dark, col_dark, col_dark, col_dark, Vector3(0.0, 0.0, -1.0))

	st.index()
	st.generate_normals()
	st.commit(mesh)
	mesh.surface_set_material(0, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.35, 0.10, false))
	return mesh


static func _build_fallback_convex_mirror() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_frame: SurfaceTool = SurfaceTool.new()
	st_frame.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_orange: Color = Color(0.96, 0.38, 0.06, 1.0)
	var col_white: Color = Color(0.95, 0.95, 0.95, 1.0)
	_emit_box_to_st(st_frame, Vector3(0.0, 1.15, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.10, 2.30, 0.10), col_white)
	_emit_box_to_st(st_frame, Vector3(0.0, 2.05, -0.10), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.84, 0.84, 0.14), col_orange)
	st_frame.index()
	st_frame.generate_normals()
	st_frame.commit(mesh)
	mesh.surface_set_material(0, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.42, 0.05, false))

	var st_glass: SurfaceTool = SurfaceTool.new()
	st_glass.begin(Mesh.PRIMITIVE_TRIANGLES)
	_emit_box_to_st(st_glass, Vector3(0.0, 2.05, -0.18), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.72, 0.72, 0.04), Color(0.88, 0.92, 0.96, 1.0))
	st_glass.index()
	st_glass.generate_normals()
	st_glass.commit(mesh)
	mesh.surface_set_material(1, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.08, 0.92, false))
	return mesh


static func _build_fallback_terminal_canopy(mat_lamp_emissive: StandardMaterial3D) -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_body: SurfaceTool = SurfaceTool.new()
	st_body.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_pillar: Color = Color(0.76, 0.78, 0.82, 1.0)
	var col_teal: Color = Color(0.06, 0.36, 0.40, 1.0)
	var col_orange: Color = Color(0.92, 0.38, 0.10, 1.0)
	var col_roof: Color = Color(0.84, 0.86, 0.88, 1.0)

	for sx: float in [-3.65, 3.65]:
		for sz: float in [-7.5, -2.5, 2.5, 7.5]:
			_emit_box_to_st(st_body, Vector3(sx, 0.35, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.58, 0.70, 0.58), col_pillar)
			_emit_box_to_st(st_body, Vector3(sx, 3.00, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.28, 4.60, 0.28), col_pillar)

	_emit_box_to_st(st_body, Vector3(0.0, 5.85, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(8.0, 0.50, 18.0), col_roof)
	for sx: float in [-3.98, 3.98]:
		_emit_box_to_st(st_body, Vector3(sx, 5.74, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.12, 0.64, 18.04), col_teal)
		_emit_box_to_st(st_body, Vector3(sx, 5.36, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.14, 0.14, 18.08), col_orange)
	for sz: float in [-8.98, 8.98]:
		_emit_box_to_st(st_body, Vector3(0.0, 5.74, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(8.04, 0.64, 0.12), col_teal)
		_emit_box_to_st(st_body, Vector3(0.0, 5.36, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(8.08, 0.14, 0.14), col_orange)

	st_body.index()
	st_body.generate_normals()
	st_body.commit(mesh)
	mesh.surface_set_material(0, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.48, 0.25, false))

	var st_led: SurfaceTool = SurfaceTool.new()
	st_led.begin(Mesh.PRIMITIVE_TRIANGLES)
	for sz: float in [-6.0, 0.0, 6.0]:
		for sx: float in [-1.45, 1.45]:
			_emit_box_to_st(st_led, Vector3(sx, 5.36, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.36, 0.06, 1.65), Color(1.0, 0.96, 0.88, 1.0))
	st_led.index()
	st_led.generate_normals()
	st_led.commit(mesh)
	mesh.surface_set_material(1, mat_lamp_emissive)
	return mesh


static func _emit_box_to_st(
	st: SurfaceTool,
	center: Vector3,
	rx: Vector3, uy: Vector3, fz: Vector3,
	size: Vector3,
	col: Color
) -> void:
	var hx: Vector3 = rx.normalized() * (size.x * 0.5)
	var hy: Vector3 = uy.normalized() * (size.y * 0.5)
	var hz: Vector3 = fz.normalized() * (size.z * 0.5)

	var p000: Vector3 = center - hx - hy - hz
	var p100: Vector3 = center + hx - hy - hz
	var p110: Vector3 = center + hx + hy - hz
	var p010: Vector3 = center - hx + hy - hz
	var p001: Vector3 = center - hx - hy + hz
	var p101: Vector3 = center + hx - hy + hz
	var p111: Vector3 = center + hx + hy + hz
	var p011: Vector3 = center - hx + hy + hz

	var z0: Vector2 = Vector2.ZERO
	_Mesher.add_quad_oriented(st, p010, p110, p111, p011, z0, z0, z0, z0, col, col, col, col, uy)
	_Mesher.add_quad_oriented(st, p000, p001, p101, p100, z0, z0, z0, z0, col, col, col, col, -uy)
	_Mesher.add_quad_oriented(st, p100, p101, p111, p110, z0, z0, z0, z0, col, col, col, col, rx)
	_Mesher.add_quad_oriented(st, p000, p010, p011, p001, z0, z0, z0, z0, col, col, col, col, -rx)
	_Mesher.add_quad_oriented(st, p001, p011, p111, p101, z0, z0, z0, z0, col, col, col, col, fz)
	_Mesher.add_quad_oriented(st, p000, p100, p110, p010, z0, z0, z0, z0, col, col, col, col, -fz)


static func _emit_taper_frustum(
	st: SurfaceTool,
	y0: float, y1: float, r0: float, r1: float,
	sides: int, col: Color
) -> void:
	for k: int in range(sides):
		var a0: float = TAU * float(k) / float(sides)
		var a1: float = TAU * float(k + 1) / float(sides)
		var b0: Vector3 = Vector3(cos(a0) * r0, y0, sin(a0) * r0)
		var b1: Vector3 = Vector3(cos(a1) * r0, y0, sin(a1) * r0)
		var t0: Vector3 = Vector3(cos(a0) * r1, y1, sin(a0) * r1)
		var t1: Vector3 = Vector3(cos(a1) * r1, y1, sin(a1) * r1)
		var mid_a: float = 0.5 * (a0 + a1)
		var out_n: Vector3 = Vector3(cos(mid_a), 0.25, sin(mid_a)).normalized()
		_Mesher.add_quad_oriented(st, b0, t0, t1, b1, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, out_n)
