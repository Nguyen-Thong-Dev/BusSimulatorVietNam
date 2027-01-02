extends RefCounted

# Engine-Enforced Realism Sanitizer for Real-World Map Engine v2 (v0.2.27 — ADR-0008 Rev 6.6).
# Provides universal DEM/terrace/lot-mesh ground-snapping (4-corner wide forests/Belt-2-3,
# <=12 deg slope tilt on wide shrubs/fences, river_reeds waterline, elevated deck guard),
# wall normal_scale <= 0.45 & skip-material vcol=false enforcement, triplanar granite &
# Rev 6.6 weathering/parallax auto-binding, and vn_foliage_mobile live wind (+0 DC, +0 VRAM).

const _ShaderBinder := preload("res://world/map/SectorShaderBinder.gd")

const SHADER_FOLIAGE_MOBILE: String = "res://shaders/vn_foliage_mobile.gdshader"; const MAT_FOLIAGE_PREFIX: String = "mat_vn_foliage_live_"
const SHADER_GRANITE_TRIPLANAR: String = "res://shaders/vn_granite_triplanar.gdshader"; const MAT_GRANITE_PREFIX: String = "mat_vn_granite_triplanar_"
const ARCH_NORMAL_SCALE_MAX: float = 0.45; const SPECIAL_NORMAL_SCALE_MAX: float = 0.65
const FOREST_CORNER_SINK_M: float = 0.35; const FOREST_SANITY_DROP_M: float = 24.0; const BELT23_SINK_M: float = 0.25
const TREE_SINGLE_SINK_M: float = 0.18; const TREE_WIDE_AABB_M: float = 5.5; const TREE_ROOT_RAD_M: float = 1.25
const SHRUB_SINK_M: float = 0.10; const GRASS_SINK_M: float = 0.06; const SLOPE_SHRUB_SINK_M: float = 0.12; const FENCE_SINK_M: float = 0.08
const POLE_LAMP_SIGN_SINK_M: float = 0.0; const ROADSIDE_PROP_SINK_M: float = 0.04
const ELEVATED_DECK_PAD_M: float = 1.2; const MAX_SLOPE_TILT_RAD: float = deg_to_rad(12.0)

const SNAP_EXCLUDE_KEYWORDS: PackedStringArray = [
	"hyacinth", "bridge_lamp", "bridge_camera", "median_lamp",
	"rooftop", "ac_unit", "highmast", "river_buoy",
	"gantry_qcvn", "overpass_gantry", "gateway_gantry",
	"bridge_entry_gantry", "border_gantry", "portal_gantry",
]
const SNAP_INCLUDE_CONTAINS: PackedStringArray = [
	"treeline", "palm", "wild_banana", "banana_clump", "river_reeds",
	"utility_pole", "lamp_single_curved", "lamp_y_arm", "street_lamp",
	"shop_signboard_cluster", "sign_speed", "sign_ped", "sign_urban", "qcvn_sign",
	"underbridge_clearance_sign", "gantry_ql1_ql51_sign", "gantry_lane_blue", "gantry_bon_nuoc_qcvn",
	"pass_convex_mirror", "pass_chevron", "pass_slope_sign",
	"billboard", "sidewalk_clutter", "sidewalk_awning", "sidewalk_cafe", "sidewalk_drink",
	"bus_stop_shelter", "utility_cabinet", "yard_guard_booth", "durian_fruit_stall",
	"granite_roadside_boulder", "roadwork_barrier", "orange_white_barrier",
	"traffic_light", "tree_planter_curb", "hv_lattice_pylon", "telecom_tower_lattice",
	"orchard_b40_fence", "corrugated_lot_fence", "aggregate_yard_fence",
	"port_quay_bollard_fender", "port_cargo_stack", "tower_crane",
	"belt2_neighborhood_block", "belt2_town_roofline",
	"belt3_", "midrise_cluster", "skyline_cluster", "kcn_vertical_silhouette",
]
const ELEVATED_DECK_ELIGIBLE_KW: PackedStringArray = [
	"utility_pole", "lamp_single_curved", "lamp_y_arm", "street_lamp",
	"traffic_light", "sign_speed", "sign_ped", "sign_urban", "qcvn_sign",
]
const BELT23_CLUSTER_KW: PackedStringArray = [
	"belt2_", "belt3_", "midrise_cluster", "skyline_cluster", "kcn_vertical_silhouette",
]
const SLOPE_TILT_PROP_KW: PackedStringArray = [
	"shrub_vn_highway_hedge", "shrub_vn_rubber_understory_strip", "shrub_vn_pass_verge_ferns_strip",
	"banana_clump", "wild_banana", "orchard_b40_fence", "corrugated_lot_fence", "aggregate_yard_fence",
]
const PROP_SINK_04_KW: PackedStringArray = [
	"hv_lattice_pylon", "telecom_tower", "utility_cabinet", "yard_guard_booth",
	"durian_fruit_stall", "granite_roadside_boulder", "tree_planter_curb",
	"roadwork_barrier", "orange_white_barrier", "port_quay_bollard", "sidewalk_",
]
const SPECIAL_NORMAL_KEYWORDS: PackedStringArray = ["riverbank_stone", "granite", "basalt", "bark", "bamboo", "pass_gabion"]


