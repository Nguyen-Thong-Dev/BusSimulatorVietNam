extends RefCounted

# Engine-Enforced Realism Sanitizer for Real-World Map Engine v2 (v0.2.23 — ADR-0008 Rev 6.6).
# Provides universal DEM/terrace ground-snapping (incl. 4-corner wide forest clusters),
# wall normal_scale <= 0.45 & skip-material vcol=false enforcement, automatic triplanar
# granite shader binding (vn_granite_triplanar.gdshader), Rev 6.6 architectural weathering
# & parallax interior auto-binding (via SectorShaderBinder), and live binding of
# shaders/vn_foliage_mobile.gdshader with quality-tiered wind sway (+0 DC, +0 MB VRAM).

const _ShaderBinder := preload("res://world/map/SectorShaderBinder.gd")

const SHADER_FOLIAGE_MOBILE: String = "res://shaders/vn_foliage_mobile.gdshader"
const MAT_FOLIAGE_PREFIX: String = "mat_vn_foliage_live_"
const SHADER_GRANITE_TRIPLANAR: String = "res://shaders/vn_granite_triplanar.gdshader"
const MAT_GRANITE_PREFIX: String = "mat_vn_granite_triplanar_"
const ARCH_NORMAL_SCALE_MAX: float = 0.45
const SPECIAL_NORMAL_SCALE_MAX: float = 0.65
const FOREST_CORNER_SINK_M: float = 0.35
const TREE_SINGLE_SINK_M: float = 0.18
const SHRUB_SINK_M: float = 0.10
const POLE_LAMP_SIGN_SINK_M: float = 0.0
const ROADSIDE_PROP_SINK_M: float = 0.04
const ELEVATED_DECK_PAD_M: float = 4.2

const SNAP_EXCLUDE_KEYWORDS: PackedStringArray = [
	"hyacinth", "river_reeds", "bridge_lamp", "bridge_camera", "median_lamp",
	"gantry", "rooftop", "ac_unit", "highmast", "planter",
]
const SNAP_INCLUDE_CONTAINS: PackedStringArray = [
	"treeline", "palm", "utility_pole", "sign_speed", "sign_ped", "sign_urban", "qcvn_sign",
	"pass_convex_mirror", "pass_chevron", "pass_slope_sign", "wild_banana", "banana_clump",
]
const SNAP_EXACT_LAMPS: PackedStringArray = [
	"prop_vn_lamp_single_curved", "prop_vn_lamp_y_arm", "street_lamp",
]
const SPECIAL_NORMAL_KEYWORDS: PackedStringArray = ["riverbank_stone", "granite", "bark", "bamboo", "pass_gabion"]


static func _dem_is_ready(dem: RefCounted) -> bool:
	if dem == null or not dem.has_method("sample_ground_y"):
		return false
	var prep: Variant = dem.get("_prepared_ok")
	if typeof(prep) == TYPE_BOOL:
		return bool(prep) or bool(dem.get("_has_dem"))
	return true


static func resolve_snapped_ground_y(
	x: float, z: float, dem: RefCounted, paved_lots: Array, fallback_y: float, rg: RefCounted = null
) -> float:
	var gy: float = fallback_y
	if _dem_is_ready(dem):
		var sampled: float = float(dem.call("sample_ground_y", x, z))
		if is_finite(sampled):
			gy = sampled
	var best_y: float = gy
	if not paved_lots.is_empty():
		var pt2: Vector2 = Vector2(x, z)
		var matched: bool = false
		for lv: Variant in paved_lots:
			if not (lv is Dictionary):
				continue
			var lr: Dictionary = lv as Dictionary
			if not bool(lr.get("is_flat", false)):
				continue
			if x < float(lr.get("min_x", INF)) or x > float(lr.get("max_x", -INF)):
				continue
			if z < float(lr.get("min_z", INF)) or z > float(lr.get("max_z", -INF)):
				continue
			var poly_v: Variant = lr.get("poly", null)
			if not (poly_v is PackedVector2Array):
				continue
			if not Geometry2D.is_point_in_polygon(pt2, poly_v as PackedVector2Array):
				continue
			var top_y: float = float(lr.get("top_y", -INF))
			if is_finite(top_y) and top_y >= gy - 0.25:
				best_y = maxf(best_y, top_y) if matched else top_y
				matched = true
	var use_rg: RefCounted = rg if rg != null else (dem.get("_road_graph") as RefCounted if (dem != null and dem.get("_road_graph") is RefCounted) else null)
	if use_rg != null and use_rg.has_method("query_nearest_drivable_surface"):
		var nq: Dictionary = use_rg.call("query_nearest_drivable_surface", Vector2(x, z)) as Dictionary
		if bool(nq.get("found", false)) and not bool(nq.get("bridge", false)):
			var dm: float = float(nq.get("dist_m", INF))
			var hw: float = float(nq.get("half_w", 0.0))
			var ry: float = float(nq.get("road_y", nq.get("y", INF)))
			if dm <= hw + ELEVATED_DECK_PAD_M and is_finite(ry) and ry > best_y + 0.55 and absf(fallback_y - ry) <= 1.0:
				return ry
	return best_y


