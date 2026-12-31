extends RefCounted

# Tiered Night Streetlamp Budget & Batched Unlit Additive Warm Road Glow Pools (v0.2.5).
# - Centralizes quality-tiered dynamic OmniLight3D caps (Low 1/20m, Medium 2/22m, High 3/24m).
# - Emits slope-conforming unlit-additive quads (road 11.0x13.6 m, bridge 8.4x12.4 m, fallback 13.0 m) lifted +0.045 m
#   under "LampRoadGlowPools" (200 m tiles, VISUAL_LAYER_WORLD_DETAIL, VIS 280 m, 0 shadow).
# - Toggled hidden by day (night_factor <= 0.22) for strictly 0 daytime Draw Calls.

const _GC := preload("res://core/GameConstants.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")

const LAMP_POOL_SIZE_M: float = 13.0
const LAMP_POOL_BRIDGE_HALF_W_M: float = 4.2
const LAMP_POOL_BRIDGE_HALF_L_M: float = 6.2
const LAMP_POOL_BRIDGE_EDGE_MARGIN_M: float = 0.85
const LAMP_POOL_ROAD_HALF_W_M: float = 5.5
const LAMP_POOL_ROAD_HALF_L_M: float = 6.8
const LAMP_POOL_LIFT_M: float = 0.045
const LAMP_POOL_TILE_M: float = 200.0
const LAMP_POOL_VIS_RANGE_M: float = 280.0
const LAMP_POOL_NIGHT_THRESHOLD: float = 0.22
const LAMP_DEDUPE_DIST_SQ: float = 2.25
const META_LAMP_GLOW_POOL: StringName = &"bsvn_lamp_glow_pool"


static func resolve_lamp_budget(graphics_quality: String) -> Dictionary:
	match graphics_quality.strip_edges().to_lower():
		"low":
			return {"max_lights": _GC.MAX_POOLED_LAMPS_LOW, "range": 20.0, "max_dist": 95.0}
		"medium":
			return {"max_lights": _GC.MAX_POOLED_LAMPS_MEDIUM, "range": 22.0, "max_dist": 115.0}
		_:
			return {"max_lights": _GC.MAX_POOLED_LAMPS_HIGH, "range": 24.0, "max_dist": 135.0}


static func build_sector_lamp_pools(
	sector_root: Node3D,
	lamps: PackedVector3Array,
	road_graph: RefCounted,
	dem_mesher: RefCounted,
	road_mats: _Mats,
	stats: Dictionary
) -> void:
	if sector_root == null or lamps.is_empty() or road_mats == null or road_mats.mat_lamp_road_glow == null:
		return
	var tiles: Dictionary = {}
	var placed_xz: PackedVector2Array = PackedVector2Array()
	var pool_cnt: int = 0
	for lp: Vector3 in lamps:
		if not lp.is_finite() or _is_duplicate_xz(placed_xz, lp.x, lp.z):
			continue
		var surf: Dictionary = _sample_sector_lamp_surface(lp, road_graph, dem_mesher)
		var gpos: Vector3 = surf["pos"] as Vector3
		var nrm: Vector3 = surf["normal"] as Vector3
		placed_xz.append(Vector2(gpos.x, gpos.z))
		var tk: String = "t%d_%d" % [int(floor(gpos.x / LAMP_POOL_TILE_M)), int(floor(gpos.z / LAMP_POOL_TILE_M))]
		_emit_glow_quad(
			_get_tile_st(tiles, tk), gpos, nrm,
			surf["right"] as Vector3, surf["forward"] as Vector3,
			float(surf["half_w"]), float(surf["half_l"])
		)
		pool_cnt += 1
	_commit_pool_tiles(sector_root, tiles, road_mats, stats, pool_cnt)


