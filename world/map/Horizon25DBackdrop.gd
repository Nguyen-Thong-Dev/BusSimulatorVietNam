extends RefCounted

# 2.5D Layered Horizon & Panoramic Skyline Backdrop Builder (v0.2.14 — ADR-0008 Rev 6.3).
# Builds 2 ultra-light unshaded alpha-scissor meshes under "Horizon25DBackdrop"
# (strictly 2 Draw Calls total, 0 physics cost, SHADOW_CASTING_SETTING_OFF, VIS_RANGE_INFINITE_M):
#   (A) HorizonMidRibbon : Optional sector_data.horizon_25d_ribbons polylines, or auto-generated
#                          rounded outer perimeter ~680 m beyond bbox_metric_xz (COLOR.g [0.65..0.90]).
#   (B) HorizonFarRing360: Seamless 48-segment 360-deg panoramic horizon ring centered on
#                          sector bbox (radius 1350m camera-tracked, COLOR.g = 0.88, 135-175m ridge).

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd"); const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")

const SHADER_HORIZON_25D: String = "res://shaders/vn_horizon_25d.gdshader"
const SHADER_VALLEY_MIST: String = "res://shaders/vn_valley_mist.gdshader"
const TEX_HORIZON_ALBEDO: String = "res://assets/world_vn/textures/vn_horizon_25d_albedo.png"
const MAT_KEY_HORIZON: String = "horizon_25d"; const MAT_HORIZON_NAME: String = "mat_horizon_25d_live"
const MAT_KEY_VALLEY_MIST: String = "valley_mist"; const MAT_VALLEY_MIST_NAME: String = "mat_valley_mist_live"

const HAZE_MID_RIBBON: float = 0.78; const HAZE_MID_MIN: float = 0.65; const HAZE_MID_MAX: float = 0.90; const HAZE_FAR_RING: float = 0.88
const GLOW_URBAN: float = 1.0; const GLOW_RIVER_FOREST: float = 0.15

const AUTO_RIBBON_MARGIN_M: float = 680.0; const MIN_RIBBON_CLEARANCE_M: float = 650.0
const AUTO_RIBBON_Y_BASE: float = -18.0; const AUTO_RIBBON_HEIGHT_M: float = 68.0
const AUTO_RIBBON_TILE_M: float = 260.0; const AUTO_RIBBON_SEG_MAX_M: float = 320.0; const AUTO_RIBBON_CORNER_SEGS: int = 5

const FAR_RING_SEGMENTS: int = 48; const FAR_RING_RADIUS_M: float = 1350.0; const FAR_RING_Y_BASE: float = -42.0
const FAR_RING_HEIGHT_M: float = 148.0; const FAR_RING_HEIGHT_MIN_M: float = 135.0; const FAR_RING_HEIGHT_MAX_M: float = 175.0; const FAR_RING_TILE_REPEAT: float = 8.0
const FAR_RING_PASS_Y_BASE: float = -260.0; const FAR_RING_PASS_HEIGHT_MIN_M: float = 365.0; const FAR_RING_PASS_HEIGHT_MAX_M: float = 405.0; const FAR_RING_PASS_SIL_BAND_M: float = 160.0


func clear() -> void: pass


static func compute_sunset_factor(night_val: float) -> float:
	var nf: float = clampf(night_val, 0.0, 1.0)
	return clampf(1.0 - absf(nf - 0.35) / 0.35, 0.0, 1.0) if (nf > 0.05 and nf < 0.72) else 0.0


static func create_horizon_material(night_val: float, wet: float) -> Material:
	var sh: Shader = _load_shader(SHADER_HORIZON_25D)
	if sh != null:
		var sm: ShaderMaterial = ShaderMaterial.new(); sm.shader = sh; sm.resource_name = MAT_HORIZON_NAME
		var tex: Texture2D = _load_tex(TEX_HORIZON_ALBEDO)
		if tex != null: sm.set_shader_parameter("horizon_albedo", tex); sm.set_shader_parameter("has_texture", 1.0)
		else: sm.set_shader_parameter("has_texture", 0.0)
		var nf: float = clampf(night_val, 0.0, 1.0)
		sm.set_shader_parameter("night_factor", nf); sm.set_shader_parameter("sunset_factor", compute_sunset_factor(nf))
		sm.set_shader_parameter("wetness", clampf(wet, 0.0, 1.0)); sm.set_shader_parameter("world_origin_offset", Vector3.ZERO)
		sm.set_shader_parameter("sky_fog_color", Vector3(0.52, 0.69, 0.88)); sm.set_shader_parameter("use_sky_fog_color", 0.0)
		return sm
	var fb: StandardMaterial3D = _Mats.make_simple_mat(Color(0.56, 0.66, 0.76, 1.0), 0.95, 0.0, true)
	fb.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; fb.resource_name = MAT_HORIZON_NAME
	return fb