static func is_ground_snapped_asset(atype: String) -> bool:
	var k: String = atype.strip_edges().to_lower()
	if k.is_empty():
		return false
	for ex: String in SNAP_EXCLUDE_KEYWORDS:
		if k.contains(ex):
			return false
	if k.begins_with("tree_") or k.begins_with("forest_") or k.begins_with("shrub_"):
		return true
	if SNAP_EXACT_LAMPS.has(k):
		return true
	for inc: String in SNAP_INCLUDE_CONTAINS:
		if k.contains(inc):
			return true
	return false


static func is_wide_forest_cluster(atype: String) -> bool:
	var k: String = atype.strip_edges().to_lower()
	return k.begins_with("forest_") or k.contains("treeline")


static func snap_instance_transform(
	atype: String, item_d: Dictionary, xf: Transform3D, maabb: AABB,
	rg: RefCounted, dem: RefCounted, paved_lots: Array
) -> Transform3D:
	if not _dem_is_ready(dem) or bool(item_d.get("no_ground_snap", false)) or not is_ground_snapped_asset(atype):
		return xf
	var k: String = atype.strip_edges().to_lower()
	if rg != null and rg.has_method("query_nearest_drivable_surface"):
		var nq: Dictionary = rg.call("query_nearest_drivable_surface", Vector2(xf.origin.x, xf.origin.z)) as Dictionary
		if bool(nq.get("found", false)):
			var dm: float = float(nq.get("dist_m", INF))
			var hw: float = float(nq.get("half_w", 0.0))
			if bool(nq.get("bridge", false)) and dm <= hw + 3.0:
				return xf
			if dm <= 2.6 and (k.begins_with("shrub_") or k.contains("lamp")):
				return xf
	if is_wide_forest_cluster(k):
		var center_y: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg)
		var min_y: float = center_y
		var cx: float = maabb.position.x + maabb.size.x * 0.5
		var cz: float = maabb.position.z + maabb.size.z * 0.5
		var hx: float = maabb.size.x * 0.5 * 0.85
		var hz: float = maabb.size.z * 0.5 * 0.85
		for corner: Vector3 in [
			Vector3(cx - hx, 0.0, cz - hz), Vector3(cx + hx, 0.0, cz - hz),
			Vector3(cx - hx, 0.0, cz + hz), Vector3(cx + hx, 0.0, cz + hz),
		]:
			var wp: Vector3 = xf.basis * corner + xf.origin
			min_y = minf(min_y, resolve_snapped_ground_y(wp.x, wp.z, dem, paved_lots, xf.origin.y, rg))
		var max_drop: float = 3.2 if maxf(maabb.size.x, maabb.size.z) >= 28.0 else 2.2
		xf.origin.y = maxf(min_y, center_y - max_drop) - FOREST_CORNER_SINK_M
	else:
		var gy: float = resolve_snapped_ground_y(xf.origin.x, xf.origin.z, dem, paved_lots, xf.origin.y, rg)
		var sink: float = ROADSIDE_PROP_SINK_M
		if k.begins_with("tree_") or k.contains("palm"):
			sink = TREE_SINGLE_SINK_M
		elif k.begins_with("shrub_") or k.contains("wild_banana") or k.contains("banana_clump"):
			sink = SHRUB_SINK_M
		elif k.contains("utility_pole"):
			sink = POLE_LAMP_SIGN_SINK_M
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
		return tex_p.contains("granite")
	return (std.resource_name + " " + sname).to_lower().contains("granite")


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
	if q == "low":
		return 0.0
	if q == "high":
		return 1.0
	return 0.65


static func apply_foliage_wind_to_tree(node: Node, graphics_quality: String) -> void:
	if node == null or not is_instance_valid(node):
		return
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