static func build_route_lamp_pools(
	world_root: Node3D,
	lamps: PackedVector3Array,
	spline: RefCounted,
	road_mats: _Mats,
	stats: Dictionary
) -> void:
	if world_root == null or lamps.is_empty() or road_mats == null or road_mats.mat_lamp_road_glow == null:
		return
	var tiles: Dictionary = {}
	var placed_xz: PackedVector2Array = PackedVector2Array()
	var pool_cnt: int = 0
	for lp: Vector3 in lamps:
		if not lp.is_finite() or _is_duplicate_xz(placed_xz, lp.x, lp.z):
			continue
		var gpos: Vector3 = Vector3(lp.x, 0.0, lp.z)
		var nrm: Vector3 = Vector3.UP
		var right_v: Vector3 = Vector3.RIGHT
		var fwd_v: Vector3 = Vector3.FORWARD
		var q_hw: float = LAMP_POOL_ROAD_HALF_W_M
		var q_hl: float = LAMP_POOL_ROAD_HALF_L_M
		if spline != null and spline.has_method("get_nearest_route_progress") and spline.has_method("get_spline_sample_at_s"):
			var prog: Dictionary = spline.call("get_nearest_route_progress", lp) as Dictionary
			var s_m: float = float(prog.get("s_m", 0.0))
			var smp: Dictionary = spline.call("get_spline_sample_at_s", s_m) as Dictionary
			var rw: float = float(smp.get("width_m", 12.0))
			var hw: float = rw * 0.5
			q_hw = minf(LAMP_POOL_ROAD_HALF_W_M, maxf(2.6, hw - 0.8))
			var max_lat: float = maxf(0.0, hw - 0.5 - q_hw)
			var raw_lat: float = float(prog.get("lateral_m", 0.0))
			var lat: float = clampf(raw_lat, -max_lat, max_lat)
			var up_v: Vector3 = smp.get("up", Vector3.UP) as Vector3
			nrm = up_v.normalized() if up_v.length_squared() > 0.01 else Vector3.UP
			right_v = smp.get("right", Vector3.RIGHT) as Vector3
			fwd_v = smp.get("forward", Vector3.FORWARD) as Vector3
			var base_p: Vector3 = (smp.get("pos", Vector3.ZERO) as Vector3) + right_v * lat
			var pert: float = float(spline.call("eval_surface_perturbation", s_m, lat, rw)) if spline.has_method("eval_surface_perturbation") else 0.0
			gpos = base_p + nrm * pert
		placed_xz.append(Vector2(gpos.x, gpos.z))
		var tk: String = "t%d_%d" % [int(floor(gpos.x / LAMP_POOL_TILE_M)), int(floor(gpos.z / LAMP_POOL_TILE_M))]
		_emit_glow_quad(_get_tile_st(tiles, tk), gpos, nrm, right_v, fwd_v, q_hw, q_hl)
		pool_cnt += 1
	_commit_pool_tiles(world_root, tiles, road_mats, stats, pool_cnt)


static func set_lamp_pools_visible(root: Node, is_visible: bool) -> void:
	if root == null or not is_instance_valid(root):
		return
	if root is Node3D and (root.name == "LampRoadGlowPools" or bool(root.get_meta(META_LAMP_GLOW_POOL, false))):
		(root as Node3D).visible = is_visible
	for ch: Node in root.get_children():
		set_lamp_pools_visible(ch, is_visible)