static func create_valley_mist_material(wet: float = 0.0) -> Material:
	var sh: Shader = _load_shader(SHADER_VALLEY_MIST)
	if sh != null:
		var sm: ShaderMaterial = ShaderMaterial.new(); sm.shader = sh; sm.resource_name = MAT_VALLEY_MIST_NAME
		sm.set_shader_parameter("night_factor", -1.0); sm.set_shader_parameter("sunset_factor", -1.0)
		sm.set_shader_parameter("wetness", clampf(wet, 0.0, 1.0))
		return sm
	var fb: StandardMaterial3D = _Mats.make_simple_mat(Color(0.84, 0.90, 0.96, 0.42), 0.95, 0.0, false)
	fb.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; fb.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fb.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED; fb.cull_mode = BaseMaterial3D.CULL_DISABLED
	fb.resource_name = MAT_VALLEY_MIST_NAME
	return fb

static func sync_horizon_sky_fog(mat: Material, anchor_node: Node) -> void:
	if not (mat is ShaderMaterial): return
	var sm: ShaderMaterial = mat as ShaderMaterial; var env: Environment = null
	if anchor_node != null and is_instance_valid(anchor_node) and anchor_node.is_inside_tree():
		var p1: Node = anchor_node.get_parent(); var p2: Node = p1.get_parent() if p1 != null else null
		var we: WorldEnvironment = p2.get_node_or_null("EnvironmentLighting/WorldEnvironment") as WorldEnvironment if p2 != null else null
		if we != null and we.environment != null: env = we.environment
	if env != null:
		var fc: Color = env.fog_light_color
		sm.set_shader_parameter("sky_fog_color", Vector3(fc.r, fc.g, fc.b)); sm.set_shader_parameter("use_sky_fog_color", 1.0)
	else: sm.set_shader_parameter("use_sky_fog_color", 0.0)

