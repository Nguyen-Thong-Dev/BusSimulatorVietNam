extends RefCounted

# Architectural Weathering & Parallax Interior Auto-Binder (v0.2.23 — ADR-0008 Rev 6.6).
# Upgrades eligible StandardMaterial3Ds on World VN buildings/landmarks during sector assembly:
#   1. mat_toe3_reflective_glass / *_reflective_glass (glazed 0.42) & mat_vn_shop_parallax
#      (open VN shopfront 0.14) -> shaders/vn_parallax_interior.gdshader (+0 tris, +0 DC).
#   2. Opaque textured architectural wall/roof/trim StandardMaterial3Ds ->
#      shaders/vn_arch_weathered_mobile.gdshader (ground damp, drip streaks, sharp PBR roughness
#      contrast, Bi-LED cutoff, clamped normal_scale <= 0.45, ORM & night emissive preserved).
# Zero static GPU resource caches: all Shader/Texture/ShaderMaterial reuse lives strictly inside
# the caller-owned per-build mat_cache Dictionary (cleared in SectorAssetBatcher.clear()).

const SHADER_ARCH_WEATHERED: String = "res://shaders/vn_arch_weathered_mobile.gdshader"
const MAT_ARCH_WEATHERED_PREFIX: String = "mat_vn_arch_wth_"
const SHADER_PARALLAX_INTERIOR: String = "res://shaders/vn_parallax_interior.gdshader"
const MAT_PARALLAX_PREFIX: String = "mat_vn_parallax_int_"
const TEX_PARALLAX_ALBEDO: String = "res://assets/world_vn/textures/vn_parallax_interiors_albedo.jpg"
const TEX_PARALLAX_EMISSIVE: String = "res://assets/world_vn/textures/vn_parallax_interiors_emissive.png"
const ARCH_NORMAL_SCALE_MAX: float = 0.45

const PARALLAX_EXCLUDE_KW: PackedStringArray = [
	"mat_veh_", "mat_mach_", "mat_marine_", "traffic_vn_", "parked_", "parking_",
	"barge", "crane", "reach_stacker", "excavator", "motorbike", "langa_raft",
	"langa_cluster", "pavilion", "guard_booth", "cooler_glass", "countdown",
]

const ARCH_EXCLUDE_MAT_KW: PackedStringArray = [
	"granite", "boulder", "foliage", "bark", "culm", "banana", "bamboo", "reeds",
	"hyacinth", "verge_grass", "shrub", "produce", "timber", "raft_pbr", "riverbank_stone",
	"signs_props", "qcvn", "town_signs", "chevron", "countdown", "signboard", "billboard",
	"banner", "tarp", "sidewalk_brick", "mat_veh_", "mat_mach_", "mat_marine_",
	"lamp_emissive", "reflective_glass", "shop_parallax", "shop_interior",
]

const ARCH_EXCLUDE_ASSET_KW: PackedStringArray = [
	"traffic_vn_", "parked_", "parking_", "motorbike", "barge", "crane", "reach_stacker",
	"excavator", "trailer_convoy", "langa_raft", "langa_fishing", "langa_floating",
	"sign_speed", "sign_ped", "sign_urban", "clearance_sign", "qcvn_sign",
	"billboard", "banner", "traffic_light", "utility_pole", "lamp_", "street_lamp",
	"bollard", "trash_bin", "cable_coil", "roadwork_barrier", "orange_white_barrier",
	"cafe_set", "planter_curb", "utility_cabinet", "manhole", "ac_unit", "rooftop_tank",
]

const ARCH_PROP_ALLOW_KW: PackedStringArray = [
	"booth", "shelter", "stall", "canopy", "fence", "wall", "shed", "kiosk",
	"station", "office", "container", "weighbridge", "gate", "awning",
]


static func _has_any(text: String, keywords: PackedStringArray) -> bool:
	for kw: String in keywords:
		if text.contains(kw):
			return true
	return false


static func _get_cached_res(mat_cache: Dictionary, key: String, path: String) -> Resource:
	if mat_cache.has(key):
		return mat_cache[key] as Resource
	if not ResourceLoader.exists(path):
		mat_cache[key] = null
		return null
	var res: Resource = ResourceLoader.load(path)
	mat_cache[key] = res
	return res


static func _parallax_reflectivity(sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool) -> float:
	if is_fol or is_veh or not (sm is StandardMaterial3D):
		return -1.0
	var std: StandardMaterial3D = sm as StandardMaterial3D
	if std.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED or std.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
		return -1.0
	var probe: String = (std.resource_name + " " + sname).to_lower()
	var full_probe: String = probe + " " + atype.to_lower()
	if _has_any(full_probe, PARALLAX_EXCLUDE_KW):
		return -1.0
	if probe.contains("mat_vn_shop_parallax") or probe.contains("shop_parallax"):
		return 0.14
	if probe.contains("mat_toe3_reflective_glass") or probe.contains("reflective_glass"):
		return 0.42
	return -1.0