static func _sample_sector_lamp_surface(lp: Vector3, road_graph: RefCounted, dem_mesher: RefCounted) -> Dictionary:
	var best_pos: Vector3 = Vector3(lp.x, lp.y - 7.5, lp.z)
	var best_nrm: Vector3 = Vector3.UP
	var best_right: Vector3 = Vector3.RIGHT
	var best_fwd: Vector3 = Vector3.FORWARD
	var best_hw: float = LAMP_POOL_SIZE_M * 0.5
	var best_hl: float = LAMP_POOL_SIZE_M * 0.5
	var matched_road: bool = false
	if road_graph != null and road_graph.has_method("get_nearest_route_progress") and road_graph.has_method("get_spline_sample_at_s"):
		var prog: Dictionary = road_graph.call("get_nearest_route_progress", lp) as Dictionary
		var s_m: float = float(prog.get("s_m", 0.0))
		var lat: float = float(prog.get("lateral_m", INF))
		var smp: Dictionary = road_graph.call("get_spline_sample_at_s", s_m) as Dictionary
		var rw: float = float(smp.get("width_m", 16.0))
		var hw: float = rw * 0.5
		if absf(lat) <= hw + 8.0:
			var r_vec: Vector3 = (smp.get("right", Vector3.RIGHT) as Vector3)
			var f_vec: Vector3 = (smp.get("forward", Vector3.FORWARD) as Vector3)
			var up_v: Vector3 = (smp.get("up", Vector3.UP) as Vector3)
			var center_p: Vector3 = smp.get("pos", Vector3.ZERO) as Vector3
			var rpos: Vector3 = center_p + r_vec * lat
			var dy: float = lp.y - rpos.y
			if dy >= 3.0 and dy <= 15.0:
				var is_bridge: bool = bool(smp.get("is_on_bridge", false))
				var clamped_lat: float = lat
				if is_bridge:
					# BUG-V025-P1-01: keep bridge lamp glow quads strictly inside parapet rails (0 m river overhang).
					var clear_hw: float = maxf(2.4, hw - LAMP_POOL_BRIDGE_EDGE_MARGIN_M)
					best_hw = minf(LAMP_POOL_BRIDGE_HALF_W_M, clear_hw * 0.52)
					best_hl = LAMP_POOL_BRIDGE_HALF_L_M
					var max_lat: float = maxf(0.0, clear_hw - best_hw)
					clamped_lat = clampf(lat, -max_lat, max_lat)
				else:
					best_hw = minf(LAMP_POOL_ROAD_HALF_W_M, maxf(3.0, hw * 0.65))
					best_hl = LAMP_POOL_ROAD_HALF_L_M
					if absf(lat) > hw - 3.0:
						var pulled: float = maxf(0.0, minf(absf(lat) - 2.4, hw - 1.6))
						clamped_lat = signf(lat) * pulled
				best_pos = center_p + r_vec * clamped_lat
				best_nrm = up_v.normalized() if up_v.length_squared() > 0.01 else Vector3.UP
				best_right = r_vec.normalized() if r_vec.length_squared() > 0.01 else Vector3.RIGHT
				best_fwd = f_vec.normalized() if f_vec.length_squared() > 0.01 else Vector3.FORWARD
				matched_road = true
	if not matched_road and road_graph != null and road_graph.has_method("query_nearest_drivable_surface"):
		var ns: Dictionary = road_graph.call("query_nearest_drivable_surface", Vector2(lp.x, lp.z)) as Dictionary
		if bool(ns.get("found", false)):
			var dm: float = float(ns.get("dist_m", INF))
			var hw: float = float(ns.get("half_w", 4.0))
			var ry: float = float(ns.get("road_y", lp.y - 7.5))
			var dy: float = lp.y - ry
			if dm <= hw + 8.0 and dy >= 3.0 and dy <= 15.0:
				var px: float = lp.x
				var pz: float = lp.z
				if bool(ns.get("bridge", false)):
					var clear_hw: float = maxf(2.0, hw - LAMP_POOL_BRIDGE_EDGE_MARGIN_M)
					best_hw = minf(LAMP_POOL_BRIDGE_HALF_W_M, clear_hw * 0.55)
					best_hl = minf(LAMP_POOL_BRIDGE_HALF_L_M, clear_hw * 0.85)
					var cxz: Vector2 = ns.get("center_xz", Vector2(lp.x, lp.z)) as Vector2
					var off: Vector2 = Vector2(lp.x, lp.z) - cxz
					var max_d: float = maxf(0.0, clear_hw - best_hw)
					if off.length() > max_d and off.length_squared() > 1e-6:
						var clamped_xz: Vector2 = cxz + off.normalized() * max_d
						px = clamped_xz.x; pz = clamped_xz.y
				best_pos = Vector3(px, ry, pz)
				best_nrm = Vector3.UP
				matched_road = true
	if not matched_road and dem_mesher != null and dem_mesher.has_method("sample_ground_y"):
		var gy: float = float(dem_mesher.call("sample_ground_y", lp.x, lp.z))
		if is_finite(gy):
			best_pos = Vector3(lp.x, gy, lp.z)
			best_nrm = Vector3.UP
	return {"pos": best_pos, "normal": best_nrm, "right": best_right, "forward": best_fwd, "half_w": best_hw, "half_l": best_hl}