static func _dem_is_ready(dem: RefCounted) -> bool:
	if dem == null or not dem.has_method("sample_ground_y"): return false
	var prep: Variant = dem.get("_prepared_ok")
	return (bool(prep) or bool(dem.get("_has_dem"))) if typeof(prep) == TYPE_BOOL else true

static func _has_any_kw(k: String, kws: PackedStringArray) -> bool:
	for kw: String in kws:
		if k.contains(kw): return true
	return false


static func sample_lot_tri_y(lot_grid: Dictionary, px: float, pz: float, max_y: float = INF) -> float:
	var cell: Variant = lot_grid.get(Vector2i(int(floor(px / 16.0)), int(floor(pz / 16.0))), null)
	var best: float = -INF
	if not (cell is Array):
		return best
	for tv: Variant in (cell as Array):
		var t: Array = tv as Array
		var a: Vector3 = t[0] as Vector3; var b: Vector3 = t[1] as Vector3; var c: Vector3 = t[2] as Vector3
		var v0x: float = b.x - a.x; var v0z: float = b.z - a.z
		var v1x: float = c.x - a.x; var v1z: float = c.z - a.z
		var v2x: float = px - a.x; var v2z: float = pz - a.z
		var den: float = v0x * v1z - v1x * v0z
		if absf(den) < 1e-8:
			continue
		var u: float = (v2x * v1z - v1x * v2z) / den
		var v: float = (v0x * v2z - v2x * v0z) / den
		if u >= -1e-4 and v >= -1e-4 and u + v <= 1.0001:
			var ty: float = a.y + u * (b.y - a.y) + v * (c.y - a.y)
			if ty <= max_y:
				best = maxf(best, ty)
	return best