static func is_parallax_interior_material(sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool) -> bool:
	if _parallax_reflectivity(sm, atype, sname, is_fol, is_veh) < 0.0:
		return false
	return ResourceLoader.exists(SHADER_PARALLAX_INTERIOR) and ResourceLoader.exists(TEX_PARALLAX_ALBEDO) and ResourceLoader.exists(TEX_PARALLAX_EMISSIVE)


static func is_arch_weathered_material(sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool) -> bool:
	if is_fol or is_veh or not (sm is StandardMaterial3D):
		return false
	var std: StandardMaterial3D = sm as StandardMaterial3D
	if std.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
		return false
	if std.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED or std.cull_mode != BaseMaterial3D.CULL_BACK:
		return false
	if std.albedo_texture == null:
		return false
	if std.emission_enabled and std.emission_texture == null:
		return false
	var at_low: String = atype.strip_edges().to_lower()
	if _has_any(at_low, ARCH_EXCLUDE_ASSET_KW):
		return false
	if at_low.begins_with("prop_") and not _has_any(at_low, ARCH_PROP_ALLOW_KW):
		return false
	var tex_p: String = std.albedo_texture.resource_path.to_lower()
	var mat_probe: String = (std.resource_name + " " + sname + " " + tex_p).to_lower()
	if _has_any(mat_probe, ARCH_EXCLUDE_MAT_KW):
		return false
	return ResourceLoader.exists(SHADER_ARCH_WEATHERED)


static func can_upgrade_material(sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool) -> bool:
	return is_parallax_interior_material(sm, atype, sname, is_fol, is_veh) or is_arch_weathered_material(sm, atype, sname, is_fol, is_veh)


static func detect_surface_class(std: StandardMaterial3D, sname: String) -> int:
	var nm_probe: String = (std.resource_name + " " + sname).to_lower()
	var tex_p: String = std.albedo_texture.resource_path.to_lower() if std.albedo_texture != null else ""
	if nm_probe.contains("glass") or nm_probe.contains("glaze") or nm_probe.contains("window"):
		return 3
	if nm_probe.contains("roof") or nm_probe.contains("corrug") or nm_probe.contains("tin") or nm_probe.contains("terracotta"):
		return 1
	if nm_probe.contains("frame") or nm_probe.contains("metal") or nm_probe.contains("steel") or nm_probe.contains("alu") or nm_probe.contains("rail") or nm_probe.contains("truss") or nm_probe.contains("galv") or nm_probe.contains("bronze") or std.metallic >= 0.40:
		return 2
	if nm_probe.contains("concrete") or nm_probe.contains("plaster") or nm_probe.contains("stucco") or nm_probe.contains("wall") or nm_probe.contains("facade") or nm_probe.contains("brick"):
		return 0
	if tex_p.contains("materials_roof"):
		return 1
	return 0


static func _extract_orm_texture(std: StandardMaterial3D) -> Texture2D:
	if std.ao_enabled and std.ao_texture != null and std.ao_texture == std.roughness_texture:
		return std.ao_texture
	if std.roughness_texture != null and std.roughness_texture_channel == BaseMaterial3D.TEXTURE_CHANNEL_GREEN:
		return std.roughness_texture
	if std.ao_enabled and std.ao_texture != null and std.ao_texture.resource_path.to_lower().contains("_orm"):
		return std.ao_texture
	return null


static func _tex_cache_id(tex: Texture2D) -> String:
	if tex == null:
		return "0"
	return tex.resource_path if not tex.resource_path.is_empty() else str(tex.get_instance_id())


static func try_build_parallax_material(
	sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool, mat_cache: Dictionary
) -> ShaderMaterial:
	var refl: float = _parallax_reflectivity(sm, atype, sname, is_fol, is_veh)
	if refl < 0.0:
		return null
	var sh_res: Resource = _get_cached_res(mat_cache, "__sh_parallax", SHADER_PARALLAX_INTERIOR)
	var alb_res: Resource = _get_cached_res(mat_cache, "__tex_plx_alb", TEX_PARALLAX_ALBEDO)
	var emi_res: Resource = _get_cached_res(mat_cache, "__tex_plx_emi", TEX_PARALLAX_EMISSIVE)
	if not (sh_res is Shader) or not (alb_res is Texture2D) or not (emi_res is Texture2D):
		return null

	var std: StandardMaterial3D = sm as StandardMaterial3D
	var is_open_shop: bool = refl < 0.25
	var tint: Color = Color(0.06, 0.08, 0.10, 1.0) if is_open_shop else Color(0.08, 0.13, 0.17, 1.0)
	if not is_open_shop and std.albedo_color.get_luminance() < 0.45:
		tint = Color(
			clampf(std.albedo_color.r, 0.03, 0.22),
			clampf(std.albedo_color.g, 0.05, 0.26),
			clampf(std.albedo_color.b, 0.07, 0.30),
			1.0
		)
	var depth_v: float = 0.78 if is_open_shop else 0.72
	var ck: String = "plx|%s|%.2f|%d" % ["open" if is_open_shop else "glazed", refl, tint.to_rgba32()]
	if mat_cache.has(ck):
		return mat_cache[ck] as ShaderMaterial

	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = sh_res as Shader
	mat.resource_name = MAT_PARALLAX_PREFIX + ("open_shop" if is_open_shop else "glazed")
	mat.set_shader_parameter("interior_albedo_tex", alb_res as Texture2D)
	mat.set_shader_parameter("interior_emissive_tex", emi_res as Texture2D)
	mat.set_shader_parameter("room_depth", depth_v)
	mat.set_shader_parameter("glass_reflectivity", refl)
	mat.set_shader_parameter("glass_tint", tint)
	mat.set_shader_parameter("forced_room_idx", -1.0)
	mat.set_shader_parameter("uv_tile_x", 1.0)
	mat.set_shader_parameter("uv_tile_y", 1.0)
	mat_cache[ck] = mat
	return mat