static func _emit_glow_quad(
	st: SurfaceTool,
	gpos: Vector3,
	normal: Vector3,
	right_hint: Vector3 = Vector3.RIGHT,
	fwd_hint: Vector3 = Vector3.FORWARD,
	half_w: float = LAMP_POOL_SIZE_M * 0.5,
	half_l: float = LAMP_POOL_SIZE_M * 0.5
) -> void:
	var n: Vector3 = normal.normalized() if normal.length_squared() > 0.01 else Vector3.UP
	var f_proj: Vector3 = fwd_hint - n * fwd_hint.dot(n)
	if f_proj.length_squared() <= 1e-4:
		var ref_fwd: Vector3 = Vector3.FORWARD if absf(n.dot(Vector3.FORWARD)) < 0.95 else Vector3.RIGHT
		f_proj = ref_fwd - n * ref_fwd.dot(n)
	f_proj = f_proj.normalized()
	var r_proj: Vector3 = right_hint - n * right_hint.dot(n)
	if r_proj.length_squared() <= 1e-4 or absf(r_proj.normalized().dot(f_proj)) > 0.95:
		r_proj = f_proj.cross(n)
	var ax: Vector3 = r_proj.normalized() * maxf(half_w, 1.5)
	var az: Vector3 = f_proj * maxf(half_l, 1.5)
	var c: Vector3 = gpos + n * LAMP_POOL_LIFT_M
	var v0: Vector3 = c - ax - az
	var v1: Vector3 = c + ax - az
	var v2: Vector3 = c + ax + az
	var v3: Vector3 = c - ax + az
	_Mesher.add_quad_oriented(
		st, v0, v1, v2, v3,
		Vector2(0.0, 0.0), Vector2(1.0, 0.0), Vector2(1.0, 1.0), Vector2(0.0, 1.0),
		Color.WHITE, Color.WHITE, Color.WHITE, Color.WHITE, n
	)


static func _commit_pool_tiles(
	parent: Node3D,
	tiles: Dictionary,
	road_mats: _Mats,
	stats: Dictionary,
	pool_cnt: int
) -> void:
	if tiles.is_empty():
		return
	var pools_root: Node3D = Node3D.new()
	pools_root.name = "LampRoadGlowPools"
	pools_root.set_meta(META_LAMP_GLOW_POOL, true)
	var init_vis: bool = road_mats.night_factor > LAMP_POOL_NIGHT_THRESHOLD
	pools_root.visible = init_vis
	parent.add_child(pools_root)
	var tkeys: Array = tiles.keys()
	tkeys.sort()
	var tile_cnt: int = 0
	for tk_v: Variant in tkeys:
		var tk: String = str(tk_v)
		var mi: MeshInstance3D = _Mesher.commit_mesh_instance(
			tiles[tk] as SurfaceTool,
			road_mats.mat_lamp_road_glow,
			"lamp_road_glow",
			"LampRoadGlow_%s" % tk,
			pools_root,
			LAMP_POOL_VIS_RANGE_M,
			GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,
			false,
			stats
		)
		if mi != null:
			mi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
			mi.set_meta(META_LAMP_GLOW_POOL, true)
			mi.visible = init_vis
			tile_cnt += 1
	stats["lamp_glow_pools"] = int(stats.get("lamp_glow_pools", 0)) + pool_cnt
	stats["lamp_glow_tiles"] = int(stats.get("lamp_glow_tiles", 0)) + tile_cnt


static func _get_tile_st(tiles: Dictionary, key: String) -> SurfaceTool:
	if not tiles.has(key):
		var st: SurfaceTool = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		tiles[key] = st
	return tiles[key] as SurfaceTool


static func _is_duplicate_xz(placed: PackedVector2Array, x: float, z: float) -> bool:
	var p: Vector2 = Vector2(x, z)
	for q: Vector2 in placed:
		if p.distance_squared_to(q) < LAMP_DEDUPE_DIST_SQ:
			return true
	return false