static func resolve_snapped_ground_y(
	x: float, z: float, dem: RefCounted, paved_lots: Array, fallback_y: float,
	rg: RefCounted = null, allow_elevated_deck: bool = true, lot_grid: Dictionary = {}
) -> float:
	var gy: float = fallback_y
	if _dem_is_ready(dem):
		var sampled: float = float(dem.call("sample_ground_y", x, z))
		if is_finite(sampled):
			gy = sampled
	var best_y: float = gy
	if not paved_lots.is_empty():
		var pt2: Vector2 = Vector2(x, z)
		var flat_y: float = -INF
		var has_slope_lot: bool = false
		for lv: Variant in paved_lots:
			if not (lv is Dictionary):
				continue
			var lr: Dictionary = lv as Dictionary
			if x < float(lr.get("min_x", INF)) or x > float(lr.get("max_x", -INF)):
				continue
			if z < float(lr.get("min_z", INF)) or z > float(lr.get("max_z", -INF)):
				continue
			var poly_v: Variant = lr.get("poly", null)
			if not (poly_v is PackedVector2Array) or not Geometry2D.is_point_in_polygon(pt2, poly_v as PackedVector2Array):
				continue
			if bool(lr.get("is_flat", false)):
				var top_y: float = float(lr.get("top_y", -INF))
				if is_finite(top_y) and top_y >= gy - 0.25:
					flat_y = maxf(flat_y, top_y)
			else:
				has_slope_lot = true
		if is_finite(flat_y):
			best_y = flat_y
		if has_slope_lot:
			best_y = maxf(best_y, gy + 0.085)
	if not lot_grid.is_empty():
		var my: float = sample_lot_tri_y(lot_grid, x, z, maxf(best_y, gy) + 0.55)
		if is_finite(my) and my >= best_y - 8.0:
			best_y = my
	if allow_elevated_deck:
		var use_rg: RefCounted = rg if rg != null else (dem.get("_road_graph") as RefCounted if (dem != null and dem.get("_road_graph") is RefCounted) else null)
		if use_rg != null and use_rg.has_method("query_nearest_drivable_surface"):
			var nq: Dictionary = use_rg.call("query_nearest_drivable_surface", Vector2(x, z)) as Dictionary
			if bool(nq.get("found", false)) and not bool(nq.get("bridge", false)):
				var dm: float = float(nq.get("dist_m", INF))
				var hw: float = float(nq.get("half_w", 0.0))
				var ry: float = float(nq.get("road_y", nq.get("y", INF)))
				if dm <= hw + ELEVATED_DECK_PAD_M and is_finite(ry) and ry > best_y + 0.55 and absf(fallback_y - ry) <= 0.65:
					return ry
	return best_y


static func is_ground_snapped_asset(atype: String) -> bool:
	var k: String = atype.strip_edges().to_lower()
	if k.is_empty() or _has_any_kw(k, SNAP_EXCLUDE_KEYWORDS):
		return false
	if k.begins_with("tree_") or k.begins_with("forest_") or k.begins_with("shrub_") or k.begins_with("grass_"):
		return true
	return _has_any_kw(k, SNAP_INCLUDE_CONTAINS)


static func is_wide_forest_cluster(atype: String) -> bool:
	var k: String = atype.strip_edges().to_lower()
	return k.begins_with("forest_") or k.contains("treeline")


static func _is_elevated_deck_eligible(k: String) -> bool:
	return _has_any_kw(k, ELEVATED_DECK_ELIGIBLE_KW)


static func _sample_4corner_min_y(
	xf: Transform3D, maabb: AABB, rg: RefCounted, dem: RefCounted, paved_lots: Array, lot_grid: Dictionary
) -> Vector2:
	var cy: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
	var min_y: float = cy
	var cx: float = maabb.position.x + maabb.size.x * 0.5; var cz: float = maabb.position.z + maabb.size.z * 0.5
	var hx: float = maabb.size.x * 0.5 * 0.95; var hz: float = maabb.size.z * 0.5 * 0.95
	for pt: Vector3 in [
		Vector3(cx - hx, 0.0, cz - hz), Vector3(cx + hx, 0.0, cz - hz),
		Vector3(cx - hx, 0.0, cz + hz), Vector3(cx + hx, 0.0, cz + hz),
		Vector3(cx - hx, 0.0, cz), Vector3(cx + hx, 0.0, cz),
		Vector3(cx, 0.0, cz - hz), Vector3(cx, 0.0, cz + hz),
	]:
		var wp: Vector3 = xf.basis * pt + xf.origin
		min_y = minf(min_y, resolve_snapped_ground_y(wp.x, wp.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid))
	return Vector2(cy, min_y)