static func try_build_arch_weathered_material(
	sm: Material, atype: String, sname: String, is_fol: bool, is_veh: bool,
	skip_checker: Callable, mat_cache: Dictionary
) -> ShaderMaterial:
	if not is_arch_weathered_material(sm, atype, sname, is_fol, is_veh):
		return null
	var sh_res: Resource = _get_cached_res(mat_cache, "__sh_arch", SHADER_ARCH_WEATHERED)
	if not (sh_res is Shader):
		return null

	var std: StandardMaterial3D = sm as StandardMaterial3D
	var surf_cls: int = detect_surface_class(std, sname)
	var has_nrm: bool = std.normal_enabled and std.normal_texture != null
	var nrm_s: float = clampf(std.normal_scale, 0.0, ARCH_NORMAL_SCALE_MAX) if has_nrm else 0.0
	var orm_tex: Texture2D = _extract_orm_texture(std)
	var has_emi: bool = std.emission_enabled and std.emission_texture != null
	var skip_vc: bool = skip_checker.is_valid() and bool(skip_checker.call(std, sname))
	var use_vc: bool = (not skip_vc) and std.vertex_color_use_as_albedo

	var ck: String = "arch|%d|%s|%s|%s|%s|%d|%d|%.3f|%.3f|%.3f|%.3f|%d" % [
		surf_cls,
		_tex_cache_id(std.albedo_texture),
		_tex_cache_id(std.normal_texture) if has_nrm else "0",
		_tex_cache_id(orm_tex),
		_tex_cache_id(std.emission_texture) if has_emi else "0",
		std.albedo_color.to_rgba32(),
		std.emission.to_rgba32() if has_emi else 0,
		nrm_s,
		std.roughness,
		std.metallic,
		std.emission_energy_multiplier if has_emi else 0.0,
		1 if use_vc else 0,
	]
	if mat_cache.has(ck):
		return mat_cache[ck] as ShaderMaterial

	var mat: ShaderMaterial = ShaderMaterial.new()
	mat.shader = sh_res as Shader
	var tag: String = std.resource_name if not std.resource_name.is_empty() else sname
	mat.resource_name = MAT_ARCH_WEATHERED_PREFIX + tag
	mat.set_shader_parameter("albedo_tex", std.albedo_texture)
	mat.set_shader_parameter("albedo_color", std.albedo_color)
	mat.set_shader_parameter("use_albedo_tex", 1.0)
	if has_nrm:
		mat.set_shader_parameter("normal_tex", std.normal_texture)
		mat.set_shader_parameter("use_normal_tex", 1.0)
		mat.set_shader_parameter("normal_scale", nrm_s)
	else:
		mat.set_shader_parameter("use_normal_tex", 0.0)
		mat.set_shader_parameter("normal_scale", 0.0)
	if orm_tex != null:
		mat.set_shader_parameter("orm_tex", orm_tex)
		mat.set_shader_parameter("use_orm_tex", 1.0)
	else:
		mat.set_shader_parameter("use_orm_tex", 0.0)
	if has_emi:
		mat.set_shader_parameter("emissive_tex", std.emission_texture)
		mat.set_shader_parameter("use_emissive_tex", 1.0)
		mat.set_shader_parameter("emissive_color", Color(std.emission.r, std.emission.g, std.emission.b, 1.0))
		mat.set_shader_parameter("emissive_energy", std.emission_energy_multiplier)
	else:
		mat.set_shader_parameter("use_emissive_tex", 0.0)
	mat.set_shader_parameter("roughness_val", clampf(std.roughness, 0.04, 1.0))
	mat.set_shader_parameter("metallic_val", clampf(std.metallic, 0.0, 1.0))
	mat.set_shader_parameter("use_vcol", 1.0 if use_vc else 0.0)
	mat.set_shader_parameter("surface_class", surf_cls)
	mat_cache[ck] = mat
	return mat
