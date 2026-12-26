extends RefCounted

# Street-View Detail Mesher for Real-World Map Engine v2 (v0.2.0 — ADR-0008 Rev 3).
# Builds 3 lightweight 2D-tiled (160 m) subsystems under "StreetDetailLayers"
# (SHADOW_CASTING_SETTING_OFF, vis_fails == 0, 0 orphan leaks):
#   (A) overhead_wires : 4-segment parabolic catenary spans (3 MV power wires + thick VN telecom bundles, vis 225 m)
#   (B) fences         : bxmd_fence / industrial_wall / residential_wall + single optional StaticBody3D (vis 250 m)
#   (C) road_details   : QCVN lane_arrows, yellow box_junctions, angled bay_markings & storm_grates (+0.025 m, vis 230 m)

const _GC := preload("res://core/GameConstants.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")

const TILE_SIZE_M: float = 160.0; const WIRE_SEGMENTS: int = 4
const VIS_WIRES_M: float = 225.0; const VIS_FENCES_M: float = 250.0; const VIS_ROAD_DETAILS_M: float = 230.0
const ROAD_DETAIL_LIFT_M: float = 0.025; const FENCE_SINK_M: float = 0.25; const FENCE_MAX_SUBSEG_M: float = 20.0

const COL_TELECOM: Color = Color(0.07, 0.075, 0.085, 1.0)
const COL_POWER: Color = Color(0.14, 0.15, 0.17, 1.0)
const COL_PAINT_WHITE: Color = Color(0.94, 0.94, 0.91, 1.0)
const COL_PAINT_YELLOW: Color = Color(0.98, 0.78, 0.10, 1.0)
const COL_GRATE_FRAME: Color = Color(0.30, 0.31, 0.33, 1.0)
const COL_GRATE_SUMP: Color = Color(0.05, 0.055, 0.06, 1.0)
const COL_GRATE_BAR: Color = Color(0.19, 0.21, 0.23, 1.0)

func clear() -> void:
	pass