static func _snap_slope_tilt_prop(
	k: String, xf: Transform3D, maabb: AABB, rg: RefCounted, dem: RefCounted, paved_lots: Array, lot_grid: Dictionary
) -> Transform3D:
	var cx: float = maabb.position.x + maabb.size.x * 0.5
	var cz: float = maabb.position.z + maabb.size.z * 0.5
	var hx: float = maxf(0.25, maabb.size.x * 0.5 * 0.85)
	var hz: float = maxf(0.25, maabb.size.z * 0.5 * 0.85)
	var yc: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
	var p00: Vector3 = xf.basis * Vector3(cx - hx, 0.0, cz - hz) + xf.origin
	var p10: Vector3 = xf.basis * Vector3(cx + hx, 0.0, cz - hz) + xf.origin
	var p01: Vector3 = xf.basis * Vector3(cx - hx, 0.0, cz + hz) + xf.origin
	var p11: Vector3 = xf.basis * Vector3(cx + hx, 0.0, cz + hz) + xf.origin
	var y00: float = resolve_snapped_ground_y(p00.x, p00.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
	var y10: float = resolve_snapped_ground_y(p10.x, p10.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
	var y01: float = resolve_snapped_ground_y(p01.x, p01.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
	var y11: float = resolve_snapped_ground_y(p11.x, p11.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
	var min_y: float = minf(yc, minf(minf(y00, y10), minf(y01, y11)))
	var max_y: float = maxf(yc, maxf(maxf(y00, y10), maxf(y01, y11)))
	if max_y - min_y > 0.12:
		var span_x: float = maxf(0.5, 2.0 * hx * xf.basis.x.length())
		var span_z: float = maxf(0.5, 2.0 * hz * xf.basis.z.length())
		var roll_z: float = clampf(atan2(0.5 * (y10 + y11) - 0.5 * (y00 + y01), span_x), -MAX_SLOPE_TILT_RAD, MAX_SLOPE_TILT_RAD)
		var pitch_x: float = clampf(atan2(0.5 * (y00 + y10) - 0.5 * (y01 + y11), span_z), -MAX_SLOPE_TILT_RAD, MAX_SLOPE_TILT_RAD)
		xf.basis = (xf.basis.orthonormalized() * Basis.from_euler(Vector3(pitch_x, 0.0, roll_z))).scaled_local(xf.basis.get_scale())
	var seat_y: float = yc
	var by_l: float = maxf(0.0, maabb.position.y)
	for pair: Array in [
		[Vector3(cx - hx, by_l, cz - hz), y00], [Vector3(cx + hx, by_l, cz - hz), y10],
		[Vector3(cx - hx, by_l, cz + hz), y01], [Vector3(cx + hx, by_l, cz + hz), y11],
	]:
		var lc: Vector3 = pair[0] as Vector3; var wc: Vector3 = xf.basis * lc + xf.origin
		var yp: float = minf(float(pair[1]), resolve_snapped_ground_y(wc.x, wc.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid))
		seat_y = minf(seat_y, yp - (xf.basis * lc).y)
	xf.origin.y = seat_y - (FENCE_SINK_M if k.contains("fence") else SLOPE_SHRUB_SINK_M)
	return xf


static func snap_instance_transform(
	atype: String, item_d: Dictionary, xf: Transform3D, maabb: AABB,
	rg: RefCounted, dem: RefCounted, paved_lots: Array, lot_grid: Dictionary = {}
) -> Transform3D:
	if not _dem_is_ready(dem) or bool(item_d.get("no_ground_snap", false)) or not is_ground_snapped_asset(atype):
		return xf
	var k: String = atype.strip_edges().to_lower()
	if rg != null and rg.has_method("query_nearest_drivable_surface"):
		var nq: Dictionary = rg.call("query_nearest_drivable_surface", Vector2(xf.origin.x, xf.origin.z)) as Dictionary
		if bool(nq.get("found", false)):
			var dm: float = float(nq.get("dist_m", INF))
			var hw: float = float(nq.get("half_w", 0.0))
			var ry_b: float = float(nq.get("road_y", nq.get("y", xf.origin.y)))
			if bool(nq.get("bridge", false)) and dm <= hw + ELEVATED_DECK_PAD_M and absf(xf.origin.y - ry_b) <= 0.65 and not k.contains("river_reeds"):
				return xf
			if dm <= 2.6 and (k.begins_with("shrub_") or k.contains("lamp")):
				return xf
	if k.contains("river_reeds"):
		var gy_r: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
		if is_finite(gy_r):
			var wy: float = float(dem.call("get_water_y_at", xf.origin.x, xf.origin.z)) if dem.has_method("get_water_y_at") else (float(dem.call("get_water_y_m")) if dem.has_method("get_water_y_m") else 1.8)
			if absf(gy_r - wy) <= 0.85: xf.origin.y = minf(gy_r, wy + 0.15) - 0.10
			elif gy_r > wy + 0.85: xf.origin.y = gy_r - 0.15
			else: xf.origin.y = wy - 0.15
		return xf
	if is_wide_forest_cluster(k):
		var cmy: Vector2 = _sample_4corner_min_y(xf, maabb, rg, dem, paved_lots, lot_grid)
		xf.origin.y = (maxf(cmy.y, cmy.x - FOREST_SANITY_DROP_M) if is_finite(cmy.y) else cmy.x) - FOREST_CORNER_SINK_M
	elif _has_any_kw(k, BELT23_CLUSTER_KW) or k.contains("hv_lattice_pylon") or k.contains("telecom_tower_lattice"):
		var cmy_b: Vector2 = _sample_4corner_min_y(xf, maabb, rg, dem, paved_lots, lot_grid)
		if k.contains("telecom_tower") and absf(xf.origin.y - cmy_b.x) > 4.5: return xf
		xf.origin.y = cmy_b.y - (0.14 if (k.contains("pylon") or k.contains("tower")) else BELT23_SINK_M)
	elif _has_any_kw(k, SLOPE_TILT_PROP_KW):
		return _snap_slope_tilt_prop(k, xf, maabb, rg, dem, paved_lots, lot_grid)
	elif k.begins_with("shrub_") or k.begins_with("grass_"):
		var cmy_s: Vector2 = _sample_4corner_min_y(xf, maabb, rg, dem, paved_lots, lot_grid)
		var sk: float = 0.14 if (cmy_s.x - cmy_s.y > 0.12) else (SHRUB_SINK_M if k.begins_with("shrub_") else GRASS_SINK_M)
		xf.origin.y = cmy_s.y - sk
	elif k.begins_with("tree_") or k.contains("palm"):
		var gy_t: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg, false, lot_grid)
		if maxf(maabb.size.x * xf.basis.x.length(), maabb.size.z * xf.basis.z.length()) >= TREE_WIDE_AABB_M:
			for off: Vector2 in [Vector2(TREE_ROOT_RAD_M, 0.0), Vector2(-TREE_ROOT_RAD_M, 0.0), Vector2(0.0, TREE_ROOT_RAD_M), Vector2(0.0, -TREE_ROOT_RAD_M)]:
				gy_t = minf(gy_t, resolve_snapped_ground_y(xf.origin.x + off.x, xf.origin.z + off.y, dem, paved_lots, xf.origin.y, rg, false, lot_grid))
		xf.origin.y = gy_t - TREE_SINGLE_SINK_M
	else:
		var gy: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg, _is_elevated_deck_eligible(k), lot_grid)
		if k.contains("telecom_tower") and absf(xf.origin.y - gy) > 4.5:
			return xf
		var sink: float = SHRUB_SINK_M if k.begins_with("shrub_") else (GRASS_SINK_M if k.begins_with("grass_") else (ROADSIDE_PROP_SINK_M if _has_any_kw(k, PROP_SINK_04_KW) else POLE_LAMP_SIGN_SINK_M))
		xf.origin.y = gy - sink
	return xf


static func _resolve_normal_cap(std: StandardMaterial3D, atype: String, sname: String) -> float:
	var nrm_p: String = std.normal_texture.resource_path if std.normal_texture != null else ""
	var alb_p: String = std.albedo_texture.resource_path if std.albedo_texture != null else ""
	var probe: String = (atype + " " + sname + " " + std.resource_name + " " + alb_p + " " + nrm_p).to_lower()
	for kw: String in SPECIAL_NORMAL_KEYWORDS:
		if probe.contains(kw):
			return SPECIAL_NORMAL_SCALE_MAX
	return ARCH_NORMAL_SCALE_MAX


static func is_granite_triplanar_material(sm: Material, _atype: String = "", sname: String = "") -> bool:
	if not (sm is StandardMaterial3D):
		return false
	var std: StandardMaterial3D = sm as StandardMaterial3D
	if std.albedo_texture == null or std.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
		return false
	var tex_p: String = std.albedo_texture.resource_path.to_lower()
	if not tex_p.is_empty():
		return tex_p.contains("granite") or tex_p.contains("basalt")
	var nm: String = (std.resource_name + " " + sname).to_lower()
	return nm.contains("granite") or nm.contains("basalt")


static func build_granite_triplanar_material(src: StandardMaterial3D, sname: String = "") -> ShaderMaterial:
	if src == null or src.albedo_texture == null or not ResourceLoader.exists(SHADER_GRANITE_TRIPLANAR):
		return null
	var sh_res: Resource = ResourceLoader.load(SHADER_GRANITE_TRIPLANAR)
	if not (sh_res is Shader):
		return null
	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = sh_res as Shader
	var tag: String = src.resource_name if not src.resource_name.is_empty() else sname
	mat.resource_name = MAT_GRANITE_PREFIX + tag
	mat.set_shader_parameter("albedo_tex", src.albedo_texture)
	if src.normal_texture != null:
		mat.set_shader_parameter("normal_tex", src.normal_texture)
		mat.set_shader_parameter("normal_scale", clampf(src.normal_scale, 0.0, SPECIAL_NORMAL_SCALE_MAX))
	else:
		mat.set_shader_parameter("normal_scale", 0.0)
	mat.set_shader_parameter("albedo_tint", src.albedo_color)
	mat.set_shader_parameter("roughness_val", clampf(src.roughness, 0.78, 0.95))
	var is_park_stele: bool = (src.resource_name + " " + sname).to_lower().contains("park_granite")
	mat.set_shader_parameter("triplanar_scale", 0.24 if is_park_stele else 0.135)
	return mat


static func _sanitize_single_material(
	sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool,
	skip_checker: Callable, mat_cache: Dictionary
) -> Material:
	if not is_fol and not is_veh and is_granite_triplanar_material(sm, atype, sname):
		var gm: ShaderMaterial = build_granite_triplanar_material(sm as StandardMaterial3D, sname)
		if gm != null:
			return gm
	if not is_fol and not is_veh:
		var pm: ShaderMaterial = _ShaderBinder.try_build_parallax_material(sm, atype, sname, is_fol, is_veh, mat_cache)
		if pm != null:
			return pm
		var am: ShaderMaterial = _ShaderBinder.try_build_arch_weathered_material(sm, atype, sname, is_fol, is_veh, skip_checker, mat_cache)
		if am != null:
			return am
	if not (sm is BaseMaterial3D):
		return null
	var bm: BaseMaterial3D = sm as BaseMaterial3D
	var need_clamp: bool = false
	var max_ns: float = ARCH_NORMAL_SCALE_MAX
	if not is_fol and not is_veh and bm is StandardMaterial3D:
		var std: StandardMaterial3D = bm as StandardMaterial3D
		if std.normal_enabled or std.normal_texture != null or std.detail_enabled:
			max_ns = _resolve_normal_cap(std, atype, sname)
			if absf(std.normal_scale) > max_ns + 1e-5:
				need_clamp = true
	var need_clear_vc: bool = skip_checker.is_valid() and bm.vertex_color_use_as_albedo and bool(skip_checker.call(bm, sname))
	if not need_clamp and not need_clear_vc:
		return null
	var dup: BaseMaterial3D = bm.duplicate() as BaseMaterial3D
	if dup == null:
		return null
	if need_clamp and dup is StandardMaterial3D:
		(dup as StandardMaterial3D).normal_scale = clampf((dup as StandardMaterial3D).normal_scale, -max_ns, max_ns)
	if need_clear_vc:
		dup.vertex_color_use_as_albedo = false
	return dup


static func sanitize_mesh_materials(
	mesh: Mesh, atype: String, is_fol: bool, is_veh: bool,
	skip_checker: Callable = Callable(), mat_cache: Dictionary = {}
) -> void:
	if mesh == null:
		return
	for si: int in range(mesh.get_surface_count()):
		var sname: String = (mesh as ArrayMesh).surface_get_name(si) if mesh is ArrayMesh else ""
		var rep: Material = _sanitize_single_material(
			mesh.surface_get_material(si), atype, sname, is_fol, is_veh, skip_checker, mat_cache
		)
		if rep != null:
			mesh.surface_set_material(si, rep)


static func sanitize_architecture_materials(
	mesh: Mesh, atype: String, skip_checker: Callable = Callable(), mat_cache: Dictionary = {}
) -> void:
	sanitize_mesh_materials(mesh, atype, false, false, skip_checker, mat_cache)


static func _mesh_needs_sanitize(
	mesh: Mesh, atype: String, is_fol: bool, is_veh: bool, skip_checker: Callable
) -> bool:
	for si: int in range(mesh.get_surface_count()):
		var sm: Material = mesh.surface_get_material(si)
		var sname: String = (mesh as ArrayMesh).surface_get_name(si) if mesh is ArrayMesh else ""
		if not is_fol and not is_veh and is_granite_triplanar_material(sm, atype, sname):
			return true
		if not is_fol and not is_veh and _ShaderBinder.can_upgrade_material(sm, atype, sname, is_fol, is_veh):
			return true
		if not (sm is BaseMaterial3D):
			continue
		var bm: BaseMaterial3D = sm as BaseMaterial3D
		if not is_fol and not is_veh and bm is StandardMaterial3D:
			var std: StandardMaterial3D = bm as StandardMaterial3D
			if (std.normal_enabled or std.normal_texture != null or std.detail_enabled) and absf(std.normal_scale) > _resolve_normal_cap(std, atype, sname) + 1e-5:
				return true
		if skip_checker.is_valid() and bm.vertex_color_use_as_albedo and bool(skip_checker.call(bm, sname)):
			return true
	return false


static func sanitize_hero_node(
	node: Node, kind: String, is_fol: bool, is_veh: bool,
	skip_checker: Callable = Callable(), mat_cache: Dictionary = {}
) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			if _mesh_needs_sanitize(mi.mesh, kind, is_fol, is_veh, skip_checker):
				var dm: Mesh = mi.mesh.duplicate() as Mesh
				if dm != null:
					sanitize_mesh_materials(dm, kind, is_fol, is_veh, skip_checker, mat_cache)
					mi.mesh = dm
			for si: int in range(mi.mesh.get_surface_count()):
				var om: Material = mi.get_surface_override_material(si)
				if om != null:
					var sn: String = (mi.mesh as ArrayMesh).surface_get_name(si) if mi.mesh is ArrayMesh else ""
					var rep: Material = _sanitize_single_material(om, kind, sn, is_fol, is_veh, skip_checker, mat_cache)
					if rep != null:
						mi.set_surface_override_material(si, rep)
	for ch: Node in node.get_children():
		sanitize_hero_node(ch, kind, is_fol, is_veh, skip_checker, mat_cache)


static func bind_foliage_shader(
	mesh: Mesh, wind_strength: float = 0.65, height_start: float = 0.35, height_scale: float = 6.0
) -> int:
	if mesh == null or not ResourceLoader.exists(SHADER_FOLIAGE_MOBILE):
		return 0
	var sh_res: Resource = ResourceLoader.load(SHADER_FOLIAGE_MOBILE)
	if not (sh_res is Shader):
		return 0
	var sh: Shader = sh_res as Shader
	var bound: int = 0
	for si: int in range(mesh.get_surface_count()):
		var sm: Material = mesh.surface_get_material(si)
		if not (sm is BaseMaterial3D):
			continue
		var src: BaseMaterial3D = sm as BaseMaterial3D
		if src.transparency != BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR or src.albedo_texture == null:
			continue
		var mat: ShaderMaterial = ShaderMaterial.new()
		mat.shader = sh
		mat.resource_name = MAT_FOLIAGE_PREFIX + ("%d" % [absi(src.albedo_texture.resource_path.hash())])
		mat.set_shader_parameter("albedo_tex", src.albedo_texture)
		mat.set_shader_parameter("albedo_tint", src.albedo_color)
		mat.set_shader_parameter("alpha_scissor_threshold", minf(src.alpha_scissor_threshold, 0.28))
		mat.set_shader_parameter("roughness_val", clampf(maxf(src.roughness, 0.80), 0.72, 0.94))
		mat.set_shader_parameter("backlight_strength", 0.16)
		mat.set_shader_parameter("hemisphere_up_blend", 0.28)
		mat.set_shader_parameter("height_ao_strength", 0.46 if height_scale >= 3.0 else 0.30)
		mat.set_shader_parameter("height_ao_height", clampf(height_scale * 0.85, 1.0, 6.0))
		mat.set_shader_parameter("wind_strength", wind_strength)
		mat.set_shader_parameter("wind_speed", 1.45)
		mat.set_shader_parameter("wind_height_start", height_start)
		mat.set_shader_parameter("wind_height_scale", height_scale)
		mesh.surface_set_material(si, mat)
		bound += 1
	return bound


static func resolve_wind_strength(graphics_quality: String) -> float:
	var q: String = graphics_quality.strip_edges().to_lower()
	return 0.0 if q == "low" else (1.0 if q == "high" else 0.65)


static func apply_foliage_wind_to_tree(node: Node, graphics_quality: String) -> void:
	if node != null and is_instance_valid(node):
		_apply_wind_recursive(node, resolve_wind_strength(graphics_quality))


static func _apply_wind_recursive(node: Node, ws: float) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override is ShaderMaterial and mi.material_override.resource_name.begins_with(MAT_FOLIAGE_PREFIX):
			(mi.material_override as ShaderMaterial).set_shader_parameter("wind_strength", ws)
		if mi.mesh != null:
			for si: int in range(mi.mesh.get_surface_count()):
				var sm: Material = mi.mesh.surface_get_material(si)
				if sm is ShaderMaterial and sm.resource_name.begins_with(MAT_FOLIAGE_PREFIX):
					(sm as ShaderMaterial).set_shader_parameter("wind_strength", ws)
				var om: Material = mi.get_surface_override_material(si)
				if om is ShaderMaterial and om.resource_name.begins_with(MAT_FOLIAGE_PREFIX):
					(om as ShaderMaterial).set_shader_parameter("wind_strength", ws)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.material_override is ShaderMaterial and mmi.material_override.resource_name.begins_with(MAT_FOLIAGE_PREFIX):
			(mmi.material_override as ShaderMaterial).set_shader_parameter("wind_strength", ws)
		if mmi.multimesh != null and mmi.multimesh.mesh != null:
			var mesh: Mesh = mmi.multimesh.mesh
			for si: int in range(mesh.get_surface_count()):
				var sm: Material = mesh.surface_get_material(si)
				if sm is ShaderMaterial and sm.resource_name.begins_with(MAT_FOLIAGE_PREFIX):
					(sm as ShaderMaterial).set_shader_parameter("wind_strength", ws)
	for ch: Node in node.get_children():
		_apply_wind_recursive(ch, ws)