func build_horizon_backdrop(
	parent: Node3D, _sector_id: String, sector_data: Dictionary,
	_dem_mesher: RefCounted, _road_mats: RefCounted, stats: Dictionary
) -> AABB:
	var root: Node3D = Node3D.new(); root.name = "Horizon25DBackdrop"; parent.add_child(root)
	if not stats.has("estimated_world_draw_calls"): stats["estimated_world_draw_calls"] = 0
	var night_val: float = float(_road_mats.get("night_factor")) if _road_mats != null else 0.0
	var wet_val: float = float(_road_mats.get("wetness")) if _road_mats != null else 0.0
	var mat: Material = create_horizon_material(night_val, wet_val)
	var bbox: Dictionary = _resolve_sector_bbox_xz(sector_data)
	var center_xz: Vector2 = Vector2(0.5 * (float(bbox["x_min"]) + float(bbox["x_max"])), 0.5 * (float(bbox["z_min"]) + float(bbox["z_max"])))
	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "tris": 0}
	var highland_pass: bool = is_highland_pass_sector(sector_data)
	var forest_only: bool = highland_pass or should_use_forest_only_far_ring(sector_data)
	_build_mid_ribbon(root, sector_data, bbox, center_xz, mat, acc, stats, forest_only)
	_build_far_ring_360(root, bbox, center_xz, mat, acc, stats, forest_only, highland_pass)
	_build_valley_mist_layer(root, sector_data, wet_val, acc, stats)
	stats["horizon_triangles"] = int(stats.get("horizon_triangles", 0)) + int(acc["tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

func _build_mid_ribbon(
	root: Node3D, sector_data: Dictionary, bbox: Dictionary,
	center_xz: Vector2, mat: Material, acc: Dictionary, stats: Dictionary, forest_only: bool = false
) -> void:
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var quads_emitted: int = 0
	var raw_ribbons: Variant = sector_data.get("horizon_25d_ribbons", [])
	if raw_ribbons is Array and not (raw_ribbons as Array).is_empty():
		var main_segs: Array = _extract_mainline_segs_xz(sector_data)
		for rv: Variant in (raw_ribbons as Array):
			if not (rv is Dictionary): continue
			var d: Dictionary = rv as Dictionary; var pts: PackedVector2Array = _parse_points_xz(d.get("points_xz", []))
			if pts.size() < 2: continue
			var is_open: bool = pts[0].distance_to(pts[pts.size() - 1]) > 15.0
			if is_open: pts = _resample_open_ribbon_ends(pts)
			if not main_segs.is_empty(): pts = enforce_ribbon_clearance(pts, main_segs, MIN_RIBBON_CLEARANCE_M)
			var y_base: float = float(d.get("y_base", -16.0)); var height_m: float = clampf(float(d.get("height_m", 78.0)), 8.0, 420.0)
			var tile_m: float = maxf(20.0, float(d.get("tile_m", 260.0))); var is_forest: bool = _is_river_forest_band(str(d.get("band", "urban")))
			var haze_f: float = clampf(float(d.get("haze_factor", HAZE_MID_RIBBON)), HAZE_MID_MIN, HAZE_MID_MAX)
			quads_emitted += _emit_ribbon_polyline(st, pts, y_base, height_m, tile_m, _make_band_color(is_forest, haze_f), center_xz, acc, 0.0, is_open)
	if quads_emitted == 0:
		var loop_sides: Array[Dictionary] = _generate_auto_outer_perimeter(bbox, AUTO_RIBBON_MARGIN_M); var total_len: float = 0.0
		for side_d: Dictionary in loop_sides: total_len += _polyline_length(side_d["pts"] as PackedVector2Array)
		var eff_tile_m: float = maxf(40.0, total_len / float(maxi(4, int(round(total_len / AUTO_RIBBON_TILE_M))))); var dist_acc: float = 0.0
		for side_d: Dictionary in loop_sides:
			var pts: PackedVector2Array = side_d["pts"] as PackedVector2Array
			var vcol: Color = _make_band_color(true if forest_only else bool(side_d["is_forest"]), clampf(HAZE_MID_RIBBON, HAZE_MID_MIN, HAZE_MID_MAX), forest_only)
			quads_emitted += _emit_ribbon_polyline(st, pts, AUTO_RIBBON_Y_BASE, AUTO_RIBBON_HEIGHT_M, eff_tile_m, vcol, center_xz, acc, dist_acc)
			dist_acc += _polyline_length(pts)
	if quads_emitted > 0:
		var mid_mi: MeshInstance3D = _Mesher.commit_mesh_instance(st, mat, MAT_KEY_HORIZON, "HorizonMidRibbon", root, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)
		if mid_mi != null: mid_mi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL

func _build_far_ring_360(
	root: Node3D, _bbox: Dictionary, center_xz: Vector2,
	mat: Material, acc: Dictionary, stats: Dictionary, forest_only: bool = false, highland_pass: bool = false
) -> void:
	# Local-centered 1,350 m ring (safely inside CameraRig.MAIN_FAR_M = 1,800 m) tracked to player XZ.
	# For highland_pass sectors, drops skirt to y_base=-260m (h=365..405m) with UV.y>1.0 solid mist fill.
	var radius: float = FAR_RING_RADIUS_M; var y_base: float = FAR_RING_PASS_Y_BASE if highland_pass else FAR_RING_Y_BASE
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var segs_per_tile: float = float(FAR_RING_SEGMENTS) / maxf(1.0, FAR_RING_TILE_REPEAT)
	var woff: Vector3 = Vector3(center_xz.x, 0.0, center_xz.y)
	for i: int in range(FAR_RING_SEGMENTS):
		var a0: float = TAU * float(i) / float(FAR_RING_SEGMENTS)
		var a1: float = 0.0 if (i == FAR_RING_SEGMENTS - 1) else (TAU * float(i + 1) / float(FAR_RING_SEGMENTS))
		var c0: float = cos(a0); var s0: float = sin(a0)
		var c1: float = 1.0 if (i == FAR_RING_SEGMENTS - 1) else cos(a1); var s1: float = 0.0 if (i == FAR_RING_SEGMENTS - 1) else sin(a1)
		var b0: Vector3 = Vector3(c0 * radius, y_base, s0 * radius); var b1: Vector3 = Vector3(c1 * radius, y_base, s1 * radius)
		var h0: float = _far_ring_height_at_angle(a0, highland_pass); var h1: float = _far_ring_height_at_angle(a1, highland_pass)
		var t0: Vector3 = b0 + Vector3(0.0, h0, 0.0); var t1: Vector3 = b1 + Vector3(0.0, h1, 0.0)
		var u0: float = FAR_RING_TILE_REPEAT * float(i) / float(FAR_RING_SEGMENTS); var u1: float = FAR_RING_TILE_REPEAT * float(i + 1) / float(FAR_RING_SEGMENTS)
		var vb0: float = (h0 / FAR_RING_PASS_SIL_BAND_M) if highland_pass else 1.0
		var vb1: float = (h1 / FAR_RING_PASS_SIL_BAND_M) if highland_pass else 1.0
		var is_forest: bool = true if forest_only else ((int(floor(float(i) / segs_per_tile)) % 2) == 1)
		var vcol: Color = _make_band_color(is_forest, HAZE_FAR_RING, forest_only)
		var mid_a: float = TAU * (float(i) + 0.5) / float(FAR_RING_SEGMENTS)
		var n_in: Vector3 = Vector3(-cos(mid_a), 0.0, -sin(mid_a)).normalized()
		_Mesher.add_quad_oriented(st, b0, b1, t1, t0, Vector2(u0, vb0), Vector2(u1, vb1), Vector2(u1, 0.0), Vector2(u0, 0.0), vcol, vcol, vcol, vcol, n_in)
		_expand_quad_acc(acc, b0 + woff, b1 + woff, t1 + woff, t0 + woff)
	var ring_mi: MeshInstance3D = _Mesher.commit_mesh_instance(st, mat, MAT_KEY_HORIZON, "HorizonFarRing360", root, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)
	if ring_mi != null:
		ring_mi.position = Vector3(center_xz.x, 0.0, center_xz.y); ring_mi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL

static func _far_ring_height_at_angle(ang: float, highland_pass: bool = false) -> float:
	var h_min: float = FAR_RING_PASS_HEIGHT_MIN_M if highland_pass else FAR_RING_HEIGHT_MIN_M
	var h_max: float = FAR_RING_PASS_HEIGHT_MAX_M if highland_pass else FAR_RING_HEIGHT_MAX_M
	var ne_w: float = clampf(0.5 + 0.5 * (0.70710678 * cos(ang) - 0.70710678 * sin(ang)), 0.0, 1.0)
	var ridge_w: float = 0.5 + 0.5 * sin(ang * 3.0 + 0.65); var sub_w: float = 0.5 + 0.5 * cos(ang * 5.0 - 0.40)
	var h: float = lerpf(h_min, h_max, ne_w) + (ridge_w - 0.5) * 16.0 * ne_w + (sub_w - 0.5) * 8.0
	return clampf(h, h_min, h_max)

func _build_valley_mist_layer(root: Node3D, sector_data: Dictionary, wet_val: float, acc: Dictionary, stats: Dictionary) -> void:
	var raw_layers: Variant = sector_data.get("valley_mist_layers", [])
	if not (raw_layers is Array) or (raw_layers as Array).is_empty(): return
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tris_emitted: int = 0; var layer_idx: int = 0
	for lv: Variant in (raw_layers as Array):
		if not (lv is Dictionary): continue
		var d: Dictionary = lv as Dictionary; var pts: PackedVector2Array = _parse_points_xz(d.get("points_xz", []))
		if pts.size() >= 4 and pts[0].distance_squared_to(pts[pts.size() - 1]) < 0.25: pts.resize(pts.size() - 1)
		var y_m: float = float(d.get("y_m", 180.0))
		if pts.size() < 3 or not is_finite(y_m): continue
		var opacity: float = clampf(float(d.get("opacity", 0.42)), 0.02, 0.90)
		var seed_g: float = fposmod(absf(y_m) * 0.037 + float(layer_idx) * 0.29, 1.0)
		tris_emitted += _emit_valley_mist_polygon(st, pts, y_m, opacity, seed_g, acc)
		layer_idx += 1
	if tris_emitted > 0:
		var mist_mat: Material = create_valley_mist_material(wet_val)
		var mist_mi: MeshInstance3D = _Mesher.commit_mesh_instance(st, mist_mat, MAT_KEY_VALLEY_MIST, "ValleyMistLayer", root, _Mats.VIS_RANGE_INFINITE_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)
		if mist_mi != null: mist_mi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL

static func _is_polygon_convex(pts: PackedVector2Array) -> bool:
	var n: int = pts.size(); var sign_v: float = 0.0
	for i: int in range(n):
		var e1: Vector2 = pts[(i + 1) % n] - pts[i]; var e2: Vector2 = pts[(i + 2) % n] - pts[(i + 1) % n]
		var cr: float = e1.x * e2.y - e1.y * e2.x
		if absf(cr) < 1e-5: continue
		if sign_v == 0.0: sign_v = signf(cr)
		elif signf(cr) != sign_v: return false
	return sign_v != 0.0

static func _emit_valley_mist_polygon(st: SurfaceTool, pts: PackedVector2Array, y_m: float, opacity: float, seed_g: float, acc: Dictionary) -> int:
	var n: int = pts.size(); var c_out: Color = Color(0.0, seed_g, 1.0, opacity); var c_in: Color = Color(1.0, seed_g, 1.0, opacity)
	if _is_polygon_convex(pts):
		var ctr: Vector2 = Vector2.ZERO
		for p: Vector2 in pts: ctr += p
		ctr /= float(n); var ctr3: Vector3 = Vector3(ctr.x, y_m, ctr.y)
		for i: int in range(n):
			var j: int = (i + 1) % n
			var o0: Vector3 = Vector3(pts[i].x, y_m, pts[i].y); var o1: Vector3 = Vector3(pts[j].x, y_m, pts[j].y)
			var q0: Vector2 = ctr.lerp(pts[i], 0.58); var q1: Vector2 = ctr.lerp(pts[j], 0.58)
			var i0: Vector3 = Vector3(q0.x, y_m, q0.y); var i1: Vector3 = Vector3(q1.x, y_m, q1.y)
			_Mesher.add_quad_oriented(st, o0, o1, i1, i0, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, c_out, c_out, c_in, c_in, Vector3.UP)
			_Mesher.add_tri_oriented(st, i0, i1, ctr3, c_in, c_in, c_in, Vector3.UP)
			_expand_quad_acc(acc, o0, o1, ctr3, ctr3); acc["tris"] = int(acc["tris"]) + 1
		return n * 3
	var idx: PackedInt32Array = Geometry2D.triangulate_polygon(pts)
	if idx.size() < 3: return 0
	var tris: int = 0
	for t: int in range(0, idx.size(), 3):
		var i0: int = idx[t]; var i1: int = idx[t + 1]; var i2: int = idx[t + 2]
		var v0: Vector3 = Vector3(pts[i0].x, y_m, pts[i0].y); var v1: Vector3 = Vector3(pts[i1].x, y_m, pts[i1].y); var v2: Vector3 = Vector3(pts[i2].x, y_m, pts[i2].y)
		var m01: Vector3 = 0.5 * (v0 + v1); var m12: Vector3 = 0.5 * (v1 + v2); var m20: Vector3 = 0.5 * (v2 + v0)
		var cm01: Color = c_out if (abs(i0 - i1) == 1 or abs(i0 - i1) == n - 1) else c_in
		var cm12: Color = c_out if (abs(i1 - i2) == 1 or abs(i1 - i2) == n - 1) else c_in
		var cm20: Color = c_out if (abs(i2 - i0) == 1 or abs(i2 - i0) == n - 1) else c_in
		_Mesher.add_tri_oriented(st, v0, m01, m20, c_out, cm01, cm20, Vector3.UP)
		_Mesher.add_tri_oriented(st, m01, v1, m12, cm01, c_out, cm12, Vector3.UP)
		_Mesher.add_tri_oriented(st, m20, m12, v2, cm20, cm12, c_out, Vector3.UP)
		_Mesher.add_tri_oriented(st, m01, m12, m20, cm01, cm12, cm20, Vector3.UP)
		_expand_quad_acc(acc, v0, v1, v2, v2); acc["tris"] = int(acc["tris"]) + 2; tris += 4
	return tris


static func _resample_open_ribbon_ends(pts: PackedVector2Array) -> PackedVector2Array:
	var total_len: float = _polyline_length(pts)
	if pts.size() < 2 or total_len <= 120.0:
		return pts
	var taper_len: float = minf(180.0, total_len * 0.25)
	var d1: float = minf(60.0, taper_len * 0.4); var d2: float = minf(140.0, taper_len * 0.8)
	var cuts: Array[float] = [d1, d2, taper_len, total_len - taper_len, total_len - d2, total_len - d1]
	cuts.sort()
	var out: PackedVector2Array = PackedVector2Array([pts[0]])
	var acc_d: float = 0.0; var ci: int = 0
	for i: int in range(pts.size() - 1):
		var p0: Vector2 = pts[i]; var p1: Vector2 = pts[i + 1]
		var seg_len: float = p0.distance_to(p1)
		if seg_len < 0.25:
			continue
		var seg_end: float = acc_d + seg_len
		while ci < cuts.size() and cuts[ci] <= acc_d + 2.0:
			ci += 1
		while ci < cuts.size() and cuts[ci] < seg_end - 2.0:
			var mp: Vector2 = p0.lerp(p1, (cuts[ci] - acc_d) / seg_len)
			if out[out.size() - 1].distance_to(mp) >= 2.0:
				out.append(mp)
			ci += 1
		if out[out.size() - 1].distance_to(p1) >= 0.25:
			out.append(p1)
		acc_d = seg_end
	return out


static func _emit_ribbon_polyline(
	st: SurfaceTool, pts: PackedVector2Array, y_base: float, height_m: float,
	tile_m: float, vcol: Color, center_xz: Vector2, acc: Dictionary,
	dist_start: float = 0.0, taper_ends: bool = false
) -> int:
	var quads: int = 0
	var total_len: float = _polyline_length(pts) if taper_ends else 0.0
	var taper_len: float = minf(180.0, total_len * 0.25) if (taper_ends and total_len > 1.0) else 0.0
	var dist_acc: float = dist_start
	var local_d: float = 0.0
	for i: int in range(pts.size() - 1):
		var p0: Vector2 = pts[i]; var p1: Vector2 = pts[i + 1]
		var seg_len: float = p0.distance_to(p1)
		if seg_len < 0.25:
			continue
		var u0: float = dist_acc / tile_m
		var u1: float = (dist_acc + seg_len) / tile_m
		dist_acc += seg_len
		var d0: float = local_d; var d1: float = local_d + seg_len; local_d = d1

		var h0: float = height_m; var h1: float = height_m
		var c0: Color = vcol; var c1: Color = vcol
		if taper_len > 0.0:
			var e0: float = minf(d0, maxf(0.0, total_len - d0))
			var e1: float = minf(d1, maxf(0.0, total_len - d1))
			h0 = maxf(0.05, height_m * smoothstep(0.0, taper_len, e0))
			h1 = maxf(0.05, height_m * smoothstep(0.0, taper_len, e1))
			c0 = Color(vcol.r, vcol.g, vcol.b, clampf(e0 / taper_len, 0.0, 1.0))
			c1 = Color(vcol.r, vcol.g, vcol.b, clampf(e1 / taper_len, 0.0, 1.0))

		var b0: Vector3 = Vector3(p0.x, y_base, p0.y); var b1: Vector3 = Vector3(p1.x, y_base, p1.y)
		var t0: Vector3 = b0 + Vector3(0.0, h0, 0.0); var t1: Vector3 = b1 + Vector3(0.0, h1, 0.0)

		var seg_dir: Vector2 = (p1 - p0) / seg_len
		var perp: Vector2 = Vector2(-seg_dir.y, seg_dir.x)
		if perp.dot(center_xz - 0.5 * (p0 + p1)) < 0.0:
			perp = -perp
		var n_in: Vector3 = Vector3(perp.x, 0.0, perp.y).normalized()
		if n_in.length_squared() < 0.01:
			n_in = Vector3.FORWARD

		_Mesher.add_quad_oriented(
			st, b0, b1, t1, t0,
			Vector2(u0, 1.0), Vector2(u1, 1.0), Vector2(u1, 0.0), Vector2(u0, 0.0),
			c0, c1, c1, c0, n_in
		)
		_expand_quad_acc(acc, b0, b1, t1, t0)
		quads += 1
	return quads


static func _generate_auto_outer_perimeter(bbox: Dictionary, margin_m: float) -> Array[Dictionary]:
	var x0: float = float(bbox["x_min"]) - margin_m; var x1: float = float(bbox["x_max"]) + margin_m
	var z0: float = float(bbox["z_min"]) - margin_m; var z1: float = float(bbox["z_max"]) + margin_m
	var rad: float = clampf(minf(x1 - x0, z1 - z0) * 0.22, 120.0, 320.0)
	var ix0: float = x0 + rad; var ix1: float = x1 - rad; var iz0: float = z0 + rad; var iz1: float = z1 - rad

	var specs: Array[Dictionary] = [
		{"a": Vector2(ix0, z1), "b": Vector2(ix1, z1), "c": Vector2(ix1, iz1), "a0": PI * 0.5, "a1": 0.0, "is_forest": false},
		{"a": Vector2(x1, iz1), "b": Vector2(x1, iz0), "c": Vector2(ix1, iz0), "a0": 0.0, "a1": -PI * 0.5, "is_forest": true},
		{"a": Vector2(ix1, z0), "b": Vector2(ix0, z0), "c": Vector2(ix0, iz0), "a0": -PI * 0.5, "a1": -PI, "is_forest": false},
		{"a": Vector2(x0, iz0), "b": Vector2(x0, iz1), "c": Vector2(ix0, iz1), "a0": PI, "a1": PI * 0.5, "is_forest": true},
	]
	var out: Array[Dictionary] = []
	for sp: Dictionary in specs:
		var pts: PackedVector2Array = PackedVector2Array()
		var pa: Vector2 = sp["a"] as Vector2; var pb: Vector2 = sp["b"] as Vector2
		var n_str: int = maxi(1, int(ceil(pa.distance_to(pb) / AUTO_RIBBON_SEG_MAX_M)))
		for k: int in range(n_str + 1):
			pts.append(pa.lerp(pb, float(k) / float(n_str)))
		var cc: Vector2 = sp["c"] as Vector2
		var ang0: float = float(sp["a0"]); var ang1: float = float(sp["a1"])
		for k: int in range(1, AUTO_RIBBON_CORNER_SEGS + 1):
			var ang: float = lerpf(ang0, ang1, float(k) / float(AUTO_RIBBON_CORNER_SEGS))
			pts.append(cc + Vector2(cos(ang) * rad, sin(ang) * rad))
		out.append({"pts": pts, "is_forest": bool(sp["is_forest"])})
	return out


static func _resolve_sector_bbox_xz(sector_data: Dictionary) -> Dictionary:
	var raw_bb: Variant = sector_data.get("bbox_metric_xz", null)
	if raw_bb is Dictionary:
		var bb: Dictionary = raw_bb as Dictionary
		if bb.has("x_min") and bb.has("x_max") and bb.has("z_min") and bb.has("z_max"):
			var x0: float = float(bb["x_min"]); var x1: float = float(bb["x_max"])
			var z0: float = float(bb["z_min"]); var z1: float = float(bb["z_max"])
			if is_finite(x0) and is_finite(x1) and is_finite(z0) and is_finite(z1) and x1 > x0 and z1 > z0:
				return {"x_min": x0, "x_max": x1, "z_min": z0, "z_max": z1}

	var found: bool = false
	var min_x: float = INF; var max_x: float = -INF; var min_z: float = INF; var max_z: float = -INF
	var rg_d: Dictionary = sector_data.get("road_graph", sector_data) as Dictionary if sector_data.get("road_graph", null) is Dictionary else sector_data
	var edges: Variant = rg_d.get("edges", [])
	if edges is Array:
		for ev: Variant in (edges as Array):
			if not (ev is Dictionary):
				continue
			var cps: Variant = (ev as Dictionary).get("control_points", [])
			if not (cps is Array):
				continue
			for cpv: Variant in (cps as Array):
				if cpv is Array and (cpv as Array).size() >= 3:
					var px: float = float((cpv as Array)[0]); var pz: float = float((cpv as Array)[2])
					if is_finite(px) and is_finite(pz):
						min_x = minf(min_x, px); max_x = maxf(max_x, px)
						min_z = minf(min_z, pz); max_z = maxf(max_z, pz)
						found = true
	if found:
		return {"x_min": min_x - 250.0, "x_max": max_x + 250.0, "z_min": min_z - 250.0, "z_max": max_z + 250.0}
	return {"x_min": -600.0, "x_max": 600.0, "z_min": -600.0, "z_max": 600.0}


static func _parse_points_xz(raw: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw is Array):
		return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var x: float = float((pv as Array)[0]); var z: float = float((pv as Array)[1])
			if is_finite(x) and is_finite(z):
				out.append(Vector2(x, z))
		elif pv is Vector2 and (pv as Vector2).is_finite():
			out.append(pv as Vector2)
		elif pv is Dictionary and (pv as Dictionary).has("x") and (pv as Dictionary).has("z"):
			var x: float = float((pv as Dictionary)["x"]); var z: float = float((pv as Dictionary)["z"])
			if is_finite(x) and is_finite(z):
				out.append(Vector2(x, z))
	return out


static func _polyline_length(pts: PackedVector2Array) -> float:
	var total: float = 0.0
	for i: int in range(pts.size() - 1):
		total += pts[i].distance_to(pts[i + 1])
	return total


static func _is_river_forest_band(band: String) -> bool:
	var b: String = band.strip_edges().to_lower()
	return b == "river_forest" or b == "forest" or b == "river" or b == "hills" or b == "highland_pass"

static func is_highland_pass_sector(sector_data: Dictionary) -> bool:
	if bool(sector_data.get("highland_pass", false)): return true
	return str(sector_data.get("far_ring_band", "")).strip_edges().to_lower() == "highland_pass"

static func should_use_forest_only_far_ring(sector_data: Dictionary) -> bool:
	if is_highland_pass_sector(sector_data): return true
	var exp_b: String = str(sector_data.get("far_ring_band", "")).strip_edges().to_lower()
	if exp_b == "forest" or exp_b == "river_forest" or exp_b == "hills": return true
	if exp_b == "urban" or exp_b == "mixed": return false
	var raw_r: Variant = sector_data.get("horizon_25d_ribbons", [])
	if not (raw_r is Array) or (raw_r as Array).is_empty(): return false
	var checked: int = 0
	for rv: Variant in (raw_r as Array):
		if not (rv is Dictionary): continue
		checked += 1
		if not _is_river_forest_band(str((rv as Dictionary).get("band", "urban"))): return false
	return checked > 0


static func _extract_mainline_segs_xz(sector_data: Dictionary) -> Array:
	var segs: Array = []
	var rg_d: Dictionary = sector_data.get("road_graph", sector_data) as Dictionary if sector_data.get("road_graph", null) is Dictionary else sector_data
	var edges: Variant = rg_d.get("edges", [])
	if not (edges is Array): return segs
	for ev: Variant in (edges as Array):
		if not (ev is Dictionary) or not bool((ev as Dictionary).get("is_mainline", false)): continue
		var cps: Variant = (ev as Dictionary).get("control_points", [])
		if not (cps is Array) or (cps as Array).size() < 2: continue
		var prev: Vector2 = Vector2(INF, INF)
		for cpv: Variant in (cps as Array):
			var cur: Vector2 = Vector2(INF, INF)
			if cpv is Array and (cpv as Array).size() >= 2:
				var a: Array = cpv as Array; cur = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
			if cur.is_finite():
				if prev.is_finite() and prev.distance_squared_to(cur) > 1e-4: segs.append([prev, cur])
				prev = cur
	return segs


static func enforce_ribbon_clearance(pts: PackedVector2Array, main_segs: Array, min_dist_m: float = 650.0) -> PackedVector2Array:
	if pts.is_empty() or main_segs.is_empty() or min_dist_m <= 0.0: return pts.duplicate()
	var parsed: Array = []
	for sv: Variant in main_segs:
		if sv is Array and (sv as Array).size() >= 2:
			var sa: Variant = (sv as Array)[0]; var sb: Variant = (sv as Array)[1]
			var a: Vector2 = sa as Vector2 if sa is Vector2 else (Vector2(float((sa as Array)[0]), float((sa as Array)[1])) if (sa is Array and (sa as Array).size() >= 2) else Vector2(INF, INF))
			var b: Vector2 = sb as Vector2 if sb is Vector2 else (Vector2(float((sb as Array)[0]), float((sb as Array)[1])) if (sb is Array and (sb as Array).size() >= 2) else Vector2(INF, INF))
			if a.is_finite() and b.is_finite(): parsed.append([a, b])
	if parsed.is_empty(): return pts.duplicate()
	var out: PackedVector2Array = PackedVector2Array(); var min_sq: float = min_dist_m * min_dist_m; var tol_sq: float = (min_dist_m - 0.01) * (min_dist_m - 0.01)
	for raw_pt: Vector2 in pts:
		var pt: Vector2 = raw_pt
		for pass_i: int in range(2):
			var best_sq: float = INF; var best_near: Vector2 = pt; var best_dir: Vector2 = Vector2.RIGHT
			for seg_v: Variant in parsed:
				var a: Vector2 = (seg_v as Array)[0] as Vector2; var b: Vector2 = (seg_v as Array)[1] as Vector2
				var np: Vector2 = Geometry2D.get_closest_point_to_segment(pt, a, b); var d_sq: float = pt.distance_squared_to(np)
				if d_sq < best_sq: best_sq = d_sq; best_near = np; best_dir = b - a
			var thresh_sq: float = min_sq if pass_i == 0 else tol_sq
			if best_sq >= thresh_sq: break
			var diff: Vector2 = pt - best_near
			var push_dir: Vector2 = diff.normalized() if diff.length_squared() > 1e-6 else (Vector2(-best_dir.y, best_dir.x).normalized() if best_dir.length_squared() > 1e-6 else Vector2.RIGHT)
			pt = best_near + push_dir * min_dist_m
		out.append(pt)
	return out


static func _make_band_color(is_forest: bool, haze_factor: float, no_windows: bool = false) -> Color:
	var glow: float = 0.0 if no_windows else (GLOW_RIVER_FOREST if is_forest else GLOW_URBAN)
	return Color(1.0 if is_forest else 0.0, clampf(haze_factor, HAZE_MID_MIN, HAZE_MID_MAX), glow, 1.0)


static func _expand_quad_acc(acc: Dictionary, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	for p: Vector3 in [a, b, c, d]:
		acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p)
		acc["has_aabb"] = true
	acc["tris"] = int(acc["tris"]) + 2


static func _load_tex(path: String) -> Texture2D:
	if path.is_empty() or not ResourceLoader.exists(path):
		return null
	var r: Resource = ResourceLoader.load(path)
	return r as Texture2D if r is Texture2D else null


static func _load_shader(path: String) -> Shader:
	if path.is_empty() or not ResourceLoader.exists(path):
		return null
	var r: Resource = ResourceLoader.load(path)
	return r as Shader if r is Shader else null