func build_street_details(
	parent: Node3D, _sector_id: String, sector_data: Dictionary,
	dem_mesher: RefCounted, _road_mats: RefCounted, stats: Dictionary
) -> AABB:
	var root: Node3D = Node3D.new()
	root.name = "StreetDetailLayers"
	parent.add_child(root)
	if not stats.has("estimated_world_draw_calls"):
		stats["estimated_world_draw_calls"] = 0

	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "tris": 0}
	_build_overhead_wires(root, sector_data, dem_mesher, acc, stats)
	_build_fences(root, sector_data, dem_mesher, acc, stats)
	_build_road_details(root, sector_data, dem_mesher, acc, stats)

	stats["street_detail_triangles"] = int(stats.get("street_detail_triangles", 0)) + int(acc["tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

# (A) Overhead VN Medium-Voltage Power Lines & Sagging Black Telecom Bundles
func _build_overhead_wires(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_wires: Variant = sector_data.get("overhead_wires", [])
	if not (raw_wires is Array) or (raw_wires as Array).is_empty():
		return
	var chunks: Dictionary = {}
	for wv: Variant in (raw_wires as Array):
		if not (wv is Dictionary): continue
		var d: Dictionary = wv as Dictionary
		var p0: Vector3 = _parse_vec3(d.get("p0", null), Vector3(INF, 0.0, 0.0))
		var p1: Vector3 = _parse_vec3(d.get("p1", null), Vector3(INF, 0.0, 0.0))
		if not p0.is_finite() or not p1.is_finite(): continue
		var horiz: Vector3 = Vector3(p1.x - p0.x, 0.0, p1.z - p0.z)
		if horiz.length_squared() < 0.25: continue
		var fwd: Vector3 = horiz.normalized()
		var perp: Vector3 = Vector3(-fwd.z, 0.0, fwd.x).normalized()
		var st: SurfaceTool = _get_st(chunks, _tile_key(0.5 * (p0.x + p1.x), 0.5 * (p0.z + p1.z)))
		var mode: String = str(d.get("mode", "")).strip_edges().to_lower()
		var is_bundle: bool = bool(d.get("bundle", true))
		var has_upper: bool = bool(d.get("upper_lines", false))
		var sag_in: float = maxf(0.05, float(d.get("sag_m", 0.68)))

		if mode == "pole_span" or (mode.is_empty() and is_bundle):
			var from_base: bool = (mode == "pole_span")
			if not from_base:
				var gy0: float = _sample_ground_y(dem, p0.x, p0.z)
				from_base = (dem == null or absf(p0.y - gy0) <= 2.5)
			var dy_up: float = 8.35 if from_base else 2.30
			var dy_tel: float = 6.05 if from_base else 0.0
			var dy_low: float = 5.75 if from_base else -0.30
			var sag_u: float = clampf(sag_in * 0.62, 0.18, 0.85)
			var sag_t: float = clampf(sag_in, 0.25, 1.25)
			var sag_l: float = clampf(sag_in * 1.15, 0.30, 1.40)
			for lat: float in [-0.82, 0.0, 0.82]:
				var off_u: Vector3 = perp * lat + Vector3(0.0, dy_up, 0.0)
				_emit_catenary(st, p0 + off_u, p1 + off_u, sag_u, 0.052, COL_POWER, perp, acc)
			_emit_catenary(st, p0 + Vector3(0.0, dy_tel, 0.0), p1 + Vector3(0.0, dy_tel, 0.0), sag_t, 0.115, COL_TELECOM, perp, acc)
			_emit_catenary(st, p0 + Vector3(0.0, dy_low, 0.0), p1 + Vector3(0.0, dy_low, 0.0), sag_l, 0.075, COL_TELECOM, perp, acc)
		else:
			var w_m: float = 0.115 if is_bundle else 0.055
			var col: Color = COL_TELECOM if is_bundle else COL_POWER
			_emit_catenary(st, p0, p1, sag_in, w_m, col, perp, acc)
			if has_upper:
				var up_sag: float = clampf(sag_in * 0.62, 0.22, 0.85)
				for lat: float in [-0.80, 0.0, 0.80]:
					var off: Vector3 = perp * lat + Vector3(0.0, 2.30, 0.0)
					_emit_catenary(st, p0 + off, p1 + off, up_sag, 0.052, COL_POWER, perp, acc)

	var mat_wire: StandardMaterial3D = _Mats.make_simple_mat(Color.WHITE, 0.76, 0.18, true)
	_commit_chunks(chunks, mat_wire, "street_wires", "OverheadWires", root, VIS_WIRES_M, stats)

func _emit_catenary(
	st: SurfaceTool, a: Vector3, b: Vector3, sag: float, width_m: float, col: Color, perp: Vector3, acc: Dictionary
) -> void:
	var hw: float = width_m * 0.5
	var up_v: Vector3 = Vector3.UP * hw; var side_v: Vector3 = perp * hw
	var prev: Vector3 = a
	for k: int in range(1, WIRE_SEGMENTS + 1):
		var t: float = float(k) / float(WIRE_SEGMENTS)
		var cur: Vector3 = a.lerp(b, t) - Vector3(0.0, 4.0 * sag * t * (1.0 - t), 0.0)
		_add_flat_quad(st, prev - up_v, cur - up_v, cur + up_v, prev + up_v, col, perp, acc)
		_add_flat_quad(st, prev - side_v, cur - side_v, cur + side_v, prev + side_v, col, Vector3.UP, acc)
		prev = cur

# (B) Compound Fences & Perimeter Walls (BXMD, Industrial, Residential)
func _build_fences(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_fences: Variant = sector_data.get("fences", [])
	if not (raw_fences is Array) or (raw_fences as Array).is_empty():
		return
	var chunks: Dictionary = {}
	var col_fences: PackedVector3Array = PackedVector3Array()

	for fv: Variant in (raw_fences as Array):
		if not (fv is Dictionary): continue
		var d: Dictionary = fv as Dictionary
		var pts2: PackedVector2Array = _parse_points_xz(d.get("points_xz", []))
		if pts2.size() < 2: continue
		var kind: String = str(d.get("kind", "bxmd_fence")).strip_edges().to_lower()
		var def_h: float = 2.40 if kind == "industrial_wall" else (1.85 if kind == "residential_wall" else 2.25)
		var h_m: float = clampf(float(d.get("height_m", def_h)), 0.80, 5.0)
		var collidable: bool = bool(d.get("collidable", true))
		var has_y_ovr: bool = d.has("y_override"); var y_ovr: float = float(d.get("y_override", 0.0))
		var post_step: float = 5.0 if kind == "industrial_wall" else (3.5 if kind == "residential_wall" else 4.0)
		var next_post_d: float = 0.0; var dist_acc: float = 0.0

		for si: int in range(pts2.size() - 1):
			var p0_2: Vector2 = pts2[si]; var p1_2: Vector2 = pts2[si + 1]
			var seg_len: float = p0_2.distance_to(p1_2)
			if seg_len < 0.25: continue
			var n_sub: int = maxi(1, int(ceil(seg_len / FENCE_MAX_SUBSEG_M)))
			var dir2: Vector2 = (p1_2 - p0_2) / seg_len
			var fwd: Vector3 = Vector3(dir2.x, 0.0, dir2.y); var perp: Vector3 = Vector3(-dir2.y, 0.0, dir2.x)
			for k: int in range(n_sub):
				var a2: Vector2 = p0_2.lerp(p1_2, float(k) / float(n_sub))
				var b2: Vector2 = p0_2.lerp(p1_2, float(k + 1) / float(n_sub))
				var sub_len: float = a2.distance_to(b2)
				var pa: Vector3 = Vector3(a2.x, y_ovr if has_y_ovr else _sample_ground_y(dem, a2.x, a2.y), a2.y)
				var pb: Vector3 = Vector3(b2.x, y_ovr if has_y_ovr else _sample_ground_y(dem, b2.x, b2.y), b2.y)
				var st: SurfaceTool = _get_st(chunks, _tile_key(0.5 * (a2.x + b2.x), 0.5 * (a2.y + b2.y)))
				_emit_fence_span(st, pa, pb, perp, kind, h_m, acc)
				while next_post_d <= dist_acc + sub_len + 0.05:
					var pt_t: float = clampf((next_post_d - dist_acc) / maxf(sub_len, 0.001), 0.0, 1.0)
					_emit_fence_post(st, pa.lerp(pb, pt_t), perp, fwd, kind, h_m, acc)
					next_post_d += post_step
				if collidable: _append_fence_collision(col_fences, pa, pb, perp, h_m)
				dist_acc += sub_len

		var last2: Vector2 = pts2[pts2.size() - 1]; var end_dir: Vector2 = (last2 - pts2[pts2.size() - 2]).normalized()
		var end_y: float = y_ovr if has_y_ovr else _sample_ground_y(dem, last2.x, last2.y)
		_emit_fence_post(_get_st(chunks, _tile_key(last2.x, last2.y)), Vector3(last2.x, end_y, last2.y), Vector3(-end_dir.y, 0.0, end_dir.x), Vector3(end_dir.x, 0.0, end_dir.y), kind, h_m, acc)

	var mat_fence: StandardMaterial3D = _Mats.make_simple_mat(Color.WHITE, 0.76, 0.12, false)
	_commit_chunks(chunks, mat_fence, "street_fences", "StreetFences", root, VIS_FENCES_M, stats)
	if col_fences.size() >= 3:
		_Mesher.add_concave_collision_body(root, "StreetFenceCollision", col_fences, _GC.LAYER_STATIC_PROPS)

func _emit_fence_span(st: SurfaceTool, pa: Vector3, pb: Vector3, perp: Vector3, kind: String, h_m: float, acc: Dictionary) -> void:
	if kind == "industrial_wall":
		var foot_h: float = minf(0.75, h_m * 0.35); var cap_y0: float = maxf(foot_h + 0.15, h_m - 0.12)
		_emit_wall_band(st, pa, pb, perp, -FENCE_SINK_M, foot_h, 0.13, Color(0.66, 0.67, 0.65), Color(0.72, 0.73, 0.71), acc)
		_emit_wall_band(st, pa, pb, perp, foot_h, cap_y0, 0.11, Color(0.46, 0.53, 0.59), Color(0.52, 0.58, 0.64), acc)
		_emit_wall_band(st, pa, pb, perp, cap_y0, h_m, 0.16, Color(0.80, 0.81, 0.79), Color(0.86, 0.87, 0.85), acc)
	elif kind == "residential_wall":
		var brk_h: float = minf(0.48, h_m * 0.30); var wall_top: float = maxf(brk_h + 0.30, h_m - 0.26)
		_emit_wall_band(st, pa, pb, perp, -FENCE_SINK_M, brk_h, 0.13, Color(0.58, 0.32, 0.24), Color(0.64, 0.36, 0.27), acc)
		_emit_wall_band(st, pa, pb, perp, brk_h, wall_top, 0.10, Color(0.89, 0.85, 0.75), Color(0.82, 0.79, 0.72), acc)
		_emit_wall_band(st, pa, pb, perp, maxf(wall_top + 0.06, h_m - 0.12), h_m, 0.045, Color(0.14, 0.15, 0.17), Color(0.18, 0.19, 0.21), acc)
	else:
		var plinth_h: float = minf(0.65, h_m * 0.35); var rail_y0: float = maxf(plinth_h + 0.25, h_m - 0.09)
		_emit_wall_band(st, pa, pb, perp, -FENCE_SINK_M, plinth_h, 0.13, Color(0.76, 0.77, 0.75), Color(0.84, 0.85, 0.83), acc)
		_emit_wall_band(st, pa, pb, perp, plinth_h, rail_y0, 0.04, Color(0.14, 0.24, 0.36), Color(0.12, 0.20, 0.31), acc)
		_emit_wall_band(st, pa, pb, perp, rail_y0, h_m, 0.065, Color(0.10, 0.18, 0.28), Color(0.12, 0.21, 0.32), acc)

func _emit_fence_post(st: SurfaceTool, base: Vector3, perp: Vector3, fwd: Vector3, kind: String, h_m: float, acc: Dictionary) -> void:
	var p_base: Vector3 = base - Vector3(0.0, FENCE_SINK_M, 0.0)
	if kind == "industrial_wall":
		_emit_box(st, p_base, perp, fwd, 0.19, 0.19, h_m + FENCE_SINK_M + 0.06, Color(0.74, 0.75, 0.73), acc)
	elif kind == "residential_wall":
		_emit_box(st, p_base, perp, fwd, 0.13, 0.13, h_m + FENCE_SINK_M, Color(0.86, 0.82, 0.73), acc)
		_emit_box(st, base + Vector3(0.0, h_m, 0.0), perp, fwd, 0.15, 0.15, 0.08, Color(0.20, 0.21, 0.23), acc)
	else:
		_emit_box(st, p_base, perp, fwd, 0.18, 0.18, h_m + FENCE_SINK_M + 0.08, Color(0.80, 0.81, 0.79), acc)
		_emit_box(st, base + Vector3(0.0, h_m + 0.08, 0.0), perp, fwd, 0.22, 0.22, 0.10, Color(0.93, 0.94, 0.92), acc)

func _emit_wall_band(
	st: SurfaceTool, pa: Vector3, pb: Vector3, perp: Vector3,
	y0: float, y1: float, ht: float, side_col: Color, top_col: Color, acc: Dictionary
) -> void:
	var dy0: Vector3 = Vector3(0.0, y0, 0.0); var dy1: Vector3 = Vector3(0.0, y1, 0.0); var off: Vector3 = perp * ht
	var shade_b: Color = Color(side_col.r * 0.92, side_col.g * 0.92, side_col.b * 0.92, 1.0)
	_add_flat_quad(st, pa + off + dy0, pb + off + dy0, pb + off + dy1, pa + off + dy1, side_col, perp, acc)
	_add_flat_quad(st, pb - off + dy0, pa - off + dy0, pa - off + dy1, pb - off + dy1, shade_b, -perp, acc)
	_add_flat_quad(st, pa - off + dy1, pa + off + dy1, pb + off + dy1, pb - off + dy1, top_col, Vector3.UP, acc)

static func _append_fence_collision(col_faces: PackedVector3Array, pa: Vector3, pb: Vector3, perp: Vector3, h_m: float) -> void:
	var dy0: Vector3 = Vector3(0.0, -FENCE_SINK_M, 0.0); var dy1: Vector3 = Vector3(0.0, h_m, 0.0); var off: Vector3 = perp * 0.14
	_Mesher.append_collision_quad(col_faces, pa + off + dy0, pb + off + dy0, pb + off + dy1, pa + off + dy1, perp)
	_Mesher.append_collision_quad(col_faces, pb - off + dy0, pa - off + dy0, pa - off + dy1, pb - off + dy1, -perp)

# (C) Intersection Road Details (Lane Arrows, Box Junctions, Bus Bays, Storm Grates)
func _build_road_details(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_rd: Variant = sector_data.get("road_details", null)
	if not (raw_rd is Dictionary) or (raw_rd as Dictionary).is_empty():
		return
	var rd: Dictionary = raw_rd as Dictionary
	var chunks: Dictionary = {}

	for group_key: String in ["lane_arrows", "box_junctions", "bay_markings", "storm_grates"]:
		var arr_v: Variant = rd.get(group_key, [])
		if not (arr_v is Array): continue
		for iv: Variant in (arr_v as Array):
			if not (iv is Dictionary): continue
			var d: Dictionary = iv as Dictionary
			var pos: Vector3 = _resolve_detail_pos(d, dem)
			var yaw: float = float(d.get("yaw_rad", deg_to_rad(float(d.get("yaw_deg", 0.0)))))
			var rx: Vector3 = Vector3(cos(yaw), 0.0, -sin(yaw)); var fz: Vector3 = Vector3(-sin(yaw), 0.0, -cos(yaw))
			var st: SurfaceTool = _get_st(chunks, _tile_key(pos.x, pos.z))
			match group_key:
				"lane_arrows":
					_emit_lane_arrow(st, pos, rx, fz, str(d.get("kind", "straight")).strip_edges().to_lower(), acc)
				"box_junctions":
					_emit_box_junction(st, pos, rx, fz, clampf(float(d.get("w", 12.0)), 2.5, 48.0), clampf(float(d.get("l", 12.0)), 2.5, 48.0), acc)
				"bay_markings":
					_emit_bay_marking(st, pos, rx, fz, clampf(float(d.get("w", 4.5)), 2.5, 80.0), clampf(float(d.get("l", 14.0)), 4.0, 40.0), acc)
				"storm_grates":
					_emit_storm_grate(st, pos, rx, fz, acc)

	var mat_det: StandardMaterial3D = _Mats.make_simple_mat(Color.WHITE, 0.68, 0.08, false)
	_commit_chunks(chunks, mat_det, "street_road_details", "StreetRoadDetails", root, VIS_ROAD_DETAILS_M, stats)

func _emit_lane_arrow(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, kind: String, acc: Dictionary) -> void:
	if kind == "right" or kind == "left":
		var s: float = 1.0 if kind == "right" else -1.0
		_add_local_rect(st, c, rx, fz, -0.46 * s, -0.10 * s, -2.25, 0.38, COL_PAINT_WHITE, acc)
		_add_local_rect(st, c, rx, fz, -0.46 * s, 0.56 * s, 0.00, 0.38, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(0.56 * s, -0.32), Vector2(0.56 * s, 0.70), Vector2(1.36 * s, 0.19), COL_PAINT_WHITE, acc)
	elif kind == "straight_right" or kind == "straight_left":
		var s: float = 1.0 if kind == "straight_right" else -1.0
		_add_local_rect(st, c, rx, fz, -0.34 * s, -0.02 * s, -2.25, 0.95, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(-0.72 * s, 0.95), Vector2(0.36 * s, 0.95), Vector2(-0.18 * s, 2.25), COL_PAINT_WHITE, acc)
		_add_local_rect(st, c, rx, fz, -0.02 * s, 0.62 * s, -0.55, -0.22, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(0.62 * s, -0.90), Vector2(0.62 * s, 0.12), Vector2(1.32 * s, -0.39), COL_PAINT_WHITE, acc)
	else:
		_add_local_rect(st, c, rx, fz, -0.18, 0.18, -2.25, 0.90, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(-0.62, 0.90), Vector2(0.62, 0.90), Vector2(0.0, 2.25), COL_PAINT_WHITE, acc)

func _emit_box_junction(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, w: float, l: float, acc: Dictionary) -> void:
	var hw: float = w * 0.5; var hl: float = l * 0.5; var bw: float = 0.24
	_add_local_rect(st, c, rx, fz, -hw, hw, -hl, -hl + bw, COL_PAINT_YELLOW, acc)
	_add_local_rect(st, c, rx, fz, -hw, hw, hl - bw, hl, COL_PAINT_YELLOW, acc)
	_add_local_rect(st, c, rx, fz, -hw, -hw + bw, -hl + bw, hl - bw, COL_PAINT_YELLOW, acc)
	_add_local_rect(st, c, rx, fz, hw - bw, hw, -hl + bw, hl - bw, COL_PAINT_YELLOW, acc)
	var ihw: float = maxf(0.4, hw - bw); var ihl: float = maxf(0.4, hl - bw)
	var step: float = 2.60; var k_max: int = int(floor((ihw + ihl) / step))
	for k: int in range(-k_max, k_max + 1):
		var cv: float = float(k) * step
		var u0_p: float = maxf(-ihw, -ihl + cv); var u1_p: float = minf(ihw, ihl + cv)
		if u1_p - u0_p > 0.35:
			_add_local_stripe(st, c, rx, fz, Vector2(u0_p, u0_p - cv), Vector2(u1_p, u1_p - cv), 0.18, COL_PAINT_YELLOW, acc)
		var u0_m: float = maxf(-ihw, cv - ihl); var u1_m: float = minf(ihw, cv + ihl)
		if u1_m - u0_m > 0.35:
			_add_local_stripe(st, c, rx, fz, Vector2(u0_m, cv - u0_m), Vector2(u1_m, cv - u1_m), 0.18, COL_PAINT_YELLOW, acc)

func _emit_bay_marking(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, w: float, l: float, acc: Dictionary) -> void:
	var hw: float = w * 0.5; var hl: float = l * 0.5
	if w <= 7.0:
		_add_local_rect(st, c, rx, fz, -hw, -hw + 0.20, -hl, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, hw - 0.20, hw, -hl, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, -hw, hw, hl - 0.34, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, -hw, hw, -hl, -hl + 0.20, COL_PAINT_WHITE, acc)
		for side: float in [-1.0, 1.0]:
			_add_local_rect(st, c, rx, fz, side * 1.05 - 0.08, side * 1.05 + 0.08, -hl + 1.2, hl - 1.2, COL_PAINT_WHITE, acc)
	else:
		_add_local_rect(st, c, rx, fz, -hw, hw, hl - 0.24, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, -hw, hw, -hl, -hl + 0.20, COL_PAINT_YELLOW, acc)
		var pitch: float = 4.60; var slant_dx: float = minf(l * 0.42, 4.2); var x_cur: float = -hw
		while x_cur <= hw + 0.1:
			var x_bot: float = clampf(x_cur, -hw, hw); var x_top: float = clampf(x_cur + slant_dx, -hw, hw)
			_add_local_stripe(st, c, rx, fz, Vector2(x_bot, -hl + 0.22), Vector2(x_top, hl - 0.26), 0.18, COL_PAINT_WHITE, acc)
			var mid_x: float = 0.5 * (x_bot + x_top)
			if mid_x + 1.4 < hw:
				_add_local_rect(st, c, rx, fz, mid_x + 0.6, mid_x + 1.6, hl - 0.72, hl - 0.46, COL_PAINT_YELLOW, acc)
			x_cur += pitch

func _emit_storm_grate(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, acc: Dictionary) -> void:
	var c_frame: Vector3 = c - Vector3(0.0, 0.004, 0.0); var c_bars: Vector3 = c + Vector3(0.0, 0.004, 0.0)
	_add_local_rect(st, c_frame, rx, fz, -0.26, 0.26, -0.46, 0.46, COL_GRATE_FRAME, acc)
	_add_local_rect(st, c, rx, fz, -0.225, 0.225, -0.425, 0.425, COL_GRATE_SUMP, acc)
	_add_local_rect(st, c_bars, rx, fz, -0.225, 0.225, -0.425, -0.375, COL_GRATE_BAR, acc)
	_add_local_rect(st, c_bars, rx, fz, -0.225, 0.225, 0.375, 0.425, COL_GRATE_BAR, acc)
	for bi: int in range(5):
		var bx: float = lerpf(-0.18, 0.18, float(bi) / 4.0)
		_add_local_rect(st, c_bars, rx, fz, bx - 0.022, bx + 0.022, -0.38, 0.38, COL_GRATE_BAR, acc)

# Shared Geometry & Spatial Tiling Helpers
func _emit_box(st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3, hx: float, hz: float, h: float, col: Color, acc: Dictionary) -> void:
	var b0: Vector3 = base_c - rx * hx + rz * hz; var b1: Vector3 = base_c + rx * hx + rz * hz
	var b2: Vector3 = base_c + rx * hx - rz * hz; var b3: Vector3 = base_c - rx * hx - rz * hz
	var uv: Vector3 = Vector3(0.0, h, 0.0)
	var s1: Color = Color(col.r * 0.92, col.g * 0.92, col.b * 0.92, 1.0)
	var s2: Color = Color(col.r * 0.86, col.g * 0.86, col.b * 0.86, 1.0)
	_add_flat_quad(st, b0, b1, b1 + uv, b0 + uv, col, rz, acc)
	_add_flat_quad(st, b2, b3, b3 + uv, b2 + uv, s1, -rz, acc)
	_add_flat_quad(st, b1, b2, b2 + uv, b1 + uv, s2, rx, acc)
	_add_flat_quad(st, b3, b0, b0 + uv, b3 + uv, s2, -rx, acc)
	_add_flat_quad(st, b3 + uv, b0 + uv, b1 + uv, b2 + uv, col, Vector3.UP, acc)

func _add_local_rect(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, x0: float, x1: float, z0: float, z1: float, col: Color, acc: Dictionary) -> void:
	var xa: float = minf(x0, x1); var xb: float = maxf(x0, x1); var za: float = minf(z0, z1); var zb: float = maxf(z0, z1)
	_add_flat_quad(st, c + rx * xa + fz * za, c + rx * xb + fz * za, c + rx * xb + fz * zb, c + rx * xa + fz * zb, col, Vector3.UP, acc)

func _add_local_stripe(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, p0: Vector2, p1: Vector2, width_m: float, col: Color, acc: Dictionary) -> void:
	var seg: Vector2 = p1 - p0; var slen: float = seg.length()
	if slen < 0.05: return
	var n2: Vector2 = Vector2(-seg.y, seg.x) * (width_m * 0.5 / slen)
	_add_flat_quad(st, c + rx * (p0.x - n2.x) + fz * (p0.y - n2.y), c + rx * (p1.x - n2.x) + fz * (p1.y - n2.y), c + rx * (p1.x + n2.x) + fz * (p1.y + n2.y), c + rx * (p0.x + n2.x) + fz * (p0.y + n2.y), col, Vector3.UP, acc)

func _add_local_tri(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, p0: Vector2, p1: Vector2, p2: Vector2, col: Color, acc: Dictionary) -> void:
	var a: Vector3 = c + rx * p0.x + fz * p0.y; var b: Vector3 = c + rx * p1.x + fz * p1.y; var d: Vector3 = c + rx * p2.x + fz * p2.y
	_Mesher.add_tri_oriented(st, a, b, d, col, col, col, Vector3.UP)
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, d)
	acc["tris"] = int(acc["tris"]) + 1

static func _add_flat_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color, expected_n: Vector3, acc: Dictionary) -> void:
	_Mesher.add_quad_oriented(st, a, b, c, d, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, expected_n)
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, c); _expand_pt(acc, d)
	acc["tris"] = int(acc["tris"]) + 2

static func _expand_pt(acc: Dictionary, p: Vector3) -> void:
	acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p)
	acc["has_aabb"] = true

static func _resolve_detail_pos(d: Dictionary, dem: RefCounted) -> Vector3:
	var p: Vector3 = _parse_vec3(d.get("pos", null), Vector3(INF, 0.0, 0.0))
	if p.is_finite(): return p + Vector3(0.0, ROAD_DETAIL_LIFT_M, 0.0)
	var x: float = float(d.get("x", 0.0)); var z: float = float(d.get("z", 0.0))
	return Vector3(x, (float(d["y"]) if d.has("y") else _sample_ground_y(dem, x, z)) + ROAD_DETAIL_LIFT_M, z)

static func _parse_vec3(raw: Variant, fallback: Vector3) -> Vector3:
	if raw is Array and (raw as Array).size() >= 3:
		var a: Array = raw as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback

static func _parse_points_xz(raw: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array
			var pt: Vector2 = Vector2(float(a[0]), float(a[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(pt) > 0.0625: out.append(pt)
	return out

static func _tile_key(x: float, z: float) -> String:
	return "t%d_%d" % [int(floor(x / TILE_SIZE_M)), int(floor(z / TILE_SIZE_M))]

static func _get_st(chunks: Dictionary, key: String) -> SurfaceTool:
	if not chunks.has(key):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		chunks[key] = st
	return chunks[key] as SurfaceTool

static func _commit_chunks(chunks: Dictionary, mat: Material, mat_key: String, prefix: String, parent: Node3D, vis_range: float, stats: Dictionary) -> void:
	var keys: Array = chunks.keys(); keys.sort()
	for kv: Variant in keys:
		var tk: String = str(kv)
		_Mesher.commit_mesh_instance(chunks[tk] as SurfaceTool, mat, mat_key, "%s_%s" % [prefix, tk], parent, vis_range, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)

static func _sample_ground_y(dem: RefCounted, x: float, z: float) -> float:
	return float(dem.call("sample_ground_y", x, z)) if (dem != null and dem.has_method("sample_ground_y")) else 0.0
